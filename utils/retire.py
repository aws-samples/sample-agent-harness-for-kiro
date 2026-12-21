#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Retire ONE finished agent session (local tab or remote tmux) in a single checked chain.

  retire.py <target> [--go] [--wait MIN] [--proof PATH] [--unmark] [--compact]
Exit 0 retired or dry run; 2 refused (gates); 4 proof timed out (session left marked, not closed).

Chain: mark the session `RET: <name>` (reversible; --unmark and any refusal undo it) -> identify exactly
one target -> gates (not protected, not the caller's own, human silent for mid_conversation_min and the
last agent turn is not a question, no running job or subagent, files it wrote are committed; for remote
sessions "committed" is reported unknown, never guessed) -> handoff (every open ledger item naming the
session must be owned by someone else, parked, waiting on the human, or listed in the note
<proof_dir>/<name>.handoff.md) -> send a short snapshot brief through utils/say.py -> wait for the proof
file to exist and be non-empty -> close (re-resolving the session by its unique id immediately before; a
changed id aborts) -> record a ledger note and one JSON line in the retire log. --compact hands the
session to the context sweep instead of closing it. Nothing happens without --go; a dry run prints every
step. Unknown facts fail closed: if the port cannot say when the human last wrote, the gate refuses.

Ports (the OS-specific part) are an object with sessions(), own(), rename(), last_human_age(),
last_turn_is_question(), running(), files_committed(), send_snapshot(), current_sid(), close(), compact().
DefaultPorts reads per-session files in say's status_dir: <name>.status (idle|working|...), <name>.human
(mtime = last human message), <name>.turn (last agent turn text), <name>.cwd (a git work tree path); closes
through the operator's `close_cmd` argv (placeholders {id} {name}) else `tmux kill-session`; marks through
`mark_cmd` ({id} {name} {title}) when set. Tests use a fake.
Config: config/retire.json (HARNESS_CONFIG_DIR overrides the directory). `git status` runs only in a repo inside the
kit project root or a `repo_roots` entry; any other <name>.cwd path counts as "not provable" (the retire refuses).
Called by: tests/test_retire.py; proposed by utils/done_review.py. Stdlib only.

---
type: code
kind: cli
purpose: Retire one finished agent session with gates, handoff, snapshot proof, verified close and a record
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/retire]
---
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402
import ledger  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
PREFIX = "RET: "
_DEFAULT = {"protected": ["control"], "mid_conversation_min": 10, "proof_dir": "", "wait_min": 15,
            "close_cmd": [], "mark_cmd": [], "include_remote": False,
            "snapshot_brief_template": ("Retire snapshot for session {name}. Commit only the files you wrote. "
                                        "Write a brief summary naming this session; keep the reply within 20 lines covering what was achieved "
                                        "(with proof), what you learned, and requests still open. Put an identical copy in {proof}. "
                                        "Your open work is listed in {handoff}. Do not post or send anything.")}
SAFE_PATH = re.compile(r"^/[\w./-]+$")


@dataclass
class Sess:
    name: str
    sid: str
    kind: str = "local"  # local | remote


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "retire.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def repo_allowed(cwd: str, cfg: dict) -> bool:
    """True when cwd resolves (symlinks followed) to a directory inside the project root or an entry of
    cfg["repo_roots"] (absolute paths). Called by: DefaultPorts.files_committed."""
    if not cwd or "\x00" in cwd or not os.path.isabs(cwd):
        return False
    roots = [ROOT] + [Path(r) for r in cfg.get("repo_roots") or [] if isinstance(r, str) and os.path.isabs(r)]
    try:
        real = Path(cwd).resolve(strict=True)
        return real.is_dir() and any(real == r.resolve() or r.resolve() in real.parents for r in roots)
    except (OSError, RuntimeError):
        return False


def proof_dir(cfg: dict) -> Path:
    return Path(cfg.get("proof_dir") or ROOT / ".harness" / "retire")


