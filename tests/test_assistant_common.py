# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/assistant_common.py and config/assistant.json.

---
type: code
kind: test
purpose: Cover config merging, argv validation, the process runner and the shipped default config
status: draft
pii: none
tags: [scope/assistant]
---
"""
import json
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import assistant_common as ac  # noqa: E402


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))


def test_shipped_config_is_valid_json_and_inert():
    data = json.loads((KIT / "config" / "assistant.json").read_text())
    assert data["pipeline"]["enabled"] is False and data["review"]["reviewers"] == []
    assert data["assistant"]["chat_adapter"] == "" and data["controls"]["honour_hold_for_assistant"] is False
    assert data["research"]["tiers"]["trusted"] == {"calls": 30, "seconds": 600}


def test_missing_and_bad_config_mean_defaults(tmp_path):
    assert ac.load_cfg()["pipeline"]["enabled"] is False
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "assistant.json").write_text("{broken")
    assert ac.load_cfg()["pipeline"]["enabled"] is False


def test_partial_config_merges_over_defaults(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "assistant.json").write_text(json.dumps({"review": {"pass_score": 4.9}}))
    cfg = ac.load_cfg()
    assert cfg["review"]["pass_score"] == 4.9 and cfg["review"]["min_dim"] == 4


def test_custom_tiers_replace_rather_than_merge(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "assistant.json").write_text(json.dumps({"research": {"tiers": {"vip": {"calls": 5, "seconds": 9}}}}))
    assert set(ac.load_cfg()["research"]["tiers"]) == {"vip"}


@pytest.mark.parametrize("argv", [[], None, "ls", [""], ["bash", "-c", "x"], ["/bin/sh"], ["a\x00b"], [1], [" ls"]])
def test_bad_argv_refused(argv):
    with pytest.raises(ValueError):
        ac.safe_argv(argv)


def test_good_argv_passes():
    assert ac.safe_argv([sys.executable, "-V"])[1] == "-V"


def test_runner_captures_output_and_reports_missing_and_timeout(tmp_path):
    ok = ac.subprocess_runner([sys.executable, "-c", "import sys; print(sys.stdin.read().upper())"], "abc", timeout=30)
    assert ok.rc == 0 and ok.stdout.strip() == "ABC"
    assert ac.subprocess_runner([str(tmp_path / "nope")], timeout=5).missing
    slow = ac.subprocess_runner([sys.executable, "-c", "import time; print('a', flush=True); time.sleep(20)"], timeout=1)
    assert slow.timed_out and "a" in slow.stdout


def test_minimal_env_has_no_inherited_secrets(monkeypatch):
    monkeypatch.setenv("TOKEN_X_FOR_TEST", "v")
    env = ac.minimal_env({"A": "1"}, pass_names=["NOT_SET"])
    assert "TOKEN_X_FOR_TEST" not in env and env["A"] == "1" and "PATH" in env
    monkeypatch.setenv("PASS_ME", "yes")
    assert ac.minimal_env(None, ["PASS_ME"])["PASS_ME"] == "yes"
