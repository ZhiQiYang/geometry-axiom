#!/usr/bin/env python3
"""Poor man's sampling profiler: attach gdb to a running bridge at a fixed interval, record one backtrace.

usage: gdbsample.py <process-name-substring> <outfile> [interval_s]
Polls for the youngest matching process; each sample is `gdb -p PID -batch -ex bt`; stops when it exits.
Samples are wall-clock spaced, so they include time the process is blocked on stdin (shown as read()).
"""
import subprocess, sys, time, os
name, out = sys.argv[1], sys.argv[2]
interval = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
def pid():
    r = subprocess.run(['pgrep', '-n', '-x', name], capture_output=True, text=True)
    return r.stdout.strip()
p = ''
for _ in range(600):
    p = pid()
    if p: break
    time.sleep(0.1)
with open(out, 'w') as f:
    while p and os.path.exists('/proc/%s' % p):
        r = subprocess.run(['gdb', '-p', p, '-batch', '-nx', '-ex', 'set print frame-arguments none', '-ex', 'bt 60'],
                           capture_output=True, text=True)
        frames = [l for l in r.stdout.splitlines() if l.startswith('#')]
        if frames:
            f.write('\n'.join(frames) + '\n\n'); f.flush()
        time.sleep(interval)
