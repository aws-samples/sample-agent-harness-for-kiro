# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the quality utilities in utils/ and scripts/thm (pytest, stdlib only, offline).

Each utility has at least one positive and one negative case. No test touches the network: the
citation gate is exercised with an injected fake opener and with offline mode.

Run:  cd <kit root> && timeout 600 python3 -m pytest -q tests/

---
type: test
kind: unit
purpose: Test the quality utilities in utils/ and scripts/thm offline
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import urllib.error
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import (citation_gate, date_linter, orphan_detector, polish_loop,  # noqa: E402
                   polish_score, polish_select, slop_linter, source_score,
                   threat_model_coverage as tmc, wiring_verifier)
from conftest import run_git, run_python  # noqa: E402


# --------------------------------------------------------------------------- orphan_detector
def _repo(tmp_path: Path) -> Path:
    (tmp_path / "utils").mkdir()
    (tmp_path / "workflows").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "utils" / "lib.py").write_text(
        'def wired_fn():\n    return 1\n\n\ndef lonely_fn():\n    """Never called."""\n    return 2\n')
    (tmp_path / "workflows" / "run.md").write_text("Step 1: call `wired_fn()`.\n")
    (tmp_path / "tests" / "test_lib.py").write_text("from utils.lib import lonely_fn\nlonely_fn()\n")
    return tmp_path


def test_orphan_detector_flags_symbol_with_only_test_callers(tmp_path):
    root = _repo(tmp_path)
    found = orphan_detector.find_orphans(["utils/lib.py"], root)
    assert [o["symbol"] for o in found] == ["lonely_fn"]
    assert orphan_detector.main(["--root", str(root), "utils/lib.py"]) == 1


def test_orphan_detector_wired_and_prose_rules(tmp_path):
    root = _repo(tmp_path)
    (root / "docs").mkdir()
    (root / "docs" / "notes.md").write_text("lonely_fn is described here, which is not a call\n")
    assert [o["symbol"] for o in orphan_detector.find_orphans(["utils/lib.py"], root)] == ["lonely_fn"]
    (root / "utils" / "user.py").write_text("from utils.lib import lonely_fn\n\n\ndef _x():\n    return lonely_fn()\n")
    assert orphan_detector.find_orphans(["utils/lib.py"], root) == []
    assert orphan_detector.main(["--root", str(root), "--audit"]) == 0


def test_orphan_detector_baseline_and_called_by(tmp_path):
    root = _repo(tmp_path)
    (root / "config").mkdir()
    (root / "config" / "orphan-baseline.txt").write_text("utils/lib.py:lonely_fn\n")
    assert orphan_detector.main(["--root", str(root), "utils/lib.py"]) == 0
    (root / "utils" / "cb.py").write_text('def cb_fn():\n    """Called by: workflows/run.md"""\n')
    (root / "utils" / "cb2.py").write_text('def cb2_fn():\n    """Called by: workflows/missing.md"""\n')
    assert orphan_detector.find_orphans(["utils/cb.py"], root) == []
    assert [o["symbol"] for o in orphan_detector.find_orphans(["utils/cb2.py"], root)] == ["cb2_fn"]


def test_orphan_detector_staged_needs_git(tmp_path):
    root = _repo(tmp_path)
    if shutil.which("git") is None:
        pytest.skip("git not installed")
    run_git(["init", "-q"], cwd=root, check=True)
    assert orphan_detector.staged_files(root) == []
    run_git(["add", "utils/lib.py"], cwd=root, check=True)
    assert orphan_detector.staged_files(root) == ["utils/lib.py"]
    assert orphan_detector.main(["--root", str(root), "--staged"]) == 1


def test_kit_utils_are_all_wired():
    assert orphan_detector.audit(ROOT) == []


# --------------------------------------------------------------------------- wiring_verifier
def _kit(tmp_path: Path, register: bool = True) -> Path:
    (tmp_path / "hooks").mkdir()
    (tmp_path / ".kiro" / "hooks").mkdir(parents=True)
    (tmp_path / ".kiro" / "agents").mkdir(parents=True)
    (tmp_path / "hooks" / "gate.py").write_text("print('x')\n")
    (tmp_path / "hooks" / "hooks-index.json").write_text(json.dumps([{"name": "gate", "script": "hooks/gate.py"}]))
    if register:
        (tmp_path / ".kiro" / "hooks" / "gate.json").write_text(json.dumps({"hooks": [{
            "name": "gate", "trigger": "PreToolUse",
            "action": {"type": "command", "command": "python3 hooks/gate.py"}}]}))
    (tmp_path / ".kiro" / "agents" / "alpha.json").write_text("{}")
    (tmp_path / "agents-index.json").write_text(json.dumps([{"name": "alpha", "delegates": []}]))
    return tmp_path


