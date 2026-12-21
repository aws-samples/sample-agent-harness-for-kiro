# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Gate-level regression tests for the A2 review: wrapper unwrapping and tool-name whitespace.

---
type: test
kind: unit
purpose: Regression tests for gate wrapper unwrapping and tool-name whitespace
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import run_python  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "hooks" / "outbound_gate.py"
ARGS = {"channel": "C-EXAMPLE-1", "text": "hello"}


@pytest.fixture()
def home(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "gate-tools.json").write_text((ROOT / "gate-tools.json").read_text())
    return tmp_path


def run(home, tool, tool_input):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_")}
    env.update(HARNESS_HOME=str(home), HARNESS_CONFIG_DIR=str(home), HARNESS_LOG_DIR=str(home / "logs"),
               HARNESS_CONFIRM_TOKEN=str(home / "t.token"))
    ev = json.dumps({"hook_event_name": "PreToolUse", "cwd": str(home), "tool_name": tool,
                     "tool_input": tool_input})
    return run_python([str(GATE)], input=ev, text=True, capture_output=True,
                          env=env, timeout=60)


@pytest.mark.parametrize("wrapper", ["tool_call", "call_tool", "use_tool", "mcp_call", "invoke",
                                     "toolCall", " tool_call "])
@pytest.mark.parametrize("shape", [
    {"toolId": "post_message", "arguments": ARGS},
    {"tool": "post_message", "arguments": ARGS},
    {"id": "post_message", "args": ARGS},
    {"name": "post_message", "input": ARGS},
    {"tool_name": "tool::slack::post_message", "arguments": ARGS},
    {"function": {"name": "post_message", "arguments": ARGS}},
    {"toolId": "post_message", "arguments": ARGS, "tool": "read_file"}])  # conflicting ids
def test_wrapped_send_is_blocked(home, wrapper, shape):
    r = run(home, wrapper, shape)
    assert r.returncode == 2, r.stderr


@pytest.mark.parametrize("shape", [{}, {"arguments": ARGS}, {"mystery": "post_message"},
                                   {"toolId": 7, "arguments": ARGS}])
def test_wrapper_without_resolvable_inner_fails_closed(home, shape):
    r = run(home, "tool_call", shape)
    assert r.returncode == 2 and "wrapper" in r.stderr


def test_wrapped_read_still_allowed(home):
    assert run(home, "tool_call", {"toolId": "read_file", "arguments": {"path": "x"}}).returncode == 0


@pytest.mark.parametrize("name", ["post message", "  post_message", "post_message  ", "POST  MESSAGE",
                                  "Post\tMessage"])
def test_whitespace_tool_name_still_classified(home, name):
    assert run(home, name, ARGS).returncode == 2


# ---- round 3 regressions ----------------------------------------------------------------------
@pytest.mark.parametrize("tool,inp", [
    ("tool_call", {"tool_id": "tool_call", "arguments": {"tool_id": "post_message", "arguments": ARGS}}),
    ("dispatch_tool", {"tool_id": "post_message", "arguments": ARGS}),
    ("invoke_mcp_tool", {"tool_id": "post_message", "arguments": ARGS}),
    ("proxy-function", {"name": "post_message", "arguments": ARGS}),
    ("dispatch_tool", {}),
    ("tool_call", {"tool_id": "tool_call", "arguments": {}}),
])
def test_r3_nested_and_unlisted_wrappers_fail_closed(home, tool, inp):
    r = run(home, tool, inp)
    assert r.returncode == 2, r.stderr


def test_r3_wrapper_depth_limit_and_reads_still_work(home):
    deep = {"tool_id": "read_file", "arguments": {"path": "x"}}
    for _ in range(6):
        deep = {"tool_id": "tool_call", "arguments": deep}
    assert run(home, "tool_call", deep).returncode == 2
    assert run(home, "dispatch_tool", {"tool_id": "read_file", "arguments": {"path": "x"}}).returncode == 0
    two = {"tool_id": "tool_call", "arguments": {"tool_id": "read_file", "arguments": {"path": "x"}}}
    assert run(home, "tool_call", two).returncode == 0


# Synthetic detector inputs, assembled at run time so no phone number or user:pass URL
# literal sits in the shipped source (the gate under test must still see the full string).
_PHONE = "+49" + " 170 " + "1234567"
_CRED_URL = "https://" + "user" + ":" + "pass" + "@example.net/i.png"

