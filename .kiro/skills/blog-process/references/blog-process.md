---
date: 2026-04-29
type: workflow
acronym: BL
aliases:
- blog
- write a blog
- blog post
- start blogging
tags:
- type/workflow
- scope/blog
agents:
  primary: calliope
  pipeline:
  - calliope
  - aletheia
  - apelles
  - hoplite
  - daimon
  - zeus
pii: none
tier: build
needs:
- ash
- threat-modeling
description: Blog post from idea to publish, with a scored review loop, fact-check, figures, a companion repo and security scans.
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Blog Process (BL)

## Trigger
"BL", "blog", "write a blog", "blog post", "start blogging".

Takes a blog post from a one-line idea to a published post, and its sample code to a public
repo. The user owns the idea, the stories and every publish decision. The agents draft, check
and scan.

The `ash` and `threat-modeling` MCP servers ship disabled. Enable them and pin an exact version
(see `mcp/placeholder-map.md`) before step 11. Without them step 11 cannot pass.

## Rules for the whole run
- Create a TODO list with every step below. Mark each step done as you finish it, or N/A with the reason. The TODO list is the proof the workflow ran.
- Never invent an experience, a quote or a number. Gaps stay marked until the user fills them.
- Reviewers propose. Any cut to scope is the user's call.
- Anything that posts, shares or sends is a draft shown in chat. It goes out only after the user
  says "send it".

## Before you start
- Voice and tone: [[14_voice_standard]] and [[08_tone_and_length_guide]].
- Patterns to avoid: [[anti-slop-framework]].
- Licence for the code: [[licensing-by-channel]].

## Steps

### Idea and outline
1. **Capture the idea.** Add a row to `brain/projects/blog-ideas.md` (the workflow creates the
   file, with `pii: none` frontmatter, if missing): working title, the reader, the problem they
   recognise, the one thing they should be able to do afterwards, target platform, and whether
   code ships with it.
2. **Outline.** calliope (drafter) writes 8 to 12 bullets: the opening problem, three or four
   sections, the proof (numbers, a demo, a before and after), and the call to action. Mark every
   claim that will need a source. **Gate:** the user approves the outline before any drafting.

### Draft
3. **First draft.** calliope writes `docs/blogs/<slug>/draft.md` with frontmatter (title, date,
   `status: draft`, `pii: none`). Second person, short paragraphs, code in fenced blocks. Where a
   real experience belongs, write `[INSERT: what happened when...]`.
4. **Personal pass.** The user replaces every `[INSERT]` with something that really happened.
   The post depends on these stories. Do not skip this step or fill the gaps yourself.

### Review
5. **Polish Loop.** Run `polish-loop` on the draft. `utils/polish_select.py` picks the
   council; run `python3 -c "from utils.polish_select import fallback; print(fallback('blog'))"`
   from the harness home to see it. For a blog that is the NARRATIVE council (aletheia,
   orpheus, aristarchus, sappho, chiron), with calliope as fixer and a threshold of 4.5. Show
   the before and after score table.
6. **Fact-check.** aletheia checks every number, version, price, date and product
   name against a live source, and writes a claim table: `# | Claim | Source | Verdict`. Check
   that every link resolves:
   `python3 utils/citation_gate.py <url> [<url> ...]`
   A claim with no source is cut or rewritten as opinion. Method: [[06_research_methodology]].
7. **Mechanical checks.**
   `python3 utils/slop_linter.py docs/blogs/<slug>/draft.md --density` (exit 2 means leftover
   machine residue to fix) and `python3 utils/date_linter.py < docs/blogs/<slug>/draft.md`
   (exit 2 means a weekday does not match its date).

### Figures
8. **Diagrams and screenshots.** Draw only figures that carry an idea the text cannot. Save them
   under `docs/blogs/<slug>/img/`. Every image gets alt text that says what the figure shows, not
   "diagram". Strip real names, account numbers, hostnames and email addresses from screenshots.
   apelles (visual reviewer) reviews the set for legibility and clutter.

### Companion code
9. **Build the repo privately first.** It stays private until step 12 passes. It needs: a README
   (what it does, prerequisites, quick start, expected output, cost, cleanup, licence), a LICENSE
   chosen per [[licensing-by-channel]], tests that pass, and no hard-coded account IDs, regions,
   keys or internal hostnames. Use `example.com` and synthetic IDs in samples.
10. **Code matches the post.** Diff every snippet in the draft against the repo. Fix whichever
    side is wrong. Every claim in the README about security, cost or behaviour must be true in the
    code.

### Security
11. **Scan.** Run all three and fix or justify every finding:
    - **ASH** through the `ash` MCP server: hoplite (security scanner) runs `run_ash_scan` on the
      repo folder and waits for it to finish. An unfinished scan counts as a fail.
    - **Threat model** with the `threat-modeling` MCP server: daimon (threat modeler) works phase
      by phase. `scripts/thm plan --help` lists the feature flags. Start with
      `scripts/thm plan --features tools,mcp` (pick the flags that fit), save the model as
      `security/threatmodel.tc.json`, then run `scripts/thm check security/threatmodel.tc.json
      --features tools,mcp` (exit 2 on gaps) and `scripts/thm onepager
      security/threatmodel.tc.json --out security/threat-model.md`. Background:
      [[threat-modeling-moc]].
    - **Secrets.** Stage everything in the companion repo, then run
      `python3 hooks/lib/scan.py --staged --repo <path-to-companion-repo>` from the harness root
      (exit 1 on findings). This scan and ASH's secret scanner must both be clean.
12. **Your company's review.** Follow your company's open-source and content review process
    before anything goes public. Attach the ASH report, the threat model one-pager and the claim
    table. If you publish on your own, with no such process: confirm the licence is one you may
    use and that every dependency's licence allows it, make sure the secret scans in step 11 are
    clean, and have a second person read the post and the repo. **Gate:** do not publish the repo
    or the post until that review says yes.

### Publish
13. **Final read.** Read the post once more as a stranger would. Check the links, the alt text
    and the code links again.
14. **Publish.** The user publishes the post and makes the repo public. Any agent step that
    posts, shares or sends (a chat announcement, a social post) is a draft shown in chat and goes
    out only after the user says "send it". Then mark the row in `brain/projects/blog-ideas.md`
    as published, with the link.

### Close
15. **Verify.**
    1. Every TODO item is done or N/A with a reason.
    2. The claim table has no unverified row.
    3. The three scans are clean or each finding is justified.
    4. The review approval from step 12 is on record.
    5. The live post and repo links open.
    6. Nothing was sent or posted without "send it".

## Output
- `docs/blogs/<slug>/draft.md`, its figures under `img/`, and the claim table
- The companion repo with README, LICENSE, tests, ASH report and threat model one-pager
- The published post and public repo (by the user), and the updated row in
  `brain/projects/blog-ideas.md`

## Agent routing

| # | Step | Agent | Job |
|---|------|-------|-----|
| 1 | 2-3 | calliope | outline and draft |
| 2 | 5 | zeus (orchestrator) | runs the Polish Loop |
| 3 | 6 | aletheia | fact-check and claim table |
| 4 | 8 | apelles | figure review |
| 5 | 11 | hoplite | ASH scan |
| 6 | 11 | daimon | threat model |
