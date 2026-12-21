# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Destination allowlist: a list of allowed channels and addresses, grouped under names.

The gate does NOT resolve a name the model gives it. With "enforce": true it takes every
recipient value in the call and blocks the send unless all of them are on the list (and blocks
a send that has no recipient at all). The names ("team-chat") only group the entries and say
which tools may use them; resolve() is a helper that maps a name to its raw ids for tools that
want them.

config/destinations.json:
  {"enforce": false,
   "targets": {"team-chat": {"tools": ["post_message"], "channels": ["C-EXAMPLE-1"]}}}

A target lists the tools allowed to use it and the raw channels / addresses grouped under its
name. With "enforce": true the outbound gate blocks a send whose recipient values are not all
listed (and a send with no recipient at all), including reply_to / forward_to / bcc /
on_behalf_of style keys. Addresses compare case-insensitively. Booleans and numbers are never
recipients, and values under content keys (text, body, subject, blocks ...) are not scanned. A file that exists but is malformed, or whose enforce is not a real
boolean, fails CLOSED. Default "enforce": false = off; a missing file = off.

Called by: hooks/outbound_gate.py (check); resolve() is for anything that wants the raw ids of a name. Stdlib only.

---
type: code
kind: lib
purpose: Destination allowlist: allowed channels and addresses grouped under names
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# Keys that name a person or place a message goes to, compared case-insensitively with
# "_", "-" and "." removed (so replyTo, reply_to and Reply-To are the same key).
RECIPIENT_LIKE = frozenset(k.lower().replace("_", "") for k in (
    "to", "cc", "bcc", "recipients", "recipient", "channel", "channelId", "user", "userId",
    "users", "attendees", "email", "emails", "target", "target_id", "conversationId",
    "reply_to", "replyTo", "forward_to", "forwardTo", "on_behalf_of", "onBehalfOf", "thread_target",
    "threadTarget", "thread_channel", "threadChannel", "send_to", "sendTo", "destination",
    "dest", "address", "addresses", "mentions", "members", "invitees", "participants",
    "required_attendees", "optional_attendees", "delegate"))


def config_error(cfg: Any) -> Optional[str]:
    """None when the config is usable (or absent), else why it must fail closed.

    A missing file (cfg is None) means the allowlist is off. A file that exists but is not an
    object, or whose "enforce" is not a real JSON boolean ("true", 1 ...), is an error: it must
    not silently turn the allowlist off."""
    if cfg is None:
        return None
    if not isinstance(cfg, dict):
        return "destinations.json is not a JSON object: refusing sends (fails closed)"
    if "enforce" in cfg and not isinstance(cfg["enforce"], bool):
        return ('destinations.json "enforce" must be true or false (a real boolean), got '
                f"{cfg['enforce']!r}: refusing sends (fails closed)")
    if cfg.get("enforce") is True and not isinstance(cfg.get("targets"), dict):
        return 'destinations.json enforces but "targets" is not an object: refusing sends'
    return None


def enforcing(cfg: Any) -> bool:
    return isinstance(cfg, dict) and cfg.get("enforce") is True


def resolve(cfg: Dict[str, Any], name: str, tool: str = "") -> Optional[List[str]]:
    """Raw channels and addresses for a logical target, or None if unknown or tool not allowed."""
    t = (cfg.get("targets") or {}).get(name)
    if not isinstance(t, dict):
        return None
    tools = t.get("tools") or []
    if tool and tools and tool not in tools:
        return None
    return [str(x) for x in (t.get("channels") or []) + (t.get("addresses") or [])]


def _leaves(v: Any) -> List[str]:
    if isinstance(v, dict):
        return [x for sub in v.values() for x in _leaves(sub)]
    if isinstance(v, (list, tuple)):
        return [x for sub in v for x in _leaves(sub)]
    if isinstance(v, (bool, int, float)) or v in (None, ""):
        return []
    return [str(v)]


_SLACK_TS = re.compile(r"\d{9,}\.\d+")


RECIPIENT_TOKENS = frozenset({
    "to", "cc", "bcc", "recipient", "recipients", "email", "emails", "channel", "channels",
    "target", "targets", "dest", "destination", "address", "addresses", "attendee",
    "attendees", "invitee", "invitees", "member", "members", "delegate", "mention", "mentions",
    "forward", "phone", "sms", "chat", "dm", "webhook", "conversation"})

