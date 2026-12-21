# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/confirm.py (temp dirs, injected clock and runner, synthetic data only).

---
type: code
kind: test
purpose: Cover risk classes, row-bound plans, the typed phrase, tries, expiry, double-click guard and the audit log
status: active
pii: none
tags: [scope/tests, topic/safety, topic/confirm]
---
"""
from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import confirm  # noqa: E402


class Clock:
    def __init__(self):
        self.ms = 1_000_000

    def __call__(self):
        return self.ms


@pytest.fixture()
def env(tmp_path):
    cfg = confirm.config()
    clock = Clock()
    plans = confirm.Plans(tmp_path / "plans", cfg, clock)
    ran = []

    def run(argv):
        ran.append(argv)
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    return plans, clock, ran, run, tmp_path


def row(kind="task", title="tidy docs", id_="L0101-001"):
    return {"id": id_, "kind": kind, "title": title}


def go(env, plan, phrase="", row_now=None, advance=1000):
    plans, clock, ran, run, tmp = env
    clock.ms += advance
    return confirm.go(plans, plan["id"], phrase, load_row=lambda p: row_now if row_now is not None else plans_row[p["id"]], run=run)


plans_row: dict = {}


def issue(env, r, verb="ledger.done"):
    plan = env[0].issue(verb, r)
    plans_row[plan["id"]] = r
    return plan


def test_done_on_task_is_r1_and_needs_no_phrase(env):
    p = issue(env, row("task"))
    assert p["risk"] == "R1"
    assert go(env, p)[0] == 0
    assert env[2] and "L0101-001" in env[2][0]


def test_done_on_decision_is_r2_and_refused_without_phrase(env):
    p = issue(env, row("decision"))
    assert p["risk"] == "R2"
    code, msg = go(env, p)
    assert code == 2 and env[2] == []
    assert "confirm ledger.done" not in msg  # the phrase is never echoed back on failure


def test_unknown_kind_is_r2(env):
    assert confirm.risk_of("ledger.done", row("xyz"), env[0].cfg) == "R2"
    assert confirm.risk_of("ledger.done", {"id": "a"}, env[0].cfg) == "R2"


def test_row_edited_between_plan_and_go_is_refused(env):
    p = issue(env, row("task"))
    code, msg = go(env, p, row_now=row("task", title="something else entirely"))
    assert code == 2 and "changed" in msg and env[2] == []
    assert go(env, p)[0] == 4  # voided, not reusable


def test_wrong_phrase_three_times_drops_plan_fourth_is_exit_4(env):
    p = issue(env, row("decision"))
    assert go(env, p, "nope")[0] == 2
    assert go(env, p, "still nope")[0] == 2
    code, msg = go(env, p, "no")
    assert code == 2 and "dropped" in msg
    assert go(env, p, "confirm ledger.done L0101-001")[0] == 4
    assert env[2] == []


def test_correct_phrase_runs_once_second_go_exit_4(env):
    p = issue(env, row("decision"))
    ph = f"confirm ledger.done {p['row_id']}"
    assert go(env, p, ph)[0] == 0
    assert go(env, p, ph)[0] == 4
    assert len(env[2]) == 1


def test_phrase_is_exact(env):
    p = issue(env, row("decision"))
    for bad in ("Confirm ledger.done L0101-001", "confirm ledger.done L0101-001 ", " confirm ledger.done L0101-001"):
        assert go(env, p, bad)[0] in (2, 4)
    assert env[2] == []


def test_expired_plan_exit_4(env):
    p = issue(env, row("task"))
    assert go(env, p, advance=301_000)[0] == 4 and env[2] == []


def test_two_gos_100ms_apart_second_ignored(env):
    p = issue(env, row("task"))
    assert go(env, p, advance=1000)[0] == 0
    code, msg = go(env, p, advance=100)
    assert code == 2 and "ignored" in msg and len(env[2]) == 1


def test_verb_not_in_config_refused(env):
    with pytest.raises(ValueError):
        env[0].issue("shell.run", row())


def test_keyword_raises_risk_on_a_task_row(env):
    assert confirm.risk_of("ledger.done", row("task", "delete the old backups"), env[0].cfg) == "R2"
    assert confirm.risk_of("ledger.done", row("task", "send the email to the team"), env[0].cfg) == "R3"
    # keywords never lower a risk
    assert confirm.risk_of("ledger.done", row("decision", "tidy docs"), env[0].cfg) == "R2"


def test_audit_log_has_lines_and_never_the_phrase(env):
    plans, clock, ran, run, tmp = env
    p = issue(env, row("decision"))
    go(env, p, "secret-wrong-phrase")
    go(env, p, f"confirm ledger.done {p['row_id']}")
    raw = (tmp / "plans" / "audit.jsonl").read_text()
    events = [json.loads(x)["event"] for x in raw.splitlines()]
    assert "plan" in events and "strike" in events and "consume" in events and "run" in events
    assert "secret-wrong-phrase" not in raw


def test_plan_files_are_private_with_16_hex_ids(env):
    p = issue(env, row("task"))
    assert len(p["id"]) == 16 and int(p["id"], 16) >= 0
    f = env[4] / "plans" / f"{p['id']}.json"
    assert stat.S_IMODE(f.stat().st_mode) == 0o600 and stat.S_IMODE(f.parent.stat().st_mode) == 0o700


def test_argv_substitutes_only_validated_ids(env):
    with pytest.raises(ValueError):
        env[0].issue("ledger.done", {"id": "x; rm -rf /", "kind": "task"})


def test_cli_plan_and_go_round_trip(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CONFIRM_DIR", str(tmp_path / "p"))
    cfgd = tmp_path / "cfg"
    cfgd.mkdir()
    marker = tmp_path / "ran.txt"
    (cfgd / "confirm.json").write_text(json.dumps({"verbs": {"demo.mark": {
        "risk_base": "R2", "effect": "Writes a marker.", "argv_template": ["python3", "-c", "import sys, pathlib; pathlib.Path(sys.argv[1]).touch()", str(marker) + ".{id}"]}},
        "min_gap_ms": 0}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(cfgd))
    rf = tmp_path / "row.json"
    rf.write_text(json.dumps({"id": "abc-1", "title": "x"}))
    assert confirm.main(["plan", "--verb", "demo.mark", "--row-json", str(rf)]) == 0
    out = capsys.readouterr().out
    pid = out.split()[1]
    assert "type exactly: confirm demo.mark abc-1" in out
    assert confirm.main(["go", "--plan", pid]) == 2
    assert confirm.main(["go", "--plan", pid, "--phrase", "confirm demo.mark abc-1"]) == 0
    assert (tmp_path / "ran.txt.abc-1").exists()
    assert confirm.main(["go", "--plan", pid, "--phrase", "confirm demo.mark abc-1"]) == 4


def test_cli_bad_args_and_unknown_verb(tmp_path, monkeypatch):
    monkeypatch.setenv("CONFIRM_DIR", str(tmp_path / "p"))
    assert confirm.main(["go"]) == 3
    rf = tmp_path / "r.json"
    rf.write_text(json.dumps({"id": "a"}))
    assert confirm.main(["plan", "--verb", "nope", "--row-json", str(rf)]) == 2
    assert confirm.main(["go", "--plan", "zzzz"]) == 4


def test_two_concurrent_go_calls_run_the_verb_once(env):
    import threading
    plans, clock, ran, run, tmp = env
    p = issue(env, row("task"))
    clock.ms += 1000
    gate = threading.Barrier(2)
    slow_ran = []

    def slow_run(argv):
        slow_ran.append(argv)
        import time
        time.sleep(0.3)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    res = []

    def worker():
        gate.wait()
        res.append(confirm.go(plans, p["id"], load_row=lambda pl: plans_row[pl["id"]], run=slow_run)[0])

    ts = [threading.Thread(target=worker) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(slow_ran) == 1 and sorted(res)[0] == 0 and 0 in res


def test_two_processes_go_runs_verb_once(tmp_path):
    import subprocess
    cfg = {"verbs": {"t.run": {"risk_base": "R1", "effect": "x", "argv_template": ["python3", "-c", "import time; time.sleep(0.3); open(%r, 'a').write('x\\n')" % str(tmp_path / "marks")]}}}
    cdir = tmp_path / "cfg"
    cdir.mkdir()
    (cdir / "confirm.json").write_text(json.dumps(cfg))
    envv = dict(os.environ, HARNESS_CONFIG_DIR=str(cdir), CONFIRM_DIR=str(tmp_path / "plans"))
    rowf = tmp_path / "row.json"
    rowf.write_text(json.dumps({"id": "R1", "kind": "task", "title": "t"}))
    py = sys.executable
    out = subprocess.run([py, str(ROOT / "utils" / "confirm.py"), "plan", "--verb", "t.run", "--row-json", str(rowf)],
                         capture_output=True, text=True, env=envv, timeout=30)
    pid = out.stdout.split()[1]
    cmd = [py, str(ROOT / "utils" / "confirm.py"), "go", "--plan", pid]
    ps = [subprocess.Popen(cmd, env=envv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    codes = [p.wait(timeout=60) for p in ps]
    assert (tmp_path / "marks").read_text().count("x") == 1
    assert codes.count(0) == 1


def test_go_started_from_inside_go_does_not_run_twice(env):
    plans, clock, ran, run, tmp = env
    p = issue(env, row("task"))
    clock.ms += 1000
    inner = []

    def load_row(pl):
        clock.ms += 1000
        inner.append(confirm.go(plans, pl["id"], load_row=lambda q: plans_row[q["id"]], run=run)[0])
        return plans_row[pl["id"]]

    assert confirm.go(plans, p["id"], load_row=load_row, run=run)[0] == 0
    assert inner == [2] and len(ran) == 1
