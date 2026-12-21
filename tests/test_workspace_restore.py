# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/workspace_restore.py (a fake Ports object that records every call; synthetic data only).

---
type: code
kind: test
purpose: Cover preflight stop, staggered opens, load-raised delay, resume path, exclusion, failure isolation, dead sessions, dry run and the report cap
status: active
pii: none
tags: [scope/tests, topic/orchestration, topic/restore]
---
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import workspace_restore as wr  # noqa: E402


class FakePorts:
    def __init__(self, n=3, ctx=None, auth=(True, ""), load=1.0, remote=(), fail_remote=(), sweep_state=None,
                 fail_open=(), status=None, hide_tabs=()):
        self.calls = []
        self.sessions_ = [{"name": f"s{i}", "sid": f"sid-{i}", "ctx": (ctx or {}).get(f"s{i}", 10)} for i in range(n)]
        self.auth_, self.load_, self.remote_ = auth, load, list(remote)
        self.fail_remote, self.fail_open = set(fail_remote), set(fail_open)
        self.sweep_state = sweep_state or {}
        self.status = status or {}
        self.opened, self.hide = [], set(hide_tabs)
        self.restarted = False

    def auth(self):
        self.calls.append(("auth",))
        return self.auth_

    def load_per_core(self):
        return self.load_

    def sessions(self, since):
        self.calls.append(("sessions", since))
        return list(self.sessions_)

    def open_tab(self, name, sid, path):
        self.calls.append(("open_tab", name, sid, path))
        if name in self.fail_open:
            return False
        self.opened.append(name)
        return True

    def list_tabs(self):
        self.calls.append(("list_tabs",))
        return [{"name": n, "live": True} for n in self.opened if n not in self.hide]

    def arrange(self):
        self.calls.append(("arrange",))
        return True

    def sweep(self):
        self.calls.append(("sweep",))
        return [{"name": n, "state": self.sweep_state.get(n, "idle")} for n in self.opened + self.reattached()]

    def reattached(self):
        return [c[1] for c in self.calls if c[0] == "reattach" and c[1] not in self.fail_remote]

    def remote_detached(self):
        self.calls.append(("remote_detached",))
        return list(self.remote_)

    def remote_restarted(self):
        return self.restarted

    def remote_service_check(self):
        self.calls.append(("service_check",))
        return "services up (exit 0)"

    def reattach(self, name):
        self.calls.append(("reattach", name))
        if name in self.fail_remote:
            raise RuntimeError("adapter failed")
        return True

    def status_first_line(self, name):
        return self.status.get(name, "")


def cfg(**kw):
    c = wr.config()
    c.update({"exclude": ["control"], "report_path": ""})
    c.update(kw)
    return c


@pytest.fixture
def c(tmp_path):
    return cfg(report_path=str(tmp_path / "report.md"))


def opened_calls(p):
    return [x for x in p.calls if x[0] == "open_tab"]


# 1
def test_missing_credentials_stops_at_preflight_with_command(c):
    p = FakePorts(auth=(False, "auth-login --now"))
    rc, steps, lines = wr.run(c, p, go=True, sleep=lambda s: None)
    assert rc == 3 and opened_calls(p) == []
    assert steps[0].status == wr.NOT_EXEC and "auth-login --now" in lines[0]
    assert all(s.status == wr.NOT_EXEC for s in steps)
    assert not any(x[0] in ("sessions", "reattach", "arrange") for x in p.calls)


def test_unconfigured_auth_probe_fails_closed(c):
    class P(FakePorts):
        def auth(self):
            raise wr.NotConfigured("no command configured for auth_probe")

    p = P()
    rc, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    assert rc == 3 and opened_calls(p) == []


# 2
def test_ten_sessions_open_in_order_with_delay(c):
    p = FakePorts(n=10)
    sleeps = []
    rc, steps, _ = wr.run(c, p, go=True, delay=6, sleep=sleeps.append)
    assert [x[1] for x in opened_calls(p)] == [f"s{i}" for i in range(10)]
    assert sleeps == [6.0] * 9
    assert {x[3] for x in opened_calls(p)} == {"full"} and {x[2] for x in opened_calls(p)} >= {"sid-0", "sid-9"}
    assert rc == 0 and steps[1].status == wr.OK and "tabs read back" in steps[1].evidence


# 3
def test_load_above_limit_raises_delay_and_reports(c):
    p = FakePorts(n=3, load=17.0)
    sleeps = []
    rc, steps, lines = wr.run(c, p, go=True, delay=6, sleep=sleeps.append)
    assert sleeps == [20.0, 20.0] and "delay raised 6s -> 20s" in steps[0].detail
    assert any("raised" in ln for ln in lines)


