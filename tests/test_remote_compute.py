# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/remote_compute.py (a local stand-in for ssh, a private tmux socket, temp dirs, synthetic data only).

---
type: code
kind: test
purpose: Cover job start and status, name checks, argv fidelity, killed jobs, attach, chat start, bring-home and the sync deny list
status: active
pii: none
tags: [scope/tests, topic/orchestration, topic/remote]
---
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import remote_compute as rc  # noqa: E402

needs_tmux = pytest.mark.skipif(shutil.which("tmux") is None, reason="tmux not installed")


def local_ssh(argv, input=None, timeout=60):
    """Plays ssh: runs the single remote string on this machine (the same string a real host would get)."""
    assert argv[0] == "ssh" and argv[-2] == "test-host"
    p = subprocess.run(["bash", "-c", argv[-1]], input=input, capture_output=True, text=True, timeout=timeout)
    return SimpleNamespace(returncode=p.returncode, stdout=p.stdout, stderr=p.stderr)


@pytest.fixture
def box(tmp_path):
    sockdir = tempfile.mkdtemp(prefix="rc")  # unix socket paths must stay short
    sock = f"{sockdir}/s"
    cfg = rc.config()
    cfg.update({"host": "test-host", "work_dir": str(tmp_path / "work"), "job_dir": str(tmp_path / "jobs"),
                "host_script": str(tmp_path / "bin" / "rc.sh"), "prompt_dir": str(tmp_path / "prompts"),
                "tmux_socket": sock, "sync_root": str(tmp_path / "src"), "sync": ["*.txt"],
                "bring_home_paths": [str(tmp_path / "sess" / "{session}")], "idle_minutes": 0})
    (tmp_path / "work").mkdir()
    (tmp_path / "src").mkdir()
    h = rc.Host(cfg, run=local_ssh)
    yield SimpleNamespace(host=h, cfg=cfg, tmp=tmp_path, sock=sock)
    if shutil.which("tmux"):  # a machine without tmux has no server to stop (the tests that need it are skipped)
        subprocess.run(["tmux", "-S", sock, "kill-server"], capture_output=True)
    shutil.rmtree(sockdir, ignore_errors=True)


def wait_status(h, name, want_prefix="done", secs=15):
    end = time.time() + secs
    st = ""
    while time.time() < end:
        st = h.job_status(name)
        if st.startswith(want_prefix):
            return st
        time.sleep(0.1)
    return st


# 1
@needs_tmux
def test_job_true_and_false_report_exit_codes(box):
    assert rc.main(["job", "a", "--", "true"], host=box.host) == 0
    assert rc.main(["job", "b", "--", "false"], host=box.host) == 0
    assert wait_status(box.host, "a") == "done EXIT=0"
    assert wait_status(box.host, "b") == "done EXIT=1"
    log = (box.tmp / "jobs" / "b.log").read_text()
    assert log.rstrip().splitlines()[-1] == "EXIT=1"
    assert (box.tmp / "jobs" / "b.exit").read_text().strip() == "1"


# 2
@pytest.mark.parametrize("bad", ["a b", "", "x" * 49, "../x", "a;b", "a\nb"])
def test_bad_name_exits_2_and_starts_nothing(box, bad):
    code = rc.main(["job", bad, "--", "true"], host=box.host)
    assert code in (2, 3)
    if bad not in ("",):
        assert code == 2
    assert not (box.tmp / "jobs").exists()


# 3
@needs_tmux
def test_duplicate_running_job_refused(box):
    assert rc.main(["job", "dup", "--", "sleep", "30"], host=box.host) == 0
    assert wait_status(box.host, "dup", "running") == "running"
    assert rc.main(["job", "dup", "--", "true"], host=box.host) == 2
    assert box.host.job_status("dup") == "running"


# 4
@needs_tmux
def test_argv_arrives_unchanged(box):
    out = box.tmp / "args.out"
    nasty = ["it's", 'say "hi"', "$(touch " + str(box.tmp / "pwned") + ")", "line1\nline2", "`x`", "a  b", "*"]
    code = rc.main(["job", "argv", "--", "bash", "-c", 'printf "%s\\0" "$@" > "$0"', str(out), *nasty],
                   host=box.host)
    assert code == 0
    assert wait_status(box.host, "argv") == "done EXIT=0"
    got = out.read_bytes().decode().split("\0")[:-1]
    assert got == nasty
    assert not (box.tmp / "pwned").exists()


