#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Header check: every code file declares what it is for and how sensitive its data is; code directories have a README.

    python3 utils/headercheck.py check [PATH...] [--staged] [--baseline FILE] [--root DIR] [--config FILE]
    python3 utils/headercheck.py baseline --write FILE [PATH...] [--root DIR] [--config FILE]
    python3 utils/headercheck.py show PATH
Exit codes: 0 clean (known violations do not count), 1 new violations, 3 bad arguments.

Header formats: Python = module docstring (read with ast, never imported); shell = the leading `#`
comment block after the shebang; JS and TS = the leading block comment. Inside, a metadata block sits
between two lines holding only `---`, as `key: value` lines (a value may be an inline list `[a, b]`).
Leading licence comment lines (SAMPLE CODE, Copyright or SPDX, `#` or `//`) before the block are skipped, and a README may
have blank lines, `<!-- -->` comments or a `> ... SAMPLE CODE ...` banner above its front matter (a stamper adds these).
File rules: no-header, no-metadata, unparseable, missing-key:<k>, bad-value:<k>, purpose-empty,
purpose-long (over 160 characters). A missing or invalid `pii` (missing-key:pii, bad-value:pii) is
always fatal and never baselined. Directory rules (a directory that holds a code file): dir-no-readme,
dir-no-frontmatter, dir-missing-key:<k>, dir-bad-value:<k>, dir-no-section (the heading named by
`dir_section`). Output: `path:line rule message`, sorted, then a count line.
--staged checks only staged added or modified files (`git diff --cached`, list-form argv) and their
directories. A baseline is a JSON list of `path:rule` strings: matching violations print as known.
A directory holding the opt-out file (default .headercheck-off) is skipped with a one-line notice.
Read-only except `baseline --write`. Config: config/headercheck.json under --root, else built-in defaults.
Called by: a pre-commit hook or CI step (README example), tests/test_headercheck.py. Stdlib only.

