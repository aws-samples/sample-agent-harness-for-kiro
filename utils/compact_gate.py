#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Compact gate: prove it is safe before a session compacts or its tab closes. Unknown is a fail.

    python3 utils/compact_gate.py check [--close] [--accept-foreign] [--repo PATH ...] [--json]
Exit 0 every check passed; 1 at least one check failed; 3 no definite failure but a check could not run
(a timeout, an unreadable input). Every failing line says what to do. Nothing is inferred from silence.

Library: collect(...) -> facts does ALL the I/O; evaluate(facts) -> list of results is pure and is tested
on hand-built facts. A result is {check, status: pass|fail, reason, action, unproven, detail}.

Checks, in order: prompt (the session's own start prompt exists, has no placeholder text, and every file it
names exists), dirty (utils/dirty_gate.py end passes), pushes (HEAD equals the remote branch head per
`git ls-remote`, for every remote of every repo in play), jobs (no running job in the session's job log; an
unreadable log counts as running), asks (the last turn does not end by asking the human), tab (only with
--close: the tab is known and is not a control session).

push_gate in config/compact_gate.json: `old` (strict, the default), `shadow` (enforce strict, log both
verdicts), `enforce` (per-commit verdict). With --accept-foreign and `enforce`, unpushed commits that are not
this session's own no longer block and are named. Own = the message carries `Session: <this session id>`, or
the commit touches only paths this session recorded writing.

Inputs this tool reads (all templates take {session}): prompt_path_template, job_log_template (JSONL lines
{"event": "start"|"end", "job": ID}), last_turn_template (text of the last assistant turn). Repos in play:
config `repos` (default the kit root) plus --repo. Session id: $HARNESS_SESSION_ID, else $KIRO_SESSION_ID.
Tab name: $HARNESS_TAB_NAME, else $HARNESS_SESSION.
Safety: read-only apart from one log line per run. git calls are list-form through utils/argv_guard.py with a
timeout; a timeout is "could not prove", never a pass.
Called by: tests/test_compact_gate.py. Stdlib only.

---
type: code
kind: cli
purpose: Fixed, fail-closed checklist that must hold before a compaction handoff or a tab close
status: active
pii: none
tags: [scope/utils, topic/compaction, topic/fail-loud]
called_by: [tests/test_compact_gate.py]
---
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import argv_guard  # noqa: E402

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
CHECKS = ("prompt", "dirty", "pushes", "jobs", "asks", "tab")
PUSH_GATES = ("old", "shadow", "enforce")
GIT_TIMEOUT_S = 20
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_DEFAULT = {"prompt_path_template": ".harness/prompts/{session}.md", "push_gate": "old",
            "control_names": ["control"], "log_path": "logs/compact-gate.jsonl", "repos": ["."],
            "job_log_template": ".harness/jobs/{session}.jsonl",
            "last_turn_template": ".harness/last-turn/{session}.txt"}
PLACEHOLDER_RES = [re.compile(p, re.I) for p in (
    r"\bTODO\b", r"\bTBD\b", r"\bFIXME\b", r"\bXXX+\b", r"<[A-Za-z][A-Za-z _-]{0,40}>", r"\{\{[^}]*\}\}",
    r"\[(?:fill|insert|your)[^\]]*\]", r"lorem ipsum")]
REF_RE = re.compile(r"(?<![\w/.:~-])(~?/?(?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9]{1,8})(?![\w/])")


