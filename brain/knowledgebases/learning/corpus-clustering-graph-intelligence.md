---
date: 2026-09-18
type: reference
slug: corpus-clustering-graph-intelligence
tags:
  - type/reference
  - project/harness
  - scope/intelligence-layer
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Corpus Clustering + Graph Intelligence (distilled)

Reusable methods reference for clustering/deduping short text and building a
traversable brain/skill graph in a Python + Bedrock + local open-source stack.

## Track A: clustering & dedup of short rules

- **Embed with a hosted embedding model** (for example an Amazon Nova embeddings model on Amazon
  Bedrock; check the model id, dimensions and Region in the docs): pick a mid-size dimension,
  L2-normalize, cache to disk. Add it as a tier *alongside* a local small embedding model, not a
  replacement. [PERISHABLE]
- **Best drop-in: SemHash (MIT, MinishLab).**
  `from_embeddings()` → `self_deduplicate()` (near-dup clusters), `self_filter_outliers()`
  (reject candidates), `self_find_representative()` (keep candidates). Explainable:
  duplicate clusters + similarity + `rethreshold()`.
- **Data-driven retention (replaces arbitrary cap):** don't default to HDBSCAN. A Nov-2025
  short-text study (arXiv 2511.19350, CC BY 4.0) shows **spectral Laplacian-eigengap
  k-estimate → K-Means/HAC beats HDBSCAN/OPTICS/Leiden** on short text; use its
  **Cohesion Ratio** (correlates with NMI > silhouette) as the label-free quality metric.
  Build a compare-and-pick harness (spectral-k/KMeans/HAC vs HDBSCAN vs silhouette-swept
  KMeans), scored by silhouette + Cohesion Ratio; at a few hundred rules it runs in seconds.
- **Prune per theme with MMR** (Carbonell & Goldstein 1998, ~10 lines): diversity-preserving
  top-k selection down to the target.
- **Merit/redundancy score** from existing fields (confidence × reinforcement × recency-decay)
  + two new cosine signals (max-similarity, cluster membership). No new model.

## Track B: traversable brain/skill graph

- **Go in-process: NetworkX (BSD-3).** At ~450 nodes it covers centrality (betweenness/
  eigenvector/PageRank), **native Leiden**+Louvain communities, shortest-path/ego neighbourhoods,
  and `connected_components` (orphans/islands). Wrap a vault scanner (notes as nodes, wikilinks as edges) in `nx.Graph`.
- **Semantic-neighbour edges for free:** kNN over the existing vectors (sqlite-vec/Vicinity)
  adds "should-be-linked" edges the wikilink graph lacks = drift/orphan signal.
- **Read, don't run:** `nano-graphrag` (~1100 LOC, MIT) for entity/relation + community-report
  patterns; `awslabs/graphrag-toolkit` (Apache-2.0) as the AWS-native reference (Neptune-heavy).
- **Scale-out only if needed:** igraph+leidenalg (faster, but **GPL**: local tool only, never
  vendor into a distributed artifact). **graph-tool / Neo4j / Neptune = overkill** for a
  single-user local vault.

## Impractical-for-us flags
BERTopic in full (take only its c-TF-IDF labeler) · LanceDB/FAISS as a *new* store (already
have sqlite-vec + Vicinity) · MinHash-LSH (embedding-cosine dedup wins for semantic near-dups) ·
graph-tool (install pain) · managed graph DBs (no single-user justification) · GraphRAG stacks
as runtime (Docker/k8s/Neptune).

## Related
- [[instinct-intelligence]] · [[recursive-learning-agents]]
