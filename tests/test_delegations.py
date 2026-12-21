# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/delegations.py (temp dirs, synthetic data only).

---
type: code
kind: test
purpose: Cover receipt record, overdue listing, closing on a real reply, refusals and the opt-out
status: active
pii: none
tags: [scope/tests, topic/ledger, topic/delegation]
---
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utils"))

import delegations  # noqa: E402
import ledger  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("HARNESS_LEDGER_CONFIG", str(tmp_path / "none.json"))
    cd = tmp_path / "cfg"
    cd.mkdir()
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(cd))
    monkeypatch.delenv("HARNESS_DELEGATIONS", raising=False)
    (tmp_path / "replies").mkdir()
    (tmp_path / "req.txt").write_text("please do the thing with care\n")
    return tmp_path


def item():
    return ledger.open_item({"title": "t", "kind": "task"})


def rec(env, i, to="worker", name="r1.md", mins=30):
    return delegations.main(["record", "--item", i, "--via", "say", "--to", to, "--reply", str(env / "replies" / name),
                             "--expect-min", str(mins), "--text-file", str(env / "req.txt")])


def late(mins):
    return datetime.now().astimezone() + timedelta(minutes=mins)


def test_not_overdue_before_expect_by(env):
    i = item()
    assert rec(env, i) == 0
    assert delegations.needs_lines(ledger.items(), late(5)) == []


def test_overdue_line_has_minutes_late(env):
    i = item()
    rec(env, i)
    lines = delegations.needs_lines(ledger.items(), late(45))
    assert len(lines) == 1 and i in lines[0] and "unanswered" in lines[0] and "worker" in lines[0] and "say" in lines[0]
    assert "1" in lines[0]  # minutes late number is printed


def test_reply_of_30_bytes_closes(env):
    i = item()
    rec(env, i)
    (env / "replies" / "r1.md").write_text("x" * 30)
    assert delegations.close(False) == [(i, ledger.items()[i]["receipts"][0]["id"])]
    assert delegations.needs_lines(ledger.items(), late(45)) != []  # dry run closed nothing
    delegations.close(True)
    assert delegations.needs_lines(ledger.items(), late(45)) == []


def test_five_byte_reply_does_not_close(env):
    i = item()
    rec(env, i)
    (env / "replies" / "r1.md").write_text("12345")
    assert delegations.close(True) == []
    assert len(delegations.needs_lines(ledger.items(), late(45))) == 1


def test_unmodified_template_does_not_close(env):
    i = item()
    tpl = env / "tpl.md"
    tpl.write_text("Write your answer here, replacing this text entirely.\n")
    delegations.main(["record", "--item", i, "--via", "fleet", "--to", "w", "--reply", str(env / "replies" / "r2.md"),
                      "--text-file", str(env / "req.txt"), "--template-file", str(tpl)])
    (env / "replies" / "r2.md").write_text(tpl.read_text())
    assert delegations.close(True) == []
    (env / "replies" / "r2.md").write_text("A real answer of sufficient length.\n")
    assert len(delegations.close(True)) == 1


def test_unknown_or_closed_item_exits_2(env):
    assert rec(env, "L0101-999") == 2
    i = item()
    ledger.append(i, "done", {"evidence": "x"})
    assert rec(env, i) == 2


def test_disabled_writes_nothing(env, monkeypatch):
    monkeypatch.setenv("HARNESS_DELEGATIONS", "0")
    i = item()
    assert rec(env, i) == 0
    assert ledger.items()[i]["receipts"] == []
    assert delegations.record_receipt(i, "say", "w", str(env / "replies" / "x"), "t") is None


def test_two_receipts_same_target_stay_separate(env):
    i = item()
    rec(env, i, name="a.md")
    rec(env, i, name="b.md")
    assert len(ledger.items()[i]["receipts"]) == 2
    (env / "replies" / "a.md").write_text("y" * 40)
    delegations.close(True)
    assert len(delegations.needs_lines(ledger.items(), late(45))) == 1


def test_closing_event_from_other_actor_is_ignored(env):
    i = item()
    rec(env, i)
    rid = ledger.items()[i]["receipts"][0]["id"]
    ledger.append(i, "assign-close", {"receipt": rid}, actor="agent")
    assert len(delegations.needs_lines(ledger.items(), late(45))) == 1


def test_remote_check_failure_keeps_receipt_open(env):
    (env / "cfg" / "delegations.json").write_text(json.dumps({"remote_check_cmd": ["python3", "-c", "import sys; sys.exit(1)"]}))
    i = item()
    delegations.main(["record", "--item", i, "--via", "pair", "--to", "w", "--reply", str(env / "replies" / "r.md"),
                      "--text-file", str(env / "req.txt"), "--remote"])
    assert delegations.close(True) == []
    assert delegations.main(["close", "--go"]) == 0
    (env / "cfg" / "delegations.json").write_text(json.dumps({"remote_check_cmd": ["python3", "-c", "pass"]}))
    assert len(delegations.close(True)) == 1


def test_receipt_stores_hash_and_head_not_full_text(env):
    i = item()
    (env / "req.txt").write_text("S" * 500)
    rec(env, i)
    r = ledger.items()[i]["receipts"][0]
    assert len(r["head"]) == 80 and len(r["sha256"]) == 64


def test_needs_in_ledger_cli_output(env, capsys):
    i = item()
    rec(env, i, mins=-10)
    assert ledger.main(["needs"]) == 0
    assert "unanswered" in capsys.readouterr().out


def test_bad_args_and_bad_via(env):
    assert delegations.main(["record"]) == 3
    i = item()
    assert delegations.main(["record", "--item", i, "--via", "carrier-pigeon", "--to", "w", "--reply",
                             str(env / "replies" / "r.md"), "--text-file", str(env / "req.txt")]) == 2
