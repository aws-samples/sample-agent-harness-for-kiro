---
date: 2026-03-26
type: kiro-prompt
acronym: RE
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Deep Research (RE)

**Aliases**: research, deep dive, investigate, look into, what do we know about

**Trigger**: `@re` or say any alias above.

```
Research {topic} thoroughly:

0. LOCAL RESEARCH ASSISTANT (optional; preferred for multi-source deep dives):
   If the local RAG app is available (local_rag_status returns OK), use local_rag_research:
   - local_rag_research(topic="{topic}", output_format="report", sources="all")
   - This searches your indexed brain via semantic RAG + knowledge graph + web
   - Auto-saves results to docs/research/ with provenance
   - For internal-only topics: sources="brain" or sources="internal"
   - Skip to step 1-4 only if the local research assistant is unavailable or for quick factual lookups

1. BRAIN FIRST: Search knowledgebases/, people/, projects/ for existing knowledge
   - Use the local research index (optional) search/entities/graph for fast offline lookup
2. WEB SEARCH: Search for current information (official docs > blogs > news)
3. CROSS-REFERENCE: Verify brain claims against live sources
4. SYNTHESIZE: Combine findings into a structured summary

Output format:
- **Summary**: 2-3 sentence answer
- **Key Findings**: bullet points with source citations
- **Comparison Table**: if comparing options/technologies
- **Provenance**: source, URL, date for each claim
- **Gaps**: what we don't know / couldn't verify
- **Recommendation**: if applicable

Write findings to knowledgebases/{topic-slug}.md if the research is reusable.
Print to screen if it's a one-time question.
```
