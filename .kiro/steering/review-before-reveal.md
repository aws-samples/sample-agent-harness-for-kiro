---
inclusion: always
type: steering
pii: none
tags:
  - type/steering
  - topic/review
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Review before reveal

A crafted artifact is a deck, a document, a report, an outbound email or a web page. A chat answer,
a task list or a status line is not.

- Order: build, run the review loop to the configured bar, fix, re-score, and only then show it.
  The person's time is for judging a finished thing, not for catching defects a reviewer would find.
- Show the table `dimension | before | after | note` with both averages. Take the BEFORE score at the
  first pass and keep it; never rebuild it later.
- Reviewers advise. Removing planned scope needs the person's decision. A quality fix to what exists
  does not.
- When two reviewers differ by 2 points or more on a dimension, show that spread next to the average.
- Text changed after the last scored round is labelled UNSCORED, and an unscored artifact is not
  called ready.
- Check it with `python3 utils/reveal_check.py ARTIFACT`: exit 0 passes, 1 fails with the reason,
  2 means no score file exists.
