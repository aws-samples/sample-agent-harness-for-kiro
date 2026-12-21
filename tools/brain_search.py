#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Search the brain: stdlib-only BM25 over Markdown notes, JSON output.

    python3 tools/brain_search.py "instinct merit gate" [--root brain] [--limit 10]

Output: a JSON list of ``{"path", "title", "score", "snippet", "date", "type"}``, best first.

Privacy: only notes whose frontmatter says ``pii: none`` are indexed. ``pii: low``, ``pii: high``,
a missing ``pii:`` or unreadable frontmatter are all skipped (fail closed). Title and headings
count double. shortcut: the index is rebuilt on every call (fine to a few thousand notes); add a
cached index file if your brain grows past that.

---
type: code
kind: cli
purpose: Search the brain: stdlib-only BM25 over Markdown notes with JSON output
status: active
date: 2026-12-20
pii: none
tags: [scope/tools, topic/cli]
---
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

K1, B = 1.5, 0.75
_TOKEN = re.compile(r"[a-z0-9]+")
_LEADING_COMMENTS = re.compile(r"(?:[ \t]*<!--[^\n]*?-->[ \t]*\r?\n)*")
_STOP = {"the", "a", "an", "to", "of", "and", "or", "in", "on", "for", "with", "is", "it", "be",
         "as", "at", "by", "this", "that", "are", "was", "from", "not"}


def tokenize(text: str) -> list:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


def frontmatter(text: str) -> dict:
    """Parse simple top-level ``key: value`` YAML frontmatter (no dependency).

    Leading HTML comments (for example a licence header) before the frontmatter are skipped.
    """
    start = _LEADING_COMMENTS.match(text).end()
    if not text.startswith("---", start):
        return {}
    end = text.find("\n---", start + 3)
    if end == -1:
        return {}
    meta = {}
    for line in text[start + 3:end].splitlines():
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            meta[m.group(1)] = m.group(2).strip().strip("\"'")
    meta["_body_start"] = end + 4
    return meta


def load_docs(root: str) -> list:
    docs = []
    for p in sorted(Path(root).rglob("*.md")):
        try:
            text = p.read_text(errors="ignore")
        except OSError:
            continue
        meta = frontmatter(text)
        if meta.get("pii", "").lower() != "none":
            continue  # fail closed: low, high, missing or invalid are never searched
        body = text[meta.get("_body_start", 0):]
        m = re.search(r"^# (.+)$", body, re.M)
        title = m.group(1).strip() if m else p.stem
        headings = " ".join(re.findall(r"^#+ (.+)$", body, re.M))
        tokens = tokenize(body) + tokenize(title) * 2 + tokenize(headings)
        docs.append({"path": str(p), "title": title, "body": body, "tokens": Counter(tokens),
                     "len": sum(Counter(tokens).values()), "date": meta.get("date"), "type": meta.get("type")})
    return docs


def _snippet(body: str, terms: set, width: int = 200) -> str:
    flat = " ".join(body.split())
    low = flat.lower()
    pos = min((low.find(t) for t in terms if low.find(t) >= 0), default=0)
    start = max(0, pos - width // 4)
    return flat[start:start + width]


def search(root: str, query: str, limit: int = 10) -> list:
    docs = load_docs(root)
    q = tokenize(query)
    if not docs or not q:
        return []
    n = len(docs)
    avg = sum(d["len"] for d in docs) / n or 1.0
    df = Counter(t for d in docs for t in set(d["tokens"]) if t in q)
    results = []
    for d in docs:
        score = 0.0
        for t in q:
            tf = d["tokens"].get(t, 0)
            if not tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * d["len"] / avg))
        if score > 0:
            results.append({"path": os.path.relpath(d["path"], root), "title": d["title"],
                            "score": round(score, 4), "snippet": _snippet(d["body"], set(q)),
                            "date": d["date"], "type": d["type"]})
    results.sort(key=lambda r: -r["score"])
    return results[:limit]


def main(argv=None) -> int:
    default_root = str(Path(__file__).resolve().parent.parent / "brain")
    ap = argparse.ArgumentParser(description="BM25 search over pii:none brain notes")
    ap.add_argument("query")
    ap.add_argument("--root", default=os.environ.get("HARNESS_BRAIN", default_root))
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args(argv)
    print(json.dumps(search(args.root, args.query, args.limit), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
