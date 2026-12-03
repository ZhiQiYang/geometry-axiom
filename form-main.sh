#!/usr/bin/env bash
set -euo pipefail
source_sha=51f207cc35a79e7abc1d4db5b66b4c9f112db092
source_dir=tests/diagnostics/b183/scripts
root="$TMPDIR/b183-witness"
dest="$root/$source_dir"
mkdir -p "$dest" "$root/evidence/e2e-flow-20261128/scripts"
cp "$WITNESS_LIB" "$root/evidence/e2e-flow-20261128/scripts/lib.js"
raw=https://raw.githubusercontent.com/ZhiQiYang/geometry-axiom
while read -r file pin; do
  curl --fail --retry 3 --location "$raw/$source_sha/$source_dir/$file" -o "$dest/$file"
  test "$(git hash-object "$dest/$file")" = "$pin"
  printf '%s\n' "$source_sha $pin $file" >> "$OUT/source.txt"
done <<'PINS'
walk_flow.js 707df70730c6fa84f29d4dea504d45dd1944e445
lesson_probe.js 4692e72c0d8cfa41a6bb21f7a6736c42c64acff0
pointer_probe.js a8f619adfd73809ae37d352c2c402586a507039a
run_flow.sh 654c0564ec8d6b3a79fcb7fc452caaed7931946c
run_one.sh 520494296791ae60617614404dca00afbba28e81
serve-wt.sh 5a62cadd0d0f970a20f53e6c5c29a0e510a5083c
verify_checks.py db6051320317495af3d1cf991d8fde657d2682f0
PINS
cp "$dest/verify_checks.py" "$OUT/"
if [[ "$GROUP" == full-main ]]; then
  cp "$dest/walk_flow.js" "$OUT/original-walk.js"
  python3 witness/final-flow.py "$OUT/original-walk.js" "$dest/walk_flow.js"
  cp "$dest/walk_flow.js" "$OUT/direct-walk.js"
  sha256sum "$OUT/original-walk.js" "$OUT/direct-walk.js" >> "$OUT/source.txt"
fi
if [[ ! -x /opt/node24/bin/node ]]; then
  sudo mkdir -p /opt/node24/bin
  sudo ln -s "$(command -v node)" /opt/node24/bin/node
fi
test "$(/opt/node24/bin/node -p 'process.versions.node.split(".")[0]')" = 24
bash "$dest/run_flow.sh" "$TESTED_ROOT" 18883 "$OUT" "$WIDTH"
