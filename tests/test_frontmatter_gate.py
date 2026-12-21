# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/frontmatter_gate.py: each rule, licence comments, exemptions, staged mode, config, exit codes.

Temp trees and synthetic notes only. Git cases use a throwaway repository under tmp_path.

---
type: code
kind: test
purpose: Cover the frontmatter gate rules, exemptions, staged and tree modes, bad config and exit codes
status: active
pii: none
tags: [scope/tests, topic/brain, topic/commit-gate]
---
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import frontmatter_gate as fg  # noqa: E402
from conftest import run_git  # noqa: E402

GOOD = "---\ndate: 2026-01-02\ntype: reference\npii: none\ntags: [type/reference]\n---\n\n# Note\n"
CFG = {k: list(v) for k, v in fg.DEFAULT_CONFIG.items()}
LICENCE = ("<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->\n"
           "<!-- Copyright (c) 2026 Example -->\n<!-- SPDX-License-Identifier: MIT-0 -->\n")


def rules(text, committable=True):
    return sorted(v["rule"] for v in fg.check_text("brain/n.md", text, CFG, committable))


def note(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def git(root, *args):
    return run_git([*args], cwd=root, capture_output=True, text=True, check=True)


def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    return tmp_path


# ---------------------------------------------------------------- per-file rules
def test_clean_note_has_no_violations():
    assert rules(GOOD) == []


def test_no_frontmatter_fails_and_names_pii():
    assert rules("# Just a heading\n") == ["no-frontmatter", "pii-missing"]


def test_pii_missing_is_a_failure():
    assert rules(GOOD.replace("pii: none\n", "")) == ["pii-missing"]


def test_pii_empty_value_is_missing():
    assert rules(GOOD.replace("pii: none", "pii:")) == ["pii-missing"]


def test_pii_invalid_value():
    assert rules(GOOD.replace("pii: none", "pii: maybe")) == ["pii-invalid"]


def test_pii_is_case_exact():
    assert rules(GOOD.replace("pii: none", "pii: None")) == ["pii-invalid"]


@pytest.mark.parametrize("val", ["low", "high"])
def test_pii_low_or_high_fails_when_committable(val):
    assert rules(GOOD.replace("pii: none", f"pii: {val}")) == ["pii-not-committable"]


@pytest.mark.parametrize("val", ["low", "high"])
def test_pii_low_or_high_ok_when_not_committable(val):
    assert rules(GOOD.replace("pii: none", f"pii: {val}"), committable=False) == []


def test_quoted_pii_value_accepted():
    assert rules(GOOD.replace("pii: none", 'pii: "none"')) == []


def test_trailing_comment_on_pii_dropped():
    assert rules(GOOD.replace("pii: none", "pii: none   # reviewed")) == []


def test_duplicate_pii_key_is_not_trusted():
    out = rules(GOOD.replace("pii: none\n", "pii: none\npii: high\n"))
    assert "duplicate-key:pii" in out


@pytest.mark.parametrize("key", ["date", "type", "tags"])
def test_missing_required_key(key):
    lines = [ln for ln in GOOD.splitlines(True) if not ln.startswith(key + ":")]
    assert rules("".join(lines)) == [f"missing-key:{key}"]


def test_empty_value_counts_as_missing():
    assert rules(GOOD.replace("type: reference", "type:")) == ["missing-key:type"]


def test_block_list_tags_count_as_filled():
    text = GOOD.replace("tags: [type/reference]", "tags:\n  - type/reference\n  - scope/x")
    assert rules(text) == []


def test_empty_tags_without_items_missing():
    assert rules(GOOD.replace("tags: [type/reference]", "tags:")) == ["missing-key:tags"]


@pytest.mark.parametrize("d", ["2026-13-01", "26-01-02", "20260102", "tomorrow", "2026-02-30"])
def test_bad_date(d):
    assert rules(GOOD.replace("2026-01-02", d)) == ["bad-date"]


def test_unclosed_frontmatter_is_no_frontmatter():
    assert rules("---\ndate: 2026-01-02\npii: none\n# body\n") == ["no-frontmatter", "pii-missing"]


# ---------------------------------------------------------------- exemptions
def test_generated_true_waives_date_type_tags():
    assert rules("---\ngenerated: true\npii: none\n---\nbody\n") == []


def test_frontmatter_exempt_reason_waives():
    assert rules("---\nfrontmatter_exempt: imported vendor note\npii: none\n---\nx\n") == []


def test_exempt_never_waives_pii_missing():
    assert rules("---\ngenerated: true\n---\nx\n") == ["pii-missing"]
    assert rules("---\nfrontmatter_exempt: why\npii: bogus\n---\nx\n") == ["pii-invalid"]


def test_exempt_never_waives_committable_pii():
    assert rules("---\ngenerated: true\npii: high\n---\nx\n") == ["pii-not-committable"]


def test_generated_mapping_form_is_not_an_exemption():
    text = "---\ngenerated: {by: process:x, at: 2026-01-01}\npii: none\n---\nx\n"
    assert rules(text) == ["missing-key:date", "missing-key:tags", "missing-key:type"]


@pytest.mark.parametrize("val", ["false", "", "no"])
def test_falsey_exemption_does_not_exempt(val):
    text = f"---\nfrontmatter_exempt: {val}\npii: none\n---\nx\n"
    assert "missing-key:date" in rules(text)


# ---------------------------------------------------------------- licence comments and linearity
def test_licence_comment_before_frontmatter_is_skipped():
    assert rules(LICENCE + GOOD) == []


def test_multiline_licence_comment_is_skipped():
    block = "<!--\nSAMPLE CODE - for instruction purposes only.\nSPDX-License-Identifier: MIT-0\n-->\n"
    assert rules(block + GOOD) == []


def test_comment_hides_nothing_when_pii_inside_comment_only():
    text = "<!--\npii: none\n-->\n---\ndate: 2026-01-02\ntype: t\ntags: [a]\n---\n"
    assert rules(text) == ["pii-missing"]


def test_unclosed_comment_is_no_frontmatter_and_linear():
    text = "<!--" + "-" * 200000 + "\n"
    start = time.monotonic()
    assert fg.frontmatter_block(text) is None
    assert time.monotonic() - start < 1.0
    many = "<!--\n" * 20000
    start = time.monotonic()
    assert fg.frontmatter_block(many) is None
    assert time.monotonic() - start < 1.0


# ---------------------------------------------------------------- config
def test_missing_default_config_uses_defaults(tmp_path):
    assert fg.load_config(tmp_path)["brain_dirs"] == ["brain/**"]


def test_pii_cannot_be_removed_from_required_keys(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "frontmatter_gate.json").write_text(json.dumps({"required_keys": ["date"]}))
    assert "pii" in fg.load_config(tmp_path)["required_keys"]


@pytest.mark.parametrize("content", ["{not json", "[]", '{"brain_dirs": []}', '{"brain_dirs": "x"}',
                                     '{"allowed_pii": [1]}'])
def test_bad_config_exit_2(tmp_path, content, capsys):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "frontmatter_gate.json").write_text(content)
    note(tmp_path, "brain/a.md", GOOD)
    assert fg.main(["check", "--root", str(tmp_path)]) == 2


