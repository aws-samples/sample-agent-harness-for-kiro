# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/compact_gate.py: the fixed checklist before a compaction or a tab close.

Real git repos in temp dirs (local bare remotes), synthetic data only.

---
type: code
kind: test
purpose: Cover spec 50 cases 1 to 11 plus negatives (unknown is a fail, bad config, unreadable inputs)
status: active
pii: none
tags: [scope/tests, topic/compaction]
---
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import compact_gate as cg  # noqa: E402
from conftest import run_git  # noqa: E402

SID = "sess-1"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def git(cwd, *args):
    r = run_git([*args], cwd=cwd, capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def commit(repo, name, text="x", msg="c"):
    (repo / name).write_text(text)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LOG_DIR", str(tmp_path / "wlogs"))
    for k, v in GIT_ENV.items():
        monkeypatch.setenv(k, v)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "a.txt")
    for n in ("r1", "r2"):
        bare = tmp_path / f"{n}.git"
        git(tmp_path, "init", "-q", "--bare", str(bare))
        git(repo, "remote", "add", n, str(bare))
        git(repo, "push", "-q", n, "main")
    prompt = tmp_path / "prompt.md"
    note = repo / "docs.md"
    note.write_text("n")
    prompt.write_text(f"Resume the work. Read {note} then continue.\n")
    jobs = tmp_path / "jobs.jsonl"
    jobs.write_text(json.dumps({"event": "start", "job": "j1"}) + "\n" + json.dumps({"event": "end", "job": "j1"}) + "\n")
    turn = tmp_path / "turn.txt"
    turn.write_text("All done. Handoff written.\n")
    cfg = {"prompt_path_template": str(prompt), "job_log_template": str(jobs), "last_turn_template": str(turn),
           "push_gate": "old", "control_names": ["control"], "log_path": str(tmp_path / "gate.jsonl"),
           "repos": [str(repo)]}
    env = {"HARNESS_SESSION_ID": SID, "HARNESS_TAB_NAME": "worker"}
    return {"root": tmp_path, "repo": repo, "cfg": cfg, "env": env, "prompt": prompt, "jobs": jobs, "turn": turn,
            "note": note}


def run_check(w, **kw):
    return cg.check(w["root"], w["cfg"], w["env"], **kw)


def by(results):
    return {r["check"]: r for r in results}


# ---- 1
def test_1_all_good_exit_0(world):
    code, res = run_check(world)
    assert code == 0, res
    assert [r["check"] for r in res] == ["prompt", "dirty", "pushes", "jobs", "asks"]


# ---- 2, 3
def test_2_placeholder_fails(world):
    world["prompt"].write_text(f"Resume. TODO fill in details. Read {world['note']}\n")
    code, res = run_check(world)
    assert code == 1 and by(res)["prompt"]["status"] == "fail" and "TODO" in by(res)["prompt"]["reason"]


def test_3_missing_referenced_file_fails_naming_it(world):
    world["prompt"].write_text("Read docs/never-written.md first.\n")
    code, res = run_check(world)
    assert code == 1 and "docs/never-written.md" in by(res)["prompt"]["reason"]


def test_2b_missing_prompt_and_no_session_fail(world):
    world["prompt"].unlink()
    assert by(run_check(world)[1])["prompt"]["status"] == "fail"
    world["env"].pop("HARNESS_SESSION_ID")
    code, res = run_check(world)
    assert code in (1, 3) and by(res)["prompt"]["status"] == "fail" and by(res)["dirty"]["status"] == "fail"


# ---- 4
def test_4_ahead_of_one_remote_names_it(world):
    repo = world["repo"]
    commit(repo, "b.txt")
    git(repo, "push", "-q", "r1", "main")
    code, res = run_check(world)
    p = by(res)["pushes"]
    assert code == 1 and p["status"] == "fail" and "r2" in p["reason"] and "r1" not in p["reason"]


# ---- 5
def test_5_foreign_commit_accepted_own_still_fails(world):
    repo = world["repo"]
    world["cfg"]["push_gate"] = "enforce"
    foreign = commit(repo, "f.txt", msg="foreign work")
    code, res = run_check(world, accept_foreign=True)
    p = by(res)["pushes"]
    assert code == 0 and p["status"] == "pass" and foreign[:10] in p["detail"]["foreign"]
    # without the flag the same commit blocks
    assert run_check(world)[0] == 1
    # an own commit (session trailer) still blocks even with the flag
    commit(repo, "o.txt", msg=f"mine\n\nSession: {SID}")
    code, res = run_check(world, accept_foreign=True)
    assert code == 1 and by(res)["pushes"]["status"] == "fail"


def test_5b_commit_touching_only_recorded_paths_is_own(world):
    repo = world["repo"]
    world["cfg"]["push_gate"] = "enforce"
    commit(repo, "w.txt", msg="no trailer")
    import dirty_gate
    f = dirty_gate.writes_file(repo, SID)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"path": "w.txt"}) + "\n")
    facts = cg.collect(world["root"], world["cfg"], world["env"], accept_foreign=True)
    rows = [x for x in facts["pushes"] if x["state"] == "ahead"]
    assert rows and all(c["own"] for x in rows for c in x["unpushed"])
    code, res = run_check(world, accept_foreign=True)
    assert code == 1 and by(res)["pushes"]["status"] == "fail"


