# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Installer round trips: dry run writes nothing, re-run is a no-op, edits survive re-install + uninstall.

---
type: test
kind: unit
purpose: Test installer round trips: dry run writes nothing, re-run is a no-op, edits survive
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent


def run(*args):
    return run_python([str(KIT / "install.py"), *args], capture_output=True, text=True)


def test_dry_run_writes_nothing(tmp_path):
    assert run("--profile", "assistant", "--target", str(tmp_path)).returncode == 0
    assert list(tmp_path.iterdir()) == []


def test_reinstall_is_noop_and_edits_survive_uninstall(tmp_path):
    assert run("--profile", "assistant", "--target", str(tmp_path), "--apply").returncode == 0
    second = run("--profile", "assistant", "--target", str(tmp_path))
    assert " 0 new" in second.stdout and " 0 you changed" in second.stdout
    edited = tmp_path / ".kiro" / "steering" / "brain.md"
    edited.write_text(edited.read_text() + "\nmy local rule\n")
    assert run("--profile", "assistant", "--target", str(tmp_path), "--apply").returncode == 0
    assert (tmp_path / ".kiro" / "steering" / "brain.md.kit-new").exists()
    out = run("--uninstall", "--target", str(tmp_path), "--apply")
    assert out.returncode == 0
    assert edited.exists() and "my local rule" in edited.read_text()
    assert not (tmp_path / "gate-tools.json").exists()


def test_refuses_to_install_into_kit_checkout():
    assert run("--profile", "assistant", "--target", str(KIT), "--apply").returncode == 2