---
type: code
kind: cli
purpose: Check code file metadata headers and directory READMEs, with a baseline so old code can adopt it
status: active
pii: none
tags: [scope/utils, topic/code-metadata, topic/commit-gate]
called_by: [tests/test_headercheck.py]
---
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULTS = {
    "code_suffixes": [".py", ".sh", ".js", ".ts"],
    "required_keys": ["type", "kind", "purpose", "status", "pii"],
    "allowed_status": ["active", "draft", "deprecated"],
    "allowed_pii": ["none", "low", "high"],
    "dir_required_keys": ["type", "purpose", "status", "pii"],
    "dir_section": "Why this exists",
    "exclude_globs": [".git/*", "*/.git/*", "*/__pycache__/*", "__pycache__/*", "node_modules/*",
                      "*/node_modules/*", ".venv/*", "*/.venv/*"],
    "opt_out_file": ".headercheck-off",
}
PURPOSE_MAX = 160
FATAL = ("missing-key:pii", "bad-value:pii")
_KV = re.compile(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$")
_LICENCE_MARK = ("SAMPLE CODE", "Copyright (c)", "SPDX-License-Identifier")


class BadArgs(Exception):
    """Bad argument; the CLI maps it to exit 3."""


def load_config(root: Path, path: str | None) -> dict:
    """Config over defaults. Called by: main."""
    cfg = dict(DEFAULTS)
    p = Path(path) if path else root / "config" / "headercheck.json"
    if path and not p.is_file():
        raise BadArgs(f"config not found: {p}")
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise BadArgs(f"{p}: malformed JSON ({e})") from None
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    return cfg


# ----------------------------------------------------------------------------- parsing
def parse_meta(lines: list[str]) -> tuple[dict | None, int]:
    """Parse the first `---` ... `---` block of `lines` as key: value. Returns (dict, index of the opening
    line) or (None, -1). Called by: header_of, readme_meta."""
    marks = [i for i, ln in enumerate(lines) if ln.strip() == "---"]
    if len(marks) < 2:
        return None, -1
    meta: dict = {}
    for ln in lines[marks[0] + 1:marks[1]]:
        m = _KV.match(ln.strip())
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val.startswith("[") and val.endswith("]"):
            meta[key] = [x.strip().strip("'\"") for x in val[1:-1].split(",") if x.strip()]
        else:
            meta[key] = val.strip("'\"") if len(val) > 1 and val[0] == val[-1] and val[0] in "'\"" else val
    return meta, marks[0]


def _skip_licence(lines: list[str], i: int, prefix: str) -> int:
    """Index after leading licence comment lines (`prefix` + a SAMPLE CODE, Copyright or SPDX line), plus the
    blank lines right after them. One pass, no regex. Returns i unchanged when there is none. Called by:
    _hash_block, _js_block."""
    j = i
    while j < len(lines) and lines[j].lstrip().startswith(prefix) and any(m in lines[j] for m in _LICENCE_MARK):
        j += 1
    if j == i:
        return i
    while j < len(lines) and not lines[j].strip():
        j += 1
    return j


def readme_lead(lines: list[str]) -> int:
    """Index of the README line that should open the front matter: blank lines, `<!-- ... -->` comment
    blocks and a `> ... SAMPLE CODE ...` banner line before it are skipped (the Security Loop stamper puts
    that banner above the front matter). One pass over the lines, no regex, so it is linear. A comment
    that never closes skips nothing (returns 0). Called by: check_dir."""
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if not s or (s.startswith(">") and "SAMPLE CODE" in s):
            i += 1
        elif s.startswith("<!--"):
            while i < n and "-->" not in lines[i]:
                i += 1
            if i >= n:
                return 0
            i += 1
        else:
            break
    return i


def _hash_block(text: str) -> tuple[list[str], int]:
    lines = text.splitlines()
    i = 1 if lines and lines[0].startswith("#!") else 0
    i = _skip_licence(lines, i, "#")
    block, start = [], i
    while i < len(lines) and lines[i].lstrip().startswith("#"):
        block.append(re.sub(r"^\s*#\s?", "", lines[i]))
        i += 1
    return block, start


def _js_block(text: str) -> tuple[list[str], int]:
    lines = text.splitlines()
    i = 1 if lines and lines[0].startswith("#!") else 0
    i = _skip_licence(lines, i, "//")
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines) or not lines[i].lstrip().startswith("/*"):
        return [], 0
    start, out = i, []
    while i < len(lines):
        ln = lines[i]
        if i == start:
            ln = ln.lstrip()[2:].lstrip("*")
        done = "*/" in ln
        if done:
            ln = ln.split("*/")[0]
        out.append(re.sub(r"^\s*\*\s?", "", ln) if i != start else ln.strip())
        i += 1
        if done:
            break
    return out, start


