#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Session sandboxes: one git worktree per agent session, pre-trusted so no prompt blocks a launch.

Parallel sessions in one checkout overwrite each other's uncommitted work. A worktree per session
isolates the edits. A new directory also triggers the agent CLI's "trust this workspace?" prompt,
which stops an unattended launch. This tool created the directory, so it may answer that prompt for
that one directory and nothing else.

  sandbox.py ensure --name N [--sid S] [--base-ref REF]   create or return the sandbox: JSON {path, branch, created}
  sandbox.py trust                                        pre-trust every live sandbox (repair)
  sandbox.py launch-dir [--ask TEXT]                      directory to start an agent in (a sandbox whose sid is in TEXT, else the main checkout)
  sandbox.py list | remove NAME [--go]
Exit 0 ok; 2 refused; 3 bad arguments. Library: trust_workspace(path, cfg=None) -> Path | None.

Trust rules: the path must resolve (symlinks followed) to strictly inside the resolved sandbox base
(compared with a trailing separator, so `<base>-evil` and the base itself fail). The trust entry is
<agent home>/<trust_dir>/<first 16 hex of sha256(resolved path)>/<trust_file>, directory 0700, file 0600.
An existing non-empty trust file is never rewritten, so a human's answer stands. A path with a
newline is refused. Trust is written only after the worktree exists. SANDBOX_OFF=1 (cfg off_env) makes
ensure return the main checkout and write nothing. All git calls are list-form with a literal `git`
and an allowlisted subcommand; no shell.

Config: config/sandbox.json (HARNESS_CONFIG_DIR overrides the directory). Untracked shared state in
link_paths is symlinked into a new sandbox; anything with "secret" in its name is never linked.
remove deletes those links before the worktree goes, but only a link whose target resolves inside the repo or
inside cfg source_paths (a list of absolute directories, empty by default). Any other link refuses the removal.
Called by: tests/test_sandbox.py. Stdlib only.

---
type: code
kind: cli
purpose: Create one git worktree per agent session and pre-trust only those generated directories
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/sandbox]
---
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,48}")
REF_RE = re.compile(r"[A-Za-z0-9._/@^~-]{1,100}")
_DEFAULT = {"base": "", "max_sandboxes": 12, "branch_prefix": "sandbox/", "agent_home_env": "AGENT_HOME",
            "trust_dir": "workspace-roots", "trust_file": "permissions.yaml",
            "trust_body": "rules: []\ntrusted: true\n", "off_env": "SANDBOX_OFF", "link_paths": [".harness"]}
_GIT_OK = {"rev-parse", "worktree", "branch", "status", "rev-list", "show-ref", "remote", "check-ref-format"}


def config() -> dict:
    cfg = dict(_DEFAULT)
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "sandbox.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def base_dir(cfg: dict) -> Path:
    b = str(cfg.get("base") or "")
    return Path(b) if b else Path.home() / ".harness" / "sandboxes"


def agent_home(cfg: dict) -> Path:
    v = os.environ.get(str(cfg["agent_home_env"]))
    return Path(v) if v else Path.home() / ".agent"


def git(args: list[str], cwd: Path | str, check: bool = False) -> subprocess.CompletedProcess:
    sub = args[2] if args[:1] == ["-c"] else args[0]
    if sub not in _GIT_OK or any("\x00" in a for a in args):
        raise PermissionError(f"refused: git {sub} is not allowlisted")
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, timeout=120,
                          stdin=subprocess.DEVNULL, check=check)


# ----------------------------------------------------------------------------- trust
def trust_entry(path: Path, cfg: dict) -> Path:
    h = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]
    return agent_home(cfg) / str(cfg["trust_dir"]) / h / str(cfg["trust_file"])


