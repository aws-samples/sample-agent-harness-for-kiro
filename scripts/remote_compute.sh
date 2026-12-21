#!/usr/bin/env bash
# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
# remote_compute.sh - host side of utils/remote_compute.py: start a detached job and run it.
#
#   remote_compute.sh start JOB_DIR SOCKET NAME CWD   start tmux session job-NAME running the argv saved in
#                                                     JOB_DIR/NAME.argv (NUL-delimited, written by the control side)
#   remote_compute.sh _run  JOB_DIR NAME CWD          internal: run the saved argv, tee the log, record the exit code
# SOCKET is a private tmux socket path, or - for the default server.
# Exit: 0 ok, 2 invalid argument, 4 a job with that name is already running.
# The argv never passes through a shell string: it is read back from the file and run as positional
# parameters of `bash -c '"$@"'`. The log gets a final EXIT=<n> line and JOB_DIR/NAME.exit holds the code;
# a job that was killed leaves neither.
# Runs unprivileged, opens no ports. Bash 3.2 compatible. Stdlib only (bash + tmux).
# Called by: utils/remote_compute.py (job), tests/test_remote_compute.py
#
# ---
# type: code
# kind: script
# purpose: Host-side detached job runner that records output and the exit code
# status: active
# pii: none
# tags: [scope/scripts, topic/remote]
# ---
set -euo pipefail

die() { printf 'remote_compute.sh: %s\n' "$*" >&2; exit 2; }
ok_name() { [[ "${1:-}" =~ ^[A-Za-z0-9._-]{1,48}$ ]] || die "invalid name: '${1:-}'"; }
ok_path() { [[ "${1:-}" =~ ^/[A-Za-z0-9_./@+-]*$ ]] && [[ "$1" != *..* ]] || die "invalid path: '${1:-}'"; }

self="${BASH_SOURCE[0]}"
cmd="${1:-}"; [[ -n "$cmd" ]] || die "usage: start|_run ..."
shift

case "$cmd" in
  start)
    [[ $# -eq 4 ]] || die "start needs JOB_DIR SOCKET NAME CWD"
    jobdir="$1"; sock="$2"; name="$3"; cwd="$4"
    ok_path "$jobdir"; ok_name "$name"; ok_path "$cwd"
    [[ "$sock" == "-" ]] || ok_path "$sock"
    tm() { if [[ "$sock" == "-" ]]; then tmux "$@"; else tmux -S "$sock" "$@"; fi; }
    if tm has-session -t "=job-$name" 2>/dev/null; then
      printf 'job %s is already running\n' "$name" >&2
      exit 4
    fi
    [[ -f "$jobdir/$name.argv" ]] || die "no saved argv for $name"
    rm -f -- "$jobdir/$name.exit"
    : > "$jobdir/$name.log"
    tm new-session -d -s "job-$name" "$(printf '%q ' bash "$self" _run "$jobdir" "$name" "$cwd")"
    printf 'started job-%s\n' "$name"
    ;;
  _run)
    [[ $# -eq 3 ]] || die "_run needs JOB_DIR NAME CWD"
    jobdir="$1"; name="$2"; cwd="$3"
    ok_path "$jobdir"; ok_name "$name"; ok_path "$cwd"
    args=()
    while IFS= read -r -d '' a; do args+=("$a"); done < "$jobdir/$name.argv"
    log="$jobdir/$name.log"
    set +e
    if cd -- "$cwd"; then
      bash -c '"$@"' _ "${args[@]}" 2>&1 | tee -a "$log"
      rc=${PIPESTATUS[0]}
    else
      echo "cannot enter $cwd" | tee -a "$log"
      rc=126
    fi
    echo "EXIT=$rc" >> "$log"
    echo "$rc" > "$jobdir/$name.exit.tmp" && mv -- "$jobdir/$name.exit.tmp" "$jobdir/$name.exit"
    ;;
  *) die "unknown command: $cmd" ;;
esac
