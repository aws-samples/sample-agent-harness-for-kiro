# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/remote_run.py (a local stand-in for ssh and scp that records every call; synthetic data only).

---
type: code
kind: test
purpose: Cover strict-mode execution, quoting, retry rules, banner filtering, cleanup, empty input and timeout
status: active
pii: none
tags: [scope/tests, topic/remote]
---
"""
from __future__ import annotations

import io
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import remote_run as rr  # noqa: E402


class FakeHost:
    """Plays ssh and scp on this machine. 'Remote' files live under self.dir. Records every argv."""

    def __init__(self, tmp_path, login_shell=None, fail_scp=0, fail_stderr=""):
        self.dir = tmp_path / "remote"
        self.dir.mkdir(exist_ok=True)
        self.calls: list[list[str]] = []
        self.shell = login_shell or shutil.which("zsh") or shutil.which("sh")
        self.fail_scp, self.fail_stderr = fail_scp, fail_stderr
        self.scp_n = 0

    def _map(self, text: str) -> str:
        return text.replace("/rtmp/", str(self.dir) + "/")

    def spawn(self, argv, **kw):
        self.calls.append(list(argv))
        if argv[0] == "scp":
            self.scp_n += 1
            if self.scp_n <= self.fail_scp:
                return subprocess.Popen([sys.executable, "-c", f"import sys;sys.stderr.write({self.fail_stderr!r});sys.exit(255)"], **kw)
            dest = Path(self._map(argv[-1].split(":", 1)[1]))
            return subprocess.Popen(["cp", argv[-2], str(dest)], **kw)
        cmd = self._map(argv[-1])
        return subprocess.Popen([self.shell, "-c", cmd], **kw)

    def files(self):
        return sorted(p.name for p in self.dir.iterdir())


@pytest.fixture
def fh(tmp_path):
    return FakeHost(tmp_path)


def cfg(**kw):
    c = rr.config()
    c.update({"remote_tmp": "/rtmp", "retry_delay_s": 0})
    c.update(kw)
    return c


def run(fh, script, **kw):
    out, err = io.StringIO(), io.StringIO()
    code = rr.run_script(script, "test-host", kw.pop("cfg", cfg()), out=out.write, err=err.write,
                         spawn_fn=fh.spawn, sleep=lambda s: None, **kw)
    return code, out.getvalue(), err.getvalue()


# 1
def test_errexit_stops_script(fh):
    code, out, _ = run(fh, "echo a; false; echo b")
    assert code == 1 and out == "a\n"


# 2
def test_dollar_var_and_redirect_behave_like_bash_on_other_login_shell(fh, tmp_path):
    target = tmp_path / "remote" / "result.txt"
    script = f'X="a b  c"\nfor w in $X; do echo "[$w]"; done > {target}\nset -- $X\necho $#\n'
    code, out, _ = run(fh, script)
    assert code == 0
    assert out == "3\n" or out.strip() == "3"
    assert target.read_text().splitlines() == ["[a]", "[b]", "[c]"]  # word-split as bash does, not as zsh does


# 3
def test_quotes_and_heredoc_run_unchanged(fh):
    script = "cat <<'EOT'\nit's \"fine\" $HOME `x`\nEOT\necho 'single'\n"
    code, out, _ = run(fh, script)
    assert code == 0
    assert out == "it's \"fine\" $HOME `x`\nsingle\n"


# 4
def test_failure_after_output_keeps_output_and_code(fh):
    code, out, err = run(fh, "echo before\necho oops >&2\nexit 7\n")
    assert code == 7 and out == "before\n" and "oops" in err


# 5
def test_retry_only_with_pattern_on_255(fh):
    c = cfg(retry_patterns=["Permission denied (publickey)"])
    f1 = FakeHost(fh.dir.parent, fail_scp=1, fail_stderr="Permission denied (publickey)\n")
    f1.dir = fh.dir
    code, out, _ = run(f1, "echo ok", cfg=c)
    assert code == 0 and out == "ok\n"
    assert sum(1 for a in f1.calls if a[0] == "scp") == 2
    f2 = FakeHost(fh.dir.parent, fail_scp=5, fail_stderr="Connection refused\n")
    f2.dir = fh.dir
    code, _, _ = run(f2, "echo ok", cfg=c)
    assert code == 255 and sum(1 for a in f2.calls if a[0] == "scp") == 1


def test_only_one_retry_even_when_pattern_keeps_matching(fh):
    c = cfg(retry_patterns=["flaky"])
    f = FakeHost(fh.dir.parent, fail_scp=9, fail_stderr="flaky\n")
    f.dir = fh.dir
    assert run(f, "echo x", cfg=c)[0] == 255
    assert sum(1 for a in f.calls if a[0] == "scp") == 2


def test_script_that_ran_and_failed_is_never_rerun(fh):
    c = cfg(retry_patterns=["boom"])
    code, _, _ = run(fh, "echo boom >&2\nexit 255\n", cfg=c)
    assert code == 255
    assert sum(1 for a in fh.calls if a[0] == "scp") == 1
    assert sum(1 for a in fh.calls if a[0] == "ssh" and "bash -euo" in a[-1]) == 1


# 6
def test_no_retry_flag_honoured(fh):
    c = cfg(retry_patterns=["flaky"])
    f = FakeHost(fh.dir.parent, fail_scp=1, fail_stderr="flaky\n")
    f.dir = fh.dir
    assert run(f, "echo x", cfg=c, retry=False)[0] == 255
    assert sum(1 for a in f.calls if a[0] == "scp") == 1


# 7
def test_banner_lines_dropped(fh):
    c = cfg(banner_patterns=["post-quantum"])
    code, out, err = run(fh, "echo '** post-quantum notice **'\necho keep\necho 'post-quantum err' >&2\n", cfg=c)
    assert out == "keep\n" and "post-quantum" not in err


# 8
def test_remote_file_gone_after_success_and_failure(fh):
    run(fh, "echo ok")
    assert fh.files() == []
    run(fh, "exit 3")
    assert fh.files() == []


# 9
def test_empty_stdin_exit_2(fh, monkeypatch):
    assert rr.main(["--host", "h"], stdin=io.StringIO("  \n"), spawn_fn=fh.spawn) == 2
    assert fh.calls == []


# 10
def test_timeout_exit_124_and_file_removed(fh):
    code, _, _ = run(fh, "sleep 30", timeout=0.5)
    assert code == 124 and fh.files() == []


# extras
def test_no_script_text_in_any_command_line(fh):
    marker = "UNIQUE-MARKER-TEXT"
    run(fh, f"echo {marker}\n")
    assert fh.calls and all(marker not in " ".join(a) for a in fh.calls)


def test_remote_path_is_random_and_fixed_shape(fh):
    run(fh, "true")
    run(fh, "true")
    paths = [a[-1].split(":", 1)[1] for a in fh.calls if a[0] == "scp"]
    assert len(set(paths)) == 2 and all(rr.RID_RE.match(p.rsplit("/", 1)[1]) for p in paths)


def test_bad_host_rejected(fh):
    for bad in ("-oProxyCommand=x", "a b", "h;rm", "h:x"):
        assert rr.main(["--host", bad], stdin=io.StringIO("echo hi"), spawn_fn=fh.spawn) == 2
    assert fh.calls == []


def test_spawn_refuses_other_shapes():
    with pytest.raises(PermissionError):
        rr.spawn(["rm", "-rf", "x"])
    with pytest.raises(PermissionError):
        rr.spawn(["ssh", "-o", "ProxyCommand=evil", "-o", "ConnectTimeout=5", "h", "cmd"])
    with pytest.raises(PermissionError):
        rr.spawn(["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-q", "f", "h:/etc/passwd"])


def test_file_argument_and_missing_file(fh, tmp_path):
    f = tmp_path / "s.sh"
    f.write_text("echo from-file\n")
    out = io.StringIO()
    assert rr.main(["--host", "h", "-f", str(f)], spawn_fn=fh.spawn, out=out.write) == 0
    assert out.getvalue() == "from-file\n"
    assert rr.main(["--host", "h", "-f", str(tmp_path / "nope.sh")], spawn_fn=fh.spawn) == 2


def test_local_temp_file_removed_and_mode_0600(fh, monkeypatch):
    seen = []
    orig = fh.spawn

    def spy(argv, **kw):
        if argv[0] == "scp":
            seen.append(Path(argv[-2]))
            assert oct(Path(argv[-2]).stat().st_mode & 0o777) == "0o600"
        return orig(argv, **kw)

    run_args = dict(spawn_fn=spy)
    out = io.StringIO()
    rr.run_script("true", "test-host", cfg(), out=out.write, err=out.write, **run_args)
    assert seen and not seen[0].exists()


def test_bad_timeout_exit_2(fh):
    assert rr.main(["--host", "h", "--timeout", "0"], stdin=io.StringIO("true"), spawn_fn=fh.spawn) == 2
