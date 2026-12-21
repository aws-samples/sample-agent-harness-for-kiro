# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Analyze: turn observations into confidence-scored instincts and stage candidates as pending.

Statistical, zero-LLM half of the loop (an LLM analyzer can write the same pending format; see
``schemas/pending.schema.json``). Per run:

1. Load observations and the persisted instinct state.
2. Count patterns: user corrections after a tool call, error-prone tools, frequent tools, tool chains.
3. Score confidence: tiered by evidence count for new patterns, +boost per new evidence for known
   ones, linear decay per week for patterns not seen again, capped.
4. Persist state (``logs/instinct-state.json``) with provenance and a bounded lineage history.
5. Stage ACTIONABLE patterns (corrections, error-prone tools) above ``min_confidence`` as a
   pending candidate file, never more than ``max_pending`` candidates in the queue in total.

Nothing reaches a rule file here. Moving a candidate into a rule file is ``promote.py`` and needs ``--apply`` (human approval).
With the loop disabled every function returns empty and writes nothing.

---
type: code
kind: lib
purpose: Turn observations into confidence-scored instincts and stage candidates as pending
status: active
date: 2026-12-20
pii: none
tags: [scope/learning, topic/lib]
---
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learning import compat  # noqa: E402
from learning.config import enabled, path  # noqa: E402


def _now() -> datetime:
    return datetime.now(timezone.utc)


def load_observations(cfg: dict) -> list:
    f = path(cfg, "observations")
    if not f.exists():
        return []
    out = []
    for line in f.read_text().splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # one bad line must not poison the run
    return out


def load_state(cfg: dict) -> dict:
    f = path(cfg, "state")
    try:
        return json.loads(f.read_text()) if f.exists() else {}
    except (json.JSONDecodeError, OSError):
        return {}


def initial_confidence(count: int, cfg: dict) -> float:
    for threshold, conf in cfg["confidence_tiers"]:
        if count >= threshold:
            return conf
    return cfg["confidence_tiers"][-1][1]


def _patterns(obs: list, cfg: dict) -> list:
    indicators = [i.lower() for i in cfg["correction_indicators"]]
    corrections, calls, errors, chains = Counter(), Counter(), Counter(), Counter()
    tool_rows = [o for o in obs if o.get("tool") not in (None, "", "unknown")]
    for i, o in enumerate(obs):
        tool = o.get("tool", "")
        if tool == "user_prompt":
            text = str(o.get("input", "")).lower()
            if any(ind in text for ind in indicators):
                for j in range(i - 1, max(i - 5, -1), -1):
                    prev = obs[j].get("tool", "")
                    if prev and prev not in ("user_prompt", "unknown"):
                        corrections[prev] += 1
                        break
            continue
        if not tool or tool == "unknown":
            continue
        calls[tool] += 1
        if o.get("outcome") == "error":
            errors[tool] += 1
    for a, b in zip(tool_rows, tool_rows[1:]):
        ta, tb = a.get("tool"), b.get("tool")
        if "user_prompt" not in (ta, tb) and ta != tb:
            chains[(ta, tb)] += 1

    out = []
    for tool, n in corrections.items():
        out.append({"pattern": f"correction:{tool}", "category": "correction", "evidence_count": n,
                    "actionable": True, "severity": "high" if n >= 3 else "medium",
                    "trigger": f"When about to call {tool} after the user has corrected a similar call",
                    "do": f"Re-read the user's correction and restate the corrected parameters before calling {tool} again",
                    "dont": f"Repeat the same {tool} call with the parameters the user already rejected"})
    for tool, n in calls.items():
        if n >= cfg["min_tool_calls"] and errors[tool] / n >= cfg["error_rate_threshold"]:
            rate = errors[tool] / n
            out.append({"pattern": f"error_prone:{tool}", "category": "error_prone", "evidence_count": errors[tool],
                        "actionable": True, "severity": "medium",
                        "trigger": f"When calling {tool} (recent error rate {rate:.0%})",
                        "do": f"Check prerequisites and inputs for {tool} first; on failure diagnose the error instead of retrying blindly",
                        "dont": f"Retry {tool} with identical arguments after an error"})
        if n >= 2:
            out.append({"pattern": f"frequent_tool:{tool}", "category": "frequency", "evidence_count": n,
                        "actionable": False})
    for (a, b), n in chains.items():
        if n >= 2:
            out.append({"pattern": f"chain:{a}->{b}", "category": "chain", "evidence_count": n,
                        "actionable": False})
    return out


