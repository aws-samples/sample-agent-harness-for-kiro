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

# Communication Rules

Every example in this note is synthetic: invented to show a pattern, not taken from a real customer exchange.

Eight mandatory rules for composing customer-facing technical responses.

## Rule 1: Honesty (Non-Negotiable)

- **Never fabricate experience.** Do not claim "I've worked with customers on this" or "we've helped teams" unless it actually happened.
- **Never assume facts.** Every factual claim must come from a source found during research.
- **No unsubstantiated claims.** "This comes up a lot", "most customers do X", "gaining traction" all require citations.
- **Describe your actual process honestly.** If you researched something, say "I've researched this." If experts are CC'd for validation (not pre-consulted), say exactly that. Don't inflate.
- **When you don't know, say so.** "I don't know (and will follow up when I do)" is always acceptable.

## Rule 2: Attribution and Sources

- **Cite specific sources.** Not "AWS guidance says" but "AWS's whitepaper 'Security Practices for Multi-Tenant SaaS Applications using Amazon EKS' states..."
- **Include reference links** for every technical claim so the customer can verify independently.
- **Distinguish source types.** AWS documentation, AWS blog posts, open-source project docs, community guides. The customer should know the authority level of each source.
- **When research is inconclusive**, say so. "Based on available documentation..." is honest. "The industry standard is..." without a source is not.

## Rule 3: Clarity and Precision

- **Define every acronym on first use.** RBAC → Role-Based Access Control (RBAC). No exceptions.
  - **Exception: universally understood acronyms.** API, REST, PII, JSON, HTML, SQL, HTTP, AI, ML. These are so widely known in technical contexts that defining them is patronizing. Use judgment: if your audience is technical, skip these. If writing for a non-technical stakeholder, define everything.
  - **Exception: terms the customer used.** If the customer wrote "ECRM" in their question, they know what it means. Don't define it back to them. Same for any technology they mentioned by name: don't explain ExampleDesk to an ExampleDesk customer.
  - **Always define domain-specific acronyms** the customer didn't use. CTI, IVR, SIPREC, SSO, IAM, VPC: these must be defined regardless of audience.
- **Don't over-explain AWS services.** If you've already established the pattern "Amazon X (AWS's Y service)" once or twice, the reader understands that Amazon-prefixed services are AWS products. Drop the parenthetical on subsequent services: it becomes verbose.
- **Identify every technology's provenance.** Is it an AWS service? Open-source? Community-supported? AWS-developed open-source? The customer must understand what they're adopting.
  - Example: "Karpenter (open-source Kubernetes autoscaler, originally developed by AWS, now part of Kubernetes SIG Autoscaling)"
  - Example: "Bottlerocket (open-source, AWS-developed minimal Linux OS)"
  - Example: "gVisor (open-source userspace kernel, originally developed by Google)"
- **Use active voice.** "You create separate node pools" not "Separate node pools are created."
- **Keep sentences under 30 words.** Break long sentences into two.
- **Eliminate weasel words.** Remove: "arguably", "significantly", "most", "generally", "probably", "interesting", "really well": unless backed by data.

## Rule 4: Tone and Humanness

- **Vary sentence structure.** LLMs produce parallel structure (every paragraph follows the same pattern). Mix short and long sentences. Start some with the subject, others with context.
- **Use contractions naturally.** "doesn't" not "does not", "you'll" not "you will".
- **Avoid systematic labeling.** Not "Option 1:", "Option 2:", "Option 3:". Use bold names and let them flow as paragraphs.
- **No flattery openers.** Not "Great question!" unless you genuinely mean it. A simple acknowledgment or direct answer is better.
- **Write transitions, not headers.** "Here's what each option provides:" reads more naturally than "## Options Overview".
- **Include occasional informal phrases** where appropriate: "that sort of thing", "the catch is", "the downside is".
- **Don't over-structure.** Not every option needs identical sub-bullets. Let the content dictate the format.

## Rule 5: Conciseness

- **Lead with the answer.** Don't build up to it. State the direct answer in the first paragraph.
- **Decision frameworks early.** If there's a decision table, put it near the top.
- **One pass per concept.** Don't repeat the same point in different sections.
- **Cut filler phrases:** "It should be noted that", "In order to", "As mentioned above", "It is worth mentioning".
- **Every sentence must pass the "so what" test.** If removing it doesn't change the customer's understanding, remove it.

## Rule 6: Accuracy and Scope

- **Research before responding.** Use web search and documentation to verify claims. Do not rely on training data for current technical details.
- **Stay within the question's scope.** Answer what was asked. Don't add tangential options that don't address the core need.
- **Match the customer's actual requirements.** Re-read their question. If they ask for "elevated rights in isolated fashion", every option must be evaluated against BOTH requirements.
- **State limitations explicitly.** If an option doesn't fully meet their requirements, say so clearly.

## Rule 7: Structure for Email

1. **Opening:** Direct answer + how you arrived at it (research, expert consultation, etc.)
2. **Decision framework:** Table or guide early in the response
3. **Options:** Flowing paragraphs with bold names, not numbered lists
4. **Evidence section:** What documentation/guidance supports the recommendations
5. **Next step:** One clear action item + offer for follow-up
6. **Closing:** Brief, professional, warm

## Rule 8: Review Before Sending

Run the full [Pre-Send Checklist](03_pre_send_checklist.md) before sending any customer response. No exceptions.

## Rule 9: Negative Claims (Absence of Evidence)

- **Absence of evidence is not evidence of absence.** Never state "there is no X" or "X doesn't exist" unless you have exhaustively verified across ALL available sources.
- **Use epistemic hedging for negative claims.** Say "I wasn't able to find X" or "I couldn't verify X" rather than "X doesn't exist" or "there is no X."
- **Multi-source verification is mandatory for negative claims.** Before claiming something doesn't exist, check ALL of: calendar, email (inbox + sent + invites), Slack, meeting notes, SharePoint, the task tracker. A single source returning empty is not sufficient.
- **Calendar is not the sole source of truth for meetings.** Declined invites, pending invites, forwarded invites, and externally-organized meetings may not appear in your calendar. Always search email for the organizer's invite as a secondary source.
- **When in doubt, state what you checked.** "I checked the calendar and searched email for invites from [organizer] but couldn't find a scheduled session" is honest and verifiable. "There is no meeting" is an absolute claim that may be wrong.

## Rule 10: Brain Trust (Verify Before Citing)

- **The brain is a starting point, not ground truth.** Brain data (knowledgebases/, compete/, pulse files) may be stale, incomplete, or based on sources that have since changed.
- **Every factual claim from the brain must be verified against a live source** before including in any external-facing content (customer emails, reports, compete docs, presentations, Slack posts).
- **Verification means checking the actual source.** Not re-reading the brain file -- fetching the current AWS docs page, pricing page, region availability page, or service status page.
- **Mark claim freshness.** If you can't verify a claim live, either drop it or flag it: "As of [brain file date], [claim] -- this should be verified against current documentation."
- **Numbers are especially perishable.** Region counts, pricing, quotas, service limits, and feature availability change frequently. Always verify numbers against live sources.
- **Competitive claims require extra scrutiny.** Competitor comparisons go stale fastest. Verify both sides (AWS current state AND competitor current state) before including.
