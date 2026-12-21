#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tab layout: stable labels for local agent tabs, a fixed tab order, and borrowing a tab next to yours.

Message targets, ledger owners and the sweep match on tab names, but agent TUIs retitle themselves
(cwd, first prompt). This tool pins a label per tab, keyed by the terminal's own session id and set
on the tab itself, so a later title change does not move the name.

  tab_layout.py pin [--go]                       set pins only (no reorder, no colour); dry run without --go
  tab_layout.py arrange [--go]                   pin, order (pin_first roles, other groups, remote block), colour
  tab_layout.py bring NAME [--to NAME|current]   move a tab directly right of the target, remember where it was
  tab_layout.py return [NAME|--all]              put a borrowed tab back (left neighbour, else index, else slot)
  tab_layout.py list                             what is borrowed
Exit 0 ok; 2 no match or several matches (candidates printed); 3 bad arguments or no adapter.

Pin resolution (local tabs): an existing pin wins; else an empty or directory-name title uses the
per-device override file; else a known label token in the title (in a group's match list, not in
ignore_tokens); else the title is left alone. Remote tabs (foreground job ssh) are never pinned from
titles: their names follow the remote-session cache, and a tab marked retiring keeps its mark.
The terminal is an adapter: `none` (default) prints a note and exits 3; `example-terminal` drives a
macOS terminal app through osascript (one literal argv shape, values validated first). Never closes a
tab, never types into a tab. Names must fullmatch the pattern [\\w .:+#-]{1,40} before reaching an adapter.

Config: config/tab-groups.json (HARNESS_CONFIG_DIR overrides the directory). State files are written
atomically under HARNESS_HOME/.harness unless the config gives absolute paths.
Called by: tests/test_tab_layout.py. Stdlib only.

---
type: code
kind: cli
purpose: Pin stable labels to terminal tabs by session id, order them by group, and borrow or return a tab
status: active
pii: none
tags: [scope/utils, topic/orchestration, topic/terminal]
---
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
NAME_RE = re.compile(r"[\w .:+#-]{1,40}")
SID_RE = re.compile(r"[A-Za-z0-9:_./-]{1,64}")
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]+")
_LEAD_RE = re.compile(r"^(?:\[[^\]]{0,24}\]|\([^)]{0,24}\)|@[\w.-]{1,24}\s)")
_DEFAULT = {"adapter": "none", "groups": {}, "pin_first": [], "remote_block_last": True,
            "pins_path": ".harness/tabs/pins.json", "state_path": ".harness/tabs/state.json",
            "remote_cache_path": ".harness/tabs/remote-names.json",
            "device_overrides_path": ".harness/tabs/device-overrides.json",
            "retiring_mark": "RET:", "app_name": "Terminal", "ignore_tokens": []}


class NoAdapter(Exception):
    pass


@dataclass
class Tab:
    sid: str
    window: int
    index: int
    title: str
    job: str = ""
    cwd: str = ""
    device: str = ""
    remote_session: str = ""


