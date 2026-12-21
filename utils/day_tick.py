#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Day tick: run the start-of-day and end-of-day steps on a schedule with no model calls.

    python3 utils/day_tick.py tick start|end [--now ISO] [--force STEP]   run due, not-yet-ok steps once
    python3 utils/day_tick.py status [start|end]                          slot, off switches, step table
    python3 utils/day_tick.py off [--until YYYY-MM-DD]                    write the off file
    python3 utils/day_tick.py run                                         scheduler entry: both phases, logged, exit 0
Exit codes: 0 done (also "nothing to do"), 3 bad arguments. Global option: --config PATH.

Each step is a literal argv list in config/day_tick.json, run without a shell in its own process group
under a timeout. A step prints JSON {"status": "ok"|"degraded"|"busy", "detail": "...", "rows": [...]}.
Exit non-zero, a timeout or output that is not that JSON is recorded not-executed (the group is killed
on a timeout). A step with a `probe_argv` is probed first: when the probe fails the step is degraded
with the probe's reason and is not run. Outcomes go through utils/receipt.py, so only `ok` is final for
a period (one day and phase); degraded and not-executed steps are retried by every later tick.

Slots from local time. start: before | first (first..until) | after. end: before | first (first..retry)
| retry (retry..last_call) | last (last_call..until, default 23:59) | after. Steps run in first and retry;
in `last` only steps flagged cards_only run. --force reruns one step that is already ok and ignores the
slot window; it never overrides an off switch or the lock.
Off switches, checked first: HARNESS_DAYTICK=0, a weekend (weekdays_only), an off file whose date is today
or later (`off`). The reason is printed. One tick per host at a time: a lock file, taken over when older
than three times the wall budget (the sum of the step timeouts).
Each host writes its own files in digest_dir: a state file, a dated phase digest (.md and .json), and a tick log, all suffixed with the host name
(rotated at log_max_bytes, keeping .1 to .3). Two hosts never write one path.
Shadow mode (the default `mode`): a step flagged `nudge` is not run; it is listed under would-send.
Mode `act` runs it. Steps without the flag always run. This module never types into a session.
Weekend override: `tick <phase> --ignore-weekend [--by WHO]` and `status --ignore-weekend` bypass ONLY the
weekdays_only gate, for that one call; the kill switch, off-until file and per-kind off files still win. The digest
names the bypass; nothing is written to the config.
Nudge kinds: config `nudges` maps a kind to off | shadow | live. `nudge <kind> <target> <text>` writes a receipt
(hash of the text, never the text); `live` also sends through the idle-verified say path. `graduation <kind>` prints
the evidence against config `graduation` and says ready or not ready; it never edits the config. A file
`off-<kind>` in the digest dir beats the config at once. `mark-wrong <kind> <receipt-id>` records a wrong target.
Called by: scheduler units (README example), tests/test_day_tick.py, tests/test_day_tick_deltas.py. Stdlib only.

---
type: code
kind: cli
purpose: Zero-model day-start and day-end tick runner with honest per-step receipts and per-host digests
status: active
pii: none
tags: [scope/utils, topic/day-cycle, topic/fail-loud]
called_by: [tests/test_day_tick.py]
---
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
import traceback
from datetime import date, datetime, time as dtime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402
import day_digest  # noqa: E402
import ledger  # noqa: E402
import receipt  # noqa: E402

KIT = Path(__file__).resolve().parents[1]
PHASES = ("start", "end")
DEFAULTS = {
    "tz": "UTC", "weekdays_only": True,
    "start": {"first": "06:30", "until": "11:00"},
    "end": {"first": "18:00", "retry": "21:00", "last_call": "22:30", "until": "23:59"},
    "steps": [], "digest_dir": "logs/day-tick", "log_max_bytes": 1048576, "mode": "shadow",
    "laptop_hosts": [],
    "nudges": {}, "nudge_daily_cap": 5,
    "graduation": {"min_receipts": 20, "min_working_days": 10, "max_wrong_targets": 0},
}
NUDGE_MODES = ("off", "shadow", "live")
KIND_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
TARGET_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
LOCK_FACTOR = 3
KEEP_LOGS = 3
BUSY_PREFIX = "busy: "


class BadArgs(Exception):
    """Raised for a bad argument or config; the CLI maps it to exit 3."""


