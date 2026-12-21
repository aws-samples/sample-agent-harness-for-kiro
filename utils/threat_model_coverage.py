#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Threat model coverage for the harness threat-modeling skill (THM). Offline, read-only.

  plan      Which public OWASP LLM / Agentic ids a system must cover, from its feature flags.
  check     Score a Threat Composer export (.tc.json) against the four questions (what are we
            working on / what can go wrong / what are we doing about it / did we do a good job)
            and the applicable catalog ids. Exit 2 on gaps.
  onepager  A one-page summary: what could go wrong, the control, the residual risk.

Catalog: .kiro/skills/threat-modeling/references/agentic-catalog.md (ids and names from the public
OWASP GenAI Security Project lists; parsed from its markdown tables). The feature-to-id
applicability map below is the harness's own judgement from those public names; review it for
your system.

An applicable id is covered when a threat carries it as a tag (e.g. `LLM01`), or when an
assumption marks it not applicable with a reason: tag the assumption `na:<ID>`, or write
"Not applicable: <ID> - <reason>". Keyword matches never count.

A sibling <base>.extended.json (written by the awslabs threat-modeling MCP server) is used, when
present, for STRIDE category, severity and residual-risk decisions.

Stdlib only. Called by: scripts/thm, workflows/security-loop.md, the daimon agent,
.kiro/skills/threat-modeling/SKILL.md, tests/test_quality_utils.py

---
type: code
kind: cli
purpose: Offline read-only threat model coverage report for the harness threat-modeling skill
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from collections import Counter
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
CATALOG_PATH = ROOT / ".kiro" / "skills" / "threat-modeling" / "references" / "agentic-catalog.md"
MAX_MODEL_BYTES = 20_000_000
# Namespace the awslabs server uses to map its internal ids (T001) to Threat Composer UUIDs.
TC_NAMESPACE = uuid.UUID("caf6357f-63b2-5e2e-aaf3-d0fbe88ff6cd")
STRIDE_LETTER = {"spoofing": "S", "tampering": "T", "repudiation": "R",
                 "information disclosure": "I", "denial of service": "D",
                 "elevation of privilege": "E"}
APPLIES = {
    "always": ["LLM01", "LLM02", "LLM04", "LLM06", "LLM07", "LLM08", "LLM10"],
    "tools": ["LLM03", "ASI01", "ASI02", "ASI03", "ASI08"],
    "mcp": ["LLM04", "ASI02", "ASI03", "ASI04"],
    "memory": ["ASI06"],
    "code_exec": ["ASI05", "LLM10"],
    "hitl": ["ASI09"],
    "multi_agent": ["ASI07", "ASI08", "ASI10"],
    "rag": ["LLM05", "LLM09", "ASI06"],
    "fine_tune": ["LLM04", "LLM05"],
}
DISCLAIMER = ("This threat model accompanies a prototype provided \"as is\". It does not certify "
              "production readiness, guarantee any outcome, or constitute legal or compliance "
              "advice. Residual risks are listed for the system owner to decide on.")
_ROW = re.compile(r"^\|\s*\d+\s*\|\s*((?:LLM|ASI)\d{2})\s*\|\s*([^|]+?)\s*\|", re.M)


def load_catalog(path: Path | None = None) -> dict[str, str]:
    """{id: name} parsed from the catalog markdown tables."""
    return {m.group(1): m.group(2) for m in _ROW.finditer(Path(path or CATALOG_PATH).read_text())}


def required_ids(catalog: dict[str, str], features: set[str]) -> list[dict]:
    """Applicable catalog entries for the feature flags (`always` is implicit)."""
    unknown = set(features) - set(APPLIES)
    if unknown:
        raise ValueError(f"unknown feature flag(s): {', '.join(sorted(unknown))}; "
                         f"known: {', '.join(sorted(APPLIES))}")
    ids: list[str] = []
    for f in ["always", *sorted(features)]:
        ids += [i for i in APPLIES[f] if i not in ids]
    return [{"id": i, "name": catalog.get(i, "(not in catalog)"),
             "because": sorted(f for f in ["always", *features] if i in APPLIES[f])} for i in ids]


