#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Workspace restore: after a restart, bring every agent session back and say what is still missing.

    workspace_restore.py plan [--since 1d]                  ordered step table, read-only
    workspace_restore.py run [--go] [--delay S] [--mode native|resume] [--since 1d]
Exit 0 all steps ok (or a dry run); 3 a step NOT EXECUTED, a session still dead, or preflight failed.

Steps, in order, each recorded ok, skipped (with the reason) or NOT EXECUTED (never ok without evidence):
 1 preflight  auth probe and host load. Missing credentials STOP the run with the exact command the human must run
              (an agent cannot type a password or touch a key); no tab is opened.
 2 local tabs sessions seen within `since`, one new tab each with the same session id (full context), staggered by
              delay_s (raised to raised_delay_s when load per core exceeds load_limit). A session at or above
              resume_over_pct context, or --mode resume, uses the handoff path instead. Excluded names (the caller) are
              skipped. Evidence: the tab list read back shows every opened name.
 3 remote     one tab per detached remote chat session (utils/remote_compute.py ls, remote_tabs adapter to open the tab);
              when the host itself restarted its service check runs first and is reported. One failing reattach marks the
              step NOT EXECUTED and the rest still run.
 4 layout     arrange command, then list tabs: every row must be a known, live session.
 5 verify     session sweep: every expected session must be idle or working; dead ones are listed by name.
 6 pointers   the first line of each restored session's status file names its start prompt; an idle session gets a DRAFT
              message with that path (printed, never sent by this tool).
 7 report     at most 5 numbered needs-human lines, then one line per area; the full table goes to report_path.
Never closes or kills a tab, never restarts shared services, never pushes. Dry run unless --go. The operating-system part
is a Ports object (tests use a fake); DefaultPorts runs the operator's argv templates from config `commands` through
utils/argv_guard.py (no shell, allowlisted programs, kill/close words refused) and says NOT EXECUTED for any command that
is not configured. Config: config/workspace_restore.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: workflows/workspace-restore.md, tests/test_workspace_restore.py. Stdlib only.

---
type: code
kind: cli
purpose: Restore local and remote agent sessions after a restart, verify them and report what is still missing
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/restore]
called_by: [workflows/workspace-restore.md, tests/test_workspace_restore.py]
---
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
SID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
SINCE_RE = re.compile(r"^\d{1,3}[mhd]$")
FORBIDDEN = ("kill-session", "kill-server", "kill-window", "kill-pane", "close", "quit")
OK, SKIPPED, NOT_EXEC = "ok", "skipped", "NOT EXECUTED"
_DEFAULT = {"since": "1d", "delay_s": 6, "raised_delay_s": 20, "load_limit": 15, "exclude": [],
            "resume_over_pct": 85, "report_path": "", "status_dir": "", "commands": {}}


@dataclass
class Step:
    area: str
    status: str
    detail: str
    evidence: str = ""
    needs: list = field(default_factory=list)


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "workspace_restore.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


class NotConfigured(Exception):
    """A port has no command configured."""


