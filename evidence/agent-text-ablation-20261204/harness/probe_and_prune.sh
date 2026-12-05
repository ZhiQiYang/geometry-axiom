#!/bin/bash
# Runs alongside the launcher. Once a run's final attempt is logged (status other than api_error),
# run the frozen probes against its repo, save probes.json, then delete the 3 GB clone to keep the disk free.
H=$(cd "$(dirname "$0")" && pwd); RUNS=$H/../runs
while :; do
  pending=0
  while read -r id cond task; do
    d=$RUNS/$id
    [ -f "$d/probes.json" ] && continue
    pending=1
    last=$(grep " $id attempt=" "$RUNS/attempts.log" 2>/dev/null | tail -1)
    [ -n "$last" ] || continue
    case "$last" in *status=api_error*) continue;; esac
    [ -f "$d/DONE" ] && [ -d "$d/repo" ] || continue
    python3 "$H/probes.py" "$d" "$task" > "$d/probes.json.tmp" 2> "$d/probes.err" && mv "$d/probes.json.tmp" "$d/probes.json" && rm -rf "$d/repo"
    echo "$(date -u +%FT%TZ) probed+pruned $id" >> "$RUNS/prune.log"
  done < "$H/queue.txt"
  [ "$pending" = 0 ] && break
  sleep 20
done
