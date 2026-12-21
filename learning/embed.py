# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Text similarity for the learning loop.

Default: a dependency-free keyword fallback (token-count cosine with light stemming).
If the optional ``model2vec`` package and a model are available and HARNESS_EMBED_MODEL is set,
real embeddings are used instead. Vectors of different kinds are never compared.

---
type: code
kind: lib
purpose: Text similarity used by the learning loop
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import math
import os
import re
from collections import Counter

_STOP = {"the", "a", "an", "to", "of", "and", "or", "in", "on", "for", "with", "when", "is",
         "it", "be", "as", "at", "by", "this", "that", "before", "after", "about", "any", "you",
         "your", "do", "dont", "don't", "not", "never", "always"}
_MODEL = None


def tokens(text: str) -> list:
    words = re.findall(r"[a-z0-9_]+", (text or "").lower())
    out = []
    for w in words:
        if w in _STOP or len(w) < 2:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def _model():
    global _MODEL
    name = os.environ.get("HARNESS_EMBED_MODEL")
    if not name:
        return None
    if _MODEL is None:
        try:
            from model2vec import StaticModel  # optional
            _MODEL = StaticModel.from_pretrained(name)
        except Exception:  # noqa: BLE001 - optional dependency, fall back
            _MODEL = False
    return _MODEL or None


def embed(text: str):
    """Return ("vec", list[float]) with a model, else ("bow", Counter)."""
    m = _model()
    if m is not None:
        return ("vec", [float(x) for x in m.encode([text])[0]])
    return ("bow", Counter(tokens(text)))


def similarity(a, b) -> float:
    """Cosine similarity in [0, 1]; 0.0 if the two embeddings are of different kinds."""
    ka, va = a
    kb, vb = b
    if ka != kb:
        return 0.0
    if ka == "bow":
        common = set(va) & set(vb)
        num = sum(va[t] * vb[t] for t in common)
        den = math.sqrt(sum(v * v for v in va.values())) * math.sqrt(sum(v * v for v in vb.values()))
        return num / den if den else 0.0
    if len(va) != len(vb):
        return 0.0
    num = sum(x * y for x, y in zip(va, vb))
    den = math.sqrt(sum(x * x for x in va)) * math.sqrt(sum(y * y for y in vb))
    return max(0.0, num / den) if den else 0.0


def text_similarity(a: str, b: str) -> float:
    return similarity(embed(a), embed(b))
