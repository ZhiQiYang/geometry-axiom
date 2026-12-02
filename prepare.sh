set -euo pipefail
ulimit -s 16384
echo "V1_OUT=$RUNNER_TEMP/observations" >> "$GITHUB_ENV"
mkdir -p "$RUNNER_TEMP/observations"
test "$(git -C product rev-parse HEAD)" = "$PRODUCT"
if [[ "$MODE" == main ]]; then test "$(git ls-remote https://github.com/$GITHUB_REPOSITORY.git refs/heads/main | cut -f1)" = "$PRODUCT"; fi
(cd product && python3 -B tests/binaries.py build bridge model-base) | tee "$RUNNER_TEMP/observations/build.log"
npm install --prefix "$RUNNER_TEMP/pw" --ignore-scripts --no-audit --no-fund --save-exact playwright@1.57.0
src="$RUNNER_TEMP/observations/source.txt"
printf 'product=%s\ntree=%s\ndriver=%s\nrun=%s\nattempt=%s\nmode=%s\n' "$PRODUCT" "$(git -C product rev-parse 'HEAD^{tree}')" "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$MODE" > "$src"
(cd product && sha256sum geometry-web/app.js geometry-web/canvas_sections/P5091.js tests/diagnostics/v1_browser_flow.cjs /tmp/geometry-tests/bridge /tmp/geometry-tests/model-base) >> "$src"
google-chrome --version >> "$src"
sha256sum diag/*.scene >> "$src"

