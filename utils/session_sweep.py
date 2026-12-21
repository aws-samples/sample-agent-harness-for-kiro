#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Session sweep: one pass over every managed agent session, classified, with a capped nudge plan.

    python3 utils/session_sweep.py run [--go] [--cap N] [--json] [--no-remote] [--stale-hours H]
    python3 utils/session_sweep.py table          read-only table, no plan, nothing written
Writes <report_dir>/sweep-<YYYYMMDD-HHMM>.md and .json. Dry run by default: --go sends the plan, at most
`cap` nudges, and every attempt appends one JSON line (time, session, kind, result) to <log_dir>/sweep.jsonl.
Exit 0 report written; 3 at least one session or host NOT CHECKED (everything learned is still printed).

Sessions come from host adapters (config `hosts`): `local-tabs` (local tmux through utils/fleet.py) and
`tmux-ssh <alias>` (a fixed-shape ssh call). A host that cannot be listed adds a NOT CHECKED note and its
sessions are absent, never assumed idle. Each session is read in a bounded worker pool; a timeout or read
error is class `not-checked`, counted and printed first. Unknown stays unknown.

Classes, in order: not-checked (no data to classify), dead, blocked-on-human, stalled, working, status-stale,
idle-with-open-work, idle-done. (not-checked comes first in code because a failed read has nothing to rank.)
Drift (reported, never fixed): status says done but ledger items stay open; open items and no status file;
open items whose owner matches no live session (orphans, listed once, never nudged).
Nudges (continue | update | report) are one templated sentence built from fixed words and ledger ids, never
from pane text. No nudge, with the reason printed, for: control, the caller's own, retired, compacting,
working, stalled, blocked on a human, dead, parked with a date, not-checked, idle with nothing open.
Sending uses the idle-verified path (utils/fleet.py verified_idle, then utils/say.py). The sweep never types
by itself, and a plan row is data.
Safety: list-form subprocess through utils/argv_guard.py, no shell. Pane text is untrusted: it appears only in
the report, labelled, never in a nudge, a receipt or a command. Receipts hold session name, kind and result.
Config: config/sweep-sessions.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: tests/test_session_sweep.py. Stdlib only.

---
type: code
kind: cli
purpose: Classify every agent session in parallel, find ledger drift and plan capped, idle-verified one-line nudges
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/sweep]
called_by: [tests/test_session_sweep.py]
---
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
ALIAS_RE = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
CLASSES = ("not-checked", "dead", "blocked-on-human", "stalled", "working", "status-stale",
           "idle-with-open-work", "idle-done")
TERMINAL = ("done", "dropped")
SSH_HEAD = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "ClearAllForwardings=yes",
            "-o", "ControlMaster=no", "-o", "ControlPath=none")
_DEFAULT = {"workers": 6, "per_session_timeout_s": 60, "stale_hours": 12, "stall_hours": 4, "cap": 5,
            "control_names": ["control"], "compacting_regex": r"(?i)compacting|compact(ion)? in progress",
            "retired_prefix": "RET:", "needs_human_patterns": [r"(?i)\bsay\s+'([^']{1,60})'",
                                                                r"(?i)\breply\s+'([^']{1,60})'"],
            "busy_regex": r"(?i)esc to interrupt|thinking\.\.\.|working\.\.\.", "status_dir": "status",
            "hook_dir": "", "report_dir": "logs/sweep", "log_dir": "logs/sweep", "hosts": ["local-tabs"]}
NOISE_RES = [re.compile(r"^[\s─━═\-_=*│|┃╭╮╰╯┌┐└┘]+$"), re.compile(r"^\s*[>❯›$#%]\s*$")]
TEMPLATES = {
    "continue": "Sweep check: your ledger items {ids} are still open. Please continue with the next one and update your status file.",
    "update": "Sweep check: your status file and the ledger disagree ({ids}). Please update the status file or close the finished items.",
    "report": "Sweep check: your status file is more than {hours} hours old. Please write a one-line status.",
}


class HostError(Exception):
    """A host adapter could not list its sessions (always reported as NOT CHECKED)."""


@dataclass
class Ref:
    name: str
    sid: str
    host: str


