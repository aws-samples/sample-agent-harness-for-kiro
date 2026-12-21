# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for scripts/theme_follow.py (spec 45).

---
type: code
kind: test
purpose: Prove the theme file follows the OS appearance, atomically and only when it changes
status: active
pii: none
tags: [scope/tests, topic/theme]
---
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("theme_follow", Path(__file__).resolve().parent.parent / "scripts" / "theme_follow.py")
tf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tf)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    home = tmp_path / "agent"
    home.mkdir()
    monkeypatch.setenv("AGENT_HOME", str(home))
    d = tmp_path / "cfg"
    d.mkdir()
    (d / "theme.json").write_text(json.dumps({"appearance_adapter": "env"}))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(d))
    monkeypatch.setenv("THEME_APPEARANCE", "light")
    return home / "theme.json"


def test_rewrites_dark_to_light_keeps_keys(env, capsys):
    env.write_text(json.dumps({"keep": 1, "baseTheme": "dark", "themes": {"default": {"variant": "dark", "x": 2}}}))
    assert tf.main([]) == 0
    assert capsys.readouterr().out.strip() == "set light"
    d = json.loads(env.read_text())
    assert d["baseTheme"] == "light" and d["themes"]["default"] == {"variant": "light", "x": 2} and d["keep"] == 1
    assert oct(env.stat().st_mode & 0o777) == "0o600"


def test_unchanged_keeps_mtime_and_second_run(env, capsys):
    tf.main([])
    capsys.readouterr()
    m = env.stat().st_mtime_ns
    assert tf.main([]) == 0
    assert capsys.readouterr().out.strip() == "unchanged" and env.stat().st_mtime_ns == m


def test_half_matching_file_is_rewritten(env):
    env.write_text(json.dumps({"baseTheme": "light", "themes": {"default": {"variant": "dark"}}}))
    tf.main([])
    assert json.loads(env.read_text())["themes"]["default"]["variant"] == "light"


def test_missing_file_created(env):
    assert not env.exists()
    tf.main([])
    assert json.loads(env.read_text()) == {"baseTheme": "light", "themes": {"default": {"variant": "light"}}}


def test_json_list_treated_empty(env):
    env.write_text("[1, 2]")
    assert tf.main([]) == 0
    assert json.loads(env.read_text())["baseTheme"] == "light"


def test_dry_run_no_write(env, capsys):
    assert tf.main(["--dry-run"]) == 0
    assert capsys.readouterr().out.strip() == "would set light" and not env.exists()


def test_adapter_raises_exit_1(env, capsys):
    def boom(cfg):
        raise OSError("no defaults")
    assert tf.main([], appearance_fn=boom) == 1
    assert capsys.readouterr().err.startswith("NOT EXECUTED: OSError")


def test_bad_env_value_and_none_adapter_not_executed(env, monkeypatch, capsys):
    monkeypatch.setenv("THEME_APPEARANCE", "purple")
    assert tf.main([]) == 1 and "NOT EXECUTED" in capsys.readouterr().err
    (Path(os.environ["HARNESS_CONFIG_DIR"]) / "theme.json").write_text(json.dumps({"appearance_adapter": "none"}))
    assert tf.main([]) == 1 and "NOT EXECUTED" in capsys.readouterr().err


def test_interrupted_write_keeps_original(env, monkeypatch, capsys):
    env.write_text(json.dumps({"baseTheme": "dark", "themes": {"default": {"variant": "dark"}}}))
    monkeypatch.setattr(tf.os, "replace", lambda a, b: (_ for _ in ()).throw(OSError("killed")))
    assert tf.main([]) == 1
    assert json.loads(env.read_text())["baseTheme"] == "dark"
    assert [p.name for p in env.parent.iterdir()] == ["theme.json"]  # temp file cleaned


def test_macos_adapter_reading(monkeypatch):
    class R:
        def __init__(self, rc, out):
            self.returncode, self.stdout = rc, out
    cfg = {"appearance_adapter": "macos"}
    monkeypatch.setattr(tf.subprocess, "run", lambda *a, **k: R(0, "Dark\n"))
    assert tf.read_appearance(cfg) == "dark"
    monkeypatch.setattr(tf.subprocess, "run", lambda *a, **k: R(1, ""))
    assert tf.read_appearance(cfg) == "light"
    monkeypatch.setattr(tf.subprocess, "run", lambda *a, **k: R(0, "Weird"))
    assert tf.read_appearance(cfg) == "light"


def test_print_env(env, capsys):
    assert tf.main(["--print-env"]) == 0
    assert capsys.readouterr().out.split() == ["COLORFGBG", "ITERM_PROFILE"]
