# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Canonical, lossless reader/writer for learned-rule files (``learned/*.md``).

WHY one module: two parsers that disagree on the format will disagree on the rule count, and a
writer that only understands part of the file will erase the rest. Every reader and writer in the
loop goes through ``parse_file`` / ``render_file``. Invariant (tested):
``parse_file(render_file(parse_file(text)))`` equals ``parse_file(text)``, and curated sections
(everything outside ``## Auto-Learned``) round-trip byte for byte.

File shape::

    <frontmatter + intro>
    ## <Category>
    ### <trigger>
    - **Do**: ...
    - **Don't**: ...
    - **Confidence**: 0.9
    - **Severity**: high
    ## Auto-Learned
    ### <trigger>
    - **Do**: ...   (re-rendered from fields; owned by the promote step)

---
type: code
kind: lib
purpose: Lossless reader and writer for learned-rule files in learned/*.md
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

AUTO_LEARNED_HEADING = "Auto-Learned"
_KNOWN_FIELDS = ("Action", "Do", "Don't", "Confidence", "Severity", "Evidence",
                 "Last reinforced", "Reinforcement count")
_CAT_RE = re.compile(r"^## (.+?)\s*$")
_TRIGGER_RE = re.compile(r"^### (.+?)\s*$")
_FIELD_RE = re.compile(r"^- \*\*(.+?)\*\*:\s*(.*)$")


@dataclass
class Instinct:
    trigger: str
    category: str
    raw_body: str = ""
    action: Optional[str] = None
    do: Optional[str] = None
    dont: Optional[str] = None
    confidence: Optional[float] = None
    severity: Optional[str] = None
    evidence: Optional[str] = None
    last_reinforced: Optional[str] = None
    count: Optional[int] = None
    extra_lines: list = field(default_factory=list)

    @property
    def is_auto_learned(self) -> bool:
        return self.category == AUTO_LEARNED_HEADING

    @property
    def structured(self) -> bool:
        return (self.confidence is not None or self.action is not None
                or self.do is not None or self.dont is not None)


@dataclass
class Section:
    category: str
    preamble: str = ""
    instincts: list = field(default_factory=list)


@dataclass
class InstinctFile:
    header: str
    sections: list = field(default_factory=list)

    def all_instincts(self) -> list:
        return [i for s in self.sections for i in s.instincts]

    def curated(self) -> list:
        return [i for i in self.all_instincts() if not i.is_auto_learned]

    def auto_learned(self) -> list:
        return [i for i in self.all_instincts() if i.is_auto_learned]

    def get_section(self, category: str) -> Optional[Section]:
        for s in self.sections:
            if s.category == category:
                return s
        return None


def _parse_body_fields(body: str, inst: Instinct) -> None:
    for line in body.split("\n"):
        m = _FIELD_RE.match(line.strip())
        if not m:
            continue
        key, val = m.group(1).strip(), m.group(2).strip()
        if key == "Action":
            inst.action = val
        elif key == "Do":
            inst.do = val
        elif key == "Don't":
            inst.dont = val
        elif key == "Confidence":
            try:
                inst.confidence = float(val)
            except ValueError:
                inst.extra_lines.append(line)
        elif key == "Severity":
            inst.severity = val
        elif key == "Evidence":
            inst.evidence = val
        elif key == "Last reinforced":
            inst.last_reinforced = val
        elif key == "Reinforcement count":
            try:
                inst.count = int(val)
            except ValueError:
                inst.extra_lines.append(line)
        elif key not in _KNOWN_FIELDS:
            inst.extra_lines.append(line)


def parse_file(text_or_path) -> InstinctFile:
    """Parse a learned-rules file (path or text) into an InstinctFile, losslessly."""
    if isinstance(text_or_path, Path):
        text = text_or_path.read_text() if text_or_path.exists() else ""
    else:
        text = text_or_path or ""
    lines = text.split("\n")
    first_cat = next((i for i, ln in enumerate(lines) if _CAT_RE.match(ln)), len(lines))
    header = "\n".join(lines[:first_cat])
    sections: list = []
    cur_section: Optional[Section] = None
    cur_inst: Optional[Instinct] = None
    cur_body: list = []
    preamble: list = []

    def flush_inst():
        nonlocal cur_inst, cur_body
        if cur_inst is not None:
            cur_inst.raw_body = "\n".join(cur_body).rstrip("\n")
            _parse_body_fields(cur_inst.raw_body, cur_inst)
            cur_section.instincts.append(cur_inst)
        cur_inst, cur_body = None, []

    for ln in lines[first_cat:]:
        cat_m, trig_m = _CAT_RE.match(ln), _TRIGGER_RE.match(ln)
        if cat_m:
            flush_inst()
            if cur_section is not None:
                cur_section.preamble = "\n".join(preamble).rstrip("\n")
                sections.append(cur_section)
            cur_section, preamble = Section(category=cat_m.group(1).strip()), []
        elif trig_m and cur_section is not None:
            flush_inst()
            cur_inst = Instinct(trigger=trig_m.group(1).strip(), category=cur_section.category)
        elif cur_inst is not None:
            cur_body.append(ln)
        elif cur_section is not None:
            preamble.append(ln)
    flush_inst()
    if cur_section is not None:
        cur_section.preamble = "\n".join(preamble).rstrip("\n")
        sections.append(cur_section)
    return InstinctFile(header=header, sections=sections)


def _render_instinct(inst: Instinct) -> str:
    head = f"### {inst.trigger}"
    if inst.raw_body and not (inst.is_auto_learned and inst.structured):
        return f"{head}\n{inst.raw_body}"
    parts = [head]
    for label, val in (("Action", inst.action), ("Do", inst.do), ("Don't", inst.dont),
                       ("Confidence", inst.confidence), ("Severity", inst.severity),
                       ("Evidence", inst.evidence)):
        if val is not None:
            parts.append(f"- **{label}**: {val}")
    parts.append(f"- **Last reinforced**: {inst.last_reinforced or datetime.now().strftime('%Y-%m-%d')}")
    parts.append(f"- **Reinforcement count**: {inst.count if inst.count is not None else 0}")
    parts.extend(inst.extra_lines)
    return "\n".join(parts)


def _render_section(sec: Section) -> str:
    out = [f"## {sec.category}"]
    if sec.preamble:
        out.append(sec.preamble)
    for inst in sec.instincts:
        out.append("")
        out.append(_render_instinct(inst))
    return "\n".join(out)


def render_file(f: InstinctFile) -> str:
    parts = [f.header.rstrip("\n")]
    for sec in f.sections:
        parts.append("")
        parts.append(_render_section(sec))
    return "\n".join(parts).rstrip("\n") + "\n"


def active_count(f: InstinctFile) -> dict:
    curated, auto = f.curated(), f.auto_learned()
    return {"total": len(curated) + len(auto), "curated": len(curated),
            "auto_learned": len(auto), "categories": len([s for s in f.sections if s.instincts])}
