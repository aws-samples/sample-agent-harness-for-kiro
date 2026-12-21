#!/usr/bin/env python3
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Host metrics: CPU, memory, swap, disk and load as one JSON line, plus a green/amber/red grade.

    python3 utils/host_metrics.py            # one JSON line
    python3 utils/host_metrics.py --grade    # the line plus a "grade" block (limits from config/sweep.json)

Standard library only, read-only, no daemon, no listening socket. Every probe is separate and never
raises: a value that cannot be read is null, and grade() reports it as "unknown", never "green".
On macOS the disk figure is the data volume (the root volume is sealed and always reads near full).
Grading limits live in config/sweep.json ("host_limits"); the numbers shipped there are example values.

---
type: code
kind: cli
purpose: Print host cpu, memory, swap, disk and load as JSON and grade them against configurable limits
status: active
date: 2026-12-07
pii: none
tags: [scope/utils, topic/week-close, topic/host]
called_by: [utils/sweep.py, tests/test_sweep.py]
---
Called by: utils/sweep.py (host check), tests/test_sweep.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Example limits: (amber, red). A value at or above the limit gets that grade.
DEFAULT_LIMITS = {
    "cpu_pct": [80, 95],
    "mem_pct": [80, 92],
    "swap_mb": [1024, 4096],
    "disk_pct": [85, 95],
    "load_per_core": [0.8, 1.5],
}
# The only commands _run will start: exact argv tuples, nothing else.
PROBES = {("vm_stat",), ("sysctl", "-n", "hw.memsize"), ("sysctl", "-n", "vm.swapusage"), ("ps", "-A", "-o", "%cpu=")}
CONFIG = Path(__file__).resolve().parents[1] / "config" / "sweep.json"


def _run(*cmd: str) -> str:
    """Run one of the four known read-only probes (exact argv in PROBES) with closed stdin and a short timeout; "" on any failure or any other argv."""
    kw = {"capture_output": True, "text": True, "timeout": 8, "stdin": subprocess.DEVNULL}
    if cmd not in PROBES:
        return ""
    try:
        if cmd[0] == "ps":
            p = subprocess.run(["ps", *cmd[1:]], **kw)
        elif cmd[0] == "sysctl":
            p = subprocess.run(["sysctl", *cmd[1:]], **kw)
        else:
            p = subprocess.run(["vm_stat", *cmd[1:]], **kw)
    except (OSError, subprocess.SubprocessError):
        return ""
    return p.stdout or ""


def parse_meminfo(text: str) -> tuple[float | None, float | None, float | None]:
    """Parse /proc/meminfo text into (mem_used_pct, swap_used_mb, total_gb). Unreadable parts are None."""
    mi: dict[str, int] = {}
    for ln in text.splitlines():
        parts = ln.replace(":", " ").split()
        if len(parts) >= 2 and parts[1].isdigit():
            mi[parts[0]] = int(parts[1])
    total = mi.get("MemTotal")
    if not total:
        return None, None, None
    avail = mi.get("MemAvailable")
    used = 100.0 * (total - avail) / total if avail is not None else None
    swap = (mi["SwapTotal"] - mi.get("SwapFree", 0)) / 1024 if "SwapTotal" in mi else None
    return used, swap, total / 2**20


def parse_vm_stat(vm: str, memsize: str, swapusage: str) -> tuple[float | None, float | None, float | None]:
    """Parse macOS vm_stat, sysctl hw.memsize and vm.swapusage text into (mem_used_pct, swap_used_mb, total_gb)."""
    try:
        total = int(memsize.strip())
    except ValueError:
        return None, None, None
    page = 16384
    if "page size of" in vm:
        try:
            page = int(vm.split("page size of")[1].split()[0])
        except (ValueError, IndexError):
            pass
    pages: dict[str, int] = {}
    for ln in vm.splitlines()[1:]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            v = v.strip().rstrip(".")
            if v.isdigit():
                pages[k.strip()] = int(v)
    used = (pages.get("Pages active", 0) + pages.get("Pages wired down", 0)
            + pages.get("Pages occupied by compressor", 0)) * page
    swap = None
    if "used =" in swapusage:
        try:
            swap = float(swapusage.split("used =")[1].split("M")[0])
        except (ValueError, IndexError):
            swap = None
    return (100.0 * used / total if total else None), swap, total / 2**30


