#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""PreToolUse gate (optional, OFF by default): block shell commands that push data off the machine.

Looks at shell tool calls only (execute_bash, shell, ...). Using hooks/lib/shellparse.py it
finds, in every simple command (including `sh -c`, `$(...)` and pipelines):
  * curl  with -d/--data*/--json/-F/--form*/-T/--upload-file, an @file argument, or
          -X/--request POST|PUT|PATCH|DELETE
  * wget  with --post-data/--post-file/--body-data/--body-file/--method=POST...
  * nc/ncat/netcat/socat/telnet  (any use: data is piped)
  * ssh/scp/sftp/rsync  to a remote host (`sftp HOST` and `sftp user@host:path` included)
  * a proxy on any of the above: curl -x/--proxy/--preproxy/--socks*/--connect-to and ssh/scp/
    sftp/rsync -J, -o ProxyJump=... count as destinations and must be allowlisted; a
    ProxyCommand (or an rsync -e / scp -S program that is not plain ssh) cannot be judged by host,
    so it is always blocked
  * gh api with -f/-F/--field/--raw-field/--input or a write method; gh gist create
  * python/node/perl/ruby one-liners using urllib/requests/http.client/socket/fetch to send
and blocks (exit 2) when the destination host is not in config/egress-gate.json allowed_hosts
(exact host or a subdomain of it). A sending command with no parseable host is blocked too.

BEST-EFFORT ONLY. A model with a shell can always find another way out (a script on disk, a
variable, base64, DNS, a language this gate does not read). The real control is running the
agent sandboxed or without network/shell (README, Security). Enable it with "enabled": true in
.kiro/hooks/egress-gate.json; it ships disabled because false positives stop real work.
Fail closed: any error in this gate blocks (see hooks/lib/event.py).

