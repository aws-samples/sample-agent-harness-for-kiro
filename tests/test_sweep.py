# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/sweep.py and utils/host_metrics.py (week-close sweep, NOT EXECUTED, host grading).

Temp git repos and fake commands only; synthetic data; no network.

---
type: test
kind: unit
purpose: Test utils/sweep.py and utils/host_metrics.py: week-close sweep, NOT EXECUTED and host grading
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import host_metrics as hm  # noqa: E402
import sweep as sw  # noqa: E402
from conftest import run_python  # noqa: E402

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def git(path, *args):
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True, env={**os.environ, **GIT_ENV})


def make_repo(path: Path, commit=True) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "commit.gpgsign", "false")
    if commit:
        (path / "a.txt").write_text("one\n")
        git(path, "add", "a.txt")
        git(path, "commit", "-q", "-m", "first")
    return path


def with_remote(path: Path, bare: Path, name="origin") -> Path:
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True, capture_output=True)
    git(path, "remote", "add", name, str(bare))
    git(path, "push", "-q", name, "main")
    return bare


def pyscript(d: Path, name: str, body: str) -> Path:
    p = d / f"{name}.py"
    p.write_text(body + "\n")
    return p


def fake_exe(d: Path, name: str, body: str) -> Path:
    p = d / name
    p.write_text("#!/bin/sh\n" + body + "\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


# ---------- runner: NOT EXECUTED, never PASS ----------

def test_runner_missing_binary_is_status_missing_not_raise(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))      # no git on PATH
    r = sw._spawn(["git", "status"], 5)
    assert r.status == "missing" and not r.ok


def test_runner_refuses_a_program_it_has_no_branch_for():
    r = sw._spawn(["touch", "x"], 5)
    assert r.status == "refused" and not r.ok


def test_runner_timeout_is_status_timeout(tmp_path):
    r = sw._spawn(["python3", str(pyscript(tmp_path, "slow", "import time; time.sleep(5)"))], 1)
    assert r.status == "timeout" and not r.ok


def test_runner_closes_stdin(tmp_path):
    r = sw._spawn(["python3", str(pyscript(tmp_path, "readin", "import sys; sys.stdin.read(); print('done')"))], 5)
    assert r.ok and "done" in r.out  # would hang if stdin were inherited from an open pipe


def test_git_missing_gives_not_executed(tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "r")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    (tmp_path / "empty").mkdir()
    res = sw.one_repo(str(repo))
    assert res.result == sw.NE and res.result != sw.PASS


def test_git_timeout_gives_not_executed(tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "r")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    fake_exe(bin_, "git", "sleep 5")
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    res = sw.one_repo(str(repo), timeout=1)
    assert res.result == sw.NE and "timeout" in res.evidence


