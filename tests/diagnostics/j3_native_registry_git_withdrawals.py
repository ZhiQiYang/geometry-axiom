"""逐一撤回 J3 Git 查詢守門；保留每階段原 stdout／stderr／exit。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'tests/native_registry.py'
CHECK = 'tests/test_j3_native_registry_git.py'
RETURN_GUARD = 'if result.returncode and not allow_nonzero:'
CASES = [
    ('P460_TREE_RETURN_CODE', RETURN_GUARD,
     "if result.returncode and not allow_nonzero and stage != 'ls-tree':",
     'GitProbeFailures.test_tree_failure_is_not_a_missing_path', 'P460_TREE_QUERY_FAILURE_NOT_ABSENCE'),
    ('P460_BATCH_BEFORE_RETURN_CODE', RETURN_GUARD,
     "if result.returncode and not allow_nonzero and stage != 'batch-check-before':",
     'GitProbeFailures.test_batch_before_fetch_failure_is_not_absence', 'P460_BATCH_BEFORE_FAILURE_NOT_ABSENCE'),
    ('P460_BATCH_AFTER_RETURN_CODE', RETURN_GUARD,
     "if result.returncode and not allow_nonzero and stage != 'batch-check-after':",
     'GitProbeFailures.test_batch_after_fetch_failure_is_not_absence', 'P460_BATCH_AFTER_FAILURE_NOT_ABSENCE'),
    ('P460_BATCH_COMPLETE_REPLY',
     "if len(lines) != len(blobs) or (query and not result.stdout.endswith('\\n')):",
     'if False:', 'GitProbeFailures.test_batch_reply_must_cover_each_requested_oid_once',
     'P460_BATCH_EXACT_OID_REPLY_REQUIRED'),
    ('P460_BATCH_OID_IDENTITY',
     "elif (len(fields) != 3 or fields[:2] != [oid, 'blob']\n              or not re.fullmatch(r'[0-9]+', fields[2])):",
     'elif False:', 'GitProbeFailures.test_batch_reply_must_cover_each_requested_oid_once',
     'P460_BATCH_EXACT_OID_REPLY_REQUIRED'),
    ('P460_UNAVAILABLE_CACHE', 'if previous is not None:', 'if False and previous is not None:',
     'GitProbeFailures.test_same_base_failure_does_not_repeat_git_queries', 'P460_FAILURE_CACHE_STOPS_REPEAT'),
    ('P460_PRESENT_PATH_READ',
     "result = _git_probe(root, revision, 'show', 'show', revision + ':' + path)",
     "result = _git(root, 'show', revision + ':' + path)",
     'GitProbeFailures.test_present_path_with_failed_show_is_not_absence', 'P460_PRESENT_PATH_READ_FAILURE_NOT_ABSENCE'),
    ('J3_HISTORICAL_ATTRIBUTES',
     "archive = _git_probe(root, sha, 'archive', '--attr-source=' + sha, 'archive',",
     "archive = _git_probe(root, sha, 'archive', 'archive',",
     'HistoricalArchive.test_archive_uses_historical_root_and_nested_attributes',
     'J3_ARCHIVE_HISTORICAL_EXPORT_IGNORE'),
]
DEADLINE = ('P460_SHARED_FETCH_DEADLINE',
    'if _FETCH_DEADLINE is None:', 'if True:',
    None, 'T33：commit 與 blob 補抓合計超過 30 秒')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--include-deadline', action='store_true')
    args = parser.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        parser.error('--out must be new or empty')
    args.out.mkdir(parents=True, exist_ok=True)
    original = SOURCE.read_bytes()
    rows = []
    try:
        for name, before, after, test, marker in CASES + ([DEADLINE] if args.include_deadline else []):
            old, new = before.encode(), after.encode()
            if original.count(old) != 1:
                raise AssertionError(name + ': withdrawal site is not unique')
            mutant = original.replace(old, new, 1)
            folder = args.out / name
            folder.mkdir()
            old_path, new_path = folder / 'original.py', folder / 'withdrawn.py'
            old_path.write_bytes(original)
            new_path.write_bytes(mutant)
            difference = subprocess.run(['git', 'diff', '--no-index', '--no-ext-diff', '--',
                str(old_path), str(new_path)], capture_output=True, check=False)
            if difference.returncode != 1:
                raise AssertionError(name + ': git diff did not describe the withdrawal')
            (folder / 'withdrawal.patch').write_bytes(difference.stdout)
            exits = []
            for phase, raw in (('before', original), ('withdrawn', mutant), ('restored', original)):
                SOURCE.write_bytes(raw)
                command = [sys.executable, '-B', CHECK, test] if test else [
                    sys.executable, '-B', 'tests/diagnostics/native_registry_fetch_deadline.py']
                started = time.monotonic()
                result = subprocess.run(command, cwd=ROOT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
                                        capture_output=True, timeout=60, check=False)
                elapsed = time.monotonic() - started
                for stream in ('stdout', 'stderr'):
                    (folder / (phase + '.' + stream)).write_bytes(getattr(result, stream))
                (folder / (phase + '.exit')).write_text(str(result.returncode) + '\n')
                text = (result.stdout + result.stderr).decode('utf-8', 'replace')
                row = {'id': name, 'phase': phase, 'argv': command, 'exit': result.returncode,
                       'elapsed_seconds': elapsed, 'marker': marker, 'source_sha256': sha(raw),
                       'stdout_bytes': len(result.stdout), 'stdout_sha256': sha(result.stdout),
                       'stderr_bytes': len(result.stderr), 'stderr_sha256': sha(result.stderr),
                       'formal_acceptance': False}
                rows.append(row)
                (args.out / 'report.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
                expected = 1 if phase == 'withdrawn' else 0
                if (result.returncode != expected or 'ERROR:' in text or 'skipped=' in text
                        or phase == 'withdrawn' and ('AssertionError' not in text or marker not in text)):
                    raise AssertionError(name + ': wrong phase result ' + phase + '\n' + text)
                exits.append(result.returncode)
            print(name + ': ' + '/'.join(map(str, exits)), flush=True)
    finally:
        SOURCE.write_bytes(original)
        if SOURCE.read_bytes() != original:
            raise AssertionError('P460_WITHDRAWAL_RESTORE_BYTES')
    print(json.dumps({'formal_acceptance': False, 'withdrawals': len(rows) // 3,
                      'source_sha256': sha(original), 'restored': True}))


if __name__ == '__main__':
    main()
