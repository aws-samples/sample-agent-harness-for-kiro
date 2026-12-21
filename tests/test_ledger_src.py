# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the ledger `src` default (spec 51 part C).

Temp dirs and synthetic data only.

---
type: code
kind: test
purpose: Cover the default source of a ledger item taken from an environment variable, and linking by external reference
status: active
pii: none
tags: [scope/tests, topic/ledger]
---
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import ledger  # noqa: E402


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LEDGER_DIR", str(tmp_path / "ledger"))
    monkeypatch.delenv("HARNESS_SESSION", raising=False)
    cfgp = tmp_path / "ledger.json"
    monkeypatch.setenv("HARNESS_LEDGER_CONFIG", str(cfgp))
    return cfgp


def set_cfg(cfgp, **kw):
    cfgp.write_text(json.dumps(kw))


def open_cli(*args):
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = ledger.main(["open", "--title", "t", *args])
    assert rc == 0
    return buf.getvalue().strip()


def src_of(item):
    return ledger.items()[item]["src"]


def test_1_flag_false_gives_cli(env, monkeypatch):
    set_cfg(env, default_src_from_env=False, src_env="HARNESS_SESSION")
    monkeypatch.setenv("HARNESS_SESSION", "sess-a")
    assert src_of(open_cli()) == "cli"


def test_2_flag_true_var_set(env, monkeypatch):
    set_cfg(env, default_src_from_env=True, src_env="HARNESS_SESSION")
    monkeypatch.setenv("HARNESS_SESSION", "sess-a")
    assert src_of(open_cli()) == "sess-a"


def test_3_flag_true_var_unset(env):
    set_cfg(env, default_src_from_env=True, src_env="HARNESS_SESSION")
    assert src_of(open_cli()) == "cli"


def test_4_explicit_src_wins(env, monkeypatch):
    set_cfg(env, default_src_from_env=True, src_env="HARNESS_SESSION")
    monkeypatch.setenv("HARNESS_SESSION", "sess-a")
    assert src_of(open_cli("--src", "other")) == "other"


def test_5_broken_config_gives_cli(env, monkeypatch):
    env.write_text("{not json")
    monkeypatch.setenv("HARNESS_SESSION", "sess-a")
    assert src_of(open_cli()) == "cli"
    set_cfg(env, default_src_from_env="yes", src_env=["x"])
    assert src_of(open_cli()) == "cli"


def test_6_existing_item_linked_with_resolved_src(env, monkeypatch):
    set_cfg(env, default_src_from_env=True, src_env="HARNESS_SESSION")
    monkeypatch.setenv("HARNESS_SESSION", "sess-a")
    first = open_cli("--xref", "ext:42")
    monkeypatch.setenv("HARNESS_SESSION", "sess-b")
    second = open_cli("--xref", "ext:42")
    assert second == first
    it = ledger.items()[first]
    assert it["src"] == "sess-a" and it["links"] == ["sess-b"]
    assert len(ledger.items()) == 1


def test_6b_done_item_is_not_linked(env):
    set_cfg(env)
    first = open_cli("--xref", "ext:9")
    ledger.append(first, "done", {"evidence": "x", "gate": "legacy"})
    assert open_cli("--xref", "ext:9") != first


def test_resolve_src_trims_and_caps(env):
    assert ledger.resolve_src("  x  ") == "x"
    assert len(ledger.resolve_src("y" * 500)) == 80
