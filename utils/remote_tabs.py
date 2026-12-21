#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Remote tabs: agent sessions that live in tmux on another machine, one local terminal tab each.

Remote sessions survive laptop sleep, but the local window dies. This tool starts, lists, reattaches
and self-heal-attaches them. The terminal app is an adapter: `inline` (default) just runs ssh in the
current terminal; `example-terminal` drives a macOS terminal app and is OFF unless config selects it.

  remote_tabs.py ls                                     sessions on the host: name, attached|detached
  remote_tabs.py launch [--name N] [first prompt words] new session <prefix>-<HHMMSS>, attaches this tab
  remote_tabs.py attach NAME                            attach with the reconnect loop
  remote_tabs.py reattach [--all|NAME...] [--go]        one new tab per detached session (dry run default)
  remote_tabs.py status                                 one line: N detached, N dead tabs
Exit 0; 2 unknown session; 3 bad arguments.

Rules: names match ^[A-Za-z0-9._-]{1,48}$. The first-prompt text is piped to a 0600 file on the host and
the agent is told to read it; it never appears on a command line. `attach` uses `tmux attach`, never
`new -A`, so a session that was closed on purpose is never recreated. On a drop (ssh exit 255 or a killed
client) the host is asked whether the session is alive, gone or unknown (the query itself failed). alive:
retry after capped exponential backoff. gone: stop and say so. unknown: retry too, the host may simply be
unreachable. All subprocess calls are list-form with literal programs; the remote command is one fixed
string built from validated names; the adapter command is operator config, never derived from session text.

Config: config/remote_tabs.json (HARNESS_CONFIG_DIR overrides the directory). State (which tabs this tool
opened) lives under REMOTE_TABS_DIR or HARNESS_HOME/.harness/remote_tabs.
Extends scripts/remote_tmux.sh (jobs); this tool is for interactive agent sessions.
Called by: tests/test_remote_tabs.py. Stdlib only.