# ----------------------------------------------------------------------------- config and time
def load_config(path: Path | None = None) -> dict:
    """Config over defaults. A malformed file or a bad step raises BadArgs. Called by: main."""
    p = Path(path) if path else day_digest.config_path()
    cfg = json.loads(json.dumps(DEFAULTS))
    cfg.update({k: v for k, v in day_digest.DEFAULTS.items() if k not in cfg})
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise BadArgs(f"{p}: malformed JSON ({e})") from None
        if not isinstance(data, dict):
            raise BadArgs(f"{p}: expected an object")
        for k, v in data.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    if cfg.get("mode") not in ("shadow", "act"):
        raise BadArgs("mode must be shadow or act")
    if not isinstance(cfg.get("nudges"), dict) or not all(
            KIND_RE.match(str(k)) and v in NUDGE_MODES for k, v in cfg["nudges"].items()):
        raise BadArgs("nudges must map a kind ([a-z0-9_-]) to off, shadow or live")
    g = cfg.get("graduation")
    if not (isinstance(g, dict) and all(isinstance(g.get(k), int) and not isinstance(g.get(k), bool) and g[k] >= 0
                                        for k in ("min_receipts", "min_working_days", "max_wrong_targets"))):
        raise BadArgs("graduation needs integer min_receipts, min_working_days, max_wrong_targets")
    if not isinstance(cfg.get("nudge_daily_cap"), int) or cfg["nudge_daily_cap"] < 0:
        raise BadArgs("nudge_daily_cap must be a non-negative integer")
    names = set()
    for s in cfg["steps"]:
        ok = (isinstance(s, dict) and isinstance(s.get("name"), str) and s.get("phase") in PHASES
              and isinstance(s.get("argv"), list) and s["argv"] and all(isinstance(x, str) for x in s["argv"]))
        if not ok:
            raise BadArgs("each step needs name, phase (start|end) and a non-empty argv list of strings")
        if s["name"] in names:
            raise BadArgs(f"duplicate step name {s['name']}")
        names.add(s["name"])
        if s.get("probe_argv") is not None and not (isinstance(s["probe_argv"], list) and s["probe_argv"]
                                                    and all(isinstance(x, str) for x in s["probe_argv"])):
            raise BadArgs(f"step {s['name']}: probe_argv must be a list of strings")
    return cfg


def _tz(cfg: dict):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(cfg.get("tz") or "UTC")
    except Exception:  # unknown zone or no tz database: fall back to UTC and say nothing fatal
        return timezone.utc


def parse_now(cfg: dict, text: str | None) -> datetime:
    """Local time. A naive --now is read in the configured zone. Called by: tick, status."""
    tz = _tz(cfg)
    if not text:
        return datetime.now(tz)
    try:
        d = datetime.fromisoformat(text)
    except ValueError:
        raise BadArgs(f"--now must be an ISO timestamp, got {text!r}") from None
    return d.replace(tzinfo=tz) if d.tzinfo is None else d.astimezone(tz)


def _hm(text: str) -> dtime:
    h, m = str(text).split(":")
    return dtime(int(h), int(m))


def slot(cfg: dict, phase: str, now: datetime) -> str:
    """before | first | retry | last | after. Called by: tick, status."""
    t = now.time().replace(second=0, microsecond=0)
    c = cfg[phase]
    if phase == "start":
        return "before" if t < _hm(c["first"]) else "first" if t < _hm(c["until"]) else "after"
    if t < _hm(c["first"]):
        return "before"
    if t < _hm(c["retry"]):
        return "first"
    if t < _hm(c["last_call"]):
        return "retry"
    return "last" if t < _hm(c.get("until", "23:59")) else "after"


# ----------------------------------------------------------------------------- paths and off switches
def digest_dir(cfg: dict) -> Path:
    """Digest, state and log directory. Called by: every writer here."""
    d = Path(cfg["digest_dir"])
    return d if d.is_absolute() else KIT / d


