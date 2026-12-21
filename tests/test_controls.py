# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/controls.py (factory / assistant / everything) and the factory group in the scheduled-agent gate.

Fake clock where expiry matters; tmp_path homes only.

---
type: code
kind: test
purpose: Cover the three named controls, ordering, expiry, HOLD handling, partial failure and the gate group rule
status: draft
pii: none
tags: [scope/safety, scope/assistant]
---
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
sys.path.insert(0, str(KIT / "utils" / "assistant"))
sys.path.insert(0, str(KIT / "hooks" / "lib"))
import assistant_common as ac  # noqa: E402
import controls  # noqa: E402
import hold  # noqa: E402
import switch  # noqa: E402
from conftest import run_python  # noqa: E402

T0 = 1_800_000_000.0


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("HARNESS_LOG_DIR", str(tmp_path / "logs"))
    return tmp_path


def sw(home, name):
    return home / ".harness" / "switches" / f"{name}.off"


def audit(home):
    p = home / "logs" / "controls-audit.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_factory_off_creates_only_factory_and_assistant_still_runs(home):
    assert controls.main(["factory", "off"], home) == 0
    assert sw(home, "factory").exists() and not sw(home, "assistant").exists()
    assert ac.guard_entry(home) is False


def test_assistant_off_stops_assistant_clis_only(home, capsys):
    assert controls.main(["assistant", "off"], home) == 0
    assert ac.guard_entry(home) is True
    assert "assistant is off" in capsys.readouterr().out
    assert switch.is_off("factory", root=home) is False


def test_assistant_clis_do_nothing_when_off(home, tmp_path):
    controls.main(["assistant", "off"], home)
    for script, args in (("answer_pipeline.py", ["answer", "--ask-file", "x", "--channel", "c", "--thread", "t"]),
                         ("review_loop.py", ["run", "--draft", "x", "--ask", "y"]),
                         ("evidence_check.py", ["check", "--draft", "x", "--evidence", "y"]),
                         ("thread_follow.py", ["plan", "--text-file", "x"]),
                         ("source_breaker.py", ["status"]), ("capability_probe.py", []),
                         ("research_contract.py", ["plan", "--ask-file", "x"])):
        r = run_python([str(KIT / "utils" / "assistant" / script), *args],
                           capture_output=True, text=True, timeout=60, env=dict(os.environ))
        assert r.returncode == 0 and "assistant is off" in r.stdout, script
    assert not (home / ".harness" / "outbox").exists() and not (home / ".harness" / "assistant").exists()


def test_everything_off_creates_both_in_order_and_audits_it(home):
    assert controls.main(["everything", "off"], home) == 0
    assert sw(home, "factory").exists() and sw(home, "assistant").exists()
    assert [a["action"] for a in audit(home)] == ["factory off", "assistant off"]


def test_everything_on_removes_both_assistant_first(home):
    controls.main(["everything", "off"], home)
    (home / "logs" / "controls-audit.jsonl").unlink()
    assert controls.main(["everything", "on"], home) == 0
    assert not sw(home, "factory").exists() and not sw(home, "assistant").exists()
    assert [a["action"] for a in audit(home)] == ["assistant on", "factory on"]


def test_hours_writes_expiry_then_on_after_two_hours(home):
    assert controls.main(["factory", "off", "--hours", "1", "--reason", "demo"], home, now=T0) == 0
    meta = json.loads(sw(home, "factory").read_text())
    assert meta["until"] == T0 + 3600 and meta["reason"] == "demo"
    assert "off" in controls.status_table(home, T0 + 10).splitlines()[1]
    table = controls.status_table(home, T0 + 7200)
    assert "| factory | on |" in table and not sw(home, "factory").exists()


def test_until_iso(home):
    assert controls.main(["assistant", "off", "--until", "2099-01-01T00:00:00+00:00"], home) == 0
    assert json.loads(sw(home, "assistant").read_text())["until"] > T0


def test_corrupt_factory_switch_counts_as_off(home):
    p = sw(home, "factory")
    p.parent.mkdir(parents=True)
    p.write_text("{garbage")
    rows = {r["control"]: r for r in controls.status_rows(home)}
    assert rows["factory"]["state"] == "off" and rows["everything"]["state"] == "off"


@pytest.mark.parametrize("args", [["../x", "off"], ["factory", "sideways"], ["status", "off"], [],
                                  ["factory", "off", "--hours", "-1"], ["factory", "off", "--hours", "nan"],
                                  ["factory", "off", "--hours", "1", "--until", "2099-01-01"],
                                  ["factory", "on", "--hours", "1"]])
def test_bad_usage_is_exit_two_and_changes_nothing(home, args):
    assert controls.main(args, home) == 2
    assert not (home / ".harness" / "switches").exists() or not list((home / ".harness" / "switches").iterdir())


def test_hold_present_on_still_works_with_notice_and_status_row(home, capsys):
    hold.hold(home, "freeze")
    controls.main(["factory", "off"], home)
    capsys.readouterr()
    assert controls.main(["factory", "on"], home) == 0
    out = capsys.readouterr().out
    assert "HOLD is set; a person must run hold.py off" in out and not sw(home, "factory").exists()
    assert hold.is_held(home)
    last = controls.status_table(home).splitlines()[-1]
    assert last.startswith("4 | HOLD") and "| on |" in last and "freeze" in last