---
type: code
kind: cli
purpose: Start, list, reattach and self-heal-attach agent sessions in remote tmux with one local tab each
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/remote]
---
"""
from __future__ import annotations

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
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")
ALIAS_RE = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
PATH_RE = re.compile(r"^/[\w./-]+$")
_DEFAULT = {"host_alias": "remote-host", "session_prefix": "agent", "agent_cmd": ["kiro-cli", "chat"],
            "tab_adapter": "inline", "title_cmd_template": [], "backoff": {"start_s": 2, "max_s": 60},
            "max_unknown_retries": 0}
PROMPT_DIR = "~/.remote-tabs/prompts"


class Unreachable(Exception):
    """The host could not be queried."""


def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "remote_tabs.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def valid_name(name: str) -> str:
    if not isinstance(name, str) or not NAME_RE.match(name) or name in (".", ".."):
        raise ValueError(f"bad session name {name!r}: use [A-Za-z0-9._-], 1-48 characters")
    return name


def _ssh_shape_ok(argv, head: tuple[str, ...]) -> bool:
    """Exact allowlist for a spawn: the literal program ssh, the fixed head, then the host alias and one remote string."""
    return (isinstance(argv, (list, tuple)) and len(argv) == len(head) + 2 and tuple(argv[:len(head)]) == head
            and all(isinstance(a, str) and "\x00" not in a for a in argv) and bool(ALIAS_RE.match(argv[-2]))
            and not argv[-2].startswith("-"))


_SSH_QUERY_HEAD = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10")


def _real_run(argv: list[str], input: str | None = None, timeout: float = 30):
    if not _ssh_shape_ok(argv, _SSH_QUERY_HEAD):
        raise PermissionError("refused: not the fixed ssh query shape")
    return subprocess.run(["ssh", *argv[1:]], input=input, capture_output=True, text=True, timeout=timeout,
                          stdin=None if input is not None else subprocess.DEVNULL)


# ----------------------------------------------------------------------------- the host
class Host:
    """ssh to one alias. `run(argv, input=None, timeout=30)` returns an object with returncode and stdout."""

    def __init__(self, cfg: dict, run=None):
        alias = str(cfg["host_alias"])
        if not ALIAS_RE.match(alias) or alias.startswith("-"):
            raise ValueError(f"bad host alias {alias!r}")
        self.alias, self.cfg = alias, cfg
        self.run = run or _real_run

    def _ssh(self, remote: str, input: str | None = None, timeout: float = 30):
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", self.alias, remote]
        try:
            return self.run(argv, input=input, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as e:
            raise Unreachable(str(e))

    def ls(self) -> list[tuple[str, bool]]:
        r = self._ssh("tmux list-sessions -F '#{session_name} #{session_attached}'")
        if r.returncode == 255:
            raise Unreachable("ssh failed")
        out = []
        for ln in (r.stdout or "").splitlines():
            parts = ln.split()
            if len(parts) == 2 and NAME_RE.match(parts[0]) and not parts[0].startswith("job-"):
                out.append((parts[0], parts[1] != "0"))
        return out

    def state(self, name: str) -> str:
        """alive | gone | unknown. A failed query is unknown, never gone."""
        valid_name(name)
        try:
            r = self._ssh(f"tmux has-session -t '={name}' 2>/dev/null && echo alive || echo gone", timeout=20)
        except Unreachable:
            return "unknown"
        word = (r.stdout or "").strip()
        if r.returncode == 0 and word in ("alive", "gone"):
            return word
        return "unknown"

    def write_prompt(self, name: str, text: str) -> bool:
        valid_name(name)
        r = self._ssh(f"umask 077; mkdir -p {PROMPT_DIR} && cat > {PROMPT_DIR}/{name}.txt", input=text)
        return r.returncode == 0

    def new_session(self, name: str, with_prompt: bool) -> bool:
        valid_name(name)
        argv = [str(x) for x in self.cfg.get("agent_cmd") or []]
        if not argv:
            raise ValueError("config agent_cmd is empty")
        if with_prompt:
            argv.append(f"Read {PROMPT_DIR}/{name}.txt and follow it.")
        cmd = f"tmux new-session -d -s '{name}' " + " ".join(shlex.quote(a) for a in argv)
        return self._ssh(cmd).returncode == 0

    def rename_window(self, name: str) -> bool:
        valid_name(name)
        return self._ssh(f"tmux rename-window -t '={name}:' '{name}'").returncode == 0

    def attach_argv(self, name: str) -> list[str]:
        valid_name(name)
        return ["ssh", "-t", self.alias, f"tmux attach -t '={name}'"]


# ----------------------------------------------------------------------------- tab adapters
class InlineAdapter:
    """Default: no separate tab. Attach runs in the current terminal."""
    name = "inline"

    def __init__(self, cfg: dict):
        self.cfg = cfg

    def set_title(self, title: str) -> bool:
        argv = [str(x).replace("{title}", title) for x in self.cfg.get("title_cmd_template") or []]
        if argv:
            try:
                return argv_guard.run(argv, capture_output=True, timeout=10, stdin=subprocess.DEVNULL).returncode == 0
            except (OSError, subprocess.SubprocessError):
                return False
        if sys.stdout.isatty():
            sys.stdout.write(f"\033]0;{title}\007")
            sys.stdout.flush()
        return True

    def open_tab(self, name: str) -> bool:
        return False

    def close_tab(self, name: str) -> bool:
        return False


class ExampleTerminalAdapter(InlineAdapter):
    """Example only, off by default: opens a tab in a macOS terminal app through osascript."""
    name = "example-terminal"

    def open_tab(self, name: str) -> bool:
        valid_name(name)
        script = str(Path(__file__).resolve())
        if not PATH_RE.match(script) or not PATH_RE.match(sys.executable):
            return False
        shell_cmd = f"{shlex.quote(sys.executable)} {shlex.quote(script)} attach {shlex.quote(name)}"
        esc = shell_cmd.replace("\\", "\\\\").replace('"', '\\"')
        try:
            return subprocess.run(["osascript", "-e", f'tell application "Terminal" to do script "{esc}"'],
                                  capture_output=True, timeout=20, stdin=subprocess.DEVNULL).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False


def get_adapter(cfg: dict, warn=None):
    """The configured adapter, or the inline one with a warning when it is unknown or unusable."""
    warn = warn or (lambda m: print(f"remote_tabs: warning: {m}", file=sys.stderr))
    kind = str(cfg.get("tab_adapter", "inline"))
    if kind == "inline":
        return InlineAdapter(cfg)
    if kind == "example-terminal":
        if shutil.which("osascript"):
            return ExampleTerminalAdapter(cfg)
        warn("tab adapter 'example-terminal' needs osascript, which is missing; using inline")
        return InlineAdapter(cfg)
    warn(f"unknown tab adapter {kind!r}; using inline")
    return InlineAdapter(cfg)


# ----------------------------------------------------------------------------- tab registry
def _reg_path() -> Path:
    return Path(os.environ.get("REMOTE_TABS_DIR") or ROOT / ".harness" / "remote_tabs") / "tabs.json"


def reg_load() -> dict:
    try:
        d = json.loads(_reg_path().read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def reg_save(d: dict) -> None:
    p = _reg_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(p.parent, 0o700)
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(json.dumps(d))
    os.replace(tmp, p)


# ----------------------------------------------------------------------------- actions
def launch(cfg: dict, host: Host, words: str = "", name: str | None = None, clock=time.localtime,
           warn=None) -> str:
    """Create a session and return its name. Names are unique against the host and this tool's own history."""
    warn = warn or (lambda m: print(f"remote_tabs: warning: {m}", file=sys.stderr))
    taken = {n for n, _ in host.ls()} | set(reg_load())
    if name:
        valid_name(name)
        if name in taken:
            raise ValueError(f"session {name!r} already exists")
    else:
        prefix = str(cfg["session_prefix"])
        base = valid_name(f"{prefix}-{time.strftime('%H%M%S', clock())}")
        name, k = base, 1
        while name in taken:
            k += 1
            name = valid_name(f"{base}-{k}")
    if words.strip() and not host.write_prompt(name, words):
        raise RuntimeError("could not write the first prompt on the host")
    if not host.new_session(name, bool(words.strip())):
        raise RuntimeError("could not create the tmux session on the host")
    if not host.rename_window(name):
        warn("could not rename the tmux window")
    reg = reg_load()
    reg[name] = int(time.time())
    reg_save(reg)
    return name


