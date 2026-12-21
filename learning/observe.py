# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Capture: append one observation per tool call or prompt to ``logs/observations.jsonl``.

Use as a hook command (PostToolUse and UserPromptSubmit)::

    python3 -m learning.observe        # reads the hook payload JSON on stdin, always exits 0

Accepts Kiro CLI 3.x payloads (``tool_name``, ``tool_input``, ``tool_response``) with a fallback for
older field names (``toolName``, ``output``), and unwraps deferred ``tool_call{tool_id, arguments}``.
Does nothing while the loop is disabled. Observation schema: ``schemas/observation.schema.json``.
Credential-shaped strings and email addresses are redacted before anything is cut or logged
(shared patterns: ``hooks/lib/scan.py``).

---
type: code
kind: lib
purpose: Capture one observation per tool call or prompt into logs/observations.jsonl
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning import compat  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks", "lib"))
try:
    from scan import redact  # noqa: E402  (same secret/email patterns as the commit gate)
except ImportError:  # kit without hooks/: fail safe, drop free text rather than log it raw
    def redact(text):
        return "[redaction unavailable]" if text else text
from learning.config import enabled, load_config, path  # noqa: E402

_MAX = 500


def _canonical_tool(payload: dict) -> tuple:
    name = payload.get("tool_name") or payload.get("toolName") or ""
    tool_input = payload.get("tool_input") or payload.get("toolInput") or {}
    if name in ("tool_call", "call_tool") and isinstance(tool_input, dict):
        name = str(tool_input.get("tool_id") or tool_input.get("name") or name)
        tool_input = tool_input.get("arguments") or {}
    # @server/tool and mcp__server__tool -> tool
    for sep in ("/", "__", "::"):
        if sep in name:
            name = name.split(sep)[-1]
    return name, tool_input


def _is_error(resp) -> bool:
    if isinstance(resp, dict):
        if resp.get("isError") or resp.get("is_error") or resp.get("error"):
            return True
        status = str(resp.get("status", "")).lower()
        return status in ("error", "failed", "failure")
    return isinstance(resp, str) and resp.lower().startswith(("error", "traceback"))


def observation_from_payload(payload: dict) -> dict:
    """Map a hook payload to an observation row (pure; no I/O)."""
    event = payload.get("hook_event_name") or payload.get("hookEventName") or ""
    if event.lower() in ("userpromptsubmit", "user_prompt_submit") or "prompt" in payload and "tool_name" not in payload:
        return {"timestamp": datetime.now(timezone.utc).isoformat(), "tool": "user_prompt",
                "input": redact(str(payload.get("prompt", "")))[:_MAX], "outcome": "ok"}
    tool, tool_input = _canonical_tool(payload)
    resp = payload.get("tool_response", payload.get("output", payload.get("tool_result")))
    row = {"timestamp": datetime.now(timezone.utc).isoformat(), "tool": tool or "unknown",
           "input": redact(json.dumps(tool_input, default=str) if not isinstance(tool_input, str) else tool_input)[:_MAX],
           "outcome": "error" if _is_error(resp) else "ok"}
    if row["outcome"] == "error":
        row["error"] = redact(json.dumps(resp, default=str) if not isinstance(resp, str) else resp)[:_MAX]
        compat.record_mcp_failure(row["tool"], row["error"])
    return row


def log_observation(row: dict, cfg: dict) -> bool:
    """Append ``row`` when the loop is enabled. Returns True if written."""
    if not enabled(cfg):
        return False
    obs = path(cfg, "observations")
    obs.parent.mkdir(parents=True, exist_ok=True)
    with open(obs, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    return True


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        log_observation(observation_from_payload(payload), load_config())
    except Exception:  # noqa: BLE001 - a capture hook must never break the session
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
