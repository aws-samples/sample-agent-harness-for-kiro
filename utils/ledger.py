#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Work ledger: an append-only file of the open questions and tasks a control session must not lose.

A long-running "master" session collects asks that outlive a single turn: a decision the user still
owes, an approval waiting, a task someone else is running. Kept in chat memory they vanish at a
restart. Kept here, each is one JSON line; the current state is folded from the events on read.

  open     --title T [--kind K] [--decision Q --rec R] [--not-before YYYY-MM-DD]   prints the id
  ask      ID --decision Q --rec R [--wait-for approval|user]   a question that needs the user
  answer   ID --quote "the user's own words"                    never a paraphrase
  done     ID --evidence REF [--evidence REF ...] [--evidence-text TEXT ...] [--force-weak --reason TEXT]
           REF = PATH | PATH#anchor | commit id | http(s) URL | `aN -> REF` (maps to acceptance line N)
  accept   ID --line TEXT        add an acceptance line (also: open --accept TEXT, repeatable)
  owner    ID --owner NAME       record who owns the item now
  drop ID     reopen ID     state ID STATE
  park     ID --reason R --resume-step S --until YYYY-MM-DD   an honest "not now" with a resume date
  open also takes --session NAME (the session that owns the item; utils/done_check.py reads it),
  --src LABEL (who opened it; default `cli`, or the env variable named in config/ledger.json when
  `default_src_from_env` is true) and --xref REF (an item with the same live REF is linked, not duplicated)
  needs | list [--all] | show ID | seed [FILE] | report [--days N]

Store: <root>/.harness/ledger/<host>-<YYYY-MM-DD>.jsonl (gitignored; shard 0600, directory 0700).
One O_APPEND write per event under flock. A line over 3,500 bytes is refused (put long text in a
file and pass the path as evidence). Torn or malformed lines are skipped on read; an unreadable
shard raises OSError (callers that gate must treat that as a failure). Ids are L<MMDD>-<nnn>.
done and dropped are terminal until reopen. `ask` and a waiting `open` require a recommendation.

Root: HARNESS_HOME, else the kit root. HARNESS_LEDGER_DIR overrides the directory (tests).
Evidence: with config/ledger.json `strict_evidence` true, `done` resolves every REF (utils/ledger_evidence.py),
maps refs to acceptance lines and stamps the event `gate: checked|forced`. With `stamp_from` set, a done event
without a stamp (and not from a `legacy_actors` actor) leaves the item open and counts as `ungated`.
Both switches ship off, so existing callers behave as before. Delegation receipts (utils/delegations.py)
are `assign` / `assign-close` events folded into `receipts`; `needs` also prints overdue ones.
Called by: utils/ledger_prompt.py (reads), workflows/restart.md (CLI), utils/delegations.py, utils/asks.py,
utils/retire.py, utils/done_review.py, tests/test_ledger.py, tests/test_ledger_evidence.py.
It writes only when you call a writing command.
Honest limits: the file is plain JSON owned by your user. Anything running as you can edit it, so
it is memory, not an audit trail. It holds quotes of the user: keep it out of git and backups you share.
Stdlib only.

---
type: code
kind: cli
purpose: Append-only work ledger with fold, needs view and idempotent JSON seeds
status: active
pii: none
tags: [scope/utils, topic/ledger, topic/restart]
---
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import socket
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(os.environ.get("HARNESS_HOME") or Path(__file__).resolve().parent.parent)
STATES = ("queued", "running", "waiting-on-user", "done", "dropped")
KINDS = ("decision", "approval", "task", "parked", "signal", "followup")
WAIT_FOR = ("approval", "user")
TERMINAL = ("done", "dropped")
MAX_LINE = 3500  # below the pipe-atomic size, so one write is one line
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CFG_DEFAULT = {"stamp_from": "", "legacy_actors": ["seed"], "git_timeout_s": 15, "strict_evidence": False,
                "default_src_from_env": False, "src_env": "HARNESS_SESSION"}
SRC_DEFAULT = "cli"


