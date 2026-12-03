#!/usr/bin/env bash
set -euo pipefail
ulimit -s 16384
test "$(id -u)" != 0
export GEOMETRY_TEST_URL=http://127.0.0.1:18839/
export GEOMETRY_FEEDBACK_DIR="/tmp/geometry-h3-canvas-feedback" GEOMETRY_CHROME=/usr/bin/google-chrome GEOMETRY_CHROME_FLAGS=--no-sandbox PYTHONDONTWRITEBYTECODE=1
python3 -u geometry-web/start_local.py --port 18839 > "$OUT/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for attempt in {1..75}; do
    kill -0 "$server"
    if python3 geometry-web/runtime_version.py --probe 18839 > "$OUT/runtime.json" 2>/dev/null; then break; fi
    sleep 1
done
python3 -B .github/scripts/canvas_section_measure.py --section "$SECTION_ID" --out "$OUT/measure" 2>&1 | tee "$OUT/command.log"
python3 -c 'import json,os; from pathlib import Path; out=Path(os.environ["OUT"]); section=os.environ["SECTION_ID"]; checks=json.loads(Path("../witness/original-h3-checks.json").read_bytes()); expected,=[x["expected"]["total"] for x in checks if x["command"]["target"]==section]; result,=[json.loads(s.removeprefix("CDP_RESULT ")) for s in (out/"measure/stdout.log").read_text().splitlines() if s.startswith("CDP_RESULT ")]; assert result["sections"][section]==expected,(section,result,expected); print(section,expected)' | tee "$OUT/count.txt"