# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/branch_home.py (real git on temp repos, a fake forge, a local stand-in for the remote script run).

---
type: code
kind: test
purpose: Cover plan flags, land refusals and exit codes, deploy per-file verdicts, dry run, atomic remote failure and name checks
status: active
pii: none
tags: [scope/tests, topic/remote, topic/git]
---
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import branch_home as bh  # noqa: E402
from conftest import run_git  # noqa: E402


def git(path, *args, check=True):
    r = run_git(["-C", str(path), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"git {args} failed: {r.stderr}")
    return r.stdout.strip()


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture(autouse=True)
def git_env(tmp_path, monkeypatch):
    gc = tmp_path / "gitconfig"
    gc.write_text("[user]\n\tname = T\n\temail = t@example.com\n[init]\n\tdefaultBranch = main\n"
                  "[commit]\n\tgpgsign = false\n[protocol \"file\"]\n\tallow = always\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(gc))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def world(tmp_path):
    origin = tmp_path / "origin.git"
    run_git(["init", "-q", "--bare", str(origin)], check=True)
    laptop = tmp_path / "laptop"
    run_git(["clone", "-q", str(origin), str(laptop)], check=True)
    write(laptop / "a.txt", "v1\n")
    write(laptop / "utils" / "foo.py", "X = 1\n")
    write(laptop / "tests" / "test_foo.py", "def test_x():\n    assert True\n")
    git(laptop, "add", "-A")
    git(laptop, "commit", "-qm", "base")
    git(laptop, "push", "-q", "origin", "HEAD:main")
    git(laptop, "branch", "-M", "main")
    git(laptop, "branch", "-u", "origin/main")
    rrepo = tmp_path / "remote-copy"
    run_git(["clone", "-q", str(origin), str(rrepo)], check=True)
    out_file = tmp_path / "test-args.txt"
    cfg = bh.config()
    cfg.update({"repo": str(laptop), "remote_url": str(rrepo), "remote_repo": str(rrepo), "main_ref": "origin/main",
                "worktree_root": str(tmp_path / "wts"), "protected_paths": ["hooks/*", ".kiro/steering/*"],
                "test_cmd": ["python3", "-c",
                             "import sys,pathlib;pathlib.Path(sys.argv[1]).write_text(' '.join(sys.argv[2:]))",
                             str(out_file)]})
    return SimpleNamespace(origin=origin, laptop=laptop, rrepo=rrepo, cfg=cfg, tmp=tmp_path, args=out_file)


def remote_branch(w, name="work", files=None, msg="remote work"):
    git(w.rrepo, "checkout", "-q", "-B", name, "origin/main")
    for p, t in (files or {"utils/foo.py": "X = 2\n"}).items():
        write(w.rrepo / p, t)
    git(w.rrepo, "add", "-A")
    git(w.rrepo, "commit", "-qm", msg)
    git(w.rrepo, "checkout", "-q", "--detach")


class Forge:
    def __init__(self, merged=True):
        self.calls, self.merged = [], merged

    def __call__(self, argv):
        self.calls.append(list(argv))
        if argv[1:3] == ["mr", "create"]:
            return SimpleNamespace(returncode=0, stdout="https://forge.example/x/-/merge_requests/42\n", stderr="")
        if argv[1:3] == ["mr", "merge"]:
            return SimpleNamespace(returncode=0, stdout="ok", stderr="")
        if argv[1:3] == ["mr", "view"]:
            return SimpleNamespace(returncode=0, stdout="state:\t" + ("merged" if self.merged else "opened"), stderr="")
        return SimpleNamespace(returncode=1, stdout="", stderr="unknown")


def run(w, *argv, forge=None, remote_exec=None):
    lines = []
    code = bh.main(list(argv), forge_run=forge, remote_exec=remote_exec, out=lines.append, cfg=w.cfg)
    return code, "\n".join(lines)


def origin_branches(w):
    return git(w.origin, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()


# 1
def test_plan_flags_protected_and_land_refuses_without_allow(world, capsys):
    remote_branch(world, files={"hooks/guard.py": "x\n", "utils/foo.py": "X = 3\n"})
    code, out = run(world, "plan", "work")
    assert code == 0 and "FLAG protected path: hooks/guard.py" in out and "FLAG protected path: utils/foo.py" not in out
    assert "ahead 1, behind 0" in out
    assert run(world, "land", "work", "--title", "t")[0] == 2
    assert "protected" in capsys.readouterr().err
    assert origin_branches(world) == ["main"]


def test_land_with_allow_protected_proceeds(world):
    remote_branch(world, files={"hooks/guard.py": "x\n"})
    code, out = run(world, "land", "work", "--title", "t", "--allow-protected")
    assert code == 0, out
    assert "home/work" in origin_branches(world)


# 2
def test_conflict_exit_3_nothing_pushed_worktree_kept(world, capsys):
    remote_branch(world, files={"a.txt": "remote\n"})
    write(world.laptop / "a.txt", "laptop\n")
    git(world.laptop, "commit", "-qam", "diverge")
    git(world.laptop, "push", "-q", "origin", "main")
    code, _ = run(world, "land", "work", "--title", "t")
    assert code == 3
    assert origin_branches(world) == ["main"]
    err = capsys.readouterr().err
    assert "worktree kept" in err
    wt = Path(err.split("worktree kept at ")[1].split()[0])
    assert wt.is_dir()


# 3
def test_tests_fail_exit_4_no_push_no_mr(world):
    remote_branch(world)
    world.cfg["test_cmd"] = ["python3", "-c", "import sys; sys.exit(1)"]
    forge = Forge()
    world.cfg["forge_adapter"] = "gitlab-cli"
    code, _ = run(world, "land", "work", "--title", "t", forge=forge)
    assert code == 4 and origin_branches(world) == ["main"] and forge.calls == []


def test_no_test_cmd_fails_closed(world):
    remote_branch(world)
    world.cfg["test_cmd"] = []
    assert run(world, "land", "work", "--title", "t")[0] == 4
    assert origin_branches(world) == ["main"]


def test_land_success_opens_request_and_prints_id_and_head(world):
    remote_branch(world)
    world.cfg["forge_adapter"] = "gitlab-cli"
    forge = Forge()
    code, out = run(world, "land", "work", "--title", "Remote work", forge=forge)
    assert code == 0, out
    assert "merge request 42 head" in out
    head = git(world.origin, "rev-parse", "home/work")
    assert head in out
    create = forge.calls[0]
    assert create[:3] == ["glab", "mr", "create"] and "Remote work" in create and "main" in create
    assert [c for c in forge.calls if c[1:3] == ["mr", "merge"]] == []  # no --merge, no merge


def test_auto_tests_pick_related_test_file(world):
    remote_branch(world)
    world.cfg["forge_adapter"] = "none"
    assert run(world, "land", "work", "--title", "t")[0] == 0
    assert world.args.read_text() == "tests/test_foo.py"


def test_explicit_tests_and_bad_test_name(world):
    remote_branch(world)
    assert run(world, "land", "work", "--title", "t", "--tests", "tests/test_foo.py")[0] == 0
    assert world.args.read_text() == "tests/test_foo.py"
    remote_branch(world, name="w2")
    assert run(world, "land", "w2", "--title", "t", "--tests", "../etc/passwd")[0] == 2


def test_auto_without_related_tests_runs_full_command(world):
    remote_branch(world, files={"notes/x.md": "hi\n"})
    assert run(world, "land", "work", "--title", "t")[0] == 0
    assert world.args.read_text() == ""


def test_land_merges_main_into_the_pushed_branch(world):
    remote_branch(world, files={"b.txt": "b\n"})
    write(world.laptop / "c.txt", "c\n")
    git(world.laptop, "add", "-A")
    git(world.laptop, "commit", "-qm", "main moved")
    git(world.laptop, "push", "-q", "origin", "main")
    assert run(world, "land", "work", "--title", "t")[0] == 0
    files = git(world.origin, "ls-tree", "-r", "--name-only", "home/work").split()
    assert "b.txt" in files and "c.txt" in files


# 4, 5, 6 deploy
def make_merge(w, files, base_files=None):
    """Land a merge commit on origin/main on the laptop clone and return its sha."""
    git(w.laptop, "checkout", "-q", "-b", "feat", "main")
    for p, t in files.items():
        write(w.laptop / p, t)
    git(w.laptop, "add", "-A")
    git(w.laptop, "commit", "-qm", "feat")
    git(w.laptop, "checkout", "-q", "main")
    git(w.laptop, "merge", "-q", "--no-ff", "-m", "merge feat", "feat")
    git(w.laptop, "push", "-q", "origin", "main")
    return git(w.laptop, "rev-parse", "HEAD")


def local_remote_exec(calls=None):
    def run_(script):
        if calls is not None:
            calls.append(script)
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr
    return run_


def test_deploy_ok_when_remote_equals_old_version(world):
    sha = make_merge(world, {"a.txt": "v2\n"})
    code, out = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert code == 0 and "OK a.txt remote copy equals the old version" in out
    assert (world.rrepo / "a.txt").read_text() == "v2\n"


def test_deploy_skips_file_edited_on_remote_and_keeps_bytes(world):
    sha = make_merge(world, {"a.txt": "v2\n", "utils/foo.py": "X = 9\n"})
    write(world.rrepo / "a.txt", "remote edit\n\x00bytes\n")
    before = (world.rrepo / "a.txt").read_bytes()
    code, out = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert code == 0 and "SKIP a.txt edited on the remote" in out
    assert (world.rrepo / "a.txt").read_bytes() == before
    assert (world.rrepo / "utils" / "foo.py").read_text() == "X = 9\n"  # the untouched file still updates


def test_deploy_new_file_absent_remotely_is_ok(world):
    sha = make_merge(world, {"new/b.txt": "b\n"})
    code, out = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert code == 0 and "OK new/b.txt new file" in out
    assert (world.rrepo / "new" / "b.txt").read_text() == "b\n"


def test_deploy_new_file_already_on_remote_is_skipped(world):
    sha = make_merge(world, {"new/b.txt": "b\n"})
    write(world.rrepo / "new" / "b.txt", "different\n")
    code, out = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert "SKIP new/b.txt exists on the remote but is new" in out
    assert (world.rrepo / "new" / "b.txt").read_text() == "different\n"


def test_deploy_deleted_file_is_not_touched(world):
    git(world.laptop, "checkout", "-q", "-b", "feat", "main")
    git(world.laptop, "rm", "-q", "a.txt")
    git(world.laptop, "commit", "-qm", "rm")
    git(world.laptop, "checkout", "-q", "main")
    git(world.laptop, "merge", "-q", "--no-ff", "-m", "m", "feat")
    git(world.laptop, "push", "-q", "origin", "main")
    sha = git(world.laptop, "rev-parse", "HEAD")
    code, out = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert "SKIP a.txt deleted by the merge" in out and (world.rrepo / "a.txt").exists()


# 7
def test_remote_failure_partway_writes_nothing(world):
    sha = make_merge(world, {"a.txt": "v2\n", "utils/foo.py": "X = 5\n"})
    world.cfg["main_ref"] = "origin/nope"
    before = {p: (world.rrepo / p).read_text() for p in ("a.txt", "utils/foo.py")}
    code, _ = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert code == 5
    assert {p: (world.rrepo / p).read_text() for p in before} == before


def test_remote_script_aborts_before_any_write_when_a_read_fails(world):
    sha = make_merge(world, {"a.txt": "v2\n", "utils/foo.py": "X = 5\n"})
    checks, _ = bh.deploy_verdicts(world.cfg, sha)
    script = bh.deploy_script(world.cfg, sha, checks, dry=False)
    script = script.replace("ok=()", "ok=()\nfalse", 1)  # inject a failing read right before the verdict phase
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    assert r.returncode != 0
    assert (world.rrepo / "a.txt").read_text() == "v1\n"


def test_remote_not_containing_sha_is_refused(world):
    sha = make_merge(world, {"a.txt": "v2\n"})
    git(world.laptop, "checkout", "-q", "-b", "other", "main")
    write(world.laptop / "z.txt", "z\n")
    git(world.laptop, "add", "-A")
    git(world.laptop, "commit", "-qm", "z")
    unmerged = git(world.laptop, "rev-parse", "HEAD")
    git(world.laptop, "checkout", "-q", "main")
    git(world.laptop, "merge", "-q", "--no-ff", "-m", "m2", "other")  # local only, never pushed
    local_only = git(world.laptop, "rev-parse", "HEAD")
    code, _ = run(world, "deploy", local_only, remote_exec=local_remote_exec())
    assert code == 5 and not (world.rrepo / "z.txt").exists()
    assert unmerged != local_only


# 8
def test_adapter_none_with_merge_is_refused_before_anything(world, capsys):
    remote_branch(world)
    code, _ = run(world, "land", "work", "--title", "t", "--merge")
    assert code == 2 and origin_branches(world) == ["main"]
    assert "never merges" in capsys.readouterr().err


def test_merge_pins_sha_and_reads_state_back(world):
    remote_branch(world)
    world.cfg["forge_adapter"] = "gitlab-cli"
    forge = Forge(merged=True)
    code, out = run(world, "land", "work", "--title", "t", "--merge", forge=forge)
    assert code == 0 and "merged (read back)" in out
    merge = [c for c in forge.calls if c[1:3] == ["mr", "merge"]][0]
    head = git(world.origin, "rev-parse", "home/work")
    assert merge[merge.index("--sha") + 1] == head


def test_merge_not_confirmed_is_an_error(world):
    remote_branch(world)
    world.cfg["forge_adapter"] = "github-cli"
    forge = SimpleNamespace(calls=[])

    def f(argv):
        if argv[1:3] == ["pr", "create"]:
            return SimpleNamespace(returncode=0, stdout="https://forge.example/x/pull/7\n", stderr="")
        if argv[1:3] == ["pr", "merge"]:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout="OPEN\n", stderr="")

    assert run(world, "land", "work", "--title", "t", "--merge", forge=f)[0] == 5


# 9
def test_dry_run_writes_nothing_on_the_remote(world):
    sha = make_merge(world, {"a.txt": "v2\n", "new/b.txt": "b\n"})
    head_before = git(world.rrepo, "rev-parse", "HEAD")
    refs_before = git(world.rrepo, "for-each-ref")
    calls = []
    code, out = run(world, "deploy", sha, "--dry-run", remote_exec=local_remote_exec(calls))
    assert code == 0 and "OK a.txt" in out and "nothing written" in out
    assert (world.rrepo / "a.txt").read_text() == "v1\n" and not (world.rrepo / "new").exists()
    assert git(world.rrepo, "status", "--porcelain") == ""
    assert git(world.rrepo, "rev-parse", "HEAD") == head_before and git(world.rrepo, "for-each-ref") == refs_before
    assert "checkout" not in calls[0] and "fetch" not in calls[0]


# 10
@pytest.mark.parametrize("bad", ["my branch", "a..b", "-x", "a;b", "", "x" * 81, "a//b", "a/", "$(x)"])
def test_bad_branch_names_refused(world, bad):
    assert run(world, "plan", bad)[0] in (2,)
    assert run(world, "land", bad, "--title", "t")[0] == 2


def test_bad_sha_and_title(world):
    assert run(world, "deploy", "not-a-sha")[0] == 2
    assert run(world, "deploy", "zz" * 10)[0] == 2
    remote_branch(world)
    assert run(world, "land", "work", "--title", "bad\ntitle")[0] == 2
    assert run(world, "land", "work", "--title", "-x")[0] == 2


def test_never_pushes_main(world):
    remote_branch(world, name="main-fix")
    run(world, "land", "main-fix", "--title", "t")
    heads = {b: git(world.origin, "rev-parse", b) for b in origin_branches(world)}
    assert "main" in heads and git(world.origin, "rev-parse", "main") == git(world.laptop, "rev-parse", "origin/main")
    assert set(heads) == {"main", "home/main-fix"}


def test_unsafe_file_names_are_not_deployed(world):
    sha = make_merge(world, {"odd name.txt": "x\n", "ok.txt": "y\n"})
    code, out = run(world, "deploy", sha, remote_exec=local_remote_exec())
    assert "SKIP odd name.txt unsafe file name" in out
    assert (world.rrepo / "ok.txt").exists() and not (world.rrepo / "odd name.txt").exists()


def test_forge_runner_refuses_other_programs():
    with pytest.raises(PermissionError):
        bh._real_forge(["rm", "-rf", "x"])


def test_bad_config_values_refused(world):
    for k, v in (("main_ref", "main"), ("remote", "-oProxyCommand=x"), ("ref_namespace", "x"),
                 ("remote_repo", "rel/path"), ("forge_adapter", "curl")):
        cfg = dict(world.cfg, **{k: v})
        assert bh.main(["plan", "work"], cfg=cfg, out=lambda s: None) == 2
