# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Shared hook adapter for Kiro CLI 3.x hooks.

Every hook script in this kit reads its event through this module, so the event contract,
tool-name normalisation and the exit-code rules live in ONE place.

Event contract (stdin JSON, verified live on kiro-cli 3.1.0):
    {"session_id": str, "hook_event_name": "PreToolUse", "cwd": str,
     "tool_name": str, "tool_input": {...}}
PostToolUse adds "tool_response". UserPromptSubmit carries "prompt". Older (2.x) field names
("toolName", "input", "output", "tool_result") are accepted as a fallback.

Exit codes:
    0 = allow / nothing to say.
    2 = BLOCK. On kiro-cli 3.1.0 only exit 2 blocks a PreToolUse call; exit 1 does NOT block.
        So every block in this kit is exit 2, never 1.

Failure policy:
    run_gate()     -> FAIL CLOSED. Malformed JSON or any exception inside the gate = exit 2
                      with a message on stderr. A broken gate must never become a silent allow.
    run_observer() -> FAIL OPEN. Malformed JSON or any exception = exit 0, logged to
                      $HARNESS_HOME/logs/hook-errors.log. A broken logger must never stop work.
Both runners write one line per run to logs/hooks/audit-YYYY-MM-DD.jsonl (hooks/lib/audit.py,
kill switch HARNESS_AUDIT_DISABLE=1). The audit call only observes: it cannot change an exit code.

Test hook: HARNESS_HOOK_TEST_CRASH=1 raises inside the hook body, so the contract test can
prove a crash in a gate returns 2 and a crash in an observer returns 0.

Stdlib only, Python 3.9+ (hook PATHs often resolve to an older system python).

---
type: code
kind: lib
purpose: Shared adapter for Kiro CLI 3.x hook events: event contract, tool-name normalisation, exit-code rules
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/lib]
---
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

EXIT_ALLOW = 0
EXIT_BLOCK = 2

# Names a deferred-tool dispatcher uses. The real tool name and arguments are inside.
# Observed in harness logs on kiro-cli 3.x: deferred MCP tools arrive as
# tool_call{tool_id, arguments}. Kept as a branch even where not probed live.
WRAPPER_TOOLS = frozenset({"tool_call", "use_tool", "call_tool", "mcp_call", "invoke", "invoke_tool",
                           "run_tool", "execute_tool", "call_mcp_tool", "use_mcp_tool", "tool_use"})
# Keys a wrapper may carry its inner tool id in, and keys its arguments may sit under.
INNER_ID_KEYS = ("tool_id", "toolId", "tool_name", "toolName", "name", "tool", "id")
INNER_ARG_KEYS = ("arguments", "args", "input", "parameters", "params")


def _wrapper_key(name: str) -> str:
    snake = re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", name.strip())
    return re.sub(r"[-.\s]+", "_", snake).lower()


MAX_WRAP_DEPTH = 5
_WRAPPER_RE = re.compile(r"(dispatch|invoke|call|run|execute|use|proxy)[_ -]?(mcp[_ -]?)?(tool|function|action)s?", re.I)


def is_wrapper_name(name: str) -> bool:
    """A tool-call dispatcher: a listed name or anything shaped like dispatch_tool / invoke_mcp_tool."""
    return _wrapper_key(name) in WRAPPER_TOOLS or bool(_WRAPPER_RE.search(name))


def _inner_ids(tool_input: Dict[str, Any]) -> List[str]:
    """Inner tool ids a wrapper call names (recognised keys, function.name). A bare "id" is
    often a call id, so it only counts when no other key names the tool."""
    found: List[str] = []
    for k in INNER_ID_KEYS[:-1]:
        v = tool_input.get(k)
        if isinstance(v, str) and v.strip():
            found.append(v.strip())
    fn = tool_input.get("function")
    if isinstance(fn, dict):
        fn = fn.get("name")
    if isinstance(fn, str) and fn.strip():
        found.append(fn.strip())
    if not found and isinstance(tool_input.get("id"), str) and tool_input["id"].strip():
        found.append(tool_input["id"].strip())
    return found


