#!/usr/bin/env bash
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
# remote_tmux.sh - run long jobs in detached tmux sessions on the machine that owns the tmux.
#
# Usage:
#   scripts/remote_tmux.sh ls
#   scripts/remote_tmux.sh peek <name> [lines]      # last lines of the job log (default 40)
#   scripts/remote_tmux.sh job <name> <cmd...>      # start detached session job-<name>
#   scripts/remote_tmux.sh status <name>            # running | done EXIT=<n> | failed (no exit code) | missing
#   scripts/remote_tmux.sh stop <name>
# Logs: $REMOTE_JOB_DIR (default $HOME/.agent-jobs)/<name>.log; the job's exit code is
# written to <name>.exit (status trusts only that file; the log also gets a trailing "EXIT=<n>" line for humans). No ssh here: run it where the tmux lives.
# Stdlib only (bash + tmux).
# Called by: docs (orchestration section), tests/test_orchestration.py
#
# ---
# type: code
# kind: script
# purpose: Run long jobs in detached tmux sessions on the machine that owns the tmux and read their status
# status: active
# date: 2026-12-20
# pii: none
# tags: [scope/scripts, topic/script]
# ---
set -euo pipefail

JOB_DIR="${REMOTE_JOB_DIR:-$HOME/.agent-jobs}"

die() { printf 'remote_tmux: %s\n' "$*" >&2; exit 2; }

valid_name() {
  [[ "${1:-}" =~ ^[A-Za-z0-9._-]{1,48}$ ]] || die "invalid name: '${1:-}'"
}

log_of() { printf '%s/%s.log' "$JOB_DIR" "$1"; }
exit_of() { printf '%s/%s.exit' "$JOB_DIR" "$1"; }
has_session() { tmux has-session -t "=job-$1" 2>/dev/null; }

cmd="${1:-}"
[[ -n "$cmd" ]] || die "usage: remote_tmux.sh ls|peek|job|status|stop ..."
shift

case "$cmd" in
  ls)
    tmux list-sessions -F '#{session_name}' 2>/dev/null | grep '^job-' || true
    ;;
  peek)
    valid_name "${1:-}"
    lines="${2:-40}"
    [[ "$lines" =~ ^[0-9]{1,5}$ ]] || die "invalid line count: '$lines'"
    f="$(log_of "$1")"
    [[ -f "$f" ]] || die "no log for $1"
    tail -n "$lines" -- "$f"
    ;;
  job)
    valid_name "${1:-}"
    name="$1"; shift
    [[ $# -ge 1 ]] || die "job needs a command"
    has_session "$name" && die "job $name is already running"
    mkdir -p -- "$JOB_DIR"
    f="$(log_of "$name")"
    : > "$f"
    ef="$(exit_of "$name")"
    rm -f -- "$ef"
    # Build one quoted command string; the inner shell runs it, tees output, appends the exit code.
    quoted=""
    for a in "$@"; do quoted+="$(printf '%q ' "$a")"; done
    inner="set +e; { ${quoted}; } 2>&1 | tee -a $(printf '%q' "$f"); rc=\${PIPESTATUS[0]}; echo \$rc > $(printf '%q' "$ef").tmp && mv $(printf '%q' "$ef").tmp $(printf '%q' "$ef"); echo EXIT=\$rc >> $(printf '%q' "$f")"
    tmux new-session -d -s "job-$name" bash -c "$inner"
    printf 'started job-%s, log %s\n' "$name" "$f"
    ;;
  status)
    valid_name "${1:-}"
    f="$(log_of "$1")"
    if has_session "$1"; then
      echo running
    elif [[ -f "$(exit_of "$1")" ]] && code="$(head -n 1 -- "$(exit_of "$1")")" && [[ "$code" =~ ^[0-9]+$ ]]; then
      echo "done EXIT=$code"
    elif [[ -f "$f" ]]; then
      echo "failed (no exit code)"
    else
      echo missing
    fi
    ;;
  stop)
    valid_name "${1:-}"
    if has_session "$1"; then
      tmux kill-session -t "=job-$1"
      echo "stopped job-$1"
    else
      echo "not running: $1"
    fi
    ;;
  *) die "unknown subcommand: $cmd" ;;
esac
