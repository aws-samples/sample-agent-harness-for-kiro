#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Frontmatter gate: every brain note carries valid YAML frontmatter, and `pii` is never optional.

    python3 utils/frontmatter_gate.py check [--root DIR] [--config FILE] [--staged] [--json]

Checks the markdown files under the brain dirs named in config/frontmatter_gate.json (path prefixes
such as `people/` or globs such as `brain/**`) against brain/frontmatter-contract.md. Rules:
  pii-missing, pii-invalid   `pii` absent, empty, repeated, or not one of allowed_pii. Always a failure,
                             never waived, also for generated or exempt files.
  pii-not-committable        `pii` is low or high on a file that is meant to be committed (see below).
  no-frontmatter             no frontmatter block (a pii-missing failure comes with it).
  missing-key:<k>            a required key (date, type, tags) is absent or empty.
  bad-date                   `date` is not a real YYYY-MM-DD date.
  duplicate-key:<k>          a key appears twice in the block.
A file that declares `generated: true` or `frontmatter_exempt: <reason>` is excused from missing-key and
bad-date only. One or more comment lines before the opening `---` (a licence header such as the SAMPLE CODE
lines) are skipped; an unclosed comment means no frontmatter.
"Meant to be committed": with --staged every staged file; without it, every file git would add (tracked, or
untracked and not ignored). Where root is not a git work tree, every markdown file under the brain dirs.
A low or high note that is gitignored is therefore fine. --staged reads the staged blob, not the work tree.
If --root itself lies in a git-ignored folder, git knows no file there, so the tree is walked like a non-git one.
Exit codes: 0 clean, 1 violations, 2 bad config or arguments, 3 nothing to check (NOT EXECUTED, never 0).
Output: `path:rule message`, sorted, then a count line; --json prints the same as one JSON object.
Read-only. Runs git only as the literal program `git` with list-form argv, never a shell.
Called by: utils/vg.py (documented gate), smoke.py, hooks/examples/pre-commit-frontmatter.sh, tests/test_frontmatter_gate.py.
Stdlib only.

