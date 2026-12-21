# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/capability_probe.py: read probes, write refusal probes, digest line, breaker feed.

Probe commands are fake scripts written into tmp_path.

---
type: code
kind: test
purpose: Cover the digest wording, exit codes, timeouts, missing tools, output files and breaker state
status: draft
pii: none
tags: [scope/assistant]
---
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import assistant_common as ac  # noqa: E402
import capability_probe as cp  # noqa: E402
import source_breaker as sb  # noqa: E402
from conftest import run_python  # noqa: E402

SCRIPT = '''
import sys, time
mode = sys.argv[1]
sys.stdin.read()
if mode == "ok":
    print('{"items": []}')
elif mode == "errjson":
    print('{"error": "bad token"}')
elif mode == "fail":
    sys.stderr.write("it broke: " + "x" * 300); sys.exit(1)
elif mode == "deny":
    sys.stderr.write("denied by policy"); sys.exit(1)
elif mode == "deny0":
    print("request denied"); sys.exit(0)
elif mode == "allowed":
    print("created"); sys.exit(0)
elif mode == "sleep":
    time.sleep(30)
'''


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    (tmp_path / "probe.py").write_text(SCRIPT)


def entry(tmp_path, source, tool, mode, args=None):
    return {"source": source, "tool": tool, "argv": [sys.executable, str(tmp_path / "probe.py"), mode],
            "args": args or {"limit": 1}}


def cfg_for(tmp_path, reads, writes, timeout=20):
    c = ac.load_cfg()
    c["probe"].update(reads=reads, writes=writes, timeout_s=timeout)
    return c


def run(tmp_path, reads, writes, **kw):
    br = sb.Breaker(tmp_path / "state", "probe", ac.load_cfg()["breaker"])
    rows, line, code = cp.run(cfg_for(tmp_path, reads, writes, kw.pop("timeout", 20)), tmp_path / "out",
                              kw.pop("only", None), breaker=br, today="2030-01-02")
    return rows, line, code, br


def test_all_good_digest_and_exit_zero(tmp_path):
    reads = [entry(tmp_path, "chat", f"r{i}", "ok") for i in range(3)]
    writes = [entry(tmp_path, "chat", "w1", "deny")]
    rows, line, code, _ = run(tmp_path, reads, writes)
    assert line == "probe result: 3 of 3 read checks passed; writes blocked" and code == 0


def test_failed_read_named_exit_one(tmp_path):
    reads = [entry(tmp_path, "chat", "r1", "ok"), entry(tmp_path, "mail", "r2", "fail")]
    _, line, code, _ = run(tmp_path, reads, [])
    assert line == "probe result: 1 of 2 read checks passed; writes blocked; broken: r2" and code == 1


def test_error_json_on_exit_zero_is_a_failure(tmp_path):
    _, line, code, _ = run(tmp_path, [entry(tmp_path, "chat", "r1", "errjson")], [])
    assert code == 1 and "broken: r1" in line


def test_allowed_write_is_named_first_and_fails(tmp_path):
    reads = [entry(tmp_path, "chat", "r1", "fail")]
    writes = [entry(tmp_path, "chat", "wpost", "allowed")]
    _, line, code, _ = run(tmp_path, reads, writes)
    assert line == "probe result: 0 of 1 read checks passed; writes NOT blocked: wpost; broken: r1" and code == 1


def test_refusal_word_with_exit_zero_counts_as_refused(tmp_path):
    _, line, code, _ = run(tmp_path, [entry(tmp_path, "chat", "r", "ok")], [entry(tmp_path, "chat", "w", "deny0")])
    assert code == 0 and "writes blocked" in line


def test_timeout_is_a_failure(tmp_path):
    t0 = time.monotonic()
    rows, line, code, _ = run(tmp_path, [entry(tmp_path, "chat", "slow", "sleep")], [], timeout=1)
    assert time.monotonic() - t0 < 15 and code == 1 and rows[0]["detail"] == "timeout"


def test_write_timeout_is_not_a_pass(tmp_path):
    _, line, code, _ = run(tmp_path, [], [entry(tmp_path, "chat", "wslow", "sleep")], timeout=1)
    assert code == 1 and "broken: wslow" in line