def test_explicit_missing_config_exit_2(tmp_path):
    assert fg.main(["check", "--root", str(tmp_path), "--config", str(tmp_path / "nope.json")]) == 2


def test_bad_arguments_exit_2(tmp_path):
    assert fg.main([]) == 2
    assert fg.main(["check", "--root", str(tmp_path / "missing")]) == 2
    assert fg.main(["check", "--bogus"]) == 2


def test_custom_brain_dirs_and_allowed_pii(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "frontmatter_gate.json").write_text(
        json.dumps({"brain_dirs": ["notes/"], "allowed_pii": ["none"]}))
    note(tmp_path, "notes/a.md", GOOD.replace("pii: none", "pii: low"))
    note(tmp_path, "brain/b.md", "no frontmatter\n")      # outside the configured dirs
    rep = fg.run_check(tmp_path, fg.load_config(tmp_path))
    assert [v["rule"] for v in rep["violations"]] == ["pii-invalid"]


# ---------------------------------------------------------------- tree mode
def test_clean_tree_exit_0(tmp_path, capsys):
    note(tmp_path, "brain/a.md", GOOD)
    assert fg.main(["check", "--root", str(tmp_path)]) == 0
    assert "1 file(s) checked, 0 violation(s)" in capsys.readouterr().out


def test_violations_exit_1_and_text_output(tmp_path, capsys):
    note(tmp_path, "brain/a.md", GOOD)
    note(tmp_path, "brain/b.md", "plain\n")
    assert fg.main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "brain/b.md: no-frontmatter" in out and "brain/b.md: pii-missing" in out


def test_json_output(tmp_path, capsys):
    note(tmp_path, "brain/b.md", "plain\n")
    assert fg.main(["check", "--root", str(tmp_path), "--json"]) == 1
    rep = json.loads(capsys.readouterr().out)
    assert rep["checked"] == 1 and rep["exit"] == 1
    assert {v["rule"] for v in rep["violations"]} == {"no-frontmatter", "pii-missing"}


def test_empty_root_is_not_executed_exit_3(tmp_path, capsys):
    assert fg.main(["check", "--root", str(tmp_path)]) == 3
    assert "NOT EXECUTED" in capsys.readouterr().out


def test_markdown_outside_brain_dirs_is_not_checked(tmp_path):
    note(tmp_path, "docs/a.md", "plain\n")
    assert fg.main(["check", "--root", str(tmp_path)]) == 3