def _default_wait(delay: float, sleep=time.sleep, out=None) -> None:
    out = out or (lambda s: print(s, end="", flush=True))
    n = int(delay)
    for left in range(n, 0, -1):
        out(f"\rremote_tabs: connection dropped, retrying in {left}s   ")
        sleep(1)
    out("\r" + " " * 60 + "\r")


def _real_attach(argv: list[str]) -> int:
    """Run the interactive attach: only the fixed `ssh -t ALIAS REMOTE` shape from Host.attach_argv."""
    if not _ssh_shape_ok(argv, ("ssh", "-t")):
        raise PermissionError("refused: not the fixed ssh attach shape")
    return subprocess.run(["ssh", *argv[1:]]).returncode


def attach(name: str, cfg: dict, host: Host, run_attach=None, wait=None, say=None, clock=time.monotonic,
           adapter=None) -> int:
    """Attach with the reconnect loop. Returns the exit code. Called by: main, the example adapter."""
    valid_name(name)
    say = say or (lambda m: print(f"remote_tabs: {m}", file=sys.stderr))
    run_attach = run_attach or _real_attach
    wait = wait or _default_wait
    first = host.state(name)
    if first == "gone":
        say(f"no session {name} on the host")
        return 2
    try:
        (adapter or get_adapter(cfg, say)).set_title(name)
    except Exception as e:  # noqa: BLE001 - title problems are warnings
        say(f"warning: could not set the tab title ({e.__class__.__name__})")
    b = cfg.get("backoff") or {}
    start, cap = float(b.get("start_s", 2)), float(b.get("max_s", 60))
    delay, unknown, limit = start, 0, int(cfg.get("max_unknown_retries", 0) or 0)
    while True:
        t0 = clock()
        rc = run_attach(host.attach_argv(name))
        if rc == 0:
            return 0
        if clock() - t0 > 30:
            delay, unknown = start, 0
        dropped = rc == 255 or rc < 0
        st = host.state(name)
        if st == "gone":
            say(f"session {name} is gone on the host; not reconnecting")
            return 0
        if not dropped and st == "alive":
            say(f"attach failed (exit {rc}) while the session is alive; stopping")
            return rc
        if st == "unknown":
            unknown += 1
            if limit and unknown > limit:
                say(f"host unreachable after {limit} retries; giving up")
                return 1
        wait(delay)
        delay = min(delay * 2, cap)


