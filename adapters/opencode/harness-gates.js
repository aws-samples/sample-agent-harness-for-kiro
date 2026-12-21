// SAMPLE CODE - for instruction purposes only. Not for production use.
// Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
// SPDX-License-Identifier: MIT-0
/*
---
type: code
kind: plugin
purpose: OpenCode plugin that runs the harness's Kiro-format PreToolUse gates before every OpenCode tool call
status: active
date: 2026-12-20
pii: none
tags: [scope/adapters, topic/plugin]
---
*/
// OpenCode plugin: run the harness's Kiro-format PreToolUse gates before every OpenCode tool call.
//
// One file for both OpenCode lines, installed to .opencode/plugins/harness-gates.js by
// adapters/opencode/install_opencode.py:
//   OpenCode 1.x  calls the exported function HarnessGates ("tool.execute.before" hook).
//   OpenCode 2.x  loads the default export, a Plugin.define-shaped {id, setup} object, and the
//                 gate runs in ctx.tool.hook("execute.before"). Throwing there blocks the call.
// Tested with OpenCode 1.19.6 and 2.4.3. Tool names change between OpenCode releases: re-run
// adapters/opencode/check_opencode.py --opencode <binary> after any update.
//
// For each tool call it builds the same JSON event a Kiro hook receives (tool_name, tool_input,
// hook_event_name, cwd, session_id), runs every ENABLED PreToolUse hook in .kiro/hooks/*.json
// whose matcher fits, and blocks the call when a gate exits 2.
// Fail closed: a gate that crashes, times out or exits with anything but 0 or 2 also blocks.
//
// OpenCode 2 "code mode": MCP tools are called from code inside one "execute" tool. OpenCode 2.4.3
// runs execute.before for every inner MCP call too (codemode: true, tool "<server>_<tool>"), so
// those calls are gated by name like direct calls. Each decision is logged with codemode: true, and
// check_opencode.py's A1 evidence on 2.x counts those code-mode decisions.
//
// It also refuses OpenCode file writes to the harness itself (the Kiro fs_write deny rule in
// the README), because OpenCode agents do not read Kiro permission blocks. For patch tools every
// path named in the patch is checked. The same limit applies as in Kiro: an agent with a shell
// can still edit these files.
//
// OpenCode 2 tools with no Kiro equivalent are blocked unless you opt in:
//   automation_create|pause|resume|delete  scheduled agent runs that outlive the session
//                                          (HARNESS_ALLOW_AUTOMATIONS=1 to allow)
//   browser_click, browser_fill, ...       browser actions that can submit a form
//                                          (HARNESS_ALLOW_BROWSER_ACTIONS=1 to allow)
//
// Log (logs/opencode-gates.jsonl), so a check can prove what happened. It holds tool names,
// allow/block, the gate name, the agent (2.x) or subagent (1.x) the call came from, code mode,
// and subagent start/answer events. Never tool arguments or message text.
// Exports: HarnessGates and default. OpenCode 1.19.5 calls every exported FUNCTION as a plugin;
// 1.19.6 reads a default export as {server()} and refuses the whole file (silently, so the gates
// fail open) when it has none; 2.x reads default {id, setup}. So: one named function and one
// default object carrying server and setup. No other function may be exported.
import { spawnSync } from "node:child_process"
import { appendFileSync, mkdirSync, readdirSync, readFileSync, realpathSync } from "node:fs"
import { dirname, join, relative, resolve } from "node:path"

const PATCH_TOOLS = new Set(["patch", "apply_patch"])
const WRITE_TOOLS = new Set(["write", "edit", ...PATCH_TOOLS])
const patchArg = (a) => a.patchText || a.patch || a.input || ""
const filePathArg = (a) => a.filePath || a.path   // 1.x filePath, 2.x path
// OpenCode tool -> [Kiro tool name, Kiro tool_input]. A Map, so no tool name can reach
// Object.prototype ("constructor", "__proto__").
const BUILTIN = new Map([
  ["bash", (a) => ["execute_bash", { command: a.command }]],                  // 1.x
  ["shell", (a) => ["execute_bash", { command: a.command }]],                 // 2.x
  ["write", (a) => ["fs_write", { command: "create", path: filePathArg(a), file_text: a.content }]],
  ["edit", (a) => ["fs_write", { command: "str_replace", path: filePathArg(a), old_str: a.oldString, new_str: a.newString }]],
  ["patch", (a) => ["fs_write", { command: "patch", path: patchPaths(a)[0] || "", patch: patchArg(a) }]],
  ["apply_patch", (a) => ["fs_write", { command: "patch", path: patchPaths(a)[0] || "", patch: patchArg(a) }]],
  ["read", (a) => ["fs_read", { path: filePathArg(a) }]],
  ["webfetch", (a) => ["web_fetch", { url: a.url }]],
  ["websearch", (a) => ["web_search", { query: a.query }]],
  ["browser_navigate", (a) => ["web_fetch", { url: a.url }]],                 // 2.x
  ["browser_tabs_open", (a) => ["web_fetch", { url: a.url || "" }]],          // 2.x
])
// Tools the gates see under their own name: no Kiro mapping, nothing leaves the machine by itself.
const PASSTHROUGH = new Set(["glob", "grep", "list", "todowrite", "todoread", "task", "skill", "question",
  "subagent", "execute", "generate_image", "generate_video"])
