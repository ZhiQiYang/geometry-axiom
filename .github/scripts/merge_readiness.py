"""L3：唯讀合流樹觀察。observed 不是通過收據，也不是合併核可。"""
from __future__ import annotations
import argparse
import ast
from collections import Counter
import difflib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

SCHEMA = 'geometry-merge-readiness/1'
DECLARATION = 'geometry-merge-readiness-declaration/1'
CHECK_IDS = ('scope', 'guards', 'derived', 'claims', 'stack', 'withdrawals', 'decisions')
SHA = re.compile(r'[0-9a-f]{40}\Z')
MAX_FILE_BYTES = 16 * 1024 * 1024  # 基底正典閱讀器本身約 7.6 MB。
MAX_TOTAL_BLOB_BYTES = 32 * 1024 * 1024
MAX_CHANGED_FILES = 1000
FROZEN = {'tests/mutants_results.json',
    'geometry-core/domain-decoupling/product-architecture-scan.json',
    'geometry-core/domain-decoupling/product-architecture-receipt.json',
    'geometry-core/domain-decoupling/PRODUCT-ARCHITECTURE.md'}
READER = 'geometry-guide/公理層-閱讀器.html'
LIMITATIONS = [
    '只報告，不取代 Geometry integration、正式收據、使用者核可或獨立終審。',
    '標題與內文的語意、斷言辨識力及鎖定決策的間接影響仍需人工判斷。',
    '靜態斷言位置數不等於實跑數；登錄 expected 不等於這次測試通過。',
    '輸出可重現不證明作者曾跑產生器；收據雜湊一致不證明執行歷史。',
    '疊片以可取得的 Git 歷史為限；cherry-pick 的語意回歸仍需審查。']

class InspectionError(ValueError):
    pass

def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise InspectionError('JSON 重複鍵：' + key)
            result[key] = value
        return result
    def bad_constant(value):
        raise InspectionError('JSON 不接受 ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def claims_digest(metadata):
    value = {'title': metadata.get('title', ''), 'body': metadata.get('body', '')}
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(',', ':')).encode('utf-8'))

def safe_path(path):
    return (isinstance(path, str) and bool(path) and not path.startswith(('/', '-'))
            and '\\' not in path and all(ord(c) >= 32 and ord(c) != 127 for c in path)
            and all(p not in ('', '.', '..') for p in path.split('/'))
            and PurePosixPath(path).as_posix() == path)

class Git:
    def __init__(self, root):
        self.root, self.cache = Path(root).resolve(), {}
        self.total_blob_bytes = 0

    def run(self, *args, allowed=(0,)):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('GIT_', 'GH_', 'GITHUB_'))}
        env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_NO_REPLACE_OBJECTS='1', GIT_TERMINAL_PROMPT='0')
        process = subprocess.run(
            ['git', '-c', 'core.hooksPath=' + os.devnull, '-c', 'core.quotePath=false',
             '-c', 'diff.external=', '--no-pager', *args], cwd=self.root, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, check=False)
        if process.returncode not in allowed:
            raise InspectionError('Git 讀取失敗：' + ' '.join(args[:2]) + '，結束碼 ' + str(process.returncode))
        return process

    def text(self, *args):
        return self.run(*args).stdout.decode('utf-8', 'strict').strip()

    def commit(self, value):
        if not isinstance(value, str) or not SHA.fullmatch(value):
            raise InspectionError('需要完整的 40 位小寫 commit SHA')
        if self.text('rev-parse', '--verify', value + '^{commit}') != value:
            raise InspectionError('commit 身分不符')
        return value

    def blob(self, ref, path):
        key = (ref, path)
        if key in self.cache:
            return self.cache[key]
        if not safe_path(path):
            raise InspectionError('不安全的 Git 路徑')
        item = self.run('ls-tree', '-z', ref, '--', path).stdout
        if not item:
            self.cache[key] = None
            return None
        mode, kind, rest = item.rstrip(b'\0').split(b' ', 2)
        oid, actual = rest.split(b'\t', 1)
        if actual.decode('utf-8') != path or kind != b'blob' or mode not in (b'100644', b'100755'):
            raise InspectionError('非一般檔案，未讀取：' + path)
        size = int(self.text('cat-file', '-s', oid.decode()))
        if size > MAX_FILE_BYTES:
            raise InspectionError('檔案超過觀察上限，未讀取：' + path)
        if self.total_blob_bytes + size > MAX_TOTAL_BLOB_BYTES:
            raise InspectionError('整批 blob 超過觀察上限，未讀取：' + path)
        value = self.run('cat-file', 'blob', oid.decode()).stdout
        self.total_blob_bytes += len(value)
        self.cache[key] = value
        return value

    def files(self, ref, prefix=''):
        args = ['ls-tree', '-r', '--name-only', '-z', ref]
        if prefix:
            args.extend(['--', prefix])
        return [x.decode('utf-8') for x in self.run(*args).stdout.split(b'\0') if x]

    def changed(self, base, merge):
        fields = self.run('diff', '--no-ext-diff', '--no-textconv', '--no-renames',
                          '--name-status', '-z', base, merge, '--').stdout.split(b'\0')
        if fields and fields[-1] == b'':
            fields.pop()
        if len(fields) % 2:
            raise InspectionError('Git 差異清單不完整')
        return [{'status': fields[i].decode('ascii'), 'path': fields[i + 1].decode('utf-8')}
                for i in range(0, len(fields), 2)]

    def ancestor(self, first, second):
        return self.run('merge-base', '--is-ancestor', self.commit(first), self.commit(second),
                        allowed=(0, 1)).returncode == 0

    def identity(self, ref, path):
        if not safe_path(path):
            raise InspectionError('不安全的 Git 路徑')
        raw = self.run('ls-tree', '-z', ref, '--', path).stdout
        if not raw:
            return None
        metadata, actual = raw.rstrip(b'\0').split(b'\t', 1)
        if actual.decode('utf-8') != path:
            raise InspectionError('Git 路徑身分不符')
        return metadata.decode('ascii')

