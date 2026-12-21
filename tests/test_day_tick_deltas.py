# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the day_tick.py additions: weekend override and nudge kinds with graduation.

Temp dirs and synthetic data only.

---
type: code
kind: test
purpose: Cover spec 51 parts A and B (weekend bypass, shadow/live nudges, per-kind off file, graduation, cap, hash-only receipts)
status: active
pii: none
tags: [scope/tests, topic/day-cycle]
---
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import day_tick as dt  # noqa: E402

SAT = "2026-12-12T19:00:00"   # a Saturday
MON = "2026-12-07T19:00:00"
PY = "python3"


def ok_step():
    return [PY, "-c", "import json;print(json.dumps({'status':'ok','detail':'fine'}))"]


def make_cfg(tmp_path, **extra):
    cfg = {"tz": "UTC", "digest_dir": str(tmp_path / "dd"), "mode": "act",
           "steps": [{"name": "s1", "phase": "end", "argv": ok_step()}]}
    cfg.update(extra)
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps(cfg))
    return dt.load_config(p), p


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("HARNESS_HOST", "hosta")
    monkeypatch.delenv("HARNESS_DAYTICK", raising=False)


def tick(cfg, now=SAT, **kw):
    lines = []
    dt.tick(cfg, "end", dt.parse_now(cfg, now), host="hosta", out=lines.append, **kw)
    return lines


