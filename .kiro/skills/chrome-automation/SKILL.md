---
name: chrome-automation
description: 'Control Chrome browser via DevTools MCP for authenticated web scraping and form filling. Use when: navigating SSO-gated web apps (internal portals, event tools, single-page apps), filling forms, extracting SPA content, any site behind single sign-on.'
metadata:
  agent: zeus
  aliases:
  - chrome
  - browser
  - scrape
  - fill form
  - navigate to
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Chrome Automation Skill

Drive the user's authenticated Chrome via the **official Google `chrome-devtools-mcp`**, run as one
**long-lived MCP server** (`chrome-devtools-mcp`) behind your MCP host or proxy, for example at
`http://<your-mcp-host:port>/servers/chrome-devtools-mcp/mcp`. Use the native MCP tools
(`navigate_page`, `take_snapshot`, `evaluate_script`, `click`, `fill`, `take_screenshot`,
`list_pages`, `new_page`, `wait_for`) directly: this is the path for ALL interactive,
agent-driven browsing.

> **Main window mode.** The MCP server can drive the user's **everyday default-profile Chrome**: real
> tabs, real SSO session, nothing closed, via `chrome-devtools-mcp --autoConnect`. Human
> prerequisites (one-time + per connection):
> 1. In the main Chrome: `chrome://inspect/#remote-debugging` → toggle ON (persists across
>    restarts). It must read **"Server running at: 127.0.0.1:9222"**.
> 2. On each NEW MCP connection Chrome shows an **Allow** dialog → the user clicks Allow.
>
> **If the toggle is stuck on "Server running at: starting..."** something else holds :9222:
> almost always a dedicated debug Chrome. Fix: stop ONLY the dedicated profile (identify via
> `readlink ~/.chrome-harness-automation/SingletonLock` → `<host>-<PID>`, never a bare
> "Google Chrome" match), then toggle off/on in the main window. **Reserve 9222 for the main
> window; run the dedicated profile on another port (e.g. 9333).**

