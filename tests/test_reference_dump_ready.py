"""H1/R526-1: bounded work and byte-preserving reference serialization.

The legacy oracle is the unchanged serialization block extracted from
43d7e01f98515d894cbd3a539391efcb0cc51e7c:geometry-core/references.inc.
Both implementations run against real Worlds accepted by the real parser.
Only temporary compilation inputs get observation probes and a finite-work
fuse; production sources and existing time budgets are not edited by this test.
"""
from pathlib import Path
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LEGACY_SHA256 = '4207748ae90239e47b3fe0718f582cb680c74dbc6ca22bb96ddc44720d74bc14'
LEGACY_GRID_SHA256 = '8069367c45597b6def928ada5805de7568f08cf1653c296fb8474fcadbeb30b1'
SURFACE = 'surface 1 origin 0 0 2500 u +x v +y rect 0 0 4000 3000'


def shared_scene(count, reverse=False):
    lines = [SURFACE, 'spec shared 500']
    if reverse:
        # Populate in id order, then legally redeclare from the last source
        # backwards. The stored first guide has a true 128-node dependency path.
        lines += [f'guide {i} 1 v spec:shared' for i in range(1, count + 1)]
        lines += [f'guide {i} 1 v 1/2*guide:{i+1}+1/2*guide:{i+1}'
                  for i in range(count - 1, 0, -1)]
    else:
        lines += ['guide 1 1 v spec:shared']
        lines += [f'guide {i} 1 v 1/2*guide:{i-1}+1/2*guide:{i-1}'
                  for i in range(2, count + 1)]
    return '\n'.join(lines) + '\n'


def random_scene():
    rng = random.Random(526)
    ids = [4294967295] + rng.sample(range(100, 1000000), 63)
    lines = [SURFACE, 'spec random_base 500', f'guide {ids[0]} 1 v spec:random_base']
    for i, gid in enumerate(ids[1:], 1):
        a, b = rng.choice(ids[:i]), rng.choice(ids[:i])
        lines.append(f'guide {gid} 1 v 1/2*guide:{a}+1/2*guide:{b}')
    return '\n'.join(lines) + '\n'


def instrument(source, name, statement):
    pattern = r'(static (?:bool|void|int|size_t) ' + re.escape(name) + r'\([^;]*?\)\s*\{)'
    value, count = re.subn(pattern, lambda m: m[0] + '\n    ' + statement,
                           source, count=1, flags=re.S)
    if count != 1:
        raise AssertionError('H1_REAL_FUNCTION_OBSERVATION_POINT: ' + name)
    return value


def project_stack():
    # Match tests/test_gdi_contract.py::PROJECT_STACK and the native CI runner.
    # This does not raise the project's existing 16 MiB stack allowance.
    import resource
    _, hard = resource.getrlimit(resource.RLIMIT_STACK)
    size = 16 * 1024 * 1024
    if hard != resource.RLIM_INFINITY and hard < size:
        raise OSError('H1_PROJECT_STACK_UNAVAILABLE')
    resource.setrlimit(resource.RLIMIT_STACK, (size, hard))


