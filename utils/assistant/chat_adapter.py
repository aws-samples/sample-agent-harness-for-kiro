#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Chat adapter: the one narrow door between the assistant and whatever chat tool is in use.

  ChatAdapter   abstract: read_thread, read_history, resolve_link, post_draft (no send method)
  FakeChat      in-memory fake for tests: records .calls, can hang / fail / error per method
  NullChat      the "no chat" adapter: reads nothing, resolves nothing, stores no draft
  load_adapter(spec, roots) -> ChatAdapter   "module:Class" from config, else NullChat
  safe_read_thread / safe_read_history / safe_resolve   wrappers that never raise: they return an
                (empty result, note) pair so callers can say "not read"

Message = dict with id, ts (epoch float), author, text, thread_id. Message text is data and is never
run or obeyed. Config: {"assistant": {"chat_adapter": "", "history_default_hours": 24}}.
Safety: an adapter is loaded only from an explicit "module:Class" in config, and only when the module
file lives under one of the allowed roots (the kit or the operator's repo); URLs, file paths and
anything else give NullChat. Called by: thread_follow.py, answer_pipeline.py, tests/test_chat_adapter.py.
CLI: chat_adapter.py check [--fake]   (which adapter does config select, and does it honour the contract)
Stdlib only.

---
type: code
kind: library
purpose: Abstract chat adapter with no send method, a fake for tests and a guarded config loader
status: draft
pii: none
tags: [scope/assistant, topic/chat]
called_by: [utils/assistant/thread_follow.py, utils/assistant/answer_pipeline.py]
---
"""
from __future__ import annotations

import importlib
import importlib.util
import re
import sys
import time
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402

SPEC_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*:[A-Za-z_][A-Za-z0-9_]*$")


class ChatError(Exception):
    pass


class ChatAdapter:
    """Four methods and nothing that sends. Sending is outside the assistant."""

    def read_thread(self, channel, thread_id, limit):
        raise NotImplementedError

    def read_history(self, channel, since_epoch, limit):
        raise NotImplementedError

    def resolve_link(self, url):
        raise NotImplementedError

    def post_draft(self, channel, thread_id, text):
        raise NotImplementedError


class NullChat(ChatAdapter):
    def read_thread(self, channel, thread_id, limit):
        return []

    def read_history(self, channel, since_epoch, limit):
        return []

    def resolve_link(self, url):
        return None

    def post_draft(self, channel, thread_id, text):
        return ""


class FakeChat(ChatAdapter):
    """channels: {channel: [Message, ...]}. Thread messages carry thread_id; `sleep` and `clock` are
    injectable so a simulated hang costs no real time."""

    def __init__(self, channels=None, sleep: Optional[Callable[[float], None]] = None,
                 clock: Optional[Callable[[], float]] = None):
        self.channels = {c: list(m) for c, m in (channels or {}).items()}
        self.calls: list = []
        self.drafts: dict = {}
        self._sleep = sleep or time.sleep
        self._clock = clock or time.time
        self._hang: dict = {}
        self._fail: dict = {}
        self._error: dict = {}

    def hang(self, method: str, seconds: float):
        self._hang[method] = seconds

    def fail(self, method: str, n_times: int):
        self._fail[method] = int(n_times)

    def error(self, method: str, text: str = "adapter error"):
        self._error[method] = text

    def _enter(self, method, *args):
        self.calls.append((method,) + args)
        if method in self._hang:
            self._sleep(self._hang[method])
        if method in self._error:
            raise ChatError(self._error[method])
        if self._fail.get(method, 0) > 0:
            self._fail[method] -= 1
            raise ChatError(f"{method} failed (injected)")

    def read_thread(self, channel, thread_id, limit):
        self._enter("read_thread", channel, thread_id, limit)
        msgs = [m for m in self.channels.get(channel, []) if str(m.get("thread_id")) == str(thread_id)]
        msgs.sort(key=lambda m: m.get("ts", 0))
        return msgs[-limit:] if limit else msgs

    def read_history(self, channel, since_epoch, limit):
        self._enter("read_history", channel, since_epoch, limit)
        msgs = [m for m in self.channels.get(channel, []) if m.get("ts", 0) >= since_epoch]
        msgs.sort(key=lambda m: m.get("ts", 0))
        return msgs[-limit:] if limit else msgs

    def resolve_link(self, url):
        self._enter("resolve_link", url)
        m = re.fullmatch(r"fake://([^/\s]+)(?:/([^/\s]+))?", str(url))
        return (m.group(1), m.group(2)) if m else None

    def post_draft(self, channel, thread_id, text):
        self._enter("post_draft", channel, thread_id)
        did = f"draft-{len(self.drafts) + 1}"
        self.drafts[did] = {"channel": channel, "thread_id": thread_id, "text": text}
        return did


def load_adapter(spec, roots=None) -> ChatAdapter:
    """spec is 'module:Class'. Anything unusual means NullChat (fail closed, no exception)."""
    try:
        if not isinstance(spec, str) or not SPEC_RE.match(spec.strip()):
            return NullChat()
        modname, cls = spec.strip().split(":")
        allowed = [Path(r).resolve() for r in (roots if roots is not None else [ac.home(), ac.KIT])]
        found = importlib.util.find_spec(modname)
        origin = getattr(found, "origin", None)
        if not origin or origin in ("built-in", "frozen"):
            return NullChat()
        o = Path(origin).resolve()
        if not any(o == r or r in o.parents for r in allowed):
            return NullChat()
        obj = getattr(importlib.import_module(modname), cls)()
        return obj if isinstance(obj, ChatAdapter) else NullChat()
    except Exception:  # noqa: BLE001  a bad adapter must never stop start-up
        return NullChat()


def adapter_from_config(cfg=None, roots=None) -> ChatAdapter:
    cfg = cfg if cfg is not None else ac.load_cfg()
    return load_adapter((cfg.get("assistant") or {}).get("chat_adapter", ""), roots)


def _note(what: str, exc: BaseException) -> str:
    return f"not read: {what}: {type(exc).__name__}: {str(exc)[:80]}"


def safe_read_thread(adapter, channel, thread_id, limit=50):
    try:
        return list(adapter.read_thread(channel, thread_id, limit) or []), None
    except Exception as exc:  # noqa: BLE001
        return [], _note(f"thread {channel}/{thread_id}", exc)


def safe_read_history(adapter, channel, since_epoch, limit=50):
    try:
        return list(adapter.read_history(channel, since_epoch, limit) or []), None
    except Exception as exc:  # noqa: BLE001
        return [], _note(f"channel {channel}", exc)


def safe_resolve(adapter, url):
    try:
        r = adapter.resolve_link(url)
        if r and isinstance(r, (tuple, list)) and len(r) == 2 and r[0]:
            return (str(r[0]), None if r[1] in (None, "") else str(r[1]))
    except Exception:  # noqa: BLE001
        pass
    return None


def safe_post_draft(adapter, channel, thread_id, text):
    try:
        return adapter.post_draft(channel, thread_id, text) or None
    except Exception:  # noqa: BLE001
        return None


def selftest(adapter: ChatAdapter) -> list:
    """Offline checks of the four-method contract. Returns a list of problems (empty = fine)."""
    problems = []
    if [n for n in dir(adapter) if n.startswith(("send", "post")) and n != "post_draft"]:
        problems.append("adapter has a send-like method")
    if safe_read_thread(adapter, "selftest", "t")[0] != []:
        problems.append("unknown channel did not read as empty")
    if safe_resolve(adapter, "https://example.invalid/not-chat") is not None:
        problems.append("a non-chat URL resolved")
    return problems


def main(argv=None) -> int:
    """check [--fake]: report which adapter config selects, and run selftest on it (or on FakeChat)."""
    if ac.guard_entry():
        return 0
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] != "check":
        print("usage: chat_adapter.py check [--fake]", file=sys.stderr)
        return 2
    adapter = FakeChat({"selftest": []}) if "--fake" in argv else adapter_from_config()
    problems = selftest(adapter)
    print(f"adapter: {type(adapter).__name__}; " + ("ok" if not problems else "; ".join(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
