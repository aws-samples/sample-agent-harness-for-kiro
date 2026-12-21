---
name: upstream-patches
description: 'Maintain and apply the harness''s local Kiro Crew (KC) patches. The harness is the golden source (patches/kiro-crew/series/ + series.yaml); the KC checkout examples/kiro-crew is rebuilt FROM the harness (upstream origin/main + series): we never push to KC''s public remote. Use when: ''update KC'', ''update kiro crew'', ''kc update'', ''patch KC'', ''add a KC patch'', ''is KC patched'', ''rebuild KC from the harness'', ''KC upstream changed'', ''kc patch conflict'', ''KCU''. Engine utils/kc_patches.py; pipeline scripts/update-kiro-crew.sh; nightly job scripts/kc_update_job.py, canary flow KCU canary / KCU laptop (launchd com.harness.kiro-crew-update).'
metadata:
  agent: zeus
  pii: none
  tags:
  - type/skill
  - topic/kiro-crew
  - topic/upstream-patches
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# upstream-patches: KC built FROM the harness

Brain: `knowledgebases/kc-patch-system.md`. Manifest: `patches/kiro-crew/series.yaml`.

## Status / health
`python3 utils/kc_patches.py status --no-fetch` (or `utils/kiro_crew_health.py` -> `series in-sync`).

## Update KC (upstream moved)
1. `bash scripts/update-kiro-crew.sh --check`: upstream gap + series sync. Changes nothing.
2. `bash scripts/update-kiro-crew.sh --stage`: fetch, build upstream+series in a THROWAWAY
   worktree, run manifest tests there. Changes nothing live. Safe any time.
3. Apply = `bash scripts/update-kiro-crew.sh` (promote + gateway restart via cutover with
   auto-rollback). **The restart ends live KC sessions**: get the user's OK first, or use
   `--no-restart` and let the next restart pick it up. Add `--box=<remote-host>` to propagate to the remote dev box.
   Running inside KC: the KC sandbox cannot restart the gateway that runs you. Hand step 3 to the user.

## Canary flow
Nightly (for example 02:30, launchd `com.harness.kiro-crew-update`) stages + tests a candidate. Session start
(`utils/kc_watch.py` via retro-spawn-hook) then asks the next question:
| # | User says | Runs | Effect |
|---|-----------|------|--------|
| 1 | `KCU canary` | `bash scripts/update-kiro-crew.sh --canary=<remote-host>` | candidate built in a clean worktree (frontend too), shipped to the remote dev box, remote dev box cutover + app probe. Laptop untouched. Result in `logs/kc-canary-status.json` |
| 2 | `KCU laptop` (offered once the remote dev box ran it healthy >=24h) | `bash scripts/update-kiro-crew.sh --pin-canary` | laptop promotes the exact canary SHA + gateway restart. Do it at session start, before work |
| 3 | `KCU` | full cycle | laptop first (as before); add `--box=<remote-host>` for both |
The daily `harness-kc-watch` cron re-probes the remote dev box; a failed probe marks the canary unhealthy so the
laptop is not offered it. `series.yaml automation.nightly_canary: true` makes step 1 automatic
(flip it only on the user's yes, after a week of clean canaries).

## Add or change a patch
1. Commit the change on `harness-patches` in `examples/kiro-crew` (with tests).
2. `python3 utils/kc_patches.py export`: writes it into `patches/kiro-crew/series/`.
3. Add/adjust its entry in `series.yaml` (`file`, `subject`, `purpose`, `tests`). An export of an
   unlisted commit is named `NNNN-UNMANIFESTED-*` and `verify` stays red until it is listed.
4. `python3 utils/kc_patches.py verify` (exit 0) + `--stage` run; commit `patches/kiro-crew/` in the harness.

## Conflict (candidate exit 3)
Upstream changed lines a patch touches. Live checkout is untouched. Reconcile: in a scratch
worktree `git am --3way <patch>`, resolve, `git am --continue`, then re-export that commit.
Drop a patch entirely once upstream ships the equivalent (update `series.yaml`).

## Rules
- Never push to KC's remote (public upstream). The harness repo is where patches live.
- Never hand-edit the live checkout without exporting: `update-kiro-crew.sh` auto-exports
  unexported branch commits so nothing is lost, and tells you to commit them.
- Automation knobs in `series.yaml` default to stage-only; flipping `auto_promote`/`auto_restart`
  is a user decision (it restarts a live gateway unattended).