---
type: code
kind: gate
purpose: Optional PreToolUse gate, off by default, that blocks shell commands which push data off the machine
status: active
date: 2026-12-20
pii: none
tags: [scope/hooks, topic/gates]
---
"""
from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import event as ev  # noqa: E402
import shellparse  # noqa: E402

NAME = "egress-gate"
SHELL_TOOLS = {"execute_bash", "shell", "execute_cmd", "run_command", "execute_pwsh"}
DEFAULT_ALLOWED = ["localhost", "127.0.0.1", "::1"]
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CURL_DATA = ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--json", "-F",
             "--form", "--form-string", "-T", "--upload-file")
CURL_WITH_VALUE = {"-H", "--header", "-o", "--output", "-u", "--user", "-A", "--user-agent",
                   "-e", "--referer", "-b", "--cookie", "-c", "--cookie-jar",
                   "-m", "--max-time", "--connect-timeout", "-w", "--write-out", "-K", "--config",
                   "--resolve", "--cacert", "--cert", "--key", "-E", "-r", "--range",
                   "-X", "--request", "--url"} | set(CURL_DATA)
WGET_DATA = ("--post-data", "--post-file", "--body-data", "--body-file")
RAW_NET = {"nc", "ncat", "netcat", "socat", "telnet"}
REMOTE = {"ssh", "scp", "sftp", "rsync"}
# curl options whose value is a proxy / connect host: the value is a destination to check.
CURL_PROXY = {"-x", "--proxy", "--preproxy", "--socks4", "--socks4a", "--socks5",
              "--socks5-hostname", "--proxy1.0"}
# --proxy-* options that take a value which is NOT a host (a credential, a file, a list).
CURL_PROXY_OTHER = {"-U", "--proxy-user", "--proxy-header", "--proxy-cacert", "--proxy-capath",
                    "--proxy-cert", "--proxy-cert-type", "--proxy-ciphers", "--proxy-crlfile",
                    "--proxy-key", "--proxy-key-type", "--proxy-pass", "--proxy-pinnedpubkey",
                    "--proxy-service-name", "--proxy-tls13-ciphers", "--proxy-tlsauthtype",
                    "--proxy-tlspassword", "--proxy-tlsuser", "--proxy-curves", "--noproxy"}
SSH_WITH_VALUE = {"-p", "-P", "-i", "-l", "-o", "-F", "-J", "-L", "-R", "-D", "-e", "-c", "-b"}
SFTP_WITH_VALUE = {"-B", "-b", "-c", "-D", "-F", "-i", "-J", "-l", "-o", "-P", "-R", "-S", "-s"}
# Stands for a destination that is a command string (ProxyCommand, rsync -e): never allowlisted.
OPAQUE = "a proxy or remote-shell command it cannot read"
INTERP = re.compile(r"^(python3?(\.\d+)?|node|perl|ruby|deno|bun)$")
INTERP_SEND = re.compile(r"urllib|requests\.(post|put|patch)|http\.client|httpx\.(post|put)|"
                         r"socket\.|fetch\(|LWP|Net::HTTP|urlopen\(")
URL = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s'\"<>)]+")


def load_allowed() -> List[str]:
    cfg = ev.load_json_config("config/egress-gate.json", {})
    hosts = cfg.get("allowed_hosts") if isinstance(cfg, dict) else None
    return [h.lower() for h in (hosts if isinstance(hosts, list) else DEFAULT_ALLOWED)]


def host_of(target: str) -> Optional[str]:
    t = target.strip()
    if not t or t.startswith("-"):
        return None
    if "://" not in t:
        t = "//" + t
    try:
        h = urlsplit(t).hostname
    except ValueError:
        return None
    return h.lower() if h else None


def allowed(host: Optional[str], allow: List[str]) -> bool:
    return bool(host) and any(host == a or host.endswith("." + a) for a in allow)


def _curl(argv: List[str]):
    sending, hosts, i = False, [], 1
    while i < len(argv):
        a = argv[i]
        key, eq, val = a.partition("=") if a.startswith("--") else (a, "", "")
        short = a[:2] if a.startswith("-") and not a.startswith("--") else ""
        if key in CURL_DATA or short in ("-d", "-F", "-T"):
            sending = True
        if key in ("-X", "--request") or short == "-X":
            method = val or (a[2:] if short == "-X" and len(a) > 2 else
                             (argv[i + 1] if i + 1 < len(argv) else ""))
            sending = sending or method.upper() in WRITE_METHODS
        if key == "--url":
            hosts.append(host_of(val or (argv[i + 1] if i + 1 < len(argv) else "")))
        if a.startswith("@"):
            sending = True
        if key in CURL_PROXY or (short == "-x" and len(a) > 2) or key in CURL_PROXY_OTHER:
            if short == "-x" and len(a) > 2:
                val, step = a[2:], 1
            elif eq:
                step = 1
            else:
                val, step = (argv[i + 1] if i + 1 < len(argv) else ""), 2
            if key not in CURL_PROXY_OTHER:
                hosts.append(host_of(val))
            i += step
            continue
        if key == "--connect-to":
            v = val or (argv[i + 1] if i + 1 < len(argv) else "")
            hosts.append(host_of(v.split(":")[2]) if v.count(":") >= 2 and v.split(":")[2] else None)
            i += 1 if eq else 2
            continue
        if (key in CURL_WITH_VALUE and not eq and len(a) == len(key)) and (len(a) > 2 or a == short):
            if i + 1 < len(argv) and argv[i + 1].startswith("@"):
                sending = True
            i += 2
            continue
        if not a.startswith("-"):
            hosts.append(host_of(a))
        i += 1
    return sending, hosts


def _wget(argv: List[str]):
    sending = any(a.split("=", 1)[0] in WGET_DATA or
                  (a.startswith("--method=") and a.split("=", 1)[1].upper() in WRITE_METHODS)
                  for a in argv[1:])
    hosts = [host_of(a) for a in argv[1:] if not a.startswith("-")]
    return sending, hosts


def _jump_hosts(spec: str) -> List[Optional[str]]:
    """ProxyJump / -J value: comma-separated [user@]host[:port] or ssh:// URIs."""
    out = [host_of(h.strip().split("@")[-1].split(":")[0] if "://" not in h else h.strip())
           for h in spec.split(",") if h.strip()]
    return out or [None]


def _ssh_option(val: str) -> List[Optional[str]]:
    """Destinations hidden in one `-o KEY=VALUE` (or `KEY VALUE`) option. A ProxyCommand cannot be
    judged by host, so it yields OPAQUE (always blocked)."""
    key, _, rest = val.replace("=", " ", 1).partition(" ")
    key = key.strip().lower()
    if key == "proxycommand":
        return [OPAQUE]
    if key == "proxyjump":
        return _jump_hosts(rest.strip())
    return []


def _rsh(prog: str) -> List[Optional[str]]:
    """rsync -e / --rsh value, scp -S: only a plain `ssh [options]` is read; anything else is opaque."""
    try:
        words = shlex.split(prog)
    except ValueError:
        return [OPAQUE]
    if not words or Path(words[0]).name != "ssh":
        return [OPAQUE]
    hosts, i = [], 1
    while i < len(words):
        w = words[i]
        if w in ("-o", "-J") and i + 1 < len(words):
            hosts += _ssh_option(words[i + 1]) if w == "-o" else _jump_hosts(words[i + 1])
            i += 2
            continue
        if w.startswith("-o") and len(w) > 2:
            hosts += _ssh_option(w[2:])
        elif w.startswith("-J") and len(w) > 2:
            hosts += _jump_hosts(w[2:])
        i += 1
    return hosts


