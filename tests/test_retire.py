# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/retire.py (fake ports, temp dirs, synthetic data only).

---
type: code
kind: test
purpose: Cover the retire chain: dry run, gates, handoff, proof wait, identity re-check, unmark and compact
status: active
pii: none
tags: [scope/tests, topic/orchestration, topic/retire]
---
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))

import ledger  # noqa: E402
import retire  # noqa: E402


class FakePorts:
    def __init__(self, tmp, name="build-x", kind="local"):
        self.sess = retire.Sess(name, "id-0001", kind)
        self.titles = {name: name}
        self.human_age, self.question, self.is_running, self.committed = 3600.0, False, False, True
        self.own_name, self.snapshots, self.closed, self.compacted = "", [], [], []
        self.sid_after = None
        self.proof_to_write = None
        self.renames = []

    def sessions(self):
        return [self.sess]

    def own(self):
        return self.own_name

    def rename(self, s, title):
        self.renames.append(title)
        self.titles[s.name] = title
        return True

    def last_human_age(self, s):
        return self.human_age

    def last_turn_is_question(self, s):
        return self.question

    def running(self, s):
        return self.is_running

    def files_committed(self, s):
        return self.committed

    def send_snapshot(self, s, text):
        self.snapshots.append(text)
        if self.proof_to_write:
            Path(self.proof_to_write).write_text("summary of build-x: done, 3 lessons\n")
        return True

    def current_sid(self, s):
        return self.sid_after or s.sid

    def close(self, s):
        self.closed.append(s.name)
        return True

    def compact(self, s):
        self.compacted.append(s.name)
        return True


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("HARNESS_LEDGER_CONFIG", str(tmp_path / "none.json"))
    cfg = retire.config()
    cfg.update(proof_dir=str(tmp_path / "proofs"), protected=["control"], wait_min=1)
    ports = FakePorts(tmp_path)
    proof = tmp_path / "proof.md"
    ports.proof_to_write = str(proof)
    return tmp_path, cfg, ports, proof


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def go(env, target="build-x", **kw):
    tmp, cfg, ports, proof = env
    c = Clock()
    kw.setdefault("proof", str(proof))
    return retire.retire(target, cfg=cfg, ports=ports, clock=c, sleep=c.sleep, **kw)


def owned_item(owner="someone-else"):
    i = ledger.open_item({"title": "finish build-x docs", "kind": "task"})
    ledger.append(i, "owner", {"owner": owner})
    return i


def test_dry_run_prints_chain_and_changes_nothing(env):
    tmp, cfg, ports, proof = env
    code, lines = go(env)
    assert code == 0 and any("DRY RUN" in x for x in lines) and any("gates" in x for x in lines)
    assert ports.renames == [] and ports.snapshots == [] and ports.closed == [] and not (tmp / "proofs").exists()


def test_protected_name_refused_and_mark_undone(env):
    tmp, cfg, ports, proof = env
    ports.sess = retire.Sess("control", "id-9", "local")
    ports.titles = {"control": "control"}
    code, lines = go(env, "control", go=True)
    assert code == 2 and ports.titles["control"] == "control" and "protected" in " ".join(lines)
    assert ports.closed == []


def test_own_session_refused(env):
    tmp, cfg, ports, proof = env
    ports.own_name = "build-x"
    code, _ = go(env, go=True)
    assert code == 2 and ports.closed == [] and ports.titles["build-x"] == "build-x"


def test_open_unowned_item_refused(env):
    tmp, cfg, ports, proof = env
    ledger.open_item({"title": "build-x needs a follow-up", "kind": "task"})
    code, lines = go(env, go=True)
    assert code == 2 and "open ledger items" in " ".join(lines) and ports.closed == [] and ports.snapshots == []
    assert ports.titles["build-x"] == "build-x"


