# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/vg.py: ordered gates, light and full mode, never ok when a gate did not run.

Temp git repos only, synthetic data, no network. The tested and wired gates run python3 -m pytest and the kit's
orphan_detector inside the temp repo.

---
type: test
kind: unit
purpose: Test utils/vg.py: ordered gates, light and full mode, never ok when a gate did not run
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import vg  # noqa: E402
from conftest import run_git  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
META = "---\ntype: code\nkind: cli\npurpose: Add two numbers for the tests\nstatus: active\npii: none\n---\n"
README = "---\ntype: directory\npurpose: Holds the calc module\nstatus: active\npii: none\n---\n\n# utils\n\n## Why this exists\n\nThe tests need a small module to check.\n"
CODE = '"""Adds numbers.\n\nCalled by: tests/test_calc.py and the calc command.\n\n' + META + '"""\n\n\ndef add(a, b):\n    """Add. Called by: calc."""\n    return a + b\n\n\nif __name__ == "__main__":\n    print(add(1, 2))\n'
TEST = "import sys\nsys.path.insert(0, 'utils')\nimport calc\n\n\ndef test_add():\n    assert calc.add(1, 2) == 3\n"


@pytest.fixture(autouse=True)
def pytest_on_path(monkeypatch):
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))


def git(path, *args):
    r = run_git(["-C", str(path), *args], check=True, capture_output=True, text=True, env=ENV)
    return r.stdout.strip()


def write(repo, rel, text):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture
def repo(tmp_path):
    p = tmp_path / "repo"
    p.mkdir()
    git(p, "init", "-q", "-b", "main")
    git(p, "config", "commit.gpgsign", "false")
    write(p, "utils/calc.py", CODE)
    write(p, "utils/README.md", README)
    write(p, "tests/test_calc.py", TEST)
    write(p, "README.md", "# repo\n")
    write(p, ".gitignore", "__pycache__/\n")
    shutil.copy(KIT / "utils" / "orphan_detector.py", p / "utils" / "orphan_detector.py")
    git(p, "add", "-A")
    git(p, "commit", "-qm", "init")
    return p


def by_gate(results):
    return {r.gate: r for r in results}


def test_gates_run_in_configured_order(repo):
    cfg = vg.load_config()
    cfg["gates"] = ["pushed", "built", "committed"]
    assert [r.gate for r in vg.run_gates(repo, "light", None, cfg)] == ["pushed", "built", "committed"]


def test_shipped_config_is_valid_and_lists_the_six_gates():
    assert vg.load_config()["gates"] == ["built", "tested", "wired", "documented", "committed", "pushed"]


def test_light_mode_all_ok_on_a_clean_pushed_repo(repo, tmp_path):
    bare = tmp_path / "remote.git"
    run_git(["init", "-q", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-q", "-u", "origin", "main")
    res = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))
    assert {k: v.status for k, v in res.items()} == {g: "ok" for g in vg.load_config()["gates"]}, res
    assert vg.exit_code(list(res.values())) == 0


def test_no_remote_means_pushed_is_not_executed_never_ok(repo):
    res = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))
    assert res["pushed"].status == "not-executed"
    assert vg.exit_code(list(res.values())) == 3


def test_built_fails_on_a_syntax_error_and_a_missing_file_and_bad_json(repo):
    write(repo, "utils/broken.py", "def (:\n")
    write(repo, "config/x.json", "{nope")
    r = by_gate(vg.run_gates(repo, "light", ["utils/broken.py", "config/x.json", "utils/ghost.py"], vg.load_config()))["built"]
    assert r.status == "fail" and "ghost.py missing" in r.detail and "broken.py" in r.detail


def test_built_is_not_executed_when_nothing_to_look_at(repo):
    r = by_gate(vg.run_gates(repo, "light", ["README.md"], vg.load_config()))
    assert r["built"].status == "not-executed" and r["tested"].status == "not-executed"
    assert r["wired"].status == "not-executed" and r["documented"].status == "not-executed"


