#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Deterministic prompt / skill / steering linter (advisory, warn-only).

Checks the mechanical, high-precision defects of agent prompt assets. Judgment checks
(contradictions, missing "why", output-format gaps) are left to the prompt-review skill's
LLM rubric; this file never scores prose quality.

Rules (each traces to public guidance: the agentskills.io skill format and vendor prompting guides):
  SK1 frontmatter name/description present; name matches folder; [a-z0-9-]{1,64}   (agentskills.io)
  SK2 description <= 1024 chars and states WHEN to use it ("Use when"/triggers)   (agentskills.io)
  SK3 SKILL.md body <= 500 lines                                                   (Anthropic skills)
  SK4 bundled reference file > 100 lines without headings near the top (no TOC)    (Anthropic skills)
  EM1 all-caps emphasis density per 1k words above threshold (overtriggering)     (Anthropic, OpenAI GPT-5)
  EM2 always-on text with a high absolute count of all-caps markers (INFO)        (Anthropic context eng.)
  PA1 backticked repo path that does not exist (stale reference)                  (harness wiring rule)
  AO1 always-on steering / agent prompt over the word budget (per-turn cost)      (Anthropic context eng.)
  RT1 retired system/tool name used as a live step (config retired.terms)        (harness prompt audit)

Usage:
  python3 utils/prompt_lint.py PATH [PATH ...]      # files or dirs (skills, workflows, steering)
  python3 utils/prompt_lint.py --all                 # .kiro/skills, .kiro/steering, .kiro/agents, workflows, prompts
  python3 utils/prompt_lint.py --all --json          # machine-readable
Exit code is always 0 (advisory). HARNESS_PROMPT_LINT=0 disables it. Optional config:
config/prompt-lint.json (same keys as _DEFAULTS, plus {"retired": {"terms": {"old": "new"}}}).
Stdlib only.

Called by: smoke.py (advisory summary line), tests/test_prompt_lint.py.

---
type: code
kind: cli
purpose: Deterministic advisory linter for prompts, skills and steering files; warns only
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/cli]
---
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_DEFAULTS = {
    "skill": {"name_max": 64, "description_max": 1024, "body_max_lines": 500, "ref_toc_lines": 100},
    "emphasis": {"warn_per_1k": 12, "words": ["CRITICAL", "MUST", "NEVER", "ALWAYS", "MANDATORY",
                                               "IMPORTANT", "REQUIRED", "NO EXCEPTIONS"]},
    "always_on": {"warn_words": 6000, "warn_emphasis": 40},
    "paths": {"prefixes": ["utils/", "scripts/", "workflows/", "config/", "hooks/", "tools/",
                           "prompts/", "docs/", ".kiro/", "tests/"],
              "declared_in": ["docs/DEPENDENCIES.md"], "ignore": []},
}
_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_WHEN_RE = re.compile(r"use (it )?(when|before|after|for|if|whenever)|triggers?:|when the user|use this", re.I)
_PLACEHOLDER_RE = re.compile(r"[*{}<>]|YYYY|MM-DD|WXX|HHMM|\bNNN\b|example", re.I)
_HISTORY_RE = re.compile(r"retired|decommission|deprecated|archived|replaced|formerly|no longer|~~", re.I)
_PATH_RE = re.compile(r"`([A-Za-z0-9_.\-/]+\.(?:py|sh|md|yaml|yml|json|txt))`")


@dataclass
class Finding:
    rule: str
    severity: str  # WARN | INFO
    path: str
    detail: str


def load_config() -> dict:
    """Merge config/prompt-lint.json over built-in defaults. Called by: run, tests."""
    cfg = json.loads(json.dumps(_DEFAULTS))
    p = ROOT / "config" / "prompt-lint.json"
    try:
        user = json.loads(p.read_text()) or {}
        for k, v in user.items():
            if isinstance(v, dict):
                cfg.setdefault(k, {}).update(v)
    except Exception:
        pass
    return cfg