def test_non_git_tree_treats_low_note_as_committable(tmp_path):
    note(tmp_path, "brain/a.md", GOOD.replace("pii: none", "pii: low"))
    assert fg.main(["check", "--root", str(tmp_path)]) == 1


def test_gitignored_low_note_is_fine_in_a_repo(tmp_path):
    repo(tmp_path)
    (tmp_path / ".gitignore").write_text("brain/private/\n")
    note(tmp_path, "brain/private/p.md", GOOD.replace("pii: none", "pii: high"))
    note(tmp_path, "brain/a.md", GOOD)
    rep = fg.run_check(tmp_path, CFG)
    assert rep["exit"] == 0 and rep["checked"] == 1


def test_untracked_unignored_low_note_fails_in_a_repo(tmp_path):
    repo(tmp_path)
    note(tmp_path, "brain/p.md", GOOD.replace("pii: none", "pii: high"))
    assert fg.run_check(tmp_path, CFG)["exit"] == 1


def test_symlink_is_not_followed(tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("plain\n")
    root = tmp_path / "r"
    (root / "brain").mkdir(parents=True)
    note(root, "brain/a.md", GOOD)
    (root / "brain" / "link.md").symlink_to(outside)
    rep = fg.run_check(root, CFG)
    assert rep["checked"] == 1 and rep["exit"] == 0


# ---------------------------------------------------------------- staged mode
def test_staged_reads_the_staged_blob_not_the_worktree(tmp_path):
    repo(tmp_path)
    note(tmp_path, "brain/a.md", "plain\n")
    git(tmp_path, "add", "brain/a.md")
    note(tmp_path, "brain/a.md", GOOD)                     # fixed after staging: the blob is still bad
    rep = fg.run_check(tmp_path, CFG, staged=True)
    assert rep["exit"] == 1
    assert {v["rule"] for v in rep["violations"]} == {"no-frontmatter", "pii-missing"}


def test_staged_ignores_unstaged_bad_files(tmp_path):
    repo(tmp_path)
    note(tmp_path, "brain/a.md", GOOD)
    note(tmp_path, "brain/bad.md", "plain\n")
    git(tmp_path, "add", "brain/a.md")
    assert fg.main(["check", "--root", str(tmp_path), "--staged"]) == 0


def test_staged_low_note_fails(tmp_path):
    repo(tmp_path)
    note(tmp_path, "brain/a.md", GOOD.replace("pii: none", "pii: low"))
    git(tmp_path, "add", "-f", "brain/a.md")
    rep = fg.run_check(tmp_path, CFG, staged=True)
    assert [v["rule"] for v in rep["violations"]] == ["pii-not-committable"]


def test_staged_nothing_staged_is_exit_3(tmp_path):
    repo(tmp_path)
    note(tmp_path, "brain/a.md", GOOD)
    assert fg.main(["check", "--root", str(tmp_path), "--staged"]) == 3


def test_staged_outside_a_repo_is_exit_3(tmp_path):
    note(tmp_path, "brain/a.md", GOOD)
    assert fg.main(["check", "--root", str(tmp_path), "--staged"]) == 3


def test_staged_with_licence_comment(tmp_path):
    repo(tmp_path)
    note(tmp_path, "brain/a.md", LICENCE + GOOD)
    git(tmp_path, "add", "brain/a.md")
    assert fg.main(["check", "--root", str(tmp_path), "--staged"]) == 0


# ---------------------------------------------------------------- the shipped kit
def test_shipped_kit_brain_is_clean():
    rep = fg.run_check(ROOT, fg.load_config(ROOT))
    assert rep["violations"] == [] and rep["exit"] == 0


def _kit_copy(tmp_path):
    """Copy the shipped brain and config under a path that has a `build` component."""
    import shutil
    dst = tmp_path / "build" / "kit"
    shutil.copytree(ROOT / "brain", dst / "brain")
    shutil.copytree(ROOT / "config", dst / "config")
    return dst


def test_shipped_brain_is_clean_from_a_path_with_a_build_folder(tmp_path):
    dst = _kit_copy(tmp_path)
    assert fg.main(["check", "--root", str(dst)]) == 0


def test_root_inside_a_gitignored_build_folder_is_walked_not_skipped(tmp_path):
    repo(tmp_path)
    (tmp_path / ".gitignore").write_text("build/\n")
    dst = _kit_copy(tmp_path)
    assert fg.main(["check", "--root", str(dst)]) == 0
    note(dst, "brain/bad.md", "no front matter\n")      # an ignored root is still checked, not waved through
    assert fg.main(["check", "--root", str(dst)]) == 1


def test_empty_root_in_a_gitignored_build_folder_is_still_exit_3(tmp_path):
    repo(tmp_path)
    (tmp_path / ".gitignore").write_text("build/\n")
    empty = tmp_path / "build" / "empty"
    empty.mkdir(parents=True)
    assert fg.main(["check", "--root", str(empty)]) == 3
