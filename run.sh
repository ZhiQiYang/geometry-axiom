#!/usr/bin/env bash
set -euo pipefail
test "$(id -u)" -ne 0
ulimit -s 16384
export OUT="$PWD/output" APP_URL=http://127.0.0.1:18839/ CHROME=/usr/bin/google-chrome
export GEOMETRY_TEST_URL="$APP_URL" GEOMETRY_CHROME="$CHROME" GEOMETRY_CHROME_FLAGS=--no-sandbox
export GEOMETRY_FEEDBACK_DIR=/tmp/geometry-integration-feedback GEOMETRY_UIUX_SCREENSHOT_DIR="$OUT/screens"
export GEOMETRY_REPAIR_SCREENSHOT_DIR="$OUT/fatal" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$OUT" "$GEOMETRY_FEEDBACK_DIR" "$RUNNER_TEMP/geometry-tests" /tmp/geometry-tests
carrier="$PWD/carrier"
cd product
test "$(git rev-parse HEAD)" = "$SHA"
git ls-tree "$SHA" -- geometry-web/uiux_review_test.js geometry-web/grid-system-workspace.js > "$OUT/inputs.txt"
printf '%s\n' "$SAMPLE $SHA" >> "$OUT/inputs.txt"
if [[ "$SAMPLE" == withdraw-d14 ]]; then
  file=geometry-web/grid-system-workspace.js
  test "$(git hash-object "$file")" = 7f0f865d7efae370688c655da527d8f9d264a15b
  curl --fail --retry 3 -L "https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom/16f64b652bf9100c8db1d563dbba5b1c7f42a459/$file" -o "$file"
  test "$(git hash-object "$file")" = c4532321895cd0344a5b3d59668ea5d17c9a8b96
  git diff -- "$file" > "$OUT/withdrawal.patch"
  test "$(git diff --name-only)" = "$file"
fi
npm run build > "$OUT/build.log" 2>&1
python3 -Bu geometry-web/start_local.py --port 18839 > "$OUT/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..30}; do
  if python3 -B geometry-web/runtime_version.py --probe 18839 > "$OUT/runtime.json"; then break; fi
  kill -0 "$server"
  sleep 1
done
python3 -c 'import os,json; assert json.load(open(os.environ["OUT"]+"/runtime.json"))["fresh"]'
if [[ "$SAMPLE" == fixed-shard ]]; then
  export GEOMETRY_BROWSER_SUITE=canvas GEOMETRY_CANVAS_SHARD=2
  EXPECTED_EXECUTION_SHA="$SHA" PR_HEAD_SHA="$SHA" python3 -B .github/scripts/canvas_evidence.py run --shard 2/2 --out "$OUT/canvas-shard-2"
  exit
fi
rc=0
GEOMETRY_CDP_PORT=9337 GEOMETRY_UIUX_FIX_ONLY=1 node geometry-web/cdp_test.js > "$OUT/original-p73.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$OUT/original-p73.exit"
tail -c 5000 "$OUT/original-p73.log"
export WITNESS_LIB="$RUNNER_TEMP/lib.cjs"
curl --fail --retry 3 -L 'https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom/16f64b652bf9100c8db1d563dbba5b1c7f42a459/evidence/e2e-flow-20261128/scripts/lib.js' -o "$WITNESS_LIB"
test "$(git hash-object "$WITNESS_LIB")" = 92e6fc20a49a3af86db90b2fde4852341f13be9f
npm install --prefix "$RUNNER_TEMP/p73-node" --no-audit --no-fund --ignore-scripts playwright@1.55.0
export NODE_PATH="$RUNNER_TEMP/p73-node/node_modules"
node "$carrier/raw.cjs"
case "$SAMPLE" in
  main|fixed) test "$rc" -eq 0; grep -q '網格首屏主動作可見，專案保存保留原始來源草稿 @390 ✓' "$OUT/original-p73.log" ;;
  member|candidate) test "$rc" -eq 1; grep -q 'P73 assertion failed: 網格首屏主動作可見，專案保存保留原始來源草稿 @1382' "$OUT/original-p73.log" ;;
  withdraw-d14) test "$rc" -eq 1; grep -E 'P73 assertion failed: 網格首屏主動作可見，專案保存保留原始來源草稿 @1382.*"draftsUnchanged":false' "$OUT/original-p73.log" ;;
esac
