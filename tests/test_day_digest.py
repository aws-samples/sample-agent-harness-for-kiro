# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/day_digest.py: needs-you versus FYI separation and named causes.

Synthetic ledger items and rows only.

---
type: code
kind: test
purpose: Cover the day digest renderer against spec cases 1 to 10 plus untrusted-text and CLI negatives
status: active
pii: none
tags: [scope/tests, topic/day-cycle]
---
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import day_digest as dd  # noqa: E402

NOW = datetime(2026, 12, 7, 19, 0, tzinfo=timezone.utc)


def item(i, state="running", kind="task", rec="", decision="", **kw):
    d = {"id": f"L1207-{i:03d}", "title": f"t{i}", "kind": kind, "state": state, "decision": decision,
         "recommendation": rec, "not_before": "", "created": NOW.isoformat()}
    d.update(kw)
    return d


def section(md, name):
    m = re.search(r"## %s\n(.*?)(?=\n## |\Z)" % re.escape(name), md, re.S)
    return m.group(1) if m else ""


def bullets(md, name):
    return [ln for ln in section(md, name).splitlines() if ln.startswith("- ")]


def status_file(tmp_path, **kw):
    p = tmp_path / "status.json"
    p.write_text(json.dumps(kw))
    return str(p)


STALE = {"kind": "stale_input", "name": "mail index", "data_at": (NOW - timedelta(hours=50)).isoformat()}


def test_session_owned_items_are_fyi_and_waiting_is_one_card():  # 1
    items = [item(i) for i in range(30)] + [
        item(100, "waiting-on-user", "decision", "A", "A or B?"), item(101, "waiting-on-user", "approval", "yes", "ok?")]
    md, data = dd.render("end", [], items, NOW)
    needs = bullets(md, "Needs you")
    assert len(needs) == 1 and "2 open item(s) wait on you" in needs[0] and "L1207-100" in needs[0]
    assert "2 blocked with a decision card" in needs[0]
    assert any("30 open item(s) are owned by a running session" in x for x in bullets(md, "FYI"))
    assert data["counts"]["needs"] == 1


def test_waiting_item_without_recommendation_counts_but_is_not_a_decision_card():
    md, _ = dd.render("end", [], [item(1, "queued", "approval")], NOW)
    needs = bullets(md, "Needs you")
    assert len(needs) == 1 and "blocked with a decision card" not in needs[0]


def test_twelve_repos_behind_main_make_no_needs_card():  # 2
    rows = [{"kind": "repo", "name": f"r{i}", "unpushed": 0, "behind": 2} for i in range(12)]
    md, data = dd.render("end", rows, [], NOW)
    assert data["counts"]["needs"] == 0 and "nothing waits on you" in section(md, "Needs you")
    assert any("12 repo(s) behind main" in x for x in bullets(md, "FYI"))


def test_unpushed_commits_on_two_repos_make_one_card():  # 3
    rows = [{"kind": "repo", "name": "alpha", "unpushed": 2, "behind": 0},
            {"kind": "repo", "name": "beta", "unpushed": 1, "behind": 3},
            {"kind": "repo", "name": "gamma", "unpushed": 0, "behind": 1}]
    md, data = dd.render("end", rows, [], NOW)
    needs = bullets(md, "Needs you")
    assert len(needs) == 1 and "2 repo(s) have unpushed commits" in needs[0] and "alpha" in needs[0]
    fyi = "\n".join(bullets(md, "FYI"))
    assert "repo beta: 1 unpushed, 3 behind main" in fyi and "1 repo(s) behind main" in fyi


def test_down_service_text_has_every_field():  # 4
    row = {"kind": "service", "unit": "svc-a", "host": "hosta", "expected": "active", "actual": "failed",
           "restarts": 4, "since": "2026-12-07T10:00:00Z"}
    md, _ = dd.render("end", [row], [], NOW, {"service_checks": {"svc-a": "check-svc --unit svc-a"}})
    text = bullets(md, "Needs you")[0]
    for part in ("svc-a", "hosta", "expected active", "actual failed", "restarts 4", "since 2026-12-07T10:00:00Z",
                 "check-svc --unit svc-a"):
        assert part in text


def test_service_without_configured_check_says_so():
    row = {"kind": "service", "unit": "svc-b", "host": "h", "expected": "active", "actual": "dead"}
    md, _ = dd.render("end", [row], [], NOW)
    assert "no check command configured" in md


