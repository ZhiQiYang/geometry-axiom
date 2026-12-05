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
fixture_commit=4041ccc0acd9faa7098c3592dea526204c8edc15
raw=https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom
export FIXTURE="$TMPDIR/flow-B-$WIDTH.gcanvas"
curl --fail --location --retry 3 "$raw/$fixture_commit/evidence/stage1-main-20261202/main-16f64b65/flow-B-$WIDTH.gcanvas" -o "$FIXTURE"
case "$WIDTH" in
  1400) expected=51a270028abed81b36e6fd4f623579886e5ff01f ;;
  390) expected=dc17bc63a8bd221762be9cb69f937ff8baac827d ;;
  *) exit 2 ;;
esac
test "$(git hash-object "$FIXTURE")" = "$expected"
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
baseout="$OUT"
for sample in flow-B flow-A; do
  export OUT="$baseout/$sample"
  mkdir -p "$OUT"
  if [[ "$sample" == flow-A ]]; then
    export GROUP=h3-empty FIXTURE="$TMPDIR/flow-A-$WIDTH.gcanvas"
    curl --fail --location --retry 3 "$raw/$fixture_commit/evidence/stage1-main-20261202/main-16f64b65/flow-A-$WIDTH.gcanvas" -o "$FIXTURE"
    if [[ "$WIDTH" == 390 ]]; then empty_oid=728b8f85f4f82a11f6e7c63f8d9339f3ef31b066; else empty_oid=99a041b9b6b598cd62a0107b3a7ba4f2a6510ae0; fi
    test "$(git hash-object "$FIXTURE")" = "$empty_oid"
  fi
  set +e
  node witness/run.cjs | tee "$OUT/browser.log"
  status=${PIPESTATUS[0]}
  set -e
  echo "$status" > "$OUT/exit.txt"
done
OUT="$baseout" python3 - <<'PY'
import json,os
from pathlib import Path
out=Path(os.environ['OUT'])
for sample in ['flow-B','flow-A']:
    r=json.loads((out/sample/'result.json').read_bytes())
    assert r['sha']==os.environ['TESTED_SHA'] and r['width']==int(os.environ['WIDTH'])
    assert not r['errors'] and len(r['checks'])==(7 if sample=='flow-B' else 3),r
    failed=[c['name'] for c in r['checks'] if not c['pass']]
    expected=['V533_09_DIRECT_SCOPE_DERIVED_LINK_REACHES_15'] if sample=='flow-B' and os.environ['MODE']!='after' else []
    assert failed==expected and int((out/sample/'exit.txt').read_text())==int(bool(expected)),(sample,failed,expected)
PY
