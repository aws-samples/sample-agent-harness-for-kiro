#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Write (or check) the full inventory of the starter kit: every skill, agent, hook, tool, script,
prompt, workflow, config file, profile and test, each with a one-line purpose.

  python3 utils/inventory.py            # rewrite docs/INVENTORY.md and docs/inventory.json
  python3 utils/inventory.py --check    # exit 1 if either file is out of date (used by the tests)

Stdlib only. The output is sorted and carries no dates or host names, so two runs on the same
tree give identical bytes. Purposes come from the file itself (front matter, docstring, JSON
fields); a file with no purpose line is listed as "(no purpose line)" so the gap is visible.
Called by: tests/test_inventory.py and by hand after you add or remove a file.

---
type: code
kind: library
purpose: Generate and verify the kit inventory (skills, agents, hooks, tools, scripts and more)
status: active
pii: none
tags: [scope/kit]
---
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "docs" / "INVENTORY.md"
JS = ROOT / "docs" / "inventory.json"
SKIP_DIRS = {"__pycache__", ".git", "logs", "node_modules", ".pytest_cache"}
NOPURPOSE = "(no purpose line)"


def _clip(text: str, n: int = 150) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "..."


def _front(path: Path) -> dict:
    """Read simple `key: value` front matter between the first two '---' lines."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    if not lines or lines[0].strip() != "---":
        return {}
    out: dict = {}
    for line in lines[1:60]:
        if line.strip() == "---":
            break
        if ":" in line and not line.startswith((" ", "\t", "-")):
            key, _, val = line.partition(":")
            out[key.strip()] = val.strip().strip(">|").strip().strip("'\"")
    return out


# Lines the licence stamper (security loop) adds at the top of every file; never a purpose.
STAMP_MARKERS = ("SAMPLE CODE", "Copyright (c)", "SPDX-License-Identifier")


def _is_stamp(line: str) -> bool:
    return any(m in line for m in STAMP_MARKERS)


def _strip_stamp(text: str) -> str:
    """Drop leading stamp lines so the generated files compare equal before and after stamping."""
    lines = text.split("\n")
    while lines and (_is_stamp(lines[0]) or not lines[0].strip() and len(lines) > 1 and _is_stamp(lines[1])):
        lines.pop(0)
    return "\n".join(lines)


def _docstring_purpose(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    if path.suffix == ".py":
        try:
            doc = ast.get_docstring(ast.parse(text)) or ""
        except SyntaxError:
            doc = ""
        for para in doc.split("\n\n"):
            if para.strip() and not para.strip().startswith("---"):
                return _clip(para)
        return ""
    for line in text.splitlines()[:25]:
        s = line.strip().lstrip("#/").strip()
        if s and not _is_stamp(line) and not s.startswith(("!", "/", "set ", "-", "type:")) and len(s) > 12:
            return _clip(s)
    return ""


def _md_purpose(path: Path) -> str:
    fm = _front(path)
    for key in ("description", "purpose"):
        if fm.get(key):
            return _clip(fm[key])
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith(("---", "<!--", "date:", "type:", "tags:", "pii:")) and not s.startswith("#"):
                return _clip(s)
            if s.startswith("# "):
                return _clip(s[2:])
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def _json_purpose(path: Path) -> str:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if isinstance(data, dict):
        for key in ("description", "purpose", "_comment", "comment"):
            if isinstance(data.get(key), str) and data[key].strip():
                return _clip(data[key])
        return "keys: " + ", ".join(sorted(map(str, data))[:6])
    return ""


def _purpose(path: Path) -> str:
    if path.name == "SKILL.md":
        return _md_purpose(path)
    if path.suffix == ".md":
        return _md_purpose(path)
    if path.suffix == ".json":
        return _json_purpose(path)
    if path.suffix in (".py", ".sh"):
        return _docstring_purpose(path)
    return _docstring_purpose(path)


def _files(rel: str, patterns: tuple[str, ...], recursive: bool = False) -> list[Path]:
    base = ROOT / rel
    if not base.is_dir():
        return []
    found: list[Path] = []
    for pat in patterns:
        found += list(base.rglob(pat) if recursive else base.glob(pat))
    out = []
    for p in sorted(set(found)):
        if not p.is_file() or SKIP_DIRS & set(p.relative_to(ROOT).parts):
            continue
        out.append(p)
    return out


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _hook_triggers() -> dict:
    idx = ROOT / "hooks" / "hooks-index.json"
    try:
        rows = json.loads(idx.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {r.get("script"): f"{r.get('trigger', '?')}, {r.get('kind', '?')}" for r in rows if isinstance(r, dict)}


def build() -> dict:
    triggers = _hook_triggers()
    sections: dict[str, list[dict]] = {}

    def add(section: str, paths: list[Path], columns=None) -> None:
        rows = []
        for p in paths:
            row = {"path": _rel(p), "purpose": _purpose(p) or NOPURPOSE}
            if columns:
                row.update(columns(p))
            rows.append(row)
        sections[section] = rows

    skills = [p for p in _files(".kiro/skills", ("SKILL.md",), True)]
    add("Skills (.kiro/skills)", skills, lambda p: {"name": p.parent.name})
    agents = [p for p in _files(".kiro/agents", ("*.json",))]
    add("Agents (.kiro/agents)", agents, lambda p: {"name": p.stem})
    add("Steering (.kiro/steering)", _files(".kiro/steering", ("*.md",)))
    add("Prompts (prompts)", _files("prompts", ("*.md",)))
    add("Workflows (workflows)", _files("workflows", ("*.md",)))
    hooks = [p for p in _files("hooks", ("*.py", "*.sh")) if p.name != "__init__.py"]
    add("Hooks (hooks)", hooks, lambda p: {"trigger": triggers.get(_rel(p), "")})
    add("Hook helpers (hooks/lib)", _files("hooks/lib", ("*.py",)))
    add("Git hooks (hooks/git)", _files("hooks/git", ("*",)))
    add("Utilities (utils)", [p for p in _files("utils", ("*.py",)) if p.name != "__init__.py"])
    add("Tools (tools)", _files("tools", ("*.py",)))
    add("Scripts (scripts)", _files("scripts", ("*",)))
    add("Learning loop (learning)", [p for p in _files("learning", ("*.py",)) if p.name != "__init__.py"])
    add("Adapters (adapters)", _files("adapters", ("*.py", "*.sh", "*.md", "*.json", "*.ts", "*.js"), True))
    add("Profiles (profiles)", _files("profiles", ("*.json",)))
    add("Config (config)", _files("config", ("*",)))
    add("Gate tool lists", [p for p in [ROOT / "gate-tools.json"] if p.is_file()])
    add("MCP placeholders (mcp)", _files("mcp", ("*",)))
    add("Entry points", [p for p in (ROOT / "install.py", ROOT / "smoke.py") if p.is_file()])
    add("Tests (tests)", [p for p in _files("tests", ("test_*.py",))])
    add("Docs (docs)", [p for p in _files("docs", ("*.md",)) if p.name != "INVENTORY.md"])
    counts = {name: len(rows) for name, rows in sections.items()}
    return {"counts": counts, "sections": sections}


def render_md(data: dict) -> str:
    lines = [
        "# Kit inventory",
        "",
        "Every skill, agent, hook, tool, script and config file in this kit, with its purpose. "
        "Generated by `python3 utils/inventory.py`; a test fails if this file is out of date. "
        "A file marked \"(no purpose line)\" has no docstring or front matter to read.",
        "",
        "## Totals",
        "",
        "| Section | Files |",
        "|---|---|",
    ]
    for name, n in data["counts"].items():
        lines.append(f"| {name} | {n} |")
    for name, rows in data["sections"].items():
        if not rows:
            continue
        lines += ["", f"## {name}", "", "| File | Purpose |", "|---|---|"]
        for r in rows:
            extra = f" ({r['trigger']})" if r.get("trigger") else ""
            lines.append(f"| `{r['path']}` | {r['purpose'].replace('|', '/')}{extra} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="kit inventory")
    ap.add_argument("--check", action="store_true", help="exit 1 if the generated files are stale")
    a = ap.parse_args(argv)
    data = build()
    md = render_md(data)
    js = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if a.check:
        stale = [p.name for p, t in ((MD, md), (JS, js)) if not p.is_file() or _strip_stamp(p.read_text(encoding="utf-8")) != t]
        if stale:
            print("inventory: stale: " + ", ".join(stale) + " (run: python3 utils/inventory.py)", file=sys.stderr)
            return 1
        print("inventory: current")
        return 0
    MD.write_text(md, encoding="utf-8")
    JS.write_text(js, encoding="utf-8")
    print(f"inventory: wrote {MD.name} and {JS.name} ({sum(data['counts'].values())} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
