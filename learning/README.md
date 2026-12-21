---
date: 2026-11-10
type: directory
purpose: Learning loop that turns observed sessions into confidence-scored instincts and human-approved rules
status: active
pii: none
tags:
  - type/readme
  - scope/learning
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# The learning loop

The harness gets better over time without touching model weights: it watches how sessions go,
turns recurring patterns into confidence-scored **instincts**, and a human approves which ones
become **rules**. The model stays frozen and the harness learns. The instinct idea (confidence-scored
rules learned from logged tool calls, boosted on confirmation, decaying without it) and the default
parameters come from ECC's continuous-learning-v2 skill (https://github.com/affaan-m/ECC, MIT), which
grew out of homunculus. This code is our own; see `THIRD_PARTY.md`. Background:
`brain/knowledgebases/learning/recursive-learning-agents.md` and `instinct-intelligence.md`.

**The loop is OFF by default.** Nothing is observed, analyzed or written until you turn it on.

## Why this exists

The loop lets the harness change its own rules without touching model weights. It records observations, scores recurring patterns as instincts, and writes a rule only after a person approves the candidate. Every step that writes is gated by a safety switch that defaults to off.

## How it works

```
 1 observe    hook payload -> observe.py -> logs/observations.jsonl
 2 instinct   instincts.py: count corrections, error-prone tools, frequent tools, chains
              -> confidence (tiered by evidence, +boost on repeat, -decay per week, capped)
              -> logs/instinct-state.json (with provenance and lineage)
              -> actionable ones -> learning/state/pending/*.json   (capped at max_pending)
 3 approve    promote.py (dry run): merit gate per candidate -> reinforce | accept | reject | hold,
              each with an id; you approve ids one by one (`--approve ID` or `--interactive`)
 4 rule       promote.py --apply --approve ID -> learning/learned/global.md "## Auto-Learned"
              (the same file the instinct-check and retro-spawn hooks read: config.json paths)
 5 review     review.py (monthly): cluster candidates, pre-verdict against existing rules,
              steering and hooks -> reports/retro/<date>-retro-ledger.md for a human
```

Side tools: `consolidate.py` proposes merges of overlapping skills (proposal-only).
`recall.py` retrieves what the brain already knows before a research run.

An LLM analyzer (for example a Stop hook that runs `kiro-cli chat --agent <analyzer>
--no-interactive` over the session transcript) can write the same pending format
(`schemas/pending.schema.json`). The statistical pipeline here needs no LLM at all.

## Turn it on

1. Set `"enabled": true` in `learning/config.json` (or `export HARNESS_LEARNING_ENABLED=1`).
2. Register the capture hook on PostToolUse and UserPromptSubmit, command
   `python3 -m learning.observe` run from the kit root (or set `HARNESS_HOME`), or
   enable the kit's `observe` and `prompt-capture` hooks (same observation format).
3. At session end (or on a schedule): `python3 -m learning.loop analyze`.
4. When you want to review: `python3 -m learning.loop promote` (dry run, lists ids), then
   `python3 -m learning.loop promote --apply --approve <id> [--approve <id>] [--reject <id>]`
   for the candidates you agree with (or `--apply --interactive` to answer y/n per candidate).
   `--apply` with no ids changes nothing.
5. Monthly: `python3 -m learning.loop review` and read the ledger.

Check state any time: `python3 -m learning.loop status`.

Optional LLM analyzer: enable `.kiro/hooks/retro-stop.json`, move
`.kiro/agents-available/cassandra.json` into `.kiro/agents/` (or set `HARNESS_RETRO_AGENT` to an
agent you have), and set `HARNESS_RETRO_ANALYZE=1`. At most once per session every 24 hours
(`HARNESS_RETRO_THROTTLE_H`) and after 5 turns (`HARNESS_RETRO_MIN_TURNS`), it starts one
headless V3 run that writes a candidate file to `learning/state/pending/`. The analyzer agent can
write only there and in `.kiro/retro/`, so its candidates still need your `--approve`. If the agent
is not installed, the run is skipped and `logs/retro-stop.log` says so.

## Walkthrough: instinct -> proposed rule -> named hook -> you approve