def classify(host: Host, reg: dict) -> tuple[list[str], list[str], list[str]]:
    """(all sessions, detached, dead tab names). Raises Unreachable."""
    sessions = host.ls()
    names = [n for n, _ in sessions]
    detached = [n for n, att in sessions if not att]
    dead = sorted(n for n in reg if n not in names)
    return names, detached, dead


def main(argv: list[str] | None = None, host: Host | None = None, adapter=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="remote_tabs")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ls")
    sub.add_parser("status")
    la = sub.add_parser("launch")
    la.add_argument("--name", default="")
    la.add_argument("words", nargs="*")
    at = sub.add_parser("attach")
    at.add_argument("name")
    ra = sub.add_parser("reattach")
    ra.add_argument("--all", action="store_true")
    ra.add_argument("--go", action="store_true")
    ra.add_argument("names", nargs="*")
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 3 if e.code else 0
    cfg = config()
    try:
        host = host or Host(cfg)
        if a.cmd == "ls":
            for n, att in host.ls():
                print(f"{n}\t{'attached' if att else 'detached'}")
        elif a.cmd == "launch":
            name = launch(cfg, host, " ".join(a.words), a.name or None)
            print(name)
            return attach(name, cfg, host, adapter=adapter)
        elif a.cmd == "attach":
            return attach(a.name, cfg, host, adapter=adapter)
        elif a.cmd == "status":
            _, det, dead = classify(host, reg_load())
            print(f"{len(det)} detached, {len(dead)} dead tabs")
        elif a.cmd == "reattach":
            names, det, dead = classify(host, reg_load())
            for n in a.names:
                valid_name(n)
                if n not in names:
                    print(f"remote_tabs: unknown session {n}", file=sys.stderr)
                    return 2
            targets = [n for n in det if not a.names or n in a.names]
            ad = adapter or get_adapter(cfg)
            reg = reg_load()
            for n in targets:
                if not a.go:
                    print(f"would open a tab for {n}")
                elif ad.open_tab(n):
                    reg[n] = int(time.time())
                    print(f"opened a tab for {n}")
                else:
                    print(f"could not open a tab for {n} (adapter {ad.name}); run: remote_tabs.py attach {n}")
            for n in dead:
                if a.go:
                    ad.close_tab(n)
                    reg.pop(n, None)
                    print(f"dead tab {n}: session gone, forgotten")
                else:
                    print(f"dead tab {n}: session gone (--go forgets it)")
            if a.go:
                reg_save(reg)
            if not targets and not dead:
                print("nothing to reattach")
    except Unreachable as e:
        print(f"remote_tabs: remote unreadable ({e})", file=sys.stderr)
        return 0 if a.cmd == "status" else 1
    except ValueError as e:
        print(f"remote_tabs: {e}", file=sys.stderr)
        return 3
    except RuntimeError as e:
        print(f"remote_tabs: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
