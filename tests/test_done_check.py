# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/done_check.py (including its --hook mode) and the ledger session and park additions.

Temp ledger directories and synthetic items only.

---
type: code
kind: test
purpose: Cover the done check and its --hook stop mode against spec cases 1 to 8 plus the ledger park and session fields
status: active
pii: none
tags: [scope/tests, topic/drive-to-done]
---
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import done_check as dc  # noqa: E402
from utils import ledger  # noqa: E402
from conftest import run_python  # noqa: E402

TODAY = date.today()
FUTURE = (TODAY + timedelta(days=5)).isoformat()
PAST = (TODAY - timedelta(days=2)).isoformat()


@pytest.fixture(autouse=True)
def led(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "ledger"))
    monkeypatch.delenv("HARNESS_SESSION", raising=False)
    monkeypatch.setenv("HARNESS_DONE_CHECK_CONFIG", str(tmp_path / "dc.json"))
    return tmp_path / "ledger"


def new(title="t", session="s1", **extra):
    return ledger.open_item({"title": title, "session": session, **extra})


def ask(i, rec="go with A"):
    ledger.append(i, "ask", {"decision": "A or B?", "recommendation": rec})


def park(i, until):
    ledger.append(i, "park", {"reason": "waiting on a review", "resume_step": "rerun the check", "until": until})


def test_no_items_exit_0():  # 1
    assert dc.main(["--session", "s1"]) == 0


def test_running_item_is_an_offender(capsys):  # 2
    i = new("write the report")
    assert dc.main(["--session", "s1"]) == 1
    out = capsys.readouterr().out
    assert i in out and "write the report" in out and "no end state" in out


def test_parked_until_future_is_fine():  # 3
    i = new()
    park(i, FUTURE)
    assert dc.main(["--session", "s1"]) == 0


def test_parked_with_past_date_is_offender(capsys):  # 4
    i = new()
    park(i, PAST)
    assert dc.main(["--session", "s1"]) == 1
    assert "has passed" in capsys.readouterr().out


def test_waiting_with_recommendation_ok_without_is_offender():  # 5
    i = new()
    ask(i)
    assert dc.main(["--session", "s1"]) == 0
    j = new("second")
    ledger.append(j, "ask", {"decision": "q", "recommendation": ""})
    found = dc.offenders(ledger.items(), "s1", TODAY.isoformat())
    assert [o["id"] for o in found] == [j] and "without a recommendation" in found[0]["missing"]


def test_other_sessions_item_ignored():  # 6
    new(session="s2")
    assert dc.main(["--session", "s1"]) == 0
    assert dc.main(["--session", "s2"]) == 1


def test_json_output_parses(capsys):  # 7
    i = new()
    assert dc.main(["--session", "s1", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["offenders"][0]["id"] == i and {"title", "age", "missing"} <= set(data["offenders"][0])


def test_hook_advises_and_exits_0_unless_enforced(tmp_path, monkeypatch, capsys):  # 8
    new()
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s1"})))
    assert dc.hook_main() == 0
    assert "no end state" in capsys.readouterr().err
    (tmp_path / "dc.json").write_text(json.dumps({"enforce": True}))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "s1"})))
    assert dc.hook_main() == 2


def test_hook_is_quiet_when_nothing_is_open(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert dc.hook_main() == 0 and capsys.readouterr().err == ""


def test_hook_survives_garbage_event(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    assert dc.hook_main() == 0


def test_hook_script_runs_as_subprocess(tmp_path, led):
    new()
    env = {"HARNESS_LEDGER_DIR": str(led), "HARNESS_DONE_CHECK_CONFIG": str(tmp_path / "dc.json"),
           "HARNESS_SESSION": "s1", "PATH": "/usr/bin:/bin"}
    r = run_python([str(ROOT / "utils" / "done_check.py"), "--hook"], input="{}", text=True,
                       capture_output=True, env=env, timeout=30)
    assert r.returncode == 0 and "no end state" in r.stderr


def test_done_dropped_and_reopened_items():
    a, b, c = new("a"), new("b"), new("c")
    ledger.append(a, "done", {"evidence": "docs/x.md"})
    ledger.append(b, "drop", {})
    ledger.append(c, "done", {"evidence": "x"})
    ledger.append(c, "reopen", {})
    assert [o["id"] for o in dc.offenders(ledger.items(), "s1", TODAY.isoformat())] == [c]


def test_no_session_checks_every_item():
    new(session="s1")
    new(session="s2")
    assert len(dc.offenders(ledger.items(), None, TODAY.isoformat())) == 2


def test_unreadable_ledger_dir_exits_3(tmp_path, monkeypatch, capsys):
    bad = tmp_path / "afile"
    bad.write_text("x")
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(bad))
    assert dc.main(["--session", "s1"]) == 3


def test_bad_args_exit_3():
    assert dc.main(["--bogus"]) == 3
    assert dc.main(["--today", "yesterday"]) == 3


def test_park_without_date_is_still_an_offender():
    i = new()
    ledger.append(i, "park", {"reason": "r", "resume_step": "s", "until": ""})
    assert "without a resume date" in dc.offenders(ledger.items(), "s1", TODAY.isoformat())[0]["missing"]


# ledger additions
def test_ledger_cli_park_and_open_session(capsys):
    assert ledger.main(["open", "--title", "ship it", "--session", "s9"]) == 0
    i = capsys.readouterr().out.strip()
    assert ledger.items()[i]["session"] == "s9"
    assert ledger.main(["park", i, "--reason", "r", "--resume-step", "s", "--until", FUTURE]) == 0
    it = ledger.items()[i]
    assert it["park"]["until"] == FUTURE and it["not_before"] == FUTURE
    assert ledger.main(["park", i, "--reason", "r", "--resume-step", "s", "--until", "tomorrow"]) == 2
    assert ledger.main(["park", i, "--until", FUTURE]) == 2


def test_ledger_items_without_session_still_fold():
    i = ledger.open_item({"title": "old style"})
    assert ledger.items()[i]["session"] == "" and ledger.items()[i]["park"] == {}
