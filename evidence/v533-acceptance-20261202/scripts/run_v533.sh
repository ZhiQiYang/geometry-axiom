#!/bin/bash
set -uo pipefail
export TMPDIR=/srv/v533/tmp CHROME=/opt/pw-browsers/chromium-1243/chrome-linux64/chrome NODE_PATH=/opt/node-tools/node_modules FLOW_SCREENSHOTS=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
ulimit -s 16384
w=$1; out=/srv/v533/out/w$w; mkdir -p $out
cd /srv/v533/wt; git log -1 --format='%H %T %P' > $out/source.txt
sha256sum /srv/v533/h/evidence/stage-one-20261201/scripts/walk_flow.js > $out/harness.sha256
walk_rc=0; verify_rc=0
bash /srv/v533/h/evidence/stage-one-20261201/scripts/run_flow.sh /srv/v533/wt 18891 $out $w || walk_rc=$?
python3 -I /srv/v533/h/evidence/e2e-flow-20261128/scripts/verify_evidence.py $out $w > $out/verify.log 2>&1 || verify_rc=$?
cp $TMPDIR/fb-*.log $out/ 2>/dev/null
printf 'walk_exit=%s\nverify_exit=%s\n' $walk_rc $verify_rc | tee $out/exit.txt