def load_model(tc_path: Path) -> dict:
    """Load a .tc.json; enrich threats from a sibling .extended.json when present."""
    tc_path = Path(tc_path)
    if tc_path.stat().st_size > MAX_MODEL_BYTES:
        raise ValueError(f"{tc_path.name} is larger than {MAX_MODEL_BYTES // 1_000_000} MB")
    model = json.loads(tc_path.read_text())
    ext_path = tc_path.with_name(tc_path.name.replace(".tc.json", ".extended.json"))
    by_uuid, residual = {}, {}
    if ext_path != tc_path and ext_path.exists() and ext_path.stat().st_size <= MAX_MODEL_BYTES:
        ext = json.loads(ext_path.read_text())
        for t in ext.get("threats", []):
            by_uuid[str(uuid.uuid5(TC_NAMESPACE, f"threat:{t.get('id')}"))] = t
        for r in ext.get("residualRiskAssessments", []):
            residual[str(uuid.uuid5(TC_NAMESPACE, f"threat:{r.get('threat_id')}"))] = r
    for t in model.get("threats", []):
        meta = {m.get("key"): m.get("value") for m in t.get("metadata", []) or []}
        e = by_uuid.get(t.get("id"), {})
        stride = meta.get("STRIDE") or ([STRIDE_LETTER.get(str(e.get("category", "")).lower())]
                                        if e.get("category") else [])
        t["_stride"] = [s for s in (stride if isinstance(stride, list) else [stride]) if s]
        t["_priority"] = meta.get("Priority") or e.get("severity")
        t["_residual"] = residual.get(t.get("id"))
    return model


def not_applicable_ids(model: dict) -> set[str]:
    """Ids an assumption marks not applicable WITH a reason."""
    out: set[str] = set()
    for a in model.get("assumptions", []) or []:
        for tag in a.get("tags", []) or []:
            m = re.fullmatch(r"na:((?:LLM|ASI)\d{2})", str(tag).strip(), re.I)
            if m and len(str(a.get("content", "")).split()) >= 3:
                out.add(m.group(1).upper())
        for m in re.finditer(r"not applicable:?\s*((?:LLM|ASI)\d{2})\s*[-:\u2013\u2014]\s*\S+(?:\s+\S+){1,}",
                             str(a.get("content", "")), re.I):
            out.add(m.group(1).upper())
    return out


def check_model(model: dict, catalog: dict[str, str], features: set[str]) -> dict:
    """Four questions, catalog coverage (tagged or not applicable), link and priority hygiene."""
    threats, mits = model.get("threats", []), model.get("mitigations", [])
    t_ids, m_ids = {t.get("id") for t in threats}, {m.get("id") for m in mits}
    links = model.get("mitigationLinks", [])
    good = [lnk for lnk in links if lnk.get("mitigationId") in m_ids and lnk.get("linkedId") in t_ids]
    linked = {lnk.get("linkedId") for lnk in good}
    unmitigated = [t.get("numericId") for t in threats if t.get("id") not in linked]
    na = not_applicable_ids(model)
    coverage = []
    for c in required_ids(catalog, features):
        tagged = [t.get("numericId") for t in threats
                  if c["id"].lower() in {str(x).lower() for x in t.get("tags", []) or []}]
        status = "tagged" if tagged else ("not_applicable" if c["id"] in na else "missing")
        coverage.append({**c, "status": status, "threats": tagged})
    assessed = [t for t in threats if t.get("_residual")
                or t.get("status") in ("threatResolved", "threatResolvedNotUseful")]
    questions = {
        "Q1 what are we working on": bool((model.get("applicationInfo") or {}).get("description")),
        "Q2 what can go wrong": bool(threats),
        "Q3 what are we doing about it": bool(mits) and not unmitigated,
        "Q4 did we do a good job": bool(threats) and len(assessed) == len(threats),
    }
    missing = [c["id"] for c in coverage if c["status"] == "missing"]
    return {"questions": questions, "coverage": coverage, "missing_required": missing,
            "unmitigated": unmitigated,
            "unprioritised": [t.get("numericId") for t in threats if not t.get("_priority")],
            "stride": dict(Counter(s for t in threats for s in t.get("_stride", []))),
            "counts": {"threats": len(threats), "mitigations": len(mits), "assessed": len(assessed)},
            "bad_links": len(links) - len(good),
            "ok": all(questions.values()) and not missing and len(links) == len(good)}


def render_plan(entries: list[dict], features: set[str]) -> str:
    lines = [f"# Agentic threat checklist (features: {', '.join(sorted(features)) or 'always only'})",
             "", "Tag each threat with its id (e.g. `LLM01`), or record an assumption",
             "`Not applicable: <ID> - <reason>`. Read each item at https://genai.owasp.org/.", "",
             "| # | Id | Name | Applies because |", "|---|----|------|-----------------|"]
    lines += [f"| {i} | {e['id']} | {e['name']} | {', '.join(e['because'])} |"
              for i, e in enumerate(entries, 1)]
    return "\n".join(lines)