def finding(code, message, path='', line=0, evidence=None):
    return {'code': code, 'path': path, 'line': line, 'message': message, 'evidence': evidence or {}}

def result(check_id, findings, incomplete=False, applicable=True):
    status = ('not_applicable' if not applicable else 'unverified' if incomplete
              else 'needs_review' if findings else 'observed')
    return {'id': check_id, 'status': status, 'findings': findings}

def declaration(body):
    matches = re.findall(r'(?m)^```merge-readiness[ \t]*\r?\n([\s\S]*?)^```[ \t]*\r?$', body)
    if not matches:
        return None, '沒有結構化宣告；自然語言的歧義留給人判讀。'
    if len(matches) != 1:
        return None, '結構化宣告必須恰有一份。'
    try:
        obj = unique_json(matches[0])
        allowed = {'schema', 'base', 'head', 'files', 'file_count', 'tests', 'withdrawals', 'decisions'}
        if type(obj) is not dict or obj.get('schema') != DECLARATION or set(obj) - allowed:
            raise InspectionError('宣告 schema 或鍵不符')
        for key in ('files', 'tests', 'withdrawals', 'decisions'):
            if key in obj and type(obj[key]) is not list:
                raise InspectionError(key + ' 必須是陣列')
        return obj, None
    except (ValueError, TypeError) as error:
        return None, '宣告無效：' + str(error)

def scope_check(changes, decl):
    out, declared = [], {}
    if decl is not None:
        for row in decl.get('files', []):
            if (type(row) is not dict or set(row) != {'path', 'reason'}
                    or not safe_path(row.get('path')) or not isinstance(row.get('reason'), str)
                    or not row['reason'].strip() or row['path'] in declared):
                out.append(finding('SCOPE_DECLARATION_INVALID', 'files 須逐檔給不重複路徑與理由。'))
                continue
            declared[row['path']] = row['reason']
    for row in changes:
        path = row['path']
        if path == '公理層.md':
            out.append(finding('SCOPE_AXIOM', '公理層有差異，須查使用者對全文的核可。', path))
        if path.startswith('.github/'):
            out.append(finding('SCOPE_GITHUB', 'CI／提示詞／證據路徑有差異，逐檔審查權限與歸屬。', path))
        if path == READER:
            out.append(finding('SCOPE_READER', '正典閱讀器有差異，須經正式同步與驗證。', path))
        if path not in declared:
            out.append(finding('SCOPE_UNDECLARED_FILE', '未在逐檔範圍宣告中找到；是否無關由人判讀。', path,
                               evidence={'status': row['status']}))
    actual = {x['path'] for x in changes}
    for path in sorted(set(declared) - actual):
        out.append(finding('SCOPE_DECLARED_BUT_UNCHANGED', '宣稱會改此檔，但合流差異沒有它。', path))
    return result('scope', out, incomplete=decl is None)

