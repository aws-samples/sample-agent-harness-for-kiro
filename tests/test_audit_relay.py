# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the hook flight recorder (hooks/lib/audit.py), the advisory relay
(hooks/lib/relay.py), hooks/relay_prompt.py and the event.py wiring.

Synthetic data only; secret-shaped strings are built at run time.

---
type: code
kind: test
purpose: Prove audit redaction, decision words, retention, relay queue limits and that audit never changes a gate's exit code
status: active
date: 2026-12-07
pii: none
tags: [scope/tests, scope/hooks]
---
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "hooks"
sys.path.insert(0, str(HOOKS / "lib"))
import audit  # noqa: E402
import relay  # noqa: E402
from conftest import run_python  # noqa: E402


def akia() -> str:
    return "AKIA" + "Z9" * 8


@pytest.fixture()
def env(tmp_path, monkeypatch):
    for k in ("HARNESS_RELAY", "HARNESS_RELAY_DISABLE", "HARNESS_AUDIT_DISABLE",
              "HARNESS_HOOK_TEST_CRASH", "KIRO_SESSION_ID"):
        monkeypatch.delenv(k, raising=False)
    (tmp_path / "logs").mkdir()
    (tmp_path / "config").mkdir()
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("HARNESS_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("HARNESS_RELAY_DIR", str(tmp_path / "relay"))
    return tmp_path


def lines(home: Path):
    out = []
    for f in sorted((home / "logs" / "hooks").glob("audit-*.jsonl")):
        out += [json.loads(x) for x in f.read_text().splitlines()]
    return out


def run_hook(script: str, stdin: str, home: Path, **extra):
    e = dict(os.environ)
    e.update({"HARNESS_HOME": str(home), "HARNESS_CONFIG_DIR": str(home),
              "HARNESS_LOG_DIR": str(home / "logs"), "HARNESS_RELAY_DIR": str(home / "relay")})
    e.update(extra)
    return run_python([str(HOOKS / script)], input=stdin, text=True,
                          capture_output=True, env=e, timeout=60, cwd=str(home))


# ------------------------------------------------------------------ redaction

def test_secret_named_key_and_token_shapes_are_redacted():
    out = audit.summarize({"api_key": "plain-value", "note": f"use {akia()} now",  # pragma: allowlist secret
                           "nested": {"Authorization": "Bearer abcdefgh12345"}})
    blob = json.dumps(out)
    assert out["api_key"] == "[REDACTED]" and out["nested"]["Authorization"] == "[REDACTED]"
    assert akia() not in blob and "[REDACTED]" in out["note"]


def test_long_body_keeps_length_and_80_char_head():
    body = "x" * 500
    out = audit.summarize({"body": body, "text": "short"})
    assert out["body"] == {"len": 500, "head": "x" * 80}
    assert out["text"]["len"] == 5


def test_long_plain_value_and_big_list_are_capped():
    out = audit.summarize({"path": "p" * 900, "items": list(range(30))})
    assert len(out["path"]) < 300 and "chars]" in out["path"]
    assert len(out["items"]) == 11 and "+20 items" in out["items"][-1]


# ------------------------------------------------------------------ decisions

@pytest.mark.parametrize("event,code,err,want", [
    ("PreToolUse", 0, "", "allow"), ("PostToolUse", 0, "", "ok"), ("PreToolUse", 2, "", "deny"),
    ("Stop", 2, "", "block"), ("PreToolUse", 124, "", "timeout"), ("PreToolUse", 1, "", "error"),
    ("PostToolUse", 0, "Traceback (most recent call last):\n  x", "error-silent"),
    ("PreToolUse", 0, "sh: 1: foo: command not found", "error-silent"),
    ("PreToolUse", 0, "WARNING: ambiguous date", "allow"),
])
def test_decision_mapping(event, code, err, want):
    assert audit.decision_for(event, code, err) == want


# ------------------------------------------------------------------ record, retention, concurrency

def test_record_writes_private_json_line(env):
    audit.record("g", "gate", "PreToolUse", "post_message", {"text": "hello"}, 2, 5,
                 stderr="BLOCKED", log_dir=env / "logs")
    (rec,) = lines(env)
    assert rec["decision"] == "deny" and rec["exit"] == 2 and rec["input"]["text"]["len"] == 5
    f = next((env / "logs" / "hooks").glob("audit-*.jsonl"))
    assert (f.stat().st_mode & 0o777) == 0o600


def test_retention_deletes_only_files_older_than_seven_days(env):
    d = env / "logs" / "hooks"
    d.mkdir(parents=True)
    now = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)
    for days in (0, 6, 8, 30):
        day = (now - dt.timedelta(days=days)).strftime("%Y-%m-%d")
        (d / f"audit-{day}.jsonl").write_text("{}\n")
    (d / "audit-notadate.jsonl").write_text("{}\n")
    assert audit.prune(d, now) == 2
    left = sorted(p.name for p in d.glob("audit-*.jsonl"))
    assert "audit-2026-12-07.jsonl" in left and "audit-2026-12-01.jsonl" in left
    assert "audit-2026-11-29.jsonl" not in left and "audit-notadate.jsonl" in left


