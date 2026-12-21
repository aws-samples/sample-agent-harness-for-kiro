# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Round 10 regression tests: probe_models refuses to send the bearer key over plain http to a non-loopback host,
and remote_run.spawn refuses a local scp path that starts with a dash.

---
type: test
kind: unit
purpose: Regression tests for the cleartext-key refusal in probe_models and the scp local-path dash guard
status: active
date: 2026-12-21
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "adapters" / "opencode"))
sys.path.insert(0, str(ROOT / "utils"))
import probe_models as pm  # noqa: E402
import remote_run as rr  # noqa: E402


class Boom(Exception):
    pass


@pytest.fixture()
def no_network(monkeypatch):
    def fake(*a, **k):
        raise Boom("network was reached")
    monkeypatch.setattr(pm.urllib.request, "urlopen", fake)


@pytest.mark.parametrize("base", ["http://llm.example.net:4000", "http://10.1.2.3/v1", "http://example.net"])
def test_plain_http_to_remote_host_is_refused(no_network, base):
    with pytest.raises(ValueError) as e:
        pm.post(base, "k", {})
    assert "loopback" in str(e.value) and "https" in str(e.value)


@pytest.mark.parametrize("base", ["http://localhost:4000", "http://127.0.0.1:4000", "http://[::1]:4000",
                                  "https://llm.example.net"])
def test_loopback_http_and_https_still_reach_the_network(no_network, base):
    with pytest.raises(Boom):
        pm.post(base, "k", {})


def test_probe_reports_the_refusal_without_sending(no_network):
    ok, detail, _ = pm.probe("http://llm.example.net", "k", "m")
    assert not ok and "loopback" in detail


def test_main_exits_3_on_refused_base(no_network, monkeypatch, capsys):
    monkeypatch.setenv("LITELLM_BASE_URL", "http://llm.example.net")
    monkeypatch.setenv("LITELLM_API_KEY", "k")
    assert pm.main(["m"]) == 3
    assert "loopback" in capsys.readouterr().out


def test_scp_local_path_with_leading_dash_is_refused(monkeypatch):
    monkeypatch.setattr(rr.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(Boom("spawned")))
    head = ["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-q"]
    rid = "/scratch/rr-0123456789ab.sh"
    with pytest.raises(PermissionError):
        rr.spawn(head + ["-oProxyCommand=x", "h:" + rid])
    with pytest.raises(Boom):  # a normal path still reaches the spawn
        rr.spawn(head + ["scripts/local.sh", "h:" + rid])


# ---- check_opencode.py applies the same rule before it sends the key ------------------------------
@pytest.fixture()
def oc(monkeypatch):
    import check_opencode
    monkeypatch.setattr(check_opencode.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setenv("LITELLM_API_KEY", "k")
    def fake(*a, **k):
        raise Boom("network was reached")
    monkeypatch.setattr(check_opencode.urllib.request, "urlopen", fake)
    return check_opencode


@pytest.mark.parametrize("base", ["http://llm.example.net:4000", "http://10.1.2.3/v1"])
def test_check_opencode_refuses_plain_http_to_remote_host(oc, monkeypatch, base):
    monkeypatch.setenv("LITELLM_BASE_URL", base)
    msg = oc.preflight("litellm")
    assert msg and "loopback" in msg and "https" in msg, msg  # refused, urlopen never called (Boom would show)


def test_check_opencode_loopback_http_reaches_the_network(oc, monkeypatch):
    monkeypatch.setenv("LITELLM_BASE_URL", "http://127.0.0.1:4000")
    msg = oc.preflight("litellm")
    assert msg and "not reachable" in msg and "network was reached" in msg