## 🔴 SAFETY RULES (non-negotiable: they keep the user's everyday browser untouched)
1. **NEVER `pkill`/force-quit the user's EVERYDAY/DEFAULT-profile Chrome.** The launcher only ever
   launches/tears-down the DEDICATED debug profile (`~/.chrome-harness-automation`), matched by its
   `--user-data-dir` path: teardown MUST be scoped to that path, never a bare "Google Chrome" match.
   In main mode the agent only ATTACHES (after the user's own toggle + Allow): and on the user's
   real window, only act on tabs YOU opened; never close/navigate the user's own tabs.
2. **NEVER use `--isolated`** (an empty throwaway profile with none of the user's logins).
3. **Non-intrusive by design.** The dedicated debug Chrome takes focus ONCE at cold-start launch only;
   no driving step should steal the cursor. Reuse ONE tab per run.

## How it works: two modes, main window first

Recent Chrome versions block the `--remote-debugging-port`/`-pipe` FLAGS on the default profile.
Newer versions add a **permission-gated** path: the `chrome://inspect/#remote-debugging` toggle +
Allow: that `--autoConnect` uses to reach the default profile.

**The MCP server drives Chrome via a launcher script** (optional, bring your own; e.g.
`utils/chrome_ws_launcher.py`, see `docs/DEPENDENCIES.md`), `HARNESS_CHROME_MODE=main|auto|dedicated`,
**default `main`**:

| Mode | Selected | Command | Allow dialog | Use for |
|------|----------|---------|--------------|---------|
| **main** | default | `chrome-devtools-mcp --autoConnect` | yes, when a new CDP connection is made | the shared service: every agent, the user's real window |
| **auto** | opt-in | main if the toggle is live AT SPAWN, else dedicated (fixed for that child's life) | - | rarely; not self-healing |
| **dedicated** | `HARNESS_CHROME_MODE=dedicated` | launch/attach `~/.chrome-harness-automation` on **:9333**, exact-GUID `--wsEndpoint` | no | unattended/scheduled jobs |

### Runbook: "chrome tools stopped working" (in order; never close the user's Chrome)
1. `chrome-devtools-mcp::list_pages`. Works → done (it self-reattached).
2. Error `Could not find DevToolsActivePort` / `enable chrome://inspect` → ask the user to open
   `chrome://inspect/#remote-debugging`; the toggle must be ON and read "Server running at: 127.0.0.1:9222".
3. Reads "starting..." → something else holds 9222: `lsof -nP -iTCP:9222 -sTCP:LISTEN`. If it is the
   dedicated profile (`readlink ~/.chrome-harness-automation/SingletonLock` → `<host>-<PID>`), stop ONLY that
   PID; then the user toggles off→on (Chrome does not retry on its own).
4. Call hangs → an **Allow** dialog is waiting in the user's Chrome (Chrome shows it on each new CDP
   connection; once allowed, the attach persists). Ask the user to click Allow.
5. MCP server itself down → check your MCP host's health endpoint (e.g.
   `curl -s --max-time 3 http://<your-mcp-host:port>/health`). Restarting the host mid-session can
   leave the current session's tools hanging, so prefer restarting the one server.

**It is a persistent shared service.** Your MCP host runs ONE long-lived chrome-devtools-mcp child that
all agents share via your MCP config. chrome-devtools-mcp reconnects lazily on every tool call (if
not connected → reconnect, re-reading `DevToolsActivePort`), so after you restart Chrome or toggle
off/on, the next tool call re-attaches by itself, no server restart. If the toggle is off, tools
return a clean "enable chrome://inspect/#remote-debugging" error until it's back.
Shared-state caveat: serialise calls (one at a time) and remember that agents share the selected
page: always pass an explicit `pageId`. The launcher should refuse to put the dedicated profile on 9222.

**Auth (reaching SSO-gated pages):**
- **Main mode:** nothing to do. It IS the user's signed-in browser.
- **Dedicated mode:** sign into SSO ONCE inside the dedicated profile (it persists). Never copy or
  inject session cookies from another browser or file: that bypasses device trust.

**Why this model (constraints that shaped it):**
- Default-profile remote-debug via FLAGS is blocked on recent Chrome; the permission-gated toggle is
  the sanctioned way into the default profile, and `--autoConnect` is the client for it.
- On recent Chrome the GUID-less `/devtools/browser` endpoint and HTTP `/json` may return 404/403
  (also on the main-window server), so dedicated mode needs the exact GUID wsEndpoint from the launch
  log, and main mode needs `--autoConnect` (reads the GUID from `DevToolsActivePort`): never `--browserUrl`.

## Using it from Kiro (native MCP tools)

The MCP server exposes the chrome tools to Kiro directly. Typical flow:
1. `navigate_page {url}` → 2. `wait_for` / short sleep for SPA hydration → 3. `take_snapshot` (read
structured content, returns UIDs) or `evaluate_script` (extract/act) → 4. `click`/`fill` by UID for React
forms (see the React-SPA section below: CDP-level input, the only reliable path for React 18+).

If the chrome tools error with a connection failure:
- `Could not find DevToolsActivePort` → main mode, toggle server not running. Ask the user to check
  `chrome://inspect/#remote-debugging` (must say "Server running at: 127.0.0.1:9222"); if it says
  "starting...", see the 9222-conflict fix at the top of this skill.
- Tool call hangs → an Allow dialog is waiting in the user's Chrome; ask them to click Allow.
- Dedicated mode failure → check `/Applications/Google Chrome.app` (or `HARNESS_CHROME_BIN`) and that
  :9333 is free. You must NOT launch or kill the user's everyday Chrome.

## Connection Methods

The chrome tools are provided to Kiro by the **MCP server** entry in your MCP config, which runs the launcher as its stdio
command: you do NOT spawn `npx`/subprocess or manage a WebSocket yourself. Just call the native
tools; the launcher resolves the dedicated-profile wsEndpoint (with GUID) on demand. Background on
the underlying modes:
- **`--autoConnect` (main mode):** reads the default profile's `DevToolsActivePort` and attaches to
  the user's everyday Chrome after Allow. Requires the chrome://inspect toggle.
- **`--wsEndpoint ws://…/devtools/browser/<GUID>` (dedicated mode):** exact-GUID endpoint resolved
  from the dedicated Chrome's launch log (:9333).
- **`--browserUrl` (DO NOT USE):** GUID-less discovery fails on recent Chrome. Use it only as a
  last-resort keep-alive if dedicated GUID resolution fails, so tools return clean errors.

## Available Tools

| Tool | Purpose |
|------|---------|
| navigate_page | Navigate to a URL |
| take_snapshot | Get full accessibility tree (best for reading structured pages) |
| evaluate_script | Run JavaScript on the page (best for extracting data or clicking) |
| click | Click an element **by `uid`** (from `take_snapshot`) |
| type_text | Type into a focused field |
| fill | Fill a form field **by `uid`** (from `take_snapshot`) |
| wait_for | Wait for an element to appear |
| take_screenshot | Screenshot the page |
| list_pages | List open tabs |
| new_page | Open a new tab |

## Usage pattern (native MCP tools)

You call the tools directly as MCP tools (no stdio plumbing). Typical read:
1. `navigate_page` with the URL.
2. Wait for SPA hydration: `wait_for` an element, or a brief pause. Measure the wait for each new
   site with one test page first.
3. `take_snapshot` (accessibility tree, returns UIDs: best for structured reading) OR
   `evaluate_script` with `() => (document.querySelector('main')||document.body).innerText` for raw text.

Reuse ONE tab (don't `new_page` per step: new foreground tabs steal the user's cursor). For reading,
`take_snapshot`/`evaluate_script`; for acting on React forms, `click`/`fill` by UID (see below).

## Key Learnings

0. **`pageId` may be a REQUIRED arg.** On some server versions `navigate_page`, `take_snapshot` and
   `evaluate_script` all require an explicit `pageId` (a number): omitting it errors
   `"pageId: expected number, received undefined"`. Get the id from `list_pages` first (or
   `new_page`), then pass `pageId`. Example: `evaluate_script {pageId:0, function:"() => document.title"}`.
   `evaluate_script` takes `function` (an arrow fn string), not `code`.
0b. **9222 belongs to the MAIN window.** The chrome://inspect toggle server binds 127.0.0.1:9222.
   Launching the dedicated profile with `--remote-debugging-port=9222` steals it and leaves the main
   window's toggle stuck on "starting..." (it does NOT retry when the port frees: the user must
   toggle off/on). Run the dedicated profile on another port.