def test_item_listed_in_handoff_note_is_accepted(env):
    tmp, cfg, ports, proof = env
    i = ledger.open_item({"title": "build-x needs a follow-up", "kind": "task"})
    (tmp / "proofs").mkdir()
    (tmp / "proofs" / "build-x.handoff.md").write_text(f"- {i} carried by the next session\n")
    assert go(env, go=True)[0] == 0


def test_human_wrote_two_minutes_ago_refused(env):
    tmp, cfg, ports, proof = env
    ports.human_age = 120.0
    assert go(env, go=True)[0] == 2 and ports.closed == []


def test_unknown_human_age_fails_closed(env):
    tmp, cfg, ports, proof = env
    ports.human_age = None
    assert go(env, go=True)[0] == 2


def test_last_turn_question_refused(env):
    tmp, cfg, ports, proof = env
    ports.question = True
    assert go(env, go=True)[0] == 2


def test_running_job_refused(env):
    tmp, cfg, ports, proof = env
    ports.is_running = True
    assert go(env, go=True)[0] == 2 and ports.closed == []


def test_uncommitted_files_refused_locally_but_unknown_ok_remote(env):
    tmp, cfg, ports, proof = env
    ports.committed = False
    assert go(env, go=True)[0] == 2
    ports.committed = None
    assert go(env, go=True)[0] == 2
    ports.sess = retire.Sess("build-x", "id-0001", "remote")
    code, lines = go(env, go=True)
    assert code == 0 and any("unknown" in x for x in lines)


def test_happy_path(env):
    tmp, cfg, ports, proof = env
    i = owned_item()
    code, lines = go(env, go=True)
    assert code == 0 and ports.closed == ["build-x"] and len(ports.snapshots) == 1
    assert str(proof) in ports.snapshots[0] and "20 lines" in ports.snapshots[0]
    assert any(e["event"] == "note" and e["item"] == i for e in ledger.read_events())
    rec = json.loads((tmp / "proofs" / "retire.log.jsonl").read_text().splitlines()[-1])
    assert rec["target"] == "build-x" and rec["result"] == "closed" and rec["proof"] == str(proof)


def test_proof_never_appears_exit_4_not_closed_mark_stays(env):
    tmp, cfg, ports, proof = env
    ports.proof_to_write = None
    code, lines = go(env, go=True, wait_min=0.1)
    assert code == 4 and ports.closed == [] and ports.titles["build-x"] == "RET: build-x"


def test_empty_proof_file_does_not_count(env):
    tmp, cfg, ports, proof = env
    ports.proof_to_write = None
    proof.write_text("")
    assert go(env, go=True, wait_min=0.1)[0] == 4


def test_session_id_changed_before_close_aborts(env):
    tmp, cfg, ports, proof = env
    ports.sid_after = "id-OTHER"
    code, lines = go(env, go=True)
    assert code == 2 and ports.closed == [] and "id changed" in " ".join(lines)


def test_unmark_restores_title(env):
    tmp, cfg, ports, proof = env
    ports.titles["build-x"] = "RET: build-x"
    code, _ = go(env, "RET: build-x", go=True, unmark=True)
    assert code == 0 and ports.titles["build-x"] == "build-x"


def test_compact_does_not_close(env):
    tmp, cfg, ports, proof = env
    code, _ = go(env, go=True, compact=True)
    assert code == 0 and ports.closed == [] and ports.compacted == ["build-x"]


def test_zero_or_two_matches_refused(env):
    tmp, cfg, ports, proof = env
    assert go(env, "nothing-like-it", go=True)[0] == 2
    ports.sessions = lambda: [retire.Sess("a1", "id-aaaa1"), retire.Sess("a2", "id-aaaa2")]
    assert go(env, "id-aaaa", go=True)[0] == 2


def test_bad_snapshot_template_refused(env):
    tmp, cfg, ports, proof = env
    cfg["snapshot_brief_template"] = "oops {nonsense}"
    assert go(env, go=True)[0] == 2 and ports.closed == []


