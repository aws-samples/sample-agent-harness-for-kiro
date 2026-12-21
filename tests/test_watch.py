# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/watch.py (fleet watch detectors) and its reading by utils/attention.py.

Hand-built records and temp dirs only; synthetic data; no tmux, no network.

---
type: test
kind: unit
purpose: Test utils/watch.py fleet detectors and how utils/attention.py reads them
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import json
import os
import sys
import time
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import attention  # noqa: E402
import watch  # noqa: E402

NOW = 1_800_000_000.0
TH = dict(watch.DEFAULTS)


def rec(sessions=(), hosts=(), sources=()):
    return watch.compact({"sessions": list(sessions), "hosts": list(hosts), "sources": list(sources)}, NOW)


def sess(name, state, age=10, idle=10):
    return {"name": name, "state": state, "state_age_s": age, "idle_s": idle}


def kinds(items):
    return sorted((i["kind"], i["session"] or i["id"]) for i in items)


# ---- table-driven detectors ------------------------------------------------
@pytest.mark.parametrize("sessions,expected", [
    ([sess("a", "working", age=TH["stall_s"] + 1, idle=TH["stall_s"] + 1)], [("stalled", "a")]),
    ([sess("a", "working", age=TH["stall_s"] + 1, idle=5)], []),              # recent output: not stalled
    ([sess("a", "working", age=5, idle=TH["stall_s"] + 1)], []),              # fresh hook: not stalled
    ([sess("a", "working", age=TH["stall_s"] + 1, idle=None)], []),           # idle unknown: not provable
    ([sess("a", "working", age=TH["stall_s"], idle=TH["stall_s"])], []),      # exactly at the limit is not past it
    ([sess("a", "waiting", age=TH["await_s"])], [("awaiting-human", "a")]),
    ([sess("a", "awaiting-approval", age=TH["await_s"] + 60)], [("awaiting-human", "a")]),
    ([sess("a", "waiting", age=TH["await_s"] - 1)], []),
    ([sess("a", "waiting", age=None)], []),
    ([sess("a", "idle", age=99999), sess("b", "done", age=99999), sess("c", "blocked", age=99999)], []),
])
def test_session_detectors(sessions, expected):
    assert kinds(watch.detect(rec(sessions), {}, NOW, TH)) == expected


def test_too_long_needs_a_fresh_hook_and_a_long_run():
    st = {}
    r = rec([sess("a", "working", age=5)])
    assert watch.detect(r, st, NOW, TH) == []                                  # first sight starts the clock
    items = watch.detect(r, st, NOW + TH["long_s"] + 1, TH)
    assert kinds(items) == [("mid-turn-too-long", "a")] and items[0]["confidence"] == "verified"
    stale = rec([sess("a", "working", age=TH["fresh_s"] + 1)])                  # hook not fresh: stalled territory, not "long"
    assert watch.detect(stale, st, NOW + TH["long_s"] + 2, TH) == []
    st2 = {}
    watch.detect(r, st2, NOW, TH)
    watch.detect(rec([sess("a", "idle")]), st2, NOW + 100, TH)                 # left working: clock resets
    assert watch.detect(r, st2, NOW + TH["long_s"] + 200, TH) == []


def test_confidence_labels():
    items = watch.detect(rec([sess("a", "waiting", age=TH["await_s"]),
                              sess("b", "working", age=9999, idle=9999)],
                             hosts=[{"host": "h1", "level": "red"}]), {}, NOW, TH)
    conf = {i["kind"]: i["confidence"] for i in items}
    assert conf == {"awaiting-human": "inferred", "stalled": "inferred", "host-pressure": "verified"}


def test_host_red_is_immediate_and_amber_needs_a_streak():
    st = {}
    red = watch.detect(rec(hosts=[{"host": "h1", "level": "red", "mem_pct": 97}]), st, NOW, TH)
    assert kinds(red) == [("host-pressure", "host:h1")] and red[0]["severity"] == "act"
    st = {}
    amber = rec(hosts=[{"host": "h1", "level": "amber"}])
    for n in range(TH["amber_ticks"] - 1):
        assert watch.detect(amber, st, NOW + n, TH) == []
    items = watch.detect(amber, st, NOW + 9, TH)
    assert kinds(items) == [("host-pressure", "host:h1")] and items[0]["severity"] == "review"