# ----------------------------------------------------------------------------- config and state
def config() -> dict:
    cfg = json.loads(json.dumps(_DEFAULT))
    d = Path(os.environ.get("HARNESS_CONFIG_DIR") or ROOT / "config")
    try:
        loaded = json.loads((d / "tab-groups.json").read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def _path(cfg: dict, key: str) -> Path:
    p = Path(str(cfg[key]))
    return p if p.is_absolute() else ROOT / p


def read_json(path: Path, default):
    try:
        v = json.loads(path.read_text(encoding="utf-8"))
        return v if isinstance(v, type(default)) else default
    except (OSError, ValueError):
        return default


def write_json(path: Path, obj) -> None:
    """Atomic: temp file in the same directory, mode 0600, rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def valid_name(name) -> str:
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise ValueError(f"bad tab name {name!r}: letters, digits, space and . : + # - only, 1-40 characters")
    return name


def norm(name: str) -> str:
    """Strip leading emoji, punctuation, spaces and host markers; lowercase."""
    s = str(name or "")
    for _ in range(6):
        t = s.lstrip()
        while t and not (t[0].isascii() and (t[0].isalnum() or t[0] in "[(@")):
            t = t[1:].lstrip()
        m = _LEAD_RE.match(t)
        if not m:
            return t.strip().lower()
        s = t[m.end():]
    return s.strip().lower()


# ----------------------------------------------------------------------------- adapters
class Adapter:
    """Interface the layout logic needs. Implementations must validate every value they embed."""

    def tabs(self) -> list[Tab]:
        raise NotImplementedError

    def current_sid(self) -> str | None:
        return None

    def set_title(self, sid: str, title: str) -> None:
        raise NotImplementedError

    def set_color(self, sid: str, rgb: list[int]) -> None:
        raise NotImplementedError

    def move(self, sid: str, window: int, index: int) -> None:
        """Move so the tab ends at 0-based `index` within `window`."""
        raise NotImplementedError


class ExampleTerminalAdapter(Adapter):
    """macOS terminal app with a scripting API, driven by osascript. A sketch: adapt the scripts to your app."""

    def __init__(self, app_name: str = "Terminal", run=None):
        if not re.fullmatch(r"[A-Za-z0-9 ._-]{1,40}", app_name):
            raise ValueError("bad app name")
        self.app, self._run = app_name, run or self._real

    @staticmethod
    def _real(argv: list[str]):
        if not (len(argv) == 3 and argv[0] == "osascript" and argv[1] == "-e" and "\x00" not in argv[2]):
            raise PermissionError("refused: not the fixed osascript shape")
        return subprocess.run(["osascript", "-e", argv[2]], capture_output=True, text=True, timeout=20,
                              stdin=subprocess.DEVNULL)

    def _osa(self, script: str) -> str:
        r = self._run(["osascript", "-e", script])
        if r.returncode != 0:
            raise RuntimeError(f"adapter call failed: {(r.stderr or '').strip()[:200]}")
        return r.stdout or ""

    def tabs(self) -> list[Tab]:
        script = (f'set out to ""\ntell application "{self.app}"\nrepeat with w from 1 to (count of windows)\n'
                  'repeat with t from 1 to (count of tabs of window w)\nset tb to tab t of window w\n'
                  'set out to out & w & "\\t" & t & "\\t" & (tty of tb) & "\\t" & (custom title of tb) & "\\t" & '
                  '(name of last item of (processes of tb)) & linefeed\nend repeat\nend repeat\nend tell\nreturn out')
        out = []
        for ln in self._osa(script).splitlines():
            p = ln.split("\t")
            if len(p) >= 5 and p[0].isdigit() and p[1].isdigit():
                out.append(Tab(sid=p[2], window=int(p[0]), index=int(p[1]) - 1, title=p[3], job=p[4], device=p[2]))
        return out

    def _check(self, sid: str) -> str:
        if not SID_RE.fullmatch(sid):
            raise ValueError(f"bad session id {sid!r}")
        return sid

    def set_title(self, sid: str, title: str) -> None:
        valid_name(title)
        self._osa(f'tell application "{self.app}"\nrepeat with w in windows\nrepeat with tb in tabs of w\n'
                  f'if tty of tb is "{self._check(sid)}" then set custom title of tb to "{title}"\n'
                  'end repeat\nend repeat\nend tell')

    def set_color(self, sid: str, rgb: list[int]) -> None:
        r, g, b = (int(max(0, min(255, c))) * 257 for c in rgb[:3])
        self._osa(f'tell application "{self.app}"\nrepeat with w in windows\nrepeat with tb in tabs of w\n'
                  f'if tty of tb is "{self._check(sid)}" then set background color of tb to {{{r}, {g}, {b}}}\n'
                  'end repeat\nend repeat\nend tell')

    def move(self, sid: str, window: int, index: int) -> None:
        raise RuntimeError("this example adapter cannot move tabs; implement move for your terminal")

    def current_sid(self) -> str | None:
        try:
            tty = os.ttyname(0)
        except OSError:
            return None
        return tty if SID_RE.fullmatch(tty) else None


def make_adapter(cfg: dict) -> Adapter:
    kind = cfg.get("adapter", "none")
    if kind == "example-terminal":
        return ExampleTerminalAdapter(str(cfg.get("app_name", "Terminal")))
    raise NoAdapter("no terminal adapter configured (config/tab-groups.json adapter is 'none')")


# ----------------------------------------------------------------------------- pins
def is_dir_title(title: str, cwd: str) -> bool:
    t = (title or "").strip()
    return (not t or t[0] in "/~" or (bool(cwd) and t == os.path.basename(cwd.rstrip("/"))))


def known_token(title: str, cfg: dict) -> str | None:
    ignore = {str(i).lower() for i in cfg.get("ignore_tokens", [])}
    labels = {}
    for g in cfg.get("groups", {}).values():
        for m in g.get("match", []):
            if str(m).lower() not in ignore:
                labels.setdefault(str(m).lower(), str(m))
    for tok in TOKEN_RE.findall(title or ""):
        if tok.lower() in labels:
            return labels[tok.lower()]
    return None


def resolve_pin(tab: Tab, cfg: dict, pins: dict, overrides: dict) -> str | None:
    if tab.sid in pins:
        return pins[tab.sid]
    if is_dir_title(tab.title, tab.cwd):
        o = overrides.get(tab.device)
        if isinstance(o, str) and NAME_RE.fullmatch(o) and o.lower() not in {str(i).lower() for i in cfg.get("ignore_tokens", [])}:
            return o
    return known_token(tab.title, cfg)


def is_remote(tab: Tab) -> bool:
    return os.path.basename(tab.job or "") == "ssh"


def plan_pins(tabs: list[Tab], cfg: dict, pins: dict, overrides: dict, cache: dict):
    """Return (new_pins, actions) where actions = [(sid, title, why)]."""
    new, actions = dict(pins), []
    mark = str(cfg.get("retiring_mark", "RET:"))
    for t in tabs:
        if is_remote(t):
            name = cache.get(t.remote_session) if t.remote_session else None
            if not isinstance(name, str) or not NAME_RE.fullmatch(name) or t.title == name:
                continue
            if t.title.startswith(mark):
                if name.lower() in t.title.lower():
                    continue
                name = f"{mark} {name}"[:40]
            actions.append((t.sid, name, "remote name from cache"))
            continue
        label = resolve_pin(t, cfg, pins, overrides)
        if not label:
            continue
        if t.sid not in new:
            new[t.sid] = label
        if t.title != label:
            actions.append((t.sid, label, "pin"))
    return new, actions


# ----------------------------------------------------------------------------- order
def group_of(label: str, cfg: dict) -> tuple[int, str | None]:
    for i, (gname, g) in enumerate(cfg.get("groups", {}).items()):
        if label.lower() in {str(m).lower() for m in g.get("match", [])}:
            return i, gname
    return len(cfg.get("groups", {})), None


def display_name(t: Tab, pins: dict) -> str:
    return pins.get(t.sid) or t.title


def plan_order(tabs: list[Tab], cfg: dict, pins: dict) -> list[tuple[Tab, str | None]]:
    """Window's tabs in canonical order, each with its group name. Stable: ties keep the existing index."""
    first = [str(r).lower() for r in cfg.get("pin_first", [])]
    remote_last = bool(cfg.get("remote_block_last", True))

    def key(t: Tab):
        name = display_name(t, pins)
        if is_remote(t) and remote_last:
            return (2, 0, "", t.index)
        gi, _ = group_of(name, cfg)
        if name.lower() in first:
            return (0, first.index(name.lower()), "", t.index)
        return (1, gi, name.lower(), t.index)

    out = []
    for t in sorted(tabs, key=key):
        gname = "remote" if is_remote(t) and "remote" in cfg.get("groups", {}) else group_of(display_name(t, pins), cfg)[1]
        out.append((t, gname))
    return out


# ----------------------------------------------------------------------------- commands
def _prep(cfg: dict, adapter: Adapter):
    tabs = adapter.tabs()
    pins = read_json(_path(cfg, "pins_path"), {})
    overrides = read_json(_path(cfg, "device_overrides_path"), {})
    cache = read_json(_path(cfg, "remote_cache_path"), {})
    return tabs, pins, overrides, cache


def cmd_pin(cfg, adapter, go: bool, out=print) -> int:
    tabs, pins, overrides, cache = _prep(cfg, adapter)
    new, actions = plan_pins(tabs, cfg, pins, overrides, cache)
    for sid, title, why in actions:
        out(f"{'set' if go else 'would set'} {sid} -> {title!r} ({why})")
        if go:
            adapter.set_title(sid, valid_name(title))
    if go and new != pins:
        write_json(_path(cfg, "pins_path"), new)
    if not actions:
        out("no pin changes")
    return 0


def cmd_arrange(cfg, adapter, go: bool, out=print) -> int:
    rc = cmd_pin(cfg, adapter, go, out)
    tabs, pins, overrides, cache = _prep(cfg, adapter)
    if not go:  # dry run: show the pins that would exist
        pins, _ = plan_pins(tabs, cfg, pins, overrides, cache)
    state = read_json(_path(cfg, "state_path"), {})
    slots = state.setdefault("slots", {})
    for window in sorted({t.window for t in tabs}):
        ordered = plan_order([t for t in tabs if t.window == window], cfg, pins)
        current = [t.sid for t in sorted((t for t in tabs if t.window == window), key=lambda t: t.index)]
        for pos, (t, gname) in enumerate(ordered):
            color = (cfg.get("groups", {}).get(gname or "", {}) or {}).get("color")
            out(f"{'move' if go else 'would move'} w{window} #{pos} {display_name(t, pins)!r} group={gname or '-'} colour={color or '-'}")
            slots[display_name(t, pins).lower()] = pos
            if go:
                if current[pos] != t.sid:
                    adapter.move(t.sid, window, pos)
                    current.remove(t.sid)
                    current.insert(pos, t.sid)
                if color:
                    adapter.set_color(t.sid, color)
    if go:
        write_json(_path(cfg, "state_path"), state)
    return rc


def _find(tabs: list[Tab], pins: dict, name: str) -> tuple[Tab | None, list[str]]:
    want = norm(name)
    cands = [(norm(display_name(t, pins)), t) for t in tabs]
    exact = [t for n, t in cands if n == want]
    if len(exact) == 1:
        return exact[0], []
    if len(exact) > 1:
        return None, [display_name(t, pins) for t in exact]
    pre = [t for n, t in cands if want and n.startswith(want)]
    if len(pre) == 1:
        return pre[0], []
    return None, [display_name(t, pins) for t in pre]


def cmd_bring(cfg, adapter, name: str, to: str | None, out=print, err=None) -> int:
    err = err or (lambda m: print(m, file=sys.stderr))
    valid_name(name)
    tabs, pins, _, _ = _prep(cfg, adapter)
    src, cands = _find(tabs, pins, name)
    if not src:
        err(f"no unique match for {name!r}" + (f"; candidates: {', '.join(cands)}" if cands else ""))
        return 2
    if to in (None, "current"):
        sid = adapter.current_sid()
        dst = next((t for t in tabs if t.sid == sid), None) if sid else None
        if not dst:
            err("no current tab (running from a script?): pass --to NAME")
            return 3
    else:
        valid_name(to)
        dst, cands = _find(tabs, pins, to)
        if not dst:
            err(f"no unique match for target {to!r}" + (f"; candidates: {', '.join(cands)}" if cands else ""))
            return 2
    if dst.sid == src.sid:
        err("source and target are the same tab")
        return 2
    if dst.window != src.window:
        err("source and target are in different windows")
        return 2
    win = sorted((t for t in tabs if t.window == src.window), key=lambda t: t.index)
    pos = [t.sid for t in win].index(src.sid)
    state = read_json(_path(cfg, "state_path"), {})
    borrowed = state.setdefault("borrowed", {})
    if src.sid not in borrowed:  # keep the first origin if brought twice
        borrowed[src.sid] = {"name": display_name(src, pins), "window": src.window, "index": pos,
                             "left": win[pos - 1].sid if pos > 0 else None,
                             "left_name": display_name(win[pos - 1], pins) if pos > 0 else None,
                             "right_name": display_name(win[pos + 1], pins) if pos + 1 < len(win) else None}
    write_json(_path(cfg, "state_path"), state)  # recorded before the move so a crash cannot lose it
    rest = [t.sid for t in win if t.sid != src.sid]
    adapter.move(src.sid, src.window, rest.index(dst.sid) + 1)
    out(f"brought {display_name(src, pins)!r} next to {display_name(dst, pins)!r}")
    return 0


def cmd_return(cfg, adapter, name: str | None, all_: bool, out=print, err=None) -> int:
    err = err or (lambda m: print(m, file=sys.stderr))
    state = read_json(_path(cfg, "state_path"), {})
    borrowed = state.get("borrowed", {})
    if not borrowed:
        out("nothing borrowed")
        return 0
    tabs, pins, _, _ = _prep(cfg, adapter)
    if all_:
        sids = list(borrowed)
    else:
        want = norm(name or "")
        hits = [s for s, r in borrowed.items() if norm(r["name"]) == want] or \
               [s for s, r in borrowed.items() if want and norm(r["name"]).startswith(want)]
        if len(hits) != 1:
            err(f"no unique borrowed tab for {name!r}; borrowed: {', '.join(r['name'] for r in borrowed.values())}")
            return 2
        sids = hits
    rc = 0
    for sid in sids:
        rec = borrowed[sid]
        tabs = adapter.tabs()
        me = next((t for t in tabs if t.sid == sid), None)
        if not me:
            borrowed.pop(sid)  # the tab is gone; nothing to restore
            out(f"{rec['name']!r} no longer exists, record dropped")
            continue
        rest = [t for t in sorted((t for t in tabs if t.window == me.window), key=lambda t: t.index) if t.sid != sid]
        order = [t.sid for t in rest]
        if rec.get("left") in order and rec.get("window") == me.window:
            final = order.index(rec["left"]) + 1
            how = "after its left neighbour"
        elif rec.get("window") == me.window and isinstance(rec.get("index"), int):
            final = min(rec["index"], len(order))
            how = "at its old index"
        elif isinstance(state.get("slots", {}).get(str(rec["name"]).lower()), int):
            final = min(state["slots"][str(rec["name"]).lower()], len(order))
            how = "at its canonical slot"
        else:
            err(f"cannot place {rec['name']!r}: no neighbour, index or slot")
            rc = 2
            continue
        adapter.move(sid, me.window, final)
        borrowed.pop(sid)
        out(f"returned {rec['name']!r} {how}")
    state["borrowed"] = borrowed
    write_json(_path(cfg, "state_path"), state)
    return rc


def cmd_list(cfg, out=print) -> int:
    b = read_json(_path(cfg, "state_path"), {}).get("borrowed", {})
    if not b:
        out("nothing borrowed")
    for sid, r in b.items():
        out(f"{r['name']}\twindow {r['window']} index {r['index']} left={r.get('left_name')} right={r.get('right_name')}")
    return 0


def main(argv: list[str] | None = None, adapter: Adapter | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")
    for c in ("pin", "arrange"):
        p = sub.add_parser(c)
        p.add_argument("--go", action="store_true")
    p = sub.add_parser("bring")
    p.add_argument("name")
    p.add_argument("--to", default=None)
    p = sub.add_parser("return")
    p.add_argument("name", nargs="?", default=None)
    p.add_argument("--all", action="store_true")
    sub.add_parser("list")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 3
    if not a.cmd:
        print("usage: tab_layout.py pin|arrange|bring|return|list", file=sys.stderr)
        return 3
    cfg = config()
    try:
        if adapter is None:
            adapter = make_adapter(cfg)
    except NoAdapter as e:
        print(f"no terminal adapter: {e}", file=sys.stderr)
        return 3
    try:
        if a.cmd == "pin":
            return cmd_pin(cfg, adapter, a.go)
        if a.cmd == "arrange":
            return cmd_arrange(cfg, adapter, a.go)
        if a.cmd == "bring":
            return cmd_bring(cfg, adapter, a.name, a.to)
        if a.cmd == "return":
            if not a.all and not a.name:
                print("return needs a NAME or --all", file=sys.stderr)
                return 3
            return cmd_return(cfg, adapter, a.name, a.all)
        return cmd_list(cfg)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    except RuntimeError as e:
        print(f"NOT EXECUTED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
