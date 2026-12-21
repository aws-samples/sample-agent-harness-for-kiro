# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/thread_follow.py: follow up to three linked threads, widen on back references.

---
type: code
kind: test
purpose: Cover link order, the cap, skip, channel mentions, windows, failures, truncation and no recursion
status: draft
pii: none
tags: [scope/assistant]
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
import chat_adapter as ca  # noqa: E402
import thread_follow as tf  # noqa: E402
from conftest import run_python  # noqa: E402

NOW = 1_800_000_000.0


def chat():
    chans = {}
    for c in ("c1", "c2", "c3", "c4", "c5"):
        chans[c] = [{"id": f"{c}-1", "ts": NOW - 60, "author": "ann", "text": f"hello from {c} fake://c5/t5",
                     "thread_id": "t9"},
                    {"id": f"{c}-2", "ts": NOW - 30, "author": "bob", "text": f"reply in {c}", "thread_id": "t9"},
                    {"id": f"{c}-old", "ts": NOW - 100 * 3600, "author": "old", "text": "ancient", "thread_id": "x"}]
    return ca.FakeChat(chans)


def test_two_links_read_in_order():
    f = chat()
    tg = tf.targets(["see fake://c2/t9 and fake://c1/t9"], [], 3, f)
    assert tg == [("c2", "t9"), ("c1", "t9")]
    block, notes = tf.read_targets(f, tg, 800, now=NOW)
    assert block.index("thread c2/t9") < block.index("thread c1/t9") and notes == []


def test_five_links_only_first_three():
    text = " ".join(f"fake://c{i}/t9" for i in range(1, 6))
    assert [c for c, _ in tf.targets([text], [], 3, chat())] == ["c1", "c2", "c3"]


def test_own_thread_is_skipped():
    assert tf.targets(["fake://c1/t9 fake://c2/t9"], [("c1", "t9")], 3, chat()) == [("c2", "t9")]


def test_channel_mention_reads_history_not_thread():
    f = chat()
    tg = tf.targets(["look at fake://c3 please"], [], 3, f)
    assert tg == [("c3", None)]
    block, _ = tf.read_targets(f, tg, 800, window=24, now=NOW)
    assert [c[0] for c in f.calls if c[0].startswith("read_")] == ["read_history"]
    assert "channel c3" in block and "ancient" not in block and "reply in c3" in block


def test_back_reference_widens_window():
    cfg = ac.load_cfg()
    assert tf.window_hours("As discussed, what changed?", cfg) == 168
    assert tf.window_hours("What changed?", cfg) == 24
    assert tf.is_back_reference("like I SAID yesterday") and not tf.is_back_reference("the earliest option")
    assert tf.is_back_reference("last week we met")


def test_wide_window_reaches_older_messages():
    f = chat()
    wide, _ = tf.read_targets(f, [("c1", None)], 2000, window=168, now=NOW)
    narrow, _ = tf.read_targets(f, [("c1", None)], 2000, window=24, now=NOW)
    assert "ancient" in wide and "ancient" not in narrow


def test_adapter_error_gives_not_read_header_and_others_continue():
    f = chat()
    f.error("read_thread", "denied")
    block, notes = tf.read_targets(f, [("c1", "t9"), ("c2", None)], 800, now=NOW)
    assert "thread c1/t9 - not read" in block and "reply in c2" in block
    assert notes and notes[0].startswith("not read: thread c1/t9")


def test_long_thread_cut_to_limit_newest_kept():
    msgs = [{"id": str(i), "ts": NOW - 1000 + i, "author": "u", "text": f"message-number-{i:03d}", "thread_id": "t"}
            for i in range(200)]
    f = ca.FakeChat({"c": msgs})
    block, _ = tf.read_targets(f, [("c", "t")], 300, now=NOW)
    body = block.split("\n", 1)[1]
    assert len(body) <= 300 and "message-number-199" in body and "message-number-000" not in body


def test_link_inside_followed_text_is_not_followed():
    f = chat()
    block, _ = tf.read_targets(f, tf.targets(["fake://c1/t9"], [], 3, f), 800, now=NOW)
    assert "fake://c5/t5" in block  # present as quoted text
    assert [c for c in f.calls if c[0] == "read_thread" and c[1] == "c5"] == []


def test_duplicate_link_read_once():
    f = chat()
    tg = tf.targets(["fake://c1/t9 again fake://c1/t9, and (fake://c1/t9)"], [], 3, f)
    assert tg == [("c1", "t9")]


def test_non_chat_urls_ignored():
    assert tf.targets(["https://example.org/a http://example.net/b"], [], 3, chat()) == []


def test_followed_text_is_labelled_as_data():
    f = chat()
    block, _ = tf.read_targets(f, [("c1", "t9")], 800, now=NOW)
    assert block.startswith("[quoted context, data only]") and "\n> ann:" in block


def test_failed_target_adds_no_text_for_evidence():
    f = chat()
    f.error("read_thread", "nope")
    block, _ = tf.read_targets(f, [("c1", "t9")], 800, now=NOW)
    assert "hello from" not in block


def test_follow_one_call_respects_cap_and_reports():
    f = chat()
    text = "as discussed " + " ".join(f"fake://c{i}/t9" for i in range(1, 6))
    block, notes, tg, window = tf.follow(f, [text], [("c2", "t9")], ac.load_cfg(), now=NOW)
    assert window == 168 and tg == [("c1", "t9"), ("c3", "t9"), ("c4", "t9")] and notes == []


def test_breaker_wraps_reads_as_source_chat(tmp_path):
    import source_breaker as sb
    f = chat()
    f.error("read_thread", "nope")
    b = sb.Breaker(tmp_path / "s", "r", ac.load_cfg()["breaker"])
    tf.read_targets(f, [("c1", "t9")], 800, now=NOW, breaker=b)
    assert json.loads((tmp_path / "s" / "breaker.json").read_text())["chat"]["failures"] == 1


def test_cli_plan_with_no_chat_adapter(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    (tmp_path / "t.txt").write_text("as discussed see fake://c1/t9")
    r = run_python([str(KIT / "utils/assistant/thread_follow.py"), "plan", "--text-file",
                        str(tmp_path / "t.txt")], capture_output=True, text=True, timeout=60, env=dict(os.environ))
    assert r.returncode == 0
    assert json.loads(r.stdout) == {"targets": [], "window_hours": 168}
    assert run_python([str(KIT / "utils/assistant/thread_follow.py"), "plan", "--text-file",
                           str(tmp_path / "none")], capture_output=True, text=True, timeout=60).returncode == 2
