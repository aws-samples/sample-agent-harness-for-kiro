---
date: 2026-09-03
type: reference
source: split from .kiro/steering/core-rules.md
tags:
  - type/reference
  - scope/coding
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Coding & Development Reference

Detailed how-to and examples split out of `rules.md` to keep steering lean.
The imperative rules remain resident in steering `rules.md`; this document
holds the reference detail. Load on demand via the `coding-reference` skill.

## Python Environment Management
- **ALWAYS use Python 3.12+** for all project operations
- **Each project MUST have its own conda environment**: `{project-prefix}`
- **Dependency hierarchy**: `pyproject.toml` → `requirements.txt` → `environment.yml`
- **Setup details**: See Local Architecture

## AWS Credential Refresh: Code Patterns

### Credential Refresh Pattern
```bash
# Refresh using your credential helper
<your-credential-helper> --profile default

# Verify credentials are working
aws sts get-caller-identity
```

### When to Refresh
- **Before any AWS operation** if credentials are expired
- **When AWS CLI returns credential errors** (ExpiredToken, InvalidClientTokenId)
- **Proactively** if credentials are within 15 minutes of expiration
- **After extended idle periods** (>1 hour without AWS operations)

### Error Handling Pattern (credentials)
```python
import subprocess
import boto3
from botocore.exceptions import ClientError

def ensure_aws_credentials():
    """Ensure AWS credentials are valid, refresh if needed."""
    try:
        # Test credentials
        sts = boto3.client('sts')
        sts.get_caller_identity()
        return True
    except ClientError as e:
        if e.response['Error']['Code'] in ['ExpiredToken', 'InvalidClientTokenId']:
            # Refresh credentials using your credential helper
            result = subprocess.run(
                '<your-credential-helper> --profile default',
                shell=True, capture_output=True, text=True
            )
            return result.returncode == 0
        raise
```

### Agent Behavior
- **Detect credential errors automatically** and refresh without prompting
- **Log credential refresh operations** for audit trail
- **Retry failed AWS operations** after successful credential refresh
- **Never block on credential issues** - refresh and continue

## Python Standards
- Follow **PEP 8** style guidelines
- **Prefer object-oriented design** - use classes for data structures
- Use **type hints** for all function parameters and returns
- Include **comprehensive docstrings** for all functions and classes
- Handle **exceptions gracefully** with specific exception types
- Use **logging** instead of print statements
- **No mocking or fake implementations** - only complete solutions

## Python Project Structure
- **Every directory with Python code MUST have `__init__.py`**
- **Group related classes in modules** - one primary class per file when possible
- **Use packages for logical organization** - models/, services/, utils/
- **Import classes, not modules** - `from models.user import User`
- **Max 10 files per directory** - create subdirectories when exceeded
- **Max 200 lines per file** - refactor into classes/modules when exceeded

## Error Handling Pattern (general)
```python
import logging
logger = logging.getLogger(__name__)

def example_function(param: str) -> Optional[str]:
    try:
        # Main logic here
        return result
    except SpecificException as e:
        logger.error(f"Specific error in {__name__}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in {__name__}: {e}")
        raise
```

## Logging Standards
- **All logs** must be written to `logs/` folder in project root
- Use structured logging with timestamps and log levels
- **AWS resources** must log to CloudWatch with project tags

## Background / Daemon Process Launch (graduated instinct, conf 1.0)
When you need to launch a long-lived background/daemon process that must survive the
launching shell/session, do NOT background with `&` or a bare `Popen` (it dies with the
parent or leaks file descriptors). Write a small Python launcher and detach properly:
```python
import subprocess
log = open("logs/<proc>.log", "ab")
subprocess.Popen(
    ["<cmd>", "<args>"],
    start_new_session=True,          # detach from the controlling terminal (own session)
    stdout=log, stderr=log,          # redirect to a logfile, never inherit the tty
    stdin=subprocess.DEVNULL,        # no stdin: a daemon must not block on input
)
```
Invoke the launcher itself with `python3 /path/to/launcher.py`. `start_new_session=True`
is the key: it puts the child in its own session so a parent exit / terminal close does not
SIGHUP it. (Learned pattern: repeated daemon-launch failures from `&`/naive Popen.)

