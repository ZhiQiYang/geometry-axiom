"""Broaden three originally green selections without changing product/tests."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parents[1]
ROOT = AUDIT.parents[2]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

selections = (
    ('scoped-core/B_GUIDE/result.json', 'REVIEW_B_GUIDE', [
        'tests.test_grid_subdivision_oracle.NativeSubdivisionOracle.test_legal_comb_holes_preserve_all_41_visible_segments_across_queries_and_guides',
        'tests.test_infinite_grid_contract.InfiniteGridContract.test_infinite_lines_are_clipped_by_concavity_and_holes_without_renumbering',
    ], 'The original rectangular outer/hole rings each had only one crossing pair; the five comb holes exercise multiple pairs within a ring.'),
    ('scoped-core/B_REBIND/result.json', 'REVIEW_B_REBIND', [
        'tests.test_datum_contract.DatumContract.test_hidden_guide_split_rejects_and_datum_identity_follows_piece',
    ], 'The original positive scene retained the anchor in the original fragment; this existing datum test places the guide at 2500 on the new fragment.'),
)
rows = []
for origin, identifier, tests, reason in selections:
    original = json.loads((AUDIT / origin).read_text())
    row = {key: original[key] for key in ('file', 'old', 'new', 'clause')}
    row.update(id=identifier, binary='bridge', tests=tests,
               original_receipt=origin, reason=reason,
               source_sha256=sha(ROOT / row['file']))
    text = (ROOT / row['file']).read_text()
    assert text.count(row['old']) == 1, identifier
    row['line'] = text[:text.index(row['old'])].count('\n') + 1
    row['test_sha256'] = {}
    for method in tests:
        module, cls, name = method.rsplit('.', 2)
        path = ROOT / (module.replace('.', '/') + '.py')
        tree = ast.parse(path.read_text())
        assert any(isinstance(c, ast.ClassDef) and c.name == cls and
                   any(isinstance(m, ast.FunctionDef) and m.name == name for m in c.body)
                   for c in tree.body), method
        row['test_sha256'][str(path.relative_to(ROOT))] = sha(path)
    rows.append(row)
(HERE / 'bridge-definitions.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
print(json.dumps([{'id': row['id'], 'line': row['line'], 'tests': row['tests']} for row in rows], ensure_ascii=False))