def test_unsafe_proof_path_refused(env):
    tmp, cfg, ports, proof = env
    assert go(env, go=True, proof=str(tmp / "a b.md"))[0] == 2


def test_default_ports_conventions(tmp_path, monkeypatch):
    """DefaultPorts reads per-session files and fails closed on missing ones."""
    import say
    sd = tmp_path / "status"
    sd.mkdir()
    monkeypatch.setattr(say, "config", lambda: dict(say._DEFAULT, status_dir=str(sd)))
    p = retire.DefaultPorts(dict(retire.config(), include_remote=False))
    s = retire.Sess("w", "$1")
    assert p.last_human_age(s) is None and p.last_turn_is_question(s) is None and p.running(s) is None
    (sd / "w.turn").write_text("Should I go on?\n")
    (sd / "w.status").write_text("idle\n")
    (sd / "w.human").write_text("")
    assert p.last_turn_is_question(s) is True and p.running(s) is False and p.last_human_age(s) < 5
    (sd / "w.status").write_text("working\n")
    assert p.running(s) is True


# ---- git runs only inside the project root or a configured allowlist -----------
def _ports_with_cwd(tmp_path, monkeypatch, cwd_text, cfg_extra=None):
    import say
    sd = tmp_path / "status"
    sd.mkdir(exist_ok=True)
    monkeypatch.setattr(say, "config", lambda: dict(say._DEFAULT, status_dir=str(sd)))
    (sd / "w.cwd").write_text(cwd_text)
    return retire.DefaultPorts(dict(retire.config(), include_remote=False, **(cfg_extra or {})))


def test_git_status_refused_outside_project_root(tmp_path, monkeypatch):
    outside = tmp_path / "repo"
    outside.mkdir()
    calls = []
    monkeypatch.setattr(retire.subprocess, "run", lambda *a, **k: calls.append(a) or pytest.fail("git ran"))
    p = _ports_with_cwd(tmp_path, monkeypatch, str(outside))
    assert p.files_committed(retire.Sess("w", "$1")) is None and calls == []
    for bad in ("relative/path", "", "/nonexistent/zz", "/"):
        p = _ports_with_cwd(tmp_path, monkeypatch, bad)
        assert p.files_committed(retire.Sess("w", "$1")) is None


def test_symlink_out_of_root_is_refused(tmp_path, monkeypatch):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    link = tmp_path / "root" / "link"
    link.parent.mkdir()
    link.symlink_to(outside)
    monkeypatch.setattr(retire, "ROOT", tmp_path / "root")
    monkeypatch.setattr(retire.subprocess, "run", lambda *a, **k: pytest.fail("git ran"))
    p = _ports_with_cwd(tmp_path, monkeypatch, str(link))
    assert p.files_committed(retire.Sess("w", "$1")) is None


def test_git_status_runs_inside_root_and_allowlist(tmp_path, monkeypatch):
    from types import SimpleNamespace
    root, extra = tmp_path / "root", tmp_path / "extra"
    (root / "sub").mkdir(parents=True)
    extra.mkdir()
    monkeypatch.setattr(retire, "ROOT", root)
    seen = []
    monkeypatch.setattr(retire.subprocess, "run",
                        lambda argv, **k: seen.append(argv) or SimpleNamespace(returncode=0, stdout="", stderr=""))
    p = _ports_with_cwd(tmp_path, monkeypatch, str(root / "sub"))
    assert p.files_committed(retire.Sess("w", "$1")) is True
    p = _ports_with_cwd(tmp_path, monkeypatch, str(extra))
    assert p.files_committed(retire.Sess("w", "$1")) is None
    p = _ports_with_cwd(tmp_path, monkeypatch, str(extra), {"repo_roots": [str(extra)]})
    assert p.files_committed(retire.Sess("w", "$1")) is True
    assert all(a[0] == "git" and isinstance(a, list) for a in seen) and len(seen) == 2