def off_reason(cfg: dict, now: datetime, ignore_weekend: bool = False) -> str:
    """Why nothing runs now, or an empty string. ignore_weekend skips only the weekdays_only gate.
    Called by: tick, status."""
    if os.environ.get("HARNESS_DAYTICK") == "0":
        return "off: HARNESS_DAYTICK=0"
    if cfg.get("weekdays_only") and now.weekday() >= 5 and not ignore_weekend:
        return f"off: weekend ({now.date().isoformat()})"
    try:
        until = (digest_dir(cfg) / "off-until").read_text(encoding="utf-8").strip()
    except OSError:
        until = ""
    if until and until >= now.date().isoformat():
        return f"off: off file says off until {until}"
    return ""


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ----------------------------------------------------------------------------- running a step
def _run(argv: list[str], timeout: float) -> tuple[int, str, str]:
    """Run argv without a shell in its own process group. A timeout kills the whole group and raises
    TimeoutError. Called by: make_step."""
    p = argv_guard.start(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        p.communicate()
        raise TimeoutError(f"timed out after {timeout:g}s") from None
    try:
        os.killpg(p.pid, signal.SIGKILL)  # stragglers of a finished step
    except OSError:
        pass
    return p.returncode, out or "", err or ""


def make_step(step: dict, rows_sink: dict):
    """A receipt step function for one configured step. Called by: tick."""
    timeout = float(step.get("timeout_s") or 60)

    def fn() -> receipt.Outcome:
        probe = step.get("probe_argv")
        if probe:
            try:
                rc, out, err = _run(probe, timeout)
            except (TimeoutError, OSError) as e:
                return receipt.degraded(f"probe failed: {day_digest.clean(e, 120)}")
            if rc != 0:
                why = day_digest.clean(out.strip() or err.strip() or f"exit {rc}", 120)
                return receipt.degraded(f"probe failed: {why}")
        rc, out, err = _run(step["argv"], timeout)
        if rc != 0:
            raise RuntimeError(f"exit {rc}: {day_digest.clean(err or out, 120)}")
        try:
            data = json.loads(out)
        except ValueError:
            raise ValueError("output is not JSON") from None
        status = data.get("status") if isinstance(data, dict) else None
        if status not in ("ok", "degraded", "busy"):
            raise ValueError("output has no valid status")
        rows = data.get("rows")
        rows_sink[step["name"]] = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
        detail = day_digest.clean(data.get("detail"), 160)
        if status == "ok":
            return receipt.ok(detail)
        return receipt.degraded((BUSY_PREFIX if status == "busy" else "") + detail)

    return fn


# ----------------------------------------------------------------------------- lock
def _budget(steps: list[dict]) -> float:
    return max(30.0, sum(float(s.get("timeout_s") or 60) * (2 if s.get("probe_argv") else 1) for s in steps))


def take_lock(path: Path, budget: float, now_ts: float | None = None) -> bool:
    """Create the lock; take over one older than three times the budget. False when a fresh lock exists.
    Called by: tick."""
    path.parent.mkdir(parents=True, exist_ok=True)
    now_ts = time.time() if now_ts is None else now_ts
    for _ in range(2):
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            try:
                age = now_ts - path.stat().st_mtime
            except OSError:
                continue
            if age <= LOCK_FACTOR * budget:
                return False
            try:
                path.unlink()
            except OSError:
                return False
            continue
        with os.fdopen(fd, "w") as fh:
            fh.write(str(os.getpid()))
        return True
    return False


# ----------------------------------------------------------------------------- tick
def _eligible(cfg: dict, step: dict, phase: str, sl: str, host: str, force: str | None) -> bool:
    if step["phase"] != phase:
        return False
    if step.get("laptop_only") and host not in (cfg.get("laptop_hosts") or []):
        return False
    if step.get("host", "any") not in ("any", host):
        return False
    if force == step["name"]:
        return True
    if sl in ("first", "retry"):
        return True
    return sl == "last" and bool(step.get("cards_only"))


def _forget(directory: Path, host: str, period: str, name: str) -> None:
    """Drop a stored ok so --force reruns the step. Called by: tick."""
    path = receipt.receipt_path(directory, host)
    data = receipt.load(path, period)
    if name in data["steps"]:
        data["steps"].pop(name)
        data.update(host=host, period=period)
        _write_atomic(path, json.dumps(data, indent=2, sort_keys=True))


def bypass_who(by: str | None) -> str:
    """Who is named in a weekend bypass: --by, else the OS user. One short safe token. Called by: tick."""
    try:
        who = by or getpass.getuser()
    except Exception:  # noqa: BLE001 - no passwd entry in a container
        who = os.environ.get("USER", "")
    who = re.sub(r"[^A-Za-z0-9._@-]", "", str(who))[:48]
    return who or "unknown"


def tick(cfg: dict, phase: str, now: datetime, force: str | None = None, host: str | None = None,
         out=print, ignore_weekend: bool = False, by: str | None = None) -> int:
    """Run one phase once. Returns the exit code (0). Called by: main, run."""
    host = host or receipt.host_name()
    names = [s["name"] for s in cfg["steps"] if s["phase"] == phase]
    if force and force not in names:
        raise BadArgs(f"--force: no {phase} step named {force}")
    why = off_reason(cfg, now, ignore_weekend)
    if why:
        out(why)
        return 0
    bypass = ""
    if ignore_weekend and cfg.get("weekdays_only") and now.weekday() >= 5:
        bypass = bypass_who(by)
    sl = slot(cfg, phase, now)
    d = digest_dir(cfg)
    period = f"{now.date().isoformat()}-{phase}"
    rdir = d / "receipts" / phase
    mine = [s for s in cfg["steps"] if _eligible(cfg, s, phase, sl, host, force)]
    if not mine and not force:
        out(f"{phase}: slot {sl}, nothing to run")
        return 0
    if not take_lock(d / f"tick-{host}.lock", _budget(mine or cfg["steps"])):
        return 0  # another tick holds the lock: quiet
    try:
        state = _load_json(d / f"state-{host}.json", {})
        rows_all = state.get("rows", {}) if state.get("period") == period else {}
        rows_sink: dict = {}
        would_send, run_steps = [], []
        for s in mine:
            if s.get("nudge") and cfg["mode"] != "act":
                would_send.append({"step": s["name"], "argv": s["argv"]})
                continue
            if force == s["name"]:
                _forget(rdir, host, period, s["name"])
            run_steps.append((s["name"], make_step(s, rows_sink)))
        rec = receipt.run_steps(run_steps, rdir, host=host, period=period) if run_steps else \
            receipt.load(receipt.receipt_path(rdir, host), period)
        rows_all.update(rows_sink)
        results = []
        for s in cfg["steps"]:
            if s["phase"] != phase:
                continue
            st = (rec.get("steps") or {}).get(s["name"])
            results.append({"name": s["name"], "status": st["status"] if st else "pending",
                            "detail": (st or {}).get("detail", "")})
        for rows in rows_all.values():
            results.extend(rows)
        try:
            items = list(ledger.items().values())
        except OSError as e:
            items = []
            results.append({"name": "ledger", "status": "degraded", "detail": f"ledger unreadable: {e}"})
        md, data = day_digest.render(phase, results, items, now, cfg)
        data["would_send"] = would_send
        data["host"] = host
        if bypass:
            md = f"weekend bypass by {bypass}\n" + md
            data["weekend_bypass"] = bypass
        if would_send:
            md += "\n## Shadow: would send\n" + "".join(f"- {w['step']}: {' '.join(w['argv'])}\n" for w in would_send)
        stem = f"{now.date().isoformat()}-{phase}-{host}"
        _write_atomic(d / f"{stem}.md", md)
        _write_atomic(d / f"{stem}.json", json.dumps(data, indent=2, sort_keys=True))
        _write_atomic(d / f"state-{host}.json", json.dumps(
            {"host": host, "period": period, "phase": phase, "slot": sl, "at": now.isoformat(timespec="seconds"),
             "summary": rec.get("summary", ""), "rows": rows_all, "would_send": would_send}, indent=2, sort_keys=True))
        out(md.splitlines()[1 if bypass else 0])
    finally:
        try:
            (d / f"tick-{host}.lock").unlink()
        except OSError:
            pass
    return 0


# ----------------------------------------------------------------------------- nudges with graduation
def _nudge_file(cfg: dict, kind: str) -> Path:
    return digest_dir(cfg) / "nudges" / f"{kind}.jsonl"


def _nudge_records(cfg: dict, kind: str) -> list[dict]:
    """Receipt and mark lines for one kind; torn lines are skipped. Called by: nudge, graduation."""
    try:
        lines = _nudge_file(cfg, kind).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _append_nudge(cfg: dict, kind: str, rec: dict) -> None:
    p = _nudge_file(cfg, kind)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, (json.dumps(rec, sort_keys=True) + "\n").encode())
    finally:
        os.close(fd)


