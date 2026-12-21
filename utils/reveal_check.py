#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Reveal check: refuse to call a crafted artifact ready unless its review score is on record, current and high enough.

    python3 utils/reveal_check.py ARTIFACT [--score-file F] [--bar 4.0] [--config PATH]
Exit codes: 0 pass, 1 fail (the reason is printed), 2 no score file, 3 bad arguments (artifact missing).

Score file (JSON, written by the review loop around utils/polish_loop.py and polish_score.py):
  {"rounds": [{"round": 1, "artifact_sha256": "<hex, 12 characters or more>",
               "reviewers": {"<name>": {"<dimension>": 1-5, ...}, ...}}, ...]}
A round may carry "dimensions": {"<dimension>": score} instead of "reviewers". The first round is the
BEFORE score (never reconstructed), the last is the final score. With reviewers, a dimension's score is
the mean across them and a spread of 2 points or more is shown next to it.
Pass needs all of: a parsable file with at least two rounds; final average >= bar; no dimension below
bar - 1.0; the last round's hash equal to the artifact's current sha256, else the verdict is
"changed after last scored round: UNSCORED". The before/after table is always printed when parsable.
Bar: --bar, else config/reveal.json `kinds` for the artifact suffix (a number or "high_stakes"), else
`default_bar` (4.0); `high_stakes_bar` is 4.5.
Read-only: never edits the artifact or the scores.
Called by: .kiro/steering/review-before-reveal.md (the rule), tests/test_reveal_check.py. Stdlib only.

---
type: code
kind: cli
purpose: Exit non-zero when an artifact changed after its last review score or the score is under the bar
status: active
pii: none
tags: [scope/utils, topic/review, topic/verification]
called_by: [tests/test_reveal_check.py]
---
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
DEFAULT_BAR, HIGH_BAR, FLOOR_GAP, SPREAD = 4.0, 4.5, 1.0, 2.0


def load_config(path: Path | None) -> dict:
    """Reveal config; missing or malformed gives defaults. Called by: choose_bar."""
    p = Path(path or os.environ.get("HARNESS_REVEAL_CONFIG") or KIT / "config" / "reveal.json")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def choose_bar(artifact: Path, explicit: float | None, cfg: dict) -> float:
    """--bar, else the suffix mapping, else default_bar. Called by: main."""
    if explicit is not None:
        return explicit
    high = float(cfg.get("high_stakes_bar", HIGH_BAR))
    kind = (cfg.get("kinds") or {}).get(artifact.suffix.lower())
    if kind == "high_stakes":
        return high
    if isinstance(kind, (int, float)) and not isinstance(kind, bool):
        return float(kind)
    return float(cfg.get("default_bar", DEFAULT_BAR))


def sha256_of(path: Path) -> str:
    """Hex digest of the file bytes. Called by: check."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def round_scores(rnd: dict) -> dict[str, dict]:
    """{dimension: {"avg": mean, "spread": max-min}} for one round. Raises ValueError on bad shapes."""
    per: dict[str, list[float]] = {}
    if isinstance(rnd.get("reviewers"), dict) and rnd["reviewers"]:
        for rv in rnd["reviewers"].values():
            if not isinstance(rv, dict):
                raise ValueError("a reviewer entry is not an object")
            for dim, v in rv.items():
                per.setdefault(str(dim), []).append(_score(v))
    elif isinstance(rnd.get("dimensions"), dict) and rnd["dimensions"]:
        for dim, v in rnd["dimensions"].items():
            per.setdefault(str(dim), []).append(_score(v))
    else:
        raise ValueError("a round has no reviewers or dimensions")
    return {d: {"avg": sum(v) / len(v), "spread": max(v) - min(v)} for d, v in per.items()}


def _score(v) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 5:
        raise ValueError(f"score {v!r} is not a number from 1 to 5")
    return float(v)


def average(scores: dict[str, dict]) -> float:
    """Mean of the dimension averages. Called by: check."""
    return sum(x["avg"] for x in scores.values()) / len(scores)


def table(before: dict, after: dict) -> list[str]:
    """dimension | before | after | note, plus an average row. Called by: check."""
    rows = ["dimension | before | after | note", "--- | --- | --- | ---"]
    for d in sorted(set(before) | set(after)):
        b, a = before.get(d), after.get(d)
        note = ""
        if a and a["spread"] >= SPREAD:
            note = f"panel spread {a['spread']:.1f}"
        rows.append(f"{d} | {b['avg']:.1f} | " if b else f"{d} | - | ")
        rows[-1] += (f"{a['avg']:.1f}" if a else "-") + f" | {note}"
    rows.append(f"average | {average(before):.2f} | {average(after):.2f} | "
                f"{average(after) - average(before):+.2f}")
    return rows


def check(artifact: Path, score_file: Path, bar: float) -> tuple[int, list[str]]:
    """(exit code, output lines). Called by: main."""
    try:
        data = json.loads(score_file.read_text(encoding="utf-8"))
        rounds = data["rounds"]
        if not isinstance(rounds, list) or any(not isinstance(r, dict) for r in rounds):
            raise ValueError("rounds must be a list of objects")
        if len(rounds) < 2:
            return 1, [f"FAIL: {len(rounds)} round recorded; a before score (round 1) and a final round are required"]
        before, after = round_scores(rounds[0]), round_scores(rounds[-1])
    except (OSError, ValueError, KeyError, TypeError) as e:
        return 1, [f"FAIL: score file unusable ({type(e).__name__}: {str(e)[:120]})"]
    lines = table(before, after)
    fails = []
    avg = average(after)
    if avg < bar:
        fails.append(f"final average {avg:.2f} is under the bar {bar:g}")
    low = sorted(d for d, x in after.items() if x["avg"] < bar - FLOOR_GAP)
    if low:
        fails.append(f"dimension(s) below {bar - FLOOR_GAP:g}: " + ", ".join(low))
    recorded = str(rounds[-1].get("artifact_sha256") or "").lower()
    now_hash = sha256_of(artifact)
    if len(recorded) < 12 or not now_hash.startswith(recorded):
        fails.append("changed after last scored round: UNSCORED")
    if fails:
        return 1, lines + ["FAIL: " + "; ".join(fails)]
    return 0, lines + [f"PASS: average {avg:.2f} >= bar {bar:g}, artifact matches the last scored round"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="reveal_check")
    ap.add_argument("artifact")
    ap.add_argument("--score-file", default=None)
    ap.add_argument("--bar", type=float, default=None)
    ap.add_argument("--config", default=None)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    art = Path(a.artifact)
    if not art.is_file():
        print(f"reveal_check: artifact not found: {art}", file=sys.stderr)
        return 3
    sf = Path(a.score_file) if a.score_file else art.with_name(art.name + ".polish.json")
    if not sf.is_file():
        print(f"reveal_check: no score file ({sf}); the artifact has no recorded review", file=sys.stderr)
        return 2
    code, lines = check(art, sf, choose_bar(art, a.bar, load_config(Path(a.config) if a.config else None)))
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
