#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Code orphan detector: makes the verification gate's "wired" step a machine check.

A NEW public function or class in utils/ that nothing outside tests calls is an ORPHAN: a
capability that was built and tested but that no workflow, skill, hook or other module ever
reaches. "It has a passing test" is not a caller.

What counts as wired (a consumer), other than the defining file:
  - any non-test .py or .sh file that names the symbol (prose in comments and docstrings is
    ignored; string literals count, because code often runs code from strings)
  - an agent-executed .md: workflows/, prompts/, .kiro/skills/, .kiro/steering/ (docs/ and brain
    notes describe code, they do not run it)
  - a different symbol in the same file that uses it (internal composition)
  - a `Called by:` line in the symbol's docstring that names a token found elsewhere

Exempt: _private names, `main`, and functions decorated with a name containing "tool"
(framework-invoked). Known pre-existing orphans can be listed as `file:symbol` lines in
config/orphan-baseline.txt; only NEW orphans fail.

Usage:
    python3 utils/orphan_detector.py utils/foo.py [utils/bar.py ...]
    python3 utils/orphan_detector.py --staged       # staged utils/*.py (pre-commit)
    python3 utils/orphan_detector.py --audit        # whole utils/ tree
    python3 utils/orphan_detector.py --changed-only --staged   # fast: only def/class lines the staged diff adds
    python3 utils/orphan_detector.py --root <dir> ...

--changed-only checks only public symbols whose def or class line is ADDED in the staged diff (a new function
or a rename; a body edit adds no def line) and looks callers up with `git grep`, so a commit that adds no
public symbol does no repository scan. If a file's diff cannot be read, that file gets the full check. If
`git grep` itself fails, the symbol is treated as wired (the fast path never blocks on a tool failure); use
the default mode or --audit when you need the strict answer. --audit also reports how many findings the
baseline hides. Reads of file text are cached per path and modification time.
Exit 1 if an orphan is found, else 0. Stdlib only. Git runs as the literal program `git`, list-form argv.
Called by: workflows/verification-gate.md (gate 4), the coder profile, tests/test_quality_utils.py,
tests/test_orphan_detector.py