def test_load_at_limit_keeps_delay(c):
    sleeps = []
    wr.run(c, FakePorts(n=3, load=15.0), go=True, delay=6, sleep=sleeps.append)
    assert sleeps == [6.0, 6.0]


# 4
def test_session_over_threshold_uses_handoff(c):
    p = FakePorts(n=3, ctx={"s1": 90, "s2": 84.9})
    wr.run(c, p, go=True, sleep=lambda s: None)
    paths = {x[1]: x[3] for x in opened_calls(p)}
    assert paths == {"s0": "full", "s1": "handoff", "s2": "full"}


def test_mode_resume_uses_handoff_for_all(c):
    p = FakePorts(n=2)
    wr.run(c, p, go=True, mode="resume", sleep=lambda s: None)
    assert {x[3] for x in opened_calls(p)} == {"handoff"}


# 5
def test_excluded_name_skipped_with_reason(c):
    p = FakePorts(n=2)
    p.sessions_.append({"name": "control", "sid": "sid-c", "ctx": 5})
    rc, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    assert "control" not in [x[1] for x in opened_calls(p)]
    assert "control: skipped (excluded" in steps[1].detail and rc == 0


# 6
def test_one_remote_reattach_fails_others_still_run(c):
    p = FakePorts(n=2, remote=["chat-a", "chat-b", "chat-c"], fail_remote=["chat-b"])
    rc, steps, lines = wr.run(c, p, go=True, sleep=lambda s: None)
    assert rc == 3
    by = {s.area: s for s in steps}
    assert by["remote"].status == wr.NOT_EXEC and "chat-b" in by["remote"].detail
    assert [x[1] for x in p.calls if x[0] == "reattach"] == ["chat-a", "chat-b", "chat-c"]
    assert by["layout"].status in (wr.OK, wr.NOT_EXEC) and by["verify"].status != "NOT RUN"
    assert ("sweep",) in p.calls and any(x[0] == "arrange" for x in p.calls)


def test_remote_restart_runs_service_check_first(c):
    p = FakePorts(n=1, remote=["chat-a"])
    p.restarted = True
    _, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    names = [x[0] for x in p.calls]
    assert names.index("service_check") < names.index("reattach")
    assert "service check" in steps[2].detail


# 7
def test_sweep_dead_session_named_in_report(c):
    p = FakePorts(n=3, sweep_state={"s1": "dead"})
    rc, steps, lines = wr.run(c, p, go=True, sleep=lambda s: None)
    assert rc == 3
    assert any("s1" in ln and ln[0].isdigit() for ln in lines)
    assert steps[4].status == wr.NOT_EXEC and "s1" in steps[4].detail


def test_session_missing_from_sweep_counts_as_dead(c):
    p = FakePorts(n=2)
    p.sweep = lambda: [{"name": "s0", "state": "working"}]
    rc, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    assert rc == 3 and "s1" in steps[4].detail


# 8
def test_dry_run_opens_nothing_and_prints_table(c, tmp_path, capsys):
    p = FakePorts(n=4, remote=["chat-a"])
    out = []
    rc = wr.main(["run"], ports=p, cfg=c, out=out.append, sleep=lambda s: None)
    assert rc == 0 and opened_calls(p) == []
    assert not any(x[0] in ("reattach", "arrange", "sweep") for x in p.calls)
    assert any("dry run: 4 tab(s) would open" in ln for ln in out)
    rc = wr.main(["plan"], ports=p, cfg=c, out=out.append)
    assert rc == 0 and opened_calls(p) == []


# 9
def test_report_has_at_most_five_needs_human_lines(c):
    p = FakePorts(n=12, fail_open=[f"s{i}" for i in range(12)], remote=[f"r{i}" for i in range(8)],
                  fail_remote=[f"r{i}" for i in range(8)])
    rc, steps, lines = wr.run(c, p, go=True, sleep=lambda s: None)
    needs = [ln for ln in lines if ln.split(".", 1)[0].isdigit()]
    assert 1 <= len(needs) <= 5 and rc == 3
    assert "more items" in needs[-1] if len(needs) == 5 else True
    table = wr.full_table(steps)
    assert "| 1 | preflight |" in table


def test_report_file_written_0600(c, tmp_path):
    out = []
    wr.main(["run", "--go"], ports=FakePorts(n=1), cfg=c, out=out.append, sleep=lambda s: None)
    f = Path(c["report_path"])
    assert f.exists() and oct(f.stat().st_mode & 0o777) == "0o600"
    assert "| # | area |" in f.read_text()


