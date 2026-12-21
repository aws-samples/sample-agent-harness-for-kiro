# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/remote_tabs.py (a fake ssh/tmux host, temp dirs, synthetic data only).

---
type: code
kind: test
purpose: Cover name checks, listing, launch, the reconnect loop's alive/gone/unknown handling, reattach and adapters
status: active
pii: none
tags: [scope/tests, topic/orchestration, topic/remote]
---
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import remote_tabs as rt  # noqa: E402


class FakeHost:
    """Plays ssh + tmux: `run(argv, input, timeout)` parses the fixed remote command strings."""

    def __init__(self):
        self.sessions: dict[str, int] = {}
        self.calls: list[tuple] = []
        self.files: dict[str, str] = {}
        self.state_answers: list[str] = []  # scripted answers for has-session queries
        self.down = False

    def run(self, argv, input=None, timeout=30):
        self.calls.append((list(argv), input))
        assert argv[0] == "ssh"
        cmd = argv[-1]
        R = lambda rc, out="": SimpleNamespace(returncode=rc, stdout=out)  # noqa: E731
        if self.down:
            return R(255)
        if cmd.startswith("tmux list-sessions"):
            return R(0, "".join(f"{n} {a}\n" for n, a in self.sessions.items())) if self.sessions else R(1, "")
        if "has-session" in cmd:
            if self.state_answers:
                a = self.state_answers.pop(0)
                return R(255) if a == "fail" else R(0, a + "\n")
            n = re.search(r"'=([^']+)'", cmd).group(1)
            return R(0, "alive\n" if n in self.sessions else "gone\n")
        if cmd.startswith("umask 077"):
            n = re.search(r"/([^/]+)\.txt$", cmd).group(1)
            self.files[n] = input
            return R(0)
        if cmd.startswith("tmux new-session"):
            n = re.search(r"-s '([^']+)'", cmd).group(1)
            self.sessions[n] = 0
            return R(0)
        if cmd.startswith("tmux rename-window"):
            return R(0)
        raise AssertionError("unexpected remote command: " + cmd)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("REMOTE_TABS_DIR", str(tmp_path / "state"))
    h = FakeHost()
    cfg = rt.config()
    cfg.update(host_alias="box", session_prefix="agent", backoff={"start_s": 2, "max_s": 10}, max_unknown_retries=0)
    return h, cfg, rt.Host(cfg, run=h.run)


class Waits:
    def __init__(self):
        self.delays = []

    def __call__(self, d):
        self.delays.append(d)


def test_ls_parses_attached_and_detached(env, capsys):
    h, cfg, host = env
    h.sessions = {"agent-1": 1, "agent-2": 0, "job-x": 0}
    assert rt.main(["ls"], host=host) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == ["agent-1\tattached", "agent-2\tdetached"]


@pytest.mark.parametrize("bad", ["a;b", "", "x y", "../x", "a" * 49, "$(id)"])
def test_bad_names_refused(env, bad):
    h, cfg, host = env
    with pytest.raises(ValueError):
        rt.valid_name(bad)
    assert rt.main(["attach", bad], host=host) in (2, 3)
    assert not any("tmux attach" in c[0][-1] for c in h.calls)


def test_attach_retries_with_growing_capped_delay_when_alive(env):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    codes = [255, 255, 255, 255, 255, 0]
    w = Waits()
    rc = rt.attach("agent-1", cfg, host, run_attach=lambda argv: codes.pop(0), wait=w, say=lambda m: None)
    assert rc == 0 and w.delays == [2, 4, 8, 10, 10]


def test_gone_stops_the_loop_with_exit_0_and_message(env):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    msgs, calls = [], []

    def attach_once(argv):
        calls.append(argv)
        h.sessions.clear()
        return 255
    w = Waits()
    assert rt.attach("agent-1", cfg, host, run_attach=attach_once, wait=w, say=msgs.append) == 0
    assert len(calls) == 1 and w.delays == [] and any("gone" in m for m in msgs)


def test_unknown_status_is_retried_not_treated_as_gone(env):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    h.state_answers = ["alive", "fail", "fail", "alive"]  # initial check, then two failed queries, then alive
    codes = [255, 255, 0]
    w = Waits()
    rc = rt.attach("agent-1", cfg, host, run_attach=lambda a: codes.pop(0), wait=w, say=lambda m: None)
    assert rc == 0 and len(w.delays) == 2 and codes == []


def test_unknown_retry_limit_gives_up_with_nonzero(env):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    cfg["max_unknown_retries"] = 2
    h.down = False
    h.state_answers = ["alive"] + ["fail"] * 5
    rc = rt.attach("agent-1", cfg, host, run_attach=lambda a: 255, wait=Waits(), say=lambda m: None)
    assert rc == 1


def test_clean_exit_does_not_retry(env):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    calls = []
    w = Waits()
    assert rt.attach("agent-1", cfg, host, run_attach=lambda a: calls.append(a) or 0, wait=w, say=lambda m: None) == 0
    assert len(calls) == 1 and w.delays == []


def test_attach_uses_attach_never_new_a(env):
    h, cfg, host = env
    argv = host.attach_argv("agent-1")
    assert "attach" in argv[-1] and "new" not in argv[-1] and argv[:2] == ["ssh", "-t"]


