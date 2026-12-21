# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/commit_paths.py, utils/dirty_gate.py and hooks/write_record.py (temp repos only).

Proves: a path-limited commit leaves another session's staged file staged and out of the commit;
refusals (gitignored, unchanged, empty, outside repo); the HEAD-moved retry; park leaves the tree
unchanged; the end gate's exit codes; the same-file limit; the hook's tolerance of bad input; and
that the git pre-commit scan still blocks a secret committed through the wrapper.

---
type: test
kind: unit
purpose: Test commit_paths, dirty_gate and write_record in temp repos only
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from utils import commit_paths as cp  # noqa: E402
from utils import dirty_gate as dg  # noqa: E402
from conftest import run_git, run_python  # noqa: E402

HOOK = ROOT / "hooks" / "write_record.py"
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
       "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    for k in ("GIT_INDEX_FILE", "HARNESS_SESSION_ID", "KIRO_SESSION_ID", "HARNESS_DIRTY_OK",
              "HARNESS_LOG_DIR", "HARNESS_DIRTY_GUARD", "HARNESS_DIRTY_GUARD_N"):
        monkeypatch.delenv(k, raising=False)


def g(repo, *a, check=True):
    return run_git(["-C", str(repo), *a], capture_output=True, text=True, check=check).stdout


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    r = tmp_path / "repo"
    r.mkdir()
    monkeypatch.chdir(r)  # relative CLI paths resolve against the cwd
    g(r, "init", "-q", "-b", "main")
    for n in ("a.txt", "b.txt", "shared.txt"):
        (r / n).write_text("one\ntwo\nthree\n")
    (r / ".gitignore").write_text("ignored.txt\nlogs/\n")
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "init")
    return r


def committed(r):
    return set(g(r, "show", "--name-only", "--format=", "HEAD").split())


def staged(r):
    return set(g(r, "diff", "--cached", "--name-only").split())


# ---------------------------------------------------------------- commit_paths

def test_other_sessions_staged_file_is_not_committed_and_stays_staged(repo):
    (repo / "b.txt").write_text("session B edit\n")
    g(repo, "add", "b.txt")  # session B staged this
    (repo / "a.txt").write_text("session A edit\n")
    cp.commit(repo, ["a.txt"], "A only")
    assert committed(repo) == {"a.txt"}
    assert staged(repo) == {"b.txt"}
    assert (repo / "b.txt").read_text() == "session B edit\n"
    assert g(repo, "log", "-1", "--format=%s").strip() == "A only"


def test_plain_commit_would_have_swept_it(repo):  # the problem being solved
    (repo / "b.txt").write_text("B\n")
    g(repo, "add", "b.txt")
    (repo / "a.txt").write_text("A\n")
    g(repo, "add", "a.txt")
    g(repo, "commit", "-q", "-m", "plain")
    assert committed(repo) == {"a.txt", "b.txt"}


def test_new_untracked_and_deleted_paths(repo):
    (repo / "new.txt").write_text("n\n")
    (repo / "b.txt").unlink()
    cp.commit(repo, ["new.txt", "b.txt"], "add and delete")
    assert committed(repo) == {"new.txt", "b.txt"}
    assert "b.txt" not in g(repo, "ls-files")


def test_refuses_gitignored(repo):
    (repo / "ignored.txt").write_text("x\n")
    with pytest.raises(RuntimeError, match="gitignored"):
        cp.commit(repo, ["ignored.txt"], "m")


def test_refuses_unchanged(repo):
    with pytest.raises(RuntimeError, match="not changed"):
        cp.commit(repo, ["a.txt"], "m")


def test_refuses_empty_result_when_only_staged_equals_head(repo):
    (repo / "a.txt").write_text("changed\n")
    g(repo, "add", "a.txt")
    g(repo, "commit", "-q", "-m", "someone committed it")
    with pytest.raises(RuntimeError, match="not changed"):
        cp.commit(repo, ["a.txt"], "m")


def test_refuses_path_outside_repo(repo, tmp_path):
    with pytest.raises(RuntimeError, match="outside the repo"):
        cp.normalize(repo, [str(tmp_path / "elsewhere.txt")])


def test_refuses_repo_without_commits(tmp_path):
    r = tmp_path / "empty"
    r.mkdir()
    g(r, "init", "-q", "-b", "main")
    (r / "f.txt").write_text("x\n")
    with pytest.raises(RuntimeError, match="no commits"):
        cp.commit(r, ["f.txt"], "m")


def test_dry_run_lists_and_changes_nothing(repo):
    (repo / "a.txt").write_text("A\n")
    head = g(repo, "rev-parse", "HEAD")
    out = cp.commit(repo, ["a.txt"], "m", dry_run=True)
    assert "a.txt" in out and g(repo, "rev-parse", "HEAD") == head


