---
agents:
  primary: hestia
  pipeline:
  - hestia
date: 2026-08-31
type: workflow
acronym: DC
tags:
- type/workflow
- scope/system
pii: none
tier: quality
needs: []
description: 'Disk health and cleanup: allowlist only, dry run first, archive before delete.'
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Disk Cleanup (DC)

**Trigger**: `DC` or "clean disk", "free space", "disk cleanup"

Safe, allowlist-only disk cleanup. NEVER deletes user data. This is the unified
front door to the harness's three-tool disk system.

## The Unified Disk System (3 tools, one flow)

| Tool | Role | Mode |
|------|------|------|
| `utils/disk_health.py` | **Monitor + remediate**: caches, log dirs, the personal docs store item count, large-dir watch. Runs daily in background via `.zshrc`; surfaces in SOS/EOS via `--surface`. | monitor / cleanup |
| `utils/disk_review.py` | **Discover**: read-only large-fileset finder + classifier (RECLAIMABLE / PROTECTED / REVIEW). Use when you need to find *what* is big beyond the known caches. | read-only |
| `scripts/archive_onedrive.py` | **Remediate the personal docs store bloat**: zips stale subdirs to keep the personal docs store synced-item count under Microsoft's ~300K Files-On-Demand limit. Auto-invoked as a backstop by `backup.py` when count ≥150K. | archive |
| `utils/archive_and_reclaim.py` | **Move large regenerable data to S3**: tar → upload → verify → delete gitignored bulk. For benchmark/experiment output, datasets, results dirs that should live off-machine. Bucket IaC: `deploy/cfn-benchmark-archive.yaml`. | archive+reclaim |
| `utils/disk_health.py --pkg-cache` | **Reclaim old vendored MCP package versions**: wraps the NATIVE daemon-aware `<pkg-cache-gc>` (never hand-`rm`). Old MCP-server versions accumulate unbounded as servers auto-update (the docs store/chat/the content-review service MCPs each hoard dozens of stale versions). Keeps live-workspace-referenced + recently-touched versions. | clean (native) |
| `utils/disk_health.py --downloads` (`utils/downloads_hygiene.py`) | **Downloads hygiene**: `$HOME/Downloads/chat-files/` (chat-mcp `download_file` default dir, agent-pulled chat attachments) is auto-cleaned of items older than 30 days by the daily run. The Downloads root is **report-only**: items older than 14 days, exact duplicates and credential-looking names show up in `--surface` (SOS/EOS + KC `disk-health` cron). Nothing in the root is ever moved or deleted automatically. | auto-clean cache / report |

**How they connect:**
- `disk_health.py` daily run monitors caches, logs, AND the personal docs store item count. If the personal docs store count crosses 150K it emits a WARNING pointing at `archive_onedrive.py`; at 250K it's CRITICAL.
- `backup.py`'s `_archive_backstop()` runs `archive_onedrive.py --apply` automatically after a cloud sync when item count ≥150K, so the count self-manages and stays under the sync limit without manual cleanup.
- `disk_review.py` is the manual deep-dive when `--surface` flags a REVIEW finding and you need to localize it.

## Steps

### Step 1: Triage (fast)

```bash
python3 utils/disk_health.py --surface
```
One-line status (disk %, biggest reclaimable log pile, the personal docs store count). Exit 1 = a real problem to act on. This is what SOS/EOS run.

### Step 2: Discover (if a large REVIEW finding needs localizing)

```bash
python3 utils/disk_review.py --root ~ --depth 2 --min-gb 3
```
Read-only. Ranks large directories and classifies them. Use `--root <path>` to drill into a specific area (e.g. `$PROJECTS_HOME`).

### Step 3: Dry Run cleanup (always before deleting)

