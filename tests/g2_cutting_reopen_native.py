"""Native fixture for the counted node:g2_cutting_reopen suite.

The JavaScript probe runs shipping readers/session/dialog code. Its finite DOM
has no layout claim; P5341 separately covers the Chromium user path.
"""
import json
from pathlib import Path
import subprocess
import unittest

from test_framing_template import FramingTemplateHarness, POLICY_A

ROOT = Path(__file__).resolve().parents[1]


class G2CuttingReopen(FramingTemplateHarness):
    def setUp(self):
        super().setUp()
        self.surface(1960, 1160, 320, 320)

    def read(self):
        result = self.packet('framing-template-read', {
            'schema': 'framing-template-read/2', 'boundaryId': 1,
            'template': {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': POLICY_A}})
        self.assertTrue(result.get('ok'), result)
        return result

    def request(self, **kwargs):
        result = super().request(**kwargs)
        result['template'] = {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': POLICY_A}
        return result

    def observed(self):
        return {'references': self.ok('references'),
                'revision': self.ok('engineering-read')['revision']}

    def commit_line(self, line):
        result = self.cmd('line ' + line)
        if not result.get('ok') and result.get('preview', {}).get('valid'):
            result = self.cmd('line confirm ' + str(result['preview']['token']))
        self.assertTrue(result.get('ok'), 'G2_NATIVE_FIXTURE_COMMIT: ' + repr(result))

    def test_G2_reopen_native_removed_and_added_members_preserves_other_scopes(self):
        preview = self.accepted()
        self.assertTrue(self.terminal(preview).get('ok'), 'G2_NATIVE_CONFIRM')
        before = self.observed()
        self.assertEqual(15, len(before['references']['timbers']), 'G2_NATIVE_INITIAL_15')
        removed = max(t['id'] for t in before['references']['timbers'])
        lines = self.ok('dump')['text'].splitlines()
        definitions = [line for line in lines if line.startswith((f'timber {removed} ', f'place {removed} '))]
        self.assertEqual(2, len(definitions), 'G2_NATIVE_READD_EXACT_DEFINITION_AND_PLACEMENT')
        added_id = self.ok('newid')['timber']
        self.commit_line(f'delete timber {removed}')
        deleted = self.observed()
        self.assertEqual(14, len(deleted['references']['timbers']), 'G2_NATIVE_DELETE_ACTUALLY_REMOVES')
        self.assertNotEqual(removed, added_id, 'G2_NATIVE_NEW_MEMBER_HAS_DISTINCT_ID')
        for line in definitions:
            fields = line.split(' ', 2)
            self.commit_line(fields[0] + ' ' + str(added_id) + ' ' + fields[2])
        added = self.observed()
        self.assertEqual(15, len(added['references']['timbers']), 'G2_NATIVE_ADD_ACTUALLY_ADDS')
        native_before = self.snapshot()
        run = subprocess.run(['node', str(ROOT / 'tests/g2_cutting_reopen_probe.cjs')],
                             input=json.dumps({'before': before, 'deleted': deleted, 'added': added,
                                               'removed': removed, 'addedId': added_id}),
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(0, run.returncode, 'G2_NATIVE_SESSION_REOPEN:\n' + run.stdout + run.stderr)
        self.assertEqual(native_before, self.snapshot(), 'G2_NATIVE_SCOPE_REOPEN_ZERO_WRITE')
        print(run.stdout, end='')


if __name__ == '__main__':
    unittest.main()
