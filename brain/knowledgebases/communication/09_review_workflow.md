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

# Review Workflow

## When to Involve an Expert

Involve a subject matter expert (SME) before sending when:

- **You can't verify a claim.** If you've researched and still aren't sure whether something is accurate, don't guess. Ask someone who knows.
- **The topic is outside your domain.** Networking, security, compliance, pricing, if you're not confident, loop someone in.
- **The customer is a strategic account.** Higher stakes mean higher scrutiny. Get a second pair of eyes.
- **You're delivering bad news.** Have someone review the framing before you send it.
- **The response will be forwarded externally.** If the customer will share your email with their leadership or their customer, treat it as a public document.

## How to Frame the Ask

When you ask an SME to review, make it easy for them. Don't forward a draft and say "thoughts?"

**Template for review request:**

```
Subject: Review request: {CUSTOMER} response on {TOPIC}

Hi {SME},

I'm drafting a response to {CUSTOMER} about {TOPIC}. Could you review the
technical accuracy? Specifically:

1. {Specific claim or section you're unsure about}
2. {Second area of concern, if any}

Draft is below / attached. I'd like to send by {DEADLINE}.

Thanks,
{YOUR_NAME}
```

**Key principles:**
- Tell them exactly what to look at (don't make them read the whole thing unless necessary)
- Give a deadline
- Make it clear whether you need a full review or a spot-check

## Incorporating Feedback

When you get feedback:

1. **Apply corrections directly.** Don't argue with factual corrections from an SME.
2. **Ask for sources.** If the SME says "that's not right," ask them for the correct information and a reference you can cite.
3. **Re-run quality check.** After incorporating feedback, run your automated quality check again to catch anything the edits introduced.
4. **Credit the expert.** If the SME provided substantial input, CC them on the final response so the customer knows who to contact for follow-up.

## Self-Review Checklist (Before Asking Others)

Before involving an SME, do your own review:

- [ ] Read the response out loud. Does it sound like something you'd actually say?
- [ ] Check every technical claim against a source. Can you point to a URL?
- [ ] Run your automated quality check (if any) and fix all errors
- [ ] Re-read the customer's original question. Did you actually answer it?
- [ ] Check the tone against [08_tone_and_length_guide.md](08_tone_and_length_guide.md)

If you can't pass this checklist yourself, the response isn't ready for SME review: it's ready for more work.

## Review Turnaround

- **Standard review:** Ask for feedback within 24 hours
- **Urgent (customer waiting):** Flag as urgent, ask for same-day turnaround
- **If the SME doesn't respond by deadline:** Send a holding response to the customer (see [07_response_type_variants.md](07_response_type_variants.md#holding-response)) and follow up with the SME