One lesson climbing the ladder, with synthetic data. Say that over a week you corrected the
agent four times for putting the wrong weekday next to a date in an email draft ("no, actually
March 24 is a Tuesday").

1. **Instinct.** With the loop on and the capture hooks enabled, those turns land in
   `logs/observations.jsonl`. `python3 -m learning.loop analyze` counts the corrections and
   writes a candidate to `learning/state/pending/instincts-<timestamp>.json`:
   ```json
   {"trigger": "When about to call email_draft after the user has corrected a similar call",
    "do": "Re-read the user's correction and restate the corrected parameters before calling email_draft again",
    "severity": "high", "confidence": 0.5, "count": 4, "pattern": "correction:email_draft"}
   ```
2. **Proposed rule.** `python3 -m learning.loop promote` is a dry run. It prints one decision per
   candidate with an `id`, the merit `score`, and the `nearest` existing rule with its similarity,
   so you can see whether the lesson is new. Nothing is written yet.
3. **Named hook.** Now you decide which rung the lesson belongs on. The corrections were all
   wrong weekdays, which a machine can check, so the rule should point at a hook rather than stay
   a sentence. The kit already has one: `date-check` (`hooks/date_check.py`). Make sure it is on
   (`"enabled": true` in `.kiro/hooks/date-check.json`; the `coder` profile ships it off) and that
   your draft tool is listed in `gate-tools.json` `outbound_text_tools`. Prove it blocks:
   ```bash
   echo '{"hook_event_name":"PreToolUse","tool_name":"email_draft","tool_input":{"subject":"Sync on Monday, March 24, 2026"}}' \
     | python3 hooks/date_check.py; echo "exit=$?"     # exit=2, "that date is a Tuesday"
   ```
   If no hook fits, write one and its test (README, "Grow it from here").
4. **You approve.** `python3 -m learning.loop promote --apply --approve <id>` writes only that
   candidate to the "## Auto-Learned" section of `learning/learned/global.md`, which the
   `retro-spawn` hook injects at session start. If the hook already covers the lesson completely,
   `--reject <id>` is the better answer: one check beats two copies of the same rule. Then add the
   hook to the rule's line in `.kiro/steering/core-rules.md` (`Enforcement:`), so the next reader
   knows what backs it.

## Safety switches (all default-inert)

| # | Switch | Default | Effect |
|---|--------|---------|--------|
| 1 | `enabled` | false | master switch. Off means no capture, no analysis, no writes |
| 2 | `max_pending` | 20 | hard cap on queued candidates. Extra candidates are dropped and counted |
| 3 | `cap_active` | 50 | at the cap, new rules are held for review and only reinforcement applies |
| 4 | `promote` without `--apply` AND ids | dry run | nothing is written until a human approves each candidate by id, with no novelty shortcut |
| 5 | archive, never delete | always | processed and malformed pending files are moved, not removed |
| 6 | redaction | always | `observe.py` and the capture hooks replace credential-shaped strings and email addresses before logging |
| 7 | one path set | always | `config.json` `paths` is read by the hooks and the loop alike, so promoted rules are the ones injected |

Provenance (`source_trust`, lineage) lives in the state JSON only, never in the markdown that hooks
inject, so it cannot be misread as an instruction. Keep rules free of names, IDs and incident
details: write the lesson, not the evidence.

## Files

| # | File | Role |
|---|------|------|
| 1 | `config.json` | settings (loop off, caps, thresholds, paths) |
| 2 | `observe.py` | capture hook, schema in `schemas/observation.schema.json` |
| 3 | `instincts.py` | statistical analyzer, confidence, state, pending staging |
| 4 | `promote.py` | merit gate, human-approved apply |
| 5 | `schema.py` | lossless reader/writer for `learned/*.md` |
| 6 | `review.py` | clustering and pre-verdict ledger |
| 7 | `consolidate.py` | skill-overlap proposals |
| 8 | `recall.py` | brain recall before research |
| 9 | `embed.py` | keyword-cosine similarity, optional model2vec via `HARNESS_EMBED_MODEL` |
| 10 | `compat.py` | stand-ins: fcntl lock, no-op health and telemetry recorders |
| 11 | `learned/global.md` | seed rules (generic) plus the Auto-Learned section |
| 12 | `learned/EXAMPLE-instinct.md`, `learned/skill-rules/EXAMPLE.md`, `learned/observations.md` | templates |

Not included: a weekly "highlight" evaluator for status reports (too tied to one role), and the
upstream-repo watcher (a separate idea from this loop).

## Tests

`python3 -m pytest -q tests/test_brain_and_learning.py`
