#!/usr/bin/env python3
"""Offline synthetic controls for every main-dispatch integration run step."""
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE.parent / 'workflows/integration-tests.yml'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def job_blocks(text):
    return dict((match.group(1), match.group(2)) for match in re.finditer(
        r'^  ([a-z][a-z0-9-]+):\n(.*?)(?=^  [a-z][a-z0-9-]+:\n|\Z)',
        text.split('\njobs:\n', 1)[1], re.M | re.S))


class SyntheticJob:
    """Actual local Git merge + fake authenticated API; never calls GitHub."""
    def __init__(self, directory, module):
        self.directory, self.module = Path(directory), module
        self.source = self.directory / 'target'; self.source.mkdir()
        self.trusted = self.directory / 'trusted'; (self.trusted / '.github/scripts').mkdir(parents=True)
        self.runner = self.directory / 'runner'; self.runner.mkdir()
        self.event = self.directory / 'event.json'
        for filename in ('l2_integration_context.py', 'l2_execution.py'):
            shutil.copyfile(HERE / filename, self.trusted / '.github/scripts' / filename)
        action = self.trusted / '.github/actions/install-cjk-fonts/action.yml'
        action.parent.mkdir(parents=True)
        action.write_bytes((HERE.parent / 'actions/install-cjk-fonts/action.yml').read_bytes())
        self.git('init', '-b', 'main'); self.git('config', 'user.name', 'Synthetic')
        self.git('config', 'user.email', 'synthetic@example.invalid')
        stored = self.source / '.github/scripts/l2_integration_context.py'; stored.parent.mkdir(parents=True)
        stored.write_bytes((HERE / 'l2_integration_context.py').read_bytes())
        (self.source / 'base.txt').write_text('base\n')
        for filename in ('native-legacy.json', 'native-legacy-execution.json'):
            catalog = self.source / 'tests/registry-evidence' / filename
            catalog.parent.mkdir(parents=True, exist_ok=True)
            catalog.write_text('original catalog\n')
        self.git('add', '.'); self.git('commit', '-m', 'base')
        self.git('checkout', '-b', 'candidate'); (self.source / 'candidate.txt').write_text('candidate\n')
        for filename in ('native-legacy.json', 'native-legacy-execution.json'):
            (self.source / 'tests/registry-evidence' / filename).write_text('candidate catalog\n')
        self.git('add', '.'); self.git('commit', '-m', 'candidate'); self.head = self.git('rev-parse', 'HEAD')
        self.git('checkout', 'main'); (self.source / 'main.txt').write_text('main\n')
        self.git('add', '.'); self.git('commit', '-m', 'main'); self.base = self.git('rev-parse', 'HEAD')
        self.git('merge', '--no-ff', 'candidate', '-m', 'real test merge'); self.merge = self.git('rev-parse', 'HEAD')
        owner = {'login': 'ZhiQiYang', 'id': 59477728, 'type': 'User'}
        repo = {'id': 1375165580, 'full_name': 'ZhiQiYang/geometry-axiom', 'fork': False}
        self.env = dict(GITHUB_ACTIONS='true', GITHUB_REPOSITORY=repo['full_name'],
            GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REF='refs/heads/main',
            GITHUB_WORKFLOW_REF=repo['full_name'] + '/.github/workflows/integration-tests.yml@refs/heads/main',
            GITHUB_ACTOR='ZhiQiYang', GITHUB_TRIGGERING_ACTOR='ZhiQiYang', GITHUB_RUN_ID='123',
            GITHUB_RUN_ATTEMPT='1', GITHUB_JOB='native', L2_NATIVE_SHARD='1',
            GITHUB_SHA=self.base, GITHUB_WORKSPACE=str(self.source), RUNNER_TEMP=str(self.runner),
            GITHUB_EVENT_PATH=str(self.event), GH_TOKEN='synthetic-secret-not-for-children',
            GITHUB_OUTPUT=str(self.runner / 'host-output'), GITHUB_ENV=str(self.runner / 'host-env'))
        self.event.write_text(json.dumps({'sender': owner, 'inputs': {'pr_number': '536', 'expected_head': self.head}}))
        self.responses = {'': repo, '/actions/runs/123': {'id': 123, 'run_attempt': 1, 'actor': owner, 'triggering_actor': owner},
            '/pulls/536': {'number': 536, 'state': 'open', 'merged': False,
                'base': {'ref': 'main', 'sha': self.base, 'repo': repo},
                'head': {'ref': 'candidate', 'sha': self.head, 'repo': repo}, 'merge_commit_sha': self.merge},
            '/git/commits/' + self.merge: {'sha': self.merge, 'parents': [{'sha': self.base}, {'sha': self.head}]}}
        self.commands = []
        self.job = module.Job(self.env, trusted=self.trusted, api=self.api, launcher=self.launch)

    def git(self, *args):
        return subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-C', str(self.source), *args],
            capture_output=True, text=True, timeout=30, check=True).stdout.strip()

    def api(self, path):
        return copy.deepcopy(self.responses[path])

    def script(self, text):
        path = self.runner / ('step-%d.sh' % len(list(self.runner.glob('step-*.sh'))))
        path.write_text(text, newline='\n'); return path

    def launch(self, argv, name, logs, **options):
        """Execute only the benign test shell against private local paths."""
        self.commands.append(argv)
        mounts, values = {}, {}
        for index, value in enumerate(argv):
            if value == '--mount':
                parts = dict(item.split('=', 1) for item in argv[index + 1].split(',') if '=' in item)
                mounts[parts['dst']] = parts['src']
            if value == '--env':
                key, item = argv[index + 1].split('=', 1); values[key] = item
        def host(value):
            for destination in sorted(mounts, key=len, reverse=True):
                if value == destination or value.startswith(destination + '/'):
                    return mounts[destination] + value[len(destination):]
            return value
        child = {key: host(value) for key, value in values.items()}
        # Only container path translation is mocked; original Docker argv is
        # still checked for credentials, runner commands and isolation options.
        child['PATH'] = '/usr/local/bin:/usr/bin:/bin'; child.pop('PYTHONPATH', None)
        command = [host(value) for value in argv[argv.index(self.module.execution.IMAGE) + 1:]]
        root = next(value.split('=', 1)[1] for value in argv if value.startswith('--workdir='))
        logs = Path(logs); logs.mkdir(parents=True)
        with (logs / 'container.stdout').open('wb') as stdout, (logs / 'container.stderr').open('wb') as stderr:
            return subprocess.run(command, cwd=host(root), env=child, stdout=stdout, stderr=stderr, timeout=10).returncode


