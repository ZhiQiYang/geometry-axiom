#!/bin/bash
# 私有 mount namespace 內建置並啟動測試服務（不是使用者的服務）
S=/tmp/claude-0/-home-user-geometry-axiom/0956dffb-6196-51b6-92f4-1795c1c4dacb/scratchpad
PORT=${1:-18911}
exec unshare -Urm bash -c "
mkdir -p $S/walk3-priv/gt $S/walk3-priv/rt && mount --bind $S/walk3-priv/gt /tmp/geometry-tests && mount --bind $S/walk3-priv/rt /tmp/geometry-runtime || exit 9
cd $S/wt-walk3 && ulimit -s 16384 && export LC_ALL=C.UTF-8
python3 geometry-web/start_local.py --build-only > $S/walk-unverified3/build.log 2>&1 || { echo build failed; tail -20 $S/walk-unverified3/build.log; exit 1; }
GEOMETRY_FEEDBACK_DIR=$S/walk-unverified3/fb exec python3 -u geometry-web/start_local.py --port $PORT
"
