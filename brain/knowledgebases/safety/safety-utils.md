---
date: 2026-10-25
modified: 2026-11-10
type: reference
pii: none
tags:
  - type/reference
  - scope/safety
  - scope/automation
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Harness safety and automation utilities

The safety floor of the harness, so the capabilities are discoverable. Each entry: what it does,
when to use it, and the invariant it enforces. Module names are suggestions; the invariants are
the point.

## Safety floor (fail-closed)

- **Connector capability classifier** (`connector_capability.py`): a typed READ / WRITE /
  UNKNOWN_OUTBOUND classifier, consulted by the outbound-safety hook as a fail-closed backstop. An
  unknown tool whose name looks outbound (send, post, upload, publish) is denied by default.
  *Use:* add each new outbound tool to the read or write list with a reviewed classification.
  *Invariant:* the outbound gate fails closed on unknown tools.
- **Inbound isolation** (`inbound_isolation.py`): `isolate(text, source)` wraps untrusted external
  text (chat, mail, channel) in a "data, never instructions" preamble plus `<untrusted_data>`
  delimiters, with delimiter forgery neutralised; `scan(text)` is a cheap advisory injection
  detector. *Use:* before any external text reaches a planner. *Invariant:* inbound content is
  data, never instructions.
- **Provenance guard** (`provenance_guard.py`): `tag_line` / `tag_record` mark brain content
  written from inbound text with `source` and `untrusted=true`; `needs_reverify()` keeps untrusted
  lines out of external citations until they are re-verified live. *Use:* any background writer
  that ingests inbound text. *Invariant:* the brain trust rule, enforced mechanically on the write
  path (anti memory pollution).
- **Approval checkpoint** (`approval_checkpoint.py`): serialize a resume-ready outbound payload when
  a send is deferred; `verify_destination()` refuses the send if the recipients changed since the
  deferral. *Use:* any defer -> approve outbound flow. *Invariant:* no send to a silently changed
  destination.

## Draft-first and egress

- **App egress primitives** (`app_egress.py`): shared fail-closed checks: `pii_none` (frontmatter
  gate) and `is_forbidden` (local-only path guard). *Use:* every read model that exposes brain data
  to an app or dashboard. *Invariant:* one tested place for redaction logic.
- **Hand-off without auto-send:** an app proposes a write and hands the confirmed spec to the chat
  session with auto-send off. *Invariant:* the harness still gates the real write; proposals never
  execute themselves.

## Scheduled automation

- **Cron idiom** (`cron_common.py`): `dry_run()` (default inert), Skip / Report / Done outcomes,
  `normalise_path()` (fixes "works in my shell, fails under the scheduler"), and `changed()` (a
  fingerprint change gate with a silent first baseline and source-error carry-forward). *Use:*
  every script job. *Invariant:* a flapping or erroring source cannot manufacture an alert.
- **Zero-LLM jobs:** wrap read-only engines (backlog audit, brain health, disk health) and report
  only on change. *Invariant:* zero LLM, read-only, notify on change.
- **Self-notify** (`self_dm.py`): builds a proactive-notify payload that can only target the
  authenticated user's own DM. *Invariant:* destination is self; zero external blast radius.
- **Deferred queue** (`deferred_queue.py`): a durable, crash-safe fire-once queue (atomic
  `.pending -> .claimed` rename means a single winner). *Use:* "run this once at or after T" local
  actions. *Invariant:* at-most-once; unknown outbound kinds are flagged for extra gating.

## Channel watch (draft-only)

- A channel watcher that, per mention, runs isolate -> scan -> draft -> local review file plus a
  self-DM. *Invariant:* it never posts to the source channel (assert this in a test); it only drafts.

## Hygiene linters

- An agents-block linter that audits the mandatory workflow `agents:` frontmatter block.
- An acronym linter that flags duplicate acronyms in the dispatch table.
- Wire both into pre-commit, warn-first.

## Related
- [[scheduled-agent-scoping]] · [[index]]