class DefaultPorts:
    """Runs the operator's argv templates. Placeholders {name} {sid} {path} {since} are validated before use."""

    def __init__(self, cfg: dict, run=None):
        self.cfg = cfg
        self.run = run or (lambda argv: argv_guard.run(argv, capture_output=True, text=True, timeout=120,
                                                        stdin=subprocess.DEVNULL))

    def _cmd(self, key: str, **subs: str) -> subprocess.CompletedProcess:
        pattern = (self.cfg.get("commands") or {}).get(key) or []
        if not pattern:
            raise NotConfigured(f"no command configured for {key}")
        argv = []
        for item in pattern:
            item = str(item)
            for k, v in subs.items():
                item = item.replace("{" + k + "}", v)
            argv.append(item)
        if any(w in FORBIDDEN for w in argv[1:]):
            raise PermissionError(f"refused: {key} command contains a close or kill word")
        return self.run(argv)

    def auth(self) -> tuple[bool, str]:
        r = self._cmd("auth_probe")
        first = ((r.stdout or "").strip().splitlines() or [""])[0][:200]
        return r.returncode == 0, first

    def load_per_core(self) -> float | None:
        try:
            return os.getloadavg()[0] / max(1, os.cpu_count() or 1)
        except (OSError, AttributeError):
            return None

    def sessions(self, since: str) -> list[dict]:
        if not SINCE_RE.match(since):
            raise ValueError(f"bad since {since!r}")
        r = self._cmd("sessions", since=since)
        if r.returncode != 0:
            raise RuntimeError(f"sessions command failed (exit {r.returncode})")
        data = json.loads(r.stdout or "[]")
        return [{"name": str(x.get("name", "")), "sid": str(x.get("sid", "")), "ctx": x.get("context_pct")}
                for x in data if isinstance(x, dict)]

    def open_tab(self, name: str, sid: str, path: str) -> bool:
        if not NAME_RE.match(name) or not SID_RE.match(sid) or path not in ("full", "handoff"):
            raise ValueError("bad tab arguments")
        return self._cmd("open_tab", name=name, sid=sid, path=path).returncode == 0

    def list_tabs(self) -> list[dict]:
        r = self._cmd("list_tabs")
        if r.returncode != 0:
            raise RuntimeError(f"list_tabs failed (exit {r.returncode})")
        return [{"name": str(x.get("name", "")), "live": bool(x.get("live"))} for x in json.loads(r.stdout or "[]")
                if isinstance(x, dict)]

    def arrange(self) -> bool:
        return self._cmd("arrange").returncode == 0

    def sweep(self) -> list[dict]:
        r = self._cmd("sweep")
        if r.returncode != 0:
            raise RuntimeError(f"sweep failed (exit {r.returncode})")
        return [{"name": str(x.get("name", "")), "state": str(x.get("state", ""))} for x in json.loads(r.stdout or "[]")
                if isinstance(x, dict)]

    def remote_detached(self) -> list[str]:
        import remote_compute
        host = remote_compute.Host(remote_compute.config())
        return [s["name"] for s in host.sessions() if s["kind"] == "chat" and not s["attached"]]

    def remote_restarted(self) -> bool:
        try:
            return self._cmd("remote_restarted").returncode == 0
        except NotConfigured:
            return False

    def remote_service_check(self) -> str:
        r = self._cmd("remote_service_check")
        return ((r.stdout or "").strip().splitlines() or ["(no output)"])[0][:200] + f" (exit {r.returncode})"

    def reattach(self, name: str) -> bool:
        import remote_tabs
        return bool(remote_tabs.get_adapter(remote_tabs.config()).open_tab(name))

    def status_first_line(self, name: str) -> str:
        d = str(self.cfg.get("status_dir") or "")
        if not d or not NAME_RE.match(name):
            return ""
        try:
            with open(Path(d) / f"{name}.status", encoding="utf-8", errors="replace") as fh:
                line = fh.readline().strip()
        except OSError:
            return ""
        return "".join(c for c in line if c.isprintable())[:200]


# ----------------------------------------------------------------------------- steps
def _guard(area: str, fn) -> Step:
    """Run a step body; any exception becomes NOT EXECUTED, never a crash and never ok."""
    try:
        return fn()
    except NotConfigured as e:
        return Step(area, NOT_EXEC, str(e), needs=[f"{area}: configure the command (config/workspace_restore.json)"])
    except Exception as e:  # noqa: BLE001
        return Step(area, NOT_EXEC, f"{e.__class__.__name__}: {str(e)[:150]}", needs=[f"{area} did not run: check and rerun"])


def choose_path(s: dict, cfg: dict, mode: str) -> str:
    ctx = s.get("ctx")
    over = isinstance(ctx, (int, float)) and ctx >= float(cfg.get("resume_over_pct", 85))
    return "handoff" if mode == "resume" or over else "full"


