#!/usr/bin/env python3
"""Trusted main-dispatch shell: private Git tree, no network/token/host commands.

The controller is archived from github.sha outside the target checkout. Every
run step revalidates the current PR and actual merge. Only original artifact
paths and the exact browser=true decision may leave the disposable container.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import uuid

# -I prevents candidate PYTHONPATH/sitecustomize from executing on the host.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2_execution as execution
import l2_integration_context as context

require = execution.require
JOBS = frozenset({'evidence-store', 'native', 'registry-contract', 'native-complete',
                  'path-scope', 'browser', 'browser-canvas-complete'})
SUITES = frozenset({'canvas', 'assembly', 'documents', 'grid', 'r14-panel', 'space', 'timber'})
SCRIPT_LIMIT = 1024 * 1024


def write_input(path, raw):
    path = Path(path)
    require(stat.S_ISDIR(path.parent.lstat().st_mode), 'L2H_INPUT_DIRECTORY')
    temporary = path.with_name('.input-' + uuid.uuid4().hex)
    with temporary.open('xb') as stream:
        stream.write(raw)
    temporary.chmod(0o444)
    os.replace(temporary, path)


def files_under(root, name, pattern=None):
    """An optional original artifact path; any link in that path is refused."""
    root = Path(root); execution.relative(name); start = root / name
    cursor = root
    for part in Path(name).parts:
        cursor = cursor / part
        if not cursor.exists() and not cursor.is_symlink():
            return []
        require(not cursor.is_symlink(), 'L2H_OUTPUT_REGULAR')
    if start.is_file():
        require(pattern is None, 'L2H_OUTPUT_REGULAR')
        return [name]
    require(stat.S_ISDIR(start.lstat().st_mode), 'L2H_OUTPUT_REGULAR')
    names = []
    for directory, folders, files in os.walk(start, followlinks=False):
        for folder in folders:
            require(stat.S_ISDIR((Path(directory) / folder).lstat().st_mode), 'L2H_OUTPUT_REGULAR')
        for filename in files:
            path = Path(directory) / filename
            require(stat.S_ISREG(path.lstat().st_mode), 'L2H_OUTPUT_REGULAR')
            if pattern is None or (path.parent == start and fnmatch.fnmatchcase(filename, pattern)):
                names.append(path.relative_to(root).as_posix())
    return sorted(names)


def artifact_rules(env):
    job = env['GITHUB_JOB']; require(job in JOBS, 'L2H_JOB_ID')
    rules = []
    if job == 'native':
        shard = env.get('L2_NATIVE_SHARD', '')
        require(shard in ('1', '2', '3', '4', '5', '6'), 'L2H_NATIVE_SHARD')
        rules = [('state', 'native-shard-' + shard, None), ('tmp', 'geometry-tests/run_all-logs', None)]
    elif job == 'registry-contract':
        rules = [('state', 'registry-contract.json', None)]
    elif job == 'native-complete':
        rules = [('state', name, None) for name in ('native-sharding-proof', 'native-complete.json', 'archive-mutations')]
    elif job == 'browser-canvas-complete':
        rules = [('state', 'canvas-complete', None)]
    elif job == 'browser':
        suite = env.get('GEOMETRY_BROWSER_SUITE', '')
        require(suite in SUITES, 'L2H_BROWSER_SUITE')
        if suite == 'canvas':
            shard = env.get('GEOMETRY_CANVAS_SHARD', '')
            require(shard in ('1', '2'), 'L2H_CANVAS_SHARD')
            rules += [('state', 'canvas-shard-' + shard, None), ('tmp', 'geometry-wait-trace-artifact', None)]
        if suite == 'r14-panel':
            rules += [('state', 'r14-panel', None), ('tmp', 'geometry-r14-screens', None)]
        if suite == 'assembly':
            rules += [('tmp', 'geometry-tests', 'assembly-*.png')]
        if suite in ('grid', 'canvas'):
            rules += [('tmp', 'geometry-grid-screens', 'grid-trial-*.png')]
        if suite == 'documents':
            rules += [('tmp', 'geometry-document-screens', '*.png')]
    return rules


class ReadAdapter:
    def __init__(self, client):
        self.client = client

    def bytes(self, method, path):
        require(method == 'GET', 'L2H_RECORD_GET_ONLY')
        match = re.fullmatch(r'/actions/artifacts/([1-9][0-9]*)/zip', path)
        if match:
            return self.client.download({'id': int(match.group(1))})
        if hasattr(self.client, 'read_bytes'):
            return self.client.read_bytes(path)
        return json.dumps(self.client(path), sort_keys=True, separators=(',', ':')).encode()


class Job:
    def __init__(self, env=None, *, trusted=None, api=None, launcher=None):
        self.env = os.environ if env is None else env
        self.trusted = Path(trusted or Path(__file__).resolve().parents[2]).absolute()
        self.source = Path(self.env['GITHUB_WORKSPACE']).absolute()
        self.runner = Path(self.env['RUNNER_TEMP']).absolute()
        require(not self.trusted.is_relative_to(self.source) and not self.source.is_relative_to(self.trusted),
                'L2H_CONTROLLER_OUTSIDE_TARGET')
        self.record_path = self.trusted / '.l2-job-state.json'
        self.api = api
        self.launcher = execution.launch if launcher is None else launcher

    def git(self, *args):
        return subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false',
                               '-C', str(self.source), *args], capture_output=True, check=True,
                              timeout=120, env=execution.clean_environment({})).stdout

    def authenticate(self):
        require(self.env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch', 'L2H_DISPATCH_ONLY')
        artifact_rules(self.env)
        event_path = Path(self.env['GITHUB_EVENT_PATH'])
        event_raw = execution.regular(event_path.parent, event_path.name, limit=context.LIMIT)
        client = self.api or context.GitHub(self.env.get('GH_TOKEN', ''))
        recorded = execution.Recorder(ReadAdapter(client))
        checked = context.resolve(self.env, context.unique_json(event_raw),
            lambda path: recorded.json('GET', path),
            lambda artifact: recorded.bytes('GET', '/actions/artifacts/' + str(artifact['id']) + '/zip'))
        actual = self.git('rev-parse', 'HEAD').decode().strip()
        parents = self.git('rev-list', '--parents', '-n', '1', 'HEAD').decode().strip().split()[1:]
        require(actual == checked['execution_sha'] and parents == [checked['base_sha'], checked['pr_head']],
                'L2H_ACTUAL_CHECKOUT')
        original = self.git('show', self.env['GITHUB_SHA'] + ':.github/scripts/l2_integration_context.py')
        helper = execution.regular(self.trusted, '.github/scripts/l2_integration_context.py')
        require(hashlib.sha256(original).digest() == hashlib.sha256(helper).digest(), 'L2H_MAIN_HELPER_BYTES')
        execution.record_receipts(recorded, self.source, checked['base_sha'])
        # Sparse/partial checkouts may not hold the base's sealed catalogs
        # when the PR changed them. Materialize those exact required blobs
        # before copying .git; offline validators must never lazy-fetch.
        for name in ('tests/registry-evidence/native-legacy.json',
                     'tests/registry-evidence/native-legacy-execution.json'):
            if self.git('ls-tree', '-z', checked['base_sha'], '--', name):
                self.git('cat-file', 'blob', checked['base_sha'] + ':' + name)
        return checked, event_raw, recorded.snapshot(), helper

    def identity(self):
        return {key: self.env.get(key, '') for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_JOB',
            'GITHUB_SHA', 'GITHUB_WORKSPACE', 'RUNNER_TEMP', 'L2_NATIVE_SHARD',
            'GEOMETRY_BROWSER_SUITE', 'GEOMETRY_CANVAS_SHARD')}

    def read_record(self):
        record = execution.parse(execution.regular(self.trusted, self.record_path.name, limit=SCRIPT_LIMIT))
        require(record.get('identity') == self.identity(), 'L2H_PRIVATE_JOB_BINDING')
        private = Path(record['private'])
        require(private.parent == self.trusted.parent and private.name.startswith('geometry-l2-private-')
                and stat.S_ISDIR(private.lstat().st_mode) and private.stat().st_uid == os.geteuid(),
                'L2H_PRIVATE_DIRECTORY')
        return record

    def save_record(self, record):
        write_input(self.record_path, (json.dumps(record, sort_keys=True) + '\n').encode())

    def prepare(self, checked):
        if self.record_path.exists():
            record = self.read_record()
            require(record['context'] == checked and record.get('active') is None and not record.get('collected'),
                    'L2H_PRIVATE_JOB_BINDING')
            return record
        private = Path(tempfile.mkdtemp(prefix='geometry-l2-private-', dir=self.trusted.parent))
        execution.copy_checkout(self.source, private / 'source')
        (private / 'tmp').mkdir(); (private / 'tmp/l2-home').mkdir()
        state = private / 'state'; state.mkdir(); state.chmod(0o1777)
        (state / 'inputs').mkdir(); (state / 'commands').mkdir(); (state / 'commands').chmod(0o1777)
        (state / 'l2-integration-context.py').write_bytes(b'')
        execution.prepare_writable(private / 'source', private / 'tmp')
        record = {'identity': self.identity(), 'context': checked, 'private': str(private),
                  'active': None, 'collected': False, 'sequence': 0}
        self.save_record(record)
        return record

    def import_downloads(self, state):
        name = {'native-complete': 'native-shards', 'browser-canvas-complete': 'canvas-shards'}.get(self.env['GITHUB_JOB'])
        if not name or not (self.runner / name).exists():
            return
        destination = state / 'inputs' / name
        if destination.exists():
            return
        names = files_under(self.runner, name)
        execution.collect(self.runner, state / 'inputs', names)
        destination.mkdir(exist_ok=True)
        for directory, folders, files in os.walk(destination):
            Path(directory).chmod(0o555)
            for filename in files:
                (Path(directory) / filename).chmod(0o444)
        # The host owns this link in a sticky parent. Its target is the nested
        # read-only input mount, never the action's original download tree.
        (state / name).symlink_to('inputs/' + name, target_is_directory=True)

    def run(self, script):
        execution.require_docker()
        script = Path(script).absolute()
        require(script.parent == self.runner, 'L2H_RUNNER_SCRIPT_PATH')
        raw_script = execution.regular(self.runner, script.name, limit=SCRIPT_LIMIT)
        checked, event_raw, snapshot, helper = self.authenticate()
        record = self.prepare(checked); private = Path(record['private']); state = private / 'state'
        self.import_downloads(state)
        record['sequence'] += 1
        tag = '%04d-%s' % (record['sequence'], uuid.uuid4().hex)
        write_input(state / 'inputs/event.json', event_raw)
        write_input(state / 'inputs/api.json', (json.dumps(snapshot, sort_keys=True) + '\n').encode())
        write_input(state / 'inputs/l2-integration-context.py', helper)
        write_input(state / ('inputs/' + tag + '.sh'), raw_script)
        for suffix in ('output', 'env'):
            path = state / ('commands/' + tag + '.' + suffix)
            path.touch(mode=0o666, exist_ok=False); path.chmod(0o666)
        values = dict(self.env, L2_ISOLATED='1', L2_STATE_DIR=str(self.runner),
            GITHUB_WORKSPACE=str(self.source), GITHUB_EVENT_PATH=str(self.runner / 'inputs/event.json'),
            L2_TRUSTED_CONTEXT=str(self.runner / 'l2-integration-context.py'),
            L2_API_DIR='/l2-control/.github/scripts/l2_api', L2_API_SNAPSHOT=str(self.runner / 'inputs/api.json'),
            L2_PRIVATE_TEMP=str(self.runner), L2_PRIVATE_OUTPUT=str(self.runner / ('commands/' + tag + '.output')),
            L2_PRIVATE_ENV=str(self.runner / ('commands/' + tag + '.env')))
        name = 'l2-' + uuid.uuid4().hex
        command = execution.docker_command(name, private / 'source', self.trusted, state, private / 'tmp',
            self.source, '/l2-control', self.runner, values,
            ['/bin/bash', '--noprofile', '--norc', '-e', '-o', 'pipefail', str(self.runner / ('inputs/' + tag + '.sh'))])
        record['active'] = name; self.save_record(record)
        # The workflow's original 5/10/15/20/35-minute job/step limits remain
        # authoritative. This outer bound never expands those existing limits.
        status = self.launcher(command, name, self.runner / 'l2-isolated-logs' / tag, timeout=35 * 60)
        record['active'] = None; self.save_record(record)
        require(type(status) is int and 0 <= status <= 255, 'L2H_CHILD_STATUS')
        if self.env.get('L2_SCOPE_OUTPUT') == 'browser' and status == 0:
            raw = execution.regular(state, 'commands/' + tag + '.output', limit=64)
            require(raw == b'browser=true\n', 'L2H_SCOPE_EXACT_TRUE')
            with open(self.env['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
                output.write('browser=true\n')
        print('L2 isolated step completed: exit=' + str(status) + '; raw logs saved as data')
        return status

    def collect(self):
        if not self.record_path.exists():
            print('L2 isolated collection: no candidate step was started')
            return 0
        record = self.read_record()
        require(record.get('active') is None, 'L2H_STOP_BEFORE_COLLECTION')
        require(not record.get('collected'), 'L2H_ALREADY_COLLECTED')
        private = Path(record['private']); selected = {'state': [], 'tmp': []}
        for area, name, pattern in artifact_rules(self.env):
            selected[area].extend(files_under(private / area, name, pattern))
        # Validate every source before creating any host artifact file.
        for area, names in selected.items():
            for name in names:
                execution.regular(private / area, name, limit=execution.MAX_OUTPUT)
        for area, names in selected.items():
            execution.collect(private / area, self.runner if area == 'state' else Path('/tmp'), sorted(set(names)))
        record['collected'] = True; self.save_record(record)
        print('L2 isolated collection completed: ' + str(sum(map(len, selected.values()))) + ' regular data files')
        return 0


def font_script(trusted, temporary):
    raw = execution.regular(trusted, '.github/actions/install-cjk-fonts/action.yml', limit=SCRIPT_LIMIT).decode()
    marker = '    - name: Install Chinese fonts\n'
    require(raw.count(marker) == 1, 'L2H_TRUSTED_FONT_BLOCK')
    block = raw.split(marker, 1)[1]
    require('      run: |\n' in block, 'L2H_TRUSTED_FONT_BLOCK')
    lines = block.split('      run: |\n', 1)[1].splitlines()
    require(lines and all(not line or line.startswith('        ') for line in lines), 'L2H_TRUSTED_FONT_BLOCK')
    result = '\n'.join(line[8:] if line else '' for line in lines) + '\n'
    path = str(Path(temporary).absolute())
    require(re.fullmatch(r'/[A-Za-z0-9_./-]+', path) and '..' not in Path(path).parts, 'L2H_FONT_TEMP_PATH')
    result = result.replace('${{ runner.temp }}', path)
    require('${{' not in result and 'uses:' not in result, 'L2H_TRUSTED_FONT_BLOCK')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('script', nargs='?')
    parser.add_argument('--collect', action='store_true')
    parser.add_argument('--install-fonts', action='store_true')
    args = parser.parse_args(argv)
    try:
        job = Job()
        if args.collect:
            require(not args.script and not args.install_fonts, 'L2H_ARGUMENTS')
            return job.collect()
        if args.install_fonts:
            require(not args.script, 'L2H_ARGUMENTS')
            job.authenticate()
            # Fresh directory: no Actions cache restore/save or candidate data
            # can supply a .deb before privileged trusted font installation.
            directory = Path(tempfile.mkdtemp(prefix='geometry-l2-fonts-', dir=job.trusted.parent))
            script = directory / 'install.sh'; script.write_text(font_script(job.trusted, directory), newline='\n')
            return subprocess.run(['/bin/bash', '--noprofile', '--norc', '-e', '-o', 'pipefail', str(script)],
                check=False, env=execution.clean_environment({}), timeout=8 * 60).returncode
        require(args.script is not None, 'L2H_ARGUMENTS')
        return job.run(args.script)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        code = re.sub(r'[^A-Za-z0-9_-]', '_', str(error))[:180]
        print('L2 isolated step refused: ' + code, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