# ---- A. weekend override
def test_a1_saturday_without_flag_is_off(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    assert tick(cfg)[0].startswith("off: weekend")


def test_a2_flag_runs(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    lines = tick(cfg, ignore_weekend=True, by="pat")
    assert not lines[0].startswith("off")
    assert (Path(cfg["digest_dir"]) / "2026-12-12-end-hosta.md").exists()


def test_a3_kill_switch_still_wins(tmp_path, monkeypatch):
    cfg, _ = make_cfg(tmp_path)
    monkeypatch.setenv("HARNESS_DAYTICK", "0")
    assert tick(cfg, ignore_weekend=True)[0] == "off: HARNESS_DAYTICK=0"


def test_a3b_off_until_file_still_wins(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    d = Path(cfg["digest_dir"])
    d.mkdir(parents=True)
    (d / "off-until").write_text("2026-12-31\n")
    assert "off file" in tick(cfg, ignore_weekend=True)[0]


def test_a4_digest_names_the_bypass(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    tick(cfg, ignore_weekend=True, by="pat")
    md = (Path(cfg["digest_dir"]) / "2026-12-12-end-hosta.md").read_text()
    assert md.splitlines()[0] == "weekend bypass by pat"
    data = json.loads((Path(cfg["digest_dir"]) / "2026-12-12-end-hosta.json").read_text())
    assert data["weekend_bypass"] == "pat"


def test_a4b_default_who_is_os_user_and_sanitized(tmp_path, monkeypatch):
    cfg, _ = make_cfg(tmp_path)
    monkeypatch.setattr(dt.getpass, "getuser", lambda: "os user;x")
    tick(cfg, ignore_weekend=True)
    md = (Path(cfg["digest_dir"]) / "2026-12-12-end-hosta.md").read_text()
    assert md.splitlines()[0] == "weekend bypass by osuserx"


def test_a4c_flag_on_a_weekday_records_no_bypass(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    tick(cfg, now=MON, ignore_weekend=True)
    assert "weekend bypass" not in (Path(cfg["digest_dir"]) / "2026-12-07-end-hosta.md").read_text()


def test_a5_next_run_without_flag_is_off(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    tick(cfg, ignore_weekend=True)
    assert tick(cfg)[0].startswith("off: weekend")


def test_a6_config_unchanged_byte_for_byte(tmp_path):
    cfg, p = make_cfg(tmp_path)
    before = p.read_bytes()
    assert dt.main(["--config", str(p), "tick", "end", "--now", SAT, "--ignore-weekend", "--by", "pat"]) == 0
    assert p.read_bytes() == before


def test_a_status_flag(tmp_path, capsys):
    cfg, p = make_cfg(tmp_path)
    lines = []
    dt.status(cfg, ["end"], dt.parse_now(cfg, SAT), host="hosta", out=lines.append, ignore_weekend=True)
    assert "off switches: none set" in lines
    lines = []
    dt.status(cfg, ["end"], dt.parse_now(cfg, SAT), host="hosta", out=lines.append)
    assert any("weekend" in x for x in lines)


# ---- B. nudges
def now(day="2026-12-07"):
    return dt.parse_now({"tz": "UTC"}, f"{day}T10:00:00")


def sender_factory(result="sent"):
    calls = []

    def send(target, text):
        calls.append((target, text))
        return result, ("busy" if result == "busy" else "")
    return send, calls


def receipts(cfg, kind="stuck"):
    return [json.loads(x) for x in (Path(cfg["digest_dir"]) / "nudges" / f"{kind}.jsonl").read_text().splitlines()]


def test_b1_shadow_receipt_no_send(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"stuck": "shadow"})
    send, calls = sender_factory()
    r = dt.nudge(cfg, "stuck", "worker1", "please continue", now(), sender=send, out=lambda m: None)
    assert r["result"] == "would-send" and calls == []
    assert receipts(cfg)[0]["target"] == "worker1"


def test_b2_live_idle_one_send(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"stuck": "live"})
    send, calls = sender_factory("sent")
    r = dt.nudge(cfg, "stuck", "worker1", "please continue", now(), sender=send, out=lambda m: None)
    assert r["result"] == "sent" and calls == [("worker1", "please continue")]


def test_b3_live_busy_no_send_receipt_says_busy(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"stuck": "live"})
    send, calls = sender_factory("busy")
    r = dt.nudge(cfg, "stuck", "worker1", "x y", now(), sender=send, out=lambda m: None)
    assert r["result"] == "busy"
    assert receipts(cfg)[0]["result"] == "busy"


def test_b4_off_file_beats_live_config(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"stuck": "live"})
    d = Path(cfg["digest_dir"])
    d.mkdir(parents=True)
    (d / "off-stuck").write_text("")
    send, calls = sender_factory()
    r = dt.nudge(cfg, "stuck", "worker1", "x", now(), sender=send, out=lambda m: None)
    assert r["result"] == "skipped" and calls == []


def test_b4b_unlisted_kind_and_off_are_skipped(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"quiet": "off"})
    send, calls = sender_factory()
    for kind in ("quiet", "unknown"):
        assert dt.nudge(cfg, kind, "w", "x", now(), sender=send, out=lambda m: None)["result"] == "skipped"
    assert calls == []


def seed_receipts(cfg, kind, n, days, wrong=0):
    """Write n counted receipts spread over `days` weekdays."""
    start = date(2026, 11, 2)  # a Monday
    wd = []
    d = start
    while len(wd) < days:
        if d.weekday() < 5:
            wd.append(d)
        d += timedelta(days=1)
    for i in range(n):
        dt._append_nudge(cfg, kind, {"id": f"{i:08x}", "kind": kind, "result": "would-send",
                                     "day": wd[i % days].isoformat()})
    for i in range(wrong):
        dt._append_nudge(cfg, kind, {"event": "wrong", "id": f"{i:08x}"})


def test_b5_graduation_thresholds(tmp_path):
    cfg, _ = make_cfg(tmp_path)
    seed_receipts(cfg, "a", 19, 10)
    assert dt.graduation(cfg, "a")[0] is False
    seed_receipts(cfg, "b", 20, 10)
    ready, have = dt.graduation(cfg, "b")
    assert ready and have == {"receipts": 20, "working_days": 10, "wrong_targets": 0}
    seed_receipts(cfg, "c", 20, 9)
    assert dt.graduation(cfg, "c")[0] is False
    seed_receipts(cfg, "d", 20, 10, wrong=1)
    assert dt.graduation(cfg, "d")[0] is False


def test_b5b_graduation_cli_prints_and_never_edits_config(tmp_path, capsys):
    cfg, p = make_cfg(tmp_path, nudges={"b": "shadow"})
    seed_receipts(cfg, "b", 20, 10)
    before = p.read_bytes()
    assert dt.main(["--config", str(p), "graduation", "b"]) == 0
    assert "ready" in capsys.readouterr().out and "not ready" not in capsys.readouterr().out
    assert p.read_bytes() == before


def test_b5c_mark_wrong(tmp_path, capsys):
    cfg, p = make_cfg(tmp_path)
    seed_receipts(cfg, "b", 20, 10)
    assert dt.mark_wrong(cfg, "b", "00000003") is True
    assert dt.graduation(cfg, "b")[0] is False
    assert dt.mark_wrong(cfg, "b", "ffffffff") is False


def test_b6_cap_reached_no_further_sends(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"stuck": "live"}, nudge_daily_cap=2)
    send, calls = sender_factory("sent")
    res = [dt.nudge(cfg, "stuck", "w", "x", now(), sender=send, out=lambda m: None)["result"] for _ in range(4)]
    assert res == ["sent", "sent", "capped", "capped"] and len(calls) == 2
    # a new day starts fresh
    assert dt.nudge(cfg, "stuck", "w", "x", now("2026-12-08"), sender=send, out=lambda m: None)["result"] == "sent"


def test_b7_receipt_holds_hash_not_text(tmp_path):
    cfg, _ = make_cfg(tmp_path, nudges={"stuck": "shadow"})
    text = "secret-looking-words-" + "z" * 5
    dt.nudge(cfg, "stuck", "w", text, now(), out=lambda m: None)
    raw = (Path(cfg["digest_dir"]) / "nudges" / "stuck.jsonl").read_text()
    assert text not in raw and "text_sha256" in raw


def test_b_bad_config_and_args(tmp_path):
    with pytest.raises(dt.BadArgs):
        make_cfg(tmp_path, nudges={"stuck": "on"})
    with pytest.raises(dt.BadArgs):
        make_cfg(tmp_path, graduation={"min_receipts": "x"})
    cfg, _ = make_cfg(tmp_path)
    with pytest.raises(dt.BadArgs):
        dt.nudge(cfg, "../x", "w", "t", now(), out=lambda m: None)
    with pytest.raises(dt.BadArgs):
        dt.nudge(cfg, "k", "w x", "t", now(), out=lambda m: None)
    with pytest.raises(dt.BadArgs):
        dt.nudge(cfg, "k", "w", "  ", now(), out=lambda m: None)
