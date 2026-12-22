---
type: reference
pii: none
tags:
  - type/reference
  - topic/licensing
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Third-party content

The pack is MIT-0. Most of it is our own work, written for this kit or ported from the author's
own earlier system and sanitised. Three things are not ours alone, and each is named here:

- `CONTRIBUTING.md` and `CODE_OF_CONDUCT.md` are the standard AWS open-source template files, the
  same text as in every aws-samples repository (row 3 of the first table).
- The OWASP item ids (for example `LLM01`, `ASI03`) are referenced. The lists are licensed
  CC BY-SA 4.0 by the OWASP Foundation, and this pack does not reproduce their text.
- The Well-Architected question index quotes question titles from the AWS Well-Architected
  Framework (row 5 of the first table).

We ship no other third-party text or code, so the pack needs no further licence notices. Other
work appears in three ways, each listed below: as a link (you install it from upstream), as an idea
we credit and wrote up in our own words and code, or as item ids or titles with a link (OWASP,
Well-Architected). `PROVENANCE.yaml` is the machine-readable copy with one row for every item in
this file, and its `policy: no-review` makes the build fail if anything vendored or adapted is
added.

Licences in the tables were read from each project's GitHub licence record on 2026-11-11 and
rechecked on 2026-12-01. Where an AI assistant read an upstream project while writing our version,
that project is listed here even when no text or code was copied.

## Named, quoted or summarised (ids, titles, own-words summaries, templates)

