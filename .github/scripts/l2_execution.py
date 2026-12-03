#!/usr/bin/env python3
"""L2's trusted, credential-free execution boundary.

Only this host controller talks to GitHub. Candidate code runs on private
copies, with a read-only GET snapshot, in a stopped-before-collection container.
Replay adapters preserve the original validators; they are not the sandbox.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

REPOSITORY = 'ZhiQiYang/geometry-axiom'
IMAGE = 'ubuntu@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a'
SNAPSHOT_SCHEMA = 'geometry-l2-api-snapshot/1'
MAX_RESPONSE = 256 * 1024 * 1024
MAX_SNAPSHOT = 1024 * 1024 * 1024
MAX_OUTPUT = 1024 * 1024 * 1024
MAX_PROCESS_LOG = 32 * 1024 * 1024
METADATA = frozenset({
    'GITHUB_ACTIONS', 'GITHUB_ACTOR', 'GITHUB_TRIGGERING_ACTOR',
    'GITHUB_REPOSITORY', 'GITHUB_REPOSITORY_ID', 'GITHUB_REPOSITORY_OWNER',
    'GITHUB_REPOSITORY_OWNER_ID', 'GITHUB_REF', 'GITHUB_SHA', 'GITHUB_EVENT_NAME',
    'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_WORKFLOW_REF', 'GITHUB_JOB',
    'GITHUB_WORKSPACE', 'GITHUB_EVENT_PATH', 'EVENT_NAME', 'BASE_REF',
    'L2_STATE_DIR', 'L2_TRUSTED_CONTEXT', 'L2_PREPARED_PR', 'L2_PREPARED_HEAD',
    'L2_PREPARED_BASE', 'L2_SOURCE_HEAD', 'L2_PUBLISHED_HEAD',
    'GEOMETRY_TEST_URL', 'GEOMETRY_FEEDBACK_DIR', 'GEOMETRY_TEST_BRIDGE',
    'GEOMETRY_BRIDGE', 'GEOMETRY_MODEL_BASE', 'GEOMETRY_TEST_NODE',
    'GEOMETRY_TEST_CHROME', 'CHROME_BIN', 'CI',
    'L2_ISOLATED', 'PR_HEAD', 'BASE_SHA', 'HEAD_SHA', 'EXECUTION_SHA',
    'EXPECTED_EXECUTION_SHA', 'PR_HEAD_SHA', 'REGISTRY_RESULT', 'BROWSER_RESULT',
    'GEOMETRY_CHROME', 'GEOMETRY_CHROME_FLAGS', 'GEOMETRY_BROWSER_SUITE',
    'GEOMETRY_CANVAS_SHARD', 'GEOMETRY_GRID_SYSTEM_SCREENSHOT_DIR',
    'GEOMETRY_R14_SCREENSHOT_DIR', 'GEOMETRY_DOCUMENT_SCREENSHOT_DIR',
})


def require(ok, code):
    if not ok:
        raise ValueError(code)


def _unique(items):
    result = {}
    for key, value in items:
        require(key not in result, 'L2H_DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=_unique)


def clean_environment(values=None):
    """Never inherit credentials, loader hooks, Git config, or runner files."""
    values = os.environ if values is None else values
    result = {key: str(values[key]) for key in METADATA if key in values}
    result.update({'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': '/tmp/l2-home',
                   'TMPDIR': '/tmp', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
                   'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
                   'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
                   'GIT_TERMINAL_PROMPT': '0'})
    # Host runner files never pass through. The trusted wrapper may explicitly
    # map its private state files using separate names before launching Docker.
    state = str(values.get('L2_STATE_DIR', ''))
    for internal, target in (('L2_PRIVATE_OUTPUT', 'GITHUB_OUTPUT'),
                             ('L2_PRIVATE_ENV', 'GITHUB_ENV'),
                             ('L2_PRIVATE_TEMP', 'RUNNER_TEMP')):
        value = str(values.get(internal, ''))
        if value:
            require(value.startswith('/') and '..' not in value.split('/')
                    and ((state.startswith('/') and state != '/' and value.startswith(state.rstrip('/') + '/'))
                         or (internal == 'L2_PRIVATE_TEMP' and (value == '/tmp'
                             or (state.startswith('/') and state != '/' and value == state)))),
                    'L2H_PRIVATE_RUNNER_PATH')
            result[internal] = result[target] = value
    # These paths are assigned by the host controller, not copied from PATH or
    # PYTHONPATH. They only enable offline compatibility inside the container.
    node = str(values.get('L2_NODE_BIN', ''))
    if re.fullmatch(r'/opt/hostedtoolcache/node/[0-9]+\.[0-9]+\.[0-9]+/x64/bin', node):
        result['L2_NODE_BIN'] = node
        result['PATH'] = node + ':' + result['PATH']
    replay = str(values.get('L2_API_DIR', ''))
    snapshot = str(values.get('L2_API_SNAPSHOT', ''))
    if (replay.startswith('/') and replay.endswith('/.github/scripts/l2_api')
            and '..' not in replay.split('/') and ',' not in replay
            and snapshot.startswith('/') and '..' not in snapshot.split('/')):
        result.update({'L2_API_DIR': replay, 'L2_API_SNAPSHOT': snapshot,
                       'PYTHONPATH': replay, 'PATH': replay + ':' + result['PATH']})
    return result


def endpoint(value):
    require(isinstance(value, str) and (value == '' or re.fullmatch(
        r'/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+(?:\?[A-Za-z0-9_=&-]+)?', value))
        and '..' not in value and '/./' not in value and not value.endswith('/.'),
        'L2H_REPLAY_REFUSED')
    return value


class Replay:
    def __init__(self, snapshot):
        require(type(snapshot) is dict and snapshot.get('schema') == SNAPSHOT_SCHEMA
                and type(snapshot.get('responses')) is dict, 'L2H_REPLAY_REFUSED')
        require(len(snapshot['responses']) <= 4096, 'L2H_REPLAY_REFUSED')
        self.responses = snapshot['responses']

    def bytes(self, method, path, data=None, **options):
        require(method == 'GET' and data is None and not options, 'L2H_REPLAY_REFUSED')
        endpoint(path)
        require(path in self.responses and type(self.responses[path]) is str, 'L2H_REPLAY_REFUSED')
        try:
            raw = base64.b64decode(self.responses[path], validate=True)
        except (ValueError, TypeError) as error:
            raise ValueError('L2H_REPLAY_REFUSED') from error
        require(len(raw) <= MAX_RESPONSE, 'L2H_REPLAY_REFUSED')
        return raw

    def json(self, method, path, data=None):
        return parse(self.bytes(method, path, data))

    def pages(self, path, field):
        rows = []
        for page in range(1, 101):
            response = self.json('GET', path + ('&' if '?' in path else '?')
                                 + 'per_page=100&page=' + str(page))
            values = response[field]
            require(type(values) is list, 'L2H_REPLAY_PAGE')
            rows.extend(values)
            if len(values) < 100:
                return rows
        raise ValueError('L2H_REPLAY_PAGE_LIMIT')


class Recorder(Replay):
    def __init__(self, api):
        self.api = api
        self.responses = {}
        self.total = 0

    def bytes(self, method, path, data=None, **options):
        require(method == 'GET' and data is None and not options, 'L2H_RECORD_GET_ONLY')
        endpoint(path)
        if path not in self.responses:
            require(len(self.responses) < 4096, 'L2H_SNAPSHOT_LIMIT')
            raw = self.api.bytes('GET', path)
            require(type(raw) is bytes and len(raw) <= MAX_RESPONSE, 'L2H_SNAPSHOT_LIMIT')
            self.total += len(raw)
            require(self.total <= MAX_SNAPSHOT, 'L2H_SNAPSHOT_LIMIT')
            self.responses[path] = base64.b64encode(raw).decode('ascii')
        return super().bytes(method, path)

    def snapshot(self):
        return {'schema': SNAPSHOT_SCHEMA, 'responses': dict(self.responses)}


# Descriptive aliases used by callers and documentation.
RecordingAPI = Recorder
ReplayAPI = Replay


def relative(name):
    require(isinstance(name, str) and name and '\\' not in name
            and not any(ord(char) < 32 for char in name), 'L2H_OUTPUT_PATH')
    path = PurePosixPath(name)
    require(not path.is_absolute() and all(part not in ('', '.', '..') for part in name.split('/')),
            'L2H_OUTPUT_PATH')
    return path


def regular(root, name, *, limit=MAX_RESPONSE):
    """Read only an in-tree regular file; never dereference a candidate link."""
    path = Path(root)
    require(stat.S_ISDIR(path.lstat().st_mode), 'L2H_OUTPUT_REGULAR')
    parts = relative(name).parts
    for index, part in enumerate(parts):
        path = path / part
        mode = path.lstat().st_mode
        require(stat.S_ISREG(mode) if index == len(parts) - 1 else stat.S_ISDIR(mode),
                'L2H_OUTPUT_REGULAR')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'L2H_OUTPUT_REGULAR')
        require(info.st_size <= limit, 'L2H_OUTPUT_SIZE')
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, 'L2H_OUTPUT_SIZE')
    return raw


def collect(source, destination, names, *, max_bytes=MAX_OUTPUT):
    """After container removal, copy only named, bounded regular data files."""
    source, destination = Path(source), Path(destination)
    checked = []
    total = 0
    require(len(names) == len(set(names)) and len(names) <= 4096, 'L2H_OUTPUT_PATH')
    for name in names:
        relative(name)
        raw = regular(source, name, limit=max_bytes - total)
        total += len(raw)
        require(total <= max_bytes, 'L2H_OUTPUT_SIZE')
        checked.append((name, raw))
    destination.mkdir(parents=True, exist_ok=True)
    require(stat.S_ISDIR(destination.lstat().st_mode), 'L2H_OUTPUT_REGULAR')
    for name, raw in checked:
        target = destination
        for part in relative(name).parts[:-1]:
            target = target / part
            target.mkdir(exist_ok=True)
            require(stat.S_ISDIR(target.lstat().st_mode), 'L2H_OUTPUT_REGULAR')
        target = target / relative(name).name
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
    return [name for name, _ in checked]


def copy_checkout(source, destination):
    source, destination = Path(source), Path(destination)
    metadata = source / '.git'
    require(metadata.exists() and stat.S_ISDIR(metadata.lstat().st_mode), 'L2H_PRIVATE_GIT_DIRECTORY')
    for name in ('commondir', 'objects/info/alternates', 'objects/info/http-alternates'):
        item = metadata / name
        require(not item.exists() and not item.is_symlink(), 'L2H_PRIVATE_GIT_DIRECTORY')
    for directory, folders, files in os.walk(source, followlinks=False):
        for name in folders + files:
            item = Path(directory) / name
            mode = item.lstat().st_mode
            require(stat.S_ISDIR(mode) or stat.S_ISREG(mode) or stat.S_ISLNK(mode), 'L2H_CHECKOUT_TYPE')
            if item.is_relative_to(metadata):
                require(not stat.S_ISLNK(mode), 'L2H_PRIVATE_GIT_DIRECTORY')
    # copy2 copies bytes; it never uses clone --shared, os.link, or git alternates.
    return shutil.copytree(source, destination, symlinks=True, copy_function=shutil.copy2)


def prepare_writable(*paths):
    """Give uid 65534 only its disposable copies, never the original checkout."""
    paths = [Path(path).absolute() for path in paths]
    for path in paths:
        require(stat.S_ISDIR(path.lstat().st_mode), 'L2H_PRIVATE_DIRECTORY')
    if os.geteuid() != 0:
        subprocess.run(['sudo', '-n', 'chown', '-hR', '65534:65534', '--', *map(str, paths)],
                       check=True, capture_output=True, timeout=120, env=clean_environment({}))
        return
    for root in paths:
        os.chown(root, 65534, 65534, follow_symlinks=False)
        for directory, folders, files in os.walk(root, followlinks=False):
            for name in folders + files:
                os.chown(Path(directory) / name, 65534, 65534, follow_symlinks=False)


@contextmanager
def private_directory():
    # The caller cannot nominate a deletion target. The candidate only sees
    # bind-mounted children of this fresh, controller-owned directory.
    folder = Path(tempfile.mkdtemp(prefix='l2-isolation-'))
    try:
        yield folder
    finally:
        try:
            shutil.rmtree(folder)
        except PermissionError:
            # A hosted runner's ordinary uid cannot remove uid-65534 children.
            # Ordinary synthetic fixtures need no privilege escalation.
            subprocess.run(['sudo', '-n', 'rm', '-rf', '--', str(folder)], check=True,
                           capture_output=True, timeout=120, env=clean_environment({}))


def require_docker():
    docker = shutil.which('docker')
    require(docker is not None, 'L2H_DOCKER_REQUIRED')
    return docker


def _node_runtime():
    node = shutil.which('node')
    if node is None:
        return None
    path = Path(node).resolve()
    if path.is_relative_to('/usr'):
        return None
    if re.fullmatch(r'/opt/hostedtoolcache/node/[0-9]+\.[0-9]+\.[0-9]+/x64/bin/node', str(path)):
        return path.parents[2]
    # An unfamiliar developer-machine runtime does not enlarge the mount set.
    # If the approved /usr and hostedtoolcache runtimes are absent, tools fail
    # inside the container; there is no host-execution fallback.
    return None


def _mount(source, destination, readonly=False):
    require(str(source).startswith('/') and str(destination).startswith('/')
            and not any(char in str(source) + str(destination) for char in ',\r\n'), 'L2H_MOUNT_PATH')
    return ['--mount', 'type=bind,src=' + str(source) + ',dst=' + str(destination)
            + (',readonly' if readonly else '')]


def docker_command(name, source, trusted, state, temporary, source_inside,
                   trusted_inside, state_inside, env, argv):
    require(re.fullmatch(r'l2-[a-z0-9-]+', name), 'L2H_CONTAINER_NAME')
    command = ['docker', 'run', '--name=' + name, '--platform=linux/amd64', '--network=none',
               '--cap-drop=ALL', '--security-opt=no-new-privileges', '--user=65534:65534',
               '--read-only', '--pids-limit=256', '--memory=4g', '--cpus=2',
               '--ipc=private', '--pid=', '--log-driver=none', '--init',
               '--workdir=' + str(source_inside)]
    command += _mount(Path(source).absolute(), source_inside)
    command += _mount(Path(trusted).absolute(), trusted_inside, True)
    command += _mount(Path(state).absolute(), state_inside)
    command += _mount(Path(temporary).absolute(), '/tmp')
    # A bind over all of /usr hides Docker's injected /sbin/docker-init on
    # Ubuntu's merged /usr. Keep the image's /usr/sbin and mount tools read-only.
    for system in ('/usr/bin', '/usr/lib', '/usr/share'):
        command += _mount(system, system, True)
    for system in ('/usr/include', '/usr/lib32', '/usr/lib64', '/usr/libexec', '/usr/local',
                   '/etc/fonts', '/etc/ld.so.cache', '/opt/google/chrome'):
        if Path(system).exists():
            command += _mount(system, system, True)
    runtime = _node_runtime()
    values = dict(env)
    if runtime:
        command += _mount(runtime, runtime, True)
        values['L2_NODE_BIN'] = str(runtime / 'x64/bin')
    inputs = Path(state) / 'inputs'
    if inputs.exists():
        require(stat.S_ISDIR(inputs.lstat().st_mode), 'L2H_INPUT_DIRECTORY')
        command += _mount(inputs.absolute(), str(Path(state_inside) / 'inputs'), True)
        helper = inputs / 'l2-integration-context.py'
        if helper.exists() or helper.is_symlink():
            require(stat.S_ISREG(helper.lstat().st_mode), 'L2H_TRUSTED_HELPER_REGULAR')
            target = Path(state) / 'l2-integration-context.py'
            require(target.exists() and stat.S_ISREG(target.lstat().st_mode), 'L2H_TRUSTED_HELPER_REGULAR')
            command += _mount(helper.absolute(), str(Path(state_inside) / target.name), True)
    for key, value in sorted(clean_environment(values).items()):
        require('\x00' not in value, 'L2H_ENVIRONMENT_VALUE')
        command += ['--env', key + '=' + value]
    return command + [IMAGE, *map(str, argv)]


def launch(argv, name, logs, *, timeout=1200):
    """No child stdout is forwarded to the Actions command parser."""
    docker = require_docker()
    argv = [docker, *argv[1:]]
    logs = Path(logs)
    logs.mkdir(parents=True, exist_ok=True)
    process = None
    try:
        with (logs / 'container.stdout').open('xb') as stdout, (logs / 'container.stderr').open('xb') as stderr:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, env=clean_environment({}))
            deadline = time.monotonic() + timeout
            written = {stdout: 0, stderr: 0}
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ, stdout)
                selector.register(process.stderr, selectors.EVENT_READ, stderr)
                while selector.get_map():
                    require(time.monotonic() < deadline, 'L2H_CONTAINER_TIMEOUT')
                    for key, _ in selector.select(timeout=0.25):
                        raw = os.read(key.fileobj.fileno(), 65536)
                        if not raw:
                            selector.unregister(key.fileobj)
                            continue
                        written[key.data] += len(raw)
                        require(written[key.data] <= MAX_PROCESS_LOG, 'L2H_CONTAINER_LOG_LIMIT')
                        key.data.write(raw)
            return process.wait(timeout=10)
    finally:
        # Even a failed CLI, cancellation, or overlong log must not leave a
        # descendant able to mutate outputs while the host is collecting them.
        try:
            removed = subprocess.run([docker, 'rm', '-f', name], stdin=subprocess.DEVNULL,
                                     capture_output=True, timeout=60, env=clean_environment({}))
        finally:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=10)
                process.stdout.close()
                process.stderr.close()
        require(removed.returncode == 0, 'L2H_CONTAINER_REMOVAL_REQUIRED')


def _id(value):
    require((type(value) is int and value > 0) or
            (type(value) is str and re.fullmatch(r'[1-9][0-9]*', value)), 'L2H_RECEIPT_ID')
    return str(value)


def _commit(value):
    require(type(value) is str and re.fullmatch(r'[0-9a-f]{40}', value), 'L2H_RECEIPT_COMMIT')
    return value


def _inherited(source, base, name, raw):
    if base is None:
        return False
    _commit(base)
    relative(name)
    result = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false',
                             '-C', str(source), 'show', base + ':' + name],
                            capture_output=True, timeout=120, env=clean_environment({}))
    return result.returncode == 0 and result.stdout == raw


def record_receipts(api, source, base=None):
    """Inspect JSON only on the host; never import or execute PR validators."""
    source = Path(source)
    paths = []
    for relative_root, recursive in (('tests/registry-evidence/native', False),
                                     ('geometry-web/canvas-registry', True)):
        folder = source
        missing = False
        for part in relative_root.split('/'):
            folder = folder / part
            if not folder.exists() and not folder.is_symlink():
                missing = True
                break
            require(stat.S_ISDIR(folder.lstat().st_mode), 'L2H_OUTPUT_REGULAR')
        if missing:
            continue
        for directory, directories, files in os.walk(folder, followlinks=False):
            require(all(stat.S_ISDIR((Path(directory) / name).lstat().st_mode)
                        for name in directories), 'L2H_OUTPUT_REGULAR')
            for name in files:
                if name.endswith('.json'):
                    paths.append(Path(directory) / name)
                    require(len(paths) <= 4096, 'L2H_RECEIPT_COUNT')
            if not recursive:
                break
    total = 0
    for path in sorted(paths):
        name = path.relative_to(source).as_posix()
        raw = regular(source, name)
        total += len(raw)
        require(total <= MAX_SNAPSHOT, 'L2H_RECEIPT_SIZE')
        data = parse(raw)
        if type(data) is not dict:
            continue
        schema = data.get('schema')
        if schema == 'geometry-native-ci-receipt/1':
            if _inherited(source, base, name, raw):
                continue
            api.bytes('GET', '/actions/runs/' + _id(data['run']['id']) + '/attempts/' + _id(data['run']['run_attempt']))
            api.bytes('GET', '/actions/jobs/' + _id(data['job']['id']))
            artifact = '/actions/artifacts/' + _id(data['artifact']['id'])
            api.bytes('GET', artifact)
            api.bytes('GET', artifact + '/zip')
            api.bytes('GET', '/git/commits/' + _commit(data['checkout']['sha']))
        elif schema in ('geometry-canvas-section-cost/1', 'geometry-canvas-unit-cost/1',
                         'geometry-canvas-slot-receipt/1'):
            artifact = data['artifact']
            original = artifact['path']
            require(type(original) is str and original.startswith('geometry-web/canvas-registry/'),
                    'L2H_RECEIPT_PATH')
            archived = regular(source, original)
            if (_inherited(source, base, name, raw) and _inherited(source, base, original, archived)):
                continue
            api.bytes('GET', '/actions/artifacts/' + _id(artifact['id']))
            identity = data['verified'] if schema == 'geometry-canvas-slot-receipt/1' else data['measured']
            api.bytes('GET', '/actions/runs/' + _id(identity['runId']) + '/attempts/' + _id(identity['attempt']))


def record_originals(core, api, context, runs):
    for item in runs['runs']:
        raw, members = core.checked_original(api, context, item)
        if item['kind'] == 'native':
            report = core.parse(members['report.json'])
            core.verify_native_report(report, item['name'], context['source_head'], item['run_id'], item['run_attempt'])
            api.bytes('GET', '/actions/jobs/' + _id(item['job_id']))
            api.bytes('GET', '/git/commits/' + _commit(report['commit_sha']))


def log_names(action, runs=None):
    labels = ['canvas-plan', 'mutation-plan', 'architecture-plan'] if action == 'plan' else [
        'canvas-batch-import', 'mutation-migrate', 'mutation-adopt', 'architecture-original-check',
        'registry-check', 'registry-self-test', 'mutation-check', 'architecture-check']
    names = []
    for index, item in enumerate((runs or {}).get('runs', [])):
        name = item['name'].replace(':', '__')
        if item['kind'] == 'native':
            labels.append('native-import-' + name)
        original = 'original-%03d-%s-%s' % (index, item['kind'], name)
        names.extend([original + '.zip', original + '.json'])
    return names + [label + suffix for label in labels for suffix in ('.stdout', '.stderr', '.command.json')]


def run_action(core, api, action, context, root, trusted, logs, out, *, plan=None, runs=None):
    require(action in ('plan', 'stage'), 'L2H_ACTION')
    require_docker()  # Missing Docker never falls back to executing PR code.
    root, trusted, logs, out = map(lambda path: Path(path).resolve(), (root, trusted, logs, out))
    state_inside = Path(os.environ.get('L2_STATE_DIR', '')).absolute()
    require(os.environ.get('L2_STATE_DIR', '').startswith('/')
            and str(state_inside) != '/' and not out.exists(), 'L2H_STATE_DIRECTORY')
    require(logs.is_relative_to(state_inside) and out.is_relative_to(state_inside)
            and not root.is_relative_to(state_inside) and not trusted.is_relative_to(state_inside), 'L2H_STATE_DIRECTORY')
    out_name, logs_name = out.relative_to(state_inside).as_posix(), logs.relative_to(state_inside).as_posix()
    require(not out_name.startswith('inputs/') and not logs_name.startswith('inputs/'), 'L2H_STATE_DIRECTORY')
    core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)
    recorded = Recorder(api)
    recorded.json('GET', '/pulls/' + str(context['pr_number']))
    core.verify_sources(recorded, context)
    if action == 'stage':
        core.validate_runs(runs, context, plan)
        record_originals(core, recorded, context, runs)
        record_receipts(recorded, root, context['base_sha'])
    with private_directory() as private:
        source, state, temporary = private / 'source', private / 'state', private / 'tmp'
        copy_checkout(root, source)
        state.mkdir()
        temporary.mkdir()
        inputs = state / 'inputs'
        inputs.mkdir()
        request = {'action': action, 'context': context, 'plan': plan, 'runs': runs,
                   'root': '/work', 'trusted': '/trusted', 'logs': str(logs), 'out': str(out)}
        core.save(inputs / 'request.json', request)
        core.save(inputs / 'api.json', recorded.snapshot())
        prepare_writable(source, state, temporary)
        env = dict(os.environ, L2_API_DIR='/trusted/.github/scripts/l2_api',
                   L2_API_SNAPSHOT=str(state_inside / 'inputs/api.json'))
        name = 'l2-' + uuid.uuid4().hex
        argv = docker_command(name, source, trusted, state, temporary, '/work', '/trusted',
                              str(state_inside), env,
                              ['/usr/bin/python3', '-B', '/trusted/.github/scripts/l2_execution.py',
                               'worker', str(state_inside / 'inputs/request.json')])
        code = launch(argv, name, logs, timeout=3000 if action == 'stage' else 1200)
        # launch has removed the container before any candidate-controlled path
        # is inspected. Log contents remain data files, even on failure.
        available = []
        for name in log_names(action, runs):
            relative_name = logs_name + '/' + name
            item = state / relative_name
            if item.exists() or item.is_symlink():
                available.append(relative_name)
        collect(state, state_inside, available)
        require(code == 0, 'L2H_CONTAINER_ACTION_FAILED')
        core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)
        collect(state, state_inside, [out_name])
    result = core.parse(out.read_bytes())
    if action == 'plan':
        core.validate_plan(result, context)
    return result


def worker(request_path):
    import evidence_adopt as core
    import evidence_adopt_stage as stage
    request = core.parse(Path(request_path).read_bytes())
    snapshot = core.parse(Path(os.environ['L2_API_SNAPSHOT']).read_bytes())
    api = Replay(snapshot)
    Path('/tmp/l2-home').mkdir(exist_ok=True)
    require(request['action'] in ('plan', 'stage'), 'L2H_ACTION')
    if request['action'] == 'plan':
        result = stage.plan(core, request['context'], request['root'], request['trusted'], request['logs'])
        core.save(request['out'], result)
    else:
        stage.stage(core, api, request['context'], request['plan'], request['runs'],
                    request['root'], request['trusted'], request['logs'], request['out'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['worker'])
    parser.add_argument('request')
    args = parser.parse_args()
    worker(args.request)