def test_tested_fails_without_a_test_file_and_when_the_test_fails(repo):
    write(repo, "utils/lonely.py", '"""Lonely."""\n\n\ndef f():\n    return 1\n')
    r = by_gate(vg.run_gates(repo, "light", ["utils/lonely.py"], vg.load_config()))["tested"]
    assert r.status == "fail" and "utils/lonely.py" in r.detail
    write(repo, "tests/test_calc.py", TEST.replace("== 3", "== 4"))
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["tested"]
    assert r.status == "fail"


def test_tested_is_not_executed_when_pytest_is_missing(repo, monkeypatch):
    monkeypatch.setattr(vg, "py", lambda repo, t, *a: (1, "No module named pytest"))
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["tested"]
    assert r.status == "not-executed"


def test_wired_fails_on_an_orphan_and_passes_when_called(repo):
    write(repo, "utils/lonely.py", '"""Lonely."""\n\n\ndef nobody_calls_me():\n    return 1\n')
    r = by_gate(vg.run_gates(repo, "light", ["utils/lonely.py"], vg.load_config()))["wired"]
    assert r.status == "fail" and "orphans" in r.detail
    write(repo, "utils/lonely.py", '"""Lonely.\n\nCalled by: nothing."""\n\n\ndef _private():\n    return 1\n')
    assert by_gate(vg.run_gates(repo, "light", ["utils/lonely.py"], vg.load_config()))["wired"].status == "ok"


def test_wired_is_not_executed_when_the_detector_is_missing(repo, monkeypatch):
    monkeypatch.setattr(vg, "ORPHAN", repo / "nope.py")
    assert by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["wired"].status == "not-executed"


def test_documented_fails_without_docstring_or_readme(repo):
    write(repo, "utils/bare.py", "def f():\n    return 1\n")
    write(repo, "hooks/h.py", '"""Hook."""\n')
    r = by_gate(vg.run_gates(repo, "light", ["utils/bare.py", "hooks/h.py"], vg.load_config()))["documented"]
    assert r.status == "fail" and "no docstring" in r.detail and "hooks/ has no README.md" in r.detail


def test_documented_runs_headercheck_and_fails_without_a_metadata_block(repo):
    ok = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["documented"]
    assert ok.status == "ok" and "headercheck clean" in ok.detail
    write(repo, "utils/calc.py", CODE.replace(META, ""))     # docstring stays, the --- block goes
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["documented"]
    assert r.status == "fail" and "no-metadata" in r.detail
    write(repo, "utils/calc.py", CODE)
    write(repo, "utils/README.md", "# utils\n")              # a README without front matter fails too
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["documented"]
    assert r.status == "fail" and "dir-no-frontmatter" in r.detail


NOTE = "---\ndate: 2026-12-01\ntype: note\npii: none\ntags: [a]\n---\n\nbody\n"


def test_documented_runs_frontmatter_gate_and_fails_on_a_missing_pii(repo):
    write(repo, "brain/n.md", NOTE)
    ok = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["documented"]
    assert ok.status == "ok" and "frontmatter clean" in ok.detail
    write(repo, "brain/n.md", NOTE.replace("pii: none\n", ""))
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["documented"]
    assert r.status == "fail" and "pii-missing" in r.detail and r.detail.startswith("frontmatter:")


def test_documented_frontmatter_with_nothing_to_check_is_not_executed(repo):
    (repo / "brain").mkdir()              # a brain folder with no notes: the gate has nothing to look at
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["documented"]
    assert r.status == "not-executed" and "exit 3" in r.detail


def test_committed_fails_on_modified_and_untracked_files(repo):
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["committed"]
    assert r.status == "ok"
    write(repo, "utils/calc.py", CODE + "# edit\n")
    write(repo, "new.txt", "x")
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["committed"]
    assert r.status == "fail" and "2 uncommitted" in r.detail


