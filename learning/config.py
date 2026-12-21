# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Config loading and path resolution for the learning loop.

Root resolution: explicit ``root`` argument > ``$HARNESS_HOME`` > the kit root.
The loop is enabled only when ``enabled`` is true in config.json or ``HARNESS_LEARNING_ENABLED=1``.

---
type: code
kind: lib
purpose: Config loading and path resolution for the learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import json
import os
from pathlib import Path

KIT_SRC = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = Path(__file__).resolve().parent / "config.json"


def resolve_root(root=None) -> Path:
    """Return the harness home directory."""
    if root:
        return Path(root)
    env = os.environ.get("HARNESS_HOME")
    return Path(env) if env else KIT_SRC


def load_config(root=None, config_path=None) -> dict:
    """Load config.json (a root-local ``learning/config.json`` wins over the shipped default)."""
    r = resolve_root(root)
    candidates = [Path(config_path)] if config_path else [r / "learning" / "config.json", DEFAULT_CONFIG]
    for c in candidates:
        if c.is_file():
            cfg = json.loads(c.read_text())
            break
    else:
        raise FileNotFoundError("learning config.json not found")
    env = os.environ.get("HARNESS_LEARNING_ENABLED")
    if env is not None:
        cfg["enabled"] = env.strip().lower() in ("1", "true", "yes", "on")
    cfg["_root"] = str(r)
    return cfg


def path(cfg: dict, key: str) -> Path:
    """Resolve a configured path relative to the harness root.

    Same rule as hooks/lib/event.py learning_path(): one path set for hooks and the loop.
    A ``logs/...`` path honours ``HARNESS_LOG_DIR`` (where the hooks write their logs).
    """
    rel = str(cfg["paths"][key])
    log_dir = os.environ.get("HARNESS_LOG_DIR")
    if log_dir and rel.startswith("logs/"):
        return Path(log_dir) / rel[len("logs/"):]
    return Path(cfg["_root"]) / rel


def enabled(cfg: dict) -> bool:
    return bool(cfg.get("enabled"))