# ---- 6
def test_6_shadow_returns_strict_and_logs_both(world):
    repo = world["repo"]
    world["cfg"]["push_gate"] = "shadow"
    commit(repo, "f.txt", msg="foreign")
    code, res = run_check(world, accept_foreign=True)
    p = by(res)["pushes"]
    assert code == 1 and p["status"] == "fail"  # strict enforced
    assert p["detail"]["strict"] is False and p["detail"]["per_commit"] is True
    line = json.loads(Path(world["cfg"]["log_path"]).read_text().splitlines()[-1])
    assert line["pushes"]["strict"] is False and line["pushes"]["per_commit"] is True


def test_6b_unknown_push_gate_is_strict(world, tmp_path, monkeypatch):
    d = tmp_path / "cfgdir"
    d.mkdir()
    (d / "compact_gate.json").write_text(json.dumps({"push_gate": "yolo"}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    assert cg.config(tmp_path)["push_gate"] == "old"


# ---- 7
def test_7_unreadable_job_log_fails(world):
    world["jobs"].unlink()
    code, res = run_check(world)
    assert code == 1 and by(res)["jobs"]["status"] == "fail" and "running" in by(res)["jobs"]["reason"]
    world["jobs"].write_text("{broken\n")
    assert by(run_check(world)[1])["jobs"]["status"] == "fail"


def test_7b_running_job_fails(world):
    world["jobs"].write_text(json.dumps({"event": "start", "job": "j9"}) + "\n")
    r = by(run_check(world)[1])["jobs"]
    assert r["status"] == "fail" and "j9" in r["reason"]


# ---- 8
def test_8_last_turn_question_fails(world):
    world["turn"].write_text("I changed the file.\nShould I delete the old branch?\n")
    code, res = run_check(world)
    assert code == 1 and by(res)["asks"]["status"] == "fail"


def test_8b_missing_last_turn_fails(world):
    world["turn"].unlink()
    assert by(run_check(world)[1])["asks"]["status"] == "fail"


# ---- 9
def test_9_close_on_control_session_fails(world):
    world["env"]["HARNESS_TAB_NAME"] = "Control"
    code, res = run_check(world, close=True)
    assert code == 1 and by(res)["tab"]["status"] == "fail"


def test_9b_close_ok_unknown_and_not_checked_without_flag(world):
    assert by(run_check(world, close=True)[1])["tab"]["status"] == "pass"
    assert "tab" not in by(run_check(world)[1])
    world["env"].pop("HARNESS_TAB_NAME")
    assert by(run_check(world, close=True)[1])["tab"]["status"] == "fail"


# ---- 10
def test_10_ls_remote_timeout_exit_3(world):
    real = cg.argv_guard.run

    def run(argv, **kw):
        if "ls-remote" in argv:
            raise subprocess.TimeoutExpired(argv, 1)
        return real(argv, **kw)
    code, res = cg.check(world["root"], world["cfg"], world["env"], run=run)
    p = by(res)["pushes"]
    assert code == 3 and p["status"] == "fail" and "could not prove" in p["reason"]


def test_10b_detached_head_and_no_remote_are_unproven(world, tmp_path):
    lone = tmp_path / "lone"
    lone.mkdir()
    git(lone, "init", "-q", "-b", "main")
    commit(lone, "x")
    world["cfg"]["repos"] = [str(lone)]
    code, res = run_check(world)
    assert code == 3 and "could not prove" in by(res)["pushes"]["reason"]


# ---- 11
def good_facts():
    return {"session": "s", "close": False, "accept_foreign": False, "push_gate": "old", "control_names": ["control"],
            "prompt": {"path": "p", "text": "Resume the work.", "refs": [{"ref": "a/b.md", "exists": True}]},
            "dirty": {"rc": 0, "detail": ""},
            "pushes": [{"repo": "/r", "remote": "o", "state": "equal", "local": "a", "remote_head": "a"}],
            "jobs": {"readable": True, "running": []}, "asks": {"last_turn": "Done."}, "tab": {"name": "w"}}


def test_11_evaluate_is_pure_on_hand_built_facts(monkeypatch):
    monkeypatch.chdir("/")
    res = cg.evaluate(good_facts())
    assert [r["status"] for r in res] == ["pass"] * 5 and cg.exit_code(res) == 0
    f = good_facts()
    f["dirty"] = {"rc": 1, "detail": "x.py"}
    f["close"] = True
    f["tab"] = {"name": "control"}
    res = cg.evaluate(f)
    assert by(res)["dirty"]["status"] == "fail" and by(res)["tab"]["status"] == "fail" and cg.exit_code(res) == 1
    f = good_facts()
    f["dirty"] = {"rc": None, "detail": "boom"}
    assert cg.exit_code(cg.evaluate(f)) == 3


def test_11b_every_failure_line_has_an_action():
    f = good_facts()
    f.update(prompt={"error": "no prompt"}, dirty={"rc": 1}, jobs={"readable": False}, asks={"last_turn": None},
             pushes=[{"repo": "/r", "remote": "o", "state": "missing"}])
    for r in cg.evaluate(f):
        assert r["status"] == "fail" and r["action"], r


def test_cli_prints_a_line_per_check(world, capsys, monkeypatch):
    d = world["root"] / "cfgdir"
    d.mkdir()
    (d / "compact_gate.json").write_text(json.dumps(world["cfg"]))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    for k, v in world["env"].items():
        monkeypatch.setenv(k, v)
    assert cg.main(["check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["exit"] == 0
    assert cg.main(["check", "--bogus"]) == 3