ENFORCE = {"enforce": True, "targets": {"t": {"tools": ["post_message"], "channels": ["C-EXAMPLE-1"]}}}


@pytest.mark.parametrize("extra", [{"also_to": "EVIL"}, {"recipient_email": "evil@example.com"},
                                   {"meta": {"deep": ["UABCDEFGHI"]}}, {"meta": {"phone": _PHONE}},
                                   {"link": "https://bob@example.net/x"}, {"x": "ops@example.org"}])
def test_r3_enforce_scans_every_leaf(extra):
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    args = {"channel": "C-EXAMPLE-1", **extra}
    ok, _ = destinations.check(ENFORCE, "post_message", args)
    assert ok is False
    assert destinations.check(ENFORCE, "post_message", {"channel": "C-EXAMPLE-1", "text": "hi",
                                                        "replyTo": "1712345678.000100"})[0]


def test_r3_enforce_blocks_unlisted_recipient_key_with_address_value():
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    assert not destinations.check(ENFORCE, "post_message", {"channel": "C-EXAMPLE-1", "also_to": "UABCDEFGHI"})[0]


@pytest.mark.parametrize("content", ["null", "[]", "\"x\"", "5"])
def test_r3_null_or_nonobject_destinations_file_fails_closed(home, content):
    (home / "config" / "destinations.json").write_text(content)
    r = run(home, "post_message", ARGS)
    assert r.returncode == 2 and "destinations" in r.stderr


# ---- round 4: draft with send flag, name-shape coverage, nested/batch wrappers -----------------
DRAFT_ARGS = {"to": "a@example.com", "subject": "s", "body": "b"}


def test_r4_draft_passes_but_draft_with_send_flag_needs_a_token(home):
    assert run(home, "email_draft", DRAFT_ARGS).returncode == 0
    for extra in ({"send": True}, {"sendNow": "true"}, {"send_now": 1}, {"sendImmediately": "TRUE"},
                  {"SEND": "Yes"}, {"operation": "SEND"}):
        r = run(home, "email_draft", {**DRAFT_ARGS, **extra})
        assert r.returncode == 2 and "token" in r.stderr, extra
    assert run(home, "email_draft", {**DRAFT_ARGS, "send": False}).returncode == 0
    # the same rule for a draft-flag tool: draft:true plus send:true is a send
    assert run(home, "email_reply", {**DRAFT_ARGS, "draft": True}).returncode == 0
    assert run(home, "email_reply", {**DRAFT_ARGS, "draft": True, "send": True}).returncode == 2
    # and a token bound to that exact call lets it through
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import approval
    args = {**DRAFT_ARGS, "send": True}
    approval.write_token(home / "t.token", approval.call_hash("email_draft", args), "email_draft")
    assert run(home, "email_draft", args).returncode == 0


SEND_NAMES = ["slack_post_message", "gmail_send_email", "outlook_send_mail", "email_reply_all",
              "create_event", "chat.postMessage", "server.send_message", "functions.send_email",
              "MCP__server__SEND_MESSAGE", "createEvent", "calendar-book-room", "notify_channel"]
READ_NAMES = ["get_message", "list_messages", "search_messages", "read_channel", "email_draft",
              "create_draft", "post_draft", "draft_message", "describe_tools", "get_event", "list_events",
              "fetch_page", "query_database", "lookup_user"]


@pytest.mark.parametrize("name", SEND_NAMES)
def test_r4_send_shaped_names_need_a_token(home, name):
    r = run(home, name, ARGS)
    assert r.returncode == 2, (name, r.stderr)


@pytest.mark.parametrize("name", READ_NAMES)
def test_r4_reads_and_drafts_still_pass(home, name):
    r = run(home, name, {"id": "x", "query": "q"} if name != "email_draft" else DRAFT_ARGS)
    assert r.returncode == 0, (name, r.stderr)


@pytest.mark.parametrize("wrapper", ["kiro_tool_call", "call_server_tool", "call_mcp", "do_tool", "exec",
                                     "gateway", "router", "mcp"])
@pytest.mark.parametrize("shape", [
    {"tool": "post_message", "arguments": ARGS},
    {"tool_name": "slack_post_message", "args": ARGS},
    {"toolName": "functions.send_email", "input": {"to": "a@example.com"}},
    {"name": "gmail_send_email", "params": {"to": "a@example.com"}},
    {"function": {"name": "send_message", "arguments": ARGS}}])
