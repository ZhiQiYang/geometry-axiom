"""Service wrapper wiring tests; only the occupied socket is real, no App is started."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class ServiceLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='j4-464-service-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.env = dict(os.environ, TMPDIR=str(self.root), PATH=str(self.bin) + os.pathsep + os.environ['PATH'],
                        TEST_SERVICE_LOG=str(self.root / 'service.log'), TEST_SERVICE_STATE=str(self.root / 'state.json'))
        for name, script in {
            'pkill': '#!/bin/sh\necho forbidden-pkill >> "$TEST_SERVICE_LOG"\nexit 0\n',
            'node': '#!/bin/sh\necho v24.0.0\n',
            'git': '#!/bin/sh\nif [ "$1" = rev-parse ]; then echo 0000000000000000000000000000000000000000; fi\n',
        }.items():
            file = self.bin / name
            file.write_text(script)
            file.chmod(0o755)

    def test_occupied_port_is_refused_without_pkill_or_build(self):
        wt = self.root / 'wt'
        (wt / 'geometry-web').mkdir(parents=True)
        (wt / 'geometry-web/start_local.py').write_text('from pathlib import Path\nPath("unexpected-build").write_text("bad")\nraise SystemExit(90)\n')
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            listener.listen()
            port = listener.getsockname()[1]
            process = subprocess.run(['bash', str(HERE / 'serve-wt.sh'), str(wt), str(port), str(self.root / 'feedback')],
                                     env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.assertNotEqual(process.returncode, 0, 'L4_SERVICE_OCCUPIED_PORT')
            self.assertFalse((self.root / 'service.log').exists(), 'L4_SERVICE_NO_UNOWNED_KILL')
            self.assertFalse((wt / 'unexpected-build').exists(), 'L4_SERVICE_REFUSE_BEFORE_BUILD')
            self.assertIn('Address already in use', process.stdout, 'L4_SERVICE_OCCUPIED_PORT\n' + process.stdout)
            listener.getsockname()  # The independently owned listener remains usable.

    def fake_run(self, fail_walk=False, bad_probe=False):
        scripts = self.root / 'scripts'
        scripts.mkdir()
        shutil.copyfile(HERE / 'run_all.sh', scripts / 'run_all.sh')
        (scripts / 'serve-wt.sh').write_text('#!/bin/bash\nset -eo pipefail\nhere=$(cd "$(dirname "$0")" && pwd)\npython3 "$here/fake_service.py" "$@"\n')
        (scripts / 'fake_service.py').write_text('''import json, os, sys
from pathlib import Path
args = sys.argv[1:]
stop = args[0] == '--stop'
if stop: args.pop(0)
wt, port, feedback = args
state = Path(os.environ['TEST_SERVICE_STATE'])
active = json.loads(state.read_text()) if state.exists() else {}
key = [wt, feedback]
with open(os.environ['TEST_SERVICE_LOG'], 'a') as log:
    log.write(json.dumps({'action': 'stop' if stop else 'start', 'port': port, 'key': key}) + '\\n')
if stop:
    if active.get(port) != key: raise SystemExit('not owned')
    del active[port]
else:
    if port in active: raise SystemExit('still running')
    active[port] = key
state.write_text(json.dumps(active))
print(json.dumps({'fresh': not bool(os.environ.get('BAD_PROBE'))}))
''')
        (scripts / 'run_one.sh').write_text('#!/bin/bash\nif [ -n "$FAIL_WALK" ]; then exit 1; fi\n')
        (scripts / 'oracle_compare_r03b.py').write_text('print("synthetic oracle placeholder; no product check")\n')
        worktrees = [self.root / 'wtA', self.root / 'wtB']
        for wt in worktrees:
            (wt / 'geometry-web').mkdir(parents=True)
            (wt / 'geometry-web/runtime_version.py').write_text('print(\'{"fresh": true}\')\n')
        env = dict(self.env, FAIL_WALK='1' if fail_walk else '', BAD_PROBE='1' if bad_probe else '')
        process = subprocess.run(['bash', str(scripts / 'run_all.sh'), *map(str, worktrees), str(self.root / 'out')],
                                 env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        state = json.loads((self.root / 'state.json').read_text())
        actions = [json.loads(line) for line in (self.root / 'service.log').read_text().splitlines()]
        return process, state, actions

    def test_each_walk_service_is_stopped_before_next_start(self):
        process, state, actions = self.fake_run()
        self.assertEqual(process.returncode, 0, 'L4_SERVICE_ALL_PHASES\n' + process.stdout)
        self.assertEqual(state, {}, 'L4_SERVICE_NO_LEAK')
        self.assertEqual([a['action'] for a in actions], ['start', 'stop'] * 13, 'L4_SERVICE_PAIRING')
        for start, stop in zip(actions[::2], actions[1::2]):
            self.assertEqual(start['key'], stop['key'], 'L4_SERVICE_EXACT_OWNER')

    def test_failed_walk_keeps_failure_and_cleans_every_service(self):
        process, state, actions = self.fake_run(fail_walk=True)
        self.assertEqual(process.returncode, 1, 'L4_SERVICE_WALK_FAILURE_PRESERVED')
        self.assertEqual(state, {}, 'L4_SERVICE_FAILURE_CLEANUP')
        self.assertEqual([a['action'] for a in actions], ['start', 'stop'] * 13, 'L4_SERVICE_FAILURE_PAIRING')

    def test_bad_probe_stops_its_owned_service_on_exit(self):
        process, state, actions = self.fake_run(bad_probe=True)
        self.assertNotEqual(process.returncode, 0, 'L4_SERVICE_BAD_PROBE')
        self.assertEqual(state, {}, 'L4_SERVICE_PROBE_FAILURE_CLEANUP')
        self.assertEqual([a['action'] for a in actions], ['start', 'stop'], 'L4_SERVICE_PROBE_PAIRING')


if __name__ == '__main__':
    unittest.main(verbosity=2)
