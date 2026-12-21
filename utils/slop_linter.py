#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Slop linter: deterministic scan of outbound text for machine residue and placeholders.

The deterministic complement to the humanizer skill and the anti-slop matrix. Those are rubrics
an agent chooses to apply; this is a pure function over the exact outbound bytes.

Scanners and severities:
  RESIDUE      BLOCK  markers a chat product injects into its answer (citation handles, lenticular
                      citations, render directives, numbered source handles, tracking parameters
                      that name an AI product). Proof that nobody reviewed the text, so safe to
                      hard-block on a send.
  PLACEHOLDER  WARN   template blanks nobody filled in (bracket blanks, upper-case template tokens,
                      blank date fields, 20XX, TODO quote, lorem ipsum, angle-bracket blanks, URLs
                      with TBD).
  DENSITY      WARN   (opt-in, --density) em-dash / en-dash / semicolon / spaced-hyphen rate per
                      1000 words over a budget.
  USER RULES   WARN   optional regex rules you supply in config/slop-rules.json (or the path in
                      HARNESS_SLOP_RULES). None ship by default. Format:
                      [{"rule": "no-guarantee", "pattern": "\\bwe guarantee\\b",
                        "message": "say 'designed to'", "flags": "i"}]

Fence and quote awareness: matches inside fenced code, `inline code` and > blockquotes are
skipped, so a document that discusses a marker is not flagged for it. A residue marker inside a
URL still fires, because a link is shipped as written. A hit says the text has a defect and
nothing about who wrote it.

Credit for the idea: the split between chat markup (block) and unfilled placeholders (warn), and
the fence and quote awareness, are ideas credited to anti-slop by Daniel Agrici
(https://github.com/AgriciDaniel/anti-slop, Apache-2.0). No anti-slop code or text is included.
The rule tables were rewritten from a behaviour spec by a builder that saw only the spec; the
record is cleanroom/2026-12-21-slop-linter/ (SPEC.md, ATTESTATION.md). The marker strings
themselves (for example utm_source=chatgpt.com) are public facts about what those tools emit.

CLI: reads a file argument or stdin; exit 2 on residue (BLOCK), else 0 (warnings on stderr).
    python3 utils/slop_linter.py draft.md [--density]
    echo '<hook event json>' | python3 utils/slop_linter.py --event
Stdlib only. Called by: .kiro/skills/polish-loop/SKILL.md,
.kiro/steering/communication.md, tests/test_quality_utils.py, tests/test_slop_linter_rules.py

---
type: code
kind: cli
purpose: Deterministic scan of outbound text for machine residue and placeholders
status: active
date: 2026-12-21
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations


import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)


@dataclass
class Finding:
    severity: str
    rule: str
    message: str
    line: int
    snippet: str


_I = re.I

# (rule id, compiled pattern, message). Residue first, grouped by defect class.
_RESIDUE = [
    ("residue.citation_handle",
     re.compile(r"oai_?citation|oaicite|contentReference|attributableIndex"
                r"|\bturn\d+search\d+\b|\[cite:[ \t]*[0-9]+(?:[ \t]*,[ \t]*[0-9]+)*[ \t]*\]|\[cite_start\]"
                r"|\((?:start|end)_span\)"),
     "chat-tool citation handle left in the text"),
    ("residue.fullwidth_bracket_citation",
     re.compile("\u3010[^\u3010\u3011\n]*\u2020[^\u3010\u3011\n]*\u3011"),
     "lenticular citation marker left in the text"),
    ("residue.render_directive",
     re.compile(r"grok_render_citation_card_json|grok[-_]card|:::\s?(?:writing|\u00e9criture)\s*\{"),
     "chat-tool render directive left in the text"),
    ("residue.source_handle",
     re.compile(r"\[(?:web|attached_file):\s?\d+\]|ppl-ai-file-upload"),
     "numbered source handle left in the text"),
    ("residue.ai_tracking_param",
     re.compile(r"(?<![\w])(?:utm_source=(?:claude|grok|perplexity|copilot|openai|chatgpt)"
                r"|referrer=(?:perplexity|openai|chatgpt|grok))(?:\.[a-z]{2,}(?![\w]))?\b", _I),
     "link carries a query parameter that names an AI chat product"),
]

