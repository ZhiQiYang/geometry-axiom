#!/bin/bash
# usage: run_with_retry.sh <run_id> <cond> <task>
# A run that ends on an API error (rate limit / overload) is an infrastructure failure: the whole
# attempt is discarded and redone from a fresh clone. Attempts are logged; only the last is scored.
H=$(cd "$(dirname "$0")" && pwd); RUNS=$H/../runs
for attempt in 1 2 3 4; do
  bash "$H/run_one.sh" "$@"
  status=$(python3 -c "
import json,sys
r={}
for l in open('$RUNS/$1/transcript.jsonl',encoding='utf-8',errors='replace'):
    try: d=json.loads(l)
    except ValueError: continue
    if d.get('type')=='result': r=d
print('api_error' if r.get('terminal_reason')=='api_error' or r.get('api_error_status') else ('ok' if r else 'no_result'))
" 2>/dev/null)
  echo "$(date -u +%FT%TZ) $1 attempt=$attempt status=$status" >> "$RUNS/attempts.log"
  [ "$status" = "api_error" ] || break
  sleep 120
done
