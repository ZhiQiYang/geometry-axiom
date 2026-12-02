#!/usr/bin/env bash
set -euo pipefail
: "${TESTED_ROOT:?}" "${OUT:?}" "${APP_URL:?}" "${CHROME:?}" "${WIDTH:?}" "${MODE:?}"
mkdir -p "$OUT"
here="$(cd "$(dirname "$0")" && pwd)"
node "$here/18-8-ui.cjs"
