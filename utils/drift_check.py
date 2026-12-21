#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Drift check: report whether deployed copies still match their golden source.

Relative source/deployed paths resolve against the kit root (parent of utils/), not the cwd.
config/surfaces.json lists named surfaces {name, source, deployed, kind: file|dir}. Each is
compared by sha256 over its files (relative path + content). Report only: it never writes to
deployed paths and never fixes anything.

Usage:
  python3 utils/drift_check.py [--config FILE] [--json]
Exit 0 all current, 1 at least one stale, 2 at least one missing (missing wins over stale).
Stdlib only.
Called by: docs (orchestration section), tests/test_orchestration.py

---
type: code
kind: cli
purpose: Report whether deployed copies still match their golden source
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config" / "surfaces.json"


def digest(path: Path, kind: str) -> str | None:
    """sha256 over the files under path (relative names plus bytes); None if absent or wrong kind."""
    if kind == "file":
        files = [path] if path.is_file() else None
        base = path.parent
    else:
        files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else None
        base = path
    if files is None:
        return None
    h = hashlib.sha256()
    for f in files:
        # a single file is compared by content only: identical bytes under different names are current
        name = b"" if kind == "file" else f.relative_to(base).as_posix().encode()
        data = f.read_bytes()
        h.update(len(name).to_bytes(8, "big") + name + len(data).to_bytes(8, "big") + data)  # length-framed
    return h.hexdigest()


KIT_ROOT = Path(__file__).resolve().parent.parent


def _path(value: str, base: Path) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else base / p


def check(surfaces: list, base: Path | None = None) -> list[dict]:
    """base: directory that relative source/deployed paths resolve against (default: the kit root)."""
    base = KIT_ROOT if base is None else base
    if not isinstance(surfaces, list):
        raise ValueError('"surfaces" must be a list')
    rows = []
    for i, s in enumerate(surfaces):
        if not isinstance(s, dict):
            raise ValueError(f"surfaces[{i}] must be an object, got {type(s).__name__}")
        for k in ("name", "source", "deployed"):
            if not isinstance(s.get(k), str) or not s[k]:
                raise ValueError(f"surfaces[{i}]: {k!r} must be a non-empty string")
        kind = s.get("kind", "file")
        if kind not in ("file", "dir"):
            raise ValueError(f"surfaces[{i}]: kind must be 'file' or 'dir', got {kind!r}")
        src = _path(s["source"], base)
        dep = _path(s["deployed"], base)
        a, b = digest(src, kind), digest(dep, kind)
        if a is None:
            state = "missing"
            note = "source missing"
        elif b is None:
            state, note = "missing", "deployed copy missing"
        elif a == b:
            state, note = "current", ""
        else:
            state, note = "stale", "content differs"
        rows.append({"name": s["name"], "state": state, "note": note})
    return rows


def exit_code(rows: list[dict]) -> int:
    states = {r["state"] for r in rows}
    return 2 if "missing" in states else 1 if "stale" in states else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="golden-source drift report")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        cfg = json.loads(Path(a.config).read_text())
        if not isinstance(cfg, dict):
            raise ValueError("config must be a JSON object")
        rows = check(cfg["surfaces"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"drift_check: bad config: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(rows, indent=2))
    elif not rows:
        print("drift_check: no surfaces configured. Add {name, source, deployed, kind} entries to "
              "config/surfaces.json (see docs/ORCHESTRATION.md).")
    else:
        for r in rows:
            print(f"{r['state']:8} {r['name']}  {r['note']}".rstrip())
    return exit_code(rows)


if __name__ == "__main__":
    raise SystemExit(main())
