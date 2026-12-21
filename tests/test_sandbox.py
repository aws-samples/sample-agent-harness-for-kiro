# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/sandbox.py (spec 44): worktrees and scoped workspace trust, using real git in temp dirs.

---
type: code
kind: test
purpose: Prove trust is written only inside the sandbox base and never over a human's answer
status: active
pii: none
tags: [scope/tests, topic/sandbox]
---
"""
from __future__ import annotations

import json
import os
import subprocess

import pytest

import sandbox
from conftest import run_git  # noqa: E402

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def run(args, cwd):
    run_git([*args], cwd=cwd, check=True, capture_output=True, env={**os.environ, **GIT_ENV})


@pytest.fixture()
def world(tmp_path, monkeypatch):
    for k, v in GIT_ENV.items():
        monkeypatch.setenv(k, v)
    repo = tmp_path / "repo"
    repo.mkdir()
    run(["init", "-q", "-b", "main"], repo)
    (repo / "a.txt").write_text("x")
    (repo / ".gitignore").write_text(".harness/\n")
    run(["add", "."], repo)
    run(["-c", "commit.gpgsign=false", "commit", "-qm", "init"], repo)
    (repo / ".harness").mkdir()
    (repo / ".harness" / "state").write_text("s")
    home = tmp_path / "agent"
    monkeypatch.setenv("AGENT_HOME", str(home))
    monkeypatch.delenv("SANDBOX_OFF", raising=False)
    base = tmp_path / "boxes"
    cfg = {**sandbox._DEFAULT, "base": str(base)}
    monkeypatch.chdir(repo)
    return {"repo": repo, "home": home, "base": base, "cfg": cfg, "tmp": tmp_path}


def trust_files(w):
    return list((w["home"] / "workspace-roots").glob("*/permissions.yaml"))


def test_trust_inside_base(world):
    d = world["base"] / "s1"
    d.mkdir(parents=True)
    f = sandbox.trust_workspace(d, world["cfg"])
    assert f and f.read_text() == "rules: []\ntrusted: true\n"
    assert oct(f.stat().st_mode & 0o777) == "0o600" and oct(f.parent.stat().st_mode & 0o777) == "0o700"
    import hashlib
    assert f.parent.name == hashlib.sha256(str(d.resolve()).encode()).hexdigest()[:16]


def test_trust_outside_base_refused(world):
    d = world["tmp"] / "elsewhere"
    d.mkdir()
    assert sandbox.trust_workspace(d, world["cfg"]) is None and trust_files(world) == []


def test_trust_base_itself_and_evil_sibling(world):
    world["base"].mkdir()
    evil = world["tmp"] / "boxes-evil" / "x"
    evil.mkdir(parents=True)
    assert sandbox.trust_workspace(world["base"], world["cfg"]) is None
    assert sandbox.trust_workspace(evil, world["cfg"]) is None
    assert trust_files(world) == []


def test_trust_symlink_escape(world):
    world["base"].mkdir()
    out = world["tmp"] / "outside"
    out.mkdir()
    (world["base"] / "link").symlink_to(out)
    assert sandbox.trust_workspace(world["base"] / "link", world["cfg"]) is None
    assert trust_files(world) == []


def test_existing_answer_untouched_and_second_call_none(world):
    d = world["base"] / "s1"
    d.mkdir(parents=True)
    entry = sandbox.trust_entry(d.resolve(), world["cfg"])
    entry.parent.mkdir(parents=True)
    entry.write_text("rules: []\ntrusted: false\n")
    assert sandbox.trust_workspace(d, world["cfg"]) is None
    assert entry.read_text() == "rules: []\ntrusted: false\n"
    d2 = world["base"] / "s2"
    d2.mkdir()
    assert sandbox.trust_workspace(d2, world["cfg"]) is not None
    before = sandbox.trust_entry(d2.resolve(), world["cfg"]).stat().st_mtime_ns
    assert sandbox.trust_workspace(d2, world["cfg"]) is None
    assert sandbox.trust_entry(d2.resolve(), world["cfg"]).stat().st_mtime_ns == before


def test_missing_path_and_newline_refused(world):
    assert sandbox.trust_workspace(world["base"] / "nope", world["cfg"]) is None
    assert sandbox.trust_workspace(str(world["base"] / "a\nb"), world["cfg"]) is None


def test_ensure_idempotent_single_trust(world):
    r1 = sandbox.ensure("s1", sid="sess-1234", cfg=world["cfg"])
    assert r1["created"] and r1["branch"] == "sandbox/s1" and (world["base"] / "s1" / "a.txt").exists()
    assert len(trust_files(world)) == 1
    mt = trust_files(world)[0].stat().st_mtime_ns
    r2 = sandbox.ensure("other", sid="sess-1234", cfg=world["cfg"])  # found by sid
    assert not r2["created"] and r2["path"] == r1["path"]
    assert trust_files(world)[0].stat().st_mtime_ns == mt and len(trust_files(world)) == 1
    assert (world["base"] / "s1" / ".harness").is_symlink()


def test_ensure_trust_after_worktree_exists(world, monkeypatch):
    seen = []
    real = sandbox.trust_workspace
    monkeypatch.setattr(sandbox, "trust_workspace", lambda p, cfg=None: seen.append(os.path.isdir(p)) or real(p, cfg))
    sandbox.ensure("s1", cfg=world["cfg"])
    assert seen == [True]


def test_max_sandboxes_refused_with_list(world):
    cfg = {**world["cfg"], "max_sandboxes": 1}
    sandbox.ensure("s1", cfg=cfg)
    with pytest.raises(sandbox.Refused) as e:
        sandbox.ensure("s2", cfg=cfg)
    assert "s1" in str(e.value)


def test_off_env_returns_main_checkout(world, monkeypatch):
    monkeypatch.setenv("SANDBOX_OFF", "1")
    r = sandbox.ensure("s1", cfg=world["cfg"])
    assert os.path.samefile(r["path"], world["repo"]) and not r["created"]
    assert trust_files(world) == [] and not world["base"].exists()


def test_remove_dirty_refused_clean_removed(world):
    r = sandbox.ensure("s1", cfg=world["cfg"])
    (world["base"] / "s1" / "new.txt").write_text("dirty")
    with pytest.raises(sandbox.Refused):
        sandbox.remove("s1", True, world["cfg"])
    (world["base"] / "s1" / "new.txt").unlink()
    assert "would remove" in sandbox.remove("s1", False, world["cfg"])
    assert (world["base"] / "s1").exists()
    sandbox.remove("s1", True, world["cfg"])
    assert not (world["base"] / "s1").exists() and trust_files(world) == []
    assert r["created"]


def test_remove_unpushed_commit_refused(world):
    sandbox.ensure("s1", cfg=world["cfg"])
    p = world["base"] / "s1"
    (p / "n.txt").write_text("n")
    run(["add", "n.txt"], p)
    run(["-c", "commit.gpgsign=false", "commit", "-qm", "work"], p)
    with pytest.raises(sandbox.Refused):
        sandbox.remove("s1", True, world["cfg"])


def test_launch_dir_by_sid_and_default(world):
    r = sandbox.ensure("s1", sid="abcd1234", cfg=world["cfg"])
    assert str(sandbox.launch_dir("resume abcd1234 please", cfg=world["cfg"])) == r["path"]
    assert os.path.samefile(sandbox.launch_dir("nothing here", cfg=world["cfg"]), world["repo"])


def test_trust_repair_all(world):
    sandbox.ensure("s1", cfg=world["cfg"])
    for f in trust_files(world):
        f.unlink()
    assert sandbox.trust_all(world["cfg"]) == 1


def test_bad_names_and_git_allowlist(world):
    for bad in ("../x", "a b", "", "x" * 60):
        with pytest.raises(ValueError):
            sandbox.ensure(bad, cfg=world["cfg"])
    with pytest.raises(ValueError):
        sandbox.ensure("ok", base_ref="--upload-pack=x", cfg=world["cfg"])
    with pytest.raises(PermissionError):
        sandbox.git(["config", "x", "y"], world["repo"])


def test_cli_exit_codes(world, capsys, monkeypatch):
    d = world["tmp"] / "cfgdir"
    d.mkdir()
    (d / "sandbox.json").write_text(json.dumps({"base": str(world["base"])}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    assert sandbox.main(["ensure", "--name", "c1"]) == 0
    assert json.loads(capsys.readouterr().out)["created"] is True
    assert sandbox.main(["ensure", "--name", "bad name"]) == 3
    assert sandbox.main([]) == 3
    assert sandbox.main(["remove", "ghost"]) == 2


def _swap_link(world, target):
    link = world["base"] / "s1" / ".harness"
    assert link.is_symlink()
    link.unlink()
    os.symlink(target, link)
    return link


def test_remove_refuses_a_link_pointing_outside_repo_and_sources(world):
    sandbox.ensure("s1", cfg=world["cfg"])
    outside = world["tmp"] / "elsewhere"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep")
    link = _swap_link(world, outside)
    for go in (False, True):
        with pytest.raises(sandbox.Refused, match="outside the repo"):
            sandbox.remove("s1", go, world["cfg"])
    assert link.is_symlink() and (outside / "keep.txt").read_text() == "keep"
    assert (world["base"] / "s1").exists()


def test_remove_allows_a_link_into_the_repo_and_deletes_only_the_link(world):
    sandbox.ensure("s1", cfg=world["cfg"])
    sandbox.remove("s1", True, world["cfg"])
    assert not (world["base"] / "s1").exists()
    assert (world["repo"] / ".harness" / "state").read_text() == "s"  # the target survives


def test_remove_allows_a_link_into_a_configured_source_path(world):
    sandbox.ensure("s1", cfg=world["cfg"])
    shared = world["tmp"] / "shared"
    shared.mkdir()
    (shared / "f").write_text("f")
    _swap_link(world, shared)
    with pytest.raises(sandbox.Refused):
        sandbox.remove("s1", True, world["cfg"])
    cfg = {**world["cfg"], "source_paths": [str(shared)]}
    sandbox.remove("s1", True, cfg)
    assert not (world["base"] / "s1").exists() and (shared / "f").read_text() == "f"
