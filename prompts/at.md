---
date: 2026-04-30
type: kiro-prompt
acronym: AT
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# AT: Run ATX Transformation

**Aliases**: run transform, atx run, run atx, transform code, code transformation

**Trigger**: `@at` or say any alias above.

Run an AWS Transform Custom transformation on one or more repositories. Best used with proteus agent.

## Single Repo Workflow

```
1. ACTIVATE: conda activate atx-transform
2. VERIFY: aws sts get-caller-identity (refresh with your credential helper if expired)
3. DISCOVER TDs: atx custom def list --json (if user hasn't specified one)
4. COPY: create working copy of the repo (never transform the original)
5. CONFIG: create config.json with additionalPlanContext and buildCommand
6. EXECUTE via background runner:

   SESSION_DIR=~/.aws/atx/custom/atx-agent-session
   mkdir -p "$SESSION_DIR"
   # Clean stale session files
   find "$SESSION_DIR" -maxdepth 1 -type f \( -name "*.sh" -o -name "*.log" -o -name "*.pid" -o -name "*.exit" \) -delete 2>/dev/null

   cat > "$SESSION_DIR/run.sh" << 'RUNNER'
   #!/bin/bash
   atx custom def exec -n "{TD}" -p "{working_copy}" -x -t -d --limit {minutes} --configuration "file://config.json"
   echo $? > ~/.aws/atx/custom/atx-agent-session/transform.exit
   RUNNER
   chmod +x "$SESSION_DIR/run.sh"
   nohup "$SESSION_DIR/run.sh" > "$SESSION_DIR/transform.log" 2>&1 &
   echo $! > "$SESSION_DIR/transform.pid"

7. MONITOR (poll every 60s):
   a. Check process: kill -0 $(cat "$SESSION_DIR/transform.pid") 2>/dev/null
   b. Extract conversation log path: grep "Conversation log:" "$SESSION_DIR/transform.log"
   c. Tail conversation log: relay progress to user (filter out "Thinking" lines)
   d. List artifacts dir and open new files with: kiro -r <filepath>
   e. If plan.json appears, immediately tell user: "Open Source Control (Ctrl+Shift+G) to watch changes in real time"
   f. Completion = process exit ONLY (kill -0 returns non-zero)
   g. Read exit code: cat "$SESSION_DIR/transform.exit" (0=success, 1=error, 2=budget-limit)

8. RESULTS:
   - Exit 0: parse plan.json, ATXDocumentation/, atx-result-staging branch
   - Exit 2: suggest resume with higher --limit: `atx resume -t --limit {total_higher_than_consumed}`
   - Present summary to user

9. CLEANUP: find "$SESSION_DIR" -maxdepth 1 -type f \( -name "*.sh" -o -name "*.log" -o -name "*.pid" -o -name "*.exit" \) -delete
```

## Multi-Repo Parallel Workflow

Use when transforming 2+ repos (e.g., workshop scenarios, portfolio upgrades).

```
1-5. Same as single repo (activate, verify, discover, copy, config): do ONCE, not per repo.

6. EXECUTE each repo via independent runner (max 3 concurrent):

   SESSION_DIR=~/.aws/atx/custom/atx-agent-session
   mkdir -p "$SESSION_DIR"
   # Clean stale session files
   find "$SESSION_DIR" -maxdepth 1 -type f \( -name "*.sh" -o -name "*.log" -o -name "*.pid" -o -name "*.exit" \) -delete 2>/dev/null

   For each repo, create a runner:
   cat > "$SESSION_DIR/run-{repo-name}.sh" << 'RUNNER'
   #!/bin/bash
   atx custom def exec -n "{TD}" -p "{working_copy}" -x -t -d --limit {minutes} --configuration "file://config.json"
   echo $? > ~/.aws/atx/custom/atx-agent-session/{repo-name}.exit
   RUNNER
   chmod +x "$SESSION_DIR/run-{repo-name}.sh"
   nohup "$SESSION_DIR/run-{repo-name}.sh" > "$SESSION_DIR/{repo-name}.log" 2>&1 &
   echo $! > "$SESSION_DIR/{repo-name}.pid"

   Launch repos in rapid succession (max 3 at a time). If >3 repos, wait for a batch to finish before starting the next. Max 9 repos local (recommend remote mode for more).

7. MONITOR all repos (poll every 60s):
   - Check each PID: kill -0 $(cat "$SESSION_DIR/{repo-name}.pid")
   - Extract each conversation log: grep "Conversation log:" "$SESSION_DIR/{repo-name}.log"
   - Tail each log, relay progress
   - Report table:
     [1/N] repo-name    TD-name    RUNNING/DONE
     [2/N] repo-name    TD-name    RUNNING/DONE
   - Continue polling without waiting for user input

8. RESULTS: collect per-repo success/failure, then generate synthesis (see @as)

9. CLEANUP: same as single repo
```

## Key Rules

- **Background execution**: Always use nohup runner, never run ATX in foreground
- **Completion detection**: Process exit only (kill -0). Never trust log messages like "TRANSFORMATION COMPLETE"
- **Stale .exit files**: Always clean session dir before starting. Use kill -0 as primary check.
- **Conversation log**: Extract from process log (grep "Conversation log:"), not from ls -t
- **Budget limit (exit 2)**: Not an error. Resume with `atx resume -t --limit {higher_total}`
- **--limit is CUMULATIVE**: The limit is total budget, not additional. If 120 min used, set --limit 200 (not 60).
- **Config limit**: `additionalPlanContext` has a hard 4096-character limit. Keep concise.
- **Resume doesn't re-read config**: Config changes require a NEW conversation (`atx custom def exec`), not resume.

## Remote Mode (10+ repos: Kiro Power)

For 10+ repos or when the user says "remote", "cloud", "at scale", recommend
the **Transform Custom Kiro Power** remote mode instead of local execution.

Signals to recommend remote:
- 10+ repos without mode preference → recommend remote
- User explicitly says "remote" / "batch" / "at scale" → remote
- User needs runtimes not available locally → remote (pre-built image has Java 8-25, Python 3.8-3.14, Node 16-24)

Remote mode uses AWS Batch/Fargate (up to 128 concurrent jobs). Infrastructure
auto-deploys with user consent. Check status:
```bash
aws cloudformation describe-stacks --stack-name AtxInfrastructureStack \
  --query 'Stacks[0].StackStatus' --output text || echo "NOT_DEPLOYED"
```

For remote execution details, see the Kiro Power reference docs at:
`~/.kiro/extensions/amazonwebservices.aws-transform-plugin-*/resources/atx-transform/references/remote-execution.md`

## Repo Analysis Signals

When inspecting repos to match TDs, check these config files:

| Signal | Files to Check | Likely TD |
|--------|---------------|-----------|
| Python version | `.python-version`, `pyproject.toml`, `setup.cfg` | python-version-upgrade |
| Java version | `pom.xml` (`<java.version>`), `build.gradle`, `.java-version` | java-version-upgrade |
| Node.js version | `package.json` (`engines.node`), `.nvmrc`, `.node-version` | nodejs-version-upgrade |
| boto2 imports | `import boto` (NOT boto3) | python-boto2-to-boto3 |
| Java SDK v1 | `com.amazonaws` imports, `aws-java-sdk` in pom.xml | java-aws-sdk-v1-to-v2 |
| Node SDK v2 | `"aws-sdk"` in package.json (NOT `@aws-sdk`) | nodejs-aws-sdk-v2-to-v3 |
| x86 Java | `x86_64`/`amd64` in Dockerfiles | java-x86-to-graviton |

Cross-reference detected signals against TDs from `atx custom def list --json`.

---