def test_amber_streak_resets_on_recovery_and_unknown_does_not_reset():
    st = {}
    amber, green = rec(hosts=[{"host": "h1", "level": "amber"}]), rec(hosts=[{"host": "h1", "level": "green"}])
    unknown = rec(hosts=[{"host": "h1", "level": "unknown"}])
    for n in range(2):
        watch.detect(amber, st, NOW + n, TH)
    watch.detect(green, st, NOW + 3, TH)
    assert watch.detect(amber, st, NOW + 4, TH) == []                          # started over
    watch.detect(amber, st, NOW + 5, TH)
    assert watch.detect(unknown, st, NOW + 6, TH) == []                        # unreadable raises nothing
    assert kinds(watch.detect(amber, st, NOW + 7, TH)) == [("host-pressure", "host:h1")]   # and kept the count


def test_source_dark_after_n_ticks_and_recovery():
    st = {}
    bad, good = rec(sources=[{"name": "status-dir", "ok": False}]), rec(sources=[{"name": "status-dir", "ok": True}])
    for n in range(TH["dark_ticks"] - 1):
        assert watch.detect(bad, st, NOW + n, TH) == []
    assert kinds(watch.detect(bad, st, NOW + 5, TH)) == [("source-dark", "dark:status-dir")]
    assert watch.detect(good, st, NOW + 6, TH) == []
    assert watch.detect(bad, st, NOW + 7, TH) == []                            # streak is back to one


def test_watcher_errors_threshold():
    assert watch.detect(rec(), {}, NOW, TH, errors=TH["error_count"] - 1) == []
    items = watch.detect(rec(), {}, NOW, TH, errors=TH["error_count"])
    assert kinds(items) == [("watch-unhealthy", "watch:errors")] and items[0]["severity"] == "act"


def test_first_seen_is_stable_then_dropped_when_cleared():
    st = {}
    r = rec([sess("a", "waiting", age=TH["await_s"] + 5)])
    first = watch.detect(r, st, NOW, TH)[0]
    later = watch.detect(r, st, NOW + 600, TH)[0]
    assert later["first_seen"] == first["first_seen"] == NOW and later["age_s"] == 600
    watch.detect(rec([sess("a", "idle")]), st, NOW + 700, TH)
    assert "await:a" not in st["first_seen"]
    again = watch.detect(r, st, NOW + 900, TH)[0]
    assert again["first_seen"] == NOW + 900                                    # a new episode gets a new first_seen


def test_detect_survives_a_hand_damaged_state():
    st = {"first_seen": "x", "working_since": [1], "streak": {"host:h1": "many", "b": True}}
    assert watch.detect(rec([sess("a", "working", age=5)]), st, NOW, TH) == []
    assert isinstance(st["streak"], dict) and "host:h1" not in st["streak"]


# ---- compact form and rolling file -----------------------------------------
def test_compact_drops_titles_and_reply_text():
    snap = {"sessions": [{"sid": "s-1", "name": "alpha", "state": "working", "state_age_s": 3, "idle_s": 4,
                          "title": "SECRET-TITLE", "reply": "SECRET-REPLY", "note": "SECRET-NOTE"},
                         {"name": "bad name; rm -rf", "state": "weird"}],
            "hosts": [{"host": "h1", "level": "amber", "mem_pct": 81, "detail": "SECRET-DETAIL"}],
            "sources": [{"name": "status-dir", "ok": 1, "error": "SECRET-ERR"}]}
    text = json.dumps(watch.compact(snap, NOW))
    assert "SECRET" not in text
    c = watch.compact(snap, NOW)
    assert c["sessions"][1]["name"] == "?" and c["sessions"][1]["state"] == "unknown"
    assert set(c["sessions"][0]) == {"sid", "name", "state", "state_age_s", "idle_s"}


def test_compact_tolerates_garbage_input():
    assert watch.compact({"sessions": "x", "hosts": [1, None], "sources": 5}, NOW)["sessions"] == []
    assert watch.compact(None, NOW)["hosts"] == []


def test_record_trims_by_age_and_by_size(tmp_path):
    p = tmp_path / "snap.jsonl"
    old = {"ts": NOW - 8 * 86400, "sessions": [], "hosts": [], "sources": []}
    fresh = {"ts": NOW - 86400, "sessions": [], "hosts": [], "sources": []}
    p.write_text(json.dumps(old) + "\nnot json\n" + json.dumps(fresh) + "\n")
    watch.record({"ts": NOW, "sessions": [], "hosts": [], "sources": []}, p, 7 * 86400, 10**6)
    ts = [json.loads(x)["ts"] for x in p.read_text().splitlines()]
    assert ts == [NOW - 86400, NOW]
    assert oct(p.stat().st_mode & 0o777) == "0o600"
    for n in range(40):
        watch.record({"ts": NOW + n, "sessions": [{"sid": "x" * 40}], "hosts": [], "sources": []}, p, 7 * 86400, 1000)
    assert p.stat().st_size <= 1000
    assert json.loads(p.read_text().splitlines()[-1])["ts"] == NOW + 39        # newest line survives


