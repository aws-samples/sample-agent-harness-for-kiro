# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/now.py (temp directories, synthetic data only).

---
type: code
kind: test
purpose: Cover the needs-you cap, one line per session, line cap, atomic write, fail-loud ledger and malformed input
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

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import ledger  # noqa: E402
import now  # noqa: E402
from conftest import run_python  # noqa: E402


def setup(tmp_path, monkeypatch, cfg=None):
    monkeypatch.setattr(now, "ROOT", tmp_path)
    (tmp_path / "config").mkdir()
    if cfg is not None:
        (tmp_path / "config" / "now.json").write_text(json.dumps(cfg))
    led = tmp_path / "ledger"
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(led))
    return led


def ask(led, n, title="Pick one", rec="option A"):
    return ledger.open_item({"title": f"{title} {n}", "decision": f"Question {n}?", "recommendation": rec,
                             "state": "waiting-on-user"}, d=led)


def test_empty_everything(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    text = now.render()
    assert "nothing waits on you" in text
    assert "## Sessions  none" in text


def test_needs_capped_at_five_and_overflow_line(tmp_path, monkeypatch):
    led = setup(tmp_path, monkeypatch)
    for n in range(8):
        ask(led, n)
    top = now.needs_lines(now.config(), led)
    numbered = [x for x in top if x[0].isdigit()]
    assert len(numbered) == 5
    assert top[-1].startswith("(+3 more waiting")
    assert "rec: option A" in numbered[0] and 'type: "' in numbered[0]


def test_config_cannot_raise_cap_above_five(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch, {"max_needs": 50, "max_lines": 9999})
    cfg = now.config()
    assert cfg["max_needs"] == 5 and cfg["max_lines"] == 60


def test_bad_config_falls_back(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    (tmp_path / "config" / "now.json").write_text("{not json")
    assert now.config()["max_needs"] == 5
    (tmp_path / "config" / "now.json").write_text(json.dumps({"max_needs": "many", "line_width": True}))
    assert now.config()["max_needs"] == 5 and now.config()["line_width"] == 110


def test_only_waiting_items_count(tmp_path, monkeypatch):
    led = setup(tmp_path, monkeypatch)
    ledger.open_item({"title": "just a task"}, d=led)
    i = ask(led, 1)
    ledger.append(i, "answer", {"quote": "yes"}, d=led)
    assert now.needs_lines(now.config(), led) == []


def test_one_line_per_session_sorted(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    sd = tmp_path / ".harness" / "status"
    sd.mkdir(parents=True)
    (sd / "alpha.md").write_text("Running the build\nsecond line ignored\n")
    (sd / "beta.md").write_text("\n\nBLOCKED on a decision\n")
    (sd / "gamma.md").write_text("DONE shipped\n")
    (sd / "bad name!.md").write_text("ignored: bad name\n")
    (sd / "empty.md").write_text("")
    text = now.render()
    rows = [ln for ln in text.splitlines() if ln.startswith("- ")]
    assert len(rows) == 4
    assert rows[0].split()[1] == "BLOCK" and "beta" in rows[0]
    assert "second line" not in text and "bad name" not in text


def test_total_lines_capped_with_overflow(tmp_path, monkeypatch):
    led = setup(tmp_path, monkeypatch)
    for n in range(7):
        ask(led, n)
    sd = tmp_path / ".harness" / "status"
    sd.mkdir(parents=True)
    for n in range(100):
        (sd / f"s{n:03d}.md").write_text("working\n")
    lines = now.render().splitlines()
    assert len(lines) <= 40
    assert "more sessions" in lines[-1]


def test_untrusted_text_is_cleaned_and_cut(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    sd = tmp_path / ".harness" / "status"
    sd.mkdir(parents=True)
    (sd / "x.md").write_text("working \x1b[31mred\x07 " + "z" * 500 + "\n")
    row = [ln for ln in now.render().splitlines() if ln.startswith("- ")][0]
    assert "\x1b" not in row and "\x07" not in row
    assert len(row) < 160


def test_malformed_ledger_line_is_skipped(tmp_path, monkeypatch):
    led = setup(tmp_path, monkeypatch)
    ask(led, 1)
    shard = next(led.glob("*.jsonl"))
    with shard.open("a") as f:
        f.write("{torn line\n[1, 2]\n")
    assert len(now.needs_lines(now.config(), led)) == 1


def test_unreadable_ledger_fails_loud(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    bad = tmp_path / "ledger"
    bad.write_text("i am a file, not a directory")
    text = now.render()
    assert "needs NOT READ" in text and "nothing waits on you" not in text


def test_write_is_atomic_and_private(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    p = now.write()
    assert p.read_text().startswith("# now")
    assert (p.stat().st_mode & 0o777) == 0o600
    assert not list(p.parent.glob("*.tmp"))
    p2 = now.write()
    assert p2 == p


def test_cli_write_and_usage(tmp_path):
    env = dict(os.environ, HARNESS_HOME=str(tmp_path), HARNESS_LEDGER_DIR=str(tmp_path / "led"))
    r = run_python([str(KIT / "utils" / "now.py"), "write"], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and (tmp_path / ".harness" / "now.md").exists()
    r = run_python([str(KIT / "utils" / "now.py"), "bogus"], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 2
