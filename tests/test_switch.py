# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for expiring lane switches (hooks/lib/switch.py) and their wired caller.

tmp_path only, fake clock, no network.

---
type: test
kind: unit
purpose: Test expiring lane switches in hooks/lib/switch.py and their wired caller
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hooks" / "lib"))
import hold  # noqa: E402
import switch  # noqa: E402
from conftest import run_python  # noqa: E402

T0 = 1_800_000_000.0


def sw_file(root, name):
    return Path(root) / ".harness" / "switches" / f"{name}.off"


def test_missing_switch_is_on(tmp_path):
    assert switch.is_off("send", T0, tmp_path) is False


def test_off_until_t_then_on_and_file_removed(tmp_path):
    switch.set_off("send", until=T0 + 3600, reason="weekend", root=tmp_path, now=T0)
    assert switch.is_off("send", T0 + 10, tmp_path) is True
    assert switch.is_off("send", T0 + 3599, tmp_path) is True
    assert sw_file(tmp_path, "send").exists()
    assert switch.is_off("send", T0 + 3600, tmp_path) is False
    assert not sw_file(tmp_path, "send").exists()


def test_file_content_and_mode(tmp_path):
    p = switch.set_off("send", until=T0 + 60, by="me", reason="r", root=tmp_path, now=T0)
    meta = json.loads(p.read_text())
    assert set(meta) == {"until", "by", "reason", "set"} and meta["set"] == T0
    assert (p.stat().st_mode & 0o777) == 0o600


def test_no_until_stays_off_until_switched_on(tmp_path):
    switch.set_off("send", root=tmp_path, now=T0)
    assert switch.is_off("send", T0 + 10 * 365 * 86400, tmp_path) is True
    assert switch.set_on("send", tmp_path) is True
    assert switch.is_off("send", T0, tmp_path) is False
    assert switch.set_on("send", tmp_path) is False


@pytest.mark.parametrize("content", ["{not json", "", "[]", '"x"', '{"until": "soon"}',
                                     '{"until": true}', '{"until": NaN}', '{"until": Infinity}'])
def test_malformed_file_counts_as_off(tmp_path, content):
    p = sw_file(tmp_path, "send")
    p.parent.mkdir(parents=True)
    p.write_text(content)
    assert switch.is_off("send", T0, tmp_path) is True
    assert p.exists()  # never deleted: only a valid expired switch removes itself


def test_unreadable_entry_counts_as_off(tmp_path):
    p = sw_file(tmp_path, "send")
    p.mkdir(parents=True)  # a directory where the file should be
    assert switch.is_off("send", T0, tmp_path) is True


@pytest.mark.parametrize("name", ["", "../x", "a/b", ".hidden", "x.off", "a..b", "a b", "x" * 80])
def test_bad_names_fail_closed(tmp_path, name):
    assert switch.is_off(name, T0, tmp_path) is True
    with pytest.raises(ValueError):
        switch.set_off(name, root=tmp_path)


def test_set_off_rejects_past_expiry(tmp_path):
    with pytest.raises(ValueError):
        switch.set_off("send", until=T0 - 1, root=tmp_path, now=T0)
    with pytest.raises(ValueError):
        switch.set_off("send", until=float("nan"), root=tmp_path, now=T0)
    assert not sw_file(tmp_path, "send").exists()


def test_parse_until():
    assert switch.parse_until("2026-03-01T08:00:00+00:00") == switch.parse_until("2026-03-01T08:00:00Z")
    assert switch.parse_until("2026-03-01T08:00:00") == switch.parse_until("2026-03-01T08:00:00+00:00")
    assert switch.parse_until("2026-03-01T09:00:00+01:00") == switch.parse_until("2026-03-01T08:00:00Z")
    with pytest.raises(ValueError):
        switch.parse_until("next friday")


def cli(tmp_path, *args):
    env = dict(os.environ, HARNESS_HOME=str(tmp_path))
    return run_python([str(ROOT / "hooks/lib/switch.py"), *args],
                          capture_output=True, text=True, env=env, timeout=30)


def test_cli_hours_until_status_on_all(tmp_path):
    import time
    r = cli(tmp_path, "off", "a", "--hours", "2", "--reason", "weekend")
    assert r.returncode == 0, r.stderr
    meta = json.loads(sw_file(tmp_path, "a").read_text())
    assert abs(meta["until"] - (time.time() + 7200)) < 60 and meta["reason"] == "weekend"
    future = "2999-01-01T00:00:00+00:00"
    assert cli(tmp_path, "off", "b", "--until", future).returncode == 0
    assert json.loads(sw_file(tmp_path, "b").read_text())["until"] == switch.parse_until(future)
    assert cli(tmp_path, "off", "c").returncode == 0
    out = cli(tmp_path, "status").stdout
    assert "a: OFF" in out and "b: OFF" in out and "c: OFF until switched on" in out
    assert cli(tmp_path, "on", "a").returncode == 0 and not sw_file(tmp_path, "a").exists()
    r = cli(tmp_path, "on", "all")
    assert r.returncode == 0 and "2 switch" in r.stdout
    assert cli(tmp_path, "status").stdout.strip() == "no switches are off"


