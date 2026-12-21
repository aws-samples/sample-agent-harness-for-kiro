<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->
# Agent roster

Generated from `.kiro/agents/*.json` (do not edit by hand; regenerate after changing an agent).
Permission profiles are defined in `.kiro/agents/PERMISSIONS.md`. Delegation lists name only agents in this kit.

| # | Agent | Job | Profile | Delegates to |
|---|-------|-----|---------|--------------|
| 1 | aegis | The shield of Athena. | reviewer-readonly | - |
| 2 | aletheia | Goddess of truth. | reviewer-readonly | - |
| 3 | apelles | The greatest painter of antiquity, court artist to Alexander. | reviewer-readonly | - |
| 4 | apollo | Chat-attached conversational agent: answers channel messages within a trust tier, draft-first replies. | orchestrator | hermes, iris, calliope |
| 5 | argus | Internal researcher: enterprise search, document store, internal Q&A and sign-in-gated web apps via the user's browser, with provenance. | researcher | - |
| 6 | aristarchus | Aristarchus of Samothrace, the great librarian-editor of Alexandria. | reviewer-readonly | - |
| 7 | athena | Goddess of wisdom and strategic craft. | builder | apelles, themis |
| 8 | atlas | Titan who holds up the sky. | builder | - |
| 9 | calliope | Drafter for emails, chat, blogs, docs and abstracts: reads the full thread, cites sources, uses [INSERT] for missing facts, never sends. | researcher | aletheia, sappho, themis |
| 10 | cassandra | Prophetess who sees patterns. | reviewer-readonly | - |
| 11 | channel-crew-agent | Scheduled crew agent for one team chat channel: check-in board, decision ledger, intake with dedup, thread per topic, crash-safe replies. | orchestrator | mr-reviewer, socrates, aletheia |
| 12 | chiron | Impact and strategy reviewer: sharpens how outgoing work states its scope, outcome and trade-offs, without inventing outcomes. | reviewer-readonly | - |
| 13 | clio | Report writer: evidence-backed weekly impact and monthly strategic reports, tagged by configurable impact dimensions. | researcher | aletheia, themis |
| 14 | daedalus | Master craftsman of myth, builder of the Labyrinth and mechanical wings. | reviewer-readonly | - |
| 15 | daimon | Guiding spirit. | researcher | - |
| 16 | echo | The nymph who could only reflect others' words back: here reborn as the reader's voice in the room. | reviewer-readonly | - |
| 17 | galileo | The Scientist. | builder | socrates, ptolemy |
| 18 | hephaestus | Task manager: deduplicates across every task system before creating, Eisenhower A/P/D/X classification, evidence to close. | researcher | - |
| 19 | hermes | Messenger of the gods. | researcher | argus |
| 20 | hestia | Goddess of the hearth, home, and the ordered running of the household. | reviewer-readonly | - |
| 21 | hoplite | Deep security scanner for the security loop: runs ASH (and an optional AI security review service) and waits for terminal completion before reporting. | reviewer-readonly | - |
| 22 | iris | Goddess of the rainbow. | researcher | - |
| 23 | mr-reviewer | Merge-request reviewer: facts first, exact-SHA worktree, anti-anchoring read order, required second opinions, pipeline re-check, validator-gated post. | reviewer-readonly | socrates, aletheia, daedalus |
| 24 | orpheus | The legendary musician-poet whose song moved stone and shade. | reviewer-readonly | - |
| 25 | pistis | Goddess of good faith, trust, and honest dealing. | reviewer-readonly | - |
| 26 | prometheus | Titan who shaped humanity. | builder | atlas |
| 27 | proteus | Operator for AWS Transform custom transformations: work on a copy, explicit limits, background runs with a log, resumable exit 2. | builder | - |
| 28 | ptolemy | The great quantitative astronomer-compiler of antiquity. | builder | athena, themis, apelles, galileo |
| 29 | sappho | Sappho of Lesbos, the archaic lyric poet whose voice was plain, personal, and unmistakably human. | reviewer-readonly | - |
| 30 | socrates | The philosopher who questions everything. | reviewer-readonly | daimon |
| 31 | themis | Titaness of divine law. | reviewer-readonly | - |
| 32 | zeus | Orchestrator: resolves the workflow, plans with a TODO list, delegates to specialists, verifies their claims, draft-first for outbound. | orchestrator | aegis, aletheia, apelles, apollo, argus, aristarchus, athena, atlas, calliope, cassandra, channel-crew-agent, chiron, clio, daedalus, daimon, echo, galileo, hephaestus, hermes, hestia, hoplite, iris, mr-reviewer, orpheus, pistis, prometheus, proteus, ptolemy, sappho, socrates, themis |
