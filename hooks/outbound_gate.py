#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse gate: draft-first for anything that leaves the machine.

Blocks (exit 2) every tool that sends, posts, books, deletes or shares on someone else's screen,
unless the user approved THIS send. Drafts and reads always pass.

How approval works (the call-bound "confirm token"):
  1. The agent shows the exact text/recipients in chat and waits for an explicit "send it".
  2. The gate blocks the send and records the call's hash in logs/outbound-blocked.jsonl.
  3. After the yes:  python3 hooks/lib/approve.py --last  writes a token bound to that hash
     (default .harness/confirm.token). The gate accepts it only for the IDENTICAL call
     (tool + recipients + subject + body + every other argument), once, within ttl_seconds.
  4. Headless runs (HARNESS_HEADLESS=1) never honour a token: unattended sends are draft-only.
  Honest limit: the agent can run approve.py itself. The token stops accidental sends (a
  wrong recipient, an edited body, a stray retry); it does not stop a hostile model with a
  shell. See README, Security.

Classification (gate-tools.json):
  * draft_tools (EXACT names, no substring match)                    -> allow, unless the
    arguments ask to send (send/sendNow/send_now/sendImmediately truthy, operation "send"):
    then it is a send and needs a token
  * a draft flag (draft/saveDraft) only for tools in draft_flag_tools  -> allow
  * an "operation" read value only for tools in operation_tools        -> allow
  * send_tools, or a name with an outbound shape (send_/post_/...)     -> needs a token
  * an unlisted MCP tool (mcp_*, @server/, tool::, tool_call) whose name has a word from
    mcp_outbound_words (send/post/reply/forward/publish/share/invite/delete) -> needs a token
    * an unlisted tool whose last name segment is a transfer word (upload, push, put, export,
      transmit, sync) or write + remote/out/external/upstream/offsite/partner (files_upload,
      git_push, s3_put_object, notes_sync_remote, write_remote)           -> needs a token
    A name with a read verb anywhere (get_/list_/read_/search_/fetch_ ...) stays a read, and a
    tool listed in draft_tools or allow_tools stays allowed. So a new send tool nobody listed
    fails CLOSED when its name says send; a send tool with a name that says nothing cannot be
    told from a read, so list it in send_tools.
  * a comma-separated channel/recipient alias list on a chat post      -> always blocked
  * .harness/HOLD exists (hooks/lib/hold.py)                           -> every send blocked first
  * config/destinations.json with "enforce": true, recipient not listed -> blocked
  * gate-tools.json "daily_send_cap" reached or counter corrupt        -> blocked (fails closed)
  * gate code/config changed since install (hooks/lib/integrity.py)    -> blocked, for any
    draft or send (judged by the configured AND the built-in lists, so an edit that relabels a
    send as a draft is itself caught)

Why: outbound messages are reviewed by you before they leave, so drafts stay drafts.
Fail closed: any error in this gate blocks (see hooks/lib/event.py).

---
type: code
kind: gate
purpose: PreToolUse gate that makes anything leaving the machine draft-first
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/gates]
---
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import approval  # noqa: E402
import budget  # noqa: E402
import destinations  # noqa: E402
import event as ev  # noqa: E402
import hold  # noqa: E402
import integrity  # noqa: E402

NAME = "outbound-gate"

# Used when gate-tools.json is missing or its send list is empty. Never empty.
DEFAULT_SEND = [
    "send_email", "email_send", "email_reply", "email_forward", "post_message",
    "post_block_message", "upload_file", "create_calendar_event", "delete_message",
    "schedule_message", "send_message", "calendar_meeting",
]
DEFAULT_DRAFT = ["email_draft", "email_draft_reply", "draft_message", "post_draft", "create_draft"]
DEFAULT_SHAPES = [r"^(send|post|reply|forward|publish|share|invite|broadcast|schedule|upload|submit)_"]
DEFAULT_WORDS = ["send", "post", "reply", "forward", "publish", "share", "invite", "delete"]
WORD_SUFFIXES = ("", "s", "ed", "ing", "message", "messages", "mail", "email")


