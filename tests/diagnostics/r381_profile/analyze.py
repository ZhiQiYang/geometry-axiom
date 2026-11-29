#!/usr/bin/env python3
"""issue #381 diagnostic: summarise the JSONL written by the stage-timer bridge (build_staged.py).

usage: analyze.py <prof.jsonl> [n1 n2 n3 ...]     (default windows 128 256 512)

Prints (1) whole-history CPU shares, (2) the mean cost of one full revalidation in a window of
placed-member counts around each n, per stage, and (3) the log2 slope between consecutive n
(1 = linear in member count, 2 = quadratic, 3 = cubic).
"""
import json, math, sys

path = sys.argv[1]
ns = [int(x) for x in sys.argv[2:]] or [128, 256, 512]
R, C = [], []
for line in open(path):
    row = json.loads(line)
    (R if row['k'] == 'r' else C).append(row)

total_cpu = sum(c['cpu'] for c in C)
reval_cpu = sum(r['total'] for r in R)
print('commands %d  revalidations %d  sizeof(World) %d bytes' % (len(C), len(R), C[0]['world_bytes']))
print('process CPU inside command handling %.2fs; inside world_revalidate_candidate %.2fs (%.1f%%); outside %.2fs (%.1f%%)' % (
    total_cpu, reval_cpu, 100 * reval_cpu / total_cpu, total_cpu - reval_cpu, 100 * (total_cpu - reval_cpu) / total_cpu))
names = list(R[0]['stage'])
print('\n== whole history: share of command CPU ==')
rows = [(sum(r['stage'][k] for r in R), k) for k in names]
for label, idx in (('memcmp', 0), ('memcpy/memmove', 1), ('memset', 2)):
    t = sum(c['big_out'][idx] for c in C); b = sum(c['big_out_bytes'][idx] for c in C)
    rows.append((t, 'OUTSIDE revalidation: %s of blocks >=64KiB (%.1f GiB, %.1f World-sizes/command)' % (
        label, b / 2**30, b / C[0]['world_bytes'] / len(C))))
big_out = sum(sum(c['big_out']) for c in C)
rows.append((total_cpu - reval_cpu - big_out, 'OUTSIDE revalidation: everything else'))
for t, k in sorted(rows, reverse=True):
    if t / total_cpu >= 0.0005:
        print('  %6.2f%%  %9.3fs  %s' % (100 * t / total_cpu, t, k))
for k in R[0]['sub']:
    t = sum(r['sub'][k][0] for r in R); n = sum(r['sub'][k][1] for r in R)
    print('  (inclusive, nested in the stages above) %s: %.3fs = %.2f%%, %d calls' % (k, t, 100 * t / total_cpu, n))
t = sum(sum(r['bigmem']) for r in R)
print('  (nested) big memcmp/memcpy/memset inside revalidation: %.3fs = %.2f%%' % (t, 100 * t / total_cpu))


def window(n):
    """successful revalidations with n-7..n placed members (both the declare and the place statement)."""
    sel = [r for r in R if r['ok'] and n - 7 <= r['placed'] <= n and r['declared'] <= n + 1]
    cmds = {r['cmd'] for r in sel}
    csel = [c for c in C if c['cmd'] in cmds]
    return sel, csel


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float('nan')


cols = {}
for n in ns:
    sel, csel = window(n)
    if not sel:
        continue
    d = {'[command total]': mean(c['cpu'] for c in csel),
         '[revalidation total]': mean(r['total'] for r in sel),
         '[outside revalidation]': mean(c['cpu'] - c['reval_cpu'] for c in csel),
         '[outside: big memcmp]': mean(c['big_out'][0] for c in csel),
         '[outside: big memcpy]': mean(c['big_out'][1] for c in csel),
         '[outside: big memset]': mean(c['big_out'][2] for c in csel),
         '[outside: other]': mean(c['cpu'] - c['reval_cpu'] - sum(c['big_out']) for c in csel)}
    for k in names:
        d[k] = mean(r['stage'][k] for r in sel)
    for k in sel[0]['sub']:
        d['(nested) ' + k] = mean(r['sub'][k][0] for r in sel)
        d['(nested) ' + k + ' calls'] = mean(r['sub'][k][1] for r in sel)
    d['_samples'] = len(sel)
    cols[n] = d
have = [n for n in ns if n in cols]
print('\n== one command at n placed members: mean CPU ms (window n-7..n; samples %s) ==' % [cols[n]['_samples'] for n in have])
hdr = '%-44s' % 'part' + ''.join('%12s' % ('n=%d' % n) for n in have) + ''.join('%14s' % ('slope %d-%d' % (a, b)) for a, b in zip(have, have[1:])) + '%10s' % ('share@%d' % have[-1])
print(hdr)
keys = [k for k in cols[have[-1]] if k != '_samples']
keys.sort(key=lambda k: (not k.startswith('['), -cols[have[-1]][k]))
for k in keys:
    vals = [cols[n][k] for n in have]
    if not k.endswith('calls') and max(vals) < 2e-5:
        continue
    scale = 1 if k.endswith('calls') else 1000
    s = '%-44s' % k + ''.join('%12.3f' % (v * scale) for v in vals)
    for a, b in zip(vals, vals[1:]):
        s += '%14s' % ('%.2f' % math.log2(b / a) if a > 0 and b > 0 else '-')
    if not k.endswith('calls'):
        s += '%9.1f%%' % (100 * vals[-1] / cols[have[-1]]['[command total]'])
    print(s)
