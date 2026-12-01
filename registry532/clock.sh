set -eu
mode="$1"
export R532_OUT="$RUNNER_TEMP/$mode"
mkdir -p "$R532_OUT"
util="$GITHUB_WORKSPACE/witness/registry532"
export GITHUB_SHA="$(git rev-parse HEAD)"
test "$GITHUB_SHA" = 4fdd2ffe119ad250b32b53302c8720ffccdb5b19
test "$(git rev-parse HEAD^1)" = 43d7e01f98515d894cbd3a539391efcb0cc51e7c
test "$(git rev-parse HEAD^2)" = "$PR_HEAD"
test -z "$(git status --porcelain)"
if test "$mode" = candidate; then
  python3 -B "$util/change.py"
  test "$(git hash-object tests/native_registry.py)" = 33c7af2bee50cb26a70b49f579c9de54dd33f817
  git diff --check
  git diff --binary > "$R532_OUT/candidate.patch"
fi
git --version
export PYTHONPATH="$util/observe"
export R532_TIMELINE="$R532_OUT/test-timings.jsonl"
export GIT_TRACE2_EVENT="$R532_OUT/trace"
set +e
python3 -B tests/registry_migrate.py check --self-test --report "$R532_OUT/registry.json" > "$R532_OUT/console.txt" 2>&1
rc=$?
set -e
unset GIT_TRACE2_EVENT
printf '%s\n' "$rc" > "$R532_OUT/exit.txt"
tail -c 1200 "$R532_OUT/console.txt"
python3 -B "$util/reduce.py"
if test "$mode" = original; then
  test "$rc" = 0 || grep -F "native_registry_contract_check.py']' timed out after 60 seconds" "$R532_OUT/console.txt"
else
  test "$rc" = 0
fi
