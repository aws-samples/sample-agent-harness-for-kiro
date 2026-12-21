---
name: git-history-purge
description: 'Safely remove a committed secret/PII from the harness git history. Use when: ''GHP'', ''purge git history'', ''scrub the leak from history'', ''remove secret from git'', ''clean git history'', or after a secret/PII is found committed+pushed. Mirror-backup + fresh-clone + fail-closed verify gate + rotate-first + approval-gated force-push. Engine: utils/pii_git_cleaner.py (PIIGitCleaner.safe_purge); detector: utils/secret_scan.py; method: knowledgebases/ref-arch-git-pii-cleanse.md.'
metadata:
  agent: zeus
  pipeline: zeus (orchestrates; human approves the force-push)
  pii: none
  license: MIT
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# GHP: Git History Purge (safe, gated secret/PII scrub)

Remove a committed secret or PII from the harness's git history **without risking the repo**. Built for the day a credential or PII lands in history. The guiding invariant: **operate on a throwaway clone,
keep a complete mirror, and NEVER force-push unless the rewrite is verified clean.**

> ⚠️ A history rewrite is destructive + irreversible on the remote. The force-push is gated behind
> explicit human approval (steering Irreversible-Actions + git-safety rules). This skill does
> everything up TO the push automatically; the push itself always waits for your "go".

## When to use
A secret/PII is found committed AND pushed (e.g. `secret_scan --audit` or a GA flags it). For a
file not yet pushed, a plain `git rm --cached` + `.gitignore` is enough: this skill is for history.

## The gated sequence (what the engine enforces)

`utils/pii_git_cleaner.py::PIIGitCleaner.safe_purge()` runs these in order, each a gate:

0. **ROTATE FIRST (human, OUTSIDE this skill).** The rewrite does NOT recall an already-pushed
   secret: anyone who pulled already has it. Rotate/invalidate every live secret in the manifest
   BEFORE the rewrite. This skill will remind you and will not proceed to push until confirmed.
1. **Mirror backup**: `git clone --mirror` of the full repo (all refs/branches). The real recovery
   net; restores exact pre-rewrite state if anything goes wrong.
2. **Fresh clone**: rewrite happens in a `workspace/purge-*` clone (WS skill, clone mode,
   `--all-branches`): EVERY `gitlab/*` branch is materialized locally, so remote-only branches are
   rewritten too, and the push remote is restored after filter-repo strips it. The LIVE repo is
   never touched until the (approved) push.
3. **Rewrite**: `git filter-repo --invert-paths` (remove whole affected files) and/or
   `--replace-text` (redact strings in files you keep). ONE consolidated pass.
4. **FAIL-CLOSED verify gate**: `verify_gate()` runs `secret_scan` over the rewritten clone's
   tracked files + a `git log -S` history-term check. If ANYTHING matches, it ABORTS and does NOT
   push. A residual hit means the rewrite was incomplete. It also fails closed if any remote
   branch is missing from the clone (a missing branch was never scrubbed).
   - **`verify_scope`**: default `'full'`: BOTH the whole-repo secret-shape scan
     AND the manifest terms must be clean (strictest; for a general secret purge). `'terms'`: the
     gate passes on **clearance of the manifest `history_terms` alone**: the whole-repo
     secret-shape scan is still run and reported but is ADVISORY, not disqualifying. Use `'terms'`
     for a SCOPED PII scrub (e.g. removing specific person identifiers) in a repo that carries
     unrelated, pre-existing secret-SHAPE false-positives (code var names, `.gitallowed` AWS doc
     example keys, SM-fetch params) that are out of scope for this rewrite and tracked separately
     for hygiene. `'terms'` requires a non-empty `history_terms` (else fail-closed).
5. **Approval-gated force-push**: only with `confirm_force_push=True` (your explicit "go"), and it
   pushes ALL affected branches (`all_remote_branches`: one file can live on `main` AND on other
   branches), not just main.
   - **Branch protection (Option B, automated)**: when `auto_branch_protection=True` (default) the
     force-push is bracketed by your `<forge branch-protection helper>` (optional, bring your own;
     SSO OIDC, NO browser): capture the protected branch's config → unprotect → force-push all
     branches → ALWAYS re-protect (try/finally, even if a push fails) → verify protection restored.
     A failed re-protect surfaces LOUDLY in `result.errors`. No manual UI step. Pass
     `auto_branch_protection=False` to handle protection manually (pre-Option-B behavior).
