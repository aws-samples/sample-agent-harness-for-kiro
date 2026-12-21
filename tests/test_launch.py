# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for hooks/lib/launch.py: which operator-chosen programs may start, and the refusals (fail closed).

---
type: test
kind: unit
purpose: Test which operator-chosen programs hooks/lib/launch.py may start and its fail-closed refusals
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hooks" / "lib"))
sys.path.insert(0, str(ROOT / "hooks"))
sys.path.insert(0, str(ROOT))
import launch  # noqa: E402


def _exe(d, name, body="#!/bin/sh\necho ran-$0\n"):
    p = Path(d) / name
    p.write_text(body)
    p.chmod(0o755)
    return str(p)


@pytest.fixture
def seen(monkeypatch):
    calls = []

    class P:
        returncode = 0

    monkeypatch.setattr(launch.subprocess, "run", lambda argv, **kw: (calls.append(argv), P())[1])
    monkeypatch.setattr(launch.subprocess, "Popen", lambda argv, **kw: (calls.append(argv), P())[1])
    return calls


def test_fixed_name_is_resolved_to_an_absolute_path_and_started_through_env(tmp_path, seen, monkeypatch):
    exe = _exe(tmp_path, "opencode")
    monkeypatch.setenv("PATH", str(tmp_path))
    launch.run(["opencode", "--version"], names=("opencode",))
    assert seen == [["env", "--", exe, "--version"]]
    launch.popen(["opencode", "serve"], names=("opencode",))
    assert seen[1] == ["env", "--", exe, "serve"]


def test_program_with_wrong_file_name_is_refused_and_nothing_starts(tmp_path, seen):
    exe = _exe(tmp_path, "not-opencode")
    with pytest.raises(PermissionError, match="not allowed"):
        launch.run([exe, "--version"], names=("opencode",), home=tmp_path)
    with pytest.raises(PermissionError):
        launch.popen([exe], names=("opencode",), home=tmp_path)
    assert seen == []


def test_names_outside_the_fixed_list_are_a_programming_error(tmp_path):
    exe = _exe(tmp_path, "sh2")
    with pytest.raises(ValueError):
        launch.resolve(exe, names=("sh2",))


@pytest.mark.parametrize("bad", [[], "ls", ["-x"], ["A=1", "ls"], [" git"], ["git", 3], ["git", "a\x00b"], [""], None])
def test_refused_shapes(bad, seen):
    with pytest.raises(PermissionError):
        launch.run(bad, names=("git",))
    with pytest.raises(PermissionError):
        launch.popen(bad, names=("git",))
    assert seen == []


def test_missing_program_raises_file_not_found(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        launch.run(["opencode"], names=("opencode",))
    with pytest.raises(FileNotFoundError):
        launch.run([str(tmp_path / "nope" / "opencode")], names=("opencode",))


def test_operator_allowlist_ships_empty_and_allows_nothing():
    f = ROOT / launch.ALLOWLIST_REL
    lines = [x.split("#", 1)[0].strip() for x in f.read_text().splitlines()]
    assert [x for x in lines if x] == []
    assert launch.operator_programs(ROOT) == set()


def test_operator_listed_program_runs_and_unlisted_is_refused(tmp_path, seen):
    listed = _exe(tmp_path, "mycheck")
    other = _exe(tmp_path, "other")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "operator-programs.txt").write_text(f"# c\n{listed}  # my check\n")
    launch.run([listed, "x"], home=tmp_path)
    assert seen == [["env", "--", listed, "x"]]
    with pytest.raises(PermissionError, match="operator-programs.txt"):
        launch.run([other], home=tmp_path)
    assert len(seen) == 1


def test_allowlist_missing_or_unreadable_fails_closed(tmp_path):
    exe = _exe(tmp_path, "mycheck")
    with pytest.raises(PermissionError):
        launch.run([exe], home=tmp_path)                    # no config/ at all
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "operator-programs.txt").write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(PermissionError):
        launch.run([exe], home=tmp_path)


