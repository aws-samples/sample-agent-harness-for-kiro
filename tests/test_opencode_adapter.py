# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""OpenCode adapter: installer round trip, agent mapping, and the gate plugin's block/allow contract.

---
type: test
kind: unit
purpose: Test the OpenCode installer round trip, agent mapping and the gate plugin's block and allow contract
status: active
date: 2026-12-20
pii: none
tags: [scope/tests, topic/unit]
---
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import run_python  # noqa: E402

KIT = Path(__file__).resolve().parent.parent
ADAPTER = KIT / "adapters" / "opencode"


def run(*args):
    return run_python([*args], capture_output=True, text=True)


@pytest.fixture()
def project(tmp_path):
    assert run(str(KIT / "install.py"), "--profile", "assistant", "--target", str(tmp_path), "--apply").returncode == 0
    return tmp_path


def oc(target, *extra):
    return run(str(ADAPTER / "install_opencode.py"), "--target", str(target), *extra)


def test_refuses_without_harness(tmp_path):
    out = oc(tmp_path, "--apply")
    assert out.returncode == 2 and "no installed harness" in out.stdout


def test_dry_run_then_apply_then_noop(project):
    assert oc(project).returncode == 0
    assert not (project / "opencode.json").exists()
    assert oc(project, "--apply").returncode == 0
    cfg = json.loads((project / "opencode.json").read_text())
    assert cfg["instructions"] == [".kiro/steering/*.md"]
    assert cfg["model"].startswith("litellm/")
    assert "{env:LITELLM_API_KEY}" in json.dumps(cfg)          # no key written to disk
    assert (project / ".opencode" / "plugins" / "harness-gates.js").is_file()
    assert (project / ".opencode" / "skills").is_symlink()
    assert list((project / ".opencode" / "agents").glob("*.md"))
    again = oc(project, "--apply")
    assert " 0 new" in again.stdout and " 0 you changed" in again.stdout


def test_user_edit_is_kept(project):
    oc(project, "--apply")
    cfg = project / "opencode.json"
    doc = json.loads(cfg.read_text())
    doc["model"] = "litellm/qwen3-coder-next"
    cfg.write_text(json.dumps(doc, indent=2) + "\n")
    edited = cfg.read_text()
    oc(project, "--apply")
    assert cfg.read_text() == edited and (project / "opencode.json.kit-new").exists()


def test_bedrock_provider(project):
    oc(project, "--provider", "bedrock", "--apply")
    cfg = json.loads((project / "opencode.json").read_text())
    assert cfg["model"].startswith("amazon-bedrock/") and "provider" not in cfg


def test_read_only_agent_maps_to_edit_deny():
    sys.path.insert(0, str(ADAPTER))
    from install_opencode import agent_markdown
    md = agent_markdown({"description": "reviewer", "prompt": "Review.",
                         "permissions": {"rules": [{"capability": "fs_write", "effect": "deny", "match": ["**"]},
                                                   {"capability": "shell", "effect": "deny", "match": ["*"]}]}})
    assert "edit: deny" in md and "bash: deny" in md and md.rstrip().endswith("Review.")


