# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/chat_adapter.py: the four-method adapter, the fake and the guarded loader.

---
type: code
kind: test
purpose: Prove the adapter has no send method, the fake behaves, wrappers never raise and bad adapters mean no chat
status: draft
pii: none
tags: [scope/assistant]
---
"""
import sys
import textwrap
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import chat_adapter as ca  # noqa: E402
from conftest import run_python  # noqa: E402


def msgs():
    return {"c1": [
        {"id": "3", "ts": 30.0, "author": "a", "text": "third", "thread_id": "t9"},
        {"id": "1", "ts": 10.0, "author": "b", "text": "first", "thread_id": "t9"},
        {"id": "2", "ts": 20.0, "author": "a", "text": "other", "thread_id": "t1"},
    ]}


def test_fake_returns_thread_in_ts_order():
    out = ca.FakeChat(msgs()).read_thread("c1", "t9", 10)
    assert [m["id"] for m in out] == ["1", "3"]


def test_unknown_channel_is_empty_and_recorded():
    f = ca.FakeChat(msgs())
    assert f.read_thread("nope", "t", 5) == []
    assert f.calls[0][:2] == ("read_thread", "nope")


def test_history_filters_by_time_and_limit():
    f = ca.FakeChat(msgs())
    assert [m["id"] for m in f.read_history("c1", 15.0, 10)] == ["2", "3"]
    assert [m["id"] for m in f.read_history("c1", 0, 1)] == ["3"]


def test_wrapper_turns_exception_into_empty_plus_note():
    f = ca.FakeChat(msgs())
    f.error("read_thread", "boom")
    out, note = ca.safe_read_thread(f, "c1", "t9")
    assert out == [] and note.startswith("not read:") and "boom" in note
    f.error("read_history", "bad")
    out, note = ca.safe_read_history(f, "c1", 0)
    assert out == [] and "not read" in note


def test_fail_n_times_then_recovers():
    f = ca.FakeChat(msgs())
    f.fail("read_thread", 2)
    assert ca.safe_read_thread(f, "c1", "t9")[1]
    assert ca.safe_read_thread(f, "c1", "t9")[1]
    out, note = ca.safe_read_thread(f, "c1", "t9")
    assert note is None and len(out) == 2


def test_resolve_link_fake_and_foreign():
    f = ca.FakeChat()
    assert f.resolve_link("fake://c1/t9") == ("c1", "t9")
    assert f.resolve_link("fake://c1") == ("c1", None)
    assert f.resolve_link("https://example.org/x") is None
    assert ca.safe_resolve(f, "fake://c1/t9") == ("c1", "t9")
    assert ca.safe_resolve(f, "https://example.org/x") is None


def test_interface_has_no_send_or_post_except_post_draft():
    for cls in (ca.ChatAdapter, ca.FakeChat, ca.NullChat):
        names = [n for n in dir(cls) if not n.startswith("_")]
        assert "send" not in " ".join(names)
        assert [n for n in names if n.startswith("post")] == ["post_draft"]
    assert [n for n in dir(ca.ChatAdapter) if not n.startswith("_")] == [
        "post_draft", "read_history", "read_thread", "resolve_link"]


def test_abstract_methods_raise():
    for call in (lambda a: a.read_thread("c", "t", 1), lambda a: a.read_history("c", 0, 1),
                 lambda a: a.resolve_link("x"), lambda a: a.post_draft("c", "t", "x")):
        with pytest.raises(NotImplementedError):
            call(ca.ChatAdapter())


def test_post_draft_stores_only_a_draft():
    f = ca.FakeChat()
    did = f.post_draft("c1", "t9", "hello")
    assert did and f.drafts[did]["text"] == "hello"


@pytest.mark.parametrize("spec", ["", None, "no_colon", "https://evil.example/x:Cls", "/etc/x.py:Cls",
                                  "os:Thing", "does.not.exist:Cls", "a b:c", 42])
def test_bad_adapter_spec_means_no_chat(spec, tmp_path):
    a = ca.load_adapter(spec, roots=[tmp_path])
    assert isinstance(a, ca.NullChat)
    assert a.read_thread("c", "t", 1) == [] and a.resolve_link("fake://c/t") is None


def test_adapter_under_allowed_root_loads_and_outside_is_refused(tmp_path, monkeypatch):
    (tmp_path / "myadapter_mod.py").write_text(textwrap.dedent("""
        import sys
        sys.path.insert(0, %r)
        import chat_adapter as ca
        class Mine(ca.FakeChat):
            pass
    """ % str(KIT / "utils" / "assistant")))
    monkeypatch.syspath_prepend(str(tmp_path))
    assert isinstance(ca.load_adapter("myadapter_mod:Mine", roots=[tmp_path]), ca.FakeChat)
    other = tmp_path / "elsewhere"
    other.mkdir()
    assert isinstance(ca.load_adapter("myadapter_mod:Mine", roots=[other]), ca.NullChat)


def test_class_that_is_not_an_adapter_is_refused(tmp_path, monkeypatch):
    (tmp_path / "plain_mod.py").write_text("class Plain:\n    pass\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert isinstance(ca.load_adapter("plain_mod:Plain", roots=[tmp_path]), ca.NullChat)


def test_config_with_bad_path_gives_no_chat():
    cfg = {"assistant": {"chat_adapter": "nope.nothing:X"}}
    assert isinstance(ca.adapter_from_config(cfg), ca.NullChat)


def test_hang_uses_injected_sleep_not_real_time():
    slept = []
    f = ca.FakeChat(msgs(), sleep=slept.append)
    f.hang("read_thread", 5)
    f.read_thread("c1", "t9", 5)
    assert slept == [5]


def test_empty_default_config_means_no_chat():
    import assistant_common as ac
    assert isinstance(ca.adapter_from_config(ac.load_cfg()), ca.NullChat)


def test_selftest_and_cli_check(tmp_path, monkeypatch):
    import os
    import subprocess
    assert ca.selftest(ca.FakeChat()) == [] and ca.selftest(ca.NullChat()) == []

    class Leaky(ca.NullChat):
        def send(self):
            pass
    assert "send-like" in " ".join(ca.selftest(Leaky()))
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    r = run_python([str(KIT / "utils/assistant/chat_adapter.py"), "check"],
                       capture_output=True, text=True, timeout=60, env=dict(os.environ))
    assert r.returncode == 0 and r.stdout.strip() == "adapter: NullChat; ok"
    r = run_python([str(KIT / "utils/assistant/chat_adapter.py"), "check", "--fake"],
                       capture_output=True, text=True, timeout=60, env=dict(os.environ))
    assert r.stdout.strip() == "adapter: FakeChat; ok"
    assert run_python([str(KIT / "utils/assistant/chat_adapter.py")], capture_output=True,
                          timeout=60, env=dict(os.environ)).returncode == 2
