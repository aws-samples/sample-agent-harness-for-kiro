---
date: 2026-09-30
type: communication-standard
tags:
  - type/communication-standard
  - scope/voice
  - status/active
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# 14: Professional-Human Voice Standard

The line every outbound message must walk: **friendly, human, and professional at the same time.**
This standard exists because de-slopping (removing AI tells) has a failure mode in the *other*
direction: it can drift into casual/amateur (lowercase styling, slang, dropped punctuation). Both
extremes are wrong. This is the two-sided target.

**Why both sides matter:** the humanizer pass removes the AI tells a reader notices ("sounds like it
comes out of an AI tool"), and this standard keeps that pass from over-correcting into
casual/sloppy (all-lowercase, "yeah", dropped apostrophes). Neither the slop nor the sloppiness is
acceptable. The bar is *a sharp senior engineer who writes well*, not a chatbot, not a teenager texting.

## The target, stated plainly

Write like **a competent professional who happens to sound like a person.** Concretely:

### ALWAYS (professionalism floor: non-negotiable)
- **Proper capitalization**: sentence case, capitalized proper nouns, "I". Never all-lowercase styling.
- **Proper punctuation**: full stops, commas, apostrophes in contractions ("don't", not "dont").
- **Complete sentences**: no fragment-as-style, no dropped subjects for effect.
- **Correct spelling and product names**: Claude Code, AgentCore, EFS (not "efs", "agentcore").
- **No slang / textspeak**: no "yeah", "gonna", "lol", "tbh", "ngl", "imo".

### ALSO (human floor: the anti-slop side)
- **Contractions are welcome**: "you're", "it's", "we'd". They read human; drop them and it stiffens.
- **Direct address and warmth**: "Good call", "Thanks for yesterday", "if it helps".
- **State the point, don't stage it**: no "The short version:", "Two are worth calling out here".
- **Plain verbs over filler**: not "a clean fit" / "largely gone"; say "works the way X expects" / "no longer applies".
- **Vary sentence length**: real writing alternates short and long.
- **An emoji is fine in chat** (one or two, e.g. 👍 🙏), never in customer email.

### The register dial
| Too far AI (slop) | THE LINE (target) | Too far casual (sloppy) |
|---|---|---|
| "It is not merely X, but rather Y." | "You're right that X, and Y follows." | "yeah X, and Y i guess" |
| "The short version: it works." | "It works." | "it works lol" |
| "This represents a pivotal capability." | "This is the part that changes the picture." | "this is the big one tbh" |
| "Two are worth calling out here." | "Two are worth your time." *(or just state them)* | "couple things:" |

## How this is enforced

1. **Humanizer (sappho) two-sided gate.** sappho must clear BOTH a human-voice score AND a
   **professionalism floor** (proper capitalization/punctuation/register, no slang). A draft that
   becomes "human" by going casual/sloppy FAILS the professionalism floor and is kicked back. See the
   humanizer skill "Professionalism floor" section and the sappho agent's 6th dimension.
2. **Channel-appropriate.** Customer email = warm-professional, zero emoji, zero slang. Internal chat
   = warm-professional, an emoji or two allowed, still full sentences and punctuation. A group DM with
   peers is still professional writing, just friendlier in tone.
3. **Pre-send check.** Before any outbound send, confirm: proper caps + punctuation? no slang? reads
   like a person, not a bot? warm but not sloppy? (Added to `03_pre_send_checklist.md`.)

## One-line rule
> Friendly and human, always professional. Remove the robot without adding the amateur.
