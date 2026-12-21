#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Make an installed harness work in OpenCode (https://opencode.ai, tested with 1.19.6 and 2.4.3 and LiteLLM 1.114.0).

Run AFTER install.py, from your project:
  python3 ../sample-agent-harness-for-kiro/adapters/opencode/install_opencode.py --target .          # dry run
  python3 ../sample-agent-harness-for-kiro/adapters/opencode/install_opencode.py --target . --apply

What it writes (never overwrites a file you changed: the kit copy lands as <name>.kit-new):
  opencode.json                      steering as instructions, model provider, harness plugin
  .opencode/plugins/harness-gates.js runs the enabled Kiro PreToolUse gates before every tool call
  .opencode/agents/<name>.md         one per agent in .kiro/agents/ (your profile's agents)
  .opencode/skills -> ../.kiro/skills  (relative link, so skills are not copied twice)

OpenCode line (--opencode-version):
  auto (default) ask `opencode --version` (or --opencode BIN); no binary found -> 1. 1 writes the 1.x shape,
       2 the 2.x shape (plugins, providers, agents with permissions lists, mcp.servers).
       OpenCode 2 also reads and converts a 1.x-shaped project, so a project you open with BOTH
       lines should use --opencode-version 1. The plugin file serves both lines either way.

Models (--models, litellm provider only):
  default      Claude Sonnet 4.6 for everything (Haiku 4.5 for titles).
  frugal       one model per job through LiteLLM role names (model-roles.json): Claude Haiku 5.5
               main, Nova Micro titles, gpt-oss-120b reviewers, GLM 4.7 Flash explore.
  frugal-oss   the same jobs on open-weight models only (Qwen3 Coder Next, gpt-oss, GLM).
  The role names must exist in your proxy config (litellm.example.yaml has them).

Provider (--provider):
  litellm  (default) an OpenAI-compatible LiteLLM proxy in front of Amazon Bedrock. Set
           LITELLM_BASE_URL (default http://127.0.0.1:4000/v1) and LITELLM_API_KEY.
  bedrock  OpenCode's built-in Amazon Bedrock provider (AWS default credential chain).
Stdlib only.

---
type: code
kind: cli
purpose: Install an existing harness into OpenCode: gate plugin, agent mapping and config
status: active
date: 2026-12-20
pii: none
tags: [scope/adapters, topic/cli]
---
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "hooks" / "lib"))
import launch  # noqa: E402
PLUGIN = HERE / "harness-gates.js"
ROLES = HERE / "model-roles.json"
MODELS = {  # LiteLLM model names (adapters/opencode/litellm.example.yaml) -> display names
    "claude-sonnet-4-6": "Claude Sonnet 4.6 (Bedrock)",
    "claude-haiku-4-5": "Claude Haiku 4.5 (Bedrock)",
    "qwen3-coder-30b": "Qwen3 Coder 30B (Bedrock, open weights)",
    "qwen3-coder-next": "Qwen3 Coder Next (Bedrock, open weights)",
}
BEDROCK_DEFAULT = "amazon-bedrock/us.anthropic.claude-sonnet-4-6"


def detect_major(binary: str = "opencode"):
    """Major version of the OpenCode binary (1 or 2), or None. Called by: main"""
    exe = shutil.which(binary) or (os.path.abspath(binary) if os.path.isfile(binary) else None)
    if not exe:
        return None
    try:
        # launch.run: the file must be named `opencode` (or be listed in config/operator-programs.txt), is resolved
        # to one absolute path, and starts with no shell. Anything else is refused and detect_major returns None.
        out = launch.run([exe, "--version"], names=("opencode",), capture_output=True, text=True, timeout=60,
                         stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"(\d+)\.\d+\.\d+", out or "")
    return int(m.group(1)) if m else None


def roles(models: str) -> dict:
    """{job: litellm role name} for a --models profile, {} for default. Called by: plan, the config builders"""
    if models == "default":
        return {}
    return json.loads(ROLES.read_text())["profiles"][models]


def agent_job(name: str) -> str:
    """The job a harness agent does under a frugal profile (main when unlisted). Called by: plan"""
    for job, names in json.loads(ROLES.read_text())["agents"].items():
        if name in names:
            return job
    return "main"


