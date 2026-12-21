# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/ledger.py and utils/ledger_prompt.py (temp directories, synthetic data only).

---
type: code
kind: test
purpose: Cover ledger fold, torn lines, size limit, concurrency, needs order, seeds and the restart-block check
status: active
pii: none
tags: [scope/tests, topic/ledger]
---
"""
from __future__ import annotations

import json
import multiprocessing
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import ledger, ledger_prompt  # noqa: E402
from conftest import run_python  # noqa: E402


@pytest.fixture()
def led(tmp_path, monkeypatch):
    d = tmp_path / "ledger"
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(d))
    return d


def _open(title="t", **kw):
    return ledger.open_item({"title": title, "kind": "task", **kw})


def _wait(title="q"):
    return ledger.open_item({"title": title, "kind": "decision", "decision": "A or B?",
                             "recommendation": "A, because it is reversible.", "state": "waiting-on-user"})


def _shard(d):
    return next(d.glob("*.jsonl"))


# ----------------------------------------------------------------------------- fold
def test_ids_and_modes(led):
    a, b = _open(), _open()
    assert a != b and a.startswith("L") and a.endswith("-001") and b.endswith("-002")
    assert stat.S_IMODE(os.stat(_shard(led)).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(led).st_mode) == 0o700


def test_done_is_terminal_until_reopen(led):
    i = _open()
    ledger.append(i, "done", {"evidence": "docs/x.md"})
    ledger.append(i, "ask", {"decision": "q", "recommendation": "r"})
    ledger.append(i, "drop", {})
    it = ledger.items()[i]
    assert it["state"] == "done" and it["evidence"] == ["docs/x.md"]
    ledger.append(i, "reopen", {})
    assert ledger.items()[i]["state"] == "queued"
    ledger.append(i, "drop", {})
    assert ledger.items()[i]["state"] == "dropped"
    ledger.append(i, "done", {"evidence": "later"})
    assert ledger.items()[i]["state"] == "dropped"


def test_ask_then_answer(led):
    i = _open()
    ledger.append(i, "ask", {"decision": "ship?", "recommendation": "yes"})
    assert ledger.items()[i]["state"] == "waiting-on-user"
    ledger.append(i, "answer", {"quote": "yes, ship it"}, actor="user")
    it = ledger.items()[i]
    assert it["state"] == "running" and it["quote"] == "yes, ship it" and it["decision"] == ""


def test_event_for_unknown_item_ignored(led):
    ledger.append("L0101-999", "done", {"evidence": "x"})
    assert ledger.items() == {}


# ----------------------------------------------------------------------------- storage
def test_torn_last_line_skipped(led):
    i = _open("keep")
    with open(_shard(led), "ab") as fh:
        fh.write(b'{"ts": "2099-01-01T00:00:00+00:00", "item": "L1-1", "event": "op')
    assert list(ledger.items()) == [i]


def test_oversize_event_refused_and_nothing_written(led):
    i = _open()
    before = _shard(led).read_bytes()
    with pytest.raises(ValueError):
        ledger.append(i, "done", {"evidence": "x" * 4000})
    assert _shard(led).read_bytes() == before


def test_line_just_under_limit_accepted(led):
    i = _open()
    ledger.append(i, "done", {"evidence": "x" * 3000})
    assert ledger.items()[i]["state"] == "done"


def _worker(d, n):
    os.environ["HARNESS_LEDGER_DIR"] = d
    for _ in range(n):
        ledger.open_item({"title": "p"})


def test_concurrent_writers_lose_nothing(led):
    ps = [multiprocessing.Process(target=_worker, args=(str(led), 15)) for _ in range(4)]
    [p.start() for p in ps]
    [p.join(60) for p in ps]
    its = ledger.items()
    assert len(its) == 60 and len({*its}) == 60  # no loss, no duplicate id
    for ln in _shard(led).read_text().splitlines():
        json.loads(ln)


# ----------------------------------------------------------------------------- needs
def test_needs_order_and_parked_filter(led):
    q = _open("queued task")
    w = _wait("waiting q")
    _open("parked", not_before="2099-01-01")
    d = _open("finished")
    ledger.append(d, "done", {"evidence": "e"})
    got = [x["id"] for x in ledger.needs(ledger.items())]
    assert got == [w, q]
    assert [x["id"] for x in ledger.needs(ledger.items(), today="2100-01-01")][-1] != d
    assert len(ledger.needs(ledger.items(), today="2100-01-01")) == 3


# ----------------------------------------------------------------------------- seeds
def test_example_seeds_load_once(led):
    seeds = ROOT / "config" / "ledger-seeds.example.json"
    assert ledger.seed(seeds) == 3
    assert ledger.seed(seeds) == 0
    its = ledger.items()
    assert len(its) == 3
    waiting = [x for x in its.values() if x["state"] == "waiting-on-user"]
    assert len(waiting) == 1 and waiting[0]["recommendation"]
    assert any(x["not_before"] for x in its.values())


def test_seed_waiting_without_recommendation_refused(led, tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"items": [{"seed_id": "a", "title": "t", "decision": "q"}]}))
    with pytest.raises(ValueError):
        ledger.seed(f)
    assert ledger.items() == {}


def test_seeds_have_no_personal_markers():
    text = (ROOT / "config" / "ledger-seeds.example.json").read_text()
    assert "/home/" not in text and "/Users/" not in text and "@" not in text


# ----------------------------------------------------------------------------- CLI
def _cli(led, *args):
    env = {**os.environ, "HARNESS_LEDGER_DIR": str(led)}
    return run_python([str(ROOT / "utils" / "ledger.py"), *args],
                          capture_output=True, text=True, env=env, timeout=60)


def test_cli_rules(led):
    r = _cli(led, "open", "--title", "x")
    assert r.returncode == 0
    i = r.stdout.strip()
    assert _cli(led, "ask", i, "--decision", "q").returncode == 2          # no recommendation
    assert _cli(led, "ask", i, "--decision", "q", "--rec", "r").returncode == 0
    assert _cli(led, "answer", i).returncode == 2                           # no quote
    assert _cli(led, "done", i).returncode == 2                             # no evidence
    assert _cli(led, "done", "L0000-000", "--evidence", "e").returncode == 2  # unknown id
    assert _cli(led, "open", "--title", "w", "--decision", "q").returncode == 2
    assert _cli(led, "answer", i, "--quote", "go").returncode == 0
    assert _cli(led, "done", i, "--evidence", "tests/x").returncode == 0
    assert "nothing waits" in _cli(led, "needs").stdout


# ----------------------------------------------------------------------------- restart block
def _prompt(tmp_path, text):
    p = tmp_path / "start.md"
    p.write_text(text)
    return p


def test_block_then_check_passes_then_new_item_fails(led, tmp_path):
    w, t = _wait(), _open("later task")
    _open("later", not_before="2099-01-01")
    blk = ledger_prompt.block()
    assert w in blk and t in blk and "Parked" in blk
    p = _prompt(tmp_path, "# start\n\n" + blk)
    assert ledger_prompt.check(p) == []
    new = _open("added after the block")
    bad = ledger_prompt.check(p)
    assert any(new in b and "missing" in b for b in bad)
    assert any("changed since" in b for b in bad)


def test_state_change_makes_hash_stale(led, tmp_path):
    i = _open()
    p = _prompt(tmp_path, ledger_prompt.block())
    ledger.append(i, "ask", {"decision": "q", "recommendation": "r"})
    assert any("changed since" in b for b in ledger_prompt.check(p))


def test_closed_item_does_not_need_to_be_listed(led, tmp_path):
    i = _open()
    p = _prompt(tmp_path, ledger_prompt.block())
    ledger.append(i, "done", {"evidence": "e"})
    bad = ledger_prompt.check(p)
    assert not any("missing" in b for b in bad)


def test_waiting_item_without_recommendation_fails(led, tmp_path):
    i = ledger.open_item({"title": "q", "decision": "q?", "recommendation": "", "state": "waiting-on-user"})
    p = _prompt(tmp_path, ledger_prompt.block())
    bad = ledger_prompt.check(p)
    assert any(i in b and "no recommendation" in b for b in bad)


def test_unreadable_ledger_fails_closed(led, tmp_path):
    _open()
    p = _prompt(tmp_path, ledger_prompt.block())
    for f in led.glob("*.jsonl"):
        os.chmod(f, 0)
    try:
        if os.access(_shard(led), os.R_OK):
            pytest.skip("running as a user that ignores file modes")
        assert any("unreadable" in b for b in ledger_prompt.check(p))
        r = run_python([str(ROOT / "utils" / "ledger_prompt.py"), "check", str(p)],
                           capture_output=True, text=True, env={**os.environ, "HARNESS_LEDGER_DIR": str(led)}, timeout=60)
        assert r.returncode == 1
    finally:
        for f in led.glob("*.jsonl"):
            os.chmod(f, 0o600)


def test_ledger_path_not_a_directory_fails_closed(tmp_path, monkeypatch):
    f = tmp_path / "file"
    f.write_text("x")
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(f))
    p = _prompt(tmp_path, "<!-- ledger:begin sha=abc -->\n")
    assert any("unreadable" in b for b in ledger_prompt.check(p))


def test_missing_prompt_fails(led, tmp_path):
    assert ledger_prompt.check(tmp_path / "nope.md")


def test_no_block_passes_unless_required(led, tmp_path):
    p = _prompt(tmp_path, "# plain prompt\n")
    assert ledger_prompt.check(p) == []
    assert ledger_prompt.check(p, require=True)


def test_prompt_cli_roundtrip(led, tmp_path):
    _wait()
    env = {**os.environ, "HARNESS_LEDGER_DIR": str(led)}
    run = lambda *a: run_python([str(ROOT / "utils" / "ledger_prompt.py"), *a],  # noqa: E731
                                    capture_output=True, text=True, env=env, timeout=60)
    b = run("block", "--session", "build lane: running")
    assert b.returncode == 0 and "build lane: running" in b.stdout
    p = _prompt(tmp_path, b.stdout)
    assert run("check", str(p), "--require").returncode == 0
    _open("new")
    assert run("check", str(p)).returncode == 1
    assert run("bogus").returncode == 2
