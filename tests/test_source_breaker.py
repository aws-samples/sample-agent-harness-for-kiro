# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/source_breaker.py: per-source breaker, timeouts, fan-out and the skipped report.

Fake clock and fake sleep: no test waits for a real back-off or open window.

---
type: code
kind: test
purpose: Cover open/half-open/closed, timeouts, retry, fan-out, corrupt state, two-process counting and fault env
status: draft
pii: none
tags: [scope/assistant]
---
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import source_breaker as sb  # noqa: E402
from conftest import run_python  # noqa: E402

CFG = {"default_call_limit_s": 2, "per_source_timeout_s": {}, "failures_to_open": 2, "open_for_s": 300,
       "probe_block_s": 3600, "gather_budget_s": 3, "workers": 4, "retry_pause_s": 3,
       "tool_prefixes": {"wiki_": "wiki"}, "transient_errors": ["unavailable", "queue full"]}


class Clock:
    def __init__(self):
        self.t = 1_000_000.0
        self.slept = []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


@pytest.fixture
def clk():
    return Clock()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))


def mk(tmp_path, clk, run="r1", **over):
    cfg = dict(CFG, **over)
    return sb.Breaker(tmp_path / "state", run, cfg, clock=clk, sleep=clk.sleep)


def boom():
    raise ValueError("plain failure")