def _models_block(r: dict) -> dict:
    """Provider models: the four direct models plus every role name in use. Called by: the config builders"""
    out = {k: {"name": v} for k, v in MODELS.items()}
    for job, alias in r.items():
        out.setdefault(alias, {"name": f"{alias} (LiteLLM role: {job})"})
        if job == "small":   # Nova Micro and gpt-oss-20b reject large output requests (Nova: 10,000 max)
            out[alias]["limit"] = {"context": 128000, "output": 8000}
    return out


def opencode_config_v2(provider: str, models: str = "default") -> dict:
    """The project opencode.json in the OpenCode 2 shape. Called by: plan"""
    r = roles(models) if provider == "litellm" else {}
    cfg = {"$schema": "https://opencode.ai/config.json", "instructions": [".kiro/steering/*.md"]}
    if provider == "litellm":
        cfg["providers"] = {"litellm": {
            "package": "aisdk:@ai-sdk/openai-compatible", "name": "LiteLLM (Bedrock)",
            "settings": {"baseURL": "{env:LITELLM_BASE_URL}", "apiKey": "{env:LITELLM_API_KEY}"},
            "models": _models_block(r)}}
        cfg["model"] = "litellm/claude-sonnet-4-6"
        cfg["agents"] = {"title": {"model": "litellm/claude-haiku-4-5"}}   # 1.x small_model
        if r:
            cfg["model"] = f"litellm/{r['main']}"
            cfg["agents"] = {"title": {"model": f"litellm/{r['small']}"},
                             "summary": {"model": f"litellm/{r['small']}"},
                             "compaction": {"model": f"litellm/{r['compact']}"},
                             "explore": {"model": f"litellm/{r['explore']}"},
                             "general": {"model": f"litellm/{r.get('subagent', r['main'])}"}}
    else:
        cfg["model"] = BEDROCK_DEFAULT
    return cfg


def opencode_config(provider: str, models: str = "default") -> dict:
    """The project opencode.json in the OpenCode 1 shape. Called by: plan"""
    r = roles(models) if provider == "litellm" else {}
    cfg = {"$schema": "https://opencode.ai/config.json",
           "instructions": [".kiro/steering/*.md"],
           "plugin": []}
    if provider == "litellm":
        cfg["provider"] = {"litellm": {
            "npm": "@ai-sdk/openai-compatible", "name": "LiteLLM (Bedrock)",
            "options": {"baseURL": "{env:LITELLM_BASE_URL}", "apiKey": "{env:LITELLM_API_KEY}"},
            "models": _models_block(r)}}
        cfg["model"] = "litellm/claude-sonnet-4-6"
        cfg["small_model"] = "litellm/claude-haiku-4-5"
        if r:
            cfg["model"] = f"litellm/{r['main']}"
            cfg["small_model"] = f"litellm/{r['small']}"
            cfg["agent"] = {"explore": {"model": f"litellm/{r['explore']}"},
                            "general": {"model": f"litellm/{r.get('subagent', r['main'])}"}}
    else:
        cfg["model"] = BEDROCK_DEFAULT
    return cfg


def agent_markdown(doc: dict, major: int = 1, model: str = "") -> str:
    """Kiro agent JSON -> OpenCode agent markdown (1.x permission map or 2.x permissions list).

    Called by: plan
    """
    rules = (doc.get("permissions") or {}).get("rules") or []
    no_write = any(r.get("capability") == "fs_write" and r.get("effect") == "deny"
                   and r.get("match") == ["**"] and not r.get("exclude") for r in rules)
    no_shell = any(r.get("capability") == "shell" and r.get("effect") == "deny"
                   and r.get("match") in (["*"], ["**"]) for r in rules)
    desc = (doc.get("description") or doc.get("name") or "harness agent").replace("\n", " ")
    lines = ["---", f"description: {json.dumps(desc)}", "mode: subagent"]
    if model:
        lines.append(f"model: {model}")
    if (no_write or no_shell) and major >= 2:
        lines.append("permissions:")
        for action, on in (("edit", no_write), ("shell", no_shell)):
            if on:
                lines += [f"  - action: {action}", '    resource: "*"', "    effect: deny"]
    elif no_write or no_shell:
        lines.append("permission:")
        if no_write:
            lines.append("  edit: deny")
        if no_shell:
            lines.append("  bash: deny")
    lines += ["---", "", (doc.get("prompt") or "").strip(), ""]
    return "\n".join(lines)


