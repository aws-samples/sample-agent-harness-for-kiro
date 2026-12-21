# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/inventory.py: the inventory lists every file in the listed sections and stays current.

---
type: code
kind: test
purpose: Keep docs/INVENTORY.md and docs/inventory.json in step with the kit tree
status: active
pii: none
tags: [scope/kit]
---
"""
import json
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils"))
import inventory  # noqa: E402
from conftest import run_python  # noqa: E402


def test_inventory_files_are_current():
    r = run_python([str(KIT / "utils" / "inventory.py"), "--check"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


def test_every_skill_agent_hook_and_util_is_listed():
    data = json.loads((KIT / "docs" / "inventory.json").read_text(encoding="utf-8"))
    listed = {r["path"] for rows in data["sections"].values() for r in rows}
    for pattern in (".kiro/skills/*/SKILL.md", ".kiro/agents/*.json", "hooks/*.py", "utils/*.py", "scripts/*"):
        for p in KIT.glob(pattern):
            if p.name == "__init__.py" or not p.is_file():
                continue
            assert p.relative_to(KIT).as_posix() in listed, p


def test_check_fails_when_a_file_is_added(tmp_path, monkeypatch):
    monkeypatch.setattr(inventory, "MD", tmp_path / "INVENTORY.md")
    monkeypatch.setattr(inventory, "JS", tmp_path / "inventory.json")
    assert inventory.main(["--check"]) == 1          # nothing written there yet
    assert inventory.main([]) == 0
    assert inventory.main(["--check"]) == 0
    (tmp_path / "inventory.json").write_text("{}\n", encoding="utf-8")
    assert inventory.main(["--check"]) == 1


STAMP = ("<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->\n"
         "<!-- Copyright (c) 2026 Example Corp. All Rights Reserved. -->\n"
         "<!-- SPDX-License-Identifier: MIT-0 -->\n")


def test_check_ignores_the_licence_stamp_on_the_generated_markdown(tmp_path, monkeypatch):
    """The security loop stamps every file after the kit is built; --check must still pass."""
    monkeypatch.setattr(inventory, "MD", tmp_path / "INVENTORY.md")
    monkeypatch.setattr(inventory, "JS", tmp_path / "inventory.json")
    assert inventory.main([]) == 0
    stamped = STAMP + (tmp_path / "INVENTORY.md").read_text(encoding="utf-8")
    (tmp_path / "INVENTORY.md").write_text(stamped, encoding="utf-8")
    assert inventory.main(["--check"]) == 0
    (tmp_path / "INVENTORY.md").write_text(STAMP + "changed\n", encoding="utf-8")
    assert inventory.main(["--check"]) == 1


def test_purpose_skips_the_stamp_lines_in_shell_and_js_files(tmp_path):
    sh = tmp_path / "run.sh"
    sh.write_text("#!/bin/sh\n# SAMPLE CODE - for instruction purposes only. Not for production use.\n"
                  "# Copyright (c) 2026 Example Corp. All Rights Reserved.\n"
                  "# SPDX-License-Identifier: MIT-0\n# run.sh: run the example job in the background.\n",
                  encoding="utf-8")
    assert inventory._docstring_purpose(sh) == "run.sh: run the example job in the background."
