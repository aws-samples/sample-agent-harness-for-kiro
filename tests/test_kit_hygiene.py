# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Hygiene checks on the kit tree itself: executable bits, a self-contained clone, no enterprise paths, install pins.

---
type: code
kind: test
purpose: Keep the kit's file modes, clone-completeness, licence-path and version-pin rules from regressing
status: active
pii: none
tags: [scope/tests, topic/packaging]
---
"""
import os
import re
import shutil
import subprocess
from pathlib import Path
from conftest import run_git  # noqa: E402

KIT = Path(__file__).resolve().parent.parent
NAMED = ("scripts/thm", "scripts/run-tests.sh", "hooks/git/pre-commit")
SKIP = {"__pycache__", ".pytest_cache", "state", "logs", ".harness"}


def _files(*roots):
    for root in roots:
        for d, dirs, names in os.walk(KIT / root):
            dirs[:] = [x for x in dirs if x not in SKIP]
            for n in names:
                p = Path(d) / n
                if not p.is_symlink():
                    yield p


def test_every_shebang_file_in_hooks_scripts_utils_is_executable():
    bad = []
    for p in _files("hooks", "scripts", "utils"):
        with open(p, "rb") as h:
            if h.read(2) == b"#!" and not os.access(p, os.X_OK):
                bad.append(p.relative_to(KIT).as_posix())
    assert not bad, f"shebang files without the executable bit: {bad[:10]} ({len(bad)})"


def test_the_three_named_files_stay_executable():
    for rel in NAMED:
        p = KIT / rel
        assert p.is_file(), rel
        assert (p.stat().st_mode & 0o111) == 0o111, f"{rel} lost its executable bit"


def test_no_path_looks_like_litellm_enterprise_code():
    parts_bad = {"enterprise_hooks", "litellm_enterprise", "enterprise_ui"}
    bad = []
    for p in _files("."):
        parts = [x.lower() for x in p.relative_to(KIT).parts]
        if parts_bad & set(parts) or any(a == "litellm" and b == "enterprise" for a, b in zip(parts, parts[1:])):
            bad.append("/".join(parts))
    assert not bad, f"LiteLLM enterprise paths are commercially licensed and must not ship: {bad[:5]}"


def test_a_parent_gitignore_cannot_hide_the_brain_folders(tmp_path):
    """A plain clone or zip must carry brain/examples and its siblings even when the parent project ignores them."""
    repo = tmp_path / "parent"
    sub = repo / "kit"
    (sub / "brain").mkdir(parents=True)
    (repo / ".gitignore").write_text("examples/\npeople/\nprojects/\nmeeting-notes/\nreports/\n")
    shutil.copy(KIT / ".gitignore", sub / ".gitignore")
    run_git(["init", "-q"], cwd=repo, check=True)
    for name in ("examples", "people", "projects", "meeting-notes", "reports"):
        r = run_git(["check-ignore", "-q", f"kit/brain/{name}/x.md"], cwd=repo)
        assert r.returncode == 1, f"brain/{name} is ignored by a parent .gitignore"


def test_brain_examples_ship_in_the_tree():
    for rel in ("brain/examples", "brain/people/README.md", "brain/projects/README.md",
                "brain/meeting-notes/README.md", "brain/reports/README.md"):
        assert (KIT / rel).exists(), rel
    assert len(list((KIT / "brain" / "examples").glob("*.md"))) >= 10
    assert (KIT / "brain" / "examples" / "pulses" / "source-health.md").is_file()


def test_litellm_install_lines_pin_the_tested_version_with_the_a2a_flag():
    bad = []
    for p in list(_files("adapters", "docs")) + [KIT / "README.md", KIT / "THIRD_PARTY.md"]:
        if p.suffix not in (".md", ".py", ".sh", ".json", ".yaml"):
            continue
        for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search(r"uv tool install\s+'?litellm", ln) and not ("==1.114.0" in ln and "--with 'a2a-sdk==1.4.1'" in ln):
                bad.append(f"{p.relative_to(KIT)}:{i}")
    assert not bad, f"litellm install lines that miss the tested pins (litellm and a2a-sdk): {bad}"
