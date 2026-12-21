#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Citation existence gate for the Research Loop: every cited URL must resolve.

Fabricated or broken citations are a known agent failure mode, so this gate runs BEFORE
synthesis. Per URL: HEAD, then a light GET when the server rejects HEAD, then the public Wayback
Machine availability API. A confirmed-broken URL is auto-dropped (it feeds the fabrication
penalty in utils/source_score.py).

Offline-safe and fail-safe: a network error is UNKNOWN, never a silent PASS, so the caller
decides. Only public hosts are contacted: a URL whose host is loopback, private, link-local,
a cloud metadata address or an internal name (no dot, .local, .internal, .corp, .lan, ...) is
refused (UNKNOWN, no request, nothing sent to Wayback), and so is a redirect to one. Best
effort: the host is resolved once before the request, so DNS rebinding is not prevented. Every request has a timeout. Set HARNESS_CITATION_OFFLINE=1 (or pass offline=True) to
skip the network entirely: every well-formed URL is UNKNOWN.

Statuses: OK (live) | ARCHIVED (Wayback snapshot) | BROKEN (auto-drop) | UNKNOWN (undetermined)

Usage:
    from utils.citation_gate import check_url, check_urls
    python3 utils/citation_gate.py https://example.com [--timeout 8] [--offline]
CLI exit: 1 if any URL is BROKEN, else 0. Stdlib only (urllib).
Called by: workflows/research-loop.md, the aletheia agent, tests/test_quality_utils.py

---
type: code
kind: gate
purpose: Citation existence gate for the Research Loop: every cited URL must resolve
status: active
date: 2026-12-20
pii: none
tags: [scope/utils, topic/gates]
---
"""
from __future__ import annotations

import argparse
import json
import ipaddress
import os
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

WAYBACK_API = "https://archive.org/wayback/available?url="
DEFAULT_TIMEOUT = 8
USER_AGENT = "Harness-ResearchLoop-CitationGate/1.0"
OK, ARCHIVED, BROKEN, UNKNOWN = "OK", "ARCHIVED", "BROKEN", "UNKNOWN"
INTERNAL_SUFFIXES = (".local", ".localhost", ".internal", ".intranet", ".corp", ".lan",
                     ".home.arpa", ".localdomain")


@dataclass
class CitationResult:
    url: str
    status: str
    resolved_via: str = ""     # head | get | wayback | ""
    http_code: int = 0
    archived_url: str = ""
    error: str = ""

    @property
    def passes(self) -> bool:
        return self.status in (OK, ARCHIVED)

    @property
    def auto_drop(self) -> bool:
        return self.status == BROKEN


def valid_url(url: str) -> bool:
    """True for an http(s) URL with a host."""
    if not isinstance(url, str):
        return False
    p = urllib.parse.urlparse(url.strip())
    return p.scheme in ("http", "https") and bool(p.netloc)


def non_public_reason(url: str, resolver=socket.getaddrinfo) -> str:
    """Why this URL's host must not be contacted, or "" when it is a public host."""
    host = (urllib.parse.urlparse(url.strip()).hostname or "").rstrip(".").lower()
    if not host:
        return "no host"
    try:
        addrs = [ipaddress.ip_address(host)]
    except ValueError:
        if "." not in host or host == "localhost" or host.endswith(INTERNAL_SUFFIXES):
            return f"internal host name {host!r}"
        try:
            addrs = [ipaddress.ip_address(a[4][0].split("%", 1)[0]) for a in resolver(host, None)]
        except (OSError, ValueError):
            return ""            # unresolvable public-looking name: the request fails as UNKNOWN
    for a in addrs:
        if not a.is_global or a.is_multicast:
            return f"non-public address {a} for {host!r}"
    return ""


class _PublicRedirects(urllib.request.HTTPRedirectHandler):
    """Refuse a redirect to a non-public host (the first hop was checked before the request)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        why = non_public_reason(newurl)
        if why:
            raise urllib.error.URLError(f"redirect refused: {why}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _default_opener():
    return urllib.request.build_opener(_PublicRedirects()).open


def _request(url: str, method: str, timeout: float, opener) -> int:
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    try:
        with opener(req, timeout=timeout) as resp:
            return int(getattr(resp, "status", None) or resp.getcode())
    except urllib.error.HTTPError as e:     # an HTTP answer, not a network failure
        return int(e.code)


def _wayback(url: str, timeout: float, opener) -> CitationResult | None:
    req = urllib.request.Request(WAYBACK_API + urllib.parse.quote(url, safe=""),
                                 headers={"User-Agent": USER_AGENT})
    try:
        with opener(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace") or "{}")
    except Exception:  # noqa: BLE001 - inconclusive, never a pass
        return None
    snap = (data.get("archived_snapshots") or {}).get("closest") or {}
    if snap.get("available") and snap.get("url"):
        return CitationResult(url, ARCHIVED, "wayback", archived_url=snap["url"])
    return None


def check_url(url: str, timeout: float = DEFAULT_TIMEOUT, offline: bool | None = None,
              opener=None) -> CitationResult:
    """Public-host check -> HEAD -> GET -> Wayback. `opener` is injectable for tests."""
    if not valid_url(url):
        return CitationResult(str(url), BROKEN, error="not a valid http(s) URL")
    if offline is None:
        offline = os.environ.get("HARNESS_CITATION_OFFLINE") == "1"
    if offline:
        return CitationResult(url, UNKNOWN, error="offline mode: not checked")
    why = non_public_reason(url)
    if why:
        return CitationResult(url, UNKNOWN, error=f"refused: {why}")
    opener = opener or _default_opener()
    code = 0
    try:
        code = _request(url, "HEAD", timeout, opener)
        if code < 400:
            return CitationResult(url, OK, "head", code)
        if code in (400, 403, 405):        # some servers reject HEAD
            g = _request(url, "GET", timeout, opener)
            if g < 400:
                return CitationResult(url, OK, "get", g)
            code = g
    except Exception as e:  # noqa: BLE001 - DNS, refused, timeout: not proof of brokenness
        wb = _wayback(url, timeout, opener)
        return wb or CitationResult(url, UNKNOWN, error=str(e)[:200])
    wb = _wayback(url, timeout, opener)
    return wb or CitationResult(url, BROKEN, http_code=code)


def check_urls(urls: list[str], timeout: float = DEFAULT_TIMEOUT, offline: bool | None = None,
               opener=None) -> list[CitationResult]:
    """Order-preserving check of many URLs."""
    return [check_url(u, timeout, offline, opener) for u in urls]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Citation existence gate (Research Loop)")
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    ap.add_argument("--offline", action="store_true", help="do not touch the network")
    a = ap.parse_args(argv)
    if not a.urls:
        ap.print_help()
        return 0
    rc = 0
    for r in check_urls(a.urls, a.timeout, a.offline or None):
        via = f" via {r.resolved_via}" if r.resolved_via else ""
        mark = {OK: "OK  ", ARCHIVED: "ARCH", BROKEN: "DROP"}.get(r.status, "?   ")
        print(f"{mark} {r.url}{via}")
        rc = 1 if r.auto_drop else rc
    return rc


if __name__ == "__main__":
    sys.exit(main())
