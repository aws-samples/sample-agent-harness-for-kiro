# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/argv_guard.py: which programs may be started and which are refused.

---
type: test
kind: unit
purpose: Test which programs utils/argv_guard.py lets start and which it refuses
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
import argv_guard  # noqa: E402


import json
import subprocess


def _spawn_args(monkeypatch):
    seen = []

    class P:
        returncode = 0

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def communicate(self, *a, **k):
            return None, None
    monkeypatch.setattr(argv_guard.subprocess, "Popen", lambda argv, **kw: (seen.append(argv), P())[1])
    return seen


@pytest.mark.parametrize("prog", ["tmux", "ssh", "git", "osascript"])
def test_each_direct_program_is_started_as_a_literal(prog, monkeypatch):
    seen = _spawn_args(monkeypatch)
    argv_guard.run([prog, "x", "y"])
    assert seen == [[prog, "x", "y"]]


def test_python3_is_started_through_literal_env(monkeypatch):
    seen = _spawn_args(monkeypatch)
    argv_guard.run(["python3", "-c", "pass"])
    assert seen == [["env", "--", "python3", "-c", "pass"]]


def test_python3_really_runs():
    r = argv_guard.run(["python3", "-c", "print('hi')"], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0 and r.stdout.strip() == "hi"
    p = argv_guard.start(["python3", "-c", "pass"], stdout=subprocess.PIPE)
    p.communicate()
    assert p.returncode == 0


def test_timeout_kills_and_raises():
    with pytest.raises(subprocess.TimeoutExpired):
        argv_guard.run(["python3", "-c", "import time; time.sleep(30)"], timeout=0.5)


@pytest.mark.parametrize("prog", ["sh", "bash", "ls", "curl", "/bin/sh", sys.executable, "rm"])
def test_unlisted_programs_are_refused_and_nothing_starts(prog, monkeypatch):
    seen = _spawn_args(monkeypatch)
    with pytest.raises(PermissionError, match="not allowed"):
        argv_guard.run([prog, "-c", "echo hi"])
    with pytest.raises(PermissionError):
        argv_guard.start([prog])
    assert seen == []


def test_refusal_names_allowed_set_and_extension_point():
    with pytest.raises(PermissionError) as e:
        argv_guard.run(["sh", "-c", "true"])
    msg = str(e.value)
    assert all(p in msg for p in argv_guard.BUILTIN) and "argv_guard.py" in msg and "literal spawn line" in msg


def test_no_operator_allowlist_path_exists(tmp_path, monkeypatch):
    """A file named argv-allowlist.json (in config/ or HARNESS_CONFIG_DIR) changes nothing."""
    (tmp_path / "argv-allowlist.json").write_text(json.dumps({"allow": [{"program": "sh"}]}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    seen = _spawn_args(monkeypatch)
    with pytest.raises(PermissionError):
        argv_guard.run(["sh", "-c", "true"])
    assert seen == [] and not hasattr(argv_guard, "operator_listed")
    assert not (Path(__file__).resolve().parent.parent / "config" / "argv-allowlist.json").exists()


@pytest.mark.parametrize("bad", [[], "ls", ["-x"], ["A=1", "ls"], [" tmux"], ["tmux", 3], ["tmux", "a\x00b"], [""], None])
def test_refused_shapes(bad):
    with pytest.raises(PermissionError):
        argv_guard.run(bad)


def test_assistant_runner_refuses_option_and_assignment_programs():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils" / "assistant"))
    import assistant_common as ac
    for bad in (["-x"], ["A=1", "ls"]):
        with pytest.raises(ValueError):
            ac.subprocess_runner(bad, timeout=5)
    assert ac.subprocess_runner(["definitely-not-a-program-xyz"], timeout=5).missing


def test_remote_tabs_runs_only_the_fixed_ssh_shapes():
    import remote_tabs as rt
    for bad in (["ssh", "-t", "-oProxyCommand=x", "tmux"], ["sh", "-c", "x"], ["ssh", "-t", "h"],
                ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-F/x", "cmd"]):
        with pytest.raises(PermissionError):
            (rt._real_attach if bad[1] == "-t" else rt._real_run)(bad)
