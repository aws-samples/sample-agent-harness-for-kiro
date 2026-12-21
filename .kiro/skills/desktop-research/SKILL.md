---
name: desktop-research
description: 'Deep multi-source research through a local RAG/research assistant exposed as an MCP. Use when: ''research'', ''deep dive'', ''investigate'', ''what do we know about'', ''look into''. Semantic search over pre-indexed local files plus optional web, synthesized into a cited report that is auto-saved to docs/research/.'
metadata:
  agent: hermes
  pipeline: hermes (via local-rag-mcp)
  pii: none
  connectors: [local-rag]
  requires:
    mcp: [local-rag-mcp]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Desktop research

Deep research through `<local-rag-mcp>`: any local assistant that indexes your files
(vector + keyword hybrid, optionally a knowledge graph) and can also search the web.

## What it does
1. Hybrid search over the local index.
2. Optional knowledge-graph traversal.
3. Reads the relevant files.
4. Optional web search.
5. Synthesizes a structured, cited report.
6. Auto-saves to `docs/research/{date}-{slug}.md` with frontmatter (`pii:` label included).

## Usage
- **Quick lookup (under a minute)**: `local_rag_research(topic="...", output_format="brief", sources="brain")`
- **Standard report (1-3 min)**: `local_rag_research(topic="...", output_format="report")`
- **Exhaustive (async)**: `local_rag_research(topic="...", output_format="deep", async=true)`
  returns a thread id; poll with `local_rag_research(thread_id="...")`.

## Source scoping

| # | Value | Searches | Use when |
|---|-------|----------|----------|
| 1 | `all` | local files + web | default |
| 2 | `internal` | local files only | sensitive topics: nothing leaves the machine |
| 3 | `external` | web only | market or public research |
| 4 | `brain` | the harness vault only | internal context |

## Rules
- Cited claims only. A claim without a source is dropped or marked `[UNVERIFIED]`.
- For anything external-facing, route the result through `research-loop` (citation gate,
  cross-verify, independent fact check) before it is used.

## Fallback
If the assistant is not running, fall back to the harness's own brain search (BM25 + vector)
and the `research-loop` workflow. Report the fallback in the output.
