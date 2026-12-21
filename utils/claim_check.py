#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Claim check: find 'pushed', 'committed', 'created' and 'merged' claims in a text and verify them against a git repo.

    python3 utils/claim_check.py --repo . --text "Committed abc1234 and pushed to `feature/x`."
    python3 utils/claim_check.py --repo . --file reply.txt [--json] [--enforce]

Verdicts: verified (git or the disk agrees), unverified (git or the disk disagrees) and not-checkable
(nothing to check against: no remote, no name or hash, a path outside the repo, an answer that did not
arrive). Shadow by default: the exit code is 0 whatever the verdicts. `--enforce` exits 1 when any claim is
unverified. Sentences that are negated, in the future, conditional or questions are skipped, and so are
code fences and quoted lines. Checks: committed = the named hash exists, or the named file has a commit;
pushed = a configured remote's branch tip equals or contains HEAD (or the named hash), asked with
`git ls-remote` (15 s timeout) and only when a remote is configured; created = each named path exists
inside the repo; merged = the named branch or hash is an ancestor of main or master.
Names taken from the text are validated before they reach git (no leading dash, plain ref characters), and
git always runs as a list-form argument vector with no shell.
Limit: a claim about work in another repo reads as unverified or not-checkable here.

---
type: code
kind: cli
purpose: Verify completion claims in a text against git history, the remote and the disk, in shadow by default
status: active
date: 2026-12-10
pii: none
tags: [scope/utils, topic/verification, topic/fail-loud]
called_by: [smoke.py, tests/test_claim_check.py]
---
Called by: smoke.py (claim_check check), tests/test_claim_check.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

VERIFIED, UNVERIFIED, NOT_CHECKABLE = "verified", "unverified", "not-checkable"
CLAIM = re.compile(r"\b(pushed|committed|created|merged)\b", re.I)
SKIP = re.compile(r"\?|n't\b|\b(not|never|no|nothing|cannot|will|would|should|could|may|might|if|unless|once|until|"
                  r"whether|need|needs|before|ready to|about to|to (?:push|commit|create|merge))\b", re.I)
HASH = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
TICK = re.compile(r"`([^`\n]+)`")
BRANCH_CUE = re.compile(r"\b(?:branch|to|into|onto|from)\s+`?(?:origin/)?([A-Za-z0-9][\w./-]*)`?", re.I)
FILE_LIKE = re.compile(r"[\w-]+\.[A-Za-z0-9]{1,5}$|/")
REF_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
GIT_TIMEOUT = 15
STOP = {"the", "a", "an", "origin", "remote", "github", "gitlab"}


def git(repo: Path, *args: str) -> tuple[int | None, str]:
    """(returncode, stdout) of one git command. (None, "") when git cannot run or times out.

    Called by: the verifiers below.
    """
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                           timeout=GIT_TIMEOUT, stdin=subprocess.DEVNULL, env=env)
    except (subprocess.TimeoutExpired, OSError):
        return None, ""
    return r.returncode, r.stdout.strip()


def safe_ref(name: str) -> bool:
    """True for a plain ref or hash that cannot be read as a git option. Called by: extract, verifiers."""
    return bool(REF_OK.match(name)) and ".." not in name and not name.endswith("/")


def extract(text: str) -> list[dict]:
    """Claims as {kind, sentence, hashes, branches, files}. Called by: check_text."""
    out, fence = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if fence or line.lstrip().startswith(">"):
            continue
        for sent in re.split(r"(?<=[.!;])\s+|\s+-\s+|\s*\|\s*", line):
            kinds = list(dict.fromkeys(k.lower() for k in CLAIM.findall(sent)))
            if not kinds or SKIP.search(sent):
                continue
            hashes = HASH.findall(sent)
            branches = [b.rstrip(".,-") for b in BRANCH_CUE.findall(sent) if b.lower() not in STOP]
            ticks = [t for t in TICK.findall(sent)]
            files = [t for t in ticks if FILE_LIKE.search(t) and t not in branches and not t.startswith(("http", "//"))
                     and not HASH.fullmatch(t)]
            branches += [t for t in ticks if t not in files and not HASH.fullmatch(t) and REF_OK.match(t) and t not in branches]
            branches = [b for b in branches if b not in files]
            out += [{"kind": k, "sentence": sent.strip()[:200], "hashes": hashes, "branches": branches[:3], "files": files[:5]}
                    for k in kinds]
    return out


def _exists(repo: Path, rev: str) -> bool:
    return safe_ref(rev) and git(repo, "cat-file", "-e", f"{rev}^{{commit}}")[0] == 0


def _remote_tip(repo: Path, remote: str, branch: str) -> tuple[str, str | None]:
    """('tip', sha) | ('missing', None) | ('blind', None). Called by: _pushed."""
    rc, out = git(repo, "ls-remote", remote, f"refs/heads/{branch}")
    if rc is None or rc != 0:
        return "blind", None
    return ("tip", out.split()[0]) if out else ("missing", None)