| # | Path | Source | Licence | Notes |
|---|------|--------|---------|-------|
| 1 | `.kiro/skills/threat-modeling/references/agentic-catalog.md` | OWASP Top 10 for LLM Applications (https://genai.owasp.org/llm-top-10/) and OWASP Top 10 for Agentic Applications (https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/), OWASP GenAI Security Project | CC BY-SA 4.0 (source lists, https://creativecommons.org/licenses/by-sa/4.0/) | Ids referenced, with attribution and links. Their risk names and descriptions are not reproduced. The one-line meanings are our own wording. Check the ids against the current official edition |
| 2 | `brain/knowledgebases/safety/owasp-genai-top-10s.md` | OWASP Top 10 for LLM Applications and for Agentic Applications, OWASP GenAI Security Project, https://genai.owasp.org | CC BY-SA 4.0 (source lists) | Ids referenced, with one-line meanings in our own words and our own crosswalk; their text is not reproduced; attributed and linked |
| 3 | `brain/knowledgebases/reference/well-architected/` | AWS Well-Architected Framework, https://docs.aws.amazon.com/wellarchitected/latest/framework/ | AWS site terms | Question titles quoted from the AWS Well-Architected Framework (Amazon Web Services, Inc.), descriptions in our own words; each question links to its live page when that page covers the same subject, else to the pillar page. 45 of the 57 titles were compared with archived public pages and match word for word. No best-practice text copied |
| 4 | `brain/knowledgebases/safety/aws-approach-to-threat-modeling.md` | AWS Security Blog, "How to approach threat modeling", https://aws.amazon.com/blogs/security/how-to-approach-threat-modeling/ | AWS site terms | Summary in our own words, source in the note's frontmatter |
| 5 | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` | The standard AWS open-source template files used by every aws-samples repository, https://github.com/aws-samples | MIT-0 (the repository licence) | Same text as the other aws-samples repositories. The security-notification contact in them is the standard AWS one |

## Referenced, not redistributed

| # | Path | Upstream | Licence | Action for users |
|---|------|----------|---------|------------------|
| 1 | `.kiro/skills/obsidian-markdown/README.md` | https://github.com/obsidianmd/obsidian-skills | MIT | Install the skill from upstream. This pack ships only a pointer |
| 2 | `.kiro/skills/defuddle/README.md` | Defuddle CLI, https://github.com/kepano/defuddle | MIT (the CLI) | The skill text the author used had no licence header, so it is not shipped. Install the CLI and write your own short skill |
| 3 | `mcp/placeholder-map.md` | ASH, https://github.com/awslabs/automated-security-helper | Apache-2.0 | Installed by you as an MCP server. Nothing is vendored |
| 4 | `brain/knowledgebases/safety/threat-modeling-moc.md` | Threat Composer, https://github.com/awslabs/threat-composer | Apache-2.0 | Link only |
| 5 | `brain/knowledgebases/reference/aidlc-input-templates.md` | https://github.com/awslabs/aidlc-workflows | MIT-0 | Link only. Use the upstream repo at a pinned version |
| 6 | `brain/knowledgebases/harness/okf-knowledge-format.md` | https://github.com/GoogleCloudPlatform/open-knowledge-format | Apache-2.0 | Link only |
| 7 | `brain/knowledgebases/research/` (research notes) | open_deep_research (https://github.com/langchain-ai/open_deep_research) and local-deep-researcher (https://github.com/langchain-ai/local-deep-researcher) by langchain-ai, deep-research by dzhng (https://github.com/dzhng/deep-research), gpt-researcher by assafelovic (https://github.com/assafelovic/gpt-researcher) | MIT, MIT, MIT, Apache-2.0 | Named as prior art. No code or text copied |
| 8 | `.kiro/agents/SCHEMA-SOURCES.md` | https://github.com/aws-samples/sample-kiro-cli-multiagent-development | MIT-0 | Cited as a format reference |
| 9 | `README.md` | Kiro Crew, https://github.com/kirodotdev/KiroCrew | Apache-2.0 | Link only |
| 10 | `.kiro/skills/narrative-writing/SKILL.md` | The guidance is written in our own words and draws on public sources: the PR/FAQ structure and narrative tips from Colin Bryar and Bill Carr's *Working Backwards* (2021) and workingbackwards.com, the five customer questions from AWS's public re:Invent 2019 Working Backwards session, Jeff Bezos's 2017 shareholder letter, the Federal Plain Language Guidelines (plainlanguage.gov), Strunk's *The Elements of Style*, Orwell's "Politics and the English Language", the Google and Microsoft writing style guides, "Design Docs at Google", W3C WCAG 2.1 and the Financial Times Visual Vocabulary. No text from these sources is reproduced beyond short phrases. `.kiro/skills/storytelling/SKILL.md` credits the Pyramid Principle (Barbara Minto) by name | n/a (no text copied) | Original wording. Sources listed in the skill metadata |
| 11 | `.kiro/skills/code-review/references/rubric.md` | Cites public papers and guides (CWE, OWASP ASVS, Google engineering practices, Conventional Comments, https://conventionalcomments.org, academic studies) | n/a (citations only) | Read the cited sources for their terms |
| 12 | `adapters/opencode/` | OpenCode, https://github.com/anomalyco/opencode (https://opencode.ai) | see https://github.com/anomalyco/opencode/blob/dev/LICENSE | Installed from upstream; this kit ships none of its code. You install OpenCode yourself. The adapter is our own code written against OpenCode's documented plugin hooks (1.x `tool.execute.before`, 2.x `ctx.tool.hook("execute.before")`) and config files; no OpenCode code is copied |
| 13 | `.kiro/skills/threat-modeling/reference/README.md` | awslabs threat-modeling MCP server, https://github.com/awslabs/threat-modeling-mcp-server (phase guides and prompt, commit 13e7135ec86f5293f522a2202f6282d3e3e92500) | Apache-2.0 | Not redistributed since 2026-12-01. `thm guide <N>` prints the link at the pinned commit; copy the files yourself if you want them local, with LICENSE and NOTICE |
| 14 | `.kiro/skills/humanizer/README.md` | humanizer skill by Siqi Chen, https://github.com/blader/humanizer | MIT | Not redistributed: install it from upstream and keep its LICENSE. Since 2026-12-01 the sappho prompt contains no humanizer text: its rubric is our own, grouped by the public Wikipedia guide below; its method follows the humanizer's as an idea (Ideas row 13) |
| 15 | `adapters/opencode/` | LiteLLM, https://github.com/BerriAI/litellm | see https://github.com/BerriAI/litellm/blob/main/LICENSE | Installed from upstream; this kit ships none of its code. You install it yourself (`uv tool install 'litellm[proxy]==1.114.0' --with 'a2a-sdk==1.4.1'`). `litellm.example.yaml` is our own config written to LiteLLM's documented format |
| 16 | `adapters/opencode/install_opencode.py` | AI SDK provider `@ai-sdk/openai-compatible`, https://github.com/vercel/ai | Apache-2.0 | Named in the generated `opencode.json`; OpenCode fetches it. Not vendored |
| 17 | `scripts/remote_tmux.sh`, `utils/fleet.py` | tmux, https://github.com/tmux/tmux | ISC | Not redistributed. You install tmux from your package manager; the kit calls it with list-form arguments and ships none of its code |
| 18 | `tests/` | pytest, https://github.com/pytest-dev/pytest; PyYAML, https://github.com/yaml/pyyaml; pytest-timeout (optional, `scripts/run-tests.sh`), https://github.com/pytest-dev/pytest-timeout | MIT | Not redistributed. You install them to run the tests; the kit code itself uses only the Python standard library |
| 19 | `learning/embed.py` | model2vec, https://github.com/MinishLab/model2vec | MIT (the library) | Optional and off by default. No model, weights or dataset ship with the kit; the model you name in `HARNESS_EMBED_MODEL` has its own licence |

## Ideas we build on (no text or code copied)

| # | Idea | Where in this pack | Source | Licence |
|---|------|--------------------|--------|---------|
| 0 | Split machine residue (block) from unfilled placeholders (warn), and skip code fences and quotes. The idea is credited. Until 2026-12-01 the rule tables followed upstream closely; they were rewritten twice, and the current tables were written on 2026-12-21 from a behaviour spec by a builder that saw only the spec (record kept on the author's side, not shipped). No anti-slop code or text is included. Marker strings such as `utm_source=chatgpt.com` are public facts about what those tools emit | `utils/slop_linter.py` | anti-slop by Daniel Agrici, https://github.com/AgriciDaniel/anti-slop (content under its LICENSE-CONTENT) | Apache-2.0 for the code; idea only, nothing included |
| 1 | Instincts: hooks log every tool call, an analyzer turns patterns into small confidence-scored rules that grow on confirmation and decay without it, then promote | `learning/` (including the `confidence_tiers`, `confirm_boost` 0.05 and `decay_per_week` 0.02 defaults in `learning/config.json`) | ECC continuous-learning-v2 skill by affaan-m, https://github.com/affaan-m/ECC, which grew out of homunculus, https://github.com/humanplane/homunculus | MIT (ECC); homunculus has no licence, so only the idea is used and nothing from it ships |
| 2 | Tool-call loop detection thresholds and pre-compaction extraction | `.kiro/steering/core-rules.md` section 5, `prompts/cc.md` | Hermes Agent by Nous Research, https://github.com/NousResearch/hermes-agent | MIT |
| 3 | Catalogue of AI-writing tells | `.kiro/agents/sappho.json`, `brain/knowledgebases/quality/anti-slop-framework.md`, `brain/knowledgebases/quality/anti-slop-matrix.md` | Wikipedia, "Signs of AI writing", https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing | CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). The wording and scales are ours, but the sappho dimensions follow the order and topics of the guide's section headings as an idea in our own words; no text of the guide is reused |
| 4 | Single AI-writing tells are weak evidence | `brain/knowledgebases/quality/anti-slop-framework.md` | A working assumption of ours. An earlier draft cited a study whose page no longer loads; the claim and its numbers were removed on 2026-12-17 | none |
| 5 | Harness engineering: turn each agent mistake into an instruction line or a tool | README, blog | Mitchell Hashimoto, "My AI Adoption Journey", https://mitchellh.com/writing/my-ai-adoption-journey; OpenAI, "Harness engineering", https://openai.com/index/harness-engineering/ | cited |
| 6 | Guides and sensors, the steering loop | README, blog | Birgitta Boeckeler, "Harness engineering for coding agent users", https://martinfowler.com/articles/harness-engineering.html | cited |
| 7 | Reviewer loops (evaluator-optimizer, self-refine, LLM-as-judge) | `.kiro/skills/polish-loop/`, reviewer agents | Anthropic, "Building effective agents", https://www.anthropic.com/research/building-effective-agents; Madaan et al., Self-Refine, https://arxiv.org/abs/2303.17651; Zheng et al., LLM-as-a-judge, https://arxiv.org/abs/2306.05685 | cited |
| 8 | Skill file rules in the prompt linter (name pattern, description length, "use when" wording), re-implemented as our own lint rules | `utils/prompt_lint.py` | Agent Skills specification, https://agentskills.io (repository https://github.com/agentskills/agentskills) and the Kiro skills page, https://kiro.dev/docs/skills/ | Apache-2.0 (repository LICENSE) |
| 9 | Requirement sentence pattern "WHEN a trigger, THE thing SHALL do one result" | `.kiro/skills/drive-to-done/SKILL.md`, `.kiro/skills/code-review/SKILL.md` | EARS, Mavin et al., "Easy Approach to Requirements Syntax", 17th IEEE International Requirements Engineering Conference, 2009 | cited |
| 10 | Compile notes once into a linked markdown wiki that agents read | `brain/knowledgebases/harness/okf-knowledge-format.md` | Andrej Karpathy's "llm-wiki" gist (April 2026), https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f | cited |
| 11 | The word "slop" for unwanted AI-generated content | `brain/knowledgebases/quality/anti-slop-framework.md` | Simon Willison, "Slop is the new name for unwanted AI-generated content", https://simonwillison.net/2024/May/8/slop/ | cited |
| 12 | Project pruning step named after the PARA method | `workflows/weekly-planning.md` | PARA (Projects, Areas, Resources, Archives), Forte Labs, https://fortelabs.com | cited; method name is Forte Labs' |
| 13 | The humanizer's method: tell categories in its pattern names and order, and the read, rewrite, compare procedure | `.kiro/agents/sappho.json` | humanizer skill by Siqi Chen, https://github.com/blader/humanizer | MIT; idea only, our own words, no humanizer text is included |
| 14 | Shostack's four questions for a threat model | `.kiro/skills/threat-modeling/SKILL.md` | Adam Shostack, *Threat Modeling: Designing for Security* (2014), https://shostack.org/resources/threat-modeling | cited |
| 15 | Threat statement grammar (a source, prerequisites, an action, an impact) | `.kiro/skills/threat-modeling/SKILL.md` | Threat Composer, https://github.com/awslabs/threat-composer | Apache-2.0; idea only, our own words |