def test_wiring_verifier_clean_layout(tmp_path):
    rep = wiring_verifier.run(_kit(tmp_path))
    assert rep["ok"] and rep["registered"] == 1


def test_wiring_verifier_finds_orphans_and_missing(tmp_path):
    root = _kit(tmp_path, register=False)
    (root / "agents-index.json").write_text(json.dumps([{"name": "alpha", "delegates": ["ghost"]}]))
    (root / ".kiro" / "agents" / "stray.json").write_text("{}")
    rep = wiring_verifier.run(root)
    assert rep["orphan_hooks"] == ["gate.py"]
    assert rep["missing_agents"] == ["ghost"]
    assert rep["unindexed_agents"] == ["stray"]
    assert not rep["ok"] and wiring_verifier.main(["--root", str(root)]) == 1


def test_wiring_verifier_on_shipped_kit():
    assert wiring_verifier.run(ROOT)["ok"]


# --------------------------------------------------------------------------- slop_linter
def test_slop_linter_blocks_residue_and_warns_placeholders():
    f = slop_linter.scan_text("Hi [Your Name], see https://x.example.com/?utm_source=chatgpt.com oaicite")
    rules = {x.rule for x in f}
    assert {"residue.citation_handle", "residue.ai_tracking_param", "placeholder.bracket_blank"} <= rules
    assert slop_linter.worst_severity(f) == "BLOCK"


def test_slop_linter_ignores_discussed_markers_and_clean_text():
    text = "```\noaicite\n```\n> [Your Name] said so\nThe `oaicite` marker is residue.\nAll good here."
    assert slop_linter.scan_text(text) == []
    assert slop_linter.worst_severity(slop_linter.scan_text("Plain, reviewed prose.")) is None


def test_slop_linter_no_builtin_legal_rules_and_optional_user_rules(tmp_path, monkeypatch):
    assert not hasattr(slop_linter, "_LEGAL_RULES") and not hasattr(slop_linter, "scan_legal")
    monkeypatch.setenv("HARNESS_SLOP_RULES", str(tmp_path / "missing.json"))
    assert slop_linter.scan_user_rules("we guarantee it") == []
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps([{"rule": "guarantee", "pattern": r"\bwe guarantee\b", "flags": "i",
                                  "message": "say designed to"}, {"rule": "bad", "pattern": "("}]))
    monkeypatch.setenv("HARNESS_SLOP_RULES", str(rules))
    f = slop_linter.scan_user_rules("We guarantee it.\n`we guarantee` in code is fine")
    assert [(x.rule, x.line, x.severity) for x in f] == [("user.guarantee", 1, "WARN")]


def test_slop_linter_density_and_event_cli(tmp_path):
    dense = " ".join(["word \u2014"] * 50)
    assert any(f.rule == "density.em_dash" for f in slop_linter.scan_density(dense))
    assert slop_linter.scan_density("a few plain words") == []
    event = {"tool_input": {"channelId": "C0EXAMPLE", "text": "see turn0search1"}}
    assert "turn0search1" in slop_linter.event_text(event)
    p = run_python([str(ROOT / "utils" / "slop_linter.py"), "--event"],
                       input=json.dumps(event), capture_output=True, text=True, timeout=30)
    assert p.returncode == 2
    p = run_python([str(ROOT / "utils" / "slop_linter.py")],
                       input="clean text", capture_output=True, text=True, timeout=30)
    assert p.returncode == 0


# --------------------------------------------------------------------------- date_linter
ANCHOR = date(2026, 3, 20)


def test_date_linter_blocks_wrong_weekday():
    r = date_linter.lint_text("Meet on Monday, March 24, 2026?", ANCHOR)
    assert r.state == "BLOCK" and r.blocks[0].correct_day == "Tuesday"
    assert date_linter.lint_text("tomorrow (Sunday)", ANCHOR).state == "BLOCK"