def plan(target: Path, provider: str, major: int = 1, models: str = "default") -> list:
    """[(dest, bytes or ('link', rel))] for everything the adapter writes. Called by: main"""
    cfg = opencode_config_v2(provider, models) if major >= 2 else opencode_config(provider, models)
    r = roles(models) if provider == "litellm" else {}
    steps = [(target / "opencode.json", (json.dumps(cfg, indent=2) + "\n").encode()),
             (target / ".opencode" / "plugins" / "harness-gates.js", PLUGIN.read_bytes())]
    for f in sorted((target / ".kiro" / "agents").glob("*.json")):
        try:
            doc = json.loads(f.read_text())
        except ValueError:
            continue
        if isinstance(doc, dict) and doc.get("prompt"):
            steps.append((target / ".opencode" / "agents" / f"{f.stem}.md", agent_markdown(doc, major, f"litellm/{r[agent_job(f.stem)]}" if r else "").encode()))
    steps.append((target / ".opencode" / "skills", ("link", "../.kiro/skills")))
    return steps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", required=True)
    ap.add_argument("--provider", choices=["litellm", "bedrock"], default="litellm")
    ap.add_argument("--models", choices=["default", "frugal", "frugal-oss"], default="default")
    ap.add_argument("--opencode-version", choices=["auto", "1", "2"], default="auto")
    ap.add_argument("--opencode", default="opencode", help="OpenCode binary for --opencode-version auto")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if a.opencode_version == "auto":
        major = detect_major(a.opencode)
        if major is None:
            major = 1   # the 1.x shape is also read (and converted) by OpenCode 2
            print(f"opencode adapter: no {a.opencode!r} found; writing the 1.x config, which 1.x and 2.x both read")
    else:
        major = int(a.opencode_version)
    if major not in (1, 2):
        print(f"opencode adapter: OpenCode {major}.x is untested; pass --opencode-version 1 or 2 to choose a shape")
        return 2
    target = Path(a.target).resolve()
    if not (target / ".kiro" / "hooks").is_dir() or not (target / "gate-tools.json").exists():
        print(f"opencode adapter: {target} has no installed harness. Run install.py --apply first.")
        return 2
    if a.models != "default" and a.provider != "litellm":
        print("opencode adapter: --models frugal needs --provider litellm (the role names live in the proxy)")
        return 2
    steps = plan(target, a.provider, major, a.models)
    new, same, kept = [], [], []
    for dst, data in steps:
        if isinstance(data, tuple):
            if dst.is_symlink() and os.readlink(dst) == data[1]:
                same.append(dst)
            elif dst.exists() or dst.is_symlink():
                kept.append((dst, None))
            else:
                new.append((dst, data))
        elif dst.is_file() and dst.read_bytes() == data:
            same.append(dst)
        elif dst.exists():
            kept.append((dst, data))
        else:
            new.append((dst, data))
    print(f"OpenCode adapter -> {target} (provider: {a.provider}, models: {a.models}, OpenCode {major}.x config)")
    print(f"  {len(new)} new, {len(same)} unchanged, {len(kept)} you changed (kit copy -> *.kit-new)")
    for dst, _ in kept:
        print(f"  kept {dst.relative_to(target)}")
    if not a.apply:
        print("Dry run: nothing written. Re-run with --apply.")
        return 0
    for dst, data in new:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, tuple):
            dst.symlink_to(data[1], target_is_directory=True)
        else:
            dst.write_bytes(data)
    for dst, data in kept:
        if data is not None:
            Path(str(dst) + ".kit-new").write_bytes(data)
    if a.provider == "litellm":
        print("Next: start a LiteLLM proxy (adapters/opencode/README.md), export LITELLM_BASE_URL and "
              "LITELLM_API_KEY, then run: opencode")
    else:
        print("Next: make AWS credentials available (AWS_PROFILE or ~/.aws), then run: opencode")
    return 0


if __name__ == "__main__":
    sys.exit(main())
