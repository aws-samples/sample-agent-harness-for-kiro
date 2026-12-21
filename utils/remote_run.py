#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Remote script run: run a multi-line bash script on a remote host and return its exit code.

    remote_run.py [--host H] [--no-retry] [--timeout S] -f script.sh
    remote_run.py [--host H] <<'EOF' ... EOF           (script on stdin)
Exit code = the remote script's exit code. 255 = ssh or scp itself failed. 124 = timeout. 2 = bad arguments or empty script.

Why: a remote login shell may not be bash (zsh does not word-split an unquoted variable, and `cmd > file` truncates the
file before cmd runs), and quoting a multi-line script through `ssh host '<script>'` breaks on quotes. So the script is
copied as a file and run with an explicit `bash -euo pipefail <file>`, then deleted. The remote path comes only from a
random id; no script text or argument ever enters a command line. Output streams as it arrives, lines matching
banner_patterns are dropped. The remote file is removed after success, failure and timeout (removal errors are warnings).
One retry happens only when ssh or scp itself failed with exit 255 AND stderr matches a retry pattern; a script that ran
and failed is never run again. List-form subprocess, literal ssh and scp, host checked against ^[A-Za-z0-9._@-]{1,64}$.
Config: config/remote_run.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: utils/branch_home.py (the remote part of deploy), tests/test_remote_run.py. Stdlib only.

---
type: code
kind: cli
purpose: Copy a script to a remote host, run it with bash in strict mode, delete it and return the exit code
status: active
pii: none
tags: [scope/utils, topic/remote]
called_by: [utils/branch_home.py, tests/test_remote_run.py]
---
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
HOST_RE = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
TMP_RE = re.compile(r"^/[A-Za-z0-9_./-]{0,200}$")
RID_RE = re.compile(r"^rr-[0-9a-f]{12}\.sh$")
_DEFAULT = {"host": "remote-host", "remote_tmp": "/tmp", "retry_patterns": [], "retry_delay_s": 20,
            "banner_patterns": [], "connect_timeout_s": 10}


def config() -> dict:
    cfg = dict(_DEFAULT)
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "remote_run.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def _check_host(host: str) -> str:
    if not isinstance(host, str) or not HOST_RE.match(host) or host.startswith("-"):
        raise ValueError(f"bad host {host!r}")
    return host