def analyze(cfg: dict, obs=None) -> list:
    """Return instincts (dicts) sorted by confidence; persists state. Empty when disabled."""
    if not enabled(cfg):
        return []
    obs = load_observations(cfg) if obs is None else obs
    if not obs:
        return []
    prior = load_state(cfg)
    now = _now()
    now_iso = now.isoformat()
    seen, instincts = set(), []
    for inst in _patterns(obs, cfg):
        pat = inst["pattern"]
        seen.add(pat)
        prev = prior.get(pat)
        if prev:
            new_ev = max(0, inst["evidence_count"] - prev.get("evidence_count", 0))
            conf = prev.get("confidence", 0.3) + new_ev * cfg["confirm_boost"]
            inst["first_seen"] = prev.get("first_seen", now_iso)
            inst["lineage"] = prev.get("lineage")
        else:
            conf = initial_confidence(inst["evidence_count"], cfg)
            inst["first_seen"] = now_iso
        inst["confidence"] = round(min(conf, cfg["confidence_cap"]), 3)
        inst["last_seen"] = now_iso
        instincts.append(inst)
    for pat, prev in prior.items():  # decay what was not seen again
        if pat in seen:
            continue
        try:
            last = datetime.fromisoformat(prev.get("last_seen", now_iso))
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            weeks = (now - last).days / 7.0
        except (TypeError, ValueError):
            weeks = 1.0
        decayed = prev.get("confidence", 0.0) - weeks * cfg["decay_per_week"]
        if decayed >= cfg["min_confidence"]:
            kept = dict(prev, pattern=pat, confidence=round(decayed, 3), actionable=False)
            instincts.append(kept)
    instincts = [i for i in instincts if i["confidence"] >= cfg["min_confidence"]]
    instincts.sort(key=lambda i: (-i["confidence"], -i.get("evidence_count", 0)))
    save_state(cfg, instincts)
    return instincts


def save_state(cfg: dict, instincts: list) -> None:
    state = {}
    stamp = _now().strftime("%Y-%m-%dT%H:%M:%SZ")
    for i in instincts:
        lineage = dict(i.get("lineage") or {})
        hist = list(lineage.get("history", []))
        decision = "admit" if not hist else "reinforce"
        if not hist or hist[-1].get("decision") != decision:
            hist.append({"decision": decision, "at": stamp,
                         "reason": f"evidence_count={i.get('evidence_count', 0)}, confidence={i['confidence']}"})
        state[i["pattern"]] = {
            "confidence": i["confidence"], "evidence_count": i.get("evidence_count", 0),
            "first_seen": i.get("first_seen"), "last_seen": i.get("last_seen"),
            "category": i.get("category"),
            # provenance lives in state only, never in hook-surfaced markdown
            "provenance": "observations", "source_trust": "trusted",
            "lineage": {"decision": decision, "history": hist[-10:]},
        }
    f = path(cfg, "state")
    f.parent.mkdir(parents=True, exist_ok=True)
    with compat.write_lock(str(f)) as held:
        if held:
            f.write_text(json.dumps(state, indent=2))


def pending_count(cfg: dict) -> int:
    d = path(cfg, "pending_dir")
    total = 0
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            total += len(json.loads(f.read_text()).get("instincts", []))
        except (json.JSONDecodeError, OSError):
            total += 1
    return total


def write_pending(cfg: dict, instincts: list) -> dict:
    """Stage actionable instincts as one pending file, respecting the ``max_pending`` cap."""
    if not enabled(cfg):
        return {"written": 0, "dropped": 0, "file": None}
    room = max(0, cfg["max_pending"] - pending_count(cfg))
    cands = [{"trigger": i["trigger"], "do": i["do"], "dont": i.get("dont"),
              "severity": i.get("severity", "medium"), "confidence": i["confidence"],
              "count": i.get("evidence_count", 0), "pattern": i["pattern"], "scope": "global"}
             for i in instincts if i.get("actionable")]
    keep, dropped = cands[:room], max(0, len(cands) - room)
    if not keep:
        return {"written": 0, "dropped": dropped, "file": None}
    d = path(cfg, "pending_dir")
    d.mkdir(parents=True, exist_ok=True)
    out = d / f"instincts-{_now().strftime('%Y%m%dT%H%M%S%f')}.json"
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps({"source": "process:instincts", "created_at": _now().isoformat(),
                               "instincts": keep}, indent=1))
    os.replace(tmp, out)  # atomic: a reader never sees a half-written file
    return {"written": len(keep), "dropped": dropped, "file": str(out)}


def run(cfg: dict) -> dict:
    instincts = analyze(cfg)
    staged = write_pending(cfg, instincts)
    return {"enabled": enabled(cfg), "instincts": len(instincts), **staged}