@pytest.mark.parametrize("args", [["off", "a", "--hours", "0"], ["off", "a", "--hours", "-1"],
                                  ["off", "a", "--hours", "x"], ["off", "a", "--hours"],
                                  ["off", "a", "--until", "2000-01-01T00:00:00Z"],
                                  ["off", "a", "--until", "garbage"],
                                  ["off", "a", "--hours", "1", "--until", "2999-01-01"],
                                  ["off", "../a"], ["off"], ["bogus"]])
def test_cli_bad_input_exits_2_and_writes_nothing(tmp_path, args):
    r = cli(tmp_path, *args)
    assert r.returncode == 2
    assert not (tmp_path / ".harness" / "switches").exists() or not list(
        (tmp_path / ".harness" / "switches").glob("*.off"))


def test_status_reports_unreadable_file_as_off_and_drops_expired(tmp_path):
    switch.set_off("old", until=T0 + 5, root=tmp_path, now=T0)
    p = sw_file(tmp_path, "broken")
    p.write_text("{oops")
    rows = switch.status(tmp_path, now=T0 + 100)
    assert [r["name"] for r in rows] == ["broken"] and rows[0]["readable"] is False
    assert not sw_file(tmp_path, "old").exists()


def test_concurrent_readers_during_expiry_do_not_raise(tmp_path):
    switch.set_off("send", until=T0 + 1, root=tmp_path, now=T0)
    results, errors = [], []

    def worker():
        try:
            results.append(switch.is_off("send", T0 + 5, tmp_path))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(16)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and results == [False] * 16
    assert not sw_file(tmp_path, "send").exists()


def test_expiry_does_not_delete_a_fresh_switch_written_meanwhile(tmp_path, monkeypatch):
    """Reader judges the old file expired, but a new switch lands before it deletes."""
    switch.set_off("send", until=T0 + 1, root=tmp_path, now=T0)
    real_read = switch._read
    calls = {"n": 0}

    def racing_read(p):
        calls["n"] += 1
        out = real_read(p)
        if calls["n"] == 1:  # after the first read, someone sets a fresh switch
            switch.set_off("send", until=T0 + 9999, root=tmp_path, now=T0 + 2)
        return out

    monkeypatch.setattr(switch, "_read", racing_read)
    assert switch.is_off("send", T0 + 5, tmp_path) is True
    assert sw_file(tmp_path, "send").exists()


def test_switch_is_separate_from_hold(tmp_path):
    hold.hold(tmp_path, "stop")
    assert switch.is_off("send", T0, tmp_path) is False
    switch.set_off("send", until=T0 + 1, root=tmp_path, now=T0)
    assert switch.is_off("send", T0 + 5, tmp_path) is False
    assert hold.is_held(tmp_path)  # a switch expiring never lifts HOLD
    assert "until" not in json.loads(hold.hold_path(tmp_path).read_text())


# ------------------------------------------------------------ the wired caller
def run_gate(home, tool, args, agent="demo-agent"):
    (home / "config").mkdir(exist_ok=True)
    (home / "config" / "scheduled-agent.json").write_text(json.dumps({"agents": {agent: {
        "chat_tools": ["post_message"], "chat_channels": ["C0EXAMPLE1"], "write_roots": ["tmp/x/"]}}}))
    (home / "logs").mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_")}
    env.update(HARNESS_HOME=str(home), HARNESS_CONFIG_DIR=str(home),
               HARNESS_LOG_DIR=str(home / "logs"), HARNESS_SCHEDULED_AGENT=agent)
    import shutil
    shutil.copy(ROOT / "gate-tools.json", home / "gate-tools.json")
    ev = json.dumps({"session_id": "s", "hook_event_name": "PreToolUse", "cwd": str(home),
                     "tool_name": tool, "tool_input": args})
    return run_python([str(ROOT / "hooks" / "scheduled_agent_gate.py")],
                          input=ev, text=True, capture_output=True, env=env, timeout=60)


POST = ("post_message", {"channelId": "C0EXAMPLE1", "text": "hi"})


def test_gate_allows_when_no_switch(tmp_path):
    assert run_gate(tmp_path, *POST).returncode == 0


@pytest.mark.parametrize("name", ["demo-agent", "scheduled-agent"])
def test_gate_refuses_while_switch_off_then_allows_after_expiry(tmp_path, name):
    import time
    p = switch.set_off(name, until=time.time() + 3600, root=tmp_path)
    r = run_gate(tmp_path, *POST)
    assert r.returncode == 2 and "switch" in r.stderr
    # reads still pass
    assert run_gate(tmp_path, "read_file", {"path": "README.md"}).returncode == 0
    # an expired switch: rewrite the file with a past until, the gate removes it and allows
    p.write_text(json.dumps({"until": time.time() - 5, "by": "t", "reason": "", "set": 0}))
    assert run_gate(tmp_path, *POST).returncode == 0
    assert not p.exists()


def test_gate_refuses_on_malformed_switch_and_for_other_tools(tmp_path):
    p = sw_file(tmp_path, "demo-agent")
    p.parent.mkdir(parents=True)
    p.write_text("{broken")
    assert run_gate(tmp_path, *POST).returncode == 2
    assert run_gate(tmp_path, "fs_write", {"path": "tmp/x/a.txt", "text": "z"}).returncode == 2


def test_gate_switch_for_another_agent_does_not_apply(tmp_path):
    switch.set_off("other-agent", root=tmp_path)
    assert run_gate(tmp_path, *POST).returncode == 0
