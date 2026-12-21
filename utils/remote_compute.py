#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Remote compute: run agent sessions and jobs on any machine you can reach with ssh and tmux.

    remote_compute.py ls                                   sessions: name, kind, attached, idle min, command, last line
    remote_compute.py job NAME [--cwd DIR] -- ARGV...      detached tmux session job-NAME, log + EXIT line
    remote_compute.py status NAME                          running | done EXIT=<n> | missing
    remote_compute.py peek SESSION [LINES]                 last pane lines without attaching
    remote_compute.py start-chat [--sid S] [--strict] [first prompt words]
    remote_compute.py attach SESSION                       attach with the reconnect loop
    remote_compute.py stop SESSION                         kill the tmux session (the log stays)
    remote_compute.py bring-home SESSION [--dest DIR]      copy session files home, verify counts, never stops it
Exit 0 ok; 2 unknown or invalid name (also a job name already running); 3 bad arguments or a refusal;
255 ssh itself failed (nothing changed).

Rules: every remote command is one fixed string built from validated names and config paths and wrapped as
`bash -c '<string>'`; user text never reaches a shell. A job's argv travels as a NUL-delimited file on stdin and is
run by scripts/remote_compute.sh as positional parameters, so quotes, `$(x)` and newlines arrive unchanged. The first
chat prompt goes into a 0600 file on the host and the agent is told to read it. `attach` is `tmux attach`, never
`new -A`, so a session closed on purpose is not recreated. A job is reported done only from the EXIT file the host
wrote, never from "started". Sync copies only files matching config globs and never files named like keys, tokens or
env files (DENY below). Config: config/remote_compute.json (HARNESS_CONFIG_DIR overrides the directory).
The host is whatever ssh alias config names; nothing else is assumed. Extends utils/remote_tabs.py and
scripts/remote_tmux.sh (this tool is the generalized form: sessions and jobs in one place).
Called by: tests/test_remote_compute.py, utils/workspace_restore.py (remote reattach). Stdlib only.

---
type: code
kind: cli
purpose: Start, watch, attach and bring home agent sessions and jobs on a remote tmux host
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/remote]
called_by: [utils/workspace_restore.py, tests/test_remote_compute.py]
---
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argv_guard  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
ALIAS_RE = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
PATH_RE = re.compile(r"^(~/|/)[A-Za-z0-9_./@+-]*$")
SID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
# Files that never leave the control machine through sync (case-insensitive base-name patterns).
DENY = ("*token*", "*secret*", "*.pem", "*.key", "id_rsa*", "id_ed25519*", ".env", ".env.*", "*.env",
        "*credential*", "*.p12", "*.pfx", ".netrc", "*password*")
_DEFAULT = {
    "host": "remote-host", "work_dir": "~/work", "job_dir": "~/.agent-jobs",
    "host_script": "~/.remote-compute/remote_compute.sh", "prompt_dir": "~/.remote-compute/prompts",
    "name_regex": r"^[A-Za-z0-9._-]{1,48}$", "job_ttl_hours": 24, "idle_minutes": 2, "tmux_socket": "",
    "agent_cmd": ["kiro-cli", "chat"], "resume_flag": ["--resume", "{sid}"], "sync": [], "sync_root": "",
    "session_dir": "", "local_only_tools": ["browser", "desktop_notify", "local_keychain"],
    "bring_home_paths": ["~/.remote-compute/sessions/{session}"], "home_dir": "",
    "backoff": {"start_s": 2, "max_s": 60}, "max_unknown_retries": 0,
}
HOST_SCRIPT = ROOT / "scripts" / "remote_compute.sh"


class SshDown(Exception):
    """ssh itself failed (exit 255 or could not start). Nothing was changed."""


class Refused(Exception):
    """A rule stopped the action; the message says which."""


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "remote_compute.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def valid_name(cfg: dict, name: str) -> str:
    try:
        rx = re.compile(str(cfg.get("name_regex") or _DEFAULT["name_regex"]))
    except re.error:
        rx = re.compile(_DEFAULT["name_regex"])
    if not isinstance(name, str) or not rx.match(name) or name in (".", "..") or not NAME_SAFE.match(name):
        raise ValueError(f"bad name {name!r}: use [A-Za-z0-9._-], 1-48 characters")
    return name