@dataclass
class Row:
    ref: Ref
    cls: str = "not-checked"
    pane: list = field(default_factory=list)
    last_line: str = ""
    busy: bool = False
    busy_flag: bool | None = None
    hook: str = ""
    summary: str = ""
    age_h: float | None = None
    has_status: bool = False
    items: list = field(default_factory=list)
    reply_words: str = ""
    drift: list = field(default_factory=list)
    why: str = ""            # why not-checked
    nudge: dict | None = None
    no_nudge: str = ""


# ----------------------------------------------------------------------------- config
def config(root: Path | None = None) -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or (root or ROOT) / "config")
    try:
        loaded = json.loads((d / "sweep-sessions.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def _abs(p: str, root: Path = ROOT) -> Path:
    q = Path(p)
    return q if q.is_absolute() else root / q


# ----------------------------------------------------------------------------- host adapters
def _tmux_local(*args: str):
    import fleet
    return fleet._tmux(*args)


class LocalTabs:
    """Local tmux sessions, through the fleet module's list-form tmux call."""

    def __init__(self, tmux=None):
        self.label = "local"
        self.tmux = tmux or _tmux_local

    def list(self) -> list[Ref]:
        try:
            r = self.tmux("list-sessions", "-F", "#{session_name}\t#{session_id}")
        except FileNotFoundError as e:
            raise HostError(f"tmux not found ({e})") from None
        except (OSError, subprocess.SubprocessError) as e:
            raise HostError(f"tmux failed ({e.__class__.__name__})") from None
        if r.returncode != 0:
            if "no server running" in (r.stderr or "") or "no sessions" in (r.stderr or ""):
                return []
            raise HostError("tmux list-sessions failed")
        out = []
        for ln in r.stdout.splitlines():
            name, _, sid = ln.partition("\t")
            if NAME_RE.match(name):
                out.append(Ref(name, sid.strip(), self.label))
        return out

    def read(self, ref: Ref) -> dict:
        import fleet
        r = self.tmux("capture-pane", "-p", "-t", fleet._pane(ref.name))
        if r.returncode != 0:
            raise OSError("capture-pane failed")
        return {"pane": r.stdout}


class TmuxSsh:
    """tmux on another host through one fixed ssh shape. Names are validated before they enter a command."""

    def __init__(self, alias: str, runner=None):
        if not ALIAS_RE.match(alias) or alias.startswith("-"):
            raise ValueError(f"bad host alias {alias!r}")
        self.alias, self.label = alias, alias
        self.runner = runner or self._run

    def _run(self, argv: list[str], timeout: float = 30):
        n = len(SSH_HEAD)
        if not (len(argv) == n + 2 and tuple(argv[:n]) == SSH_HEAD and ALIAS_RE.match(argv[n])):
            raise PermissionError("refused: not the fixed ssh shape")
        return argv_guard.run(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)

    def _ssh(self, remote: str):
        try:
            return self.runner([*SSH_HEAD, self.alias, remote])
        except FileNotFoundError as e:
            raise HostError(f"ssh not found ({e})") from None
        except (OSError, subprocess.SubprocessError) as e:
            raise HostError(f"ssh failed ({e.__class__.__name__})") from None

    def list(self) -> list[Ref]:
        r = self._ssh("tmux list-sessions -F '#{session_name} #{session_id}'")
        if r.returncode == 255:
            raise HostError("host unreachable")
        if r.returncode != 0:
            if "no server running" in (r.stderr or ""):
                return []
            raise HostError("tmux list-sessions failed")
        out = []
        for ln in r.stdout.splitlines():
            parts = ln.split()
            if len(parts) == 2 and NAME_RE.match(parts[0]):
                out.append(Ref(parts[0], parts[1], self.label))
        return out

    def read(self, ref: Ref) -> dict:
        if not NAME_RE.match(ref.name):
            raise OSError("bad session name")
        r = self._ssh(f"tmux capture-pane -p -t {shlex.quote('=' + ref.name + ':')}")
        if r.returncode != 0:
            raise OSError("capture-pane failed")
        return {"pane": r.stdout}


def make_adapters(cfg: dict, no_remote: bool = False) -> tuple[list, list[str]]:
    adapters, notes = [], []
    for h in cfg.get("hosts") or []:
        parts = str(h).split()
        if parts == ["local-tabs"]:
            adapters.append(LocalTabs())
        elif len(parts) == 2 and parts[0] == "tmux-ssh":
            if no_remote:
                notes.append(f"host {parts[1]} skipped (--no-remote): NOT CHECKED")
                continue
            try:
                adapters.append(TmuxSsh(parts[1]))
            except ValueError as e:
                notes.append(f"host entry {h!r} refused: {e}: NOT CHECKED")
        else:
            notes.append(f"host entry {h!r} is not local-tabs or tmux-ssh <alias>: NOT CHECKED")
    return adapters, notes


# ----------------------------------------------------------------------------- gathering
def clean(text, limit: int = 160) -> str:
    return "".join(c for c in str(text) if c.isprintable())[:limit]


def tail_lines(pane: str) -> list[str]:
    out = []
    for ln in pane.splitlines():
        if not ln.strip() or any(rx.match(ln) for rx in NOISE_RES):
            continue
        out.append(ln.rstrip())
    return out


def read_status(cfg: dict, name: str, now: float, root: Path = ROOT) -> tuple[bool, str, float | None]:
    p = _abs(cfg["status_dir"], root) / f"{name}.status"
    try:
        st = p.stat()
        first = (p.read_text(encoding="utf-8", errors="replace").splitlines() or [""])[0]
    except OSError:
        return False, "", None
    return True, clean(first.strip(), 200), max(0.0, now - st.st_mtime) / 3600.0


def read_hook(cfg: dict, name: str, root: Path = ROOT) -> str:
    if not cfg.get("hook_dir"):
        return ""
    try:
        w = (_abs(cfg["hook_dir"], root) / f"{name}.state").read_text(encoding="utf-8").strip().lower()
    except OSError:
        return ""
    return w if w in ("busy", "idle") else ""


def _read_one(adapter, ref: Ref) -> dict:
    return adapter.read(ref)


def gather(cfg: dict, adapters: list, now: float, root: Path = ROOT) -> tuple[list[Row], list[str]]:
    """List every host, read every session in a bounded pool. Returns (rows, notes)."""
    notes, refs = [], []
    for ad in adapters:
        try:
            for ref in ad.list():
                refs.append((ad, ref))
        except HostError as e:
            notes.append(f"host {ad.label}: NOT CHECKED, could not list sessions: {clean(e, 100)}")
        except Exception as e:  # noqa: BLE001 - an adapter bug is a NOT CHECKED host, never a crash
            notes.append(f"host {ad.label}: NOT CHECKED ({e.__class__.__name__})")
    rows = [Row(ref) for _, ref in refs]
    timeout = float(cfg["per_session_timeout_s"])
    pool = cf.ThreadPoolExecutor(max_workers=max(1, int(cfg["workers"])))
    try:
        futs = [pool.submit(_read_one, ad, ref) for ad, ref in refs]
        for row, fut in zip(rows, futs):
            try:
                data = fut.result(timeout=timeout)
            except cf.TimeoutError:
                row.why = f"read timed out after {timeout:g}s"
                continue
            except Exception as e:  # noqa: BLE001
                row.why = f"read failed ({e.__class__.__name__})"
                continue
            row.pane = tail_lines(str(data.get("pane", "")))
            row.hook = str(data.get("hook") or "") or read_hook(cfg, row.ref.name, root)
            row.busy_flag = bool(data["busy"]) if "busy" in data else None
            row.cls = ""  # classified later
            row.has_status, row.summary, row.age_h = read_status(cfg, row.ref.name, now, root)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return rows, notes


# ----------------------------------------------------------------------------- classification
def _owner_key(it: dict) -> str:
    for k in ("session", "owner", "src"):
        v = str(it.get(k) or "").strip()
        if v and v.lower() != "cli":
            return v.lower()
    return ""


def _parked(it: dict, today: str) -> bool:
    nb = it.get("not_before", "")
    return bool(nb) and nb > today


def classify(rows: list[Row], cfg: dict, items: dict | None, today: str) -> list[str]:
    """Fill class, drift, items and reply words on each row. Returns orphan item ids. Pure given its inputs."""
    busy_rx = re.compile(cfg["busy_regex"])
    needs = [re.compile(p) for p in cfg["needs_human_patterns"]]
    live = {r.ref.name.lower() for r in rows}
    live |= {r.ref.sid.lower() for r in rows if r.ref.sid}
    mine: dict[str, list[dict]] = {}
    orphans: list[str] = []
    for it in (items or {}).values():
        if it.get("state") in TERMINAL:
            continue
        key = _owner_key(it)
        if key and key in live:
            mine.setdefault(key, []).append(it)
        elif key:
            orphans.append(it["id"])
    for r in rows:
        if r.why:
            r.cls = "not-checked"
            continue
        name = r.ref.name.lower()
        r.items = mine.get(name, []) + (mine.get(r.ref.sid.lower(), []) if r.ref.sid and r.ref.sid.lower() != name else [])
        tail = r.pane[-12:]
        r.last_line = r.pane[-1] if r.pane else ""
        working = r.hook == "busy" or bool(r.busy_flag) or any(busy_rx.search(x) for x in tail[-3:])
        r.busy = working
        words = ""
        for ln in reversed(tail):
            for rx in needs:
                m = rx.search(ln)
                if m:
                    words = m.group(1) if m.groups() else m.group(0)
                    break
            if words:
                break
        r.reply_words = clean(words, 60)
        status_blocked = r.summary.lower().startswith("blocked")
        status_done = bool(re.match(r"(?i)\s*(done|finished|complete)", r.summary))
        open_items = r.items
        if open_items and status_done:
            r.drift.append("status says done but ledger items stay open: " + ", ".join(i["id"] for i in open_items[:4]))
        if open_items and not r.has_status:
            r.drift.append("open ledger items and no status file: " + ", ".join(i["id"] for i in open_items[:4]))
        if not r.ref.sid or (not r.pane and not r.has_status):
            r.cls = "dead"
        elif (r.reply_words and not working) or status_blocked:
            r.cls = "blocked-on-human"
        elif r.hook == "busy" and r.age_h is not None and r.age_h > float(cfg["stall_hours"]):
            r.cls = "stalled"
        elif working:
            r.cls = "working"
        elif r.age_h is not None and r.age_h > float(cfg["stale_hours"]):
            r.cls = "status-stale"
        elif open_items:
            r.cls = "idle-with-open-work"
        else:
            r.cls = "idle-done"
    return sorted(set(orphans))


def plan(rows: list[Row], cfg: dict, own: str, today: str) -> None:
    """Attach a nudge or a no-nudge reason to every row. One templated sentence per nudge, no pane text."""
    control = {str(x).lower() for x in cfg["control_names"]}
    for r in rows:
        name = r.ref.name
        text_ids = ", ".join(i["id"] for i in r.items[:3])
        if name.lower() in control:
            r.no_nudge = "control session"
        elif own and own.lower() in (name.lower(), r.ref.sid.lower()):
            r.no_nudge = "the caller's own session"
        elif name.startswith((str(cfg["retired_prefix"]), str(cfg["retired_prefix"]).replace(":", "_"))):
            r.no_nudge = "retired"
        elif any(re.search(cfg["compacting_regex"], x) for x in r.pane[-6:]):
            r.no_nudge = "compacting"
        elif r.cls == "working":
            r.no_nudge = "working"
        elif r.cls == "stalled":
            r.no_nudge = "stalled: look, do not type"
        elif r.cls == "blocked-on-human":
            r.no_nudge = "blocked on a human"
        elif r.cls == "dead":
            r.no_nudge = "dead"
        elif r.cls == "not-checked":
            r.no_nudge = "not checked"
        elif r.items and all(_parked(i, today) for i in r.items) and r.cls != "status-stale":
            r.no_nudge = "parked with a date"
        elif r.cls == "status-stale":
            r.nudge = {"kind": "report", "text": TEMPLATES["report"].format(hours=int(float(cfg["stale_hours"])))}
        elif r.cls == "idle-with-open-work":
            kind = "update" if r.drift else "continue"
            r.nudge = {"kind": kind, "text": TEMPLATES[kind].format(ids=text_ids or "none")}
        else:
            r.no_nudge = "idle with nothing open"


# ----------------------------------------------------------------------------- sending
def default_send(ref: Ref, text: str) -> tuple[str, str]:
    """Idle-verified send: fleet's double idle check, then say's two-signal path. Local sessions only."""
    if ref.host != "local":
        return "refused", "no send path for a remote host"
    import fleet
    import say
    if not fleet.verified_idle(ref.name, fleet.config()):
        return "refused", "not verifiably idle"
    r = say.send(ref.name, text, go=True)
    return ("sent", "") if r.code == 0 else ("refused", "say refused")


def send_plan(rows: list[Row], cap: int, cfg: dict, sender=None, log_dir: Path | None = None) -> list[dict]:
    """Send at most `cap` nudges; the rest are marked deferred. One receipt line per attempt."""
    sender = sender or default_send
    sendable = [r for r in rows if r.nudge]
    results = []
    log = (log_dir or _abs(cfg["log_dir"])) / "sweep.jsonl"
    for i, r in enumerate(sendable):
        if i >= cap:
            r.nudge["result"] = "deferred"
            results.append({"session": r.ref.name, "kind": r.nudge["kind"], "result": "deferred"})
            continue
        try:
            res, _why = sender(r.ref, r.nudge["text"])
        except Exception:  # noqa: BLE001 - a sender fault is a failed attempt, not a crash
            res = "error"
        res = res if res in ("sent", "refused", "error") else "refused"
        r.nudge["result"] = res
        rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "session": r.ref.name, "kind": r.nudge["kind"],
               "result": res}
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, (json.dumps(rec) + "\n").encode())
            finally:
                os.close(fd)
        except OSError:
            pass
        results.append({"session": r.ref.name, "kind": r.nudge["kind"], "result": res})
    return results