def test_not_a_repo_and_missing_dir_are_not_executed(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    assert sw.one_repo(str(plain)).result == sw.NE
    assert sw.one_repo(str(tmp_path / "nope")).result == sw.NE


def test_unexpected_exception_in_a_check_becomes_not_executed(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("kaboom")
    monkeypatch.setattr(sw, "one_repo", boom)
    cfg = sw.load_config(tmp_path / "none.json")
    out = sw.collect(cfg, {"repos"})
    assert out[0].result == sw.NE and "kaboom" in out[0].evidence


def test_nothing_to_check_is_not_executed_not_pass(tmp_path):
    cfg = sw.load_config(tmp_path / "none.json")
    cfg["repos"] = []
    out = sw.collect(cfg, {"repos"})
    assert [r.result for r in out] == [sw.NE]
    assert sw.exit_code(out) == 3


# ---------- exit codes 0, 1, 3 ----------

def R(result):
    return sw.Result("repos", "x", result)


def test_exit_codes():
    assert sw.exit_code([R(sw.PASS), R(sw.WARN)]) == 0
    assert sw.exit_code([R(sw.PASS), R(sw.FAIL), R(sw.NE)]) == 1  # FAIL wins over NOT EXECUTED
    assert sw.exit_code([R(sw.PASS), R(sw.NE)]) == 3
    assert sw.exit_code([]) == 0


def test_verdicts():
    assert sw.verdict([R(sw.PASS)]) == "CLOSED"
    assert sw.verdict([R(sw.WARN)]) == "CLOSED WITH WARNINGS"
    assert sw.verdict([R(sw.FAIL)]).startswith("NOT CLOSED")
    assert sw.verdict([R(sw.NE)]).startswith("UNKNOWN")


# ---------- repo checks on temp git repos ----------

def test_clean_repo_with_remote_passes(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "bare.git")
    res = sw.one_repo(str(repo))
    assert res.result == sw.PASS, res


def test_dirty_tracked_file_fails_and_names_it(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "bare.git")
    (repo / "a.txt").write_text("changed\n")
    res = sw.one_repo(str(repo))
    assert res.result == sw.FAIL and "a.txt" in res.evidence and res.action.startswith("git -C")


def test_unpushed_commit_fails(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "bare.git")
    (repo / "b.txt").write_text("two\n")
    git(repo, "add", "b.txt")
    git(repo, "commit", "-q", "-m", "second")
    res = sw.one_repo(str(repo))
    assert res.result == sw.FAIL and "1 on no remote" in res.evidence


def test_no_remote_warns_it_is_not_proven_backed_up(tmp_path):
    repo = make_repo(tmp_path / "r")
    res = sw.one_repo(str(repo))
    assert res.result == sw.WARN and "no remote" in res.evidence


def test_head_missing_from_second_remote_warns(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "one.git", "origin")
    subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "two.git")], check=True, capture_output=True)
    git(repo, "remote", "add", "backup", str(tmp_path / "two.git"))
    res = sw.one_repo(str(repo))
    assert res.result == sw.WARN and "backup" in res.evidence and "push backup" in res.action


def test_stash_and_untracked_counted(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "bare.git")
    (repo / "a.txt").write_text("edit\n")
    git(repo, "stash", "-q")
    (repo / "new.txt").write_text("x\n")
    res = sw.one_repo(str(repo))
    assert res.result == sw.WARN and "1 untracked" in res.evidence and "1 stashes" in res.evidence


def test_empty_repo_without_commits_is_warn_not_pass(tmp_path):
    repo = make_repo(tmp_path / "r", commit=False)
    assert sw.one_repo(str(repo)).result == sw.WARN


def test_repo_check_does_not_modify_the_repo(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "bare.git")
    (repo / "a.txt").write_text("edit\n")
    before = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout
    sw.one_repo(str(repo))
    after = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert before == after and (repo / "a.txt").read_text() == "edit\n"


# ---------- host metrics ----------

LIMITS = {"cpu_pct": [80, 95], "mem_pct": [80, 92], "swap_mb": [1024, 4096], "disk_pct": [85, 95],
          "load_per_core": [0.8, 1.5]}
GREEN = {"cpu_pct": 10, "mem_pct": 20, "swap_mb": 0, "disk_pct": 40, "load_per_core": 0.1}


def test_grade_at_the_limits():
    assert hm.grade(GREEN, LIMITS)["level"] == "green"
    assert hm.grade({**GREEN, "mem_pct": 79.9}, LIMITS)["level"] == "green"
    assert hm.grade({**GREEN, "mem_pct": 80}, LIMITS)["level"] == "amber"
    assert hm.grade({**GREEN, "mem_pct": 91.9}, LIMITS)["level"] == "amber"
    assert hm.grade({**GREEN, "mem_pct": 92}, LIMITS)["level"] == "red"
    assert hm.grade({**GREEN, "load_per_core": 1.5, "mem_pct": 85}, LIMITS)["level"] == "red"


def test_grade_unknown_is_never_green():
    g = hm.grade({**GREEN, "swap_mb": None}, LIMITS)
    assert g["level"] == "unknown" and g["unknown"] == ["swap_mb"]
    assert hm.grade({}, LIMITS)["level"] == "unknown"
    assert hm.grade({**GREEN, "cpu_pct": "high", "mem_pct": float("nan")}, LIMITS)["unknown"] == ["cpu_pct", "mem_pct"]
    # a red metric still wins over an unknown one
    assert hm.grade({**GREEN, "swap_mb": None, "disk_pct": 99}, LIMITS)["level"] == "red"


