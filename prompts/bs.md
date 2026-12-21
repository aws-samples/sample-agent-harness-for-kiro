---
date: 2026-03-25
type: kiro-prompt
acronym: BS
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# BS: Deep multi-source brain search with provenance citations

**Aliases**: brain search, deep search, what do we know, search brain, find in brain

**Trigger**: `@bs` or say any alias above.

Deep multi-source brain search with provenance citations. Best used with hermes agent.

```
Search for {topic} across all brain sources. Follow this procedure:

1. HYBRID BRAIN SEARCH (preferred): python3 -c "from utils.brain_search import brain_search; import json; print(json.dumps(brain_search('{topic}', limit=10), indent=2))"
   This uses BM25 + vector + RRF fusion across all indexed chunks. Falls back to BM25-only if vectors unavailable.
   If brain index doesn't exist: python3 utils/brain_index.py --full (rebuilds the index)
2. GREP FALLBACK: If brain_search returns empty or index missing, grep knowledgebases/, people/, projects/, meeting-notes/
3. SLACK SEARCH: search_messages for recent discussions
4. SHAREPOINT: docs_search for documents
5. INTERNAL: enterprise_search for wiki and docs content
6. CROSS-REFERENCE: combine findings, resolve conflicts, note freshness

For each finding, provide provenance:
- Source: file path or URL
- Date: when the information was created/updated
- Confidence: high (primary source) / medium (secondary) / low (inferred)

Present as a structured summary with [[wikilinks]] to vault sources.
```

---