# ----------------------------------------------------------------------------- config
def config(root: Path | None = None) -> dict:
    """config/compact_gate.json (HARNESS_CONFIG_DIR overrides the directory) over safe defaults. Called by: main."""
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or (root or ROOT) / "config")
    try:
        loaded = json.loads((d / "compact_gate.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    if cfg.get("push_gate") not in PUSH_GATES:
        cfg["push_gate"] = "old"  # an unknown value is the strict one
    return cfg


def session_id(env=None) -> str:
    env = os.environ if env is None else env
    return str(env.get("HARNESS_SESSION_ID") or env.get("KIRO_SESSION_ID") or "")


def _safe_session(sid: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", sid)[:100]


def _path(root: Path, template: str, sid: str) -> Path:
    p = Path(os.path.expanduser(template.replace("{session}", _safe_session(sid))))
    return p if p.is_absolute() else root / p


# ----------------------------------------------------------------------------- collect (I/O)
def _git(run, repo: Path, *args: str):
    return run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
               stdin=subprocess.DEVNULL)


def _collect_prompt(root: Path, cfg: dict, sid: str) -> dict:
    if not sid:
        return {"error": "no session id (set HARNESS_SESSION_ID)"}
    p = _path(root, cfg["prompt_path_template"], sid)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        return {"path": str(p), "error": f"cannot read {p.name}: {e.__class__.__name__}"}
    refs = []
    for m in sorted(set(REF_RE.findall(text))):
        if "://" in m:
            continue
        q = Path(os.path.expanduser(m))
        refs.append({"ref": m, "exists": (q if q.is_absolute() else root / q).exists()})
    return {"path": str(p), "text": text, "refs": refs}


def _collect_dirty(repos: list[Path], sid: str) -> dict:
    """Run the kit's dirty gate (`end`) in every repo in play. rc: 0 all clean, 1 some blocked, None could not run."""
    import dirty_gate
    rcs, notes = [], []
    for repo in repos:
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = dirty_gate.cmd_end(repo, sid)
        except Exception as e:  # noqa: BLE001 - any failure to run the gate is "could not run"
            rc = None
            buf.write(f"{repo.name}: {e.__class__.__name__}: {str(e)[:100]}")
        rcs.append(rc)
        if rc != 0:
            notes.append(" ".join(buf.getvalue().split())[:150])
    rc = 1 if 1 in rcs else (None if (None in rcs or any(r not in (0, 1) for r in rcs) or not rcs) else 0)
    return {"rc": rc, "detail": " | ".join(notes)[:200]}


def _own(run, repo: Path, sha: str, sid: str, writes: set) -> bool:
    msg = _git(run, repo, "show", "-s", "--format=%B", sha)
    if msg.returncode == 0 and re.search(r"(?mi)^Session:\s*" + re.escape(sid) + r"\s*$", msg.stdout or ""):
        return True
    files = _git(run, repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
    paths = [x for x in (files.stdout or "").splitlines() if x]
    return files.returncode == 0 and bool(paths) and all(x in writes for x in paths)


def _collect_pushes(root: Path, repos: list[Path], sid: str, run) -> list[dict]:
    rows = []
    for repo in repos:
        try:
            import dirty_gate
            writes = dirty_gate.recorded(repo, sid) if sid else set()
        except Exception:  # noqa: BLE001 - no record means no "own by path" evidence
            writes = set()
        def unproven(remote: str, why: str):
            rows.append({"repo": str(repo), "remote": remote, "state": "unproven", "why": why})
        try:
            head = _git(run, repo, "rev-parse", "--verify", "HEAD")
            br = _git(run, repo, "symbolic-ref", "--short", "HEAD")
            rem = _git(run, repo, "remote")
        except Exception as e:  # noqa: BLE001 - timeout, missing git
            unproven("*", f"git did not answer ({e.__class__.__name__})")
            continue
        if head.returncode or br.returncode or rem.returncode:
            unproven("*", "cannot read HEAD, the branch or the remotes (detached HEAD or not a repo)")
            continue
        local, branch = head.stdout.strip(), br.stdout.strip()
        remotes = rem.stdout.split()
        if not remotes:
            unproven("*", "the repo has no remote, so nothing can be compared")
            continue
        if not NAME_RE.match(branch):
            unproven("*", "branch name has unexpected characters")
            continue
        for name in remotes:
            if not NAME_RE.match(name):
                unproven(name, "remote name has unexpected characters")
                continue
            try:
                lr = _git(run, repo, "ls-remote", name, f"refs/heads/{branch}")
            except Exception as e:  # noqa: BLE001 - TimeoutExpired is the usual one
                unproven(name, f"ls-remote did not answer ({e.__class__.__name__})")
                continue
            if lr.returncode:
                unproven(name, "ls-remote failed")
                continue
            line = (lr.stdout or "").strip().split("\n")[0]
            rhead = line.split()[0] if line else ""
            row = {"repo": str(repo), "remote": name, "local": local, "remote_head": rhead}
            if rhead == local:
                row["state"] = "equal"
            elif not rhead:
                row["state"] = "missing"
            else:
                try:
                    lst = _git(run, repo, "rev-list", local, f"^{rhead}")
                except Exception as e:  # noqa: BLE001
                    unproven(name, f"rev-list did not answer ({e.__class__.__name__})")
                    continue
                if lst.returncode:
                    row["state"] = "diverged"  # the remote head is not an object here
                else:
                    shas = [x for x in lst.stdout.split() if re.fullmatch(r"[0-9a-f]{40,64}", x)]
                    if shas:
                        row["state"] = "ahead"
                        row["unpushed"] = [{"sha": s, "own": _own(run, repo, s, sid, writes)} for s in shas]
                    else:
                        row["state"] = "behind"
            rows.append(row)
    return rows


def _collect_jobs(root: Path, cfg: dict, sid: str) -> dict:
    if not sid:
        return {"readable": False, "running": [], "why": "no session id"}
    p = _path(root, cfg["job_log_template"], sid)
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
        open_jobs: dict = {}
        for ln in lines:
            if not ln.strip():
                continue
            e = json.loads(ln)
            job = str(e["job"])
            if e["event"] == "start":
                open_jobs[job] = True
            elif e["event"] == "end":
                open_jobs.pop(job, None)
            else:
                raise ValueError("unknown event")
        return {"readable": True, "running": sorted(open_jobs)}
    except (OSError, ValueError, KeyError, TypeError) as e:
        return {"readable": False, "running": [], "why": f"job log unreadable ({e.__class__.__name__})"}


def _collect_asks(root: Path, cfg: dict, sid: str) -> dict:
    if not sid:
        return {"last_turn": None}
    try:
        return {"last_turn": _path(root, cfg["last_turn_template"], sid).read_text(encoding="utf-8")}
    except OSError:
        return {"last_turn": None}


def collect(root: Path | None = None, cfg: dict | None = None, env=None, close: bool = False,
            accept_foreign: bool = False, repos: list | None = None, run=None) -> dict:
    """Gather every fact the checks need. Does all the I/O; evaluate() does none. Called by: check, main."""
    root = Path(root or ROOT)
    cfg = cfg if cfg is not None else config(root)
    env = os.environ if env is None else env
    run = run or argv_guard.run
    sid = session_id(env)
    rp = [Path(x) if Path(x).is_absolute() else root / x for x in list(cfg.get("repos") or ["."]) + list(repos or [])]
    tab = str(env.get("HARNESS_TAB_NAME") or env.get("HARNESS_SESSION") or "")
    return {"session": sid, "close": close, "accept_foreign": accept_foreign, "push_gate": cfg["push_gate"],
            "control_names": [str(x).lower() for x in cfg.get("control_names") or []],
            "prompt": _collect_prompt(root, cfg, sid), "dirty": _collect_dirty(rp, sid),
            "pushes": _collect_pushes(root, rp, sid, run), "jobs": _collect_jobs(root, cfg, sid),
            "asks": _collect_asks(root, cfg, sid), "tab": {"name": tab}}


# ----------------------------------------------------------------------------- evaluate (pure)
def _r(check: str, ok: bool, reason: str, action: str = "", unproven: bool = False, **detail) -> dict:
    return {"check": check, "status": "pass" if ok else "fail", "reason": reason,
            "action": "" if ok else action, "unproven": bool(unproven) and not ok, "detail": detail}


def _eval_prompt(f: dict) -> dict:
    p = f.get("prompt") or {}
    if p.get("error"):
        return _r("prompt", False, p["error"], "write the start prompt for this session at its own path "
                  "(python3 utils/handoff tooling), then re-run", unproven=False)
    hits = sorted({m.group(0)[:30] for rx in PLACEHOLDER_RES for m in rx.finditer(p.get("text", ""))})
    if not p.get("text", "").strip():
        return _r("prompt", False, "start prompt is empty", "write the prompt, then re-run")
    if hits:
        return _r("prompt", False, "start prompt still has placeholder text: " + ", ".join(hits[:5]),
                  "replace each placeholder with real content")
    missing = [x["ref"] for x in p.get("refs", []) if not x.get("exists")]
    if missing:
        return _r("prompt", False, "start prompt names files that do not exist: " + ", ".join(missing[:5]),
                  "fix the paths in the prompt or create the files")
    return _r("prompt", True, f"start prompt present, {len(p.get('refs', []))} referenced file(s) exist")


def _eval_dirty(f: dict) -> dict:
    d = f.get("dirty") or {}
    rc = d.get("rc")
    if rc == 0:
        return _r("dirty", True, "every edit this session made is committed or parked")
    if rc == 1:
        return _r("dirty", False, "uncommitted edits by this session: " + (d.get("detail") or "")[:120],
                  "commit them (utils/commit_paths.py) or park them (utils/dirty_gate.py park)")
    return _r("dirty", False, "could not run the dirty gate: " + (d.get("detail") or f"rc {rc}")[:120],
              "set HARNESS_SESSION_ID and run utils/dirty_gate.py end", unproven=True)


def _eval_pushes(f: dict) -> dict:
    rows = f.get("pushes") or []
    mode = f.get("push_gate", "old")
    if not rows:
        return _r("pushes", False, "no repo was checked: could not prove", "name a repo (--repo or config repos)",
                  unproven=True)
    bad_unproven = [x for x in rows if x["state"] == "unproven"]
    if bad_unproven:
        x = bad_unproven[0]
        return _r("pushes", False, f"could not prove the push state of {x['repo']} remote {x['remote']}: {x['why']}",
                  "check the network and the remote, then re-run", unproven=True)
    strict_bad = [x for x in rows if x["state"] != "equal"]
    pc_bad, foreign = [], []
    for x in rows:
        if x["state"] in ("equal", "behind"):
            continue
        if x["state"] == "ahead" and f.get("accept_foreign") and all(not c["own"] for c in x["unpushed"]):
            foreign += [c["sha"][:10] for c in x["unpushed"]]
            continue
        pc_bad.append(x)
    strict_ok, pc_ok = not strict_bad, not pc_bad
    enforced = pc_ok if mode == "enforce" else strict_ok
    detail = {"mode": mode, "strict": strict_ok, "per_commit": pc_ok, "foreign": foreign}
    if enforced:
        why = f"every remote head equals local HEAD ({len(rows)} remote check(s))" if strict_ok else \
            "only foreign commits are unpushed: " + ", ".join(foreign) if foreign else \
            "nothing of this session is unpushed (remote is ahead of local)"
        return _r("pushes", True, why, **detail)
    worst = (strict_bad if mode != "enforce" else pc_bad)
    names = sorted({f"{Path(x['repo']).name}:{x['remote']}" for x in worst})
    own = [c["sha"][:10] for x in worst for c in x.get("unpushed", []) if c["own"] or mode != "enforce"]
    why = "remote not in step with local HEAD on " + ", ".join(names)
    if own:
        why += "; unpushed: " + ", ".join(own[:5])
    return _r("pushes", False, why, "push the branch to every remote (git push <remote> <branch>) and re-run",
              **detail)


def _eval_jobs(f: dict) -> dict:
    j = f.get("jobs") or {}
    if not j.get("readable"):
        return _r("jobs", False, (j.get("why") or "job log not readable") + ": counted as running",
                  "find the job log or stop the session's jobs by hand")
    if j.get("running"):
        return _r("jobs", False, "still running: " + ", ".join(j["running"][:5]),
                  "wait for the job or subagent to finish, or stop it")
    return _r("jobs", True, "no running job or subagent")


def _eval_asks(f: dict) -> dict:
    t = (f.get("asks") or {}).get("last_turn")
    if t is None:
        return _r("asks", False, "last turn not available: cannot tell whether a question is open",
                  "save the last assistant turn text where last_turn_template points")
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    last = re.sub(r"[\s`*_>\"')\]]+$", "", lines[-1]) if lines else ""
    if last.endswith("?"):
        return _r("asks", False, "the last turn ends by asking the human a question",
                  "get the answer, or record the question in the ledger and say so in the handoff")
    return _r("asks", True, "the last turn asks the human nothing")


def _eval_tab(f: dict) -> dict:
    name = ((f.get("tab") or {}).get("name") or "").strip()
    if not name:
        return _r("tab", False, "tab is not known", "set HARNESS_TAB_NAME or close the tab by hand")
    if name.lower() in [x.lower() for x in f.get("control_names", [])]:
        return _r("tab", False, f"{name} is a control session", "never close a control session from here")
    return _r("tab", True, f"tab {name} is known and is not a control session")


def evaluate(facts: dict) -> list[dict]:
    """Pure: facts in, one result per check out (no files, no network). Called by: check, tests."""
    out = [_eval_prompt(facts), _eval_dirty(facts), _eval_pushes(facts), _eval_jobs(facts), _eval_asks(facts)]
    if facts.get("close"):
        out.append(_eval_tab(facts))
    return out


def exit_code(results: list[dict]) -> int:
    if any(r["status"] == "fail" and not r["unproven"] for r in results):
        return 1
    return 3 if any(r["unproven"] for r in results) else 0


def _log(root: Path, cfg: dict, facts: dict, results: list[dict]) -> None:
    if not cfg.get("log_path"):
        return
    p = Path(cfg["log_path"])
    p = p if p.is_absolute() else root / p
    push = next((r for r in results if r["check"] == "pushes"), None)
    rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "session": facts.get("session", "")[:64],
           "results": {r["check"]: r["status"] for r in results}, "pushes": (push or {}).get("detail", {})}
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, (json.dumps(rec, sort_keys=True) + "\n").encode())
        finally:
            os.close(fd)
    except OSError:
        pass


def check(root: Path | None = None, cfg: dict | None = None, env=None, close: bool = False,
          accept_foreign: bool = False, repos: list | None = None, run=None) -> tuple[int, list[dict]]:
    """collect + evaluate + log. Returns (exit code, results). Called by: main."""
    root = Path(root or ROOT)
    cfg = cfg if cfg is not None else config(root)
    facts = collect(root, cfg, env, close, accept_foreign, repos, run)
    results = evaluate(facts)
    _log(root, cfg, facts, results)
    return exit_code(results), results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="compact_gate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--close", action="store_true")
    c.add_argument("--accept-foreign", action="store_true")
    c.add_argument("--repo", action="append", default=[])
    c.add_argument("--json", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    code, results = check(close=a.close, accept_foreign=a.accept_foreign, repos=a.repo)
    if a.json:
        print(json.dumps({"exit": code, "results": results}, indent=2))
    else:
        for r in results:
            tag = "PASS" if r["status"] == "pass" else ("UNPROVEN" if r["unproven"] else "FAIL")
            print(f"{tag:<8} {r['check']}: {r['reason']}" + (f"  -> do: {r['action']}" if r["action"] else ""))
    return code


if __name__ == "__main__":
    sys.exit(main())