def test_attach_to_session_that_is_gone_exits_2(env):
    h, cfg, host = env
    assert rt.attach("agent-9", cfg, host, run_attach=lambda a: 0, wait=Waits(), say=lambda m: None) == 2


def test_reattach_dry_run_opens_nothing_and_go_opens_one_per_detached(env, capsys):
    h, cfg, host = env
    h.sessions = {"agent-1": 0, "agent-2": 0, "agent-3": 1}
    opened = []
    ad = SimpleNamespace(name="fake", open_tab=lambda n: opened.append(n) or True, close_tab=lambda n: True,
                         set_title=lambda t: True)
    assert rt.main(["reattach"], host=host, adapter=ad) == 0
    assert opened == [] and capsys.readouterr().out.count("would open") == 2
    assert rt.main(["reattach", "--go"], host=host, adapter=ad) == 0
    assert opened == ["agent-1", "agent-2"]


def test_reattach_unknown_name_exits_2(env):
    h, cfg, host = env
    assert rt.main(["reattach", "nope"], host=host) == 2


def test_dead_tab_reported_and_only_closed_with_go(env, capsys):
    h, cfg, host = env
    rt.reg_save({"agent-gone": 1})
    closed = []
    ad = SimpleNamespace(name="fake", open_tab=lambda n: True, close_tab=lambda n: closed.append(n) or True,
                         set_title=lambda t: True)
    rt.main(["reattach"], host=host, adapter=ad)
    assert closed == [] and "dead tab agent-gone" in capsys.readouterr().out
    rt.main(["reattach", "--go"], host=host, adapter=ad)
    assert closed == ["agent-gone"] and rt.reg_load() == {}


def test_status_line(env, capsys):
    h, cfg, host = env
    h.sessions = {"agent-1": 0, "agent-2": 1}
    rt.reg_save({"agent-dead": 1})
    rt.main(["status"], host=host)
    assert capsys.readouterr().out.strip() == "1 detached, 1 dead tabs"


def test_first_prompt_lands_in_remote_file_not_argv(env):
    h, cfg, host = env
    text = "say \"hi\"\nit's $(whoami) `x`; done"
    name = rt.launch(cfg, host, text)
    assert h.files[name] == text
    for argv, _inp in h.calls:
        assert "whoami" not in " ".join(argv) and "done" not in " ".join(argv)
    new_cmd = [c[0][-1] for c in h.calls if c[0][-1].startswith("tmux new-session")][0]
    assert f".remote-tabs/prompts/{name}.txt" in new_cmd


def test_umask_protects_prompt_file(env):
    h, cfg, host = env
    rt.launch(cfg, host, "hello")
    cmd = [c[0][-1] for c in h.calls if c[0][-1].startswith("umask 077")][0]
    assert "umask 077" in cmd


def test_two_launches_in_the_same_second_get_distinct_names(env):
    h, cfg, host = env
    fixed = lambda: time.struct_time((2031, 1, 2, 3, 4, 5, 0, 0, 0))  # noqa: E731
    a = rt.launch(cfg, host, "", clock=fixed)
    b = rt.launch(cfg, host, "", clock=fixed)
    h.sessions.clear()  # even if the host forgot, the local record keeps names unique
    c = rt.launch(cfg, host, "", clock=fixed)
    assert len({a, b, c}) == 3 and a == "agent-030405"


def test_launch_with_explicit_name_checks_and_refuses_duplicates(env):
    h, cfg, host = env
    assert rt.launch(cfg, host, "", name="mine") == "mine"
    with pytest.raises(ValueError):
        rt.launch(cfg, host, "", name="mine")
    with pytest.raises(ValueError):
        rt.launch(cfg, host, "", name="a;b")


def test_missing_adapter_warns_and_attach_still_works(env, monkeypatch):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    cfg["tab_adapter"] = "example-terminal"
    monkeypatch.setattr(rt.shutil, "which", lambda x: None)
    msgs = []
    rc = rt.attach("agent-1", cfg, host, run_attach=lambda a: 0, wait=Waits(), say=msgs.append)
    assert rc == 0 and any("osascript" in m for m in msgs)
    cfg["tab_adapter"] = "nonsense"
    assert isinstance(rt.get_adapter(cfg, lambda m: None), rt.InlineAdapter)


def test_title_failure_is_only_a_warning(env):
    h, cfg, host = env
    h.sessions = {"agent-1": 0}
    bad = SimpleNamespace(name="x", set_title=lambda t: (_ for _ in ()).throw(OSError("boom")))
    msgs = []
    assert rt.attach("agent-1", cfg, host, run_attach=lambda a: 0, wait=Waits(), say=msgs.append, adapter=bad) == 0
    assert any("title" in m for m in msgs)


def test_unreachable_host_ls_exit_nonzero_status_exit_0(env, capsys):
    h, cfg, host = env
    h.down = True
    assert rt.main(["ls"], host=host) == 1
    assert rt.main(["status"], host=host) == 0


def test_bad_args_exit_3(env):
    h, cfg, host = env
    assert rt.main(["bogus"], host=host) == 3


def test_bad_host_alias_refused():
    with pytest.raises(ValueError):
        rt.Host(dict(rt.config(), host_alias="-oProxyCommand=x"))
    with pytest.raises(ValueError):
        rt.Host(dict(rt.config(), host_alias="a b"))
