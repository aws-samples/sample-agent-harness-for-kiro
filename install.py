#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Install the starter harness into a project. Dry run by default; project scope only.

Usage:
  python3 install.py --profile assistant|coder [--target DIR] [--apply] [--manifest FILE]

Get the kit from a TAGGED release, not a moving branch, and compare it with that release's
<name>.MANIFEST.json (sha256 per file): `--manifest <name>.MANIFEST.json` refuses to install if
any kit file differs from the manifest.

What it does (only with --apply; otherwise it prints the plan and writes nothing):
  1. Copies .kiro/ (agents, hooks, skills, steering), hooks/, utils/, scripts/, learning/,
     tools/, config/, brain/ and gate-tools.json into the target project.
  2. Turns ON only the hooks, agents and skills your profile lists; every other hook ships with
     "enabled": false, and agents and skills outside the profile are copied to
     .kiro/agents-available/ and .kiro/skills-available/ (Kiro loads neither).
  3. Never overwrites a file you changed: an existing file with different content is kept, and
     the kit version is written next to it as <name>.kit-new for you to merge.
  4. COPIES the profile's git hooks (the pre-commit scan, both profiles) into .git/hooks/ if the target is
     a git repo and records their sha256. No symlink: a hook that links to a tracked file can be
     rewritten by any commit. An existing different hook is left alone and reported.
  5. Appends the kit's .gitignore entries (logs/, .harness/, tmp/, state/, .kiro/retro/,
     config/user.yaml, generated brain pulses such as brain/knowledgebases/*-pulse.md, ...) to the
     target .gitignore in every profile: missing lines only, nothing is removed.
  6. Writes .harness/install.json: profile, files and their sha256, the copied git hooks, and the
     sha256 of the gate code and config (hooks/**, gate-tools.json, config/*.json) that the commit
     and outbound gates compare before they let a commit or send through. Re-running --apply
     after you edit those files on purpose accepts the edit. A second run is otherwise a no-op.
Nothing is written outside the target directory. Nothing is sent anywhere.

Where files go: .kiro/ (agents, hooks, skills, steering), hooks/, utils/, scripts/, learning/,
tools/, config/, brain/, gate-tools.json, .harness/, .gitignore (appended), .git/hooks/.
Uninstall: python3 install.py --uninstall --target DIR [--apply] removes every file the install
wrote that you have not changed since (changed files are kept and listed), including an
unchanged copied git hook. Lines appended to .gitignore are kept, like logs/.

---
type: code
kind: cli
purpose: Install the starter harness into one project; dry run by default, project scope only
status: active
date: 2026-12-20
pii: none
tags: [scope/root, topic/cli]
---
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT / "hooks" / "lib"))
import integrity  # noqa: E402  (protected-file digests, shared with the gates)

PARTS = [".kiro", "hooks", "utils", "scripts", "learning", "tools", "config", "brain", "gate-tools.json",
         "docs/DEPENDENCIES.md"]
SKIP = {"__pycache__", ".pytest_cache", "MANIFEST.json"}
GITIGNORE_HEADER = "# Added by the agent harness installer (runtime state, never commit it)"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def plan(profile, target):
    prof = json.loads((KIT / "profiles" / f"{profile}.json").read_text())
    hooks_on = set(prof["hooks"]["enabled"] if isinstance(prof["hooks"], dict) else prof["hooks"])
    agents_on = set(prof["agents"]["enabled"] if isinstance(prof["agents"], dict) else prof["agents"])
    # Skills follow the same rule as agents: only the profile's are in .kiro/skills/ (which Kiro
    # loads); the rest go to .kiro/skills-available/. A profile without a skills list keeps them all.
    sk = prof.get("skills")
    skills_on = set(sk["enabled"]) if isinstance(sk, dict) and isinstance(sk.get("enabled"), list) else None
    steps = []
    for part in PARTS:
        src = KIT / part
        items = [src] if src.is_file() else [p for p in src.rglob("*") if p.is_file()]
        for p in items:
            if SKIP & set(p.parts):
                continue
            rel = p.relative_to(KIT)
            dst = target / rel
            data = p.read_bytes()
            if rel.parts[:2] == (".kiro", "hooks") and p.suffix == ".json":
                cfg = json.loads(data)
                for h in cfg.get("hooks", []):
                    h["enabled"] = p.stem in hooks_on
                data = (json.dumps(cfg, indent=2) + "\n").encode()
            if rel.parts[:2] == (".kiro", "agents") and p.suffix == ".json" and p.stem not in agents_on:
                dst = target / ".kiro" / "agents-available" / p.name
            if (skills_on is not None and rel.parts[:2] == (".kiro", "skills") and len(rel.parts) > 3
                    and rel.parts[2] not in skills_on):
                dst = target / ".kiro" / "skills-available" / Path(*rel.parts[2:])
            steps.append((dst, data))
    return prof, hooks_on, agents_on, steps


def gitignore_missing(target):
    """Kit .gitignore entries the target .gitignore does not have yet (kit order kept).
    Never a `!` un-ignore line: those exist only so the kit's own clone keeps its folders."""
    src = KIT / ".gitignore"
    want = [ln.strip() for ln in src.read_text().splitlines()
            if ln.strip() and not ln.lstrip().startswith(("#", "!"))] if src.exists() else []
    dst = target / ".gitignore"
    have = {ln.strip() for ln in dst.read_text().splitlines()} if dst.exists() else set()
    return [ln for ln in want if ln not in have]


def append_gitignore(target, lines):
    if not lines:
        return
    dst = target / ".gitignore"
    old = dst.read_text() if dst.exists() else ""
    if old and not old.endswith("\n"):
        old += "\n"
    dst.write_text(old + ("\n" if old else "") + GITIGNORE_HEADER + "\n" + "\n".join(lines) + "\n")


def verify_manifest(manifest_path):
    """Kit files whose sha256 differs from, or is missing against, a release manifest."""
    files = json.loads(Path(manifest_path).read_text()).get("files", {})
    return [rel for rel, digest in files.items()
            if not (KIT / rel).is_file() or sha(KIT / rel) != digest]


def git_hook_action(hook, target):
    """What install does with one profile git hook: no-repo | same | relink | keep | copy.

    Called by: main (dry-run report), install_git_hooks (the same decision on --apply)
    """
    gd = target / ".git" / "hooks"
    if not gd.is_dir():
        return "no-repo"
    dst = gd / Path(hook).name
    if dst.is_file() and not dst.is_symlink() and dst.read_bytes() == (KIT / hook).read_bytes():
        return "same"
    if dst.is_symlink() and str(os.readlink(dst)).startswith("../../hooks/"):
        return "relink"  # symlink left by an older install: replace it with a pinned copy
    if dst.exists() or dst.is_symlink():
        return "keep"
    return "copy"


HOOK_MESSAGES = {"no-repo": "target is not a git repo, skipped", "same": "already installed",
                 "relink": "symlink replaced with a copy",
                 "keep": "existing hook kept, install {hook} by hand",
                 "copy": "installed (copy, sha256 recorded)"}
HOOK_PLAN = {"no-repo": "target is not a git repo, will be skipped", "same": "already installed",
             "relink": "old symlink will be replaced with a copy (sha256 recorded)",
             "keep": "an existing different hook will be KEPT; the git-side scan is not installed "
                     "until you combine {hook} with it by hand",
             "copy": "will be copied (sha256 recorded)"}


def install_git_hooks(prof, target):
    """Copy the profile's git hooks (chmod 755). Returns {relative path: sha256} we own."""
    owned = {}
    for hook in prof.get("git_hooks", []):
        action = git_hook_action(hook, target)
        name = Path(hook).name
        print(f"  git hook {name if action != 'no-repo' else hook}: "
              + HOOK_MESSAGES[action].format(hook=hook))
        if action in ("no-repo", "keep"):
            continue
        data = (KIT / hook).read_bytes()
        dst = target / ".git" / "hooks" / name
        if action == "relink":
            dst.unlink()
        if action != "same":
            dst.write_bytes(data)
        dst.chmod(0o755)
        owned[str(dst.relative_to(target))] = hashlib.sha256(data).hexdigest()
    return owned


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(p.stem for p in (KIT / "profiles").glob("*.json")))
    ap.add_argument("--target", default=".")
    ap.add_argument("--apply", action="store_true", help="write files (default is a dry run)")
    ap.add_argument("--uninstall", action="store_true", help="remove what the install wrote")
    ap.add_argument("--manifest", help="release <name>.MANIFEST.json: refuse if any kit file differs")
    a = ap.parse_args()
    target = Path(a.target).resolve()
    if a.uninstall:
        return uninstall(target, a.apply)
    if not a.profile:
        ap.error("--profile is required to install")
    if target == KIT:
        print("Run this from (or --target) your own project, not the kit checkout.")
        return 2
    if a.manifest:
        bad = verify_manifest(a.manifest)
        if bad:
            print(f"Kit does not match {a.manifest}: {len(bad)} file(s) differ, e.g. "
                  f"{', '.join(bad[:5])}. Not installing.")
            return 2
        print(f"Kit matches {a.manifest}.")
    prof, hooks_on, agents_on, steps = plan(a.profile, target)
    new, same, kept = [], [], []
    for dst, data in steps:
        if not dst.exists():
            new.append((dst, data))
        elif dst.read_bytes() == data:
            same.append(dst)
        else:
            kept.append((dst, data))
    ignore = gitignore_missing(target)
    print(f"Profile: {a.profile} -> {target}")
    print(f"  hooks on : {', '.join(sorted(hooks_on)) or '-'}")
    print(f"  agents on: {', '.join(sorted(agents_on)) or '-'}")
    if isinstance(prof.get("skills"), dict) and isinstance(prof["skills"].get("enabled"), list):
        print(f"  skills on: {', '.join(sorted(prof['skills']['enabled'])) or '-'}")
    print(f"  {len(new)} new, {len(same)} unchanged, {len(kept)} you changed (kit copy -> *.kit-new)")
    print(f"  .gitignore: {len(ignore)} line(s) to append" + (f" ({', '.join(ignore)})" if ignore else ""))
    for hook in prof.get("git_hooks", []):
        print(f"  git hook {Path(hook).name}: " + HOOK_PLAN[git_hook_action(hook, target)].format(hook=hook))
    if not a.manifest:
        print("  Tip: for a pinned install, use a release tag and its MANIFEST when one is published.")
    root = target.resolve()
    outside = [d for d, _ in new + kept if not str(d.resolve()).startswith(str(root) + os.sep)]
    if outside:
        print(f"Refusing: {len(outside)} path(s) resolve outside {root} through a symlink, e.g. "
              f"{outside[0]}. Replace the symlink with a real folder and re-run.")
        return 2
    if not a.apply:
        print("Dry run: nothing written. Re-run with --apply.")
        return 0
    for dst, data in new:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    for dst, data in kept:
        Path(str(dst) + ".kit-new").write_bytes(data)
    for dst, _ in new:
        if dst.suffix in (".sh", ".py") and ("hooks" in dst.parts or "scripts" in dst.parts) or dst.name == "thm":
            dst.chmod(0o755)
    append_gitignore(target, ignore)
    git_hooks = install_git_hooks(prof, target)
    (target / ".harness").mkdir(exist_ok=True)
    rec = target / ".harness" / "install.json"
    prev_doc = json.loads(rec.read_text()) if rec.exists() else {}
    prev = prev_doc.get("files", {})
    record = {}
    for d, data in steps:
        rel = str(d.relative_to(target))
        # Record what the KIT wrote (the original install digest), never the user's edited copy,
        # so --uninstall can tell an edited file from an untouched one after any number of re-runs.
        record[rel] = prev.get(rel) or hashlib.sha256(data).hexdigest()
    rec.write_text(json.dumps({
        "profile": a.profile, "files": record,
        # What the gates compare against (hooks/lib/integrity.py): the files as they are NOW,
        # so re-running --apply is how you accept your own edits.
        "protected": integrity.protected_files(target),
        "git_hooks": {**prev_doc.get("git_hooks", {}), **git_hooks},
        "gitignore_added": sorted(set(prev_doc.get("gitignore_added", [])) | set(ignore)),
    }, indent=1) + "\n")
    print("Installed. Next: python3 <kit>/smoke.py --target", target)
    return 0


def uninstall(target, apply):
    rec = target / ".harness" / "install.json"
    if not rec.exists():
        print("No .harness/install.json: nothing to uninstall.")
        return 1
    doc = json.loads(rec.read_text())
    files = dict(doc["files"], **doc.get("git_hooks", {}))
    remove, kept = [], []
    for rel, digest in files.items():
        p = target / rel
        if p.exists() and not p.is_symlink():
            (remove if sha(p) == digest else kept).append(p)
    for link in (target / ".git" / "hooks").glob("*") if (target / ".git" / "hooks").is_dir() else []:
        if link.is_symlink() and str(os.readlink(link)).startswith("../../hooks/"):
            remove.append(link)  # symlink left by an older install
    print(f"Uninstall {target}: {len(remove)} to remove, {len(kept)} you changed (kept)")
    for p in kept:
        print("  kept", p.relative_to(target))
    if not apply:
        print("Dry run: nothing removed. Re-run with --apply.")
        return 0
    for p in remove:
        p.unlink()
    for part in PARTS:
        for cache in (target / part).rglob("__pycache__") if (target / part).is_dir() else []:
            shutil.rmtree(cache, ignore_errors=True)
    rec.unlink()
    for d in sorted({p.parent for p in remove}, key=lambda x: -len(x.parts)):
        while d != target and d.exists() and not any(d.iterdir()) and ".git" not in d.relative_to(target).parts:
            d.rmdir()
            d = d.parent
    h = target / ".harness"
    if h.is_dir():
        shutil.rmtree(h, ignore_errors=True)
    if (target / "logs").is_dir():
        print("Removed. Runtime logs the hooks wrote are kept in logs/ (delete them if you want).")
    else:
        print("Removed.")
    if doc.get("gitignore_added"):
        print("  kept the .gitignore lines the install appended: " + ", ".join(doc["gitignore_added"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