ASSERT = re.compile(r'\b(?:assert(?:[A-Z_a-z]\w*)?|CHECK|EXPECT\w*|check)\s*(?:\(|\b)')
GUARD = re.compile(r'assert|timeout|deadline|budget|golden|expected|sha256|sha1|hash|pin|skip|xfail|'
                   r'retired|equivalent|mutant|mutation|continue-on-error|if:\s*(?:false|never)|'
                   r'allow.?list|threshold|limit|count', re.I)

def guard_path(path):
    return (path.startswith(('tests/', '.github/')) or
            bool(re.search(r'test|spec|golden|registry|mutant|mutation|pin|expected', path, re.I)))

def json_leaves(value, prefix=()):
    if isinstance(value, dict):
        for key in sorted(value):
            yield from json_leaves(value[key], prefix + (key,))
    else:
        yield prefix, value

def guard_check(contents, read_errors):
    out, incomplete = [], False
    for path, error in read_errors.items():
        if guard_path(path):
            incomplete = True
            out.append(finding('GUARD_UNREADABLE', error, path))
    for path, (old, new) in contents.items():
        if not guard_path(path) or old is None:
            continue
        old_lines, new_lines = old.splitlines(), (new or '').splitlines()
        removed = Counter(x.strip() for x in old_lines) - Counter(x.strip() for x in new_lines)
        added = Counter(x.strip() for x in new_lines) - Counter(x.strip() for x in old_lines)
        for side, lines, counter in (('removed', old_lines, removed), ('added', new_lines, added)):
            for number, line in enumerate(lines, 1):
                normalized = line.strip()
                if counter[normalized] and GUARD.search(line):
                    counter[normalized] -= 1
                    if side == 'added' and ASSERT.search(line) and not re.search(r'skip|xfail|timeout|retired|equivalent|continue-on-error', line, re.I):
                        continue  # 新增普通斷言不是既有守門的減少；改寫的舊斷言仍逐條列出。
                    out.append(finding('GUARD_LINE_CHANGED', '守門相關原文有差異；放寬與否待審。', path,
                                       number, {'side': side, 'text': line[:1500]}))
        before = sum(bool(ASSERT.search(x)) for x in old_lines)
        after = sum(bool(ASSERT.search(x)) for x in new_lines)
        if after < before:
            out.append(finding('ASSERTION_SITES_DECREASED', '靜態斷言位置減少（不是執行次數）。', path,
                               evidence={'before': before, 'after': after}))
        if new is None:
            out.append(finding('GUARD_FILE_DELETED', '既有測試／守門檔被刪除。', path))
        if re.search(r'golden|byte.?pin|sha.?pin|mutant|mutation|skip', path, re.I):
            out.append(finding('GUARD_BASELINE_FILE_CHANGED', '基準檔 bytes 有變更，須逐項審查。', path,
                               evidence={'before': sha256(old.encode()), 'after': sha256((new or '').encode())}))
        if path.endswith('.json') and new is not None:
            try:
                old_map, new_map = dict(json_leaves(unique_json(old))), dict(json_leaves(unique_json(new)))
                for key, value in old_map.items():
                    after_value, label, code = new_map.get(key), '.'.join(key), None
                    if key not in new_map:
                        code = 'GUARD_JSON_REMOVED'
                    elif (type(value) in (int, float) and type(after_value) in (int, float)):
                        if re.search(r'timeout|deadline|budget|upper|max', label, re.I) and after_value > value:
                            code = 'GUARD_LIMIT_INCREASED'
                        elif re.search(r'assert|count|expected|minimum|min_', label, re.I) and after_value < value:
                            code = 'GUARD_COUNT_DECREASED'
                    elif value != after_value and re.search(r'golden|pin|sha|hash|skip|mutant|mutation|retired|equivalent', label, re.I):
                        code = 'GUARD_BASELINE_CHANGED'
                    if code:
                        out.append(finding(code, '既有守門資料有可逐值核對的變更。', path,
                                           evidence={'key': label, 'before': value, 'after': after_value}))
            except (ValueError, TypeError):
                incomplete = True
                out.append(finding('GUARD_JSON_UNPARSED', 'JSON 無法解析；不能宣稱守門沒有放寬。', path))
    return result('guards', out, incomplete)