6. **Server-side cleanup (GitLab, Owner role)**: a force-push alone leaves the old commits SERVED by
   SHA (API/UI), pinned by internal refs (MR refs, keep-around) and any fork's shared object pool.
   a. **Forks**: list `GET /projects/:id/forks` (+ `forks_count`, private forks are invisible). Archiving
      the project (`POST /projects/:id/archive`) severs the fork relation (verified: forks_count -> 0);
      data already in a fork must be cleaned/deleted there (owner's decision).
   b. **Freeze**: archive = read-only (pushes fail) for the window; park sessions first.
   c. **Remove blobs**: blob IDs = blobs in the pre-push mirror(s) minus blobs in current history
      (assert overlap 0). `<forge blob-removal helper> remove-blobs <path> <ids> --batch 500` (optional, bring your own)
      (GraphQL `projectBlobsRemove` via your `<forge GraphQL helper>`). Async, ONE AT A TIME: a removal submitted while
      the previous rewrite runs is silently dropped: the tool waits for main's head to change per batch.
      GOTCHA: GitLab's filter-repo rewrites commit-message SHA references, so branch heads CHANGE
      even when no current blob is removed (trees identical): reset clones with `reset --keep`.
   Objects stay SERVED until housekeeping + prune; never sweep 2,000 blobs serially: sample.
   d. **Housekeeping** `POST /projects/:id/housekeeping task=eager`, wait >= 30 min, then prune.
   e. **Verify** with `gitlab_repo_cleanup.py probe <id> <old shas>` (expect 404) + blob 404 sweep +
      fresh-clone verify; then unarchive (`POST /projects/:id/unarchive`).

## How to run it

1. Build the manifest from the audit (`docs/security/pii-history-audit-*.md`): which paths to
   `--invert-paths` (remove) vs which strings to `--replace-text` (redact in kept files).
   - **Paths**: `python3 utils/pii_history_audit.py --gitignored-history` lists every file in
     history that today's `.gitignore` says never belongs in git. Enumerate paths ONLY via
     `pii_history_audit.history_paths()` (log `-m --no-renames --name-only`): never
     `rev-list --objects`, which names each blob once and undercounts paths.
   - **Never put a directory or any tip-tracked path in `--invert-paths`**: it deletes tracked
     files from the tip (the "main tree unchanged" check catches this).
   - **Lose nothing**: restore every history-only file to its gitignored path BEFORE the rewrite.
   - **Names**: route real names via `--route` (content -> invert-paths, code -> replace-text) and
     pass `replace_messages=True` so commit messages are scrubbed too.
2. Confirm with the user that EVERY live secret in the manifest is ROTATED (step 0).
3. Dry/verify run (no push):
   ```python
   from utils.pii_git_cleaner import PIIGitCleaner
   c = PIIGitCleaner("$HARNESS_HOME")
   res = c.safe_purge(replacements={...}, paths_to_remove=[...],
                      history_terms=["<rotated-secret-fragment>"], confirm_force_push=False)
   # res.success==True + no 'VERIFY GATE FAILED' => the rewrite is clean in the clone, push withheld
   #
   # SCOPED PII scrub (specific person identifiers, repo has unrelated secret-shape FPs):
   #   res = c.safe_purge(replacements={...}, paths_to_remove=[...],
   #                      history_terms=[<person identifiers>], confirm_force_push=False,
   #                      verify_scope="terms")
   #   # passes on term-clearance; the whole-repo secret-shapes are reported but advisory.
   ```
4. Present `res` to the user. Only after explicit "push it" / "go ahead":
   ```python
   res = c.safe_purge(..., confirm_force_push=True)   # pushes ALL affected branches
   ```
5. Post: verify with `python3 utils/pii_git_cleaner.py --verify` (expect CLEAN) + remind re: GitLab GC
   + collaborators must re-clone (history SHAs changed).

## Guardrails (non-negotiable)
- **Rotate before rewrite**: rewrite is hygiene, rotation is the fix.
- **Fail-closed**: a residual `secret_scan` hit blocks the push, always.
- **Never push without explicit human approval**: `confirm_force_push` defaults False.
- **Keep the mirror** until you've confirmed the remote is clean + GC'd.
- **Verify against a FRESH clone of the remote** after pushing (not the rewrite clone).
- **After the push**: reset other clones (`reset --keep`), never push a pre-rewrite clone/branch.

## References
- Engine: `utils/pii_git_cleaner.py` (`PIIGitCleaner.safe_purge`, `verify_gate`, `mirror_backup`)
- Detector/verifier: `utils/secret_scan.py` (`--audit`, `scan_paths`)
- Method + background: `knowledgebases/ref-arch-git-pii-cleanse.md`
- Full-history audit (the manifest source): your `utils/pii_history_audit.py` report
- Prevention gate: `hooks/git/pre-commit` (label-aware + secret-aware, H2; real external
  names via `secret_scan.scan_customer_pii` -> `pii.customer_name`)

## Learned rules (from retro)

### When declaring a repo ready for, or reporting completion of, a PII history rewrite / force-push
- **Do**: Before the readiness verdict, check PII coverage beyond what the commit gate and scrub list detect: emails, customer domains AND real person names (match against the local people/ cards). Fold every identifier class into ONE scrub list so there is a single rewrite. Treat name-match counts as an upper bound to triage.
- **Do**: When reporting completion, scope the claim to what is proven: "remote branches are rewritten" is not "the old data is gone". In the SAME message, state that unreferenced objects stay fetchable by commit ID until server-side housekeeping/GC runs, and that hidden refs (merge-request refs, pipeline refs) keep pinning them. Make server GC a required step, separate from local-only cleanup (stale clones, reflog, scan markers, mirror backups).
- **Don't**: Declare "ready for the scrub" because the git state is clean (0 unpushed / 0 untracked) and the gate passed. An email/domain-only gate is not PII clearance, and a second rewrite later forces every clone (laptop, remote hosts, agents) to re-clone twice.
- **Don't**: Headline "the scrub is done and pushed" while GC and hidden MR refs still expose the old commits.
- **Confidence**: 0.8
- **Severity**: high
- **Reinforcement count**: 2
- **TODO (code-gated, A46)**: safe_purge to assert HEAD tree byte-identical before/after dry run.