const OPT_IN = [
  [/^automation_(create|pause|resume|delete)$/, "HARNESS_ALLOW_AUTOMATIONS",
    "creates or changes a scheduled agent run that outlives this session"],
  [/^browser_(click|hover|drag|fill|fill_form|select|check|press|dialog|evaluate|files_upload|files_drop)$/,
    "HARNESS_ALLOW_BROWSER_ACTIONS", "acts on a web page and can submit a form"],
]
const PROTECTED = [/^\.harness\//, /^hooks\//, /^gate-tools\.json$/, /^config\/[^/]+\.json$/,
  /^\.kiro\/hooks\//, /^\.git\/hooks\//, /^\.opencode\/plugins\//]

// Every file a patch touches: the file path argument plus each "*** Add/Update/Delete File:" and
// "*** Move to:" line (OpenCode's patch format) and each "+++ b/<path>" / "--- a/<path>" line.
function patchPaths(a) {
  const out = filePathArg(a) ? [filePathArg(a)] : []
  for (const line of String(patchArg(a)).split("\n")) {
    const m = line.match(/^\*\*\* (?:Add File|Update File|Delete File|Move to):\s*(.+?)\s*$/) ||
              line.match(/^(?:\+\+\+|---) (?:[ab]\/)?(.+?)\s*$/)
    if (m && m[1] !== "/dev/null") out.push(m[1])
  }
  return out
}

// Map an OpenCode tool call to the Kiro tool name and input the gates expect.
function toKiroEvent(tool, args, directory, sessionID) {
  let name, input
  const map = BUILTIN.get(tool)
  if (map) [name, input] = map(args || {})
  else if (PASSTHROUGH.has(tool)) [name, input] = [tool, args || {}]
  else [name, input] = [`mcp_${tool}`, args || {}]          // OpenCode MCP tools are <server>_<tool>
  return { hook_event_name: "PreToolUse", tool_name: name, tool_input: input,
           cwd: directory, session_id: sessionID || "opencode" }
}

function enabledGates(directory) {
  const dir = join(directory, ".kiro", "hooks")
  const out = []
  let files = []
  try { files = readdirSync(dir).filter((f) => f.endsWith(".json")) } catch { return out }
  for (const f of files.sort()) {
    const doc = JSON.parse(readFileSync(join(dir, f), "utf8"))   // a broken file throws: fail closed
    for (const h of doc.hooks || []) {
      if (h.enabled === false || h.trigger !== "PreToolUse" || !h.action?.command) continue
      out.push({ name: h.name || f, matcher: h.matcher || "*", command: h.action.command, timeout: h.timeout || 30 })
    }
  }
  return out
}

// The matcher comes from the project's own .kiro/hooks/*.json (the same regex Kiro uses), not from
// the model. It is length-capped, and a matcher that does not compile throws, which blocks (fail closed).
function matches(matcher, toolName) {
  if (!matcher || matcher === "*") return true
  if (matcher.length > 200) throw new Error(`hook matcher longer than 200 characters: ${matcher.slice(0, 40)}...`)
  return new RegExp(`^(?:${matcher})$`).test(toolName)
}

// Resolve symlinks (macOS /tmp -> /private/tmp) so absolute 2.x paths compare with the project root.
function real(p) {
  try { return realpathSync(p) } catch { /* file not created yet */ }
  try { return join(realpathSync(dirname(p)), p.slice(dirname(p).length + 1)) } catch { return p }
}

function protectedPath(directory, filePath) {
  if (!filePath) return null
  const rel = relative(real(directory), real(resolve(directory, filePath))).split("\\").join("/")
  return PROTECTED.some((re) => re.test(rel)) ? rel : null
}

// Returns null to allow, or the reason to block.
function decide(directory, tool, args, sessionID) {
  for (const [re, env, what] of OPT_IN) {
    if (re.test(tool) && process.env[env] !== "1") {
      return `[harness opencode] BLOCKED: ${tool} ${what}; set ${env}=1 to allow it`
    }
  }
  if (WRITE_TOOLS.has(tool)) {
    const paths = PATCH_TOOLS.has(tool) ? patchPaths(args || {}) : [filePathArg(args || {})]
    for (const p of paths) {
      const hit = protectedPath(directory, p)
      if (hit) return `[harness opencode] BLOCKED: ${hit} is part of the harness; edit it by hand and re-run install.py --apply`
    }
  }
  const event = toKiroEvent(tool, args, directory, sessionID)
  for (const g of enabledGates(directory)) {
    if (!matches(g.matcher, event.tool_name)) continue
    const r = spawnSync("/bin/sh", ["-c", g.command], {
      cwd: directory, input: JSON.stringify(event), encoding: "utf8", timeout: g.timeout * 1000,
      env: { ...process.env, HARNESS_HOME: process.env.HARNESS_HOME || directory },
    })
    if (r.status === 0) continue
    const why = (r.stderr || r.stdout || "").trim()
    if (r.status === 2) return why || `[harness ${g.name}] BLOCKED`
    return `[harness ${g.name}] BLOCKED (fail-closed): gate exited ${r.status ?? r.signal}${why ? ": " + why : ""}`
  }
  return null
}

// Append one log line. Never throws: a broken log must not change a decision.
function logLine(directory, line) {
  try {
    const dir = join(directory, "logs")
    mkdirSync(dir, { recursive: true })
    appendFileSync(join(dir, "opencode-gates.jsonl"), JSON.stringify({ ts: new Date().toISOString(), ...line }) + "\n")
  } catch { /* logging is best effort */ }
}

// Decide, log, and return the block reason (or null). Shared by both OpenCode lines.
function gate(directory, tool, args, sessionID, extra) {
  let reason
  try {
    reason = decide(directory, tool, args, sessionID)
  } catch (e) {
    reason = `[harness opencode] BLOCKED (fail-closed): ${e.message}`
  }
  const line = { tool, decision: reason ? "block" : "allow", ...extra }
  if ((tool === "task" || tool === "subagent") && (args?.subagent_type || args?.agent)) {
    line.subagent = String(args.subagent_type || args.agent)
  }
  if (reason) line.gate = (reason.match(/^\[harness ([^\]]+)\]/) || [])[1] || "unknown"
  logLine(directory, line)
  return reason
}

