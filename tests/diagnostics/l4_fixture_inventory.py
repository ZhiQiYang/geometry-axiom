#!/usr/bin/env python3
"""Read-only inventory of registry-coupled fixtures (issue #536 L4).

This is a conservative source scanner, not an acceptance gate. Every match is
reported with its evidence; fixed historical oracles are explicitly separated
from live-universe subtraction lists. Git objects are read without lazy fetch.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from functools import lru_cache


ARCHIVES = ('evidence/', 'tests/evidence/', 'tests/release-evidence/',
            'geometry-web/docs/screens/', '.github/evidence/',
            'tests/registry-evidence/', 'tests/native_shard_evidence/',
            'geometry-web/canvas_cost_evidence/')
EXTENSIONS = {'.py', '.js', '.cjs', '.mjs', '.ts', '.tsx', '.jsx', '.json',
              '.sh', '.bash', '.ps1', '.yml', '.yaml', '.c', '.h', '.cc', '.cpp'}
CONTEXT = re.compile(r'ADDED_SUITES|MUTANTS|native_shard|native_registry|canvas_registry|canvas_shards|'
                     r'cdp_sections|golden\.sections|registeredBeforeTouch|'
                     r'\.sections\.(?:P|R)\d+|HISTORY_EXACT|HISTORICAL_\d+|LEGACY_COUNTS|fragment_additions')
SIGNAL = re.compile(r'ADDED_SUITES|fragment_additions|HISTORY_EXACT|LEGACY_COUNTS|'
                    r'HISTORICAL_(?:\d+|.*(?:BUDGET|REGISTRY|COUNT))|'
                    r'COMPLETE_UNION|BRIDGE_IDS_EXACT|registeredBeforeTouch|'
                    r'delete\s+\w+\.sections|filter\([^\n]*(?:P|R)\d+|legacyView|'
                    r'assert(?:Equal|\.equal|\.deepEqual).*\b(?:len|length|total)\b')
JS_BLOCK = re.compile(r'^(?:\s*(?:const|let)\s+\w+\s*=\s*)?'
                      r'(?:(?:async\s+)?function\s+(\w+)\s*\(|'
                      r'(?:test|it)\s*\(\s*([\'\"])(.*?)\2)', re.M)


def scopes(path: str, text: str) -> list[dict]:
    """AST ranges for Python; named declaration ranges for JS, never eval."""
    lines = text.splitlines()
    entries = []
    if path.endswith('.py'):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return [{'scope': '<unparsed>', 'line': 1, 'end_line': len(lines), 'text': text}]
        def visit(nodes, prefix=''):
            for node in nodes:
                if isinstance(node, ast.ClassDef):
                    visit(node.body, prefix + node.name + '.')
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    entries.append((node.lineno, node.end_lineno, prefix + node.name))
        visit(tree.body)
    elif path.endswith(('.js', '.cjs', '.mjs', '.ts', '.tsx', '.jsx')):
        matches = list(JS_BLOCK.finditer(text))
        for index, match in enumerate(matches):
            start = text.count('\n', 0, match.start()) + 1
            end = text.count('\n', 0, matches[index + 1].start()) if index + 1 < len(matches) else len(lines)
            entries.append((start, end, match.group(1) or 'test:' + match.group(3)))
    result = []
    covered = set()
    for start, end, name in sorted(entries):
        result.append({'scope': name, 'line': start, 'end_line': end,
                       'text': '\n'.join(lines[start - 1:end])})
        covered.update(range(start, end + 1))
    # Preserve declaration line numbers by blanking method bodies, not joining
    # the remaining lines. This also catches module-scope subtraction lists.
    module = '\n'.join('' if i in covered else line for i, line in enumerate(lines, 1))
    result.insert(0, {'scope': '<module>', 'line': 1, 'end_line': len(lines), 'text': module})
    return result


def classify(block: str) -> str:
    if ('MUTANTS' in block and
            re.search(r'COMPLETE_UNION|BRIDGE_IDS_EXACT|m\[.id.\]\s+not\s+in', block)):
        return 'mutable_mutation_universe'
    if re.search(r'for\s*\([^\n]*\[[^\n]*[\'\"]P\d+', block) and re.search(r'delete\s+\w+\.sections', block):
        return 'mutable_canvas_subtraction'
    if re.search(r'delete\s+\w+\.sections\.(?:P|R)\d+', block):
        return 'explicit_canvas_projection_review'
    if 'ADDED_SUITES' in block and (re.search(r'-\s*\w+_ADDED_SUITES', block) or 'fragment_additions' in block):
        return 'mutable_native_subtraction'
    if 'ADDED_SUITES' in block:
        return 'fixed_named_native_cohort'
    return 'historical_or_registry_guard_review'


def scan_source(path: str, text: str) -> list[dict]:
    if not CONTEXT.search(text):
        return []
    found = []
    for block in scopes(path, text):
        if not CONTEXT.search(block['text']):
            continue
        matches = []
        for offset, line in enumerate(block['text'].splitlines()):
            if SIGNAL.search(line):
                matches.append({'line': block['line'] + offset, 'text': line.strip()})
        if not matches:
            continue
        found.append({'path': path, 'scope': block['scope'],
                      'line': matches[0]['line'], 'end_line': block['end_line'],
                      'scope_start_line': block['line'], 'kind': classify(block['text']),
                      'matches': matches, 'source_sha256': hashlib.sha256(text.encode()).hexdigest()})
    return found


def is_source(path: str) -> bool:
    return Path(path).suffix in EXTENSIONS and not path.startswith(ARCHIVES) and '/vendor/' not in path


class Repository:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0')
        self.missing = {}

    def git(self, *args, optional=False):
        run = subprocess.run(['git', '-c', 'core.quotePath=false', *args], cwd=self.root,
                             env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if run.returncode:
            if optional:
                return None
            raise ValueError('L4_INVENTORY_GIT: ' + ' '.join(args) + ': ' + run.stderr.decode('utf-8', 'replace'))
        return run.stdout.decode('utf-8')

    @lru_cache(maxsize=1024)
    def read(self, ref, path):
        result = self.git('show', ref + ':' + path, optional=True)
        if result is None:
            entry = self.git('ls-tree', '-z', ref, '--', path, optional=True)
            if entry is None:
                # A root commit has no first parent; otherwise a missing tree
                # is not evidence that a path never existed.
                if not (ref.endswith('^') and self.git('show', '-s', '--format=%P', ref[:-1], optional=True) == '\n'):
                    self.missing[(ref, path)] = {'ref': ref, 'path': path, 'reason': 'tree-unavailable'}
            elif entry:
                metadata = entry.split('\t', 1)[0].split()
                self.missing[(ref, path)] = {'ref': ref, 'path': path,
                                             'blob': metadata[-1], 'reason': 'blob-unavailable'}
        return result

    def files(self, ref):
        return sorted(self.git('ls-tree', '-rz', '--name-only', ref).split('\0')[:-1])

    def history(self, ref, path, since, until):
        if self.git('rev-parse', '--is-shallow-repository').strip() == 'true':
            return {'status': 'incomplete-shallow', 'file_changes': None, 'commits': None}
        output = self.git('log', '--no-merges', '--format=%H', '--since=' + since,
                          '--until=' + until, ref, '--', path)
        commits = output.splitlines()
        return {'status': 'complete', 'file_changes': len(commits), 'commits': commits}

    def scope_changes(self, path, scope, commits):
        changed = []
        unavailable = False
        def body(ref):
            nonlocal unavailable
            source = self.read(ref, path)
            unavailable = unavailable or (ref, path) in self.missing
            if source is None:
                return None
            return next((x['text'] for x in scopes(path, source) if x['scope'] == scope), None)
        for commit in commits:
            if body(commit) != body(commit + '^'):
                changed.append(commit)
        return None if unavailable else changed


def validate_window(since, until):
    try:
        start, end = (datetime.fromisoformat(value.replace('Z', '+00:00')) for value in (since, until))
    except ValueError as exc:
        raise ValueError('L4_INVENTORY_EXPLICIT_DATE_WINDOW') from exc
    if start.tzinfo is None or end.tzinfo is None or start >= end:
        raise ValueError('L4_INVENTORY_EXPLICIT_DATE_WINDOW')


def build_inventory(repo, ref, since, until, prs=()):
    validate_window(since, until)
    resolved = repo.git('rev-parse', '--verify', ref + '^{commit}').strip()
    paths = repo.files(resolved)
    candidates, failures = [], []
    source_paths = [p for p in paths if is_source(p)]
    for path in source_paths:
        text = repo.read(resolved, path)
        if text is None:
            failures.append({'ref': resolved, 'path': path, 'reason': 'blob-unavailable'})
            continue
        candidates.extend(scan_source(path, text))
    histories = {}
    for path in sorted({row['path'] for row in candidates}):
        histories[path] = repo.history(resolved, path, since, until)
    for row in candidates:
        history = histories[row['path']]
        row['history'] = {k: v for k, v in history.items() if k != 'commits'}
        if history['commits'] is not None:
            changed = repo.scope_changes(row['path'], row['scope'], history['commits'])
            row['history'].update(scope_changes=None if changed is None else len(changed), commits=changed)
            if changed is None:
                row['history']['status'] = 'scope-incomplete-blob'
        else:
            row['history'].update(scope_changes=None, commits=None)
    impacts = []
    for pr in sorted(prs, key=lambda x: x['number']):
        head = pr['head']
        if not re.fullmatch(r'[0-9a-f]{40}', head):
            raise ValueError('L4_INVENTORY_PR_FULL_SHA')
        merge_base = repo.git('merge-base', resolved, head, optional=True)
        if merge_base is None:
            impacts.append({**pr, 'status': 'unavailable-head-or-history', 'candidates': None})
            continue
        merge_base = merge_base.strip()
        changed = repo.git('diff', '--no-renames', '--name-only', merge_base, head, '--').splitlines()
        pr_rows = []
        pr_missing = False
        for path in sorted(p for p in changed if is_source(p)):
            source = repo.read(head, path)
            pr_missing = pr_missing or (head, path) in repo.missing
            if source is None:  # A deleted file is separately visible in the diff.
                continue
            before = repo.read(merge_base, path)
            before_missing = (merge_base, path) in repo.missing
            pr_missing = pr_missing or before_missing
            previous = {x['scope']: x['text'] for x in scopes(path, before or '')}
            current = {x['scope']: x['text'] for x in scopes(path, source)}
            for row in scan_source(path, source):
                row['changed_in_pr'] = None if before_missing else current.get(row['scope']) != previous.get(row['scope'])
                if row['changed_in_pr'] is not False:
                    pr_rows.append(row)
        impacts.append({**pr, 'status': 'partial-missing-blob' if pr_missing else 'read', 'merge_base': merge_base,
                        'changed_source_files': len([p for p in changed if is_source(p)]),
                        'candidates': pr_rows})
    return {'schema': 'geometry-l4-fixture-inventory/1', 'ref': resolved,
            'window': {'since': since, 'until': until, 'timezone': 'explicit offsets',
                       'counting': 'reachable non-merge commits; exact path, no rename following; scope text comparison against first parent'},
            'scan': {'tracked_files': len(paths), 'source_files': len(source_paths),
                     'source_types': {ext: sum(Path(p).suffix == ext for p in source_paths)
                                      for ext in sorted(EXTENSIONS)},
                     'archive_prefixes': list(ARCHIVES),
                     'archived_files_excluded': sum(p.startswith(ARCHIVES) for p in paths),
                     'classification': 'conservative source matches, requires semantic review; no acceptance decisions'},
            'read_failures': failures + sorted(repo.missing.values(), key=lambda x: (x['ref'], x['path'])),
            'candidates': candidates, 'file_histories': histories,
            'pull_requests': impacts}


def markdown(report):
    lines = ['# L4 夾具掃描', '', '`' + report['ref'] + '`', '',
             '計數：可達非 merge commits；檔案以精確路徑、函式以目前同名 scope 與首父內容比較。不把行號移動當函式改動；不追蹤改名。', '',
             '這是保守候選掃描，固定歷史金值與不可變名單不因命中而刪除。', '',
             '| 檔案:行 | scope | 類別 | 月內檔案／scope 改動 |',
             '|---|---|---|---|']
    for row in report['candidates']:
        h = row['history']
        lines.append(f"| {row['path']}:{row['line']} | {row['scope'].replace('|', '/')} | {row['kind']} | {h['file_changes']} / {h['scope_changes']} |")
    lines += ['', '## 在途 PR（只列實際改到候選 scope 者）', '', '| PR | head | 檔案:行／scope | 類別 |', '|---|---|---|---|']
    for pr in report['pull_requests']:
        if pr['status'] != 'read':
            reason = ('部分未確認：source blob 未取得' if pr['status'] == 'partial-missing-blob'
                      else '未確認：Git head/history 不可用')
            lines.append(f"| #{pr['number']} | {pr['head']} | {reason} | — |")
        for row in pr['candidates'] or []:
            lines.append(f"| #{pr['number']} | {pr['head']} | {row['path']}:{row['line']} / {row['scope'].replace('|', '/')} | {row['kind']} |")
    return '\n'.join(lines) + '\n'


def is_complete(report):
    """An unread PR or shallow history is a partial result, even without blobs."""
    return (not report['read_failures']
            and all(h['status'] == 'complete' for h in report['file_histories'].values())
            and all(pr['status'] == 'read' for pr in report['pull_requests']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--ref', required=True)
    parser.add_argument('--since', required=True)
    parser.add_argument('--until', required=True)
    parser.add_argument('--pr-snapshot', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    prs = json.loads(args.pr_snapshot.read_text()) if args.pr_snapshot else []
    report = build_inventory(Repository(args.root), args.ref, args.since, args.until, prs)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'inventory.json').write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    (args.out / 'inventory.md').write_text(markdown(report))
    print(json.dumps({'ref': report['ref'], 'complete': is_complete(report),
                      'source_files': report['scan']['source_files'],
                      'candidates': len(report['candidates']),
                      'kinds': dict(Counter(x['kind'] for x in report['candidates'])),
                      'prs_read': sum(p['status'] == 'read' for p in report['pull_requests']),
                      'prs_unavailable': [p['number'] for p in report['pull_requests'] if p['status'] != 'read'],
                      'read_failures': report['read_failures']}, ensure_ascii=False))
    return 0 if is_complete(report) else 1


if __name__ == '__main__':
    raise SystemExit(main())
