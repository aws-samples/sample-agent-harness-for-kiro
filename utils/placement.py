#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Placement: decide where an agent session should run (local host or a roomy remote host).

Rules are data (RULES below); verdict() is deterministic and explains every reason.
  needs_tools - a session that used a tool in the local_only list must stay local
  size        - a big context prefers the roomy host
  pressure    - load per core -> green / amber / red (thresholds 0.8 and 1.5)

Usage:
  python3 utils/placement.py pressure [--json]
  python3 utils/placement.py verdict [--json] [--tools a,b] [--context-tokens N]
                                     [--remote-load F]   # remote load per core, if known
  python3 utils/placement.py verdict --role NAME [...]   a pinned role prints "local (pinned: ROLE)"
  python3 utils/placement.py pins                        pinned roles and the allowed remote twins
  python3 utils/placement.py move SESSION --to local|remote [--force --reason R --caller C]

Role pins (config/placement.json): a role in `pinned_local` always runs on the local host. The match is
on the leading token of the session name (case-insensitive, leading emoji and host markers ignored), so
`control` and `control#2` match and `controller` does not. A pin is checked before every other rule.
`twins` names the only allowed remote copy of a role (name = role + name_suffix, plus a stated reason).
pin_violations() returns the day-digest rule lines. A malformed config means no pins plus a warning.
Exit code 0 (move refused for a pinned role: 2; bad arguments: 3). Stdlib only.
Called by: utils/day_digest.py (pin_violations), docs (orchestration section), tests/test_orchestration.py, tests/test_placement_pins.py

---
type: code
kind: cli
purpose: Decide where an agent session runs, with named role pins that always stay on the local host
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/placement]
---
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]+")
_MARKER_RE = re.compile(r"^(?:\[[^\]]{0,24}\]|\([^)]{0,24}\)|@[\w.-]{1,24}\s)")
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")

RULES = {
    "needs_tools": {"local_only": ["browser", "desktop_notify", "local_keychain"]},
    "size": {"big_context_tokens": 150000},
    "pressure": {"amber": 0.8, "red": 1.5},
}


def classify(load_per_core: float, rules: dict = RULES) -> str:
    """Map load per core to green/amber/red."""
    p = rules["pressure"]
    if load_per_core >= p["red"]:
        return "red"
    if load_per_core >= p["amber"]:
        return "amber"
    return "green"


def pressure(load: float | None = None, cores: int | None = None) -> dict:
    """Pressure of this host. Reads os.getloadavg()/os.cpu_count() unless given."""
    if load is None:
        try:
            load = os.getloadavg()[0]
        except (OSError, AttributeError):
            load = None
    cores = cores or os.cpu_count() or 1
    if load is None or not math.isfinite(load) or load < 0:
        return {"load": None, "cores": cores, "per_core": None, "level": "unknown"}
    lpc = round(load / cores, 3)
    return {"load": round(load, 2), "cores": cores, "per_core": lpc, "level": classify(lpc)}


def verdict(evidence: dict, pressure_local: str, pressure_remote: str, rules: dict = RULES) -> dict:
    """evidence: {tools: [...], context_tokens: int}. Returns {'where': 'local'|'remote', 'why': [...]}."""
    why: list[str] = []
    tools = {str(t).strip().lower() for t in (evidence.get("tools") or [])}
    pinned = sorted(tools & {str(t).lower() for t in rules["needs_tools"]["local_only"]})
    if pinned:
        return {"where": "local", "why": [f"needs_tools: used local-only tool(s) {', '.join(pinned)}"]}
    where = "local"
    tokens = int(evidence.get("context_tokens") or 0)
    if tokens >= rules["size"]["big_context_tokens"]:
        where = "remote"
        why.append(f"size: context {tokens} tokens >= {rules['size']['big_context_tokens']}, prefers the roomy host")
    if pressure_local not in ("green", "amber", "red"):
        why.append("pressure: local load unknown (could not be read), not claiming green")
    unknown = pressure_remote not in ("green", "amber", "red")  # never counts as green
    if unknown:
        if where == "remote":
            where = "local"
            why.append("pressure: remote load unknown, not moving work there for size")
        if pressure_local == "red":
            where = "remote"
            why.append("pressure: local is red and remote load is unknown; remote is the only other host, moving anyway (check it first)")
        elif pressure_local == "amber":
            why.append("pressure: local amber but remote load unknown, staying local")
    elif pressure_remote == "red":
        if where == "remote":
            why.append("pressure: remote is red, staying local despite size")
        else:
            why.append("pressure: remote is red")
        where = "local"
    elif pressure_local == "red" and where == "local":
        where = "remote"
        why.append("pressure: local is red, remote is not")
    elif pressure_local == "amber" and pressure_remote == "green" and where == "local":
        where = "remote"
        why.append("pressure: local amber, remote green")
    if not why:
        why.append("no rule fired: default local")
    return {"where": where, "why": why}