def bare(name: str) -> str:
    return name[len(PREFIX):] if name.startswith(PREFIX) else name


def names_item(name: str, it: dict) -> bool:
    pat = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.IGNORECASE)
    return any(pat.search(str(it.get(k, ""))) for k in ("title", "xref", "source"))


# ----------------------------------------------------------------------------- default ports
class DefaultPorts:
    """File-convention ports over tmux. See the module docstring for the files read."""

    def __init__(self, cfg: dict):
        import say
        self.cfg, self.say = cfg, say
        self.scfg = say.config()
        self.adapter = say.make_adapter(self.scfg)

    def _status_dir(self) -> Path:
        d = Path(self.scfg["status_dir"])
        return d if d.is_absolute() else ROOT / d

    def _file(self, s: Sess, ext: str) -> Path:
        return self._status_dir() / f"{s.name}.{ext}"

    def sessions(self) -> list[Sess]:
        out = [Sess(x.name, x.sid, "local") for x in self.adapter.list()]
        if self.cfg.get("include_remote"):
            try:
                import remote_tabs
                h = remote_tabs.Host(remote_tabs.config())
                out += [Sess(n, n, "remote") for n, _ in h.ls()]
            except Exception:  # noqa: BLE001 - an unreachable host just adds no sessions
                pass
        return out

    def own(self) -> str:
        return os.environ.get(self.scfg.get("own_session_env") or "", "")

    def _run(self, key: str, s: Sess, title: str = "") -> bool | None:
        argv = [str(x) for x in self.cfg.get(key) or []]
        if not argv:
            return None
        argv = [x.replace("{id}", s.sid).replace("{name}", s.name).replace("{title}", title) for x in argv]
        try:
            return argv_guard.run(argv, capture_output=True, timeout=30,
                                  stdin=subprocess.DEVNULL).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def rename(self, s: Sess, title: str) -> bool | None:
        return self._run("mark_cmd", s, title)

    def last_human_age(self, s: Sess) -> float | None:
        try:
            return max(0.0, time.time() - self._file(s, "human").stat().st_mtime)
        except OSError:
            return None

    def last_turn_is_question(self, s: Sess) -> bool | None:
        try:
            t = self._file(s, "turn").read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return None
        return t.endswith("?")

    def running(self, s: Sess) -> bool | None:
        try:
            first = (self._file(s, "status").read_text().strip().splitlines() or [""])[0].strip().lower()
        except OSError:
            return None
        return first in ("working", "waiting-approval")

    def files_committed(self, s: Sess) -> bool | None:
        try:
            cwd = self._file(s, "cwd").read_text().strip()
            if not repo_allowed(cwd, self.cfg):
                return None  # not provable: never run git in a path the session chose
            r = subprocess.run(["git", "-C", cwd, "status", "--porcelain"], capture_output=True, text=True,
                               timeout=30, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            return None
        return None if r.returncode != 0 else r.stdout.strip() == ""

    def send_snapshot(self, s: Sess, text: str) -> bool:
        return self.say.send(s.name, text, go=True, cfg=self.scfg, adapter=self.adapter).code == 0

    def current_sid(self, s: Sess) -> str | None:
        hit = [x for x in self.sessions() if x.name == s.name and x.kind == s.kind]
        return hit[0].sid if len(hit) == 1 else None

    def close(self, s: Sess) -> bool:
        ran = self._run("close_cmd", s)
        if ran is not None:
            return ran
        if s.kind == "remote":
            try:
                import remote_tabs
                r = remote_tabs.Host(remote_tabs.config())._ssh(f"tmux kill-session -t '={remote_tabs.valid_name(s.name)}'")
                return r.returncode == 0
            except Exception:  # noqa: BLE001
                return False
        import fleet
        try:
            return fleet._tmux("kill-session", "-t", fleet._pane(s.name)).returncode == 0
        except Exception:  # noqa: BLE001
            return False

    def compact(self, s: Sess) -> bool:
        return self.say.send(s.name, "", go=True, slash="/compact", cfg=self.scfg, adapter=self.adapter).code == 0


# ----------------------------------------------------------------------------- the chain
def open_items_for(name: str) -> list[dict]:
    return [x for x in ledger.items().values() if x["state"] not in ledger.TERMINAL and names_item(name, x)]


def item_problem(it: dict, name: str, note_text: str) -> str:
    """'' when the item has a disposition, else why not."""
    if it["id"] in note_text:
        return ""
    if it.get("owner") and it["owner"].lower() != name.lower():
        return ""
    if ledger.parked(it) or it["kind"] == "parked" or it["state"] == "waiting-on-user":
        return ""
    return "no owner, not parked and not listed in the handoff note"


def retire(target: str, *, go: bool = False, wait_min: float | None = None, proof: str = "", unmark: bool = False,
           compact: bool = False, cfg: dict | None = None, ports=None, clock=time.time, sleep=time.sleep) -> tuple[int, list[str]]:
    cfg = cfg if cfg is not None else config()
    ports = ports or DefaultPorts(cfg)
    out: list[str] = []
    say = out.append
    t = bare(target).lower()
    pool = ports.sessions()
    hit = [s for s in pool if bare(s.name).lower() == t]
    if not hit and len(t) >= 4:
        hit = [s for s in pool if s.sid.lower().startswith(t)]
    if len(hit) != 1:
        return 2, [f"retire: refused: {len(hit)} sessions match {target!r}; need exactly one"
                   + (": " + ", ".join(s.name for s in hit) if hit else "")]
    s = hit[0]
    name = bare(s.name)
    marked = False

    def undo() -> None:
        nonlocal marked
        if marked:
            ports.rename(s, name)
            marked = False
            say(f"unmarked {name}")

    def refuse(why: str) -> tuple[int, list[str]]:
        undo()
        out.append(f"retire: refused: {why}")
        return 2, out

    if unmark:
        if not go:
            return 0, [f"DRY RUN: would restore the title of {name}"]
        ports.rename(s, name)
        return 0, [f"unmarked {name}"]
    pdir = proof_dir(cfg)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(clock()))
    proof_path = Path(proof) if proof else pdir / f"{name}-{stamp}.md"
    note_path = pdir / f"{name}.handoff.md"
    record_path = pdir / f"{name}.retire-handoff.md"
    for p in (proof_path, record_path):
        if not SAFE_PATH.match(str(p)):
            return 2, [f"retire: refused: path {p} has characters outside [\\w./-]"]
    steps = [f"0 mark {name} as '{PREFIX}{name}'", "1 identify target (exactly one)",
             "2 gates: protected, own session, human quiet, no running job, files committed",
             "3 handoff: open ledger items must be owned, parked or listed",
             f"4 send the snapshot brief through say; proof file {proof_path}",
             f"5 wait up to {wait_min if wait_min is not None else cfg['wait_min']} min for the proof",
             "6 compact instead of close" if compact else "6 re-verify the session id, then close",
             "7 record: ledger note and retire log line"]
    if not go:
        return 0, ["DRY RUN: nothing done. Chain for " + f"{name} ({s.kind}, id {s.sid}):"] + ["  " + x for x in steps]
    if ports.rename(s, PREFIX + name) is not False:
        marked = True
        say(f"marked {name}")
    # gates
    if name.lower() in [str(x).lower() for x in cfg.get("protected", [])]:
        return refuse(f"{name} is protected")
    own = str(ports.own() or "").lower()
    if own and own in (s.name.lower(), name.lower(), s.sid.lower()):
        return refuse("that is the caller's own session")
    age = ports.last_human_age(s)
    mid = float(cfg["mid_conversation_min"]) * 60
    if age is None:
        return refuse("cannot tell when the human last wrote (unknown): refusing")
    if age < mid:
        return refuse(f"the human wrote {age / 60:.0f} min ago (needs {cfg['mid_conversation_min']} min)")
    q = ports.last_turn_is_question(s)
    if q is None or q:
        return refuse("the last agent turn is a question to the human" if q else "last agent turn unknown: refusing")
    run = ports.running(s)
    if run is None or run:
        return refuse("a job or subagent is running" if run else "cannot tell whether a job is running: refusing")
    fc = ports.files_committed(s)
    if s.kind == "local" and fc is not True:
        return refuse("files the session wrote are not committed" if fc is False else "cannot verify files are committed: refusing")
    say("files committed: " + ("yes" if fc else "unknown (remote, not guessed)"))
    # handoff
    items = open_items_for(name)
    note_text = note_path.read_text(encoding="utf-8", errors="replace") if note_path.is_file() else ""
    bad = [(x["id"], item_problem(x, name, note_text)) for x in items]
    bad = [b for b in bad if b[1]]
    if bad:
        return refuse("open ledger items need a disposition: " + "; ".join(f"{i} ({w})" for i, w in bad)
                      + f". List their ids in {note_path} or give them an owner.")
    pdir.mkdir(parents=True, exist_ok=True)
    os.chmod(pdir, 0o700)
    lines = [f"# Handoff for {name}", ""] + [f"- {x['id']} [{x['state']}] {x['title'][:100]}"
                                              + (f" owner={x['owner']}" if x.get("owner") else "") for x in items]
    record_path.write_text("\n".join(lines) + "\n")
    os.chmod(record_path, 0o600)
    say(f"handoff written: {record_path} ({len(items)} open item(s))")
    # snapshot
    try:
        brief = str(cfg["snapshot_brief_template"]).format(name=name, proof=str(proof_path), handoff=str(record_path))
    except (KeyError, IndexError, ValueError):
        return refuse("snapshot_brief_template uses an unknown placeholder")
    if not ports.send_snapshot(s, brief):
        return refuse("the snapshot brief could not be delivered (session not idle?)")
    say("snapshot brief sent")
    # proof
    limit = float(wait_min if wait_min is not None else cfg["wait_min"]) * 60
    deadline = clock() + limit
    while True:
        try:
            if proof_path.is_file() and proof_path.stat().st_size > 0:
                break
        except OSError:
            pass
        if clock() >= deadline:
            out.append(f"retire: proof {proof_path} did not appear; {name} left marked and open")
            return 4, out
        sleep(2)
    say(f"proof found: {proof_path}")
    result = "compacted" if compact else "closed"
    if compact:
        if not ports.compact(s):
            return refuse("compact request failed")
    else:
        if ports.current_sid(s) != s.sid:
            out.append("retire: refused: the session id changed since the gates; nothing closed")
            return 2, out
        if not ports.close(s):
            out.append("retire: close failed; session left marked")
            return 2, out
    say(f"{result} {name}")
    for x in items:
        try:
            ledger.append(x["id"], "note", {"note": f"session {name} {result}; proof {proof_path}"[:300]}, actor="retire")
        except (OSError, ValueError):
            pass
    logp = pdir / "retire.log.jsonl"
    rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(clock())), "target": name, "host": s.kind,
           "proof": str(proof_path), "result": result}
    fd = os.open(logp, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, (json.dumps(rec) + "\n").encode())
    finally:
        os.close(fd)
    return 0, out


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="retire")
    ap.add_argument("target")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--wait", type=float, default=None)
    ap.add_argument("--proof", default="")
    ap.add_argument("--unmark", action="store_true")
    ap.add_argument("--compact", action="store_true")
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 3 if e.code else 0
    code, lines = retire(a.target, go=a.go, wait_min=a.wait, proof=a.proof, unmark=a.unmark, compact=a.compact)
    for ln in lines:
        print(ln, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
