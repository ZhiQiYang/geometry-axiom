#!/usr/bin/env python3
"""issue #381 diagnostic: aggregate gdb backtrace samples (gdbsample.py output).

usage: stacks.py <stacks.txt> [top]
Idle samples (blocked in read on stdin) are dropped.  Prints self shares, inclusive shares, and for
libc memory leaves the calling chain.  gdb prints inlined frames too, so inlined callers are visible.
"""
import re, sys, collections
txt = open(sys.argv[1]).read()
top = int(sys.argv[2]) if len(sys.argv) > 2 else 30
samples = []
for block in txt.strip().split('\n\n'):
    fr = []
    for l in block.splitlines():
        m = re.match(r'#\d+\s+(?:0x[0-9a-f]+ in )?([^\s(]+)', l)
        if m:
            fr.append(m.group(1))
    if fr:
        samples.append(fr)
busy = [s for s in samples if not any(f in ('read', '__GI___libc_read', '__read_nocancel', '_IO_fgets', 'fgets', '_IO_new_file_underflow') for f in s[:6])]
N = len(busy)
print('samples %d, busy %d' % (len(samples), N))
def uniq(fr):
    out = []
    for f in fr:
        if not out or out[-1] != f: out.append(f)
    return out
selfc = collections.Counter(s[0] for s in busy)
print('\n-- self (innermost frame) --')
for f, c in selfc.most_common(top): print('  %5.1f%%  %4d  %s' % (100.0 * c / N, c, f))
inc = collections.Counter()
for s in busy:
    for f in set(s): inc[f] += 1
print('\n-- inclusive (anywhere on the stack) --')
for f, c in inc.most_common(top + 30): print('  %5.1f%%  %4d  %s' % (100.0 * c / N, c, f))
LIBC = re.compile(r'^(__mem|mem|_int_|malloc|free|calloc|realloc|brk|__brk|sbrk|__sbrk|systrim|__GI_|__libc_|unlink_chunk|sysmalloc|__default_morecore|tcache)')
chains = collections.Counter()
for s in busy:
    u = uniq(s)
    if LIBC.match(u[0]):
        k = 0
        while k < len(u) and LIBC.match(u[k]): k += 1
        chains[(('memcmp' if 'memcmp' in u[0] else 'memcpy/move' if 'memmove' in u[0] or 'memcpy' in u[0] else 'memset' if 'memset' in u[0] else 'malloc/free'),) + tuple(u[k:k + 4])] += 1
print('\n-- libc memory leaves by calling chain --')
for k, c in chains.most_common(top): print('  %5.1f%%  %4d  %s' % (100.0 * c / N, c, ' <- '.join(k)))