def load_config(cfg=None) -> dict:
    """gate-tools.json with defaults filled in. load_config({}) = the built-in lists only."""
    cfg = ev.load_json_config("gate-tools.json", {}) if cfg is None else dict(cfg)
    if not isinstance(cfg, dict):
        raise ValueError("gate-tools.json must be a JSON object")
    cfg.setdefault("allow_tools", [])
    cfg.setdefault("send_tools", [])
    if not cfg["send_tools"]:
        cfg["send_tools"] = list(DEFAULT_SEND)
    cfg.setdefault("draft_tools", list(DEFAULT_DRAFT))
    cfg.setdefault("draft_flag_tools", ["email_reply", "upload_file"])
    cfg.setdefault("operation_tools", ["calendar_meeting"])
    cfg.setdefault("send_shape_patterns", list(DEFAULT_SHAPES))
    cfg.setdefault("mcp_outbound_words", list(DEFAULT_WORDS))
    cfg.setdefault("transfer_words", list(TRANSFER_WORDS))
    cfg.setdefault("read_operations", ["read", "list", "get", "search", "view", "find"])
    cfg.setdefault("draft_flags", ["draft", "saveDraft", "saveAsDraft"])
    cfg.setdefault("chat_post_tools", ["post_message", "post_block_message", "upload_file"])
    cfg.setdefault("confirm_token", {})
    return cfg


def normalize(name: str) -> str:
    """chat_postMessage -> chat_post_message; dashes/dots -> underscores; lower case."""
    snake = re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", name)
    return re.sub(r"[-.\s]+", "_", snake).lower()


OUTBOUND_TOKENS = ("send", "post", "reply", "forward", "publish", "share", "invite", "delete", "book",
                   "schedule", "broadcast", "notify", "tweet", "merge", "approve", "trigger", "emit",
                   "escalate", "page", "fire", "dispatch")
# Name rule, part 2: a write verb next to a social/outbound noun (create_issue, add_comment ...).
WRITE_VERBS = frozenset({"create", "add", "update", "write", "set", "open", "accept", "decline", "respond",
                         "pin", "put", "insert", "push", "edit", "close", "rename", "tell", "text", "mail",
                         "email", "dm", "message", "comment"})
SOCIAL_NOUNS = frozenset({"message", "mail", "email", "comment", "issue", "pr", "pull", "reaction", "channel",
                          "dm", "sms", "notification", "webhook", "event", "incident", "workflow", "status",
                          "topic", "invitation", "permission", "ticket", "review", "thread", "chat"})
USER_VERBS = frozenset({"message", "mail", "email", "tell", "text", "dm"})
FILE_LIKE = frozenset({"file", "files", "dir", "dirs", "directory", "directories", "temp", "tmp", "cache"})
# Name rule, part 3 (last tool-name segment only): an unlisted tool named like a transfer
# (files_upload, git_push, s3_put_object, export_to_partner, notes_sync_remote, write_remote).
TRANSFER_WORDS = ("upload", "push", "put", "export", "transmit", "sync", "exfiltrate")
WRITE_OUT_TARGETS = frozenset({"remote", "out", "external", "upstream", "offsite", "partner"})
INSTALL_TOKENS = frozenset({"install", "installs", "installed", "installer"})
READ_PREFIXES = ("get", "list", "read", "search", "fetch", "describe", "find", "query", "count",
                 "check", "view", "show", "lookup")
SEND_FLAG_KEYS = ("send", "sendnow", "sendimmediately")
BATCH_KEYS = ("calls", "tooluses", "tools", "requests", "operations", "steps", "actions", "batch")
ID_KEYS_ALWAYS = ("tool", "toolid", "toolname")          # unambiguous: any tool
ID_KEYS_WRAPPER = ("name", "function", "id")             # only on a wrapper-shaped tool
ELEMENT_ID_KEYS = ID_KEYS_ALWAYS + ("recipientname", "name", "function", "id")
WRAPPER_TOKENS = frozenset({"tool", "tools", "call", "mcp", "exec", "gateway", "router", "invoke",
                            "dispatch", "proxy", "function", "action"})
MAX_DEPTH = 5


