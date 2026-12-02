#!/usr/bin/env python3
"""依公開索引核對補丁，匯出原件、清單與人工操作收據。"""
from __future__ import annotations
import argparse
import base64
import copy
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

REPOSITORY = 'ZhiQiYang/geometry-axiom'
OWNER_ID = 59477728
OWNER = 'ZhiQiYang'
API_ROOT = 'https://api.github.com/repos/' + REPOSITORY
MAX_PATCH = 16 * 1024 * 1024
MAX_DELIVERY = 64 * 1024 * 1024
SCHEMA_PATH = Path(__file__).with_name('patch_intake.schema.json')
PROTECTED = ('.github/workflows', '.github/actions', '.github/prompts', '.github/scripts')
FROZEN = ('tests/_unittest_runner.py', 'tests/native_registry.py', 'tests/binaries.py',
          'tests/run_all.py', 'tests/run_all.expected.json', 'tests/registry-layout.json',
          'tests/registry-evidence', 'tests/native-costs.d', 'tests/mutants_results.json',
          '.github/evidence', 'geometry-web/cdp_test.js', 'geometry-web/cdp_result.js',
          'geometry-web/cdp_registry.js', 'geometry-web/cdp_sections.golden.json',
          'geometry-web/canvas_shards.json', 'geometry-guide/公理層-閱讀器.html',
          'geometry-core/domain-decoupling/product-architecture-scan.json',
          'geometry-core/domain-decoupling/product-architecture-receipt.json',
          'geometry-core/domain-decoupling/PRODUCT-ARCHITECTURE.md')

# 與固定 main 43d7e01f 的 openai-worker.yml 903–905 完全相同的模式集合。
CREDENTIAL_PATTERN = re.compile(
    rb'sk-ant-[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}'
    rb'|-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}'
    rb'|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}|xox[abprs]-[A-Za-z0-9-]{10,}')

def credential_match(value):
    data = value if isinstance(value, bytes) else str(value).encode('utf-8', 'replace')
    return CREDENTIAL_PATTERN.search(data) is not None

def credential_safe_text(value):
    text = str(value)
    return 'L1_CREDENTIAL_TEXT_REDACTED' if credential_match(text) else text

class IntakeError(ValueError):
    def __init__(self, code, detail=''):
        self.code, self.detail = code, credential_safe_text(detail)
        super().__init__(code + (': ' + self.detail if self.detail else ''))

def require(ok, code, detail=''):
    if not ok:
        raise IntakeError(code, detail)

def reject_credentials(value, code='L1_FILES_CREDENTIAL'):
    # 拒絕訊息不含命中的原字串，亦不回顯可能含該字串的路徑。
    require(not credential_match(value), code)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')

