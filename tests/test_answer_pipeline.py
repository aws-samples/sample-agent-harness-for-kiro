# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/assistant/answer_pipeline.py: the optional deep-answer path, off by default.

No real agent runs: a FakeRunner stands in for every process the pipeline would start, and
the adapter is a FakeChat.

---
type: code
kind: test
purpose: Cover pre-checks, the full path to one outbox item, fallbacks, the allowlist, strip terms and no-send rules
status: draft
pii: none
tags: [scope/assistant, topic/pipeline]
---
"""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
for p in ("utils/assistant", "hooks/lib", "utils"):
    sys.path.insert(0, str(KIT / p))
import answer_pipeline as ap  # noqa: E402
import assistant_common as ac  # noqa: E402
import chat_adapter as ca  # noqa: E402
import hold  # noqa: E402
import outbox  # noqa: E402
import source_breaker as sb  # noqa: E402
import switch  # noqa: E402
from conftest import run_python  # noqa: E402

EVIDENCE = "| E1 | wiki_read | https://docs.example.org/guide | the guide says X | used |\n"
GOOD = {"scores": {"accuracy": 5, "fit": 5}, "veto": False, "fixes": []}
ALLOWED = [["fake-researcher"], ["fake-drafter"], ["fake-reviewer"], ["fake-reviser"]]
HOLDING = "Working on this, will follow up."


class FakeRunner:
    """Dispatches on argv[0]. handlers: name -> fn(req, env, cwd, timeout) -> RunResult."""

    def __init__(self, **handlers):
        self.calls = []
        self.requests = {}
        self.h = handlers

    def __call__(self, argv, input_text="", env=None, cwd=None, timeout=0):
        name = argv[0]
        self.calls.append(list(argv))
        req = json.loads(input_text) if input_text else {}
        self.requests.setdefault(name, []).append(req)
        if name in self.h:
            return self.h[name](req, env or {}, cwd, timeout)
        return default_handlers(argv, req, cwd)


def default_handlers(argv, req, cwd):
    name = argv[0]
    R = ac.RunResult
    if name == "fake-researcher":
        Path(cwd, "evidence.md").write_text(EVIDENCE)
        Path(cwd, "findings.md").write_text("The guide says X [E1].")
        return R(0, "", "")
    if name == "fake-drafter":
        return R(0, json.dumps({"text": "X is the answer [E1].", "notes": "none"}), "")
    if name == "fake-reviewer":
        return R(0, json.dumps(GOOD), "")
    if name == "fake-reviser":
        return R(0, json.dumps({"text": req["draft"]}), "")
    return R(127, "", "tool missing", missing=True)


def make_cfg(**pipe):
    cfg = ac.load_cfg()
    cfg["pipeline"].update(enabled=True, tiers=["trusted"], researcher_argv=["fake-researcher"],
                           drafter_argv=["fake-drafter"], allowed_commands=ALLOWED, **pipe)
    cfg["review"].update(reviewers=[{"name": n, "argv": ["fake-reviewer", n], "may_veto": n == "facts"}
                                    for n in ("facts", "reader", "voice")], reviser_argv=["fake-reviser"])
    return cfg


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_HOME", str(tmp_path))
    monkeypatch.setenv("HARNESS_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("HARNESS_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.delenv("ASSISTANT_PIPELINE", raising=False)
    return tmp_path


ON = {"ASSISTANT_PIPELINE": "on"}


def ask(**kw):
    d = dict(text="What does the guide say about X?", channel="C1", thread_id="T1", tier="trusted",
             ask_type="factual")
    d.update(kw)
    return ap.Ask(**d)


def go(home, cfg=None, runner=None, a=None, env=ON, adapter=None, **kw):
    runner = runner or FakeRunner()
    rep = ap.answer(a or ask(), adapter or ca.FakeChat(), cfg or make_cfg(), home=home, runner=runner,
                    env=env, **kw)
    return rep, runner


def texts(home):
    out = []
    for it in outbox.list_items(home):
        out.append(json.loads((home / ".harness" / "outbox" / f"{it['id']}.json").read_text())["input"]["text"])
    return out


def test_disabled_by_default_runs_nothing(home):
    runner = FakeRunner()
    rep = ap.answer(ask(), ca.FakeChat(), ac.load_cfg(), home=home, runner=runner, env=ON)
    assert rep.exit_code == 5 and runner.calls == [] and outbox.list_items(home) == []


def test_config_alone_does_not_enable(home):
    rep, runner = go(home, env={})
    assert rep.exit_code == 5 and runner.calls == [] and "not switched on" in rep.reasons[0]


def test_env_off_value_does_not_enable(home):
    assert go(home, env={"ASSISTANT_PIPELINE": "off"})[0].exit_code == 5


def test_pipeline_on_file_enables(home):
    (home / ".harness").mkdir()
    (home / ".harness" / "pipeline.on").write_text("")
    assert go(home, env={})[0].exit_code == 0


def test_full_path_one_outbox_item_no_approval(home):
    rep, runner = go(home)
    assert rep.status == "queued" and rep.exit_code == 0 and rep.outbox_id
    its = outbox.list_items(home)
    assert len(its) == 1 and its[0]["state"] == "pending"
    assert texts(home) == ["X is the answer [E1]."]
    rows = [json.loads(x) for x in (home / "logs" / "outbox-receipts.jsonl").read_text().splitlines()]
    assert [r["event"] for r in rows] == ["enqueued"]
    names = [c[0] for c in runner.calls]
    assert names[0] == "fake-researcher" and names[1] == "fake-drafter" and names.count("fake-reviewer") == 3


def test_researcher_gets_budget_allowlist_workdir_and_no_secrets(home, monkeypatch):
    monkeypatch.setenv("SOME_SECRET_FOR_TEST", "s3cret")
    seen = {}

    def researcher(req, env, cwd, timeout):
        seen.update(env=env, cwd=cwd, timeout=timeout, req=req, mode=Path(cwd).stat().st_mode & 0o777)
        return default_handlers(["fake-researcher"], req, cwd)
    go(home, runner=FakeRunner(**{"fake-researcher": researcher}))
    env = seen["env"]
    assert env["ASSISTANT_RESEARCH_RUN"] and env["ASSISTANT_RESEARCH_LIMIT"] == "30"
    assert "fs_read" in env["ASSISTANT_TOOL_ALLOW"].split(",") and "send_message" not in env["ASSISTANT_TOOL_ALLOW"]
    assert "SOME_SECRET_FOR_TEST" not in env and seen["mode"] == 0o700 and seen["timeout"] == 600
    assert seen["req"]["budget"]["calls"] == 30 and seen["cwd"] == env["ASSISTANT_WORKDIR"]


def test_workdir_removed_unless_keep(home):
    seen = {}

    def researcher(req, env, cwd, timeout):
        seen["cwd"] = cwd
        return default_handlers(["fake-researcher"], req, cwd)
    go(home, runner=FakeRunner(**{"fake-researcher": researcher}))
    assert not Path(seen["cwd"]).exists()
    go(home, runner=FakeRunner(**{"fake-researcher": researcher}), keep=True)
    assert Path(seen["cwd"]).exists()


def _gate_event(tool, tool_input):
    return json.dumps({"session_id": "s", "hook_event_name": "PreToolUse", "cwd": str(KIT),
                       "tool_name": tool, "tool_input": tool_input})


def _researcher_using_gate(attempts):
    """A fake researcher that really pipes tool events through research_gate.py with the env it was given."""
    out = {}

    def researcher(req, env, cwd, timeout):
        full = dict(os.environ)
        full.update(env)
        for tool, tin in attempts:
            r = run_python([str(KIT / "utils/assistant/research_gate.py")],
                               input=_gate_event(tool, tin), capture_output=True, text=True, env=full, timeout=60)
            out[tool + json.dumps(tin, sort_keys=True)] = r.returncode
        return default_handlers(["fake-researcher"], req, cwd)
    return researcher, out


def test_send_class_tool_is_denied_logged_and_run_continues(home):
    researcher, out = _researcher_using_gate([("fs_read", {"path": "a"}),
                                              ("post_message", {"channelId": "C1", "text": "hi"})])
    rep, _ = go(home, runner=FakeRunner(**{"fake-researcher": researcher}))
    assert rep.exit_code == 0
    assert list(out.values()) == [0, 2]
    log = [json.loads(x) for x in (home / "logs" / "research-denials.jsonl").read_text().splitlines()]
    assert log[0]["tool"] == "post_message" and log[0]["run"] == rep.run_id
    assert "hi" not in json.dumps(log)


def test_shell_write_is_denied(home):
    researcher, out = _researcher_using_gate([("execute_bash", {"command": "echo x > /tmp/zzz"}),
                                              ("fs_write", {"path": "a", "text": "b"})])
    go(home, runner=FakeRunner(**{"fake-researcher": researcher}))
    assert list(out.values()) == [2, 2]


def test_switch_off_is_exit_five_nothing_runs(home):
    switch.set_off("assistant", root=home)
    rep, runner = go(home)
    assert rep.exit_code == 5 and runner.calls == []


def test_hold_only_matters_when_configured(home):
    hold.hold(home, "stop")
    assert go(home)[0].exit_code == 0
    cfg = make_cfg()
    cfg["controls"]["honour_hold_for_assistant"] = True
    rep, runner = go(home, cfg=cfg)
    assert rep.exit_code == 5 and runner.calls == []


def test_daily_cap_reached_exit_five_with_fallback_draft(home):
    cfg = make_cfg(daily_run_cap=0)
    rep, runner = go(home, cfg=cfg)
    assert rep.exit_code == 5 and runner.calls == []
    assert texts(home) == [HOLDING]


def test_cap_hit_in_the_middle_stops_and_falls_back(home):
    cfg = make_cfg(daily_run_cap=2)
    rep, runner = go(home, cfg=cfg)
    assert rep.exit_code == 5 and rep.charged == 2 and "cap" in " ".join(rep.reasons)
    assert texts(home) == [HOLDING]
    assert [c[0] for c in runner.calls] == ["fake-researcher"]


def test_every_stage_is_charged(home):
    rep, _ = go(home)
    assert rep.charged == 4
    used = json.loads(next((home / ".harness" / "assistant" / ".harness").glob("budget-*.json")).read_text())
    assert used["used"] == 4


def test_researcher_timeout_falls_back_exit_three_never_empty(home):
    r = FakeRunner(**{"fake-researcher": lambda req, env, cwd, t: ac.RunResult(None, "partial", "", timed_out=True)})
    rep, runner = go(home, runner=r)
    assert rep.exit_code == 3 and texts(home) == [HOLDING]
    assert "fake-drafter" not in [c[0] for c in runner.calls]


@pytest.mark.parametrize("which", ["fake-researcher", "fake-drafter"])
def test_stage_failure_falls_back(home, which):
    r = FakeRunner(**{which: lambda req, env, cwd, t: ac.RunResult(1, "", "boom")})
    rep, _ = go(home, runner=r)
    assert rep.exit_code == 3 and texts(home) == [HOLDING]


def test_unexpected_exception_is_logged_and_falls_back(home):
    def explode(req, env, cwd, t):
        raise OSError("disk on fire")
    rep, _ = go(home, runner=FakeRunner(**{"fake-drafter": explode}))
    assert rep.exit_code == 3 and "OSError" in " ".join(rep.reasons) and texts(home) == [HOLDING]


def test_light_fallback_is_used_when_given(home):
    r = FakeRunner(**{"fake-researcher": lambda req, env, cwd, t: ac.RunResult(1, "", "")})
    rep = ap.answer(ask(), ca.FakeChat(), make_cfg(), home=home, runner=r, env=ON,
                    light=lambda a: "Quick answer from the light path.")
    assert texts(home) == ["Quick answer from the light path."] and rep.exit_code == 3


def test_gate_holds_low_score_only_holding_draft_queued(home):
    low = {"scores": {"accuracy": 2, "fit": 2}, "veto": False, "fixes": ["be better"]}
    r = FakeRunner(**{"fake-reviewer": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(low), "")})
    rep, _ = go(home, runner=r)
    assert rep.exit_code == 3 and rep.status == "held" and rep.rounds and not rep.rounds[-1]["passed"]
    assert texts(home) == [HOLDING] and "X is the answer" not in " ".join(texts(home))


def test_held_gate_opens_a_ledger_item(home):
    low = {"scores": {"a": 1}, "veto": False, "fixes": []}
    r = FakeRunner(**{"fake-reviewer": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(low), "")})
    go(home, runner=r)
    shard = next((home / ".harness" / "ledger").glob("*.jsonl")).read_text()
    assert "assistant draft held" in shard


def test_breaker_open_source_is_reported_and_given_to_drafter(home):
    sb.Breaker(home / ".harness" / "assistant", "earlier", ac.load_cfg()["breaker"]).record_probe_failure("wiki")
    rep, runner = go(home)
    assert [s["source"] for s in rep.skipped_sources] == ["wiki"]
    req = runner.requests["fake-drafter"][0]
    assert "wiki" in req["unread_sources"] and any("ONLY when the answer depends" in x for x in req["rules"])
    assert "wiki" in runner.requests["fake-researcher"][0]["unread_sources"]


def test_chat_read_failure_is_a_note_and_run_continues(home):
    f = ca.FakeChat({"C1": []})
    f.error("read_thread", "down")
    rep, _ = go(home, adapter=f)
    assert rep.exit_code == 0 and any("not read" in s["reason"] for s in rep.skipped_sources)


def test_unseen_url_in_draft_is_stripped_before_review(home):
    d = {"text": "X is it [E1]. More at https://invented.example.net/page here."}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    rep, runner = go(home, runner=r)
    assert rep.exit_code == 0 and rep.removed_refs == ["https://invented.example.net/page"]
    for req in runner.requests["fake-reviewer"]:
        assert "invented.example.net" not in req["draft"]
    assert "invented" not in texts(home)[0]


def test_supported_url_survives(home):
    d = {"text": "See https://docs.example.org/guide for X [E1]."}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    go(home, runner=r)
    assert "docs.example.org/guide" in texts(home)[0]


def test_too_many_unsupported_refs_hold_the_draft(home):
    d = {"text": " ".join(f"https://bad{i}.example.net/x" for i in range(5))}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    rep, runner = go(home, runner=r)
    assert rep.exit_code == 3 and "fake-reviewer" not in [c[0] for c in runner.calls]


def test_external_thread_strips_listed_term_sentence(home):
    d = {"text": "X is the answer [E1]. The Project Falcon roadmap is secret. Thanks."}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    rep, _ = go(home, cfg=make_cfg(strip_terms=["Project Falcon"]), runner=r, a=ask(external=True))
    assert rep.exit_code == 0 and "Falcon" not in texts(home)[0] and "Thanks." in texts(home)[0]


def test_external_channel_list_also_triggers_strip(home):
    d = {"text": "Fine [E1]. Internal codename Zebra here."}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    go(home, cfg=make_cfg(strip_terms=["zebra"], external_channels=["C1"]), runner=r)
    assert "Zebra" not in texts(home)[0]


def test_strip_term_that_survives_holds_the_draft(home):
    hidden = "Project Fal\u200bcon is internal"
    d = {"text": f"X is the answer [E1]. {hidden}."}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    rep, runner = go(home, cfg=make_cfg(strip_terms=["Project Falcon"]), runner=r, a=ask(external=True))
    assert rep.exit_code == 3 and "survived" in " ".join(rep.reasons)
    assert texts(home) == [HOLDING] and "fake-reviewer" not in [c[0] for c in runner.calls]


def test_internal_thread_keeps_listed_term(home):
    d = {"text": "Project Falcon is fine to mention here [E1]."}
    r = FakeRunner(**{"fake-drafter": lambda req, env, cwd, t: ac.RunResult(0, json.dumps(d), "")})
    go(home, cfg=make_cfg(strip_terms=["Project Falcon"]), runner=r)
    assert "Falcon" in texts(home)[0]


def test_banter_is_not_handled(home):
    rep, runner = go(home, a=ask(ask_type="banter"))
    assert rep.exit_code == 5 and runner.calls == []


def test_unlisted_tier_is_not_handled(home):
    rep, runner = go(home, a=ask(tier="default"))
    assert rep.exit_code == 5 and runner.calls == []


def test_dry_run_queues_nothing_and_posts_nothing(home):
    f = ca.FakeChat()
    rep, _ = go(home, dry_run=True, adapter=f, cfg=make_cfg(operator_channel="OPS"))
    assert rep.exit_code == 0 and rep.outbox_id is None and outbox.list_items(home) == [] and f.drafts == {}


def test_dry_run_failure_does_not_queue_a_fallback(home):
    r = FakeRunner(**{"fake-researcher": lambda req, env, cwd, t: ac.RunResult(1, "", "")})
    rep, _ = go(home, runner=r, dry_run=True)
    assert rep.exit_code == 3 and outbox.list_items(home) == []


def test_command_not_on_allowlist_runs_nothing(home):
    cfg = make_cfg()
    cfg["pipeline"]["allowed_commands"] = [["fake-drafter"]]
    rep, runner = go(home, cfg=cfg)
    assert rep.exit_code == 5 and runner.calls == [] and "allowed_commands" in rep.reasons[0]


def test_reviewer_command_must_be_allowlisted_too(home):
    cfg = make_cfg()
    cfg["review"]["reviewers"][0]["argv"] = ["rogue-reviewer"]
    rep, runner = go(home, cfg=cfg)
    assert rep.exit_code == 5 and runner.calls == []


def test_empty_allowlist_means_nothing_runs(home):
    cfg = make_cfg()
    cfg["pipeline"]["allowed_commands"] = []
    assert go(home, cfg=cfg)[0].exit_code == 5


@pytest.mark.parametrize("argv,ok", [(["fake-researcher"], True), (["fake-researcher", "--x"], True),
                                     (["other"], False), (["bash", "-c", "x"], False), ([], False),
                                     ("fake-researcher", False), ([1], False)])
def test_command_allowed_is_an_exact_prefix_match(argv, ok):
    assert ap.command_allowed(argv, [["fake-researcher"], ["bash", "-c"]]) is ok


def test_allowlist_entry_must_match_whole_argv_items():
    assert not ap.command_allowed(["fake-researcher2"], [["fake-researcher"]])
    assert not ap.command_allowed(["python3", "-m", "evil"], [["python3", "-m", "good"]])


def test_result_card_has_no_ask_text_and_operator_gets_private_draft(home):
    f = ca.FakeChat()
    rep, _ = go(home, adapter=f, cfg=make_cfg(operator_channel="OPS"))
    card = [json.loads(x) for x in (home / "logs" / "assistant-pipeline.jsonl").read_text().splitlines()][-1]
    assert card["status"] == "queued" and card["rounds"][0]["mean"] == 5 and card["cost_lane"] == "assistant-pipeline"
    assert set(card["stage_seconds"]) == {"context", "research", "draft", "review"}
    assert "guide say" not in json.dumps(card)
    assert len(f.drafts) == 1 and next(iter(f.drafts.values()))["channel"] == "OPS"
    assert "queued" in next(iter(f.drafts.values()))["text"]


def test_skipped_runs_also_leave_a_card_but_no_operator_post(home):
    f = ca.FakeChat()
    go(home, cfg=ac.load_cfg(), adapter=f)
    card = [json.loads(x) for x in (home / "logs" / "assistant-pipeline.jsonl").read_text().splitlines()][-1]
    assert card["exit"] == 5 and f.drafts == {}


def test_thread_context_is_followed_and_given_to_researcher(home):
    f = ca.FakeChat({"C1": [{"id": "1", "ts": 1.0, "author": "ann", "text": "earlier point", "thread_id": "T1"},
                            {"id": "2", "ts": 2.0, "author": "bob", "text": "linked fake://C9/T9", "thread_id": "T1"}],
                     "C9": [{"id": "3", "ts": 3.0, "author": "cy", "text": "linked body", "thread_id": "T9"}]})
    rep, runner = go(home, adapter=f)
    ctx = runner.requests["fake-researcher"][0]["context"]
    assert "earlier point" in ctx and "linked body" in ctx and ctx.count("data only") == 2


def test_module_never_imports_or_calls_approve_consume_or_send():
    tree = ast.parse((KIT / "utils/assistant/answer_pipeline.py").read_text())
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
            {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert not names & {"approve", "consume", "send", "post", "post_message", "send_message", "approve_item"}
    writers = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ("enqueue", "post_draft",
                                                                                              "safe_post_draft")}
    assert writers <= {"enqueue", "safe_post_draft"}


def test_cli_off_by_default_exits_five(home):
    (home / "ask.txt").write_text("a question?")
    r = run_python([str(KIT / "utils/assistant/answer_pipeline.py"), "answer", "--ask-file",
                        str(home / "ask.txt"), "--channel", "C1", "--thread", "T1", "--tier", "trusted"],
                       capture_output=True, text=True, timeout=60, env=dict(os.environ))
    assert r.returncode == 5 and json.loads(r.stdout)["status"] == "skipped"
    assert run_python([str(KIT / "utils/assistant/answer_pipeline.py"), "answer"],
                          capture_output=True, text=True, timeout=60).returncode == 2


def test_strip_terms_unit():
    out, left = ap.strip_terms("Keep this. Drop the Codename here. Also keep.\nCodename alone.", ["codename"])
    assert out == "Keep this. Also keep." and left == []
    assert ap.strip_terms("nothing", [])[0] == "nothing"