1. **SPA wait times**: single-page apps can need several seconds after navigation for content to
   hydrate. Prefer `wait_for` on a known element over a fixed sleep.

2. **Single process = single Allow dialog**: Keep one MCP process alive for the entire operation. Never restart mid-session or you'll get another dialog.

3. **Snapshot vs evaluate_script**: Use `take_snapshot` for reading structured page content (returns accessibility tree with UIDs). Use `evaluate_script` for extracting specific data or performing actions (clicking, form filling).

4. **Pagination in SPAs**: many component libraries (e.g. Cloudscape) show only prev/next arrows + the current page. Click the next arrow button, wait 1-2s, extract. Repeat.

5. **CRITICAL: React SPA clicks and form fills REQUIRE native `click`/`fill` (not `evaluate_script`)**:
   - `el.click()` from `evaluate_script` does NOT work on React 18+ SPAs. React uses document-level event delegation and ignores programmatic DOM click events.
   - `fill` and `click` use chrome-devtools-mcp's native CDP-level input, which Chrome treats as real user interaction.
   - ALWAYS use the snapshot UID pattern for React form interactions.

## React SPA Form Interaction

**This is the ONLY reliable pattern for filling forms and clicking buttons in React 18+ SPAs.**
React uses document-level event delegation and ignores programmatic DOM `.click()`/value-sets from
`evaluate_script`: you MUST use the native `click` / `fill` tools, which inject CDP-level input
Chrome treats as real user interaction.

Pattern:
1. `navigate_page { url }` → wait for hydration.
2. Navigation-only elements (tab switches, list/detail toggles, a plain edit button outside React
   form state) can be clicked via `evaluate_script`. Everything inside a React form cannot.
3. `take_snapshot` to get fresh **UIDs** for the form fields + Save/Cancel buttons (UIDs change every page
   load: always re-snapshot before interacting).
4. `fill { uid, value }` for each React-controlled textarea/input (triggers React's change detection).
5. `click { uid }` for the Save button (triggers React's onClick).

**What works via `evaluate_script` vs what needs native `click`/`fill`:**

| Action | `evaluate_script`? | native `click`/`fill`? |
|--------|:---:|:---:|
| Read field values / innerText | ✅ | - |
| Navigate / tab switch / non-form buttons | ✅ | - |
| Click React form buttons (Save/Cancel/Submit) | ❌ | ✅ `click` |
| Fill React textareas/inputs, select dropdowns | ❌ | ✅ `fill` |

**Example (synthetic): editing notes on a record in an SSO-gated web app.**
`navigate_page` to `<app-url>` → wait for hydration → `evaluate_script` to click the tab that holds
the record → click the record's edit button → `take_snapshot` → `fill` each notes textbox by UID →
`click` the Save UID. Re-snapshot if anything fails.

## Reuse Checklist

When reusing this skill for a new task:
1. Main mode: confirm the user's toggle reads "Server running at: 127.0.0.1:9222" and warn them an Allow dialog may appear. Dedicated mode auto-provisions on :9333. On connection errors see the error-recovery note above. Never launch or kill the user's everyday Chrome.
2. Use the native MCP tools (navigate_page/take_snapshot/evaluate_script/click/fill): never spawn npx or manage a socket.
3. Determine wait times for the target site (test with one page first)
4. For long operations: save progress every N items to handle crashes
5. For React form filling: take_snapshot first for UIDs, then click/fill by UID (NOT evaluate_script).
