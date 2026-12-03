#!/usr/bin/env bash
set -euo pipefail
OUT="$(cd .. && pwd)/output"; mkdir -p "$OUT"
export OUT
test "$(git rev-parse HEAD)" = "$CHECK_SHA"
run() {
  local file=$1
  shift
  local rc=0
  "$@" > "$OUT/$file.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$OUT/$file.exit"
}
run named node --test --test-reporter=spec --test-name-pattern '^SPACE11_H4_CURRENT_COPY_REACHES_REAL_FORM$' tests/test_pf5_space_face.js
run all node --test --test-reporter=spec tests/test_pf5_space_face.js tests/test_pf5_space_face_intake.js
python3 - <<'PY'
from pathlib import Path
import os
p=Path(os.environ['OUT'])
named=(p/'named.log').read_text(); all_tests=(p/'all.log').read_text()
if os.environ['SAMPLE']=='fixed':
    assert (p/'named.exit').read_text().strip()=='0' and (p/'all.exit').read_text().strip()=='0',(named,all_tests)
    assert 'SPACE11_H4_CURRENT_COPY_REACHES_REAL_FORM' in named and 'SPACE11_B183_GENUINE_BOOKMARK_SURVIVES_FOREIGN_CONTINUATION' in all_tests
else:
    assert (p/'named.exit').read_text().strip()=='1' and (p/'all.exit').read_text().strip()=='1'
    assert 'SPACE11_H4_CURRENT_COPY_REJECTED_AS_FOREIGN_CONTINUATION' in named and 'ERR_ASSERTION' in named and 'ReferenceError' not in named and 'TypeError' not in named,named
    for marker in ('SPACE11_B183_GENUINE_BOOKMARK_SURVIVES_FOREIGN_CONTINUATION','SPACE11_B183_STALE_SOURCE_RETURN_CANNOT_OPEN_ANOTHER_SESSION'):
        assert any(marker in line and '✔' in line for line in all_tests.splitlines()),all_tests
print(all_tests)
PY
if [[ "$SAMPLE" == fixed ]]; then
  python3 -B tests/pf5_space_face_withdrawals.py --out "$OUT/h4-original-withdrawals"
fi