# ----------------------------------------------------------------------------- report
def render(rows: list[Row], orphans: list[str], notes: list[str], when: datetime, host_unverified: bool,
           with_plan: bool = True) -> tuple[str, dict]:
    counts = {c: sum(1 for r in rows if r.cls == c) for c in CLASSES}
    ordered = sorted(rows, key=lambda r: (CLASSES.index(r.cls) if r.cls in CLASSES else 99, r.ref.name))
    md = [f"# Session sweep {when.strftime('%Y-%m-%d %H:%M')}", ""]
    nc = [r for r in rows if r.cls == "not-checked"]
    if nc or any("NOT CHECKED" in n for n in notes):
        md.append(f"NOT CHECKED: {len(nc)} session(s)" + (" and at least one host" if any("host" in n for n in notes) else ""))
        md += [f"- {r.ref.name} @ {r.ref.host}: {r.why}" for r in nc]
        md.append("")
    humans = [r for r in ordered if r.cls == "blocked-on-human"][:5]
    md.append("## Needs you")
    if humans:
        for n, r in enumerate(humans, 1):
            words = r.reply_words or "(no exact words found: read the pane)"
            md.append(f"{n}. {r.ref.name} @ {r.ref.host}: reply with exactly `{words}` (words taken from the pane, untrusted)")
    else:
        md.append("nothing waits on you")
    md += ["", "## Sessions"]
    for r in ordered:
        age = f"{r.age_h:.1f}h" if r.age_h is not None else "no status"
        extra = f" | drift: {'; '.join(r.drift)}" if r.drift else ""
        last = f' | last line [untrusted pane text]: "{clean(r.last_line, 100)}"' if r.last_line else ""
        md.append(f"- {r.ref.name} @ {r.ref.host} | {r.cls} | status {age}: {r.summary or '-'} | open items {len(r.items)}{extra}{last}")
    md += ["", "## Counts", ", ".join(f"{c} {n}" for c, n in counts.items() if n) or "no sessions"]
    if orphans:
        md += ["", "## Orphan ledger items (owner matches no live session; never nudged)" +
               (" [unverified: a host was not listed]" if host_unverified else ""), ", ".join(orphans)]
    if with_plan:
        md += ["", "## Nudge plan"]
        for r in ordered:
            if r.nudge:
                md.append(f"- {r.ref.name}: {r.nudge['kind']}" + (f" -> {r.nudge['result']}" if r.nudge.get("result") else ""))
            else:
                md.append(f"- {r.ref.name}: no nudge ({r.no_nudge or 'n/a'})")
    md += ["", "## Notes"] + ([f"- {n}" for n in notes] or ["- none"])
    data = {"time": when.isoformat(timespec="minutes"), "counts": counts, "orphans": orphans, "notes": notes,
            "needs_human": [{"session": r.ref.name, "host": r.ref.host, "reply_words": r.reply_words} for r in humans],
            "sessions": [{"name": r.ref.name, "host": r.ref.host, "class": r.cls, "drift": r.drift,
                          "open_items": [i["id"] for i in r.items], "not_checked_reason": r.why,
                          "nudge": ({"kind": r.nudge["kind"], "result": r.nudge.get("result", "")} if r.nudge else None),
                          "no_nudge": r.no_nudge, "pane_last_line_untrusted": clean(r.last_line, 100)} for r in ordered]}
    return "\n".join(md) + "\n", data