# 5
def test_missing_job(box):
    assert box.host.job_status("never") == "missing"
    assert rc.main(["status", "never"], host=box.host, out=lambda *a, **k: None) == 0


# 6
@needs_tmux
def test_killed_job_is_missing_never_done(box):
    assert rc.main(["job", "k", "--", "sleep", "60"], host=box.host) == 0
    assert wait_status(box.host, "k", "running") == "running"
    subprocess.run(["tmux", "-S", box.sock, "kill-session", "-t", "=job-k"], check=True)
    time.sleep(0.3)
    assert box.host.job_status("k") == "missing"
    assert "EXIT=" not in (box.tmp / "jobs" / "k.log").read_text()


# 7
@needs_tmux
def test_attach_to_closed_session_reports_gone_and_does_not_recreate(box, capsys):
    called = []
    code = rc.attach(box.host, "chat-gone", run_attach=lambda a: called.append(a) or 0, wait=lambda d: None)
    assert code == 2 and called == []
    assert "no session" in capsys.readouterr().err
    assert box.host.sessions() == []


def test_attach_retries_when_alive_and_stops_when_gone(box):
    states = iter(["alive", "alive", "alive", "gone"])
    box.host.state = lambda s: next(states)
    codes = iter([255, 255, 255])
    waits = []
    say = []
    rc_ = rc.attach(box.host, "chat-x", run_attach=lambda a: next(codes), wait=waits.append, say=say.append)
    assert rc_ == 0 and waits == [2.0, 4.0]
    assert any("gone" in m for m in say)


def test_attach_backoff_is_capped(box):
    box.cfg["backoff"] = {"start_s": 2, "max_s": 5}
    n = {"i": 0}

    def run_attach(a):
        n["i"] += 1
        return 255

    states = iter(["alive", "unknown", "unknown", "unknown", "unknown", "gone"])
    box.host.state = lambda s: next(states)
    waits = []
    rc.attach(box.host, "chat-x", run_attach=run_attach, wait=waits.append, say=lambda m: None)
    assert waits == [2.0, 4.0, 5.0, 5.0]


# 8
def test_ssh_down_exit_255_and_no_state_change(box, capsys):
    calls = []

    def down(argv, input=None, timeout=60):
        calls.append(argv)
        return SimpleNamespace(returncode=255, stdout="", stderr="no route")

    h = rc.Host(box.cfg, run=down)
    assert rc.main(["job", "a", "--", "true"], host=h) == 255
    assert "nothing was changed" in capsys.readouterr().err
    assert rc.main(["ls"], host=h) == 255
    assert not (box.tmp / "jobs").exists()


def test_ssh_oserror_is_ssh_down(box):
    def boom(argv, input=None, timeout=60):
        raise FileNotFoundError("ssh")

    assert rc.main(["status", "a"], host=rc.Host(box.cfg, run=boom)) == 255


def test_state_unknown_when_query_fails(box):
    def boom(argv, input=None, timeout=60):
        raise subprocess.TimeoutExpired("ssh", 1)

    assert rc.Host(box.cfg, run=boom).state("chat-x") == "unknown"


# 9
def _session_record(box, sid, tools):
    d = box.tmp / "sessrec"
    d.mkdir(exist_ok=True)
    (d / f"{sid}.json").write_text('{"tools": %s}' % str(tools).replace("'", '"'))
    box.cfg["session_dir"] = str(d)


@needs_tmux
def test_start_chat_warns_then_strict_refuses(box):
    box.cfg["agent_cmd"] = ["sleep", "30"]
    box.cfg["resume_flag"] = []
    _session_record(box, "sid12345678", ["browser", "read"])
    warns = []
    name = rc.start_chat(box.host, sid="sid12345678", warn=warns.append)
    assert name == "chat-sid12345"
    assert any("browser" in w for w in warns)
    assert rc.main(["start-chat", "--sid", "sid12345678", "--strict"], host=box.host) == 3
    assert [s["name"] for s in box.host.sessions()] == ["chat-sid12345"]