def test_threads_do_not_lose_or_interleave_lines(env):
    def work(i):
        for j in range(25):
            audit.record(f"h{i}", "observer", "PostToolUse", "t", {"body": "y" * 3000}, 0, 1,
                         log_dir=env / "logs")
    ts = [threading.Thread(target=work, args=(i,)) for i in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(lines(env)) == 200


def test_record_never_raises_and_kill_switch(env, monkeypatch):
    (env / "logs" / "hooks").write_text("a file where the directory should be")
    audit.record("g", "gate", "PreToolUse", "t", {}, 0, 1, log_dir=env / "logs")  # no exception
    (env / "logs" / "hooks").unlink()
    monkeypatch.setenv("HARNESS_AUDIT_DISABLE", "1")
    audit.record("g", "gate", "PreToolUse", "t", {}, 0, 1, log_dir=env / "logs")
    assert not (env / "logs" / "hooks").exists()


def test_tail_filters_by_decision(env):
    audit.record("a", "gate", "PreToolUse", "t", {}, 0, 1, log_dir=env / "logs")
    audit.record("b", "gate", "PreToolUse", "t", {}, 2, 1, log_dir=env / "logs")
    assert [r["hook"] for r in audit.tail(5, "deny", env / "logs")] == ["b"]
    assert len(audit.tail(5, "", env / "logs")) == 2


# ------------------------------------------------------------------ event.py wiring (exit codes unchanged)

def test_gate_block_is_audited_and_stays_exit_2(env):
    ev_json = json.dumps({"session_id": "s1", "hook_event_name": "PreToolUse", "tool_name": "post_message",
                          "tool_input": {"text": "hi there", "token": "t0ps3cret"}})  # pragma: allowlist secret
    r = run_hook("outbound_gate.py", ev_json, env)
    assert r.returncode == 2
    (rec,) = lines(env)
    assert rec["decision"] == "deny" and rec["kind"] == "gate" and rec["tool"] == "post_message"
    assert "t0ps3cret" not in json.dumps(rec)


def test_gate_malformed_stdin_is_audited_and_still_blocks(env):
    r = run_hook("outbound_gate.py", "{not json", env)
    assert r.returncode == 2
    (rec,) = lines(env)
    assert rec["decision"] == "deny" or rec["decision"] == "block"
    assert rec["note"] == "malformed-event"


def test_gate_crash_still_blocks_and_is_audited(env):
    ev_json = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "x", "tool_input": {}})
    r = run_hook("outbound_gate.py", ev_json, env, HARNESS_HOOK_TEST_CRASH="1")
    assert r.returncode == 2 and lines(env)[0]["note"] == "gate-error"


def test_allow_path_is_audited_as_allow(env):
    ev_json = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "read_file",
                          "tool_input": {"path": "x"}})
    r = run_hook("outbound_gate.py", ev_json, env)
    assert r.returncode == 0 and lines(env)[0]["decision"] == "allow"


def test_observer_crash_exits_0_but_is_error_silent(env):
    ev_json = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "x", "tool_input": {}})
    r = run_hook("observe.py", ev_json, env, HARNESS_HOOK_TEST_CRASH="1")
    assert r.returncode == 0
    (rec,) = lines(env)
    assert rec["decision"] == "error-silent" and rec["kind"] == "observer"


