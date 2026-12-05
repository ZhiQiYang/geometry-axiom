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
case "$GROUP" in
  rehearse-h3|rehearse-h4|withdraw-h3|withdraw-h4)
    pkg="${GROUP##*-}"
    python3 witness/candidate.py "$pkg" | tee "$OUT/candidate.log"
    if [[ "$GROUP" == withdraw-* ]]; then
      python3 witness/negative.py "$pkg"
      export WITHDRAWN_PACKAGE="$pkg"
    fi
    export TESTED_SHA="$(git -C "$TESTED_ROOT" rev-parse HEAD)"
    printf '%s\n' "private_candidate=$TESTED_SHA" >> "$OUT/source.txt"
    if [[ "$pkg" == h3 ]]; then export GROUP=space12; else export GROUP=space11; fi ;;
esac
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
case "$GROUP" in
  bom|space|space11|space12)
    if [[ -z "${WITHDRAWN_PACKAGE:-}" ]]; then
      node witness/run.cjs | tee "$OUT/browser.log"
      if [[ "$GROUP" == bom && "$MODE" == after ]]; then
        python3 witness/compare-csv.py | tee "$OUT/csv-validation.json"
      fi
    else
      rc=0
      node witness/run.cjs > "$OUT/browser.log" 2>&1 || rc=$?
      test "$rc" -eq 1
      python3 -c 'import json,os; from pathlib import Path; r=json.loads((Path(os.environ["OUT"])/"result.json").read_bytes()); failed=[c["name"] for c in r["checks"] if not c["pass"]]; expected="V533_12_DERIVED_TIMBER_CANDIDATES" if os.environ["WITHDRAWN_PACKAGE"]=="h3" else "V533_11_SAVED_CEILING_ENTRY"; assert not r["errors"] and failed==[expected],(r["errors"],failed); print("已確認單一具名失敗",expected)'
    fi ;;
  issues) bash witness/issues.sh | tee "$OUT/browser.log" ;;
  r18) bash witness/r18.sh | tee "$OUT/browser.log" ;;
  r18-narrow) R18_NARROW_ONLY=1 node witness/r18-ui.cjs | tee "$OUT/browser.log" ;;
  issue-d04) ISSUES_ONLY=D04 bash witness/issues.sh | tee "$OUT/browser.log" ;;
  issue-d04-d12) ISSUES_ONLY=D04,D12 bash witness/issues.sh | tee "$OUT/browser.log" ;;
  issue-existing|r22-only)
    oracle_path=evidence/r22-history-hint-20261121/history-oracle.cjs
    export R22_ORACLE="$TMPDIR/history-oracle.cjs"
    curl --fail --location --retry 3 "$raw/$TESTED_SHA/$oracle_path" -o "$R22_ORACLE"
    test "$(git hash-object "$R22_ORACLE")" = "$(git -C "$TESTED_ROOT" ls-tree "$TESTED_SHA" -- "$oracle_path" | awk '{print $3}')"
    sha256sum "$R22_ORACLE" >> "$OUT/source.txt"
    if [[ "$GROUP" == r22-only ]]; then export R22_ONLY=1; fi
    bash witness/18-8-existing.sh | tee "$OUT/browser.log" ;;
  author|author-d04)
    bin_dir="$(cd "$TESTED_ROOT/geometry-web" && python3 -B -c 'import start_local; print(start_local.binary_directory())')"
    export GEOMETRY_BRIDGE="$bin_dir/bridge" GEOMETRY_MODEL_BASE="$bin_dir/model-base"
    test -x "$GEOMETRY_BRIDGE" && test -x "$GEOMETRY_MODEL_BASE"
    if [[ "$GROUP" == author-d04 ]]; then export AUTHOR_ONLY=D04; fi
    bash witness/18-8-diagnostics.sh | tee "$OUT/browser.log" ;;
  space11-s4) bash witness/space11-s4.sh | tee "$OUT/browser.log" ;;
  space11-seam)
    rc=0
    node witness/run.cjs > "$OUT/browser.log" 2>&1 || rc=$?
    tail -15 "$OUT/browser.log"
    python3 - "$rc" <<'PY'
import json,os,sys
from pathlib import Path
r=json.loads(Path(os.environ["OUT"],"result.json").read_bytes())
checks={c["name"]:c["pass"] for c in r["checks"]}
assert not r["errors"] and checks["V533_11_SELECT_ZERO_WRITE"],r
assert len(checks)==8 and checks['SPACE11_UI_B183_MATERIAL_RETURNS_TO_SAME_COPIED_FACE']
bad=[k for k,v in checks.items() if not v]
if os.environ['MODE']=='before':
    assert sys.argv[1]=='1' and bad==['SPACE11_UI_RETURN_REAUTHENTICATES_AND_PRESERVES_COPY_SOURCE'],checks
else:
    assert sys.argv[1]=='0' and not bad,checks
PY
    ;;
  full-main|form-main) bash witness/form-main.sh | tee "$OUT/browser.log" ;;
  *) exit 2 ;;
esac