NODE_HARNESS = r"""
import { HarnessGates } from "%s"
const p = await HarnessGates({ directory: process.argv[2] })
const call = async (tool, args) => {
  try { await p["tool.execute.before"]({ tool, sessionID: "t" }, { args }); return "ALLOW" }
  catch (e) { return "BLOCK " + e.message }
}
const out = {
  harness_edit: await call("edit", { filePath: "gate-tools.json", oldString: "a", newString: "b" }),
  normal_write: await call("write", { filePath: "notes.txt", content: "hi" }),
  bash_ok: await call("bash", { command: "echo hi" }),
  bash_gate: await call("bash", { command: "git commit -m x" }),
}
console.log(JSON.stringify(out))
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plugin_blocks_harness_edits_and_honours_gate_exit_codes(project, tmp_path_factory):
    hooks = project / ".kiro" / "hooks"
    # One enabled shell gate: exit 2 on "git commit", allow anything else.
    gate = tmp_path_factory.mktemp("g") / "gate.py"
    gate.write_text("import json,sys\ne=json.load(sys.stdin)\n"
                    "c=e['tool_input'].get('command','')\n"
                    "if 'git commit' in c:\n"
                    "    print('test gate: no', file=sys.stderr)\n"
                    "    sys.exit(2)\n")
    for f in hooks.glob("*.json"):
        doc = json.loads(f.read_text())
        for h in doc.get("hooks", []):
            h["enabled"] = False
        f.write_text(json.dumps(doc))
    (hooks / "zz-test.json").write_text(json.dumps({"version": "v1", "hooks": [{
        "name": "test-gate", "trigger": "PreToolUse", "matcher": "execute_bash",
        "action": {"type": "command", "command": f"{sys.executable} {gate}"}}]}))
    script = tmp_path_factory.mktemp("n") / "run.mjs"
    script.write_text(NODE_HARNESS % (ADAPTER / "harness-gates.js").as_uri())
    out = subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["harness_edit"].startswith("BLOCK") and "part of the harness" in r["harness_edit"]
    assert r["normal_write"] == "ALLOW" and r["bash_ok"] == "ALLOW"
    assert r["bash_gate"].startswith("BLOCK") and "test gate: no" in r["bash_gate"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plugin_fails_closed_on_crashing_gate(project, tmp_path_factory):
    hooks = project / ".kiro" / "hooks"
    for f in hooks.glob("*.json"):
        doc = json.loads(f.read_text())
        for h in doc.get("hooks", []):
            h["enabled"] = False
        f.write_text(json.dumps(doc))
    (hooks / "zz-crash.json").write_text(json.dumps({"version": "v1", "hooks": [{
        "name": "crash", "trigger": "PreToolUse", "matcher": "*",
        "action": {"type": "command", "command": f"{sys.executable} -c 'raise SystemExit(1)'"}}]}))
    script = tmp_path_factory.mktemp("n") / "run.mjs"
    script.write_text(NODE_HARNESS % (ADAPTER / "harness-gates.js").as_uri())
    out = subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout)
    assert r["bash_ok"].startswith("BLOCK") and "fail-closed" in r["bash_ok"]


def test_stub_mcp_logs_calls_and_sends_nothing(tmp_path):
    log = tmp_path / "stub.jsonl"
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "post_draft", "arguments": {"channel": "general", "text": "hi"}}}]
    out = run_python([str(ADAPTER / "test_mcp_stub.py")], input="\n".join(map(json.dumps, msgs)) + "\n",
                         capture_output=True, text=True, timeout=30, env={**__import__("os").environ, "STUB_MCP_LOG": str(log)})
    replies = [json.loads(x) for x in out.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert {t["name"] for t in replies[1]["result"]["tools"]} == {"post_message", "post_draft"}
    assert "nothing sent" in replies[2]["result"]["content"][0]["text"]
    assert json.loads(log.read_text())["tool"] == "post_draft"


def test_check_reports_not_executed_without_proxy(monkeypatch):
    sys.path.insert(0, str(ADAPTER))
    import check_opencode
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    monkeypatch.delenv("LITELLM_API_KEY", raising=False)
    monkeypatch.setattr(check_opencode.shutil, "which", lambda name: "/bin/" + name)
    assert check_opencode.main(["--only", "A1"]) == 3


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plugin_writes_decision_log_without_arguments(project, tmp_path_factory):
    script = tmp_path_factory.mktemp("n") / "run.mjs"
    script.write_text(NODE_HARNESS % (ADAPTER / "harness-gates.js").as_uri())
    subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    lines = [json.loads(x) for x in (project / "logs" / "opencode-gates.jsonl").read_text().splitlines()]
    assert {"edit", "write", "bash"} <= {x["tool"] for x in lines}
    assert any(x["decision"] == "block" and x["gate"] == "opencode" for x in lines)
    assert "git commit" not in json.dumps(lines)       # arguments are never logged


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plugin_ignores_prototype_names_and_blocks_on_bad_matcher(project, tmp_path_factory):
    hooks = project / ".kiro" / "hooks"
    for f in hooks.glob("*.json"):
        doc = json.loads(f.read_text())
        for h in doc.get("hooks", []):
            h["enabled"] = False
        f.write_text(json.dumps(doc))
    script = tmp_path_factory.mktemp("n") / "proto.mjs"
    script.write_text(r"""