@unittest.skipUnless(os.name == 'posix', 'the observation harness uses the POSIX C compiler')
class ReferenceDumpReady(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which(os.environ.get('CC', 'cc'))
        if not compiler:
            raise AssertionError('H1_COMPILER_REQUIRED')
        cls.temporary = tempfile.TemporaryDirectory(prefix='geometry-h1-readiness-')
        cls.directory = Path(cls.temporary.name)
        legacy = (ROOT / 'tests/fixtures/reference_dump_legacy.inc').read_bytes()
        if hashlib.sha256(legacy).hexdigest() != LEGACY_SHA256:
            raise AssertionError('H1_LEGACY_ORACLE_EXACT_SOURCE')
        legacy = legacy.decode('utf-8')
        for name in ('reference_dump', 'reference_dump_guide', 'reference_guide_ready'):
            legacy = re.sub(r'\b' + name + r'\b', 'legacy_' + name, legacy)
        legacy = instrument(legacy, 'legacy_reference_guide_ready', 'h1r_legacy_probe();')
        (cls.directory / 'reference_dump_legacy_instrumented.inc').write_text(legacy, encoding='utf-8')
        grid_legacy = (ROOT / 'tests/fixtures/grid_subdivision_used_legacy.inc').read_bytes()
        if hashlib.sha256(grid_legacy).hexdigest() != LEGACY_GRID_SHA256:
            raise AssertionError('H1_LEGACY_PREFLIGHT_EXACT_SOURCE')
        grid_legacy = grid_legacy.decode('utf-8').replace('grid_subdivision_used(', 'legacy_grid_subdivision_used(')
        (cls.directory / 'grid_subdivision_used_legacy.inc').write_text(grid_legacy, encoding='utf-8')
        references = (ROOT / 'geometry-core/references.inc').read_text(encoding='utf-8')
        references = instrument(references, 'reference_guide_ready',
            'volatile unsigned char h1r_marker=0; if (!h1r_probe(0,&h1r_marker)) return false;')
        references = instrument(references, 'reference_dump_guide',
            'volatile unsigned char h1r_marker=0; (void)h1r_probe(1,&h1r_marker);')
        references = instrument(references, 'reference_dump',
            'volatile unsigned char h1r_marker=0; (void)h1r_probe(2,&h1r_marker);')
        # Observe real lookup work as well as recursive entries. The old
        # implementation's repeated store scan is counted through the public
        # accessor; the new local index counts every search-loop iteration and
        # sorting comparison. A memo-only quadratic scan must still be red.
        lookup = 'static size_t reference_dump_find('
        if lookup in references:
            first = references.index(lookup)
            last = references.index('static void reference_dump_prepare_guides(', first)
            observed_lookup, loops = re.subn(r'((?:while|for)\s*\([^\n]*\)\s*\{)',
                lambda m: m[0] + ' h1r_lookup_probe();', references[first:last])
            if not loops:
                raise AssertionError('H1_REAL_LOOKUP_OBSERVATION_POINT')
            references = references[:first] + observed_lookup + references[last:]
            references = instrument(references, 'reference_dump_id_compare', 'h1r_sort_probe();')
            first = references.index('static void reference_dump_prepare_guides(')
            last = references.index('static void reference_dump_guide(', first)
            prepared, loops = re.subn(r'for \(size_t i=0;',
                'for (size_t i=0;h1r_lookup_probe(),', references[first:last])
            if loops != 5:
                raise AssertionError('H1_REAL_PREPARE_OBSERVATION_POINTS')
            references = references[:first] + prepared + references[last:]
        observed = cls.directory / 'reference_dump_observed.inc'
        observed.write_text(references, encoding='utf-8')
        core = (ROOT / 'current_geometry.c').read_text(encoding='utf-8')
        first = core.index('static const char *app_guide_expression(')
        last = core.index('static bool app_guide_put(', first)
        text_lookup, loops = re.subn(r'for\(size_t i=0;',
            'for(size_t i=0;h1r_lookup_probe(),', core[first:last])
        if loops != 1:
            raise AssertionError('H1_REAL_TEXT_LOOKUP_OBSERVATION_POINT')
        core = core[:first] + text_lookup + core[last:]
        subdivision = (ROOT / 'geometry-core/grid_subdivision.inc').read_text(encoding='utf-8')
        first = subdivision.index('static bool grid_subdivision_used(')
        last = subdivision.index('/* R32: an active rule', first)
        check, loops = re.subn(r'for\s*\(size_t i=0;',
            'for(size_t i=0;h1r_lookup_probe(),', subdivision[first:last])
        if loops != 3:
            raise AssertionError('H1_REAL_PREFLIGHT_OBSERVATION_POINTS')
        subdivision = subdivision[:first] + check + subdivision[last:]
        observed_grid = cls.directory / 'grid_subdivision_observed.inc'
        observed_grid.write_text(subdivision, encoding='utf-8')
        grid_include = '#include "geometry-core/grid_subdivision.inc"'
        if core.count(grid_include) != 1:
            raise AssertionError('H1_REAL_PREFLIGHT_INCLUDE')
        core = core.replace(grid_include, '#include "' + observed_grid.as_posix() + '"')
        kernel = '#include "geometry-core/kernel/kernel_unity.inc"'
        if core.count(kernel) != 1:
            raise AssertionError('H1_REAL_KERNEL_INCLUDE')
        core = core.replace(kernel, kernel +
            '\n#define geo_guides_values(store) (h1r_store_probe(),geo_guides_values(store))')
        include = '#include "geometry-core/references.inc"'
        if core.count(include) != 1:
            raise AssertionError('H1_REAL_REFERENCE_INCLUDE')
        core = core.replace(include, '#include "' + observed.as_posix() +
                            '"\nstatic void h1r_dump_dispatch(const World *,FILE *);')
        core, replaced = re.subn(r'\breference_dump\(world,\s*out\)', 'h1r_dump_dispatch(world,out)', core)
        if replaced != 2:
            raise AssertionError('H1_REAL_DUMP_BOTH_HOST_ROUTES')
        (cls.directory / 'reference_dump_product.c').write_text(core, encoding='utf-8')
        source = cls.directory / 'reference_dump_ready_harness.c'
        shutil.copyfile(ROOT / 'tests/reference_dump_ready_harness.c', source)
        cls.executable = cls.directory / 'reference-dump-ready'
        command = [compiler, '-std=c11', '-O2', '-fstack-usage', '-I' + str(ROOT),
                   '-I' + str(ROOT / 'geometry-core'),
                   str(source), '-o', str(cls.executable), '-lm']
        build = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=600)
        if build.returncode:
            raise AssertionError('H1_REAL_PRODUCT_BUILD\n' + build.stdout + build.stderr)
        print('H1_BUILD ' + json.dumps(command), flush=True)
        for path in cls.directory.glob('*.su'):
            for line in path.read_text(encoding='utf-8').splitlines():
                if any(name in line for name in ('reference_quantity_raw', 'reference_compute_guide',
                        'reference_source_evaluate', 'reference_quantity\t', 'reference_guide_position',
                        'reference_geometry_quantity_raw', 'reference_guide_ready', 'reference_dump_guide',
                        ':reference_dump\t')):
                    print('H1_BUILD_STACK_FRAME ' + line, flush=True)

    @classmethod
    def tearDownClass(cls):
        artifacts = os.environ.get('GEOMETRY_H1_READINESS_ARTIFACTS')
        if artifacts:
            target = Path(artifacts) / cls.directory.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(cls.directory, target)
        cls.temporary.cleanup()

    def run_scene(self, name, text, limit=0, compare=False):
        path = self.directory / (name + '.scene')
        path.write_text(text, encoding='utf-8')
        actual = self.directory / (name + '.actual.scene')
        legacy = self.directory / (name + '.legacy.scene')
        replay = self.directory / (name + '.replayed.scene')
        result = subprocess.run([str(self.executable), str(path), str(actual),
                                 str(legacy) if compare else '-', str(limit), str(replay)],
                                cwd=ROOT, capture_output=True, text=True, timeout=60,
                                preexec_fn=project_stack)
        self.assertEqual(0, result.returncode, 'H1_LEGAL_SCENE_ACCEPTED: ' + name + '\n' + result.stderr)
        record = json.loads(result.stdout)
        record['case'] = name
        record['actual_sha256'] = hashlib.sha256(actual.read_bytes()).hexdigest()
        print('H1_OBSERVED ' + json.dumps(record, sort_keys=True), flush=True)
        self.assertEqual(1, record['world_unchanged'], 'H1_DUMP_READ_ONLY: ' + name)
        self.assertEqual(record['legacy_gridrule_used'], record['gridrule_used'],
                         'H1_PREFLIGHT_LEGACY_BOOL_EQUAL: ' + name)
        if compare:
            self.assertEqual(legacy.read_bytes(), actual.read_bytes(), 'H1_DUMP_LEGACY_BYTE_EQUAL: ' + name)
        if not record['limit_hit']:
            self.assertEqual(actual.read_bytes(), replay.read_bytes(), 'H1_DUMP_COLD_REPLAY_BYTE_EQUAL: ' + name)
        return record, actual.read_text(encoding='utf-8')

    def test_shared_source_work_is_linear_at_20_64_and_128(self):
        for count in (20, 64, 128):
            with self.subTest(nodes=count):
                record, _ = self.run_scene('shared-' + str(count), shared_scene(count), limit=3 * count)
                self.assertEqual(0, record['limit_hit'], 'H1_READY_LINEAR_WORK_' + str(count))
                self.assertLessEqual(record['ready_calls'], 3 * count, 'H1_READY_LINEAR_ENTRIES_' + str(count))
                self.assertLessEqual(record['emit_calls'], 3 * count, 'H1_EMIT_LINEAR_ENTRIES_' + str(count))
                work = record['guide_store_calls'] + record['lookup_steps'] + record['sort_comparisons']
                self.assertLessEqual(work, 8 * count * count.bit_length(),
                                     'H1_LOOKUP_NEAR_LINEAR_WORK_' + str(count))
                preflight = (record['outside_reference_store_calls'] + record['outside_reference_lookup_steps']
                             + record['outside_reference_sort_comparisons'])
                self.assertLessEqual(preflight, 8 * count * count.bit_length(),
                                     'H1_PREFLIGHT_NEAR_LINEAR_WORK_' + str(count))
                self.assertEqual(0, record['gridrule_used'], 'H1_PREFLIGHT_SHARED_CHAIN_FALSE')
                self.assertEqual(count, record['guide_count'], 'H1_ALL_GUIDES_RETAINED')

    def test_three_shared_source_cases_and_seeded_dag_keep_exact_dump_bytes(self):
        for count in (12, 16, 20):
            with self.subTest(nodes=count):
                self.run_scene('legacy-shared-' + str(count), shared_scene(count), compare=True)
        self.run_scene('legacy-random-seed-526', random_scene(), compare=True)

    def test_timber_waiting_is_recomputed_after_each_placement(self):
        scene = (ROOT / 'room_a.scene').read_text(encoding='utf-8') + '\n'.join([
            'guide 2 1 v timber:1:u:hi+timber:1:A',
            'guide 3 1 v 1/2*guide:2+1/2*guide:2',
            'guide 4 1 v timber:1:A',
            'guide 5 1 v 1/2*guide:2+1/2*guide:4', ''])
        _, text = self.run_scene('timber-wait', scene, compare=True)
        self.assertLess(text.index('guide 4 '), text.index('place 1 on '), 'H1_ORDINARY_DIMENSION_READY_BEFORE_PLACE')
        self.assertLess(text.index('place 1 on '), text.index('guide 2 '), 'H1_POSITION_WAIT_RECHECKED')
        self.assertLess(text.index('guide 2 '), text.index('guide 3 '), 'H1_SHARED_WAIT_RECHECKED')
        self.assertIn('guide 5 ', text, 'H1_FALSE_CACHE_INVALIDATED')

    def test_grouped_timber_dimensions_wait_for_complete_group(self):
        scene = '\n'.join([
            'requires boundary-pair/1',
            'surface 1 origin 0 0 2500 u +x v +y outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000',
            'boundary-pair begin 1 2',
            'timber 1 27 20 role boundary', 'timber 2 27 20 role boundary',
            'place 1 on 1 at-face e0 +u +n', 'place 2 on 1 at-face e2 +u +n',
            'boundary-pair end', 'guide 99 1 v timber:1:A',
            'guide 100 1 v 1/2*guide:99+1/2*guide:99', ''])
        _, text = self.run_scene('group-wait', scene, compare=True)
        self.assertLess(text.index('boundary-pair end'), text.index('guide 99 '), 'H1_GROUPED_DIMENSION_WAIT')
        self.assertLess(text.index('guide 99 '), text.index('guide 100 '), 'H1_GROUPED_SHARED_WAIT_RECHECKED')

    def test_gridrule_preflight_keeps_legacy_capability(self):
        # Existing legal #475 grid-source-rule scene, with its guide reference.
        scene = '\n'.join([
            'boundary 1 outline 100,200 2100,200 2100,1800 100,1800',
            'placement 1 on boundary 1 origin 0 0 0 u +x v +y',
            'boundary-vertex-keys 1 outer 1 2 3 4 next-key 5',
            'requires grid-subdivision-rules/1',
            'grid-system 1 name-hex 41 main-along none u repeat 0 600 v repeat 0 400',
            'grid-source-rule 1 key 1 name-hex 72756c65 selector all-cells divide 3 2',
            'grid-source-rule-highwater 1 next 2',
            'grid-binding 1 on-boundary 1 from-system 1 vertex-key 1 cell -2 1 anchor 0 1 0 1',
            'grid 1 on 1 from-binding 1',
            'guide 1 1 v gridrule:1:1:1:-2:1:u:0', ''])
        record, text = self.run_scene('gridrule-preflight', scene, compare=True)
        self.assertEqual(1, record['gridrule_used'], 'H1_PREFLIGHT_GRIDRULE_TRUE')
        self.assertIn('requires grid-subdivision-rules/1\n', text, 'H1_PREFLIGHT_CAPABILITY_RETAINED')

    def test_true_128_deep_chain_dump_work_and_observed_stack(self):
        record, text = self.run_scene('reverse-depth-128', shared_scene(128, reverse=True), limit=3 * 128)
        self.assertEqual(0, record['limit_hit'], 'H1_DEPTH_128_LINEAR_WORK')
        self.assertEqual(128, record['guide_count'], 'H1_DEPTH_128_ALL_GUIDES')
        self.assertLess(text.index('guide 128 '), text.index('guide 1 '), 'H1_DEPTH_128_DEPENDENCY_ORDER')
        # This is the measured reference-call span, not a claim that all C or
        # library call chains fit here. The unchanged #475 guard separately
        # compiles all products and enforces the original 2 MiB frame ceiling.
        self.assertGreater(record['observed_reference_stack_span'], 0, 'H1_STACK_MEASUREMENT_PRESENT')
        reports = list(self.directory.glob('*.su'))
        self.assertTrue(reports, 'H1_STACK_USAGE_REPORT_PRESENT')
        for path in reports:
            for line in path.read_text(encoding='utf-8').splitlines():
                if any(name in line for name in ('reference_guide_ready', 'reference_dump_guide', ':reference_dump\t')):
                    print('H1_STACK_FRAME ' + line, flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