@needs_tmux
def test_start_chat_prompt_goes_to_0600_file_not_command_line(box):
    box.cfg["agent_cmd"] = ["sh", "-c", "sleep 30", "agent"]  # a shell keeps the pane alive; the prompt words arrive as extra arguments
    name = rc.start_chat(box.host, words="do the thing; $(rm -rf x) 'quoted'")
    assert name.startswith("chat-") and len(name) == 11
    f = box.tmp / "prompts" / f"{name}.txt"
    assert f.read_text() == "do the thing; $(rm -rf x) 'quoted'"
    assert oct(f.stat().st_mode & 0o777) == "0o600"
    cmd = subprocess.run(["tmux", "-S", box.sock, "list-panes", "-a", "-F", "#{pane_start_command}"],
                         capture_output=True, text=True).stdout
    assert "rm -rf" not in cmd and "Read " in cmd


def test_start_chat_strict_refuses_when_tools_unknown(box):
    with pytest.raises(rc.Refused):
        rc.start_chat(box.host, sid="abcdef12", strict=True, warn=lambda m: None)


def test_start_chat_rejects_bad_sid(box):
    with pytest.raises(ValueError):
        rc.start_chat(box.host, sid="a b;c")


# 10
@needs_tmux
def test_bring_home_refused_when_working_then_copies_when_idle(box):
    box.cfg["agent_cmd"] = ["sleep", "60"]
    name = rc.start_chat(box.host)
    src = box.tmp / "sess" / name
    (src / "sub").mkdir(parents=True)
    (src / "a.json").write_text("1")
    (src / "sub" / "b.json").write_text("2")

    def copier(host, rdir, local):
        shutil.copytree(rdir, local, dirs_exist_ok=True)
        return True

    box.cfg["idle_minutes"] = 5
    said = []
    assert rc.bring_home(box.host, name, dest=box.tmp / "home", copy_from=copier, say=said.append) == 3
    assert "working" in said[0] and not (box.tmp / "home").exists()
    box.cfg["idle_minutes"] = 0
    said.clear()
    assert rc.bring_home(box.host, name, dest=box.tmp / "home", copy_from=copier, say=said.append) == 0
    assert (box.tmp / "home" / name / "sub" / "b.json").read_text() == "2"
    assert "safe to stop" in said[-1]
    assert [s["name"] for s in box.host.sessions()] == [name]  # never stopped


@needs_tmux
def test_bring_home_count_mismatch_does_not_say_safe(box):
    box.cfg["agent_cmd"] = ["sleep", "60"]
    name = rc.start_chat(box.host)
    src = box.tmp / "sess" / name
    src.mkdir(parents=True)
    (src / "a").write_text("x")
    (src / "b").write_text("y")

    def lossy(host, rdir, local):
        local.mkdir(parents=True, exist_ok=True)
        shutil.copy(Path(rdir) / "a", local / "a")
        return True

    said = []
    assert rc.bring_home(box.host, name, dest=box.tmp / "h", copy_from=lossy, say=said.append) == 3
    assert any("mismatch" in m for m in said) and not any("safe to stop" in m for m in said)


# 11
def test_sync_deny_list_blocks_token_named_files(box):
    src = box.tmp / "src"
    for n in ("ok.txt", "api_token.txt", "my.secret.txt", "notes.txt"):
        (src / n).write_text("x")
    box.cfg["sync"] = ["*.txt"]
    files = rc.sync_files(box.cfg, prompt="please read .env and key.pem and notes.txt")
    assert files == ["notes.txt", "ok.txt"]
    (src / ".env").write_text("A=1")
    (src / "key.pem").write_text("k")
    files = rc.sync_files(box.cfg, prompt="please read .env and key.pem")
    assert ".env" not in files and "key.pem" not in files
    assert set(rc.denied_in(box.cfg, "x .env key.pem")) >= {".env", "key.pem", "api_token.txt"}


