# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/day_tick.py: off switches, slots, receipts, locks, per-host files, rotation, shadow mode, timeouts.

Temp dirs and synthetic steps only.

---
type: code
kind: test
purpose: Cover the day tick runner against spec cases 1 to 12 plus slot, config and CLI negatives
status: active
pii: none
tags: [scope/tests, topic/day-cycle]
---
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import day_tick as dt  # noqa: E402

PY = "python3"  # argv_guard runs python3 through a literal env --
MON = "2026-12-07T19:00:00"   # a Monday, end phase first slot
MON_AM = "2026-12-07T07:00:00"
SAT = "2026-12-12T19:00:00"


def say(status="ok", detail="fine", rows=None):
    return [PY, "-c", "import json;print(json.dumps(%r))" % {"status": status, "detail": detail, "rows": rows or []}]


def marker_step(path: Path, status="ok"):
    code = ("import json,pathlib;p=pathlib.Path(%r);p.write_text(p.read_text()+'x' if p.exists() else 'x');"
            "print(json.dumps({'status':%r,'detail':'ran'}))" % (str(path), status))
    return [PY, "-c", code]


def make_cfg(tmp_path, steps, **extra):
    cfg = {"tz": "UTC", "digest_dir": str(tmp_path / "dd"), "steps": steps, "mode": "act"}
    cfg.update(extra)
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps(cfg))
    return dt.load_config(p)


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("HARNESS_HOST", "hosta")
    monkeypatch.delenv("HARNESS_DAYTICK", raising=False)


def do_tick(cfg, phase="end", now=MON, force=None, host=None):
    lines = []
    code = dt.tick(cfg, phase, dt.parse_now(cfg, now), force, host=host, out=lines.append)
    return code, lines


def receipt_status(cfg, phase="end", host="hosta", day="2026-12-07"):
    from utils import receipt
    r = receipt.load(receipt.receipt_path(dt.digest_dir(cfg) / "receipts" / phase, host), f"{day}-{phase}")
    return r["steps"]


# 1
def test_weekend_runs_nothing_and_says_why(tmp_path):
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": marker_step(m)}])
    code, lines = do_tick(cfg, now=SAT)
    assert code == 0 and not m.exists() and "weekend" in lines[0]


def test_env_off_and_off_file(tmp_path, monkeypatch):
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": marker_step(m)}])
    monkeypatch.setenv("HARNESS_DAYTICK", "0")
    assert "HARNESS_DAYTICK=0" in do_tick(cfg)[1][0] and not m.exists()
    monkeypatch.delenv("HARNESS_DAYTICK")
    (dt.digest_dir(cfg)).mkdir(parents=True)
    (dt.digest_dir(cfg) / "off-until").write_text("2026-12-08\n")
    assert "off until 2026-12-08" in do_tick(cfg)[1][0] and not m.exists()
    (dt.digest_dir(cfg) / "off-until").write_text("2026-12-06\n")  # in the past: back on
    do_tick(cfg)
    assert m.exists()


# 2
def test_probe_failure_is_degraded_and_next_tick_reruns(tmp_path):
    flag = tmp_path / "seen"
    probe = [PY, "-c", "import sys,pathlib;ok=pathlib.Path(%r).exists();print('window system denied') if not ok else 0;sys.exit(0 if ok else 1)" % str(flag)]
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": marker_step(m), "probe_argv": probe}])
    do_tick(cfg)
    st = receipt_status(cfg)["a"]
    assert st["status"] == "degraded" and "window system denied" in st["detail"] and not m.exists()
    flag.write_text("1")
    do_tick(cfg)
    assert receipt_status(cfg)["a"]["status"] == "ok" and m.exists()


# 3
def test_ok_is_final_and_force_reruns(tmp_path):
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": marker_step(m)}])
    do_tick(cfg)
    do_tick(cfg)
    assert m.read_text() == "x"
    do_tick(cfg, force="a")
    assert m.read_text() == "xx"


def test_force_unknown_step_is_bad_args(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": say()}])
    with pytest.raises(dt.BadArgs):
        do_tick(cfg, force="nope")


# 4
def test_invalid_json_is_not_executed_and_tick_continues(tmp_path):
    m = tmp_path / "m"
    bad = [PY, "-c", "print('not json')"]
    cfg = make_cfg(tmp_path, [{"name": "bad", "phase": "end", "argv": bad},
                              {"name": "good", "phase": "end", "argv": marker_step(m)}])
    do_tick(cfg)
    s = receipt_status(cfg)
    assert s["bad"]["status"] == "not-executed" and s["good"]["status"] == "ok" and m.exists()


def test_nonzero_exit_and_bad_status_value_are_not_executed(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "x", "phase": "end", "argv": [PY, "-c", "import sys;sys.exit(4)"]},
                              {"name": "y", "phase": "end", "argv": say("great")}])
    do_tick(cfg)
    s = receipt_status(cfg)
    assert s["x"]["status"] == "not-executed" and s["y"]["status"] == "not-executed"


