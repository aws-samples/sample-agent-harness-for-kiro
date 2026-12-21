# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/tab_layout.py (spec 43), with a fake terminal adapter.

---
type: code
kind: test
purpose: Prove tab pinning, ordering, bring/return and the adapter safety rules
status: active
pii: none
tags: [scope/tests, topic/terminal]
---
"""
from __future__ import annotations

import json

import pytest

import tab_layout as tl
from tab_layout import Tab


class Fake(tl.Adapter):
    def __init__(self, tabs, current=None):
        self.t = list(tabs)
        self.cur = current
        self.calls = []

    def tabs(self):
        self.calls.append("tabs")
        out, wins = [], {}
        for t in self.t:
            wins.setdefault(t.window, []).append(t)
        for w, lst in wins.items():
            for i, t in enumerate(lst):
                t.index = i
                out.append(t)
        return list(out)

    def current_sid(self):
        return self.cur

    def set_title(self, sid, title):
        self.calls.append(("title", sid, title))
        next(t for t in self.t if t.sid == sid).title = title

    def set_color(self, sid, rgb):
        self.calls.append(("color", sid, tuple(rgb)))

    def move(self, sid, window, index):
        self.calls.append(("move", sid, index))
        src = next(t for t in self.t if t.sid == sid)
        win = [t for t in self.t if t.window == window and t is not src]
        win.insert(index, src)
        self.t = [t for t in self.t if t.window != window] + win
        self.tabs()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    cfg = {"adapter": "example-terminal",
           "groups": {"control": {"color": [1, 2, 3], "match": ["control", "comms"]},
                      "build": {"color": [4, 5, 6], "match": ["build", "chat"]},
                      "remote": {"color": [7, 8, 9], "match": []}},
           "pin_first": ["control", "comms"], "remote_block_last": True,
           "pins_path": str(tmp_path / "pins.json"), "state_path": str(tmp_path / "state.json"),
           "remote_cache_path": str(tmp_path / "cache.json"), "device_overrides_path": str(tmp_path / "dev.json"),
           "retiring_mark": "RET:", "ignore_tokens": ["chat", "python"]}
    d = tmp_path / "config"
    d.mkdir()
    (d / "tab-groups.json").write_text(json.dumps(cfg))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    monkeypatch.setattr(tl, "ROOT", tmp_path)
    return tmp_path


def names(f):
    return [t.title for t in sorted(f.t, key=lambda t: (t.window, t.index))]


def test_label_inside_longer_title_is_pinned(env):
    f = Fake([Tab("s1", 1, 0, "my control session 7")])
    assert tl.main(["pin", "--go"], f) == 0
    assert f.t[0].title == "control"
    assert json.loads((env / "pins.json").read_text()) == {"s1": "control"}
    assert oct((env / "pins.json").stat().st_mode & 0o777) == "0o600"


def test_pin_survives_directory_title(env):
    f = Fake([Tab("s1", 1, 0, "control")])
    tl.main(["pin", "--go"], f)
    f.t[0].title = "projects"
    f.t[0].cwd = "/x/projects"
    tl.main(["pin", "--go"], f)
    assert f.t[0].title == "control"


def test_ignore_token_never_pinned(env):
    f = Fake([Tab("s1", 1, 0, "chat")])
    tl.main(["pin", "--go"], f)
    assert f.t[0].title == "chat" and not (env / "pins.json").exists()


def test_device_override_for_dir_title(env):
    (env / "dev.json").write_text(json.dumps({"/dev/ttys9": "comms"}))
    f = Fake([Tab("s1", 1, 0, "", device="/dev/ttys9")])
    tl.main(["pin", "--go"], f)
    assert f.t[0].title == "comms"


def test_pin_dry_run_writes_nothing(env, capsys):
    f = Fake([Tab("s1", 1, 0, "control x")])
    assert tl.main(["pin"], f) == 0
    assert "would set" in capsys.readouterr().out
    assert f.t[0].title == "control x" and not (env / "pins.json").exists()


def test_arrange_order_stable(env):
    ts = [Tab("r1", 1, 0, "remote-one", job="ssh"), Tab("b1", 1, 1, "build"),
          Tab("c1", 1, 2, "comms"), Tab("x1", 1, 3, "control"), Tab("o1", 1, 4, "zzz")]
    f = Fake(ts)
    assert tl.main(["arrange", "--go"], f) == 0
    assert names(f) == ["control", "comms", "build", "zzz", "remote-one"]
    assert names(f)[-1] == "remote-one"
    first = names(f)
    f.calls.clear()
    tl.main(["arrange", "--go"], f)
    assert names(f) == first
    assert not any(isinstance(c, tuple) and c[0] == "move" for c in f.calls)


def test_arrange_dry_run_lists_group_colour_position(env, capsys):
    f = Fake([Tab("b1", 1, 0, "build"), Tab("x1", 1, 1, "control")])
    tl.main(["arrange"], f)
    out = capsys.readouterr().out
    assert "would move" in out and "group=control" in out and "[1, 2, 3]" in out and "#0" in out
    assert not any(isinstance(c, tuple) and c[0] in ("move", "color") for c in f.calls)


def test_retiring_remote_mark_kept(env):
    (env / "cache.json").write_text(json.dumps({"mux1": "worker-7"}))
    f = Fake([Tab("r1", 1, 0, "RET: drifted", job="ssh", remote_session="mux1"),
              Tab("r2", 1, 1, "garbage", job="ssh", remote_session="mux1")])
    tl.main(["pin", "--go"], f)
    assert f.t[0].title.startswith("RET:") and "worker-7" in f.t[0].title
    assert f.t[1].title == "worker-7"


def test_remote_never_pinned_from_title(env):
    f = Fake([Tab("r1", 1, 0, "control", job="/usr/bin/ssh")])
    tl.main(["pin", "--go"], f)
    assert not (env / "pins.json").exists()


def test_bring_ambiguous_prefix(env, capsys):
    f = Fake([Tab("a", 1, 0, "work-a"), Tab("b", 1, 1, "work-b"), Tab("c", 1, 2, "me")], current="c")
    assert tl.main(["bring", "work"], f) == 2
    err = capsys.readouterr().err
    assert "work-a" in err and "work-b" in err
    assert not any(isinstance(c, tuple) and c[0] == "move" for c in f.calls)


def test_bring_and_return_restore_index(env):
    f = Fake([Tab("a", 1, 0, "one"), Tab("b", 1, 1, "two"), Tab("c", 1, 2, "three"), Tab("d", 1, 3, "me")], current="d")
    assert tl.main(["bring", "two"], f) == 0
    assert names(f) == ["one", "three", "me", "two"]
    assert tl.main(["list"], f) == 0
    assert tl.main(["return", "two"], f) == 0
    assert names(f) == ["one", "two", "three", "me"]
    assert tl.read_json(env / "state.json", {})["borrowed"] == {}


def test_return_falls_back_to_index_when_left_closed(env):
    f = Fake([Tab("a", 1, 0, "one"), Tab("b", 1, 1, "two"), Tab("c", 1, 2, "three"), Tab("d", 1, 3, "me")], current="d")
    tl.main(["bring", "three", "--to", "me"], f)
    f.t = [t for t in f.t if t.sid != "b"]  # the left neighbour 'two' closes
    tl.main(["return", "--all"], f)
    assert names(f) == ["one", "me", "three"]


def test_borrowed_record_survives_and_lists(env, capsys):
    f = Fake([Tab("a", 1, 0, "one"), Tab("b", 1, 1, "two")], current="a")
    tl.main(["bring", "two"], f)
    capsys.readouterr()
    assert (env / "state.json").exists()
    tl.main(["list"], Fake([]))
    assert "two" in capsys.readouterr().out


def test_bring_needs_target_without_current_tab(env):
    f = Fake([Tab("a", 1, 0, "one"), Tab("b", 1, 1, "two")], current=None)
    assert tl.main(["bring", "two"], f) == 3
    assert tl.main(["bring", "two", "--to", "one"], f) == 0


def test_bring_other_window_refused(env):
    f = Fake([Tab("a", 1, 0, "one"), Tab("b", 2, 0, "two")], current="a")
    assert tl.main(["bring", "two"], f) == 2


@pytest.mark.parametrize("bad", ['a"b', "a\nb", "x" * 41, "a;b", ""])
def test_bad_names_refused_before_adapter(env, bad):
    f = Fake([Tab("a", 1, 0, "one")], current="a")
    assert tl.main(["bring", bad], f) == 3
    assert f.calls == []


def test_adapter_none_exit_3(env, tmp_path, capsys, monkeypatch):
    d = tmp_path / "c2"
    d.mkdir()
    (d / "tab-groups.json").write_text(json.dumps({"adapter": "none"}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    for cmd in (["pin"], ["arrange"], ["list"], ["return", "--all"]):
        assert tl.main(cmd) == 3
    assert "no terminal adapter" in capsys.readouterr().err


def test_bad_args_exit_3(env):
    assert tl.main(["bogus"], Fake([])) == 3
    assert tl.main([], Fake([])) == 3
    assert tl.main(["return"], Fake([])) == 3


def test_example_adapter_rejects_unvalidated_values():
    calls = []

    class R:
        returncode, stdout, stderr = 0, "", ""

    ad = tl.ExampleTerminalAdapter(run=lambda argv: calls.append(argv) or R())
    with pytest.raises(ValueError):
        ad.set_title("/dev/ttys1", 'x" & do shell script "id')
    with pytest.raises(ValueError):
        ad.set_title('/dev/x"y', "ok")
    assert calls == []
    ad.set_title("/dev/ttys1", "ok")
    assert calls and calls[0][:2] == ["osascript", "-e"]
    with pytest.raises(PermissionError):
        tl.ExampleTerminalAdapter._real(["sh", "-c", "id"])
    with pytest.raises(ValueError):
        tl.ExampleTerminalAdapter('Term"; x')
