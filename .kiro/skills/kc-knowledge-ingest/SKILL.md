---
name: kc-knowledge-ingest
description: 'Ingest the harness brain into Kiro Crew''s native Knowledge Library (graph + FTS5 + vector) and keep it correct. Use when: ''ingest the brain into KC'', ''rebuild the knowledge graph'', ''add a knowledge namespace'', ''KC knowledge'', ''local_knowledge_search setup'', ''wire kirocrew-core''. Domain namespaces derived from path; ingest_excludes -> per-source ignore_patterns opt-out (never .kiroignore); pii stays at git/AWS egress.'
metadata:
  agent: zeus
  pipeline: zeus
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# KC Knowledge Ingest

Ingest the harness brain into KC's native Knowledge Library as **domain namespaces**. The authoritative
DESIGN + rationale lives in `knowledgebases/kc-knowledge-namespace-design.md`: READ IT FIRST. This
skill is the HOW-TO.

## The rules (do not violate)

1. **Namespace = brain domain, DERIVED from the directory**: `people/`→`people`, `projects/`→
   `projects`, `meeting-notes/`→`meetings`, `knowledgebases/`→`knowledge`, `reports/`→`reports`.
   NEVER add a `namespace:` frontmatter field (it would drift + need backfill).
2. **Namespace is a RELEVANCE filter, NOT a security boundary** (KC's own schema says so). Never
   describe it as a PII control. PII is enforced at the **git/AWS egress gate** (already fail-closed)
   + which dirs are ingested per gateway.
3. **Opt-out = `config/kc-knowledge.yaml -> ingest_excludes`** (NOT a frontmatter field, NOT a
   `.kiroignore`). The driver writes them into each source's `properties.ignore_patterns`.
   NEVER write a `.kiroignore` for ingest: the Kiro agent treats every `.kiroignore` as a
   file-READ deny list, and KC only reads one at a source root.
   There is no source-based meeting exclusion: every meeting note is ingested.
4. **Brain = source of truth; the graph is a rebuildable projection**: re-ingest any time.

## Ingest (idempotent)

```
python3 utils/kc_knowledge_ingest.py                      # dry-run: plan + drift report (exit 3 = drift)
python3 utils/kc_knowledge_ingest.py --apply              # create + confirm missing sources
python3 utils/kc_knowledge_ingest.py --apply --reconcile  # also recreate drifted sources
python3 utils/kc_knowledge_ingest.py --root ~/harness-brain --apply --reconcile   # box
```
Creates one `local_folder` source per domain namespace (`properties.ignore_patterns` from
`ingest_excludes`) and CONFIRMS it (KC parks new folders in `pending_confirmation`). KC has no
API to edit source properties, so a changed exclude list is applied by `--reconcile`
(delete + recreate, operator props like `chunk_budget` preserved); KC then re-indexes, paced.

## Add a NEW namespace (new brain domain)

1. The new content must live in its own top-level brain dir (e.g. `signals/`).
2. Add the dir→namespace mapping to `config/kc-knowledge.yaml` (`namespaces:`).
3. Re-run the driver. Do NOT stamp any frontmatter; the mapping is path-derived.

## Opt a path OUT of the graph

Add a pattern to `ingest_excludes` in `config/kc-knowledge.yaml` (basename patterns match at any
depth; `/x` anchors; `dir/` excludes a tree; no `!`), then run `--apply --reconcile`. Commit it.
Verify by listing the source's files (`GET /api/knowledge/sources/{id}/files`), not by trusting config.

## Wire an agent to query the graph (A-F2)

`local_knowledge_search` is only available to an agent whose `mcpServers` include `kirocrew-core`.
Add it to the agents that should reason over the graph (zeus + the researchers). After wiring, VERIFY
LIVE: a real `local_knowledge_search` call must return cited hits for that agent (gate 4/10). Never
assume "every agent can search"; it is false until the server is wired.

## Verify (VG)

- Live `local_knowledge_search` returns graph-grounded, CITED hits (type/doc/section/line).
- Namespace scoping behaves as a relevance filter (within-namespace focuses; no-namespace spans all).
- `scripts/dual-run-check.sh <remote-host>` = BOTH GREEN.
- Citations are mandatory: treat an uncited answer as suspect (workshop rule).

## References
- Design + rationale: `knowledgebases/kc-knowledge-namespace-design.md`
