#!/usr/bin/env python3
"""Named, non-invasive controls for the L2 execution boundary."""
import importlib.util
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evidence_adopt as core

class Isolation(unittest.TestCase):
    def module(self):
        target = HERE / "l2_execution.py"
        self.assertTrue(target.is_file(), "L2H_ISOLATION_ENTRY_REQUIRED")
        spec = importlib.util.spec_from_file_location("l2_execution", target)
        result = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = result
        spec.loader.exec_module(result)
        return result

    def test_original_command_does_not_inherit_runner_credentials(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"GH_TOKEN":"test-only-marker","ACTIONS_RUNTIME_TOKEN":"test-only-marker",
                                         "GITHUB_OUTPUT":"/nonexistent/runner-output","PYTHONPATH":"/untrusted"}):
                child = core.command([sys.executable, "-c",
                    "import json,os;print(json.dumps({k:os.environ.get(k) for k in ['GH_TOKEN','ACTIONS_RUNTIME_TOKEN','GITHUB_OUTPUT','PYTHONPATH']}))"],
                    folder, folder, "environment")
            self.assertEqual(json.loads(child.stdout), dict.fromkeys(
                ["GH_TOKEN","ACTIONS_RUNTIME_TOKEN","GITHUB_OUTPUT","PYTHONPATH"]), "L2H_CHILD_ENV_ALLOWLIST")

    def test_plan_and_stage_use_whole_process_boundary(self):
        source = (HERE / "evidence_adopt.py").read_text()
        self.assertIn("execution.run_action(", source, "L2H_WHOLE_ACTION_BOUNDARY")
        self.assertEqual(source.count("execution.run_action("), 2, "L2H_PLAN_AND_STAGE_BOUNDARY")
        self.assertNotIn("result = stage.plan(current,", source, "L2H_NO_HOST_NATIVE_IMPORT")
        self.assertNotIn("stage.stage(current,", source, "L2H_NO_HOST_STAGE")

    def test_allowlist_cannot_be_widened_by_caller_environment(self):
        module = self.module()
        env = module.clean_environment({"PATH":"/tmp/untrusted","HOME":"/home/runner","GH_TOKEN":"test-only",
            "ACTIONS_CACHE_URL":"test-only", "GITHUB_ENV":"test-only", "PYTHONSTARTUP":"test-only",
            "LD_PRELOAD":"test-only","GIT_CONFIG_COUNT":"1","GEOMETRY_TEST_URL":"http://127.0.0.1:18839/",
            "GITHUB_SHA":"a"*40,"GITHUB_JOB":"native"})
        for key in ("GH_TOKEN","ACTIONS_CACHE_URL","GITHUB_ENV","PYTHONSTARTUP","LD_PRELOAD","GIT_CONFIG_COUNT"):
            self.assertNotIn(key, env, "L2H_ENV_DENIES_RUNNER_CAPABILITY")
        self.assertNotEqual(env["PATH"], "/tmp/untrusted", "L2H_FIXED_PATH")
        self.assertNotEqual(env["HOME"], "/home/runner", "L2H_PRIVATE_HOME")
        self.assertEqual(env["GITHUB_SHA"], "a"*40, "L2H_REAL_EVENT_SHA_PRESERVED")
        self.assertEqual(env["GITHUB_JOB"], "native", "L2H_REAL_JOB_PRESERVED")

    def test_runner_files_require_explicit_private_path_mapping(self):
        module=self.module()
        env=module.clean_environment({'GITHUB_OUTPUT':'/runner/output','GITHUB_ENV':'/runner/env',
             'RUNNER_TEMP':'/runner/temp','L2_STATE_DIR':'/state','L2_PRIVATE_OUTPUT':'/state/outputs',
             'L2_PRIVATE_ENV':'/state/env','L2_PRIVATE_TEMP':'/state/temp'})
        self.assertEqual([env[key] for key in ('GITHUB_OUTPUT','GITHUB_ENV','RUNNER_TEMP')],
                         ['/state/outputs','/state/env','/state/temp'],'L2H_PRIVATE_RUNNER_FILES')
        with self.assertRaisesRegex(ValueError,'L2H_PRIVATE_RUNNER_PATH'):
            module.clean_environment({'L2_STATE_DIR':'/state','L2_PRIVATE_OUTPUT':'/runner/output'})
        self.assertEqual(module.clean_environment({'L2_STATE_DIR':'/state',
                         'L2_PRIVATE_TEMP':'/state'})['RUNNER_TEMP'],'/state','L2H_PRIVATE_TEMP_ROOT')

    def test_launch_has_all_isolation_controls_and_exact_mounts(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("source", "trusted", "state", "tmp"):
                (root/name).mkdir()
            argv = module.docker_command("l2-test", root/"source", root/"trusted", root/"state",
                                         root/"tmp", "/work", "/trusted", "/state", {}, ["true"])
            rendered = " ".join(argv)
            for value in ("--network=none", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                          "--user=65534:65534", "--read-only", "--pids-limit=256",
                          "--memory=4g", "--cpus=2", "--ipc=private", "--pid="):
                self.assertIn(value, argv, "L2H_CONTAINER_BOUNDARY")
            self.assertRegex(rendered, r"ubuntu@sha256:[0-9a-f]{64}", "L2H_IMAGE_DIGEST")
            self.assertEqual([value for value in argv if value == "--pid" or value.startswith("--pid=")],
                             ["--pid="], "L2H_PRIVATE_PID_NAMESPACE")
            self.assertIn("--init", argv, "L2H_DOCKER_INIT_REQUIRED")
            mounts = [argv[i + 1] for i, arg in enumerate(argv[:-1]) if arg == "--mount"]
            system_targets = {field.removeprefix("dst=") for mount in mounts
                              for field in mount.split(",") if field.startswith("dst=")}
            self.assertTrue({"/usr", "/usr/sbin", "/sbin"}.isdisjoint(system_targets),
                            "L2H_DOCKER_INIT_VISIBLE")
            for path in ("/usr/bin", "/usr/lib", "/usr/share"):
                self.assertIn(f"type=bind,src={path},dst={path},readonly", mounts, "L2H_READONLY_SYSTEM_TOOLS")
            self.assertNotIn("/var/run/docker.sock", rendered, "L2H_NO_HOST_DOCKER_SOCKET")
            self.assertNotIn("src=/proc", rendered, "L2H_PRIVATE_PROCESS_VIEW")
            self.assertNotIn("src=/home", rendered, "L2H_NO_RUNNER_HOME")

    def test_copy_never_hardlinks_git_objects(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, dest = root/"source", root/"copy"
            (source/".git"/"objects").mkdir(parents=True)
            item=source/".git"/"objects"/"object"
            item.write_bytes(b"synthetic object")
            module.copy_checkout(source,dest)
            copied=dest/".git"/"objects"/"object"
            self.assertNotEqual(item.stat().st_ino,copied.stat().st_ino,"L2H_PRIVATE_GIT_OBJECTS")
            copied.write_bytes(b"local change")
            self.assertEqual(item.read_bytes(),b"synthetic object","L2H_SOURCE_GIT_UNCHANGED")

    def test_copy_rejects_external_worktree_metadata(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"source"; source.mkdir()
            (source/".git").write_text("gitdir: /outside")
            with self.assertRaisesRegex(ValueError,"L2H_PRIVATE_GIT_DIRECTORY"):
                module.copy_checkout(source,Path(folder)/"copy")

    def test_real_synthetic_repo_copy_cannot_change_original_tree_or_head(self):
        module=self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); source=root/'source'; source.mkdir(); copied=root/'copy'
            def git(where,*args):
                return subprocess.check_output(['git','-c','user.name=L2 fixture','-c','user.email=l2@example.invalid',
                    '-C',str(where),*args],stderr=subprocess.DEVNULL,env=module.clean_environment({}))
            git(source,'init','-b','main')
            (source/'fixture.txt').write_bytes(b'original synthetic bytes\n')
            git(source,'add','fixture.txt'); git(source,'commit','-m','synthetic original')
            head=git(source,'rev-parse','HEAD')
            module.copy_checkout(source,copied)
            (copied/'fixture.txt').write_bytes(b'isolated synthetic change\n')
            git(copied,'add','fixture.txt'); git(copied,'commit','-m','synthetic candidate')
            self.assertNotEqual(git(copied,'rev-parse','HEAD'),head,'L2H_SYNTHETIC_CHANGE_OCCURRED')
            self.assertEqual(git(source,'rev-parse','HEAD'),head,'L2H_REAL_SOURCE_HEAD_UNCHANGED')
            self.assertEqual((source/'fixture.txt').read_bytes(),b'original synthetic bytes\n',
                             'L2H_REAL_SOURCE_BYTES_UNCHANGED')

    def test_collector_refuses_links_and_special_names(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); src=root/"src"; dst=root/"dst"; src.mkdir()
            outside=root/"outside"; outside.write_bytes(b"not an output")
            (src/"proof.json").symlink_to(outside)
            with self.assertRaisesRegex(ValueError,"L2H_OUTPUT_REGULAR"):
                module.collect(src,dst,["proof.json"])
            with self.assertRaisesRegex(ValueError,"L2H_OUTPUT_PATH"):
                module.collect(src,dst,["../outside"])

    def test_collector_does_not_relay_workflow_commands(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); src=root/"src"; dst=root/"dst"; src.mkdir()
            (src/"proof.log").write_bytes(b"::notice::ordinary test fixture\\n")
            with patch("sys.stdout") as stream:
                module.collect(src,dst,["proof.log"])
            stream.write.assert_not_called()
            self.assertEqual((dst/"proof.log").read_bytes(),(src/"proof.log").read_bytes(),
                             "L2H_OUTPUT_IS_DATA")

    def test_missing_docker_rejects_before_child(self):
        module = self.module()
        with patch.object(module.shutil,"which",return_value=None):
            with self.assertRaisesRegex(ValueError,"L2H_DOCKER_REQUIRED"):
                module.require_docker()

    def test_replay_only_accepts_recorded_get(self):
        module = self.module()
        replay=module.Replay({"schema":"geometry-l2-api-snapshot/1","responses":{"/actions/jobs/7":"e30="}})
        self.assertEqual(replay.bytes("GET","/actions/jobs/7"),b"{}","L2H_REPLAY_ORIGINAL_BYTES")
        for method,path in (("POST","/actions/jobs/7"),("GET","/actions/jobs/8"),("GET","/../secret")):
            with self.subTest(method=method,path=path):
                with self.assertRaisesRegex(ValueError,"L2H_REPLAY_REFUSED"):
                    replay.bytes(method,path)

    def test_recorder_caches_exact_bytes_and_never_writes(self):
        module = self.module()
        calls = []
        raw = b'{ "id": 7, "fixture": true }\n'
        api = SimpleNamespace(bytes=lambda method, path: calls.append((method, path)) or raw)
        recorder = module.Recorder(api)
        self.assertEqual(recorder.bytes('GET', '/actions/jobs/7'), raw, 'L2H_RECORD_BYTES')
        self.assertEqual(recorder.bytes('GET', '/actions/jobs/7'), raw, 'L2H_RECORD_BYTES')
        self.assertEqual(calls, [('GET', '/actions/jobs/7')], 'L2H_SNAPSHOT_ONE_ORIGINAL')
        for method, path in [('POST', '/actions/jobs/7'), ('GET', '/actions/../private')]:
            with self.assertRaises(ValueError):
                recorder.bytes(method, path)
        self.assertEqual(calls, [('GET', '/actions/jobs/7')], 'L2H_RECORD_NEVER_WRITES')
        self.assertEqual(module.Replay(recorder.snapshot()).bytes('GET', '/actions/jobs/7'), raw)

    def test_original_python_and_gh_get_replay_without_network_fallback(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            snapshot = Path(folder) / 'api.json'
            raw = b'{ "id": 7 }\n'
            snapshot.write_text(json.dumps({'schema': module.SNAPSHOT_SCHEMA,
                'responses': {'/actions/jobs/7': base64.b64encode(raw).decode()}}))
            env = module.clean_environment({'L2_API_DIR': str(HERE / 'l2_api'),
                                            'L2_API_SNAPSHOT': str(snapshot), 'GH_TOKEN': 'test-only'})
            program = "import urllib.request,sys;sys.stdout.buffer.write(urllib.request.urlopen(sys.argv[1]).read())"
            prefix = 'https://api.github.com/repos/ZhiQiYang/geometry-axiom'
            good = subprocess.run([sys.executable, '-B', '-c', program, prefix + '/actions/jobs/7'],
                                  env=env, capture_output=True)
            self.assertEqual((good.returncode, good.stdout), (0, raw), 'L2H_ORIGINAL_URLLIB_REPLAY')
            missing = subprocess.run([sys.executable, '-B', '-c', program, prefix + '/actions/jobs/8'],
                                     env=env, capture_output=True)
            self.assertNotEqual(missing.returncode, 0, 'L2H_URLLIB_MISSING_REFUSED')
            self.assertIn(b'L2H_REPLAY_REFUSED', missing.stderr, 'L2H_URLLIB_NO_FALLBACK')
            gh = [sys.executable, '-B', str(HERE / 'l2_api/gh'), 'api']
            good_gh = subprocess.run(gh + ['repos/ZhiQiYang/geometry-axiom/actions/jobs/7'],
                                     env=env, capture_output=True)
            self.assertEqual((good_gh.returncode, good_gh.stdout), (0, raw), 'L2H_CANVAS_GH_REPLAY')
            refused = subprocess.run(gh + ['--method', 'POST', 'repos/ZhiQiYang/geometry-axiom/actions/jobs/7'],
                                     env=env, capture_output=True)
            self.assertNotEqual(refused.returncode, 0, 'L2H_GH_WRITE_REFUSED')

    def test_snapshot_is_readonly_and_node_mount_is_exact_version(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('source', 'trusted', 'state/inputs', 'tmp'):
                (root/name).mkdir(parents=True)
            node = '/opt/hostedtoolcache/node/24.1.2/x64/bin/node'
            with patch.object(module.shutil, 'which', return_value=node):
                argv = module.docker_command('l2-test', root/'source', root/'trusted', root/'state',
                     root/'tmp', '/work', '/trusted', '/state', {}, ['true'])
            mounts = [argv[index + 1] for index, value in enumerate(argv[:-1]) if value == '--mount']
            self.assertIn('type=bind,src=' + str(root/'state/inputs') + ',dst=/state/inputs,readonly', mounts,
                          'L2H_SNAPSHOT_READONLY')
            self.assertIn('type=bind,src=/opt/hostedtoolcache/node/24.1.2,dst=/opt/hostedtoolcache/node/24.1.2,readonly', mounts,
                          'L2H_NODE_VERSION_MOUNT')
            self.assertNotIn('type=bind,src=/opt,dst=/opt,readonly', mounts, 'L2H_NO_WHOLE_OPT')
            self.assertIn('type=bind,src=' + str(root/'trusted') + ',dst=/trusted,readonly', mounts,
                          'L2H_TRUSTED_CHECKOUT_READONLY')

    def test_registry_helper_has_exact_readonly_destination(self):
        module=self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ('source','trusted','state/inputs','tmp'):
                (root/name).mkdir(parents=True)
            (root/'state/inputs/l2-integration-context.py').write_bytes(b'# trusted fixture\n')
            (root/'state/l2-integration-context.py').write_bytes(b'')
            argv=module.docker_command('l2-test',root/'source',root/'trusted',root/'state',root/'tmp',
                                      '/work','/trusted','/state',{},['true'])
            self.assertIn('type=bind,src=' + str(root/'state/inputs/l2-integration-context.py')
                          + ',dst=/state/l2-integration-context.py,readonly',argv,'L2H_HELPER_READONLY')

    def test_collector_checks_parent_links_hardlinks_and_size_before_export(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); src=root/'src'; src.mkdir()
            (src/'large').write_bytes(b'12345')
            with self.assertRaisesRegex(ValueError, 'L2H_OUTPUT_SIZE'):
                module.collect(src,root/'size-output',['large'],max_bytes=4)
            self.assertFalse((root/'size-output').exists(), 'L2H_BOUNDED_BEFORE_EXPORT')
            (root/'other').mkdir(); (root/'other/data').write_bytes(b'fixture')
            (src/'alias').symlink_to(root/'other',target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'L2H_OUTPUT_REGULAR'):
                module.collect(src,root/'link-output',['alias/data'])
            os.link(src/'large',src/'linked')
            with self.assertRaisesRegex(ValueError, 'L2H_OUTPUT_REGULAR'):
                module.collect(src,root/'hardlink-output',['linked'])

    def test_launcher_captures_data_and_requires_container_removal(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); docker=root/'docker'; receipt=root/'removed'
            docker.write_text('#!' + sys.executable + '\nimport pathlib,sys\n'
                'if sys.argv[1] == "run":\n print("::notice::ordinary synthetic fixture")\n'
                'elif sys.argv[1:3] == ["rm", "-f"]:\n pathlib.Path(' + repr(str(receipt)) + ').write_text(sys.argv[3])\n'
                'else: sys.exit(3)\n')
            docker.chmod(0o755)
            with patch.object(module, 'require_docker', return_value=str(docker)), patch('sys.stdout') as stdout:
                code=module.launch(['docker','run'],'l2-synthetic',root/'logs')
            self.assertEqual(code,0,'L2H_LAUNCH_EXIT')
            self.assertEqual(receipt.read_text(),'l2-synthetic','L2H_REMOVE_BEFORE_RETURN')
            self.assertIn(b'::notice::ordinary synthetic fixture',(root/'logs/container.stdout').read_bytes(),
                          'L2H_LOG_IS_DATA')
            stdout.write.assert_not_called()
            docker.write_text('#!' + sys.executable + '\nimport sys\nsys.exit(2 if sys.argv[1] == "rm" else 0)\n')
            with patch.object(module,'require_docker',return_value=str(docker)):
                with self.assertRaisesRegex(ValueError,'L2H_CONTAINER_REMOVAL_REQUIRED'):
                    module.launch(['docker','run'],'l2-synthetic',root/'failed')

    def test_existing_receipts_are_snapshotted_as_json_without_importing_candidate(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); native=root/'tests/registry-evidence/native'; native.mkdir(parents=True)
            receipt={'schema':'geometry-native-ci-receipt/1','run':{'id':4,'run_attempt':2},
                     'job':{'id':7},'artifact':{'id':9},'checkout':{'sha':'a'*40}}
            (native/('b'*64+'.json')).write_text(json.dumps(receipt))
            calls=[]
            api=SimpleNamespace(bytes=lambda method,path: calls.append((method,path)) or b'{}')
            with patch('importlib.util.spec_from_file_location',side_effect=AssertionError('candidate import forbidden')):
                module.record_receipts(api,root)
            self.assertEqual(set(calls),{('GET','/actions/runs/4/attempts/2'),('GET','/actions/jobs/7'),
                ('GET','/actions/artifacts/9'),('GET','/actions/artifacts/9/zip'),
                ('GET','/git/commits/'+'a'*40)},'L2H_RECORD_EXISTING_RECEIPTS')

    def test_inherited_receipt_bytes_skip_expired_api_only_when_exact(self):
        module=self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); native=root/'tests/registry-evidence/native'; native.mkdir(parents=True)
            target=native/('b'*64+'.json')
            receipt={'schema':'geometry-native-ci-receipt/1','run':{'id':4,'run_attempt':2},
                     'job':{'id':7},'artifact':{'id':9},'checkout':{'sha':'a'*40}}
            target.write_text(json.dumps(receipt))
            def git(*args):
                return subprocess.check_output(['git','-c','user.name=L2 fixture','-c','user.email=l2@example.invalid',
                    '-C',str(root),*args],stderr=subprocess.DEVNULL,env=module.clean_environment({}))
            git('init','-b','main');git('add','.');git('commit','-m','synthetic trusted base')
            base=git('rev-parse','HEAD').decode().strip()
            calls=[];api=SimpleNamespace(bytes=lambda method,path:calls.append(path) or b'{}')
            module.record_receipts(api,root,base)
            self.assertEqual(calls,[],'L2H_EXACT_INHERITED_RECEIPT')
            receipt['job']['id']=8;target.write_text(json.dumps(receipt))
            module.record_receipts(api,root,base)
            self.assertIn('/actions/jobs/8',calls,'L2H_CHANGED_RECEIPT_REAUTHENTICATED')

    def test_fresh_head_change_blocks_export_after_container_returns(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); source=root/'source'; (source/'.git').mkdir(parents=True)
            (source/'fixture').write_bytes(b'unchanged source')
            trusted=root/'trusted'; trusted.mkdir(); state=root/'state'; state.mkdir()
            out=state/'plan/plan.json'; logs=state/'plan/logs'; context={'pr_number':7,'source_head':'a'*40}
            old={'head':{'sha':'a'*40}}; changed={'head':{'sha':'b'*40}}
            calls=[]
            def get(method,path):
                calls.append(path)
                return old if len(calls)==1 else changed
            api=SimpleNamespace(json=get,bytes=lambda method,path:json.dumps(old).encode())
            def validate(pr,ctx):
                if pr['head']['sha']!=ctx['source_head']:
                    raise ValueError('L2H_SYNTHETIC_HEAD_CHANGED')
            core=SimpleNamespace(validate_pr=validate,parse=json.loads,validate_plan=lambda value,ctx:None,
                verify_sources=lambda api,ctx:None,
                save=lambda file,value:(Path(file).parent.mkdir(parents=True,exist_ok=True),Path(file).write_text(json.dumps(value))))
            def finish(argv,name,logdir,**options):
                value=next(argv[i+1] for i,part in enumerate(argv[:-1]) if part=='--mount' and ',dst='+str(state) in argv[i+1]
                           and ',readonly' not in argv[i+1])
                isolated=Path(value.split('src=',1)[1].split(',dst=',1)[0])
                (isolated/'plan').mkdir(); (isolated/'plan/plan.json').write_text('{}')
                return 0
            with patch.dict(os.environ,{'L2_STATE_DIR':str(state)}), \
                 patch.object(module,'require_docker',return_value='docker'), \
                 patch.object(module,'prepare_writable'),patch.object(module,'launch',side_effect=finish):
                with self.assertRaisesRegex(ValueError,'L2H_SYNTHETIC_HEAD_CHANGED'):
                    module.run_action(core,api,'plan',context,source,trusted,logs,out)
            self.assertFalse(out.exists(),'L2H_FRESH_HEAD_BEFORE_EXPORT')
            self.assertEqual((source/'fixture').read_bytes(),b'unchanged source','L2H_ORIGINAL_CHECKOUT_UNCHANGED')

    def test_workflows_disable_cache_and_wrap_dispatch_programs(self):
        root=HERE.parents[1]
        for name in ("evidence-adopt.yml","integration-tests.yml"):
            text=(root/".github/workflows"/name).read_text()
            self.assertIn("cache-mode: none",text,"L2H_MAIN_CACHE_DISABLED")
        workflow=(root/".github/workflows/integration-tests.yml").read_text()
        self.assertIn("l2_job_shell.py",workflow,"L2H_INTEGRATION_EXECUTION_BOUNDARY")
        self.assertIn("Trusted font install without Actions cache",workflow,"L2H_TRUSTED_FONT_SETUP")

if __name__ == "__main__":
    unittest.main()