def split_frontmatter(text: str) -> tuple[dict, str]:
    """Return (frontmatter dict, body) for a markdown file. Called by: lint_file."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    raw, body = text[3:end], text[end + 4:]
    fm = dict(re.findall(r"^(\w[\w-]*):\s*[\"']?(.*?)[\"']?\s*$", raw, re.M))
    return (fm if isinstance(fm, dict) else {}), body


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def emphasis_density(body: str, words: list[str]) -> tuple[float, int]:
    """All-caps marker density per 1k words and raw count. Called by: lint_file."""
    n_words = max(len(re.findall(r"\w+", body)), 1)
    hits = sum(len(re.findall(rf"\b{re.escape(w)}\b", body)) for w in words)
    return hits * 1000 / n_words, hits


def _declared(files: list[str]) -> str:
    """Text of the docs that declare optional paths (cached per run). Called by: check_paths."""
    if not hasattr(_declared, "cache"):
        _declared.cache = "\n".join((ROOT / f).read_text(errors="replace") for f in files if (ROOT / f).exists())
    return _declared.cache


def check_paths(path: Path, body: str, prefixes: list[str], declared_in: tuple = (), ignore: tuple = ()) -> list[Finding]:
    """PA1: backticked repo paths that do not exist. Called by: lint_file.

    Gitignored paths (private brain content) are skipped: their absence in a fresh clone or in CI
    is not a stale reference.
    """
    out, seen = [], set()
    dtext = _declared(list(declared_in))
    declared = {r for r in _PATH_RE.findall(body) if f"`{r}`" in dtext}
    for ref in _PATH_RE.findall(body):
        if ref in seen or not ref.startswith(tuple(prefixes)) or _PLACEHOLDER_RE.search(ref):
            continue
        seen.add(ref)
        if (ROOT / ref).exists() or (path.parent / ref).exists() or _ignored(ref) or ref in ignore:
            continue
        if ref in declared:   # listed as optional "bring your own" tooling: not stale, just absent
            out.append(Finding("PA1", "INFO", _rel(path), f"optional, not shipped (declared): {ref}"))
            continue
        out.append(Finding("PA1", "WARN", _rel(path), f"referenced path not found: {ref}"))
    return out


def _ignored(ref: str) -> bool:
    """True if git would ignore this repo path. Only asked when ROOT is itself the top of a git work
    tree: a copy of the kit inside another repo's ignored folder would otherwise count every path
    as ignored and hide every stale reference. Called by: check_paths."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, capture_output=True,
                             text=True, timeout=5).stdout.strip()
        if not top or Path(top).resolve() != ROOT.resolve():
            return False
        return subprocess.run(["git", "check-ignore", "-q", "--no-index", ref], cwd=ROOT,
                              timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def check_retired(path: Path, body: str, terms: dict) -> list[Finding]:
    """RT1: retired system/tool names used as live steps. Called by: lint_file."""
    out = []
    for n, line in enumerate(body.splitlines(), 1):
        if _HISTORY_RE.search(line):
            continue
        for term, repl in terms.items():
            if re.search(rf"(?<![\w-]){re.escape(term)}(?![\w-])", line):
                out.append(Finding("RT1", "WARN", _rel(path), f"body line {n}: '{term}' is retired -> {repl}"))
    return out


def lint_file(path: Path, cfg: dict) -> list[Finding]:
    """Lint one skill/workflow/steering .md or agent .json. Called by: run, tests."""
    text = path.read_text(errors="replace")
    if path.suffix == ".json":  # agent configs: lint the "prompt" field only
        try:
            text = str(json.loads(text).get("prompt") or "")
        except (ValueError, AttributeError):
            return []
    fm, body = split_frontmatter(text)
    rel, out = _rel(path), []
    sk = cfg["skill"]
    if path.name == "SKILL.md":
        name, desc = str(fm.get("name", "")), str(fm.get("description", ""))
        if not name or not desc:
            out.append(Finding("SK1", "WARN", rel, "frontmatter missing name or description"))
        elif name != path.parent.name or not _NAME_RE.match(name) or len(name) > sk["name_max"]:
            out.append(Finding("SK1", "WARN", rel, f"name '{name}' must match folder and [a-z0-9-]"))
        if len(desc) > sk["description_max"]:
            out.append(Finding("SK2", "WARN", rel, f"description {len(desc)} chars > {sk['description_max']}"))
        if desc and not _WHEN_RE.search(desc):
            out.append(Finding("SK2", "WARN", rel, "description does not say WHEN to use the skill"))
        n = body.count("\n") + 1
        if n > sk["body_max_lines"]:
            out.append(Finding("SK3", "WARN", rel, f"SKILL.md body {n} lines > {sk['body_max_lines']}"))
        for ref in path.parent.rglob("*.md"):
            if ref == path:
                continue
            lines = ref.read_text(errors="replace").splitlines()
            if len(lines) > sk["ref_toc_lines"] and sum(l.startswith("#") for l in lines[:40]) < 2:
                out.append(Finding("SK4", "INFO", _rel(ref), f"{len(lines)} lines, no TOC/headings up top"))
    em = cfg["emphasis"]
    dens, hits = emphasis_density(body, em["words"])
    if dens > em["warn_per_1k"] and hits >= 5:
        out.append(Finding("EM1", "WARN", rel, f"{hits} all-caps emphasis markers ({dens:.1f}/1k words)"))
    if "steering" in rel or "/agents/" in f"/{rel}":
        n_words = len(re.findall(r"\w+", body))
        if n_words > cfg["always_on"]["warn_words"]:
            out.append(Finding("AO1", "INFO", rel, f"{n_words} words loaded every turn"))
        if hits > cfg["always_on"]["warn_emphasis"]:
            out.append(Finding("EM2", "INFO", rel, f"{hits} all-caps markers in always-on text"))
    pc = cfg["paths"]
    out += check_paths(path, body, pc["prefixes"], tuple(pc.get("declared_in", [])), tuple(pc.get("ignore", [])))
    out += check_retired(path, body, cfg.get("retired", {}).get("terms", {}))
    return out


def collect(targets: list[str]) -> list[Path]:
    """Expand files/dirs into lintable paths. Called by: run, tests."""
    files: list[Path] = []
    for t in targets:
        p = Path(t) if Path(t).is_absolute() else ROOT / t
        if p.is_dir():
            files += sorted(x for x in p.rglob("*.md") if "references" not in x.parts or x.name == "SKILL.md")
            if p.name == "agents":
                files += sorted(p.glob("*.json"))
        elif p.is_file():
            files.append(p)
    return files


def run(targets: list[str]) -> list[Finding]:
    """Lint all targets unless HARNESS_PROMPT_LINT=0. Called by: main, smoke.py."""
    if os.environ.get("HARNESS_PROMPT_LINT") == "0":
        return []
    cfg = load_config()
    out: list[Finding] = []
    for f in collect(targets):
        out += lint_file(f, cfg)
    return out


def main(argv: list[str]) -> int:
    """CLI entry point; always exits 0 (advisory). Called by: __main__."""
    as_json = "--json" in argv
    targets = [a for a in argv if not a.startswith("--")]
    if "--all" in argv:
        targets += [".kiro/skills", ".kiro/steering", ".kiro/agents", "workflows", "prompts"]
    findings = run(targets)
    if as_json:
        print(json.dumps([asdict(f) for f in findings], indent=2))
        return 0
    by_rule: dict[str, int] = {}
    for f in findings:
        by_rule[f.rule] = by_rule.get(f.rule, 0) + 1
        print(f"{f.severity:4} {f.rule} {f.path}: {f.detail}")
    print(f"\n{len(findings)} findings " + " ".join(f"{k}={v}" for k, v in sorted(by_rule.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
