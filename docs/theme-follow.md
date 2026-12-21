---
date: 2026-12-17
type: reference
pii: none
tags:
  - type/reference
  - topic/orchestration
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Theme follow: open tabs keep up with the OS light and dark setting

Some agent TUIs choose light or dark once, at start. After the OS flips, old tabs keep the wrong colours. The same TUIs
watch a settings file while running, so rewriting that file re-themes every open tab.

Script: `scripts/theme_follow.py`. Config: `config/theme.json`. Tests: `tests/test_theme_follow.py`.

```bash
python3 scripts/theme_follow.py              # sync once: prints `unchanged` or `set light|dark`
python3 scripts/theme_follow.py --dry-run    # print what it would do, write nothing
python3 scripts/theme_follow.py --print-env  # colour hints a launcher should `unset` before starting the TUI
```

1. **Adapters.** `appearance_adapter` is `macos` (reads the OS setting), `env` (reads `THEME_APPEARANCE`) or `none`
   (default: `NOT EXECUTED`, nothing to follow). Set `theme_file` and `variant_key_path` to your TUI's own file.
2. **Writes.** If the file already holds the wanted appearance, nothing is written, so no reload. Otherwise the two keys are
   set, other keys are kept, and the file is replaced atomically with mode 0600. It writes that one file and nothing else.
3. **Schedule.** Run it every 5 seconds from a scheduler. A failure exits 1 with `NOT EXECUTED:` on stderr, so a tick never
   crash-loops.

```
# launchd: StartInterval 5, ProgramArguments python3 /path/to/scripts/theme_follow.py
# systemd user timer: OnUnitActiveSec=5s, AccuracySec=1s, ExecStart=python3 /path/to/scripts/theme_follow.py
```

Terminal tab names and borrowed tabs live in `utils/tab_layout.py` (see [ORCHESTRATION.md](ORCHESTRATION.md)).