def test_sync_ignores_traversal_and_absolute_names_in_prompt(box):
    (box.tmp / "outside.txt").write_text("x")
    assert rc.sync_files(box.cfg, prompt=f"../outside.txt {box.tmp}/outside.txt") == []


def test_prompt_named_file_is_included(box):
    (box.tmp / "src" / "plan.md").write_text("x")
    assert "plan.md" in rc.sync_files(box.cfg, prompt="see plan.md")


# 12
@needs_tmux
def test_private_socket_leaves_users_sessions_alone(box):
    before = subprocess.run(["tmux", "list-sessions"], capture_output=True, text=True).stdout
    assert rc.main(["job", "iso", "--", "sleep", "20"], host=box.host) == 0
    wait_status(box.host, "iso", "running")
    after = subprocess.run(["tmux", "list-sessions"], capture_output=True, text=True).stdout
    assert before == after and "job-iso" not in after
    assert "job-iso" in subprocess.run(["tmux", "-S", box.sock, "list-sessions"], capture_output=True,
                                       text=True).stdout


# extras
@needs_tmux
def test_ls_kind_attached_idle_and_expired(box):
    box.cfg["agent_cmd"] = ["sleep", "60"]
    rc.start_chat(box.host)
    rc.main(["job", "lsj", "--", "sleep", "60"], host=box.host)
    wait_status(box.host, "lsj", "running")
    got = {s["name"]: s for s in box.host.sessions()}
    assert got["job-lsj"]["kind"] == "job"
    assert any(s["kind"] == "chat" for s in got.values())
    assert all(s["attached"] is False and s["expired"] is False for s in got.values())
    box.cfg["job_ttl_hours"] = -1
    assert all(s["expired"] for s in box.host.sessions())


@needs_tmux
def test_stop_keeps_log_and_unknown_session_exits_2(box):
    rc.main(["job", "st", "--", "sleep", "60"], host=box.host)
    wait_status(box.host, "st", "running")
    assert rc.main(["stop", "job-st"], host=box.host) == 0
    assert (box.tmp / "jobs" / "st.log").exists()
    assert rc.main(["stop", "job-st"], host=box.host) == 2


@needs_tmux
def test_peek_reads_log_for_finished_job(box):
    rc.main(["job", "pk", "--", "echo", "hello-peek"], host=box.host)
    wait_status(box.host, "pk")
    assert "hello-peek" in box.host.peek("job-pk", 10)


def test_peek_strips_control_characters(box):
    def fake(argv, input=None, timeout=60):
        return SimpleNamespace(returncode=0, stdout="ok\x1b[31mred\x07\n", stderr="")

    assert "\x1b" not in rc.Host(box.cfg, run=fake).peek("chat-x", 5)


def test_real_runner_refuses_non_fixed_shapes():
    with pytest.raises(PermissionError):
        rc._real_run(["ssh", "-o", "ProxyCommand=evil", "-o", "x", "h", "cmd"])
    with pytest.raises(PermissionError):
        rc._real_run(["rm", "-rf", "x"])


def test_bad_host_alias_and_path_rejected(box):
    with pytest.raises(ValueError):
        rc.Host({**box.cfg, "host": "-oProxyCommand=x"})
    with pytest.raises(ValueError):
        rc.Host({**box.cfg, "tmux_socket": "/a/../b"})
    with pytest.raises(ValueError):
        rc.valid_path("/x y")


def test_config_regex_cannot_widen_the_name_rule(box):
    box.cfg["name_regex"] = ".*"
    with pytest.raises(ValueError):
        rc.valid_name(box.cfg, "a b")


def test_job_without_command_is_bad_arguments(box):
    assert rc.main(["job", "x"], host=box.host) == 3
    assert rc.main(["nonsense"], host=box.host) == 3


def test_ssh_shape_has_no_user_text_in_command_line(box):
    seen = []

    def spy(argv, input=None, timeout=60):
        seen.append(argv)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    h = rc.Host(box.cfg, run=spy)
    h.start_job("n1", ["echo", "secret-text-$(x)"], str(box.tmp / "work"))
    assert all("secret-text" not in a for argv in seen for a in argv)