def test_a_symlink_to_a_listed_program_does_not_get_in_by_name_alone(tmp_path):
    real = _exe(tmp_path, "real-tool")
    link = tmp_path / "link-tool"
    link.symlink_to(real)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "operator-programs.txt").write_text(real + "\n")
    assert launch.resolve(str(link), home=tmp_path) == str(link)      # real path is listed: allowed
    other = _exe(tmp_path, "other-tool")
    link2 = tmp_path / "link-other"
    link2.symlink_to(other)
    with pytest.raises(PermissionError):
        launch.resolve(str(link2), home=tmp_path)


def test_run_python_really_runs_the_running_interpreter():
    r = launch.run_python(["-c", "print('hi')"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.strip() == "hi"


def test_env_var_cannot_change_the_program(tmp_path, seen, monkeypatch):
    exe = _exe(tmp_path, "opencode")
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("OPENCODE", "/bin/sh")
    launch.run(["opencode", "x"], names=("opencode",))
    assert seen[0][2] == exe


# --- the callers ---

def test_session_start_runs_a_listed_credential_check_and_refuses_an_unlisted_one(tmp_path, monkeypatch):
    import session_start
    ok = _exe(tmp_path, "credok", "#!/bin/sh\nexit 0\n")
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CRED_CHECK", f"{ok} arg")
    line = session_start.cred_line()
    assert "NOT RUN" in line and "config/operator-programs.txt" in line
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "operator-programs.txt").write_text(ok + "\n")
    assert session_start.cred_line() == "credentials: active"
    bad = _exe(tmp_path, "credbad", "#!/bin/sh\nexit 1\n")
    (tmp_path / "config" / "operator-programs.txt").write_text(bad + "\n")
    monkeypatch.setenv("HARNESS_CRED_CHECK", bad)
    assert session_start.cred_line().startswith("credentials: EXPIRED")


def test_session_start_without_the_env_var_runs_nothing(monkeypatch):
    import session_start
    monkeypatch.delenv("HARNESS_CRED_CHECK", raising=False)
    assert session_start.cred_line() == ""


def test_smoke_hook_argv_expands_only_the_home_token_and_refuses_shell_syntax(tmp_path):
    import smoke
    assert smoke.hook_argv('python3 "${HARNESS_HOME:-.}/hooks/x.py"', tmp_path) == [f"{tmp_path}/hooks/x.py"]
    for bad in ('python3 x.py; rm -rf /', 'python3 x.py | cat', 'python3 "$(id)"', 'python3 x.py > f', 'sh -c true', ''):
        with pytest.raises(ValueError):
            smoke.hook_argv(bad, tmp_path)


def test_env_is_found_through_path_documented_limit(tmp_path, monkeypatch):
    """The literal `env` is resolved through PATH, so the docstring says a hostile PATH can change which env runs."""
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "env").write_text("#!/bin/sh\necho hijacked\n")
    (fake / "env").chmod(0o755)
    exe = _exe(tmp_path, "git", "#!/bin/sh\necho real\n")
    monkeypatch.setenv("PATH", f"{fake}{os.pathsep}{os.environ['PATH']}")
    r = launch.run([exe, "x"], names=("git",), capture_output=True, text=True)
    assert "hijacked" in r.stdout       # the stated limit: keep PATH writable only by you, or use /usr/bin/env


def test_symlink_named_like_a_fixed_program_passes_the_name_check_documented_limit(tmp_path):
    """Check 1 compares the name as given, not the real file: a link called git to any program passes. Stated in the docstring."""
    target = _exe(tmp_path, "something-else")
    link = tmp_path / "git"
    link.symlink_to(target)
    assert launch.resolve(str(link), names=("git",)) == str(link)


def test_harness_home_moves_the_allowlist_documented_limit(tmp_path, monkeypatch):
    prog = _exe(tmp_path, "tool")
    other = tmp_path / "other"
    (other / "config").mkdir(parents=True)
    (other / "config" / "operator-programs.txt").write_text(prog + "\n")
    assert launch.operator_programs(other) == {os.path.realpath(prog)}
    monkeypatch.setenv("HARNESS_HOME", str(other))
    assert os.path.realpath(prog) in launch.operator_programs()    # whoever sets HARNESS_HOME chooses the list
