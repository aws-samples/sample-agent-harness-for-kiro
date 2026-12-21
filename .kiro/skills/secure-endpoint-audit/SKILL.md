---
name: secure-endpoint-audit
description: 'Design endpoints secure-by-default and audit the account for unauthenticated public exposure. Use when: ''SEA'', ''secure endpoint audit'', ''security endpoint sweep'', ''are any of my APIs public'', ''check for open endpoints'', ''audit public exposure'', before shipping ANY API Gateway / Lambda URL / public-facing resource, or when a GuardDuty or security-scanner unauthenticated-endpoint finding lands. Engine: utils/secure_endpoint_audit.py (multi-region, read-only, exit 2 on OPEN). Design protocols: knowledgebases/secure-endpoint-protocols.md.'
metadata:
  agent: zeus
  pipeline: zeus (orchestrates; human approves any decommission/force change)
  pii: none
  license: MIT
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# SEA: Secure-Endpoint Audit & Design

Two jobs: (1) **design** endpoints so they are authenticated-by-default, and (2) **audit** the AWS
account across all regions for anything unauthenticated and public. Why: demo and proof-of-concept endpoints are the ones most likely to go live without auth, so the audit proves denial, not success.

> Guiding invariant: **auth is a release gate, it lives at the gateway, and you verify denial, not
> success: before shipping.** An API key is not auth; app-code token checks are not a gateway control.

## When to use
- Before shipping ANY API Gateway, Lambda function URL, ALB, or public-facing resource.
- When an external scanner (e.g. GuardDuty, Security Hub, or your security team's scan) flags an unauthenticated endpoint.
- Periodically / in CI as a drift check (the engine exits 2 if any OPEN surface exists).
- Design-time counterpart: threat model the endpoint first with **THM** (`.kiro/skills/threat-modeling/SKILL.md`,
  `thm`); SEA then checks the live account. Map of all checks: `brain/knowledgebases/safety/security-review-map.md`.
- "are any of my APIs public", "check for open endpoints", "audit public exposure".
- You confirm an unauthenticated or public endpoint during unrelated work. Raise it to the user at once as a separate security finding (owner ours or not, exposure, recommended action) and file ours as a backlog item, never only a line in a plan.

## Part 1: AUDIT (the recurring sweep)

```bash
# all enabled regions, human-readable table (read-only, never mutates)
python3 utils/secure_endpoint_audit.py

# scope to regions, or machine-readable, or live-probe the OPEN API GW endpoints
python3 utils/secure_endpoint_audit.py --regions us-east-1 eu-central-1
python3 utils/secure_endpoint_audit.py --json
python3 utils/secure_endpoint_audit.py --probe
```

Surfaces checked every region: API Gateway REST (v1) methods, HTTP/WS (v2) routes, Lambda function
URLs, security groups (0.0.0.0/0 on 22/3389/3306/5432/6379/27017), public RDS, internet-facing
ELB/ALB; plus global S3 public buckets. Each row is `OPEN` / `BY-DESIGN` / `REVIEW`.

**Exit codes:** `0` = no OPEN surfaces, `2` = at least one OPEN (use to gate CI/pre-ship).

**BY-DESIGN allowlist:** genuine public endpoints (login/auth) and verified exceptions (auth enforced
elsewhere) are listed in `BY_DESIGN`/`ALLOWLIST_HINT` in the engine, each WITH a reason. Review that
list at audit time: a waiver without a reason is a finding, not an exception.

## Part 2: DESIGN (secure-by-default checklist)

Run this BEFORE writing the endpoint:

1. **Classify the caller** → pick the mechanism:
   - AWS service-to-service → `AWS_IAM` (SigV4).
   - Employee in a browser → SSO (never hand-roll OIDC).
   - Other human (mobile/3rd-party/customer) → a managed identity provider (e.g. an Amazon Cognito user pool).
   - Custom token / bearer → Lambda authorizer (REQUEST/TOKEN).
   - Only genuinely anonymous public content stays unauthenticated, and say so explicitly.
2. **Default-authorizer pattern**: set auth on the API construct so every method inherits it:
   - CDK Python: `RestApi(..., default_method_options=MethodOptions(authorization_type=AuthorizationType.IAM))`
   - CDK Java: `.defaultMethodOptions(MethodOptions.builder().authorizationType(AuthorizationType.IAM).build())`
   - CFN HTTP API: `AWS::ApiGatewayV2::Authorizer` (REQUEST) + every route `AuthorizationType: CUSTOM`.
   - CORS `OPTIONS` stays `NONE` automatically: correct, do not gate preflight.
3. **Never**: rely on `api_key_required` as auth; put the only auth check in app code; leave a method
   `authorizationType: NONE` on a restricted API; expose a datastore to the internet; ship a `0.0.0.0/0`
   ingress on a DB/SSH/RDP port; leave S3 Block Public Access off.
4. **Verify denial, not success**: deploy origin empty → attach gate → fetch anonymously → REQUIRE an
   identifiable 401/403 → only then add content. An anonymous 200 on restricted content = stop + fix.
5. **Re-run the audit** (Part 1) after deploy; it must report your API BY-DESIGN or absent, never OPEN.

## Remediation playbook (when the audit finds OPEN)
1. **Stop the bleed first**: decommission or gate the live resource (destructive deletes need explicit
   human go; capture pre-delete inventory to `tmp/`).
2. **Fix local source** so a redeploy is secure-by-default (the design checklist above).
3. **Validate** across ALL regions (not just where you found it) + re-run the audit to OPEN=0.
4. **Record**: brain note for anything with blast radius; feed systemic lessons back here.

## Related
- Your organisation's own security defaults, if it publishes any
- Engine: `utils/secure_endpoint_audit.py`