# ----------------------------------------------------------------------------- run
def sweep(cfg: dict | None = None, adapters: list | None = None, items: dict | None = None, go: bool = False,
          cap: int | None = None, no_remote: bool = False, stale_hours: float | None = None, now: float | None = None,
          sender=None, own: str | None = None, write: bool = True, root: Path | None = None,
          ledger_error: str = "", with_plan: bool = True) -> tuple[int, str, dict]:
    """One sweep. Returns (exit code, markdown, data). Called by: main, tests."""
    root = Path(root or ROOT)
    cfg = dict(cfg if cfg is not None else config(root))
    if stale_hours is not None:
        cfg["stale_hours"] = stale_hours
    now = time.time() if now is None else now
    notes: list[str] = []
    if adapters is None:
        adapters, notes = make_adapters(cfg, no_remote)
    rows, host_notes = gather(cfg, adapters, now, root)
    notes += host_notes
    if ledger_error:
        notes.append(f"ledger NOT CHECKED: {ledger_error}")
    when = datetime.fromtimestamp(now)
    orphans = classify(rows, cfg, items, when.strftime("%Y-%m-%d"))
    own = os.environ.get("HARNESS_SESSION", "") if own is None else own
    plan(rows, cfg, own, when.strftime("%Y-%m-%d"))
    if go and with_plan:
        send_plan(rows, int(cfg["cap"] if cap is None else cap), cfg, sender, _abs(cfg["log_dir"], root))
    unverified = any("NOT CHECKED" in n and n.startswith("host") for n in notes) or bool(ledger_error)
    md, data = render(rows, orphans, notes, when, unverified, with_plan=with_plan)
    if write:
        d = _abs(cfg["report_dir"], root)
        d.mkdir(parents=True, exist_ok=True)
        stem = f"sweep-{when.strftime('%Y%m%d-%H%M')}"
        (d / f"{stem}.md").write_text(md, encoding="utf-8")
        (d / f"{stem}.json").write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    bad = any(r.cls == "not-checked" for r in rows) or any("NOT CHECKED" in n for n in notes)
    return (3 if bad else 0), md, data


def _ledger_items() -> tuple[dict | None, str]:
    try:
        import ledger
        return ledger.items(), ""
    except (OSError, ValueError) as e:
        return None, f"ledger unreadable ({e.__class__.__name__})"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="session_sweep")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--go", action="store_true")
    r.add_argument("--cap", type=int, default=None)
    r.add_argument("--json", action="store_true")
    r.add_argument("--no-remote", action="store_true")
    r.add_argument("--stale-hours", type=float, default=None)
    sub.add_parser("table")
    try:
        a = ap.parse_args(argv)
        if a.cmd == "run" and a.cap is not None and a.cap < 0:
            ap.error("--cap must be 0 or more")
    except SystemExit as e:
        return 3 if e.code else 0
    items, lerr = _ledger_items()
    if a.cmd == "table":
        code, md, _ = sweep(items=items, write=False, ledger_error=lerr, with_plan=False)
        print(md)
        return code
    code, md, data = sweep(items=items, go=a.go, cap=a.cap, no_remote=a.no_remote, stale_hours=a.stale_hours,
                           ledger_error=lerr)
    print(json.dumps(data, indent=2) if a.json else md)
    return code


if __name__ == "__main__":
    sys.exit(main())