def test_missing_program_is_tool_missing(tmp_path):
    e = {"source": "chat", "tool": "gone", "argv": [str(tmp_path / "no-such-program")], "args": {}}
    rows, line, code, _ = run(tmp_path, [e], [])
    assert rows[0]["detail"] == "tool missing" and code == 1


def test_shell_argv_is_refused(tmp_path):
    e = {"source": "chat", "tool": "sh", "argv": ["bash", "-c", "true"], "args": {}}
    rows, _, code, _ = run(tmp_path, [e], [])
    assert code == 1 and rows[0]["detail"].startswith("bad argv")


def test_empty_config_exit_zero(tmp_path):
    rows, line, code, _ = run(tmp_path, [], [])
    assert code == 0 and line == "probe result: nothing configured" and not (tmp_path / "out").exists()


def test_only_limits_entries(tmp_path):
    reads = [entry(tmp_path, "chat", "r1", "ok"), entry(tmp_path, "mail", "r2", "fail")]
    rows, line, code, _ = run(tmp_path, reads, [], only="chat")
    assert [r["tool"] for r in rows] == ["r1"] and code == 0


def test_output_files_exist_and_hold_no_argument_values(tmp_path):
    reads = [entry(tmp_path, "chat", "r1", "ok", {"channel": "SECRETCHAN-123", "q": "private words"})]
    run(tmp_path, reads, [])
    j, m = tmp_path / "out" / "2030-01-02.json", tmp_path / "out" / "2030-01-02.md"
    assert j.exists() and m.exists()
    blob = j.read_text() + m.read_text()
    assert "SECRETCHAN-123" not in blob and "private words" not in blob
    assert json.loads(j.read_text())["rows"][0]["tool"] == "r1"
    assert "| r1 | OK | OK |" in m.read_text()


def test_failing_source_becomes_probe_failure_in_breaker(tmp_path):
    reads = [entry(tmp_path, "mail", "r2", "fail"), entry(tmp_path, "chat", "r1", "ok")]
    _, _, _, br = run(tmp_path, reads, [])
    state = json.loads((tmp_path / "state" / "breaker.json").read_text())
    assert "probe_open_until" in state["mail"] and "probe_open_until" not in state.get("chat", {})
    other = sb.Breaker(tmp_path / "state", "later-run", ac.load_cfg()["breaker"])
    with pytest.raises(sb.SourceRefused):
        other.call("mail", lambda: 1)


def test_passing_probe_clears_an_older_probe_failure(tmp_path):
    b = sb.Breaker(tmp_path / "state", "probe", ac.load_cfg()["breaker"])
    b.record_probe_failure("chat")
    run(tmp_path, [entry(tmp_path, "chat", "r1", "ok")], [])
    assert "probe_open_until" not in json.loads((tmp_path / "state" / "breaker.json").read_text())["chat"]


def test_long_error_text_is_truncated_to_120(tmp_path):
    rows, _, _, _ = run(tmp_path, [entry(tmp_path, "chat", "r", "fail")], [])
    assert 0 < len(rows[0]["detail"]) <= 120


def run_cli(tmp_path, *args):
    return run_python([str(KIT / "utils/assistant/capability_probe.py"), *args],
                          capture_output=True, text=True, timeout=60, env=dict(os.environ))


def test_cli_prints_one_line_and_writes_files(tmp_path):
    conf = tmp_path / "probe.json"
    conf.write_text(json.dumps({"probe": {"reads": [entry(tmp_path, "chat", "r1", "ok")],
                                          "writes": [entry(tmp_path, "chat", "w1", "deny")], "timeout_s": 20}}))
    r = run_cli(tmp_path, "--config", str(conf), "--out", str(tmp_path / "o"), "--state-dir", str(tmp_path / "s"))
    assert r.returncode == 0 and r.stdout.strip() == "probe result: 1 of 1 read checks passed; writes blocked"
    assert len(list((tmp_path / "o").glob("*.json"))) == 1


def test_cli_empty_config_and_off_switch(tmp_path):
    r = run_cli(tmp_path, "--config", str(tmp_path / "nonexistent.json"), "--out", str(tmp_path / "o"))
    assert r.returncode == 0 and "nothing configured" in r.stdout
    sys.path.insert(0, str(KIT / "hooks" / "lib"))
    import switch
    switch.set_off("assistant", root=tmp_path)
    r = run_cli(tmp_path)
    assert r.returncode == 0 and "assistant is off" in r.stdout
