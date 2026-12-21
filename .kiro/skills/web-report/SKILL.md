---
name: web-report
description: 'Build a reusable, themed HTML web report from markdown. Use when: ''WEBR'', ''web report'', ''build a web report'', ''generate an HTML report'', ''turn this into a web report'', ''report page'', or when a design/experiment/meeting write-up needs a shareable HTML page (NOT a slide deck -> that''s PP). Links the shared report.css/report.js (auto/light/dark theme default AUTO, sticky auto-nav, Mermaid, print styles), runs the verify_web_deploy static render gate on every build, and routes the output through an apelles visual-review pass. Acronym WEBR (WR=weekly report, RW=report writing are taken).'
metadata:
  agent: athena
  pipeline: zeus -> web_report.py (build) -> verify_web_deploy (render gate) -> apelles (visual review) -> athena (design reports)
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# WEBR: Reusable HTML Web Report

> Not shipped in this pack: `utils/web_report.py`, `utils/verify_web_deploy.py`. It is optional tooling you bring yourself; docs/DEPENDENCIES.md says what it does and which parts are public. Until you add it, follow the steps by hand.

One framework so EVERY harness HTML report has the same auto/light/dark theming (default
AUTO), a sticky auto-built nav, Mermaid, print styles, and the mandatory render gate:
by LINKING one shared asset, never copy-pasting CSS (the drift this closes).

**Not a slide deck.** For a deck you present in a browser, use `PP` (presentation-builder,
HTML format). WEBR produces a scrolling, navigable REPORT page.

## When to use
- A design / architecture decision needs a shareable page (pairs with `DR` / athena).
- An experiment / benchmark write-up needs an evidence page (pairs with `XD` / galileo).
- A brain meeting-note needs an HTML view.
- Any ad-hoc report that must match the harness look and pass the render gate.

## The framework (single source of truth)
- `web_reports/_framework/report.css`: theming tokens (light-first, `prefers-color-scheme`
  = AUTO, `[data-theme]` pins), sticky `.webr-nav`, cards/callouts/tables, print styles.
- `web_reports/_framework/report.js`: theme cycle auto->light->dark (localStorage `webr-theme`,
  `data-theme` on `<html>`), auto-nav from `<section>` headings with scroll-spy, theme-aware
  Mermaid. **Renders by default** (never hides content without a timeout) so it passes the gate.
- Reports **LINK** these via a relative `<link>`/`<script>`: the generator computes the path.

## Execution
1. **Scaffold** (optional, start on-pattern):
   `python3 utils/web_report.py --type {experiment|design|meeting|generic} --scaffold --out content.md --title "..."`
2. **Author** `content.md`: YAML frontmatter (`title`, `type`, `subtitle`, `tags`, `date`,
   optional `footer`) + markdown. `## Heading` starts each section (auto-wrapped + nav-linked).
   ` ```mermaid ` fences become diagrams. Raw HTML (`.grid`/`.card`/`.callout`) is passed through.
3. **Build** (runs the render gate automatically):
   `python3 utils/web_report.py --type <type> --in content.md --out report.html`
   - Output: `built: <out>  linked-asset=True  static-guard=PASS`. A FAIL (non-zero exit)
     means the blank-page bug class or an inlined asset: fix before shipping.
4. **Visual review (mandatory before showing the user / publishing):**
   `use_subagent(agent_name="apelles", query="visual review: <report.html>: hierarchy, data-ink, cognitive load, composition, motion")`.
   For design reports also run athena on the architecture framing.
5. **Deploy is draft-first**: present the path and apelles result; publish ONLY on explicit
   confirmation (steering Web Deploy Render Gate Rule + Irreversible Actions).

## Report types (structural skeletons: `utils/web_report_templates.py`)
- **experiment**: hypotheses -> method -> metrics (table) -> results -> conclusion.
- **design**: problem -> options -> decision -> architecture (Mermaid) -> risks -> review scores.
- **meeting**: summary -> decisions -> action items (table) -> attendees.
- **generic**: overview -> details (no fixed skeleton).

Skeletons are advisory scaffolds: add/omit sections freely; nav is built from what exists.

## Rules (inherit the harness standards)
- **Link, never inline** the shared asset (the generator enforces `linked-asset=True`).
- **Render gate mandatory**: `verify_web_deploy.py static_guard_html` runs on every build;
  a FAIL blocks. For a LIVE deploy also run `verify_web_deploy.py <url>` (Chrome render).
- **Theme defaults to AUTO**: never pin `data-theme` in generated markup.
- ≤200 lines/file, no hardcoded values, update-don't-duplicate.

## Verification
`python3 -m pytest tests/test_web_report.py -q`: asserts linked-asset, guard PASS,
one `<section>` per `<h2>`, AUTO default, per-type scaffolds.