def trust_workspace(path, cfg: dict | None = None) -> Path | None:
    """Write the trust answer for a sandbox directory. Returns the file written, or None (refused or nothing to do)."""
    cfg = cfg or config()
    if "\n" in str(path) or "\r" in str(path) or "\x00" in str(path):
        return None
    try:
        rp = Path(path).resolve(strict=True)
        rb = base_dir(cfg).resolve(strict=False)
    except (OSError, RuntimeError, ValueError):
        return None
    if not rp.is_dir() or not str(rp).startswith(str(rb) + os.sep) or str(rp) == str(rb):
        return None
    entry = trust_entry(rp, cfg)
    try:
        if entry.exists() and entry.stat().st_size > 0:
            return None
        entry.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(entry.parent, 0o700)
        fd = os.open(entry, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(str(cfg["trust_body"]))
        os.chmod(entry, 0o600)
    except OSError:
        return None
    return entry


# ----------------------------------------------------------------------------- sandboxes
def main_checkout(repo: Path | str | None = None) -> Path:
    r = git(["rev-parse", "--show-toplevel"], repo or Path.cwd())
    if r.returncode != 0:
        raise RuntimeError("not inside a git checkout")
    return Path(r.stdout.strip())


def _meta_dir(cfg: dict) -> Path:
    return base_dir(cfg) / ".meta"


def _metas(cfg: dict) -> list[dict]:
    out = []
    try:
        for p in sorted(_meta_dir(cfg).glob("*.json")):
            try:
                m = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(m, dict) and Path(str(m.get("path", ""))).is_dir():
                out.append(m)
    except OSError:
        pass
    return out


def live_sandboxes(cfg: dict) -> list[dict]:
    return _metas(cfg)


def _write_meta(cfg: dict, meta: dict) -> None:
    d = _meta_dir(cfg)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{meta['name']}.json"
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    os.replace(tmp, p)


class Refused(Exception):
    pass


def ensure(name: str, sid: str = "", base_ref: str = "HEAD", repo: Path | str | None = None,
           cfg: dict | None = None) -> dict:
    cfg = cfg or config()
    if not NAME_RE.fullmatch(name or "") or name in (".", ".."):
        raise ValueError(f"bad sandbox name {name!r}")
    if sid and not NAME_RE.fullmatch(sid):
        raise ValueError(f"bad session id {sid!r}")
    if not REF_RE.fullmatch(base_ref) or base_ref.startswith("-"):
        raise ValueError(f"bad base ref {base_ref!r}")
    main = main_checkout(repo)
    if os.environ.get(str(cfg["off_env"])) == "1":
        return {"path": str(main), "branch": None, "created": False}
    for m in live_sandboxes(cfg):
        if m["name"] == name or (sid and m.get("sid") == sid):
            trust_workspace(m["path"], cfg)
            return {"path": m["path"], "branch": m["branch"], "created": False}
    live = live_sandboxes(cfg)
    if len(live) >= int(cfg["max_sandboxes"]):
        raise Refused(f"at the limit of {cfg['max_sandboxes']} sandboxes: " + ", ".join(m["name"] for m in live))
    base = base_dir(cfg)
    base.mkdir(parents=True, exist_ok=True)
    path = base / name
    if path.exists():
        raise Refused(f"{path} exists but is not a registered sandbox")
    branch = f"{cfg['branch_prefix']}{name}"
    if git(["check-ref-format", "--branch", branch], main).returncode != 0:
        raise ValueError(f"bad branch name {branch!r}")
    have = git(["show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], main).returncode == 0
    add = ["-c", "checkout.workers=2", "worktree", "add", "--lock", "--reason", f"session {sid or name}"]
    add += [str(path), branch] if have else ["-b", branch, str(path), base_ref]
    r = git(add, main)
    if r.returncode != 0:
        raise Refused(f"git worktree add failed: {r.stderr.strip()[:300]}")
    for rel in cfg.get("link_paths", []):
        src, dst = main / rel, path / rel
        if "secret" in rel.lower() or ".." in Path(rel).parts or Path(rel).is_absolute():
            continue
        if src.exists() and not dst.exists() and not dst.is_symlink():
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(src, dst)
    _write_meta(cfg, {"name": name, "sid": sid, "path": str(path), "branch": branch, "repo": str(main), "base_ref": base_ref})
    trust_workspace(path, cfg)  # after the worktree exists
    return {"path": str(path), "branch": branch, "created": True}


def trust_all(cfg: dict | None = None) -> int:
    cfg = cfg or config()
    return sum(1 for m in live_sandboxes(cfg) if trust_workspace(m["path"], cfg))


def launch_dir(ask: str = "", repo: Path | str | None = None, cfg: dict | None = None) -> Path:
    cfg = cfg or config()
    if ask and os.environ.get(str(cfg["off_env"])) != "1":
        for m in live_sandboxes(cfg):
            if m.get("sid") and len(m["sid"]) >= 4 and m["sid"] in ask:
                trust_workspace(m["path"], cfg)
                return Path(m["path"])
    return main_checkout(repo)


def _inside(target: Path, root: Path) -> bool:
    try:
        target.relative_to(root)
        return True
    except ValueError:
        return False


def _removable_links(path: Path, repo: Path, links: set, cfg: dict) -> list[Path]:
    """The link_paths symlinks in a sandbox that are safe to delete before the worktree goes.

    A link is safe when its target resolves inside the repo or inside a configured source path
    (the repo's own link_paths, or an absolute directory listed in cfg source_paths). Any other link
    stops the removal: something replaced it, and deleting it is not this tool's call.
    """
    roots = [repo.resolve()] + [Path(os.path.expanduser(str(x))).resolve() for x in cfg.get("source_paths", [])]
    out = []
    for rel in sorted(links):
        lp = path / rel
        if not lp.is_symlink():
            continue
        target = lp.resolve(strict=False)
        if not any(_inside(target, r) for r in roots):
            raise Refused(f"{lp.name} is a symlink to {target}, outside the repo and the configured source paths; "
                          "remove it by hand if it is yours")
        out.append(lp)
    return out


def remove(name: str, go: bool = False, cfg: dict | None = None) -> str:
    cfg = cfg or config()
    m = next((m for m in live_sandboxes(cfg) if m["name"] == name), None)
    if not m:
        raise Refused(f"no live sandbox named {name!r}")
    path, repo = Path(m["path"]), Path(m["repo"])
    links = {str(x).rstrip("/") for x in cfg.get("link_paths", [])}  # symlinks this tool made are not work
    dirty = [ln for ln in git(["status", "--porcelain"], path).stdout.splitlines()
             if ln[3:].rstrip("/") not in links]
    if dirty:
        raise Refused(f"{name} has uncommitted work")
    ahead = git(["rev-list", "--count", m["branch"], "--not", "--remotes", m["base_ref"]], repo)
    if ahead.returncode != 0 or ahead.stdout.strip() != "0":
        raise Refused(f"{name} has unpushed commits (or they could not be counted)")
    todo = _removable_links(path, repo, links, cfg)  # refuses a link that points outside the repo and the sources
    if not go:
        return f"would remove {path} and branch {m['branch']} (add --go)"
    for lp in todo:  # drop only the symlinks this tool created; never follow them
        lp.unlink()
    git(["worktree", "unlock", str(path)], repo)
    r = git(["worktree", "remove", str(path)], repo)
    if r.returncode != 0:
        raise Refused(f"git worktree remove failed: {r.stderr.strip()[:300]}")
    git(["branch", "-d", m["branch"]], repo)
    entry = trust_entry(path.resolve(strict=False), cfg)
    try:
        if entry.read_text(encoding="utf-8") == str(cfg["trust_body"]):  # only our own entry, for this path
            entry.unlink()
            entry.parent.rmdir()
    except OSError:
        pass
    (_meta_dir(cfg) / f"{name}.json").unlink(missing_ok=True)
    return f"removed {path}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("ensure")
    p.add_argument("--name", required=True)
    p.add_argument("--sid", default="")
    p.add_argument("--base-ref", default="HEAD")
    sub.add_parser("trust")
    p = sub.add_parser("launch-dir")
    p.add_argument("--ask", default="")
    sub.add_parser("list")
    p = sub.add_parser("remove")
    p.add_argument("name")
    p.add_argument("--go", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 3
    if not a.cmd:
        print("usage: sandbox.py ensure|trust|launch-dir|list|remove", file=sys.stderr)
        return 3
    cfg = config()
    try:
        if a.cmd == "ensure":
            print(json.dumps(ensure(a.name, a.sid, a.base_ref, cfg=cfg)))
        elif a.cmd == "trust":
            print(f"trusted {trust_all(cfg)} new sandbox(es)")
        elif a.cmd == "launch-dir":
            print(launch_dir(a.ask, cfg=cfg))
        elif a.cmd == "list":
            for m in live_sandboxes(cfg):
                print(f"{m['name']}\t{m['branch']}\t{m['path']}")
        else:
            print(remove(a.name, a.go, cfg))
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    except (Refused, RuntimeError, PermissionError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
