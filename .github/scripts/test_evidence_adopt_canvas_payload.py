"""Pure writer tests. Every ZIP/receipt here is a synthetic test fixture only."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import unittest
import zipfile


HERE = Path(__file__).resolve().parent


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def js_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


class CanvasWriterTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue((HERE / 'evidence_adopt_canvas_payload.py').is_file(),
                        'P536L2_WRITER_CANVAS_ORIGINAL_DERIVATION')
        self.helper = module(HERE / 'evidence_adopt_canvas_payload.py', 'writer_canvas_under_test')
        self.core = module(HERE / 'evidence_adopt.py', 'writer_canvas_core')
        self.head, self.section = 'a' * 40, 'P999'
        self.context = {'source_head': self.head}
        self.item = {'kind': 'canvas', 'name': self.section, 'artifact_id': 31,
                     'run_id': 11, 'run_attempt': 1}
        self.module_path = 'geometry-web/canvas_sections/P999.js'
        # This source must only be parsed/hashed: loading it would throw.
        source = b"const helper=require('./helper.js');throw new Error('P536L2_PR_SOURCE_EXECUTED');module.exports=async()=>helper;\n"
        dependency = b'module.exports=1;\n'
        self.source_bytes = {self.module_path: source,
                             'geometry-web/canvas_sections/helper.js': dependency}
        hashes = {name: self.core.sha(raw.replace(b'\r\n', b'\n')) for name, raw in self.source_bytes.items()}
        source_hash = self.core.sha(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode())
        self.before = {'schema': 'geometry-canvas-section/1', 'id': self.section, 'assertions': 0,
                       'unit': 2, 'order': {'after': [], 'before': []},
                       'execution': {'kind': 'module', 'module': self.module_path},
                       'provenance': {'kind': 'candidate'}, 'cost': None}
        result = {'schema': 'geometry-cdp-result/1', 'completed': True, 'failedAssertions': 0,
                  'skipped': [], 'unexpectedBrowserExceptions': 0,
                  'scope': {'mode': 'partial', 'module': self.section,
                            'filters': ['GEOMETRY_CANVAS_MODULE_ONLY'], 'modifiers': []},
                  'goldenCompare': 'not compared (partial mode)', 'sectionOrder': [self.section],
                  'sections': {self.section: 4}, 'passedAssertions': 4,
                  'sectionElapsedMs': {self.section: 250.5}}
        stdout, stderr = ('CDP_RESULT ' + json.dumps(result) + '\n').encode(), b''
        self.manifest = {'schema': 'geometry-canvas-section-measurement/1', 'capture_verified': True,
                         'acceptance': False, 'execution_sha': self.head, 'head_sha': self.head,
                         'tree': 'b' * 40, 'run_id': '11', 'run_attempt': '1', 'process_exit': 0,
                         'module': self.module_path, 'module_sha256': source_hash,
                         'command': ['node', 'geometry-web/cdp_test.js'], 'runtime_fresh': True,
                         'files': {'stdout.log': self.core.sha(stdout), 'stderr.log': self.core.sha(stderr)},
                         'synthetic': 'unit fixture; not independently authenticated evidence'}
        self.members = {'manifest.json': js_bytes(self.manifest), 'stdout.log': stdout, 'stderr.log': stderr}
        self.rebuild()

    def rebuild(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            for name, raw in self.members.items():
                archive.writestr(name, raw)
        self.archive = stream.getvalue()
        prefix = 'geometry-web/canvas-registry/costs/P999/31/'
        self.receipt = {'schema': 'geometry-canvas-section-cost/1',
                        'artifact': {'id': 31,
                                     'url': 'https://api.github.com/repos/ZhiQiYang/geometry-axiom/actions/artifacts/31',
                                     'path': prefix + 'artifact.zip', 'sha256': self.core.sha(self.archive), 'runId': '11'},
                        'measured': {'assertions': 4, 'milliseconds': 250.5, 'runId': '11', 'attempt': '1',
                                     'executionSha': self.head, 'headSha': self.head}}
        receipt_raw = js_bytes(self.receipt)
        updated = {**self.before, 'assertions': 4,
                   'provenance': {'kind': 'ci-capture', 'executionSha': self.head, 'headSha': self.head,
                                  'runId': '11', 'attempt': '1'},
                   'cost': {'receipt': prefix + 'receipt.json', 'sha256': self.core.sha(receipt_raw)}}
        self.files = [{'path': prefix + 'artifact.zip', 'mode': '100644', 'content': self.archive},
                      {'path': prefix + 'receipt.json', 'mode': '100644', 'content': receipt_raw},
                      {'path': 'geometry-web/cdp_sections.d/P999.json', 'mode': '100644', 'content': js_bytes(updated)}]

    def prior(self, path):
        if path == 'geometry-web/cdp_sections.d/P999.json':
            return js_bytes(self.before)
        return self.source_bytes.get(path)

    def execute(self):
        return self.helper.verify_canvas_outputs(self.core, self.context,
            {'P999': (self.item, self.archive)}, self.files, self.prior)

    def test_exact_original_derived_receipt_and_fragment_pass_without_loading_pr_source(self):
        self.execute()

    def test_candidate_cannot_choose_a_cheaper_cost(self):
        value = copy.deepcopy(self.receipt)
        value['measured']['milliseconds'] = 1
        self.files[1]['content'] = js_bytes(value)
        with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_DERIVED_BYTES',
                                   msg='P536L2_WRITER_COST_FROM_ORIGINAL_ONLY'):
            self.execute()

    def test_candidate_cannot_choose_different_assertion_count(self):
        value = self.core.parse(self.files[2]['content'])
        value['assertions'] = 3
        self.files[2]['content'] = js_bytes(value)
        with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_DERIVED_BYTES',
                                   msg='P536L2_WRITER_COUNT_FROM_ORIGINAL_ONLY'):
            self.execute()

    def test_source_dependency_must_match_immutable_head_bytes(self):
        self.source_bytes['geometry-web/canvas_sections/helper.js'] = b'module.exports=2;\n'
        with self.assertRaisesRegex(self.core.Rejected, 'R386_CANVAS_COST_SOURCE',
                                   msg='P536L2_WRITER_SOURCE_HEAD_CLOSURE_REQUIRED'):
            self.execute()

    def test_invalid_raw_measurement_is_rejected_by_the_original_verifier(self):
        self.members['stdout.log'] += b'CDP_RESULT {}\n'
        self.manifest['files']['stdout.log'] = self.core.sha(self.members['stdout.log'])
        self.members['manifest.json'] = js_bytes(self.manifest)
        self.rebuild()
        with self.assertRaisesRegex(self.core.Rejected, 'R386_CANVAS_COST_RESULT_COUNT'):
            self.execute()

    def test_official_archive_attempt_must_be_the_selected_attempt(self):
        self.manifest['run_attempt'] = '2'
        self.members['manifest.json'] = js_bytes(self.manifest)
        self.rebuild()
        with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_PUBLISH_ORIGIN'):
            self.execute()

    def test_missing_required_candidate_file_fails_closed(self):
        self.files.pop()
        with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_EXACT_OUTPUTS'):
            self.execute()

    def test_noncanonical_candidate_receipt_bytes_are_rejected(self):
        self.files[1]['content'] = json.dumps(self.receipt).encode()
        with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_DERIVED_BYTES',
                                   msg='P536L2_WRITER_EXACT_IMPORTER_BYTES'):
            self.execute()

    def test_module_dependency_is_never_treated_as_an_external_package(self):
        del self.source_bytes['geometry-web/canvas_sections/helper.js']
        with self.assertRaisesRegex(self.core.Rejected, 'CANVAS_SOURCE_DEPENDENCY'):
            self.execute()

    def test_driver_originals_reach_the_unchanged_driver_verifier(self):
        before = {'schema': 'geometry-canvas-section/1', 'id': 'P2052', 'assertions': 0,
                  'execution': {'kind': 'driver', 'driver': 'geometry-web/framing_template_jig_workflow_test.js',
                                'flag': 'GEOMETRY_FRAMING_JIG_ONLY'}}
        item = {**self.item, 'name': 'P2052'}
        def prior(path):
            self.assertEqual(path, 'geometry-web/cdp_sections.d/P2052.json',
                             'P536L2_DRIVER_SOURCE_NOT_LOADED')
            return js_bytes(before)
        with self.assertRaisesRegex(self.core.Rejected, 'R386_CANVAS_DRIVER_RECEIPT_KEYS'):
            self.helper.verify_canvas_outputs(self.core, self.context,
                {'P2052': (item, self.archive)}, [], prior)

    def test_literal_directory_dependency_is_hashed_without_execution(self):
        self.source_bytes[self.module_path] = b"const h=require('./pkg');module.exports=async()=>h;\n"
        del self.source_bytes['geometry-web/canvas_sections/helper.js']
        package_path = 'geometry-web/canvas_sections/pkg/package.json'
        dependency_path = 'geometry-web/canvas_sections/pkg/lib.js'
        self.source_bytes[package_path] = b'{"main":"lib.js"}\n'
        self.source_bytes[dependency_path] = b"throw new Error('P536L2_PR_DEPENDENCY_EXECUTED');module.exports=1;\n"
        hashes = {name: self.core.sha(raw.replace(b'\r\n', b'\n'))
                  for name, raw in self.source_bytes.items() if name != package_path}
        self.manifest['module_sha256'] = self.core.sha(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode())
        self.members['manifest.json'] = js_bytes(self.manifest)
        self.rebuild()
        self.execute()


if __name__ == '__main__':
    unittest.main()
