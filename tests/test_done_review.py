# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/done_review.py (fake sources, temp dirs, synthetic data only).

---
type: code
kind: test
purpose: Cover type matching, status-line verdict parsing, never-done rules, remote failure and counts
status: active
pii: none
tags: [scope/tests, topic/orchestration, topic/retire]
---
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import done_review as dr  # noqa: E402

CFG = {"types": {"build": {"done": "x", "check": "y", "never_retire": False},
                 "coordination": {"done": "n", "check": "n", "never_retire": True}},
       "tabs": {"build": ["build"], "coordination": ["control-room"]}, "human_words": ["human", "operator", "user"]}


class Src:
    def __init__(self, sessions, texts, states=None, items=None, remote_ok=True):
        self._s, self.texts, self.states, self._i = sessions, texts, states or {}, items or []

    def sessions(self):
        return self._s

    def state(self, name):
        return self.states.get(name, "idle")

    def status_text(self, name, remote):
        return f"status-{name}.md", self.texts.get(name)

    def items(self):
        return self._i


def one(name, text, state="idle", items=None, remote=False, typ_cfg=CFG):
    src = Src([(name, remote)], {name: text}, {name: state}, items)
    return dr.review(typ_cfg, src)[0]


def test_done_idle_no_items_is_done_with_retire_command():
    r = one("build-x", "DONE")
    assert r["verdict"] == "DONE" and r["retire"] == "retire.py build-x" and "status-build-x.md:1" in r["evidence"]


def test_open_item_naming_session_blocks_done_with_weak_link_note():
    r = one("build-x", "DONE", items=[{"id": "L1", "title": "polish build-x docs", "xref": "", "source": ""}])
    assert r["verdict"] == "ACTIVE" and "weak link" in r["evidence"] and "L1" in r["evidence"] and r["retire"] == ""


def test_unknown_type_is_active():
    r = one("mystery", "DONE")
    assert r["type"] == "unknown" and r["verdict"] == "ACTIVE"


def test_coordination_never_done():
    r = one("control-room", "DONE")
    assert r["type"] == "coordination" and r["verdict"] == "ACTIVE" and "never retired" in r["evidence"]


def test_prefix_form_applies_but_mid_sentence_mention_does_not():
    assert one("build-x", "NOTES: DONE, waiting only for review")["verdict"] == "DONE"
    assert one("build-x", "Finished the parser, all done with the tests")["verdict"] == "ACTIVE"
    assert one("build-x", "waiting on review, then DONE")["verdict"] == "ACTIVE"
    assert one("build-x", "READY TO RETIRE")["verdict"] == "DONE"


def test_blocked_naming_the_human_is_blocked_on_human():
    assert one("build-x", "BLOCKED (waiting on the human: aliases)")["verdict"] == "BLOCKED-ON-HUMAN"
    assert one("build-x", "BLOCKED-ON-HUMAN: pick a name")["verdict"] == "BLOCKED-ON-HUMAN"


def test_blocked_without_human_is_active():
    assert one("build-x", "BLOCKED at step 1")["verdict"] == "ACTIVE"


def test_parked():
    assert one("build-x", "PARKED until Monday")["verdict"] == "PARKED"


def test_remote_unreadable_is_active():
    src = Src([("build-r", True)], {"build-r": None})
    r = dr.review(CFG, src)[0]
    assert r["verdict"] == "ACTIVE" and r["evidence"] == "remote unreadable"


def test_working_session_with_done_line_is_active():
    r = one("build-x", "DONE", state="working")
    assert r["verdict"] == "ACTIVE" and "working" in r["evidence"]


def test_unknown_state_is_not_idle():
    assert one("build-x", "DONE", state="unknown")["verdict"] == "ACTIVE"


def test_waiting_approval_is_blocked_on_human():
    assert one("build-x", "doing things", state="waiting-approval")["verdict"] == "BLOCKED-ON-HUMAN"


def test_type_matching_rules():
    assert dr.type_of("RET: build-x", CFG) == "build"
    assert dr.type_of("BUILD_two", CFG) == "build"
    assert dr.type_of("build two", CFG) == "build"
    assert dr.type_of("builder", CFG) == "unknown"
    assert dr.type_of("build", CFG) == "build"


def test_counts_line_sums_to_rows_and_long_text_is_cut():
    src = Src([("build-a", False), ("build-b", False), ("zzz", False)],
              {"build-a": "DONE", "build-b": "X" * 500, "zzz": "DONE"})
    rows = dr.review(CFG, src)
    out = dr.render(rows)
    assert out[0].startswith("# | session")
    counts_line = [x for x in out if x.startswith("DONE ")][0]
    nums = [int(p.split()[-1].rstrip(")")) for p in counts_line.replace("(total", ",").split(",")[:4]]
    assert sum(nums) == len(rows) == 3
    assert max(len(r["evidence"]) for r in rows) < 260
    assert any(x.startswith("to retire (text only") and "retire.py build-a" in x for x in out)


def test_remote_pull_failure_through_real_sources(tmp_path, monkeypatch):
    cfg = dict(CFG, remote_sessions=["build-r"], remote_pull_cmd=["python3", "-c", "import sys; sys.exit(1)"])
    s = dr.Sources(cfg)
    label, text = s.status_text("build-r", True)
    assert text is None