# ---- tick: files, corrupt state, errors -------------------------------------
def snap_of(*sessions):
    return {"sessions": list(sessions), "hosts": [], "sources": [{"name": "status-dir", "ok": True}]}


def test_tick_writes_the_three_files_and_reads_state_back(tmp_path):
    work = tmp_path / "w"
    res = watch.tick(NOW, snap_of(sess("a", "waiting", age=TH["await_s"] + 1)), work, tmp_path / "s", tmp_path / "none.json")
    assert res == {"outcome": "ok", "items": 1, "sessions": 1}
    att = json.loads((work / "attention.json").read_text())
    assert att["v"] == 1 and att["items"][0]["kind"] == "awaiting-human" and att["generated_at"] == NOW
    assert (work / "snapshots.jsonl").exists() and (work / "state.json").exists()
    watch.tick(NOW + 300, snap_of(sess("a", "waiting", age=TH["await_s"] + 301)), work, tmp_path / "s", tmp_path / "none.json")
    assert json.loads((work / "attention.json").read_text())["items"][0]["first_seen"] == NOW
    assert oct((work / "attention.json").stat().st_mode & 0o777) == "0o600"


def test_corrupt_state_file_starts_fresh(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    (work / "state.json").write_text("{not json")
    assert watch.tick(NOW, snap_of(sess("a", "idle")), work, tmp_path / "s", tmp_path / "x.json")["outcome"] == "ok"
    (work / "state.json").write_text('["a list"]')
    assert watch.tick(NOW + 1, snap_of(sess("a", "idle")), work, tmp_path / "s", tmp_path / "x.json")["outcome"] == "ok"
    assert isinstance(json.loads((work / "state.json").read_text()), dict)


def test_tick_failure_is_returned_counted_and_surfaces_as_unhealthy(tmp_path):
    work = tmp_path / "w"
    bad = tmp_path / "bad.json"
    bad.write_text('{"thresholds": {"stall_s": -5}}')
    for n in range(watch.DEFAULTS["error_count"]):
        res = watch.tick(NOW + n, snap_of(), work, tmp_path / "s", bad)
        assert res["outcome"] == "error"
    assert not (work / "attention.json").exists()
    ok = watch.tick(NOW + 10, snap_of(), work, tmp_path / "s", tmp_path / "none.json")
    assert ok["outcome"] == "ok"
    items = json.loads((work / "attention.json").read_text())["items"]
    assert [i["kind"] for i in items] == ["watch-unhealthy"]
    later = watch.tick(NOW + 5000, snap_of(), work, tmp_path / "s", tmp_path / "none.json")   # window passed
    assert later["items"] == 0


@pytest.mark.parametrize("body", ['{"thresholds": {"nope": 1}}', '{"thresholds": {"stall_s": "x"}}',
                                  '{"thresholds": {"stall_s": true}}', '{"thresholds": []}', "not json"])
def test_bad_threshold_config_fails_loudly(tmp_path, body):
    p = tmp_path / "c.json"
    p.write_text(body)
    with pytest.raises(watch.WatchError):
        watch.load_thresholds(p)


def test_shipped_config_loads_and_matches_defaults():
    assert watch.load_thresholds(KIT / "config" / "watch.json") == watch.DEFAULTS


def test_snapshot_from_status_files_and_cli(tmp_path, capsys):
    sd = tmp_path / "status"
    sd.mkdir()
    (sd / "a.json").write_text(json.dumps({"session": "alpha", "state": "waiting", "updated": time.time() - 3600,
                                          "note": "PRIVATE-NOTE"}))
    (sd / "b.json").write_text("{broken")
    work = tmp_path / "w"
    assert watch.main(["tick", "--status-dir", str(sd), "--work", str(work), "--config", str(tmp_path / "none.json")]) == 0
    assert "PRIVATE-NOTE" not in (work / "snapshots.jsonl").read_text()
    assert watch.main(["show", "--work", str(work)]) == 0
    assert "awaiting-human\talpha" in capsys.readouterr().out
    assert watch.main(["show", "--work", str(tmp_path / "nowhere")]) == 2


def test_snapshot_with_missing_status_dir_goes_dark_after_n_ticks(tmp_path, monkeypatch):
    import host_metrics
    # hermetic: a healthy host regardless of the real load; the assertion below is unchanged
    monkeypatch.setattr(host_metrics, "probe", lambda: {"host": "t", "cpu_pct": 1.0, "mem_pct": 10.0, "swap_mb": 0.0,
                                                        "disk_pct": 10.0, "load_per_core": 0.01})
    work = tmp_path / "w"
    for n in range(watch.DEFAULTS["dark_ticks"]):
        watch.tick(NOW + n, None, work, tmp_path / "missing", tmp_path / "none.json")
    items = json.loads((work / "attention.json").read_text())["items"]
    assert [i["kind"] for i in items] == ["source-dark"]


def test_watch_never_sends_or_calls_out(tmp_path, monkeypatch):
    import subprocess
    calls = []
    real = subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: (calls.append(a[0]), real(*a, **k))[1])
    watch.tick(NOW, snap_of(sess("a", "idle")), tmp_path / "w", tmp_path / "s", tmp_path / "x.json")
    assert calls == []
    src = (KIT / "utils" / "watch.py").read_text()
    assert "send-keys" not in src and "import subprocess" not in src and "socket" not in src


