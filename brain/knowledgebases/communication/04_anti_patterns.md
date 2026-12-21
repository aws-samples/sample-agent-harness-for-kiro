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

# Anti-Patterns

Before/after examples (synthetic, but each based on a correction pattern that review keeps catching).

## 1. Fabricated Experience

**Before:**
> Most teams I've worked with use a hybrid approach. Standard workloads run on regular node groups...

**After:**
> AWS's whitepaper "Security Practices for Multi-Tenant SaaS Applications using Amazon EKS" describes a hybrid approach: standard workloads on regular node groups...

**Rule violated:** §1 Honesty: Never fabricate experience. The author had never worked with customers on this problem.

---

## 2. Unsubstantiated Popularity Claims

**Before:**
> Good question: this comes up a lot with teams migrating from GCP.

**After:**
> AWS doesn't have a direct managed equivalent to GKE Sandboxes, but there are several ways to achieve similar (or stronger) isolation...

**Rule violated:** §1 Honesty: No evidence this "comes up a lot." Lead with the answer instead.

---

## 3. Vague Source Attribution

**Before:**
> AWS's multi-tenant SaaS guidance describes a hybrid approach...

**After:**
> AWS's whitepaper "Security Practices for Multi-Tenant SaaS Applications using Amazon EKS" describes a hybrid approach...

**Rule violated:** §2 Attribution: Cite the specific document title so the customer can find it.

---

## 4. Undefined Acronyms

**Before:**
> ...with namespace isolation and RBAC, elevated-permission workloads on either Fargate...

**After:**
> ...with namespace isolation and Role-Based Access Control (RBAC), elevated-permission workloads on either Fargate...

**Rule violated:** §3 Clarity: Define every acronym on first use. Don't assume the reader knows it.

---

## 5. Technology Without Provenance

**Before:**
> Dedicated node groups with Bottlerocket provides full privileged container support.

**After:**
> Bottlerocket (open-source, AWS-developed minimal Linux OS) provides full privileged container support.

**Rule violated:** §3 Clarity: The customer needs to know: Is this an AWS service? Open-source? Who maintains it?

Other examples that needed the same fix:
- "Karpenter" → "Karpenter (open-source Kubernetes autoscaler, originally developed by AWS, now part of Kubernetes SIG Autoscaling)"
- "gVisor" → "gVisor (open-source userspace kernel, originally developed by Google)"
- "Kata Containers" → "Kata Containers (open-source project, Cloud Native Computing Foundation)"
- "Firecracker" → "Firecracker (open-source microVM technology, developed by AWS)"

---

## 6. LLM-Style Systematic Labeling

**Before:**
> **Option 1: EKS Fargate (Simplest, VM-Level Isolation)**
> - Each pod runs in its own dedicated microVM...
>
> **Option 2: Dedicated Node Groups with Bottlerocket (Moderate Complexity)**
> - Separate EC2 node pools for elevated-permission workloads...

**After:**
> **EKS Fargate** is the AWS-managed option. Each pod runs in its own Firecracker microVM with dedicated kernel and isolated resources...
>
> **Dedicated node groups with Bottlerocket** provides full privileged container support. You create separate EC2 node pools...

**Rule violated:** §4 Tone: Systematic "Option N:" labels are a hallmark of LLM output. Use bold names flowing as natural paragraphs.

---

## 7. Parallel Structure (Every Section Identical)

**Before:**
Every option had identical sub-bullets:
> - **Latency:** Low/Medium
> - **Operational effort:** High/Low
> - **Best for:** Description

**After:**
Each option described naturally with varying depth based on what matters:
> **A managed in-memory cache** sits in front of the database and serves repeat reads in microseconds. You size and patch nothing, but you still own cache invalidation.
>
> **Read replicas** keep the data model unchanged. They help with read volume, not with latency.

**Rule violated:** §4 Tone: Humans don't describe every option with identical structure. Let content dictate format.

---

## 8. Dishonest Process Description

**Before:**
> I've researched this and cross-checked with our database specialist and our networking specialist.

**After:**
> I've researched this and compiled the options below. I've CC'd <database SME> and <networking SME> to validate and add anything I might have missed.

**Rule violated:** §1 Honesty: the two specialists hadn't been consulted yet. They were CC'd for post-send validation. Say exactly what happened.

---

## 9. Subjective Weasel Words

**Before:**
> Read replicas are an **interesting** pattern... This works **really well** for reporting workloads...

**After:**
> Read replicas serve read-only queries from a copy of the primary, which takes reporting load off the primary.

**Rule violated:** §5 Conciseness: "Interesting" and "really well" are subjective filler. Replace with factual descriptions.

---

## 10. Not Answering the Core Question

**Before:**
The decision table mapped "Your Situation" to "Best Approach" but didn't evaluate each option against the customer's two requirements (sub-10 ms reads AND no application changes).

**After:**

| Approach | Sub-10 ms reads | App changes needed | Managed | Key Constraint |
|----------|----------------|--------------------|---------|----------------|
| Managed cache in front of the database | Yes | Yes: cache-aside logic | Yes | You own invalidation |
| Read replicas | Usually not | No: new read endpoint only | Yes | Replication lag |

**Rule violated:** §6 Accuracy: The customer asked for two things at once. Every option must be evaluated against BOTH requirements explicitly.

---

## 11. Defining the Customer's Own Terms

**Bad:**
> "ExampleDesk (a customer support ticketing platform) integrates with ECRM (ExampleCRM)..."

**Good:**
> "ExampleDesk's ECRM connector syncs cases and contacts..."