def derived_path(path):
    return (path in FROZEN or path == READER or
            path.startswith(('.github/evidence/', 'geometry-guide/witness/', 'tests/native-costs.d/',
                             'tests/registry-evidence/', 'geometry-web/canvas-registry/',
                             'geometry-web/cdp_sections.d/', 'tests/suites.d/')))

def probe_command_valid(command):
    if type(command) is not dict:
        return False
    argv = command.get('argv')
    return (type(argv) is list and bool(argv)
            and all(isinstance(arg, str) and '\0' not in arg and '\n' not in arg for arg in argv)
            and type(command.get('rc')) is int and command['rc'] == 0
            and command.get('timeout') is False
            and command.get('truncated', False) is False
            and all(isinstance(command.get(key), str)
                    and re.fullmatch(r'[0-9a-f]{64}', command[key])
                    for key in ('stdout_sha256', 'stderr_sha256')))

def derived_check(changes, contents, probes, base, head, merge, merge_tree):
    targets = [x['path'] for x in changes if derived_path(x['path'])]
    out, missing, proofs = [], False, {}
    identity = (isinstance(probes, dict) and probes.get('schema') == 'geometry-merge-readiness-probe/1'
                and all(probes.get(key) == value for key, value in
                        (('base', base), ('head', head), ('merge', merge), ('merge_tree', merge_tree), ('tool_base', base))))
    if identity and type(probes.get('groups')) is list:
        for group in probes.get('groups', []):
            if type(group) is not dict or type(group.get('outputs')) is not list:
                continue
            commands = group.get('commands', [])
            valid = type(commands) is list and bool(commands) and all(probe_command_valid(c) for c in commands)
            for output in group.get('outputs', []):
                if type(output) is not dict or not safe_path(output.get('path')):
                    continue
                path = output.get('path')
                if path in proofs:
                    proofs[path] = None
                elif valid and not group.get('tool_changes'):
                    proofs[path] = (group, output)
    for path in targets:
        if path in FROZEN:
            out.append(finding('DERIVED_FROZEN_CHANGED', 'AGENTS 固定歷史 bytes 被改；應走候選採入。', path))
        proof = proofs.get(path)
        if proof:
            group, output = proof
            actual = contents.get(path, (None, None))[1]
            after = output.get('after')
            equal = (actual is not None and output.get('equal') is True
                     and type(after) is dict and output.get('before') == after
                     and type(after.get('bytes')) is int
                     and after.get('bytes') == len(actual.encode('utf-8'))
                     and after.get('sha256') == sha256(actual.encode('utf-8')))
            if group.get('status') == 'reproduced' and equal:
                out.append(finding('DERIVED_REPRODUCED', '此樹與可信產生器輸出 bytes 相同；執行歷史另驗。', path,
                                   evidence=output))
                continue
            if group.get('status') == 'validated':
                out.append(finding('DERIVED_VALIDATED', '原工具驗了現有證據；沒有重新量測／重跑產生器。', path,
                                   evidence={'probe_status': 'validated', 'commands': group['commands']}))
                missing = True
                continue
            if group.get('status') == 'different':
                out.append(finding('DERIVED_REPRODUCTION_DIFFERS', '正式工具重現後 bytes 不同；不能逕稱是手寫。', path,
                                   evidence=output))
        missing = True
        out.append(finding('DERIVED_REPRODUCTION_UNVERIFIED', '缺少此合流樹與可信工具綁定的成功重現。', path))
    answer = result('derived', out, missing, bool(targets))
    if targets and not missing and all(x['code'] == 'DERIVED_REPRODUCED' for x in out):
        answer['status'] = 'observed'
    return answer