def memory() -> tuple[float | None, float | None, float | None]:
    """(mem_used_pct, swap_used_mb, total_gb) for this host. Never raises."""
    if sys.platform == "darwin":
        return parse_vm_stat(_run("vm_stat"), _run("sysctl", "-n", "hw.memsize"), _run("sysctl", "-n", "vm.swapusage"))
    try:
        return parse_meminfo(Path("/proc/meminfo").read_text())
    except OSError:
        return None, None, None


def cpu_pct(cores: int) -> float | None:
    """Busy CPU percent: summed per-process %cpu over cores, capped at 100 (a point sample). None if unreadable."""
    out = _run("ps", "-A", "-o", "%cpu=")
    vals = [float(x) for x in out.split() if x.replace(".", "", 1).isdigit()]
    return min(100.0, sum(vals) / cores) if vals else None


def probe() -> dict:
    """The metrics dict. Every field is independent; an unreadable one is None."""
    cores = os.cpu_count() or 1
    vol = "/System/Volumes/Data" if os.path.isdir("/System/Volumes/Data") else "/"
    disk_pct = disk_free = None
    try:
        du = shutil.disk_usage(vol)
        disk_pct, disk_free = round(100.0 * du.used / du.total, 1), round(du.free / 2**30, 1)
    except (OSError, ZeroDivisionError):
        pass
    mem_pct, swap_mb, total_gb = memory()
    try:
        load1 = os.getloadavg()[0]
    except (OSError, AttributeError):
        load1 = None
    cpu = cpu_pct(cores)
    return {
        "host": os.uname().nodename.split(".")[0],
        "cpu_pct": None if cpu is None else round(cpu, 1),
        "mem_pct": None if mem_pct is None else round(mem_pct, 1),
        "swap_mb": None if swap_mb is None else round(swap_mb),
        "mem_gb": None if total_gb is None else round(total_gb, 1),
        "disk_pct": disk_pct, "disk_free_gb": disk_free, "disk_vol": vol,
        "load1": None if load1 is None else round(load1, 2),
        "load_per_core": None if load1 is None else round(load1 / cores, 2),
        "cores": cores,
    }


def merge_limits(overrides: dict | None) -> dict:
    """DEFAULT_LIMITS with overrides applied. Each override must be [amber, red] numbers with amber <= red, else ValueError."""
    limits = {k: list(v) for k, v in DEFAULT_LIMITS.items()}
    for k, v in (overrides or {}).items():
        ok = isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)
        if not ok or v[0] > v[1]:
            raise ValueError(f"host_limits.{k} must be [amber, red] with amber <= red")
        limits[k] = list(v)
    return limits


def load_limits(path: Path = CONFIG) -> dict:
    """Limits from config/sweep.json "host_limits" merged over DEFAULT_LIMITS. A bad file raises ValueError."""
    data = json.loads(path.read_text()) if path.exists() else {}
    return merge_limits(data.get("host_limits"))


def grade(metrics: dict, limits: dict | None = None) -> dict:
    """Grade each limited metric green/amber/red; a missing or non-numeric value is "unknown".

    Returns {"level": worst, "metrics": {name: level}, "unknown": [names]}. level is "unknown" only
    when nothing could be graded; a green overall with unknown metrics is reported as "unknown" too,
    because a metric we could not read is not a pass.
    """
    limits = limits or DEFAULT_LIMITS
    per: dict[str, str] = {}
    for name, (amber, red) in limits.items():
        v = metrics.get(name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
            per[name] = "unknown"
        elif v >= red:
            per[name] = "red"
        elif v >= amber:
            per[name] = "amber"
        else:
            per[name] = "green"
    unknown = sorted(k for k, v in per.items() if v == "unknown")
    levels = set(per.values())
    level = "red" if "red" in levels else "amber" if "amber" in levels else "unknown" if unknown else "green"
    return {"level": level, "metrics": per, "unknown": unknown}


def main(argv: list[str] | None = None) -> int:
    """CLI entry. Called by: tests/test_sweep.py"""
    args = sys.argv[1:] if argv is None else argv
    m = probe()
    if "--grade" in args:
        try:
            m["grade"] = grade(m, load_limits())
        except (ValueError, OSError) as e:
            m["grade"] = {"level": "unknown", "metrics": {}, "unknown": [], "error": str(e)[:120]}
    print(json.dumps(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