def test_busy_maps_to_degraded_and_retries(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "b", "phase": "end", "argv": say("busy", "other job")}])
    do_tick(cfg)
    assert receipt_status(cfg)["b"]["status"] == "degraded"
    assert "busy" in receipt_status(cfg)["b"]["detail"]


# 5
def test_stale_lock_taken_over_and_fresh_lock_is_quiet(tmp_path):
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": marker_step(m), "timeout_s": 10}])
    d = dt.digest_dir(cfg)
    d.mkdir(parents=True)
    lock = d / "tick-hosta.lock"
    lock.write_text("1")
    code, lines = do_tick(cfg)
    assert code == 0 and lines == [] and not m.exists()
    old = time.time() - 3600
    os.utime(lock, (old, old))
    do_tick(cfg)
    assert m.exists() and not lock.exists()


def test_lock_released_after_tick(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": say()}])
    do_tick(cfg)
    assert not (dt.digest_dir(cfg) / "tick-hosta.lock").exists()


# 6
def test_two_hosts_two_state_files_and_digests(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": say()}])
    do_tick(cfg, host="hosta")
    do_tick(cfg, host="hostb")
    d = dt.digest_dir(cfg)
    assert (d / "state-hosta.json").exists() and (d / "state-hostb.json").exists()
    assert (d / "2026-12-07-end-hosta.md").exists() and (d / "2026-12-07-end-hostb.md").exists()
    assert (d / "2026-12-07-end-hostb.json").exists()


# 7
def test_digest_line_one_names_skipped_step(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "census", "phase": "end", "argv": say("degraded", "cookie unreadable")}])
    do_tick(cfg)
    first = (dt.digest_dir(cfg) / "2026-12-07-end-hosta.md").read_text().splitlines()[0]
    assert "skipped: 1" in first and "skipped: step census blind: cookie unreadable" in first


# 8
def test_log_rotation_keeps_three(tmp_path):
    cfg = make_cfg(tmp_path, [], log_max_bytes=200)
    for i in range(8):
        dt.append_log(cfg, "line %d " % i + "z" * 150, host="hosta")
    d = dt.digest_dir(cfg)
    assert (d / "day-tick-hosta.log.1").exists() and (d / "day-tick-hosta.log.3").exists()
    assert not (d / "day-tick-hosta.log.4").exists()


# 9
def test_run_traps_exception_logs_and_exits_zero(tmp_path, monkeypatch):
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": say()}])

    def boom(*a, **k):
        raise RuntimeError("step exploded")
    monkeypatch.setattr(dt, "tick", boom)
    assert dt.run(cfg, dt.parse_now(cfg, MON)) == 0
    log = (dt.digest_dir(cfg) / "day-tick-hosta.log").read_text()
    assert "RuntimeError" in log and "step exploded" in log


def test_exception_inside_a_step_function_is_not_executed(tmp_path):
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "end", "argv": ["/nonexistent/program-xyz"]}])
    code, _ = do_tick(cfg)
    assert code == 0 and receipt_status(cfg)["a"]["status"] == "not-executed"


# 10
def test_shadow_mode_records_would_send_and_runs_nothing(tmp_path):
    m = tmp_path / "m"
    n = tmp_path / "n"
    cfg = make_cfg(tmp_path, [{"name": "nudge", "phase": "end", "argv": marker_step(m), "nudge": True},
                              {"name": "plain", "phase": "end", "argv": marker_step(n)}], mode="shadow")
    do_tick(cfg)
    data = json.loads((dt.digest_dir(cfg) / "2026-12-07-end-hosta.json").read_text())
    assert [w["step"] for w in data["would_send"]] == ["nudge"] and not m.exists() and n.exists()
    assert "would send" in (dt.digest_dir(cfg) / "2026-12-07-end-hosta.md").read_text()


def test_act_mode_runs_nudge_steps(tmp_path):
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "nudge", "phase": "end", "argv": marker_step(m), "nudge": True}], mode="act")
    do_tick(cfg)
    assert m.exists()


