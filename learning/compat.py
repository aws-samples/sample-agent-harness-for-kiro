# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Stand-ins for internal dependencies of the original loop.

- ``write_lock``: an fcntl advisory lock (replaces a vault-wide session lock).
- ``mcp_health`` / ``skill_telemetry``: no-op recorders (the originals fed dashboards).
shortcut: fcntl is POSIX-only; on Windows the lock degrades to "always held". Upgrade to a
portable lock library if you run the loop on Windows with concurrent writers.

---
type: code
kind: lib
purpose: Stand-ins for the internal dependencies of the original loop: write lock and no-op recorders
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import contextlib
import os

try:
    import fcntl  # POSIX
except ImportError:  # pragma: no cover - Windows
    fcntl = None


@contextlib.contextmanager
def write_lock(target: str):
    """Yield True while holding an exclusive non-blocking lock on ``target + '.lock'``."""
    lock_path = f"{target}.lock"
    os.makedirs(os.path.dirname(lock_path) or ".", exist_ok=True)
    fh = open(lock_path, "w")
    held = True
    try:
        if fcntl is not None:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                held = False
        yield held
    finally:
        if fcntl is not None and held:
            fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


def record_mcp_failure(tool: str, error: str) -> None:
    """No-op stand-in for an MCP health recorder."""
    return None


def record_skill_use(skill: str) -> None:
    """No-op stand-in for skill telemetry."""
    return None
