#!/usr/bin/env python3
"""Differential driver: feed the same dialogue to one bridge binary, record every reply byte.

usage: drive.py <bridge> <scenario> <outdir> [args]
Writes <outdir>/stdout.bin, stderr.bin, sent.txt, meta.json (child user/sys CPU, wall, per-command wall).
Scenarios are deterministic; any reply-dependent choice uses only the reply itself, so two binaries
that answer identically receive identical input.
"""
import sys, os, json, time, random, subprocess, resource, hashlib

ROOT = os.environ.get('GEO381_ROOT') or os.getcwd()
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests import geo300_scene_generator as gen


def statements(text):
    return [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith('#')]


class Dialogue:
    def __init__(self, bridge, outdir):
        os.makedirs(outdir, exist_ok=True)
        self.outdir = outdir
        self.err = open(os.path.join(outdir, 'stderr.bin'), 'w+b')
        self.p = subprocess.Popen([bridge], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, cwd=ROOT)
        self.out = open(os.path.join(outdir, 'stdout.bin'), 'wb')
        self.sent = open(os.path.join(outdir, 'sent.txt'), 'w', encoding='utf-8')
        self.walls = []
        self.ok = self.bad = self.previews = 0
        self.errors = {}
        self.t0 = time.monotonic()

    def cmd(self, text):
        assert '\n' not in text
        self.sent.write(text + '\n')
        t = time.monotonic()
        self.p.stdin.write((text + '\n').encode('utf-8'))
        self.p.stdin.flush()
        reply = self.p.stdout.readline()
        self.walls.append(time.monotonic() - t)
        self.out.write(reply)
        if not reply:
            raise RuntimeError('bridge closed after: ' + text)
        row = json.loads(reply)
        if row.get('ok'):
            self.ok += 1
        else:
            self.bad += 1
            import re as _re
            key = _re.sub(r'\d+', '#', str(row.get('error', '')))[:48]
            self.errors[key] = self.errors.get(key, 0) + 1
        if isinstance(row.get('preview'), dict):
            self.previews += 1
        return row

    def close(self, extra=None):
        self.p.stdin.close()
        rest = self.p.stdout.read()
        self.out.write(rest)
        _, status, ru = os.wait4(self.p.pid, 0)
        self.p.returncode = status
        wall = time.monotonic() - self.t0
        self.out.close(); self.sent.close(); self.err.close()
        meta = dict(status=status, user=ru.ru_utime, sys=ru.ru_stime, maxrss_kb=ru.ru_maxrss, wall=wall,
                    commands=len(self.walls), ok=self.ok, refused=self.bad, previews=self.previews,
                    errors=self.errors, walls=self.walls)
        if extra:
            meta.update(extra)
        json.dump(meta, open(os.path.join(self.outdir, 'meta.json'), 'w'), ensure_ascii=False)
        return meta


def tail(d):
    for c in ('dump', 'objects', 'references'):
        d.cmd(c)


def confirm_if_preview(d, row, rng=None):
    p = row.get('preview')
    if isinstance(p, dict) and isinstance(p.get('token'), int) and p.get('valid'):
        if rng is None or rng.random() < 0.7:
            if str(p.get('command', '')).startswith('boundary-pair begin'):
                return d.cmd('line boundary-pair confirm %d' % p['token'])
            return d.cmd('line confirm %d' % p['token'])
    return None


def stepwise(d, n, family):
    """The repo's own generator, placed one statement at a time (same as the 512 sequential-history test),
    then the test's refusal / delete-preview / confirm / undo / redo tail."""
    text, meta = gen.build(n, family)
    d.cmd('reset')
    for s in statements(text):
        d.cmd('line ' + s)
    tail(d)
    d.cmd('line timber %d 27 33 role primary' % (n + 1))
    d.cmd('dump')
    row = d.cmd('line ' + meta['leaf']['delete'])
    confirm_if_preview(d, row)
    d.cmd('dump')
    d.cmd('line undo'); d.cmd('dump'); d.cmd('line redo'); d.cmd('dump'); d.cmd('line undo')
    tail(d)
    return dict(scenario='stepwise', n=n, family=family, scene_sha256=meta['scene_sha256'])


