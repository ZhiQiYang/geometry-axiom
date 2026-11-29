#!/usr/bin/env python3
"""issue #381 diagnostic: self time and call counts per function from gprof flat profiles of the
statically linked -pg bridge at several member counts, with the log2 slope of the whole-history totals.

usage: gprof_table.py <bridge-gprofs> <n>=<gmon file> ...
A stepwise history of n members runs ~2n revalidations of growing size, so a part whose single
revalidation costs n^k accumulates n^(k+1) over the history: per-revalidation order = slope - 1.
gprof adds a fixed cost to every call, so tiny functions called a billion times are over-weighted;
shares here rank leaves, the stage timers and stack samples carry the percentages.
"""
import math, re, subprocess, sys
exe = sys.argv[1]
runs = [(int(a.split('=')[0]), a.split('=')[1]) for a in sys.argv[2:]]
data = {}
tot = {}
for n, gmon in runs:
    out = subprocess.run(['gprof', '-b', '-p', exe, gmon], capture_output=True, text=True).stdout
    d = {}
    for l in out.splitlines():
        m = re.match(r'\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(?:(\d+)\s+[\d.]+\s+[\d.]+\s+)?(\S+)\s*$', l)
        if m:
            d[m.group(5)] = (float(m.group(3)), int(m.group(4)) if m.group(4) else None)
    data[n] = d; tot[n] = sum(v[0] for v in d.values())
ns = [n for n, _ in runs]
last = ns[-1]
print('total sampled self seconds: ' + '  '.join('n=%d: %.2f' % (n, tot[n]) for n in ns))
print('%-40s' % 'function' + ''.join('%10s' % ('s@%d' % n) for n in ns) + '%8s' % ('%%@%d' % last) +
      ''.join('%9s' % ('sl%d-%d' % (a, b)) for a, b in zip(ns, ns[1:])) + '%16s' % ('calls@%d' % last) + ''.join('%9s' % ('csl%d-%d' % (a, b)) for a, b in zip(ns, ns[1:])))
for f, (s, c) in sorted(data[last].items(), key=lambda kv: -kv[1][0])[:int(45)]:
    row = '%-40s' % f[:40]
    vals = [data[n].get(f, (0, None)) for n in ns]
    row += ''.join('%10.2f' % v[0] for v in vals) + '%7.1f%%' % (100 * s / tot[last])
    for a, b in zip(vals, vals[1:]):
        row += '%9s' % ('%.2f' % math.log2(b[0] / a[0]) if a[0] >= 0.05 and b[0] > 0 else '-')
    row += '%16s' % (c if c is not None else 'libc')
    for a, b in zip(vals, vals[1:]):
        row += '%9s' % ('%.2f' % math.log2(b[1] / a[1]) if a[1] and b[1] else '-')
    print(row)
