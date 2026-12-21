# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/evidence_check.py: unseen links and paths are stripped or the draft is held.

---
type: code
kind: test
purpose: Cover support rules, normalization, strip and hold modes, exit codes and the empty-evidence rule
status: draft
pii: none
tags: [scope/assistant]
---
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "utils" / "assistant"))
import evidence_check as ec  # noqa: E402
from conftest import run_python  # noqa: E402

CFG = {"evidence": {"mode": "strip", "hold_if_removed_over": 3, "path_roots": [], "always_ok_hosts": []}}


def chk(draft, ev, mode=None, **over):
    cfg = json.loads(json.dumps(CFG))
    cfg["evidence"].update(over)
    return ec.check(draft, ev, mode, cfg)


def test_url_in_evidence_kept():
    r = chk("Read https://docs.example.org/a/b now.", ["see https://docs.example.org/a/b"])
    assert r.text == "Read https://docs.example.org/a/b now." and r.removed == []


def test_url_absent_removed_and_markdown_label_kept():
    r = chk("Use [the guide](https://nowhere.example.net/g) first.", ["nothing"])
    assert r.text == "Use the guide first." and r.removed == ["https://nowhere.example.net/g"]


def test_case_fragment_trailing_slash_variants_match():
    r = chk("a https://DOCS.Example.org/x/#frag b https://docs.example.org/y. c",
            ["https://docs.example.org/x", "https://docs.example.org/y/"])
    assert r.removed == []


def test_prefix_of_evidence_url_is_supported():
    assert chk("https://h.example.org/a", ["https://h.example.org/a/b"]).removed == []
    assert chk("https://h.example.org/a/b/c", ["https://h.example.org/a/b"]).removed != []
    assert chk("https://h.example.org/a", ["https://h.example.org/ab"]).removed != []


def test_dangling_lead_line_is_removed():
    r = chk("Intro line.\nsee: https://unseen.example.org/z\nOutro.", ["x"])
    assert r.text == "Intro line.\nOutro."


def test_dangling_lead_word_at_end():
    assert chk("More info at https://unseen.example.org/z", ["x"]).text == ""


def test_four_unsupported_over_threshold_is_held_and_unchanged():
    d = "a https://u1.example.org b https://u2.example.org c https://u3.example.org d https://u4.example.org"
    r = chk(d, ["x"], hold_if_removed_over=3)
    assert r.held and r.text == d and len(r.removed) == 4


def test_three_unsupported_with_threshold_three_is_stripped():
    d = "a https://u1.example.org b https://u2.example.org c https://u3.example.org"
    r = chk(d, ["x"])
    assert not r.held and r.removed and "https" not in r.text


def test_hold_mode_holds_on_any_removal_but_not_when_clean():
    assert chk("https://u.example.org/p", ["x"], "hold").held
    assert not chk("plain words", ["x"], "hold").held


def test_empty_evidence_removes_everything():
    for ev in ([], [""], None):
        r = chk("see https://u.example.org/a and [x](https://v.example.org/b)", ev)
        assert len(r.removed) == 2


def test_path_under_roots_and_in_evidence_kept_else_removed():
    d = "Edit /srv/app/conf/settings.json and /srv/app/notes/readme.md today."
    r = chk(d, ["opened /srv/app/conf/settings.json"], path_roots=["/srv/app"])
    assert r.removed == ["/srv/app/notes/readme.md"] and "settings.json" in r.text


def test_path_without_extension_counts_only_under_roots():
    assert ec.extract_refs("see /usr/bin/thing") == []
    assert [r.text for r in ec.extract_refs("see /srv/app/thing", ["/srv/app"])] == ["/srv/app/thing"]


def test_relative_dot_paths_and_url_parts_are_not_double_counted():
    refs = ec.extract_refs("open ./src/main.py and https://example.org/a/b.html")
    assert [(r.kind, r.text) for r in refs] == [("path", "./src/main.py"), ("url", "https://example.org/a/b.html")]


def test_always_ok_hosts_need_no_evidence():
    r = chk("see https://Trusted.Example.org/any/page", [], always_ok_hosts=["trusted.example.org"])
    assert r.removed == []


def test_json_escaped_slashes_in_evidence_match():
    r = chk("https://docs.example.org/a/b", ['{"url": "https:\\/\\/docs.example.org\\/a\\/b"}'])
    assert r.removed == []


def test_trailing_punctuation_is_ignored():
    assert chk("(see https://docs.example.org/a).", ["https://docs.example.org/a"]).removed == []


def test_deterministic():
    d = "x https://u.example.org/a y [l](https://v.example.org/b)"
    assert chk(d, ["q"]).to_dict() == chk(d, ["q"]).to_dict()


def test_large_evidence_uses_newest_part_and_says_so():
    big = "A" * (ec.MAX_EVIDENCE + 10) + " https://docs.example.org/new"
    r = chk("https://docs.example.org/new", [big])
    assert r.evidence_truncated and r.removed == []
    old = "https://docs.example.org/old " + "A" * (ec.MAX_EVIDENCE + 10)
    assert chk("https://docs.example.org/old", [old]).removed


def run_cli(args, env=None):
    import os
    return run_python([str(KIT / "utils" / "assistant" / "evidence_check.py")] + args,
                          capture_output=True, text=True, timeout=60, env=dict(os.environ, **(env or {})))


@pytest.fixture
def files(tmp_path):
    (tmp_path / "d.txt").write_text("Go to https://a.example.org/x and https://b.example.org/y")
    (tmp_path / "e.txt").write_text("https://a.example.org/x")
    return tmp_path


def test_cli_strip_exit_zero_json(files):
    r = run_cli(["check", "--draft", str(files / "d.txt"), "--evidence", str(files / "e.txt"), "--json"],
                {"HARNESS_HOME": str(files)})
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["removed"] == ["https://b.example.org/y"] and not out["held"]


def test_cli_hold_exit_three(files):
    r = run_cli(["check", "--draft", str(files / "d.txt"), "--evidence", str(files / "e.txt"), "--mode", "hold"],
                {"HARNESS_HOME": str(files)})
    assert r.returncode == 3


def test_cli_allow_file_counts_as_evidence(files):
    (files / "a.txt").write_text("https://b.example.org/y")
    r = run_cli(["check", "--draft", str(files / "d.txt"), "--evidence", str(files / "e.txt"),
                 "--allow", str(files / "a.txt"), "--json"], {"HARNESS_HOME": str(files)})
    assert json.loads(r.stdout)["removed"] == []


def test_cli_unreadable_evidence_is_exit_two(files):
    r = run_cli(["check", "--draft", str(files / "d.txt"), "--evidence", str(files / "missing.txt")],
                {"HARNESS_HOME": str(files)})
    assert r.returncode == 2
    assert run_cli(["check"], {"HARNESS_HOME": str(files)}).returncode == 2
