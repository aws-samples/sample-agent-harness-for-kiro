# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/reveal_check.py: pass only when scored, current and above the bar.

Temp files and synthetic scores only.

---
type: code
kind: test
purpose: Cover the reveal checker against spec cases 1 to 8 plus bar, spread and argument negatives
status: active
pii: none
tags: [scope/tests, topic/review]
---
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import reveal_check as rv  # noqa: E402


def make(tmp_path, final, before=None, text="deck body", name="deck.md", bar_file=True, panel=None, hash_of=None):
    art = tmp_path / name
    art.write_text(text)
    h = hashlib.sha256((hash_of if hash_of is not None else text).encode()).hexdigest()
    before = before or {"clarity": 3.0, "facts": 3.0}
    rounds = [{"round": 1, "artifact_sha256": "0" * 64, "dimensions": before},
              {"round": 2, "artifact_sha256": h, **({"reviewers": panel} if panel else {"dimensions": final})}]
    sf = tmp_path / (name + ".polish.json")
    if bar_file:
        sf.write_text(json.dumps({"rounds": rounds}))
    return art, sf


def run(art, *args, capsys=None):
    return rv.main([str(art), "--config", str(art.parent / "none.json"), *args])


def test_pass_prints_table(tmp_path, capsys):  # 1
    art, _ = make(tmp_path, {"clarity": 4.5, "facts": 4.0})
    assert run(art) == 0
    out = capsys.readouterr().out
    assert "dimension | before | after | note" in out and "clarity | 3.0 | 4.5" in out and "PASS" in out
    assert "average | 3.00 | 4.25" in out


def test_edit_after_scoring_is_unscored(tmp_path, capsys):  # 2
    art, _ = make(tmp_path, {"clarity": 4.5, "facts": 4.5})
    art.write_text("deck body, edited")
    assert run(art) == 1
    assert "UNSCORED" in capsys.readouterr().out


def test_no_score_file_exits_2(tmp_path):  # 3
    art, _ = make(tmp_path, {"clarity": 5}, bar_file=False)
    assert run(art) == 2


def test_average_under_bar_fails(tmp_path, capsys):  # 4
    art, _ = make(tmp_path, {"clarity": 3.9, "facts": 3.9})
    assert run(art) == 1
    assert "under the bar" in capsys.readouterr().out


def test_low_dimension_fails_despite_average(tmp_path, capsys):  # 5
    art, _ = make(tmp_path, {"a": 5, "b": 5, "c": 5, "d": 2.8, "e": 5, "f": 5}, before={"a": 3, "b": 3, "c": 3, "d": 3, "e": 3, "f": 3})
    assert run(art) == 1
    out = capsys.readouterr().out
    assert "d" in out.split("dimension(s) below")[1] and "4.63" in out


def test_one_round_only_fails(tmp_path, capsys):  # 6
    art, sf = make(tmp_path, {"clarity": 5})
    data = json.loads(sf.read_text())
    data["rounds"] = data["rounds"][1:]
    sf.write_text(json.dumps(data))
    assert run(art) == 1
    assert "before" in capsys.readouterr().out


@pytest.mark.parametrize("body", ["{not json", "[]", '{"rounds": "x"}', '{"rounds": [1, 2]}',
                                  '{"rounds": [{"dimensions": {"a": 9}}, {"dimensions": {"a": 4}}]}'])
def test_malformed_score_file_exits_1_without_traceback(tmp_path, capsys, body):  # 7
    art, sf = make(tmp_path, {"a": 5})
    sf.write_text(body)
    assert run(art) == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.out + captured.err
    assert "FAIL" in captured.out


def test_high_stakes_suffix_raises_the_bar(tmp_path):  # 8
    cfg = tmp_path / "reveal.json"
    cfg.write_text(json.dumps({"default_bar": 4.0, "high_stakes_bar": 4.5, "kinds": {".pptx": "high_stakes"}}))
    art, _ = make(tmp_path, {"a": 4.2, "b": 4.2}, name="talk.pptx")
    assert rv.main([str(art), "--config", str(cfg)]) == 1
    plain, _ = make(tmp_path, {"a": 4.2, "b": 4.2}, name="note.md")
    assert rv.main([str(plain), "--config", str(cfg)]) == 0
    assert rv.main([str(art), "--config", str(cfg), "--bar", "4.0"]) == 0


def test_panel_spread_is_shown(tmp_path, capsys):
    art, _ = make(tmp_path, None, panel={"r1": {"clarity": 5, "facts": 4}, "r2": {"clarity": 3, "facts": 4}})
    assert run(art) == 0
    assert "panel spread 2.0" in capsys.readouterr().out


def test_missing_artifact_exits_3(tmp_path):
    assert rv.main([str(tmp_path / "ghost.md")]) == 3


def test_explicit_score_file_and_short_hash(tmp_path):
    art, sf = make(tmp_path, {"a": 4.5, "b": 4.5})
    data = json.loads(sf.read_text())
    data["rounds"][-1]["artifact_sha256"] = data["rounds"][-1]["artifact_sha256"][:12]
    other = tmp_path / "elsewhere.json"
    other.write_text(json.dumps(data))
    assert run(art, "--score-file", str(other)) == 0
    data["rounds"][-1]["artifact_sha256"] = "abc"
    other.write_text(json.dumps(data))
    assert run(art, "--score-file", str(other)) == 1


def test_never_edits_inputs(tmp_path):
    art, sf = make(tmp_path, {"a": 4.5, "b": 4.5})
    before = (art.read_bytes(), sf.read_bytes())
    run(art)
    assert (art.read_bytes(), sf.read_bytes()) == before
