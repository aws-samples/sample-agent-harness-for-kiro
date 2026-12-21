#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Theme follow: mirror the OS light/dark setting into a running agent TUI's live theme file.

Some TUIs choose light or dark once at start. After the OS flips, old tabs keep the wrong colours.
The same TUIs watch a settings file while running, so rewriting that file re-themes every open tab.

  theme_follow.py             sync once, print `unchanged` or `set <light|dark>`
  theme_follow.py --dry-run   print `would set <x>` (or `unchanged`), write nothing
  theme_follow.py --print-env names of terminal colour hints a launcher should unset before starting the TUI
Exit 0 ok; 1 failure (stderr starts `NOT EXECUTED:`), so a scheduler tick never crash-loops.

Rules: the file is read as JSON (missing, unreadable or a non-object counts as empty). If the variant
at variant_key_path and the base_key value already equal the wanted appearance, nothing is written
(no mtime change, so no reload). Otherwise both are set, other keys kept, and the file is replaced
atomically (temp file in the same directory, mode 0600, rename). Appearance adapters: `macos`
(`defaults read -g AppleInterfaceStyle`, 5 s timeout; key absent or any value but Dark means light),
`env` (THEME_APPEARANCE), `none` (NOT EXECUTED, nothing to follow). No network, no shell; writes only
the one configured file. Run it from a 5 s scheduler (a launchd job or a systemd user timer; example
unit text is in the B2 docs notes, not installed).
Config: config/theme.json (HARNESS_CONFIG_DIR overrides the directory).
Called by: tests/test_theme_follow.py. Stdlib only.

---
type: code
kind: cli
purpose: Keep a running agent TUI on the operating system light or dark setting by rewriting its theme file
status: active
pii: none
tags: [scope/scripts, topic/terminal, topic/theme]
---
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
_DEFAULT = {"appearance_adapter": "macos" if platform.system() == "Darwin" else "none",
            "agent_home_env": "AGENT_HOME", "theme_file": "{agent_home}/theme.json",
            "variant_key_path": ["themes", "default", "variant"], "base_key": "baseTheme",
            "interval_seconds": 5, "unset_env": ["COLORFGBG", "ITERM_PROFILE"]}


def config() -> dict:
    cfg = dict(_DEFAULT)
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "theme.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def theme_path(cfg: dict) -> Path:
    home = os.environ.get(str(cfg["agent_home_env"])) or str(Path.home() / ".agent")
    return Path(str(cfg["theme_file"]).replace("{agent_home}", home))


def read_appearance(cfg: dict) -> str:
    kind = cfg.get("appearance_adapter")
    if kind == "macos":
        try:
            r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True,
                               timeout=5, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise
        return "dark" if r.returncode == 0 and r.stdout.strip().lower() == "dark" else "light"
    if kind == "env":
        v = os.environ.get("THEME_APPEARANCE", "").strip().lower()
        if v not in ("light", "dark"):
            raise ValueError("THEME_APPEARANCE must be light or dark")
        return v
    raise RuntimeError("no appearance adapter configured")


def load(path: Path) -> dict:
    try:
        v = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return v if isinstance(v, dict) else {}


def _get(d: dict, keys: list):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _set(d: dict, keys: list, value) -> None:
    for k in keys[:-1]:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    d[keys[-1]] = value


def write_atomic(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".theme-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def sync(cfg: dict, appearance: str, dry_run: bool = False) -> str:
    path = theme_path(cfg)
    data = load(path)
    keys = [str(k) for k in cfg["variant_key_path"]]
    base = str(cfg["base_key"])
    if _get(data, keys) == appearance and data.get(base) == appearance:
        return "unchanged"
    if not dry_run:
        _set(data, keys, appearance)
        data[base] = appearance
        write_atomic(path, data)
    return f"{'would set' if dry_run else 'set'} {appearance}"


def main(argv: list[str] | None = None, appearance_fn=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--print-env", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 1
    try:
        cfg = config()
        if a.print_env:
            print("\n".join(str(n) for n in cfg["unset_env"]))
            return 0
        appearance = (appearance_fn or read_appearance)(cfg) if appearance_fn else read_appearance(cfg)
        if appearance not in ("light", "dark"):
            raise ValueError(f"unexpected appearance {appearance!r}")
        print(sync(cfg, appearance, a.dry_run))
        return 0
    except Exception as e:  # a scheduler tick must never crash-loop
        print(f"NOT EXECUTED: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