---
type: code
kind: cli
purpose: Machine check that a new public function or class in utils/ has a real non-test caller
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/verification-gate]
called_by: [tests/test_quality_utils.py, tests/test_orphan_detector.py]
---
"""
from __future__ import annotations

import argparse
import ast
import io
import os
import re
import subprocess
import sys
import tokenize
from pathlib import Path

DEFAULT_ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
EXEMPT_NAMES = {"main"}
TEST_MARKERS = ("tests/", "/test_", "conftest")
EXECUTABLE_MD = ("workflows/", "prompts/", ".kiro/skills/", ".kiro/steering/", ".kiro/prompts/")
PRUNE = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", "build", "dist",
         "tmp", "logs", "examples"}
SUFFIXES = (".py", ".md", ".sh")
TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


_TEXT_CACHE: dict[tuple[str, float], str] = {}


def code_text(path: Path) -> str:
    """strip_prose of a file, cached per (path, mtime) so repeated lookups do not re-tokenize it."""
    try:
        key = (str(path), path.stat().st_mtime)
    except OSError:
        key = None
    if key is not None and key in _TEXT_CACHE:
        return _TEXT_CACHE[key]
    out = strip_prose(path.read_text(), path.suffix)
    if key is not None:
        _TEXT_CACHE[key] = out
    return out


def strip_prose(text: str, suffix: str) -> str:
    """Return the text a caller search may match: for .py, comments and docstrings removed."""
    if suffix != ".py":
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    doc_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if (body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                doc_lines.update(range(body[0].lineno, (body[0].end_lineno or body[0].lineno) + 1))
    lines = text.splitlines(keepends=True)
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                r, c = tok.start
                lines[r - 1] = lines[r - 1][:c] + "\n"
    except (tokenize.TokenError, IndentationError):
        pass
    return "".join(ln for i, ln in enumerate(lines, 1) if i not in doc_lines)


def counts_as_consumer(rel: str) -> bool:
    """True if a file at repo-relative path `rel` can be a real caller."""
    if rel.endswith(".md"):
        return rel.startswith(EXECUTABLE_MD)
    if rel.endswith(".sh"):
        return True
    return not any(m in rel for m in TEST_MARKERS)


def public_symbols(pyfile: Path) -> list[dict]:
    """Top-level public functions/classes in a file, minus exemptions."""
    try:
        tree = ast.parse(pyfile.read_text())
    except (SyntaxError, OSError, UnicodeDecodeError):
        return []
    out = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if node.name.startswith("_") or node.name in EXEMPT_NAMES:
            continue
        if any("tool" in ast.dump(d).lower() for d in node.decorator_list):
            continue
        out.append({"symbol": node.name, "line": node.lineno, "doc": ast.get_docstring(node) or ""})
    return out


def build_index(root: Path) -> dict[str, dict[str, int]]:
    """One pass over the tree: {token: {repo-relative file: count}}."""
    index: dict[str, dict[str, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in PRUNE]
        for fn in filenames:
            if not fn.endswith(SUFFIXES):
                continue
            p = Path(dirpath) / fn
            rel = p.relative_to(root).as_posix()
            try:
                text = code_text(p)
            except (OSError, UnicodeDecodeError):
                continue
            counts: dict[str, int] = {}
            for tok in TOKEN_RE.findall(text):
                counts[tok] = counts.get(tok, 0) + 1
            for tok, n in counts.items():
                index.setdefault(tok, {})[rel] = n
    return index


def _wired(sym: dict, rel: str, index: dict, root: Path) -> bool:
    refs = index.get(sym["symbol"], {})
    if any(f != rel and counts_as_consumer(f) for f in refs):
        return True
    if refs.get(rel, 0) > 1:            # defined once + used by a sibling symbol
        return True
    cb = re.search(r"Called by:\s*(.+)", sym["doc"])
    if cb:   # the named consumer must exist: a real path, or an identifier used in another file
        for tok in re.findall(r"[A-Za-z_][\w./-]*", cb.group(1)):
            if "/" in tok or tok.endswith((".py", ".md", ".sh")):
                p = root / tok.rstrip(".,;")
                if p.exists() and counts_as_consumer(p.relative_to(root).as_posix()):
                    return True
            elif any(f != rel and counts_as_consumer(f) for f in index.get(tok, {})):
                return True
    return False


def find_orphans(files: list[str], root: Path = DEFAULT_ROOT, index: dict | None = None) -> list[dict]:
    """Orphan findings for repo-relative .py files: [{file, symbol, line}]."""
    root = Path(root)
    orphans: list[dict] = []
    for rel in files:
        p = root / rel
        if p.suffix != ".py" or not p.exists():
            continue
        for sym in public_symbols(p):
            if index is None:
                index = build_index(root)
            if not _wired(sym, Path(rel).as_posix(), index, root):
                orphans.append({"file": Path(rel).as_posix(), "symbol": sym["symbol"], "line": sym["line"]})
    return orphans


def audit(root: Path = DEFAULT_ROOT, scan_dir: str = "utils") -> list[dict]:
    """Whole-tree audit of scan_dir/*.py."""
    root = Path(root)
    files = [p.relative_to(root).as_posix() for p in sorted((root / scan_dir).rglob("*.py"))
             if not any(m in p.relative_to(root).as_posix() for m in TEST_MARKERS)]
    return find_orphans(files, root, build_index(root))


def load_baseline(root: Path) -> set[str]:
    """Known orphans (`file:symbol` per line) from config/orphan-baseline.txt, if present."""
    try:
        lines = (Path(root) / "config" / "orphan-baseline.txt").read_text().splitlines()
    except OSError:
        return set()
    return {ln.strip() for ln in lines if ln.strip() and not ln.lstrip().startswith("#")}


def filter_baseline(orphans: list[dict], baseline: set[str]) -> tuple[list[dict], list[dict]]:
    """Split findings into (new, baselined). Only NEW orphans fail."""
    key = lambda o: f"{o['file']}:{o['symbol']}"  # noqa: E731
    return [o for o in orphans if key(o) not in baseline], [o for o in orphans if key(o) in baseline]


_TOP_DEF_RE = re.compile(r"^\+(?:async\s+def|def|class)\s+([A-Za-z_][A-Za-z0-9_]*)")


def changed_public_symbols(diff_text: str, pyfile: Path) -> list[dict]:
    """Public top-level symbols of pyfile whose def or class line is added in a zero-context diff."""
    added = {m.group(1) for ln in diff_text.splitlines() if (m := _TOP_DEF_RE.match(ln))}
    return [s for s in public_symbols(pyfile) if s["symbol"] in added]


def _same_file_caller(symbol: str, rel: str, root: Path) -> bool:
    """True when another line of the defining file (prose stripped) uses the symbol."""
    pat = re.compile(rf"\b{re.escape(symbol)}\b")
    try:
        lines = code_text(root / rel).splitlines()
    except (OSError, UnicodeDecodeError):
        return False
    return sum(1 for ln in lines if pat.search(ln)) > 1


def _staged_diff(rel: str, root: Path) -> str | None:
    """Zero-context staged diff of one file, or None when git cannot give it."""
    try:
        r = subprocess.run(["git", "diff", "--cached", "-U0", "--", rel], cwd=root,
                           capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _grep_external_caller(symbol: str, rel: str, root: Path) -> bool:
    """True when `git grep` finds a real consumer of symbol outside the defining file.

    Hits are then filtered with the same rules as the full index: prose stripped, tests ignored,
    only agent-executed .md counts, pruned folders skipped. A git failure returns True (fail open).
    """
    try:
        r = subprocess.run(["git", "grep", "-l", "-w", "-F", "--untracked", "-e", symbol, "--",
                            "*.py", "*.md", "*.sh"], cwd=root, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return True
    if r.returncode not in (0, 1):
        return True
    pat = re.compile(rf"\b{re.escape(symbol)}\b")
    for hit in r.stdout.splitlines():
        if hit == rel or not counts_as_consumer(hit) or PRUNE & set(Path(hit).parts[:-1]):
            continue
        try:
            if pat.search(code_text(root / hit)):
                return True
        except (OSError, UnicodeDecodeError):
            continue
    return False


def find_changed_orphans(files: list[str], root: Path = DEFAULT_ROOT, diff_getter=None) -> list[dict]:
    """Orphans among the symbols whose def/class line the staged diff adds (the fast commit check)."""
    root = Path(root)
    diff_getter = diff_getter or (lambda rel: _staged_diff(rel, root))
    out: list[dict] = []
    for rel in files:
        p = root / rel
        if p.suffix != ".py" or not p.exists():
            continue
        diff = diff_getter(rel)
        if diff is None:
            out += find_orphans([rel], root)
            continue
        for sym in changed_public_symbols(diff, p):
            if _same_file_caller(sym["symbol"], rel, root):
                continue
            if not _grep_external_caller(sym["symbol"], rel, root) and not _called_by_named(sym, rel, root):
                out.append({"file": Path(rel).as_posix(), "symbol": sym["symbol"], "line": sym["line"]})
    return out


def _called_by_named(sym: dict, rel: str, root: Path) -> bool:
    """True when the docstring's `Called by:` line names an existing consumer file."""
    cb = re.search(r"Called by:\s*(.+)", sym["doc"])
    for tok in re.findall(r"[A-Za-z_][\w./-]*", cb.group(1)) if cb else []:
        if "/" in tok or tok.endswith((".py", ".md", ".sh")):
            q = root / tok.rstrip(".,;")
            if q.exists() and counts_as_consumer(q.relative_to(root).as_posix()):
                return True
    return False


def staged_files(root: Path) -> list[str]:
    """Staged (added/copied/modified) utils/*.py files, or [] when git is unavailable."""
    try:
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
                             cwd=root, capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [f for f in out.splitlines() if f.startswith("utils/") and f.endswith(".py")
            and not any(m in f for m in TEST_MARKERS)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Code orphan detector (verification gate 4: wired)")
    ap.add_argument("files", nargs="*", help="repo-relative utils/*.py files")
    ap.add_argument("--staged", action="store_true", help="check staged utils/*.py")
    ap.add_argument("--audit", action="store_true", help="whole utils/ tree")
    ap.add_argument("--changed-only", action="store_true",
                    help="only symbols whose def/class line is added in the staged diff")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="repository root")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    if a.audit:
        found = audit(root)
    else:
        files = staged_files(root) if a.staged else a.files
        if not files:
            print("orphan_detector: no files to check")
            return 0
        found = find_changed_orphans(files, root) if a.changed_only else find_orphans(files, root)
    new, known = filter_baseline(found, load_baseline(root))
    if known:
        print(f"orphan_detector: {len(known)} baselined orphan(s) in config/orphan-baseline.txt")
    if new:
        print("ORPHANED (public symbol with no non-test caller, gate 4 FAIL):")
        for o in new:
            print(f"  {o['file']}:{o['line']}  {o['symbol']}")
        return 1
    print("orphan_detector: all public symbols checked are wired")
    return 0


if __name__ == "__main__":
    sys.exit(main())