# ---- attention.py reads the output ------------------------------------------
def write_att(path, items, generated=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"v": 1, "generated_at": generated or time.time(), "items": items}))


def test_attention_ranks_watch_items_with_status_items(tmp_path, capsys):
    sd = tmp_path / "status"
    sd.mkdir()
    (sd / "x.json").write_text(json.dumps({"session": "x", "state": "blocked", "updated": time.time()}))
    w = tmp_path / "watch" / "attention.json"
    write_att(w, [{"id": "host:h1", "kind": "host-pressure", "session": "", "evidence": "h1 red", "confidence": "verified",
                   "first_seen": time.time() - 600},
                  {"id": "stall:y", "kind": "stalled", "session": "y", "evidence": "quiet", "confidence": "inferred",
                   "first_seen": time.time() - 60}])
    assert attention.main(["--dir", str(sd), "--json"]) == 0           # default path: <dir>/../watch/attention.json
    out = json.loads(capsys.readouterr().out)
    assert [(i["session"], i["attention"]) for i in out] == [("x", "blocked"), ("host:h1", "host-pressure"), ("y", "stalled")]
    assert out[1]["note"].startswith("[verified]")


def test_attention_drops_a_watch_duplicate_of_a_status_item(tmp_path):
    now = time.time()
    status = [{"session": "y", "state": "working", "updated": now - 7200}]
    items = attention.digest(status, now)
    extra = attention.watch_items(_write(tmp_path, [{"id": "stall:y", "kind": "stalled", "session": "y", "evidence": "e",
                                                    "confidence": "inferred", "first_seen": now}]), now)
    assert [i["attention"] for i in attention.merge_watch(items, extra)] == ["stale"]


def _write(tmp_path, items, generated=None):
    p = tmp_path / "w" / "attention.json"
    write_att(p, items, generated)
    return p


def test_attention_reports_missing_stale_and_broken_watch_output(tmp_path):
    now = time.time()
    assert attention.watch_items(tmp_path / "absent.json", now) == []           # watcher is off: inert
    old = attention.watch_items(_write(tmp_path, [], now - 7200), now)
    assert [i["attention"] for i in old] == ["watch-stale"]
    future = attention.watch_items(_write(tmp_path, [], now + 7200), now)
    assert [i["attention"] for i in future] == ["watch-stale"]
    for body in ("{broken", "[]", '{"items": 5, "generated_at": 1}', '{"items": []}', '{"items": [], "generated_at": "x"}'):
        p = tmp_path / "b.json"
        p.write_text(body)
        assert [i["attention"] for i in attention.watch_items(p, now)] == ["unreadable"], body


def test_attention_survives_odd_watch_items(tmp_path):
    now = time.time()
    items = attention.watch_items(_write(tmp_path, ["junk", 5, {"kind": "made-up", "evidence": "x" * 500},
                                                    {"kind": "stalled", "first_seen": "nope"}]), now)
    assert [i["attention"] for i in items] == ["unknown state", "stalled"]
    assert len(items[0]["note"]) < 130
    assert attention.merge_watch([], items)  # ranks without raising