_PLACEHOLDER = [
    ("placeholder.bracket_blank",
     re.compile(r"\[(?:(?:insert|add|describe|specific|company|client|my|our|your)\b|name[ \t]+of\b)"
                r"[^\]\n]{0,70}\](?!\()", _I),
     "unfilled bracket placeholder"),
    ("placeholder.template_token",
     re.compile(r"(?<![A-Za-z0-9])(?:(?:INSERT|PASTE)_[A-Z0-9_]{2,}|SOURCE_(?:PUBLISHER|TITLE))(?![A-Za-z0-9])"),
     "unfilled template token"),
    ("placeholder.blank_date_field",
     re.compile(r"(?<![A-Za-z])(?i:access[ _-]date|accessed|publication[ _-]date|published|updated"
                r"|retrieved|last[ _-]verified|date)\s*[:=]\s*"
                r"(?:[\"'\[(]?YYYY-MM-DD|[\"'\[(]?(?:[A-Za-z]+\s+)?\S*XX)"),
     "date field left blank"),
    ("placeholder.year_blank", re.compile(r"(?<!\w)20XX(?!\w)"), "year left as 20XX"),
    ("placeholder.todo_reminder",
     re.compile(r"\bTODO\s*:?\s*(?:add\s+)?quote\b", _I), "TODO reminder left in the text"),
    ("placeholder.needed_note",
     re.compile(r"\[[^\]\n]*?\b(?:page|source|citation|quote)\b[ \t]+needed\b[^\]\n]*\]", _I),
     "bracketed 'needed' note left in the text"),
    ("placeholder.filler_text", re.compile(r"lorem\W+ipsum", _I), "filler text left in the text"),
    ("placeholder.angle_blank", re.compile(r"<your ", _I), "unfilled angle-bracket placeholder"),
    ("placeholder.unfinished_url",
     re.compile(r"https?://[^\s<>\"')\]]*?(?<![A-Za-z0-9])TBD(?![A-Za-z0-9])"),
     "web address still holds a TBD"),
]

_URL = re.compile(r"https?://[^\s<>\"')\]]+")
_CODE = re.compile(r"`[^`\n]*`")
_FENCE = re.compile(r"^\s*(?:```|~~~)")


def _snip(line: str, s: int, e: int) -> str:
    a, b = max(0, s - 32), min(len(line), e + 32)
    return ("..." if a > 0 else "") + line[a:b].strip() + ("..." if b < len(line) else "")


def _inside(spans, pos) -> bool:
    return any(a <= pos < b for a, b in spans)


def _lines(text: str, is_markdown: bool):
    """Yield (lineno, line, skip_line, code_spans, url_spans, fenced)."""
    in_fence = False
    for n, line in enumerate(text.split("\n"), 1):
        fenced = quoted = False
        if is_markdown:
            if _FENCE.match(line):
                in_fence = not in_fence
                fenced = True
            else:
                fenced = in_fence
            quoted = line.lstrip(" ").startswith(">")
        code = [m.span() for m in _CODE.finditer(line)] if is_markdown else []
        urls = [m.span() for m in _URL.finditer(line)]
        yield n, line, fenced, quoted, code, urls


def scan_text(text: str, is_markdown: bool = True) -> list[Finding]:
    if not text:
        return []
    res: list[Finding] = []
    plc: list[Finding] = []
    for n, line, fenced, quoted, code, urls in _lines(text, is_markdown):
        if not quoted:
            for rid, pat, msg in _RESIDUE:
                for m in pat.finditer(line):
                    in_url = _inside(urls, m.start())
                    if (fenced or _inside(code, m.start())) and not in_url:
                        continue
                    res.append(Finding("BLOCK", rid, msg + (" inside a URL" if in_url else ""),
                                       n, _snip(line, m.start(), m.end())))
        if not (quoted or fenced):
            for rid, pat, msg in _PLACEHOLDER:
                for m in pat.finditer(line):
                    if _inside(code, m.start()):
                        continue
                    plc.append(Finding("WARN", rid, msg, n, _snip(line, m.start(), m.end())))
    return res + plc


