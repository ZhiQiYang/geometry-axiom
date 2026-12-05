set -eu
mkdir -p "$RUNNER_TEMP/browser"
out="$RUNNER_TEMP/browser"
test "$(git rev-parse HEAD)" = "$TARGET"
git rev-parse 'HEAD^{tree}' >"$out/tree.txt"
export GEOMETRY_TEST_URL=http://127.0.0.1:18839/
export GEOMETRY_CHROME=/usr/bin/google-chrome
export GEOMETRY_CHROME_FLAGS=--no-sandbox
GEOMETRY_FEEDBACK_DIR=$(mktemp -d /tmp/geometry-v533-feedback-XXXXXXXX)
export GEOMETRY_FEEDBACK_DIR
export PYTHONDONTWRITEBYTECODE=1
npm run build >"$out/build.log" 2>&1
python3 -u geometry-web/start_local.py --port 18839 >"$out/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true' EXIT
for attempt in $(seq 1 30); do
  if ! kill -0 "$server" 2>/dev/null; then cat "$out/server.log"; exit 1; fi
  if python3 geometry-web/runtime_version.py --probe 18839 >"$out/runtime.json" 2>/dev/null; then break; fi
  sleep 1
done
python3 geometry-web/runtime_version.py --probe 18839 >"$out/runtime.json"
case "$PROFILE" in
  P89) export GEOMETRY_TIMBER_SCHEDULE_ONLY=1 ;;
  P5341) export GEOMETRY_CANVAS_MODULE_ONLY=1 GEOMETRY_CANVAS_MODULE=P5341 ;;
  *) exit 2 ;;
esac
set +e
node geometry-web/cdp_test.js >"$out/stdout.log" 2>"$out/stderr.log"
code=$?
set -e
echo "$code" >"$out/exit"
python3 - "$out" "$PROFILE" "$code" <<'PY'
import json,pathlib,sys
out=pathlib.Path(sys.argv[1])
rows=[json.loads(l[11:]) for l in (out/'stdout.log').read_text().splitlines() if l.startswith('CDP_RESULT ')]
assert len(rows)==1
r,=rows
out.joinpath('result.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
print({k:r.get(k) for k in ['completed','failedAssertions','passedAssertions','sections','skipped','unexpectedBrowserExceptions','fatal']})
assert int(sys.argv[3])==0 and r['completed'] and not r['failedAssertions'] and not r['unexpectedBrowserExceptions'] and not r.get('fatal')
assert r['sections'][sys.argv[2]]=={'P89':19,'P5341':52}[sys.argv[2]]
PY
