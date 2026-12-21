# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/prompt_lint.py (advisory prompt/skill/steering linter).

---
type: test
kind: unit
purpose: Test the advisory prompt, skill and steering linter in utils/prompt_lint.py
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils import prompt_lint as pl  # noqa: E402


def _skill(tmp_path: Path, folder: str, fm: str, body: str = "# Title\n\nDo the thing.\n") -> Path:
    d = tmp_path / folder
    d.mkdir()
    p = d / "SKILL.md"
    p.write_text(f"---\n{fm}\n---\n{body}")
    return p


@pytest.fixture
def cfg():
    return pl.load_config()


def test_good_skill_is_clean(tmp_path, cfg):
    p = _skill(tmp_path, "good-skill", 'name: good-skill\ndescription: "Does X. Use when: the user asks for X."')
    assert pl.lint_file(p, cfg) == []


def test_name_must_match_folder(tmp_path, cfg):
    p = _skill(tmp_path, "folder-a", 'name: other-name\ndescription: "Use when: X."')
    assert [f.rule for f in pl.lint_file(p, cfg)] == ["SK1"]


def test_description_needs_when_and_length(tmp_path, cfg):
    long = "x" * 1100
    p = _skill(tmp_path, "s", f'name: s\ndescription: "{long}"')
    rules = sorted(f.rule for f in pl.lint_file(p, cfg))
    assert rules == ["SK2", "SK2"]


def test_body_line_limit(tmp_path, cfg):
    p = _skill(tmp_path, "s", 'name: s\ndescription: "Use when: X."', body="line\n" * 600)
    assert "SK3" in [f.rule for f in pl.lint_file(p, cfg)]


def test_reference_without_toc(tmp_path, cfg):
    p = _skill(tmp_path, "s", 'name: s\ndescription: "Use when: X."')
    (p.parent / "ref.md").write_text("plain line\n" * 150)
    assert "SK4" in [f.rule for f in pl.lint_file(p, cfg)]


def test_emphasis_density_flags_shouting(tmp_path, cfg):
    body = "You MUST do it. NEVER skip. ALWAYS check. CRITICAL rule. MANDATORY step. " * 3
    p = tmp_path / "w.md"
    p.write_text(body)
    assert "EM1" in [f.rule for f in pl.lint_file(p, cfg)]


def test_calm_text_not_flagged(tmp_path, cfg):
    p = tmp_path / "w.md"
    p.write_text("Use the search tool when the user asks about recent work. " * 40 + "You MUST verify.")
    assert pl.lint_file(p, cfg) == []


def test_missing_path_flagged_but_placeholders_skipped(tmp_path, cfg):
    p = tmp_path / "w.md"
    p.write_text("Run `utils/definitely_not_here_xyz.py` and write `docs/session-YYYY-MM-DD.md`.\n"
                 "Engine: `utils/prompt_lint.py`.")
    found = [f.detail for f in pl.lint_file(p, cfg) if f.rule == "PA1"]
    assert found == ["referenced path not found: utils/definitely_not_here_xyz.py"]


def test_kill_switch(monkeypatch, tmp_path):
    p = tmp_path / "w.md"
    p.write_text("MUST MUST MUST MUST MUST MUST")
    monkeypatch.setenv("HARNESS_PROMPT_LINT", "0")
    assert pl.run([str(p)]) == []


def test_kit_has_no_stale_path_references(cfg):
    """Every backticked path in the kit's skills, steering, agents, workflows and prompts exists,
    or is declared optional in docs/DEPENDENCIES.md, or is listed in config/prompt-lint.json."""
    found = [f for f in pl.run([".kiro/skills", ".kiro/steering", ".kiro/agents", "workflows", "prompts"])
             if f.rule == "PA1" and f.severity == "WARN"]
    assert found == []


def test_declared_optional_path_is_info(tmp_path, cfg):
    p = tmp_path / "w.md"
    p.write_text("Run `utils/web_report.py` to build it.\n")      # declared OPTIONAL in docs/DEPENDENCIES.md
    found = [(f.severity, f.detail) for f in pl.lint_file(p, cfg) if f.rule == "PA1"]
    assert found == [("INFO", "optional, not shipped (declared): utils/web_report.py")]


def test_agent_json_prompt_is_linted(tmp_path, cfg):
    d = tmp_path / "agents"
    d.mkdir()
    (d / "a.json").write_text('{"name": "a", "prompt": "Run `utils/nope_missing_zz.py` first."}')
    (d / "b.json").write_text("not json")
    files = pl.collect([str(d)])
    found = [f.rule for p in files for f in pl.lint_file(p, cfg)]
    assert found == ["PA1"]


def test_use_before_counts_as_when(tmp_path, cfg):
    # regression: bounded-test-runs says "Use BEFORE running any full test suite"
    p = _skill(tmp_path, "s", 'name: s\ndescription: "Bounds tests. Use BEFORE running any full suite."')
    assert pl.lint_file(p, cfg) == []


def test_retired_term_flagged_unless_line_is_history(tmp_path, cfg):
    p = tmp_path / "w.md"
    cfg["retired"] = {"terms": {"old-writer": "calliope"}}
    p.write_text("Step 3: delegate to old-writer for the email.\n"
                 "old-writer is RETIRED (2026-11-02); use calliope.\n"
                 "Use the old-writer-v2 helper.\n"
                 "~~call old-writer~~ (skip)\n")
    found = [f.detail for f in pl.lint_file(p, cfg) if f.rule == "RT1"]
    assert found == ["body line 1: 'old-writer' is retired -> calliope"]