def test_merge_limits_validates():
    assert hm.merge_limits({"mem_pct": [50, 60]})["mem_pct"] == [50, 60]
    for bad in ({"mem_pct": [90, 80]}, {"mem_pct": [1]}, {"mem_pct": "x"}, {"mem_pct": [True, 5]}):
        with pytest.raises(ValueError):
            hm.merge_limits(bad)


LINUX_MEMINFO = "MemTotal: 1000000 kB\nMemAvailable: 250000 kB\nSwapTotal: 2048000 kB\nSwapFree: 1024000 kB\n"


def test_parse_meminfo_fixture():
    used, swap, total = hm.parse_meminfo(LINUX_MEMINFO)
    assert used == 75.0 and swap == 1000.0 and round(total, 3) == round(1000000 / 2**20, 3)
    assert hm.parse_meminfo("garbage") == (None, None, None)
    assert hm.parse_meminfo("MemTotal: 100 kB\n")[0] is None  # no MemAvailable: cannot compute


VM_STAT = ("Mach Virtual Memory Statistics: (page size of 4096 bytes)\nPages active: 100.\n"
           "Pages wired down: 50.\nPages occupied by compressor: 50.\n")


def test_parse_vm_stat_fixture():
    used, swap, total = hm.parse_vm_stat(VM_STAT, str(4096 * 400), "total = 2048.00M  used = 512.50M  free = 1535.50M")
    assert used == 50.0 and swap == 512.5 and round(total, 6) == round(4096 * 400 / 2**30, 6)
    assert hm.parse_vm_stat("", "", "") == (None, None, None)
    assert hm.parse_vm_stat(VM_STAT, str(4096 * 400), "weird")[1] is None


def test_probe_output_is_one_json_line_and_never_raises(capsys):
    assert hm.main([]) == 0
    line = capsys.readouterr().out.strip()
    assert "\n" not in line
    m = json.loads(line)
    for k in ("host", "cpu_pct", "mem_pct", "swap_mb", "disk_pct", "disk_vol", "load_per_core", "cores"):
        assert k in m
    assert hm.main(["--grade"]) == 0
    g = json.loads(capsys.readouterr().out.strip())["grade"]
    assert g["level"] in ("green", "amber", "red", "unknown")


def test_probe_survives_every_source_failing(monkeypatch):
    monkeypatch.setattr(hm, "_run", lambda *a: "")
    monkeypatch.setattr(hm.Path, "read_text", lambda self, *a, **k: (_ for _ in ()).throw(OSError("no")))
    monkeypatch.setattr(hm.os, "getloadavg", lambda: (_ for _ in ()).throw(OSError("no")))
    monkeypatch.setattr(hm.shutil, "disk_usage", lambda p: (_ for _ in ()).throw(OSError("no")))
    m = hm.probe()
    assert m["mem_pct"] is None and m["load1"] is None and m["disk_pct"] is None and m["cpu_pct"] is None
    assert hm.grade(m, LIMITS)["level"] == "unknown"


def fake_host(tmp_path, payload: str, rc=0) -> list[str]:
    return ["python3", str(pyscript(tmp_path, "fakehost", f"import sys; print({payload!r}); sys.exit({rc})"))]


def hc(monkeypatch, limits, timeout, cmd):
    monkeypatch.setattr(sw, "HOST_CMD", cmd)
    return sw.host_check(limits, timeout)


def test_host_check_grades_from_fixture_not_live(tmp_path, monkeypatch):
    ok = json.dumps(GREEN)
    assert hc(monkeypatch, {}, 5, fake_host(tmp_path, ok)).result == sw.PASS
    assert hc(monkeypatch, {}, 5, fake_host(tmp_path, json.dumps({**GREEN, "mem_pct": 85}))).result == sw.WARN
    res = hc(monkeypatch, {}, 5, fake_host(tmp_path, json.dumps({**GREEN, "disk_pct": 97})))
    assert res.result == sw.FAIL and "disk_pct" in res.evidence