# 11
def test_last_slot_runs_only_cards_only_steps(tmp_path):
    m, n = tmp_path / "m", tmp_path / "n"
    cfg = make_cfg(tmp_path, [{"name": "full", "phase": "end", "argv": marker_step(m)},
                              {"name": "card", "phase": "end", "argv": marker_step(n), "cards_only": True}])
    assert dt.slot(cfg, "end", dt.parse_now(cfg, "2026-12-07T22:45:00")) == "last"
    do_tick(cfg, now="2026-12-07T22:45:00")
    assert n.exists() and not m.exists()


# 12
def test_timeout_is_not_executed_and_group_killed(tmp_path):
    pidfile = tmp_path / "child.pid"
    code = ("import subprocess,sys,time;c=subprocess.Popen(['sleep','60']);"
            "open(%r,'w').write(str(c.pid));time.sleep(60)" % str(pidfile))
    cfg = make_cfg(tmp_path, [{"name": "slow", "phase": "end", "argv": [PY, "-c", code], "timeout_s": 2}])
    t0 = time.time()
    do_tick(cfg)
    assert time.time() - t0 < 20
    assert receipt_status(cfg)["slow"]["status"] == "not-executed"
    pid = int(pidfile.read_text())
    for _ in range(40):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
        try:  # a zombie still answers signal 0: reap check through /proc
            if Path(f"/proc/{pid}/stat").read_text().split(")")[1].split()[0] == "Z":
                break
        except OSError:
            break
    else:
        pytest.fail("child process survived the timeout")


# slots and config
def test_slots_for_both_phases(tmp_path):
    cfg = make_cfg(tmp_path, [])
    at = lambda ph, t: dt.slot(cfg, ph, dt.parse_now(cfg, f"2026-12-07T{t}:00"))  # noqa: E731
    assert [at("start", t) for t in ("05:00", "06:30", "10:59", "11:00")] == ["before", "first", "first", "after"]
    assert [at("end", t) for t in ("17:59", "18:00", "21:00", "22:30", "23:59")] == \
        ["before", "first", "retry", "last", "after"]


def test_outside_window_nothing_runs(tmp_path):
    m = tmp_path / "m"
    cfg = make_cfg(tmp_path, [{"name": "a", "phase": "start", "argv": marker_step(m)}])
    do_tick(cfg, phase="start", now="2026-12-07T05:00:00")
    assert not m.exists()
    do_tick(cfg, phase="start", now=MON_AM)
    assert m.exists()


def test_config_validation(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"steps": [{"name": "a", "phase": "end", "argv": "echo hi"}]}))
    with pytest.raises(dt.BadArgs):
        dt.load_config(p)
    p.write_text("{nope")
    with pytest.raises(dt.BadArgs):
        dt.load_config(p)
    p.write_text(json.dumps({"mode": "yolo"}))
    with pytest.raises(dt.BadArgs):
        dt.load_config(p)


def test_cli_bad_args_exit_3_and_off_command(tmp_path, capsys):
    cp = tmp_path / "c.json"
    cp.write_text(json.dumps({"tz": "UTC", "digest_dir": str(tmp_path / "dd"), "weekdays_only": False}))  # status uses the real clock: a weekend must not change the output
    assert dt.main(["--config", str(cp), "tick", "midday"]) == 3
    assert dt.main(["--config", str(cp), "tick", "end", "--now", "garbage"]) == 3
    assert dt.main(["--config", str(cp), "off", "--until", "soon"]) == 3
    assert dt.main(["--config", str(cp), "off", "--until", "2026-12-09"]) == 0
    assert (tmp_path / "dd" / "off-until").read_text().strip() == "2026-12-09"
    assert dt.main(["--config", str(cp), "status"]) == 0
    assert "off switches" in capsys.readouterr().out


def test_cli_run_always_exits_zero_even_with_bad_config(tmp_path):
    cp = tmp_path / "c.json"
    cp.write_text("{broken")
    assert dt.main(["--config", str(cp), "run"]) == 0


def test_digest_carries_rows_from_step_output(tmp_path):
    rows = [{"kind": "service", "unit": "svc-a", "host": "hosta", "expected": "active", "actual": "failed",
             "restarts": 3, "since": "2026-12-07T10:00:00"}]
    cfg = make_cfg(tmp_path, [{"name": "svc", "phase": "end", "argv": say("ok", "checked", rows)}],
                   service_checks={"svc-a": "check-svc svc-a"})
    do_tick(cfg)
    md = (dt.digest_dir(cfg) / "2026-12-07-end-hosta.md").read_text()
    assert "svc-a" in md and "check-svc svc-a" in md
    do_tick(cfg)  # step is ok now and skipped; rows persist in the next digest
    assert "svc-a" in (dt.digest_dir(cfg) / "2026-12-07-end-hosta.md").read_text()