# Values under these keys are message content, not recipients: never scanned.
CONTENT_KEYS = frozenset({
    "text", "body", "content", "message", "subject", "blocks", "attachments", "html", "markdown",
    "title", "description", "caption", "comment", "summary", "prompt"})


def _content_key(key: Any) -> bool:
    toks = [t.lower() for t in re.split(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", str(key)) if t]
    return bool(toks) and (toks[-1] in CONTENT_KEYS or "".join(toks) in CONTENT_KEYS)


def _recipient_key(key: Any) -> bool:
    k = str(key)
    flat = k.lower().replace("_", "").replace("-", "").replace(".", "")
    if flat in RECIPIENT_LIKE:
        return True
    toks = re.split(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", k)
    return any(t.lower() in RECIPIENT_TOKENS for t in toks if t)


def _values(tool_input: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    for k, v in tool_input.items():
        key = str(k).lower().replace("_", "").replace("-", "").replace(".", "")
        if _recipient_key(k) and not _content_key(k) and "".join(
                t.lower() for t in re.split(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", str(k)) if t) not in SKIP_KEYS:
            vals = _leaves(v)
            if key == "replyto":  # Slack's replyTo is a thread timestamp, not a person
                vals = [x for x in vals if not _SLACK_TS.fullmatch(x)]
            out.extend(vals)
    return out


_EMAIL = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_CHAT_ID = re.compile(r"[CDGUW][A-Z0-9]{8,12}")
_PHONE = re.compile(r"\+?\d[\d\s().-]{5,18}\d")
_URL_USER = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^/\s@]+@[^\s]+")


# String leaves under these keys are identifiers, versions, timestamps or links, not recipients.
SKIP_LAST_TOKENS = frozenset({"id", "ids", "ref", "refs", "sku", "version", "build", "date", "time", "ts",
                              "url", "uri", "icon", "avatar", "image"})
SKIP_KEYS = frozenset({"from", "sender", "messageid", "inreplyto", "references", "requestid", "trace", "etag"})


def _skip_key(key: Any) -> bool:
    toks = [t.lower() for t in re.split(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", str(key)) if t]
    # channelId / user_id are recipients and end in "id": the last-token rule must not hide them.
    return bool(toks) and ("".join(toks) in SKIP_KEYS
                           or (toks[-1] in SKIP_LAST_TOKENS and not _recipient_key(key)))


def _walk(v: Any, key: Any, out: List[Tuple[Any, str]]) -> None:
    if isinstance(v, dict):
        for k, sub in v.items():
            if not _content_key(k):
                _walk(sub, k, out)
    elif isinstance(v, (list, tuple)):
        for sub in v:
            _walk(sub, key, out)
    elif isinstance(v, str) and not (key is not None and _skip_key(key)):
        out.append((key, v))


def address_like(tool_input: Dict[str, Any]) -> List[str]:
    """String leaves (any key, any depth) that look like an address: email, chat id, URL with a
    user part, and (only under a recipient-like key) a phone number. Leaves under id/version/url/
    timestamp-style keys and Slack timestamps are not addresses."""
    leaves: List[Tuple[Any, str]] = []
    _walk(tool_input, None, leaves)
    out: List[str] = []
    for key, leaf in leaves:
        t = leaf.strip()
        if not t or _SLACK_TS.fullmatch(t):
            continue
        if _CHAT_ID.fullmatch(t) or (key is not None and _recipient_key(key) and _PHONE.fullmatch(t)):
            out.append(t)
        out.extend(m.group(0) for m in _EMAIL.finditer(t))
        out.extend(m.group(0) for m in _URL_USER.finditer(t))
    return out


def check(cfg: Any, tool: str, tool_input: Dict[str, Any]) -> Tuple[bool, str]:
    """(allowed, reason). Always allowed when off; refused when the config itself is broken."""
    err = config_error(cfg)
    if err:
        return False, err
    if not enforcing(cfg):
        return True, ""
    vals = _values(tool_input)
    if not vals and not address_like(tool_input):
        return False, "no recipient given; enforce mode needs an allowlisted destination"
    allowed = set()
    for name in (cfg.get("targets") or {}):
        allowed.update(resolve(cfg, name, tool) or [])
    low = {a.lower() for a in allowed}
    bad = [v for v in vals if v not in allowed and v.lower() not in low]
    bad += [v for v in address_like(tool_input) if v not in allowed and v.lower() not in low and v not in bad]
    if bad:
        return False, f"destination not in allowlist for {tool}: {', '.join(bad[:3])}"
    return True, ""
