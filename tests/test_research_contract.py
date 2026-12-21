# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/research_contract.py: budgets, question splitting, answer checks, call guard.

---
type: code
kind: test
purpose: Cover caps, numbered answers, the flock'd call counter and the timeout path
status: draft
pii: none
tags: [scope/assistant]
---
"""
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import assistant_common as ac  # noqa: E402
import research_contract as rc  # noqa: E402
from conftest import run_python  # noqa: E402


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    return tmp_path


def test_caps():
    assert rc.caps("trusted") == (30, 600)
    assert rc.caps("nonsense") == (15, 300)
    assert rc.caps("default") == (15, 300)


def test_small_talk_keeps_default_tier():
    assert rc.caps("trusted", ask_type="small_talk") == (15, 300)
    cfg = ac.load_cfg()
    cfg["research"]["small_talk_uses_default"] = False
    assert rc.caps("trusted", cfg, ask_type="small_talk") == (30, 600)


def test_three_questions_split():
    assert len(rc.split_questions("What is A? Why is B so? And when does C ship?")) == 3


def test_numbered_items_split_and_single_question():
    assert rc.split_questions("Please check:\n1. the cost\n2) the region\n- the quota") == \
        ["the cost", "the region", "the quota"]
    assert rc.split_questions("Is it ready?") == ["Is it ready?"]
    assert rc.split_questions("no question here.") == []


def test_two_item_answer_numbered_is_clean():
    assert rc.check_answer("1. yes [E1]\n2. no [E2]", 2) == []


def test_missing_item_reported_and_gap_line_added():
    ans = "1. yes"
    assert "missing number 2" in rc.check_answer(ans, 2)
    qs = ["first q?", "second q?"]
    out = rc.finalize(ans, qs)
    assert "Not answered: question 2" in out and "question 1" not in out.split("Not answered")[1]


def test_single_question_with_numbering_is_flagged():
    assert "extra numbering" in rc.check_answer("1. the answer", 1)
    assert rc.check_answer("the answer", 1) == []


def test_extra_and_out_of_order_items():
    assert "extra items" in rc.check_answer("1. a\n2. b\n3. c", 2)
    assert "out of order" in rc.check_answer("2. b\n1. a", 2)


def test_evidence_citation_required_when_asked():
    assert "no evidence row cited" in rc.check_answer("the sky is blue", 1, require_evidence=True)
    assert rc.check_answer("the sky is blue [E3]", 1, require_evidence=True) == []


def test_guard_call_limit_three(tmp_path):
    c = tmp_path / "n.count"
    assert [rc.guard_call(c, 3, "fs_read") for _ in range(4)] == ["allow"] * 3 + ["deny"]


@pytest.mark.parametrize("content", ["abc", "-1", "1.5", "\x00"])
def test_corrupt_counter_denies(tmp_path, content):
    c = tmp_path / "n.count"
    c.write_text(content)
    assert rc.guard_call(c, 5) == "deny"


@pytest.mark.parametrize("tool", ["fs_write", "send_message", "post_message", "execute_bash", "createFile",
                                  "delete_file", "approve_item"])
def test_write_class_denied_even_at_zero(tmp_path, tool):
    c = tmp_path / "n.count"
    assert rc.guard_call(c, 99, tool) == "deny"
    assert not c.exists()


def test_read_tools_allowlist(tmp_path):
    c = tmp_path / "n.count"
    assert rc.guard_call(c, 9, "fs_read", read_tools=["fs_read"]) == "allow"
    assert rc.guard_call(c, 9, "wiki_lookup", read_tools=["fs_read"]) == "deny"


def test_concurrent_guard_never_exceeds_limit(tmp_path):
    c = tmp_path / "n.count"
    results = []

    def go():
        for _ in range(6):
            results.append(rc.guard_call(c, 7, "grep"))

    ts = [threading.Thread(target=go) for _ in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert results.count("allow") == 7 and int(c.read_text()) == 7


def test_timeout_keeps_partial_output_and_marks_incomplete(tmp_path):
    script = tmp_path / "slow.py"
    script.write_text("import sys,time\nprint('partial findings', flush=True)\ntime.sleep(30)\n")
    text, incomplete, res = rc.run_research([sys.executable, str(script)], 1)
    assert res.timed_out
    assert incomplete and "partial findings" in text and "incomplete: time budget" in text


def test_run_research_normal_path(tmp_path):
    script = tmp_path / "fast.py"
    script.write_text("print('done')\n")
    text, incomplete, res = rc.run_research([sys.executable, str(script)], 20)
    assert res.rc == 0
    assert not incomplete and text.strip() == "done"


def test_plan_has_rules_and_numbering_advice():
    p = rc.plan("trusted", "1. one\n2. two")
    assert p["calls"] == 30 and len(p["questions"]) == 2
    assert any("numbered" in r for r in p["prompt_rules"])


def run_cli(args, env=None):
    import os
    e = dict(os.environ, **(env or {}))
    return run_python([str(KIT / "utils" / "assistant" / "research_contract.py")] + args,
                          capture_output=True, text=True, env=e, timeout=60)


def test_cli_plan_and_guard(tmp_path, home):
    f = tmp_path / "ask.txt"
    f.write_text("Why? When?")
    r = run_cli(["plan", "--tier", "trusted", "--ask-file", str(f)])
    assert r.returncode == 0 and json.loads(r.stdout)["calls"] == 30
    c = tmp_path / "g.count"
    assert run_cli(["guard", "--counter", str(c), "--limit", "1"]).returncode == 0
    assert run_cli(["guard", "--counter", str(c), "--limit", "1"]).returncode == 3


def test_cli_missing_ask_file_is_usage_error(tmp_path):
    assert run_cli(["plan", "--ask-file", str(tmp_path / "none")]).returncode == 2


def test_cli_does_nothing_when_assistant_is_off(tmp_path, home):
    sys.path.insert(0, str(KIT / "hooks" / "lib"))
    import switch
    switch.set_off("assistant", root=home)
    r = run_cli(["guard", "--counter", str(tmp_path / "x"), "--limit", "1"])
    assert r.returncode == 0 and "assistant is off" in r.stdout
    assert not (tmp_path / "x").exists()
