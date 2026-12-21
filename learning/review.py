# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Review: cluster pending candidates and pre-classify each cluster against existing coverage.

A deterministic triage for the periodic engineering review (see the brain note
``retro-review-taxonomy``). Read-only: it writes one ledger markdown file and never edits rules.

Verdicts: ENFORCED (a hook already does it), COVERED (a rule with a Do line says it), REFINE (close
to a rule that needs an edit), NOISE (single, low/medium severity), GEM (uncovered and recurring
or high severity), GAP (uncovered, single). SPLIT is a human call and is not pre-assigned.

---
type: code
kind: lib
purpose: Cluster pending candidates and pre-classify each cluster against existing coverage
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning import embed  # noqa: E402
from learning.config import path  # noqa: E402

T_ENFORCED, T_COVERED, T_REFINE, T_CLUSTER = 0.6, 0.6, 0.4, 0.55
SEV = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def load_candidates(cfg: dict) -> list:
    out = []
    for f in sorted(path(cfg, "pending_dir").glob("*.json")) if path(cfg, "pending_dir").is_dir() else []:
        try:
            data = json.loads(f.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        for c in data.get("instincts", []):
            if c.get("trigger"):
                out.append(dict(c, _file=f.name, _session=data.get("session_id", f.stem)))
    return out


def coverage_units(cfg: dict) -> list:
    """Headings with their bodies from rule/steering markdown, plus hook script heads."""
    root = Path(cfg["_root"])
    units = []
    for rel in cfg["paths"].get("coverage_sources", []):
        base = root / rel
        files = [base] if base.is_file() else sorted(base.rglob("*.md")) if base.is_dir() else []
        for f in files:
            heading, body = None, []
            for line in f.read_text(errors="ignore").splitlines() + ["### __end__"]:
                if line.startswith("#"):
                    if heading:
                        text = " ".join(body)
                        units.append({"kind": "rule", "heading": heading, "text": f"{heading} {text}",
                                      "has_do": "**Do**" in text or "must" in text.lower()})
                    heading, body = line.lstrip("# ").strip(), []
                else:
                    body.append(line)
    hooks = root / "hooks"
    for h in sorted(hooks.glob("*")) if hooks.is_dir() else []:
        if h.is_file():
            head = " ".join(h.read_text(errors="ignore").splitlines()[:30])
            units.append({"kind": "hook", "heading": h.name, "text": head, "has_do": True})
    return units


def cluster(cands: list) -> list:
    """Greedy single-pass clustering on ``trigger :: do``."""
    groups = []
    for c in cands:
        text = f"{c['trigger']} :: {c.get('do', '')}"
        for g in groups:
            if embed.text_similarity(text, g["text"]) >= T_CLUSTER:
                g["members"].append(c)
                break
        else:
            groups.append({"text": text, "members": [c]})
    return groups


def pre_verdict(group: dict, units: list) -> tuple:
    members = group["members"]
    size = len(members)
    sessions = len({m["_session"] for m in members})
    maxsev = max((SEV.get(str(m.get("severity", "medium")).lower(), 2) for m in members), default=2)
    best, best_rule = {"sim": 0.0, "kind": None, "heading": "", "has_do": False}, None
    for u in units:
        sim = embed.text_similarity(group["text"], u["text"])
        if sim > best["sim"]:
            best = dict(u, sim=sim)
        if u["kind"] == "rule" and (best_rule is None or sim > best_rule["sim"]):
            best_rule = dict(u, sim=sim)
    if best["kind"] == "hook" and best["sim"] >= T_ENFORCED:
        return "ENFORCED", f"hook {best['heading']} already enforces (sim {best['sim']:.2f})"
    if best["sim"] >= T_COVERED and best["has_do"]:
        return "COVERED", f"{best['kind']} '{best['heading'][:60]}' (sim {best['sim']:.2f})"
    if best["sim"] >= T_COVERED or (best_rule and best_rule["sim"] >= T_REFINE):
        ref = best_rule or best
        return "REFINE", f"near '{ref['heading'][:60]}' (sim {ref['sim']:.2f})"
    if size == 1 and maxsev < 3:
        return "NOISE", "single occurrence, low/medium severity"
    if sessions >= 2 or (maxsev >= 3 and size >= 3):
        return "GEM", f"uncovered, {sessions} sessions, {size} candidates"
    return "GAP", f"uncovered, single session ({size} candidates)"


def build(cfg: dict, out_dir=None) -> dict:
    cands = load_candidates(cfg)
    units = coverage_units(cfg)
    rows = []
    for i, g in enumerate(cluster(cands), 1):
        verdict, reason = pre_verdict(g, units)
        rows.append({"id": f"R{i:03d}", "verdict": verdict, "reason": reason, "size": len(g["members"]),
                     "trigger": g["members"][0]["trigger"]})
    out_dir = Path(out_dir) if out_dir else Path(cfg["_root"]) / "reports" / "retro"
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = out_dir / f"{datetime.now().strftime('%Y-%m-%d')}-retro-ledger.md"
    lines = ["---", f"date: {datetime.now().strftime('%Y-%m-%d')}", "type: report", "pii: none",
             "generated: true", "tags:", "  - type/report", "  - scope/learning", "---", "",
             "# Retro review ledger (pre-verdicts; a human confirms)", "",
             "| # | Id | Verdict | Size | Trigger | Reason |", "|---|----|---------|------|---------|--------|"]
    for n, r in enumerate(rows, 1):
        trig = re.sub(r"\|", "/", r["trigger"])[:80]
        lines.append(f"| {n} | {r['id']} | {r['verdict']} | {r['size']} | {trig} | {r['reason']} |")
    ledger.write_text("\n".join(lines) + "\n")
    return {"candidates": len(cands), "clusters": len(rows), "ledger": str(ledger), "rows": rows}
