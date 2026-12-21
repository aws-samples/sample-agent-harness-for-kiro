# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the refreshed parts of utils/wiring_verifier.py: workflow-invoked hooks, disabled-only hooks.

Temp kit layouts only. The older cases live in tests/test_quality_utils.py.

---
type: code
kind: test
purpose: Cover workflow-invoked and disabled-only hook classification in the wiring verifier
status: active
pii: none
tags: [scope/tests, topic/verification-gate]
---
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import wiring_verifier as wv  # noqa: E402


def kit(tmp_path, scripts=("gate.py",), registered=("gate.py",), enabled=True):
    (tmp_path / "hooks").mkdir()
    (tmp_path / ".kiro" / "hooks").mkdir(parents=True)
    (tmp_path / ".kiro" / "agents").mkdir(parents=True)
    for s in scripts:
        (tmp_path / "hooks" / s).write_text("print('x')\n")
    (tmp_path / "hooks" / "hooks-index.json").write_text(
        json.dumps([{"name": s, "script": f"hooks/{s}"} for s in scripts]))
    if registered:
        (tmp_path / ".kiro" / "hooks" / "h.json").write_text(json.dumps({"hooks": [
            {"name": s, "trigger": "PreToolUse", "enabled": enabled,
             "action": {"type": "command", "command": f"python3 hooks/{s}"}} for s in registered]}))
    return tmp_path


def test_hook_named_in_workflow_is_not_an_orphan(tmp_path):
    root = kit(tmp_path, scripts=("gate.py", "extra.py"), registered=("gate.py",))
    (root / "hooks" / "hooks-index.json").write_text(json.dumps([{"script": "hooks/gate.py"}]))
    assert wv.run(root)["orphan_hooks"] == ["extra.py"]
    (root / "workflows").mkdir()
    (root / "workflows" / "w.md").write_text("Run `python3 hooks/extra.py --now` at the end.\n")
    rep = wv.run(root)
    assert rep["orphan_hooks"] == [] and rep["workflow_invoked"] == ["extra.py"]


def test_hook_named_in_shell_script_and_prompt_is_wired(tmp_path):
    root = kit(tmp_path, scripts=("gate.py", "a.py", "b.py"), registered=("gate.py",))
    (root / "scripts").mkdir()
    (root / "scripts" / "run.sh").write_text("python3 hooks/a.py\n")
    (root / "prompts").mkdir()
    (root / "prompts" / "p.md").write_text("call hooks/b.py\n")
    assert wv.run(root)["workflow_invoked"] == ["a.py", "b.py"]
    assert wv.run(root)["orphan_hooks"] == []


def test_doc_mention_outside_workflows_does_not_wire(tmp_path):
    root = kit(tmp_path, scripts=("gate.py", "extra.py"), registered=("gate.py",))
    (root / "docs").mkdir()
    (root / "docs" / "d.md").write_text("hooks/extra.py exists\n")
    assert wv.run(root)["orphan_hooks"] == ["extra.py"]


def test_workflow_naming_a_missing_script_does_not_invent_a_hook(tmp_path):
    root = kit(tmp_path)
    (root / "workflows").mkdir()
    (root / "workflows" / "w.md").write_text("see hooks/ghost.py\n")
    rep = wv.run(root)
    assert rep["workflow_invoked"] == [] and rep["ok"]


def test_disabled_only_hooks_listed_but_not_a_failure(tmp_path):
    root = kit(tmp_path, enabled=False)
    rep = wv.run(root)
    assert rep["disabled_only_hooks"] == ["gate.py"] and rep["ok"]
    assert wv.main(["--root", str(root)]) == 0


def test_hook_enabled_once_is_not_disabled_only(tmp_path):
    root = kit(tmp_path)
    (root / ".kiro" / "agents" / "a.json").write_text(json.dumps({"hooks": {"stop": [{"command": "python3 hooks/gate.py"}]}}))
    (root / "agents-index.json").write_text(json.dumps([{"name": "a", "delegates": []}]))
    assert wv.run(root)["disabled_only_hooks"] == []


def test_json_report_carries_the_new_keys(tmp_path, capsys):
    root = kit(tmp_path)
    assert wv.main(["--root", str(root), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert {"workflow_invoked", "disabled_only_hooks"} <= set(rep)


def test_real_orphan_still_fails_exit_1(tmp_path):
    root = kit(tmp_path, scripts=("gate.py", "stray.py"), registered=("gate.py",))
    (root / "hooks" / "hooks-index.json").write_text(json.dumps([{"script": "hooks/gate.py"}]))
    assert wv.main(["--root", str(root)]) == 1


def test_shipped_kit_is_clean_and_reports_info_lists():
    rep = wv.run(ROOT)
    assert rep["ok"] and isinstance(rep["workflow_invoked"], list)