def run(cfg: dict, ports, go: bool = False, delay: float | None = None, mode: str = "native", since: str | None = None,
        sleep=time.sleep) -> tuple[int, list[Step], list[str]]:
    """Execute (or, without go, plan) the restore. Returns (exit code, steps, report lines)."""
    if mode not in ("native", "resume"):
        raise ValueError("mode must be native or resume")
    since = since or str(cfg.get("since", "1d"))
    steps: list[Step] = []
    expected: list[str] = []
    restored_local: list[str] = []
    base_delay = float(cfg.get("delay_s", 6) if delay is None else delay)

    # 1 preflight
    pf_state = {"delay": base_delay, "stop": False}

    def preflight() -> Step:
        ok, fix = ports.auth()
        load = ports.load_per_core()
        note = "load unknown"
        if load is not None:
            note = f"load {load:.1f} per core"
            if load > float(cfg.get("load_limit", 15)):
                new = max(base_delay, float(cfg.get("raised_delay_s", 20)))
                pf_state["delay"] = new
                note += f"; delay raised {base_delay:g}s -> {new:g}s"
        if not ok:
            pf_state["stop"] = True
            cmd = fix or "(the probe gave no command; sign in by hand)"
            return Step("preflight", NOT_EXEC, f"credentials missing; stopped. {note}",
                        needs=[f"Run this yourself, then say restore again: {cmd}"])
        return Step("preflight", OK, f"credentials present; {note}", evidence=note)

    steps.append(_guard("preflight", preflight))
    if steps[0].status != OK:
        pf_state["stop"] = True
    if pf_state["stop"]:
        for area in ("local", "remote", "layout", "verify", "pointers"):
            steps.append(Step(area, NOT_EXEC, "stopped at preflight"))
        return 3, steps, _report(cfg, steps, [])
    delay_s = pf_state["delay"]

    # 2 local
    def local() -> Step:
        sess = ports.sessions(since)
        rows, todo = [], []
        for s in sess:
            if not NAME_RE.match(s["name"]) or not (SID_RE.match(s["sid"]) or not go):
                rows.append(f"{s['name'][:30]!r}: skipped (bad name or id)")
                continue
            if s["name"] in (cfg.get("exclude") or []):
                rows.append(f"{s['name']}: skipped (excluded: the control session)")
                continue
            todo.append((s, choose_path(s, cfg, mode)))
            rows.append(f"{s['name']}: {'handoff resume' if todo[-1][1] == 'handoff' else 'same session id, full context'}")
        if not go:
            return Step("local", SKIPPED, f"dry run: {len(todo)} tab(s) would open, delay {delay_s:g}s; " + "; ".join(rows))
        failed = []
        for i, (s, path) in enumerate(todo):
            if ports.open_tab(s["name"], s["sid"], path):
                restored_local.append(s["name"])
            else:
                failed.append(s["name"])
            if i < len(todo) - 1:
                sleep(delay_s)
        tabs = ports.list_tabs()
        seen = {t["name"] for t in tabs}
        missing = [n for n in restored_local if n not in seen]
        expected.extend(n for n in restored_local if n in seen)
        problems = failed + missing
        detail = f"opened {len(expected)} of {len(todo)} tab(s); " + "; ".join(rows)
        if problems:
            return Step("local", NOT_EXEC, detail + f"; not opened or not seen: {', '.join(problems)}",
                        evidence=f"tabs read back: {len(tabs)}", needs=[f"local tab(s) missing: {', '.join(problems)}"])
        return Step("local", OK, detail, evidence=f"tabs read back: {len(tabs)}")

    steps.append(_guard("local", local))

    # 3 remote
    def remote() -> Step:
        detached = ports.remote_detached()
        svc = ""
        if ports.remote_restarted():
            svc = "; host restarted, service check: " + ports.remote_service_check()
        if not go:
            return Step("remote", SKIPPED, f"dry run: {len(detached)} detached session(s) would reattach{svc}")
        bad = []
        done = []
        for n in detached:
            try:
                good = ports.reattach(n)
            except Exception:  # noqa: BLE001 - one failing reattach never stops the others
                good = False
            (done if good else bad).append(n)
        expected.extend(done)
        detail = f"reattached {len(done)} of {len(detached)}{svc}"
        if bad:
            return Step("remote", NOT_EXEC, detail + f"; failed: {', '.join(bad)}", evidence=f"{len(done)} adapter ok",
                        needs=[f"remote reattach failed: {', '.join(bad)} (run remote_tabs.py attach NAME)"])
        return Step("remote", OK, detail, evidence=f"{len(done)} adapter ok")

    steps.append(_guard("remote", remote))

    # 4 layout
    def layout() -> Step:
        if not go:
            return Step("layout", SKIPPED, "dry run: tabs would be arranged and listed")
        if not ports.arrange():
            return Step("layout", NOT_EXEC, "arrange command failed", needs=["layout: arrange failed, tabs not arranged"])
        tabs = ports.list_tabs()
        known = set(expected)
        odd = [t["name"] for t in tabs if t["name"] not in known or not t["live"]]
        if odd:
            return Step("layout", NOT_EXEC, f"{len(tabs)} tab(s); not known or not live: {', '.join(odd)}",
                        evidence=f"tabs: {len(tabs)}", needs=[f"layout: unknown or dead tab(s): {', '.join(odd)}"])
        return Step("layout", OK, f"{len(tabs)} tab(s), all known and live", evidence=f"tabs: {len(tabs)}")

    steps.append(_guard("layout", layout))

    # 5 verify
    sweep_rows: dict[str, str] = {}
    dead: list[str] = []

    def verify() -> Step:
        if not go:
            return Step("verify", SKIPPED, "dry run: the sweep would check every restored session")
        rows = ports.sweep()
        sweep_rows.update({r["name"]: r["state"] for r in rows})
        dead.extend(n for n in expected if sweep_rows.get(n) not in ("idle", "working"))
        if dead:
            return Step("verify", NOT_EXEC, f"{len(rows)} sweep row(s); dead or missing: {', '.join(dead)}",
                        evidence=f"sweep rows: {len(rows)}", needs=[f"session still dead: {n}" for n in dead])
        return Step("verify", OK, f"{len(expected)} expected session(s), all idle or working", evidence=f"sweep rows: {len(rows)}")

    steps.append(_guard("verify", verify))

    # 6 pointers
    drafts: list[str] = []

    def pointers() -> Step:
        if not go:
            return Step("pointers", SKIPPED, "dry run")
        found = 0
        for n in expected:
            line = ports.status_first_line(n)
            if not line:
                continue
            found += 1
            if sweep_rows.get(n) == "idle":
                drafts.append(f"{n}: draft (not sent): \"Read {line} and continue from its next step.\"")
        return Step("pointers", OK, f"{found} status file(s) read, {len(drafts)} draft message(s) offered",
                    evidence=f"{found} status files", needs=drafts[:])

    steps.append(_guard("pointers", pointers))
    rc = 3 if any(s.status == NOT_EXEC for s in steps) else 0
    return rc, steps, _report(cfg, steps, drafts)


