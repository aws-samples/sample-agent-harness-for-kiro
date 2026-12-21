# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Gate self-protection: refuse when the gate's own code or config changed since install.

install.py --apply records the sha256 of every protected file in .harness/install.json under
"protected". The commit and outbound gates call changed_files() before they let a commit or an
approved send through; any difference (edited, deleted or added file) blocks with exit 2.

Protected set (relative to $HARNESS_HOME): hooks/** (no __pycache__, no *.kit-new),
gate-tools.json, config/*.json.

Honest limit: the agent can also edit .harness/install.json, re-run install.py or set the
override, so this catches a mistaken or injected edit; it is not a boundary against a hostile
model with shell access. For that, deny writes to these paths (README, Security).

Override: HARNESS_ALLOW_LOCAL_EDITS=1 (you edited the config on purpose and accept it).
No install record (running from the kit checkout, or tests) -> nothing to compare, allow.
Stdlib only.

---
type: code
kind: lib
purpose: Gate self-protection: refuse when the gate's own code or config changed since install
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Dict, List

OVERRIDE_ENV = "HARNESS_ALLOW_LOCAL_EDITS"
MESSAGE = ("harness config modified since install; re-run install.py or review the change "
           f"(set {OVERRIDE_ENV}=1 to accept local edits)")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def protected_files(home: Path) -> Dict[str, str]:
    """{relative path: sha256} for every protected file that exists under home."""
    out: Dict[str, str] = {}
    hooks = home / "hooks"
    if hooks.is_dir():
        for p in sorted(hooks.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.name.endswith((".kit-new", ".pyc")):
                continue
            out[p.relative_to(home).as_posix()] = _sha(p)
    gt = home / "gate-tools.json"
    if gt.is_file():
        out["gate-tools.json"] = _sha(gt)
    cfg = home / "config"
    if cfg.is_dir():
        for p in sorted(cfg.glob("*.json")):
            out[p.relative_to(home).as_posix()] = _sha(p)
    return out


def changed_files(home: Path) -> List[str]:
    """Protected files that differ from the install record. [] when no record or overridden."""
    if os.environ.get(OVERRIDE_ENV) == "1":
        return []
    rec = home / ".harness" / "install.json"
    if not rec.is_file():
        return []
    recorded = json.loads(rec.read_text(encoding="utf-8")).get("protected")
    if not isinstance(recorded, dict):
        return []  # older install record without hashes: nothing to compare against
    current = protected_files(home)
    return sorted(k for k in set(recorded) | set(current) if recorded.get(k) != current.get(k))


def message(changed: List[str]) -> str:
    shown = ", ".join(changed[:5]) + (f" (+{len(changed) - 5} more)" if len(changed) > 5 else "")
    return f"{MESSAGE}: {shown}"
