#!/usr/bin/env python3
"""Preserve raw per-run exact diffs, then annotate identity evidence separately.

This scratch analysis never changes the test comparator, source traces, or test
exit codes. Control mode only compares runs whose driver bytes are identical.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def driver_hash(run_dir):
    for name in ['report.json', 'inventory.json']:
        path = run_dir / name
        if path.exists():
            document = read(path)
            if isinstance(document, dict):
                for key in ['testSHA256', 'sourceSHA256', 'sourceSha256']:
                    if key in document:
                        return document[key]
    raise ValueError('Missing driver SHA: ' + str(run_dir))


def result_index(report):
    result = {}
    for row in report['results']:
        if row['id'] in result:
            raise ValueError('Duplicate result id: ' + row['id'])
        result[row['id']] = row
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--mode', choices=['control', 'candidate'], required=True)
    args = parser.parse_args()
    before, after, out = args.before.resolve(), args.after.resolve(), args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError('Refusing to overwrite analysis evidence: ' + str(out))
    manifests = [read(root / 'runs.source.json') for root in [before, after]]
    if manifests[0] != manifests[1]:
        raise ValueError('Run manifests differ; compare their changes before running this analysis.')
    manifest = manifests[0]
    manifest_ids = [run['id'] for run in manifest['runs']]
    if len(manifest_ids) != len(set(manifest_ids)):
        raise ValueError('Duplicate manifest id.')
    reports = [read(root / 'report.json') for root in [before, after]]
    indices = [result_index(report) for report in reports]
    for index, root in zip(indices, [before, after]):
        if set(index) != set(manifest_ids):
            raise ValueError('Incomplete or extra run result set: ' + str(root))
    product_same = reports[0]['source_sha256'] == reports[1]['source_sha256']
    if args.mode == 'control' and not product_same:
        raise ValueError('Control comparison requires identical recorded product JS hashes.')
    classifier_path = Path(__file__).with_name('classify_identity_differences.py')
    spec = importlib.util.spec_from_file_location('identity_classifier', classifier_path)
    classifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(classifier)
    out.mkdir(parents=True, exist_ok=True)
    for source in [Path(__file__), classifier_path]:
        (out / source.name).write_bytes(source.read_bytes())
    compared, excluded, issues = [], [], []
    for run in manifest['runs']:
        run_id = run['id']
        left, right = before / run_id, after / run_id
        try:
            hashes = [driver_hash(root) for root in [left, right]]
            if hashes[0] != hashes[1]:
                row = {'id': run_id, 'beforeDriverSHA256': hashes[0], 'afterDriverSHA256': hashes[1]}
                if args.mode == 'control':
                    excluded.append({**row, 'reason': 'Driver bytes changed; not in the identical-operation control group.'})
                    continue
                raise ValueError('Candidate driver bytes differ: ' + json.dumps(row))
            trace_paths = [root / 'inspector-characterization.json' for root in [left, right]]
            for root, path in zip([left, right], trace_paths):
                document = read(path)
                if not document.get('traces'):
                    raise ValueError('Empty trace file: ' + str(path))
                helper = root / 'inspector_scoped_characterization.source.cjs'
                if digest(helper) != document.get('sourceSHA256'):
                    raise ValueError('Archived helper hash differs from trace: ' + str(helper))
            stats = classifier.classify(*trace_paths, out / run_id)
            exact = read(out / run_id / 'exact-comparator.json')
            review = read(out / run_id / 'identity-review.json')
            compared.append({'id': run_id, 'driverSHA256': hashes[0],
                'beforeExit': indices[0][run_id]['exit'], 'afterExit': indices[1][run_id]['exit'],
                'beforeStates': exact['beforeStates'], 'afterStates': exact['afterStates'],
                'unchangedStates': exact['unchangedStates'], 'changedStates': len(exact['changes']),
                **stats, 'mappingPairs': len(review['mapping']),
                'mappingConflicts': len(review['mappingConflicts'])})
            if not stats['helperMatches']:
                issues.append({'id': run_id, 'error': 'Before/after archived helper sources differ.'})
        except Exception as error:
            issues.append({'id': run_id, 'error': type(error).__name__ + ': ' + str(error)})
    sums = {key: sum(row[key] for row in compared) for key in [
        'beforeStates', 'afterStates', 'unchangedStates', 'changedStates',
        'exactDifferenceCount', 'identityDifferenceCount', 'residualDifferenceCount']}
    summary = {'schema': 'geometry-inspector-cross-census-review/1', 'mode': args.mode,
        'before': str(before), 'after': str(after), 'out': str(out),
        'beforeReportSHA256': digest(before / 'report.json'),
        'afterReportSHA256': digest(after / 'report.json'),
        'analysisSourceSHA256': digest(Path(__file__)),
        'identityClassifierSourceSHA256': digest(classifier_path),
        'recordedProductJSSourcesEqual': product_same, 'manifestRuns': len(manifest_ids),
        'comparedRuns': len(compared), 'excludedChangedDriverRuns': len(excluded),
        'issues': issues, 'totals': sums, 'runs': compared, 'excluded': excluded,
        'comparisonComplete': not issues and len(compared) + len(excluded) == len(manifest_ids),
        'exactAllEqual': not issues and bool(compared) and all(row['exactComparatorExit'] == 0 for row in compared),
        'acceptance': False,
        'interpretation': 'Analysis only. Exact comparator evidence stays unchanged. Identity annotations and every residual require review.'}
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: summary[key] for key in ['mode', 'comparedRuns', 'excludedChangedDriverRuns', 'comparisonComplete', 'totals', 'issues']}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
