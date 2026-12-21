# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Staged-file scanner shared by the commit gate (Kiro PreToolUse) and the git pre-commit hook.

Checks, in order, for every staged file:
  1. secrets       credential-shaped strings (cloud keys, private keys, chat/forge tokens)
  2. contact PII   email addresses outside the allowed example domains
  3. pii label     markdown under a configured "brain dir" must carry frontmatter `pii: none`;
                   a missing label or pii: low|high blocks (label-based, fail closed)
  4. custom        optional extra regexes (for example career/HR keywords) from config

Config: config/commit-gate.json (all optional)
  {"brain_dirs": ["brain/**", "knowledgebases/", "people/"], "allowed_email_domains": ["example.com"],
   "extra_block_patterns": [], "skip_paths": ["tests/fixtures/"]}
  A brain_dirs entry is a path prefix ("people/") or a glob ("brain/**", "notes/*.md").

CLI:  python3 hooks/lib/scan.py --staged [--repo DIR]    exit 1 on findings (git hook contract)
Stdlib only.

---
type: code
kind: lib
purpose: Staged-file scanner shared by the commit gate and the git pre-commit hook
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

SECRET_PATTERNS = [
    ("cloud access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("forge token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("chat token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("api secret key", re.compile(r"\bsk-[A-Za-z0-9]{32,}\b")),
    ("secret assignment", re.compile(
        r"(?i)\b(?:secret|password|passwd|api[_-]?key|token)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]")),
]
# Placeholders published in public cloud documentation; never treated as secrets.
DOC_PLACEHOLDERS = ("EXAMPLE", "<", "${", "xxxx", "XXXX")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
DEFAULT_EMAIL_DOMAINS = ["example.com", "example.org", "example.net"]
def frontmatter_block(text: str) -> Optional[str]:
    """The YAML frontmatter body of a markdown text, or None. Linear, no regex backtracking.

    Leading one-line HTML comments (for example a licence header) are skipped. The block opens
    with a line that is exactly '---' and closes at the next such line.
    """
    lines = text.splitlines()
    i = 0
    while i < len(lines) and lines[i].strip().startswith("<!--") and lines[i].strip().endswith("-->"):
        i += 1
    if i >= len(lines) or lines[i].strip() != "---":
        return None
    for j in range(i + 1, len(lines)):
        if lines[j].strip() == "---":
            return "\n".join(lines[i + 1:j])
    return None


def load_config(repo: Path) -> Dict:
    base = os.environ.get("HARNESS_CONFIG_DIR")
    candidates = [Path(base) / "config/commit-gate.json"] if base else []
    candidates += [repo / "config/commit-gate.json"]
    for p in candidates:
        if p.exists():
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
    return {}


def in_brain_dir(rel: str, dirs) -> bool:
    """True when rel is under a brain dir: a prefix ("people/") or a glob ("brain/**")."""
    for d in dirs or []:
        if any(ch in d for ch in "*?["):
            base = d.split("*", 1)[0].split("?", 1)[0].split("[", 1)[0]
            if (d.endswith("/**") and rel.startswith(base)) or fnmatch.fnmatch(rel, d):
                return True
        elif rel.startswith(d):
            return True
    return False


def redact(text: str) -> str:
    """Replace credential-shaped strings and every email address before text is logged.

    Used by the observation/prompt capture hooks and learning/observe.py (threat T010).
    Best-effort: it only knows the SECRET_PATTERNS above.
    """
    if not text:
        return text
    for label, rx in SECRET_PATTERNS:
        text = rx.sub(f"[REDACTED {label}]", text)
    return EMAIL.sub("[email]", text)


def scan_text(rel: str, text: str, cfg: Dict, only: Optional[set] = None) -> List[str]:
    """Findings for one file. `only`: line numbers to judge (added lines); None = every line.
    The brain-note pii label is always checked on the whole file."""
    findings: List[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if only is not None and lineno not in only:
            continue
        for label, rx in SECRET_PATTERNS:
            m = rx.search(line)
            if m and not any(ph in m.group(0) for ph in DOC_PLACEHOLDERS):
                findings.append(f"{rel}:{lineno}: {label}")
        allowed = cfg.get("allowed_email_domains") or DEFAULT_EMAIL_DOMAINS
        check_email = cfg.get("email_check", "brain") == "all" or in_brain_dir(rel, cfg.get("brain_dirs"))
        for m in (EMAIL.finditer(line) if check_email else ()):
            dom = m.group(1).lower()
            if not any(dom == a or dom.endswith("." + a) for a in allowed):
                findings.append(f"{rel}:{lineno}: email address outside allowed domains ({dom})")
        for rx in cfg.get("extra_block_patterns") or []:
            if re.search(rx, line):
                findings.append(f"{rel}:{lineno}: matches extra_block_patterns {rx!r}")
    if rel.endswith(".md") and in_brain_dir(rel, cfg.get("brain_dirs")):
        fm = frontmatter_block(text)
        label = None
        if fm is not None:
            m = re.search(r"^pii:\s*(\S+)", fm, re.M)
            label = m.group(1).strip("'\"") if m else None
        if label != "none":
            findings.append(f"{rel}: brain note needs frontmatter 'pii: none' to be committed "
                            f"(found {label!r})")
    return findings


def added_lines(repo: Path, rel: str) -> Optional[set]:
    """Line numbers this commit adds to a MODIFIED file (from `git diff --cached -U0`), or None
    when the whole file must be judged: new, renamed or binary files, or a diff we cannot parse
    (fail closed). Judging only added lines stops an old, already-reviewed line from blocking every
    later edit to the same file."""
    st = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--no-ext-diff", "--no-textconv", "--name-status", "--", rel],
                        capture_output=True, text=True, check=True).stdout.split()
    if not st or st[0] != "M":
        return None
    out = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--no-ext-diff", "--no-textconv", "-U0", "--no-color", "--", rel],
                         capture_output=True, text=True, check=True).stdout
    if "Binary files" in out:
        return None
    lines: set = set()
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", out, re.M):
        start, count = int(m.group(1)), int(m.group(2) or 1)
        lines.update(range(start, start + count))
    return lines if "@@" in out else None


def staged_files(repo: Path) -> List[str]:
    out = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--no-ext-diff", "--no-textconv", "--name-only",
                          "--diff-filter=ACMR"], capture_output=True, text=True, check=True)
    return [f for f in out.stdout.splitlines() if f]


def staged_blob(repo: Path, rel: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), "show", f":{rel}"], capture_output=True,
                         check=True)
    return out.stdout.decode("utf-8", errors="replace")


def scan_staged(repo: Path) -> List[str]:
    cfg = load_config(repo)
    skip = cfg.get("skip_paths") or []
    findings: List[str] = []
    for rel in staged_files(repo):
        if any(rel.startswith(s) for s in skip):
            continue
        only = None if cfg.get("scan_whole_files") else added_lines(repo, rel)
        findings.extend(scan_text(rel, staged_blob(repo, rel), cfg, only))
    return findings


def main(argv: List[str]) -> int:
    repo = Path(argv[argv.index("--repo") + 1]) if "--repo" in argv else Path.cwd()
    try:
        findings = scan_staged(repo)
    except Exception as exc:  # noqa: BLE001 - fail closed
        print(f"[harness commit-gate] scan failed, blocking commit: {exc}", file=sys.stderr)
        return 1
    for f in findings:
        print(f"[harness commit-gate] {f}", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