def _pushed(repo: Path, c: dict) -> tuple[str, str]:
    rc, remotes = git(repo, "remote")
    names = remotes.split() if rc == 0 else []
    if not names:
        return NOT_CHECKABLE, "no remote configured"
    rc, head_branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    branch = c["branches"][0] if c["branches"] else (head_branch if rc == 0 and head_branch != "HEAD" else "")
    if not branch or not safe_ref(branch):
        return NOT_CHECKABLE, "no branch to check"
    target = c["hashes"][0] if c["hashes"] else "HEAD"
    if not _exists(repo, target) and target != "HEAD":
        return UNVERIFIED, f"unknown commit {target[:12]}"
    rc, sha = git(repo, "rev-parse", target)
    if rc != 0:
        return NOT_CHECKABLE, "cannot resolve the commit"
    answered, missing = False, []
    for remote in names:
        kind, tip = _remote_tip(repo, remote, branch)
        if kind == "blind":
            continue
        answered = True
        if kind == "missing":
            missing.append(remote)
            continue
        if tip == sha:
            return VERIFIED, f"{branch} on {remote} is at the commit"
        if _exists(repo, tip):
            if git(repo, "merge-base", "--is-ancestor", sha, tip)[0] == 0:
                return VERIFIED, f"{branch} on {remote} contains the commit"
        else:
            return NOT_CHECKABLE, f"{remote} tip is not fetched, cannot compare"
    if not answered:
        return NOT_CHECKABLE, "no remote answered"
    return UNVERIFIED, (f"branch {branch} not on {', '.join(missing)}" if missing else f"commit not on {branch} of any remote")


def _committed(repo: Path, c: dict) -> tuple[str, str]:
    if c["hashes"]:
        gone = [h for h in c["hashes"] if not _exists(repo, h)]
        return (UNVERIFIED, f"no such commit {gone[0][:12]}") if gone else (VERIFIED, "commit exists")
    files = [f for f in c["files"] if _inside(repo, f)]
    if files:
        for f in files:
            rc, out = git(repo, "log", "-1", "--format=%h", "--", f)
            if rc is None:
                return NOT_CHECKABLE, "git did not answer"
            if not out:
                return UNVERIFIED, f"no commit touches {f}"
        return VERIFIED, "named files have commits"
    return NOT_CHECKABLE, "no hash or file named"


def _inside(repo: Path, rel: str) -> bool:
    try:
        (Path(repo).resolve() / rel).resolve().relative_to(Path(repo).resolve())
        return not Path(rel).is_absolute()
    except ValueError:
        return False


def _created(repo: Path, c: dict) -> tuple[str, str]:
    if not c["files"]:
        return NOT_CHECKABLE, "no file named"
    if not all(_inside(repo, f) for f in c["files"]):
        return NOT_CHECKABLE, "a named path is outside the repo"
    missing = [f for f in c["files"] if not (Path(repo) / f).exists()]
    return (UNVERIFIED, f"missing {missing[0]}") if missing else (VERIFIED, "paths exist")


def _merged(repo: Path, c: dict) -> tuple[str, str]:
    subjects = c["hashes"][:1] or c["branches"][:1] or c["files"][:1]  # a slash name in backticks reads as a file
    if not subjects:
        return NOT_CHECKABLE, "no branch or hash named"
    base = next((b for b in ("main", "master") if git(repo, "rev-parse", "--verify", "-q", b)[0] == 0), None)
    if base is None:
        return NOT_CHECKABLE, "no main or master branch"
    subject = subjects[0]
    if not safe_ref(subject) or git(repo, "rev-parse", "--verify", "-q", f"{subject}^{{commit}}")[0] != 0:
        return NOT_CHECKABLE, f"{subject} is not a local ref or commit"
    rc = git(repo, "merge-base", "--is-ancestor", subject, base)[0]
    if rc is None:
        return NOT_CHECKABLE, "git did not answer"
    return (VERIFIED, f"in {base}") if rc == 0 else (UNVERIFIED, f"not an ancestor of {base}")


VERIFIERS = {"pushed": _pushed, "committed": _committed, "created": _created, "merged": _merged}


def check_text(text: str, repo: Path) -> list[dict]:
    """Extract and verify every claim. Called by: main, tests/test_claim_check.py."""
    repo = Path(repo)
    if git(repo, "rev-parse", "--git-dir")[0] != 0:
        return [{"kind": c["kind"], "sentence": c["sentence"], "verdict": NOT_CHECKABLE, "why": "not a git repo"}
                for c in extract(text)]
    out = []
    for c in extract(text):
        verdict, why = VERIFIERS[c["kind"]](repo, c)
        out.append({"kind": c["kind"], "sentence": c["sentence"], "verdict": verdict, "why": why})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify completion claims against git (shadow by default)")
    ap.add_argument("--repo", default=".")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text")
    src.add_argument("--file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--enforce", action="store_true", help="exit 1 when a claim is unverified")
    a = ap.parse_args(argv)
    text = a.text if a.text is not None else (sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8"))
    results = check_text(text, Path(a.repo))
    if a.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"{r['verdict']:14} {r['kind']:9} {r['why']}  | {r['sentence'][:80]}")
        if not results:
            print("no claims found")
    return 1 if a.enforce and any(r["verdict"] == UNVERIFIED for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
