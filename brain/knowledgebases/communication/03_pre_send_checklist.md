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

# Pre-Send Checklist

Run this checklist against every customer response before sending. No exceptions.

## Voice (friendly + professional + human: the two-sided line)

- [ ] Proper capitalization and punctuation throughout (no all-lowercase styling, apostrophes in contractions)
- [ ] Complete sentences; no fragment-as-style, no dropped subjects for effect
- [ ] No slang or textspeak ("yeah", "gonna", "lol", "tbh", "ngl", "imo")
- [ ] Correct product names and spelling (Claude Code, AgentCore, EFS)
- [ ] Reads human, not robotic: no staged openers ("The short version:", "Two are worth calling out"), no filler ("clean fit", "largely gone"), no not-X-but-Y padding, em-dashes minimal
- [ ] Warm and direct without being casual/amateur: a sharp senior engineer who writes well
- [ ] Channel-appropriate: customer email = zero emoji/slang; internal Slack = an emoji or two OK, still full sentences
- [ ] Standard: `14_voice_standard.md`

## Honesty

- [ ] No fabricated personal or team experience ("I've worked with...", "we've helped...")
- [ ] No unsubstantiated claims ("most customers", "commonly", "typically", "gaining traction")
- [ ] Process description is accurate (researched vs consulted vs CC'd)
- [ ] No inflated expertise or implied authority

## Attribution

- [ ] Every factual claim has a traceable source
- [ ] Sources cited by specific document title (not "AWS guidance")
- [ ] Reference URLs included for all technical claims
- [ ] Source authority level clear (AWS docs vs blog vs community)

## Clarity

- [ ] Every acronym defined on first use
- [ ] Every technology identified by provenance (AWS service / open-source / community / who developed it)
- [ ] Active voice used throughout
- [ ] No sentences over 30 words

## Accuracy

- [ ] Core customer question directly answered in first paragraph
- [ ] Each option evaluated against ALL stated requirements
- [ ] Limitations stated explicitly for each option
- [ ] No options included that don't address the customer's actual need
- [ ] **ALL dates verified against live calendar** -- day names match actual day-of-week (e.g. "Tuesday, March 24" not "Monday March 24")
- [ ] **Availability confirmed** -- proposed meeting times checked against the author's calendar for conflicts
- [ ] **OOTO checked** -- no dates proposed where the author is out of office

## Grounding (reply must be based on what was ACTUALLY communicated)

- [ ] Re-read the customer's actual message immediately before finalizing
- [ ] Every sentence traces to: (a) something they said, (b) a direct answer to something they asked, or (c) information they can act on
- [ ] No manufactured correction/apology for an assumption or claim the customer never raised
- [ ] No references to internal work the customer has not heard of (our refactors, version bumps, cleanup, scanner dispositions)
- [ ] No narration of our own investigation arc -- answer in THEIR frame, not ours
- [ ] Anti-pattern 16 check: cut any sentence that exists only because of our process history

## Brain Verification

- [ ] All factual claims from brain data verified against live sources
- [ ] Region counts, pricing, and quotas confirmed against current AWS docs
- [ ] Feature status (Preview/GA) confirmed against current service page
- [ ] Performance claims (latency, cold start) sourced from benchmarks, not marketing
- [ ] Competitive claims verified against BOTH AWS and competitor current docs
- [ ] Any unverifiable claims either dropped or flagged with date caveat

## Negative Claims

- [ ] Any statement claiming something does NOT exist verified against 2+ sources
- [ ] Calendar claims cross-referenced with email invites from the organizer
- [ ] "There is no..." / "doesn't exist" / "never" / "no one" replaced with "I couldn't find..." / "I wasn't able to verify..."
- [ ] Sources checked are stated explicitly when making negative claims

## Tone

- [ ] Sentence structure varies (not parallel/repetitive)
- [ ] Contractions used naturally
- [ ] No systematic labels ("Option 1:", "Option 2:")
- [ ] No flattery openers ("Great question!")
- [ ] No weasel words without data ("significantly", "arguably", "interesting")

## Conciseness

- [ ] Answer leads the response (not buried)
- [ ] Decision framework/table near the top
- [ ] No filler phrases ("It should be noted", "In order to")
- [ ] Every sentence passes the "so what" test

## Structure

- [ ] Opening: direct answer + honest process
- [ ] Decision framework early
- [ ] Options as flowing paragraphs (not numbered lists)
- [ ] Evidence section with specific citations
- [ ] One clear next step
- [ ] Professional closing

## Format-Specific: Word Document (.docx)

Run these additional checks when the response will be shared as a .docx file. Pair with a document-output guide for your toolchain.

### Citations and References

- [ ] Every `[N]` in body maps to a `[N]` in Reference section
- [ ] Every reference has a clickable hyperlink URL
- [ ] No orphaned references (listed but never cited)
- [ ] Table approach names include citation numbers

### Document Integrity

- [ ] Hyperlinks are clickable (not just styled blue text)
- [ ] Acronym definitions survived conversion (check tables especially)
- [ ] Technology provenance descriptions survived
- [ ] Supplementary material on separate page (page break before questions/appendix)
- [ ] All placeholders replaced (`{CUSTOMER_NAME}`, `{YOUR_NAME}`)

### Automated Validation

- [ ] Your automated document checker (if any) returns zero errors
