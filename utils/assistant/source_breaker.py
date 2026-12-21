#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Per-source circuit breaker with call timeouts: a dead or hung source costs one skipped source.

  b = Breaker(state_dir, run_id, cfg=None, clock=time.time, sleep=time.sleep)
  b.call(source, fn, timeout=None)   run fn with a wall-clock limit and record the outcome. Raises
                                     SourceRefused when the source is open, SourceUnresponsive on timeout;
                                     any error from fn propagates after being recorded.
  b.gather({source: fn}, workers, total_s) -> {source: result | Skipped}
  b.skipped_report() / b.note_text() / b.advisory_flags(reply, ask)
  b.deny_if_open(tool_name) -> bool   hook helper: maps a tool prefix (config tool_prefixes) to a source
  b.record(source, ok) / b.record_probe_failure(source) / b.record_probe_ok(source) / b.reset(source)

States: closed (calls pass), open (refused at once), half-open (after open_for_s one trial call is let
through: success closes, failure re-opens). failures_to_open consecutive failures within one run id open
a source for the rest of that run. A failed capability probe opens it for probe_block_s across runs.
One retry after retry_pause_s on errors whose text holds a configured transient word; the retry's
failure counts. The source named "chat" is never refused (its failures are counted and shown).
State: <state_dir>/breaker.json (flock + atomic replace); one JSON line per change in
breaker-trips.jsonl. An unreadable state file means closed, with a fault line in breaker-faults.jsonl:
the breaker only removes sources, so failing open here cannot send anything.
Test-only fault injection: env ASSISTANT_FAULT=source:hang|error|transient, honoured only under pytest
or with ASSISTANT_EVAL_FAULTS=1; config cannot turn it on.
Honest limit: a hung call cannot be killed inside an external tool. The bound is the thread timeout plus
the run's overall wall clock; the stuck worker thread is abandoned, not stopped. No network use here.
CLI: source_breaker.py status | reset SOURCE | record SOURCE ok|fail   [--state-dir D] [--run-id R]
Called by: thread_follow.py, answer_pipeline.py, capability_probe.py, tests/test_source_breaker.py.

---
type: code
kind: library
purpose: Circuit breaker, call timeouts and skipped-source report for the assistant's information sources
status: draft
pii: none
tags: [scope/assistant, topic/reliability]
called_by: [utils/assistant/answer_pipeline.py, utils/assistant/capability_probe.py, utils/assistant/thread_follow.py]
---
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402

ev = ac.ev
EXEMPT = ("chat",)


class SourceRefused(Exception):
    def __init__(self, source, reason):
        super().__init__(f"{source} skipped: {reason}")
        self.source, self.reason = source, reason


class SourceUnresponsive(Exception):
    pass


class Skipped:
    def __init__(self, source, reason):
        self.source, self.reason = source, reason

    def __repr__(self):
        return f"Skipped({self.source!r}, {self.reason!r})"


def faults_enabled() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST")) or os.environ.get("ASSISTANT_EVAL_FAULTS") == "1"


