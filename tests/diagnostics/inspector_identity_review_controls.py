#!/usr/bin/env python3
"""Synthetic controls for the diagnostic identity annotator, not App evidence."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path


STAGE = Path(__file__).resolve().parent
A = '11111111-1111-4111-8111-111111111111'
B = '22222222-2222-4222-8222-222222222222'
C = '33333333-3333-4333-8333-333333333333'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def document(tokens, fixed, source_sha, extra=None):
    fields = []
    for index, token in enumerate(tokens):
        value = 'reference:' + token
        fields.append({'key': '#choice' + str(index), 'path': 'select:nth-child(' + str(index + 1) + ')',
                       'tag': 'SELECT', 'type': 'select-one', 'name': 'choice' + str(index),
                       'value': value, 'selected': [{'value': value, 'label': '選項 ' + str(index)}]})
    state = {'panes': [{'key': '#synthetic-control', 'fields': fields}]}
    identity = {'fixed': 'unrelated:' + fixed} if fixed else {}
    if extra:
        identity['added'] = 'extra:' + extra
    return {'sourceSHA256': source_sha, 'syntheticAnalysisControl': True, 'traces': [
        {'key': 'synthetic-token-control', 'before': copy.deepcopy(state), 'after': copy.deepcopy(state),
         'identity': identity}]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--helper', type=Path, default=STAGE / 'inspector_scoped_characterization.cjs',
                        help='Exact comparator helper; an archived artifact copy may be supplied.')
    parser.add_argument('--legacy-classifier', type=Path,
                        help='Optional archived v1 annotator, solely to reproduce its fixed-target counterexample.')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    classifier_path = STAGE / 'classify_identity_differences.py'
    classifier = load(classifier_path, 'identity_v2')
    legacy = load(args.legacy_classifier.resolve(), 'identity_v1') if args.legacy_classifier else None
    helper = args.helper.resolve()
    helper_bytes = helper.read_bytes()
    helper_sha = hashlib.sha256(helper_bytes).hexdigest()
    cases = [
        ('valid-mapping-with-unrelated-fixed-token', [A], [B], C, None, True, 4, None),
        ('reject-collision-with-fixed-target', [A], [B], B, None, False, 0, 'many-to-one'),
        ('reject-collision-with-fixed-source', [A], [B], A, None, False, 0, 'one-to-many'),
        ('valid-permutation-with-unrelated-fixed-token', [A, B], [B, A], C, None, True, 8, None),
        ('reject-unpaired-uuid-path', [A], [B], None, B, False, 0, 'unpaired-uuid-occurrence'),
    ]
    records = []
    for name, old_tokens, new_tokens, fixed, added, expected_valid, expected_identity, expected_conflict in cases:
        directory = out / name
        directory.mkdir()
        before, after = directory / 'before.json', directory / 'after.json'
        before.write_text(json.dumps(document(old_tokens, fixed, helper_sha), ensure_ascii=False) + '\n')
        after.write_text(json.dumps(document(new_tokens, fixed, helper_sha, added), ensure_ascii=False) + '\n')
        (directory / 'inspector_scoped_characterization.source.cjs').write_bytes(helper_bytes)
        stats = classifier.classify(before, after, directory / 'review')
        review = json.loads((directory / 'review/identity-review.json').read_text())
        exact = json.loads((directory / 'review/exact-comparator.json').read_text())
        assert stats['helperMatches'] and stats['exactComparatorExit'] == 1 and exact['changes'], name
        assert review['acceptance'] is False, name
        assert stats['mappingValid'] is expected_valid, (name, stats)
        assert stats['identityDifferenceCount'] == expected_identity, (name, stats)
        if expected_valid:
            assert stats['residualDifferenceCount'] == 0, name
        else:
            assert stats['residualDifferenceCount'] == stats['exactDifferenceCount'], name
            assert expected_conflict in {item['kind'] for item in review['mappingConflicts']}, name
        records.append({'case': name, 'passed': True, **stats,
                        'conflictKinds': sorted({item['kind'] for item in review['mappingConflicts']})})
        if legacy is not None and name == 'reject-collision-with-fixed-target':
            old_stats = legacy.classify(before, after, directory / 'legacy-v1-review')
            assert old_stats['mappingValid'] is True and old_stats['identityDifferenceCount'] == 4, old_stats
            records[-1]['legacyCounterexampleReproduced'] = old_stats
    result = {'schema': 'geometry-inspector-identity-annotator-controls/1',
              'syntheticAnalysisControlsOnly': True, 'appAcceptance': False,
              'helperSHA256': helper_sha,
              'classifierSHA256': hashlib.sha256(classifier_path.read_bytes()).hexdigest(),
              'passed': len(records), 'cases': records}
    (out / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
