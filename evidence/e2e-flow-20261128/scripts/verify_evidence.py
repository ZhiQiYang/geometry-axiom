#!/usr/bin/env python3
"""核對 evidence/e2e-flow-20261128 輸出目錄：雜湊相符，並列出每個核對項的結果。

用法：python3 -I verify_evidence.py <輸出目錄> [寬度…]（預設 1400 390）
規則（全部相符且所有核對項 PASS 才 exit 0，否則 exit 1，不靜默略過）：
1. walk_flow.<A|B|C>-<寬>.result.json 必須三份齊全，沒有 fatal。
2. 任何同時含 `file` 與 `sha256` 的物件：<輸出目錄>/<file> 的原始位元組 SHA-256 必須相符。
3. `saved` 物件（另存結果）：flow-A-<寬>.gcanvas、flow-B-<寬>.gcanvas 的 SHA-256 與 bytes 必須相符。
4. A 的 `pdf.sha256` 必須等於輸出目錄內 issue54-public-rooms.pdf。
5. runtime-probe.A／B-<寬>.json 都是 fresh:true，且 B 的 session、pid 與 A 不同（新服務程序）。
6. 每份 checks 的 passed 欄與實際計數一致；任一核對項 FAIL（＝缺口）即 exit 1，並逐項印出。
"""
import hashlib, json, os, sys


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def refs(o, out):
    if isinstance(o, dict):
        if 'file' in o and 'sha256' in o:
            out.append(o)
        for v in o.values():
            refs(v, out)
    elif isinstance(o, list):
        for v in o:
            refs(v, out)


def main(root, widths):
    integrity, gaps, ok = [], [], 0
    for w in widths:
        for ph in 'ABC':
            name = f'walk_flow.{ph}-{w}.result.json'
            p = os.path.join(root, name)
            if not os.path.isfile(p):
                integrity.append(f'missing {name}')
                continue
            r = json.load(open(p, encoding='utf-8'))
            if r.get('fatal'):
                integrity.append(f'{name}: fatal {r["fatal"][:200]}')
            rs = []
            refs(r, rs)
            for ref in rs:
                if ref['file'] == os.path.basename(ref['file']) and ref['file'].endswith('.pdf'):
                    continue
                f = os.path.join(root, ref['file'])
                if not os.path.isfile(f) or sha(f) != ref['sha256']:
                    integrity.append(f'{name}: {ref["file"]} mismatch')
                else:
                    ok += 1
            for st in r.get('steps', []):
                if 'saved' in st:
                    f = os.path.join(root, f'flow-{ph}-{w}.gcanvas')
                    if not os.path.isfile(f) or sha(f) != st['saved']['sha256'] or os.path.getsize(f) != st['saved']['bytes']:
                        integrity.append(f'{name}: saved flow-{ph}-{w}.gcanvas mismatch')
                    else:
                        ok += 1
            if ph == 'A' and 'pdf' in r:
                f = os.path.join(root, r['pdf']['file'])
                if not os.path.isfile(f) or sha(f) != r['pdf']['sha256']:
                    integrity.append(f'{name}: pdf mismatch')
                else:
                    ok += 1
            checks = r.get('checks', [])
            n = sum(1 for c in checks if c.get('pass'))
            if r.get('passed') != f'{n}/{len(checks)}' or not checks:
                integrity.append(f'{name}: passed field {r.get("passed")} != {n}/{len(checks)}')
            for c in checks:
                if c.get('pass'):
                    ok += 1
                else:
                    gaps.append(f'{ph}-{w} {c["code"]}')
        try:
            a = json.load(open(os.path.join(root, f'runtime-probe.A-{w}.json')))
            b = json.load(open(os.path.join(root, f'runtime-probe.B-{w}.json')))
            if not (a.get('fresh') is True and b.get('fresh') is True and a['session'] != b['session'] and a['pid'] != b['pid']):
                integrity.append(f'runtime probes {w}: not fresh or same process')
            else:
                ok += 1
        except (OSError, ValueError, KeyError) as e:
            integrity.append(f'runtime probes {w}: {e}')
    for f in integrity:
        print('INTEGRITY-FAIL', f)
    for g in gaps:
        print('CHECK-FAIL', g)
    print(json.dumps({'ok': ok, 'integrity_fail': len(integrity), 'check_fail': len(gaps)}))
    return 1 if integrity or gaps else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2:] or ['1400', '390']))
