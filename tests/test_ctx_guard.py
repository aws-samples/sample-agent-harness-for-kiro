# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/ctx_guard.py (temp directories, synthetic data only).

---
type: code
kind: test
purpose: Cover tiers, fire-once per crossing, re-arm after a drop, bad readings, per-session state and the CLI
status: active
pii: none
tags: [scope/tests, topic/master-session]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import ctx_guard as g  # noqa: E402
from conftest import run_python  # noqa: E402


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "ROOT", tmp_path)
    (tmp_path / "config").mkdir()
    return tmp_path


@pytest.mark.parametrize("pct,want", [(0, "ok"), (69.9, "ok"), (70, "warn"), (84, "warn"), (85, "act"), (100, "act")])
def test_tiers(home, pct, want):
    assert g.tier(pct) == want


def test_fires_once_per_crossing(home):
    assert g.check(50) is None
    assert "70%" in g.check(70)
    assert g.check(72) is None
    assert g.check(79) is None
    assert "85%" in g.check(85)
    assert g.check(90) is None


def test_two_tiers_at_once_only_highest_speaks(home):
    line = g.check(90)
    assert "90%" in line
    assert g.check(91) is None


def test_reset_when_percent_drops(home):
    g.check(75)
    assert g.check(72) is None
    assert g.check(55) is None      # below warn minus margin: re-armed
    assert g.check(71) is not None  # fires again


def test_wobble_inside_margin_does_not_repeat(home):
    g.check(71)
    for p in (66, 71, 64, 72):
        assert g.check(p) is None


def test_act_rearms_but_warn_stays_fired(home):
    g.check(90)
    assert g.check(70) is None
    assert g.check(60) is None
    assert g.check(86) is not None


@pytest.mark.parametrize("bad", [None, "abc", float("nan"), float("inf"), -1, 101, "", [], {}])
def test_bad_readings_never_fire_or_reset(home, bad):
    g.check(75)
    assert g.check(bad) is None
    assert g.check(75) is None  # still fired: the bad reading did not reset
    assert g.tier(bad) == "ok"


def test_sessions_are_independent(home):
    assert g.check(75, "a") is not None
    assert g.check(75, "b") is not None
    assert g.check(75, "a") is None


def test_corrupt_state_file_means_empty(home):
    p = home / ".harness"
    p.mkdir()
    (p / "ctx-guard.json").write_text("{nope")
    assert g.check(75) is not None
    (p / "ctx-guard.json").write_text(json.dumps(["list", "not", "dict"]))
    assert g.check(75) is not None
    (p / "ctx-guard.json").write_text(json.dumps({"default": "warn"}))
    assert g.check(75) is not None


def test_session_id_is_sanitised(home):
    g.check(75, "../../etc/x y")
    st = json.loads((home / ".harness" / "ctx-guard.json").read_text())
    assert list(st) == [".._.._etc_x_y"]


def test_config_thresholds_and_invalid_fallback(home):
    (home / "config" / "ctx.json").write_text(json.dumps({"tiers": {"warn": 50, "act": 60}, "rearm_points": 5}))
    assert g.tier(55) == "warn" and g.tier(60) == "act"
    (home / "config" / "ctx.json").write_text(json.dumps({"tiers": {"warn": 90, "act": 10}}))
    assert g.tier(75) == "warn"  # inverted tiers ignored, defaults used
    (home / "config" / "ctx.json").write_text("garbage")
    assert g.tier(86) == "act"


def test_cli(tmp_path):
    env = dict(os.environ, HARNESS_HOME=str(tmp_path))
    run = lambda *a: run_python([str(KIT / "utils" / "ctx_guard.py"), *a], env=env, capture_output=True, text=True, timeout=60)  # noqa: E731
    r = run("72", "--session", "s1")
    assert r.returncode == 0 and "[CTX 72%]" in r.stdout
    assert run("73", "--session", "s1").stdout == ""
    assert run("86", "--tier").stdout.strip() == "act"
    assert run("abc").returncode == 2
    assert run().returncode == 2