def _remote(name: str, argv: List[str]):
    hosts, i = [], 1
    takes_value = SFTP_WITH_VALUE if name == "sftp" else SSH_WITH_VALUE
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else ""
        if a == "-o" or (a.startswith("-o") and len(a) > 2):
            hosts += _ssh_option(nxt if a == "-o" else a[2:])
        elif a == "-J" or (a.startswith("-J") and len(a) > 2):
            hosts += _jump_hosts(nxt if a == "-J" else a[2:])
        elif (name == "rsync" and a in ("-e", "--rsh")) or (name == "scp" and a == "-S"):
            hosts += _rsh(nxt)
        elif name == "rsync" and a.startswith("--rsh="):
            hosts += _rsh(a.split("=", 1)[1])
        elif name == "rsync" and a.startswith("-e") and len(a) > 2:
            hosts += _rsh(a[2:])
        if a in takes_value or a in ("-e", "-S", "--rsh") and name in ("rsync", "scp"):
            i += 2
            continue
        if not a.startswith("-"):
            if name in ("ssh", "sftp"):
                host = a.split("@")[-1] if "://" not in a else a
                hosts.append(host_of(host.split(":")[0] if "://" not in host else host))
                break
            if ":" in a and not a.startswith(("/", "./")):
                hosts.append(host_of(a.split(":", 1)[0].split("@")[-1]))
        i += 1
    return bool(hosts), hosts


def _gh(argv: List[str]):
    if len(argv) > 2 and argv[1] == "gist" and argv[2] == "create":
        return True, ["gist.github.com"]
    if len(argv) < 2 or argv[1] != "api":
        return False, []
    sending, host = False, "api.github.com"
    for i, a in enumerate(argv[2:], 2):
        key = a.split("=", 1)[0]
        if key in ("-f", "-F", "--field", "--raw-field", "--input"):
            sending = True
        if key in ("-X", "--method"):
            m = a.split("=", 1)[1] if "=" in a else (argv[i + 1] if i + 1 < len(argv) else "")
            sending = sending or m.upper() in WRITE_METHODS
        if key == "--hostname" and i + 1 < len(argv):
            host = argv[i + 1].lower()
    return sending, [host]


def _interp(argv: List[str]):
    code = " ".join(argv[1:])
    if not INTERP_SEND.search(code):
        return False, []
    return True, [host_of(u) for u in URL.findall(code)]


def check_command(cmd: str, cwd: Path, allow: List[str]) -> List[str]:
    """Human-readable problems for every sending sub-command to a non-allowlisted host."""
    problems = []
    for c in shellparse.commands(cmd, cwd):
        name = c.name
        if name == "curl":
            sending, hosts = _curl(c.argv)
        elif name == "wget":
            sending, hosts = _wget(c.argv)
        elif name in RAW_NET:
            sending, hosts = True, [host_of(a) for a in c.argv[1:] if not a.startswith("-")][:1]
        elif name in REMOTE:
            sending, hosts = _remote(name, c.argv)
        elif name == "gh":
            sending, hosts = _gh(c.argv)
        elif INTERP.match(name):
            sending, hosts = _interp(c.argv)
        else:
            continue
        if not sending:
            continue
        hosts = [h for h in hosts if h] or [None]
        for h in hosts:
            if not allowed(h, allow):
                problems.append(f"{name} would send data to {h or 'an unparsed destination'}")
    return problems


def decide(e: ev.Event):
    if e.tool not in SHELL_TOOLS:
        return None
    cmd = str(e.tool_input.get("command") or "")
    if not cmd.strip():
        return None
    allow = load_allowed()
    try:
        problems = check_command(cmd, Path(e.cwd), allow)
    except shellparse.ParseError:
        if re.search(r"\b(curl|wget|nc|ncat|ssh|scp|gh)\b", cmd):
            problems = ["unparseable command that calls a network tool"]
        else:
            problems = []
    if problems:
        raise ev.Blocked("; ".join(sorted(set(problems))) + ". Add the host to "
                         "config/egress-gate.json allowed_hosts if this is intended, or ask the "
                         "user. (Best-effort check; a sandbox is the real control.)")
    return None


if __name__ == "__main__":
    ev.run_gate(NAME, decide, SHELL_TOOLS)