def render_check(rep: dict) -> str:
    mark = {True: "PASS", False: "GAP"}
    c = rep["counts"]
    lines = ["# Threat model check: " + ("PASS" if rep["ok"] else "GAPS"), ""]
    lines += [f"- {mark[v]} {k}" for k, v in rep["questions"].items()]
    lines += ["", f"Threats {c['threats']}, mitigations {c['mitigations']}, assessed {c['assessed']}. "
              f"STRIDE spread: {rep['stride'] or 'not recorded'}.",
              f"Unmitigated: {rep['unmitigated'] or 'none'}. Unprioritised: "
              f"{rep['unprioritised'] or 'none'}. Broken mitigation links: {rep['bad_links']}.", "",
              "| # | Catalog id | Status | Model threats |", "|---|------------|--------|---------------|"]
    lines += [f"| {i} | {r['id']} {r['name']} | {r['status']} | {r['threats'] or '-'} |"
              for i, r in enumerate(rep["coverage"], 1)]
    return "\n".join(lines)


def _cell(text, limit: int = 1400) -> str:
    t = " ".join(str(text or "").split())
    for a, b in (("|", "/"), ("<", "&lt;"), (">", "&gt;")):
        t = t.replace(a, b)
    return t[:limit]


def render_onepager(model: dict, rep: dict, title: str) -> str:
    mit = {m["id"]: m.get("content", "") for m in model.get("mitigations", [])}
    links: dict[str, list[str]] = {}
    for lnk in model.get("mitigationLinks", []):
        links.setdefault(lnk.get("linkedId"), []).append(mit.get(lnk.get("mitigationId"), ""))
    desc = _cell((model.get("applicationInfo") or {}).get("description", ""), 600)
    lines = [f"# {_cell(title, 120)}: one-page threat model", "",
             f"**What we are working on:** {desc or '(not described)'}", "",
             "| # | What could go wrong | Control | Residual risk (owner decision) |",
             "|---|---------------------|---------|--------------------------------|"]
    for i, t in enumerate(sorted(model.get("threats", []), key=lambda x: x.get("numericId", 0)), 1):
        r = t.get("_residual") or {}
        resid = f"{r.get('decision')}: {r.get('residual_severity') or '-'}" if r else "Not assessed"
        ctrl = _cell("; ".join(x for x in links.get(t.get("id"), []) if x)) or "None yet"
        lines.append(f"| {i} | {_cell(t.get('statement', ''))} | {ctrl} | {_cell(resid, 80)} |")
    gaps = rep["missing_required"]
    lines += ["", f"**Did we do a good job?** {rep['counts']['threats']} threats, "
              f"{rep['counts']['assessed']} assessed."
              + (f" Catalog ids not yet covered: {', '.join(gaps)}." if gaps else ""), "",
              f"_{DISCLAIMER}_"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Threat model coverage (plan | check | onepager)")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "check", "onepager"):
        s = sub.add_parser(name)
        if name != "plan":
            s.add_argument("tc_json", type=Path)
        s.add_argument("--features", default="", help=f"comma list of: {', '.join(sorted(APPLIES))}")
        s.add_argument("--catalog", type=Path, default=None)
        s.add_argument("--json", action="store_true")
        if name == "onepager":
            s.add_argument("--title", default="Prototype")
            s.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    feats = {f.strip() for f in a.features.split(",") if f.strip()} - {"always"}
    try:
        cat = load_catalog(a.catalog)
        if a.cmd == "plan":
            entries = required_ids(cat, feats)
            print(json.dumps(entries, indent=2) if a.json else render_plan(entries, feats))
            return 0
        model = load_model(a.tc_json)
        rep = check_model(model, cat, feats)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if a.cmd == "check":
        print(json.dumps(rep, indent=2) if a.json else render_check(rep))
        return 0 if rep["ok"] else 2
    text = render_onepager(model, rep, a.title)
    if a.out:
        out = a.out.resolve()
        if out.parent.name != ".threatmodel" or out.suffix != ".md" or a.out.is_symlink():
            print("ERROR: --out must be a .md file inside a .threatmodel/ directory", file=sys.stderr)
            return 1
        out.write_text(text + "\n")
        print(f"wrote {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