# ---- role pins ------------------------------------------------------------
def load_pins(path: Path | None = None) -> dict:
    """Read config/placement.json -> {'pinned_local': [...lowercase], 'twins': {role: {...}}}.

    Missing file: no pins, silently. Malformed content: no pins and a warning on stderr."""
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    path = path or d / "placement.json"
    empty = {"pinned_local": [], "twins": {}}
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return empty
    try:
        cfg = json.loads(raw)
        pins = cfg["pinned_local"]
        twins = cfg.get("twins", {})
        if not isinstance(pins, list) or not isinstance(twins, dict):
            raise ValueError("pinned_local must be a list and twins an object")
        return {"pinned_local": [str(p).strip().lower() for p in pins if str(p).strip()],
                "twins": {str(k).lower(): v for k, v in twins.items() if isinstance(v, dict)}}
    except (ValueError, KeyError, TypeError) as e:
        print(f"WARNING: placement config {path} unusable ({type(e).__name__}: {e}); no role pins", file=sys.stderr)
        return empty


def normalize_name(name: str) -> str:
    """Strip leading emoji, punctuation, spaces and host markers ([host], (host), @host ), keep the rest."""
    s = str(name or "")
    for _ in range(6):
        t = s.lstrip()
        while t and not (t[0].isascii() and (t[0].isalnum() or t[0] in "[(@")):
            t = t[1:].lstrip()
        m = _MARKER_RE.match(t)
        if not m:
            return t
        s = t[m.end():]
    return s.lstrip()


def role_token(name: str) -> str:
    """Leading token of the normalized name, lowercase ('Control#2' -> 'control')."""
    m = _TOKEN_RE.match(normalize_name(name))
    return m.group(0).lower() if m else ""


def pinned_role(name: str, pins: dict) -> str | None:
    tok = role_token(name)
    return tok if tok and tok in pins["pinned_local"] else None


def twin_ok(name: str, reason: str | None, pins: dict) -> str | None:
    """Return the role if `name` is that role's allowed remote twin (exact name, a reason, not itself pinned)."""
    norm = normalize_name(name).strip().lower()
    if not str(reason or "").strip() or pinned_role(name, pins):
        return None
    for role, tw in pins["twins"].items():
        suffix = str(tw.get("name_suffix", "")).lower()
        if suffix and norm == role + suffix and (tw.get("reason_required", True) in (True, None) or reason):
            return role
    return None


def role_verdict(role: str, evidence: dict, pressure_local: str, pressure_remote: str,
                 pins: dict | None = None, rules: dict = RULES) -> dict:
    """Pin first; an unpinned role gets exactly the existing verdict()."""
    pins = pins if pins is not None else load_pins()
    r = pinned_role(role, pins)
    if r:
        return {"where": "local", "why": [f"pinned: role {r} always runs on the local host"], "pinned": r}
    return verdict(evidence, pressure_local, pressure_remote, rules)


def _clean(s) -> str:
    return _CTRL_RE.sub("?", str(s))[:60]


def _force_log_path() -> Path:
    return ROOT / ".harness" / "placement" / "forced.jsonl"


def forced_sessions() -> dict:
    """name -> {caller, reason} for pinned sessions moved remote with --force and not moved back since."""
    out: dict = {}
    try:
        lines = _force_log_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for ln in lines:
        try:
            e = json.loads(ln)
            k = str(e["session"]).lower()
        except (ValueError, KeyError, TypeError):
            continue
        if e.get("to") == "remote":
            out[k] = e
        else:
            out.pop(k, None)
    return out