def config() -> dict:
    """config/ledger.json (HARNESS_LEDGER_CONFIG overrides the path) over safe defaults. Called by: fold, done."""
    cfg = dict(_CFG_DEFAULT)
    p = Path(os.environ.get("HARNESS_LEDGER_CONFIG") or ROOT / "config" / "ledger.json")
    try:
        loaded = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    except (OSError, ValueError):
        pass
    return cfg


def resolve_src(explicit: str = "", env: dict | None = None) -> str:
    """Source label for a new item: an explicit value wins; else the env variable named by config `src_env`
    when `default_src_from_env` is true (and the variable is set); else "cli". A broken config means "cli".
    Called by: the `open` command."""
    explicit = (explicit or "").strip()
    if explicit:
        return explicit[:80]
    try:
        cfg = config()
        if cfg.get("default_src_from_env") is True and isinstance(cfg.get("src_env"), str) and cfg["src_env"]:
            val = str((os.environ if env is None else env).get(cfg["src_env"], "")).strip()
            if val:
                return val[:80]
    except Exception:  # noqa: BLE001 - a bad config must never stop an item being opened
        pass
    return SRC_DEFAULT


def link_existing(xref: str, src: str, d: Path | None = None) -> str:
    """If a live (not done, not dropped) item already carries this external reference, record a `link`
    event with the resolved src and return its id; else return "". Called by: the `open` command."""
    if not xref:
        return ""
    for it in items(d).values():
        if it.get("xref") == xref and it["state"] not in TERMINAL:
            append(it["id"], "link", {"src": src}, d=d)
            return it["id"]
    return ""


def host() -> str:
    """A filesystem-safe host label for the shard name. Called by: append."""
    return re.sub(r"[^A-Za-z0-9_-]", "-", socket.gethostname().split(".")[0])[:40] or "host"


def ledger_dir() -> Path:
    """Shard directory. Called by: every function here."""
    return Path(os.environ.get("HARNESS_LEDGER_DIR") or ROOT / ".harness" / "ledger")


def read_events(d: Path | None = None) -> list[dict]:
    """All events from every shard, ordered by (ts, shard, line). Torn lines are skipped; an
    unreadable shard or a non-directory path raises OSError. Called by: items, next_id."""
    d = d or ledger_dir()
    if not d.exists():
        return []
    if not d.is_dir():
        raise NotADirectoryError(f"{d} is not a directory")
    out = []
    for p in sorted(d.glob("*.jsonl")):
        for n, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines()):
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if isinstance(e, dict) and e.get("item") and e.get("event"):
                e["_k"] = (str(e.get("ts", "")), p.name, n)
                out.append(e)
    return sorted(out, key=lambda e: e["_k"])


def _line(item: str, event: str, data: dict | None, actor: str) -> bytes:
    ts = datetime.now().astimezone().isoformat(timespec="seconds")
    ev = {"ts": ts, "host": host(), "item": item, "event": event, "actor": actor, "data": data or {}}
    line = (json.dumps(ev, ensure_ascii=True) + "\n").encode()
    if len(line) > MAX_LINE:
        raise ValueError(f"event over {MAX_LINE} bytes: put long text in a file and pass the path as evidence")
    return line