def _counted(r: dict) -> bool:
    return r.get("result") in ("would-send", "sent")


def default_sender(target: str, text: str) -> tuple[str, str]:
    """Send through the idle-verified say path. Returns ("sent"|"busy"|"refused", reason). Called by: nudge."""
    import say
    r = say.send(target, text, go=True)
    if r.code == 0:
        return "sent", ""
    why = r.reason or ""
    busy = why.startswith(("status is", "session wrote output", "no activity signal"))
    return ("busy" if busy else "refused"), why[:80]


def nudge(cfg: dict, kind: str, target: str, text: str, now: datetime, sender=None, out=print) -> dict:
    """Handle one would-send nudge by the kind's mode. Writes a receipt (kind, target, time, sha256 of the
    text; never the text). off and an off file skip; shadow sends nothing; live sends only through the
    idle-verified sender and stops at the daily cap. Returns the receipt dict. Called by: main."""
    if not KIND_RE.match(kind or ""):
        raise BadArgs("kind must match [a-z0-9][a-z0-9_-]{0,31}")
    if not TARGET_RE.match(target or ""):
        raise BadArgs("target must match [A-Za-z0-9._-]{1,48}")
    if not isinstance(text, str) or not text.strip():
        raise BadArgs("text is required")
    mode = cfg["nudges"].get(kind, "off")
    rec = {"id": secrets.token_hex(4), "kind": kind, "target": target, "time": now.isoformat(timespec="seconds"),
           "day": now.date().isoformat(), "text_sha256": hashlib.sha256(text.encode()).hexdigest(), "mode": mode}
    if (digest_dir(cfg) / f"off-{kind}").exists():
        rec.update(mode="off", result="skipped", reason="per-kind off file")
        out(f"nudge {kind}: skipped (off file)")
        return rec  # no receipt: a skipped nudge is not evidence for graduation
    if mode == "off":
        rec.update(result="skipped", reason="kind is off")
        out(f"nudge {kind}: skipped (off)")
        return rec
    today = [r for r in _nudge_records(cfg, kind) if r.get("day") == rec["day"] and _counted(r)]
    if len(today) >= int(cfg["nudge_daily_cap"]):
        rec.update(result="capped", reason=f"daily cap {cfg['nudge_daily_cap']} reached")
        _append_nudge(cfg, kind, rec)
        out(f"nudge {kind}: {rec['reason']}")
        return rec
    if mode == "shadow":
        rec.update(result="would-send")
    else:
        res, why = (sender or default_sender)(target, text)
        rec.update(result={"sent": "sent", "busy": "busy"}.get(res, "refused"))
        if why:
            rec["reason"] = re.sub(r"[^\x20-\x7e]", "", why)[:80]
    _append_nudge(cfg, kind, rec)
    out(f"nudge {kind} -> {target}: {rec['result']} ({mode})")
    return rec