---
type: code
kind: cli
purpose: Check brain note frontmatter against the contract; pii is a hard gate that nothing waives
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/brain, topic/commit-gate]
called_by: [utils/vg.py, smoke.py, tests/test_frontmatter_gate.py]
---
"""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_CONFIG = {
    "brain_dirs": ["brain/**"],
    "required_keys": ["date", "type", "pii", "tags"],
    "allowed_pii": ["none", "low", "high"],
    "exempt_keys": ["generated", "frontmatter_exempt"],
}
CONFIG_REL = "config/frontmatter_gate.json"
PRUNE = {".git", "node_modules", ".venv", "venv", "__pycache__"}
MAX_READ = 262144           # bytes; frontmatter sits at the top
KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$")
FALSEY = {"", "false", "no", "0", "null", "~"}


class ConfigError(Exception):
    """The config file exists but is not usable."""


def load_config(root: Path, config_file: str | None = None) -> dict:
    """Config dict: the file (default <root>/config/frontmatter_gate.json) over the built-in defaults.

    A missing default file means defaults. An explicit --config that is missing, or any file that does not
    parse or holds wrong types, raises ConfigError.
    """
    path = Path(config_file) if config_file else Path(root) / CONFIG_REL
    cfg = {k: list(v) for k, v in DEFAULT_CONFIG.items()}
    if not path.exists():
        if config_file:
            raise ConfigError(f"config file not found: {path.name}")
        return cfg
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        raise ConfigError(f"config unreadable: {type(exc).__name__}") from exc
    if not isinstance(data, dict):
        raise ConfigError("config must be a JSON object")
    for key in DEFAULT_CONFIG:
        if key in data:
            val = data[key]
            if not isinstance(val, list) or not val or not all(isinstance(x, str) and x for x in val):
                raise ConfigError(f"{key} must be a non-empty list of strings")
            cfg[key] = val
    if "pii" not in cfg["required_keys"]:
        cfg["required_keys"].append("pii")      # pii can never be configured away
    return cfg


def in_brain_dir(rel: str, dirs: list[str]) -> bool:
    """True when rel is under a brain dir: a prefix ("people/") or a glob ("brain/**")."""
    for d in dirs:
        if any(ch in d for ch in "*?["):
            base = d.split("*", 1)[0].split("?", 1)[0].split("[", 1)[0]
            if (d.endswith("/**") and rel.startswith(base)) or fnmatch.fnmatch(rel, d):
                return True
        elif rel.startswith(d):
            return True
    return False


def frontmatter_block(text: str) -> list[str] | None:
    """Lines of the frontmatter body, or None. One pass over the lines, no regex, so it is linear.

    Comment blocks (`<!-- ... -->`, one or many lines) and blank lines before the opening `---` are skipped.
    A comment that never closes, or no `---` line, gives None. The block closes at the next `---` line.
    """
    lines = text.splitlines()
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if not s:
            i += 1
        elif s.startswith("<!--"):
            while i < n and "-->" not in lines[i]:
                i += 1
            if i >= n:
                return None
            i += 1
        else:
            break
    if i >= n or lines[i].strip() != "---":
        return None
    for j in range(i + 1, n):
        if lines[j].strip() == "---":
            return lines[i + 1:j]
    return None


def parse_block(body: list[str]) -> tuple[dict, list[str]]:
    """({key: value}, [duplicate keys]) from top-level `key: value` lines.

    A key with an empty value and indented `- item` lines under it gets the value `[...]` so a block list counts
    as filled. Quotes around a scalar are removed; a trailing ` # comment` is dropped.
    """
    fields: dict[str, str] = {}
    dups: list[str] = []
    last = None
    for line in body:
        m = KEY_RE.match(line)
        if m and not line.startswith((" ", "\t")):
            key, val = m.group(1), re.sub(r"\s+#.*$", "", m.group(2)).strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
                val = val[1:-1].strip()
            if key in fields:
                dups.append(key)
            fields[key] = val
            last = key
        elif last and line.strip().startswith("- ") and fields.get(last) == "":
            fields[last] = "[...]"
    return fields, dups


def _exempt(fields: dict, exempt_keys: list[str]) -> bool:
    for k in exempt_keys:
        v = fields.get(k, "")
        if v.lower() in FALSEY or v[:1] in "{[":
            continue
        if k == "generated" and v.lower() != "true":
            continue
        return True
    return False


def check_text(rel: str, text: str, cfg: dict, committable: bool) -> list[dict]:
    """Violations for one note: [{file, rule, message}]."""
    out: list[dict] = []

    def add(rule: str, msg: str) -> None:
        out.append({"file": rel, "rule": rule, "message": msg})

    body = frontmatter_block(text)
    if body is None:
        add("no-frontmatter", "brain notes start with a frontmatter block")
        add("pii-missing", "`pii` is required and cannot be waived")
        return out
    fields, dups = parse_block(body)
    for k in dups:
        add(f"duplicate-key:{k}", f"`{k}` appears more than once")
    pii = fields.get("pii", "")
    if "pii" in dups:
        pass                                    # already reported; an ambiguous label is not trusted
    elif not pii:
        add("pii-missing", "`pii` is required and cannot be waived")
    elif pii not in cfg["allowed_pii"]:
        add("pii-invalid", f"`pii: {pii[:20]}` must be one of {', '.join(cfg['allowed_pii'])}")
    elif pii != "none" and committable:
        add("pii-not-committable", f"`pii: {pii}` notes stay local: gitignore the file")
    if not _exempt(fields, cfg["exempt_keys"]):
        for k in cfg["required_keys"]:
            if k != "pii" and not fields.get(k):
                add(f"missing-key:{k}", f"required key `{k}` is missing or empty")
        d = fields.get("date")
        if d:
            try:
                datetime.date.fromisoformat(d)
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
                    raise ValueError(d)
            except ValueError:
                add("bad-date", "`date` must be a real YYYY-MM-DD date")
    return out


def _git(root: Path, *args: str) -> tuple[int, bytes]:
    """Run `git <args>` in root. (returncode, stdout); (-1, b'') when git cannot start."""
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return -1, b""
    return r.returncode, r.stdout


def _safe_rel(rel: str) -> bool:
    p = Path(rel)
    return bool(rel) and not p.is_absolute() and ".." not in p.parts


def _read(path: Path) -> str | None:
    if path.is_symlink() or not path.is_file():
        return None
    try:
        with open(path, "rb") as fh:
            return fh.read(MAX_READ).decode("utf-8", errors="replace")
    except OSError:
        return None


def collect(root: Path, cfg: dict, staged: bool) -> tuple[list[tuple[str, str, bool]], str | None]:
    """([(rel, text, committable)], error). error is set when the file list could not be built."""
    items: list[tuple[str, str, bool]] = []
    if staged:
        rc, out = _git(root, "diff", "--cached", "--name-only", "--diff-filter=ACM", "--relative", "-z")
        if rc != 0:
            return [], "git could not list staged files here"
        for rel in out.decode("utf-8", "replace").split("\0"):
            if rel.endswith(".md") and _safe_rel(rel) and in_brain_dir(rel, cfg["brain_dirs"]):
                rc2, blob = _git(root, "show", f":./{rel}")
                if rc2 == 0:
                    items.append((rel, blob[:MAX_READ].decode("utf-8", errors="replace"), True))
        return sorted(items), None
    rc, out = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md")
    if rc == 0 and _git(root, "check-ignore", "-q", ".")[0] == 0:
        rc = -1                                 # root itself is git-ignored (e.g. under build/): git lists nothing, so walk
    if rc == 0:
        names = {r for r in out.decode("utf-8", "replace").split("\0") if r}
    else:                                       # not a git work tree: every markdown file counts
        names = set()
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in PRUNE]
            for fn in files:
                if fn.endswith(".md"):
                    names.add((Path(dirpath) / fn).relative_to(root).as_posix())
    for rel in sorted(names):
        if _safe_rel(rel) and in_brain_dir(rel, cfg["brain_dirs"]):
            text = _read(root / rel)
            if text is not None:
                items.append((rel, text, True))
    return items, None


def run_check(root: Path, cfg: dict, staged: bool = False) -> dict:
    """Report: {checked, violations, exit, note}. exit is 0, 1 or 3."""
    items, err = collect(root, cfg, staged)
    if err or not items:
        return {"checked": 0, "violations": [], "exit": 3,
                "note": err or "NOT EXECUTED: no markdown files under the brain dirs to check"}
    found: list[dict] = []
    for rel, text, committable in items:
        found += check_text(rel, text, cfg, committable)
    found.sort(key=lambda v: (v["file"], v["rule"]))
    return {"checked": len(items), "violations": found, "exit": 1 if found else 0, "note": ""}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Brain note frontmatter gate")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="check brain notes")
    c.add_argument("--root", default=".", help="repository root (default: current directory)")
    c.add_argument("--config", default=None, help="config file (default: <root>/config/frontmatter_gate.json)")
    c.add_argument("--staged", action="store_true", help="check the staged blobs only")
    c.add_argument("--json", action="store_true", help="print one JSON object")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    if a.cmd != "check":
        ap.print_usage(sys.stderr)
        return 2
    root = Path(a.root).resolve()
    if not root.is_dir():
        print("frontmatter_gate: --root is not a directory", file=sys.stderr)
        return 2
    try:
        cfg = load_config(root, a.config)
    except ConfigError as exc:
        print(f"frontmatter_gate: bad config: {exc}", file=sys.stderr)
        return 2
    rep = run_check(root, cfg, a.staged)
    if a.json:
        print(json.dumps(rep, indent=2, sort_keys=True))
    elif rep["exit"] == 3:
        print(f"frontmatter_gate: {rep['note']}")
    else:
        for v in rep["violations"]:
            print(f"{v['file']}: {v['rule']} {v['message']}")
        print(f"frontmatter_gate: {rep['checked']} file(s) checked, {len(rep['violations'])} violation(s)")
    return rep["exit"]


if __name__ == "__main__":
    sys.exit(main())