## Architecture Diagrams
- **Use Mermaid diagrams** for all architecture documentation
- **Format**: ```mermaid in markdown code blocks
- **Types**: flowchart, sequence, class, deployment diagrams as appropriate

## AWS Resource Standards
- **All AWS resources** must be prefixed with project name
- **All resources** must be tagged with project prefix
- Use consistent naming: `{project-prefix}-{resource-type}-{environment}`

### Required Tags
```json
{
    "Project": "{project-prefix}",
    "Environment": "dev|staging|prod",
    "CostCenter": "engineering",
    "Owner": "{your-identifier}",
    "Application": "{project-prefix}",
    "ManagedBy": "CloudFormation|Boto3",
    "CreatedBy": "kiro-deployment"
}
```

### Lifecycle Tags (Optional but Recommended)
```json
{
    "TTL": "YYYY-MM-DD",
    "Schedule": "weekdays-9to5|weekends-off",
    "Purpose": "experiment|development|production"
}
```
- **TTL**: Auto-termination date for temporary resources
- **Schedule**: Start/stop schedule for dev/test resources
- **Purpose**: Cost attribution and lifecycle management

## AWS Resource Tagging (7 mandatory tags)
- Project, Environment, CostCenter, Owner, Application, ManagedBy, CreatedBy
- **Implementation**: `from common.common_tagging import get_project_tags`

## AWS Runaway Prevention: Validation & Reference

> The **Mandatory Rules** for runaway prevention remain resident in steering
> `rules.md`. This section holds the validation commands, checklists, and
> why each check matters.

### Pre-Deployment Validation

Run before deploying ANY AWS automation:
```bash
# Must return empty/zero
aws events list-rules --query 'Rules[?contains(Name,`monitor`)||contains(Name,`cost`)]'
aws sns list-subscriptions --query 'Subscriptions[?Protocol==`lambda`]' 
aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name RecursiveInvocationsDropped --start-time $(date -u -d '1 day ago' +%Y-%m-%dT%H:%M:%S) --end-time $(date -u +%Y-%m-%dT%H:%M:%S) --period 3600 --statistics Sum
```

### Code Review Checklist (AWS Automation)

- [ ] No EventBridge schedules for monitoring persistent conditions
- [ ] Every `create_*` has `delete_*` in success/failure/timeout paths
- [ ] Resource IDs/ARNs stored for cleanup
- [ ] Lambda concurrency limits set
- [ ] No Lambda subscriptions to SNS topics it publishes to
- [ ] No SNS publish in exception handlers
- [ ] No global state in Lambda functions

### Testing Requirements (AWS Automation)

- **Integration**: Resource deleted on success, failure, timeout
- **Load**: No resource accumulation under sustained load
- **Validation**: RecursiveInvocationsDropped = 0 after test

### Why These Checks Matter

- **EventBridge Scheduler**: pairing every create with a delete keeps schedules from accumulating (unpaired creates accumulate without limit and cost money)
- **Alerting**: state-transition alarms send one notification, where scheduled polling of a persistent condition repeats it (a flood of emails)
- **Lambda**: keeping functions off the SNS topics they publish to prevents recursion (a subscription loop can run thousands of invocations in hours)

## Development Workflow

### Project Types
- **Local-only projects**: Analysis, reports, internal tools
- **Cloud-deployed projects**: Production applications deployed to AWS
- **Evolutionary projects**: Start local, evolve to cloud deployment

### Task Construction Standards

#### Task Structure (Mandatory 8-Step Pattern)
Every task must follow this exact structure:
```
**Task X.Y**: [Clear, actionable description]
- [ ] X.Ya: **AUTHENTICATE** - Refresh AWS credentials if needed (for AWS operations)
- [ ] X.Yb: **REVIEW** - Understand requirements and review existing code
- [ ] X.Yc: **IMPLEMENTATION** - Create, update, or modify deliverable
- [ ] X.Yd: **TESTING** - Validate functionality and accuracy
- [ ] X.Ye: **CHECK** - Verify observability (logging), tagging, and deployability
- [ ] X.Yf: **FIX** - Iterate until fully operational (repeat c-e as needed)
- [ ] X.Yg: **COMMIT** - Git commit with standardized message
- [ ] X.Yh: **NOTIFY** - Write completion/acknowledgment notes to Reply-To inboxes
- [ ] X.Yi: **SUMMARY** - Print summary to screen (NEVER write to file)
```
**Note**: X = Phase number (1, 2, 3...), Y = Task within phase (1, 2, 3...)

**Step Details**:
- **AUTHENTICATE**: Check and refresh AWS credentials before AWS operations (skip for local-only tasks)
- **REVIEW**: Understand requirements, review existing code, identify integration points
- **IMPLEMENTATION**: Build the solution (may involve multiple iterations)
- **TESTING**: Unit tests, integration tests, functionality verification
- **CHECK**: Verify logging is comprehensive, AWS resources are tagged, no manual changes required
- **FIX**: Iterate through implementation-testing-check cycle until it works end to end
- **COMMIT**: Commit only files you created/modified for this task
- **NOTIFY**: If the task originated from an inbox item (any project), write a completion note to the Reply-To path specified in the item. Filename: as specified in the item, or `{TRACKING-ID}-COMPLETED.md`. Include: what was built, deviations from spec, how to test. For received items not yet built, write an acknowledgment note. This is MANDATORY and must happen immediately, never deferred.
- **SUMMARY**: Print detailed summary with changes, files, test results, integration notes

#### Task Sizing Guidelines
- **Small Task**: Single file creation/update, <100 lines, <30 minutes
- **Medium Task**: Multiple related files, 100-200 lines, 30-90 minutes  
- **Large Task**: Complex functionality, >200 lines, >90 minutes (consider splitting)
- **Maximum**: No task should exceed 300 lines or 2 hours of work

#### Task Summary Format (Print to Screen)
Use the standard summary format defined in steering rules.md (Summary Standards):
```
## Task X.Y Summary: [Title]
**1. Changes Made** - [Brief description of what was accomplished (files affected, lines changed)]
**2. Files Modified** - [List of all files created/modified/deleted with paths]
**3. Testing Results** - [What was tested and outcomes (pass/fail counts, coverage metrics)]
**4. Integration Notes** - [Dependencies or follow-up items (linked tasks, blocked items)]
**5. Ready for Review** - [Explicit confirmation all subtasks completed (checklist: tests passed, docs updated, no secrets)]
```
**CRITICAL**: Summaries are printed to conversation output only, never written as files.

### Development Execution Modes

#### Task-by-Task Mode (Default)
- Agent completes one task, prints summary, waits for explicit approval
- Use for: Exploratory work, unfamiliar codebases, high-risk changes
- User must approve after each task before proceeding

#### Phase-by-Phase Mode
- Agent completes all tasks in a phase, prints phase summary, waits for approval
- Use for: Well-defined phases with clear boundaries, moderate complexity
- User command: "Complete Phase X autonomously, report when done"
- Agent prints task summaries but continues without waiting within the phase

#### Full Autonomy Mode
- Agent completes all phases end-to-end, prints final summary
- Use for: Well-understood projects, routine implementations, low-risk changes
- User command: "Execute the full plan autonomously, report when complete"
- Agent prints task summaries and phase summaries but continues to completion
- Final comprehensive summary provided at end

**Mode Selection**: User explicitly states desired mode at project start or phase transition

> **Note**: The **Autonomy Boundaries (CRITICAL)** rules. Local vs deployment
> autonomy, the decision matrix, and the Clarification Protocol: remain
> resident in steering `rules.md` because they gate irreversible actions.

### Development Workflow & Quality Gates

#### Quality Gates (Non-Negotiable)
1. **Task approval based on execution mode**: Task-by-Task requires approval after each task; Phase-by-Phase requires approval after each phase; Full Autonomy requires only initial approval
2. **All testing must pass** before commit step
3. **Git diff must be included** in summary for code changes
4. **Integration validation required** for multi-file changes
5. **Documentation must be updated** for any new functionality

### Before Starting Work
1. **Define clear phases** with logical dependencies
2. **Size tasks appropriately** using guidelines above
3. **Identify testing requirements** for each task type
4. **Plan integration points** between tasks
5. **Set up quality gates** and review checkpoints
6. Activate conda environment: `conda activate {project-prefix}`
7. Verify Python version: `python --version` (should be 3.12+)
8. Pull latest changes: `git pull`

### During Development
1. **Follow 8-step pattern religiously** - no exceptions
2. **Always improve/fix existing codebase first**
3. **Search for existing solutions**: `grep -r "similar_function" .`
4. Only add new files if completely new functionality
5. **Refactor when**: >3 similar functions, >200 lines per file, >10 files per directory
6. **Commit frequently** with descriptive messages
7. **Wait for approval** before proceeding to next task
8. **Update documentation** as you go, not at the end
9. Keep secrets in secrets folder
10. Use structured logging

#### Script Creation Guidelines
> The **Script Execution Rule** (never pipe multi-line code to bash/python)
> remains resident in steering rules.md.
- **One-time operations**: Can run directly with bash commands or use scratch/ for testing
- **Reusable operations**: Create in `scripts/` folder with descriptive names
- **Multi-step operations**: Must create in `scripts/` folder with proper error handling
- **Test scripts**: Create in `tests/` folder
- **Script naming**: Use descriptive names like `deploy_lambda.sh`, `sync_s3_buckets.py`
- **Script headers**: Include shebang, description, and usage instructions
- **NEVER write scripts to project root** - use scripts/, tests/, or scratch/ folders

#### When to Create Reusable Scripts
- Operation will be run more than once
- Operation has multiple steps that should be atomic
- Operation requires specific parameters or configuration
- Operation is part of deployment or maintenance workflow
- Operation could benefit other team members or future work

### Development Workflow Patterns

#### Incremental Complexity
- **Build in levels** - Start simple, add features incrementally (basic function → error handling → edge cases → optimization)
- **Test each level** - Verify functionality before adding complexity (bugs are cheapest to find where they were introduced)
- **Live test immediately** - Run code and verify expected outcome after each change
- **Maintain working baseline** - Always have a functional version to fall back to

#### Running Documentation
- **Purpose**: Track what changed and how during development (different from final documentation)
- **Location**: `scratch/running_notes_YYYY-MM-DD.md` or a `docs/` subfolder of your choice
- **Format**: Timestamped entries with what was tried, what worked/failed, why decisions were made
- **Update after**: Each complexity level or significant change
- **Why**: Enables context recovery, helps other agents understand decisions

#### Iterate Until Success
- **Do not accept failure** - Keep refining until it works end to end
- **Cycle**: Implement → Test → Identify issues → Fix → Repeat
- **Reassess approach**: After 5 failed attempts, consider different strategy
- **Why**: Ensures quality, prevents technical debt, builds solutions that hold up

#### Recite Back Understanding
- **Before complex work**: Summarize understanding of requirements and approach
- **Format**: "My understanding: [requirement]. My approach: [plan]. Correct?"
- **When**: Multi-phase projects, unfamiliar domains, high-risk changes
- **Why**: Prevents misalignment and rework, catches requirement gaps early

#### Deep Dive Before Planning
- **Investigate first**: Review existing code, check for existing solutions, identify integration points
- **Tools**: `grep -r "pattern" .`, `git log`, check documentation, test existing functionality
- **Output**: Findings document before implementation plan
- **Why**: Better plans, less replanning, avoids duplication, identifies reusable components

### Before Cloud Deployment
1. Validate CloudFormation templates locally
2. Run deployment validations
3. Verify resource tagging
4. Check cost implications

## Project Setup Guide
**Complete setup instructions**: See Local Architecture

### Quick Setup
1. Create project structure - follow Local Architecture
2. Set up environment: `conda env create -f environment.yml`
3. Add common utilities: `git submodule add git@<git-host>:<group>/<repo>.git common`
4. Initialize git with proper .gitignore (patterns in steering rules.md)

## Testing Standards
- **Test framework**: pytest (the rest of the harness uses it; plain unittest tests also run under pytest)
- **Test orchestration**: test_runner.py with structured results
- **Categories**: Unit, Integration, E2E, Performance, Security  
- **Environment validation**: check_environment.py mandatory
- **Test immediately after each logical change** - run code and verify expected outcome before proceeding
- **Bounded runs**: every suite runs with a per-test timeout and a wall-clock cap (see `bounded-test-runs`)
- **Use common_test_runner.py** for test orchestration: don't build custom test harnesses
- **Use common_deployment_orchestrator.py** for deployment: don't write ad-hoc deploy scripts

### Testing Requirements by Task Type
- **Documentation Updates**: Check for duplication, validate cross-references, test examples
- **Code Creation**: Unit tests, import validation, functionality verification
- **Configuration Changes**: Validation scripts, dependency checks, integration tests
- **Package Updates**: Import resolution, circular dependency checks, export validation
- **AWS Automation**: Resource lifecycle (cleanup on success/failure/timeout), no resource accumulation under load, RecursiveInvocationsDropped = 0

## Code Quality Tools
- **Formatting**: black (100 char line limit), **Linting**: flake8, **Imports**: isort

## Troubleshooting Quick Reference

| Issue | Solution | Reference |
|-------|----------|-----------|
| AWS credentials expired | `<your-credential-helper> --profile default` | steering rules.md (AWS Credential Management) |
| Submodule not initialized | `git submodule init && git submodule update` | local_architecture.md |
| Conda environment missing | `conda env create -f environment.yml` | local_architecture.md |
| Import error from common | Check submodule: `ls -la common/` then `git submodule update --remote common` | local_architecture.md |
| CloudFormation validation fails | `aws cloudformation validate-template --template-body file://template.yaml` | cloud_architecture.md |
| Lambda recursive invocations | Check SNS subscriptions: `aws sns list-subscriptions` | steering rules.md (AWS Runaway Prevention) |
| Deployment rollback needed | `aws cloudformation delete-stack --stack-name {stack-name}` | cloud_architecture.md |
| Git merge conflicts in submodule | `cd common && git checkout main && git pull` then `cd .. && git add common` | local_architecture.md |
| Python version mismatch | `conda activate {project-prefix} && python --version` | steering rules.md (Python Environment Management) |
| Secrets accidentally committed | `git reset HEAD <file>` then add to .gitignore, rotate secrets | steering rules.md (Security Requirements) |

## Web Investigation

For web page investigation, use `common.common_web_toolkit.WebToolkit` via execute_bash:
- `extract_content(url)`: text, links, images, downloads from any page
- `get_console_logs(url)`: JS errors, network failures (needs Selenium)
- `crawl(url, max_depth=2)`: BFS site map with download detection
- `find_downloads(url)`: detect downloadable files (PDF, PPTX, etc.)
- `browse_authenticated(url)`: load page with SSO/Chrome cookies
- `screenshot(url, path)`: full-page screenshot

For simple fetches without Selenium, use `common.common_web_ops.WebClient.fetch()`.
