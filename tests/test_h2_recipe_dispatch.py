"""H2 tuple transport and real native parity against a captured #533 baseline."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import unittest

from test_framing_template import FramingTemplateHarness
from diagnostics.h2_dispatch_values import capture, encoded, POLICIES

ROOT = Path(os.environ.get('H2_DISPATCH_SOURCE_ROOT', Path(__file__).resolve().parents[1]))


class DispatchNative(FramingTemplateHarness):
    def test_shipped_24_layouts_keep_all_wire_values_and_dump_bytes(self):
        expected = ROOT / 'tests/fixtures/h2_dispatch_legacy.json'
        self.assertEqual(expected.read_bytes(), encoded(capture(self.executable)),
                         'H2_SHIPPED_24_FULL_WIRE_AND_DUMP_EQUAL')

    def test_unknown_pairs_wrong_policy_and_read_protocol_are_atomic(self):
        read = self.read()
        for template, protocol in [
                ({'id': 'unknown', 'version': 1, 'policyFingerprint': POLICIES[1]}, 1),
                ({'id': 'flat-ceiling-rbutt', 'version': 7, 'policyFingerprint': POLICIES[7]}, 7),
                ({'id': 'flat-ceiling', 'version': 99, 'policyFingerprint': POLICIES[1]}, 2),
                ({'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': '0'*64}, 2),
                ({'id': 'flat-ceiling', 'version': 7, 'policyFingerprint': POLICIES[7]}, 2)]:
            with self.subTest(template=template, protocol=protocol):
                before = self.snapshot()
                result = self.packet('framing-template-read', dict(schema=f'framing-template-read/{protocol}',
                                     boundaryId=1, template=template))
                self.assertFalse(result.get('ok'), 'H2_NATIVE_UNKNOWN_PAIR_REJECTED')
                self.assertEqual('SCHEMA', result.get('code'), 'H2_NATIVE_UNKNOWN_PAIR_CODE')
                self.assertTrue(result.get('error'), 'H2_NATIVE_UNKNOWN_PAIR_MESSAGE')
                self.assertEqual(before, self.snapshot(), 'H2_NATIVE_UNKNOWN_PAIR_ZERO_WRITE')
        for template in [dict(id='unknown', version=1, policyFingerprint=POLICIES[1]),
                         dict(id='flat-ceiling-rbutt', version=2, policyFingerprint=POLICIES[2])]:
            with self.subTest(preview=template):
                request = self.request(read=read)
                request['template'] = template
                before = self.snapshot()
                result = self.packet('framing-template-preview', request)
                self.assertFalse(result.get('ok'), 'H2_NATIVE_UNKNOWN_GENERATOR_REJECTED')
                self.assertTrue(result.get('error'), 'H2_NATIVE_UNKNOWN_GENERATOR_MESSAGE')
                self.assertEqual(before, self.snapshot(), 'H2_NATIVE_UNKNOWN_GENERATOR_ZERO_WRITE')


class DispatchTransport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('h2_transport', ROOT / 'geometry-web/framing_template_transport.py')
        cls.transport = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.transport)

    def test_complete_tuple_to_read_protocol_is_explicit_and_closed(self):
        for identity, version, protocol in [('flat-ceiling', 2, 2), ('flat-ceiling', 7, 7),
                ('flat-ceiling', 3, 3), ('flat-ceiling-rbutt', 1, 2),
                ('flat-ceiling', 4, 4), ('flat-ceiling-rc-column', 1, 2)]:
            with self.subTest(identity=identity, version=version):
                value = dict(schema=f'framing-template-read/{protocol}', boundaryId=1,
                             template=dict(id=identity, version=version, policyFingerprint='a'*64))
                seen = []
                def bridge(command):
                    seen.append(json.loads(Path(command.split(' ', 1)[1]).read_bytes()))
                    return b'{"ok":false,"code":"NATIVE_SENTINEL"}'
                result = self.transport.request(json.dumps(value).encode(), bridge, mode='read')
                self.assertEqual([value], seen, 'H2_TRANSPORT_EXPLICIT_READ_PAIR')
                self.assertEqual('NATIVE_SENTINEL', json.loads(result)['code'])
                for invalid in [dict(value, schema='framing-template-read/99'),
                                dict(value, template=dict(value['template'], id='unknown')),
                                dict(value, template=dict(value['template'], version=True))]:
                    seen.clear()
                    result = self.transport.request(json.dumps(invalid).encode(), bridge, mode='read')
                    self.assertEqual('SCHEMA', json.loads(result)['code'], 'H2_TRANSPORT_PAIR_NO_FALLBACK')
                    self.assertEqual([], seen, 'H2_TRANSPORT_REFUSAL_BEFORE_IO')


if __name__ == '__main__':
    unittest.main(verbosity=2)