def test_pushed_fails_when_head_is_ahead_and_not_executed_when_remote_unreachable(repo, tmp_path):
    bare = tmp_path / "remote.git"
    run_git(["init", "-q", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-q", "origin", "main")
    write(repo, "more.txt", "m")
    git(repo, "add", "more.txt")
    git(repo, "commit", "-qm", "more")
    assert by_gate(vg.run_gates(repo, "light", ["more.txt"], vg.load_config()))["pushed"].status == "fail"
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    assert by_gate(vg.run_gates(repo, "light", ["more.txt"], vg.load_config()))["pushed"].status == "not-executed"


def test_light_scope_is_the_changed_files_and_full_scope_is_everything(repo):
    write(repo, "docs/note.txt", "n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "note")
    write(repo, "utils/other.py", '"""Other."""\n')
    cfg = vg.load_config()
    light = vg.scope_files(repo, "light", None, cfg)
    full = vg.scope_files(repo, "full", None, cfg)
    assert "utils/other.py" in light and "docs/note.txt" in light      # uncommitted plus the last commit (no upstream)
    assert "README.md" not in light and "README.md" in full and "utils/calc.py" in full


def test_a_crashing_gate_is_not_executed(repo, monkeypatch):
    def boom(*a):
        raise RuntimeError("x")
    monkeypatch.setitem(vg.GATES, "built", boom)
    r = by_gate(vg.run_gates(repo, "light", ["utils/calc.py"], vg.load_config()))["built"]
    assert r.status == "not-executed" and "RuntimeError" in r.detail


def test_unknown_gate_and_not_a_repo_are_not_executed(tmp_path):
    cfg = vg.load_config()
    cfg["gates"] = ["magic", "built"]
    res = vg.run_gates(tmp_path, "light", None, cfg)
    assert [r.status for r in res] == ["not-executed", "not-executed"]
    assert vg.exit_code(res) == 3


def test_exit_codes():
    R = vg.Result
    assert vg.exit_code([R("a", "ok", ""), R("b", "ok", "")]) == 0
    assert vg.exit_code([R("a", "ok", ""), R("b", "fail", "")]) == 1
    assert vg.exit_code([R("a", "fail", ""), R("b", "not-executed", "")]) == 1
    assert vg.exit_code([R("a", "ok", ""), R("b", "not-executed", "")]) == 3
    assert vg.exit_code([]) == 3


def test_bad_config_is_exit_2_and_never_a_quiet_default(tmp_path, capsys):
    bad = tmp_path / "vg.json"
    bad.write_text("{nope")
    assert vg.main(["--config", str(bad), "--repo", str(tmp_path)]) == 2
    bad.write_text(json.dumps({"gates": ["built"], "test_pattern": "tests/nostem.py"}))
    assert vg.main(["--config", str(bad), "--repo", str(tmp_path)]) == 2
    capsys.readouterr()


def test_cli_exit_non_zero_on_fail_and_json_output(repo, capsys):
    write(repo, "utils/broken.py", "def (:\n")
    code = vg.main(["--repo", str(repo), "--files", "utils/broken.py", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and {r["gate"]: r["status"] for r in out}["built"] == "fail"


def test_py_refuses_a_command_that_is_not_on_the_allowlist(tmp_path):
    for bad in (("-c", "print(1)"), ("-m", "pytest", "-q", "-p", "no:cacheprovider", "--co"),
                ("-m", "http.server"), ("-m", "pytest"), (str(vg.ORPHAN),), ("evil.py", "--root", str(tmp_path))):
        assert vg.py(tmp_path, 5, *bad) == (None, "")
    assert vg._py_args_ok(("-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_a.py"))
    assert vg._py_args_ok((str(vg.ORPHAN), "--root", str(tmp_path), "utils/a.py"))
    assert vg._py_args_ok((str(vg.HEADERCHECK), "check", "--root", str(tmp_path), "utils/a.py"))
    assert not vg._py_args_ok((str(vg.HEADERCHECK), "baseline", "--root", str(tmp_path), "utils/a.py"))
    assert not vg._py_args_ok((str(vg.HEADERCHECK), "check", "--root", str(tmp_path), "--staged"))
    assert vg._py_args_ok((str(vg.FRONTMATTER), "check", "--root", str(tmp_path)))
    assert not vg._py_args_ok((str(vg.FRONTMATTER), "check", "--root", str(tmp_path), "--staged"))
    assert not vg._py_args_ok((str(vg.FRONTMATTER), "check", "--root", "--config"))
