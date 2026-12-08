"""Build exact final-audit definitions; execution belongs to run_scoped_native.py."""
import ast
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sha = lambda value: hashlib.sha256(value).hexdigest()


def main():
    axiom = (ROOT/'公理層.md').read_bytes().replace(b'\r\n', b'\n')
    lines = {}
    for number, line in enumerate(axiom.decode().splitlines(), 1):
        match = re.match(r'^(?:\*\*)?([DIR]\d+[a-z]?)\s', line)
        if match:
            lines[match.group(1)] = number
    catalog = json.loads((ROOT/'tests/bay_repeat_mutations.json').read_text())
    rows = []
    selections = [
        ('D58', 'r06_br01_skip_first_bay', '由 k=2 開始列舉相鄰主支，漏掉第一個應生成的開間。'),
        ('I69', 'r06_br08_ignore_partial_band', '忽略與副支寬度帶只有部分涵蓋的主支，錯誤允許不完整開間候選。'),
        ('R55', 'r06_br04_append_source_order', '移除身分 tuple 排序，錯以輸入順序配發新分件的 World 放置順序。'),
    ]
    for clause, name, reason in selections:
        item = next(c for c in catalog['cases'] if c['name'] == name)
        assert item['kind'] == 'native'
        patches = [[p['file'], p['before'], p['after']] for p in item['patches']]
        rows.append(dict(id='FINAL_'+clause, clause=clause, binary='bridge', file=patches[0][0],
                         old=patches[0][1], new=patches[0][2], patches=patches,
                         tests=[item['test']], expected_witness='KILLER['+item['assertion']+']',
                         reason=reason, existing_definition='tests/bay_repeat_mutations.json:'+name))
    rows.extend([
        dict(id='FINAL_D64', clause='D64', binary='bridge', file='geometry-core/kernel/grid_store.c',
             old='GeoParameterRef ref = {true, r->parameter_id, r->fields[axis]};',
             new='GeoParameterRef ref = {true, r->parameter_id, r->fields[1-axis]};',
             tests=['tests.test_grid_card_reference.GridCardReference.test_CR25_EXPLICIT_REVERSED_MAPPING'],
             expected_witness='EXPLICIT_REVERSED_MAPPING',
             reason='求值時顛倒明選 uFieldId/vFieldId 的來源，破壞固定欄位身分的軸對應。'),
        dict(id='FINAL_I71', clause='I71', binary='bridge', file='geometry-app/native/identity_ledger.inc',
             old='if (!memcmp(w->app.identity_marks[i].epoch, epoch, 16)) {', new='if (false) {',
             tests=['tests.test_identity_ledger.IdentityLedgerTests.test_epoch_already_in_marks_is_rejected_and_another_epoch_succeeds'],
             expected_witness='test_epoch_already_in_marks_is_rejected_and_another_epoch_succeeds',
             reason='容許設定已存在於目前 World 記號中的配號區段，破壞新記號區段的隔離守門。'),
    ])
    for row in rows:
        row['axiom_lf_line'] = lines[row['clause']]
        row['axiom_normalized_sha256'] = sha(axiom)
        row['source_patches'] = []
        row['test_sha256'] = {}
        for file, old, new in row.get('patches', [[row['file'], row['old'], row['new']]]):
            raw = (ROOT/file).read_bytes(); text = raw.decode()
            assert text.count(old) == 1, (row['id'],file,text.count(old))
            row['source_patches'].append(dict(file=file, old=old, new=new,
                line=text[:text.index(old)].count('\n')+1,
                source_sha256=sha(raw), mutant_sha256=sha(text.replace(old,new,1).encode())))
        for method in row['tests']:
            parts = method.split('.'); file = Path(*parts[:-2]).with_suffix('.py')
            raw = (ROOT/file).read_bytes(); tree = ast.parse(raw.decode())
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == parts[-2])
            assert any(isinstance(n, ast.FunctionDef) and n.name == parts[-1] for n in cls.body)
            row['test_sha256'][str(file)] = sha(raw)
        row['scope_note'] = 'Only this existing real bridge method. No new test, oracle alteration, or whole-suite claim.'
    common = ['tests/_bridge.py', 'tests/bridge_mutation_oracle.py', 'tests/test_assembly_rules.py',
              'tests/test_engineering_core.py', 'tests/test_parameters_core.py', 'tests/bay_repeat_mutations.json']
    (HERE/'fixture-hashes.json').write_text(json.dumps({f:sha((ROOT/f).read_bytes()) for f in common},indent=2)+'\n')
    (HERE/'definitions.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    print('Validated 5 unique real-source anchors and 5 existing test methods; awaiting execution.')


if __name__ == '__main__':
    main()