def mark_wrong(cfg: dict, kind: str, rid: str) -> bool:
    """Record that receipt rid went to the wrong target. False when no such counted receipt. Called by: main."""
    if not KIND_RE.match(kind) or not re.fullmatch(r"[0-9a-f]{8}", rid):
        raise BadArgs("bad kind or receipt id")
    if not any(r.get("id") == rid and _counted(r) for r in _nudge_records(cfg, kind)):
        return False
    _append_nudge(cfg, kind, {"event": "wrong", "id": rid})
    return True


def graduation(cfg: dict, kind: str) -> tuple[bool, dict]:
    """Evidence for one kind against config thresholds. Never changes the config. Called by: main."""
    if not KIND_RE.match(kind or ""):
        raise BadArgs("kind must match [a-z0-9][a-z0-9_-]{0,31}")
    recs = _nudge_records(cfg, kind)
    counted = [r for r in recs if _counted(r)]
    days = set()
    for r in counted:
        try:
            if date.fromisoformat(str(r.get("day"))).weekday() < 5:
                days.add(r["day"])
        except ValueError:
            continue
    wrong_ids = {r.get("id") for r in recs if r.get("event") == "wrong"}
    wrong = len({r["id"] for r in counted if r.get("id") in wrong_ids})
    g = cfg["graduation"]
    have = {"receipts": len(counted), "working_days": len(days), "wrong_targets": wrong}
    ready = (have["receipts"] >= g["min_receipts"] and have["working_days"] >= g["min_working_days"]
             and wrong <= g["max_wrong_targets"])
    return ready, have


# ----------------------------------------------------------------------------- log, run, status
def append_log(cfg: dict, text: str, host: str | None = None) -> None:
    """Append to the host log, rotating at log_max_bytes (.1 newest to .3 oldest). Called by: run."""
    host = host or receipt.host_name()
    log = digest_dir(cfg) / f"day-tick-{host}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    limit = int(cfg.get("log_max_bytes") or 1048576)
    try:
        big = log.stat().st_size >= limit
    except OSError:
        big = False
    if big:
        for n in range(KEEP_LOGS, 0, -1):
            src = log if n == 1 else log.with_name(f"{log.name}.{n - 1}")
            if src.exists():
                os.replace(src, log.with_name(f"{log.name}.{n}"))
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(text if text.endswith("\n") else text + "\n")