// OpenCode 1.x
export const HarnessGates = async ({ directory }) => {
  const subagents = new Map()   // child session id -> agent name, from session.created events
  return {
    "tool.execute.before": async (input, output) => {
      const extra = { opencode: 1 }
      if (subagents.has(input.sessionID)) extra.in_subagent = subagents.get(input.sessionID)
      const reason = gate(directory, input.tool, output.args, input.sessionID, extra)
      if (reason) throw new Error(reason)
    },
    // Evidence only: which subagents started and finished an answer. Never changes a decision.
    event: async ({ event }) => {
      try {
        const info = event?.properties?.info || {}
        if (event.type === "session.created" && info.parentID && info.id) {
          subagents.set(info.id, String(info.agent || "unknown"))
          logLine(directory, { event: "subagent_started", agent: String(info.agent || "unknown") })
        } else if (event.type === "message.updated" && info.role === "assistant" && info.finish &&
                   subagents.has(info.sessionID)) {
          logLine(directory, { event: "subagent_answered", agent: subagents.get(info.sessionID), finish: String(info.finish) })
        }
      } catch { /* evidence is best effort */ }
    },
  }
}

// OpenCode 2.x (Plugin.define shape; written as a plain object so the file needs no npm import)
export default {
  id: "harness-gates",
  // OpenCode 1.x reads a default export as {server()} and rejects the whole file without it.
  server: (input) => HarnessGates(input),
  setup: async (ctx) => {
    const directory = ctx.location?.directory || process.cwd()
    const subagents = new Map()   // child session id -> agent name, from session.created events
    const reg = await ctx.tool.hook("execute.before", (e) => {
      const extra = { opencode: 2, agent: String(e.agent || "unknown") }
      if (e.codemode) extra.codemode = true
      if (subagents.has(e.sessionID)) extra.in_subagent = subagents.get(e.sessionID)
      const reason = gate(directory, e.tool, e.input, e.sessionID, extra)
      if (reason) throw new Error(reason)
    })
    // Evidence only: which subagents started and finished. Never changes a decision.
    // Not execute.after on the subagent tool: in 2.4.3 it completes when the child is STARTED,
    // before the child answers. HARNESS_OPENCODE_EVENTS=1 also logs every event type (no data).
    const answered = new Set()
    const answer = (agent, key) => {
      if (answered.has(key)) return
      answered.add(key)
      logLine(directory, { event: "subagent_answered", agent, finish: "succeeded" })
    }
    const traceEvents = process.env.HARNESS_OPENCODE_EVENTS === "1"
    let stopped = false
    ;(async () => {
      try {
        for await (const ev of ctx.event.subscribe()) {
          if (stopped) break
          const d = ev?.data || {}
          if (traceEvents) logLine(directory, { event_type: String(ev?.type), child: subagents.has(d.sessionID) })
          if (ev.type === "session.created" && d.parentID && d.sessionID) {
            subagents.set(d.sessionID, String(d.agent || "unknown"))
            logLine(directory, { event: "subagent_started", agent: String(d.agent || "unknown") })
          } else if (ev.type === "session.execution.succeeded" && subagents.has(d.sessionID)) {
            answer(subagents.get(d.sessionID), `session:${d.sessionID}`)
          }
        }
      } catch { /* evidence is best effort */ }
    })()
    return async () => { stopped = true; await reg.dispose() }
  },
}
