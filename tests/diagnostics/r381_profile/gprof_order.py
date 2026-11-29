#!/usr/bin/env python3
"""issue #381 diagnostic: per-revalidation growth order of each function from whole-history gprof totals.

usage: gprof_order.py <bridge-gprofs> <n>=<gmon>:<prof.jsonl> ...   (two or more sizes)
A history of n members runs revalidations at placed counts p_1..p_R (read from the stage-timer JSONL of
the same scenario).  If one revalidation costs c*p^k, the history total is c*sum(p_i^k); k is solved so
that the ratio of totals between consecutive sizes matches the ratio of sum(p_i^k).  Done separately
for self seconds and call counts.  Also prints the implied cost of one revalidation at the largest n.
"""
import json, math, re, subprocess, sys
exe = sys.argv[1]; runs = []
for a in sys.argv[2:]:
    n, rest = a.split('='); gmon, prof = rest.split(':')
    ps = [max(1, json.loads(l)['placed']) for l in open(prof) if '"k": "r"' in l or '"k":"r"' in l]
    out = subprocess.run(['gprof', '-b', '-p', exe, gmon], capture_output=True, text=True).stdout
    d = {}
    for l in out.splitlines():
        m = re.match(r'\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(?:(\d+)\s+[\d.]+\s+[\d.]+\s+)?(\S+)\s*$', l)
        if m: d[m.group(5)] = (float(m.group(3)), int(m.group(4)) if m.group(4) else None)
    runs.append((int(n), ps, d))
def order(t1, t2, p1, p2):
    if not t1 or not t2 or t1 <= 0 or t2 <= 0: return None
    target = math.log(t2 / t1); lo, hi = -1.0, 6.0
    f = lambda k: math.log(sum(p ** k for p in p2) / sum(p ** k for p in p1)) - target
    if f(lo) > 0 or f(hi) < 0: return None
    for _ in range(60):
        mid = (lo + hi) / 2
        (lo, hi) = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2
names = sys.argv[0] and None
last_n, last_p, last = runs[-1]
tot = sum(v[0] for v in last.values())
print('revalidations per history: ' + '  '.join('n=%d: %d' % (n, len(p)) for n, p, _ in runs))
hdr = '%-36s%8s' % ('function', '%%@%d' % last_n) + ''.join('%10s' % ('k_t %d-%d' % (a[0], b[0])) for a, b in zip(runs, runs[1:])) + \
      ''.join('%10s' % ('k_c %d-%d' % (a[0], b[0])) for a, b in zip(runs, runs[1:])) + '%14s%14s' % ('calls/reval', 'ms/reval') + '  @%d' % last_n
print(hdr)
for f, (s, c) in sorted(last.items(), key=lambda kv: -kv[1][0])[:40]:
    row = '%-36s%7.1f%%' % (f[:36], 100 * s / tot)
    for (n1, p1, d1), (n2, p2, d2) in zip(runs, runs[1:]):
        k = order(d1.get(f, (0,))[0] if d1.get(f, (0,))[0] >= 0.05 else None, d2.get(f, (0,))[0], p1, p2)
        row += '%10s' % ('%.2f' % k if k is not None else '-')
    kc = None
    for (n1, p1, d1), (n2, p2, d2) in zip(runs, runs[1:]):
        kc = order((d1.get(f) or (0, None))[1], (d2.get(f) or (0, None))[1], p1, p2)
        row += '%10s' % ('%.2f' % kc if kc is not None else '-')
    kt = order(runs[-2][2].get(f, (0,))[0] or None, s, runs[-2][1], last_p) if len(runs) > 1 else None
    def per(total, k):
        return total * last_n ** k / sum(p ** k for p in last_p) if (total and k is not None) else None
    pc = per(c, kc); pt = per(s, kt)
    row += '%14s%14s' % ('%.0f' % pc if pc else '-', '%.2f' % (1000 * pt) if pt else '-')
    print(row)