def pin_violations(running: list[dict], pins: dict | None = None) -> list[str]:
    """Rule lines for the day digest. running: [{name, host: 'local'|'remote', reason?}]. Each line ends with the move-back command."""
    pins = pins if pins is not None else load_pins()
    forced = forced_sessions()
    lines: list[str] = []
    seen: dict[str, list[str]] = {}
    for s in running or []:
        name = str(s.get("name", ""))
        role = pinned_role(name, pins)
        if not role:
            continue
        seen.setdefault(role, []).append(name)
        if str(s.get("host", "local")).lower() == "remote":
            back = f"python3 utils/placement.py move {_clean(name)!r} --to local"
            note = ""
            f = forced.get(name.lower())
            if f:
                note = f" (forced by {_clean(f.get('caller', '?'))}: {_clean(f.get('reason', ''))})"
            lines.append(f"RULE: pinned role {role} is running remotely as {_clean(name)!r} without an allowed twin name{note}. Move it back: {back}")
    for s in running or []:
        name = str(s.get("name", ""))
        if str(s.get("host", "local")).lower() == "remote" and not pinned_role(name, pins):
            role = next((r for r, tw in pins["twins"].items()
                         if normalize_name(name).strip().lower() == r + str(tw.get("name_suffix", "")).lower()), None)
            if role and r_ok(role, pins) and not twin_ok(name, s.get("reason"), pins):
                back = f"python3 utils/placement.py move {_clean(name)!r} --to local"
                lines.append(f"RULE: remote twin {_clean(name)!r} of pinned role {role} has no stated reason. Move it back: {back}")
    for role, names in seen.items():
        if len(names) > 1:
            lines.append(f"RULE: {len(names)} sessions of pinned role {role} are running ({', '.join(_clean(n) for n in names)}). "
                         f"Move the extra one back or close it: python3 utils/placement.py move {_clean(names[-1])!r} --to local")
    return lines


def r_ok(role: str, pins: dict) -> bool:
    return role in pins["pinned_local"]


def check_move(session: str, to: str, force: bool, reason: str, caller: str, pins: dict | None = None) -> tuple[int, str]:
    """The move tool's guard: a pinned role may not go remote unless forced (logged). Does not move anything itself."""
    pins = pins if pins is not None else load_pins()
    role = pinned_role(session, pins)
    if to == "remote" and role:
        if not force:
            return 2, f"refused: role is pinned local ({role}); --force --reason TEXT overrides and is logged"
        if not reason.strip():
            return 2, "refused: --force needs --reason"
    if to == "remote" and role and force:
        p = _force_log_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": int(time.time()), "session": session, "to": "remote", "role": role, "caller": caller, "reason": reason}
        fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, (json.dumps(entry) + "\n").encode())
        finally:
            os.close(fd)
        return 0, f"allowed (forced, logged): {session} may go remote"
    if to == "local":
        p = _force_log_path()
        if p.exists():
            fd = os.open(p, os.O_WRONLY | os.O_APPEND, 0o600)
            try:
                os.write(fd, (json.dumps({"ts": int(time.time()), "session": session, "to": "local", "caller": caller}) + "\n").encode())
            finally:
                os.close(fd)
    return 0, f"allowed: {session} may go {to}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["pressure", "verdict", "pins", "move"])
    ap.add_argument("session", nargs="?", default=None)
    ap.add_argument("--role", default=None)
    ap.add_argument("--running", default=None, help="pins: JSON list of {name, host, reason?} to check for violations")
    ap.add_argument("--to", choices=["local", "remote"], default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--reason", default="")
    ap.add_argument("--caller", default=os.environ.get("USER", "unknown"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tools", default="")
    ap.add_argument("--context-tokens", type=int, default=0)
    ap.add_argument("--remote-load", type=float, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "pins":
        pins = load_pins()
        if a.running is not None:
            try:
                running = json.loads(a.running)
                if not isinstance(running, list):
                    raise ValueError("not a list")
            except ValueError as e:
                print(f"bad --running JSON: {e}", file=sys.stderr)
                return 3
            lines = pin_violations([r for r in running if isinstance(r, dict)], pins)
            print("\n".join(lines))
            return 0
        print(json.dumps(pins, indent=2) if a.json else
              f"pinned: {', '.join(pins['pinned_local']) or '(none)'}\ntwins: "
              + (", ".join(f"{r}{t.get('name_suffix', '')}" for r, t in pins["twins"].items()) or "(none)"))
        return 0
    if a.cmd == "move":
        if not a.session or not a.to:
            print("usage: placement.py move SESSION --to local|remote [--force --reason R]", file=sys.stderr)
            return 3
        code, msg = check_move(a.session, a.to, a.force, a.reason, a.caller)
        print(msg, file=sys.stderr if code else sys.stdout)
        return code
    local = pressure()
    if a.cmd == "pressure":
        out = local
    else:
        rl = a.remote_load
        remote = classify(rl) if rl is not None and math.isfinite(rl) and rl >= 0 else "unknown"
        ev = {"tools": [t for t in a.tools.split(",") if t], "context_tokens": a.context_tokens}
        out = role_verdict(a.role, ev, local["level"], remote) if a.role else verdict(ev, local["level"], remote)
        if out.get("pinned"):
            print(json.dumps(out, indent=2) if a.json else f"local (pinned: {out['pinned']})")
            return 0
        out["pressure_local"], out["pressure_remote"] = local["level"], remote
    print(json.dumps(out, indent=2) if a.json else " ".join(f"{k}={v}" for k, v in out.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