def test_missing_status_file(tmp_path):  # 5
    md, _ = dd.render("end", [STALE], [], NOW, {"status_file": str(tmp_path / "absent.json")})
    assert "no sync status on this host" in md
    md2, _ = dd.render("end", [STALE], [], NOW, {})
    assert "no sync status on this host" in md2


def test_failed_last_sync_shows_error_text(tmp_path):  # 6
    sf = status_file(tmp_path, ok=False, error="connection refused by synthetic host")
    md, _ = dd.render("end", [STALE], [], NOW, {"status_file": sf})
    assert "last sync failed: connection refused by synthetic host" in md and "untrusted" in md


def test_breaker_open(tmp_path):  # 7
    sf = status_file(tmp_path, ok=True, breaker_open=True)
    md, _ = dd.render("end", [STALE], [], NOW, {"status_file": sf})
    assert "breaker open" in md


def test_ok_status_with_old_data_says_writers_did_not_refresh(tmp_path):  # 8
    sf = status_file(tmp_path, ok=True, breaker_open=False, last_ok_at="2026-12-05T17:00:00Z")
    md, _ = dd.render("end", [STALE], [], NOW, {"status_file": sf})
    assert "writers did not refresh" in md and "50 h old" in md


def test_fresh_input_is_not_reported(tmp_path):
    fresh = dict(STALE, data_at=(NOW - timedelta(hours=2)).isoformat())
    md, data = dd.render("end", [fresh], [], NOW, {})
    assert data["counts"]["needs"] == 0


def test_error_text_is_cut_and_single_line(tmp_path):
    sf = status_file(tmp_path, ok=False, error="boom\n" + "x" * 500)
    md, _ = dd.render("end", [STALE], [], NOW, {"status_file": sf})
    line = bullets(md, "Needs you")[0]
    assert "\n" not in line and len(line) < 420 and "..." in line


def test_needs_cap_adds_and_n_more():  # 9
    rows = [{"kind": "service", "unit": f"u{i}", "host": "h", "expected": "up", "actual": "down"} for i in range(12)]
    md, data = dd.render("end", rows, [], NOW, {"needs_cap": 9})
    needs = bullets(md, "Needs you")
    assert len(needs) == 10 and needs[-1] == "- and 3 more" and data["counts"]["needs"] == 12


def test_line_one_counts_equal_section_counts():  # 10
    rows = [{"kind": "repo", "name": "a", "unpushed": 1, "behind": 0},
            {"kind": "service", "unit": "u", "host": "h", "expected": "up", "actual": "down"},
            {"name": "s1", "status": "degraded", "detail": "blind input"}, {"name": "s2", "status": "ok", "detail": ""}]
    md, data = dd.render("end", rows, [item(1), item(2, "waiting-on-user", "decision", "A", "q")], NOW)
    m = re.search(r"needs you: (\d+) \| FYI: (\d+) \| skipped: (\d+)", md.splitlines()[0])
    n, f, k = map(int, m.groups())
    assert n == len(bullets(md, "Needs you")) == data["counts"]["needs"]
    assert f == len(bullets(md, "FYI")) and k == 1


def test_section_order_and_retire_counts_first():
    rows = [{"kind": "retire", "name": "old-a", "reason": "idle 30d"}, {"kind": "retire", "name": "old-b", "reason": "done"}]
    md, _ = dd.render("end", rows, [], NOW)
    heads = re.findall(r"^## (.+)$", md, re.M)
    assert heads == ["Needs you", "FYI", "Steps", "Retire proposals"]
    assert section(md, "Retire proposals").splitlines()[0] == "2 proposal(s):"


def test_start_phase_does_not_card_ledger_items():
    md, data = dd.render("start", [], [item(1, "waiting-on-user", "decision", "A", "q")], NOW)
    assert data["counts"]["needs"] == 0 and data["counts"]["fyi"] == 1


def test_done_and_dropped_items_are_ignored():
    md, data = dd.render("end", [], [item(1, "done"), item(2, "dropped")], NOW)
    assert data["counts"] == {"needs": 0, "fyi": 0, "skipped": 0}


def test_show_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HARNESS_HOST", "hosta")
    cp = tmp_path / "c.json"
    cp.write_text(json.dumps({"digest_dir": str(tmp_path / "d")}))
    assert dd.main(["show", "end", "--config", str(cp)]) == 1
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "2026-12-07-end-hosta.md").write_text("hello digest\n")
    assert dd.main(["show", "end", "--config", str(cp)]) == 0
    assert "hello digest" in capsys.readouterr().out
    assert dd.main(["show", "midday"]) == 3
