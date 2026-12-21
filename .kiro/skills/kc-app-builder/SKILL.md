---
name: kc-app-builder
description: 'Build, deploy, refine, improve, and evaluate a Kiro Crew (KC) app. Use when: ''build a KC app'', ''new KC app'', ''deploy the app to both gateways'', ''evaluate this app'', ''score this KC app'', ''add an app lane'', ''refine the feed app'', or any work on apps/harness-* / ~/.kiro/crew/apps/*. Reference impl: harness-feed (stdlib zero-dep, fail-closed, both-gateways). Contract + rubric: knowledgebases/kc-app-lifecycle.md.'
metadata:
  agent: zeus
  pipeline: zeus (build) -> VG gates -> deploy both gateways -> dual-run
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# kc-app-builder

Operationalizes the KC-app lifecycle. The authoritative contract, hook list, evaluation
rubric, and tech guide live in **`knowledgebases/kc-app-lifecycle.md`**: READ IT FIRST.
This skill is the step-by-step how-to; the brain note is the reference.

## When to use
- Building a new KC app (or a new lane/view in harness-feed).
- Deploying an app to both gateways (laptop + remote dev box).
- Refining/improving an existing app under the VG gates.
- Evaluating/scoring whether to build or enable an app (the §4 weighted rubric).

## Invariants (non-negotiable: from the brain note)
0. **Shared guards**: import `utils/app_egress.py` (is_box_context/pii_none/is_forbidden) instead of
   copy-pasting egress logic; write-apps hand the write_spec to the harness via `openChat(autoSend:false)`. Safety utils reference: `brain/knowledgebases/safety/safety-utils.md`.
1. **Draft-first** for ALL outbound (propose→confirm, never auto-send). Reuse the harness-feed
   `/api/action/propose→confirm` ledger; never add a send verb to a backend path.
2. **Fail-closed PII**: surface a card only if its frontmatter says `pii:none`; drop+count the rest.
3. **Fail-closed egress**: nothing sensitive (cost $, growth/career, pii:low/high) crosses to the box.
4. **Both-gateways**: same code laptop + box; box renders honest-empty when a macOS-only input is absent.
5. **stdlib-zero-dep preferred**: a vendored dep only under the T4.0a policy (declared, size-capped, no network fetch).

## BUILD (steps)
1. `read knowledgebases/kc-app-lifecycle.md` (contract + hooks + rubric).
2. Copy the harness-feed skeleton: `apps/harness-feed/app.json`, `backend/entrypoint.py`, `ui/index.mjs`.
3. Scope `permissions.api` to the minimum (`/apps/<name>/api`); add `permissions.events` only if
   using `useAppEvents` push.
4. Backend: stdlib `http.server`, loopback, `/health`, read the read-model, fail-closed on pii.
5. UI: no-JSX `h()`, host modules via `window.__kirocrew_modules`, paired CSS vars, default-export,
   quiet poll (or `useAppEvents` for a live edge).
6. New `utils/*.py` fns get a `Called by:` docstring line + a test. Run `node --check` on the UI.

## DEPLOY both gateways (the proven procedure)
Laptop:
```
cp apps/<app>/ui/index.mjs      ~/.kiro/crew/apps/<app>/ui/index.mjs
cp apps/<app>/backend/server.py ~/.kiro/crew/apps/<app>/backend/server.py
# SHIP EVERY util module the backend imports (grep the imports!):
for m in $(grep -oE 'from (utils\.)?(feed_[a-z]+|<your_mods>) import' apps/<app>/backend/*.py | grep -oE '[a-z_]+$' | sort -u); do
  cp utils/$m.py ~/.kiro/crew/apps/<app>/backend/$m.py
done
kirocrew app disable <app>; sleep 2; kirocrew app enable <app>   # enable ALONE does NOT restart a running backend
```
Remote box: use the `scripts/deploy-harness-feed.sh`-style ship (code + redacted read-model + pii:none
shape-guard) then the same disable/enable. **Ship ALL backend-imported utils, so every module the backend
imports at runtime is present on the box.**
When a lane carries sensitive data, enforce redaction by construction on the box side and prove it on the deployed box (e.g. /api/feed shows zero dollars); a unit test is not proof.

### NEW app (first install): distinct from updating an existing one
`cp + enable` only works for an ALREADY-INSTALLED app. A brand-new app needs a 4-step registration
(learned building harness-backlog):
1. **Stage** the app in a temp dir: app.json + backend/*.py (INCLUDING every util module the backend
   imports) + ui/index.mjs. Source dir MUST differ from the install dest (installing onto itself errors).
2. **Install:** `kirocrew app install <stage-dir>` (writes `installed.json`).
   On the box use the ABSOLUTE binary path `$(command -v kirocrew)` (non-interactive ssh has no PATH).
3. **Trust (least-privilege):** add the app name to BOTH `agent.apps_trusted` AND
   `agent.apps_trusted_local` (append, keep existing). Do NOT set `agent.apps_allow_third_party=true`
   (that trusts every third-party app). A local app is treated as untrusted-third-party until listed.
4. **Vault marker:** write `.harness-feed-vault` into the installed app dir pointing at the vault
   (laptop = the checkout; box = `$HOME/harness-brain`). The entrypoint's `resolve_vault()` guess fails
   from `~/.kiro/crew/apps/<app>/`, so the marker is REQUIRED or the read-model is empty.
Then `kirocrew app enable <app>`. **Util-ROOT gotcha:** a util that resolves paths from
`__file__.parent.parent` (e.g. `backlog_audit`) reads the WRONG root when shipped beside the app:
repoint it from the vault env in the read-model builder (see `backlog_board._point_audit_at_vault`).

## REFINE (VG gates 1-10 per change)
built → tested → validated → **wired (`python3 utils/orphan_detector.py <files>`: mandatory)** →
documented → committed (selective `git add`, never `git add .`) → pushed (all remotes) →
integrated → deployed (both gateways) → **live (dual-run `scripts/dual-run-check.sh <remote-host>` = BOTH GREEN
+ per-feature live-proof via the direct backend)**. "Built + tested" is NOT done.

## EVALUATE / SCORE (the rubric)
Use the 8-dimension weighted rubric in the brain note §4 (sum 100, max 500):
usefulness(18)/fit(14)/UX(12)/live(10)/**safety(16, any 1 = HARD BLOCK)**/effort(10)/
maintenance(10)/reuse(10). Thresholds: ≥400 build now · 320-399 trim · 250-319 park · <250 no.
Score before building AND re-score after shipping (show BEFORE/AFTER if it changed).

## Reference
- Brain note: `knowledgebases/kc-app-lifecycle.md` (contract, hooks, rubric, tech guide, verdicts)
- Reference impl: `apps/harness-feed/` · deploy script: `scripts/deploy-harness-feed.sh`
- app-sdk source: `examples/kiro-crew/website/src/app-sdk/index.ts`