def test_host_check_config_limits_apply(tmp_path, monkeypatch):
    cmd = fake_host(tmp_path, json.dumps({**GREEN, "mem_pct": 60}))
    assert hc(monkeypatch, {"mem_pct": [50, 70]}, 5, cmd).result == sw.WARN


def test_host_check_failures_are_not_executed(tmp_path, monkeypatch):
    assert hc(monkeypatch, {}, 5, ["python3", str(tmp_path / "missing.py")]).result == sw.NE
    assert hc(monkeypatch, {}, 5, fake_host(tmp_path, "not json")).result == sw.NE
    assert hc(monkeypatch, {}, 5, fake_host(tmp_path, "[1,2]")).result == sw.NE
    assert hc(monkeypatch, {}, 5, fake_host(tmp_path, json.dumps(GREEN), rc=2)).result == sw.NE
    assert hc(monkeypatch, {}, 5, fake_host(tmp_path, json.dumps({**GREEN, "swap_mb": None}))).result == sw.NE
    assert hc(monkeypatch, {"mem_pct": [9, 1]}, 5, fake_host(tmp_path, json.dumps(GREEN))).result == sw.NE
    slow = pyscript(tmp_path, "slowhost", "import time; time.sleep(5)")
    assert hc(monkeypatch, {}, 1, ["python3", str(slow)]).result == sw.NE


# ---------- table and CLI ----------

def test_table_has_numbered_first_column_and_never_runs_actions(tmp_path):
    results = [sw.Result("repos", "r1", sw.FAIL, "dirty", "git -C /x status -sb"),
               sw.Result("host", "pressure", sw.NE, "cannot read swap_mb")]
    out = sw.render(results)
    rows = out.splitlines()
    assert rows[0].split()[0] == "#"
    assert rows[1].split()[0] == "1" and rows[2].split()[0] == "2"
    assert "NOT EXECUTED" in out and "nothing was run" in out
    assert "1. git -C /x status -sb" in out
    assert "VERDICT: NOT CLOSED" in out


def cli(tmp_path, args, capsys):
    cfg = tmp_path / "cfg.json"
    if not cfg.exists():
        cfg.write_text(json.dumps({"repos": [], "apply": {}}))
    code = sw.main(["--config", str(cfg), *args])
    return code, capsys.readouterr()


def test_cli_exit_codes_with_real_temp_repos(tmp_path, capsys):
    clean = make_repo(tmp_path / "clean")
    with_remote(clean, tmp_path / "c.git")
    dirty = make_repo(tmp_path / "dirty")
    with_remote(dirty, tmp_path / "d.git")
    (dirty / "a.txt").write_text("edit\n")
    code, cap = cli(tmp_path, ["--only", "repos", "--repo", str(clean)], capsys)
    assert code == 0 and "VERDICT: CLOSED" in cap.out
    code, cap = cli(tmp_path, ["--only", "repos", "--repo", str(clean), "--repo", str(dirty)], capsys)
    assert code == 1
    code, cap = cli(tmp_path, ["--only", "repos", "--repo", str(clean), "--repo", str(tmp_path / "missing")], capsys)
    assert code == 3 and "UNKNOWN" in cap.out


def test_cli_json_matches_exit_code(tmp_path, capsys):
    code, cap = cli(tmp_path, ["--only", "repos", "--repo", str(tmp_path / "missing"), "--json"], capsys)
    j = json.loads(cap.out)
    assert code == 3 and j["exit"] == 3 and j["results"][0]["result"] == "NOT EXECUTED"


def test_bad_config_does_not_report_closed(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert sw.main(["--config", str(bad)]) == 3
    assert "config error" in capsys.readouterr().err
    bad.write_text(json.dumps({"apply": {"x": 5}}))
    assert sw.main(["--config", str(bad)]) == 3
    bad.write_text(json.dumps({"repos": "notalist"}))
    assert sw.main(["--config", str(bad)]) == 3


def test_shipped_config_is_valid_and_apply_is_empty():
    cfg = sw.load_config()
    assert cfg["apply"] == {} and cfg["repos"]
    assert hm.load_limits()  # shipped host_limits validate


# ---------- --apply ----------

class FakeTTY:
    buf: list = []

    def isatty(self):
        return True

    def write(self, s):
        FakeTTY.buf.append(s)
        return len(s)

    def flush(self):
        pass


def tty(monkeypatch, answers):
    monkeypatch.setattr(sys, "stdin", FakeTTY())
    monkeypatch.setattr(sys, "stdout", FakeTTY())
    for k in sw.HEADLESS_ENV:
        monkeypatch.delenv(k, raising=False)
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(it))


