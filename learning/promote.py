# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Promote: merit-gate pending candidates; write a rule only for candidates a human approved.

Dry run is the default and changes nothing: it prints one decision per candidate, each with a
stable ``id``. Nothing is promoted unless BOTH hold:

1. ``apply=True`` (CLI ``--apply``), and
2. the candidate's id is in ``approve`` (CLI ``--approve ID`` or ``--interactive``).

``--apply`` without ids changes nothing and only lists. ``reject`` ids are archived without a
rule. Unapproved candidates stay pending. Per candidate the merit gate says:

- **reinforce** a near-duplicate existing rule (similarity >= neardup_threshold),
- **accept** as a new Auto-Learned rule (merit score over the bar; lower bar for high severity;
  there is no novelty shortcut: a very novel candidate still has to clear the bar), or
- **reject** (an approved id the gate rejects is reported, not promoted).

Merit is additive (never a product): novelty, damped frequency ``count/(count+k)``, recency,
severity. At the active-rule cap, new rules are HELD in pending for a reviewed pass; only
reinforcement still applies. Processed pending files are archived, never deleted. Malformed
pending files are quarantined loudly, not skipped silently.

---
type: code
kind: lib
purpose: Merit-gate pending candidates and write a rule only for candidates a human approved
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning import embed, schema  # noqa: E402
from learning.config import enabled, path  # noqa: E402

_SEV = {"low": 0.2, "medium": 0.5, "high": 0.9, "critical": 1.0}


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def cand_id(cand: dict) -> str:
    """Stable id for one candidate: hash of its trigger and action text."""
    text = f"{cand.get('trigger', '')}::{cand.get('do') or cand.get('action') or ''}"
    return "c" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def merit(cand: dict, existing: list, cfg: dict) -> dict:
    m = cfg["merit"]
    text = f"{cand.get('trigger', '')} :: {cand.get('do', '')}"
    best, nearest = 0.0, None
    for ex in existing:
        sim = embed.text_similarity(text, f"{ex.trigger} :: {ex.do or ex.raw_body}")
        if sim > best:
            best, nearest = sim, ex
    novelty = 1.0 - best
    count = int(cand.get("count", 0) or 0)
    freq = count / (count + m["freq_saturation"])
    recency = 1.0  # a fresh candidate; existing rules decay elsewhere
    sev_key = str(cand.get("severity", "medium")).lower()
    sev = _SEV.get(sev_key, 0.5)
    w = m["weights"]
    score = w["novelty"] * novelty + w["freq"] * freq + w["recency"] * recency + w["severity"] * sev
    bar = m["accept_threshold_high_severity"] if sev_key in ("high", "critical") else m["accept_threshold"]
    if best >= m["neardup_threshold"]:
        decision = "reinforce"
    elif score >= bar:  # no cold-start novelty bypass (threat model T007)
        decision = "accept"
    else:
        decision = "reject"
    return {"id": cand_id(cand), "trigger": cand.get("trigger"), "decision": decision, "score": round(score, 3),
            "novelty": round(novelty, 3), "nearest": nearest.trigger if nearest else None,
            "nearest_sim": round(best, 3)}


def _audit(cfg: dict, rec: dict) -> None:
    f = path(cfg, "audit_log")
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "a") as fh:
        fh.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), **rec}) + "\n")


def process_pending(cfg: dict, apply: bool = False, approve=None, reject=None) -> list:
    """Return decision dicts. Writes only when ``apply`` AND at least one id is approved/rejected.

    ``approve``: ids to promote (accept or reinforce, as the merit gate decides).
    ``reject``: ids to archive without a rule. Everything else stays pending.
    """
    if not enabled(cfg):
        return []
    pdir = path(cfg, "pending_dir")
    if not pdir.is_dir():
        return []
    approve, reject = set(approve or ()), set(reject or ())
    write = bool(apply and (approve or reject))
    learned = path(cfg, "learned")
    doc = schema.parse_file(learned)
    auto = doc.get_section(schema.AUTO_LEARNED_HEADING)
    if auto is None:
        auto = schema.Section(category=schema.AUTO_LEARNED_HEADING,
                              preamble="\n_Rules below were promoted by the learning loop after human approval._")
        doc.sections.append(auto)
    decisions = []
    for f in sorted(pdir.glob("*.json")):
        try:
            data = json.loads(f.read_text())
        except (json.JSONDecodeError, OSError) as e:
            decisions.append({"file": f.name, "decision": "quarantine", "error": str(e)})
            if write:
                qdir = path(cfg, "archive_dir") / "malformed"
                qdir.mkdir(parents=True, exist_ok=True)
                os.replace(f, qdir / f.name)
            continue
        remaining = []
        for cand in data.get("instincts", []):
            if not cand.get("trigger") or not (cand.get("do") or cand.get("action")):
                decisions.append({"file": f.name, "decision": "reject", "reason": "empty candidate"})
                continue
            verdict = merit(cand, doc.all_instincts(), cfg)
            verdict["file"] = f.name
            cid = verdict["id"]
            at_cap = schema.active_count(doc)["total"] >= cfg["cap_active"]
            if verdict["decision"] == "accept" and at_cap:
                verdict["decision"] = "hold"
            if not write or (cid not in approve and cid not in reject):
                verdict["applied"] = False
                remaining.append(cand)
            elif cid in reject:
                verdict.update(applied=True, decision="rejected-by-human")
            elif verdict["decision"] == "reinforce":
                for ex in doc.all_instincts():
                    if ex.trigger == verdict["nearest"] and ex.is_auto_learned:
                        ex.confidence = round(min((ex.confidence or 0.5) + 0.1, 1.0), 2)
                        ex.count = (ex.count or 0) + 1
                        ex.last_reinforced = _today()
                verdict["applied"] = True
            elif verdict["decision"] == "accept":
                auto.instincts.append(schema.Instinct(
                    trigger=cand["trigger"], category=schema.AUTO_LEARNED_HEADING,
                    do=cand.get("do") or cand.get("action"), dont=cand.get("dont"),
                    confidence=0.5, severity=cand.get("severity"), last_reinforced=_today(), count=0))
                verdict["applied"] = True
            else:  # approved, but the merit gate says reject or hold: keep it pending
                verdict["applied"] = False
                remaining.append(cand)
            decisions.append(verdict)
            if write and verdict.get("applied"):
                _audit(cfg, verdict)
        if write:
            if remaining:
                data["instincts"] = remaining
                f.write_text(json.dumps(data, indent=1))
            else:
                adir = path(cfg, "archive_dir")
                adir.mkdir(parents=True, exist_ok=True)
                os.replace(f, adir / f.name)  # archive, never delete
    if write:
        learned.parent.mkdir(parents=True, exist_ok=True)
        learned.write_text(schema.render_file(doc))
    return decisions
