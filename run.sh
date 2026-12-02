set -euo pipefail
ulimit -s 16384
export V1_ROOT="$GITHUB_WORKSPACE/product" V1_SERVER_ROOT="$GITHUB_WORKSPACE/product"
export V1_BRIDGE=/tmp/geometry-tests/bridge GEOMETRY_MODEL_BASE=/tmp/geometry-tests/model-base
export V1_CHROMIUM="$(command -v google-chrome)" V1_PLAYWRIGHT_MODULE="$RUNNER_TEMP/pw/node_modules/playwright"
export V1_URL="http://127.0.0.1:18839/" GEOMETRY_FEEDBACK_DIR="$RUNNER_TEMP/observations/feedback"
if [[ "$ROLE" == original-P5091 ]]; then
  node -r "$GITHUB_WORKSPACE/diag/observe_h1.cjs" "$V1_ROOT/tests/diagnostics/v1_browser_flow.cjs" 2>&1 | tee "$V1_OUT/browser.log"
else
  export GEOMETRY_BRIDGE_EXECUTABLE="$V1_BRIDGE" GEOMETRY_TEST_BRIDGE="$V1_BRIDGE" GEOMETRY_BRIDGE="$V1_BRIDGE"
  python3 -B -u "$V1_ROOT/geometry-web/serve.py" 18839 >"$V1_OUT/server.log" 2>&1 &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  for i in {1..30}; do if curl -fsS "${V1_URL}runtime" >"$V1_OUT/runtime.json"; then break; fi; sleep 1; done
  test -s "$V1_OUT/runtime.json"
  node "$GITHUB_WORKSPACE/diag/walk.cjs" 2>&1 | tee "$V1_OUT/browser.log"
fi
test -z "$(git -C product status --porcelain --untracked-files=no)"