def strict_json(text):
    def pairs(items):
        obj = {}
        for key, value in items:
            require(key not in obj, 'L1_SCHEMA_DUPLICATE_KEY', key)
            obj[key] = value
        return obj
    def bad_constant(value):
        raise IntakeError('L1_SCHEMA_NONFINITE', value)
    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=bad_constant)
    except (TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise IntakeError('L1_SCHEMA_JSON', str(exc)) from exc

def validate_schema(value, rule, root=None, where='$'):
    """只解讀版本化 Schema 使用的有限語彙；無遠端 $ref 或可執行擴充。"""
    root = rule if root is None else root
    if '$ref' in rule:
        reference = rule['$ref']
        require(reference.startswith('#/$defs/'), 'L1_SCHEMA_INTERNAL_REF')
        return validate_schema(value, root['$defs'][reference.split('/')[-1]], root, where)
    if 'oneOf' in rule:
        matches = 0
        for alternative in rule['oneOf']:
            try:
                validate_schema(value, alternative, root, where)
                matches += 1
            except IntakeError:
                pass
        require(matches == 1, 'L1_SCHEMA_ONE_OF', where)
        return
    types = {'object': dict, 'array': list, 'string': str, 'integer': int, 'null': type(None)}
    if 'type' in rule:
        require(type(value) is types[rule['type']], 'L1_SCHEMA_TYPE', where)
    if 'const' in rule:
        require(type(value) is type(rule['const']) and value == rule['const'], 'L1_SCHEMA_CONST', where)
    if 'enum' in rule:
        require(any(type(value) is type(x) and value == x for x in rule['enum']), 'L1_SCHEMA_ENUM', where)
    if type(value) is dict:
        props = rule.get('properties', {})
        require(set(rule.get('required', [])) <= set(value), 'L1_SCHEMA_REQUIRED', where)
        if rule.get('additionalProperties') is False:
            require(set(value) <= set(props), 'L1_SCHEMA_UNKNOWN_FIELD', where)
        for key, child in value.items():
            if key in props:
                validate_schema(child, props[key], root, where + '.' + key)
    if type(value) is list:
        require(rule.get('minItems', 0) <= len(value) <= rule.get('maxItems', sys.maxsize), 'L1_SCHEMA_ITEMS', where)
        for index, child in enumerate(value):
            validate_schema(child, rule.get('items', {}), root, '%s[%d]' % (where, index))
    if type(value) is str:
        require(rule.get('minLength', 0) <= len(value) <= rule.get('maxLength', sys.maxsize), 'L1_SCHEMA_LENGTH', where)
        try:
            value.encode('utf-8', 'strict')
        except UnicodeError as exc:
            raise IntakeError('L1_SCHEMA_UNICODE', where) from exc
        if 'pattern' in rule:
            require(re.search(rule['pattern'], value) is not None, 'L1_SCHEMA_PATTERN', where)
    if type(value) is int:
        require(rule.get('minimum', -sys.maxsize) <= value <= rule.get('maximum', sys.maxsize), 'L1_SCHEMA_INTEGER', where)

def safe_path(path, maximum=240):
    require(type(path) is str and 0 < len(path) <= maximum, 'L1_PATH', path)
    require(unicodedata.normalize('NFC', path) == path, 'L1_PATH_NORMALIZATION', path)
    parts = path.split('/')
    require(not any(c in path for c in '\\:\x00') and not any(ord(c) < 32 or ord(c) == 127 for c in path), 'L1_PATH', path)
    require(all(p and p not in ('.', '..') and p == p.strip() and not p.endswith('.') for p in parts), 'L1_PATH', path)
    require(not any(p.casefold().startswith('.git') and p.casefold() not in ('.github','.gitignore','.gitattributes') for p in parts), 'L1_PATH_GIT', path)
    reserved = {'con','prn','aux','nul'} | {'com%d' % n for n in range(1,10)} | {'lpt%d' % n for n in range(1,10)}
    require(not any(p.split('.')[0].casefold() in reserved for p in parts), 'L1_PATH_DEVICE', path)
    return path

def is_protected(path):
    p = safe_path(path).casefold()
    if path.split('/')[-1].casefold() in ('.gitignore', '.gitattributes'):
        return True
    if any(x.casefold() == '公理層.md'.casefold() for x in path.split('/')):
        return True
    return any(p == x.casefold() or p.startswith(x.casefold() + '/') or x.casefold().startswith(p + '/')
               for x in PROTECTED + FROZEN)

def safe_branch(branch):
    require(type(branch) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,199}', branch) is not None, 'L1_PATH_BRANCH', str(branch))
    require(not any(x in branch for x in ('..', '//', '@{')) and not branch.endswith(('/', '.')), 'L1_PATH_BRANCH', branch)
    require(all(not x.startswith('.') and not x.endswith('.lock') for x in branch.split('/')), 'L1_PATH_BRANCH', branch)
    return branch

def check_key(check):
    c = check['command']
    return c['profile'] + ':' + c['target']

def validate_manifest(manifest):
    validate_schema(manifest, strict_json(SCHEMA_PATH.read_text(encoding='utf-8')))
    safe_branch(manifest['branch_hint'])
    base = manifest['base']
    safe_branch(base['value'] if base['kind'] == 'branch' else base['witness_branch'])
    artifacts = manifest['artifacts']
    require([a['role'] for a in artifacts[:2]] == ['test', 'product'], 'L1_SCHEMA_TP_ORDER')
    require(all(a['role'] == 'followup' for a in artifacts[2:]), 'L1_SCHEMA_TP_ORDER')
    ids = [a['id'] for a in artifacts]
    require(len(set(ids)) == len(ids), 'L1_SCHEMA_DUPLICATE_ID')
    require([s['artifact_id'] for s in manifest['steps']] == ids, 'L1_SCHEMA_STEP_ORDER')
    require(sum(a['decoded_bytes'] for a in artifacts) <= MAX_DELIVERY, 'L1_SCHEMA_DELIVERY_SIZE')
    all_comments = []
    test_paths = {f['path'] for f in artifacts[0]['files']}
    product_paths = set()
    all_checks = {}
    for i, (artifact, step) in enumerate(zip(artifacts, manifest['steps'])):
        paths = [f['path'] for f in artifact['files']]
        require(len(set(p.casefold() for p in paths)) == len(paths), 'L1_SCHEMA_DUPLICATE_PATH', artifact['id'])
        for path in paths:
            safe_path(path)
            require(not is_protected(path), 'L1_PROTECTED', path)
        if i:
            require(not set(paths) & test_paths, 'L1_FILES_PRODUCT_CHANGED_T', artifact['id'])
            product_paths.update(paths)
        all_comments.extend(c['id'] for c in artifact['comments'])
        if artifact['compression'] == 'none':
            require(artifact['transport_bytes'] == artifact['decoded_bytes'] and artifact['transport_sha256'] == artifact['decoded_sha256'], 'L1_SCHEMA_RAW_BINDING', artifact['id'])
        keys = [check_key(c) for c in step['checks']]
        require(len(keys) == len(set(keys)), 'L1_SCHEMA_DUPLICATE_CHECK', artifact['id'])
        if i == 0:
            require(any(c['expected']['outcome'] == 'assertion-failure' for c in step['checks']), 'L1_SCHEMA_T_REQUIRES_RED')
        else:
            require(all(c['expected']['outcome'] == 'pass' for c in step['checks']), 'L1_SCHEMA_P_REQUIRES_GREEN')
            require(set(all_checks) <= set(keys), 'L1_SCHEMA_CHECK_DROPPED', artifact['id'])
        for check in step['checks']:
            safe_path(check['command']['target'])
            key = check_key(check)
            old = all_checks.get(key)
            require(old is None or old['expected']['total'] == check['expected']['total'], 'L1_SCHEMA_COUNT_CHANGED', key)
            all_checks[key] = check
            failures = check['expected'].get('failures', [])
            require(len({f['test'] for f in failures}) == len(failures), 'L1_SCHEMA_DUPLICATE_FAILURE', key)
            require(len(failures) <= check['expected']['total'], 'L1_SCHEMA_FAILURE_COUNT', key)
    require(len(set(all_comments)) == len(all_comments), 'L1_SCHEMA_DUPLICATE_COMMENT')
    withdrawal_ids = [w['id'] for w in manifest['withdrawals']]
    require(len(set(withdrawal_ids)) == len(withdrawal_ids), 'L1_SCHEMA_DUPLICATE_WITHDRAWAL')
    targets = {c['command']['target'] for c in all_checks.values()}
    for w in manifest['withdrawals']:
        safe_path(w['path'])
        require(w['path'] in product_paths and w['path'] not in test_paths and w['path'] not in targets
                and not w['path'].startswith(('tests/', 'geometry-web/canvas_sections/', 'geometry-web/cdp_sections.d/')), 'L1_FILES_WITHDRAWAL_PRODUCT', w['id'])
        require(w['before'] != w['after'], 'L1_SCHEMA_WITHDRAWAL_NOOP', w['id'])
        keys = [check_key(c) for c in w['checks']]
        require(len(set(keys)) == len(keys), 'L1_SCHEMA_DUPLICATE_CHECK', w['id'])
        for check in w['checks']:
            key = check_key(check)
            require(check['expected']['outcome'] == 'assertion-failure', 'L1_SCHEMA_WITHDRAWAL_RED', w['id'])
            require(key in all_checks and all_checks[key]['expected']['outcome'] == 'pass', 'L1_SCHEMA_WITHDRAWAL_BASELINE', key)
            require(check['expected']['total'] == all_checks[key]['expected']['total'], 'L1_SCHEMA_COUNT_CHANGED', key)
            fs = check['expected']['failures']
            require(len({f['test'] for f in fs}) == len(fs) and len(fs) <= check['expected']['total'], 'L1_SCHEMA_FAILURE_COUNT', w['id'])
    for kind in ('native_suites', 'canvas_sections'):
        ds = manifest['declarations'][kind]
        require(len({d['id'] for d in ds}) == len(ds) and len({d['path'].casefold() for d in ds}) == len(ds), 'L1_SCHEMA_DUPLICATE_DECLARATION')
        for d in ds:
            safe_path(d['path'])
    return manifest

def parse_manifest(text):
    require(type(text) is str and len(text.encode('utf-8')) <= 1024 * 1024, 'L1_SCHEMA_MANIFEST_SIZE')
    return validate_manifest(strict_json(text))

def owner(comment):
    user = comment.get('user', {})
    require(user.get('login') == OWNER and type(user.get('id')) is int and user['id'] == OWNER_ID
            and user.get('type') == 'User', 'L1_OWNER', comment.get('id', '?'))

def issue_number(comment):
    match = re.fullmatch(re.escape(API_ROOT) + r'/issues/([1-9][0-9]*)', comment.get('issue_url', ''))
    require(match is not None, 'L1_OWNER_REPOSITORY', comment.get('id', '?'))
    return int(match.group(1))

def fence(body, language):
    pattern = r'^```' + re.escape(language) + r'[ \t]*\r?\n(.*?)\r?\n```[ \t]*(?=\r?\n|$)'
    blocks = re.findall(pattern, body, re.M | re.S)
    require(len(blocks) == 1, 'L1_SCHEMA_FENCE', language)
    return blocks[0]

def extract_manifest(index_comment):
    owner(index_comment)
    issue_number(index_comment)
    require(type(index_comment.get('body')) is str, 'L1_SCHEMA_BODY')
    return parse_manifest(fence(index_comment['body'], 'json'))

def decode_artifact(artifact, comments, source_issue):
    chunks = []
    encoded_size = 0
    for item in artifact['comments']:
        cid = item['id']
        require(cid in comments, 'L1_HASH_MISSING_COMMENT', cid)
        comment = comments[cid]
        require(comment.get('id') == cid, 'L1_OWNER_COMMENT_ID', cid)
        owner(comment)
        require(issue_number(comment) == source_issue, 'L1_OWNER_SOURCE_ISSUE', cid)
        body = comment.get('body')
        require(type(body) is str and sha256(body.encode('utf-8')) == item['body_sha256'], 'L1_HASH_COMMENT', cid)
        data = fence(body, 'base64')
        require(len(data) <= MAX_PATCH * 2, 'L1_HASH_CHUNK_SIZE', cid)
        require(re.fullmatch(r'[A-Za-z0-9+/=\r\n \t]+', data) is not None, 'L1_HASH_BASE64', cid)
        chunk = re.sub(r'[\r\n \t]', '', data)
        encoded_size += len(chunk)
        require(encoded_size <= 4 * ((artifact['transport_bytes'] + 2) // 3), 'L1_HASH_TRANSPORT', artifact['id'])
        chunks.append(chunk)
    try:
        transported = base64.b64decode(''.join(chunks), validate=True)
    except (ValueError, UnicodeError) as exc:
        raise IntakeError('L1_HASH_BASE64', artifact['id']) from exc
    require(len(transported) == artifact['transport_bytes'] and sha256(transported) == artifact['transport_sha256'], 'L1_HASH_TRANSPORT', artifact['id'])
    if artifact['compression'] == 'xz':
        try:
            decompressor = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 * 1024 * 1024)
            decoded = decompressor.decompress(transported, max_length=artifact['decoded_bytes'] + 1)
            require(decompressor.eof and not decompressor.unused_data, 'L1_HASH_XZ_BOUND', artifact['id'])
        except lzma.LZMAError as exc:
            raise IntakeError('L1_HASH_XZ', artifact['id']) from exc
    else:
        decoded = transported
    require(len(decoded) == artifact['decoded_bytes'] and sha256(decoded) == artifact['decoded_sha256'], 'L1_HASH_DECODED', artifact['id'])
    require(decoded.startswith(b'diff --git ') and decoded.endswith(b'\n') and b'\r' not in decoded and b'\0' not in decoded, 'L1_FILES_LF_DIFF', artifact['id'])
    try:
        decoded.decode('utf-8', 'strict')
    except UnicodeError as exc:
        raise IntakeError('L1_FILES_UTF8_DIFF', artifact['id']) from exc
    return decoded

def git_env():
    return {'PATH': '/usr/local/bin:/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
            'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_TERMINAL_PROMPT': '0',
            'GIT_ATTR_NOSYSTEM': '1', 'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_CONFIG_COUNT': '0'}

def git_command(args, *, env=None, data=None, timeout=120):
    argv = ['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', '-c', 'core.autocrlf=false',
            '-c', 'core.attributesFile=/dev/null', '-c', 'diff.external=', '--no-replace-objects', *args]
    result = subprocess.run(argv, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=git_env() if env is None else env, timeout=timeout, check=False)
    require(result.returncode == 0, 'L1_FILES_GIT', result.stderr.decode('utf-8', 'replace')[-4000:])
    return result.stdout

def candidate_file(root,relative):
    """核對每層目錄與最終檔案的實際種類。"""
    root = Path(root).absolute()
    safe_path(relative,4096)
    for ancestor in (root,*root.parents):
        require(not ancestor.is_symlink(), 'L1_FILES_WORKSPACE_MODE',str(ancestor))
    current = root
    parts = relative.split('/')
    for index,part in enumerate(parts):
        current = current/part
        info = current.lstat()
        if index + 1 < len(parts):
            require(stat.S_ISDIR(info.st_mode), 'L1_FILES_WORKSPACE_MODE',relative)
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'L1_FILES_WORKSPACE_MODE',relative)
    return current

class GitTree:
    """私有 Git metadata 與無 .git 的候選工作樹分離。"""
    def __init__(self, repo, base_sha, private_dir):
        self.repo = Path(repo).resolve()
        self.private_dir = Path(private_dir).resolve()
        require(re.fullmatch('[0-9a-f]{40}', base_sha) is not None, 'L1_SCHEMA_BASE')
        self.private_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
        common = git_command(['-C', str(self.repo), 'rev-parse', '--path-format=absolute', '--git-common-dir']).decode().strip()
        self.env = git_env()
        self.env['GIT_ALTERNATE_OBJECT_DIRECTORIES'] = str(Path(common) / 'objects')
        self.gitdir = self.private_dir / 'objects.git'
        git_command(['init', '--bare', '--quiet', str(self.gitdir)], env=self.env)
        self.env['GIT_DIR'] = str(self.gitdir)
        self.env['GIT_INDEX_FILE'] = str(self.private_dir / 'index')
        require(self.git(['cat-file', '-t', base_sha]).strip() == b'commit', 'L1_SCHEMA_BASE_COMMIT')
        self.base = base_sha
        self.git(['read-tree', base_sha])
        self.tree = self.git(['write-tree']).decode().strip()
        self.base_tree = self.tree
        self.steps = []
        self.entries()

    def git(self, args, data=None):
        return git_command(args, env=self.env, data=data)

    def entries(self, tree=None):
        result, aliases = {}, set()
        for record in self.git(['ls-tree', '-r', '-z', tree or self.tree]).split(b'\0'):
            if not record:
                continue
            metadata, rawpath = record.split(b'\t', 1)
            mode, kind, oid = metadata.decode('ascii').split()
            path = rawpath.decode('utf-8', 'strict')
            if path not in ('.gitignore', '.gitattributes'):
                safe_path(path,4096)
            require(mode in ('100644','100755') and kind == 'blob', 'L1_FILES_MODE', path)
            require(path.casefold() not in aliases, 'L1_FILES_ALIAS', path)
            aliases.add(path.casefold())
            result[path] = {'mode': mode, 'oid': oid, 'type': kind}
        return result

    def file_bytes(self, path, tree=None):
        entries = self.entries(tree)
        require(path in entries, 'L1_FILES_MISSING', path)
        return self.git(['cat-file', 'blob', entries[path]['oid']])

    def state(self, path, entries):
        if path not in entries:
            return None
        data = self.git(['cat-file', 'blob', entries[path]['oid']])
        return {'sha256': sha256(data), 'mode': entries[path]['mode'], 'bytes': len(data)}

    def apply(self, artifact, patchbytes):
        require(len(patchbytes) == artifact['decoded_bytes'] and sha256(patchbytes) == artifact['decoded_sha256'], 'L1_HASH_PATCH', artifact['id'])
        require(b'\r' not in patchbytes and b'\0' not in patchbytes and patchbytes.startswith(b'diff --git '), 'L1_FILES_LF_DIFF')
        before = self.entries()
        for f in artifact['files']:
            path = safe_path(f['path'])
            require(not is_protected(path), 'L1_PROTECTED', path)
            require(self.state(path, before) == f['before'], 'L1_FILES_BEFORE', path)
        self.git(['apply', '--cached', '--check', '--whitespace=nowarn', '-'], patchbytes)
        self.git(['apply', '--cached', '--whitespace=nowarn', '-'], patchbytes)
        new_tree = self.git(['write-tree']).decode().strip()
        after = self.entries(new_tree)
        changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
        for path in changed:
            require(not is_protected(path), 'L1_PROTECTED', path)
        require(changed == sorted(f['path'] for f in artifact['files']), 'L1_FILES_DECLARATION', artifact['id'])
        for f in artifact['files']:
            path = f['path']
            operation = 'add' if path not in before else 'delete' if path not in after else 'modify'
            require(operation == f['operation'] and self.state(path, after) == f['after'], 'L1_FILES_AFTER', path)
            if path in after:
                self.scan_credentials(self.git(['cat-file', 'blob', after[path]['oid']]), path)
        self.tree = new_tree
        self.steps.append({'artifact_id':artifact['id'],'tree':new_tree,'files':copy.deepcopy(artifact['files'])})
        return new_tree

    @staticmethod
    def scan_credentials(data, path):
        reject_credentials(data)

    def materialize(self, path):
        root = Path(path).absolute()
        for ancestor in (root,*root.parents):
            require(not ancestor.is_symlink(), 'L1_FILES_WORKSPACE_MODE',str(ancestor))
        require(not root.exists(), 'L1_FILES_WORKSPACE_NOT_EMPTY', str(root))
        root.mkdir(parents=True, mode=0o755)
        proc = subprocess.Popen(['git','--git-dir='+str(self.gitdir),'cat-file','--batch'], env=self.env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for name, entry in self.entries().items():
                proc.stdin.write((entry['oid']+'\n').encode()); proc.stdin.flush()
                fields = proc.stdout.readline().split()
                require(len(fields) == 3 and fields[0].decode() == entry['oid'] and fields[1] == b'blob', 'L1_FILES_OBJECT', name)
                size = int(fields[2])
                require(0 <= size <= 128 * 1024 * 1024, 'L1_FILES_OBJECT_SIZE', name)
                data = proc.stdout.read(size)
                require(len(data) == size and proc.stdout.read(1) == b'\n', 'L1_FILES_OBJECT_SHORT', name)
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(0o755 if entry['mode'] == '100755' else 0o644)
        finally:
            proc.stdin.close()
            proc.wait(timeout=30)
            proc.stdout.close()
            proc.stderr.close()
        require(proc.returncode == 0, 'L1_FILES_OBJECT_READ')
        return root

    def check_workspace(self, root, overrides=None):
        overrides = overrides or {}
        for name, entry in self.entries().items():
            try:
                path = candidate_file(root,name)
                info = path.lstat()
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'L1_FILES_WORKSPACE_MODE', name)
                data = path.read_bytes()
            except OSError as exc:
                raise IntakeError('L1_FILES_WORKSPACE_CHANGED', name) from exc
            expected = overrides.get(name)
            if expected is not None:
                require(data == expected, 'L1_FILES_WORKSPACE_CHANGED', name)
            else:
                blob = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
                require(blob == entry['oid'], 'L1_FILES_WORKSPACE_CHANGED', name)
            require(bool(info.st_mode & 0o111) == (entry['mode'] == '100755'), 'L1_FILES_WORKSPACE_MODE', name)

def ref_path(branch):
    return '/git/ref/heads/' + urllib.parse.quote(safe_branch(branch), safe='')

def resolve_base(api, base):
    branch = base['value'] if base['kind'] == 'branch' else base['witness_branch']
    ref = api.get(ref_path(branch))
    require(type(ref) is dict and ref.get('ref') == 'refs/heads/'+branch
            and ref.get('object',{}).get('type') == 'commit', 'L1_BASE_BRANCH')
    head = ref['object'].get('sha','')
    require(re.fullmatch('[0-9a-f]{40}',head) is not None, 'L1_BASE_BRANCH')
    value = head if base['kind'] == 'branch' else base['value']
    if value != head:
        comparison = api.get('/compare/'+value+'...'+head)
        require(comparison.get('status') in ('ahead','identical') and comparison.get('merge_base_commit',{}).get('sha') == value,
                'L1_BASE_NOT_REACHABLE')
    return value, {'branch':branch,'head':head}

def registry_rows(tree):
    rows = {}
    entries = tree.entries()
    for path in entries:
        if path.startswith('tests/suites.d/') and path.endswith('.json'):
            row = strict_json(tree.git(['cat-file','blob',entries[path]['oid']]))
            require(type(row) is dict and type(row.get('name')) is str, 'L1_REGISTRY_SHAPE', path)
            require(row['name'] not in rows, 'L1_REGISTRY_DUPLICATE', row['name'])
            rows[row['name']] = (path,row)
    return rows

def command_binding(tree, command, rows=None):
    profile,target = command['profile'],command['target']
    if profile == 'canvas-module':
        path = 'geometry-web/cdp_sections.d/'+target+'.json'
        row = strict_json(tree.file_bytes(path))
        require(row.get('id') == target and row.get('schema') == 'geometry-canvas-section/1'
                and row.get('execution') == {'kind':'module','module':'geometry-web/canvas_sections/'+target+'.js','export':'default'},
                'L1_REGISTRY_CANVAS_BINDING',target)
        require(row['execution']['module'] in tree.entries(), 'L1_REGISTRY_TARGET_MISSING', target)
        return {'needs':['bridge','model-base'],'timeout':1200,'row':row}
    rows = registry_rows(tree) if rows is None else rows
    matches = [row for _,row in rows.values() if row.get('files') == [target]]
    require(len(matches) == 1, 'L1_REGISTRY_COMMAND_BINDING', target)
    row = matches[0]
    ex = row.get('execution',{})
    kind = 'unittest' if profile == 'python-unittest' else 'node-test'
    cmd = ['{python}','{root}/tests/_unittest_runner.py','{root}/'+target] if kind == 'unittest' else ['--test','--test-reporter=spec',target]
    require(ex.get('kind') == kind and ex.get('cmd') == cmd and ex.get('extra_env') == {}, 'L1_REGISTRY_COMMAND_BINDING',target)
    needs = ex.get('needs')
    known = {'core','bridge','model-base','integrity','gdi','engjson','pf3-algorithm'}
    require(type(needs) is list and all(type(n) is str for n in needs) and set(needs) <= known
            and len(set(needs)) == len(needs), 'L1_REGISTRY_NEEDS', target)
    limit = 1200 if kind == 'unittest' else 300
    require(type(ex.get('timeout')) is int and 0 < ex['timeout'] <= limit, 'L1_REGISTRY_TIMEOUT',target)
    require(target in tree.entries(), 'L1_REGISTRY_TARGET_MISSING',target)
    return {'needs':needs,'timeout':ex['timeout'],'row':row}

def validate_declarations(tree, manifest):
    base,final = tree.entries(tree.base_tree),tree.entries()
    paths = {p for p in set(base)|set(final) if base.get(p) != final.get(p)}
    actual_native = {p for p in paths if p.startswith('tests/suites.d/')}
    actual_canvas = {p for p in paths if p.startswith('geometry-web/cdp_sections.d/')}
    ds = manifest['declarations']
    require(actual_native == {d['path'] for d in ds['native_suites']}
            and actual_canvas == {d['path'] for d in ds['canvas_sections']}, 'L1_REGISTRY_DECLARATIONS_EXACT')
    final_commands = {check_key(c) for c in manifest['steps'][-1]['checks']}
    rows = registry_rows(tree)
    for d in ds['native_suites']:
        require(d['path'] not in base and d['path'] in final, 'L1_REGISTRY_NEW_ONLY',d['path'])
        row = strict_json(tree.file_bytes(d['path']))
        require(row.get('name') == d['id'] and row.get('schema') == 'geometry-native-suite/1'
                and row.get('expected') == {'mode':'pending-ci-census'} and row.get('order') == 'new/'+Path(d['path']).stem,
                'L1_REGISTRY_PENDING',d['path'])
        kind = row.get('execution',{}).get('kind')
        require(kind in ('unittest','node-test') and type(row.get('files')) is list and len(row['files']) == 1,
                'L1_REGISTRY_SHAPE',d['path'])
        command = {'profile':'python-unittest' if kind == 'unittest' else 'node-test','target':row['files'][0]}
        command_binding(tree,command,rows)
        require(check_key({'command':command}) in final_commands, 'L1_REGISTRY_REQUIRED_CHECK', d['id'])
    for d in ds['canvas_sections']:
        require(d['path'] == 'geometry-web/cdp_sections.d/'+d['id']+'.json' and d['path'] not in base,
                'L1_REGISTRY_NEW_ONLY', d['path'])
        row = command_binding(tree,{'profile':'canvas-module','target':d['id']})['row']
        require(row.get('assertions') == 0 and row.get('provenance') == {'kind':'candidate'}
                and row.get('cost') is None and row.get('balance') is None, 'L1_REGISTRY_CANDIDATE',d['id'])
        require('canvas-module:'+d['id'] in final_commands, 'L1_REGISTRY_REQUIRED_CHECK',d['id'])

class PublicGitHub:
    """Read the public repository through fixed GET endpoints."""

    def get(self, path, *, missing_ok=False):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        request = urllib.request.Request(
            API_ROOT + path,
            headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'geometry-manual-intake'},
            method='GET',
        )
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=60) as response:
                raw = response.read(32 * 1024 * 1024 + 1)
                require(len(raw) <= 32 * 1024 * 1024, 'L1_API_RESPONSE_SIZE')
                return strict_json(raw)
        except urllib.error.HTTPError as exc:
            if missing_ok and exc.code == 404:
                return None
            raise IntakeError('L1_API_HTTP', f'{path}: {exc.code}') from exc

