#!/bin/bash
# usage（非 root，TMPDIR 已設）: run_flow.sh <main 工作樹> <port> <輸出目錄> [寬度…]
# 每個寬度：重啟私人測試服務（新程序／新 session）→ probe（須 fresh:true）→ PHASE A（第 1～5 步、另存）
#          → 再重啟服務 → probe → PHASE B（新瀏覽器冷開、第 6～9 步、另存）→ PHASE C（新瀏覽器再冷開核對）。
# 任一核對 FAIL（＝缺口）或任一階段失敗，最後以非 0 結束；其餘階段照跑。
set -eo pipefail
here=$(cd "$(dirname "$0")" && pwd)
wt=$1; port=$2; out=$3; shift 3
widths=${*:-"1400 390"}
mkdir -p "$out/screens"
export FLOW_PDF="$wt/geometry-web/docs/fixtures/issue54-public-rooms.pdf"
cp "$FLOW_PDF" "$out/"
rc=0
probe() { # $1 = 檔名
  bash "$here/serve-wt.sh" "$wt" "$port" "$TMPDIR/fb-$1" | tail -1 > "$out/$1"
  grep -q '"fresh": true' "$out/$1" || { echo "probe not fresh: $1"; cat "$out/$1"; exit 1; }
}
for w in $widths; do
  if [ "$w" = 390 ]; then h=844; else h=900; fi
  probe "runtime-probe.A-$w.json"
  PHASE=A VW=$w VH=$h bash "$here/run_one.sh" walk_flow.js "$port" "$out" | grep -E '^(STEP|PASS|FAIL|RESULT|FATAL)' > "$out/walk_flow.A-$w.log" || rc=1
  mv -f "$out/walk_flow.log" "$out/walk_flow.A-$w.full.log" 2>/dev/null || true
  probe "runtime-probe.B-$w.json"
  PHASE=B VW=$w VH=$h bash "$here/run_one.sh" walk_flow.js "$port" "$out" | grep -E '^(STEP|PASS|FAIL|RESULT|FATAL)' > "$out/walk_flow.B-$w.log" || rc=1
  mv -f "$out/walk_flow.log" "$out/walk_flow.B-$w.full.log" 2>/dev/null || true
  PHASE=C VW=$w VH=$h bash "$here/run_one.sh" walk_flow.js "$port" "$out" | grep -E '^(STEP|PASS|FAIL|RESULT|FATAL)' > "$out/walk_flow.C-$w.log" || rc=1
  mv -f "$out/walk_flow.log" "$out/walk_flow.C-$w.full.log" 2>/dev/null || true
  (cd "$wt" && python3 geometry-web/runtime_version.py --probe "$port") > "$out/runtime-probe.after-$w.json"
done
(cd "$wt" && git rev-parse HEAD && git status --short | wc -l) > "$out/worktree-state.txt"
exit $rc
