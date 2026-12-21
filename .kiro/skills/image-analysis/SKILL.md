---
name: image-analysis
description: 'Analyze images with a prompt via Bedrock vision models. Use when: you need to LOOK at an image and answer a question about it. Slide/deck visual QA, screenshot review, diagram/chart inspection, UI/UX review, ''what does this image show'', ''is this rendering correctly'', comparing before/after renders. Replaces the flaky inline image-read path with a direct Bedrock Converse call. Tool: utils/image_analysis.py.'
metadata:
  agent: zeus
  aliases:
  - analyze image
  - look at image
  - review screenshot
  - describe image
  - vision
  - image qa
  - what's in this image
  tags:
  - type/skill
  - domain/vision
  - scope/tooling
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Image Analysis (Bedrock vision)

Reusable image understanding. When the built-in image read fails ("Improperly formed
request") or you need dependable, scriptable vision (per-slide QA, batch screenshot review), use
**`utils/image_analysis.py`**: it calls the Bedrock **Converse API** with an image content block.

## When to use
- Visual QA of rendered HTML decks / web reports (per-slide screenshots).
- "Is this diagram rendering correctly? Do the lines connect? Is anything overlapping/empty?"
- Reading charts, dashboards, UI screenshots, architecture diagrams.
- Before/after visual comparison (pass two images in one call).
- Any task where you must actually SEE pixels, not parse source.
- Default for screenshot/PNG review in a long session: inline `read_file` on an image keeps the base64
  in the conversation, re-sent every later turn, so a long image-heavy session grows large and slow.
  This tool returns text only.

## How to run

CLI (preferred in shell):
```bash
# single image
python3 utils/image_analysis.py --image shot.png --prompt "Describe visual defects in 4 sentences."
# multiple images (compare)
python3 utils/image_analysis.py --image before.png --image after.png --prompt "What changed?"
# batch a folder
python3 utils/image_analysis.py --images-glob 'review-shots/*.png' --max 6 --prompt "..."
# strongest model + JSON output
python3 utils/image_analysis.py --image s.png --prompt "..." --model sonnet --json
```

Importable:
```python
from utils.image_analysis import analyze_images
text = analyze_images(["slide-05.png"], "Do all 6 edges connect to the agent box?")
```

## Models (verified in-account us-east-1)
| `--model` | Model ID | Notes |
|-----------|----------|-------|
| `nova` (default) | `amazon.nova-pro-v1:0` | **ON_DEMAND**: no inference profile needed; fast, strong, cheapest path |
| `sonnet` | `us.anthropic.claude-sonnet-4-6` | Inference profile; strongest reasoning for subtle visual critique |
| `haiku` | `us.anthropic.claude-haiku-4-5-20251001-v1:0` | Inference profile; fast |

Default is **nova** because it runs on-demand without an inference-profile ARN. The tool auto-falls-back
nova→sonnet→haiku on access/validation errors. Override region with `HARNESS_BEDROCK_REGION`, default model
with `HARNESS_IMAGE_MODEL`.

## What the tool handles for you
- **Auto-resize**: downscales to ≤1568px long edge and re-encodes under ~4.5 MB (Bedrock image ceiling),
  so large screenshots never trigger malformed/oversized errors.
- **Format normalization**: png/jpg/jpeg/gif/webp; converts problem modes (palette/alpha→RGB for jpeg).
- **Multi-image**: pass several `--image` flags or `--images-glob`; all go in one message.
- **Resilience**: adaptive retries; nova→sonnet→haiku fallback; a clear credential-refresh message on
  `NoCredentialsError` (run `<aws-creds-refresh>`).

## Prompting tips (get sharp answers)
- Be specific and checkable: "Do the connector lines terminate at the node edge or cross over it?"
  beats "review this slide."
- Ask for structure: "List each defect as: [element]: [problem], [severity]."
- For scoring, give the rubric: "Score visual quality 1-5 on hierarchy, composition, use of space; one line each."
- For before/after, pass both images and ask "what changed and did it improve X?"

## Reference: per-slide deck QA pattern (how we render + analyze a deck)
1. Add a `?slide=N` hook to a copy of the deck (`show(N-1)` on load).
2. Headless-screenshot each slide:
   `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --screenshot=slide-NN.png --window-size=1600,900 --virtual-time-budget=4000 "file://…/.render.html?slide=N"`
3. `python3 utils/image_analysis.py --image slide-NN.png --prompt "<defect-checklist>"`.

This is the reliable substitute for the built-in image read on deck/screenshot work.
