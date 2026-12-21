---
date: 2026-06-22
type: kiro-prompt
acronym: TD
tags:
  - type/kiro-prompt
  - scope/global
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->


# TD: Create Transformation Definition

**Aliases**: create TD, new TD, define transformation, build a TD, custom transformation

**Trigger**: `@td` or say any alias above.

Create a new custom Transformation Definition interactively in-chat using the `atx json` NDJSON protocol. Best used with proteus agent.

## When to Use

- User explicitly asks to create a new transformation definition
- `atx custom def list --json` has no TD matching the user's goal
- User wants to encode org-specific patterns into a reusable TD

## Prerequisites (check ONCE per session)

```bash
conda activate atx-transform
aws sts get-caller-identity   # credentials valid
atx --version                 # CLI installed
atx update                    # always update first
python3 --version                  # the helper needs Python
atx json --help > /dev/null 2>&1  # exit 0 means this atx build has the JSON session mode
```

If either of the last two commands fails, the in-chat helper is not available: use `atx -t` (interactive terminal mode) instead.

## Workflow: In-Chat Helper

### Step 1: Materialize the Helper (once per session)

The helper is a small Python script that ships inside the AWS Transform plugin for Kiro, in the reference
file called `td-creation.md` under that plugin's `references/` folder. Find the folder in your Kiro extensions
directory (the plugin version is part of its name), copy the one fenced Python block out of that file, and save
it as `atx-json-session.py` in the session folder that the later steps use (`SESSION_DIR` below).

```bash
HELPER="$HOME/.aws/atx/custom/atx-agent-session/atx-json-session.py"   # the session folder the later steps use
if python3 -m py_compile "$HELPER" 2>/dev/null; then
  echo "already saved and it compiles"
else
  mkdir -p "$(dirname "$HELPER")"
  # save the script text from the plugin reference to $HELPER with your file-write tool, then:
  # chmod +x "$HELPER"
fi
```

### Step 2: Gather TD Intent

Ask the user:
1. What does this transformation do? (e.g., "migrate Spring Boot 2 to 3")
2. What language/framework? (e.g., Java, Python, Node.js)
3. Any reference docs, patterns, or examples to feed in?

### Step 3: Start the Helper

```bash
SESSION_DIR=~/.aws/atx/custom/atx-agent-session
python3 "$SESSION_DIR/atx-json-session.py" start
```

The helper starts an ATX conversation in TD-creation mode and returns prompts/questions.

### Step 4: Interaction Loop

The helper blocks until ATX needs input. For each question:
1. Read the ATX question from helper output
2. Formulate the answer (using user context + reference docs)
3. Send the answer: `python3 "$SESSION_DIR/atx-json-session.py" answer "<response>"`
4. Repeat until ATX indicates the TD is ready

Present each ATX question to the user. Let them provide or confirm answers.

### Step 5: Publish

Once the TD is defined:
```bash
atx custom def publish -n "<td-name>" --description "<description>" --sd <source-dir>
```

Confirm with `atx custom def list --json` that the new TD appears.

## Workflow: Fallback (atx -t)

If the in-chat helper is unavailable:

```bash
SESSION_DIR=~/.aws/atx/custom/atx-agent-session
mkdir -p "$SESSION_DIR"
find "$SESSION_DIR" -maxdepth 1 -type f \( -name "*.sh" -o -name "*.log" -o -name "*.pid" \) -delete

# Interactive mode: user drives the conversation
atx -t
```

Guide the user through the terminal-based flow. They interact with ATX directly.

## Key Rules

- ALWAYS `atx update` before starting (picks up new TD templates)
- NEVER hardcode TD names: discover dynamically
- TD names: letters, numbers, hyphens, underscores only (no dots/spaces)
- Confirm TD intent with user before starting creation
- After publishing, verify with `atx custom def list --json`
- The helper uses `transform-custom:ConverseStream`: read-only identities will fail (exit code 3)

---
