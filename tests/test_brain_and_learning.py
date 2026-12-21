# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the brain, brain_search and the learning loop (stdlib + pytest only).

Run: python3 -m pytest -q tests/test_brain_and_learning.py

---
type: test
kind: unit
purpose: Test the brain, brain_search and the learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SRC))

from learning import instincts, promote, review, schema  # noqa: E402
from learning.config import load_config  # noqa: E402
from learning.observe import log_observation, observation_from_payload  # noqa: E402
sys.path.insert(0, str(SRC / "tools"))
import brain_search  # noqa: E402

BRAIN = SRC / "brain"


def _cfg(tmp_path: Path, enabled: bool, **overrides) -> dict:
    """A config rooted in tmp_path, seeded with the shipped learned rules."""
    (tmp_path / "learning" / "learned").mkdir(parents=True)
    shutil.copy(SRC / "learning" / "learned" / "global.md", tmp_path / "learning" / "learned" / "global.md")
    cfg = json.loads((SRC / "learning" / "config.json").read_text())
    cfg.update(enabled=enabled, **overrides)
    (tmp_path / "learning" / "config.json").write_text(json.dumps(cfg))
    return load_config(tmp_path)


def _write_obs(cfg: dict, rows: list) -> None:
    p = Path(cfg["_root"]) / cfg["paths"]["observations"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


SYNTHETIC_OBS = (
    [{"timestamp": "2026-01-15T10:00:00Z", "tool": "post_message", "input": "{}", "outcome": "ok"},
     {"timestamp": "2026-01-15T10:01:00Z", "tool": "user_prompt", "input": "No, that's not the thread I meant", "outcome": "ok"}] * 3
    + [{"timestamp": "2026-01-15T11:00:00Z", "tool": "deploy_stack", "input": "{}", "outcome": "error", "error": "denied"}] * 3
    + [{"timestamp": "2026-01-15T11:05:00Z", "tool": "deploy_stack", "input": "{}", "outcome": "ok"}]
)


# ---- brain_search ----

def test_brain_search_finds_example_note():
    hits = brain_search.search(str(BRAIN), "feature request cost attribution tracker")
    paths = [h["path"] for h in hits]
    assert any(p.endswith("examples/feature-request-card.md") for p in paths), paths
    top = hits[0]
    assert set(top) >= {"path", "title", "score", "snippet"} and top["score"] > 0


def test_brain_search_skips_pii_high_and_low(tmp_path):
    (tmp_path / "public.md").write_text("---\ndate: 2026-01-01\ntype: reference\npii: none\ntags: [x]\n---\n# Public\nzebra pattern\n")
    (tmp_path / "secret.md").write_text("---\ndate: 2026-01-01\ntype: person\npii: high\ntags: [x]\n---\n# Secret\nzebra pattern\n")
    (tmp_path / "contact.md").write_text("---\ndate: 2026-01-01\ntype: person\npii: low\ntags: [x]\n---\n# Contact\nzebra pattern\n")
    (tmp_path / "unlabelled.md").write_text("# Unlabelled\nzebra pattern\n")
    hits = brain_search.search(str(tmp_path), "zebra pattern")
    assert [h["path"] for h in hits] == ["public.md"]


def test_brain_search_cli_outputs_json(capsys):
    assert brain_search.main(["instinct merit gate", "--root", str(BRAIN), "--limit", "3"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, list) and len(out) <= 3 and out


# ---- learning loop ----

def test_observe_maps_v3_payload_and_unwraps_tool_call():
    row = observation_from_payload({"hook_event_name": "postToolUse", "tool_name": "tool_call",
                                    "tool_input": {"tool_id": "tool::chat::post_message", "arguments": {"text": "hi"}},
                                    "tool_response": {"isError": True, "error": "boom"}})
    assert row["tool"] == "post_message" and row["outcome"] == "error"
    prompt = observation_from_payload({"hook_event_name": "userPromptSubmit", "prompt": "no, wrong file"})
    assert prompt["tool"] == "user_prompt"


def test_instinct_pipeline_creates_pending_instinct(tmp_path):
    cfg = _cfg(tmp_path, enabled=True)
    _write_obs(cfg, SYNTHETIC_OBS)
    result = instincts.run(cfg)
    assert result["written"] >= 1
    pending = list((tmp_path / "learning" / "state" / "pending").glob("*.json"))
    assert len(pending) == 1
    cands = json.loads(pending[0].read_text())["instincts"]
    patterns = {c["pattern"] for c in cands}
    assert "correction:post_message" in patterns and "error_prone:deploy_stack" in patterns
    for c in cands:
        assert c["trigger"].startswith("When") and c["do"] and 0.3 <= c["confidence"] <= 0.95
    state = json.loads((tmp_path / "logs" / "instinct-state.json").read_text())
    assert state["correction:post_message"]["lineage"]["decision"] == "admit"


def test_pending_cap_is_enforced(tmp_path):
    cfg = _cfg(tmp_path, enabled=True, max_pending=1)
    _write_obs(cfg, SYNTHETIC_OBS)
    result = instincts.run(cfg)
    assert result["written"] == 1 and result["dropped"] >= 1
    assert instincts.run(cfg)["written"] == 0  # queue full


def test_loop_off_produces_nothing(tmp_path):
    cfg = _cfg(tmp_path, enabled=False)
    _write_obs(cfg, SYNTHETIC_OBS)
    assert instincts.run(cfg)["written"] == 0
    assert instincts.analyze(cfg) == []
    assert promote.process_pending(cfg, apply=True) == []
    assert log_observation({"tool": "x"}, cfg) is False
    assert not (tmp_path / "learning" / "state").exists()
    assert not (tmp_path / "logs" / "instinct-state.json").exists()


def test_shipped_config_has_loop_off():
    cfg = json.loads((SRC / "learning" / "config.json").read_text())
    assert cfg["enabled"] is False and cfg["max_pending"] > 0


def test_promote_dry_run_then_apply(tmp_path):
    cfg = _cfg(tmp_path, enabled=True)
    _write_obs(cfg, SYNTHETIC_OBS)
    instincts.run(cfg)
    learned = tmp_path / "learning" / "learned" / "global.md"
    before = learned.read_text()
    decisions = promote.process_pending(cfg, apply=False)
    assert decisions and learned.read_text() == before  # dry run writes nothing
    # Changed by the T007 fix: --apply needs explicit per-candidate approval ids.
    assert all(not d["applied"] for d in promote.process_pending(cfg, apply=True))
    assert learned.read_text() == before  # --apply without ids writes nothing
    accept = [d["id"] for d in decisions if d["decision"] == "accept"]
    other = [d["id"] for d in decisions if d["decision"] != "accept"]
    promote.process_pending(cfg, apply=True, approve=accept, reject=other)
    doc = schema.parse_file(learned)
    assert any("post_message" in i.trigger for i in doc.auto_learned())
    assert not list((tmp_path / "learning" / "state" / "pending").glob("*.json"))  # archived
    assert list((tmp_path / "learning" / "state" / "archive").glob("*.json"))


def test_schema_round_trip_is_lossless():
    text = (SRC / "learning" / "learned" / "global.md").read_text()
    doc = schema.parse_file(text)
    assert schema.parse_file(schema.render_file(doc)) == doc
    curated = text.split("## Auto-Learned")[0]
    assert schema.render_file(doc).startswith(curated.rstrip("\n"))
    assert 5 <= schema.active_count(doc)["curated"] <= 10


def test_review_builds_ledger(tmp_path):
    cfg = _cfg(tmp_path, enabled=True)
    _write_obs(cfg, SYNTHETIC_OBS)
    instincts.run(cfg)
    out = review.build(cfg, out_dir=tmp_path / "reports")
    assert out["clusters"] >= 1 and Path(out["ledger"]).exists()
    assert {r["verdict"] for r in out["rows"]} <= {"ENFORCED", "COVERED", "REFINE", "NOISE", "GEM", "GAP"}


# ---- brain hygiene ----

def _md_files():
    roots = [BRAIN, SRC / "learning"]
    return [p for r in roots for p in r.rglob("*.md")]


@pytest.mark.parametrize("path", _md_files(), ids=lambda p: str(p.relative_to(SRC)))
def test_every_brain_note_has_required_frontmatter(path):
    text = path.read_text()
    assert text.startswith("---\n"), "missing frontmatter"
    fm = text[4:text.index("\n---", 4)]
    for key in ("date", "type", "pii", "tags"):
        assert re.search(rf"^{key}:", fm, re.M), f"missing {key}"
    assert re.search(r"^pii:\s*none\s*$", fm, re.M), "pii must be none"
    assert re.search(r"^date:\s*\d{4}-\d{2}-\d{2}\s*$", fm, re.M), "date must be ISO"


def test_brain_has_one_example_per_record_type():
    names = {p.stem for p in (BRAIN / "examples").glob("*.md")}
    expected = {"session-digest", "session-summary", "engagement-log", "customer-request",
                "feature-request-card", "document-index", "document-distill", "deck-card",
                "verified-distill", "ground-truth-from-code", "workspace-map", "team-digest"}
    assert expected <= names
    pulses = {p.stem for p in (BRAIN / "examples" / "pulses").glob("*.md")}
    assert {"calendar-pulse", "mail-pulse", "chat-pulse", "task-radar", "docs-pulse",
            "source-health"} <= pulses


def test_source_health_example_matches_what_the_hooks_read():
    text = (BRAIN / "examples" / "pulses" / "source-health.md").read_text()
    assert re.search(r"^last_synced:\s*\d{4}-\d{2}-\d{2}T", text, re.M)
    flagged = [ln for ln in text.splitlines() if re.search(r"\b(STALE|FAILED)\b", ln)]
    assert flagged and all(ln.startswith("|") for ln in flagged), "only table rows may carry STALE/FAILED"


def test_brain_search_frontmatter_after_leading_licence_comment():
    meta = brain_search.frontmatter("<!-- SAMPLE CODE -->\n---\ntitle: X\npii: none\n---\nbody\n")
    assert meta["pii"] == "none" and meta["title"] == "X"
