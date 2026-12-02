#!/usr/bin/env bash
set -eu
: "${TESTED_ROOT:?}" "${OUT:?}" "${APP_URL:?}" "${CHROME:?}" "${WIDTH:?}"
here="$(cd "$(dirname "$0")" && pwd)"
cd "$TESTED_ROOT"
mkdir -p "$OUT/R22" "$OUT/D02"
rc=0
for route in pdf-box pdf-manual png-separation; do
  export ROUTE="$route"
  if OUT="$OUT/R22" timeout 4m node "$here/18-8-history.cjs" "${route%%-*}" >"$OUT/R22/$route.log" 2>&1; then
    echo "$route 0" >>"$OUT/R22/exits.txt"
  else echo "$route $?" >>"$OUT/R22/exits.txt"; rc=1; fi
done
if [[ "$WIDTH" = 1400 && -z "${R22_ONLY:-}" ]]; then
  # The original module exercises 390, 560, 561, 768 and 1400 px internally.
  export GEOMETRY_TEST_URL="$APP_URL" GEOMETRY_CHROME="$CHROME" GEOMETRY_CHROME_FLAGS=--no-sandbox GEOMETRY_CDP_PORT=19555
  export GEOMETRY_CANVAS_MODULE_ONLY=1 GEOMETRY_CANVAS_MODULE=P1231
  export GEOMETRY_CHROME_PROFILE="$(mktemp -d)"
  if timeout 12m node geometry-web/cdp_test.js >"$OUT/D02/P1231.log" 2>&1; then
    if grep -q 'P1231_21C1_BLOCKED' "$OUT/D02/P1231.log"; then
      echo 'P1231 觀察到 21C1 前置受阻' >"$OUT/D02/exit.txt"; rc=1
    else echo 'P1231 0' >"$OUT/D02/exit.txt"; fi
  else echo "P1231 $?" >"$OUT/D02/exit.txt"; rc=1; fi
fi
exit "$rc"