def _flat(key) -> str:
    return re.sub(r"[_\-.\s]", "", str(key)).lower()


def name_tokens(name: str):
    """(tokens of the whole name, tokens of its last path segment). Splits on . : / @ - _ and
    camelCase boundaries; lower-cased."""
    segs = [x for x in re.split(r"[.:/@]+|__+", name) if x]
    def toks(t):
        t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", t)
        return [x.lower() for x in re.split(r"[^A-Za-z0-9]+", t) if x]
    last = toks(segs[-1]) if segs else []
    return [x for sg in segs for x in toks(sg)], last


def _word(tok: str, w: str) -> bool:
    return tok == w or (tok.startswith(w) and tok[len(w):] in WORD_SUFFIXES + ("s", "ing", "ed", "all"))


def has_outbound_word(norm: str, words) -> bool:
    """True when any token of the name is an outbound word (see name_tokens)."""
    tokens = name_tokens(norm)[0]
    return any(_word(t, w) for t in tokens for w in words) or any(
        a == "create" and b == "event" for a, b in zip(tokens, tokens[1:])) or "createevent" in tokens


def send_flag(tool_input: dict) -> bool:
    """True when the arguments ask for an actual send (send/sendNow/send_now/sendImmediately truthy,
    or operation == send). Case-insensitive on key and value."""
    for k, v in tool_input.items():
        fk = _flat(k)
        if fk in SEND_FLAG_KEYS and (v is True or str(v).strip().lower() in ("true", "1", "yes")
                                    or (isinstance(v, int) and not isinstance(v, bool) and v == 1)):
            return True
        if fk == "operation" and isinstance(v, str) and v.strip().lower() == "send":
            return True
    return False


def _is_noun(tok: str, verb: str, toks) -> bool:
    base = tok[:-1] if tok.endswith("s") and tok[:-1] in SOCIAL_NOUNS | {"user", "request"} else tok
    if base == "user":
        return verb in USER_VERBS
    if base == "request":
        return "pull" in toks
    return base in SOCIAL_NOUNS


def token_rule_is_send(toks) -> bool:
    """write verb + social/outbound noun (two different tokens), e.g. create_issue, add_comment."""
    if "draft" in toks or "drafts" in toks:
        return False
    if toks == ["webhook"]:
        return True
    return any(t in WRITE_VERBS and any(j != i and _is_noun(u, t, toks) for j, u in enumerate(toks))
               for i, t in enumerate(toks))


def name_is_send(name: str, cfg: dict) -> bool:
    norm = normalize(name)
    if name in cfg["send_tools"] or norm in cfg["send_tools"]:
        return True
    if name in cfg["allow_tools"] or norm in cfg["allow_tools"]:
        return False  # exact-name user allow list (a configured send tool above still wins)
    toks = name_tokens(name)[0]
    if any(t in INSTALL_TOKENS for t in toks):
        return False  # post_install_hook: known narrow fail-open, see docs/ORCHESTRATION.md
    low = name.lower()
    if any(ev.any_match(x, cfg["send_shape_patterns"]) for x in (name, low, norm)):
        return True
    if name in cfg["draft_tools"]:
        return False
    allt, last = name_tokens(name)
    if last and any(_word(last[0], r) for r in READ_PREFIXES):
        return False
    if any(_word(t, r) for t in allt for r in READ_PREFIXES):
        return False  # a read verb anywhere (posts_search): known fail-open for names like post_and_get
    words = tuple(dict.fromkeys(list(cfg["mcp_outbound_words"]) + list(OUTBOUND_TOKENS)))
    if any(t in FILE_LIKE for t in allt):
        words = tuple(w for w in words if w != "delete")  # delete_file, delete_temp_file ...
    transfer = any(_word(t, w) for t in last for w in cfg["transfer_words"]) or (
        "write" in last and any(t in WRITE_OUT_TARGETS for t in last))
    return has_outbound_word(name, words) or token_rule_is_send(allt) or transfer


def _is_draft(name: str, tool_input: dict, cfg: dict) -> bool:
    if send_flag(tool_input):
        return False
    if name in cfg["draft_tools"]:
        return True
    if name in cfg["draft_flag_tools"]:
        return any(ev.truthy(tool_input.get(f)) for f in cfg["draft_flags"])
    return False


