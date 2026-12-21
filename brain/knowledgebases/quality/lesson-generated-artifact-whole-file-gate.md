---
date: 2026-10-06
type: lesson
pii: none
tags:
  - type/lesson
  - scope/artifact-generation
  - scope/process-learning
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Lesson: generated artifacts need a whole-file gate, not a spot-check

A process lesson that applies to any artifact built by a generator script from a template.

## The pattern (synthetic example)
Imagine a `.docx` built by cloning a template with a generator script. The generator is edited many
times and the output is declared "clean" more than once. A human reviewer then finds defects that a
narrow check had passed:

1. "No inline leaks": the check grepped for a few marker tokens and missed stray backticks in the
   body, inline editor notes and orphaned bold markers.
2. "Green": one aggregate review score was reported, but the per-section table was never saved, so
   the reader had to ask what was being measured.
3. Repeated runs of one rubric produced different overall numbers: the method was never locked.

Single root cause: **a passing narrow check was treated as proof of correctness, when it only
proved one property.** "Clean" needed a comb, not a grep.

### A misread not to repeat
An upload that overwrites a shared document can fail with "file is locked" because a co-editor has
the file open. Do not misread that as a metadata or name leak. People the content legitimately names
belong in it; only strip names inherited from the template (orphaned comment authors).

## The rule (durable)

> When you generate a document or artifact from a template, "clean" is a whole-file audit, not a
> spot-check. Enumerate every place the template can leak (authors, core and app properties, an
> embedded people roster, residue characters, inherited comments, tracked changes, run-on
> structure), write the audit as a reusable gate, and run it as the pre-share acceptance test
> before the first share, not after a reviewer finds the problem.

This is the artifact analogue of the web deploy render gate (deployed is not the same as renders):
**generated is not the same as clean.**

## The gate (shape)
A `verify_docx.py`-style checker with fail-closed checks: backticks, stray `**` / `*`, inline
editor notes, marker leaks, forbidden names anywhere (word boundary), comment-author allowlist,
empty people roster, core-properties creator, tracked-change authors, run-on headings, machine
residue. Prove it: it must pass the clean file (exit 0) and fail a known-bad build (exit 2).
Honest boundary: it verifies bytes, not layout; a human still owns the visual and page-count pass.

```
python3 utils/verify_docx.py <file.docx> --forbid "<inherited author>" --authors "<team name>"
```

## Companion process lessons
- **Separate "content done" from "render done".** Freeze the content, then harden the generator in
  one defect-class pass; do not interleave generator fixes with human reviews.
- **Lock the measurement method once and persist it on first compute.** Several numbers from one
  rubric is a credibility leak.
- **Show the backing data the first time,** or say it is not persisted.
- **A reusable gate is cheaper than the loop it prevents.**

## Addendum: the blank-first-page trap; the online viewer is the real surface
Synthetic example: a generated document looks empty in a web document viewer, yet the file holds
all its text and tables and opens fine in a desktop library and in LibreOffice. Cause: an unpopulated
table-of-contents field on page 1. TOC fields have no cached content until the word processor
computes them, so the web viewer shows a blank first page and the reader concludes "the document
is empty".

1. **Test on the delivery surface.** A render gate that uses LibreOffice computes the field
   during PDF conversion, so it passes. A render gate that disagrees with the surface the recipient
   uses is a false green.
2. **Never let the gate tolerate a blank page.** A blank-page allowance added "for the TOC" is
   exactly what masks the defect. Either cache the field result and set `updateFields`, or do not
   emit the field.

Compounding failure to avoid: sharing the link widely before the online-viewer render is
checked. Rule: for anything shared through an online viewer, do the pre-share visual check on that
viewer, and keep the blank-page gate strict.

## Related
- [[lesson-first-engagement-anti-fabrication]] · [[evaluation-methodology]]
