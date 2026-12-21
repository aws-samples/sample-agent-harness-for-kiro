#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Evidence check: every link or file path in a draft must appear in the run's own evidence.

  extract_refs(text) -> [Ref]      Ref(kind "url"|"path", text)
  normalize(ref) -> str            scheme dropped, host lowercased, fragment and trailing slash and
                                   trailing punctuation dropped, JSON-escaped slashes undone
  check(draft, evidence_texts, mode="strip", cfg=None, hold_over=...) -> Result(text, removed, held, ...)

A ref is supported when its normalized form equals, or is a path-prefix of, a normalized ref found
in the evidence (tool results, the ask, thread text, any --allow file). Hosts in always_ok_hosts are
supported. strip: unsupported refs are deleted (a markdown link keeps its label; a line left empty or
ending in a dangling lead word such as "see:" is removed). hold, or more removals than
hold_if_removed_over: held=True, text unchanged. Missing or empty evidence supports nothing.
Pure string work: no network, nothing is fetched or resolved. Deterministic.
Evidence over 400 kB: the newest 400 kB is used and the JSON says so.

CLI: evidence_check.py check --draft D --evidence E [--evidence E2] [--allow F ...] [--mode strip|hold] [--json]
Exit: 0 clean or stripped, 3 held, 2 usage error or unreadable input.
Called by: review_loop.py (after a revision), answer_pipeline.py, tests/test_evidence_check.py. Stdlib only.

---
type: code
kind: cli
purpose: Strip or hold drafts whose links and paths do not appear in the run's own evidence
status: draft
pii: none
tags: [scope/assistant, topic/evidence]
called_by: [utils/assistant/review_loop.py, utils/assistant/answer_pipeline.py]
---
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant_common as ac  # noqa: E402

MAX_EVIDENCE = 400 * 1024
URL_RE = re.compile(r"https?://[^\s<>\"'\]\[(){}|\\^`]+", re.I)
PATH_RE = re.compile(r"(?<![\w:/.\-~])(?:\.{1,2}/|/)(?:[\w.@+\-]+/)*[\w.@+\-]+")
MD_LINK_RE = re.compile(r"\[([^\]\n]*)\]\((https?://[^)\s]+)\)", re.I)
TRAIL = ".,;:!?)]}>'\"`*_"
DANGLING = {"see", "at", "via", "from", "link", "source", "sources", "here", "ref", "refer", "per",
            "see also", "at:", "see:", "link:", "source:", "here:"}


@dataclass
class Ref:
    kind: str
    text: str


@dataclass
class Result:
    text: str
    removed: list = field(default_factory=list)
    held: bool = False
    mode: str = "strip"
    evidence_truncated: bool = False

    def to_dict(self):
        return {"text": self.text, "removed": self.removed, "held": self.held, "mode": self.mode,
                "evidence_truncated": self.evidence_truncated}


def _unescape(text: str) -> str:
    return (text or "").replace("\\/", "/")


def extract_refs(text: str, path_roots=()) -> list:
    text = _unescape(text)
    refs = []
    masked = text
    for m in URL_RE.finditer(text):
        refs.append((m.start(), Ref("url", m.group(0).rstrip(TRAIL))))
        masked = masked[:m.start()] + " " * (m.end() - m.start()) + masked[m.end():]
    for m in PATH_RE.finditer(masked):
        p = m.group(0).rstrip(TRAIL)
        last = p.rsplit("/", 1)[-1]
        under = any(p == r.rstrip("/") or p.startswith(r.rstrip("/") + "/") for r in path_roots if r)
        if under or ("." in last.strip(".") and p.count("/") >= 1):
            refs.append((m.start(), Ref("path", p)))
    refs.sort(key=lambda x: x[0])
    return [r for _, r in refs]


def normalize(ref) -> str:
    kind, text = (ref.kind, ref.text) if isinstance(ref, Ref) else ("url" if "://" in ref else "path", ref)
    s = _unescape(text).strip().rstrip(TRAIL)
    if kind == "url":
        s = re.sub(r"^https?://", "", s, flags=re.I)
        s = s.split("#", 1)[0]
        host, sep, rest = s.partition("/")
        s = host.lower() + sep + rest
    s = s.rstrip(TRAIL).rstrip("/")
    return s


