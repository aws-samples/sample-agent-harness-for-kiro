# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Consolidate: propose merges of overlapping skills (proposal-only, never writes).

Reads every ``skills/*/SKILL.md`` frontmatter ``description`` (plus the first lines of the body)
and reports pairs whose text similarity passes a threshold, with the shared terms as the reason.
A human decides whether to merge, split or keep both.

---
type: code
kind: lib
purpose: Propose merges of overlapping skills; proposal only, never writes
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning import embed  # noqa: E402
from learning.config import path  # noqa: E402

THRESHOLD = 0.5


def _skill_text(f: Path) -> str:
    text = f.read_text(errors="ignore")
    m = re.search(r"^description:\s*(.+)$", text, re.M)
    desc = m.group(1).strip().strip("\"'") if m else ""
    body = text.split("---", 2)[-1]
    return f"{desc} {' '.join(body.split()[:60])}"


def overlap(cfg: dict, threshold: float = THRESHOLD) -> list:
    sdir = path(cfg, "skills_dir")
    skills = {f.parent.name: _skill_text(f) for f in sorted(sdir.glob("*/SKILL.md"))} if sdir.is_dir() else {}
    names = sorted(skills)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sim = embed.text_similarity(skills[a], skills[b])
            if sim >= threshold:
                shared = sorted(set(embed.tokens(skills[a])) & set(embed.tokens(skills[b])))[:8]
                out.append({"a": a, "b": b, "similarity": round(sim, 3), "shared_terms": shared,
                            "proposal": "review for merge or sharper descriptions"})
    return sorted(out, key=lambda r: -r["similarity"])