def header_of(path: Path) -> tuple[str, dict | None, int]:
    """(state, metadata, line) with state one of ok, no-header, no-metadata, unparseable. Called by: check_file, show."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "unparseable", None, 1
    if path.suffix == ".py":
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError) as e:
            return "unparseable", None, int(getattr(e, "lineno", 1) or 1)
        doc = ast.get_docstring(tree, clean=False)
        if doc is None:
            return "no-header", None, 1
        base = tree.body[0].lineno
        lines = doc.splitlines()
    elif path.suffix in (".js", ".ts"):
        lines, base = _js_block(text)
        base += 1
        if not lines:
            return "no-header", None, 1
    else:
        lines, base = _hash_block(text)
        base += 1
        if not lines:
            return "no-header", None, 1
    meta, idx = parse_meta(lines)
    if meta is None:
        return "no-metadata", None, base
    return "ok", meta, base + idx


def check_file(path: Path, rel: str, cfg: dict) -> list[tuple[str, int, str, str]]:
    """Violations (path, line, rule, message) for one code file. Called by: run_check."""
    state, meta, line = header_of(path)
    if state == "unparseable":
        return [(rel, line, "unparseable", "file cannot be parsed, so its header cannot be read")]
    if state == "no-header":
        return [(rel, 1, "no-header", "no leading docstring or comment block")]
    if state == "no-metadata":
        return [(rel, line, "no-metadata", "header has no --- metadata block")]
    out = []
    for k in cfg["required_keys"]:
        v = meta.get(k)
        if v in (None, "", []):
            if k == "purpose":
                out.append((rel, line, "purpose-empty" if k in meta else "missing-key:purpose", "purpose is missing or empty"))
            else:
                out.append((rel, line, f"missing-key:{k}", f"required key {k} is missing or empty"))
    for k, allowed in (("status", cfg["allowed_status"]), ("pii", cfg["allowed_pii"])):
        v = meta.get(k)
        if v not in (None, "", []) and v not in allowed:
            out.append((rel, line, f"bad-value:{k}", f"{k}: {v!r} is not one of {', '.join(allowed)}"))
    p = meta.get("purpose")
    if isinstance(p, str) and len(p) > PURPOSE_MAX:
        out.append((rel, line, "purpose-long", f"purpose is {len(p)} characters, limit {PURPOSE_MAX}"))
    return out


def check_dir(d: Path, rel: str, cfg: dict) -> list[tuple[str, int, str, str]]:
    """Violations for a directory that holds code. Called by: run_check."""
    rp = f"{rel}/README.md" if rel != "." else "README.md"
    readme = d / "README.md"
    if not readme.is_file():
        return [(rp, 1, "dir-no-readme", "directory holds code but has no README.md")]
    text = readme.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    out = []
    meta = None
    lead = readme_lead(lines)
    if lead < len(lines) and lines[lead].strip() == "---":
        meta, _ = parse_meta(lines[lead:])
    if meta is None:
        out.append((rp, 1, "dir-no-frontmatter", "README has no front matter"))
    else:
        for k in cfg["dir_required_keys"]:
            if meta.get(k) in (None, "", []):
                out.append((rp, 1, f"dir-missing-key:{k}", f"front matter key {k} is missing or empty"))
        for k, allowed in (("status", cfg["allowed_status"]), ("pii", cfg["allowed_pii"])):
            v = meta.get(k)
            if v not in (None, "", []) and v not in allowed:
                out.append((rp, 1, f"dir-bad-value:{k}", f"{k}: {v!r} is not one of {', '.join(allowed)}"))
    pat = re.compile(r"^#{1,6}\s+" + re.escape(cfg["dir_section"]) + r"\s*$", re.IGNORECASE | re.MULTILINE)
    if not pat.search(text):
        out.append((rp, 1, "dir-no-section", f"README lacks a '{cfg['dir_section']}' heading"))
    return out


# ----------------------------------------------------------------------------- collection
def _excluded(rel: str, cfg: dict) -> bool:
    return any(fnmatch.fnmatch(rel, g) for g in cfg["exclude_globs"])


def _rel(p: Path, root: Path) -> str:
    return p.resolve().relative_to(root.resolve()).as_posix() or "."


def _opted_out(d: Path, root: Path, cfg: dict) -> Path | None:
    """The opt-out file at d or an ancestor below root, if any. Called by: collect."""
    root = root.resolve()
    cur = d.resolve()
    while True:
        if (cur / cfg["opt_out_file"]).exists():
            return cur
        if cur == root or root not in cur.parents:
            return None
        cur = cur.parent


def collect(paths: list[Path], root: Path, cfg: dict, notices: list[str]) -> set[Path]:
    """Code files under the given files and directories. Called by: run_check."""
    files: set[Path] = set()
    suffixes = tuple(cfg["code_suffixes"])
    for p in paths:
        p = p if p.is_absolute() else root / p
        if p.is_file():
            if p.suffix in suffixes and not _excluded(_rel(p, root), cfg):
                skip = _opted_out(p.parent, root, cfg)
                if skip is None:
                    files.add(p.resolve())
                else:
                    notices.append(f"skipped {_rel(skip, root)}: opt-out file {cfg['opt_out_file']}")
            continue
        for cur, dirs, names in os.walk(p):
            cp = Path(cur)
            dirs[:] = sorted(d for d in dirs if not _excluded(_rel(cp / d, root) + "/x", cfg)
                             and not _excluded(_rel(cp / d, root), cfg))
            if (cp / cfg["opt_out_file"]).exists():
                notices.append(f"skipped {_rel(cp, root)}: opt-out file {cfg['opt_out_file']}")
                dirs[:] = []
                continue
            for n in sorted(names):
                f = cp / n
                if f.suffix in suffixes and not _excluded(_rel(f, root), cfg):
                    files.add(f.resolve())
    return files


def staged_files(root: Path) -> list[Path]:
    """Staged added or modified paths. Called by: run_check."""
    try:
        r = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--name-only", "--diff-filter=AM"],
                           capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise BadArgs(f"git failed: {e}") from None
    if r.returncode != 0:
        raise BadArgs("git diff --cached failed: " + r.stderr.strip()[:120])
    return [root / ln for ln in r.stdout.splitlines() if ln.strip()]


def run_check(root: Path, cfg: dict, paths: list[str], staged: bool) -> tuple[list, list[str]]:
    """(violations sorted, notices). Called by: main."""
    notices: list[str] = []
    if staged:
        sp = [p for p in staged_files(root) if p.exists()]
        files = collect(sp, root, cfg, notices)
    else:
        files = collect([Path(p) for p in (paths or ["."])], root, cfg, notices)
    viol = []
    for f in sorted(files):
        viol += check_file(f, _rel(f, root), cfg)
    for d in sorted({f.parent for f in files}):
        viol += check_dir(d, _rel(d, root), cfg)
    return sorted(viol), notices


# ----------------------------------------------------------------------------- CLI
def load_baseline(path: str | None) -> set[str]:
    """Known `path:rule` strings. Called by: main."""
    if not path:
        return set()
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BadArgs(f"baseline unreadable: {e}") from None
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise BadArgs("baseline must be a JSON list of path:rule strings")
    return set(data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="headercheck")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "baseline"):
        p = sub.add_parser(name)
        p.add_argument("paths", nargs="*")
        p.add_argument("--root", default=".")
        p.add_argument("--config", default=None)
        if name == "check":
            p.add_argument("--staged", action="store_true")
            p.add_argument("--baseline", default=None)
        else:
            p.add_argument("--write", required=True)
    sh = sub.add_parser("show")
    sh.add_argument("path")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        if a.cmd == "show":
            p = Path(a.path)
            if not p.is_file():
                raise BadArgs(f"not a file: {p}")
            state, meta, line = header_of(p)
            print(json.dumps({"path": str(p), "state": state, "line": line, "meta": meta}, indent=2))
            return 0 if state == "ok" else 1
        root = Path(a.root).resolve()
        cfg = load_config(root, a.config)
        viol, notices = run_check(root, cfg, a.paths, getattr(a, "staged", False))
        for n in notices:
            print(n)
        if a.cmd == "baseline":
            keys = sorted({f"{p}:{r}" for p, _l, r, _m in viol if r not in FATAL})
            Path(a.write).write_text(json.dumps(keys, indent=2) + "\n", encoding="utf-8")
            print(f"baseline: {len(keys)} violation(s) recorded in {a.write}")
            return 0
        known_set = load_baseline(a.baseline)
        new = known = 0
        for p, line, rule, msg in viol:
            is_known = rule not in FATAL and f"{p}:{rule}" in known_set
            known += is_known
            new += not is_known
            print(f"{p}:{line} {rule} {msg}" + (" [known]" if is_known else ""))
        print(f"headercheck: {new} new, {known} known")
        return 1 if new else 0
    except BadArgs as e:
        print(f"headercheck: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
