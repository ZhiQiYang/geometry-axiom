#!/bin/bash
# issue #381 diagnostic: build the bridges and replay the official 512-member stepwise history.
#
# usage: run.sh <repo checkout> <scratch dir> [n ...]        (default n: 128 256 512)
# Never writes into the checkout or /tmp/geometry-tests.  Every bridge gets the same dialogue;
# afterwards stdout/stderr of every profiled bridge is compared byte for byte with the plain one.
set -euo pipefail
ROOT=$(cd "$1" && pwd); OUT=$2; shift 2
NS=${*:-128 256 512}
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"; ulimit -s 16384
export GEO381_ROOT=$ROOT
SRC=$ROOT/geometry-web/web_bridge.c
cc -std=c11 -O2 "$SRC" -lm -o "$OUT/bridge-base"                                   # plain product build
cc -std=c11 -O2 -g -p -static "$SRC" -lm -o "$OUT/bridge-gprofs"                    # gprof, libc counted too
cc -std=c11 -O2 -g -fno-omit-frame-pointer "$SRC" -lm -o "$OUT/bridge-fp"           # gdb stack samples
python3 -B "$HERE/build_staged.py" "$ROOT" "$OUT/staged"                            # CPU stage timers
cp "$OUT/staged/bridge-staged" "$OUT/bridge-staged"
for n in $NS; do
  for b in bridge-base bridge-gprofs bridge-staged; do
    o=$OUT/$b-$n; rm -rf "$o"; mkdir -p "$o"
    GMON_OUT_PREFIX=$o/gmon GEO381_PROF=$o/prof.jsonl python3 -B "$HERE/drive.py" "$OUT/$b" stepwise "$o" "$n" single > "$o.json"
  done
  # stack samples: a separately named copy so the sampler finds exactly this process
  cp "$OUT/bridge-fp" "$OUT/g381fp$n"
  (python3 -B "$HERE/gdbsample.py" "g381fp$n" "$OUT/stacks$n.txt" 0.5 &)
  o=$OUT/g381fp$n-$n; rm -rf "$o"; mkdir -p "$o"
  python3 -B "$HERE/drive.py" "$OUT/g381fp$n" stepwise "$o" "$n" single > "$o.json"
  for b in bridge-gprofs bridge-staged g381fp$n; do
    cmp "$OUT/bridge-base-$n/stdout.bin" "$OUT/$b-$n/stdout.bin"
    cmp "$OUT/bridge-base-$n/stderr.bin" "$OUT/$b-$n/stderr.bin"
    cmp "$OUT/bridge-base-$n/sent.txt" "$OUT/$b-$n/sent.txt"
  done
  echo "n=$n: profiled bridges byte-identical to bridge-base"
done
last=${NS##* }
python3 -B "$HERE/analyze.py" "$OUT/bridge-staged-$last/prof.jsonl" $NS
args=(); for n in $NS; do args+=("$n=$(ls "$OUT"/bridge-gprofs-$n/gmon.* | head -1):$OUT/bridge-staged-$n/prof.jsonl"); done
python3 -B "$HERE/gprof_order.py" "$OUT/bridge-gprofs" "${args[@]}"
python3 -B "$HERE/cat_stacks.py" "$OUT/stacks$last.txt"