def registry_rows(git, ref):
    rows = {}
    for prefix in ('tests/suites.d/', 'geometry-web/cdp_sections.d/'):
        for path in git.files(ref, prefix):
            if not path.endswith('.json'):
                continue
            row = unique_json(git.blob(ref, path))
            if not isinstance(row, dict):
                raise InspectionError('登錄片段不是物件')
            name = row.get('name', row.get('id'))
            if isinstance(name, str):
                if name in rows:
                    raise InspectionError('登錄身分重複：' + name)
                rows[name] = (path, row.get('expected', row.get('assertions')))
    return rows

def claims_check(git, base, head, merge, metadata, decl, decl_error, changes):
    out, incomplete = [], False
    if decl_error:
        incomplete = True
        out.append(finding('CLAIMS_DECLARATION_UNVERIFIED', decl_error))
    if decl is not None:
        for name, actual in (('base', base), ('head', head)):
            if decl.get(name) != actual:
                out.append(finding('CLAIM_' + name.upper() + '_MISMATCH', '宣告與實際完整 SHA 不符。',
                                   evidence={'declared': decl.get(name), 'actual': actual}))
        count = decl.get('file_count')
        if type(count) is not int or count != len(changes):
            out.append(finding('CLAIM_FILE_COUNT_MISMATCH', '宣稱檔數與 main→合流樹差異不符。',
                               evidence={'declared': count, 'actual': len(changes)}))
        tests = decl.get('tests', [])
        if tests:
            try:
                rows = registry_rows(git, merge)
                for item in tests:
                    if type(item) is not dict or set(item) != {'suite', 'expected'} or not isinstance(item['suite'], str):
                        out.append(finding('CLAIM_TESTS_INVALID', '每個 tests 項只含 suite 與 expected。'))
                        continue
                    row = rows.get(item['suite'])
                    actual = row[1] if row else None
                    if type(item['expected']) is int and isinstance(actual, dict):
                        actual = actual.get('count')
                    if row is None or actual != item['expected']:
                        out.append(finding('CLAIM_TEST_COUNT_MISMATCH', '宣稱與合流樹登錄值不符。',
                                           row[0] if row else '', evidence={'declared': item,
                                                                            'actual': actual}))
            except (InspectionError, ValueError, TypeError) as error:
                incomplete = True
                out.append(finding('CLAIM_TEST_COUNT_UNVERIFIED', str(error)))
    # 舊正文可抓明確的本次 SHA 標籤；歷史引文不自動當作目前宣稱。
    for number, line in enumerate(metadata.get('body', '').splitlines(), 1):
        match = re.match(r'\s*(?:[-*]\s*)?(?:當前|目前|本次|Current)?\s*(base|head|基底|main)\s*[:：=]\s*`?([0-9a-f]{7,40})\b', line, re.I)
        if match:
            actual = head if match[1].lower() == 'head' else base
            if not actual.startswith(match[2].lower()):
                out.append(finding('CLAIM_PROSE_SHA_MISMATCH', '正文的明確 SHA 標籤不符。', line=number,
                                   evidence={'declared': match[2], 'actual': actual}))
        if re.search(r'\d[\d,]*\s*(?:tests?|assertions?|項測試|項斷言|條斷言)', line, re.I):
            incomplete = True
            out.append(finding('CLAIM_PROSE_TESTS_UNVERIFIED', '自然語言的實跑數無法由靜態位置數認證。',
                               line=number, evidence={'text': line[:1500]}))
    return result('claims', out, incomplete)