**Default one-shot (low-risk, what `--surface` points at):**
```bash
python3 utils/disk_health.py --reclaim            # dry-run: green caches + old vendored MCP package versions + old logs
python3 utils/disk_health.py --reclaim --confirm  # execute; reports the REAL free-space change
```
`--reclaim` reports the change in actual free space, not folder sizes. Hard-linked caches
(uv clones packages into venvs) can shrink by 10 GB and free only 3 GB. Package-cache deletes
finish in the background, so re-check `--surface` a minute later.

Individual steps (for a narrower or non-green clean):
```bash
python3 utils/disk_health.py --cleanup        # dev caches (uv prune/conda/npm/brew/pip/gradle); conda estimate = conda's own dry-run
python3 utils/disk_health.py --clean-logs     # runaway log dirs (retention: keep recent, delete old)
python3 scripts/archive_onedrive.py           # the personal docs store bloat (dry-run: shows what would be zipped)
```
Present output to the user. Protected paths (Downloads, Documents, Desktop, .ssh, .aws, the package cache, the tool-installer dir, Keychains) are blocked.

### Step 3c: Reclaim old vendored MCP package versions (when `$PKG_CACHE` is large)

`$PKG_CACHE` is PROTECTED (live MCP tooling runs out of it) so it is NEVER touched
by `--cleanup`/`rm`. But it can grow unbounded: every MCP-server auto-update leaves the old
version behind, and one server can accumulate many versions and tens of GB. Reclaim only via
the package manager's own daemon-aware cleaner (optional, bring your own): it should preserve
versions referenced by live workspaces, anything touched within `--days`, and anything touched
recently; purged versions re-fetch on demand (reversible).

**Adaptive window:** servers can ship several versions a day, so a fixed 7-day window may keep
everything. The planner targets a short window (`PKG_CACHE_TARGET_DAYS`, e.g. 2) and widens it
until its cutoff is older than every version a RUNNING process uses (parsed from `ps`; old Kiro
tabs keep MCP servers alive for days). The preview names the version that pinned the window and
estimates the reclaim. If nothing is old enough, the cleaner is not run. `--surface` hints at
`--reclaim` only when at least `PKG_CACHE_RECLAIM_HINT_GB` (e.g. 2) is reclaimable.

```bash
# Preview (window, what pins it, estimated GB, exact command)
python3 utils/disk_health.py --pkg-cache
# Execute (daemon-aware GC: NOT rm; aborts if a package build is running)
python3 utils/disk_health.py --pkg-cache --confirm
# Different target window (still never below the in-use floor):
python3 utils/disk_health.py --pkg-cache --confirm --days 3
```
`--surface` (SOS/EOS) flags this automatically once the cache exceeds `PKG_CACHE_WARN_GB`
(e.g. 25 GB). NEVER hand-delete version dirs under the package cache: that corrupts the cache
daemon's index and can yank a version a live MCP is mid-use.

### Step 4: Confirm and Execute

Only after explicit user confirmation, add `--confirm` (or `--apply` for archive):

```bash
python3 utils/disk_health.py --reclaim --confirm      # the default low-risk one-shot
python3 utils/disk_health.py --cleanup --confirm
python3 utils/disk_health.py --clean-logs --confirm
python3 scripts/archive_onedrive.py --apply
```

### Step 4b: Archive large regenerable data to S3 (ARCHIVE findings)

When `disk_review` flags an **ARCHIVE** candidate (large results/output/dataset dir),
move it off-machine to S3 instead of deleting: keeps a verified copy, reclaims disk:

```bash
# Dry-run (shows what would archive + which gitignored bulk would be reclaimed)
python3 utils/archive_and_reclaim.py --dir <path> --project <name>
# Archive only (upload + verify, no deletion)
python3 utils/archive_and_reclaim.py --dir <path> --project <name> --archive
# Archive + reclaim gitignored bulk (after verified upload)
python3 utils/archive_and_reclaim.py --dir <path> --project <name> --reclaim --confirm
```
Bucket: `harness-benchmark-results-<acct>` (IaC: `deploy/cfn-benchmark-archive.yaml`,
private/versioned/encrypted, Glacier-IR after 90d). Deletion is git-safe: only
git-ignored children are removed; tracked files are always kept.