def test_head_moved_between_tree_and_commit_retries_on_new_head(repo, monkeypatch):
    (repo / "a.txt").write_text("A edit\n")
    real = cp.temp_index_tree
    state = {"n": 0}

    def moving(root, rels, tmp):
        res = real(root, rels, tmp)  # tree built on the old HEAD
        if state["n"] == 0:  # another session commits now
            state["n"] = 1
            (repo / "b.txt").write_text("other session\n")
            g(repo, "add", "b.txt")
            g(repo, "commit", "-q", "-m", "other")
        return res

    monkeypatch.setattr(cp, "temp_index_tree", moving)
    cp.commit(repo, ["a.txt"], "mine")
    log = g(repo, "log", "--format=%s").split("\n")[:3]
    assert log[:2] == ["mine", "other"]  # their commit was not reverted
    assert committed(repo) == {"a.txt"}
    assert g(repo, "show", "HEAD~1:b.txt") == "other session\n"


def test_gives_up_after_three_tries(repo, monkeypatch):
    (repo / "a.txt").write_text("A edit\n")
    real = cp.temp_index_tree
    n = {"i": 0}

    def moving(root, rels, tmp):
        res = real(root, rels, tmp)
        n["i"] += 1
        g(repo, "commit", "-q", "--allow-empty", "-m", f"m{n['i']}")
        return res

    monkeypatch.setattr(cp, "temp_index_tree", moving)
    with pytest.raises(RuntimeError, match="gave up"):
        cp.commit(repo, ["a.txt"], "mine")
    assert n["i"] == 3 and "mine" not in g(repo, "log", "--format=%s")


def test_same_file_limit_other_sessions_edit_goes_along(repo):
    """KNOWN LIMIT: the working-tree content of a named file is committed, including another
    session's unstaged edit in that same file. Name only files that are wholly yours."""
    (repo / "shared.txt").write_text("one\ntwo\nthree\nsession A line\nsession B line\n")
    cp.commit(repo, ["shared.txt"], "A")
    assert "session B line" in g(repo, "show", "HEAD:shared.txt")


def test_cli_runs_the_pre_commit_scan_and_blocks_a_staged_secret(repo, monkeypatch):
    (repo / "hooks" / "lib").mkdir(parents=True)
    shutil.copy(ROOT / "hooks/lib/scan.py", repo / "hooks/lib/scan.py")
    hook = repo / ".git/hooks/pre-commit"
    shutil.copy(ROOT / "hooks/git/pre-commit", hook)
    hook.chmod(0o755)
    g(repo, "add", "hooks")
    g(repo, "commit", "-q", "--no-verify", "-m", "scanner")
    key = "AKIA" + "ABCDEFGHIJKLMNOP"  # built at run time, synthetic
    (repo / "leak.txt").write_text(f"k = {key}\n")
    (repo / "a.txt").write_text("fine\n")
    monkeypatch.chdir(repo)
    head = g(repo, "rev-parse", "HEAD")
    assert cp.main(["-m", "leak", "leak.txt"]) == 1
    assert g(repo, "rev-parse", "HEAD") == head
    assert cp.main(["-m", "ok", "a.txt"]) == 0
    assert committed(repo) == {"a.txt"}


# ---------------------------------------------------------------- dirty_gate

def record(repo, sid, *paths):
    f = dg.writes_file(repo, sid)
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a") as fh:
        for p in paths:
            fh.write(json.dumps({"ts": 1, "path": p}) + "\n")


def test_end_exit_codes(repo):
    assert dg.cmd_end(repo, "s1") == 0  # clean tree, no record
    (repo / "a.txt").write_text("dirty\n")
    assert dg.cmd_end(repo, "s1") == 0  # dirty but no record: possibly yours, not blocking
    record(repo, "s1", "a.txt")
    assert dg.cmd_end(repo, "s1") == 1  # recorded and uncommitted
    assert dg.cmd_end(repo, "s2") == 0  # another session's record is not ours
    cp.commit(repo, ["a.txt"], "done")
    assert dg.cmd_end(repo, "s1") == 0  # committed


def test_end_without_session_id_does_not_pass_blind(repo):
    assert dg.cmd_end(repo, "") == 2


def test_end_override(repo, monkeypatch):
    (repo / "a.txt").write_text("dirty\n")
    record(repo, "s1", "a.txt")
    monkeypatch.setenv("HARNESS_DIRTY_OK", "1")
    assert dg.cmd_end(repo, "s1") == 0


def test_end_lists_possibly_yours(repo, capsys):
    (repo / "b.txt").write_text("shell edit\n")
    assert dg.cmd_end(repo, "s1") == 0
    assert "Possibly yours" in capsys.readouterr().out


def test_park_leaves_tree_and_index_identical(repo):
    (repo / "a.txt").write_text("A\n")
    (repo / "b.txt").write_text("B\n")
    g(repo, "add", "b.txt")
    before = (g(repo, "status", "--porcelain"), g(repo, "rev-parse", "HEAD"), (repo / "a.txt").read_text())
    assert dg.cmd_park(repo, "wip", ["a.txt"]) == 0
    after = (g(repo, "status", "--porcelain"), g(repo, "rev-parse", "HEAD"), (repo / "a.txt").read_text())
    assert before == after
    assert g(repo, "show", "park/wip:a.txt") == "A\n"
    assert g(repo, "stash", "list") == ""