NAME_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")  # the config regex may only narrow this, never widen it


def valid_path(p: str) -> str:
    if not isinstance(p, str) or not PATH_RE.match(p) or ".." in p.split("/"):
        raise ValueError(f"bad path {p!r}")
    return p


def rq(path: str) -> str:
    """Quote a validated remote path; a leading ~/ becomes "$HOME"/ so the remote shell expands it."""
    valid_path(path)
    if path.startswith("~/"):
        return '"$HOME"/' + shlex.quote(path[2:])
    return shlex.quote(path)


def denied(path: str) -> bool:
    base = Path(path).name.lower()
    return any(fnmatch.fnmatch(base, pat) for pat in DENY)


def _real_run(argv: list[str], input: str | None = None, timeout: float = 60):
    head = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10")
    ok = (len(argv) == len(head) + 2 and tuple(argv[:len(head)]) == head and ALIAS_RE.match(argv[-2])
          and not argv[-2].startswith("-"))
    if not ok:
        raise PermissionError("refused: not the fixed ssh shape")
    return argv_guard.run(argv, input=input, timeout=timeout, capture_output=True, text=True)


class Host:
    """One ssh alias. `run(argv, input=None, timeout=60)` returns an object with returncode, stdout."""

    def __init__(self, cfg: dict, run=None):
        alias = str(cfg["host"])
        if not ALIAS_RE.match(alias) or alias.startswith("-"):
            raise ValueError(f"bad host alias {alias!r}")
        self.alias, self.cfg = alias, cfg
        self.run = run or _real_run
        sock = str(cfg.get("tmux_socket") or "")
        self.sock = valid_path(sock) if sock else ""

    # -- plumbing
    def _tmux(self) -> str:
        return f"tmux -S {rq(self.sock)}" if self.sock else "tmux"

    def ssh(self, body: str, input: str | None = None, timeout: float = 60):
        remote = "bash -c " + shlex.quote(body)
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", self.alias, remote]
        try:
            r = self.run(argv, input=input, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as e:
            raise SshDown(e.__class__.__name__)
        if r.returncode == 255:
            raise SshDown("ssh exited 255")
        return r

    # -- reads
    def sessions(self) -> list[dict]:
        t = self._tmux()
        body = (f"now=$(date +%s); {t} list-sessions -F "
                "'#{session_name}|#{session_attached}|#{session_activity}|#{pane_current_command}' 2>/dev/null "
                "| while IFS='|' read -r n a t c; do echo \"S|$n|$a|$t|$c|$now\"; "
                f"l=$({t} capture-pane -p -t \"=$n:\" 2>/dev/null | grep -v '^[[:space:]]*$' | tail -n 1 "
                "| cut -c1-200); echo \"L|$n|$l\"; done; true")
        r = self.ssh(body)
        ttl = float(self.cfg.get("job_ttl_hours", 24)) * 3600
        out: dict[str, dict] = {}
        for ln in (r.stdout or "").splitlines():
            p = ln.split("|", 5)
            if p[0] == "S" and len(p) == 6 and NAME_SAFE.match(p[1]) and p[2].isdigit() and p[3].isdigit() \
                    and p[5].isdigit():
                idle = max(0, int(p[5]) - int(p[3])) // 60
                kind = "chat" if p[1].startswith("chat-") else "job" if p[1].startswith("job-") else "other"
                out[p[1]] = {"name": p[1], "kind": kind, "attached": p[2] != "0", "idle_min": idle,
                             "command": _clean(p[4]), "last": "",
                             "expired": idle * 60 > ttl}
            elif p[0] == "L" and len(p) >= 3 and p[1] in out:
                out[p[1]]["last"] = _clean("|".join(p[2:]))
        return list(out.values())

    def state(self, session: str) -> str:
        """alive | gone | unknown. A failed query is unknown, never gone."""
        valid_name(self.cfg, session)
        try:
            r = self.ssh(f"{self._tmux()} has-session -t {shlex.quote('=' + session)} 2>/dev/null "
                         "&& echo alive || echo gone", timeout=20)
        except SshDown:
            return "unknown"
        w = (r.stdout or "").strip()
        return w if r.returncode == 0 and w in ("alive", "gone") else "unknown"

    def job_status(self, name: str) -> str:
        valid_name(self.cfg, name)
        ef = rq(f"{self.cfg['job_dir']}/{name}.exit")
        body = (f"if [ -f {ef} ]; then echo \"done EXIT=$(tr -dc 0-9 < {ef})\"; "
                f"elif {self._tmux()} has-session -t {shlex.quote('=job-' + name)} 2>/dev/null; then echo running; "
                "else echo missing; fi")
        w = (self.ssh(body, timeout=30).stdout or "").strip()
        if w == "running" or re.fullmatch(r"done EXIT=\d{1,3}", w):
            return w
        return "missing"

    def peek(self, session: str, lines: int) -> str:
        valid_name(self.cfg, session)
        lines = max(1, min(int(lines), 2000))
        body = (f"{self._tmux()} capture-pane -p -t {shlex.quote('=' + session + ':')} -S -{lines} 2>/dev/null")
        if session.startswith("job-"):
            body += (f" || tail -n {lines} -- {rq(self.cfg['job_dir'] + '/' + session[4:] + '.log')} 2>/dev/null")
        r = self.ssh(body + " || true")
        return _clean(r.stdout or "", keep_nl=True)

    # -- writes
    def install_script(self) -> None:
        text = HOST_SCRIPT.read_text(encoding="utf-8")
        hs = self.cfg["host_script"]
        d = hs.rsplit("/", 1)[0] or "/"
        r = self.ssh(f"umask 077 && mkdir -p {rq(d)} && cat > {rq(hs)} && chmod 700 {rq(hs)}", input=text)
        if r.returncode != 0:
            raise RuntimeError("could not install the host script")

    def start_job(self, name: str, argv: list[str], cwd: str) -> int:
        valid_name(self.cfg, name)
        valid_path(cwd)
        if not argv or any("\x00" in a for a in argv):
            raise ValueError("job needs a non-empty argv without NUL bytes")
        self.install_script()
        jd = str(self.cfg["job_dir"])
        af = f"{jd}/{name}.argv"
        sock = self.sock or "-"
        body = (f"if {self._tmux()} has-session -t {shlex.quote('=job-' + name)} 2>/dev/null; then "
                f"echo RUNNING; exit 4; fi; umask 077; mkdir -p {rq(jd)} && cat > {rq(af)} && "
                f"bash {rq(self.cfg['host_script'])} start {rq(jd)} {rq(sock) if self.sock else '-'} "
                f"{shlex.quote(name)} {rq(cwd)}")
        r = self.ssh(body, input="".join(a + "\x00" for a in argv))
        return r.returncode

    def new_chat(self, name: str, cmd: list[str]) -> bool:
        valid_name(self.cfg, name)
        line = "cd " + rq(self.cfg["work_dir"]) + " && " + self._tmux() + " new-session -d -s " + \
            shlex.quote(name) + " -c " + rq(self.cfg["work_dir"]) + " " + shlex.quote(" ".join(shlex.quote(c) for c in cmd))
        return self.ssh(line).returncode == 0

    def write_prompt(self, name: str, text: str) -> bool:
        pd = self.cfg["prompt_dir"]
        r = self.ssh(f"umask 077; mkdir -p {rq(pd)} && cat > {rq(pd + '/' + name + '.txt')}", input=text)
        return r.returncode == 0

    def stop(self, session: str) -> bool:
        valid_name(self.cfg, session)
        return self.ssh(f"{self._tmux()} kill-session -t {shlex.quote('=' + session)}").returncode == 0

    def count_files(self, remote_dir: str) -> int:
        r = self.ssh(f"find {rq(remote_dir)} -type f 2>/dev/null | wc -l")
        try:
            return int((r.stdout or "0").strip())
        except ValueError:
            return -1

    def attach_argv(self, session: str) -> list[str]:
        valid_name(self.cfg, session)
        return ["ssh", "-t", self.alias, f"{self._tmux()} attach -t {shlex.quote('=' + session)}"]


def _clean(s: str, keep_nl: bool = False) -> str:
    """Pane text is data from another process: drop control characters."""
    keep = "\n" if keep_nl else ""
    return "".join(ch for ch in s if ch == keep and ch or (ch.isprintable() and ch != "\x7f")).rstrip()


# ----------------------------------------------------------------------------- sync and copy
def sync_files(cfg: dict, prompt: str = "") -> list[str]:
    """Relative paths (under sync_root) that a session may take to the host: globs plus files the prompt names.
    Denied names are dropped silently from the list and counted by the caller through denied_in()."""
    root = Path(cfg.get("sync_root") or ROOT).resolve()
    found: set[str] = set()
    for pat in cfg.get("sync") or []:
        for p in root.glob(str(pat)):
            if p.is_file() and not p.is_symlink():
                found.add(str(p.relative_to(root)))
    for tok in re.findall(r"[A-Za-z0-9_./@+-]+", prompt or ""):
        if ".." in tok.split("/") or tok.startswith("/"):
            continue
        p = root / tok
        if p.is_file() and not p.is_symlink() and root in p.resolve().parents:
            found.add(tok)
    return sorted(f for f in found if not denied(f))


def denied_in(cfg: dict, prompt: str = "") -> list[str]:
    root = Path(cfg.get("sync_root") or ROOT).resolve()
    names: set[str] = set()
    for pat in cfg.get("sync") or []:
        names.update(str(p.relative_to(root)) for p in root.glob(str(pat)) if p.is_file())
    for tok in re.findall(r"[A-Za-z0-9_./@+-]+", prompt or ""):
        if ".." not in tok.split("/") and not tok.startswith("/") and (root / tok).is_file():
            names.add(tok)
    return sorted(n for n in names if denied(n))


def _rsync_to(host: Host, files: list[str], src_root: Path) -> bool:
    if not files:
        return True
    dest = f"{host.alias}:{host.cfg['work_dir']}/"
    if not ALIAS_RE.match(host.alias) or not PATH_RE.match(str(host.cfg["work_dir"])):
        raise ValueError("bad sync destination")
    if shutil.which("rsync") is None:
        return False
    r = subprocess.run(["rsync", "-a", "--files-from=-", "--", str(src_root) + "/", dest],
                       input="\n".join(files) + "\n", text=True, capture_output=True, timeout=300)
    return r.returncode == 0


def _rsync_from(host: Host, remote_dir: str, local_dir: Path) -> bool:
    if not ALIAS_RE.match(host.alias) or not PATH_RE.match(remote_dir):
        raise ValueError("bad copy source")
    if shutil.which("rsync") is None:
        return False
    local_dir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["rsync", "-a", "--", f"{host.alias}:{remote_dir.rstrip('/')}/", str(local_dir) + "/"],
                       capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
    return r.returncode == 0


def _count_local(d: Path) -> int:
    return sum(1 for p in d.rglob("*") if p.is_file()) if d.is_dir() else 0


# ----------------------------------------------------------------------------- actions
def start_chat(host: Host, sid: str = "", words: str = "", strict: bool = False, warn=None, now=time.localtime,
               copy_to=None) -> str:
    warn = warn or (lambda m: print(f"remote_compute: warning: {m}", file=sys.stderr))
    cfg = host.cfg
    if sid and not SID_RE.match(sid):
        raise ValueError(f"bad session id {sid!r}")
    if sid:
        used = _tools_used(cfg, sid)
        if used is None:
            warn(f"no tool record for session {sid}; cannot check local-only tools")
            if strict:
                raise Refused("strict: tool usage unknown")
        else:
            hit = sorted(set(used) & set(cfg.get("local_only_tools") or []))
            if hit:
                msg = f"session {sid} used local-only tools: {', '.join(hit)}"
                if strict:
                    raise Refused(msg)
                warn(msg)
    name = f"chat-{sid[:8]}" if sid else f"chat-{time.strftime('%H%M%S', now())}"
    valid_name(cfg, name)
    if any(s["name"] == name for s in host.sessions()):
        raise ValueError(f"session {name!r} already exists")
    root = Path(cfg.get("sync_root") or ROOT).resolve()
    skipped = denied_in(cfg, words)
    if skipped:
        warn(f"sync skipped {len(skipped)} file(s) named like secrets")
    files = sync_files(cfg, words)
    if not (copy_to or _rsync_to)(host, files, root):
        raise RuntimeError("sync to the host failed")
    cmd = [str(x) for x in cfg.get("agent_cmd") or []]
    if not cmd:
        raise ValueError("config agent_cmd is empty")
    if sid:
        cmd += [str(x).replace("{sid}", sid) for x in cfg.get("resume_flag") or []]
    if words.strip():
        if not host.write_prompt(name, words):
            raise RuntimeError("could not write the first prompt on the host")
        cmd.append(f"Read {cfg['prompt_dir']}/{name}.txt and follow it.")
    if not host.new_chat(name, cmd):
        raise RuntimeError("could not create the tmux session on the host")
    return name


def _tools_used(cfg: dict, sid: str) -> list[str] | None:
    d = str(cfg.get("session_dir") or "")
    if not d:
        return None
    try:
        data = json.loads((Path(d) / f"{sid}.json").read_text(encoding="utf-8"))
        tools = data.get("tools") if isinstance(data, dict) else None
        return [str(t) for t in tools] if isinstance(tools, list) else None
    except (OSError, ValueError):
        return None


def bring_home(host: Host, session: str, dest: Path | None = None, copy_from=None, say=None) -> int:
    """Copy a session's files home and verify counts. Returns 0 only when it is safe to stop. Never stops it."""
    say = say or (lambda m: print(m))
    cfg = host.cfg
    valid_name(cfg, session)
    info = next((s for s in host.sessions() if s["name"] == session), None)
    if info is None:
        say(f"no session {session} on the host")
        return 2
    if info["attached"] or info["idle_min"] < float(cfg.get("idle_minutes", 2)):
        say(f"refused: {session} is working (attached or active in the last {cfg.get('idle_minutes', 2)} min)")
        return 3
    base = Path(dest) if dest else Path(cfg.get("home_dir") or ROOT / ".harness" / "remote_compute" / "home")
    base = base / session if dest is None else base
    copier = copy_from or _rsync_from
    for pattern in cfg.get("bring_home_paths") or []:
        rdir = str(pattern).replace("{session}", session)
        valid_path(rdir)
        want = host.count_files(rdir)
        sub = base / Path(rdir).name
        if want < 0 or not copier(host, rdir, sub):
            say(f"copy failed for {rdir}; do not stop {session}")
            return 3
        got = _count_local(sub)
        if got != want:
            say(f"count mismatch for {rdir}: host {want}, home {got}; do not stop {session}")
            return 3
        say(f"{rdir}: {got} files copied to {sub}")
    say(f"verified. It is safe to stop {session} (remote_compute.py stop {session}); this tool did not.")
    return 0


def _real_attach(argv: list[str]) -> int:
    if not (len(argv) == 4 and argv[:2] == ["ssh", "-t"] and ALIAS_RE.match(argv[2]) and not argv[2].startswith("-")):
        raise PermissionError("refused: not the fixed ssh attach shape")
    return subprocess.run(["ssh", "-t", argv[2], argv[3]]).returncode


def attach(host: Host, session: str, run_attach=None, wait=None, say=None, clock=time.monotonic) -> int:
    """Attach with the reconnect loop. gone stops; alive and unknown retry with capped exponential backoff."""
    valid_name(host.cfg, session)
    say = say or (lambda m: print(f"remote_compute: {m}", file=sys.stderr))
    run_attach = run_attach or _real_attach
    wait = wait or time.sleep
    if host.state(session) == "gone":
        say(f"no session {session} on the host; not creating one")
        return 2
    b = host.cfg.get("backoff") or {}
    start, cap = float(b.get("start_s", 2)), float(b.get("max_s", 60))
    delay, unknown, limit = start, 0, int(host.cfg.get("max_unknown_retries", 0) or 0)
    while True:
        t0 = clock()
        rc = run_attach(host.attach_argv(session))
        if rc == 0:
            return 0
        if clock() - t0 > 30:
            delay, unknown = start, 0
        st = host.state(session)
        if st == "gone":
            say(f"session {session} is gone on the host; not reconnecting")
            return 0
        if rc not in (255,) and rc >= 0 and st == "alive":
            say(f"attach failed (exit {rc}) while the session is alive; stopping")
            return rc
        if st == "unknown":
            unknown += 1
            if limit and unknown > limit:
                say(f"host unreachable after {limit} retries; giving up")
                return 255
        wait(delay)
        delay = min(delay * 2, cap)


# ----------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None, host: Host | None = None, out=None) -> int:
    import argparse
    pr = out or print
    args = list(sys.argv[1:] if argv is None else argv)
    job_argv: list[str] = []
    if args and args[0] == "job" and "--" in args:
        i = args.index("--")
        args, job_argv = args[:i], args[i + 1:]
    ap = argparse.ArgumentParser(prog="remote_compute")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ls")
    j = sub.add_parser("job")
    j.add_argument("name")
    j.add_argument("--cwd", default="")
    s = sub.add_parser("status")
    s.add_argument("name")
    p = sub.add_parser("peek")
    p.add_argument("session")
    p.add_argument("lines", nargs="?", type=int, default=40)
    c = sub.add_parser("start-chat")
    c.add_argument("--sid", default="")
    c.add_argument("--strict", action="store_true")
    c.add_argument("words", nargs="*")
    a = sub.add_parser("attach")
    a.add_argument("session")
    st = sub.add_parser("stop")
    st.add_argument("session")
    bh = sub.add_parser("bring-home")
    bh.add_argument("session")
    bh.add_argument("--dest", default="")
    try:
        a_ = ap.parse_args(args)
    except SystemExit as e:
        return 3 if e.code else 0
    cfg = config()
    try:
        host = host or Host(cfg)
        cfg = host.cfg
        if a_.cmd == "ls":
            for x in host.sessions():
                pr("\t".join([x["name"], x["kind"], "attached" if x["attached"] else "detached",
                              f"idle {x['idle_min']}m" + (" expired" if x["expired"] else ""),
                              x["command"], x["last"]]))
        elif a_.cmd == "job":
            if not job_argv:
                _err("job needs a command after --")
                return 3
            valid_name(cfg, a_.name)
            rc = host.start_job(a_.name, job_argv, a_.cwd or cfg["work_dir"])
            if rc == 4:
                _err(f"job {a_.name} is already running; refused")
                return 2
            if rc != 0:
                _err(f"could not start job {a_.name}")
                return 3
            pr(f"started job-{a_.name}")
        elif a_.cmd == "status":
            pr(host.job_status(a_.name))
        elif a_.cmd == "peek":
            pr(host.peek(a_.session, a_.lines))
        elif a_.cmd == "start-chat":
            try:
                pr(start_chat(host, a_.sid, " ".join(a_.words), a_.strict))
            except Refused as e:
                _err(f"refused: {e}")
                return 3
        elif a_.cmd == "attach":
            return attach(host, a_.session)
        elif a_.cmd == "stop":
            valid_name(cfg, a_.session)
            if host.state(a_.session) == "gone":
                _err(f"no session {a_.session}")
                return 2
            return 0 if host.stop(a_.session) else 3
        elif a_.cmd == "bring-home":
            return bring_home(host, a_.session, Path(a_.dest) if a_.dest else None)
    except ValueError as e:
        _err(str(e))
        return 2 if "bad name" in str(e) else 3
    except SshDown as e:
        _err(f"ssh to the host failed ({e}); nothing was changed")
        return 255
    except (RuntimeError, PermissionError) as e:
        _err(str(e))
        return 3
    return 0


def _err(msg: str) -> None:
    print(f"remote_compute: {msg}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
