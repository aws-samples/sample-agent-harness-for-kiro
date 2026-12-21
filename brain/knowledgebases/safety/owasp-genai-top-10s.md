---
date: 2026-11-10
type: reference
pii: none
source: https://genai.owasp.org/llm-top-10/
tags:
  - type/reference
  - topic/threat-modeling
  - topic/agentic-ai
  - topic/owasp
generated:
  by: zeus/claude
  at: 2026-11-10T00:00:00+01:00
stale_after: 2027-06-01T00:00:00+00:00
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# OWASP GenAI Top 10 ids

Part of [[threat-modeling-moc]]. IDs refer to the OWASP Top 10 for LLM Applications 2025
(https://genai.owasp.org/llm-top-10/) and the OWASP Top 10 for Agentic Applications
(https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/), licensed
CC BY-SA 4.0 by the OWASP Foundation (https://creativecommons.org/licenses/by-sa/4.0/). This file does not reproduce their text.
Read the OWASP pages for the official risk names, what each risk means and how to reduce it. The
one-line meanings below are our own wording for how the kit uses each id. They are not OWASP's titles.

## LLM ids, 2025 numbering

The 2025 list is archived. The 2026 LLM list (https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/)
renumbers the ids (for example the excessive-agency item is LLM06 in 2025 and LLM03 in 2026). The 2026 ids
are in `.kiro/skills/threat-modeling/references/agentic-catalog.md`; `docs/THREAT-MODEL.md` tags with the 2025 ids.

| # | Id | Meaning in this kit (our wording) |
|---|----|------|
| 1 | LLM01 | Text the model reads steers it away from the task. |
| 2 | LLM02 | Data shown to someone who should not see it. |
| 3 | LLM03 | A dependency (model, package, tool) is not what it seems. |
| 4 | LLM04 | Bad data changes the model's behaviour. |
| 5 | LLM05 | Model output used by a shell, browser or parser without a check. |
| 6 | LLM06 | The model can act beyond what the task needs. |
| 7 | LLM07 | Hidden instructions or context can be read out. |
| 8 | LLM08 | The retrieval layer leaks or is tampered with. |
| 9 | LLM09 | A false statement from the model is relied on. |
| 10 | LLM10 | One request can use unbounded money, time or compute. |

## ASI ids (agentic list)

| # | Id | Meaning in this kit (our wording) |
|---|----|------|
| 1 | ASI01 | Text the agent reads replaces its goal. |
| 2 | ASI02 | The agent's tools are used for something they were not meant for. |
| 3 | ASI03 | The agent acts with more rights than its task needs. |
| 4 | ASI04 | A tool, server or agent it loads has been swapped. |
| 5 | ASI05 | Code runs that nobody expected. |
| 6 | ASI06 | Stored memory or context is polluted and steers later runs. |
| 7 | ASI07 | Messages between agents can be forged or replayed. |
| 8 | ASI08 | One agent's fault spreads to others. |
| 9 | ASI09 | The agent's framing talks the person into approving. |
| 10 | ASI10 | An agent drifts from its remit. |

## Crosswalk (ours, approximate, 2025 LLM ids)

| # | LLM 2025 | ASI |
|---|----------|-----|
| 1 | LLM01 | ASI01 |
| 2 | LLM06 | ASI02 |
| 3 | LLM06 | ASI03 |
| 4 | LLM03 | ASI04 |
| 5 | LLM05 | ASI05 |
| 6 | LLM04, LLM08 | ASI06 |
| 7 | - | ASI07 |
| 8 | LLM09 | ASI08 |
| 9 | - | ASI09 |
| 10 | - | ASI10 |
| 11 | LLM10 | - |

The crosswalk is our own mapping, made by us, and is released under this kit's licence. OWASP also
publishes "Agentic AI - Threats and Mitigations" (threat ids T1-T15). Tag threats in a model with ids
from any of these public lists; keep one crosswalk so a coverage check can accept all.
