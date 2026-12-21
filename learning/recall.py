# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Research recall: before gathering, retrieve what the brain already knows about a topic.

Runs on the local brain with ``tools/brain_search.py`` (pii:none notes only) and flags hits older
than ``fresh_days`` so perishable claims get re-verified instead of reused.

---
type: code
kind: lib
purpose: Before research gathers, retrieve what the brain already knows about a topic
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning.config import path  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import brain_search  # noqa: E402  (tools/ is a plain script folder, not a package)


def recall(cfg: dict, topic: str, k: int = 5, fresh_days: int = 90) -> list:
    hits = brain_search.search(str(path(cfg, "brain_dir")), topic, limit=k)
    today = date.today()
    for h in hits:
        d = h.get("date")
        try:
            age = (today - datetime.strptime(str(d)[:10], "%Y-%m-%d").date()).days
        except (TypeError, ValueError):
            age = None
        h["age_days"] = age
        h["reverify"] = age is None or age > fresh_days
    return hits
