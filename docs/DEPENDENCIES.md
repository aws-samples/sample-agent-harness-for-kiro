---
date: 2026-11-10
type: reference
pii: none
tags:
  - type/reference
  - topic/dependencies
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Dependencies: referenced helper paths

Every `utils/*.py`, `scripts/*`, `tools/*` and `learning/*` path that the kit's workflows,
prompts, skills, agents and brain notes name, and what the starter does about it.

- **PORT**: shipped in this kit (stdlib only, tested in `tests/test_quality_utils.py`).
- **STUB-REWRITE**: the reference was rewritten to an existing kit file or a placeholder, or the
  step was removed (the original depended on private services or did not exist here).
- **SHIPPED**: already part of the kit.
- **OPTIONAL**: the reference stays; the helper is optional, bring your own. A step that needs a
  missing helper reports SKIPPED; it never fakes a result.

Counts: PORT 12, STUB-REWRITE 7, SHIPPED 13, OPTIONAL 130 (71 helpers, 59 notes, config and run-time paths), not a path 2 (164 rows).

The `utils/slop_linter.py` scanner design credits an idea from anti-slop (Apache-2.0); no anti-slop
code ships (the rule tables were rewritten from a behaviour spec on 2026-12-21). See `THIRD_PARTY.md`.

Re-run the sweep after editing references: `python3 utils/orphan_detector.py --audit` checks
callers; `python3 utils/wiring_verifier.py` checks hooks and agents.

