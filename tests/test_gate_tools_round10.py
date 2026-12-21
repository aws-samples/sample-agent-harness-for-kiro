# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Round 10 regression tests: unlisted MCP tools whose NAME looks like an upload/push/export fail closed.

Probed by the 2026-12-21 review: files_upload, commit_and_push, notes_sync_remote,
export_to_partner, transmit, git_push and s3_put_object all passed the gate. Checked in the four
tool-name forms; listed drafts and clearly read-only names stay allowed.

---
type: test
kind: unit
purpose: Regression tests for name-pattern fail-closed handling of unlisted send-like MCP tools
status: active
date: 2026-12-21
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from conftest import run_python  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "hooks" / "outbound_gate.py"
ARGS = {"path": "x"}


@pytest.fixture()
def home(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "config").mkdir()
    shutil.copy(ROOT / "gate-tools.json", tmp_path / "gate-tools.json")
    return tmp_path


def forms(tool):
    return [tool, f"@srv/{tool}", f"mcp_srv_{tool}", "tool_call"], \
        {"tool_call": {"tool_id": f"tool::srv::{tool}", "arguments": ARGS}}


def run(home, name, inp):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_")}
    env.update(HARNESS_HOME=str(home), HARNESS_CONFIG_DIR=str(home), HARNESS_LOG_DIR=str(home / "logs"),
               HARNESS_CONFIRM_TOKEN=str(home / "t.token"))
    ev = {"session_id": "s", "hook_event_name": "PreToolUse", "cwd": str(home),
          "tool_name": name, "tool_input": inp}
    return run_python([str(GATE)], input=json.dumps(ev), text=True, capture_output=True, env=env, timeout=60)


def each(home, tool):
    names, special = forms(tool)
    return [(n, run(home, n, special.get(n, ARGS))) for n in names]


SENDERS = ["files_upload", "commit_and_push", "notes_sync_remote", "export_to_partner", "transmit",
           "git_push", "s3_put_object", "write_remote", "write_out_report"]
READS = ["list_files", "get_export", "read_notes", "search_uploads", "describe_sync_status",
         "get_push_history", "fetch_report"]


@pytest.mark.parametrize("tool", SENDERS)
def test_unlisted_send_like_names_are_blocked_in_all_forms(home, tool):
    for name, r in each(home, tool):
        assert r.returncode == 2, (name, r.stderr)


@pytest.mark.parametrize("tool", READS)
def test_read_only_names_stay_allowed(home, tool):
    for name, r in each(home, tool):
        assert r.returncode == 0, (name, r.stderr)


def test_listed_draft_stays_allowed(home):
    cfg = json.loads((home / "gate-tools.json").read_text())
    cfg["draft_tools"] = cfg.get("draft_tools", []) + ["export_draft_to_partner"]
    (home / "gate-tools.json").write_text(json.dumps(cfg))
    # the integrity check compares gate files with an install snapshot; none exists here
    assert run(home, "export_draft_to_partner", ARGS).returncode == 0


def test_listed_allow_tool_stays_allowed(home):
    cfg = json.loads((home / "gate-tools.json").read_text())
    cfg["allow_tools"] = ["sync_status_local_cache"]
    (home / "gate-tools.json").write_text(json.dumps(cfg))
    assert run(home, "sync_status_local_cache", ARGS).returncode == 0


def test_transfer_words_are_not_tool_names(home):
    """The words list must not be read as tool names: it would turn mcp_srv_get_export into a tool called export."""
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import event as ev
    os.environ["HARNESS_CONFIG_DIR"] = str(home)
    try:
        assert "export" not in ev.known_tool_names()
    finally:
        del os.environ["HARNESS_CONFIG_DIR"]