# 10
def test_no_close_or_kill_call_is_ever_made(c):
    p = FakePorts(n=3, remote=["chat-a"], fail_open=["s1"])
    wr.run(c, p, go=True, sleep=lambda s: None)
    assert not any(any(w in str(x[0]).lower() for w in ("close", "kill", "quit", "stop")) for x in p.calls)
    assert not hasattr(wr.DefaultPorts, "close_tab")


def test_default_ports_refuse_close_and_kill_words():
    cfgd = cfg(commands={"arrange": ["tmux", "kill-session", "-t", "x"], "list_tabs": ["python3", "close"]})
    ports = wr.DefaultPorts(cfgd, run=lambda argv: pytest.fail("must not run"))
    with pytest.raises(PermissionError):
        ports.arrange()
    with pytest.raises(PermissionError):
        ports.list_tabs()


# extras
def test_opened_tab_not_seen_in_readback_is_not_ok(c):
    p = FakePorts(n=2, hide_tabs=["s1"])
    rc, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    assert steps[1].status == wr.NOT_EXEC and "s1" in steps[1].detail and rc == 3


def test_open_failure_is_not_ok(c):
    p = FakePorts(n=3, fail_open=["s2"])
    rc, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    assert steps[1].status == wr.NOT_EXEC and rc == 3


def test_layout_flags_unknown_tab(c):
    p = FakePorts(n=1)
    orig = p.list_tabs
    p.list_tabs = lambda: orig() + [{"name": "stranger", "live": True}]
    _, steps, _ = wr.run(c, p, go=True, sleep=lambda s: None)
    assert steps[3].status == wr.NOT_EXEC and "stranger" in steps[3].detail


def test_idle_session_gets_draft_message_never_sent(c):
    p = FakePorts(n=2, status={"s0": "/work/prompts/s0-start.md"}, sweep_state={"s1": "working"})
    _, steps, lines = wr.run(c, p, go=True, sleep=lambda s: None)
    assert any("draft (not sent)" in ln and "/work/prompts/s0-start.md" in ln for ln in lines)
    assert not any(x[0] in ("send", "type", "say") for x in p.calls)


def test_step_raising_becomes_not_executed_not_crash(c):
    class P(FakePorts):
        def sessions(self, since):
            raise OSError("boom")

    rc, steps, _ = wr.run(c, P(), go=True, sleep=lambda s: None)
    assert steps[1].status == wr.NOT_EXEC and rc == 3
    assert steps[2].status == wr.OK  # later steps still ran


def test_bad_arguments(c):
    assert wr.main(["run", "--since", "yesterday"], ports=FakePorts(), cfg=c, out=lambda s: None) == 2
    assert wr.main(["run", "--delay", "-1"], ports=FakePorts(), cfg=c, out=lambda s: None) == 2
    assert wr.main(["bogus"], ports=FakePorts(), cfg=c) == 2


def test_default_ports_validate_placeholders_and_run_templates():
    seen = []

    def runner(argv):
        seen.append(argv)
        return SimpleNamespace(returncode=0, stdout=json.dumps([{"name": "a", "sid": "s-1", "context_pct": 50}]), stderr="")

    ports = wr.DefaultPorts(cfg(commands={"sessions": ["python3", "list.py", "--since", "{since}"],
                                          "open_tab": ["python3", "open.py", "{name}", "{sid}", "{path}"]}), run=runner)
    assert ports.sessions("2d") == [{"name": "a", "sid": "s-1", "ctx": 50}]
    assert seen[0] == ["python3", "list.py", "--since", "2d"]
    with pytest.raises(ValueError):
        ports.sessions("2d; rm")
    with pytest.raises(ValueError):
        ports.open_tab("a b", "s-1", "full")
    with pytest.raises(ValueError):
        ports.open_tab("a", "s-1", "bogus")
    assert ports.open_tab("a", "s-1", "handoff") is True
    with pytest.raises(wr.NotConfigured):
        ports.arrange()


def test_status_first_line_is_sanitized(tmp_path):
    d = tmp_path / "st"
    d.mkdir()
    (d / "s0.status").write_text("/p/start.md\x1b[31m\nsecond line\n")
    ports = wr.DefaultPorts(cfg(status_dir=str(d)))
    assert "\x1b" not in ports.status_first_line("s0") and ports.status_first_line("s0").startswith("/p/start.md")
    assert ports.status_first_line("../x") == "" and ports.status_first_line("nope") == ""
