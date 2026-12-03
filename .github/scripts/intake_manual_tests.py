#!/usr/bin/env python3
"""人工執行已審閱的 L1 補丁，或離線重建逐步樹與裁判結果。"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid


HERE = Path(__file__).resolve().parent
DRIVER = '/controller/.github/scripts/intake_test_driver.py'
SCHEMA = 'geometry-manual-intake-tests/1'


def local_module(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = local_module('patch_intake')
profiles = local_module('intake_runners')
capture = local_module('intake_capture')


def read_plain(path, limit):
    path = Path(path).absolute()
    core.require(not any(p.is_symlink() for p in (path, *path.parents)), 'L1_MANUAL_FILE_LINK')
    core.require(stat.S_ISREG(path.lstat().st_mode), 'L1_MANUAL_FILE_SIZE')
    with path.open('rb') as stream:
        info = os.fstat(stream.fileno())
        core.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit,
                     'L1_MANUAL_FILE_SIZE')
        data = stream.read(limit + 1)
        core.require(len(data) == info.st_size, 'L1_MANUAL_FILE_SIZE')
        return data


def read_export(export, source, base):
    audit = core.strict_json(read_plain(export / 'receipt.json', core.MAX_PATCH))
    body = read_plain(source, core.MAX_PATCH)
    manifest = core.strict_json(read_plain(export / 'manifest.json', core.MAX_PATCH))
    index_manifest = core.parse_manifest(core.fence(body.decode(), 'json'))
    core.require(core.canonical(index_manifest) == core.canonical(manifest), 'L1_MANUAL_INDEX_MANIFEST')
    core.require(audit.get('schema') == 'geometry-manual-intake-audit/1'
                 and audit.get('repository') == core.REPOSITORY and audit.get('test_status') == 'unrun'
                 and type(audit.get('index')) is int and audit['index'] > 0
                 and audit.get('branch') == 'intake/' + str(audit['index'])
                 and audit.get('index_body_sha256') == core.sha256(body), 'L1_MANUAL_INDEX')
    core.require(re.fullmatch('[0-9a-f]{40}', base) and base == audit.get('base_sha')
                 and (manifest['base']['kind'] != 'commit' or manifest['base']['value'] == base),
                 'L1_MANUAL_BASE')
    return manifest, audit


def expected_plan(manifest):
    plan = [(f"step:{step['artifact_id']}", check) for step in manifest['steps'] for check in step['checks']]
    for item in manifest['withdrawals']:
        for phase in ('before', 'red', 'restored'):
            for check in item['checks']:
                value = copy.deepcopy(check)
                if phase != 'red':
                    value['expected'] = {'outcome': 'pass', 'total': check['expected']['total']}
                plan.append((f"withdrawal:{item['id']}:{phase}", value))
    return plan


def switch_file(tree, path, entry, data):
    oid = tree.git(['hash-object', '-w', '--stdin'], data=data).decode().strip()
    tree.git(['update-index', '--cacheinfo', entry['mode'], oid, path])
    tree.tree = tree.git(['write-tree']).decode().strip()


def visit_phases(repo, export, source, base, visitor):
    manifest, audit = read_export(export, source, base)
    plan = expected_plan(manifest)
    checks = []
    withdrawals = []

    def phase(label, tree, phase_checks):
        rows = core.registry_rows(tree)
        for _ in phase_checks:
            number = len(checks)
            expected_label, check = plan[number]
            core.require(label == expected_label, 'L1_RESULT_PLAN')
            binding = core.command_binding(tree, check['command'], rows)
            timeout = min(binding['timeout'], profiles.TIMEOUTS[check['command']['profile']])
            argv = ['/usr/bin/python3', '-I', '-B', DRIVER, check['command']['profile'],
                    check['command']['target'], '/candidate', json.dumps(binding['needs']), str(timeout)]
            record = {'ordinal': number, 'label': label, 'check': check, 'tree': tree.tree,
                      'needs': binding['needs'], 'timeout': timeout, 'command': argv}
            checks.append(visitor(tree, record))

    with tempfile.TemporaryDirectory(prefix='intake-manual-trees-') as tmp:
        tree = core.GitTree(repo, base, Path(tmp) / 'metadata')
        for ordinal, (item, step) in enumerate(zip(manifest['artifacts'], manifest['steps']), 1):
            filename = f'{ordinal:02}.patch'
            patch = read_plain(export / filename, core.MAX_PATCH)
            digest = core.sha256(patch)
            core.require(len(patch) == item['decoded_bytes'] and digest == item['decoded_sha256'],
                         'L1_HASH_DECODED', item['id'])
            tree.apply(item, patch)
            tree.steps[-1].update(filename=filename, bytes=len(patch), sha256=digest)
            phase('step:' + item['id'], tree, step['checks'])
        core.require(core.canonical(tree.steps) == core.canonical(audit.get('steps')), 'L1_MANUAL_AUDIT_TREE')
        core.validate_declarations(tree, manifest)
        final_tree = tree.tree
        for item in manifest['withdrawals']:
            path, label = item['path'], 'withdrawal:' + item['id'] + ':'
            original = tree.file_bytes(path)
            before, after = item['before'].encode(), item['after'].encode()
            core.require(core.sha256(original) == item['source_sha256'], 'L1_WITHDRAWAL_SOURCE')
            core.require(before != after and original.count(before) == 1, 'L1_WITHDRAWAL_UNIQUE')
            changed = original.replace(before, after, 1)
            entry = tree.entries()[path]
            phase(label + 'before', tree, item['checks'])
            switch_file(tree, path, entry, changed)
            phase(label + 'red', tree, item['checks'])
            switch_file(tree, path, entry, original)
            core.require(tree.tree == final_tree and tree.file_bytes(path) == original, 'L1_WITHDRAWAL_RESTORE')
            phase(label + 'restored', tree, item['checks'])
            withdrawals.append({'id': item['id'], 'source_sha256': item['source_sha256'],
                                'mutated_sha256': core.sha256(changed), 'restored_sha256': core.sha256(original)})
        core.require(len(checks) == len(plan), 'L1_RESULT_PLAN')
    return {'schema': SCHEMA, 'base_sha': base, 'index': audit['index'], 'index_body_sha256': audit['index_body_sha256'],
            'manifest_sha256': core.sha256(core.canonical(manifest)), 'steps': tree.steps, 'checks': checks,
            'withdrawals': withdrawals, 'final_tree': final_tree}


def adjudicate(record, stdout, stderr, exit_code):
    core.require(type(exit_code) is int and not stderr.strip(), 'L1_RUNNER_DRIVER_STDERR')
    lines = stdout.decode('utf8').splitlines()
    prefix = 'INTAKE_TEST_DRIVER_RESULT '
    core.require(len(lines) == 1 and lines[0].startswith(prefix), 'L1_RUNNER_DRIVER_FRAME')
    raw = core.strict_json(lines[0][len(prefix):])
    command = record['check']['command']
    core.require(type(raw) is dict and raw.get('schema') == 'geometry-intake-driver/1'
                 and raw.get('profile') == command['profile'] and raw.get('target') == command['target']
                 and raw.get('needs') == record['needs'], 'L1_RUNNER_DRIVER_IDENTITY')
    core.require(raw.get('build_ok') is True and 'error' not in raw, 'L1_RUNNER_SETUP')
    core.require(type(raw.get('exit_code')) is int and exit_code == raw['exit_code'], 'L1_RUNNER_EXIT')
    record.update(exit_code=exit_code, executed=raw['argv'])
    record['invocation'] = profiles.verify_invocation(record, raw, command)
    result = profiles.parse_output(command['profile'], raw['stdout'], raw['stderr'], exit_code, command['target'])
    record.update(result=result, verdict=profiles.adjudicate(result, record['check']['expected']))
    return record


def raw_record(directory, record, kind, data):
    core.require(type(data) is bytes and len(data) <= capture.MAX_OUTPUT, 'L1_RUNNER_OUTPUT_LIMIT')
    name = 'raw/%05d.%s' % (record['ordinal'], kind)
    return directory / name, {'path': name, 'bytes': len(data), 'sha256': core.sha256(data)}


def verify_pipeline(repo, export, source, base, directory, run, mode):
    """Only the explicit CLI run command supplies the fixed rootless capsule."""
    export, directory = Path(export), Path(directory)
    visit_phases(repo, export, source, base, lambda tree, record: record)
    directory.mkdir(mode=0o700, exist_ok=False)
    (directory / 'raw').mkdir(mode=0o700)
    def perform(tree, record):
        with tempfile.TemporaryDirectory(prefix='intake-manual-snapshot-') as tmp:
            workspace = tree.materialize(Path(tmp) / 'source')
            process = run(workspace, record['command'], record['timeout'] + 910)
            for kind in ('stdout', 'stderr'):
                data = getattr(process, kind)
                path, record[kind] = raw_record(directory, record, kind, data)
                with path.open('xb') as stream:
                    stream.write(data)
            tree.check_workspace(workspace)
            return adjudicate(record, process.stdout, process.stderr, process.returncode)
    result = visit_phases(repo, export, source, base, perform)
    result.update(mode=mode, status='manual-results')
    with (directory / 'receipt.json').open('xb') as stream:
        stream.write(core.canonical(result))
    return result


def verify_receipt(repo, export, source, base, directory):
    directory = Path(directory)
    receipt = core.strict_json(read_plain(directory / 'receipt.json', 32 * 1024 * 1024))
    core.require(type(receipt) is dict and type(receipt.get('checks')) is list, 'L1_RESULT_PLAN')
    def replay(tree, record):
        ordinal = record['ordinal']
        core.require(ordinal < len(receipt['checks']), 'L1_RESULT_PLAN')
        saved = receipt['checks'][ordinal]
        raw = {}
        for kind in ('stdout', 'stderr'):
            data = read_plain(directory / ('raw/%05d.%s' % (ordinal, kind)), capture.MAX_OUTPUT)
            _, item = raw_record(directory, record, kind, data)
            core.require(core.canonical(saved.get(kind)) == core.canonical(item), 'L1_HASH_RAW_LOG')
            record[kind] = item
            raw[kind] = data
        return adjudicate(record, raw['stdout'], raw['stderr'], saved.get('exit_code'))
    rebuilt = visit_phases(repo, Path(export), source, base, replay)
    mode = receipt.get('mode')
    core.require(mode == 'benign-test-fixture' or type(mode) is str and
                 re.fullmatch(r'rootless-podman:sha256:[a-f0-9]{64}', mode), 'L1_MANUAL_CAPTURE_MODE')
    rebuilt.update(mode=mode, status='manual-results')
    core.require(core.canonical(rebuilt) == core.canonical(receipt), 'L1_MANUAL_RECEIPT_REPLAY')
    return rebuilt


def verify_original(repo, export, source, base, directory):
    """Replay the raw offline evidence emitted by the original provisioned L1-02-P supervisor."""
    directory = Path(directory)
    receipt = core.strict_json(read_plain(directory / 'receipt.json', 32 * 1024 * 1024))
    manifest, audit = read_export(Path(export), source, base)
    bundle = core.strict_json(read_plain(directory / 'bundle.json', 2 * core.MAX_DELIVERY))
    index = bundle['index']
    digest = core.sha256(core.canonical({k: v for k, v in bundle.items() if k != 'binding'}))
    core.require(bundle.get('schema') == 'geometry-patch-intake-bundle/1' and bundle.get('binding') == digest
                 and receipt.get('binding') == digest and receipt.get('context') == bundle.get('context')
                 and bundle.get('base_sha') == base and bundle.get('branch') == audit['branch']
                 and index.get('id') == audit['index'] and core.issue_number(index) == bundle.get('issue')
                 and core.sha256(index['body'].encode()) == audit['index_body_sha256']
                 and core.canonical(core.extract_manifest(index)) == core.canonical(manifest)
                 and core.canonical(bundle['manifest']) == core.canonical(manifest)
                 and bundle.get('manifest_sha256') == core.sha256(core.canonical(manifest)), 'L1_MANUAL_ORIGINAL_BINDING')
    parts = bundle['comments']
    comments = {part['id']: part for part in parts}
    wanted = {part['id'] for artifact in manifest['artifacts'] for part in artifact['comments']}
    core.require(len(comments) == len(parts) and wanted == set(comments), 'L1_BUNDLE_COMMENTS')
    for artifact in manifest['artifacts']:
        core.decode_artifact(artifact, comments, manifest['source_issue'])
    core.require(receipt.get('schema') == 'geometry-patch-intake-receipt/1' and
                 receipt.get('status') == 'verified' and receipt.get('mode') == 'isolated-root-supervisor'
                 and receipt.get('base_sha') == base and type(receipt.get('checks')) is list,
                 'L1_MANUAL_ORIGINAL_RECEIPT')
    def replay(tree, record):
        n = record['ordinal']
        core.require(n < len(receipt['checks']), 'L1_RESULT_PLAN')
        saved = receipt['checks'][n]
        core.require(type(saved) is dict and saved.get('matched') is True, 'L1_MANUAL_ORIGINAL_RECEIPT')
        # Historical supervisors used absolute controller and workspace locations.
        # verify_invocation checks both argv vectors lexically against those original locations.
        record['command'] = saved.get('command')
        raw = {}
        for kind in ('stdout', 'stderr'):
            data = read_plain(directory / ('raw/%05d.%s' % (n, kind)), capture.MAX_OUTPUT)
            _, item = raw_record(directory, record, kind, data)
            core.require(core.canonical(saved.get(kind)) == core.canonical(item), 'L1_HASH_RAW_LOG')
            raw[kind] = data
        adjudicate(record, raw['stdout'], raw['stderr'], saved.get('exit_code'))
        fields = ('ordinal', 'label', 'check', 'needs', 'timeout', 'executed', 'invocation', 'result', 'verdict')
        core.require(all(core.canonical(saved.get(k)) == core.canonical(record[k]) for k in fields),
                     'L1_MANUAL_RECEIPT_REPLAY')
        return record
    rebuilt = visit_phases(repo, Path(export), source, base, replay)
    core.require(len(rebuilt['checks']) == len(receipt['checks']) and receipt.get('branch') == 'intake/' + str(rebuilt['index'])
                 and receipt.get('final_tree') == rebuilt['final_tree'], 'L1_RESULT_PLAN')
    steps = receipt.get('steps')
    core.require(type(steps) is list and len(steps) == len(rebuilt['steps']) and
                 all(all(a.get(k) == b[k] for k in ('artifact_id', 'tree', 'files')) for a, b in zip(steps, rebuilt['steps'])),
                 'L1_MANUAL_AUDIT_TREE')
    withdrawn = receipt.get('withdrawals')
    core.require(type(withdrawn) is list and len(withdrawn) == len(rebuilt['withdrawals']) and
                 all(a.get('restored') is True and all(a.get(k) == v for k, v in b.items())
                     for a, b in zip(withdrawn, rebuilt['withdrawals'])), 'L1_WITHDRAWAL_RESTORE')
    rebuilt.update(mode='original-supervisor-raw-replay', status='manual-results')
    return rebuilt


class Capsule:
    """Use a pre-provisioned rootless Linux Podman store and an operator-pinned local image."""
    helpers = ('intake_test_driver.py', 'intake_capture.py', 'intake_runners.py', 'intake_python_runner.py',
               'intake_node_reporter.cjs', 'intake_canvas_runner.py')

    def __init__(self, image):
        core.require(sys.platform == 'linux' and os.geteuid() != 0 and
                     re.fullmatch(r'sha256:[a-f0-9]{64}', image), 'L1_MANUAL_LINUX_ROOTLESS')
        self.image = image
        self.engine = '/usr/bin/podman'
        # Rootless runtime socket and HOME select the operator's local image store. The candidate
        # receives only the fixed environment below. Remote engines and automatic image pulls are disabled.
        self.env = {key: os.environ[key] for key in ('HOME', 'XDG_RUNTIME_DIR') if key in os.environ}
        self.env['PATH'] = '/usr/bin:/bin'
        status = subprocess.run([self.engine, '--remote=false', 'info', '--format', '{{.Host.Security.Rootless}}'],
                                env=self.env, capture_output=True, timeout=30, check=True)
        core.require(status.stdout.strip() == b'true', 'L1_MANUAL_LINUX_ROOTLESS')

    def __call__(self, workspace, argv, timeout):
        with tempfile.TemporaryDirectory(prefix='intake-manual-control-') as tmp:
            controller = Path(tmp) / 'controller'
            scripts = controller / '.github/scripts'
            scripts.mkdir(parents=True)
            for helper in self.helpers:
                shutil.copyfile(HERE / helper, scripts / helper)
            (controller / 'tests').mkdir()
            shutil.copyfile(HERE.parents[1] / 'tests/_unittest_runner.py', controller / 'tests/_unittest_runner.py')
            name = 'geometry-intake-' + uuid.uuid4().hex
            core.require(not any(',' in str(x) for x in (workspace, controller)), 'L1_MANUAL_MOUNT_PATH')
            cmd = [self.engine, '--remote=false', 'run', '--name', name, '--rm', '--pull=never',
                   '--network=none', '--read-only', '--read-only-tmpfs=false', '--cap-drop=ALL',
                   '--security-opt=no-new-privileges', '--user=65534:65534', '--pids-limit=256',
                   '--memory=2g', '--cpus=2', '--http-proxy=false', '--image-volume=ignore',
                   '--tmpfs=/tmp:rw,nosuid,nodev,size=1g,mode=1777', '--workdir=/candidate',
                   '--mount', f'type=bind,source={workspace},destination=/candidate,ro',
                   '--mount', f'type=bind,source={controller},destination=/controller,ro',
                   '--entrypoint=/usr/bin/env', self.image, '-i', 'PATH=/usr/bin:/bin', 'HOME=/tmp',
                   'TMPDIR=/tmp', 'LANG=C.UTF-8', 'LC_ALL=C.UTF-8', *argv]
            proc = subprocess.Popen(cmd, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True)
            try:
                stdout, stderr = capture.collect_output(proc, timeout)
                return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                proc.stdout.close()
                proc.stderr.close()
                subprocess.run([self.engine, '--remote=false', 'rm', '--force', '--ignore', name],
                               env=self.env, capture_output=True, timeout=30, check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='action', required=True)
    for name in ('run', 'verify', 'verify-original'):
        item = modes.add_parser(name)
        item.add_argument('--repo', type=Path, required=True)
        item.add_argument('--export', type=Path, required=True)
        item.add_argument('--index-body', type=Path, required=True)
        item.add_argument('--index-id', type=int, required=True)
        item.add_argument('--base-sha', required=True)
        item.add_argument('--results', type=Path, required=True)
        if name == 'run':
            item.add_argument('--image-id', required=True)
    args = parser.parse_args(argv)
    source = read_export(args.export, args.index_body, args.base_sha)[1]
    core.require(source['index'] == args.index_id, 'L1_MANUAL_INDEX_ID')
    params = (args.repo, args.export, args.index_body, args.base_sha, args.results)
    if args.action == 'run':
        verify_pipeline(*params, Capsule(args.image_id), 'rootless-podman:' + args.image_id)
    result = verify_original(*params) if args.action == 'verify-original' else verify_receipt(*params)
    print(json.dumps({'status': result['status'], 'mode': result['mode'], 'checks': len(result['checks']),
                      'withdrawals': len(result['withdrawals']), 'final_tree': result['final_tree']}, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError, IndexError) as exc:
        print('人工驗證中止 ' + str(getattr(exc, 'code', type(exc).__name__)), file=sys.stderr)
        raise SystemExit(2)