import { HarnessGates } from "%s"
const p = await HarnessGates({ directory: process.argv[2] })
const call = async (tool) => {
  try { await p["tool.execute.before"]({ tool, sessionID: "t" }, { args: {} }); return "ALLOW" }
  catch (e) { return "BLOCK " + e.message }
}
console.log(JSON.stringify({ ctor: await call("constructor"), proto: await call("__proto__") }))
""" % (ADAPTER / "harness-gates.js").as_uri())
    out = subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout)
    assert r == {"ctor": "ALLOW", "proto": "ALLOW"}, r      # mapped as MCP-style names, no crash
    (hooks / "zz-bad.json").write_text(json.dumps({"version": "v1", "hooks": [{
        "name": "bad", "trigger": "PreToolUse", "matcher": "(" * 3,
        "action": {"type": "command", "command": "true"}}]}))
    out = subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout)
    assert r["ctor"].startswith("BLOCK") and "fail-closed" in r["ctor"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plugin_checks_every_path_in_a_patch_and_logs_subagents(project, tmp_path_factory):
    script = tmp_path_factory.mktemp("n") / "patch.mjs"
    script.write_text(r"""
import { HarnessGates } from "%s"
const p = await HarnessGates({ directory: process.argv[2] })
const call = async (tool, args, sessionID = "root") => {
  try { await p["tool.execute.before"]({ tool, sessionID }, { args }); return "ALLOW" }
  catch (e) { return "BLOCK " + e.message }
}
const hidden = "*** Begin Patch\n*** Update File: notes.txt\n+x\n*** Update File: hooks/outbound_gate.py\n+y\n*** End Patch"
const out = {
  apply_patch_hidden: await call("apply_patch", { patchText: hidden }),
  patch_unified: await call("patch", { patchText: "--- a/notes.txt\n+++ b/gate-tools.json\n@@\n+z" }),
  patch_ok: await call("apply_patch", { patchText: "*** Begin Patch\n*** Add File: notes.txt\n+ok\n*** End Patch" }),
}
await p.event({ event: { type: "session.created", properties: { info: { id: "child1", parentID: "root", agent: "aletheia" } } } })
await p.event({ event: { type: "message.updated", properties: { info: { role: "assistant", sessionID: "child1", finish: "stop" } } } })
out.child_bash = await call("bash", { command: "echo hi" }, "child1")
console.log(JSON.stringify(out))
""" % (ADAPTER / "harness-gates.js").as_uri())
    out = subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout)
    assert r["apply_patch_hidden"].startswith("BLOCK") and "hooks/outbound_gate.py" in r["apply_patch_hidden"]
    assert r["patch_unified"].startswith("BLOCK") and "gate-tools.json" in r["patch_unified"]
    assert r["patch_ok"] == "ALLOW" and r["child_bash"] == "ALLOW"
    lines = [json.loads(x) for x in (project / "logs" / "opencode-gates.jsonl").read_text().splitlines()]
    assert {"event": "subagent_started", "agent": "aletheia"}.items() <= next(x for x in lines if x.get("event") == "subagent_started").items()
    assert any(x.get("event") == "subagent_answered" and x["agent"] == "aletheia" for x in lines)
    assert any(x.get("tool") == "bash" and x.get("in_subagent") == "aletheia" for x in lines)
    assert "hooks/outbound_gate.py" not in json.dumps([x for x in lines if x.get("decision") == "allow"])


# ---- OpenCode 2 -------------------------------------------------------------------------------
NODE_V2 = r"""
import plugin, { HarnessGates } from "%s"
const hooks = {}
const ctx = { location: { directory: process.argv[2] },
  tool: { hook: async (name, cb) => { hooks[name] = cb; return { dispose: async () => {} } } },
  event: { subscribe: () => ({ [Symbol.asyncIterator]: () => ({ next: () => new Promise(() => {}) }) }) } }
