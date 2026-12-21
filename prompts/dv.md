---
date: 2026-03-20
type: kiro-prompt
acronym: DV
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# Deployment Validation (DV)

**Aliases**: validate deployment, check deployment, verify AWS, deployment audit

**Trigger**: `@dv` or say any alias above.

Use after deploying to AWS to verify everything is correct and safe.

```
Do a deep dive of {project}'s AWS deployment:
- List all deployed CloudFormation stacks and their status
- Check all Lambda functions: runtime, memory, concurrency limits, last invoked
- Verify S3 buckets are private (PublicAccessBlock on all)
- Check SNS subscriptions: NO Lambda subscriptions to alert topics
- Check EventBridge rules: NO scheduled monitors for persistent conditions
- Verify CloudWatch log groups have retention policies set
- Check IAM roles: least privilege, no wildcard actions
- Review recent CloudWatch logs for errors or warnings
- Verify all resources have 7 mandatory tags
- Check current month cost for this project's resources
- Confirm no recursive Lambda patterns (RecursiveInvocationsDropped = 0)
Report: Safe / Needs Attention / Critical, with specific findings.
```

---
