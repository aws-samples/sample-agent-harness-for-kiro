# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the done-evidence upgrade of utils/ledger.py and utils/ledger_evidence.py (temp dirs, synthetic data).

---
type: code
kind: test
purpose: Cover evidence resolution, acceptance mapping, weak and forced closes, stamps and the report
status: active
pii: none
tags: [scope/tests, topic/ledger, topic/evidence]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import ledger, ledger_evidence  # noqa: E402
from conftest import run_git  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch):
    root = tmp_path / "root"
    root.mkdir()
    (root / "docs").mkdir()
    (root / "docs" / "note.md").write_text("proof\n")
    cfgp = tmp_path / "ledger.json"
    cfgp.write_text(json.dumps({"strict_evidence": True, "stamp_from": "2000-01-01", "legacy_actors": ["seed"]}))
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("HARNESS_LEDGER_CONFIG", str(cfgp))
    monkeypatch.setattr(ledger, "ROOT", root)
    return root


def run(*args):
    return ledger.main(list(args))


def new(accept=()):
    a = []
    for x in accept:
        a += ["--accept", x]
    return ledger.open_item({"title": "t", "kind": "task", "accept": list(accept)})


def state(i):
    return ledger.items()[i]


def test_existing_file_is_accepted_and_stamped(env):
    i = new()
    assert run("done", i, "--evidence", "docs/note.md") == 0
    it = state(i)
    assert it["state"] == "done"
    ev = [e for e in ledger.read_events() if e["event"] == "done"][0]
    assert ev["data"]["gate"] == "checked"


def test_path_with_anchor_is_accepted(env):
    i = new()
    assert run("done", i, "--evidence", "docs/note.md#top") == 0


def test_missing_path_is_refused_and_item_stays_open(env, capsys):
    i = new()
    assert run("done", i, "--evidence", "docs/nope.md") == 2
    assert state(i)["state"] == "queued"
    assert "--evidence-text" in capsys.readouterr().err


def _git(root, *a):
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
             GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    return run_git(["-C", str(root), *a], capture_output=True, text=True, env=e, check=True).stdout.strip()


def test_real_commit_accepted_and_unknown_hex_refused(env):
    _git(env, "init", "-q")
    _git(env, "add", "docs/note.md")
    _git(env, "commit", "-q", "-m", "x")
    sha = _git(env, "rev-parse", "HEAD")
    i = new()
    assert run("done", i, "--evidence", sha) == 0
    j = new()
    assert run("done", j, "--evidence", "0" * 40) == 2
    assert state(j)["state"] == "queued"


def test_url_is_unverified_and_accepted(env):
    r = ledger_evidence.resolve_ref("https://example.com/x", env)
    assert r["status"] == "unverified"
    i = new()
    assert run("done", i, "--evidence", "https://example.com/x") == 0


def test_two_accept_lines_one_mapped_is_refused(env, capsys):
    i = new(["WHEN a, THE x SHALL y", "WHEN b, THE x SHALL z"])
    assert run("done", i, "--evidence", "a1 -> docs/note.md") == 2
    err = capsys.readouterr().err
    assert "a2" in err and "a1:" not in err
    assert run("done", i, "--evidence", "a1 -> docs/note.md", "--evidence", "a2 -> docs/note.md") == 0


def test_mapping_with_no_accept_lines_is_refused(env):
    i = new()
    assert run("done", i, "--evidence", "a1 -> docs/note.md") == 2


def test_text_only_on_item_with_accept_lines_refused_then_forced(env):
    i = new(["WHEN a, THE x SHALL y"])
    assert run("done", i, "--evidence-text", "checked by eye") == 2
    assert run("done", i, "--evidence-text", "checked by eye", "--force-weak", "--reason", "no file exists") == 0
    ev = [e for e in ledger.read_events() if e["event"] == "done"][-1]["data"]
    assert ev["gate"] == "forced" and ev["weak"] == 1 and ev["reason"] == "no file exists"
    assert state(i)["forced"] is True and state(i)["weak"] == 1


def test_force_without_reason_is_refused(env):
    i = new(["WHEN a, THE x SHALL y"])
    assert run("done", i, "--evidence-text", "x", "--force-weak") == 2
    assert state(i)["state"] == "queued"


def test_no_evidence_no_accept_is_refused_unless_forced(env):
    i = new()
    assert run("done", i) == 2
    assert run("done", i, "--force-weak", "--reason", "nothing to show") == 0
    assert state(i)["weak"] == 1


def test_forced_even_when_nothing_failing_is_counted_weak(env):
    i = new()
    assert run("done", i, "--evidence", "docs/note.md", "--force-weak", "--reason", "just because") == 0
    ev = [e for e in ledger.read_events() if e["event"] == "done"][-1]["data"]
    assert ev["gate"] == "forced" and ev["weak"] == 1


def test_hand_appended_done_does_not_close(env, capsys):
    i = new()
    ledger.append(i, "done", {"evidence": "made up"})
    assert state(i)["state"] == "queued" and state(i)["ungated"] == 1
    assert run("report") == 0
    assert "ungated 1" in capsys.readouterr().out


def test_legacy_actor_and_old_events_still_fold(env):
    i = new()
    ledger.append(i, "done", {"evidence": "x"}, actor="seed")
    assert state(i)["state"] == "done"


def test_dotdot_path_is_refused(env):
    i = new()
    assert run("done", i, "--evidence", "../etc/passwd") == 2
    with pytest.raises(ValueError):
        ledger_evidence.resolve_ref("../../etc/passwd", env)


def test_symlink_escape_is_refused(env, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("x")
    (env / "link").symlink_to(outside)
    with pytest.raises(ValueError):
        ledger_evidence.resolve_ref("link", env)


def test_report_counts_weak_share(env, capsys):
    a, b, c = new(), new(), new()
    run("done", a, "--evidence", "docs/note.md")
    run("done", b, "--evidence-text", "eye", "--force-weak", "--reason", "r")
    run("done", c, "--evidence", "docs/note.md")
    r = ledger_evidence.report(ledger.read_events(), ledger.items(), 7, datetime.now().astimezone())
    assert r["done"] == 3 and r["weak"] == 1 and r["forced"] == 1
    assert abs(r["weak_share"] - 1 / 3) < 1e-9


def test_default_config_is_inert(tmp_path, monkeypatch):
    """Shipped defaults: legacy callers behave exactly as before."""
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("HARNESS_LEDGER_CONFIG", str(tmp_path / "missing.json"))
    i = ledger.open_item({"title": "t"})
    ledger.append(i, "done", {"evidence": "x"})
    assert ledger.items()[i]["state"] == "done"
    assert ledger.main(["done", ledger.open_item({"title": "u"}), "--evidence", "anything"]) == 0


def test_accept_command_adds_line(env):
    i = new()
    assert run("accept", i, "--line", "WHEN a, THE x SHALL y") == 0
    assert state(i)["accept"] == ["WHEN a, THE x SHALL y"]
    assert run("done", i, "--evidence", "docs/note.md") == 2


def test_bad_args_exit_3(env):
    assert run("done") == 3