_MARKS = [
    ("density.em_dash", re.compile("\u2014"), 2.0, "em dash"),
    ("density.en_dash", re.compile("\u2013"), 2.0, "en dash"),
    ("density.semicolon", re.compile(";"), 4.0, "semicolon"),
    ("density.spaced_hyphen", re.compile(r"(?<= )-(?= )"), 2.0, "spaced hyphen"),
]


def scan_density(text: str, is_markdown: bool = True, budgets: dict | None = None) -> list[Finding]:
    kept = [ln for _, ln, f, q, _, _ in _lines(text or "", is_markdown) if not (f or q)]
    body = "\n".join(kept)
    words = max(1, len(body.split()))
    out = []
    for rid, pat, default, label in _MARKS:
        budget = float((budgets or {}).get(rid, default))
        count = len(pat.findall(body))
        rate = count * 1000.0 / words
        if rate > budget:
            out.append(Finding("WARN", rid,
                               f"{count} {label} marks in {words} words "
                               f"(rate {rate:.1f} per 1000, budget {budget:.1f})", 0, ""))
    return out


def _rules_path(path=None) -> Path:
    if path:
        return Path(path)
    env = os.environ.get("HARNESS_SLOP_RULES")
    return Path(env) if env else Path(DEFAULT_ROOT) / "config" / "slop-rules.json"


def load_user_rules(path=None) -> list:
    try:
        data = json.loads(_rules_path(path).read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    rules = []
    for item in data:
        try:
            name, pat, msg = item["rule"], item["pattern"], item["message"]
            if not all(isinstance(x, str) for x in (name, pat, msg)):
                continue
            flags = 0
            for ch in str(item.get("flags") or ""):
                flags |= {"i": re.I, "m": re.M, "s": re.S}.get(ch, 0)
            rules.append((name, re.compile(pat, flags), msg))
        except Exception:
            continue
    return rules


def scan_user_rules(text: str, rules=None, is_markdown: bool = True) -> list[Finding]:
    if rules is None:
        rules = load_user_rules()
    if not rules or not text:
        return []
    out = []
    for n, line, fenced, quoted, code, urls in _lines(text, is_markdown):
        if fenced or quoted:
            continue
        for name, pat, msg in rules:
            for m in pat.finditer(line):
                if _inside(code, m.start()) or _inside(urls, m.start()):
                    continue
                out.append(Finding("WARN", "user." + name, msg, n, _snip(line, m.start(), m.end())))
                break
    return out


_KEEP = {"text", "body", "initialComment", "initial_comment", "comment", "message", "content",
         "bodyAppend", "bodyReplace", "description", "subject"}
_DROP = {"filePath", "channelId", "channel", "replyTo", "threadTs", "ts", "to", "cc", "bcc", "url",
         "attachments", "draftId", "itemId", "meetingId", "userEmail"}


def event_text(event) -> str:
    if isinstance(event, str):
        try:
            event = json.loads(event)
        except Exception:
            return event
    if not isinstance(event, dict):
        return ""
    val = event.get("tool_input", event.get("input"))
    if isinstance(val, str):
        try:
            val = json.loads(val)
        except Exception:
            return val
    parts: list[str] = []

    def walk(node, key_kept=False, key=None):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in _DROP:
                    continue
                walk(v, k in _KEEP, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key_kept, key)
        elif isinstance(node, str) and key_kept and node.strip():
            if key == "content" and len(node) > 200 and " " not in node[:200]:
                return
            parts.append(node)

    walk(val)
    return "\n\n".join(parts)


def worst_severity(findings):
    if any(f.severity == "BLOCK" for f in findings):
        return "BLOCK"
    return "WARN" if findings else None


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    path = next((a for a in args if not a.startswith("-")), None)
    if path:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    else:
        text = sys.stdin.read()
    if "--event" in args:
        try:
            text = event_text(json.loads(text))
        except Exception:
            text = ""
    found = scan_text(text) + scan_user_rules(text)
    if "--density" in args:
        found += scan_density(text)
    for f in found:
        label = "RESIDUE" if f.severity == "BLOCK" else "WARN"
        where = f"line {f.line}" if f.line else "doc"
        tail = f" -> {f.snippet}" if f.snippet else ""
        print(f"{label} [{f.rule}] {where}: {f.message}{tail}", file=sys.stderr)
    return 2 if worst_severity(found) == "BLOCK" else 0


if __name__ == "__main__":
    sys.exit(main())