def test_everything_on_also_prints_hold_notice_and_keeps_hold(home, capsys):
    hold.hold(home, "x")
    controls.main(["everything", "off"], home)
    controls.main(["everything", "on"], home)
    assert "HOLD is set" in capsys.readouterr().out and hold.is_held(home)


def test_honour_hold_for_assistant_makes_assistant_stop(home):
    hold.hold(home, "stop all sends")
    assert ac.guard_entry(home, ac.load_cfg()) is False
    cfg = ac.load_cfg()
    cfg["controls"]["honour_hold_for_assistant"] = True
    assert ac.guard_entry(home, cfg) is True


def test_honour_hold_via_config_file_and_cli(home):
    (home / "config").mkdir()
    (home / "config" / "assistant.json").write_text(json.dumps({"controls": {"honour_hold_for_assistant": True}}))
    hold.hold(home, "stop")
    r = run_python([str(KIT / "utils/assistant/source_breaker.py"), "status"],
                       capture_output=True, text=True, timeout=60, env=dict(os.environ))
    assert r.returncode == 0 and "assistant is off" in r.stdout and "HOLD" in r.stdout


def test_partial_failure_exit_four_names_which(home, capsys):
    blocker = sw(home, "assistant")
    blocker.mkdir(parents=True)  # a directory where the file must go: that write fails
    assert controls.main(["everything", "off"], home) == 4
    out = capsys.readouterr().out
    assert "factory: off" in out and "assistant: off FAILED" in out and sw(home, "factory").is_file()


def test_single_control_failure_is_exit_one(home):
    sw(home, "assistant").mkdir(parents=True)
    assert controls.main(["assistant", "off"], home) == 1


def test_status_table_is_numbered_with_four_rows(home):
    lines = controls.status_table(home).splitlines()
    assert lines[0] == "# | control | state | until | by | reason"
    assert [l.split(" | ")[0] for l in lines[1:]] == ["1", "2", "3", "4"]
    assert "everything | on" in lines[3] and "HOLD" in lines[4] and "| off |" in lines[4]


def test_status_shows_until_by_and_reason(home):
    controls.main(["factory", "off", "--hours", "2", "--reason", "weekend"], home)
    row = controls.status_table(home).splitlines()[1]
    assert "weekend" in row and "controls.py" in row and "UTC" in row


def test_cli_status_prints_table(home):
    r = run_python([str(KIT / "utils" / "controls.py"), "status"], capture_output=True,
                       text=True, timeout=60, env=dict(os.environ))
    assert r.returncode == 0 and r.stdout.startswith("# | control")
    r2 = run_python([str(KIT / "utils" / "controls.py"), "factory", "off"],
                        capture_output=True, text=True, timeout=60, env=dict(os.environ))
    assert r2.returncode == 0 and sw(home, "factory").exists()


# ------------------------------------------------------------ the scheduled-agent gate
def run_gate(home, group, agent="demo-agent", tool="post_message", args=None):
    (home / "config").mkdir(exist_ok=True)
    rules = {"chat_tools": ["post_message"], "chat_channels": ["C0EXAMPLE1"], "write_roots": ["tmp/x/"]}
    if group:
        rules["group"] = group
    (home / "config" / "scheduled-agent.json").write_text(json.dumps({"agents": {agent: rules}}))
    (home / "logs").mkdir(exist_ok=True)
    shutil.copy(KIT / "gate-tools.json", home / "gate-tools.json")
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_")}
    env.update(HARNESS_HOME=str(home), HARNESS_CONFIG_DIR=str(home), HARNESS_LOG_DIR=str(home / "logs"),
               HARNESS_SCHEDULED_AGENT=agent)
    ev = json.dumps({"session_id": "s", "hook_event_name": "PreToolUse", "cwd": str(home), "tool_name": tool,
                     "tool_input": args or {"channelId": "C0EXAMPLE1", "text": "hi"}})
    return run_python([str(KIT / "hooks" / "scheduled_agent_gate.py")], input=ev, text=True,
                          capture_output=True, env=env, timeout=60)


def test_factory_group_agent_is_refused_when_factory_off(home):
    controls.main(["factory", "off"], home)
    r = run_gate(home, "factory")
    assert r.returncode == 2 and "factory" in r.stderr
    assert run_gate(home, "factory", tool="read_file", args={"path": "README.md"}).returncode == 0


def test_agent_without_group_is_unaffected_by_factory_switch(home):
    controls.main(["factory", "off"], home)
    assert run_gate(home, None).returncode == 0
    assert run_gate(home, "other-group").returncode == 0


def test_factory_agent_runs_again_after_factory_on(home):
    controls.main(["factory", "off"], home)
    controls.main(["factory", "on"], home)
    assert run_gate(home, "factory").returncode == 0


def test_assistant_off_does_not_stop_factory_agents(home):
    controls.main(["assistant", "off"], home)
    assert run_gate(home, "factory").returncode == 0