def test_audit_failure_cannot_flip_an_exit_code(env):
    (env / "logs" / "hooks").write_text("blocker")  # audit directory unusable
    bad = run_hook("outbound_gate.py", json.dumps({"hook_event_name": "PreToolUse", "tool_name": "post_message",
                                                   "tool_input": {"text": "hi"}}), env)
    good = run_hook("outbound_gate.py", json.dumps({"hook_event_name": "PreToolUse", "tool_name": "read_file",
                                                    "tool_input": {}}), env)
    assert bad.returncode == 2 and good.returncode == 0


# ------------------------------------------------------------------ relay queue

def test_relay_is_off_by_default(env):
    assert relay.enabled() is False


def test_relay_flag_and_kill_switch(env, monkeypatch):
    monkeypatch.setenv("HARNESS_RELAY", "1")
    assert relay.enabled()
    monkeypatch.setenv("HARNESS_RELAY_DISABLE", "1")
    assert not relay.enabled()


def test_empty_queue_prints_nothing(env):
    assert relay.drain_for_prompt("nosuch") == ""
    assert relay.drain_for_stop("nosuch") == ""
    assert relay.drain_for_prompt("") == ""


def test_dedupe_in_queue_and_after_delivery(env):
    assert relay.capture("s", "h", "remember X") is True
    assert relay.capture("s", "h", "remember X") is False
    assert "remember X" in relay.drain_for_prompt("s")
    assert relay.capture("s", "h", "remember X") is False  # already delivered this session
    assert relay.capture("s", "h2", "remember X") is True   # different hook, different advice


def test_item_cap_delivery_cap_and_queue_cap(env):
    relay.capture("s", "h", "a" * 2000)
    out = relay.drain_for_prompt("s")
    assert "a" * relay.MAX_ITEM_CHARS in out and "a" * (relay.MAX_ITEM_CHARS + 1) not in out
    for i in range(60):
        relay.capture("q", "h", f"item-{i:02d}")
    st = json.loads((env / "relay" / "q.json").read_text())
    assert len(st["items"]) == relay.MAX_QUEUE_ITEMS and st["items"][-1]["text"] == "item-59"
    for i in range(40):
        relay.capture("big", "h", f"{i:02d}" + "z" * 600)
    out = relay.drain_for_prompt("big")
    assert len(out) <= relay.MAX_DELIVERY_CHARS + 200 and "more advisories truncated" in out


def test_order_is_preserved_and_json_or_ansi_is_cleaned(env):
    relay.capture("s", "h", "\x1b[31mfirst\x1b[0m")
    relay.capture("s", "h", "second")
    assert relay.capture("s", "h", '{"decision": "block"}') is False  # a JSON object is not advice
    out = relay.drain_for_prompt("s")
    assert out.index("first") < out.index("second") and "\x1b" not in out