class JobShellTests(unittest.TestCase):
    def controller(self, marker):
        path = HERE / 'l2_job_shell.py'; self.assertTrue(path.is_file(), marker)
        return load(path, 'l2_job_shell_under_test')

    def fixture(self, module):
        directory = tempfile.TemporaryDirectory(); self.addCleanup(directory.cleanup)
        self.enterContext(patch.object(module.execution, 'require_docker', return_value='/usr/bin/docker'))
        self.enterContext(patch.object(module.execution, 'prepare_writable', side_effect=lambda *paths: None))
        return SyntheticJob(directory.name, module)

    def test_every_candidate_step_uses_controller_and_main_bootstrap(self):
        text = WORKFLOW.read_text(); jobs = job_blocks(text); marker = 'L2H_ALL_DISPATCH_RUNS_ISOLATED'
        self.assertEqual(len(jobs), 8, marker)
        exceptions = ('Bootstrap immutable main controller', 'Trusted font install without Actions cache',
                      'Collect isolated original artifacts')
        fixed = {
            'Require registry contract success': 'name: Require registry contract success\n'
                '        env:\n          REGISTRY_RESULT: ${{ needs.registry-contract.result }}\n'
                '        run: test "$REGISTRY_RESULT" = success',
            'Browser groups were skipped only because of the documented path scope':
                'name: Browser groups were skipped only because of the documented path scope\n'
                "        if: steps.scope.outputs.browser == 'false'\n"
                '        env:\n          BROWSER_RESULT: ${{ needs.browser.result }}\n'
                '        run: test "$BROWSER_RESULT" = skipped',
        }
        for name, block in jobs.items():
            if name == 'integration-context': continue
            expected = "    defaults:\n      run:\n        shell: " + (
                "${{ github.event_name == 'workflow_dispatch' && "
                "'python3 -I -B /tmp/geometry-l2-control/.github/scripts/l2_job_shell.py {0}' || "
                "'bash --noprofile --norc -e -o pipefail {0}' }}\n")
            preamble = block.partition("    steps:\n")[0]
            self.assertEqual(preamble.count("    defaults:\n"), 1, marker)
            self.assertIn(expected, preamble, marker)
            self.assertIn('git archive "$TRUSTED_SHA" .github/scripts .github/actions/install-cjk-fonts', block, marker)
            for step in re.split(r'^      - ', block, flags=re.M)[1:]:
                if not re.search(r'^        run:', step, re.M): continue
                pure = next((value for title, value in fixed.items() if step.startswith('name: ' + title + '\n')), None)
                if pure is not None:
                    self.assertEqual(step.rstrip(), pure + '\n        shell: bash', 'L2H_FIXED_HOST_RESULT_ONLY')
                    continue
                if any(step.startswith('name: ' + value) for value in exceptions):
                    self.assertIn('\n        shell: bash\n', step, marker)
                    continue
                self.assertNotRegex(step, r'(?m)^        shell:', marker)

    def test_workflow_keeps_timeout_matrix_checkout_and_font_boundary(self):
        text = WORKFLOW.read_text(); jobs = job_blocks(text); marker = 'L2H_WORKFLOW_NO_SHORTCUT'
        self.assertIn('cache-mode: none', text, marker)
        self.assertNotIn('runs-on: ubuntu-latest', text, marker)
        self.assertEqual(text.count('ref: ${{ needs.integration-context.outputs.execution_sha }}'), 8, marker)
        for name in ('integration-context', 'evidence-store', 'registry-contract', 'native-complete', 'path-scope', 'browser-canvas-complete'):
            self.assertIn('timeout-minutes: 5', jobs[name], marker)
        self.assertIn('timeout-minutes: 35', jobs['native'], marker)
        self.assertIn('shard: [1, 2, 3, 4, 5, 6]', jobs['native'], marker)
        self.assertIn('max-parallel: 6', jobs['native'], marker)
        self.assertIn('max-parallel: 2', jobs['browser'], marker)
        self.assertEqual(re.findall(r'^            timeout: (\d+)$', jobs['browser'], re.M), ['35','35','15','10','15','15','15','20'], marker)
        font = next(step for step in re.split(r'^      - ', jobs['browser'], flags=re.M) if 'uses: ./.github/actions/install-cjk-fonts' in step)
        self.assertIn("if: github.event_name != 'workflow_dispatch'", font, 'L2H_NO_PR_FONT_ACTION_ON_MAIN')
        self.assertIn('timeout-minutes: 8', font, marker)
        trusted = jobs['browser'].split('name: Trusted font install without Actions cache', 1)
        self.assertEqual(len(trusted), 2, 'L2H_TRUSTED_FONT_BEFORE_PR')
        self.assertIn('timeout-minutes: 8', trusted[1].split('      - ', 1)[0], marker)
        self.assertLess(jobs['browser'].index('name: Trusted font install without Actions cache'), jobs['browser'].index('name: Build current native executables'), marker)

    def test_real_merge_identity_rechecked_before_every_launch(self):
        module = self.controller('L2H_LIVE_CONTEXT_EACH_STEP'); f = self.fixture(module)
        self.assertEqual(f.job.run(f.script('true\n')), 0)
        f.responses['/pulls/536']['head']['sha'] = 'f' * 40
        with self.assertRaisesRegex(ValueError, 'P536L2_CI_CURRENT_HEAD', msg='L2H_LIVE_CONTEXT_EACH_STEP'):
            f.job.run(f.script('true\n'))
        self.assertEqual(len(f.commands), 1, 'L2H_NO_STALE_CONTEXT_LAUNCH')

    def test_actual_checkout_and_ordered_parents_are_required(self):
        module = self.controller('L2H_ACTUAL_CHECKOUT_REQUIRED'); f = self.fixture(module)
        f.git('checkout', f.head)
        with self.assertRaisesRegex(ValueError, 'L2H_ACTUAL_CHECKOUT', msg='L2H_ACTUAL_CHECKOUT_REQUIRED'):
            f.job.run(f.script('true\n'))
        self.assertEqual(f.commands, [], 'L2H_ACTUAL_CHECKOUT_REQUIRED')
        f.git('checkout', f.merge); f.responses['/git/commits/' + f.merge]['parents'].reverse()
        with self.assertRaisesRegex(ValueError, 'P536L2_CI_REAL_MERGE_PARENTS', msg='L2H_ORDERED_PARENTS'):
            f.job.run(f.script('true\n'))

    def test_private_checkout_and_tmp_persist_without_host_modification(self):
        module = self.controller('L2H_PRIVATE_PERSISTENCE'); f = self.fixture(module)
        self.assertEqual(f.job.run(f.script('printf private > candidate.txt\nprintf first > "$RUNNER_TEMP/persist"\n')), 0)
        self.assertEqual(f.job.run(f.script('test "$(cat candidate.txt)" = private\ntest "$(cat "$RUNNER_TEMP/persist")" = first\n')), 0)
        self.assertEqual((f.source / 'candidate.txt').read_text(), 'candidate\n', 'L2H_PRIVATE_PERSISTENCE')
        self.assertFalse((f.runner / 'persist').exists(), 'L2H_PRIVATE_TEMP')
        private = Path(f.job.read_record()['private'])
        self.assertNotEqual((private / 'source/.git/HEAD').stat().st_ino, (f.source / '.git/HEAD').stat().st_ino, 'L2H_PRIVATE_GIT')

    def test_token_and_runner_command_paths_do_not_reach_child(self):
        module = self.controller('L2H_NO_HOST_AUTHORITY'); f = self.fixture(module)
        self.assertEqual(f.job.run(f.script('test -z "${GH_TOKEN-}"\nprintf child > "$GITHUB_ENV"\n')), 0)
        command = f.commands[0]; env = [command[index + 1] for index, value in enumerate(command) if value == '--env']
        self.assertFalse(any('synthetic-secret' in item or item.startswith('GH_TOKEN=') for item in env), 'L2H_NO_HOST_AUTHORITY')
        self.assertFalse((f.runner / 'host-env').exists(), 'L2H_NO_HOST_COMMAND_FILES')
        for flag in ('--network=none', '--user=65534:65534', '--cap-drop=ALL'):
            self.assertIn(flag, command, 'L2H_CONTAINER_BOUNDARY')
        self.assertTrue(any('inputs' in item and ',readonly' in item for item in command), 'L2H_READONLY_INPUTS')

    def test_path_scope_allows_only_exact_browser_true(self):
        module = self.controller('L2H_SCOPE_EXACT_TRUE'); f = self.fixture(module); f.env['L2_SCOPE_OUTPUT'] = 'browser'
        self.assertEqual(f.job.run(f.script('printf "browser=true\\n" > "$GITHUB_OUTPUT"\n')), 0)
        self.assertEqual((f.runner / 'host-output').read_text(), 'browser=true\n', 'L2H_SCOPE_EXACT_TRUE')
        for payload in ('browser=false\n', 'browser=true\nOTHER=value\n', 'browser=true\n\n', 'browser<<EOF\ntrue\nEOF\n'):
            with self.subTest(payload=payload):
                script = 'python3 -c ' + __import__('shlex').quote('import os;open(os.environ["GITHUB_OUTPUT"],"w").write(' + repr(payload) + ')') + '\n'
                with self.assertRaisesRegex(ValueError, 'L2H_SCOPE_EXACT_TRUE', msg='L2H_SCOPE_EXACT_TRUE'):
                    f.job.run(f.script(script))
        self.assertEqual((f.runner / 'host-output').read_text(), 'browser=true\n', 'L2H_SCOPE_NO_EXTRA_OUTPUT')

    def test_scope_symlink_is_refused(self):
        module = self.controller('L2H_SCOPE_REGULAR'); f = self.fixture(module); f.env['L2_SCOPE_OUTPUT'] = 'browser'
        with self.assertRaisesRegex(ValueError, 'L2H_OUTPUT_REGULAR', msg='L2H_SCOPE_REGULAR'):
            f.job.run(f.script('rm "$GITHUB_OUTPUT"\nln -s /dev/null "$GITHUB_OUTPUT"\n'))

    def test_only_original_artifact_paths_are_collected(self):
        module = self.controller('L2H_ARTIFACT_ALLOWLIST'); f = self.fixture(module)
        script = 'mkdir -p "$RUNNER_TEMP/native-shard-1"\nprintf receipt > "$RUNNER_TEMP/native-shard-1/shard-1.json"\nprintf private > "$RUNNER_TEMP/not-an-artifact"\n'
        self.assertEqual(f.job.run(f.script(script)), 0); f.job.collect()
        self.assertEqual((f.runner / 'native-shard-1/shard-1.json').read_text(), 'receipt', 'L2H_ARTIFACT_ALLOWLIST')
        self.assertFalse((f.runner / 'not-an-artifact').exists(), 'L2H_ARTIFACT_ALLOWLIST')

    def test_artifact_symlink_and_hardlink_are_rejected(self):
        module = self.controller('L2H_ARTIFACT_LINK_REFUSAL')
        for command in ('ln -s /etc/passwd', 'ln candidate.txt'):
            with self.subTest(command=command):
                f = self.fixture(module)
                self.assertEqual(f.job.run(f.script('mkdir -p "$RUNNER_TEMP/native-shard-1"\n' + command + ' "$RUNNER_TEMP/native-shard-1/shard-1.json"\n')), 0)
                with self.assertRaisesRegex(ValueError, 'L2H_OUTPUT_REGULAR', msg='L2H_ARTIFACT_LINK_REFUSAL'):
                    f.job.collect()
                self.assertFalse((f.runner / 'native-shard-1/shard-1.json').exists(), 'L2H_NO_LINK_COPY')

    def test_downloads_are_copied_into_readonly_inputs(self):
        module = self.controller('L2H_DOWNLOAD_PRIVATE_INPUT'); f = self.fixture(module); f.env['GITHUB_JOB'] = 'native-complete'
        directory = f.runner / 'native-shards'; directory.mkdir(); (directory / 'one.json').write_text('original')
        self.assertEqual(f.job.run(f.script('test "$(cat "$RUNNER_TEMP/native-shards/one.json")" = original\n')), 0)
        target = Path(f.job.read_record()['private']) / 'state/inputs/native-shards/one.json'
        self.assertEqual(target.read_text(), 'original', 'L2H_DOWNLOAD_PRIVATE_INPUT')
        self.assertNotEqual(target.stat().st_ino, (directory / 'one.json').stat().st_ino, 'L2H_DOWNLOAD_PRIVATE_INPUT')
        self.assertEqual(target.stat().st_mode & 0o222, 0, 'L2H_DOWNLOAD_READONLY')

    def test_process_output_is_captured_without_workflow_command_forwarding(self):
        module = self.controller('L2H_NO_COMMAND_RELAY'); f = self.fixture(module); output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(f.job.run(f.script('printf "::error::synthetic-control\\n"\n')), 0)
        self.assertNotIn('::error::', output.getvalue(), 'L2H_NO_COMMAND_RELAY')
        logs = list((f.runner / 'l2-isolated-logs').rglob('container.stdout'))
        self.assertEqual(len(logs), 1, 'L2H_RAW_LOGS')
        self.assertEqual(logs[0].read_text(), '::error::synthetic-control\n', 'L2H_RAW_LOGS')

    def test_missing_docker_has_no_host_fallback(self):
        module = self.controller('L2H_NO_HOST_FALLBACK'); f = self.fixture(module)
        with patch.object(module.execution, 'require_docker', side_effect=ValueError('L2H_DOCKER_REQUIRED')):
            with self.assertRaisesRegex(ValueError, 'L2H_DOCKER_REQUIRED', msg='L2H_NO_HOST_FALLBACK'):
                f.job.run(f.script('touch should-never-exist\n'))
        self.assertEqual(f.commands, [], 'L2H_NO_HOST_FALLBACK')
        self.assertFalse((f.source / 'should-never-exist').exists(), 'L2H_NO_HOST_FALLBACK')

    def test_partial_clone_base_catalogs_work_with_private_remote_unavailable(self):
        module = self.controller('L2H_REQUIRED_BASE_BLOBS_PRELOADED'); f = self.fixture(module)
        f.git('config', 'uploadpack.allowFilter', 'true')
        original = f.source; partial = f.directory / 'partial'
        subprocess.run(['git', '-c', 'protocol.file.allow=always', 'clone', '--filter=blob:none',
                        '--no-checkout', original.as_uri(), str(partial)], check=True, capture_output=True, timeout=30)
        subprocess.run(['git', '-C', str(partial), 'checkout', 'main'], check=True, capture_output=True, timeout=30)
        subprocess.run(['git', '-C', str(partial), 'remote', 'set-url', 'origin', 'file:///synthetic-unavailable'], check=True, capture_output=True)
        missing = subprocess.run(['git', '-C', str(partial), 'cat-file', 'blob',
            f.base + ':tests/registry-evidence/native-legacy.json'], capture_output=True, timeout=30)
        self.assertNotEqual(missing.returncode, 0, 'L2H_PARTIAL_CLONE_NEGATIVE_CONTROL')
        subprocess.run(['git', '-C', str(partial), 'remote', 'set-url', 'origin', original.as_uri()], check=True, capture_output=True)
        f.env['GITHUB_WORKSPACE'] = str(partial); f.env['BASE_SHA'] = f.base
        def isolated(argv, name, logs, **options):
            record = f.job.read_record(); private = Path(record['private']) / 'source'
            subprocess.run(['git', '-C', str(private), 'remote', 'set-url', 'origin', 'file:///synthetic-unavailable'], check=True, capture_output=True)
            return f.launch(argv, name, logs, **options)
        f.job = module.Job(f.env, trusted=f.trusted, api=f.api, launcher=isolated)
        script = 'git cat-file blob "$BASE_SHA:tests/registry-evidence/native-legacy.json" > /dev/null\ngit cat-file blob "$BASE_SHA:tests/registry-evidence/native-legacy-execution.json" > /dev/null\n'
        self.assertEqual(f.job.run(f.script(script)), 0, 'L2H_REQUIRED_BASE_BLOBS_PRELOADED')

    def test_unfinished_container_blocks_collection(self):
        module = self.controller('L2H_STOP_BEFORE_COLLECTION'); f = self.fixture(module)
        f.job.launcher = lambda *args, **kw: (_ for _ in ()).throw(ValueError('simulated-interruption'))
        with self.assertRaisesRegex(ValueError, 'simulated-interruption'):
            f.job.run(f.script('true\n'))
        with self.assertRaisesRegex(ValueError, 'L2H_STOP_BEFORE_COLLECTION', msg='L2H_STOP_BEFORE_COLLECTION'):
            f.job.collect()

    def test_offline_context_requires_snapshot_and_preserves_original_checks(self):
        module = self.controller('L2H_REGISTRY_OFFLINE_VERIFIER'); f = self.fixture(module)
        self.assertEqual(f.job.run(f.script('true\n')), 0)
        state = Path(f.job.read_record()['private']) / 'state'
        context = load(HERE / 'l2_integration_context.py', 'l2_offline_context_test')
        offline = dict(f.env, L2_ISOLATED='1', L2_STATE_DIR=str(state), L2_API_SNAPSHOT=str(state / 'inputs/api.json')); offline.pop('GH_TOKEN')
        with patch.dict(os.environ, offline, clear=True), patch('urllib.request.build_opener', side_effect=AssertionError('NETWORK_FORBIDDEN')):
            api = context.GitHub('')
            result = context.registry_base(offline, json.loads(f.event.read_text()), api, api.download, f.merge, [f.base, f.head])
            self.assertEqual(result['sha'], f.base, 'L2H_REGISTRY_OFFLINE_VERIFIER')
            with self.assertRaisesRegex(ValueError, 'P536L2_CI_REGISTRY_ACTUAL_MERGE', msg='L2H_OFFLINE_KEEPS_PARENTS'):
                context.registry_base(offline, json.loads(f.event.read_text()), api, api.download, f.merge, [f.head, f.base])
            with self.assertRaisesRegex(ValueError, 'L2H_REPLAY_REFUSED', msg='L2H_OFFLINE_NO_NETWORK_FALLBACK'):
                api('/pulls/999')
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, 'P536L2_CI_READ_TOKEN_REQUIRED', msg='L2H_NO_UNAUTHENTICATED_HOST_API'):
                context.GitHub('')

    def test_font_extraction_executes_only_main_install_block(self):
        module = self.controller('L2H_TRUSTED_FONT_BLOCK'); f = self.fixture(module)
        block = module.font_script(f.trusted, f.runner)
        self.assertIn('sudo apt-get', block, 'L2H_TRUSTED_FONT_BLOCK')
        self.assertIn('fc-list :lang=zh', block, 'L2H_FONT_ASSERTION_RETAINED')
        self.assertNotIn('uses:', block, 'L2H_NO_FONT_ACTION_CACHE')
        self.assertNotIn('actions/cache', block, 'L2H_NO_FONT_ACTION_CACHE')
        self.assertNotIn('${{', block, 'L2H_FONT_LITERAL_PATH')
        (f.source / '.github/actions/install-cjk-fonts').mkdir(parents=True)
        (f.source / '.github/actions/install-cjk-fonts/action.yml').write_text('UNTRUSTED CANDIDATE ACTION')
        self.assertEqual(module.font_script(f.trusted, f.runner), block, 'L2H_FONT_IGNORES_PR')


if __name__ == '__main__':
    unittest.main(verbosity=2)