def stack_check(git, base, head, merge, metadata, contents, changes):
    out, incomplete = [], False
    try:
        if git.text('rev-parse', '--is-shallow-repository') == 'true':
            incomplete = True
            out.append(finding('STACK_SHALLOW_HISTORY', '歷史不完整，未發現不能當作沒有舊疊片。'))
        common = git.text('merge-base', base, head)
        for peer in metadata.get('open_prs', []):
            if peer.get('number') == metadata.get('number'):
                continue
            current = peer.get('head_sha')
            if not current or git.ancestor(current, head):
                continue
            for old in reversed(peer.get('commits', [])):
                old = old.get('sha') if isinstance(old, dict) else old
                if old != current and git.ancestor(old, head) and not git.ancestor(old, base):
                    out.append(finding('STACK_OLD_PEER_HEAD', '包含在途 PR 的舊提交，尚未包含其目前 head。',
                                       evidence={'pr': peer['number'], 'included': old, 'current': current}))
                    break
            if peer.get('history_complete') is False:
                incomplete = True
                out.append(finding('STACK_PEER_HISTORY_INCOMPLETE', '在途 PR 歷史已截斷，不能排除其他舊疊片。',
                                   evidence={'pr': peer['number']}))
        for change in changes:
            path = change['path']
            old_id, base_id, merge_id = (git.identity(ref, path) for ref in (common, base, merge))
            if old_id != base_id and merge_id == old_id:
                out.append(finding('MAIN_FIX_REVERTED', '此路徑覆回共同祖先的內容或不存在狀態，抹去 main 的改動。', path,
                                   evidence={'merge_base': common, 'ancestor': old_id, 'main': base_id, 'merge': merge_id}))
                continue
            base_text, merge_text = contents.get(path, (None, None))
            raw = git.blob(common, path)
            if raw is None or base_text is None or merge_text is None:
                continue
            old = raw.decode('utf-8')
            if old != base_text and merge_text == old:
                out.append(finding('MAIN_FIX_REVERTED', '此檔把 main 相對共同祖先的全部改動覆回舊 bytes。', path,
                                   evidence={'merge_base': common}))
            elif old != base_text:
                before, after = old.splitlines(), base_text.splitlines()
                if len(before) * len(after) > 2_000_000:
                    incomplete = True
                    out.append(finding('STACK_DIFF_BUDGET_EXCEEDED', '舊區塊比對超出行數乘積預算；完整 blob 回退已核，區塊比對未驗。',
                                       path, evidence={'ancestor_lines': len(before), 'main_lines': len(after)}))
                    continue
                for tag, i, j, a, b in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
                    if tag == 'equal' or j == i:
                        continue
                    context = '\n'.join(before[max(0, i - 2):min(len(before), j + 2)])
                    if context and context not in base_text and context in merge_text:
                        out.append(finding('MAIN_HUNK_RESTORED', '合流樹重新出現 main 已改掉的舊區塊，需確認意圖。',
                                           path, i + 1, {'merge_base': common, 'old_context': context[:1500]}))
    except (InspectionError, UnicodeError, subprocess.TimeoutExpired) as error:
        incomplete = True
        out.append(finding('STACK_UNVERIFIED', str(error)))
    if metadata.get('errors'):
        incomplete = True
        out.append(finding('STACK_COLLECTION_INCOMPLETE', 'GitHub 資料收集有缺口。', evidence={'errors': metadata['errors']}))
    return result('stack', out, incomplete)

def withdrawals_check(git, merge, metadata, decl):
    body = re.sub(r'(?m)^```merge-readiness[ \t]*\r?\n[\s\S]*?^```[ \t]*\r?$', '', metadata.get('body', ''))
    rows = decl.get('withdrawals', []) if decl is not None else []
    if not rows:
        claimed = bool(re.search(r'撤回|withdrawal|mutation.*kill|先紅後綠', body, re.I))
        return result('withdrawals', [finding('WITHDRAWAL_UNDECLARED', '撤回宣稱缺少逐條可重跑入口。')]
                      if claimed else [], incomplete=claimed, applicable=claimed)
    out, incomplete, names = [], False, set()
    for row in rows:
        if (type(row) is not dict or set(row) != {'id', 'entrypoint', 'argv', 'assertion'}
                or not isinstance(row.get('id'), str) or not row['id'] or row['id'] in names
                or not safe_path(row.get('entrypoint')) or not isinstance(row.get('assertion'), str)
                or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_:-]{2,150}', row['assertion'])
                or type(row.get('argv')) is not list
                or any(not isinstance(arg, str) or '\0' in arg or '\n' in arg for arg in row['argv'])):
            out.append(finding('WITHDRAWAL_INVALID', '撤回宣告缺欄位、重複或形狀不正確。'))
            continue
        names.add(row['id'])
        path = row['entrypoint']
        try:
            raw = git.blob(merge, path)
            if raw is None:
                out.append(finding('WITHDRAWAL_ENTRYPOINT_MISSING', '宣稱的可重跑入口不存在。', path,
                                   evidence={'id': row['id']}))
                continue
            source = raw.decode('utf-8')
            if path.endswith('.py'):
                tree = ast.parse(source)
                runnable = any(isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                               and isinstance(node.test.left, ast.Name) and node.test.left.id == '__name__'
                               and any(isinstance(x, ast.Constant) and x.value == '__main__' for x in node.test.comparators)
                               for node in tree.body)
            elif path.endswith(('.js', '.cjs', '.mjs')):
                runnable = bool(re.search(r'node:test|require\.main\s*===\s*module|process\.argv', source))
            else:
                runnable = False
            if not runnable:
                out.append(finding('WITHDRAWAL_ENTRYPOINT_UNCONFIRMED', '檔存在，但不是可辨識的獨立執行入口。', path))
            if row['assertion'] not in source:
                out.append(finding('WITHDRAWAL_ASSERTION_MISSING', '入口沒有宣告的具名裁判；轉遞關係須補證。', path,
                                   evidence={'assertion': row['assertion']}))
            out.append(finding('WITHDRAWAL_RUNTIME_UNVERIFIED', '只核入口和名稱；真紅位置及 argv 行為須以重跑原件核對。',
                               path, evidence={'id': row['id'], 'argv': row['argv'], 'assertion': row['assertion']}))
            incomplete = True
        except (InspectionError, UnicodeError, SyntaxError) as error:
            incomplete = True
            out.append(finding('WITHDRAWAL_UNVERIFIED', str(error), path))
    return result('withdrawals', out, incomplete)