def test_concurrent_captures_all_land(env):
    def work(i):
        for j in range(10):
            relay.capture("par", f"h{i}", f"advice {i}-{j}")
    ts = [threading.Thread(target=work, args=(i,)) for i in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    st = json.loads((env / "relay" / "par.json").read_text())
    assert len(st["items"]) == 40  # 60 captured, capped at 40, file still valid JSON


def test_stop_returns_only_urgent_with_loop_guard(env):
    relay.capture("s", "calm", "fyi")
    relay.capture("s", "loud", "act now", urgent=True)
    out = json.loads(relay.drain_for_stop("s"))
    assert out["decision"] == "block" and "act now" in out["reason"] and "fyi" not in out["reason"]
    relay.capture("s", "loud2", "again", urgent=True)
    assert relay.drain_for_stop("s") == ""          # second continue without a prompt is refused
    assert "again" in relay.drain_for_prompt("s")   # it waited for the next prompt
    relay.capture("s", "loud3", "third", urgent=True)
    assert relay.drain_for_stop("s") != ""          # a prompt reset the guard


def test_corrupt_state_file_recovers(env):
    (env / "relay").mkdir()
    (env / "relay" / "bad.json").write_text("{{{")
    assert relay.capture("bad", "h", "still works") is True
    assert "still works" in relay.drain_for_prompt("bad")


def test_queue_files_are_private(env):
    relay.capture("p", "h", "x")
    assert ((env / "relay").stat().st_mode & 0o777) == 0o700
    assert ((env / "relay" / "p.json").stat().st_mode & 0o777) == 0o600


def test_prune_removes_idle_sessions_only(env):
    relay.capture("old", "h", "x")
    relay.capture("new", "h", "x")
    p = env / "relay" / "old.json"
    os.utime(p, (1, 1))
    assert relay.prune() == 1 and not p.exists() and (env / "relay" / "new.json").exists()


def test_is_urgent_reads_config_and_fails_to_false(env):
    assert relay.is_urgent("x") is False
    (env / "config" / "relay.json").write_text(json.dumps({"urgent_hooks": ["x"]}))
    assert relay.is_urgent("x") and not relay.is_urgent("y")
    (env / "config" / "relay.json").write_text("nope")
    assert relay.is_urgent("x") is False


# ------------------------------------------------------------------ event.py -> relay -> relay_prompt

def _post(session="sess-1", tool="shell"):
    return json.dumps({"session_id": session, "hook_event_name": "PostToolUse", "tool_name": tool,
                       "tool_input": {"command": "ls"}})


def test_exit0_advice_is_queued_only_when_relay_is_on_then_delivered(env, monkeypatch):
    # tz_annotation prints advice after a chat read tool; use a tiny stand-in observer instead
    probe = env / "probe.py"
    probe.write_text(
        "import sys\nsys.path.insert(0, %r)\nimport event as ev\n"
        "ev.run_observer('probe', lambda e: 'ADVICE-LINE ' + e.tool)\n" % str(HOOKS / "lib"))
    def go(**x):
        e = dict(os.environ, **x)
        return run_python([str(probe)], input=_post(), text=True,
                              capture_output=True, env=e, timeout=60)
    off = go()
    assert off.returncode == 0 and "ADVICE-LINE" in off.stderr and not (env / "relay").exists()
    on = go(HARNESS_RELAY="1")
    assert on.returncode == 0 and (env / "relay" / "sess-1.json").exists()
    prompt = json.dumps({"session_id": "sess-1", "hook_event_name": "UserPromptSubmit", "prompt": "hi"})
    r = run_hook("relay_prompt.py", prompt, env, HARNESS_RELAY="1")
    assert r.returncode == 0 and "ADVICE-LINE shell" in r.stdout
    again = run_hook("relay_prompt.py", prompt, env, HARNESS_RELAY="1")
    assert again.stdout == ""   # delivered once
    other = run_hook("relay_prompt.py", prompt.replace("sess-1", "sess-2"), env, HARNESS_RELAY="1")
    assert other.stdout == ""   # sessions are separate


def test_relay_prompt_prints_nothing_when_off_or_malformed(env):
    relay.capture("sess-1", "h", "queued")
    prompt = json.dumps({"session_id": "sess-1", "hook_event_name": "UserPromptSubmit", "prompt": "hi"})
    r = run_hook("relay_prompt.py", prompt, env)  # relay not enabled
    assert r.returncode == 0 and r.stdout == ""
    bad = run_hook("relay_prompt.py", "{{", env, HARNESS_RELAY="1")
    assert bad.returncode == 0 and bad.stdout == ""


def test_stop_event_returns_block_decision_for_urgent_item(env):
    relay.capture("sess-1", "loud", "act now", urgent=True)
    stop = json.dumps({"session_id": "sess-1", "hook_event_name": "Stop"})
    r = run_hook("relay_prompt.py", stop, env, HARNESS_RELAY="1")
    assert r.returncode == 0 and json.loads(r.stdout)["decision"] == "block"


def test_gate_advice_is_also_relayed_but_a_block_is_not(env):
    # date_check WARN path is an exit-0 advisory; a BLOCK must never be queued as advice
    blocked = json.dumps({"session_id": "g1", "hook_event_name": "PreToolUse", "tool_name": "post_message",
                          "tool_input": {"text": "Monday, March 24, 2026"}})
    r = run_hook("date_check.py", blocked, env, HARNESS_RELAY="1")
    assert r.returncode == 2 and not (env / "relay" / "g1.json").exists()


def test_manifest_is_valid_and_off_by_default():
    doc = json.loads((ROOT / ".kiro" / "hooks" / "relay-prompt.json").read_text())
    assert doc["version"] == "v1"
    assert {h["trigger"] for h in doc["hooks"]} == {"UserPromptSubmit", "Stop"}
    assert all(h["enabled"] is False for h in doc["hooks"])
    assert all("relay_prompt.py" in h["action"]["command"] for h in doc["hooks"])
