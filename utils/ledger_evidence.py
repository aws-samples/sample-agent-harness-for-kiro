#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Evidence rules for `ledger done`: a close must point at something that resolves.

Pure helpers used by utils/ledger.py. A REF is one of: PATH, PATH#anchor, a git commit id (7-40 hex),
an http(s) URL, or `aN -> REF` which maps the REF to acceptance line N of the item. Paths must stay
under the root; commits are checked with a read-only `git cat-file -e`; URLs are matched by pattern
only and never fetched. Free text (--evidence-text) is allowed but counted as weak.

  parse_ref(text)          -> (line_no | None, ref)
  resolve_ref(ref, root, timeout) -> {"ref", "kind", "status"}   raises ValueError when it cannot resolve
  build_done(item, refs, texts, force, reason, root, cfg) -> the data dict for a `done` event
  report(events, items, days, now) -> dict of counts

Called by: utils/ledger.py (done, report), tests/test_ledger_evidence.py. Stdlib only.

---
type: code
kind: library
purpose: Resolve done-evidence references, map them to acceptance lines and count weak closes
status: active
pii: none
tags: [scope/utils, topic/ledger, topic/evidence]
---
"""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

_MAP = re.compile(r"^\s*a(\d{1,3})\s*->\s*(\S.*)$")
_HEX = re.compile(r"^[0-9a-fA-F]{7,40}$")
_URL = re.compile(r"^https?://[^\s<>\"']{1,500}$")


def parse_ref(text: str) -> tuple[int | None, str]:
    """Split an optional `aN -> ` prefix from a REF. Called by: build_done."""
    m = _MAP.match(text)
    if m:
        return int(m.group(1)), m.group(2).strip()
    return None, text.strip()


def resolve_ref(ref: str, root: Path, timeout: float = 15.0) -> dict:
    """Resolve one REF or raise ValueError saying how to proceed. Never fetches a URL."""
    if not ref:
        raise ValueError("empty evidence reference")
    if _URL.match(ref):
        return {"ref": ref, "kind": "url", "status": "unverified"}
    rootr = Path(root).resolve()
    path_part = ref.split("#", 1)[0]
    if path_part and "\x00" not in path_part:
        cand = (rootr / path_part).resolve()
        try:
            cand.relative_to(rootr)
        except ValueError:
            raise ValueError(f"evidence path {ref!r} leaves the root; refused")
        if cand.exists():
            return {"ref": ref, "kind": "path", "status": "verified"}
    if _HEX.match(ref):
        try:
            r = subprocess.run(["git", "-C", str(rootr), "cat-file", "-e", f"{ref}^{{commit}}"],
                               capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            raise ValueError(f"could not check commit {ref!r}; use --evidence-text if it cannot be verified")
        if r.returncode == 0:
            return {"ref": ref, "kind": "commit", "status": "verified"}
        raise ValueError(f"commit {ref!r} is not reachable in this repository")
    raise ValueError(f"evidence {ref!r} does not resolve (no such path, commit or URL); "
                     "pass --evidence-text for proof that leaves no file")


def build_done(item: dict, refs: list[str], texts: list[str], force: bool, reason: str,
               root: Path, cfg: dict) -> dict:
    """Validate and shape the data of a `done` event, or raise ValueError with the reason."""
    accept = list(item.get("accept") or [])
    if force and not reason.strip():
        raise ValueError("--force-weak needs --reason TEXT")
    resolved, covered = [], set()
    for raw in refs:
        n, ref = parse_ref(raw)
        if n is not None and not (1 <= n <= len(accept)):
            raise ValueError(f"a{n} maps to acceptance line {n} but the item has {len(accept)} line(s)")
        r = resolve_ref(ref, root, float(cfg.get("git_timeout_s", 15)))
        if n is not None:
            r["maps"] = n
            covered.add(n)
        resolved.append(r)
    texts = [t.strip() for t in texts if t and t.strip()]
    if not resolved and not texts and not force:
        raise ValueError("evidence is required (--evidence REF, --evidence-text TEXT, or --force-weak --reason)")
    missing = [n for n in range(1, len(accept) + 1) if n not in covered]
    if accept and missing and not force:
        lines = "; ".join(f"a{n}: {accept[n - 1][:60]}" for n in missing)
        raise ValueError(f"acceptance line(s) not covered by a mapped reference: {lines}")
    weak = len(texts) + (1 if force and not texts else 0)
    data = {"evidence": "; ".join([r["ref"] for r in resolved] + [f"text: {t[:80]}" for t in texts])[:600],
            "refs": resolved, "texts": [t[:300] for t in texts], "weak": weak,
            "gate": "forced" if force else "checked"}
    if force:
        data["reason"] = reason.strip()[:300]
    return data


def report(events: list[dict], its: dict, days: int, now: datetime, cfg: dict | None = None) -> dict:
    """Counts over the window: done closes, weak share, forced, ungated. Called by: ledger report."""
    cut = (now - timedelta(days=days)).isoformat()
    done = weak = forced = 0
    for e in events:
        if e["event"] != "done" or str(e.get("ts", "")) < cut:
            continue
        dt = e.get("data") or {}
        if not dt.get("gate"):
            continue
        done += 1
        if int(dt.get("weak", 0) or 0) > 0:
            weak += 1
        if dt.get("gate") == "forced":
            forced += 1
    ungated = sum(int(x.get("ungated", 0)) for x in its.values())
    return {"days": days, "done": done, "weak": weak, "weak_share": (weak / done) if done else 0.0,
            "forced": forced, "ungated": ungated}
