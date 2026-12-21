---
date: 2026-11-10
type: moc
pii: none
tags:
  - type/moc
  - topic/threat-modeling
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Threat modeling MOC (public sources only)

Map of content for threat modeling in the harness. Everything here comes from public sources.

## Notes in this kit
- [[aws-approach-to-threat-modeling]]: paraphrase of the public AWS Security blog post (four steps, eleven tips)
- [[owasp-genai-top-10s]]: OWASP Top 10 for LLM Applications 2025 and Top 10 for Agentic Applications 2026, with a crosswalk
- [[security-review-map]]: which security check runs at which lifecycle stage
- [[licensing-by-channel]]: pick the licence and headers per distribution channel

## Method
- Shostack's four questions: What are we working on? What can go wrong? What are we going to do
  about it? Did we do a good job?
- STRIDE per element: Spoofing, Tampering, Repudiation, Information disclosure, Denial of service,
  Elevation of privilege.
- For agents, add the OWASP agentic risks (goal hijack, tool misuse, memory poisoning, cascading
  failures) to every model.

## Public tools
- awslabs threat-modeling MCP server: https://github.com/awslabs/threat-modeling-mcp-server
- Threat Composer: https://github.com/awslabs/threat-composer
- OWASP Threat Modeling Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html
- OWASP GenAI Security Project: https://genai.owasp.org/
- AWS Well-Architected Security pillar: https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html