def _write(d: Path, line: bytes) -> None:
    shard = d / f"{host()}-{date.today().isoformat()}.jsonl"
    fd = os.open(shard, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def _locked(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    lk = open(d / ".lock", "a")
    fcntl.flock(lk, fcntl.LOCK_EX)
    return lk


def append(item: str, event: str, data: dict | None = None, actor: str = "agent", d: Path | None = None) -> None:
    """Write one event atomically under flock. Refuses (never truncates) an oversize line. Called by: every command."""
    d = d or ledger_dir()
    line = _line(item, event, data, actor)
    with _locked(d):
        _write(d, line)


def open_item(data: dict, actor: str = "agent", d: Path | None = None) -> str:
    """Open an item and return its new id. The id is chosen under the same lock as the write, so two
    writers cannot take the same one. Called by: the `open` command, seed."""
    d = d or ledger_dir()
    today = date.today().strftime("%m%d")
    with _locked(d):
        n = sum(1 for e in read_events(d) if e["event"] == "open" and e["item"].startswith(f"L{today}-")) + 1
        item = f"L{today}-{n:03d}"
        _write(d, _line(item, "open", data, actor))
    return item


def fold(events: list[dict]) -> dict[str, dict]:
    """Events to items. done and dropped are terminal until reopen. Called by: items."""
    items: dict[str, dict] = {}
    cfg = config()
    stamp_from = str(cfg.get("stamp_from") or "")
    legacy = set(cfg.get("legacy_actors") or [])
    for e in events:
        i, ev, dt = e["item"], e["event"], e.get("data") or {}
        it = items.get(i)
        if ev == "open":
            if it is None:
                items[i] = {"accept": [str(x) for x in dt.get("accept", [])][:20], "xref": dt.get("xref", ""),
                            "source": dt.get("source", ""), "owner": dt.get("owner", ""),
                            "class": dt.get("class", ""), "default": dt.get("default", ""),
                            "expires": dt.get("expires", ""), "weak": 0, "forced": False, "ungated": 0,
                            "receipts": [],
                            "id": i, "title": dt.get("title", i), "kind": dt.get("kind", "task"),
                            "state": dt.get("state", "queued"), "decision": dt.get("decision", ""),
                            "recommendation": dt.get("recommendation", ""), "wait_for": dt.get("wait_for", ""),
                            "evidence": list(dt.get("evidence", [])), "quote": "", "not_before": dt.get("not_before", ""),
                            "created": e.get("ts", ""), "updated": e.get("ts", ""),
                            "session": dt.get("session", ""), "park": {},
                            "src": dt.get("src", SRC_DEFAULT), "links": []}
            continue
        if it is None:
            continue
        if ev == "assign" and dt.get("receipt"):
            it["receipts"].append({"id": dt["receipt"], "via": dt.get("via", ""), "to": dt.get("to", ""),
                                   "expect_by": dt.get("expect_by", ""), "reply": dt.get("reply", ""),
                                   "sha256": dt.get("sha256", ""), "head": dt.get("head", ""),
                                   "template_sha256": dt.get("template_sha256", ""),
                                   "remote": bool(dt.get("remote")), "closed": False})
            continue
        if ev == "assign-close":
            if e.get("actor") == "delegation":
                for r in it["receipts"]:
                    if r["id"] == dt.get("receipt"):
                        r["closed"] = True
            continue
        if ev == "reopen":
            it.update(state="queued", updated=e.get("ts", ""))
            continue
        if it["state"] in TERMINAL:
            continue
        if ev == "link":
            it["links"].append(str(dt.get("src", SRC_DEFAULT)))
            continue
        it["updated"] = e.get("ts", "")
        if ev == "ask":
            it.update(state="waiting-on-user", decision=dt.get("decision", ""),
                      recommendation=dt.get("recommendation", ""), wait_for=dt.get("wait_for", "user"))
        elif ev == "park":
            it["park"] = {"reason": dt.get("reason", ""), "resume_step": dt.get("resume_step", ""),
                          "until": dt.get("until", "")}
            it["not_before"] = dt.get("until", "")
        elif ev == "answer":
            it.update(state="running", decision="", recommendation="", wait_for="", quote=dt.get("quote", ""))
        elif ev == "accept" and dt.get("line"):
            it["accept"].append(str(dt["line"]))
        elif ev == "owner":
            it["owner"] = str(dt.get("owner", ""))
        elif ev == "done":
            stamped = bool(dt.get("gate"))
            enforced = bool(stamp_from) and str(e.get("ts", ""))[:10] >= stamp_from and e.get("actor") not in legacy
            if not stamped and enforced:
                it["ungated"] += 1
                continue
            it.update(state="done", evidence=it["evidence"] + [dt.get("evidence", "")])
            it["weak"] = int(dt.get("weak", 0) or 0)
            it["forced"] = dt.get("gate") == "forced"
        elif ev == "drop":
            it["state"] = "dropped"
        elif ev == "state" and dt.get("state") in STATES:
            it["state"] = dt["state"]
    return items


def items(d: Path | None = None) -> dict[str, dict]:
    """Folded items. Called by: ledger_prompt, the CLI."""
    return fold(read_events(d))


def parked(it: dict, today: str | None = None) -> bool:
    """True while a not_before date is in the future. Called by: needs, ledger_prompt.block."""
    nb = it.get("not_before", "")
    return bool(nb) and nb > (today or date.today().isoformat())


def needs(its: dict[str, dict], limit: int = 15, today: str | None = None) -> list[dict]:
    """Items that need attention: waiting-on-user first (oldest first), then queued or running
    items that are not parked. Called by: the `needs` command."""
    live = [x for x in its.values() if x["state"] in ("waiting-on-user", "queued", "running") and not parked(x, today)]
    return sorted(live, key=lambda x: (x["state"] != "waiting-on-user", x["created"], x["id"]))[:limit]


def seed(path: Path, d: Path | None = None) -> int:
    """Open each seed item once. A seed whose `seed_id` is already in an open event is skipped, so
    running it twice adds nothing. Called by: the `seed` command."""
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    have = {(e.get("data") or {}).get("seed_id") for e in read_events(d) if e["event"] == "open"}
    n = 0
    for s in spec.get("items", []):
        sid = s.get("seed_id")
        if not sid or sid in have:
            continue
        data = {k: v for k, v in s.items() if k in ("title", "kind", "decision", "recommendation", "not_before")}
        data["seed_id"] = sid
        if data.get("decision"):
            if not data.get("recommendation"):
                raise ValueError(f"seed {sid}: a waiting item needs a recommendation")
            data["state"] = "waiting-on-user"
        open_item(data, actor="seed", d=d)
        n += 1
    return n


def _row(x: dict) -> str:
    extra = f" | Q: {x['decision']} | rec: {x['recommendation']}" if x["state"] == "waiting-on-user" else ""
    return f"{x['id']:<11} {x['state']:<16} {x['kind']:<9} {x['title'][:70]}{extra}"


def _needs_lines(its: dict[str, dict]) -> list[str]:
    """Overdue delegation receipts as extra `needs` lines. Fail soft: no module or an error adds nothing."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import delegations
        return delegations.needs_lines(its)
    except Exception:  # noqa: BLE001 - an optional add-on must never break `needs`
        return []


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="ledger")
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open")
    for a in ("title", "kind", "decision", "rec", "not-before", "session", "src", "xref"):
        o.add_argument(f"--{a}", default="")
    o.add_argument("--accept", action="append", default=[])
    dn = sub.add_parser("done")
    dn.add_argument("id")
    dn.add_argument("--evidence", action="append", default=[])
    dn.add_argument("--evidence-text", action="append", default=[])
    dn.add_argument("--force-weak", action="store_true")
    dn.add_argument("--reason", default="")
    for name in ("ask", "answer", "drop", "reopen", "show", "state", "accept", "owner"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "state":
            p.add_argument("value")
        for a in ("decision", "rec", "wait-for", "quote", "line", "owner"):
            p.add_argument(f"--{a}", default="")
    pk = sub.add_parser("park")
    pk.add_argument("id")
    for a in ("reason", "resume-step", "until"):
        pk.add_argument(f"--{a}", default="")
    sub.add_parser("needs")
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    rp = sub.add_parser("report")
    rp.add_argument("--days", type=int, default=7)
    sd = sub.add_parser("seed")
    sd.add_argument("file", nargs="?", default=str(ROOT / "config" / "ledger-seeds.example.json"))
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        its = items()

        def known() -> dict:
            if a.id not in its:
                raise ValueError(f"no item {a.id}")
            return its[a.id]

        if a.cmd == "open":
            if a.kind and a.kind not in KINDS:
                raise ValueError(f"kind must be one of {KINDS}")
            if a.not_before and not _DATE.match(a.not_before):
                raise ValueError("--not-before must be YYYY-MM-DD")
            if a.decision and not a.rec:
                raise ValueError("a recommendation (--rec) is required to wait on the user")
            data = {"title": a.title, "kind": a.kind or "task", "decision": a.decision, "recommendation": a.rec,
                    "not_before": a.not_before, "session": a.session, "state": "waiting-on-user" if a.decision else "queued"}
            if a.accept:
                data["accept"] = [x.strip()[:300] for x in a.accept if x.strip()]
            if not a.title:
                raise ValueError("--title is required")
            data["src"] = resolve_src(a.src)
            if a.xref:
                data["xref"] = a.xref[:200]
                linked = link_existing(a.xref, data["src"])
                if linked:
                    print(linked)
                    return 0
            print(open_item(data))
        elif a.cmd == "ask":
            known()
            if not (a.decision and a.rec):
                raise ValueError("--decision and a recommendation (--rec) are required to wait on the user")
            if a.wait_for and a.wait_for not in WAIT_FOR:
                raise ValueError(f"--wait-for must be one of {WAIT_FOR}")
            append(a.id, "ask", {"decision": a.decision, "recommendation": a.rec, "wait_for": a.wait_for or "user"})
        elif a.cmd == "answer":
            known()
            if not a.quote:
                raise ValueError("--quote (the user's own words) is required")
            append(a.id, "answer", {"quote": a.quote}, actor="user")
        elif a.cmd == "accept":
            known()
            if not a.line.strip():
                raise ValueError("--line is required")
            append(a.id, "accept", {"line": a.line.strip()[:300]})
        elif a.cmd == "owner":
            known()
            if not a.owner.strip():
                raise ValueError("--owner is required")
            append(a.id, "owner", {"owner": a.owner.strip()[:80]})
        elif a.cmd == "done":
            it = known()
            if it["state"] in TERMINAL:
                raise ValueError(f"{a.id} is already {it['state']}")
            cfg = config()
            if cfg.get("strict_evidence"):
                import ledger_evidence
                data = ledger_evidence.build_done(it, a.evidence, a.evidence_text, a.force_weak, a.reason, ROOT, cfg)
            else:
                if not (a.evidence or a.evidence_text):
                    raise ValueError("--evidence (path, URL or short proof) is required")
                data = {"evidence": "; ".join(a.evidence + a.evidence_text)[:600], "gate": "legacy", "weak": 0}
            append(a.id, "done", data)
        elif a.cmd in ("drop", "reopen"):
            known()
            append(a.id, a.cmd, {})
        elif a.cmd == "park":
            known()
            if not (a.reason and a.resume_step and _DATE.match(a.until or "")):
                raise ValueError("--reason, --resume-step and --until YYYY-MM-DD are required to park")
            append(a.id, "park", {"reason": a.reason, "resume_step": a.resume_step, "until": a.until})
        elif a.cmd == "state":
            known()
            if a.value not in STATES:
                raise ValueError(f"state must be one of {STATES}")
            append(a.id, "state", {"state": a.value})
        elif a.cmd == "seed":
            print(f"seeded {seed(Path(a.file))} item(s)")
        elif a.cmd == "needs":
            lines = [_row(x) for x in needs(its)] + _needs_lines(its)
            print("\n".join(lines) or "nothing waits on you")
        elif a.cmd == "list":
            print("\n".join(_row(x) for x in its.values() if a.all or x["state"] not in TERMINAL) or "ledger is empty")
        elif a.cmd == "show":
            print(json.dumps(known(), indent=2))
        elif a.cmd == "report":
            import ledger_evidence
            r = ledger_evidence.report(read_events(), its, a.days, datetime.now().astimezone(), config())
            print(f"last {r['days']} day(s): done {r['done']} | weak {r['weak']} ({r['weak_share']:.0%}) | "
                  f"forced {r['forced']} | ungated {r['ungated']}")
    except (ValueError, OSError) as e:
        print(f"ledger: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
