# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the refreshed parts of utils/orphan_detector.py: --changed-only, baseline split, prose cache.

Temp repositories only. The older cases live in tests/test_quality_utils.py.

---
type: code
kind: test
purpose: Cover the changed-only fast check, baseline filtering, diff parsing and the text cache of the orphan detector
status: active
pii: none
tags: [scope/tests, topic/verification-gate]
---
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import orphan_detector as od  # noqa: E402
from conftest import run_git  # noqa: E402


def git(root, *args):
    return run_git([*args], cwd=root, capture_output=True, text=True, check=True)


def make_repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    for d in ("utils", "workflows", "tests", "docs"):
        (tmp_path / d).mkdir()
    (tmp_path / "utils" / "base.py").write_text("X = 1\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def stage(root, rel, text):
    (root / rel).write_text(text)
    git(root, "add", rel)


DIFF = "+++ b/utils/m.py\n@@ -0,0 +1,4 @@\n+def new_fn():\n+    return 1\n+async def new_async():\n+    pass\n+class NewCls:\n"


def test_changed_public_symbols_reads_added_def_lines(tmp_path):
    p = tmp_path / "m.py"
    p.write_text("def new_fn():\n    return 1\n\n\nasync def new_async():\n    pass\n\n\nclass NewCls:\n    pass\n\n\n"
                 "def old_fn():\n    pass\n\n\ndef _private():\n    pass\n")
    names = [s["symbol"] for s in od.changed_public_symbols(DIFF, p)]
    assert names == ["new_fn", "new_async", "NewCls"]


def test_body_only_edit_adds_no_def_line(tmp_path):
    p = tmp_path / "m.py"
    p.write_text("def old_fn():\n    return 2\n")
    assert od.changed_public_symbols("@@ -2 +2 @@\n+    return 2\n", p) == []


def test_changed_only_flags_new_unwired_symbol(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def lonely():\n    return 1\n")
    found = od.find_changed_orphans(["utils/m.py"], root)
    assert [o["symbol"] for o in found] == ["lonely"]
    assert od.main(["--root", str(root), "--staged", "--changed-only"]) == 1


def test_changed_only_accepts_caller_in_other_module(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def used():\n    return 1\n")
    stage(root, "utils/user.py", "from utils.m import used\n\nprint(used())\n")
    assert od.find_changed_orphans(["utils/m.py"], root) == []


def test_changed_only_ignores_test_and_prose_callers(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def lonely():\n    return 1\n")
    stage(root, "tests/test_m.py", "from utils.m import lonely\nlonely()\n")
    stage(root, "docs/n.md", "lonely is mentioned\n")
    stage(root, "utils/doc.py", '"""lonely is only named in this docstring."""\n# lonely in a comment\n')
    assert [o["symbol"] for o in od.find_changed_orphans(["utils/m.py"], root)] == ["lonely"]


def test_changed_only_counts_agent_workflow_and_shell_callers(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def wf_fn():\n    return 1\n\n\ndef sh_fn():\n    return 2\n")
    stage(root, "workflows/w.md", "Run `wf_fn()` in step 2.\n")
    stage(root, "utils/run.sh", "python3 -c 'import m; m.sh_fn()'\n")
    assert od.find_changed_orphans(["utils/m.py"], root) == []


def test_changed_only_skips_untouched_symbols(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def lonely():\n    return 1\n")
    git(root, "commit", "-qm", "add m")
    (root / "utils" / "m.py").write_text("def lonely():\n    return 2\n")
    git(root, "add", "utils/m.py")
    assert od.find_changed_orphans(["utils/m.py"], root) == []        # body edit only


def test_changed_only_same_file_composition_is_wired(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def helper():\n    return 1\n\n\ndef _inner():\n    return helper()\n")
    assert od.find_changed_orphans(["utils/m.py"], root) == []


def test_changed_only_called_by_naming_a_real_file(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", 'def cb():\n    """Called by: workflows/w.md"""\n')
    assert [o["symbol"] for o in od.find_changed_orphans(["utils/m.py"], root)] == ["cb"]
    stage(root, "workflows/w.md", "Step.\n")
    assert od.find_changed_orphans(["utils/m.py"], root) == []


def test_changed_only_falls_back_to_full_check_when_diff_unreadable(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def lonely():\n    return 1\n")
    found = od.find_changed_orphans(["utils/m.py"], root, diff_getter=lambda rel: None)
    assert [o["symbol"] for o in found] == ["lonely"]


def test_changed_only_fails_open_when_git_grep_fails(tmp_path, monkeypatch):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def lonely():\n    return 1\n")

    def boom(*a, **k):
        raise OSError("no git")
    monkeypatch.setattr(od.subprocess, "run", boom)
    assert od._grep_external_caller("lonely", "utils/m.py", root) is True


def test_changed_only_prunes_example_folders(tmp_path):
    root = make_repo(tmp_path)
    stage(root, "utils/m.py", "def lonely():\n    return 1\n")
    (root / "examples").mkdir()
    stage(root, "examples/use.py", "from utils.m import lonely\nlonely()\n")
    assert [o["symbol"] for o in od.find_changed_orphans(["utils/m.py"], root)] == ["lonely"]


def test_filter_baseline_splits_new_and_known():
    found = [{"file": "utils/a.py", "symbol": "x", "line": 1}, {"file": "utils/a.py", "symbol": "y", "line": 2}]
    new, known = od.filter_baseline(found, {"utils/a.py:x"})
    assert [o["symbol"] for o in new] == ["y"] and [o["symbol"] for o in known] == ["x"]


def test_main_reports_baselined_count(tmp_path, capsys):
    (tmp_path / "utils").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "utils" / "a.py").write_text("def x():\n    return 1\n")
    (tmp_path / "config" / "orphan-baseline.txt").write_text("# known\nutils/a.py:x\n")
    assert od.main(["--root", str(tmp_path), "--audit"]) == 0
    assert "1 baselined orphan(s)" in capsys.readouterr().out


def test_code_text_cache_follows_mtime(tmp_path):
    p = tmp_path / "a.py"
    p.write_text("def f():\n    return 1  # old_marker\n")
    assert "old_marker" not in od.code_text(p)                  # comment stripped
    p.write_text("def f():\n    return 'new_marker'\n")
    import os
    os.utime(p, (p.stat().st_atime, p.stat().st_mtime + 5))
    assert "new_marker" in od.code_text(p)


def test_no_files_to_check_exit_0(tmp_path, capsys):
    assert od.main(["--root", str(tmp_path)]) == 0
    assert "no files to check" in capsys.readouterr().out