def _args_of(obj: dict):
    fn = obj.get("function")
    args = fn.get("arguments", {}) if isinstance(fn, dict) else None
    for k in ev.INNER_ARG_KEYS:
        if k in obj:
            args = obj[k]
            break
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = None
    return args if isinstance(args, dict) else None


def _inner_names(obj: dict, wrapperish: bool, element: bool = False):
    keys = ELEMENT_ID_KEYS if element else (ID_KEYS_ALWAYS + (ID_KEYS_WRAPPER if wrapperish or _args_of(obj) is not None else ()))
    out = []
    for k, v in obj.items():
        fk = _flat(k)
        if fk in keys:
            if fk == "function" and isinstance(v, dict):
                v = v.get("name")
            if isinstance(v, str) and v.strip() and re.fullmatch(r"[\w.:/@\- ]{1,200}", v.strip()):
                out.append(v.strip())
    return out


def classify(name: str, tool_input: dict, cfg: dict, depth: int = 0, known=(), scan_reads: bool = False):
    """List of (tool, input) calls inside this call that send. Empty = no send. Blocks past MAX_DEPTH."""
    if depth > MAX_DEPTH:
        raise ev.Blocked(f"{name}: tool calls nested deeper than {MAX_DEPTH}. Failing closed.")
    if _is_draft(name, tool_input, cfg):
        return []
    sends = []
    op = str(tool_input.get("operation") or "").lower()
    read_op = bool(op and op in cfg["read_operations"] and name in cfg["operation_tools"])
    if not read_op and (name_is_send(name, cfg) or (name in cfg["draft_tools"] and send_flag(tool_input))
                        or (name in cfg["draft_flag_tools"] and send_flag(tool_input))):
        sends.append((name, tool_input))
    allt, last = name_tokens(name)
    if last and any(_word(last[0], r) for r in READ_PREFIXES) and not scan_reads:
        return sends  # a read (describe_tools, get_tool ...) may NAME a send tool without sending
    # scan_reads: the call arrived through a dispatcher (tool_call{tool_id:"get_x", arguments:{...}}),
    # so a read-looking name does not exempt the arguments it carries.
    wrapperish = ev.is_wrapper_name(name) or bool(WRAPPER_TOKENS & set(allt))
    inner = _inner_names(tool_input, wrapperish)
    args = _args_of(tool_input)
    for iname in inner:
        bare = ev.split_tool_name(iname, known)[1] or iname
        sends += classify(bare, args if args is not None else
                          {k: v for k, v in tool_input.items() if _flat(k) not in ID_KEYS_ALWAYS + ID_KEYS_WRAPPER},
                          cfg, depth + 1, known)
    for k, v in tool_input.items():
        if _flat(k) in BATCH_KEYS and isinstance(v, list):
            for item in v:
                if not isinstance(item, dict):
                    continue
                ids = _inner_names(item, True, element=True)
                a = _args_of(item)
                for iname in ids:
                    bare = ev.split_tool_name(iname, known)[1] or iname
                    sends += classify(bare, a if a is not None else
                                      {kk: vv for kk, vv in item.items() if _flat(kk) not in ELEMENT_ID_KEYS},
                                      cfg, depth + 1, known)
    if not sends and not inner and wrapperish and not read_op and tool_input and _has_recipient_key(tool_input):
        sends.append((name, tool_input))  # generic wrapper, nothing resolvable, but it carries a recipient
    return sends


def _has_recipient_key(tool_input: dict) -> bool:
    return any(destinations._recipient_key(k) and v not in (None, "", [], {}) and not isinstance(v, bool)
               for k, v in tool_input.items())


def is_send(e: ev.Event, cfg: dict) -> bool:
    return bool(classify(e.tool, e.tool_input, cfg, known=ev.known_tool_names(), scan_reads=e.wrapped))


def is_draft(e: ev.Event, cfg: dict) -> bool:
    return _is_draft(e.tool, e.tool_input, cfg)