def _check_remote_path(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    if not TMP_RE.match(path) or ".." in path.split("/") or not RID_RE.match(name):
        raise ValueError(f"bad remote path {path!r}")
    return path


def _check_local_path(path: str) -> str:
    if not path or path.startswith("-"):  # scp would read it as an option
        raise ValueError(f"bad local path {path!r}")
    return path


def _guard(check, value) -> None:
    try:
        check(value)
    except ValueError as e:
        raise PermissionError(f"refused: {e}")


def spawn(argv: list[str], **kw) -> subprocess.Popen:
    """Start exactly `ssh ... HOST CMD` or `scp ... FILE HOST:PATH`: literal programs, fixed option heads."""
    if not isinstance(argv, list) or not all(isinstance(a, str) and "\x00" not in a for a in argv):
        raise PermissionError("refused: bad argv")
    if argv[:1] == ["ssh"] and len(argv) == 7 and argv[1:3] == ["-o", "BatchMode=yes"] \
            and re.fullmatch(r"ConnectTimeout=\d{1,3}", argv[4]) and argv[3] == "-o":
        _guard(_check_host, argv[5])
        return subprocess.Popen(["ssh", "-o", "BatchMode=yes", "-o", argv[4], argv[5], argv[6]], **kw)
    if argv[:1] == ["scp"] and len(argv) == 8 and argv[1:3] == ["-o", "BatchMode=yes"] and argv[3] == "-o" \
            and re.fullmatch(r"ConnectTimeout=\d{1,3}", argv[4]) and argv[5] == "-q":
        host, _, path = argv[7].partition(":")
        _guard(_check_host, host)
        _guard(_check_remote_path, path)
        _guard(_check_local_path, argv[6])
        return subprocess.Popen(["scp", "-o", "BatchMode=yes", "-o", argv[4], "-q", argv[6], argv[7]], **kw)
    raise PermissionError("refused: not a fixed ssh or scp shape")


def _ssh_argv(cfg: dict, host: str, remote_cmd: str) -> list[str]:
    return ["ssh", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={int(cfg['connect_timeout_s'])}", host, remote_cmd]


def _scp_argv(cfg: dict, host: str, local: str, remote_path: str) -> list[str]:
    return ["scp", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={int(cfg['connect_timeout_s'])}", "-q",
            local, f"{host}:{remote_path}"]


def _quote_path(path: str) -> str:
    return "'" + path + "'"  # TMP_RE/RID_RE allow no quote or space, so this cannot break out


def _stream(proc, banners: list[str], out, err, timeout: float | None, marker: str = "",
            seen: list | None = None) -> tuple[int, str, bool]:
    """Copy proc's stdout/stderr as lines arrive. Returns (code, captured stderr, timed_out).
    A line holding `marker` is swallowed and recorded in `seen` (proof the remote script started)."""
    cap: list[str] = []

    def pump(src, sink, keep):
        for line in iter(src.readline, ""):
            if marker and marker in line:
                if seen is not None:
                    seen.append(1)
                continue
            if any(b and b in line for b in banners):
                continue
            if keep:
                cap.append(line)
            sink(line)

    ts = [threading.Thread(target=pump, args=(proc.stdout, out, False), daemon=True),
          threading.Thread(target=pump, args=(proc.stderr, err, True), daemon=True)]
    for t in ts:
        t.start()
    timed_out = False
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        code = proc.wait()
    for t in ts:
        t.join(timeout=5)
    return code, "".join(cap), timed_out


def run_script(script: str, host: str, cfg: dict | None = None, retry: bool = True, timeout: float | None = None,
               out=None, err=None, spawn_fn=None, sleep=time.sleep) -> int:
    cfg = cfg or config()
    out = out or _writer(sys.stdout)
    err = err or _writer(sys.stderr)
    spawn_fn = spawn_fn or spawn
    if not script or not script.strip():
        err("remote_run: empty script\n")
        return 2
    _check_host(host)
    tmp = str(cfg.get("remote_tmp") or "/tmp").rstrip("/")
    if not TMP_RE.match(tmp + "/") or ".." in tmp.split("/"):
        raise ValueError("bad remote_tmp")
    banners = [str(b) for b in cfg.get("banner_patterns") or []]
    patterns = [str(p) for p in cfg.get("retry_patterns") or [] if p]
    fd, local = tempfile.mkstemp(prefix="rr-", suffix=".sh")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(script if script.endswith("\n") else script + "\n")
        os.chmod(local, 0o600)
        attempt = 0
        while True:
            attempt += 1
            remote = f"{tmp}/rr-{secrets.token_hex(6)}.sh"
            _check_remote_path(remote)
            code, errtxt, timed_out = _one_run(local, host, remote, cfg, banners, out, err, spawn_fn, timeout)
            _cleanup(host, remote, cfg, spawn_fn, err)
            if timed_out:
                return 124
            if code == 255 and retry and attempt == 1 and any(p in errtxt for p in patterns):
                sleep(float(cfg.get("retry_delay_s", 20)))
                continue
            return code
    finally:
        try:
            os.unlink(local)
        except OSError:
            pass


def _writer(stream):
    def w(text: str) -> None:
        stream.write(text)
        stream.flush()
    return w


def _popen_kw() -> dict:
    return dict(stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)


def _one_run(local, host, remote, cfg, banners, out, err, spawn_fn, timeout) -> tuple[int, str, bool]:
    """Copy then run. Returns (code, stderr text, timed_out). A failed copy returns scp's code (255 = ssh-level)."""
    deadline = None if timeout is None else time.monotonic() + timeout
    p = spawn_fn(_scp_argv(cfg, host, local, remote), **_popen_kw())
    code, errtxt, to = _stream(p, banners, lambda s: None, err, timeout)
    if to:
        return 124, errtxt, True
    if code != 0:
        return 255, errtxt, False  # a failed copy is an ssh-level failure, not the script's exit code
    left = None if deadline is None else max(0.1, deadline - time.monotonic())
    marker = "rr-started-" + remote.rsplit("/", 1)[-1][3:15]
    p = spawn_fn(_ssh_argv(cfg, host, f"echo {marker} >&2; bash -euo pipefail {_quote_path(remote)}"), **_popen_kw())
    seen: list = []
    code, errtxt2, to = _stream(p, banners, out, err, left, marker, seen)
    # Once the marker was seen the script ran, so its stderr must never trigger a retry.
    return code, ("" if seen else errtxt2), to


def _cleanup(host, remote, cfg, spawn_fn, err) -> None:
    try:
        p = spawn_fn(_ssh_argv(cfg, host, f"rm -f {_quote_path(remote)}"), **_popen_kw())
        code, _, _ = _stream(p, [], lambda s: None, lambda s: None, 30)
        if code != 0:
            err(f"remote_run: warning: could not remove {remote} on {host}\n")
    except (OSError, PermissionError):
        err(f"remote_run: warning: could not remove {remote} on {host}\n")


def main(argv: list[str] | None = None, stdin=None, spawn_fn=None, out=None, err=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="remote_run")
    ap.add_argument("--host", default="")
    ap.add_argument("--no-retry", action="store_true")
    ap.add_argument("--timeout", type=float, default=None)
    ap.add_argument("-f", dest="file", default="")
    try:
        a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 2 if e.code else 0
    cfg = config()
    host = a.host or str(cfg["host"])
    try:
        _check_host(host)
        if a.timeout is not None and a.timeout <= 0:
            raise ValueError("timeout must be positive")
        if a.file:
            script = Path(a.file).read_text(encoding="utf-8")
        else:
            script = (stdin or sys.stdin).read()
    except (ValueError, OSError, UnicodeDecodeError) as e:
        print(f"remote_run: {e}", file=sys.stderr)
        return 2
    try:
        return run_script(script, host, cfg, retry=not a.no_retry, timeout=a.timeout, spawn_fn=spawn_fn,
                          out=out, err=err)
    except (OSError, PermissionError, ValueError) as e:
        print(f"remote_run: {e.__class__.__name__}: {e}", file=sys.stderr)
        return 255


if __name__ == "__main__":
    sys.exit(main())
