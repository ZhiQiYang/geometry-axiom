# 用法：python -I enum_native.py <repo 根> <輸出 todo 檔>；只讀，不改 repo
import json, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(root / 'tests'))
import native_registry as nr
rows = {r['name']: r for r in nr.load_registry(root, allow_pending=True)}
costs = {json.loads(p.read_text(encoding='utf-8'))['name']: json.loads(p.read_text(encoding='utf-8'))
         for p in (root / nr.COSTS).glob('*.json')}
groups = {'A pending-ci-census': [], 'B 有宣告但沒有成本檔': [], 'C 成本收據過期(STALE)': [], 'D 成本被其他理由拒絕': []}
for name, row in sorted(rows.items()):
    if row['expected'] == {'mode': 'pending-ci-census'}:
        groups['A pending-ci-census'].append(name)
    if name not in costs:
        if row['expected'] != {'mode': 'pending-ci-census'}:
            groups['B 有宣告但沒有成本檔'].append(name)
        continue
    cost = costs[name]
    if cost['kind'] != 'ci-report':
        continue
    source = json.loads((root / nr.SOURCES / (cost['source_sha256'] + '.json')).read_text(encoding='utf-8'))
    try:
        nr._new_receipt(source, cost, row['expected'], root=root, record=row)
    except Exception as exc:
        groups['C 成本收據過期(STALE)' if 'STALE' in str(exc) else 'D 成本被其他理由拒絕'].append(name + '  ' + str(exc)[:120])
for title, items in groups.items():
    print('## %s: %d' % (title, len(items)))
    for item in items:
        print('  ' + item)
todo = sorted({item.split()[0] for items in groups.values() for item in items})
Path(sys.argv[2]).write_text('\n'.join(todo) + '\n', encoding='utf-8')
print('native 待量測（A∪B∪C∪D 去重）: %d' % len(todo))
