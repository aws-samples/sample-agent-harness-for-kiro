#!/usr/bin/env bash
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
# run-tests.sh: run pytest so it can never hang an agent session.
#
#   scripts/run-tests.sh tests/test_x.py tests/test_y.py   targeted, foreground, bounded
#   LOG=$(scripts/run-tests.sh --bg)                         full suite in the background; prints the log path
#   scripts/run-tests.sh --status "$LOG"                     exit 3 while running, else the result lines + exit code
#
# Every run: stdin closed, a wall-clock cap, a per-test timeout when pytest-timeout is installed,
# and --durations=15 so slow tests show up.
# Knobs: RUN_TESTS_BASETEMP (~/.cache/run-tests/run-PID), RUN_TESTS_PER_TEST (300 s), RUN_TESTS_WALL (1500 s), RUN_TESTS_LOG_DIR (tmp/test-logs).
# Called by: .kiro/skills/bounded-test-runs/SKILL.md, workflows/verification-gate.md
#
# ---
# type: code
# kind: script
# purpose: Run pytest with closed stdin, a wall-clock cap and a log so it cannot hang an agent session
# status: active
# date: 2026-12-20
# pii: none
# tags: [scope/scripts, topic/script]
# ---
set -uo pipefail

PER_TEST="${RUN_TESTS_PER_TEST:-300}"
WALL="${RUN_TESTS_WALL:-1500}"
LOG_DIR="${RUN_TESTS_LOG_DIR:-tmp/test-logs}"
PY="$(command -v python3)"

cap() {  # cap <seconds> <cmd...>: wall-clock limit with whatever the host has
  local s="$1"; shift
  if command -v timeout >/dev/null 2>&1; then timeout "$s" "$@"
  elif command -v gtimeout >/dev/null 2>&1; then gtimeout "$s" "$@"
  else perl -e 'alarm shift; exec @ARGV or exit 127' "$s" "$@"
  fi
}

pytest_args() {
  local a=(-q --durations=15 "--basetemp=${RUN_TESTS_BASETEMP:-$HOME/.cache/run-tests/run-$$}")  # on disk, not a small /tmp tmpfs
  if "$PY" -c "import pytest_timeout" >/dev/null 2>&1; then a+=("--timeout=$PER_TEST"); fi
  printf '%s\n' "${a[@]}"
}

case "${1:-}" in
  --status)
    log="${2:?usage: run-tests.sh --status <log>}"
    [ -f "$log" ] || { echo "run-tests: no such log: $log" >&2; exit 1; }
    if [ ! -f "$log.rc" ]; then echo "running: $log"; exit 3; fi
    tail -n 15 "$log"
    exit "$(cat "$log.rc")"
    ;;
  --bg)
    shift
    mkdir -p "$LOG_DIR"
    log="$LOG_DIR/run-$(date +%Y%m%d-%H%M%S)-$$.log"
    ARGS=()
    while IFS= read -r line; do ARGS+=("$line"); done < <(pytest_args)
    ( cap "$WALL" "$PY" -m pytest "${ARGS[@]}" "${@:-tests/}" </dev/null >"$log" 2>&1
      echo $? >"$log.rc" ) >/dev/null 2>&1 &
    echo "$log"
    ;;
  -h|--help)
    sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
    ;;
  *)
    ARGS=()
    while IFS= read -r line; do ARGS+=("$line"); done < <(pytest_args)
    cap "$WALL" "$PY" -m pytest "${ARGS[@]}" "${@:-tests/}" </dev/null
    rc=$?
    [ "$rc" -eq 124 ] || [ "$rc" -eq 142 ] && echo "run-tests: wall-clock cap ${WALL}s hit; name the slow test from --durations and fix it" >&2
    exit "$rc"
    ;;
esac