def _report(cfg: dict, steps: list[Step], drafts: list[str]) -> list[str]:
    needs = [n for s in steps for n in s.needs if n not in drafts] + [d for d in drafts]
    shown = needs[:5]
    if len(needs) > 5:
        shown[4] = f"{len(needs) - 4} more items: see the full table in the report file"
    lines = [f"{i}. {t}" for i, t in enumerate(shown, 1)]
    lines += [f"{s.area}: {s.status}: {s.detail[:140]}" for s in steps]
    return lines


def full_table(steps: list[Step]) -> str:
    rows = ["| # | area | status | detail | evidence |", "|---|------|--------|--------|----------|"]
    for i, s in enumerate(steps, 1):
        rows.append(f"| {i} | {s.area} | {s.status} | {s.detail.replace('|', '/')} | {s.evidence.replace('|', '/')} |")
    for s in steps:
        for n in s.needs:
            rows.append(f"\nneeds-human ({s.area}): {n}")
    return "\n".join(rows) + "\n"


def write_report(cfg: dict, steps: list[Step]) -> str:
    p = Path(cfg.get("report_path") or ROOT / ".harness" / "workspace_restore" / "report.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(full_table(steps))
    return str(p)


def main(argv: list[str] | None = None, ports=None, sleep=time.sleep, out=print, cfg: dict | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="workspace_restore")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("--since", default="")
    ru = sub.add_parser("run")
    ru.add_argument("--go", action="store_true")
    ru.add_argument("--delay", type=float, default=None)
    ru.add_argument("--mode", default="native", choices=["native", "resume"])
    ru.add_argument("--since", default="")
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 2 if e.code else 0
    cfg = cfg or config()
    since = a.since or str(cfg.get("since", "1d"))
    if not SINCE_RE.match(since) or (a.cmd == "run" and a.delay is not None and a.delay < 0):
        print("workspace_restore: bad --since or --delay", file=sys.stderr)
        return 2
    ports = ports or DefaultPorts(cfg)
    go = a.cmd == "run" and a.go
    rc, steps, lines = run(cfg, ports, go=go, delay=getattr(a, "delay", None), mode=getattr(a, "mode", "native"),
                           since=since, sleep=sleep)
    for ln in lines:
        out(ln)
    try:
        out(f"report: {write_report(cfg, steps)}")
    except OSError as e:
        out(f"report: could not write ({e.__class__.__name__})")
    return rc


if __name__ == "__main__":
    sys.exit(main())
