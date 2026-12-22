---
date: 2026-03-29
type: communication-standard
parent: "[[comm-standards]]"
tags:
  - type/communication-standard
  - scope/all-projects
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Research Methodology

Every example in this note is synthetic: invented to show a pattern, not taken from a real customer exchange.

Structured approach to researching customer questions before composing a response.

## Principle

Never compose a response from memory or training data alone. Research every technical claim against current documentation. Read the actual sources, not just search result snippets.

## Source Quality Hierarchy

Sources are ranked by authority. When sources conflict, higher-ranked sources take precedence.

| Tier | Source Type | Authority | Example |
|------|-----------|-----------|---------|
| 1 | Official AWS documentation | Highest | docs.aws.amazon.com, AWS whitepapers |
| 2 | Official AWS blog posts | High | aws.amazon.com/blogs/ |
| 3 | AWS re:Post verified answers | High | repost.aws (AWS-verified) |
| 4 | Official project documentation | High | gvisor.dev, katacontainers.io |
| 5 | Reputable engineering blogs | Medium | Company engineering blogs with named authors |
| 6 | Community tutorials/guides | Medium | Medium, Dev.to with working code examples |
| 7 | Forum posts / Stack Overflow | Low | Useful for troubleshooting, not for architecture claims |
| 8 | AI-generated summaries | Do not cite | Never cite another AI's output as a source |

**When citing in customer responses:**
- Tier 1–2: Cite directly, high confidence
- Tier 3–4: Cite with context ("AWS re:Post confirms..." or "The gVisor documentation states...")
- Tier 5–6: Cite as supplementary ("A walkthrough by [Company] demonstrates...")
- Tier 7: Use for context but don't cite as authoritative
- Tier 8: Never cite

## Primacy Axis (orthogonal to tier)

Source primacy is independent of tier and modifies confidence. The Research Loop's
`utils/source_score.py` applies it as a numeric modifier (primary +1.0, tertiary -1.0).

| Primacy | Definition | Example |
|---------|-----------|---------|
| Primary | The origin of the claim | AWS pricing page for a price; the paper that introduced a method |
| Secondary | Reports/summarizes a primary | A blog explaining an AWS feature |
| Tertiary | Aggregates secondaries | A "top 10 services" listicle; an AI summary of blogs |

**Non-negotiable:** a claim is "confirmed" ONLY when traced to a PRIMARY source. A single
source (N=1) never exceeds "likely" regardless of tier.

## Recency Half-Life (perishable claims)

Perishable claims decay in confidence with age. The Research Loop forces re-verification
past the fresh window (`perishable_fresh_days: 90` in `config/research-loop.yaml`).

