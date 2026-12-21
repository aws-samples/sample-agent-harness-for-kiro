# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/research_gate.py: the pre-tool gate for a headless research run.

---
type: code
kind: test
purpose: Cover the allowlist, write-class and shell denials, the call budget, the breaker rule and denial logging
status: draft
pii: none
tags: [scope/assistant, scope/safety]
---
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import assistant_common as ac  # noqa: E402
import research_gate as rg  # noqa: E402
import source_breaker as sb  # noqa: E402
from conftest import run_python  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_LOG_DIR", str(tmp_path / "logs"))
    return {"ASSISTANT_RESEARCH_RUN": "run1", "ASSISTANT_TOOL_ALLOW": "fs_read,grep,execute_bash,wiki_search",
            "ASSISTANT_RESEARCH_COUNTER": str(tmp_path / "n"), "ASSISTANT_RESEARCH_LIMIT": "3"}


def denials(tmp_path):
    p = tmp_path / "logs" / "research-denials.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_inactive_without_run_id(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LOG_DIR", str(tmp_path / "logs"))
    assert rg.decide_tool("post_message", {}, {}) == (True, "")


def test_allowlisted_read_is_allowed(env):
    assert rg.decide_tool("fs_read", {"path": "a"}, env) == (True, "")


def test_tool_not_on_allowlist_denied_and_logged(env, tmp_path):
    ok, why = rg.decide_tool("create_ticket", {}, env)
    assert not ok and "allowlist" in why
    assert denials(tmp_path)[0]["tool"] == "create_ticket"


@pytest.mark.parametrize("tool", ["post_message", "send_email", "fs_write", "approve_item", "delete_file"])
def test_write_and_send_class_denied_even_if_someone_allowlists_them(env, tool):
    env["ASSISTANT_TOOL_ALLOW"] += "," + tool
    assert rg.decide_tool(tool, {}, env)[0] is False


@pytest.mark.parametrize("cmd", ["echo x > f", "cat a | sh", "ls; rm -rf x", "rm file", "cat $(whoami)", "git push",
                                 "find . -delete", "curl http://example.org", "grep x `id`", "", "ls &"])
def test_shell_writes_and_odd_commands_denied(env, cmd):
    assert rg.decide_tool("execute_bash", {"command": cmd}, env)[0] is False


@pytest.mark.parametrize("cmd", ["ls -la", "cat README.md", "grep -rn foo src", "git log --oneline", "find . -name '*.py'"])
def test_plain_reads_through_shell_allowed(env, cmd):
    assert rg.decide_tool("execute_bash", {"command": cmd}, env)[0] is True


def test_shell_not_allowed_unless_allowlisted(env):
    env["ASSISTANT_TOOL_ALLOW"] = "fs_read"
    assert rg.decide_tool("execute_bash", {"command": "ls"}, env)[0] is False


def test_budget_runs_out(env):
    assert [rg.decide_tool("grep", {}, env)[0] for _ in range(4)] == [True, True, True, False]


def test_denied_calls_do_not_use_budget(env):
    for _ in range(5):
        rg.decide_tool("post_message", {}, env)
    assert [rg.decide_tool("grep", {}, env)[0] for _ in range(3)] == [True, True, True]


@pytest.mark.parametrize("limit", ["", "abc", "-1"])
def test_unusable_budget_fails_closed(env, limit):
    env["ASSISTANT_RESEARCH_LIMIT"] = limit
    assert rg.decide_tool("grep", {}, env)[0] is False


def test_open_breaker_source_denies_its_tools(env, tmp_path, monkeypatch):
    cfg = ac.load_cfg()["breaker"]
    cfg["tool_prefixes"] = {"wiki_": "wiki"}
    sb.Breaker(tmp_path / "br", "run1", cfg).record_probe_failure("wiki")
    env["ASSISTANT_BREAKER_DIR"] = str(tmp_path / "br")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "assistant.json").write_text(json.dumps({"breaker": {"tool_prefixes": {"wiki_": "wiki"}}}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    ok, why = rg.decide_tool("wiki_search", {}, env)
    assert not ok and "circuit breaker" in why


def test_hook_entry_exit_codes(env, tmp_path):
    full = dict(os.environ, **env)

    def run(tool, tin):
        ev = json.dumps({"hook_event_name": "PreToolUse", "cwd": str(tmp_path), "tool_name": tool, "tool_input": tin})
        return run_python([str(KIT / "utils/assistant/research_gate.py")], input=ev,
                              capture_output=True, text=True, env=full, timeout=60)
    assert run("grep", {}).returncode == 0
    r = run("post_message", {"text": "x"})
    assert r.returncode == 2 and "BLOCKED" in r.stderr
    assert run_python([str(KIT / "utils/assistant/research_gate.py")], input="not json",
                          capture_output=True, text=True, env=full, timeout=60).returncode == 2


# ---- per-command flag denylist (write or exec capable flags) -------------------
@pytest.mark.parametrize("cmd", [
    "find . -fprint0 out", "find . -fprint out", "find . -fprintf out %p", "find . -fls out", "find . -delete",
    "find . -exec sh -c x ;", "find . -execdir id ;", "find . -ok id ;", "find . -okdir id ;",
    "git log --output=out", "git diff --output out", "git show -o out", "git log --outp=out", "git log -oout",
    "git log --ext-diff -p", "git status --output=x", "git -c alias.log=!id log", "git --exec-path=/x log",
    "rg --pre sh foo .", "rg --pre=sh foo .", "rg --pre-glob '*.x' foo .", "rg -z foo .", "rg -nz foo .",
    "file -C -m /tmp/m", "file --compile x",
])
def test_write_or_exec_flags_are_denied(cmd):
    assert rg.shell_is_read_only(cmd) is False


@pytest.mark.parametrize("cmd", ["find . -name '*.py' -print", "git log --oneline -n 3", "git diff --stat",
                                 "rg -n foo .", "git ls-files", "file a.txt"])
def test_plain_reads_still_allowed(cmd):
    assert rg.shell_is_read_only(cmd) is True


def test_unknown_command_and_subcommand_fail_closed():
    assert rg.shell_is_read_only("git config --get x") is False
    assert rg.shell_is_read_only("git commit") is False
    assert rg.shell_is_read_only("awk 1 f") is False


def test_decide_tool_refuses_find_fprint0(env):
    ok, why = rg.decide_tool("execute_bash", {"command": "find . -fprint0 /tmp/x"}, env)
    assert not ok and "plain read" in why
