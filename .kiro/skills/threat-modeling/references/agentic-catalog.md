---
type: reference
pii: none
tags:
  - type/reference
  - topic/threat-modeling
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Agentic / LLM threat catalog (ids only, our own wording)

IDs refer to the OWASP Top 10 for LLM Applications 2025 and the OWASP Top 10 for Agentic Applications
(links below), licensed CC BY-SA 4.0 by the OWASP Foundation
(https://creativecommons.org/licenses/by-sa/4.0/). This file does not reproduce their text.

The `thm check` coverage gate asks that every applicable id below is either tagged in the threat
model or explicitly marked not applicable with a reason. The ids are the only thing taken from
OWASP. The one-line meanings are ours and are not OWASP's titles or descriptions. Read the official
pages for the risk names, descriptions, scenarios and mitigations, and check the ids against the
current edition before you rely on this file (lists are re-ranked between editions).

- OWASP Top 10 for LLM Applications: https://genai.owasp.org/llm-top-10/
- LLM list, 2026 edition (the numbering used in the `LLM` rows below): https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/
- OWASP Top 10 for Agentic Applications: https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/

## LLM ids (2026 numbering)

| # | Id | What it means in this kit (our wording) |
|---|----|------|
| 1 | LLM01 | Text the model reads can steer it away from what you asked. |
| 2 | LLM02 | The model or one of its tools shows data to someone who should not see it. |
| 3 | LLM03 | The model can do more than the task needs, and nobody checks before it does. |
| 4 | LLM04 | A model, package or tool you depend on is not what you think it is. |
| 5 | LLM05 | Bad data in training, tuning or retrieval changes how the model behaves. |
| 6 | LLM06 | One request or loop can use up money, time or compute with no upper bound. |
| 7 | LLM07 | The model states something false and a person or a tool relies on it. |
| 8 | LLM08 | Instructions or context meant to stay hidden can be read out. |
| 9 | LLM09 | The retrieval layer (vector store, index) leaks data or can be tampered with. |
| 10 | LLM10 | Model output reaches a shell, a browser or a parser without a check. |

## ASI ids (agentic list)

| # | Id | What it means in this kit (our wording) |
|---|----|------|
| 1 | ASI01 | Text the agent reads replaces the goal it was given. |
| 2 | ASI02 | The agent's own tools are used for something other than their purpose. |
| 3 | ASI03 | The agent acts with credentials or rights beyond what its task needs. |
| 4 | ASI04 | A tool, plugin, server or agent it loads has been swapped or tampered with. |
| 5 | ASI05 | The agent causes code to run that nobody expected. |
| 6 | ASI06 | Stored memory or context is polluted and steers later runs. |
| 7 | ASI07 | Messages between agents can be forged, read or replayed. |
| 8 | ASI08 | One agent's fault spreads to the others. |
| 9 | ASI09 | The agent's framing talks the person into approving something. |
| 10 | ASI10 | An agent drifts from its remit or acts outside it. |

## How the harness uses it
1. `thm plan` lists the items that apply to the system's components (model calls, tools,
   memory, multi-agent links, human approval points).
2. Phase 6 of the STRIDE run tags each threat with the matching id (`LLM01`, `ASI02`, ...).
3. `thm check` fails (exit 2) when an applicable id is neither tagged nor marked
   not-applicable with a reason. Keyword matches do not count.

Licence note: the OWASP lists are published under CC BY-SA 4.0. This file uses only the item ids,
with attribution and links, and gives each id a one-line meaning in our own words. See `THIRD_PARTY.md`.
