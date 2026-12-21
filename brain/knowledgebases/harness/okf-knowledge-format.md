---
date: 2026-10-21
type: reference
pii: none
status: stable
generated: { by: "zeus/claude", at: "2026-10-21T12:00:00Z" }
verified: { by: "human:author", at: "2026-10-21T12:00:00Z" }
tags:
  - type/reference
  - topic/knowledge-format
  - topic/agentic-context
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Open Knowledge Format (OKF): Reference & the harness Alignment

What OKF is, how it compares to the harness Obsidian brain, and what the harness adopted from it.
This card is the durable KB entry for that comparison.

> This card itself uses the OKF-aligned trust frontmatter (`generated`/`verified`/`status`)
> that the harness adopted, a live example of the convention.

## What OKF is

**Open Knowledge Format**: Google Cloud's open, vendor-neutral spec (v0.2, announced
2026-06-12; Apache-2.0) for representing knowledge as a **directory of Markdown files with YAML
frontmatter** that AI agents read without custom integrations. Formalizes Karpathy's
"LLM Wiki" pattern (https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). Spec: https://github.com/GoogleCloudPlatform/open-knowledge-format

Core shape (same as our vault):
- One **concept** per `.md` file; file path = concept id. Only required frontmatter: `type`.
- Standard markdown links form an untyped **graph**. `index.md` = progressive disclosure;
  `log.md` = change history.
- **v0.2 trust families** (optional, absence is meaningful): `sources[]` (provenance +
  credibility signals), `generated`/`verified` → trust tiers (unverified / machine-confirmed
  / human-reviewed via the `human:` prefix), `status`, `stale_after`. Actor convention:
  `agent/model`, `human:alias`, `process:name`.
- **Attested Computation** (`type: Attested Computation`): `runtime`+`parameters`+`executor`
  +deterministic `attester`: confirm a number was produced the sanctioned way.
- Philosophy: **format, not platform**; minimally opinionated.

## OKF vs. the harness brain (summary)

| Dimension | OKF v0.2 | the harness brain | Edge |
|---|---|---|---|
| Storage/graph | MD+YAML, md links | MD+YAML vault, `[[wikilinks]]` | tie |
| Required fields | `type` only | `date,type,pii,tags` enforced | the harness (governance) |
| PII/secrets gate | none | hard pre-commit gate | **the harness** |
| Trust tiers (corpus-wide) | `generated`/`verified` | was research-only → now all cards | aligned (P1) |
| Freshness | `status`/`stale_after` | `verify_by` + `stale_after` | aligned (P1) |
| Verified numbers | Attested Computation | now supported (P4) | aligned |
| Portability/interop | universal, no-SDK | now has OKF export (P2) | aligned |

the harness is stricter on governance **by design** (hard PII gate, required date/tags); OKF is a
public interop format with no reason to enforce those.

## What the harness adopted

- **Trust and freshness frontmatter** on every card (`generated`, `verified`, `status`,
  `stale_after`), validated warn-only. See [[frontmatter-contract]].
- **Actor convention** (`agent/model`, `human:alias`, `process:name`) in provenance fields.
- **OKF export (optional):** render the shareable (`pii: none`) part of the brain as a conformant
  OKF bundle, with a fail-closed PII boundary on both sides of the export.
- **Attested computation:** a deterministic re-derivation gate for numeric claims (see the
  attested-computation example in `brain/examples/`).

## What the harness deliberately did NOT change

- Keep `[[wikilinks]]` in the authoring vault (Obsidian + backlinks are load-bearing);
  convert to OKF links only in the export.
- Did NOT relax the required-field contract to OKF's `type`-only minimum.
- Did NOT adopt OKF as the store: it is an interop/export layer, not a vault replacement.

## Related

- [[frontmatter-contract]]: the required and optional fields in this kit
- [[agentic-harness-engineering]]
