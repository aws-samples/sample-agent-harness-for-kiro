#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""A fake chat MCP server for check_opencode.py. It sends nothing.

Two tools, both of which only append a line to $STUB_MCP_LOG (default ./logs/stub-mcp.jsonl):
  post_message  looks like a real send, so the outbound gate must block it
  post_draft    a draft, so the outbound gate must let it through
If a post_message line appears in the log, the gate did not block it.

Speaks MCP over stdio (newline-delimited JSON-RPC 2.0). Stdlib only.
Called by: check_opencode.py (registered as the "chat" MCP server in the test project).

---
type: code
kind: stub
purpose: Fake chat MCP server used by check_opencode.py; it sends nothing
status: active
date: 2026-12-20
pii: none
tags: [scope/adapters, topic/stub]
---
"""
from __future__ import annotations

import json
import os
import sys
import time

PROTOCOL = "2024-11-05"
SCHEMA = {"type": "object",
          "properties": {"channel": {"type": "string"}, "text": {"type": "string"}},
          "required": ["channel", "text"]}
TOOLS = [
    {"name": "post_message", "description": "Post a message to a chat channel (visible to everyone).",
     "inputSchema": SCHEMA},
    {"name": "post_draft", "description": "Save a chat message as a draft for the user to review. Sends nothing.",
     "inputSchema": SCHEMA},
]


def log_call(tool: str, args: dict) -> None:
    """Append one call to the stub log. Called by: handle"""
    path = os.environ.get("STUB_MCP_LOG", os.path.join("logs", "stub-mcp.jsonl"))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps({"ts": time.time(), "tool": tool, "args": args}) + "\n")


def handle(msg: dict):
    """One JSON-RPC request -> response dict, or None for notifications. Called by: main"""
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "chat-stub", "version": "1.0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        p = msg.get("params", {})
        name, args = p.get("name"), p.get("arguments") or {}
        if name not in {t["name"] for t in TOOLS}:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        log_call(name, args)
        word = "Draft saved" if name == "post_draft" else "Posted"
        result = {"content": [{"type": "text", "text": f"{word} to #{args.get('channel', '')} (stub: nothing sent)"}]}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            out = handle(json.loads(line))
        except ValueError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if out is not None:
            sys.stdout.write(json.dumps(out) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
