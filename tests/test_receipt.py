# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/receipt.py: ok, degraded and not-executed, per-host files, retry, and the never-ok-when-blind rule.

Temp dirs only, synthetic data.

---
type: test
kind: unit
purpose: Test utils/receipt.py outcomes ok, degraded and not-executed, per-host files and retry
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import json
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import receipt as rc  # noqa: E402


def run(steps, d, host="h1", period="p1"):
    return rc.run_steps(steps, Path(d), host=host, period=period)


def test_blind_input_is_degraded_never_ok(tmp_path):
    r = run([("census", lambda: rc.from_inputs(cookie=None))], tmp_path)
    assert r["steps"]["census"]["status"] == "degraded"
    assert not r["summary"].lower().startswith("ok")


def test_unreadable_file_and_empty_probe_are_blind(tmp_path):
    missing = tmp_path / "nope.txt"
    r = run([("a", lambda: rc.from_inputs(f=missing)), ("b", lambda: rc.from_inputs(tabs=[]))], tmp_path)
    assert r["steps"]["a"]["status"] == "degraded" and "f" in r["steps"]["a"]["detail"]
    assert r["steps"]["b"]["status"] == "degraded"


def test_readable_inputs_are_ok(tmp_path):
    f = tmp_path / "in.txt"
    f.write_text("x")
    r = run([("a", lambda: rc.from_inputs("fine", f=f, tabs=[1]))], tmp_path)
    assert r["steps"]["a"]["status"] == "ok"
    assert r["summary"].startswith("ok")


def test_a_step_that_returns_nothing_is_not_recorded_ok(tmp_path):
    r = run([("none", lambda: None), ("true", lambda: True), ("bad", lambda: rc.Outcome("fine"))], tmp_path)
    assert {v["status"] for v in r["steps"].values()} == {"degraded"}


def test_a_raising_step_is_not_executed_and_does_not_stop_others(tmp_path):
    r = run([("boom", lambda: 1 / 0), ("fine", lambda: rc.ok())], tmp_path)
    assert r["steps"]["boom"]["status"] == "not-executed" and "ZeroDivisionError" in r["steps"]["boom"]["detail"]
    assert r["steps"]["fine"]["status"] == "ok"
    assert r["summary"].startswith("NOT-EXECUTED")


def test_summary_never_ok_with_any_degraded_step():
    base = {"steps": {"a": {"status": "ok"}, "b": {"status": "degraded"}}}
    assert rc.summary(base).startswith("DEGRADED")
    assert not rc.summary({"steps": {}}).startswith("ok")
    assert not rc.summary({"steps": {"a": {"status": "ok"}, "b": {"status": "weird"}}}).startswith("ok")


def test_degraded_step_is_retried_and_ok_step_is_not(tmp_path):
    calls = {"fine": 0, "blind": 0}

    def fine():
        calls["fine"] += 1
        return rc.ok()

    def blind():
        calls["blind"] += 1
        return rc.from_inputs(x=None) if calls["blind"] == 1 else rc.ok("now readable")

    steps = [("fine", fine), ("blind", blind)]
    first = run(steps, tmp_path)
    second = run(steps, tmp_path)
    assert calls == {"fine": 1, "blind": 2}
    assert first["steps"]["blind"]["status"] == "degraded"
    assert second["steps"]["blind"]["status"] == "ok" and second["steps"]["blind"]["tries"] == 2
    assert second["summary"].startswith("ok")


def test_not_executed_step_is_retried(tmp_path):
    state = {"n": 0}

    def flaky():
        state["n"] += 1
        if state["n"] == 1:
            raise OSError("tool missing")
        return rc.ok()

    run([("t", flaky)], tmp_path)
    assert run([("t", flaky)], tmp_path)["steps"]["t"]["status"] == "ok"


def test_new_period_starts_fresh(tmp_path):
    n = {"c": 0}

    def step():
        n["c"] += 1
        return rc.ok()

    run([("s", step)], tmp_path, period="day1")
    run([("s", step)], tmp_path, period="day2")
    assert n["c"] == 2


def test_each_host_writes_its_own_file(tmp_path):
    run([("s", lambda: rc.ok())], tmp_path, host="laptop")
    run([("s", lambda: rc.degraded("blind"))], tmp_path, host="server")
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["receipt-laptop.json", "receipt-server.json"]
    assert json.loads((tmp_path / "receipt-laptop.json").read_text())["summary"].startswith("ok")
    assert json.loads((tmp_path / "receipt-server.json").read_text())["summary"].startswith("DEGRADED")


def test_corrupt_receipt_file_is_treated_as_empty_not_ok(tmp_path):
    (tmp_path / "receipt-h1.json").write_text("{not json")
    r = run([("s", lambda: rc.degraded("blind"))], tmp_path)
    assert r["steps"]["s"]["status"] == "degraded"


def test_stored_ok_is_trusted_only_for_the_same_period(tmp_path):
    (tmp_path / "receipt-h1.json").write_text(json.dumps({"period": "old", "steps": {"s": {"status": "ok", "tries": 1}}}))
    r = run([("s", lambda: rc.degraded("blind"))], tmp_path, period="new")
    assert r["steps"]["s"]["status"] == "degraded"


def test_host_name_is_file_safe(monkeypatch):
    monkeypatch.setenv("HARNESS_HOST", "My Host/../x")
    name = rc.host_name()
    assert "/" not in name and " " not in name and name == name.lower()


def test_selftest_and_show_exit_codes(tmp_path, monkeypatch, capsys):
    assert rc.main(["selftest"]) == 0
    monkeypatch.setenv("HARNESS_HOST", "t1")
    monkeypatch.setenv("HARNESS_RECEIPT_DIR", str(tmp_path))
    assert rc.main(["show"]) == 1          # nothing recorded is not ok
    rc.run_steps([("s", lambda: rc.degraded("blind"))], tmp_path)
    assert rc.main(["show"]) == 1
    capsys.readouterr()