**Why it's wrong:** The customer asked about ExampleDesk and ECRM. They know what those are. Defining their own terms back to them is patronizing and wastes space.

**Rule:** Never define a term the customer used in their question. If they wrote "ECRM," they don't need it spelled out.

## 12. Repetitive AWS Service Parentheticals

**Bad:**
> "Amazon Connect (AWS's cloud contact center service)... Amazon Transcribe (AWS's speech-to-text service)... Amazon Bedrock (AWS's managed foundation model service)... Amazon AppFlow (AWS's managed integration service)..."

**Good:**
> "Amazon Connect (AWS's cloud contact center service)... Contact Lens (Connect's built-in analytics engine)... Amazon Transcribe and Amazon Bedrock for summarization... Amazon AppFlow for the CRM sync..."

**Why it's wrong:** After establishing the pattern once or twice, the reader understands that Amazon-prefixed services are AWS products. Repeating "(AWS's X service)" five times is verbose and reads like a product catalog.

**Rule:** Keep the parenthetical for the first 2 AWS services mentioned. Drop it for subsequent ones, just use the service name.

## 13. False Negative Claim

**Before:**
> There is no meeting scheduled for the integration discussion next week.

**After:**
> I checked the calendar and searched email for invites from <organizer> but couldn't find a scheduled session for the integration discussion. It's possible the invite hasn't been sent yet or was sent to a different alias -- I'll follow up to confirm.

**Rule violated:** SS9 Negative Claims -- Calendar alone is not sufficient. The meeting invite may have been declined, pending, or sent to a different recipient. State what you checked and use "couldn't find" rather than "there is no."

---

## 14. Absolute Claim From Single Source

**Before:**
> We have no prior discussion about this topic on record.

**After:**
> I searched email threads, Slack channels, and meeting notes but couldn't find a prior discussion about this topic. If there was a conversation I'm not aware of, please point me to it and I'll pick up from there.

**Rule violated:** SS9 Negative Claims -- Checked multiple sources but still used epistemic hedging because the search may be incomplete. Invited the customer to correct the record.

---

## 15. Stale Brain Data Cited as Current Fact

**Before** (synthetic example):
> Service X is available in 9 AWS regions with sub-1-second cold starts. Feature Y is currently in Preview.

**After:**
> Service X is available in N AWS regions as of <date> [source: AWS regional services page]. Cold start times in our own test runs ranged from A to B ms [source: run log <id>]. Feature Y reached General Availability on <date> [source: AWS What's New].

**Rule violated:** Rule 10 Brain Trust -- A months-old brain note was cited as current fact without live verification. Region counts, performance numbers and feature status are perishable claims that must always be verified live, and every measured number traces to a recorded run.

---

## 16. Non-Sequitur From the Author's Own Head (Not Grounded in What Was Actually Communicated)

**Before** (synthetic reply to a customer who asked only "was my upgrade procedure OK, and can I continue?"):
> I owe you a correction - I first assumed the warnings were caused by our script, and they are not... The attached package is rebuilt: the script now pins versions, I removed some internal scaffolding, and there is a new diagnostics command.

**After:**
> Your procedure was fine. The warnings you saw are expected when you upgrade a project that already has an earlier version installed, and the step you took is a reasonable way through. Yes, you can continue.

**Rule violated:** Communication must be grounded in what was ACTUALLY communicated to and by the customer -- not in the author's own investigation narrative. Three failure modes, all from writing out of the author's head instead of the thread:
1. **Manufactured correction.** Apologizing for a wrong assumption the customer never saw or raised. Surfacing an internal "it was our fault / no it wasn't" arc makes us look unsure and confuses the reader.
2. **Referencing work the customer has never heard of.** A new diagnostics command or an internal rebuild the recipient has no context for is noise that implies their current setup was broken.
3. **Narrating internal cleanup the customer does not care about.** Version pinning, removed scaffolding, audited false positives -- our housekeeping, irrelevant to their question.

**The check (apply before any reply):** Re-read the customer's actual message. Answer the questions THEY asked, in THEIR frame. Every sentence must trace to (a) something they said, (b) a direct answer to something they asked, or (c) information they can act on. If a sentence exists only because of your own process history, cut it. Do not apologize for, correct, or narrate things the customer never raised.

---

## Summary

| # | Anti-Pattern | Root Cause |
|---|-------------|------------|
| 1 | Fabricated experience | LLM defaults to authoritative voice |
| 2 | Unsubstantiated claims | LLM generates plausible-sounding filler |
| 3 | Vague attribution | LLM summarizes without citing specifics |
| 4 | Undefined acronyms | LLM assumes reader knowledge |
| 5 | Technology without provenance | LLM treats all tools as equally known |
| 6 | Systematic labeling | LLM defaults to structured enumeration |
| 7 | Parallel structure | LLM optimizes for consistency over naturalness |
| 8 | Dishonest process | LLM inflates to sound more authoritative |
| 9 | Weasel words | LLM uses subjective fillers for flow |
| 10 | Missing core answer | LLM addresses topic broadly, not the specific question |
| 11 | Defining customer's terms | LLM defines terms the customer already used |
| 12 | Repetitive parentheticals | LLM adds "(AWS's X service)" to every service mention |
| 13 | False negative claim | Single-source check leads to absolute "doesn't exist" claim |
| 14 | Absolute claim from single source | Negative claim without epistemic hedging or multi-source verification |
| 15 | Stale brain data as current fact | Brain KB data cited without live verification -- regions, status, pricing wrong |
| 16 | Non-sequitur from author's head | Reply narrates the author's investigation (corrections, internal fixes, cleanup) instead of answering what the customer actually asked, in their frame |
