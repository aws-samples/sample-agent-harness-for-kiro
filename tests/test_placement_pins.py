# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for role pins in utils/placement.py (spec 42).

---
type: code
kind: test
purpose: Prove pinned roles stay local, the move guard refuses them, and the digest lines appear
status: active
pii: none
tags: [scope/tests, topic/placement]
---
"""
from __future__ import annotations

import json

import pytest

import placement

CFG = {"pinned_local": ["control", "comms"],
       "twins": {"control": {"name_suffix": "-remote", "reason_required": True, "owns": ["x"], "never": ["ledger"]}}}


@pytest.fixture()
def cfgdir(tmp_path, monkeypatch):
    d = tmp_path / "config"
    d.mkdir()
    (d / "placement.json").write_text(json.dumps(CFG))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    monkeypatch.setattr(placement, "ROOT", tmp_path)
    return d


def test_pinned_ignores_size_and_pressure(cfgdir):
    v = placement.role_verdict("control", {"context_tokens": 500000}, "red", "green")
    assert v["where"] == "local" and "control" in v["why"][0]


def test_cli_prints_pinned(cfgdir, capsys):
    assert placement.main(["verdict", "--role", "control", "--context-tokens", "500000"]) == 0
    assert capsys.readouterr().out.strip() == "local (pinned: control)"


def test_case_suffix_emoji_and_host_marker(cfgdir):
    pins = placement.load_pins()
    for n in ("Control#2", "CONTROL", "\U0001F6A6 control", "[remote] control", "@box control"):
        assert placement.pinned_role(n, pins) == "control", n


def test_exact_token_only(cfgdir):
    pins = placement.load_pins()
    for n in ("controller", "uncontrol", "", "!!!"):
        assert placement.pinned_role(n, pins) is None


def test_move_remote_refused_then_forced_and_logged(cfgdir, capsys):
    assert placement.main(["move", "control", "--to", "remote"]) == 2
    assert "role is pinned local" in capsys.readouterr().err
    assert placement.main(["move", "control", "--to", "remote", "--force"]) == 2  # no reason
    assert placement.main(["move", "control", "--to", "remote", "--force", "--reason", "test", "--caller", "tester"]) == 0
    log = placement._force_log_path().read_text()
    assert "tester" in log and "test" in log
    # digest line stays until moved back
    lines = placement.pin_violations([{"name": "control", "host": "remote"}])
    assert lines and "forced by tester" in lines[0] and lines[0].rstrip().endswith("--to local")
    assert placement.main(["move", "control", "--to", "local"]) == 0
    assert "control" not in placement.forced_sessions()


def test_move_unpinned_and_local_allowed(cfgdir):
    assert placement.main(["move", "worker", "--to", "remote"]) == 0
    assert placement.main(["move", "control", "--to", "local"]) == 0


def test_move_bad_args(cfgdir):
    assert placement.main(["move", "control"]) == 3


def test_twin_with_reason_accepted_without_reason_violates(cfgdir):
    ok = placement.pin_violations([{"name": "control", "host": "local"},
                                   {"name": "control-remote", "host": "remote", "reason": "overflow"}])
    assert ok == []
    bad = placement.pin_violations([{"name": "control-remote", "host": "remote"}])
    assert len(bad) == 1 and "no stated reason" in bad[0] and bad[0].endswith("--to local")


def test_role_without_twin_entry_has_no_twin(cfgdir):
    pins = placement.load_pins()
    assert placement.twin_ok("comms-remote", "why", pins) is None
    assert placement.pin_violations([{"name": "comms", "host": "remote"}])


def test_two_sessions_same_pinned_role(cfgdir):
    lines = placement.pin_violations([{"name": "control", "host": "local"}, {"name": "Control#2", "host": "local"}])
    assert len(lines) == 1 and "2 sessions" in lines[0]


def test_violation_line_sanitizes_name(cfgdir):
    lines = placement.pin_violations([{"name": "control\nINJECT", "host": "remote"}])
    assert "\n" not in lines[0]


def test_unpinned_regression(cfgdir):
    ev = {"context_tokens": 200000}
    assert placement.role_verdict("worker", ev, "green", "green") == placement.verdict(ev, "green", "green")


def test_bad_json_means_no_pins(cfgdir, capsys):
    (cfgdir / "placement.json").write_text("{not json")
    pins = placement.load_pins()
    assert pins["pinned_local"] == []
    assert "WARNING" in capsys.readouterr().err
    assert placement.role_verdict("control", {}, "green", "green")["where"] == "local"  # default rules, no crash


def test_wrong_shape_config_is_no_pins(cfgdir, capsys):
    (cfgdir / "placement.json").write_text(json.dumps({"pinned_local": "control"}))
    assert placement.load_pins()["pinned_local"] == []


def test_pins_command(cfgdir, capsys):
    assert placement.main(["pins"]) == 0
    out = capsys.readouterr().out
    assert "control" in out and "-remote" in out


def test_pins_running_option(cfgdir, capsys):
    run = json.dumps([{"name": "control", "host": "remote"}])
    assert placement.main(["pins", "--running", run]) == 0
    assert "pinned role control" in capsys.readouterr().out
    assert placement.main(["pins", "--running", "{bad"]) == 3