def run(cfg: dict, now: datetime | None = None, host: str | None = None) -> int:
    """Scheduler entry: tick both phases, log everything, always return 0. Called by: main."""
    now = now or parse_now(cfg, None)
    stamp = now.isoformat(timespec="seconds")
    lines: list[str] = []
    for phase in PHASES:
        try:
            tick(cfg, phase, now, host=host, out=lambda m, p=phase: lines.append(f"{stamp} {p}: {m}"))
        except BaseException as e:  # a scheduler must see exit 0; the log keeps the cause
            if isinstance(e, KeyboardInterrupt):
                raise
            lines.append(f"{stamp} {phase}: ERROR {type(e).__name__}: {e}")
            lines.extend("    " + ln for ln in traceback.format_exc().splitlines()[-6:])
    try:
        append_log(cfg, "\n".join(lines), host)
    except OSError:
        pass
    return 0


def status(cfg: dict, phases, now: datetime, host: str | None = None, out=print,
           ignore_weekend: bool = False) -> int:
    """Print slot, off switches and the step table. Called by: main."""
    host = host or receipt.host_name()
    out(f"host {host}, local time {now.isoformat(timespec='minutes')}, mode {cfg['mode']}")
    out(off_reason(cfg, now, ignore_weekend) or "off switches: none set")
    for phase in phases:
        out(f"{phase}: slot {slot(cfg, phase, now)}")
        rec = receipt.load(receipt.receipt_path(digest_dir(cfg) / "receipts" / phase, host),
                           f"{now.date().isoformat()}-{phase}")
        for s in (x for x in cfg["steps"] if x["phase"] == phase):
            st = rec["steps"].get(s["name"], {})
            out(f"  {st.get('status', 'pending'):<13} {s['name']}  {st.get('detail', '')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="day_tick")
    ap.add_argument("--config", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("phase", choices=PHASES)
    t.add_argument("--now", default=None)
    t.add_argument("--force", default=None)
    t.add_argument("--ignore-weekend", action="store_true")
    t.add_argument("--by", default=None)
    s = sub.add_parser("status")
    s.add_argument("phase", nargs="?", choices=PHASES)
    s.add_argument("--ignore-weekend", action="store_true")
    nd = sub.add_parser("nudge")
    nd.add_argument("kind")
    nd.add_argument("target")
    nd.add_argument("text")
    gr = sub.add_parser("graduation")
    gr.add_argument("kind")
    mw = sub.add_parser("mark-wrong")
    mw.add_argument("kind")
    mw.add_argument("id")
    o = sub.add_parser("off")
    o.add_argument("--until", default=None)
    sub.add_parser("run")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        cfg = load_config(Path(a.config) if a.config else None)
        if a.cmd == "tick":
            return tick(cfg, a.phase, parse_now(cfg, a.now), a.force, ignore_weekend=a.ignore_weekend, by=a.by)
        if a.cmd == "status":
            return status(cfg, [a.phase] if a.phase else list(PHASES), parse_now(cfg, None),
                          ignore_weekend=a.ignore_weekend)
        if a.cmd == "nudge":
            nudge(cfg, a.kind, a.target, a.text, parse_now(cfg, None))
            return 0
        if a.cmd == "graduation":
            ready, have = graduation(cfg, a.kind)
            g = cfg["graduation"]
            print(f"{a.kind}: receipts {have['receipts']}/{g['min_receipts']}, working days "
                  f"{have['working_days']}/{g['min_working_days']}, wrong targets {have['wrong_targets']} "
                  f"(max {g['max_wrong_targets']}): {'ready' if ready else 'not ready'}")
            return 0
        if a.cmd == "mark-wrong":
            if not mark_wrong(cfg, a.kind, a.id):
                print("day_tick: no such counted receipt", file=sys.stderr)
                return 3
            return 0
        if a.cmd == "off":
            until = a.until or parse_now(cfg, None).date().isoformat()
            try:
                date.fromisoformat(until)
            except ValueError:
                raise BadArgs("--until must be YYYY-MM-DD") from None
            _write_atomic(digest_dir(cfg) / "off-until", until + "\n")
            print(f"off until {until}")
            return 0
        return run(cfg)
    except BadArgs as e:
        print(f"day_tick: {e}", file=sys.stderr)
        return 0 if getattr(a, "cmd", "") == "run" else 3


if __name__ == "__main__":
    sys.exit(main())
