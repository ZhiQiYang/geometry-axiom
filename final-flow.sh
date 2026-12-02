#!/usr/bin/env bash
# 由兩寬 workflow 準備非 root Chrome、Node 24、Playwright 和私人服務。
set -euo pipefail
test "$(id -u)" != 0
test "$(git -C "$TESTED_ROOT" rev-parse HEAD)" = "$TESTED_SHA"
work="$TMPDIR/line4-flow"; mkdir -p "$work" "$OUT/screens"
export FLOW_PDF="$TESTED_ROOT/geometry-web/docs/fixtures/issue54-public-rooms.pdf"
cp "$FLOW_PDF" "$OUT/"
export VW="$WIDTH"
case "$WIDTH" in 390) export VH=844 ;; 1400) export VH=900 ;; *) exit 2 ;; esac
dir="$work/evidence/stage1-main-20261202/scripts"
libdir="$work/evidence/e2e-flow-20261128/scripts"
mkdir -p "$dir" "$libdir"
cp "$WITNESS_LIB" "$libdir/lib.js"
raw=https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom
stage=evidence/stage1-main-20261202/scripts
upstream=4041ccc0acd9faa7098c3592dea526204c8edc15
expected="$(git -C "$TESTED_ROOT" ls-tree "$TESTED_SHA" -- "$stage/walk_flow.js" | awk '{print $3}')"
if [[ -n "$expected" ]]; then upstream="$TESTED_SHA"; else expected=fe58bfe0b440d974d62c9e0686f1d2dbde40691d; fi
curl --fail --retry 3 --location "$raw/$upstream/$stage/walk_flow.js" -o "$OUT/original-walk.js"
test "$(git hash-object "$OUT/original-walk.js")" = "$expected"
printf '%s\n' "walk_source=$upstream" "walk_blob=$expected" >> "$OUT/source.txt"
python3 witness/final-flow.py "$OUT/original-walk.js" "$dir/walk_flow.js"
cp "$dir/walk_flow.js" "$OUT/adapted-walk.js"
sha256sum "$FLOW_PDF" "$OUT/original-walk.js" "$OUT/adapted-walk.js" >> "$OUT/source.txt"
# A 由 run.sh 的新私人服務開始；B 另起空的服務並走冷開，C 再開新瀏覽器。
cp "$OUT/probe.txt" "$OUT/runtime-probe.A-$WIDTH.json"
fresh() { python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["fresh"] is True' "$1"; }
fresh "$OUT/runtime-probe.A-$WIDTH.json"
rc=0
for phase in A B C; do
  if [[ "$phase" == B ]]; then
    mkdir -p "$TMPDIR/feedback-B"
    (cd "$TESTED_ROOT" && export GEOMETRY_FEEDBACK_DIR="$TMPDIR/feedback-B" && exec python3 -Bu geometry-web/start_local.py --port 18882) > "$OUT/server-B.log" 2>&1 &
    pid=$!
    trap 'kill "$pid" || true' EXIT
    export APP_URL=http://localhost:18882/
    for attempt in {1..120}; do
      if curl --fail --silent "${APP_URL}runtime" >/dev/null; then break; fi
      kill -0 "$pid"
      sleep 1
    done
    (cd "$TESTED_ROOT" && python3 -B geometry-web/runtime_version.py --probe 18882) > "$OUT/runtime-probe.B-$WIDTH.json"
    fresh "$OUT/runtime-probe.B-$WIDTH.json"
  fi
  PHASE="$phase" node "$dir/walk_flow.js" > "$OUT/walk_flow.$phase-$WIDTH.log" 2>&1 || rc=1
  tail -5 "$OUT/walk_flow.$phase-$WIDTH.log"
done
(cd "$TESTED_ROOT" && python3 -B geometry-web/runtime_version.py --probe 18882) > "$OUT/runtime-probe.after-$WIDTH.json"
fresh "$OUT/runtime-probe.after-$WIDTH.json"
exit "$rc"