GOOD = "git -C /srv/some-repo push origin"


def record(monkeypatch):
    calls = []
    monkeypatch.setattr(sw, "run", lambda argv, timeout=30, cwd=None, apply=False: (calls.append((list(argv), apply)), sw.Run("ok"))[1])
    return calls


def test_apply_refuses_without_a_terminal(monkeypatch, capsys):
    calls = record(monkeypatch)
    assert sw.apply(["push"], {"apply": {"push": GOOD}}) == 2  # pytest stdin is not a tty
    assert not calls
    assert "interactive terminal" in capsys.readouterr().err


def test_apply_refuses_unlisted_id_and_empty_list(monkeypatch):
    calls = record(monkeypatch)
    tty(monkeypatch, ["yes"] * 3)
    cfg = {"apply": {"push": GOOD}}
    assert sw.apply(["rm-everything"], cfg) == 2
    assert sw.apply(["push", "other"], cfg) == 2  # one unlisted id refuses the whole call
    assert sw.apply([], cfg) == 2
    assert sw.apply(["push"], {"apply": {}}) == 2
    assert not calls


def test_apply_refuses_when_headless_env_set(monkeypatch):
    calls = record(monkeypatch)
    tty(monkeypatch, ["yes"])
    monkeypatch.setenv("CI", "1")
    assert sw.apply(["push"], {"apply": {"push": GOOD}}) == 2
    assert not calls


def test_apply_needs_typed_yes_per_action(monkeypatch):
    calls = record(monkeypatch)
    cfg = {"apply": {"one": GOOD, "two": "git -C /srv/some-repo status -sb"}}
    tty(monkeypatch, ["y", "yes"])  # "y" is not "yes"
    FakeTTY.buf.clear()
    assert sw.apply(["one", "two"], cfg) == 0
    assert calls == [(["git", "-C", "/srv/some-repo", "status", "-sb"], True)]
    out = "".join(FakeTTY.buf)
    assert "one: skipped" in out and "two: ok rc=0" in out


# ---------- the allowlist ----------

ALLOWED = [
    ["git", "-C", "/r", "status", "--porcelain"], ["git", "-C", "/r", "rev-parse", "--is-inside-work-tree"],
    ["git", "-C", "/r", "rev-parse", "--verify", "HEAD"], ["git", "-C", "/r", "branch", "--show-current"],
    ["git", "-C", "/r", "stash", "list"], ["git", "-C", "/r", "remote"],
    ["git", "-C", "/r", "log", "--branches", "--not", "--remotes", "--oneline"],
    ["git", "-C", "/r", "for-each-ref", "--contains", "HEAD", "--count=1", "refs/remotes/origin/"],
    ["uptime"], ["vm_stat"], ["sysctl", "-n", "hw.memsize"], ["tmux", "list-sessions"],
    ["ps", "-A", "-o", "pid,%cpu,%mem,comm"],
]
REFUSED = [
    ["touch", "/srv/x"], ["sh", "-c", "id"], ["env", "--", "git", "status"], ["git", "status"],
    ["git", "-C", "/r", "push", "origin"],                       # a write: only under --apply
    ["git", "-C", "/r", "status", "--porcelain", "--ignored"],   # same command, different shape
    ["git", "-C", "/r", "config", "core.hooksPath", "/x"], ["git", "-C", "-x", "status", "--porcelain"],
    ["git", "-C", "/r", "for-each-ref", "--contains", "HEAD", "--count=1", "refs/remotes/a b/"],
    ["git", "-C", "/r", "for-each-ref", "--contains", "HEAD", "--count=1", "refs/remotes/../x/"],
    ["sysctl", "-w", "kern.x=1"], ["ps", "aux"], ["tmux", "kill-server"], ["uptime", "-p"], [], "git status", [1],
]