| Claim type | Fresh window | Action past window |
|-----------|-------------|--------------------|
| Pricing | 30 days | Re-verify live (pricing page) |
| Region availability / quotas | 60 days | Re-verify live (regional services / quotas page) |
| Feature status (Preview/GA) | 90 days | Re-verify (What's New / service docs) |
| Benchmark / performance numbers | 90 days | Re-verify or flag with date |
| Architecture / design principles | 12 months | Verify if referenced externally |

Within the fresh window a perishable claim gets +0.5; past it, -1.0 (forcing re-verify).
Every perishable claim in a report carries a `verify_by:` tag.

## Research Process

### Step 1: Understand the Question

Before searching, identify:
- **What exactly is the customer asking?** Restate in your own words.
- **What are their requirements?** List each one explicitly (e.g., "elevated rights" AND "isolation").
- **What's their current setup?** Note technologies they mention (e.g., GKE Sandboxes).
- **What's the implicit context?** Migration? Greenfield? Compliance requirement?

### Step 2: Search Broadly

Run multiple parallel searches covering:
- The customer's current technology (understand what they have today)
- AWS equivalents or alternatives
- Open-source solutions that work on AWS
- AWS best practices and architectural guidance
- Community experiences and implementation guides

**Search strategy:**
- Use specific technical terms, not vague queries
- Search for the technology name + "AWS" + "EKS" (or relevant service)
- Search for the AWS whitepaper or best practices guide on the topic
- Search for comparison articles (e.g., "gVisor vs Kata Containers")

### Step 3: Read the Actual Documentation

**Do not rely on search result snippets.** Open the actual pages and read the relevant sections.

For each source:
- Read the section that's relevant to the customer's question
- Note the exact claims made (with quotes if needed)
- Note the date of the content (is it current?)
- Note any caveats, limitations, or prerequisites mentioned
- Note the authority level (Tier 1–8)

### Step 4: Cross-Reference

For every key claim, verify it appears in at least two independent sources:
- If only one source mentions it, flag it as "based on [single source]"
- If sources conflict, note the conflict and go with the higher-tier source
- If a community source contradicts official documentation, the official documentation wins

### Step 5: Classify and Organize

Before writing, organize findings into:

**Confirmed facts** (multiple Tier 1–4 sources agree):
- State with confidence, cite the primary source

**Likely accurate** (single Tier 1–4 source, or multiple Tier 5–6 sources):
- State with appropriate hedging: "According to [source]..."

**Unverified** (only Tier 6–7 sources):
- Either verify further or omit. If included, clearly attribute: "Community reports suggest..."

**Conflicting information:**
- Present both sides: "AWS documentation states X, while [community source] reports Y. We recommend validating with your own testing."

### Step 6: Identify Gaps

Before writing, ask:
- Are there options I haven't explored?
- Have I evaluated every option against ALL of the customer's requirements?
- Are there recent developments (last 6 months) that change the landscape?
- Is there an AWS whitepaper or best practices guide I should reference?

## Handling Specific Situations

### When You Can't Find an Answer
Say so. "I wasn't able to find definitive documentation on this. I'd recommend [specific next step]." Never fill gaps with assumptions.

### When Information Is Outdated
Note the date: "The most recent documentation I found is from [date]. This may have changed: I'd recommend verifying with AWS support."

### When Sources Conflict
Present the conflict transparently: "AWS documentation states [X], but a [date] community guide reports [Y]. The discrepancy may be due to [reason]. I'd recommend testing in your environment."

### When the Customer's Technology Is Unfamiliar
Research it first. Understand what GKE Sandboxes actually do before searching for AWS equivalents. Don't search for equivalents of something you don't understand.

### Negative Existence Claims (CRITICAL)

Before stating that something does NOT exist (a meeting, a document, a prior discussion, an agreement), you MUST verify across multiple sources. A single source returning empty is never sufficient.

**Verification matrix for "does X exist?" claims:**

| Claim Type | Sources to Check |
|-----------|-----------------|
| Meeting exists? | Calendar API + email invites (search organizer name) + Slack mentions + meeting-notes/ |
| Document exists? | SharePoint + email attachments + Slack file shares + knowledgebases/ |
| Prior discussion? | Email threads + Slack channels + meeting notes + the task tracker comments |
| Agreement/commitment? | Email sent items + Slack outbound + meeting action items + the task tracker tasks |
| Service/feature exists? | AWS docs + pricing page + region availability + service quotas page |

**Language for negative results:**

| BAD (absolute claim) | GOOD (epistemic hedge) |
|---------------------|----------------------|
| "There is no meeting scheduled" | "I couldn't find a meeting in the calendar or email invites" |
| "This was never discussed" | "I couldn't find prior discussion in email, Slack, or meeting notes" |
| "No document exists for this" | "I wasn't able to locate a document on SharePoint or in the brain" |
| "We haven't committed to this" | "I couldn't find a record of this commitment in sent items or Slack" |
| "This feature doesn't exist" | "I couldn't find this feature in the current documentation" |

### Brain Data Verification (CRITICAL)

The harness brain (knowledgebases/, compete/, pulse files) is a curated knowledge base, but it is NOT a live source. Brain data can be stale from the moment it's written.

**Verification process for brain-sourced claims:**

1. EXTRACT: List every factual claim from brain data you plan to use
2. CLASSIFY each claim:
   - Static facts (architecture descriptions, design principles) -- lower risk, verify if >60 days old
   - Dynamic facts (pricing, regions, quotas, feature status, GA/Preview) -- ALWAYS verify live
   - Competitive claims (vs Azure, GCP) -- ALWAYS verify both sides live
   - Numbers (counts, percentages, limits) -- ALWAYS verify live
3. VERIFY: For each dynamic/competitive/numeric claim, fetch the current source:
   - AWS docs page, pricing page, region page, service quotas page
   - Competitor's current documentation (not our brain's summary of it)
4. MARK: For each claim in your draft, note verification status:
   - Verified (live source checked, claim confirmed)
   - Updated (brain was stale, corrected from live source)
   - Unverifiable (no public source found -- drop or flag explicitly)
   - Stale risk (couldn't verify live, using brain data with date caveat)

**Perishable claim types (ALWAYS verify live):**

| Claim Type | Why Perishable | Where to Verify |
|-----------|---------------|----------------|
| Region availability / counts | Regions added quarterly | AWS regional services page |
| Pricing | Changes without notice | AWS pricing page for the service |
| Service quotas / limits | Adjusted per account and over time | Service Quotas console or docs |
| Feature status (Preview/GA) | Transitions happen silently | AWS What's New or service docs |
| Cold start / performance | Varies by config and improves over time | Benchmarks, not marketing |
| Competitive comparisons | Both sides change independently | Check BOTH vendor's current docs |
