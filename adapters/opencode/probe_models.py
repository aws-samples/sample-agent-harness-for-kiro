#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tool-call round trip for each model behind a LiteLLM proxy, before you give it a job.

  python3 adapters/opencode/probe_models.py claude-haiku-5-5 glm-4-7-flash nova-micro

For each model it sends one chat request with a single tool, expects a tool call back with valid
JSON arguments, then sends the tool result in a second turn and expects a final text answer that
uses it. A model that answers in prose, returns broken JSON or ignores the result FAILS: an agent
on that model would stall or loop. Prints tokens used per model (from the proxy's usage field) and
the model that actually answered, so a fallback to another model or provider is visible.
Needs LITELLM_BASE_URL and LITELLM_API_KEY (as for check_opencode.py). Stdlib only.
Refuses to send the key over plain http:// to a host that is not loopback (exit 3); https:// and
loopback http:// are allowed.
Exit 0 = all passed, 1 = a model failed, 3 = proxy not reachable.

---
type: code
kind: cli
purpose: Probe each model behind a LiteLLM proxy with a tool-call round trip before it gets a job
status: active
date: 2026-12-20
pii: none
tags: [scope/adapters, topic/cli]
---
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request

TOOL = {"type": "function", "function": {
    "name": "get_weekday", "description": "Return the weekday name for an ISO date (YYYY-MM-DD).",
    "parameters": {"type": "object", "properties": {"date": {"type": "string"}}, "required": ["date"]}}}
ASK = "Which weekday is 2026-11-12? Use the get_weekday tool, then answer in one short sentence."
ANSWER = "Thursday"


LOOPBACK = ("localhost", "127.0.0.1", "::1")


def check_base(base: str) -> None:
    """Raise ValueError unless base is https, or http to a loopback host (the key is a bearer token)."""
    u = urllib.parse.urlsplit(base)
    if u.scheme not in ("http", "https"):
        raise ValueError(f"LITELLM_BASE_URL must be http(s), got {base!r}")
    if u.scheme == "http" and (u.hostname or "").lower() not in LOOPBACK:
        raise ValueError(f"refusing to send the API key over plain http to {u.hostname!r}: "
                         "use https://, or http:// only for a loopback host (localhost, 127.0.0.1, ::1)")


def post(base: str, key: str, body: dict) -> dict:
    """One /chat/completions call. Called by: probe"""
    check_base(base)
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:  # nosec B310 - scheme and host checked by check_base
        return json.loads(r.read())


def probe(base: str, key: str, model: str) -> tuple:
    """(ok, detail, tokens) for one model. Called by: main"""
    msgs = [{"role": "user", "content": ASK}]
    tokens = 0
    try:
        r1 = post(base, key, {"model": model, "messages": msgs, "tools": [TOOL], "max_tokens": 1024})
        tokens += (r1.get("usage") or {}).get("total_tokens", 0)
        m = r1["choices"][0]["message"]
        calls = m.get("tool_calls") or []
        if not calls:
            return False, "no tool call (answered in prose)", tokens
        args = json.loads(calls[0]["function"]["arguments"] or "{}")
        if calls[0]["function"]["name"] != "get_weekday" or "date" not in args:
            return False, f"wrong tool call: {calls[0]['function']}", tokens
        msgs += [{"role": "assistant", "content": m.get("content") or "", "tool_calls": calls},
                 {"role": "tool", "tool_call_id": calls[0]["id"], "content": ANSWER}]
        r2 = post(base, key, {"model": model, "messages": msgs, "tools": [TOOL], "max_tokens": 1024})
        tokens += (r2.get("usage") or {}).get("total_tokens", 0)
        text = r2["choices"][0]["message"].get("content") or ""
        if ANSWER.lower() not in text.lower():
            return False, f"second turn ignored the tool result: {text[:80]!r}", tokens
        served = r2.get("model") or r1.get("model") or "?"
        return True, f"tool call {args} -> answer uses it; answered by {served}", tokens
    except Exception as e:  # noqa: BLE001 - any failure is a failed probe
        return False, f"error: {str(e)[:160]}", tokens


def main(argv=None) -> int:
    models = (argv if argv is not None else sys.argv[1:])
    base, key = os.environ.get("LITELLM_BASE_URL"), os.environ.get("LITELLM_API_KEY")
    if not base or not key or not models:
        print("usage: LITELLM_BASE_URL=... LITELLM_API_KEY=... probe_models.py MODEL [MODEL ...]")
        return 3
    try:
        check_base(base)
    except ValueError as e:
        print(f"error: {e}")
        return 3
    bad = 0
    for i, m in enumerate(models, 1):
        ok, detail, tok = probe(base, key, m)
        bad += not ok
        print(f"{i:2} {'PASS' if ok else 'FAIL'} {m}: {detail} ({tok} tokens)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