### Step 5: Verify

```bash
python3 utils/disk_health.py          # regenerates pulse
python3 utils/disk_health.py --surface
```
Report: "Freed X GB. Disk now Y% full (Z GB free)."

## Safety Rules

- NEVER run `rm -rf` on any path not in the CLEANABLE_CACHES allowlist
- NEVER touch ~/Downloads, ~/Documents, ~/Desktop, ~/.ssh, ~/.aws, $PKG_CACHE, $TOOLS_HOME
  (the package cache and the tool-installer dir host LIVE MCP tooling: deleting breaks chat/the docs store/the task tracker/etc.)
- ALWAYS dry-run first, ALWAYS require user confirmation for any destructive step
- Log cleanup keeps the most recent logs (retention policy): never blanket-wipes
- the personal docs store archive preserves live state (.otc/.keystore) and never deletes source
- If user asks to clean something not in the allowlist, REFUSE and explain why
- NEVER hand-`rm` version dirs under `$PKG_CACHE/packages/`: reclaim old MCP
  versions ONLY via `disk_health.py --pkg-cache` (wraps the daemon-aware
  `<pkg-cache-gc>`). Hand-deletion corrupts the daemon index and can break
  live MCP tooling mid-session.

## Background Automation

- **Daily** (`.zshrc` gate): `disk_health.py` runs once/day, auto-cleans dev caches over threshold, auto-caps runaway logs (>20 GB) via retention, writes `knowledgebases/disk-health-pulse.md`.
- **Per backup** (`backup.py --cloud`): `_archive_backstop()` runs `archive_onedrive.py --apply` when the personal docs store item count ≥150K.
- **SOS/EOS**: surface `disk_health.py --surface` in the health table, escalate only on exit 1.

## Regeneration-Cost Hardening

"It regenerates" is NOT "safe to delete". Each cleanable cache carries a
**`timing_class`** that governs whether it may be auto-cleaned:

| Class | Meaning | Auto-clean? | Examples |
|-------|---------|-------------|----------|
| 🟢 `green` | cheap & silent refill (transparent during normal use) | **Yes**, over threshold | uv, Anaconda pkgs, Homebrew, pip, npm, Spotify, Chrome cache |
| 🟡 `yellow` | expensive but on-demand (predictable, you invoked it) | No: age-gated / keep-latest / manual | Docker, Gradle, go modules, Maven, Playwright, Puppeteer |
| 🟠 `orange` | expensive **& badly-timed** (refill blocks you mid-task) | **Never**: manual only, with warning | local ML model caches |

**Guards (all enforced in `safe_cleanup`, auto + manual):**
- **PROTECT_SET (hard-never)**: `_protect_set()`: your pinned local model files,
  `.quickwork` index, `kiro-cli/*` store, `.kiro/sessions`, `.chrome-debug-harness`
  (live SSO cookies). Never deleted by any path, any size, any age.
- **24h-modified guard**: never touch anything modified in the last 24h
  (protects actively-used caches, e.g. the CLI's own `data.sqlite3`).
- **Running-process guard**: app caches (Spotify, Chrome) are skipped while
  their app is running (`pgrep`), to avoid disrupting a live app.
- **Keep-latest**: versioned caches (`KEEP_LATEST_CACHES`) keep the newest N
  versions **per component family** (`_version_family`), pruning only older
  versions of the SAME component. Never collapses distinct components
  (Playwright keeps chromium AND ffmpeg; Puppeteer keeps newest `mac_arm`).
- **Audit log**: every deletion appends to `logs/disk-cleanup.jsonl`
  (ts, action, name, path, freed_gb, mode): accountable + reviewable.

**CLI:** `disk_health.py --cleanup` (full dry-run) · `--cleanup --confirm`
(execute) · `--cleanup --auto` (green-only, the daily automated arm).

## Background Automation (legacy note)