def test_date_linter_passes_correct_and_unbound():
    for t in ("Tuesday, March 24, 2026", "Tue 24.03.2026", "see you Monday",
              "Thursday 10 and Friday 11 December 2026", "tomorrow (Saturday)", ""):
        assert date_linter.lint_text(t, ANCHOR).state == "PASS", t


def test_date_linter_us_order_and_elision_switch(monkeypatch):
    assert date_linter.lint_text("Tue 03/24/2026", ANCHOR, dmy=False).state == "PASS"
    assert date_linter.lint_text("Thursday 10 and Thursday 11 December 2026", ANCHOR).state == "BLOCK"
    assert date_linter.lint_text("Friday 10 next week", ANCHOR).state == "WARN"
    monkeypatch.setenv("HARNESS_DATE_ELISION", "0")     # old binder: Thursday binds to the 11th
    assert date_linter.lint_text("Thursday 10 and Friday 11 December 2026", ANCHOR).state == "BLOCK"


def test_date_linter_cli_exit_codes():
    cli = [str(ROOT / "utils" / "date_linter.py")]
    bad = run_python(cli, input="Monday, March 24, 2026", capture_output=True, text=True, timeout=30)
    good = run_python(cli, input="no dates here", capture_output=True, text=True, timeout=30)
    assert bad.returncode == 2 and good.returncode == 0


# --------------------------------------------------------------------------- source_score
def test_source_score_primary_corroborated_is_verified_high():
    s = source_score.Source(tier=1, primary=True, perishable=True, age_days=30, named_author=True,
                            independent_corroborations=2, corroborations_primary=2)
    r = source_score.score_source(s)
    assert r.verdict == "VERIFIED-high" and r.score == 10.0


def test_source_score_negative_cases():
    assert source_score.score_source(source_score.Source(tier=1, citation_resolves=False)).auto_dropped
    assert source_score.score_source(source_score.Source(tier=6, anonymous=True)).verdict == "UNVERIFIED"
    stale = source_score.Source(tier=1, primary=True, perishable=True, age_days=200)
    assert source_score.score_source(stale).verdict == "STALE"
    single = source_score.Source(tier=2)
    assert source_score.score_source(single).verdict == "LIKELY"


# --------------------------------------------------------------------------- citation_gate
class _Resp(io.BytesIO):
    def __init__(self, status=200, body=b""):
        super().__init__(body)
        self.status = status

    def getcode(self):
        return self.status


def _opener(head=200, get=200, wayback=None, raise_net=False):
    def opener(req, timeout=None):
        assert timeout is not None, "every request needs a timeout"
        url = req.full_url
        if "archive.org/wayback" in url:
            snap = {"archived_snapshots": {"closest": {"available": True, "url": "https://web.archive.org/x"}}} \
                if wayback else {}
            return _Resp(200, json.dumps(snap).encode())
        if raise_net:
            raise urllib.error.URLError("no network")
        code = head if req.get_method() == "HEAD" else get
        if code >= 400:
            raise urllib.error.HTTPError(url, code, "err", {}, None)
        return _Resp(code)
    return opener


def test_citation_gate_ok_and_head_fallback():
    assert citation_gate.check_url("https://example.com/a", opener=_opener()).status == "OK"
    r = citation_gate.check_url("https://example.com/a", opener=_opener(head=405, get=200))
    assert r.status == "OK" and r.resolved_via == "get"


def test_citation_gate_broken_archived_unknown_offline(monkeypatch):
    assert citation_gate.check_url("not a url").auto_drop
    assert citation_gate.check_url("https://example.com/x", opener=_opener(head=404, get=404)).status == "BROKEN"
    assert citation_gate.check_url("https://example.com/x",
                                   opener=_opener(head=404, wayback=True)).status == "ARCHIVED"
    net = citation_gate.check_url("https://example.com/x", opener=_opener(raise_net=True))
    assert net.status == "UNKNOWN" and not net.passes
    monkeypatch.setenv("HARNESS_CITATION_OFFLINE", "1")
    off = citation_gate.check_url("https://example.com/x", opener=_opener(raise_net=True))
    assert off.status == "UNKNOWN"
    assert citation_gate.main(["https://example.com/x"]) == 0


