#!/bin/bash
# usage: serve-wt.sh [--stop] <worktree> <port> <private feedback directory>
# Reuse PR #459's pidfd/boot/start-time/worktree/session ownership checks.
set -eo pipefail
here=$(cd "$(dirname "$0")" && pwd)
owner="$here/../../diag-derived-host-20261126/scripts/owned_server.py"
[ -f "$owner" ] || { echo "PR #459 owned_server.py prerequisite missing"; exit 1; }
if [ "${1:-}" = "--stop" ]; then
  shift
  exec python3 "$owner" --stop "$@"
fi
[ "$#" = 3 ] || { echo "usage: serve-wt.sh [--stop] <worktree> <port> <feedback>"; exit 2; }
ulimit -s 16384
export LANG=C.UTF-8 LC_ALL=C.UTF-8
node -v | grep -q '^v24\.' || { echo "node 24 required"; exit 1; }
# The owner helper refuses an occupied port before building. It never pkills.
exec python3 "$owner" "$@"