def harness_home() -> Path:
    """$HARNESS_HOME, else the kit root (two levels above this file: hooks/lib/event.py)."""
    env = os.environ.get("HARNESS_HOME")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent.parent.parent


def write_private(path, text: str) -> None:
    """Atomic write of a file readable only by its owner (0600), via a fresh 0600 temp file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def open_private_append(path):
    """Open a file for appending, creating it 0600 (and fixing an older looser mode)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    os.fchmod(fd, 0o600)
    return os.fdopen(fd, "a", encoding="utf-8")


def lock_file(root, name: str) -> int:
    """Open (create 0600) <root>/.harness/locks/<name> and return the fd. Locks live here so they
    never show up in a listing of the outbox or any data directory."""
    d = Path(root) / ".harness" / "locks"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    fd = os.open(d / name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    os.fchmod(fd, 0o600)
    return fd


def config_path(name: str) -> Path:
    """A kit config file, overridable with HARNESS_CONFIG_DIR (tests point it at tmp)."""
    base = os.environ.get("HARNESS_CONFIG_DIR")
    return (Path(base) if base else harness_home()) / name


def logs_dir() -> Path:
    d = Path(os.environ.get("HARNESS_LOG_DIR", str(harness_home() / "logs")))
    try:
        d.mkdir(mode=0o700, parents=True, exist_ok=True)  # owner-only when created here
    except OSError:
        pass
    return d


# The ONE path set of the learning loop lives in learning/config.json ("paths"). Hooks and
# learning/*.py both resolve through it, so a promoted rule lands where the hooks read it.
LEARNING_DEFAULT_PATHS = {
    "observations": "logs/observations.jsonl",
    "pending_dir": "learning/state/pending",
    "archive_dir": "learning/state/archive",
    "learned": "learning/learned/global.md",
    "retro_state": ".kiro/retro/state.json",
}


def learning_enabled() -> bool:
    """True only when the learning loop is switched on. Same rule as learning/config.py:
    HARNESS_LEARNING_ENABLED wins, else ``enabled`` in $HARNESS_HOME/learning/config.json.
    Any read error counts as off."""
    env = os.environ.get("HARNESS_LEARNING_ENABLED")
    if env is not None:
        return env.strip().lower() in ("1", "true", "yes", "on")
    try:
        cfg = json.loads((harness_home() / "learning" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(cfg.get("enabled"))


def learning_path(key: str) -> Path:
    """Resolve a learning-loop path from $HARNESS_HOME/learning/config.json (shared rule with
    learning/config.py: relative to the harness home; logs/... honours HARNESS_LOG_DIR)."""
    home = harness_home()
    paths = dict(LEARNING_DEFAULT_PATHS)
    try:
        cfg = json.loads((home / "learning" / "config.json").read_text(encoding="utf-8"))
        paths.update(cfg.get("paths") or {})
    except (OSError, ValueError):
        pass
    rel = str(paths[key])
    log_dir = os.environ.get("HARNESS_LOG_DIR")
    if log_dir and rel.startswith("logs/"):
        return Path(log_dir) / rel[len("logs/"):]
    return home / rel


def log_line(filename: str, text: str) -> None:
    """Append one timestamped line to logs/<filename>. Never raises."""
    try:
        stamp = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
        with open(logs_dir() / filename, "a", encoding="utf-8") as fh:
            fh.write(f"{stamp} {text}\n")
    except OSError:
        pass


class Blocked(Exception):
    """Raise from a gate to block with a message (exit 2)."""


class MalformedEvent(ValueError):
    pass


# --------------------------------------------------------------------------------------------
# Tool-name normalisation
# --------------------------------------------------------------------------------------------

def split_tool_name(raw: str, known: Iterable[str] = ()) -> Tuple[str, str]:
    """Return (server, bare_tool) for any runtime naming form.

    Forms handled:
      bare                     post_message                 -> ("", "post_message")
      @server/tool             @chat/post_message           -> ("chat", "post_message")
      tool::server::tool       tool::chat::post_message     -> ("chat", "post_message")
      server::tool             chat::post_message           -> ("chat", "post_message")
      mcp__server__tool        mcp__chat__post_message      -> ("chat", "post_message")
      mcp_<server>_<tool>      mcp_mail_mcp_send_email      -> ("mail_mcp", "send_email")
    The single-underscore form is ambiguous (servers and tools both contain "_"). It is
    resolved by longest suffix match against `known` tool names; without a match the whole
    remainder is returned as the tool name, so substring/regex checks still see it.
    """
    name = (raw or "").strip()
    if not name:
        return "", ""
    low = name.lower()  # prefixes are matched case-insensitively (MCP__server__SEND_MESSAGE)
    if name.startswith("@") and "/" in name:
        server, _, tool = name[1:].partition("/")
        return server, tool
    if "::" in name:
        parts = [p for p in name.split("::") if p]
        if parts and parts[0].lower() == "tool":
            parts = parts[1:]
        if len(parts) >= 2:
            return parts[-2], parts[-1]
        return "", parts[-1] if parts else ""
    if low.startswith("mcp__"):
        rest = name[len("mcp__"):]
        if "__" in rest:
            server, _, tool = rest.partition("__")
            return server, tool
        return "", rest
    if low.startswith("mcp_"):
        rest = name[len("mcp_"):]
        best = ""
        for k in known:
            if k and (rest.lower() == k.lower() or rest.lower().endswith("_" + k.lower())) and len(k) > len(best):
                best = k
        if best:
            server = rest[: -len(best)].rstrip("_")
            return server, best
        return "", rest
    if "/" in name and " " not in name:
        server, _, tool = name.rpartition("/")
        return server.lstrip("@"), tool
    return "", name


def _as_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return parsed
        raise MalformedEvent("tool_input string is not a JSON object")
    if value in (None, ""):
        return {}
    raise MalformedEvent(f"tool_input has unexpected type {type(value).__name__}")


class Event:
    """A normalised hook event."""

    def __init__(self, raw: Dict[str, Any], known: Iterable[str] = ()):
        self.raw = raw
        self.hook_event_name = str(raw.get("hook_event_name") or raw.get("hookEventName") or "")
        self.session_id = str(raw.get("session_id") or raw.get("sessionId") or "")
        self.cwd = str(raw.get("cwd") or os.getcwd())
        self.prompt = str(raw.get("prompt") or "")
        self.raw_tool_name = str(raw.get("tool_name") or raw.get("toolName") or "")
        tool_input = raw.get("tool_input", raw.get("input", {}))
        self.tool_input = _as_dict(tool_input)
        self.tool_response = raw.get("tool_response", raw.get("output", raw.get("tool_result")))
        self.wrapped = False
        name = self.raw_tool_name
        server, bare = split_tool_name(name, known)
        self.unresolved_wrapper = False
        depth = 0
        while is_wrapper_name(bare) or (depth == 0 and is_wrapper_name(name)):
            ids = _inner_ids(self.tool_input)
            depth += 1
            if len({x.lower() for x in ids}) != 1 or depth > MAX_WRAP_DEPTH:
                # nothing resolvable, conflicting ids, or nested too deep: fail closed
                self.unresolved_wrapper = True
                break
            self.wrapped = True
            server, bare = split_tool_name(ids[0], known)
            fn = self.tool_input.get("function")
            args = fn.get("arguments", {}) if isinstance(fn, dict) else {}
            for k in INNER_ARG_KEYS:
                if k in self.tool_input:
                    args = self.tool_input[k]
                    break
            self.tool_input = _as_dict(args)
            name = bare
        bare = " ".join(bare.split())
        self.server = server
        self.tool = bare

    def text_fields(self, keys: Iterable[str] = ("text", "body", "subject", "content", "message",
                                                  "initialComment", "initial_comment")) -> str:
        """All human-text fields of the tool input, joined by newlines."""
        parts: List[str] = []
        for k in keys:
            v = self.tool_input.get(k)
            if isinstance(v, str) and v:
                parts.append(v)
        blocks = self.tool_input.get("blocks")
        if isinstance(blocks, (list, dict)):
            parts.extend(_strings_in(blocks))
        return "\n".join(parts)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Event({self.hook_event_name}, tool={self.tool!r}, server={self.server!r})"


def _strings_in(obj: Any) -> List[str]:
    out: List[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("text", "value") or isinstance(v, (dict, list)):
                out.extend(_strings_in(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_strings_in(v))
    return out


def parse(text: str, known: Iterable[str] = ()) -> Event:
    """Parse raw stdin text into an Event. Raises MalformedEvent on bad input."""
    if not text or not text.strip():
        raise MalformedEvent("empty stdin")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MalformedEvent(f"stdin is not JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise MalformedEvent("stdin JSON is not an object")
    return Event(raw, known)


def _maybe_crash() -> None:
    if os.environ.get("HARNESS_HOOK_TEST_CRASH") == "1":
        raise RuntimeError("injected crash (HARNESS_HOOK_TEST_CRASH=1)")


def hook_profile() -> str:
    return os.environ.get("HARNESS_HOOK_PROFILE", "standard")


# --------------------------------------------------------------------------------------------
# Runners
# --------------------------------------------------------------------------------------------

_TOOL_EVENTS = ("pretooluse", "posttooluse")
_SIBLINGS: Dict[str, Any] = {}


def _sibling(modname: str):
    """Load hooks/lib/<modname>.py by path (cached). None if it cannot be loaded."""
    if modname not in _SIBLINGS:
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                f"harness_{modname}", Path(__file__).resolve().parent / f"{modname}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            _SIBLINGS[modname] = mod
        except BaseException:  # noqa: BLE001 - audit and relay are optional extras
            _SIBLINGS[modname] = None
    return _SIBLINGS[modname]


def _flight(name: str, kind: str, event: Optional["Event"], code: int, started: float,
            stderr: str = "", note: str = "", decision: str = "", advice: str = "") -> None:
    """Audit the run and, when the relay is on, queue exit-0 tool-hook advice.

    Observation only: it never raises and never changes the exit code, so a block stays a
    block and an allow stays an allow.
    """
    try:
        ms = int((time.monotonic() - started) * 1000)
        audit = _sibling("audit")
        if audit is not None:
            audit.record(name, kind, event.hook_event_name if event else "",
                         event.tool if event else "", event.tool_input if event else None,
                         code, ms, stderr=stderr, note=note, log_dir=logs_dir(),
                         decision=decision)
        if advice and code == 0 and event is not None \
                and event.hook_event_name.lower() in _TOOL_EVENTS:
            relay = _sibling("relay")
            if relay is not None and relay.enabled():
                key = relay.session_key(event.session_id)
                relay.capture(key, name, advice, relay.is_urgent(name))
    except BaseException:  # noqa: BLE001
        pass


def run_gate(name: str, fn: Callable[[Event], Optional[str]], known: Iterable[str] = ()) -> None:
    """Run a gating hook. fn returns None/'' to allow, or raises Blocked(msg) to block.

    A returned non-empty string is printed to stderr as an advisory (exit 0).
    FAIL CLOSED: any other exception -> exit 2.
    Every run is written to the audit log (hooks/lib/audit.py); that never changes the exit code.
    """
    tag = f"[harness {name}]"
    started = time.monotonic()
    event: Optional[Event] = None
    try:
        text = sys.stdin.read()
        event = parse(text, known)
        _maybe_crash()
        note = fn(event)
    except Blocked as exc:
        msg = f"{tag} BLOCKED: {exc}\n"
        sys.stderr.write(msg)
        log_line(f"{name}.log", f"BLOCKED {exc}")
        _flight(name, "gate", event, EXIT_BLOCK, started, stderr=msg)
        sys.exit(EXIT_BLOCK)
    except MalformedEvent as exc:
        msg = f"{tag} BLOCKED (fail-closed): malformed hook event: {exc}\n"
        sys.stderr.write(msg)
        log_line(f"{name}.log", f"BLOCKED malformed-event {exc}")
        _flight(name, "gate", event, EXIT_BLOCK, started, stderr=msg, note="malformed-event")
        sys.exit(EXIT_BLOCK)
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 - fail closed on everything
        msg = f"{tag} BLOCKED (fail-closed): gate error: {type(exc).__name__}: {exc}\n"
        sys.stderr.write(msg)
        log_line(f"{name}.log", f"BLOCKED gate-error {type(exc).__name__}: {exc}")
        log_line("hook-errors.log", f"{name} {traceback.format_exc(limit=3)!r}")
        _flight(name, "gate", event, EXIT_BLOCK, started, stderr=msg, note="gate-error")
        sys.exit(EXIT_BLOCK)
    if note:
        sys.stderr.write(f"{tag} {note}\n")
    # A gate that deliberately printed advice is "allow", whatever words the advice contains.
    _flight(name, "gate", event, EXIT_ALLOW, started, stderr=f"{tag} {note}" if note else "",
            advice=note or "", decision="ok" if event and event.hook_event_name.lower() != "pretooluse" else "allow")
    sys.exit(EXIT_ALLOW)


def run_observer(name: str, fn: Callable[[Event], Optional[str]], known: Iterable[str] = (),
                 stdout: bool = False) -> None:
    """Run a non-gating hook. FAIL OPEN: any error -> exit 0, logged.

    If fn returns text, it is written to stdout when stdout=True (UserPromptSubmit and
    SessionStart inject stdout into context) else to stderr. kiro-cli 3.x drops exit-0
    output on PreToolUse/PostToolUse, so advisories there are best-effort; set HARNESS_RELAY=1
    to queue them and deliver them at the next prompt (hooks/lib/relay.py, hooks/README.md).
    A swallowed error is audited as "error-silent", never "ok".
    """
    started = time.monotonic()
    event: Optional[Event] = None
    out = ""
    try:
        text = sys.stdin.read()
        event = parse(text, known)
        _maybe_crash()
        out = fn(event) or ""
        if out:
            (sys.stdout if stdout else sys.stderr).write(out.rstrip("\n") + "\n")
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 - fail open on everything
        log_line("hook-errors.log", f"{name} {type(exc).__name__}: {exc}")
        _flight(name, "observer", event, EXIT_ALLOW, started, stderr=f"{type(exc).__name__}: {exc}",
                note="swallowed-error", decision="error-silent")
        sys.exit(EXIT_ALLOW)
    _flight(name, "observer", event, EXIT_ALLOW, started, advice="" if stdout else out)
    sys.exit(EXIT_ALLOW)


def load_json_config(name: str, default: Any) -> Any:
    """Load a JSON config file from the kit. Missing file -> default. Bad JSON -> raises
    (so a gate fails closed on a corrupted config rather than running with no rules)."""
    p = config_path(name)
    if not p.exists():
        return default
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


# gate-tools.json lists that hold words or values, not tool names.
NON_TOOL_KEYS = frozenset({"read_operations", "draft_flags", "mcp_outbound_words",
                           "send_shape_patterns", "transfer_words"})


def known_tool_names(extra: Iterable[str] = ()) -> List[str]:
    """Every tool name listed in gate-tools.json, used to resolve the ambiguous
    mcp_<server>_<tool> form. Never raises (a bad config is reported by the gate itself)."""
    names: List[str] = list(extra)
    try:
        cfg = load_json_config("gate-tools.json", {})
        for k, v in (cfg.items() if isinstance(cfg, dict) else []):
            if k in NON_TOOL_KEYS:
                continue
            if isinstance(v, list):
                names.extend(x for x in v if isinstance(x, str) and re.fullmatch(r"\w+", x))
    except Exception:  # noqa: BLE001
        pass
    return names


TRUE_VALUES = (True, "true", "True", 1, "1", "yes")


def truthy(value: Any) -> bool:
    return value in TRUE_VALUES


def any_match(name: str, patterns: Iterable[str]) -> bool:
    return any(re.search(p, name) for p in patterns)
