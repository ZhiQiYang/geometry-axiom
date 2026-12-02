#!/usr/bin/env bash
# Run once on the GitHub Linux runner. Each upstream diagnostic covers both widths.
set -eu
set -o pipefail
: "${TESTED_ROOT:?}" "${OUT:?}" "${APP_URL:?}" "${CHROME:?}" "${GEOMETRY_BRIDGE:?}"
cd "$TESTED_ROOT"
dest="$OUT/18-8-author"
work="$(mktemp -d)"
mkdir -p "$dest"
export GEOMETRY_TEST_URL="$APP_URL" GEOMETRY_CHROME="$CHROME"
export GEOMETRY_CDP_URL=http://127.0.0.1:19222
if [[ -z "${AUTHOR_ONLY:-}" ]]; then
"$CHROME" --headless --no-sandbox --disable-dev-shm-usage --remote-debugging-port=19222 --user-data-dir="$work/cdp-profile" about:blank > "$dest/CDP.log" 2>&1 &
browser=$!
trap 'kill "$browser" 2>/dev/null || true' EXIT
fi
rc=0
if [[ -z "${AUTHOR_ONLY:-}" ]]; then
for i in $(seq 1 60); do
  if curl --silent --fail "$GEOMETRY_CDP_URL/json/version" >"$dest/CDP-version.json"; then break; fi
  sleep 1
done
fi
run_case() {
  name=$1
  shift
  if timeout 8m "$@" >"$dest/$name.log" 2>&1; then echo "$name 0" >>"$dest/exits.txt"
  else status=$?; echo "$name $status" >>"$dest/exits.txt"; rc=1; fi
}
if [[ -z "${AUTHOR_ONLY:-}" ]]; then run_case D12-D14 node tests/diagnostics/b188/datum-grid-browser.cjs; fi
run_case D04 node tests/diagnostics/b188_face_delete_key_browser.cjs --out "$work/D04"
if [[ -z "${AUTHOR_ONLY:-}" ]]; then run_case D07 node tests/diagnostics/b188_d07_browser.cjs --out "$work/D07"; fi
for name in D04 D07; do
  if [[ -d "$work/$name" ]]; then
    (cd "$work" && find "$name" -type d \( -iname '*profile*' -o -name 'feedback' \) -prune -o -type f \( -name '*.png' -o -name '*.json' -o -name '*.log' \) -exec cp --parents '{}' "$dest" \;)
  fi
done
cat "$dest/exits.txt"
exit "$rc"