class Breaker:
    def __init__(self, state_dir, run_id="run", cfg=None, clock=time.time, sleep=time.sleep):
        self.dir = Path(state_dir)
        self.run_id = str(run_id)
        self.cfg = cfg if cfg is not None else ac.load_cfg()["breaker"]
        self.clock, self.sleep = clock, sleep
        self._skipped: list = []
        self._mu = threading.Lock()

    # ---- state file -------------------------------------------------------------------------
    def _log(self, name, row):
        try:
            with ev.open_private_append(self.dir / name) as fh:
                fh.write(json.dumps(dict(row, ts=self.clock(), run=self.run_id)) + "\n")
        except OSError:
            pass

    @contextmanager
    def _locked(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.dir / ".breaker.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def _load(self) -> dict:
        p = self.dir / "breaker.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("state is not an object")
            return data
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            self._log("breaker-faults.jsonl", {"fault": "unreadable state, treated as closed",
                                               "error": type(exc).__name__})
            return {}

    def _save(self, data: dict):
        ev.write_private(self.dir / "breaker.json", json.dumps(data))

    def _trip(self, source, event, **kw):
        self._log("breaker-trips.jsonl", dict({"source": source, "event": event}, **kw))

    # ---- state logic ------------------------------------------------------------------------
    def _open_for_s(self):
        return float(self.cfg.get("open_for_s", 300))

    def _state_of(self, ent: dict, now: float):
        """('open'|'half-open'|'closed', reason)."""
        if ent.get("probe_open_until", 0) > now:
            return "open", "capability probe failed"
        ro = ent.get("run_open")
        if ro and ro.get("run_id") == self.run_id:
            if now - ro["opened_at"] < self._open_for_s():
                return "open", f"circuit open after {ent.get('failures', 0)} failures"
            return "half-open", "trial call allowed"
        return "closed", ""

    def status_of(self, source) -> str:
        with self._locked():
            return self._state_of(self._load().get(source, {}), self.clock())[0]

    def _admit(self, source):
        """Raise SourceRefused, or grant the call (a half-open source gets one trial)."""
        now = self.clock()
        with self._locked():
            data = self._load()
            ent = data.get(source, {})
            state, reason = self._state_of(ent, now)
            if state == "closed" or source in EXEMPT:
                return
            if state == "half-open":
                ts = ent.get("trial_started")
                if ts is None or now - ts >= self._open_for_s():
                    ent["trial_started"] = now
                    data[source] = ent
                    self._save(data)
                    self._trip(source, "trial")
                    return
                reason = "trial call in progress"
        with self._mu:
            self._skipped.append({"source": source, "reason": reason, "state": state})
        raise SourceRefused(source, reason)

    def record(self, source, ok: bool, probe: bool = False):
        now = self.clock()
        need = int(self.cfg.get("failures_to_open", 2))
        with self._locked():
            data = self._load()
            ent = data.get(source, {})
            before = self._state_of(ent, now)[0]
            if ok:
                ent["failures"], ent["run_id"] = 0, self.run_id
                ent.pop("run_open", None)
                ent.pop("trial_started", None)
            else:
                prior = ent.get("failures", 0) if ent.get("run_id") == self.run_id else 0
                ent["failures"], ent["run_id"] = prior + 1, self.run_id
                trial = before == "half-open"
                if trial or ent["failures"] >= need:
                    ent["run_open"] = {"run_id": self.run_id, "opened_at": now}
                    ent.pop("trial_started", None)
            data[source] = ent
            self._save(data)
            after = self._state_of(ent, now)[0]
            if after != before:
                self._trip(source, f"{before}->{after}", failures=ent.get("failures", 0))

    def record_probe_failure(self, source):
        now = self.clock()
        with self._locked():
            data = self._load()
            ent = data.get(source, {})
            ent["probe_open_until"] = now + float(self.cfg.get("probe_block_s", 3600))
            data[source] = ent
            self._save(data)
            self._trip(source, "probe-failed")

    def record_probe_ok(self, source):
        with self._locked():
            data = self._load()
            if source in data and data[source].pop("probe_open_until", None) is not None:
                self._save(data)

    def reset(self, source):
        with self._locked():
            data = self._load()
            if data.pop(source, None) is not None:
                self._save(data)
                self._trip(source, "reset")

    # ---- calls ------------------------------------------------------------------------------
    def _timeout_for(self, source, timeout):
        if timeout is not None:
            return float(timeout)
        return float(self.cfg.get("per_source_timeout_s", {}).get(source, self.cfg.get("default_call_limit_s", 20)))

    def _fault(self, source):
        if not faults_enabled():
            return None
        for part in os.environ.get("ASSISTANT_FAULT", "").split(","):
            name, _, kind = part.strip().partition(":")
            if name == source and kind in ("hang", "error", "transient"):
                return kind
        return None

    def _is_transient(self, exc) -> bool:
        text = f"{type(exc).__name__} {exc}".lower()
        return any(w.lower() in text for w in self.cfg.get("transient_errors", []))

    def _attempt(self, fn, timeout):
        """Run fn on a helper thread and wait at most `timeout` seconds for it to finish."""
        finished = threading.Event()
        slot = []  # (value, error) once the helper completes

        def helper():
            try:
                slot.append((fn(), None))
            except BaseException as exc:  # noqa: BLE001
                slot.append((None, exc))
            finally:
                finished.set()

        threading.Thread(target=helper, daemon=True).start()
        if not finished.wait(timeout):
            raise SourceUnresponsive(f"no answer within {timeout:g}s")
        value, error = slot[0]
        if error is not None:
            raise error
        return value

    def call(self, source, fn, timeout=None):
        self._admit(source)
        limit = self._timeout_for(source, timeout)
        fault = self._fault(source)
        real = fn
        calls = {"n": 0}
        if fault == "hang":
            def fn():  # noqa: F811
                threading.Event().wait(limit + 2)
        elif fault == "error":
            def fn():  # noqa: F811
                raise RuntimeError("injected fault")
        elif fault == "transient":
            def fn():  # noqa: F811
                calls["n"] += 1
                if calls["n"] == 1:
                    raise RuntimeError("service unavailable (injected)")
                return real()
        try:
            try:
                out = self._attempt(fn, limit)
            except SourceUnresponsive:
                raise
            except Exception as exc:  # noqa: BLE001
                if not self._is_transient(exc):
                    raise
                self.sleep(float(self.cfg.get("retry_pause_s", 3)))
                out = self._attempt(fn, limit)
        except BaseException:
            self.record(source, False)
            raise
        self.record(source, True)
        return out

    def gather(self, tasks: dict, workers=None, total_s=None) -> dict:
        workers = int(workers or self.cfg.get("workers", 4))
        budget = self.cfg.get("gather_budget_s", 45) if total_s is None else total_s
        total_s = float(budget)
        pending = list(tasks.items())
        results, lock = {}, threading.Lock()
        done = {s: threading.Event() for s in tasks}

        def worker():
            while True:
                with lock:
                    if not pending:
                        return
                    src, fn = pending.pop(0)
                try:
                    r = self.call(src, fn)
                except SourceRefused as exc:
                    r = Skipped(src, exc.reason)
                except SourceUnresponsive:
                    r = Skipped(src, "timeout")
                    with self._mu:
                        self._skipped.append({"source": src, "reason": "timeout", "state": "open"})
                except Exception as exc:  # noqa: BLE001
                    r = Skipped(src, f"error: {type(exc).__name__}: {str(exc)[:60]}")
                    with self._mu:
                        self._skipped.append({"source": src, "reason": r.reason, "state": "failed"})
                with lock:
                    results[src] = r
                done[src].set()

        for _ in range(max(1, min(workers, len(tasks) or 1))):
            threading.Thread(target=worker, daemon=True).start()
        deadline = time.monotonic() + total_s
        for src in tasks:
            done[src].wait(max(0.0, deadline - time.monotonic()))
        with lock:
            pending.clear()
            out = {}
            for src in tasks:
                if src in results:
                    out[src] = results[src]
                else:
                    out[src] = Skipped(src, "timeout")
                    with self._mu:
                        self._skipped.append({"source": src, "reason": "timeout", "state": "abandoned"})
        return out

    # ---- reports ----------------------------------------------------------------------------
    def open_sources(self) -> list:
        now = self.clock()
        with self._locked():
            data = self._load()
        return [{"source": s, "reason": r, "state": st} for s, e in sorted(data.items())
                for st, r in [self._state_of(e, now)] if st == "open" and s not in EXEMPT]

    def skipped_report(self) -> list:
        with self._mu:
            seen, out = set(), []
            for row in self._skipped:
                if row["source"] not in seen:
                    seen.add(row["source"])
                    out.append(dict(row))
            return out

    def note_text(self) -> str:
        rows = self.skipped_report()
        if not rows:
            return ""
        return "Could not read: " + "; ".join(f"{r['source']} ({r['reason']})" for r in rows)

    def advisory_flags(self, reply: str, ask: str) -> list:
        """Skipped sources a reply names although the ask never mentioned them (advice only)."""
        r, a = (reply or "").lower(), (ask or "").lower()
        return [x["source"] for x in self.skipped_report()
                if x["source"].lower() in r and x["source"].lower() not in a]

    def deny_if_open(self, tool_name: str) -> bool:
        for prefix, source in (self.cfg.get("tool_prefixes") or {}).items():
            if tool_name.startswith(prefix):
                return self.status_of(source) == "open" and source not in EXEMPT
        return False

    def status_rows(self) -> list:
        now = self.clock()
        with self._locked():
            data = self._load()
        rows = []
        for s, e in sorted(data.items()):
            st, why = self._state_of(e, now)
            rows.append({"source": s, "state": st, "failures": e.get("failures", 0), "reason": why})
        return rows


def main(argv=None) -> int:
    if ac.guard_entry():
        return 0
    ap = argparse.ArgumentParser(prog="source_breaker")
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--run-id", default=os.environ.get("ASSISTANT_RUN_ID", "cli"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("reset")
    r.add_argument("source")
    rc = sub.add_parser("record")
    rc.add_argument("source")
    rc.add_argument("outcome", choices=("ok", "fail"))
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    b = Breaker(a.state_dir or ac.home() / ".harness" / "assistant", a.run_id)
    if a.cmd == "status":
        rows = b.status_rows()
        if not rows:
            print("no sources recorded")
        for i, x in enumerate(rows, 1):
            print(f"{i} | {x['source']} | {x['state']} | failures {x['failures']} | {x['reason']}")
    elif a.cmd == "reset":
        b.reset(a.source)
        print(f"{a.source}: reset")
    else:
        b.record(a.source, a.outcome == "ok")
        print(f"{a.source}: recorded {a.outcome}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
