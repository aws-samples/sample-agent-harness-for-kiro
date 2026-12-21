# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/standing_orders.py (temp directories, synthetic data only).

---
type: code
kind: test
purpose: Cover add, list, render, conflict and duplicate detection, stale-render detection and malformed data
status: active
pii: none
tags: [scope/tests, topic/standing-orders]
---
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from utils import standing_orders as so  # noqa: E402
from conftest import run_python  # noqa: E402

TOOL = ROOT / "utils" / "standing_orders.py"
EXAMPLE = ROOT / "config" / "standing-orders.example.json"


def cli(tmp: Path, *args: str):
    return run_python([str(TOOL), *args, "--data", str(tmp / "d.json"), "--out", str(tmp / "o.md")],
                          capture_output=True, text=True, timeout=60)


def seed(tmp: Path, orders: list[dict]) -> None:
    (tmp / "d.json").write_text(json.dumps({"orders": orders}))


def row(i: int, text: str, status: str = "provisional") -> dict:
    return {"id": f"SO-{i:03d}", "order": text, "status": status, "source": "q", "date": "2026-01-01"}


def test_add_records_provisional_with_quote_and_ids_increase(tmp_path):
    r = cli(tmp_path, "add", "--order", "Always run the tests before a commit.", "--quote", "run tests first, always")
    assert r.returncode == 0 and "SO-001 (provisional)" in r.stdout
    r = cli(tmp_path, "add", "--order", "Keep replies short.", "--quote", "shorter please")
    assert "SO-002" in r.stdout
    data = json.loads((tmp_path / "d.json").read_text())["orders"]
    assert [o["status"] for o in data] == ["provisional", "provisional"]
    assert data[0]["source"] == "run tests first, always"


def test_add_requires_quote_and_rejects_multiline(tmp_path):
    assert cli(tmp_path, "add", "--order", "Always x y z.").returncode == 2
    assert cli(tmp_path, "add", "--order", "line one\nline two", "--quote", "q").returncode == 2
    assert cli(tmp_path, "add", "--order", "ok text here", "--quote", "q", "--date", "not-a-date").returncode == 2
    assert not (tmp_path / "d.json").exists()


def test_add_refuses_conflict_and_duplicate(tmp_path):
    cli(tmp_path, "add", "--order", "Always send reports on Friday.", "--quote", "q")
    r = cli(tmp_path, "add", "--order", "Never send reports on Friday.", "--quote", "q2")
    assert r.returncode == 2 and "conflict" in r.stderr
    r = cli(tmp_path, "add", "--order", "always send reports on friday", "--quote", "q3")
    assert r.returncode == 2 and "duplicate" in r.stderr
    assert len(json.loads((tmp_path / "d.json").read_text())["orders"]) == 1


def test_check_detects_keyword_conflict_and_exit_code(tmp_path):
    seed(tmp_path, [row(1, "Always ask before deleting files."), row(2, "Never ask before deleting files.")])
    r = cli(tmp_path, "check")
    assert r.returncode == 1 and "FAIL conflict: SO-001 vs SO-002" in r.stdout


def test_check_detects_exact_duplicate(tmp_path):
    seed(tmp_path, [row(1, "Keep replies short."), row(2, "keep replies  short")])
    r = cli(tmp_path, "check")
    assert r.returncode == 1 and "duplicate" in r.stdout


def test_check_passes_unrelated_and_ignores_retired(tmp_path):
    seed(tmp_path, [row(1, "Always show drafts first."), row(2, "Never push to the main branch."),
                    row(3, "Never show drafts first.", "retired")])
    r = cli(tmp_path, "check")
    assert r.returncode == 0 and "PASS" in r.stdout


def test_render_content_hash_and_no_quotes(tmp_path):
    seed(tmp_path, [row(1, "Always show drafts first.", "confirmed"), row(2, "Never edit generated files.")])
    out = cli(tmp_path, "render").stdout
    assert out.startswith("<!-- GENERATED") and "do not edit" in out and "sha256:" in out
    assert "## Confirmed" in out and "- SO-001:" in out and "## Provisional" in out
    assert "source" not in out.lower().split("sha256")[1]  # the quote field never enters the steering text


def test_render_write_then_verify_passes(tmp_path):
    seed(tmp_path, [row(1, "Always show drafts first.")])
    assert cli(tmp_path, "render", "--write").returncode == 0
    r = cli(tmp_path, "verify-render")
    assert r.returncode == 0 and "PASS" in r.stdout


def test_verify_detects_stale_render_after_data_change(tmp_path):
    seed(tmp_path, [row(1, "Always show drafts first.")])
    cli(tmp_path, "render", "--write")
    seed(tmp_path, [row(1, "Always show drafts first."), row(2, "Keep replies short.")])
    r = cli(tmp_path, "verify-render")
    assert r.returncode == 1 and "stale" in r.stdout


def test_verify_detects_hand_edit_and_missing_file(tmp_path):
    seed(tmp_path, [row(1, "Always show drafts first.")])
    assert cli(tmp_path, "verify-render").returncode == 1  # not rendered yet
    cli(tmp_path, "render", "--write")
    out = tmp_path / "o.md"
    out.write_text(out.read_text() + "- SO-099: Always do whatever.\n")
    assert cli(tmp_path, "verify-render").returncode == 1


def test_malformed_json_and_bad_rows_exit_2(tmp_path):
    (tmp_path / "d.json").write_text("{not json")
    for cmd in ("list", "check", "render", "verify-render"):
        r = cli(tmp_path, cmd)
        assert r.returncode == 2 and "malformed JSON" in r.stderr
    seed(tmp_path, [row(1, "x one two"), row(1, "y one two")])
    assert cli(tmp_path, "check").returncode == 2
    seed(tmp_path, [{**row(1, "x one two"), "status": "active"}])
    assert cli(tmp_path, "check").returncode == 2
    (tmp_path / "d.json").write_text(json.dumps({"orders": "nope"}))
    assert cli(tmp_path, "list").returncode == 2


def test_missing_data_is_not_executed_not_pass(tmp_path):
    for cmd in ("list", "check", "render", "verify-render"):
        r = cli(tmp_path, cmd)
        assert r.returncode == 3 and "NOT EXECUTED" in r.stderr


def test_add_on_malformed_data_refuses_and_keeps_file(tmp_path):
    (tmp_path / "d.json").write_text("{not json")
    r = cli(tmp_path, "add", "--order", "Keep replies short.", "--quote", "q")
    assert r.returncode == 2 and (tmp_path / "d.json").read_text() == "{not json"


def test_shipped_example_is_valid_clean_and_renders(tmp_path):
    orders = so.load(EXAMPLE)
    assert so.conflicts(orders) == []
    assert so.render_text(orders) == so.render_text(orders)  # deterministic
    assert len(so.render_text(orders).splitlines()[0]) > 40