def _host(norm: str) -> str:
    return re.split(r"[/?:]", norm, 1)[0].lower()


def _supported(norm: str, kind: str, ev_norms: set, ok_hosts) -> bool:
    if kind == "url" and _host(norm) in ok_hosts:
        return True
    if norm in ev_norms:
        return True
    return any(e.startswith(norm) and e[len(norm)] in "/?" for e in ev_norms if len(e) > len(norm))


def _tail(text: str):
    b = text.encode("utf-8", "replace")
    if len(b) <= MAX_EVIDENCE:
        return text, False
    return b[-MAX_EVIDENCE:].decode("utf-8", "replace"), True


def _clean_line(line: str) -> str:
    line = re.sub(r"\(\s*(?:see|at|via|from)?:?\s*\)", "", line, flags=re.I)
    line = re.sub(r"[ \t]{2,}", " ", line)
    line = re.sub(r"\s+([,.;:])", r"\1", line)
    return line.rstrip()


def _dangling(line: str) -> bool:
    core = line.strip().rstrip(" ,;(").lower()
    if not core:
        return True
    words = core.split()
    last = words[-1].rstrip(":")
    return last in DANGLING or " ".join(words[-2:]).rstrip(":") in DANGLING


def check(draft: str, evidence_texts, mode: str = None, cfg: dict = None, hold_over="cfg") -> Result:
    cfg = cfg if cfg is not None else ac.load_cfg()
    e = cfg["evidence"]
    mode = mode or e.get("mode", "strip")
    limit = e.get("hold_if_removed_over", 3) if hold_over == "cfg" else hold_over
    roots = list(e.get("path_roots") or [])
    ok_hosts = {h.lower() for h in (e.get("always_ok_hosts") or [])}
    truncated = False
    ev_norms = set()
    for t in evidence_texts or []:
        t, tr = _tail(t or "")
        truncated = truncated or tr
        for r in extract_refs(t, roots):
            ev_norms.add(normalize(r))
    bad = []
    seen = set()
    for r in extract_refs(draft, roots):
        n = normalize(r)
        if not _supported(n, r.kind, ev_norms, ok_hosts):
            if r.text not in seen:
                seen.add(r.text)
                bad.append(r)
    removed = [r.text for r in bad]
    res = Result(draft, removed, False, mode, truncated)
    if not bad:
        return res
    if mode == "hold" or (limit is not None and len(bad) > int(limit)):
        res.held = True
        return res
    bad_texts = sorted({r.text for r in bad}, key=len, reverse=True)
    text = _unescape(draft)

    def link_sub(m):
        return m.group(1) if m.group(2).rstrip(TRAIL) in bad_texts else m.group(0)

    text = MD_LINK_RE.sub(link_sub, text)
    out = []
    for line in text.split("\n"):
        new = line
        for t in bad_texts:
            new = new.replace(t, "")
        if new != line:
            new = _clean_line(new)
            if _dangling(new):
                continue
        out.append(new)
    res.text = "\n".join(out)
    return res


def _read(path) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def main(argv=None) -> int:
    if ac.guard_entry():
        return 0
    ap = argparse.ArgumentParser(prog="evidence_check")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--draft", required=True)
    c.add_argument("--evidence", action="append", default=[])
    c.add_argument("--allow", action="append", default=[])
    c.add_argument("--mode", choices=("strip", "hold"), default=None)
    c.add_argument("--json", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    try:
        draft = _read(a.draft)
        texts = [_read(p) for p in a.evidence + a.allow]
    except OSError as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 2
    res = check(draft, texts, a.mode)
    if a.json:
        print(json.dumps(res.to_dict()))
    else:
        print(res.text)
        if res.removed:
            print(f"[evidence-check] {'held' if res.held else 'removed'}: {', '.join(res.removed)}", file=sys.stderr)
    return 3 if res.held else 0


if __name__ == "__main__":
    sys.exit(main())