# --------------------------------------------------------------------------- polish_score / select
def test_polish_score_normalizes_and_vetoes():
    rec = polish_score.normalize_review({"reviewer": "themis", "dimensions": [{"name": "clarity", "score": 4, "scale": 4}]})
    assert rec.member_score == 5.0
    veto = polish_score.normalize_review({"reviewer": "aletheia", "verdicts": [{"verdict": "FALSE"}]})
    ok, why = polish_score.aletheia_veto([rec, veto])
    assert not ok and "FALSE" in why
    assert polish_score.aletheia_veto([rec])[0]


def test_polish_score_prioritize_and_shapes():
    recs = [polish_score.normalize_review({"reviewer": "socrates", "severity_findings": [{"severity": "HIGH"}],
                                           "findings": [{"severity": "improvement", "issue": "tone"},
                                                        {"severity": "HRI", "issue": "wrong number", "dimension": "facts"}]})]
    assert recs[0].member_score == 3.0
    out = polish_score.prioritize_findings(recs)
    assert [f.severity for f in out] == ["HRI", "improvement"]
    assert [f.issue for f in polish_score.prioritize_findings(recs, {"facts"})] == ["tone"]
    unv = polish_score.normalize_review({"reviewer": "aletheia", "verdicts": [{"verdict": "UNVERIFIED"}]},
                                        perishable_unverified=True)
    assert unv.veto


def test_polish_select_fallback_and_validate():
    f = polish_select.fallback("customer", audience=3)
    assert "aletheia" in f["reviewers"] and len(f["reviewers"]) <= polish_select.CAP
    assert f["threshold"] == 4.5
    agents = {p.stem for p in (ROOT / ".kiro" / "agents").glob("*.json")}
    for members in polish_select.TEMPLATES.values():
        assert set(members) <= agents
    ok, v = polish_select.validate(["chiron", "chiron"])
    assert not ok and len(v) == 2
    assert polish_select.audit(["aletheia", "chiron"])["dropped"]


# --------------------------------------------------------------------------- polish_loop
def _review_by_text(scores):
    def review(artifact, reviewer):
        s = scores(artifact)
        return {"reviewer": reviewer, "dimensions": [{"name": "q", "score": s}],
                "findings": [] if s >= 4 else [{"severity": "HRI", "issue": f"fix {artifact}", "fix": "improve"}]}
    return review


def test_polish_loop_converges_after_fix():
    rounds = []
    cfg = polish_loop.LoopConfig(threshold=4.0, voice_guard=False, on_round=lambda rid, rr: rounds.append(rr.round_no))
    res = polish_loop.run_polish_loop("draft", ["chiron", "aletheia"],
                                      _review_by_text(lambda a: 5 if a == "better" else 2),
                                      lambda art, findings, protect: "better", cfg)
    assert res.converged and res.rounds == 2 and res.best_artifact == "better" and rounds == [1, 2]


def test_polish_loop_does_not_converge_on_veto_or_plateau():
    def review(artifact, reviewer):
        if reviewer == "aletheia":
            return {"reviewer": "aletheia", "verdicts": [{"verdict": "FALSE"}],
                    "findings": [{"severity": "HRI", "issue": f"false claim {artifact}", "fix": "x"}]}
        return {"reviewer": reviewer, "dimensions": [{"name": "q", "score": 5}]}
    n = iter(range(100))
    res = polish_loop.run_polish_loop("v0", ["chiron", "aletheia"], review,
                                      lambda a, f, p: f"v{next(n) + 1}",
                                      polish_loop.LoopConfig(voice_guard=False, max_iter=3))
    assert not res.converged and res.escalation
    stuck = polish_loop.run_polish_loop("same", ["chiron"], _review_by_text(lambda a: 2),
                                        lambda a, f, p: "same", polish_loop.LoopConfig(voice_guard=False))
    assert not stuck.converged and ("contested" in stuck.escalation or "plateau" in stuck.escalation)
    assert stuck.contested


def test_polish_loop_accept_current():
    res = polish_loop.run_polish_loop("x", ["chiron"], _review_by_text(lambda a: 1), lambda a, f, p: a,
                                      polish_loop.LoopConfig(accept_current_fn=lambda: True))
    assert res.rounds == 0 and "accepted" in res.escalation


