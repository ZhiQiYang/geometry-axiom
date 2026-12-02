#!/usr/bin/env python3
"""Named defensive withdrawals on disposable local fixtures only."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TEST = 'test_l2_execution_isolation.py'
CORE = 'evidence_adopt.py'
EXECUTION = 'l2_execution.py'


def replace(path, before, after):
    raw = path.read_text()
    if raw.count(before) != 1:
        raise AssertionError('L2H_WITHDRAWAL_EXACT_MARKER: ' + before)
    path.write_text(raw.replace(before, after, 1))


CASES = [
    ('child-environment', CORE,
     [('env=execution.clean_environment(os.environ if env is None else env)', 'env=env')],
     'test_original_command_does_not_inherit_runner_credentials', 'L2H_CHILD_ENV_ALLOWLIST'),
    ('whole-plan-boundary', CORE,
     [("result = execution.run_action(", "result = execution.withdrawn_action(")],
     'test_plan_and_stage_use_whole_process_boundary', 'L2H_PLAN_AND_STAGE_BOUNDARY'),
    ('network-isolation', EXECUTION, [("'--network=none',", '')],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_CONTAINER_BOUNDARY'),
    ('drop-capabilities', EXECUTION, [("'--cap-drop=ALL',", '')],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_CONTAINER_BOUNDARY'),
    ('nonroot-user', EXECUTION, [("'--user=65534:65534'", "'--user=0:0'")],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_CONTAINER_BOUNDARY'),
    ('docker-init-visible', EXECUTION,
     [("for system in ('/usr/bin', '/usr/lib', '/usr/share'):",
       "for system in ('/usr', '/usr/bin', '/usr/lib', '/usr/share'):")],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_DOCKER_INIT_VISIBLE'),
    ('no-new-privileges', EXECUTION, [("'--security-opt=no-new-privileges',", '')],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_CONTAINER_BOUNDARY'),
    ('readonly-root', EXECUTION, [("'--read-only',", '')],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_CONTAINER_BOUNDARY'),
    ('private-pid', EXECUTION, [("'--pid=',", "'--pid=host',")],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_CONTAINER_BOUNDARY'),
    ('image-digest', EXECUTION,
     [('ubuntu@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a', 'ubuntu:24.04')],
     'test_launch_has_all_isolation_controls_and_exact_mounts', 'L2H_IMAGE_DIGEST'),
    ('readonly-snapshot', EXECUTION,
     [("_mount(inputs.absolute(), str(Path(state_inside) / 'inputs'), True)",
       "_mount(inputs.absolute(), str(Path(state_inside) / 'inputs'), False)")],
     'test_snapshot_is_readonly_and_node_mount_is_exact_version', 'L2H_SNAPSHOT_READONLY'),
    ('readonly-trusted', EXECUTION,
     [("_mount(Path(trusted).absolute(), trusted_inside, True)",
       "_mount(Path(trusted).absolute(), trusted_inside, False)")],
     'test_snapshot_is_readonly_and_node_mount_is_exact_version', 'L2H_TRUSTED_CHECKOUT_READONLY'),
    ('readonly-helper', EXECUTION,
     [("_mount(helper.absolute(), str(Path(state_inside) / target.name), True)",
       "_mount(helper.absolute(), str(Path(state_inside) / target.name), False)")],
     'test_registry_helper_has_exact_readonly_destination', 'L2H_HELPER_READONLY'),
    ('independent-git-bytes', EXECUTION, [('copy_function=shutil.copy2', 'copy_function=os.link')],
     'test_copy_never_hardlinks_git_objects', 'L2H_PRIVATE_GIT_OBJECTS'),
    ('private-git-directory', EXECUTION,
     [("require(metadata.exists() and stat.S_ISDIR(metadata.lstat().st_mode), 'L2H_PRIVATE_GIT_DIRECTORY')",
       "require(metadata.exists(), 'L2H_PRIVATE_GIT_DIRECTORY')")],
     'test_copy_rejects_external_worktree_metadata', 'ValueError not raised'),
    ('output-hardlink', EXECUTION, [(' and info.st_nlink == 1', '')],
     'test_collector_checks_parent_links_hardlinks_and_size_before_export', 'ValueError not raised'),
    ('replay-get-only', EXECUTION,
     [("require(method == 'GET' and data is None and not options, 'L2H_REPLAY_REFUSED')",
       "require(method in ('GET', 'POST') and data is None and not options, 'L2H_REPLAY_REFUSED')")],
     'test_replay_only_accepts_recorded_get', 'ValueError not raised'),
    ('replay-missing-endpoint', EXECUTION,
     [("require(path in self.responses and type(self.responses[path]) is str, 'L2H_REPLAY_REFUSED')",
       "require(type(self.responses.get(path, 'e30=')) is str, 'L2H_REPLAY_REFUSED')"),
      ('base64.b64decode(self.responses[path], validate=True)',
       "base64.b64decode(self.responses.get(path, 'e30='), validate=True)")],
     'test_replay_only_accepts_recorded_get', 'ValueError not raised'),
    ('container-removal', EXECUTION,
     [("require(removed.returncode == 0, 'L2H_CONTAINER_REMOVAL_REQUIRED')",
       "require(True, 'L2H_CONTAINER_REMOVAL_REQUIRED')")],
     'test_launcher_captures_data_and_requires_container_removal', 'ValueError not raised'),
    ('fresh-head-before-export', EXECUTION,
     [("        core.validate_pr(api.json('GET', '/pulls/' + str(context['pr_number'])), context)",
       '        pass  # named synthetic withdrawal')],
     'test_fresh_head_change_blocks_export_after_container_returns', 'ValueError not raised'),
    ('inherited-exact-bytes', EXECUTION,
     [('return result.returncode == 0 and result.stdout == raw', 'return result.returncode == 0')],
     'test_inherited_receipt_bytes_skip_expired_api_only_when_exact', 'L2H_CHANGED_RECEIPT_REAUTHENTICATED'),
]


def run(root, out, name, phase, test):
    command = [sys.executable, '-B', str(root / '.github/scripts' / TEST), 'Isolation.' + test]
    result = subprocess.run(command, cwd=root, capture_output=True, timeout=60)
    (out / (name + '.' + phase + '.stdout')).write_bytes(result.stdout)
    (out / (name + '.' + phase + '.stderr')).write_bytes(result.stderr)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    results = []
    with tempfile.TemporaryDirectory(prefix='l2-withdrawal-') as folder:
        root = Path(folder)
        scripts = root / '.github/scripts'
        scripts.mkdir(parents=True)
        for name in (CORE, EXECUTION, TEST):
            shutil.copy2(HERE / name, scripts / name)
        shutil.copytree(HERE / 'l2_api', scripts / 'l2_api')
        for name, subject, edits, test, assertion in CASES:
            target = scripts / subject
            original = target.read_bytes()
            green = run(root, args.out, name, 'green', test)
            try:
                for before, after in edits:
                    replace(target, before, after)
                red = run(root, args.out, name, 'withdrawn', test)
            finally:
                target.write_bytes(original)
            restored = run(root, args.out, name, 'restored', test)
            stderr = red.stderr.decode('utf-8', 'replace')
            good = ([green.returncode, red.returncode, restored.returncode] == [0, 1, 0]
                    and 'FAIL:' in stderr and 'ERROR:' not in stderr and assertion in stderr)
            results.append({'name': name, 'test': test, 'exit_codes': [green.returncode, red.returncode, restored.returncode],
                            'named_assertion': assertion, 'assertion_failure': good})
            (args.out / 'summary.json').write_text(json.dumps(results, indent=2) + '\n')
            if not good:
                raise AssertionError('L2H_WITHDRAWAL_FAILED: ' + name)
    print(json.dumps({'ok': True, 'withdrawals': len(results)}))


if __name__ == '__main__':
    main()
