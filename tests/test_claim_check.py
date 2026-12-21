# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/claim_check.py: claims about push, commit, create and merge verified against a temp git repo.

Temp repos and bare local remotes only, synthetic data, no network.

---
type: test
kind: unit
purpose: Test utils/claim_check.py claims about push, commit, create and merge against a temp git repo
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

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import claim_check as cc  # noqa: E402
from conftest import run_git  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
       # fixed dates make the test commit hash the same on every run: a random 10-character short hash is all digits
       # about once in a hundred runs, and claim_check only reads a hash that has both a digit and a letter
       "GIT_AUTHOR_DATE": "2026-01-02T03:04:05+0000", "GIT_COMMITTER_DATE": "2026-01-02T03:04:05+0000"}


def git(path, *args):
    r = run_git(["-C", str(path), *args], check=True, capture_output=True, text=True, env=ENV)
    return r.stdout.strip()


@pytest.fixture
def repo(tmp_path):
    p = tmp_path / "repo"
    p.mkdir()
    git(p, "init", "-q", "-b", "main")
    git(p, "config", "commit.gpgsign", "false")
    (p / "a.txt").write_text("a")
    git(p, "add", "a.txt")
    git(p, "commit", "-qm", "first")
    return p


def verdicts(text, repo):
    return [(r["kind"], r["verdict"]) for r in cc.check_text(text, repo)]


def test_committed_hash_that_exists_is_verified(repo):
    h = git(repo, "rev-parse", "--short=10", "HEAD")
    assert any(c.isdigit() for c in h) and any(c in "abcdef" for c in h), h   # the fixed dates keep this true on every run
    assert verdicts(f"Committed {h}.", repo) == [("committed", "verified")]


def test_committed_hash_that_does_not_exist_is_unverified(repo):
    fake = "deadbee" + "1234"
    assert verdicts(f"Committed {fake}.", repo) == [("committed", "unverified")]


def test_committed_file_with_and_without_a_commit(repo):
    (repo / "b.txt").write_text("b")
    assert verdicts("I committed `a.txt`.", repo) == [("committed", "verified")]
    assert verdicts("I committed `b.txt`.", repo) == [("committed", "unverified")]


def test_committed_with_nothing_to_check_is_not_checkable(repo):
    assert verdicts("Everything is committed.", repo) == [("committed", "not-checkable")]


def test_created_file_exists_or_is_missing(repo):
    assert verdicts("Created `a.txt`.", repo) == [("created", "verified")]
    assert verdicts("Created `docs/missing.md`.", repo) == [("created", "unverified")]


def test_created_path_outside_repo_is_not_checkable(repo):
    assert verdicts("Created `../outside.txt`.", repo) == [("created", "not-checkable")]
    assert verdicts("Created `/etc/hostname`.", repo) == [("created", "not-checkable")]


def test_pushed_without_a_remote_is_not_checkable(repo):
    assert verdicts("Pushed to `main`.", repo) == [("pushed", "not-checkable")]


def _with_remote(repo, tmp_path):
    bare = tmp_path / "remote.git"
    run_git(["init", "-q", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(bare))
    return bare


def test_pushed_verified_then_unverified_after_a_new_commit(repo, tmp_path):
    _with_remote(repo, tmp_path)
    git(repo, "push", "-q", "origin", "main")
    assert verdicts("Pushed to `main`.", repo) == [("pushed", "verified")]
    (repo / "c.txt").write_text("c")
    git(repo, "add", "c.txt")
    git(repo, "commit", "-qm", "second")
    assert verdicts("Pushed to `main`.", repo) == [("pushed", "unverified")]


def test_pushed_branch_that_is_not_on_the_remote_is_unverified(repo, tmp_path):
    _with_remote(repo, tmp_path)
    git(repo, "push", "-q", "origin", "main")
    git(repo, "checkout", "-qb", "feature/x")
    assert verdicts("Pushed `feature/x`.", repo) == [("pushed", "unverified")]


def test_pushed_with_an_unreachable_remote_is_not_checkable(repo, tmp_path):
    git(repo, "remote", "add", "origin", str(tmp_path / "does-not-exist.git"))
    assert verdicts("Pushed to main.", repo) == [("pushed", "not-checkable")]


def test_merged_branch_verified_and_unmerged_unverified(repo):
    git(repo, "checkout", "-qb", "done")
    (repo / "d.txt").write_text("d")
    git(repo, "add", "d.txt")
    git(repo, "commit", "-qm", "d")
    git(repo, "checkout", "-q", "main")
    git(repo, "checkout", "-qb", "open")
    (repo / "e.txt").write_text("e")
    git(repo, "add", "e.txt")
    git(repo, "commit", "-qm", "e")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "done")
    assert verdicts("Merged branch done.", repo) == [("merged", "verified")]
    assert verdicts("Merged branch open.", repo) == [("merged", "unverified")]
    assert verdicts("Merged branch ghost.", repo) == [("merged", "not-checkable")]


def test_negated_future_question_quoted_and_fenced_claims_are_skipped(repo):
    text = ("I have not pushed anything.\nWill commit later.\nDid you push?\n> Pushed to main.\n"
            "```\nCommitted deadbee1234\n```\nIf it is merged we are done.\n")
    assert cc.check_text(text, repo) == []


def test_option_looking_names_never_reach_git(repo):
    out = cc.check_text("Merged branch --upload-pack=evil.", repo)
    assert all(r["verdict"] != "verified" for r in out)
    assert not cc.safe_ref("--upload-pack=x") and not cc.safe_ref("a..b") and cc.safe_ref("feature/x-1")


def test_not_a_git_repo_is_not_checkable(tmp_path):
    assert verdicts("Created `a.txt`.", tmp_path) == [("created", "not-checkable")]


def test_shadow_by_default_and_enforce_flag(repo, capsys):
    argv = ["--repo", str(repo), "--text", "Created `nope.md`."]
    assert cc.main(argv) == 0
    assert cc.main(argv + ["--enforce"]) == 1
    assert cc.main(["--repo", str(repo), "--text", "Created `a.txt`.", "--enforce"]) == 0
    capsys.readouterr()
