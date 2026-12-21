---
name: private-source-research
description: 'Reach private (login-only) sources for the Research Loop: your org''s wiki, docs store, Q&A assistant and SSO-gated web apps. Use when: ''internal research'', ''search the wiki'', ''find the internal doc'', ''check the private portal'', or as argus''s gather stage in @rl. Escalation ladder from search MCP to browser automation, plus a human-unblock protocol for auth walls.'
metadata:
  agent: argus
  pipeline: argus (search -> fetch known URL -> docs store -> Q&A assistant -> browser last) -> claims + provenance to file
  pii: none
  connectors: [enterprise-search, docs-store]
  requires:
    mcp: [enterprise-search-mcp, docs-store-mcp, enterprise-qa-mcp (optional), chrome-devtools-mcp (optional)]
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Private-source research

argus's playbook for login-only sources. It hands cited claims back to the Research Loop
(`research-loop`). Escalate through the ladder; use the browser only for what no MCP can reach.

## Source escalation ladder (always in this order)

1. **Search** (`<enterprise-search-mcp>`): wiki, intranet, docs portals.
2. **Fetch a known URL** (`<enterprise-search-mcp>` fetch tool, or an authenticated reader).
3. **Docs store** (`<docs-store-mcp>`): search, then read the file.
4. **Q&A assistant** (`<enterprise-qa-mcp>`, optional): ask, then follow the cited sources.
5. **Browser automation** (`chrome-devtools-mcp`): LAST resort, for SSO-gated single-page apps
   with no API. See `chrome-automation`.

Rule: never jump to the browser if an MCP can answer.

## Browser reads (when you get there)
- Attach to the user's existing authenticated browser; never launch or kill their browser.
- `navigate_page`, then wait for hydration (measure per site and record the wait in config),
  then `take_snapshot` (structured) or `evaluate_script` returning `innerText` of `main`.
- Forms: use the native click/fill tools by element id; programmatic DOM clicks are often ignored by
  modern front-end frameworks.

## The unblock protocol (auth walls)
1. **Exhaust the ladder first.** A 403 on one path is not "blocked"; try the others.
2. **If the browser needs a fresh login**, stop and ask precisely: which site, what to click,
   and the word to say when done ("continue").
3. **Never fabricate** content to cover a gap. Report what was tried and what blocked.
4. **Record coverage**: reachable vs blocked sources, so the research loop knows the gap.

## Output contract (what argus returns)
A list of atomic claims, each:
```
{ claim, source_name, url_or_path, date, tier (1-7), perishable (bool), confidence }
```
plus a coverage note: `reachable: [...], blocked: [...], unblock_needed: [...]`.

## Source tiering for private claims

| # | Source | Tier | Notes |
|---|--------|------|-------|
| 1 | Official policy / product documentation | 1 | authoritative |
| 2 | Developer portal / IT docs | 1-2 | |
| 3 | Announcements / broadcasts | 2 | official but perishable |
| 4 | Team doc with a named owner | 4-5 | |
| 5 | Working draft | 5 | |
| 6 | Chat or forum thread | 7 | context only |

Mark org charts, roadmaps and dated announcements as perishable.

## Related
- `chrome-automation`, `research-loop`, `tooling-guide`
