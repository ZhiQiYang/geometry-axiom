#!/usr/bin/env bash
set -euo pipefail
export LANG=C.UTF-8 LC_ALL=C.UTF-8
ulimit -s 16384
export OUT="$PWD/out" TESTED_ROOT="$PWD/product" TMPDIR="$RUNNER_TEMP/line4"
export APP_URL=http://127.0.0.1:18881/ CHROME="$(command -v google-chrome)"
mkdir -p "$OUT" "$TMPDIR/feedback"
test "$(git -C "$TESTED_ROOT" rev-parse HEAD)" = "$TESTED_SHA"
test "$(id -u)" != 0
runner_sha="$(git -C witness rev-parse HEAD)"
printf '%s\n' "product=$TESTED_SHA" "runner=$runner_sha" "mode=$MODE" "width=$WIDTH" "group=$GROUP" > "$OUT/source.txt"
raw=https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom
export FIXTURE="$TESTED_ROOT/tests/fixtures/legacy-two-axis-stagger-direct.scene"
test "$(git hash-object "$FIXTURE")" = 3ed8acc2b324716c1ef9fc403e7cd69a7310382e
export WITNESS_LIB="$TMPDIR/lib.cjs"
curl --fail --location --retry 3 "$raw/16f64b652bf9100c8db1d563dbba5b1c7f42a459/evidence/e2e-flow-20261128/scripts/lib.js" -o "$WITNESS_LIB"
test "$(git hash-object "$WITNESS_LIB")" = 92e6fc20a49a3af86db90b2fde4852341f13be9f
sha256sum "$FIXTURE" "$WITNESS_LIB" >> "$OUT/source.txt"
node -v >> "$OUT/source.txt"
"$CHROME" --version >> "$OUT/source.txt"
npm install --prefix "$RUNNER_TEMP/witness-node" --no-audit --no-fund --ignore-scripts playwright@1.55.0
export NODE_PATH="$RUNNER_TEMP/witness-node/node_modules"
if ! fc-list :lang=zh | grep . >/dev/null; then
  sudo apt-get update -qq
  sudo apt-get install -y fonts-noto-cjk
fi
export GEOMETRY_FEEDBACK_DIR="$TMPDIR/feedback"
(cd "$TESTED_ROOT" && python3 -B geometry-web/start_local.py --build-only) > "$OUT/build.log" 2>&1 || { tail -40 "$OUT/build.log"; exit 2; }
(cd "$TESTED_ROOT" && exec python3 -Bu geometry-web/start_local.py --port 18881) > "$OUT/server.log" 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true' EXIT
for attempt in {1..120}; do
  if curl --fail --silent "${APP_URL}runtime" > "$OUT/runtime.json"; then break; fi
  kill -0 "$server_pid"
  sleep 1
done
(cd "$TESTED_ROOT" && python3 -B geometry-web/runtime_version.py --probe 18881) > "$OUT/probe.txt"
set +e
node witness/legacy.cjs | tee "$OUT/browser.log"
status=${PIPESTATUS[0]}
set -e
echo "$status" > "$OUT/exit.txt"
python3 - <<'PY'
from pathlib import Path
import json,os
p=Path(os.environ['OUT']);r=json.loads((p/'result.json').read_bytes())
assert (r['sha'],r['width'])==(os.environ['TESTED_SHA'],int(os.environ['WIDTH']))
fail=[c['name'] for c in r['checks'] if not c['pass']]
expected=['R18_LEGACY_EDIT_HUMAN_CODE_AND_REPAIR'] if r['mode']=='before' else []
assert not r['errors'] and len(r['checks'])==8 and fail==expected and int((p/'exit.txt').read_text())==int(bool(expected)),(r['errors'],fail,expected)
PY
