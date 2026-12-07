"""H engineering host admission reads K definitions before any geometry work."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.test_geo261_native_kernel import native

SOURCE = ROOT / 'geometry-app/native/reference_sources.inc'
FLAGS = ['GEOMETRY_KERNEL_EXTERNAL=1', 'GEOMETRY_WOODWORKING_EXTERNAL=1',
         'GEOMETRY_HOST_HISTORY_EXTERNAL=1', 'GEOMETRY_HOST_CANDIDATE_EXTERNAL=1']
CONTROLS = (
    ('domain', 'if(derived)*derived=definition.domain==GEO_PLACEMENT_REGION_SET;',
     'if(derived)*derived=direct_derived;', 'actual', 'host-placement-actual-definition-controls-derived'),
    ('derived-geometry', 'if(ctx->use_current_values||kind==GEO_PLACEMENT_SOURCE_DEFINITION)return false;',
     'if(ctx->use_current_values)return false;', 'derived', 'host-placement-definition-avoids-derived-geometry'),
)


class HostPlacementDefinitionBoundary(unittest.TestCase):
    def test_host_callback_consumes_actual_definition_and_keeps_legacy_gates(self):
        text = SOURCE.read_text(encoding='utf-8')
        start = text.index('static bool reference_eng_placement(')
        end = text.index('static bool reference_grid_definition(', start)
        callback = text[start:end]
        self.assertIn('geo_placement_sources_definition(ctx->placement_sources,id,&definition)', callback)
        self.assertLess(callback.index('app_eng_placement'), callback.index('geo_placement_sources_definition'))
        self.assertLess(callback.index('ctx->use_current_values'), callback.index('geo_placement_sources_definition'))
        self.assertNotIn('reference_placement_frame', callback)

    def test_controls_have_unique_anchors_and_exact_oracles(self):
        text = SOURCE.read_text(encoding='utf-8')
        harness = (ROOT / 'tests/geo261_host_placement_definition_harness.c').read_text(encoding='utf-8')
        for name, before, after, case, marker in CONTROLS:
            with self.subTest(control=name):
                self.assertEqual(1, text.count(before))
                self.assertNotEqual(before, after)
                self.assertIn('"' + marker + '"', harness)


class HostPlacementDefinition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = native()
        cls.client = build.compile(ROOT / 'tests/geo261_host_placement_definition_harness.c', 'host-placement-definition', FLAGS)
        cls.exe = build.link('host-placement-definition', [cls.client, *build.product_objects()])

    def case(self, name, exe=None, marker=None):
        run = subprocess.run([str(exe or self.exe), name], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(1 if marker else 0, run.returncode, 'Crash/setup is not an authority verdict: ' + run.stdout + run.stderr)
        self.assertEqual('ASSERT:' + marker + '\n' if marker else '', run.stderr)
        self.assertEqual('', run.stdout)

    def test_actual_definition_controls_both_domain_directions_and_dependency(self): self.case('actual')
    def test_missing_and_snapshot_gates_remain_direct(self): self.case('gates')
    def test_malformed_definition_keeps_output_and_authored_world_unchanged(self): self.case('malformed')
    def test_derived_host_definition_does_not_evaluate_derived_geometry(self): self.case('derived')
    def test_placement_redeclare_allocation_failure_reports_capacity(self): self.case('redeclare-oom')  # #118 item 4
    # #528: the outline-free `surface` spelling is the same redeclare through a second public entry.
    def test_surface_without_outline_redeclare_allocation_failure_reports_capacity(self): self.case('surface-redeclare-oom')

    def scene_case(self, name, scene):
        """Cases that load a scene file. The impact preview prints to stderr, so only ASSERT lines are a verdict."""
        path = native().work / (name + '.scene')
        path.write_bytes(scene)
        run = subprocess.run([str(self.exe), name, str(path)], capture_output=True, text=True, encoding='utf-8', timeout=120)
        asserts = [line for line in run.stderr.splitlines() if line.startswith('ASSERT:')]
        self.assertEqual([], asserts, run.stderr)
        self.assertEqual(0, run.returncode, 'Crash/setup is not an authority verdict: ' + run.stdout + run.stderr)

    def test_surface_outline_redeclare_allocation_failure_reports_capacity(self):
        # #528: the combined `surface ... outline` redeclare loses its allocation inside the full revalidation
        # of a World that holds a boundary pair; the refusal reaches the user as the impact preview issue.
        self.scene_case('surface-outline-redeclare-oom', (
            b'boundary 1 outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000\n'
            b'placement 1 on boundary 1 origin 0 0 2500 u +x v +y\n'
            b'requires boundary-pair/1\nboundary-pair begin 1 2\n'
            b'timber 1 27 20 role boundary\ntimber 2 27 20 role boundary\n'
            b'place 1 on 1 at-face e0 +u +n\nplace 2 on 1 at-face e2 +u +n\nboundary-pair end\n'))

    def test_scene_read_failure_after_any_prefix_reports_read_failure(self):
        # #528: the stream fails after every prefix of a valid scene; a half-read line must not be diagnosed as text.
        self.scene_case('scene-read-partial-failure', (
            b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
            b'placement 2 origin 0 0 50 u +x v +y rect 0 0 100 100\n'))

    def test_two_isolated_controls_fail_precise_h_authority_oracles(self):
        build = native()
        originals = [ROOT / 'current_geometry.c', ROOT / 'geometry-core/references.inc', SOURCE,
                     ROOT / 'tests/geo261_host_placement_definition_harness.c']
        saved = {p: p.read_bytes() for p in originals}
        for name, before, after, case, marker in CONTROLS:
            with self.subTest(control=name):
                texts = {p: data.replace(b'\r\n', b'\n').decode('utf-8') for p, data in saved.items()}
                self.assertEqual(1, texts[SOURCE].count(before))
                texts[SOURCE] = texts[SOURCE].replace(before, after)
                paths = {p.resolve(): build.work / ('host-placement-' + name + '-' + p.name) for p in originals}
                for p in originals:
                    def include(match):
                        path = (p.parent / match.group(1)).resolve()
                        return '#include "' + str(paths.get(path, path)).replace('\\', '/') + '"'
                    paths[p.resolve()].write_text(re.sub(r'^#include "([^"]+)"', include, texts[p], flags=re.MULTILINE), encoding='utf-8')
                client = build.compile(paths[originals[-1].resolve()], 'host-placement-control-' + name, FLAGS)
                exe = build.link('host-placement-control-' + name, [client, *build.product_objects()])
                self.case(case)
                self.case(case, exe, marker)
                self.case(case)
                for p, data in saved.items():
                    self.assertEqual(data, p.read_bytes())


SURFACE = b'surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000\n'
PAIR_WORLD = (b'boundary 1 outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000\n'
              b'placement 1 on boundary 1 origin 0 0 2500 u +x v +y\n'
              b'requires boundary-pair/1\nboundary-pair begin 1 2\n'
              b'timber 1 27 20 role boundary\ntimber 2 27 20 role boundary\n'
              b'place 1 on 1 at-face e0 +u +n\nplace 2 on 1 at-face e2 +u +n\nboundary-pair end\n')
# name, the allocation that is lost, whether the cached World snapshots are forgotten first, scene.
# Every scene is one the unfaulted bridge loads.
REDECLARES = (
    ('placement', 'world', False, b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
                                  b'placement 1 origin 1 0 0 u +x v +y rect 0 0 100 100\n'),
    ('surface-without-outline', 'world', False, b'surface 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'
                                                b'surface 1 origin 1 0 0 u +x v +y rect 0 0 100 100\n'),
    ('boundary', 'world', False, b'boundary 1 outline 0,0 100,0 100,100 0,100\n'
                                 b'boundary 1 outline 0,0 100,0 100,120 0,120\n'),
    ('grid', 'world', False, SURFACE + b'grid 1 on 1 u 1000\ngrid 1 on 1 u 2000\n'),
    ('timber', 'world', False, SURFACE + b'timber 90 20 20 role boundary\ntimber 90 20 33 role boundary\n'
                                         b'place 90 on 1 at-face e0 +u +n\n'),
)
SNAPSHOTS = (
    ('surface-with-outline', 'world', True, b'surface 1 origin 0 0 0 u +x v +y outline 0,0 100,0 100,100 0,100\n'
                                            b'surface 1 origin 0 0 5 u +x v +y outline 0,0 100,0 100,120 0,120\n'),
    ('placement-new', 'world', True, b'placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'),
    ('surface-without-outline-new', 'world', True, b'surface 1 origin 0 0 0 u +x v +y rect 0 0 100 100\n'),
    ('column', 'world', True, b'column 1 at 10 10 size 10 20 z 0 100\n'),
    ('beam', 'world', True, b'beam 1 along x from 20 to 80 at 75 width 10 depth 10 top 100\n'),
    ('delete', 'world', True, b'boundary 1 outline 0,0 100,0 100,100 0,100\ndelete boundary 1\n'),
    ('space', 'world', True, b'space 1\nspace 1\n'),
    ('grid-new', 'world', False, SURFACE + b'grid 1 on 1 u 1000\n'),
    ('boundary-pair-revalidation', 'world', False, PAIR_WORLD),
    ('boundary-pair-frame', 'pair', False, PAIR_WORLD),
)
# A redeclare that really breaks what depends on it: the timber no longer has a span on the shrunken surface.
BROKEN_REDECLARE = (SURFACE + b'timber 90 20 20 role boundary\nplace 90 on 1 at-face e0 +u +n\n'
                    b'surface 1 origin 0 0 0 u +x v +y outline 0,0 10,0 10,10 0,10\n')
# A redeclare the scene file may not make without a preview, in a World whose revalidation allocates.
PREVIEW_REDECLARE = PAIR_WORLD + b'surface 1 origin 0 0 2600 u +x v +y outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000\n'
MARKER = 'I33_PUBLIC_LOADFILE_REDECLARE_ALLOC_FAILURE_IS_UNSUPPORTED_CAPACITY'
SNAPSHOT_MARKER = 'I33_PUBLIC_LOADFILE_SNAPSHOT_ALLOC_FAILURE_IS_UNSUPPORTED_CAPACITY'
INVALID = ('INVALID', 'SCENE_INVALID')
CAPACITY = ('UNSUPPORTED', 'CAPACITY')
UNCHANGED = {'fired': True, 'world_unchanged': True, 'history_unchanged': True, 'revision_unchanged': True}


class PublicLoadfileCapacity(unittest.TestCase):
    """The bridge `loadfile` reply itself: its status and code fields, never the wording of its error."""
    @classmethod
    def setUpClass(cls):
        build = native()
        client = build.compile(ROOT / 'tests/i33_public_loadfile_capacity_harness.c', 'i33-public-loadfile-capacity', FLAGS)
        cls.exe = build.link('i33-public-loadfile-capacity', [client, *build.product_objects()])
        cls.work = build.work
        cls.earlier = cls.work / 'i33-loadfile-earlier.scene'
        cls.earlier.write_bytes(b'placement 9 origin 0 0 0 u +x v +y rect 0 0 50 50\n')

    def session(self, *script):
        """Run one bridge session; returns [(reply, probe), ...], one pair per load."""
        run = subprocess.run([str(self.exe), *map(str, script)], capture_output=True, timeout=60)
        self.assertEqual(0, run.returncode, 'Crash/setup is not a verdict: ' + run.stderr.decode('utf-8', 'replace'))
        lines = [json.loads(line) for line in run.stdout.decode('utf-8').splitlines()]
        self.assertEqual(0, len(lines) % 2)
        pairs = list(zip(lines[::2], lines[1::2]))
        for reply, probe in pairs:
            self.assertIn('ok', reply)
            self.assertEqual(['probe'], list(probe))
        return [(reply, probe['probe']) for reply, probe in pairs]

    @staticmethod
    def verdict(reply):
        return reply.get('status'), reply.get('code')

    @staticmethod
    def settled(reply):
        return {key: value for key, value in reply.items() if key != 'revision'}

    @staticmethod
    def unnoticed(control, reply):
        """The load ended as it does unfaulted. An accepted load may come back without its optional digest."""
        if reply == control:
            return True
        digest = 'definition_sha256'
        return bool(control['ok'] and reply['ok'] and digest not in reply and
                    {key: value for key, value in control.items() if key != digest} == reply)

    def sweep(self, name, kind, drain, scene, marker=MARKER):
        """Lose each allocation of one load in turn. Returns (the unfaulted reply, how many loads were refused).

        An earlier scene is loaded first, so "unchanged" is measured against a World, a history and a revision
        that are not the defaults. A faulted load either does not notice (it ends as it does unfaulted) or is refused
        as a capacity refusal that leaves all three alone. The same file is then loaded again, unfaulted."""
        path = self.work / ('i33-loadfile-' + name + '.scene')
        path.write_bytes(scene)
        prefix = ['load', self.earlier] + (['drain'] if drain else [])
        (earlier, _), (control, probe) = self.session(*prefix, 'load', path)
        self.assertTrue(earlier['ok'], earlier)
        self.assertFalse(probe['fired'])
        refused = 0
        for nth in range(64):
            (_, _), (reply, probe), (again, again_probe) = self.session(*prefix, 'arm', kind, nth, 'load', path, 'load', path)
            if not probe['fired']:
                self.assertEqual(control, reply)
                return control, refused
            where = '%s: %s allocation %d: %r' % (name, kind, nth, reply)
            if not self.unnoticed(control, reply):
                refused += 1
                self.assertFalse(reply['ok'], where)
                self.assertEqual(CAPACITY, self.verdict(reply), marker + ' ' + where)
                self.assertEqual({'ok', 'error', 'status', 'code'}, set(reply), where)
                self.assertEqual(UNCHANGED, probe, 'I33_PUBLIC_LOADFILE_CAPACITY_REFUSAL_KEEPS_WORLD_HISTORY_REVISION ' + where)
            # The diagnosis of a refused load does not reach the next one.
            self.assertFalse(again_probe['fired'])
            self.assertEqual(self.settled(control), self.settled(again),
                             'I33_PUBLIC_LOADFILE_CAPACITY_DOES_NOT_LEAK_INTO_NEXT_LOAD ' + where)
        self.fail(name + ': the allocations of one load were not exhausted')

    def accepted_sweep(self, entries, marker):
        for name, kind, drain, scene in entries:
            with self.subTest(entry=name):
                control, refused = self.sweep(name, kind, drain, scene, marker)
                self.assertTrue(control['ok'], control)
                self.assertEqual((None, None), self.verdict(control))
                self.assertGreater(refused, 0, name + ': no allocation failure refused the load')

    def test_public_loadfile_redeclare_allocation_failure_is_unsupported_capacity(self):
        self.accepted_sweep(REDECLARES, MARKER)

    def test_public_loadfile_snapshot_allocation_failure_is_unsupported_capacity(self):
        self.accepted_sweep(SNAPSHOTS, SNAPSHOT_MARKER)

    def test_public_loadfile_invalid_redeclare_stays_invalid_under_allocation_failure(self):
        # Nothing in this file is short of resources: with or without a lost allocation it is the definition
        # that is refused, unless the lost allocation is the very thing that stopped the judgement.
        control, refused = self.sweep('broken-redeclare', 'world', False, BROKEN_REDECLARE)
        self.assertFalse(control['ok'])
        self.assertEqual(INVALID, self.verdict(control), 'I33_PUBLIC_LOADFILE_INVALID_REDECLARE_IS_INVALID %r' % (control,))
        self.assertEqual(0, refused)
        control, refused = self.sweep('preview-redeclare', 'world', False, PREVIEW_REDECLARE)
        self.assertFalse(control['ok'])
        self.assertEqual(INVALID, self.verdict(control), 'I33_PUBLIC_LOADFILE_INVALID_REDECLARE_IS_INVALID %r' % (control,))
        self.assertGreater(refused, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