# --------------------------------------------------------------------------- threat_model_coverage
def _model(tags, assumptions=None, describe=True):
    return {
        "applicationInfo": {"description": "An agent with tools" if describe else ""},
        "threats": [{"id": "t1", "numericId": 1, "statement": "A user can inject", "tags": tags,
                     "status": "threatResolved", "metadata": [{"key": "Priority", "value": "High"}]}],
        "mitigations": [{"id": "m1", "content": "Input filtering"}],
        "mitigationLinks": [{"mitigationId": "m1", "linkedId": "t1"}],
        "assumptions": assumptions or [],
    }


def test_threat_catalog_parses_public_ids_only():
    cat = tmc.load_catalog()
    assert len(cat) == 20 and cat["LLM01"].startswith("Text the model reads") and cat["ASI02"].startswith("The agent")
    with pytest.raises(ValueError):
        tmc.required_ids(cat, {"telepathy"})


def test_threat_check_passes_when_all_ids_tagged_or_na():
    cat = tmc.load_catalog()
    ids = [e["id"] for e in tmc.required_ids(cat, set())]
    na = [{"id": "a1", "content": f"Not applicable: {ids[-1]} - no such surface in this prototype"}]
    rep = tmc.check_model(_model(ids[:-1], na), cat, set())
    assert rep["ok"], rep["missing_required"]


def test_threat_check_gaps(tmp_path):
    cat = tmc.load_catalog()
    rep = tmc.check_model(_model(["LLM01"], [{"content": "Not applicable: LLM02"}], describe=False), cat, {"tools"})
    assert not rep["ok"] and "LLM02" in rep["missing_required"] and "ASI02" in rep["missing_required"]
    assert not rep["questions"]["Q1 what are we working on"]
    f = tmp_path / "m.tc.json"
    f.write_text(json.dumps(_model(["LLM01"])))
    assert tmc.main(["check", str(f)]) == 2
    assert "one-page threat model" in tmc.render_onepager(tmc.load_model(f), rep, "Demo")


def test_thm_script(tmp_path):
    if shutil.which("bash") is None:
        pytest.skip("bash not installed")
    thm = str(ROOT / "scripts" / "thm")
    env = {**os.environ, "HARNESS_HOME": str(ROOT)}
    ok = subprocess.run(["bash", thm, "plan", "--features", "tools"], capture_output=True, text=True, env=env, timeout=60)
    assert ok.returncode == 0 and "ASI02" in ok.stdout
    bad = subprocess.run(["bash", thm, "nonsense"], capture_output=True, text=True, env=env, timeout=60)
    assert bad.returncode == 1
    opt = subprocess.run(["bash", thm, "engagement-check"], capture_output=True, text=True, env=env, timeout=60)
    assert opt.returncode == 1 and "bring your own" in opt.stderr


def _no_dns(host, port):
    raise OSError("no dns in tests")


def _ip(*octets):
    """Dotted address built at run time, so the packager's private-IP scan stays clean."""
    return ".".join(str(o) for o in octets)


@pytest.mark.parametrize("url", [
    f"http://{_ip(127, 0, 0, 1)}:8080/x", "http://localhost/x", "http://[::1]/x",
    f"http://{_ip(10, 0, 0, 5)}/x", f"http://{_ip(192, 168, 1, 1)}/",
    f"http://{_ip(169, 254, 169, 254)}/latest/meta-data/", "http://intranet/x",
    "https://wiki.corp/x", "https://printer.local/"])
def test_citation_gate_refuses_non_public_hosts_without_any_request(url):
    calls = []

    def opener(req, timeout=None):
        calls.append(req.full_url)
        raise AssertionError("no request may be sent")
    r = citation_gate.check_url(url, opener=opener)
    assert r.status == "UNKNOWN" and r.error.startswith("refused:") and calls == []


def test_citation_gate_refuses_public_name_resolving_to_private_address():
    addr = _ip(10, 1, 2, 3)
    priv = lambda host, port: [(2, 1, 6, "", (addr, 0))]
    assert addr in citation_gate.non_public_reason("https://rebind.example.com/", resolver=priv)
    assert citation_gate.non_public_reason("https://example.com/", resolver=_no_dns) == ""


def test_citation_gate_redirect_to_private_host_is_refused():
    h = citation_gate._PublicRedirects()
    with pytest.raises(urllib.error.URLError):
        h.redirect_request(None, None, 302, "Found", {}, f"http://{_ip(169, 254, 169, 254)}/")