def locked_sections(source):
    sections, current = [], None
    for number, line in enumerate(source.splitlines(), 1):
        if re.match(r'^#{1,6}\s+', line):
            if current is not None:
                sections.append(current)
            current = {'heading': line, 'line': number, 'text': line + '\n'}
        elif current is not None:
            current['text'] += line + '\n'
    if current is not None:
        sections.append(current)
    answer, ancestors = [], []
    for row in sections:
        level = len(row['heading']) - len(row['heading'].lstrip('#'))
        while ancestors and ancestors[-1][0] >= level:
            ancestors.pop()
        locked = '🔒' in row['text'] or any(state for _, state in ancestors)
        if locked:
            answer.append(row)
        ancestors.append((level, locked))
    return answer

def decisions_check(git, base, changes, contents):
    path = '決策佇列.md'
    try:
        raw = git.blob(base, path)
        if raw is None:
            return result('decisions', [finding('DECISIONS_SOURCE_MISSING', '可信基底缺少決策佇列。', path)], True)
        sections = locked_sections(raw.decode('utf-8'))
        if not sections:
            return result('decisions', [finding('DECISIONS_LOCKS_UNPARSED', '未解析到鎖定區段，不當成沒有鎖定項。', path)], True)
        out, changed = [], {row['path'] for row in changes}
        if path in changed:
            old, new = contents.get(path, (None, None))
            for section in sections:
                if new is None or section['text'].strip() not in new:
                    out.append(finding('LOCKED_DECISION_TEXT_CHANGED', '可信基底的鎖定區段被改或移除，須查使用者核可。',
                                       path, section['line'], {'heading': section['heading']}))
        for section in sections:
            references = re.findall(r'`([^`\n]+)`|\]\(([^)\n]+)\)', section['text'])
            mentioned = {part.split('#', 1)[0].removeprefix('./') for pair in references for part in pair if part}
            for target in sorted((changed & mentioned) - {path}):
                out.append(finding('LOCKED_DECISION_PATH_TOUCHED', '改動碰到鎖定決策明列的路徑，是否改決定由人判讀。',
                                   target, evidence={'source': path, 'line': section['line'], 'heading': section['heading']}))
        return result('decisions', out)
    except (InspectionError, UnicodeError) as error:
        return result('decisions', [finding('DECISIONS_UNVERIFIED', str(error), path)], True)