def randomized(d, n, seed):
    """Not derived from the patch's test: a multi-room scene of a few hundred members built in a perturbed
    order with injected invalid statements (forward references, overlaps, wrong hosts, duplicates),
    interleaved deletes (preview/confirm or abandoned), undo/redo, grid and surface redeclarations,
    a D16a boundary-pair room, and periodic full dumps."""
    rng = random.Random(seed)
    text, meta = gen.build(n, 'house')
    st = statements(text)
    heads = [s for s in st if s.startswith(('surface ', 'grid '))]
    timbers = {int(s.split()[1]): s for s in st if s.startswith('timber ')}
    places = {int(s.split()[1]): s for s in st if s.startswith('place ')}
    order = sorted(timbers)
    # perturb order inside sliding windows -> some places precede the members they bear on
    for i in range(6, len(order) - 8, 5):
        if rng.random() < 0.12:
            j = i + rng.randrange(1, 8)
            order[i], order[j] = order[j], order[i]
    d.cmd('reset')
    for h in heads:
        d.cmd('line ' + h)
    # a boundary-pair room on its own surface (statement shapes from _ax_d16a_pair_step.scene)
    base_id = 9000
    d.cmd('line surface 90 origin 100000 0 2500 u +x v +y outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000')
    d.cmd('line boundary-pair begin %d %d' % (base_id + 1, base_id + 2))
    d.cmd('line timber %d 27 20 role boundary' % (base_id + 1))
    d.cmd('line timber %d 27 20 role boundary' % (base_id + 2))
    d.cmd('line place %d on 90 at-face e0 +u +n' % (base_id + 1))
    d.cmd('line place %d on 90 at-face e2 +u +n' % (base_id + 2))
    confirm_if_preview(d, d.cmd('line boundary-pair end'))
    placed, pending = [], []
    surfaces = sorted({int(h.split()[1]) for h in heads if h.startswith('surface ')})
    step = 0
    for tid in order:
        step += 1
        d.cmd('line ' + timbers[tid])
        row = d.cmd('line ' + places[tid])
        confirm_if_preview(d, row)
        (placed if row.get('ok') else pending).append(tid)
        r = rng.random()
        if r < 0.04 and placed:
            # exact duplicate footprint: a second member at an occupied place (I11 / role refusals)
            src = rng.choice(placed); new = 20000 + step
            d.cmd('line timber %d 27 33 role %s' % (new, timbers[src].split()[-1]))
            words = places[src].split(); words[1] = str(new)
            d.cmd('line ' + ' '.join(words))
            d.cmd('line delete timber %d' % new) if rng.random() < 0.5 else None
        elif r < 0.07 and placed:
            # same statement on a different host surface
            src = rng.choice(placed); new = 30000 + step
            words = places[src].split(); words[1] = str(new)
            words[3] = str(rng.choice([s for s in surfaces if str(s) != words[3]] or surfaces))
            d.cmd('line timber %d 27 33 role secondary' % new)
            d.cmd('line ' + ' '.join(words))
        elif r < 0.10 and placed:
            # re-place an already placed member (redeclaration path)
            src = rng.choice(placed)
            confirm_if_preview(d, d.cmd('line ' + places[src]), rng)
        elif r < 0.14 and placed:
            victim = rng.choice(placed)
            row = d.cmd('line delete timber %d' % victim)
            done = confirm_if_preview(d, row, rng)
            if done is not None and done.get('ok') or row.get('ok'):
                if rng.random() < 0.6:
                    d.cmd('line undo')
                    if rng.random() < 0.3:
                        d.cmd('line redo'); placed.remove(victim)
                else:
                    placed.remove(victim)
        elif r < 0.16:
            d.cmd('line undo'); d.cmd('line redo')
        elif r < 0.175:
            # shift one grid's lines by a few mm: every member on that grid must be rebuilt and revalidated
            g = rng.choice([h for h in heads if h.startswith('grid ')]).split()
            k = rng.randrange(5, len(g))
            if g[k].lstrip('-').isdigit():
                g[k] = str(int(g[k]) + rng.choice([-3, -1, 1, 2, 40]))
            row = d.cmd('line ' + ' '.join(g))
            confirm_if_preview(d, row, rng)
            if rng.random() < 0.8:
                d.cmd('line undo')
        elif r < 0.185:
            # lift a carrier surface: frame change, poses rebuilt from definitions
            sline = rng.choice([h for h in heads if h.startswith('surface ')]).split()
            sline[5] = str(int(sline[5]) + rng.choice([-50, 25, 300]))
            row = d.cmd('line ' + ' '.join(sline))
            confirm_if_preview(d, row, rng)
            d.cmd('line undo')
        if pending and rng.random() < 0.5:
            # retry members whose supports may exist by now
            for t in rng.sample(pending, min(2, len(pending))):
                row = d.cmd('line ' + places[t])
                confirm_if_preview(d, row)
                if row.get('ok'):
                    pending.remove(t); placed.append(t)
        if step % 40 == 0:
            tail(d)
    for t in list(pending):
        row = d.cmd('line ' + places[t])
        if row.get('ok'):
            pending.remove(t); placed.append(t)
    tail(d)
    return dict(scenario='randomized', n=n, seed=seed, placed=len(placed), never_placed=len(pending))


def corpus(d, listfile):
    """Every distinct .scene in the repo: loadfile, then the same statements one line at a time."""
    paths = [l.strip() for l in open(listfile, encoding='utf-8') if l.strip()]
    for p in paths:
        d.cmd('reset')
        d.cmd('loadfile ' + p)
        tail(d)
        d.cmd('reset')
        try:
            text = open(p, 'rb').read().decode('utf-8')
        except UnicodeDecodeError:
            continue
        lines = statements(text.replace('\r\n', '\n'))
        if len(lines) > 160:
            continue    # large scenes: whole-file load only (the stepwise scenarios cover large histories)
        for s in lines:
            row = d.cmd('line ' + s)
            confirm_if_preview(d, row)
        tail(d)
    return dict(scenario='corpus', scenes=len(paths))


if __name__ == '__main__':
    bridge, scenario, outdir = sys.argv[1:4]
    d = Dialogue(bridge, outdir)
    if scenario == 'stepwise':
        extra = stepwise(d, int(sys.argv[4]), sys.argv[5])
    elif scenario == 'randomized':
        extra = randomized(d, int(sys.argv[4]), int(sys.argv[5]))
    elif scenario == 'corpus':
        extra = corpus(d, sys.argv[4])
    else:
        raise SystemExit('unknown scenario')
    m = d.close(extra)
    so = open(os.path.join(outdir, 'stdout.bin'), 'rb').read()
    se = open(os.path.join(outdir, 'stderr.bin'), 'rb').read()
    print(json.dumps(dict(bridge=os.path.basename(bridge), out=os.path.basename(outdir), status=m['status'],
                          commands=m['commands'], ok=m['ok'], refused=m['refused'], previews=m['previews'],
                          user=round(m['user'], 2), sys=round(m['sys'], 2), wall=round(m['wall'], 2),
                          stdout_bytes=len(so), stdout_sha256=hashlib.sha256(so).hexdigest(),
                          stderr_bytes=len(se), stderr_sha256=hashlib.sha256(se).hexdigest(),
                          **{k: v for k, v in (extra or {}).items()}), ensure_ascii=False))
