---
date: 2026-04-30
type: kiro-prompt
acronym: AS
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# AS: ATX Status Check

**Aliases**: atx status, transform status, check atx, atx progress

**Trigger**: `@as` or say any alias above.

Check ATX transformation status and generate results synthesis. Best used with proteus agent.

## Single Conversation Status

```
1. Check active session first:
   SESSION_DIR=~/.aws/atx/custom/atx-agent-session
   if [ -f "$SESSION_DIR/transform.pid" ]; then
     kill -0 $(cat "$SESSION_DIR/transform.pid") 2>/dev/null && echo "RUNNING" || echo "DONE"
     cat "$SESSION_DIR/transform.exit" 2>/dev/null
     grep "Conversation log:" "$SESSION_DIR/transform.log" 2>/dev/null
   fi

2. LIST recent conversations: ls -lt ~/.aws/atx/custom/ | head -10
3. For the target conversation:
   - Read metadata: cat ~/.aws/atx/custom/{conv_id}/metadata.json
   - Check plan: cat ~/.aws/atx/custom/{conv_id}/artifacts/plan.json | python3 -m json.tool
   - Tail log: tail -50 ~/.aws/atx/custom/{conv_id}/logs/*conversation.log
4. REPORT: conversation ID, TD used, status (running/complete/budget-limited), agent minutes used
5. If budget-limited: suggest resume with `atx resume -t --limit {total_higher_than_consumed}` (--limit is CUMULATIVE, not additional)
```

## Multi-Repo Status

```
Check all active runners:
SESSION_DIR=~/.aws/atx/custom/atx-agent-session
for pid_file in "$SESSION_DIR"/*.pid; do
  name=$(basename "$pid_file" .pid)
  if kill -0 $(cat "$pid_file") 2>/dev/null; then status="RUNNING"; else status="DONE (exit $(cat "$SESSION_DIR/$name.exit" 2>/dev/null))"; fi
  echo "$name: $status"
done
```

## Results Synthesis

After transformations complete (single or multi-repo), generate a summary:

```
SUMMARY_DIR=~/.aws/atx/custom/atx-agent-session/transformation-summaries
SESSION_TS=$(date +%Y%m%d-%H%M%S)
mkdir -p "$SUMMARY_DIR"

Write to: $SUMMARY_DIR/transformation-summary-$SESSION_TS.md

Template:
# ATX Transformation Summary
> Completed: {timestamp}
> Repositories: {total} | Succeeded: {count} | Failed: {count}

## Results
| # | Project | TD | Status | Agent Min | Notes |
|---|---------|-----|--------|-----------|-------|
| 1 | {name} | {td} | Succeeded/Failed | {min} | {brief note} |

## Failed Transformations
### {project-name}
- **TD**: {td-name}
- **Error**: {one-line error summary}
- **Suggested Fix**: {recommendation}

## Next Steps
1. Review changes in Source Control panel (each repo)
2. Run tests and validate builds
3. Apply early warning checkpoint methodology if quality concerns
```

Present to user: "{succeeded}/{total} succeeded. Summary: {path}"

## Remote Job Status (Kiro Power)

For transformations running in remote mode (AWS Batch/Fargate), check status via Lambda:

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=${AWS_REGION:-us-east-1}

# List active jobs
aws lambda invoke --function-name atx-list-jobs \
  --payload '{"status":"RUNNING"}' --cli-binary-format raw-in-base64-out \
  /tmp/atx-jobs.json --region "$REGION" && cat /tmp/atx-jobs.json | python3 -m json.tool

# Check specific job
aws lambda invoke --function-name atx-get-job-status \
  --payload '{"jobName":"<job-name>"}' --cli-binary-format raw-in-base64-out \
  /tmp/atx-status.json --region "$REGION" && cat /tmp/atx-status.json | python3 -m json.tool
```

Remote results location:
```
s3://atx-custom-output-{account-id}/transformations/{job-name}/{conversation-id}/
  code.zip: transformed source code
  logs.zip: ATX conversation logs
```

CloudWatch dashboard: `ATX-Transform-CLI-Dashboard`

---
