# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for the slop linter rules: the 30 examples of the behaviour spec plus CLI, event, density, user rules.

Run:  cd <kit root> && timeout 600 python3 -m pytest -q tests/test_slop_linter_rules.py

---
type: test
kind: unit
purpose: Test the slop linter rule classes against the 30 spec examples
status: active
date: 2026-12-21
pii: none
tags: [scope/tests, topic/unit]
---
"""
import io
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "utils"))
import slop_linter as sl  # noqa: E402

EX = [
 (1, "As noted [oaicite:0]{index=0}.", "BLOCK"),
 (2, "Result:contentReference[oaicite:1]{index=1}", "BLOCK"),
 (3, "See turn0search3 for details", "BLOCK"),
 (4, "Then return2search4 happens", "CLEAN"),
 (5, "Growth was strong [cite: 1, 2].", "BLOCK"),
 (6, "Growth was strong [cite: abc].", "CLEAN"),
 (7, "[cite_start]The plan holds.", "BLOCK"),
 (8, "first (start_span) middle (end_span) last", "BLOCK"),
 (9, "A fact \u30104:0\u2020source\u3011 here", "BLOCK"),
 (10, "A note \u3010only brackets\u3011 here", "CLEAN"),
 (11, "{\"attributableIndex\":\"1234-0\"}", "BLOCK"),
 (12, "Opens with :::writing{variant=\"email\"} and text", "BLOCK"),
 (13, "Source [web: 12] and file [attached_file:2]", "BLOCK"),
 (14, "https://example.com/a?utm_source=chatgpt.com", "BLOCK"),
 (15, "https://example.com/?UTM_SOURCE=OpenAI", "BLOCK"),
 (16, "https://example.com/?utm_source=newsletter", "CLEAN"),
 (17, "https://example.com/?referrer=grok.com", "BLOCK"),
 (18, "```\noai_citation\n```", "CLEAN"),
 (19, "The `turn0search1` handle is residue.", "CLEAN"),
 (20, "> contentReference said the source", "CLEAN"),
 (21, "```\ncurl https://example.com/?utm_source=chatgpt.com\n```", "BLOCK"),
 (22, "Visit `https://example.com/?utm_source=perplexity.ai` now", "BLOCK"),
 (23, "Dear [Your Name],", "WARN"),
 (24, "See [Add details](https://example.com) for more", "CLEAN"),
 (25, "Source: INSERT_SOURCE_URL", "WARN"),
 (26, "published: 2024-XX-XX", "WARN"),
 (27, "Use the format YYYY-MM-DD for dates.", "CLEAN"),
 (28, "In 20XX we will ship. TODO: add quote. [citation needed]. Lorem  Ipsum dolor. Hi <your name>", "WARN"),
 (29, "Docs at https://example.com/TBD/page soon", "WARN"),
 (30, "Hi [Your Name]\nSee turn0search1", "BLOCK"),
]


@pytest.mark.parametrize("n,text,verdict", EX)
def test_examples(n, text, verdict):
    f = sl.scan_text(text)
    assert (sl.worst_severity(f) or "CLEAN") == verdict


def test_ex28_five_warns():
    f = sl.scan_text(EX[27][1])
    assert len(f) == 5 and {x.severity for x in f} == {"WARN"}
    assert len({x.rule for x in f}) == 5


def test_ex30_both_reported():
    sev = {x.severity for x in sl.scan_text(EX[29][1])}
    assert sev == {"BLOCK", "WARN"}


def test_url_message_and_rule_prefix():
    f = sl.scan_text(EX[20][1])
    assert "inside a URL" in f[0].message
    assert all(x.rule.startswith("residue.") for x in f)
    assert sl.scan_text("") == []


def test_non_markdown_ignores_fences():
    assert sl.scan_text("> oaicite", is_markdown=False)
    assert sl.scan_text("`turn0search1`", is_markdown=False)


def test_snippet_and_line():
    f = sl.scan_text("a\n" + "x" * 50 + " oaicite " + "y" * 50)
    assert f[0].line == 2 and f[0].snippet.startswith("...") and f[0].snippet.endswith("...")


def test_event_text():
    ev = {"tool_input": {"channelId": "C1", "text": "hello", "to": "someone" + chr(64) + "example.com",
                         "nested": {"body": "world"}, "content": "A" * 300, "subject": "  "}}
    assert sl.event_text(ev) == "hello\n\nworld"
    assert sl.event_text({"input": json.dumps({"message": "hi"})}) == "hi"
    assert sl.event_text("plain words") == "plain words"


def test_density():
    text = "word " * 10 + "\u2014 \u2014 ; ; ; ; ; ; ; ;"
    ids = {f.rule for f in sl.scan_density(text)}
    assert ids == {"density.em_dash", "density.semicolon"}
    f = sl.scan_density(text, budgets={"density.em_dash": 1e9, "density.semicolon": 1e9})
    assert f == []
    d = sl.scan_density("a - b - c - d")
    assert d[0].rule == "density.spaced_hyphen" and d[0].line == 0 and d[0].snippet == ""
    assert sl.scan_density("```\n\u2014\u2014\u2014\n```") == []
    assert {f.rule for f in sl.scan_density("a \u2013 b \u2013 c")} == {"density.en_dash"}


def test_user_rules(tmp_path, monkeypatch):
    p = tmp_path / "r.json"
    p.write_text(json.dumps([
        {"rule": "synergy", "pattern": "synergy", "message": "no", "flags": "i"},
        {"rule": "bad", "pattern": "(", "message": "x"},
        {"rule": "nomsg", "pattern": "x"},
    ]))
    rules = sl.load_user_rules(str(p))
    assert [r[0] for r in rules] == ["synergy"]
    text = "Synergy and synergy\n`synergy`\n> synergy\nhttps://x.com/synergy\n```\nsynergy\n```"
    f = sl.scan_user_rules(text, rules)
    assert len(f) == 1 and f[0].rule == "user.synergy" and f[0].line == 1
    monkeypatch.setenv("HARNESS_SLOP_RULES", str(p))
    assert len(sl.scan_user_rules("synergy")) == 1
    monkeypatch.setenv("HARNESS_SLOP_RULES", str(tmp_path / "missing.json"))
    assert sl.load_user_rules() == []


def run(monkeypatch, capsys, argv, stdin=""):
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    monkeypatch.setenv("HARNESS_SLOP_RULES", "/nonexistent.json")
    rc = sl.main(argv)
    return rc, capsys.readouterr()


def test_cli_clean(monkeypatch, capsys):
    rc, o = run(monkeypatch, capsys, [], "clean text")
    assert rc == 0 and o.err == "" and o.out == ""


def test_cli_event(monkeypatch, capsys):
    ev = json.dumps({"tool_input": {"channelId": "C0EXAMPLE", "text": "see turn0search1"}})
    rc, o = run(monkeypatch, capsys, ["--event"], ev)
    assert rc == 2 and o.out == "" and o.err.startswith("RESIDUE [residue.")
    assert "C0EXAMPLE" not in o.err.replace("turn0search1", "")
    rc, o = run(monkeypatch, capsys, ["--event"], "{not json")
    assert rc == 0


def test_cli_file_warn(monkeypatch, capsys, tmp_path):
    p = tmp_path / "a.md"
    p.write_text(EX[22][1])
    rc, o = run(monkeypatch, capsys, [str(p)])
    assert rc == 0 and o.err.count("\n") == 1 and o.err.startswith("WARN [placeholder.")
    assert "line 1:" in o.err and " -> " in o.err


def test_cli_ex28_and_density(monkeypatch, capsys):
    rc, o = run(monkeypatch, capsys, [], EX[27][1])
    assert rc == 0 and o.err.count("WARN") == 5
    rc, o = run(monkeypatch, capsys, ["--density"], "a - b - c - d")
    assert rc == 0 and "WARN [density.spaced_hyphen] doc:" in o.err and " -> " not in o.err