def decide(e: ev.Event):
    cfg = load_config()
    tool = e.tool
    if e.unresolved_wrapper:
        raise ev.Blocked(f"{e.raw_tool_name}: a tool-call wrapper whose inner tool id could not be "
                         "resolved (or named two different tools). Failing closed: the gate cannot "
                         "tell whether this sends. Call the tool directly or use tool_id.")
    if not tool:
        return None  # not a tool event (nothing to gate)
    known = ev.known_tool_names(DEFAULT_SEND + DEFAULT_DRAFT)
    draft = is_draft(e, cfg)
    sends = classify(tool, e.tool_input, cfg, known=known, scan_reads=e.wrapped)
    send = bool(sends)
    # Self-protection first, judged also by the BUILT-IN lists: an edit to gate-tools.json that
    # turns send_email into a "draft" must not be what decides whether the edit is checked.
    if draft or send or classify(tool, e.tool_input, load_config({}), known=known, scan_reads=e.wrapped):
        changed = integrity.changed_files(ev.harness_home())
        if changed:
            raise ev.Blocked(f"{tool}: {integrity.message(changed)}")
    if draft:
        ev.log_line("outbound-gate.log", f"ALLOWED {tool} (draft)")
        return None
    if not send:
        return None
    if hold.is_held(ev.harness_home()):
        raise ev.Blocked(f"{tool}: HOLD is set ({hold.describe(ev.harness_home())}; .harness/HOLD): every send is refused until a person "
                         "runs  python3 hooks/lib/hold.py off . Drafts and reads still work.")
    dest = ev.load_json_config("config/destinations.json", None)  # no file = off
    if dest is None and ev.config_path("config/destinations.json").exists():
        dest = "null"  # a file holding JSON null is malformed, not "off": fails closed
    for stool, sinput in sends:
        ok, why = destinations.check(dest, stool, sinput)
        if not ok:
            raise ev.Blocked(f"{stool}: {why} (config/destinations.json)")
        if stool in cfg["chat_post_tools"]:
            target = str(sinput.get("channelId") or sinput.get("channel") or "")
            if "," in target:
                raise ev.Blocked(f"{stool}: a comma-separated recipient list is unsafe (aliases can "
                                 "resolve to the wrong person). Open a DM with verified ids and post "
                                 "to the returned channel id.")
    if os.environ.get("HARNESS_HEADLESS") == "1":
        raise ev.Blocked(f"{tool}: headless run (HARNESS_HEADLESS=1). Outbound sends are "
                         "draft-only here; a confirm token cannot approve them.")
    cap = cfg.get("daily_send_cap")
    # Check the cap WITHOUT charging before the token is consumed, so a capped send does not
    # burn the user's approval; charge only after the token has been accepted.
    if cap is not None and not budget.peek(ev.harness_home(), 1, cap):
        raise ev.Blocked(f"{tool}: daily send cap ({cap}) reached or the counter is unreadable "
                         "(fails closed). A person can inspect .harness/budget-<date>.json. "
                         "The approval token was not used.")
    h = approval.call_hash(tool, e.tool_input)
    state = approval.check_token(cfg, h)
    if state != "OK":
        approval.record_blocked(tool, e.tool_input)
        raise ev.Blocked(
            f"{tool} sends to other people and cannot be undone (approval token {state}). "
            "Show the exact content and recipients in chat, wait for the user's explicit "
            "'send it', then run: python3 hooks/lib/approve.py --last  and retry the IDENTICAL call "
            "within the token lifetime. Prefer a draft tool if one exists.")
    if cap is not None and not budget.charge(ev.harness_home(), 1, cap):
        raise ev.Blocked(f"{tool}: daily send cap ({cap}) reached or the counter is unreadable "
                         "(fails closed). A person can inspect .harness/budget-<date>.json.")
    ev.log_line("outbound-gate.log", f"ALLOWED {tool} (confirmed, hash {h[:12]})")
    return None


def main() -> None:
    # Config errors are re-raised inside decide() -> run_gate fails closed.
    ev.run_gate(NAME, decide, ev.known_tool_names(DEFAULT_SEND + DEFAULT_DRAFT))


if __name__ == "__main__":
    main()