def build_report(repo, base, head, merge, metadata, probes=None):
    git = Git(repo)
    report = {'schema': SCHEMA, 'advisory': True, 'repository': metadata.get('repository', ''),
              'pr': metadata.get('number'), 'base': base, 'head': head,
              'main': metadata.get('main_sha', base), 'merge': merge, 'merge_tree': '',
              'claims_sha256': claims_digest(metadata), 'checks': [], 'limitations': LIMITATIONS[:], 'changes': []}
    try:
        for ref in (base, head, merge):
            git.commit(ref)
        if report['main'] != base:
            raise InspectionError('此版本只分析以現行 main 為 base 的 PR')
        parents = git.text('rev-list', '--parents', '-n', '1', merge).split()[1:]
        if parents != [base, head]:
            raise InspectionError('合流提交的父節點不是所宣告的 base/head')
        if metadata.get('base', {}).get('sha', base) != base or metadata.get('head', {}).get('sha', head) != head:
            raise InspectionError('蒐集的 PR metadata 與 Git 身分不一致')
        report['merge_tree'] = git.text('rev-parse', merge + '^{tree}')
        report['merge_parents'] = parents
        changes = git.changed(base, merge)
        if len(changes) > MAX_CHANGED_FILES:
            report['change_count_observed'] = len(changes)
            raise InspectionError('差異檔數超過觀察上限，七項未完整檢查：' + str(len(changes)))
        if any(not safe_path(row['path']) for row in changes):
            raise InspectionError('差異包含不安全路徑，未當成完整掃描')
        report['changes'] = changes
        contents, errors = {}, {}
        for row in changes:
            path = row['path']
            try:
                old, new = git.blob(base, path), git.blob(merge, path)
                contents[path] = (old.decode('utf-8') if old is not None else None,
                                  new.decode('utf-8') if new is not None else None)
            except (InspectionError, UnicodeError, subprocess.TimeoutExpired) as error:
                errors[path] = str(error)
        decl, decl_error = declaration(metadata.get('body', ''))
        report['checks'] = [
            scope_check(changes, decl), guard_check(contents, errors),
            derived_check(changes, contents, probes, base, head, merge, report['merge_tree']),
            claims_check(git, base, head, merge, metadata, decl, decl_error, changes),
            stack_check(git, base, head, merge, metadata, contents, changes),
            withdrawals_check(git, merge, metadata, decl),
            decisions_check(git, base, changes, contents)]
        report['unreadable_files'] = errors
    except (InspectionError, ValueError, TypeError, KeyError, UnicodeError, subprocess.TimeoutExpired) as error:
        report['checks'] = [result(name, [finding('INPUT_UNVERIFIED', str(error))], True) for name in CHECK_IDS]
    report['summary'] = dict(Counter(row['status'] for row in report['checks']))
    report['summary']['finding_count'] = sum(len(row['findings']) for row in report['checks'])
    return report

def markdown(report):
    def safe(value):
        return str(value).replace('@', '＠').replace('`', '′').replace('|', '｜').replace('\n', ' ')
    lines = ['## 合併就緒觀察報告', '', '**僅供審查；沒有合併核可效力。**', '',
             '- main/base：`' + safe(report['base']) + '`', '- head：`' + safe(report['head']) + '`',
             '- 合流提交：`' + safe(report['merge']) + '`', '- 合流樹：`' + safe(report['merge_tree']) + '`', '',
             '| 檢查 | 觀察狀態 | 記錄數 |', '|---|---|---:|']
    for row in report['checks']:
        lines.append('| ' + row['id'] + ' | ' + row['status'] + ' | ' + str(len(row['findings'])) + ' |')
    for row in report['checks']:
        lines.extend(['', '### ' + row['id'], ''])
        for item in row['findings'][:40]:
            lines.append('- ' + safe(item['code']) + ' · ' + safe(item['path']) +
                         (':' + str(item['line']) if item['line'] else '') + ' — ' + safe(item['message']))
        if len(row['findings']) > 40:
            lines.append('- 其餘記錄完整保留在 JSON；本摘要有省略。')
    lines.extend(['', '### 邊界與未驗', ''] + ['- ' + x for x in report['limitations']])
    return '\n'.join(lines) + '\n'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    for name in ('base', 'head', 'merge'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--probes', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--summary', type=Path, required=True)
    args = parser.parse_args()
    metadata = unique_json(args.metadata.read_text(encoding='utf-8'))
    probes = unique_json(args.probes.read_text(encoding='utf-8')) if args.probes else None
    report = build_report(args.repo, args.base, args.head, args.merge, metadata, probes)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    args.summary.write_text(markdown(report), encoding='utf-8')
    print(json.dumps(report['summary'], ensure_ascii=False, sort_keys=True))
    return 0  # 發現進報告，不建立替代既有守門的新核可條件。

if __name__ == '__main__':
    sys.exit(main())