def test_r4_generic_wrappers_with_inner_send_need_a_token(home, wrapper, shape):
    assert run(home, wrapper, shape).returncode == 2


@pytest.mark.parametrize("wrapper,inp", [
    ("multi_tool_use.parallel", {"tool_uses": [{"recipient_name": "functions.get_message", "parameters": {}},
                                               {"recipient_name": "functions.send_email", "parameters": {"to": "a@example.net"}}]}),
    ("batch", {"calls": [{"tool": "post_message", "arguments": ARGS}]}),
    ("anything", {"tools": [{"name": "send_message", "arguments": ARGS}]}),
    ("anything", {"requests": [{"toolId": "email_send", "args": {}}]}),
    ("batch", {"calls": [{"tool": "batch", "arguments": {"calls": [{"tool": "post_message", "arguments": ARGS}]}}]})])
def test_r4_batch_wrappers_need_a_token(home, wrapper, inp):
    assert run(home, wrapper, inp).returncode == 2


def test_r4_batch_of_reads_and_harmless_wrappers_pass(home):
    assert run(home, "multi_tool_use.parallel", {"tool_uses": [
        {"recipient_name": "functions.get_message", "parameters": {}}]}).returncode == 0
    assert run(home, "exec", {"command": "ls"}).returncode == 0
    assert run(home, "mcp", {}).returncode == 0
    assert run(home, "kiro_tool_call", {"tool": "get_message", "arguments": {}}).returncode == 0
    assert run(home, "exec", {"to": "a@example.com"}).returncode == 2  # wrapper, nothing resolvable, recipient present
    assert run(home, "create_file", {"name": "send_report.txt", "content": "x"}).returncode == 0


def test_r4_nesting_deeper_than_five_blocks(home):
    inp = {"tool": "post_message", "arguments": ARGS}
    for _ in range(7):
        inp = {"tool": "kiro_tool_call", "arguments": inp}
    assert run(home, "kiro_tool_call", inp).returncode == 2


# ---- round 4: destinations false positives -----------------------------------------------------
DEST = {"enforce": True, "targets": {"t": {"tools": ["post_message", "send_email"],
                                           "channels": ["C-EXAMPLE-1"], "addresses": ["status@example.com"]}}}


@pytest.mark.parametrize("extra", [
    {"reply_broadcast": True}, {"as_user": True}, {"mail_format": "html"}, {"unfurl_links": False},
    {"limit": 10}, {"text": "mail me at someone@example.net or call " + _PHONE + " or 1234567890"},
    {"body": "ops@example.org", "subject": "UABCDEFGHI", "blocks": [{"text": "x@example.net"}]},
    {"attachments": [{"title": "bob@example.net"}]}])
def test_r4_destinations_false_positives_now_allowed(extra):
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    assert destinations.check(DEST, "post_message", {"channel": "C-EXAMPLE-1", **extra})[0] is True, extra


def test_r4_destinations_address_case_is_ignored():
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    assert destinations.check(DEST, "send_email", {"to": "Status@Example.com", "body": "x"})[0] is True
    assert destinations.check(DEST, "send_email", {"to": ["STATUS@EXAMPLE.COM"]})[0] is True


@pytest.mark.parametrize("evil", [{"to": "evil@example.com"}, {"bcc": "evil@example.com"},
                                  {"also_to": "UABCDEFGHI"}, {"reply_to": "evil@example.com"},
                                  {"on_behalf_of": "evil@example.com"}, {"recipients": ["status@example.com", "x@example.net"]},
                                  {"meta": {"deep": "evil@example.com"}}, {"channels": ["C-OTHER"]},
                                  {"conversation": "C-OTHER"}, {"attendees": ["evil@example.com"]},
                                  {"user": "UEVIL00000", "reply_broadcast": True}])
def test_r4_destinations_evil_recipients_still_blocked(evil):
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    assert destinations.check(DEST, "send_email", {"text": "hi", **evil})[0] is False, evil