def test_smoke_reports_missing_install(tmp_path):
    out = run_python([str(KIT / "smoke.py"), "--target", str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 2 and "no installed harness" in out.stdout


# ------------------------------------------------------------------ T010/T011/T012 installer fixes

import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402

import pytest  # noqa: E402
from conftest import run_git, run_python  # noqa: E402


def git_repo(path):
    run_git(["init", "-q", str(path)], check=True)
    return path


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_")}
    env.update(extra)
    return env


def test_gitignore_entries_are_appended_never_removed(tmp_path):
    (tmp_path / ".gitignore").write_text("node_modules/\nlogs/\n")
    assert run("--profile", "assistant", "--target", str(tmp_path), "--apply").returncode == 0
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    for want in ("node_modules/", "logs/", "/logs/", "/.harness/", "/state/", ".kiro/retro/",
                 "__pycache__/"):
        assert want in lines, want
    assert lines.count("logs/") == 1 and lines.count("/logs/") == 1   # the user's own line is kept
    before = (tmp_path / ".gitignore").read_text()
    out = run("--profile", "assistant", "--target", str(tmp_path), "--apply")
    assert "0 line(s) to append" in out.stdout and (tmp_path / ".gitignore").read_text() == before
    run("--uninstall", "--target", str(tmp_path), "--apply")
    assert (tmp_path / ".gitignore").read_text() == before        # uninstall keeps the lines


@pytest.mark.parametrize("profile", ["assistant", "coder"])
def test_gitignore_keeps_local_only_files_out_of_git_in_every_profile(tmp_path, profile):
    assert run("--profile", profile, "--target", str(tmp_path), "--apply").returncode == 0
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    for want in ("/tmp/", "config/user.yaml", "brain/knowledgebases/*-pulse.md",
                 "brain/knowledgebases/task-radar.md", "brain/knowledgebases/source-health.md"):
        assert want in lines, want


def test_pre_commit_is_a_hash_pinned_copy(tmp_path):
    repo = git_repo(tmp_path)
    assert run("--profile", "coder", "--target", str(repo), "--apply").returncode == 0
    hook = repo / ".git/hooks/pre-commit"
    assert hook.is_file() and not hook.is_symlink() and os.access(hook, os.X_OK)
    assert hook.read_bytes() == (KIT / "hooks/git/pre-commit").read_bytes()
    rec = json.loads((repo / ".harness/install.json").read_text())
    assert rec["git_hooks"][".git/hooks/pre-commit"] == hashlib.sha256(hook.read_bytes()).hexdigest()
    assert run("--uninstall", "--target", str(repo), "--apply").returncode == 0
    assert not hook.exists()


def test_modified_pre_commit_is_kept_on_uninstall(tmp_path):
    repo = git_repo(tmp_path)
    run("--profile", "coder", "--target", str(repo), "--apply")
    hook = repo / ".git/hooks/pre-commit"
    hook.write_text(hook.read_text() + "\n# my addition\n")
    out = run("--uninstall", "--target", str(repo), "--apply")
    assert hook.exists() and "kept" in out.stdout


def test_old_symlinked_hook_is_replaced_by_a_copy(tmp_path):
    repo = git_repo(tmp_path)
    (repo / ".git/hooks/pre-commit").symlink_to("../../hooks/git/pre-commit")
    out = run("--profile", "coder", "--target", str(repo), "--apply")
    hook = repo / ".git/hooks/pre-commit"
    assert "replaced with a copy" in out.stdout and hook.is_file() and not hook.is_symlink()


def test_foreign_hook_is_left_alone(tmp_path):
    repo = git_repo(tmp_path)
    (repo / ".git/hooks/pre-commit").write_text("#!/bin/sh\nexit 0\n")
    out = run("--profile", "coder", "--target", str(repo), "--apply")
    assert "existing hook kept" in out.stdout
    assert (repo / ".git/hooks/pre-commit").read_text() == "#!/bin/sh\nexit 0\n"


def _stage_secret(repo):
    (repo / "leak.txt").write_text("k=AKIA" + "Q7" * 8 + "\n")
    run_git(["-C", str(repo), "add", "leak.txt"], check=True)


def test_installed_pre_commit_blocks_and_ignores_outside_harness_home(tmp_path):
    repo = git_repo(tmp_path / "repo")
    run("--profile", "coder", "--target", str(repo), "--apply")
    _stage_secret(repo)
    fake = tmp_path / "evil"
    (fake / "hooks/lib").mkdir(parents=True)
    (fake / "hooks/lib/scan.py").write_text("import sys\nsys.exit(0)\n")   # would allow anything
    r = subprocess.run(["sh", str(repo / ".git/hooks/pre-commit")], cwd=repo, capture_output=True,
                       text=True, timeout=60,
                       env=clean_env(HARNESS_HOME=str(fake), HARNESS_SKIP_WIRED="1",
                                     HARNESS_CONFIG_DIR=str(fake)))
    assert r.returncode != 0 and "ignoring HARNESS_HOME outside the repo" in r.stderr
    assert "cloud access key id" in r.stderr                 # the repo's own scanner ran


def test_installed_pre_commit_honours_harness_home_inside_repo(tmp_path):
    repo = git_repo(tmp_path / "repo")
    run("--profile", "coder", "--target", str(repo), "--apply")
    _stage_secret(repo)
    r = subprocess.run(["sh", str(repo / ".git/hooks/pre-commit")], cwd=repo, capture_output=True,
                       text=True, timeout=60,
                       env=clean_env(HARNESS_HOME=str(repo), HARNESS_SKIP_WIRED="1"))
    assert r.returncode != 0 and "ignoring" not in r.stderr and "cloud access key id" in r.stderr


def test_install_records_protected_digests_and_reinstall_accepts_edits(tmp_path):
    sys.path.insert(0, str(KIT / "hooks" / "lib"))
    import integrity
    run("--profile", "assistant", "--target", str(tmp_path), "--apply")
    rec = json.loads((tmp_path / ".harness/install.json").read_text())
    assert "gate-tools.json" in rec["protected"] and "hooks/outbound_gate.py" in rec["protected"]
    assert "config/commit-gate.json" in rec["protected"]
    os.environ.pop("HARNESS_ALLOW_LOCAL_EDITS", None)
    assert integrity.changed_files(tmp_path) == []
    cfg = tmp_path / "config/commit-gate.json"
    cfg.write_text(cfg.read_text().replace('"skip_paths": []', '"skip_paths": ["x/"]'))
    assert integrity.changed_files(tmp_path) == ["config/commit-gate.json"]
    run("--profile", "assistant", "--target", str(tmp_path), "--apply")
    assert integrity.changed_files(tmp_path) == []


def test_manifest_mismatch_refuses(tmp_path):
    files = {"gate-tools.json": "0" * 64}
    mf = tmp_path / "kit.MANIFEST.json"
    mf.write_text(json.dumps({"files": files}))
    target = tmp_path / "t"
    target.mkdir()
    out = run("--profile", "assistant", "--target", str(target), "--manifest", str(mf), "--apply")
    assert out.returncode == 2 and "does not match" in out.stdout
    assert list(target.iterdir()) == []
    digest = hashlib.sha256((KIT / "gate-tools.json").read_bytes()).hexdigest()
    mf.write_text(json.dumps({"files": {"gate-tools.json": digest}}))
    out = run("--profile", "assistant", "--target", str(target), "--manifest", str(mf))
    assert out.returncode == 0 and "Kit matches" in out.stdout


def _smoke(target, env=None):
    return run_python([str(KIT / "smoke.py"), "--target", str(target)],
                          capture_output=True, text=True, timeout=300, env=env or clean_env())


def test_smoke_exercises_egress_and_self_protection(tmp_path):
    repo = git_repo(tmp_path / "repo")
    assert run("--profile", "coder", "--target", str(repo), "--apply").returncode == 0
    man = repo / ".kiro/hooks/egress-gate.json"
    doc = json.loads(man.read_text())
    doc["hooks"][0]["enabled"] = True
    man.write_text(json.dumps(doc, indent=2))
    out = _smoke(repo)
    assert out.returncode == 0, out.stdout + out.stderr
    assert " 0 failed" in out.stdout
    gt = repo / "gate-tools.json"
    gt.write_text(gt.read_text().replace('"email_draft",', '"email_draft", "send_email",', 1))
    out = _smoke(repo)
    assert out.returncode == 1 and "changed since install" in out.stdout


def test_smoke_reports_broken_egress_gate(tmp_path):
    repo = git_repo(tmp_path / "repo")
    run("--profile", "coder", "--target", str(repo), "--apply")
    man = repo / ".kiro/hooks/egress-gate.json"
    doc = json.loads(man.read_text())
    doc["hooks"][0]["enabled"] = True
    doc["hooks"][0]["action"]["command"] = "python3 -c 'import sys; sys.exit(0)'"
    man.write_text(json.dumps(doc, indent=2))
    out = _smoke(repo)
    assert out.returncode == 1 and "egress-gate" in out.stdout


def test_install_refuses_to_write_through_a_symlink_out_of_the_target(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    target = tmp_path / "proj"
    target.mkdir()
    (target / ".kiro").symlink_to(outside, target_is_directory=True)
    r = run("--profile", "assistant", "--target", str(target), "--apply")
    assert r.returncode == 2 and "outside" in r.stdout
    assert not any(outside.iterdir())


def test_smoke_never_overwrites_an_existing_secret_file(tmp_path):
    assert run("--profile", "coder", "--target", str(tmp_path), "--apply").returncode == 0
    mine = tmp_path / "smoke-secret.txt"
    mine.write_text("my own file\n")
    out = run_python([str(KIT / "smoke.py"), "--target", str(tmp_path)],
                         capture_output=True, text=True)
    assert out.returncode == 2 and mine.read_text() == "my own file\n"


def _fake_kiro(tmp_path, engine_line):
    """A kiro-cli stand-in on PATH that answers `settings chat.agentEngine` with engine_line."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    fake = bin_dir / "kiro-cli"
    fake.write_text(f"#!/bin/sh\necho '{engine_line}'\n")
    fake.chmod(0o755)
    return clean_env(PATH=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")


def test_smoke_warns_when_headless_runs_would_use_v2(tmp_path):
    repo = git_repo(tmp_path / "repo")
    assert run("--profile", "coder", "--target", str(repo), "--apply").returncode == 0
    out = _smoke(repo, env=_fake_kiro(tmp_path, "v2 (global)"))
    assert out.returncode == 0, out.stdout + out.stderr       # a warning, not a failure
    assert "WARN chat.agentEngine is 'v2 (global)'" in out.stdout and "--agent-engine v3" in out.stdout


def test_smoke_is_quiet_when_engine_is_v3(tmp_path):
    repo = git_repo(tmp_path / "repo")
    assert run("--profile", "coder", "--target", str(repo), "--apply").returncode == 0
    out = _smoke(repo, env=_fake_kiro(tmp_path, "v3 (global)"))
    assert out.returncode == 0 and "WARN" not in out.stdout


def test_only_profile_skills_are_loaded_the_rest_are_available(tmp_path):
    assert run("--profile", "coder", "--target", str(tmp_path), "--apply").returncode == 0
    on = sorted(p.name for p in (tmp_path / ".kiro" / "skills").iterdir() if p.is_dir())
    assert on == ["code-review", "verification-gate"]
    avail = {p.name for p in (tmp_path / ".kiro" / "skills-available").iterdir()}
    assert "communication-gate" in avail and "code-review" not in avail
    assert (tmp_path / ".kiro/skills-available/communication-gate/SKILL.md").is_file()
    out = run("--uninstall", "--target", str(tmp_path), "--apply")
    assert out.returncode == 0
    assert not (tmp_path / ".kiro" / "skills-available").exists()
    assert not (tmp_path / ".kiro" / "skills").exists()


def test_dry_run_lists_profile_skills(tmp_path):
    out = run("--profile", "assistant", "--target", str(tmp_path))
    assert "skills on: communication-gate" in out.stdout


def test_dry_run_reports_an_existing_pre_commit_hook_it_will_keep(tmp_path):
    repo = git_repo(tmp_path)
    (repo / ".git/hooks/pre-commit").write_text("#!/bin/sh\nexit 0\n")
    out = run("--profile", "coder", "--target", str(repo))
    assert "existing different hook will be KEPT" in out.stdout and "will be copied" not in out.stdout
    clean = git_repo(tmp_path / "clean")
    assert "git hook pre-commit: will be copied (sha256 recorded)" in run(
        "--profile", "coder", "--target", str(clean)).stdout


def test_smoke_fails_when_gate_exists_but_canary_is_missing(tmp_path):
    repo = git_repo(tmp_path / "repo")
    assert run("--profile", "coder", "--target", str(repo), "--apply").returncode == 0
    assert (repo / "utils" / "canary.py").exists()
    (repo / "utils" / "canary.py").unlink()
    out = _smoke(repo)
    assert out.returncode == 1 and "canary missing" in out.stdout


# ------------------------------------------------------------------ final gate F1 (privacy)

def test_kit_unignore_lines_are_never_appended_to_a_target(tmp_path):
    assert run("--profile", "assistant", "--target", str(tmp_path), "--apply").returncode == 0
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    assert not [ln for ln in lines if ln.startswith("!")]
    (tmp_path / ".gitignore").write_text("/brain/people/\n")
    run("--profile", "coder", "--target", str(tmp_path), "--apply")
    assert "/brain/people/" in (tmp_path / ".gitignore").read_text().splitlines()
    assert not [ln for ln in (tmp_path / ".gitignore").read_text().splitlines() if ln.startswith("!")]


@pytest.mark.parametrize("profile", ["assistant", "coder"])
def test_pii_high_people_note_with_email_is_blocked_at_commit(tmp_path, profile):
    repo = git_repo(tmp_path)
    assert run("--profile", profile, "--target", str(repo), "--apply").returncode == 0
    note = repo / "brain" / "people" / "someone.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("---\ntype: person\npii: high\n---\nsomeone@" + "customer-corp.org\n")
    run_git(["-C", str(repo), "add", "-f", "brain/people/someone.md"], check=True)
    res = run_git(["-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                   "commit", "-m", "x"])
    assert res.returncode != 0