| # | Path | Used by | Decision | Note |
|---|------|---------|----------|------|
| 1 | `scripts/run-tests.sh` | .kiro/skills/bounded-test-runs/SKILL.md, .kiro/skills/verification-gate/references/verification-gate.md, workflows/verification-gate.md | PORT | Written fresh: bounded pytest runner (stdin closed, wall-clock cap, per-test timeout when pytest-timeout is installed, --bg/--status) |
| 2 | `scripts/thm` | tests/test_quality_utils.py, utils/threat_model_coverage.py | PORT | plan / check / onepager / guide / --install; `engagement-check` prints 'optional, bring your own' and exits 1 |
| 3 | `utils/citation_gate.py` | .kiro/agents/aletheia.json, .kiro/skills/research-loop/references/research-loop.md, workflows/research-loop.md | PORT | Rewritten on urllib (no requests); per-request timeout; network error = UNKNOWN; HARNESS_CITATION_OFFLINE=1 skips the network |
| 4 | `utils/date_linter.py` | .kiro/skills/polish-loop/SKILL.md, brain/knowledgebases/harness/agent-design-standards.md | PORT | PASS/WARN/BLOCK weekday-vs-date linter, stdlib only; HARNESS_DATE_ELISION switch; dmy flag for US order |
| 5 | `utils/orphan_detector.py` | .kiro/agents/daedalus.json, .kiro/skills/kc-app-builder/SKILL.md, profiles/coder.json | PORT | Rewritten stdlib-only for the kit layout; file args, --staged, --audit, optional config/orphan-baseline.txt |
| 6 | `utils/polish_loop.py` | .kiro/skills/polish-loop/SKILL.md | PORT | Crucible engine; injected review/fix callables; calibration and artifact-store extras dropped, LoopConfig.on_round replaces them |
| 7 | `utils/polish_score.py` | .kiro/skills/polish-loop/SKILL.md, brain/knowledgebases/quality/anti-slop-matrix.md | PORT | 1-5 score contract + aletheia veto; the YAML document-rubric mode was dropped (see utils/polish_doc.py) |
| 8 | `utils/polish_select.py` | .kiro/skills/polish-loop/SKILL.md | PORT | Council templates use only agents shipped in .kiro/agents/ |
| 9 | `utils/slop_linter.py` | .kiro/skills/polish-loop/SKILL.md | PORT | Residue (BLOCK) + placeholder (WARN) + density; the internal legal-wording list was removed; optional user rules in config/slop-rules.json or $HARNESS_SLOP_RULES |
| 10 | `utils/source_score.py` | .kiro/agents/aletheia.json, .kiro/skills/research-loop/references/research-loop.md | PORT | Deterministic composite credibility score; pairs with brain/knowledgebases/research/research-source-weighting.md |
| 11 | `utils/threat_model_coverage.py` | .kiro/agents/daimon.json, workflows/security-loop.md | PORT | Reads the PUBLIC catalog .kiro/skills/threat-modeling/references/agentic-catalog.md (OWASP ids and names only); feature-to-id map is the harness's own; keyword matches never count |
| 12 | `utils/wiring_verifier.py` | .kiro/agents/daedalus.json, .kiro/agents/hestia.json | PORT | Rewritten for the kit layout: hooks/*.py vs .kiro/hooks/*.json + agent hooks blocks vs hooks/hooks-index.json; agents vs agents-index.json; --list replaces the old hook manifest |
| 13 | `scripts/outbound-safety-hook.sh` | brain/knowledgebases/harness/agent-design-standards.md | STUB-REWRITE | now `python3 hooks/outbound_gate.py` |
| 14 | `scripts/sso-refresh.sh` | .kiro/skills/sso-refresh/SKILL.md | STUB-REWRITE | internal SSO launcher; now `<sso-refresh launcher>` |
| 15 | `thm engagement-check` | .kiro/skills/threat-modeling/SKILL.md, prompts/thm.md, workflows/security-loop.md | STUB-REWRITE | internal engagement checker not shipped; marked optional in the skill and prompt |
| 16 | `utils/gitlab_repo_cleanup.py` | .kiro/skills/git-history-purge/SKILL.md | STUB-REWRITE | now `<forge blob-removal helper>` |
| 17 | `utils/instincts.py`, `utils/instinct_tracker.py` | (none now) | STUB-REWRITE | learn.md steps rewritten to `python3 -m learning.loop status`, `analyze`, `promote`, `promote --apply --approve <id>` and `consolidate` |
| 18 | `utils/sync_kiro.py (prompts/README.md only)` | prompts/README.md | STUB-REWRITE | now `cp prompts/*.md ~/.kiro/prompts/`; other mentions stay OPTIONAL below |
| 19 | `learning/README.md` | brain/index.md, brain/knowledgebases/learning/instinct-intelligence.md | SHIPPED | already part of the kit |
| 20 | `learning/config.json` | learning/README.md, learning/config.py, learning/loop.py | SHIPPED | already part of the kit |
| 21 | `learning/consolidate.py` | brain/examples/audit-report.md | SHIPPED | already part of the kit |
| 22 | `learning/embed.py` | brain/knowledgebases/learning/instinct-intelligence.md | SHIPPED | already part of the kit |
| 23 | `learning/instincts.py` | learning/schemas/pending.schema.json | SHIPPED | already part of the kit |
| 24 | `learning/learned` | learning/config.json | SHIPPED | already part of the kit |
| 25 | `learning/observe.py` | learning/schemas/observation.schema.json | SHIPPED | already part of the kit |
| 26 | `learning/promote.py` | brain/knowledgebases/learning/retro-review-taxonomy.md, learning/schemas/pending.schema.json | SHIPPED | already part of the kit |
| 27 | `learning/recall.py` | brain/knowledgebases/learning/recursive-learning-agents.md | SHIPPED | already part of the kit |
| 28 | `learning/review.py` | brain/knowledgebases/learning/retro-review-taxonomy.md, learning/schemas/pending.schema.json | SHIPPED | already part of the kit |
| 29 | `learning/schema.py` | brain/knowledgebases/learning/instinct-intelligence.md | SHIPPED | already part of the kit |
| 30 | `learning/state` | brain/knowledgebases/learning/instinct-intelligence.md, learning/README.md | SHIPPED | already part of the kit |
| 31 | `tools/brain_search.py` | brain/README.md, learning/recall.py, tools/brain_search.py | SHIPPED | already part of the kit |
| 32 | `scripts/archive_onedrive.py` | .kiro/skills/disk-cleanup/references/disk-cleanup.md, workflows/disk-cleanup.md | OPTIONAL | optional, bring your own: personal docs-store archiver |
| 33 | `scripts/channel_agent_gate.py` | .kiro/skills/channel-agent/SKILL.md | OPTIONAL | optional, bring your own: channel-agent tool gate; the kit's hooks/scheduled_agent_gate.py covers the core rule |
| 34 | `scripts/cr_facts.py` | .kiro/agents/mr-reviewer.json, .kiro/skills/code-review/SKILL.md | OPTIONAL | optional, bring your own: MR facts collector for the mr-reviewer agent; write one against your forge API |
| 35 | `scripts/crew_board.py` | .kiro/agents/channel-crew-agent.json | OPTIONAL | optional, bring your own: channel crew board helper (forge-specific) |
| 36 | `scripts/deploy-harness-feed.sh` | .kiro/skills/kc-app-builder/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew app deploy script |
| 37 | `scripts/dual-run-check.sh` | .kiro/skills/kc-app-builder/SKILL.md, .kiro/skills/kc-knowledge-ingest/SKILL.md | OPTIONAL | optional, bring your own: two-host app check for Kiro Crew apps |
| 38 | `scripts/kc_update_job.py` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew update job |
| 39 | `scripts/pii_cleanse.py` | prompts/pii.md | OPTIONAL | optional, bring your own: PII cleanse tooling |
| 40 | `scripts/review_post.py` | .kiro/agents/mr-reviewer.json, .kiro/skills/code-review/SKILL.md | OPTIONAL | optional, bring your own: review-note poster for the mr-reviewer agent; write one against your forge API |
| 41 | `scripts/run-remote.sh` | .kiro/skills/run-remote/SKILL.md | OPTIONAL | optional, bring your own: remote dev-box delegation (ssh + tmux) |
| 42 | `scripts/security-loop-publish-guard.sh` | workflows/security-loop.md | OPTIONAL | optional, bring your own: publish guard for the security loop certificate |
| 43 | `scripts/update-kiro-crew.sh` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew update pipeline |
| 44 | `tools/example_metric.py` | brain/examples/attested-computation.md | OPTIONAL | optional, bring your own: illustrative executor named in a brain example; write your own metric script |
| 45 | `utils/app_egress.py` | .kiro/skills/kc-app-builder/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew app egress guards |
| 46 | `utils/archive_and_reclaim.py` | .kiro/skills/disk-cleanup/SKILL.md, .kiro/skills/disk-cleanup/references/disk-cleanup.md, workflows/disk-cleanup.md | OPTIONAL | optional, bring your own: disk cleanup tooling |
| 47 | `utils/audit_hooks_mcp.py` | brain/knowledgebases/harness/agent-design-standards.md, workflows/retro-engineering-review.md | OPTIONAL | optional, bring your own: hook/MCP audit |
| 48 | `utils/backlog_audit.py` | .kiro/skills/backlog-bash/references/backlog-bash.md | OPTIONAL | optional, bring your own: backlog audit |
| 49 | `utils/brain_index.py` | prompts/bs.md | OPTIONAL | optional, bring your own: brain audit tooling |
| 50 | `utils/chat_blocks.py` | .kiro/skills/chat-compose/references/chat-compose.md, workflows/chat-compose.md | OPTIONAL | optional, bring your own: chat block composer |
| 51 | `utils/chrome_ws_launcher.py` | .kiro/skills/chrome-automation/SKILL.md | OPTIONAL | optional, bring your own: browser automation launcher for a long-lived DevTools MCP server |
| 52 | `utils/citations.py` | .kiro/skills/ieee-citations/SKILL.md | OPTIONAL | optional, bring your own: IEEE citation renderer |
| 53 | `utils/deck_scorecard.py` | .kiro/skills/presentation-visuals/SKILL.md | OPTIONAL | optional, bring your own: deck tooling |
| 54 | `utils/disk_health.py` | .kiro/skills/disk-cleanup/SKILL.md, .kiro/skills/disk-cleanup/references/disk-cleanup.md | OPTIONAL | optional, bring your own: disk cleanup tooling |
| 55 | `utils/disk_review.py` | .kiro/skills/disk-cleanup/SKILL.md, .kiro/skills/disk-cleanup/references/disk-cleanup.md, workflows/disk-cleanup.md | OPTIONAL | optional, bring your own: disk cleanup tooling |
| 56 | `utils/downloads_hygiene.py` | .kiro/skills/disk-cleanup/SKILL.md, .kiro/skills/disk-cleanup/references/disk-cleanup.md, workflows/disk-cleanup.md | OPTIONAL | optional, bring your own: disk cleanup tooling |
| 57 | `utils/generate_ecosystem.py` | brain/knowledgebases/harness/agent-design-standards.md, brain/knowledgebases/runbooks/runbook-agent-debugging.md, workflows/retro-engineering-review.md | OPTIONAL | optional, bring your own: agent roster generator |
| 58 | `utils/goldfish_gate.py` | .kiro/skills/verification-gate/references/verification-gate.md, prompts/dr.md, workflows/verification-gate.md | OPTIONAL | optional, bring your own: plan-readiness gate |
| 59 | `utils/hook_drift_check.py` | .kiro/agents/daedalus.json, .kiro/agents/hestia.json | OPTIONAL | optional, bring your own: checks an installed git hook matches its golden source |
| 60 | `utils/image_analysis.py` | .kiro/skills/image-analysis/SKILL.md, .kiro/skills/presentation-visuals/SKILL.md | OPTIONAL | optional, bring your own: vision-model wrapper (needs your model provider credentials) |
| 61 | `utils/kc_knowledge_ingest.py` | .kiro/skills/kc-knowledge-ingest/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew operations helper (public project, your install) |
| 62 | `utils/kc_patches.py` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew operations helper (public project, your install) |
| 63 | `utils/kc_watch.py` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew operations helper (public project, your install) |
| 64 | `utils/kiro_crew_health.py` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | optional, bring your own: Kiro Crew operations helper |
| 65 | `utils/learning_loop.py` | (none now) | STUB-REWRITE | step removed from learn.md (a cross-repo commit miner, different from learning/loop.py) |
| 66 | `utils/pii_checker.py` | .kiro/agents/aegis.json | OPTIONAL | optional, bring your own: the kit's commit-time scanner is hooks/lib/scan.py; a richer PII checker is yours to add |
| 67 | `utils/pii_git_cleaner.py` | .kiro/skills/git-history-purge/SKILL.md | OPTIONAL | optional, bring your own: git history PII tooling |
| 68 | `utils/pii_history_audit.py` | .kiro/skills/git-history-purge/SKILL.md | OPTIONAL | optional, bring your own: git history PII tooling |
| 69 | `utils/polish_doc.py` | .kiro/skills/polish-loop/SKILL.md | OPTIONAL | optional, bring your own: Crucible document mode (per-section rubric); needs a rubric file |
| 70 | `utils/polish_learning.py` | .kiro/agents/cassandra.json | OPTIONAL | optional, bring your own: Crucible learning store; feed it from LoopConfig.on_round |
| 71 | `utils/present_feedback.py` | .kiro/skills/present-ready/SKILL.md | OPTIONAL | optional, bring your own: deck tooling |
| 72 | `utils/present_ready.py` | .kiro/skills/present-ready/SKILL.md, .kiro/skills/present-ready/references/present-ready.md, workflows/present-ready.md | OPTIONAL | optional, bring your own: deck tooling |
| 73 | `utils/project_startup.py` | .kiro/skills/project-startup/references/project-startup.md, workflows/project-startup.md | OPTIONAL | optional, bring your own: project scaffolder |
| 74 | `utils/publish_scanner.py` | .kiro/agents/aegis.json | OPTIONAL | optional, bring your own: security-loop stage |
| 75 | `utils/remote_port.py` | .kiro/skills/remote-port/SKILL.md | OPTIONAL | optional, bring your own: remote dev-box session port |
| 76 | `utils/restart_prep.py` | .kiro/skills/compact-protocol/SKILL.md | OPTIONAL | optional, bring your own: session lifecycle tooling |
| 77 | `utils/retro_promote.py` | workflows/retro-engineering-review.md | OPTIONAL | optional, bring your own: retro review engine |
| 78 | `utils/secret_scan.py` | .kiro/skills/git-history-purge/SKILL.md | OPTIONAL | optional, bring your own: git history PII tooling |
| 79 | `utils/secure_endpoint_audit.py` | .kiro/skills/secure-endpoint-audit/SKILL.md | OPTIONAL | optional, bring your own: AWS public-endpoint audit |
| 80 | `utils/security_loop.py` | .kiro/agents/aegis.json | OPTIONAL | optional, bring your own: full share-readiness loop; its public parts (ASH, PII scan, threat model) can be rebuilt from the kit; an internal content-review scanner step must be replaced |
| 81 | `utils/security_scan.py` | .kiro/agents/aegis.json | OPTIONAL | optional, bring your own: security-loop stage (see security_loop) |
| 82 | `utils/session.py` | .kiro/skills/end-of-session/references/end-of-session.md, .kiro/skills/morning-briefing/references/morning-briefing.md | OPTIONAL | optional, bring your own: session lifecycle tooling |
| 83 | `utils/session_archive.py` | .kiro/skills/session-resume/SKILL.md, workflows/session-resume.md | OPTIONAL | optional, bring your own: session lifecycle tooling |
| 84 | `utils/session_resume.py` | .kiro/skills/session-resume/SKILL.md, workflows/session-resume.md | OPTIONAL | optional, bring your own: session lifecycle tooling |
| 85 | `utils/sync_agent_context.py` | brain/knowledgebases/harness/agent-design-standards.md, workflows/retro-engineering-review.md | OPTIONAL | optional, bring your own: brain sync engine |
| 86 | `utils/sync_brain.py` | .kiro/skills/meeting-prep/references/meeting-prep.md | OPTIONAL | optional, bring your own: brain sync engine |
| 87 | `utils/sync_kiro.py` | prompts/ks.md | OPTIONAL | optional, bring your own: golden-source to ~/.kiro sync engine (prompts/ks.md describes it) |
| 88 | `utils/system_audit.py` | .kiro/skills/system-audit/references/system-audit.md, workflows/system-audit.md | OPTIONAL | optional, bring your own: system audit |
| 89 | `utils/verify_docx.py` | .kiro/skills/polish-loop/SKILL.md, brain/knowledgebases/quality/lesson-generated-artifact-whole-file-gate.md | OPTIONAL | optional, bring your own: whole-file .docx verification gate |
| 90 | `utils/verify_weekly.py` | .kiro/skills/weekly-report/SKILL.md, .kiro/skills/weekly-report/references/weekly-report.md | OPTIONAL | optional, bring your own: weekly report tooling |
| 91 | `utils/web_report.py` | .kiro/skills/web-report/SKILL.md | OPTIONAL | optional, bring your own: web report generator |
| 92 | `utils/web_report_templates.py` | .kiro/skills/web-report/SKILL.md | OPTIONAL | optional, bring your own: web report generator |
| 93 | `utils/weekly_postcheck.py` | .kiro/skills/weekly-report/references/weekly-report.md, workflows/weekly-report.md | OPTIONAL | optional, bring your own: weekly report tooling |
| 94 | `utils/workspace.py` | .kiro/skills/workspace/SKILL.md | OPTIONAL | optional, bring your own: side-workspace manager |
| 95 | `tools/agents` | .kiro/skills/presentation-visuals/references/components.md | N/A | prose ('tools/agents' in a slide component description), not a file path |
| 96 | `tools/scripts` | prompts/dr.md | N/A | prose ('internal tools/scripts'), not a file path |

## Notes, config and run-time paths

Other paths the kit's markdown names that are not shipped. Run-time paths appear once you use
the workflow or installer that creates them. Config and notes are yours to write; a step that
needs a missing one reports SKIPPED.

| # | Path | Used by | Decision | Note |
|---|------|---------|----------|------|
| 97 | `.kiro/agents-available/` | README.md | OPTIONAL | created at run time: created by install.py for agents outside your profile |
| 98 | `.kiro/retro/` | README.md | OPTIONAL | created at run time: created by the retro hooks when you turn them on |
| 99 | `.kiro/retro/pending/` | .kiro/skills/weekly-report/references/weekly-report.md, workflows/weekly-report.md | OPTIONAL | created at run time: created by the retro hooks when you turn them on |
| 100 | `.kiro/sessions` | .kiro/skills/disk-cleanup/references/disk-cleanup.md, workflows/disk-cleanup.md | OPTIONAL | created at run time: Kiro CLI session store on your machine |
| 101 | `.kiro/settings/` | .kiro/agents/PERMISSIONS.md | OPTIONAL | created at run time: Kiro CLI settings folder on your machine |
| 102 | `brain/inbox/archive/` | .kiro/skills/backlog-refresh/references/backlog-refresh.md, workflows/backlog-refresh.md | OPTIONAL | created at run time: created when the first inbox note is archived |
| 103 | `brain/knowledgebases/calendar-pulse.md` | prompts/qr.md, prompts/sos.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 104 | `brain/knowledgebases/mail-pulse.md` | .kiro/skills/task-verify/references/task-verify.md, prompts/qr.md, prompts/sos.md, workflows/task-verify.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 105 | `brain/knowledgebases/source-health.md` | .kiro/skills/morning-briefing/references/morning-briefing.md, .kiro/skills/sync-brain/references/sync-brain.md, brain/examples/pulses/source-health.md, workflows/morning-briefing.md, workflows/sync-brain.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 106 | `brain/knowledgebases/task-radar.md` | .kiro/skills/sticky-notes/SKILL.md, .kiro/skills/task-verify/references/task-verify.md, prompts/qr.md, prompts/sos.md, workflows/task-verify.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 107 | `brain/projects/backlog.md` | .kiro/skills/backlog-refresh/references/backlog-refresh.md, workflows/backlog-refresh.md | OPTIONAL | created at run time: your own backlog note |
| 108 | `brain/projects/blog-ideas.md` | .kiro/skills/blog-process/references/blog-process.md, workflows/blog-process.md | OPTIONAL | created at run time: your own ideas note, created by the blog workflow |
| 109 | `brain/reports/sessions/` | .kiro/skills/morning-briefing/references/morning-briefing.md, workflows/morning-briefing.md | OPTIONAL | created at run time: session notes written by EOS |
| 110 | `config/agent-context-map.yaml` | brain/knowledgebases/harness/agent-design-standards.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 111 | `config/cron-agents.yaml` | brain/knowledgebases/harness/scheduled-agent-scoping.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 112 | `config/csl/ieee.csl` | .kiro/skills/ieee-citations/SKILL.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 113 | `config/harness.yaml` | .kiro/skills/calendar-scheduling/SKILL.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 114 | `config/kc-knowledge.yaml` | .kiro/skills/kc-knowledge-ingest/SKILL.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 115 | `config/mcp-map.yaml` | .kiro/skills/tooling-guide/references/tooling-guide.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 116 | `config/polish-loop-doc-rubric.yaml` | .kiro/skills/polish-loop/SKILL.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 117 | `config/research-loop.yaml` | .kiro/skills/research-loop/SKILL.md, .kiro/skills/research-loop/references/research-loop.md, brain/knowledgebases/communication/06_research_methodology.md, brain/knowledgebases/research/research-source-weighting.md, workflows/research-loop.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 118 | `config/retro-review-rubric.md` | workflows/retro-engineering-review.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 119 | `config/security-loop.yaml` | prompts/sl.md, workflows/security-loop.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 120 | `config/user.yaml` | .kiro/skills/sso-refresh/SKILL.md, README.md, mcp/placeholder-map.md | OPTIONAL | created at run time: your copy of config/user.yaml.example (gitignored) |
| 121 | `config/weekly-report.yaml` | .kiro/skills/weekly-report/references/weekly-report.md, workflows/weekly-report.md | OPTIONAL | your own config for this workflow; not shipped, write one for your setup |
| 122 | `docs/STATUS.md` | .kiro/skills/compact-protocol/SKILL.md | OPTIONAL | created at run time: your own status doc, if you keep one |
| 123 | `docs/meeting-prep/` | .kiro/skills/meeting-prep/references/meeting-prep.md, .kiro/skills/tooling-guide/references/tooling-guide.md, workflows/meeting-prep.md | OPTIONAL | created at run time: written by the meeting prep workflow |
| 124 | `docs/research/` | .kiro/skills/research-loop/references/research-loop.md, brain/knowledgebases/learning/recursive-learning-agents.md, workflows/research-loop.md | OPTIONAL | created at run time: written by the research loop |
| 125 | `examples/kiro-crew` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | your local Kiro Crew checkout (public project), not part of this kit |
| 126 | `examples/kiro-crew/website/src/app-sdk/index.ts` | .kiro/skills/kc-app-builder/SKILL.md | OPTIONAL | your local Kiro Crew checkout (public project), not part of this kit |
| 127 | `inbox/archive/` | brain/inbox/README.md, brain/templates/inbox-note.md | OPTIONAL | created at run time: created when the first inbox note is archived |
| 128 | `knowledgebases/chat-blockkit-reference.md` | .kiro/skills/chat-compose/references/chat-compose.md, workflows/chat-compose.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 129 | `knowledgebases/chat-pulse.md` | .kiro/skills/task-verify/references/task-verify.md, prompts/qr.md, prompts/sos.md, workflows/task-verify.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 130 | `knowledgebases/disk-health-pulse.md` | .kiro/skills/disk-cleanup/references/disk-cleanup.md, workflows/disk-cleanup.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 131 | `knowledgebases/evolution-proposals.md` | workflows/retro-engineering-review.md | OPTIONAL | created at run time: generated by the workflow that names it |
| 132 | `knowledgebases/examples-changelog.md` | .kiro/skills/learning-triage/references/learning-triage.md, .kiro/skills/web-discovery/references/web-discovery.md, workflows/learning-triage.md, workflows/web-discovery.md | OPTIONAL | created at run time: generated by the workflow that names it |
| 133 | `knowledgebases/examples-manifest.md` | .kiro/skills/learning-triage/references/learning-triage.md, workflows/learning-triage.md | OPTIONAL | created at run time: generated by the workflow that names it |
| 134 | `knowledgebases/html-presentation-playbook.md` | .kiro/skills/present-ready/SKILL.md, .kiro/skills/present-ready/references/present-ready.md, .kiro/skills/storytelling/SKILL.md, workflows/present-ready.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 135 | `knowledgebases/ieee-citation-style.md` | .kiro/skills/ieee-citations/SKILL.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 136 | `knowledgebases/kc-app-lifecycle.md` | .kiro/skills/kc-app-builder/SKILL.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 137 | `knowledgebases/kc-knowledge-namespace-design.md` | .kiro/skills/kc-knowledge-ingest/SKILL.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 138 | `knowledgebases/kc-patch-system.md` | .kiro/skills/upstream-patches/SKILL.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 139 | `knowledgebases/present-program.md` | .kiro/skills/present-ready/SKILL.md, .kiro/skills/present-ready/references/present-ready.md, workflows/present-ready.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 140 | `knowledgebases/presentation-feedback.md` | .kiro/skills/present-ready/SKILL.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 141 | `knowledgebases/ref-arch-git-pii-cleanse.md` | .kiro/skills/git-history-purge/SKILL.md, prompts/pii.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 142 | `knowledgebases/reply-gap-pulse.md` | prompts/sos.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 143 | `knowledgebases/sagemaker-open-weights.md` | .kiro/skills/sagemaker-open-weights/SKILL.md | OPTIONAL | a method note from the author's harness that does not ship; write your own or drop the step |
| 144 | `knowledgebases/system-audit.md` | .kiro/skills/system-audit/references/system-audit.md, workflows/system-audit.md | OPTIONAL | created at run time: generated by the workflow that names it |
| 145 | `knowledgebases/task-radar.md` | .kiro/skills/sticky-notes/SKILL.md | OPTIONAL | created at run time: generated by the workflow that names it; see brain/examples/pulses/ for the shape |
| 146 | `projects/backlog.md` | .kiro/skills/backlog-bash/references/backlog-bash.md, workflows/backlog-bash.md | OPTIONAL | created at run time: your own backlog note |
| 147 | `reports/insights/` | .kiro/skills/weekly-report/references/insight-categories.md | OPTIONAL | created at run time: written by the weekly report workflow |
| 148 | `utils/retro_review.py` | workflows/retro-engineering-review.md | OPTIONAL | optional, bring your own: retro review engine |
| 149 | `utils/verify_html_deck.py` | .kiro/skills/presentation-visuals/SKILL.md, .kiro/skills/presentation-visuals/references/components.md | OPTIONAL | optional, bring your own: HTML deck checker |
| 150 | `utils/verify_web_deploy.py` | .kiro/skills/web-report/SKILL.md | OPTIONAL | optional, bring your own: static render guard and live render check for HTML pages |
| 151 | `config/impact-dimensions.yaml` | .kiro/agents/chiron.json, .kiro/agents/clio.json, prompts/ge.md | OPTIONAL | optional, bring your own: the impact dimensions your role is reviewed on; the agents fall back to generic dimensions |
| 152 | `config/impact-rubric.md` | .kiro/agents/chiron.json | OPTIONAL | optional, bring your own: scoring rubric for those dimensions |
| 153 | `config/personas.yaml` | .kiro/agents/calliope.json | OPTIONAL | optional, bring your own: reader personas for drafts |
| 154 | `config/tasks.yaml` | .kiro/agents/hephaestus.json | OPTIONAL | optional, bring your own: task list names and rules |
| 155 | `config/trust.yaml` | .kiro/agents/apollo.json | OPTIONAL | optional, bring your own: who the chat agent trusts at which level |
