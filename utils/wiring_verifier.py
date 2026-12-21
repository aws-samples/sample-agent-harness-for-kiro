#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Wiring verifier: is every hook and agent the harness ships actually reachable?

Cross-checks independent views of the kit layout:
  hooks   FILESYSTEM  hooks/*.py scripts (hooks/lib/ is shared code, not a hook)
          REGISTERED  .kiro/hooks/*.json (V3 standalone hooks) and agent JSON `hooks` blocks
          INDEXED     hooks/hooks-index.json
  agents  FILESYSTEM  .kiro/agents/*.json
          INDEXED     agents-index.json (names and delegates)

  invokers  workflows/**/*.md, prompts/**/*.md and scripts/**/*.sh that name `hooks/<script>.py`
            (a hook a workflow or shell script runs by name is wired, just not registered)

Findings:
  orphan_hooks        script on disk that nothing registers and no git hook, workflow or shell script invokes
  missing_hook_files  a registration or index entry names a script that does not exist
  unindexed_hooks     registered script missing from hooks-index.json
  missing_agents      an index entry or delegate names an agent with no JSON file
  unindexed_agents    agent JSON on disk that agents-index.json does not list

Usage:
    python3 utils/wiring_verifier.py            # human summary, exit 1 on any finding
    python3 utils/wiring_verifier.py --json     # full report
    python3 utils/wiring_verifier.py --list     # registered hooks (trigger, name, script, enabled)
    python3 utils/wiring_verifier.py --root <dir>

The report also lists, as information that never fails the run: `workflow_invoked` (hooks wired only
through a workflow or script) and `disabled_only_hooks` (every registration has `"enabled": false`, so the
hook ships off; the kit does this on purpose for opt-in hooks). Read-only; JSON read with the standard library, nothing is executed.
Stdlib only. Called by: workflows/morning-briefing.md, workflows/system-audit.md, the hestia and
daedalus agents, tests/test_quality_utils.py, tests/test_wiring_verifier.py

---
type: code
kind: cli
purpose: Cross-check hook scripts, registrations, indexes and agent files so nothing shipped is unreachable
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/verification-gate]
called_by: [tests/test_quality_utils.py, tests/test_wiring_verifier.py]
---
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
SCRIPT_RE = re.compile(r"hooks/([\w.-]+\.py)")