def audit_index(api, index_id, repo, destination):
    """Check source, declarations and successive Git trees before exporting manual inputs."""
    require(type(index_id) is int and 0 < index_id <= 9007199254740991, 'L1_SCHEMA_INDEX_ID')
    destination = Path(destination).absolute()
    require(not os.path.lexists(destination), 'L1_MANUAL_OUTPUT_EXISTS')
    require(destination.parent.is_dir(), 'L1_MANUAL_PARENT_MISSING')
    index = api.get(f'/issues/comments/{index_id}')
    require(index.get('id') == index_id, 'L1_OWNER_COMMENT_ID')
    manifest = extract_manifest(index)
    branch = 'intake/' + str(index_id)
    require(api.get(ref_path(branch), missing_ok=True) is None, 'L1_BRANCH_EXISTS', branch)
    base, witness = resolve_base(api, manifest['base'])
    artifacts = manifest['artifacts']
    files = {}
    with tempfile.TemporaryDirectory(prefix='geometry-intake-review-') as private:
        tree = GitTree(repo, base, Path(private) / 'objects')
        for ordinal, (artifact, step) in enumerate(zip(artifacts, manifest['steps']), 1):
            comments = {}
            for part in artifact['comments']:
                cid = part['id']
                comments[cid] = api.get(f'/issues/comments/{cid}')
            data = decode_artifact(artifact, comments, manifest['source_issue'])
            tree.apply(artifact, data)
            rows = registry_rows(tree)
            for check in step['checks']:
                command_binding(tree, check['command'], rows)
            filename = f'{ordinal:02}.patch'
            files[filename] = data
            tree.steps[-1].update(filename=filename, bytes=len(data), sha256=sha256(data))
        validate_declarations(tree, manifest)
        for item in manifest['withdrawals']:
            source = tree.file_bytes(item['path'])
            require(sha256(source) == item['source_sha256'], 'L1_REHEARSAL_SOURCE', item['id'])
            require(source.count(item['before'].encode()) == 1, 'L1_REHEARSAL_ANCHOR', item['id'])
        receipt = {
            'schema': 'geometry-manual-intake-audit/1',
            'repository': REPOSITORY, 'index': index_id, 'index_issue': issue_number(index),
            'index_body_sha256': sha256(index['body'].encode()), 'base_sha': base,
            'base_witness': witness, 'branch': branch, 'steps': tree.steps,
            'test_status': 'unrun',
        }
    files['manifest.json'] = canonical(manifest) + b'\n'
    files['receipt.json'] = canonical(receipt) + b'\n'
    # Reserve an entirely new output directory before writing any operator-visible file.
    destination.mkdir()
    written = []
    try:
        for name, content in files.items():
            path = destination / name
            with path.open('xb') as stream:
                written.append(path)
                stream.write(content)
    except BaseException:
        for path in reversed(written):
            path.unlink()
        destination.rmdir()
        raise
    return receipt


def main():
    parser = argparse.ArgumentParser(description='核對本 repo 公開索引並匯出人工套用的補丁')
    parser.add_argument('index', type=int)
    parser.add_argument('--repo', type=Path, required=True, help='含基底物件的本機 Git repository')
    parser.add_argument('--out', type=Path, required=True, help='新的輸出目錄')
    args = parser.parse_args()
    try:
        receipt = audit_index(PublicGitHub(), args.index, args.repo, args.out)
    except (IntakeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(credential_safe_text(str(exc)), file=sys.stderr)
        return 1
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
