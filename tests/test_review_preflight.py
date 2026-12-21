# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Preflight checks that a security review tends to find, run on every test run.

Each test is a lesson from a real review, so the same finding cannot come back quietly:
  * claims: a security claim in code or docs names the test that proves it (config/review-claims.json);
  * threat model: counts, ids and cited tests agree with the file and the tests;
  * outbound: a file that can send data off the machine is listed in the README or reviewed in the register;
  * optional tools: the suite passes on a machine without tmux;
  * tree hygiene: no scan report, local path, internal host, bytecode or non-executable script in the tree.
Called by: pytest (the kit suite and the Security Loop's stamped-tree run). Stdlib only.

---
type: test
kind: preflight
purpose: Turn review findings into checks that run on every test run
status: active
date: 2026-12-18
pii: none
tags: [scope/tests, topic/security, topic/review]
---
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "hooks" / "lib"))
import launch  # noqa: E402
REG = json.loads((KIT / "config" / "review-claims.json").read_text(encoding="utf-8"))
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv"}


def _files(suffixes=None):
    for dp, dn, fn in os.walk(KIT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            p = Path(dp) / f
            if suffixes is None or p.suffix in suffixes:
                yield p


def _rel(p: Path) -> str:
    return p.relative_to(KIT).as_posix()


def _test_names() -> set[str]:
    names: set[str] = set()
    for p in (KIT / "tests").glob("*.py"):
        names.update(re.findall(r"^\s*def (test_\w+)", p.read_text(encoding="utf-8", errors="replace"), re.M))
    return names


# ---- claims ---------------------------------------------------------------
def test_every_registered_claim_is_still_in_the_file_and_has_its_tests():
    have = _test_names()
    bad = []
    for c in REG["claims"]:
        text = (KIT / c["file"]).read_text(encoding="utf-8", errors="replace")
        if c["phrase"] not in text:
            bad.append(f"{c['file']}: phrase gone: {c['phrase']!r} (reword the register entry only if the claim changed)")
        bad += [f"{c['file']}: missing test {t}" for t in c["tests"] if t not in have]
    assert not bad, "\n".join(bad)


def test_apply_style_tools_leave_the_working_tree_alone():
    """pull_work apply must go back to the previous branch (a review finding): the source says so and a test proves it."""
    src = (KIT / "utils" / "pull_work.py").read_text(encoding="utf-8")
    apply_body = src.split("def cmd_apply", 1)[1].split("\ndef ", 1)[0]
    assert 'git("checkout", "-q", prev)' in apply_body


# ---- threat model ---------------------------------------------------------
def _threat_rows():
    rows = []
    for ln in (KIT / "docs" / "THREAT-MODEL.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| (T\d+) \|", ln)
        if m:
            cells = [c.strip() for c in ln.strip().strip("|").split(" | ")]
            rows.append((m.group(1), ln, cells))
    return rows


def test_threat_model_counts_match_the_rows():
    text = (KIT / "docs" / "THREAT-MODEL.md").read_text(encoding="utf-8")
    rows = _threat_rows()
    m = re.search(r"has (\d+) threats: (\d+) mitigated, (\d+) partly mitigated, (\d+) accepted", text)
    assert m, "the summary sentence changed: update this test with it"
    total, mit, part, acc = map(int, m.groups())
    status = [re.search(r"\| (Mitigated|Partly|Accepted)", ln).group(1) for _t, ln, _c in rows]
    assert (len(rows), status.count("Mitigated"), status.count("Partly"), status.count("Accepted")) == (total, mit, part, acc)
    ids = [int(t[1:]) for t, _l, _c in rows]
    assert ids == list(range(1, total + 1)), "threat ids must run T1..Tn without gaps or repeats"
    assert f"Appendix: all {total} threats" in text and f"appendix-all-{total}-threats" in text
    assert f"T43 to T{total}" in (KIT / "README.md").read_text(encoding="utf-8")


def test_every_threat_cites_tests_that_exist():
    have = _test_names()
    text = (KIT / "docs" / "THREAT-MODEL.md").read_text(encoding="utf-8")
    exc = re.search(r"Every threat except (T\d+(?:, T\d+)* and T\d+) cites a test", text)
    allowed = set(re.findall(r"T\d+", exc.group(1))) if exc else set()
    bad = []
    for tid, ln, _c in _threat_rows():
        cited = re.findall(r"`(test_\w+)`", ln)
        if not cited and tid not in allowed:
            bad.append(f"{tid}: cites no test and is not in the stated exceptions")
        bad += [f"{tid}: cited test does not exist: {t}" for t in cited if t not in have]
    assert not bad, "\n".join(bad)


# ---- outbound -------------------------------------------------------------
NET = re.compile(r"urllib\.request|urlopen|http\.client|\brequests\.(get|post|put|head)\(|create_connection|socket\.socket\(")
REMOTE = re.compile(r"""["'](ssh|scp|rsync)["']""")


def test_every_file_that_can_send_data_out_is_listed_or_reviewed():
    readme = (KIT / "README.md").read_text(encoding="utf-8")
    sect = readme.split("makes no network calls of its own except these", 1)[1].split("\n## ", 1)[0]
    reviewed = REG["outbound_reviewed"]
    bad = []
    for p in _files({".py", ".yaml", ".yml", ".sh"}):
        r = _rel(p)
        if r.startswith(("tests/", "docs/", "build/")) or "/tests/" in r:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        hit = NET.search(text) or (REMOTE.search(text) and "subprocess" in text)
        if not hit:
            continue
        if p.stem in sect or r in sect or r in reviewed:
            continue
        bad.append(f"{r}: can reach the network or a remote host but is neither in the README outbound list nor in config/review-claims.json outbound_reviewed")
    assert not bad, "\n".join(bad)


def test_the_reviewed_outbound_entries_still_exist():
    missing = [r for r in REG["outbound_reviewed"] if not (KIT / r).exists()]
    assert not missing, f"stale outbound_reviewed entries: {missing}"


# ---- optional tools -------------------------------------------------------
def _path_without(tool: str, path: str | None = None, shadow: Path | None = None) -> str:
    """PATH with `tool` hidden. A folder that holds the tool is replaced by a shadow folder of links to
    everything else in it, so neighbours such as env (both in /usr/bin on Linux) stay reachable."""
    keep = []
    for i, d in enumerate(p for p in (path if path is not None else os.environ.get("PATH", "")).split(os.pathsep) if p):
        if not os.access(os.path.join(d, tool), os.X_OK):
            keep.append(d)
            continue
        if shadow is None:
            continue
        sd = shadow / str(i)
        sd.mkdir(parents=True, exist_ok=True)
        for entry in os.scandir(d):
            if entry.name != tool and not (sd / entry.name).exists():
                (sd / entry.name).symlink_to(entry.path)
        keep.append(str(sd))
    return os.pathsep.join(keep)


def test_hiding_a_tool_keeps_its_neighbours_on_path(tmp_path):
    """On Linux tmux and env share /usr/bin: hiding tmux must not hide env (the launcher needs it)."""
    shared = tmp_path / "usr-bin"
    shared.mkdir()
    for name in ("tmux", "env"):
        exe = shared / name
        exe.write_text("#!/bin/sh\n")
        exe.chmod(0o755)
    path = _path_without("tmux", str(shared), tmp_path / "shadow")
    assert shutil.which("tmux", path=path) is None
    assert shutil.which("env", path=path) is not None


@pytest.mark.parametrize("tool", REG["optional_tools"])
def test_tests_that_use_an_optional_tool_pass_without_it(tool, tmp_path):
    users = sorted(str(p.relative_to(KIT)) for p in (KIT / "tests").glob("test_*.py")
                   if tool in p.read_text(encoding="utf-8", errors="replace") and p.name != Path(__file__).name)
    assert users
    r = launch.run_python(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", *users],
                       cwd=KIT, env=dict(os.environ, PATH=_path_without(tool, shadow=tmp_path / "shadow"), PYTEST_ADDOPTS=""),
                       capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, f"suite fails without {tool}:\n{r.stdout[-1500:]}"


def test_the_kit_passes_its_own_headercheck():
    r = launch.run_python(["utils/headercheck.py", "check", "--root", "."], cwd=KIT,
                          capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and "headercheck: 0 new" in r.stdout, r.stdout[-1500:]


# ---- tree hygiene (earlier reviews) ---------------------------------
def test_no_scan_report_in_the_tree():
    found = [_rel(p) for p in _files() if p.name in REG["forbidden_in_tree"]]
    assert not found, found


def test_no_local_path_or_internal_host_in_shipped_text():
    exempt = tuple(REG["forbidden_text_exempt"])
    bad = []
    for p in _files({".py", ".md", ".json", ".yaml", ".yml", ".sh", ".txt", ".toml"}):
        r = _rel(p)
        if r.startswith(exempt) or any(r == e for e in exempt):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        bad += [f"{r}: {s}" for s in ("".join(f) for f in REG["forbidden_text"]) if s in text]
    assert not bad, "\n".join(bad[:20])


def test_scripts_with_a_shebang_are_executable():
    if os.name == "nt":
        pytest.skip("no exec bit")
    if (KIT.parent / "draft").exists():
        pytest.skip("source layout: git keeps mode 644 here, gen_harness_kit sets the exec bits when it builds the kit")
    bad = []
    for p in _files({".py", ".sh"}):
        if p.read_bytes()[:2] == b"#!" and not os.access(p, os.X_OK):
            bad.append(_rel(p))
    assert not bad, f"shebang files without the exec bit: {bad}"


def test_no_bytecode_is_tracked():
    r = launch.run(["git", "ls-files"], names=("git",), cwd=KIT, capture_output=True, text=True, timeout=30)
    if r.returncode != 0 or not r.stdout.strip():
        pytest.skip("not a git checkout")
    tracked = [f for f in r.stdout.splitlines() if f.endswith(".pyc") or "__pycache__/" in f]
    assert not tracked, tracked


def test_docs_carry_no_dollar_prices():
    """A quoted price ages and was a review finding (2026-11-13): link the pricing page instead."""
    bad = []
    for p in list(KIT.glob("*.md")) + list((KIT / "docs").glob("*.md")):
        if p.name == "THREAT-MODEL.md":
            continue
        bad += [f"{_rel(p)}: {m}" for m in re.findall(r"\$\d+\.\d{2}\b", p.read_text(encoding="utf-8", errors="replace"))]
    assert not bad, bad


def test_every_third_party_url_has_a_provenance_row():
    """THIRD_PARTY.md is the human copy of PROVENANCE.yaml: each URL it names must appear in the manifest."""
    third = (KIT / "THIRD_PARTY.md").read_text(encoding="utf-8")
    manifest = (KIT / "PROVENANCE.yaml").read_text(encoding="utf-8")
    urls = {u.rstrip(".,;)/") for u in re.findall(r"https?://[^\s|`<>)]+", third)}
    missing = sorted(u for u in urls if u not in manifest)
    assert not missing, f"in THIRD_PARTY.md but not in PROVENANCE.yaml: {missing}"