def test_two_failures_open_and_third_call_does_not_run_fn(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    ran = []
    with pytest.raises(sb.SourceRefused):
        b.call("wiki", lambda: ran.append(1))
    assert ran == [] and b.status_of("wiki") == "open"


def test_success_resets_the_consecutive_count(tmp_path, clk):
    b = mk(tmp_path, clk)
    with pytest.raises(ValueError):
        b.call("wiki", boom)
    assert b.call("wiki", lambda: 7) == 7
    with pytest.raises(ValueError):
        b.call("wiki", boom)
    assert b.call("wiki", lambda: 8) == 8


def test_half_open_trial_success_closes(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    clk.t += 301
    assert b.status_of("wiki") == "half-open"
    assert b.call("wiki", lambda: "ok") == "ok"
    assert b.status_of("wiki") == "closed" and b.call("wiki", lambda: 1) == 1


def test_half_open_allows_only_one_trial_then_failure_reopens(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    clk.t += 301
    b._admit("wiki")  # the one trial is granted and still running
    with pytest.raises(sb.SourceRefused):
        b.call("wiki", lambda: 1)
    b.record("wiki", False)
    assert b.status_of("wiki") == "open"
    clk.t += 10
    with pytest.raises(sb.SourceRefused):
        b.call("wiki", lambda: 1)


def test_trial_failure_reopens_through_call(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    clk.t += 301
    with pytest.raises(ValueError):
        b.call("wiki", boom)
    assert b.status_of("wiki") == "open"


def test_hanging_fn_times_out_quickly(tmp_path, clk):
    b = mk(tmp_path, clk, default_call_limit_s=0.3)
    t0 = time.monotonic()
    with pytest.raises(sb.SourceUnresponsive):
        b.call("wiki", lambda: time.sleep(5))
    assert time.monotonic() - t0 < 2


def test_per_source_timeout_overrides(tmp_path, clk):
    b = mk(tmp_path, clk, per_source_timeout_s={"slowsrc": 0.2})
    with pytest.raises(sb.SourceUnresponsive):
        b.call("slowsrc", lambda: time.sleep(2))


def test_transient_error_retried_once_after_backoff(tmp_path, clk):
    b = mk(tmp_path, clk)
    n = {"c": 0}

    def flaky():
        n["c"] += 1
        if n["c"] == 1:
            raise RuntimeError("service unavailable")
        return "fine"
    assert b.call("wiki", flaky) == "fine" and n["c"] == 2 and clk.slept == [3]


def test_transient_error_twice_counts_one_failure_and_propagates(tmp_path, clk):
    b = mk(tmp_path, clk)

    def always():
        raise RuntimeError("queue full")
    with pytest.raises(RuntimeError):
        b.call("wiki", always)
    assert clk.slept == [3]
    with pytest.raises(RuntimeError):
        b.call("wiki", always)
    assert b.status_of("wiki") == "open"


def test_non_transient_error_is_not_retried(tmp_path, clk):
    b = mk(tmp_path, clk)
    with pytest.raises(ValueError):
        b.call("wiki", boom)
    assert clk.slept == []


def test_gather_with_one_hanging_task_returns_others_within_total(tmp_path, clk):
    b = mk(tmp_path, clk, default_call_limit_s=30)
    t0 = time.monotonic()
    out = b.gather({"a": lambda: 1, "b": lambda: time.sleep(10), "c": lambda: 3}, workers=3, total_s=0.8)
    assert time.monotonic() - t0 < 3
    assert out["a"] == 1 and out["c"] == 3
    assert isinstance(out["b"], sb.Skipped) and out["b"].reason == "timeout"
    assert [r["source"] for r in b.skipped_report()] == ["b"]


def test_gather_reports_open_source_as_skipped(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    out = b.gather({"wiki": lambda: 1, "mail": lambda: 2}, total_s=2)
    assert out["mail"] == 2 and isinstance(out["wiki"], sb.Skipped)


def test_skipped_report_note_and_advisory(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    with pytest.raises(sb.SourceRefused):
        b.call("wiki", lambda: 1)
    rep = b.skipped_report()
    assert rep[0]["source"] == "wiki" and "open" in rep[0]["reason"]
    assert b.note_text().startswith("Could not read: wiki")
    assert b.advisory_flags("I could not check the wiki", "what is the price?") == ["wiki"]
    assert b.advisory_flags("I could not check the wiki", "look at the wiki") == []


def test_corrupt_state_is_closed_and_fault_logged(tmp_path, clk):
    b = mk(tmp_path, clk)
    b.call("wiki", lambda: 1)
    (tmp_path / "state" / "breaker.json").write_text("{not json")
    assert b.call("wiki", lambda: 2) == 2 and b.status_of("wiki") == "closed"
    faults = (tmp_path / "state" / "breaker-faults.jsonl").read_text()
    assert "unreadable state" in faults


def test_state_files_are_private_and_trips_logged(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    st = tmp_path / "state"
    assert (st / "breaker.json").stat().st_mode & 0o777 == 0o600
    rows = [json.loads(x) for x in (st / "breaker-trips.jsonl").read_text().splitlines()]
    assert rows and rows[-1]["source"] == "wiki" and "open" in rows[-1]["event"]


def test_two_processes_lose_no_failure_counts(tmp_path):
    script = tmp_path / "w.py"
    script.write_text(
        "import sys; sys.path.insert(0, %r)\nimport source_breaker as sb\n"
        "b = sb.Breaker(sys.argv[1], 'same', {'failures_to_open': 10000})\n"
        "for _ in range(25): b.record('wiki', False)\n" % str(KIT / "utils" / "assistant"))
    st = tmp_path / "shared"
    ps = [subprocess.Popen([sys.executable, str(script), str(st)]) for _ in range(2)]
    assert [p.wait(60) for p in ps] == [0, 0]
    assert json.loads((st / "breaker.json").read_text())["wiki"]["failures"] == 50


def test_fault_env_works_under_the_test_runner(tmp_path, clk, monkeypatch):
    monkeypatch.setenv("ASSISTANT_FAULT", "wiki:error")
    b = mk(tmp_path, clk)
    with pytest.raises(RuntimeError, match="injected"):
        b.call("wiki", lambda: "real")


def test_fault_env_ignored_outside_test_mode(tmp_path, clk, monkeypatch):
    monkeypatch.setenv("ASSISTANT_FAULT", "wiki:error")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("ASSISTANT_EVAL_FAULTS", raising=False)
    assert mk(tmp_path, clk).call("wiki", lambda: "real") == "real"


def test_fault_hang_and_transient(tmp_path, clk, monkeypatch):
    monkeypatch.setenv("ASSISTANT_FAULT", "slow:hang,flaky:transient")
    b = mk(tmp_path, clk, default_call_limit_s=0.2)
    with pytest.raises(sb.SourceUnresponsive):
        b.call("slow", lambda: "never")
    assert b.call("flaky", lambda: "recovered") == "recovered" and clk.slept == [3]


def test_config_cannot_enable_faults(tmp_path, clk, monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("ASSISTANT_FAULT", "wiki:error")
    b = mk(tmp_path, clk, faults=True, enable_faults=True)
    assert b.call("wiki", lambda: "real") == "real"


def test_deny_if_open_maps_tool_prefix(tmp_path, clk):
    b = mk(tmp_path, clk)
    assert b.deny_if_open("wiki_search") is False
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    assert b.deny_if_open("wiki_search") is True and b.deny_if_open("mail_read") is False


def test_probe_failure_opens_across_runs_and_expires(tmp_path, clk):
    b1 = mk(tmp_path, clk, run="run-1")
    b1.record_probe_failure("wiki")
    b2 = mk(tmp_path, clk, run="run-2")
    with pytest.raises(sb.SourceRefused):
        b2.call("wiki", lambda: 1)
    assert b2.open_sources()[0]["reason"] == "capability probe failed"
    clk.t += 3601
    assert b2.call("wiki", lambda: 1) == 1


def test_probe_ok_clears_the_window(tmp_path, clk):
    b = mk(tmp_path, clk)
    b.record_probe_failure("wiki")
    b.record_probe_ok("wiki")
    assert b.status_of("wiki") == "closed"


def test_run_failures_do_not_carry_into_a_new_run(tmp_path, clk):
    b1 = mk(tmp_path, clk, run="a")
    for _ in range(2):
        with pytest.raises(ValueError):
            b1.call("wiki", boom)
    b2 = mk(tmp_path, clk, run="b")
    assert b2.call("wiki", lambda: 1) == 1


def test_chat_is_counted_but_never_refused(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(3):
        with pytest.raises(ValueError):
            b.call("chat", boom)
    assert b.call("chat", lambda: "still read") == "still read"
    trips = (tmp_path / "state" / "breaker-trips.jsonl").read_text()
    assert '"chat"' in trips and "closed->open" in trips  # failures were counted and shown
    assert b.open_sources() == []


def test_reset_clears_state(tmp_path, clk):
    b = mk(tmp_path, clk)
    for _ in range(2):
        with pytest.raises(ValueError):
            b.call("wiki", boom)
    b.reset("wiki")
    assert b.call("wiki", lambda: 1) == 1


def run_cli(tmp_path, *args):
    import os
    return run_python([str(KIT / "utils/assistant/source_breaker.py"), "--state-dir",
                           str(tmp_path / "cli"), *args], capture_output=True, text=True, timeout=60,
                          env=dict(os.environ))


def test_cli_record_status_reset(tmp_path):
    assert run_cli(tmp_path, "status").stdout.strip() == "no sources recorded"
    run_cli(tmp_path, "record", "wiki", "fail")
    run_cli(tmp_path, "record", "wiki", "fail")
    out = run_cli(tmp_path, "status").stdout
    assert out.startswith("1 | wiki | open")
    run_cli(tmp_path, "reset", "wiki")
    assert run_cli(tmp_path, "status").stdout.strip() == "no sources recorded"
