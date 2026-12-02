#!/usr/bin/env bash
set -euo pipefail
export GEOMETRY_TEST_URL="$APP_URL" GEOMETRY_CDP_URL=http://127.0.0.1:19218
original="$TESTED_ROOT/tests/diagnostics/b188/stagger-refusal-browser.cjs"
test "$(git hash-object "$original")" = b650b607b0c3c1cc2680556505329437cd9c86fa
sha256sum "$original" >> "$OUT/source.txt"
"$CHROME" --headless=new --no-sandbox --disable-dev-shm-usage --no-first-run --disable-gpu \
  --user-data-dir="$TMPDIR/r18-cloud-profile" --remote-debugging-port=19218 about:blank > "$TMPDIR/r18-chrome.log" 2>&1 &
chrome_pid=$!
trap 'kill "$chrome_pid" 2>/dev/null || true' EXIT
for attempt in {1..60}; do
  if curl --silent --fail "$GEOMETRY_CDP_URL/json/version" > "$OUT/r18-browser-version.json"; then break; fi
  kill -0 "$chrome_pid"
  sleep 1
done
author_rc=0
node "$original" > "$OUT/r18-author.log" 2>&1 || author_rc=$?
cat "$OUT/r18-author.log"
ui_rc=0
node witness/r18-ui.cjs > "$OUT/r18-supplement.log" 2>&1 || ui_rc=$?
cat "$OUT/r18-supplement.log"
printf '%s\n' "author_exit=$author_rc" "supplement_exit=$ui_rc" >> "$OUT/source.txt"
test "$ui_rc" -eq 0
if [[ "$MODE" == before ]]; then
  test "$author_rc" -ne 0
  grep -q 'B188_R18_BROWSER_1400_READABLE_LOCATION' "$OUT/r18-author.log"
else
  test "$author_rc" -eq 0
  grep -q '"browserExecuted":true,"ok":true,"widths":\[1400,390\]' "$OUT/r18-author.log"
fi