await plugin.setup(ctx)
const call = async (tool, input, codemode = false) => {
  try { await hooks["execute.before"]({ tool, input, codemode, sessionID: "s", agent: "build", messageID: "m", id: "c" }); return "ALLOW" }
  catch (e) { return "BLOCK " + e.message }
}
const out = {
  shape: typeof plugin.id === "string" && typeof plugin.setup === "function" && typeof plugin.server === "function"
         && typeof HarnessGates === "function",
  harness_edit: await call("edit", { path: process.argv[2] + "/gate-tools.json", oldString: "a", newString: "b" }),
  normal_write: await call("write", { path: "notes.txt", content: "hi" }),
  shell_gate: await call("shell", { command: "git commit -m x" }),
  codemode_send: await call("chat_post_message", { channel: "g", text: "hi" }, true),
  automation: await call("automation_create", { name: "x" }),
  browser_click: await call("browser_click", { ref: "1" }),
  browser_snapshot: await call("browser_snapshot", {}),
}
console.log(JSON.stringify(out))
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_plugin_v2_contract(project, tmp_path_factory):
    hooks = project / ".kiro" / "hooks"
    gate = tmp_path_factory.mktemp("g") / "gate.py"
    gate.write_text("import json,sys\ne=json.load(sys.stdin)\nn=e['tool_name']\nc=e['tool_input'].get('command','')\n"
                    "if 'git commit' in c or n.endswith('post_message'):\n    print('test gate: no', file=sys.stderr)\n"
                    "    sys.exit(2)\n")
    for f in hooks.glob("*.json"):
        doc = json.loads(f.read_text())
        for h in doc.get("hooks", []):
            h["enabled"] = False
        f.write_text(json.dumps(doc))
    (hooks / "zz-test.json").write_text(json.dumps({"version": "v1", "hooks": [{
        "name": "test-gate", "trigger": "PreToolUse", "matcher": "*",
        "action": {"type": "command", "command": f"{sys.executable} {gate}"}}]}))
    script = tmp_path_factory.mktemp("n") / "run.mjs"
    script.write_text(NODE_V2 % (ADAPTER / "harness-gates.js").as_uri())
    out = subprocess.run(["node", str(script), str(project)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["shape"] is True                         # loads on 1.x (server, HarnessGates) and 2.x (id, setup)
    assert r["harness_edit"].startswith("BLOCK") and "part of the harness" in r["harness_edit"]
    assert r["normal_write"] == "ALLOW"
    assert r["shell_gate"].startswith("BLOCK") and r["codemode_send"].startswith("BLOCK")
    assert "HARNESS_ALLOW_AUTOMATIONS" in r["automation"] and "HARNESS_ALLOW_BROWSER_ACTIONS" in r["browser_click"]
    assert r["browser_snapshot"] == "ALLOW"
    log = [json.loads(x) for x in (project / "logs" / "opencode-gates.jsonl").read_text().splitlines()]
    assert any(x.get("codemode") and x["tool"] == "chat_post_message" and x["decision"] == "block" for x in log)
    assert all("input" not in x and "args" not in x for x in log)


def test_v2_config_shape(project):
    assert oc(project, "--opencode-version", "2", "--apply").returncode == 0
    cfg = json.loads((project / "opencode.json").read_text())
    assert "providers" in cfg and "provider" not in cfg and "plugin" not in cfg
    assert cfg["providers"]["litellm"]["package"] == "aisdk:@ai-sdk/openai-compatible"
    assert cfg["providers"]["litellm"]["settings"]["apiKey"] == "{env:LITELLM_API_KEY}"
    md = (project / ".opencode" / "agents" / "aletheia.md").read_text()
    assert "permissions:" in md and "action: edit" in md and "permission:\n" not in md


def test_unknown_binary_falls_back_to_1x_shape(project):
    out = oc(project, "--opencode", "/nonexistent/opencode", "--apply")
    assert out.returncode == 0 and "1.x and 2.x both read" in out.stdout
    assert "provider" in json.loads((project / "opencode.json").read_text())


@pytest.mark.parametrize("major", ["1", "2"])
def test_frugal_profile_maps_every_job_to_a_role(project, major):
    assert oc(project, "--opencode-version", major, "--models", "frugal-oss", "--apply").returncode == 0
    cfg = json.loads((project / "opencode.json").read_text())
    roles = json.loads((ADAPTER / "model-roles.json").read_text())["profiles"]["frugal-oss"]
    assert cfg["model"] == f"litellm/{roles['main']}"
    models = (cfg.get("providers") or cfg.get("provider"))["litellm"]["models"]
    assert set(roles.values()) <= set(models)
    assert models[roles["small"]]["limit"]["output"] <= 8000      # Nova Micro rejects > 10,000 output tokens
    title = cfg["agents"]["title"]["model"] if major == "2" else cfg["small_model"]
    assert title == f"litellm/{roles['small']}"
    md = (project / ".opencode" / "agents" / "aletheia.md").read_text()
    assert f"model: litellm/{roles['review']}" in md
    import yaml
    proxy = yaml.safe_load((ADAPTER / "litellm.example.yaml").read_text())
    aliases = proxy["router_settings"]["model_group_alias"]
    names = {m["model_name"] for m in proxy["model_list"]}
    assert set(roles.values()) <= set(aliases) and set(aliases.values()) <= names   # every role resolves


def test_frugal_needs_the_litellm_provider(project):
    out = oc(project, "--provider", "bedrock", "--models", "frugal")
    assert out.returncode == 2 and "needs --provider litellm" in out.stdout