def test_parked_file_no_longer_blocks_end_until_it_changes_again(repo):
    (repo / "a.txt").write_text("A\n")
    record(repo, "s1", "a.txt")
    assert dg.cmd_end(repo, "s1") == 1
    dg.cmd_park(repo, "wip", ["a.txt"])
    assert dg.cmd_end(repo, "s1") == 0
    (repo / "a.txt").write_text("A again\n")
    assert dg.cmd_end(repo, "s1") == 1


def test_park_refuses_gitignored_unchanged_and_bad_names(repo):
    (repo / "ignored.txt").write_text("x\n")
    with pytest.raises(RuntimeError):
        dg.cmd_park(repo, "n", ["ignored.txt"])
    with pytest.raises(RuntimeError):
        dg.cmd_park(repo, "n", ["a.txt"])
    (repo / "a.txt").write_text("A\n")
    for bad in ("../x", "a b", "-x", "x.lock", ""):
        with pytest.raises(RuntimeError):
            dg.cmd_park(repo, bad, ["a.txt"])


def test_second_park_appends_to_the_branch(repo):
    (repo / "a.txt").write_text("1\n")
    dg.cmd_park(repo, "wip", ["a.txt"])
    (repo / "a.txt").write_text("2\n")
    dg.cmd_park(repo, "wip", ["a.txt"])
    assert g(repo, "rev-list", "--count", "main..park/wip").strip() == "2"


def test_session_id_is_made_filename_safe(repo):
    f = dg.writes_file(repo, "../../evil/id")
    assert f.parent == dg.records_dir(repo) and "/" not in f.name


# ---------------------------------------------------------------- hook

def fire(repo, payload, env=None, raw=None):
    e = {**os.environ, **(env or {})}
    return run_python([str(HOOK)], input=raw if raw is not None else json.dumps(payload),
                          capture_output=True, text=True, env=e)


def ev(repo, path, sid="s1", tool="fs_write"):
    return {"session_id": sid, "hook_event_name": "PostToolUse", "cwd": str(repo),
            "tool_name": tool, "tool_input": {"path": path}}


def test_hook_records_tracked_writes_only(repo):
    assert fire(repo, ev(repo, "a.txt")).returncode == 0
    (repo / "ignored.txt").write_text("x\n")
    (repo / "new.txt").write_text("x\n")
    for p in ("ignored.txt", "new.txt", "nope/missing.txt", "/etc/hostname", "../outside"):
        assert fire(repo, ev(repo, p)).returncode == 0
    assert fire(repo, ev(repo, "b.txt", tool="fs_read")).returncode == 0
    assert dg.recorded(repo, "s1") == {"a.txt"}


def test_hook_tolerates_malformed_input(repo):
    for raw in ("", "not json", "[]", '{"tool_name": 5}', json.dumps({"session_id": "s", "tool_name": "fs_write",
                                                                    "tool_input": "{bad"})):
        assert fire(repo, None, raw=raw).returncode == 0
    assert not dg.records_dir(repo).exists()


def test_hook_outside_a_git_repo_is_silent(tmp_path):
    d = tmp_path / "plain"
    d.mkdir()
    (d / "f.txt").write_text("x\n")
    r = fire(d, ev(d, "f.txt"))
    assert r.returncode == 0 and r.stderr == ""


def test_hook_warns_once_at_threshold_and_can_be_silenced(repo):
    names = [f"f{i}.txt" for i in range(5)]
    for n in names:
        (repo / n).write_text("x\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", "more")
    for n in names:
        (repo / n).write_text("edited\n")
    outs = [fire(repo, ev(repo, n)).stderr for n in names]
    assert all("advisory" not in o for o in outs[:4])
    assert "5 tracked files" in outs[4]
    assert "advisory" not in fire(repo, ev(repo, names[0])).stderr  # once per interval
    for n in names:
        g(repo, "checkout", "-q", "--", n)
        (repo / n).write_text("edited again\n")
    quiet = fire(repo, ev(repo, names[0], sid="s2"), env={"HARNESS_DIRTY_GUARD": "off"})
    assert quiet.stderr == ""


def test_hook_record_feeds_the_end_gate_end_to_end(repo):
    (repo / "a.txt").write_text("edit\n")
    fire(repo, ev(repo, "a.txt"))
    assert dg.cmd_end(repo, "s1") == 1
    cp.commit(repo, ["a.txt"], "x")
    assert dg.cmd_end(repo, "s1") == 0


def test_hook_manifest_is_wired_and_off_by_default():
    doc = json.loads((ROOT / ".kiro/hooks/write-record.json").read_text())
    h = doc["hooks"][0]
    assert h["trigger"] == "PostToolUse" and h["enabled"] is False
    assert "hooks/write_record.py" in h["action"]["command"]