def _load(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def filesystem_hooks(root: Path) -> set[str]:
    """hooks/*.py basenames on disk."""
    d = root / "hooks"
    return {p.name for p in d.glob("*.py")} if d.is_dir() else set()


def registered_hooks(root: Path) -> list[dict]:
    """Every hook registration: {source, name, trigger, script, enabled}."""
    out: list[dict] = []
    for p in sorted((root / ".kiro" / "hooks").glob("*.json")):
        d = _load(p) or {}
        for h in d.get("hooks", []) if isinstance(d, dict) else []:
            cmd = str((h.get("action") or {}).get("command", ""))
            for m in SCRIPT_RE.finditer(cmd):
                out.append({"source": f".kiro/hooks/{p.name}", "name": h.get("name", p.stem),
                            "trigger": h.get("trigger", ""), "script": m.group(1),
                            "enabled": bool(h.get("enabled", True))})
    for p in sorted((root / ".kiro" / "agents").glob("*.json")):
        d = _load(p) or {}
        blocks = d.get("hooks") if isinstance(d, dict) else None
        if not isinstance(blocks, dict):
            continue
        for trigger, items in blocks.items():
            for h in items if isinstance(items, list) else []:
                for m in SCRIPT_RE.finditer(str(h.get("command", "") if isinstance(h, dict) else h)):
                    out.append({"source": f".kiro/agents/{p.name}", "name": p.stem,
                                "trigger": trigger, "script": m.group(1), "enabled": True})
    return out


def git_hook_refs(root: Path) -> set[str]:
    """hooks/*.py scripts invoked by files under hooks/git/ (e.g. pre-commit)."""
    refs: set[str] = set()
    d = root / "hooks" / "git"
    if d.is_dir():
        for p in d.iterdir():
            if p.is_file():
                try:
                    refs |= set(SCRIPT_RE.findall(p.read_text(errors="ignore")))
                except OSError:
                    continue
                refs |= set(re.findall(r"\b([\w-]+\.py)\b", p.read_text(errors="ignore")))
    return refs


def workflow_invoked_hooks(root: Path) -> dict[str, list[str]]:
    """{hook script: [files that name hooks/<script>]} from workflows, prompts and shell scripts."""
    out: dict[str, list[str]] = {}
    for sub, pats in (("workflows", ("*.md", "*.sh")), ("prompts", ("*.md",)), ("scripts", ("*.sh",))):
        d = root / sub
        if not d.is_dir():
            continue
        for pat in pats:
            for p in sorted(d.rglob(pat)):
                if not p.is_file():
                    continue
                try:
                    text = p.read_text(errors="ignore")
                except OSError:
                    continue
                for name in set(SCRIPT_RE.findall(text)):
                    out.setdefault(name, []).append(p.relative_to(root).as_posix())
    return out


def indexed_hooks(root: Path) -> set[str]:
    """Script basenames listed in hooks/hooks-index.json."""
    d = _load(root / "hooks" / "hooks-index.json") or []
    return {Path(str(e.get("script", ""))).name for e in d if isinstance(e, dict) and e.get("script")}


def agent_views(root: Path) -> tuple[set[str], set[str], set[str]]:
    """(agent files on disk, agents named in the index, agents named as delegates)."""
    on_disk = {p.stem for p in (root / ".kiro" / "agents").glob("*.json")}
    idx = _load(root / "agents-index.json") or []
    names = {e["name"] for e in idx if isinstance(e, dict) and e.get("name")}
    delegates = {x for e in idx if isinstance(e, dict) for x in e.get("delegates", []) or []}
    return on_disk, names, delegates


def run(root: Path = DEFAULT_ROOT) -> dict:
    """Full pass. Returns the report dict; `ok` is True when there are no findings."""
    root = Path(root)
    fs = filesystem_hooks(root)
    reg = registered_hooks(root)
    reg_scripts = {r["script"] for r in reg}
    enabled_scripts = {r["script"] for r in reg if r["enabled"]}
    invoked = workflow_invoked_hooks(root)
    idx = indexed_hooks(root)
    git_refs = git_hook_refs(root)
    on_disk, names, delegates = agent_views(root)
    report = {
        "filesystem_hooks": len(fs),
        "registered": len(reg),
        "orphan_hooks": sorted(fs - reg_scripts - git_refs - set(invoked)),
        "disabled_only_hooks": sorted(reg_scripts - enabled_scripts),
        "workflow_invoked": sorted(set(invoked) & fs),
        "missing_hook_files": sorted((reg_scripts | idx) - fs),
        "unindexed_hooks": sorted(reg_scripts - idx),
        "missing_agents": sorted((names | delegates) - on_disk),
        "unindexed_agents": sorted(on_disk - names) if names else [],
    }
    report["ok"] = not any(report[k] for k in ("orphan_hooks", "missing_hook_files",
                                               "unindexed_hooks", "missing_agents",
                                               "unindexed_agents"))
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hook and agent wiring verifier")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="list registered hooks and exit")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    if a.list:
        for r in registered_hooks(root):
            print(f"{r['trigger']:<18} {r['name']:<26} hooks/{r['script']:<28} "
                  f"{'on' if r['enabled'] else 'off'}  ({r['source']})")
        return 0
    rep = run(root)
    if a.json:
        print(json.dumps(rep, indent=2))
    elif rep["ok"]:
        print(f"wiring_verifier: clean ({rep['filesystem_hooks']} hook scripts, "
              f"{rep['registered']} registrations)")
    else:
        for k in ("orphan_hooks", "missing_hook_files", "unindexed_hooks", "missing_agents",
                  "unindexed_agents"):
            if rep[k]:
                print(f"{k}: {', '.join(rep[k])}")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