@pytest.mark.parametrize("argv", ALLOWED)
def test_allowlist_accepts_the_shipped_shapes(argv):
    assert sw.refusal(argv) is None


@pytest.mark.parametrize("argv", REFUSED)
def test_allowlist_refuses_everything_else(argv):
    assert sw.refusal(argv)


def test_run_refuses_and_starts_nothing(tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    started = []
    monkeypatch.setattr(sw.subprocess, "run", lambda *a, **k: started.append(a))
    r = sw.run(["touch", str(marker)], 5)
    assert r.status == "refused" and not r.ok and "allowlist" in r.err and not started and not marker.exists()


def test_refused_command_in_a_check_is_not_executed_not_pass(tmp_path, monkeypatch):
    (tmp_path / "-dash").mkdir()         # a real directory whose name would be read by git as an option
    monkeypatch.chdir(tmp_path)
    res = sw.one_repo("-dash")
    assert res.result == sw.NE and "refused" in res.evidence


def test_push_is_allowed_only_for_apply_with_a_plain_remote_name():
    assert sw.refusal(["git", "-C", "/r", "push", "origin"], apply=True) is None
    assert sw.refusal(["git", "-C", "/r", "push", "--force", "origin"], apply=True)
    assert sw.refusal(["git", "-C", "/r", "push", "origin", "main"], apply=True)
    assert sw.refusal(["git", "-C", "/r", "push", "-f"], apply=True)


@pytest.mark.parametrize("cmd", ["touch {m}", "sh -c 'touch {m}'", "git -C /r push --force origin", "git -C /r push origin; rm -rf /", "git -C '/r"])
def test_apply_refuses_a_configured_command_that_is_not_on_the_allowlist(tmp_path, monkeypatch, capsys, cmd):
    calls = record(monkeypatch)
    asked = []
    tty(monkeypatch, ["yes"] * 3)
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "yes")
    cfg = {"apply": {"ok": GOOD, "bad": cmd.format(m=tmp_path / "ran")}}
    assert sw.apply(["ok", "bad"], cfg) == 2     # refused before the good one is asked or run
    assert not calls and not asked and not (tmp_path / "ran").exists()
    assert "refused: bad" in capsys.readouterr().err


def test_default_sweep_never_runs_actions(tmp_path, capsys):
    marker = tmp_path / "ran"
    repo = make_repo(tmp_path / "r")
    (repo / "a.txt").write_text("edit\n")
    cfgp = tmp_path / "c.json"
    cfgp.write_text(json.dumps({"repos": [str(repo)], "apply": {"touch": f"touch {marker}"}}))
    code = sw.main(["--config", str(cfgp), "--only", "repos"])
    out = capsys.readouterr().out
    assert code == 1 and "nothing was run" in out and not marker.exists()


def test_main_rejects_unknown_area(tmp_path):
    with pytest.raises(SystemExit):
        sw.main(["--only", "bogus"])


def test_script_runs_as_a_subprocess(tmp_path):
    repo = make_repo(tmp_path / "r")
    with_remote(repo, tmp_path / "b.git")
    p = run_python([str(KIT / "utils" / "sweep.py"), "--only", "repos", "--repo", str(repo)],
                       capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert p.returncode == 0 and "VERDICT: CLOSED" in p.stdout


def test_host_probes_run_only_the_four_exact_argvs(monkeypatch):
    started = []
    monkeypatch.setattr(hm.subprocess, "run", lambda argv, **kw: (started.append(argv), type("P", (), {"stdout": "x"})())[1])
    for ok in (("vm_stat",), ("sysctl", "-n", "hw.memsize"), ("sysctl", "-n", "vm.swapusage"), ("ps", "-A", "-o", "%cpu=")):
        assert hm._run(*ok) == "x"
    started.clear()
    for bad in (("sysctl", "-w", "kern.x=1"), ("ps", "aux"), ("vm_stat", "-c", "1"), ("sh", "-c", "id"), ()):
        assert hm._run(*bad) == ""
    assert not started
