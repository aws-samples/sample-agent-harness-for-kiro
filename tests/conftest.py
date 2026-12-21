# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Test setup: put utils/ on sys.path and give tests one guarded way to run a kit script with the running Python.

---
type: code
kind: test
purpose: Put utils/ on sys.path for the tests and offer run_python(), the guarded spawn of the running interpreter
status: active
pii: none
tags: [scope/tests, topic/security]
---
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks" / "lib"))
import launch  # noqa: E402


def run_python(args, **kw):
    """Run the interpreter that runs the tests with args (a list of strings); keywords go to subprocess.run.

    One guarded spawn site (hooks/lib/launch.py) instead of a bare subprocess.run in every test.
    """
    return launch.run_python([str(a) for a in args], **kw)


def run_git(args, **kw):
    """Run git with args (a list of strings) through the guarded spawn in hooks/lib/launch.py; keywords go to subprocess.run."""
    return launch.run(["git", *[str(a) for a in args]], names=("git",), **kw)
