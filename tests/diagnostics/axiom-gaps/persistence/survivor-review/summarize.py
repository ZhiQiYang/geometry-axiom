"""Validate and normalize completed survivor reviews, never prepared mutations."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
write = lambda p, v: p.write_text(json.dumps(v, ensure_ascii=False, indent=2) + '\n')
rows = []
for relative, clause, original, explanation in (
    ('bridge/REVIEW_B_GUIDE/result.json', 'D6', 'scoped-core/B_GUIDE/result.json',
     'Original rectangle/rectangle-hole scene has one crossing pair per ring, so i+=4 and i+=2 agree for that input. Existing comb-hole oracle reaches multiple pairs and fails both queried geometry and actual guide segments.'),
    ('bridge/REVIEW_B_REBIND/result.json', 'R13', 'scoped-core/B_REBIND/result.json',
     'Original positive scene retains its guide in the old fragment; original negative scene rejects before insertion. Existing datum test at position 2500 exercises the new fragment and is incorrectly rejected by the mutant.'),
    ('i7/REVIEW_I7_VISIBLE_NOT_EXISTENCE/result.json', 'I7', None,
     'B_GUIDE clipping completeness directly covers D6. This separate actual-evaluator mutation reinstates a forbidden host range restriction and tests I7 existence of hidden guides.'),
):
    p = HERE / relative
    r = json.loads(p.read_text())
    assert r['verdict'] == 'killed'
    assert [r[x]['exit_code'] for x in ('baseline', 'mutant', 'restored')] == [0, 1, 0]
    assert r['source_closure_sha256'] == r['restored_source_closure_sha256']
    assert r['baseline_binary_sha256'] != r['mutant_binary_sha256']
    for phase in ('baseline', 'mutant', 'restored'):
        receipt = r[phase]
        result = receipt['result']
        assert not result['errors'] and not result['skipped']
        for stream in ('stdout', 'stderr'):
            assert sha(p.parent / receipt[stream]) == receipt[stream + '_sha256']
    assert all(f['kind'] == 'assertion' for f in r['mutant']['result']['failures'])
    rows.append({
        'id': r['id'], 'clause': clause, 'file': r['file'], 'old': r['old'], 'new': r['new'],
        'tests': r['tests'], 'verdict': 'killed_existing', 'actual_exits': [0, 1, 0],
        'receipt': relative, 'receipt_sha256': sha(p), 'source_patches': r['source_patches'],
        'original_receipt': original, 'interpretation': explanation,
        'scope': 'Only the stated unchanged existing assertions; private complete actual bridge source closure at O0.',
    })

native = HERE / 'M140-existing-native'
parent = json.loads((native / 'result.json').read_text())
assert parent['unittest_success'] and parent['all_controls_count'] == 11
controls = json.loads((native / 'control-results.json').read_text())
for control, identifier, clause, original, explanation in (
    ('partial-admission', 'REVIEW_M140', 'I19', 'scoped-bridge/M140/result.json',
     'The original selected Python method compiles its own original product objects and never executes the mutated bridge. The unchanged native source-control method compiles this exact mutation and kills it at positive-contact-without-new-minimum.'),
    ('revalidate-partial', 'REVIEW_R6_REVALIDATE', 'R6', None,
     'Separate R6(e) W revalidation obligation, covered by the already-existing actual-source control at r6e-accepts-partial-without-fullwidth-recheck. This is not inferred from the I19 classification control.'),
):
    c = next(c for c in controls if c['control'] == control)
    assert sha(ROOT / c['file']) == c['source_sha256'] == c['private_source_sha256']
    assert c['mutant_source_sha256'] != c['source_sha256']
    assert [e['actual_exit'] for e in c['native_execution']] == [0, 1, 0]
    folder = native / control
    folder.mkdir(exist_ok=True)
    for event in c['native_execution']:
        phase = event['phase']
        for stream in ('stdout', 'stderr'):
            (folder / (phase + '.' + stream)).write_text(event[stream])
        receipt = {k: v for k, v in event.items() if k not in ('stdout', 'stderr')}
        receipt.update({stream + '_sha256': sha(folder / (phase + '.' + stream)) for stream in ('stdout', 'stderr')})
        write(folder / (phase + '.command.json'), receipt)
    summary = {**c, 'id': identifier, 'clause': clause, 'actual_exits': [0, 1, 0],
               'source_and_tests_sha256': parent['source_and_tests_sha256'],
               'all_controls_receipt': '../control-results.json',
               'native_capture_mode': 'Original subprocess UTF-8 text stdout/stderr, preserved by existing record_native_execution hook; extracted without editing.',
               'restoration': 'The existing method runs the original linked executable again after the separate mutant executable. The original private source is unchanged and compared byte-for-byte.',
               'scope': 'Actual isolated W public native API, compiled from product sources with the original native harness and unchanged assertions; not DSL/load/rebuild reachability.',
               'original_receipt': original, 'interpretation': explanation}
    write(folder / 'result.json', summary)
    rows.append({**summary, 'receipt': str((folder / 'result.json').relative_to(HERE)),
                 'receipt_sha256': sha(folder / 'result.json')})
write(HERE / 'results.json', rows)
print(json.dumps([{'id': r['id'], 'clause': r['clause'], 'verdict': r['verdict'],
                   'actual_exits': r['actual_exits']} for r in rows], ensure_ascii=False))
