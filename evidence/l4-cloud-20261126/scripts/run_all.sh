#!/bin/bash
# Complete R16 (three sizes) and R03 (six cases, two fresh-service phases).
# Stop only the service started by this invocation; preserve walk failures.
set -eo pipefail
here=$(cd "$(dirname "$0")" && pwd)
wtA=$1; wtB=$2; out=$3
[ -n "$out" ] || { echo "usage: run_all.sh <wtA> <wtB> <out>"; exit 2; }
run_fb=$(mktemp -d "${TMPDIR:?TMPDIR unset}/l4-cloud-20261126.XXXXXXXX")
active_wt=""; active_port=""; active_fb=""
stop_current() {
  if [ -n "$active_wt" ]; then
    if ! bash "$here/serve-wt.sh" --stop "$active_wt" "$active_port" "$active_fb"; then return 1; fi
    active_wt=""; active_port=""; active_fb=""
  fi
}
cleanup() {
  status=$?
  trap - EXIT
  if ! stop_current; then status=1; fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir -p "$out/r16/screens" "$out/r03/screens"
probe() {
  bash "$here/serve-wt.sh" "$1" "$2" "$3" | tail -1 > "$4"
  active_wt=$1; active_port=$2; active_fb=$3
  grep -q '"fresh": true' "$4" || { echo "probe not fresh: $4"; cat "$4"; exit 1; }
}
rc=0
probe "$wtA" 18881 "$run_fb/r16" "$out/r16/runtime-probe.json"
WT="$wtA" bash "$here/run_one.sh" walk_r16_height.js 18881 "$out/r16" > /dev/null || { echo "walk_r16_height FAILED"; rc=1; }
(cd "$wtA" && python3 geometry-web/runtime_version.py --probe 18881) > "$out/r16/runtime-probe.after.json"
stop_current
items="corner-max-min corner-min-max corner-max-max along-u size-2500x3000 recipes"
for ph in 1 2; do
  for it in $items; do
    probe "$wtB" 18871 "$run_fb/r03-$it-p$ph" "$out/r03/runtime-probe.$it.phase$ph.json"
    PHASE=$ph ITEM=$it LOG_NAME="walk_r03b.$it.phase$ph.log" bash "$here/run_one.sh" walk_r03b.js 18871 "$out/r03" > /dev/null || { echo "walk_r03b $it phase$ph FAILED"; rc=1; }
    stop_current
  done
done
python3 -I "$here/oracle_compare_r03b.py" "$wtB" "$out/r03" > "$out/r03/oracle-compare.log" 2>&1 || { echo "oracle compare FAILED"; rc=1; }
for wt in "$wtA" "$wtB"; do (cd "$wt" && echo "$wt" && git rev-parse HEAD && git status --short | wc -l); done > "$out/worktree-state.txt"
echo "run_all rc=$rc"
exit "$rc"
