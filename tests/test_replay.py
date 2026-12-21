# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/replay.py (temp directories, synthetic data only).

---
type: code
kind: test
purpose: Cover the rule judge, fake sender, isolation, frozen-regression baseline and malformed inputs
status: active
pii: none
tags: [scope/tests, topic/replay]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from utils import replay  # noqa: E402
from conftest import run_python  # noqa: E402

TOOL = ROOT / "utils" / "replay.py"
FIXTURE = ROOT / "tests" / "fixtures" / "replay_cases.example.json"


def case(cid="c1", text="hello there", **expect):
    return {"id": cid, "input": text, "history": [], "expect": expect or {"max_words": 50}}


def cli(*args, cwd=None):
    return run_python([str(TOOL), *map(str, args)], capture_output=True, text=True, timeout=60, cwd=cwd)


def write(tmp, cases, name="cases.json"):
    p = tmp / name
    p.write_text(json.dumps({"cases": cases}))
    return p


def test_judge_each_rule():
    assert replay.judge("Release checklist ready", {"must_contain": ["CHECKLIST"]}) == []
    assert replay.judge("nothing", {"must_contain": ["checklist"]})
    assert replay.judge("my password is x", {"must_not_contain": ["Password"]})
    assert replay.judge("one two three", {"max_words": 2})
    assert replay.judge("one two", {"max_words": 2}) == []
    assert replay.judge("Fixed it.", {"must_ask_when_unclear": True})
    assert replay.judge("Which thing do you mean?", {"must_ask_when_unclear": True}) == []


def test_shipped_fixture_passes_with_default_echo():
    r = cli(FIXTURE)
    assert r.returncode == 0 and r.stdout.count("PASS") == 3 and "3/3 cases pass" in r.stdout


def test_fake_sender_collects_when_function_returns_none():
    def talker(msg, history, send):
        send("first part")
        send("second part?")
    rows = replay.run([case(must_contain=["second part"], must_ask_when_unclear=True)], talker)
    assert rows[0]["passed"] and rows[0]["reply"] == "first part second part?"


def test_raising_reply_function_is_a_fail_not_a_crash():
    def boom(msg, history, send):
        raise RuntimeError("x")
    rows = replay.run([case()], boom)
    assert not rows[0]["passed"] and "raised RuntimeError" in rows[0]["why"][0]


def test_replay_state_is_isolated_and_env_restored(tmp_path, monkeypatch):
    real = tmp_path / "real"
    real.mkdir()
    monkeypatch.setenv("HARNESS_HOME", str(real))
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(real / "ledger"))
    seen = {}

    def writer(msg, history, send):
        seen["home"] = os.environ["HARNESS_HOME"]
        (Path(os.environ["HARNESS_LEDGER_DIR"]).parent / "touched").write_text("x")
        return "ok"
    replay.run([case()], writer)
    assert seen["home"] != str(real)
    assert list(real.iterdir()) == []
    assert os.environ["HARNESS_HOME"] == str(real)


def test_cli_fail_exit_code_and_reasons(tmp_path):
    p = write(tmp_path, [case("a", "hi", must_contain=["zzz"])])
    r = cli(p)
    assert r.returncode == 1 and "FAIL a: missing 'zzz'" in r.stdout


def test_custom_reply_function_by_module(tmp_path):
    (tmp_path / "myreply.py").write_text("def good(m, h, send):\n    return 'Which one do you mean?'\n")
    p = write(tmp_path, [case("q", "do the thing", must_ask_when_unclear=True)])
    assert cli(p, "--reply", "myreply:good", cwd=tmp_path).returncode == 0
    assert cli(p, "--reply", "myreply:nope", cwd=tmp_path).returncode == 2
    assert cli(p, "--reply", "badspec", cwd=tmp_path).returncode == 2


def test_frozen_regression_detected_then_clean(tmp_path):
    cases = write(tmp_path, [case("a", "hello", must_contain=["hello"]), case("b", "bye", must_contain=["bye"])])
    base = tmp_path / "base.json"
    assert cli(cases, "--baseline", base, "--update-baseline").returncode == 0
    assert json.loads(base.read_text())["passing"] == ["a", "b"]
    assert cli(cases, "--baseline", base, "--frozen").returncode == 0
    (tmp_path / "bad.py").write_text("def r(m, h, s):\n    return 'nothing useful'\n")
    r = cli(cases, "--baseline", base, "--frozen", "--reply", "bad:r", cwd=tmp_path)
    assert r.returncode == 1 and "REGRESSION a" in r.stdout and "REGRESSION b" in r.stdout


def test_frozen_ignores_cases_that_never_passed_and_catches_missing(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(json.dumps({"passing": ["a"]}))
    only_b = write(tmp_path, [case("b", "x", must_contain=["nope"])])
    r = cli(only_b, "--baseline", base, "--frozen")
    assert r.returncode == 1 and "REGRESSION a" in r.stdout and "missing" in r.stdout
    base.write_text(json.dumps({"passing": []}))
    assert cli(only_b, "--baseline", base, "--frozen").returncode == 0  # b fails but was never passing


def test_frozen_without_baseline_is_not_executed(tmp_path):
    cases = write(tmp_path, [case()])
    assert cli(cases, "--frozen").returncode == 3
    r = cli(cases, "--frozen", "--baseline", tmp_path / "missing.json")
    assert r.returncode == 3 and "NOT EXECUTED" in r.stderr


def test_malformed_cases_and_baseline_exit_2(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    r = cli(bad)
    assert r.returncode == 2 and "malformed JSON" in r.stderr
    for doc in ({"cases": []}, {"cases": [{"id": "a", "input": "x", "expect": {"typo_key": 1}}]},
                {"cases": [{"id": "a", "input": "x", "expect": {"max_words": "ten"}}]},
                {"cases": [{"id": "a", "input": "x", "expect": {"must_contain": [""]}}]},
                {"cases": [case("a"), case("a")]}, {"cases": [{"id": "a", "input": 5, "expect": {"max_words": 1}}]}):
        bad.write_text(json.dumps(doc))
        assert cli(bad).returncode == 2, doc
    good = write(tmp_path, [case()])
    base = tmp_path / "base.json"
    base.write_text("[]")
    assert cli(good, "--baseline", base, "--frozen").returncode == 2
    assert cli(good, "--update-baseline").returncode == 2
    assert cli(tmp_path / "nope.json").returncode == 2