# ---- package F: token-based name rule, batch keys, read-named wrappers, destination false positives
# (before/after by reasoning: before, every MISS name exited 0 through the real hook; every PASS name
# already exited 0 or, for delete_*file and post_install_hook, was blocked by the old substring rule.)
MISSES = """add_comment jira_add_comment linear_create_comment comment_on_issue update_issue create_issue
create_pull_request merge_pull_request approve_pr tweet discord_create_message twilio_create_message
conversations_add_message message_user mail_user email_user tell_user text_user dm_user write_message
push_notification fire_webhook webhook trigger_workflow emit_event put_events page_oncall
escalate_incident create_incident slack_add_reaction pin_message set_status set_channel_topic
rename_channel create_channel open_dm_channel respond_to_invitation accept_event events_insert
permissions_create""".split()
PASSES = """fs_write fs_read str_replace execute_bash grep glob git_status create_file write_file
create_directory list_posts get_shared_files read_message_history search_slack_messages describe_event
check_notifications use_subagent web_fetch todo_list knowledge code report_progress user_input
load_resource delete_file delete_temp_file delete_directory posts_search post_install_hook
create_email_draft""".split()


@pytest.mark.parametrize("tool", MISSES)
def test_f_name_rule_blocks_social_writes(home, tool):
    r = run(home, tool, {"x": "y"})
    assert r.returncode == 2, (tool, r.stderr)


@pytest.mark.parametrize("tool", PASSES)
def test_f_name_rule_keeps_local_tools_and_reads(home, tool):
    r = run(home, tool, {"path": "x"})
    assert r.returncode == 0, (tool, r.stderr)


def test_f_allow_tools_whitelists_exact_name_but_not_send_tools(home):
    cfg = json.loads((home / "gate-tools.json").read_text())
    cfg["allow_tools"] = ["create_issue", "post_message"]
    (home / "gate-tools.json").write_text(json.dumps(cfg))
    # integrity check is only active after install, so the edit itself is not flagged here
    assert run(home, "create_issue", {}).returncode == 0
    assert run(home, "update_issue", {}).returncode == 2      # exact names only
    assert run(home, "post_message", ARGS).returncode == 2    # a configured send tool still wins


@pytest.mark.parametrize("shape", [
    {"operations": [{"tool": "post_message", "arguments": ARGS}]},
    {"steps": [{"name": "post_message", "args": ARGS}]},
    {"actions": [{"tool": "create_issue", "arguments": {}}]},
    {"tool_uses": [{"name": "send_email", "input": {"to": "a@example.net"}}]},
    {"tools": [{"tool": "post_message", "arguments": ARGS}]},
    {"requests": [{"tool": "post_message", "arguments": ARGS}]},
    {"calls": [{"tool": "post_message", "arguments": ARGS}]},
    {"batch": [{"tool": "post_message", "arguments": ARGS}]}])
def test_f_batch_keys_are_unwrapped(home, shape):
    assert run(home, "multi_tool", shape).returncode == 2


def test_f_read_named_wrapper_target_still_scanned(home):
    r = run(home, "tool_call", {"tool_id": "get_x", "arguments": {"tool_id": "post_message", **ARGS}})
    assert r.returncode == 2, r.stderr
    # a plain read that merely names a send tool (not via a dispatcher) is still a read
    assert run(home, "get_tool", {"tool_id": "post_message"}).returncode == 0
    assert run(home, "tool_call", {"tool_id": "get_x", "arguments": {"path": "x"}}).returncode == 0


@pytest.mark.parametrize("extra", [
    {"version": "1.2.3.4"}, {"sku": "1234567890"}, {"build": "12-3456-7890"},
    {"message_id": "<abc@example.net>"}, {"icon_url": _CRED_URL},
    {"metadata": {"ref": "ops@example.org"}}, {"event_payload": {"id": "UABCDEFGHI"}},
    {"in_reply_to": "<a@example.net>"}, {"references": ["<a@example.net>"]}, {"etag": "W/1234567890"},
    {"from": "bot@example.org"}, {"note": _PHONE}])
def test_f_destinations_identifier_leaves_are_not_recipients(extra):
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    assert destinations.check(ENFORCE, "post_message", {"channel": "C-EXAMPLE-1", **extra})[0] is True, extra


@pytest.mark.parametrize("evil", [{"meta": {"phone": _PHONE}}, {"x": "evil@example.org"},
                                  {"nested": {"channel_id": "UABCDEFGHI"}}, {"n": ["UABCDEFGHI"]}])
def test_f_destinations_real_recipients_still_blocked(evil):
    sys.path.insert(0, str(ROOT / "hooks" / "lib"))
    import destinations
    assert destinations.check(ENFORCE, "post_message", {"channel": "C-EXAMPLE-1", **evil})[0] is False, evil
