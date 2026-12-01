"""R205D: read-only D4/R33 presentation, using the real native bridge.

The existing framing generators/oracle are fixtures, never modified here.
Browser card/inspector checks live in P2053; these tests prove their wire data.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_framing_template as framing
from tests import test_panel_fill_host as hosts
from tests import test_panel_fill_grid_transaction as grids
from tests import test_panel_fill_layout as fills
from tests import test_parameters_core as parameters
from tests import test_section_profile_native as profiles
from tests import test_assembly_rules as assemblies
from tests import test_grid_card_reference as card_refs
from test_timber_edit import Session


def bbox_oracle(components):
    """Independent min/max reduction; holes never enlarge an outer bound."""
    points = [point for component in components for point in component['outline']]
    return ([min(p[0] for p in points), min(p[1] for p in points),
             max(p[0] for p in points), max(p[1] for p in points)] if points else None)


class DerivedHostReadModel(unittest.TestCase):
    def fixture(self, cls):
        case = cls()
        case.setUpClass()
        self.addCleanup(case.doCleanups)
        case.setUp()
        return case

    def objects(self, command):
        before = command('dump')['text']
        revision = command('engineering-read')['revision']
        result = command('objects')
        self.assertTrue(result['ok'], result)
        self.assertEqual(before, command('dump')['text'], 'R205D_READ_ZERO_WRITE')
        self.assertEqual(revision, command('engineering-read')['revision'], 'R205D_READ_REVISION')
        return result

    def host(self, command, identifier, expected, count=1):
        objects = self.objects(command)
        rows = [r for r in objects['faces'] if r['kind'] == 'placement' and r['id'] == identifier]
        self.assertEqual(1, len(rows), 'R205D_HOST_IDENTITY')
        row, = rows
        self.assertEqual(expected or [0, 0, 0, 0], row['bbox'], 'R205D_HOST_BOUNDS')
        self.assertTrue(row.get('derived'), 'R205D_DERIVED_VARIANT')
        self.assertEqual(1, row.get('fillId'), 'R205D_SOURCE_FILL')
        self.assertEqual(count, row.get('componentCount'), 'R205D_COMPONENT_COUNT')
        self.assertIs(expected is None, row.get('empty'), 'R205D_EMPTY_DOMAIN')
        return row

    def uses(self, command, expected):
        rows = [r for r in self.objects(command)['parameterUses'] if r['parameterId'] == 90]
        actual = sorted((r['kind'], r['id'], r['fieldId'], r.get('slot')) for r in rows)
        self.assertEqual(sorted(expected), actual, 'R205D_PARAMETER_USES')
        for row in rows:
            self.assertTrue(row.get('label'), 'R205D_USE_LABEL')
            self.assertTrue(row.get('canvasTargets'), 'R205D_USE_CANVAS_TARGET')
            self.assertIn(row.get('navigationTarget'), row['canvasTargets'], 'R205D_USE_NAVIGATION_TARGET')
        return rows

    def framing_lifecycle(self, version, check_uses=False):
        case = self.fixture(framing.FramingTemplatePolicyA if version == 2 else framing.FramingTemplateHarness)
        height = 3301 if version == 2 else 2000
        case.surface(3740, height, 122, 194)
        before = case.ok('dump')['text']
        candidate = case.accepted()
        self.assertEqual(53 if version == 2 else 33, len(candidate['preview']['members']), 'R205D_GENERATOR_UNCHANGED')
        self.assertTrue(case.terminal(candidate)['ok'])
        saved = case.ok('dump')['text']
        expected = [122, 194, 3862, 194 + height]
        def verify(command):
            if check_uses:
                self.uses(command, [('panel-fill', 1, 1, 'threshold')])
            else:
                self.host(command, 2, expected)
                components = command('panel-fill-read')['state']['derivedPlacements'][0]['derived']['components']
                self.assertEqual(expected, bbox_oracle(components), 'R205D_INDEPENDENT_EXTENTS')
        verify(case.ok)
        case.ok('line undo')
        self.assertEqual(before, case.ok('dump')['text'], 'R205D_UNDO_EXACT')
        self.assertFalse(any(r['kind'] == 'placement' and r['id'] == 2 for r in self.objects(case.ok)['faces']),
                         'R205D_UNDO_NO_PHANTOM_HOST')
        self.uses(case.ok, [])
        case.ok('line redo')
        self.assertEqual(saved, case.ok('dump')['text'], 'R205D_REDO_EXACT')
        verify(case.ok)
        path = case.directory / 'r205d-cold.scene'
        path.write_bytes(saved.encode('utf-8'))
        cold = Session(case.executable)
        try:
            self.assertTrue(cold.command('loadfile ' + str(path))['ok'])
            verify(cold.command)
            self.assertEqual(saved, cold.command('dump')['text'], 'R205D_COLD_EXACT_NO_MIGRATION')
            request = {'schema': 'framing-template-read/2' if version == 2 else 'framing-template-read/1', 'boundaryId': 1}
            if version == 2:
                request['template'] = {'id': 'flat-ceiling', 'version': 2, 'policyFingerprint': framing.POLICY_A}
            read = case.packet('framing-template-read', request, cold)
            self.assertEqual(0, read['generatorInvocations'], 'R205D_COLD_NO_GENERATION')
        finally:
            cold.stop()

    def test_R205D_v1_host_dimensions_lifecycle(self):
        self.framing_lifecycle(1)

    def test_R205D_v2_host_dimensions_lifecycle(self):
        self.framing_lifecycle(2)

    def test_R205D_v1_X_count_lifecycle(self):
        self.framing_lifecycle(1, check_uses=True)

    def test_R205D_v2_X_count_lifecycle(self):
        self.framing_lifecycle(2, check_uses=True)

    def test_R205D_PF4A_negative_bounds_and_no_grid_double_count(self):
        case = self.fixture(grids.PanelFillGridTransaction)
        case.host()
        self.host(case.command, 10, [-250, -250, 350, 350])
        expected = [('panel-fill', 1, 1, 'threshold')]
        self.uses(case.command, expected)
        case.confirmed_grid()
        self.host(case.command, 10, [-250, -250, 350, 350])
        self.uses(case.command, expected)
        text = case.command('dump')['text']
        case.load_text(text, 'pf4a-read-model.scene')
        self.assertEqual(text, case.command('dump')['text'], 'R205D_PF4A_NO_MIGRATION')
        self.host(case.command, 10, [-250, -250, 350, 350])
        self.uses(case.command, expected)

    def test_R205D_every_actual_parameter_slot_and_literal_exclusion(self):
        case = self.fixture(hosts.PanelFillHost)
        case.region()
        parameter = {'id': 90, 'name': '實際來源', 'fields': [
            {'id': i, 'name': name, 'type': 'dimension', 'input': value}
            for i, name, value in [(1, 'X', '8'), (2, 'H', '30'), (3, 'G', '2'), (4, 'S', '20')]]}
        h = {'kind': 'parameter', 'parameterId': 90, 'fieldId': 2}
        gap = {'parameterId': 90, 'fieldId': 3}
        stagger = {'axis': 'u', 'value': {'parameterId': 90, 'fieldId': 4}}
        case.apply([{'op': 'put-parameter', 'value': parameter},
                    fills.fill(gap=gap, pattern='stagger', stagger=stagger),
                    {'op': 'put-derived-placement', 'value': {'id': 10, 'fillId': 1, 'h': h}}])
        self.uses(case.command, [('panel-fill', 1, 1, 'threshold'), ('panel-fill', 1, 3, 'gap'),
                                 ('panel-fill', 1, 4, 'stagger'), ('derived-placement', 10, 2, 'h')])
        case.apply([fills.fill(gap=2), {'op': 'put-derived-placement', 'value': {'id': 10, 'fillId': 1, 'h': 30}}])
        self.uses(case.command, [('panel-fill', 1, 1, 'threshold')])

    def test_R205D_all_components_and_one_mm_scan(self):
        case = self.fixture(hosts.PanelFillHost)
        for cut in range(40, 45):
            with self.subTest(cut=cut):
                data = case.region(extra=f'beam 20 along x from {cut} to {cut+20} at 50 width 120 depth 30 top 39\n',
                                   obstacles=['b20'])
                components = data['derived']['components']
                self.assertEqual(2, len(components), 'R205D_TWO_REAL_COMPONENTS')
                self.assertEqual([0, 0, 100, 100], bbox_oracle(components), 'R205D_SCAN_ORACLE')
                self.host(case.command, 10, [0, 0, 100, 100], count=2)
                self.assertEqual(components, case.read()['state']['derivedPlacements'][0]['derived']['components'],
                                 'R205D_BBOX_IS_NOT_DOMAIN')
        data = case.region(extra='beam 20 along x from 20 to 40 at 30 width 20 depth 30 top 39\n', obstacles=['b20'])
        self.assertEqual(1, len(data['derived']['components'][0]['holes']), 'R205D_HOLE_KEPT')
        self.host(case.command, 10, [0, 0, 100, 100])

    def test_R205D_empty_domain_and_ordinary_placement_compatibility(self):
        case = self.fixture(hosts.PanelFillHost)
        data = case.region(extra='beam 20 along x from -10 to 110 at 50 width 120 depth 30 top 39\n', obstacles=['b20'])
        self.assertEqual([], data['derived']['components'], 'R205D_EMPTY_FIXTURE')
        self.host(case.command, 10, None, count=0)
        self.assertTrue(case.command('line placement 0 origin 0 0 1000 u +x v +y rect -5 -7 20 30')['ok'])
        row = next(r for r in self.objects(case.command)['faces'] if r['kind'] == 'placement' and r['id'] == 0)
        self.assertEqual([-5, -7, 20, 30], row['bbox'], 'R205D_ORDINARY_BOUNDS_UNCHANGED')
        self.assertNotIn('derived', row, 'R205D_ORDINARY_WIRE_UNCHANGED')

    def test_R205D_union_is_neither_source_nor_first_component(self):
        case = self.fixture(hosts.PanelFillHost)
        for cut in range(40, 45):
            with self.subTest(cut=cut):
                data = case.region(extra='beam 19 along x from -10 to 10 at 50 width 120 depth 30 top 39\n'
                                   f'beam 20 along x from {cut} to {cut+20} at 50 width 120 depth 30 top 39\n',
                                   obstacles=['b19', 'b20'])
                components = data['derived']['components']
                self.assertEqual(2, len(components), 'R205D_UNION_FIXTURE_COMPONENTS')
                expected = [10, 0, 100, 100]
                self.assertEqual(expected, bbox_oracle(components), 'R205D_UNION_ORACLE')
                self.assertNotEqual(expected, bbox_oracle(components[:1]), 'R205D_FIRST_COMPONENT_DIFFERS')
                source = next(r for r in self.objects(case.command)['faces'] if r['kind'] == 'boundary' and r['id'] == 8)
                self.assertEqual([0, 0, 100, 100], source['bbox'], 'R205D_SOURCE_FIXTURE_BOUNDS')
                self.assertNotEqual(source['bbox'], expected, 'R205D_SOURCE_DIFFERS')
                self.host(case.command, 10, expected, count=2)

    def height_fixture(self):
        case = self.fixture(hosts.PanelFillHost)
        case.region()
        source = parameters.card(91, 'h source', [parameters.field(1, '1'), parameters.field(2, '30')])
        host = {'op': 'put-derived-placement', 'value': {'id': 10, 'fillId': 1,
                'h': {'kind': 'parameter', 'parameterId': 91, 'fieldId': 2}}}
        case.apply([source, host])
        return case, source, host

    def test_R205D_I38_h_delete_names_real_referrer(self):
        case, source, _ = self.height_fixture()
        before = case.snapshot()
        omitted = deepcopy(source); omitted['value']['fields'].pop()
        preview = case.preview([omitted])
        self.assertFalse(preview['valid'], 'R205D_H_DELETE_REJECTS')
        self.assertIn('derived-placement 10 h', json.dumps(preview), 'R205D_H_DELETE_NAMES_OWNER')
        self.assertFalse(case.command('panel-fill-confirm ' + str(preview['token']))['ok'])
        self.assertEqual(before, case.snapshot(), 'R205D_H_REJECT_ZERO_WRITE')

    def test_R205D_I38_h_recreated_key_requires_last_delete_acknowledgement(self):
        case, source, host = self.height_fixture()
        omitted = deepcopy(source); omitted['value']['fields'].pop()
        before = case.snapshot()
        for ended in (omitted,):
            for ops in ([ended, source], [host, ended, source], [ended, source, host, ended, source]):
                with self.subTest(operations=ops):
                    preview = case.preview(ops)
                    self.assertFalse(preview['valid'], 'R205D_H_REBUILD_WITHOUT_ACK_REJECTS')
                    self.assertIn('derived-placement 10 h', json.dumps(preview), 'R205D_H_REBUILD_NAMES_OWNER')
                    self.assertFalse(case.command('panel-fill-confirm ' + str(preview['token']))['ok'])
                    self.assertEqual(before, case.snapshot(), 'R205D_H_REBUILD_ZERO_WRITE')
            preview = case.preview([ended, source, host])
            self.assertTrue(preview['valid'], 'R205D_H_EXPLICIT_ACK_ACCEPTS: ' + repr(preview))
            self.assertEqual([{'kind': 'derived-placement', 'id': 10, 'slot': 0}],
                             [r['owner'] for r in preview['redeclaredReferences']], 'R205D_H_ACK_DISCLOSED')
            self.assertEqual(before, case.snapshot(), 'R205D_H_ACK_PREVIEW_ZERO_WRITE')
        case.apply([omitted, source, host])
        self.assertEqual(before[0], case.snapshot()[0], 'R205D_H_ACK_NO_MIGRATION')
        self.assertEqual(30, case.current_host()['derived']['h'])

    def test_R205D_I38_h_unbind_before_delete_and_cold_reopen(self):
        case, source, host = self.height_fixture()
        literal = deepcopy(host); literal['value']['h'] = 30
        # Delete-card belongs to engineering; the existing PF scope deliberately
        # excludes it. Repoint in the host transaction first, then delete there.
        case.apply([literal])
        preview = self.engineering_preview(case, [{'op': 'delete-parameter', 'id': 91}])
        self.assertTrue(preview['valid'], 'R205D_H_UNBOUND_CARD_DELETABLE')
        self.assertTrue(case.command('engineering-confirm ' + str(preview['token']))['ok'])
        self.assertFalse(any(r['parameterId'] == 91 for r in self.objects(case.command)['parameterUses']),
                         'R205D_H_UNBIND_REMOVES_USE')
        saved = case.command('dump')['text']
        case.load_text(saved, 'h-unbound.scene')
        self.assertEqual(saved, case.command('dump')['text'], 'R205D_H_COLD_EXACT')

    def engineering_preview(self, case, operations):
        path = case.directory / 'r205d-engineering.json'
        path.write_text(json.dumps({'schema': 'engineering-transaction/1',
                                   'expectedRevision': case.command('engineering-read')['revision'],
                                   'operations': operations}))
        reply = case.command('engineering-preview ' + str(path))
        self.assertTrue(reply['ok'], reply)
        return reply['preview']

    def test_R205D_I38_h_card_recreation_in_engineering_stays_rejected(self):
        case, source, _ = self.height_fixture()
        before = case.snapshot()
        preview = self.engineering_preview(case, [{'op': 'delete-parameter', 'id': 91}, source])
        self.assertFalse(preview['valid'], 'R205D_H_CARD_REBUILD_REJECTS')
        self.assertIn('derived-placement 10 h', json.dumps(preview), 'R205D_H_CARD_NAMES_OWNER')
        self.assertFalse(case.command('engineering-confirm ' + str(preview['token']))['ok'])
        self.assertEqual(before, case.snapshot(), 'R205D_H_CARD_REJECT_ZERO_WRITE')

    def parameter_pair(self, case, source_id, rows, names, request=None):
        """Real JSON rows and actual I38 deletion gate must name the same owners.

        The expected relation list is authored from input definitions, not from
        either implementation. D64's two field paths remain one UI relation.
        """
        actual = [r for r in self.objects(case.command)['parameterUses'] if r['parameterId'] == source_id]
        self.assertEqual(rows, [(r['kind'], r['id']) for r in actual], 'R205D_CORE_JSON_RELATION_PARITY')
        before = case.command('dump')['text']
        if request is None:
            request = case.request
        result = request([{'op': 'delete-parameter', 'id': source_id}])
        preview = result.get('preview', result)
        self.assertFalse(preview['valid'], 'R205D_PARITY_CORE_DELETE_REJECTS')
        text = json.dumps(preview, ensure_ascii=False)
        for name in names:
            self.assertIn(name, text, 'R205D_CORE_JSON_OWNER_PARITY')
        self.assertEqual(before, case.command('dump')['text'], 'R205D_PARITY_PREVIEW_ZERO_WRITE')
        for row in actual:
            self.assertTrue(row.get('label'), 'R205D_PARITY_LABEL')
            self.assertTrue(row.get('navigationTarget'), 'R205D_PARITY_NAVIGATION')
            expected_fields = [3, 8] if row['kind'] == 'grid-card-reference' else [1]
            paths = [p['fieldId'] for p in row['paths']] if 'paths' in row else [row['fieldId']]
            self.assertEqual(expected_fields, paths, 'R205D_CORE_JSON_FIELD_PARITY')
        return actual

    def test_R205D_core_json_parameter_grid_and_position_relations(self):
        case = self.fixture(parameters.ParametersCore)
        case.apply_line('surface 1 origin 0 0 2500 u +x v +y outline 0,0 400,0 400,300 0,300')
        source = parameters.card(99, 'source', [parameters.field(1, '27')])
        case.apply([source]); baseline = case.command('dump')['text']
        scenarios = [
            ('parameter', [parameters.card(100, 'consumer', [parameters.field(7, '=@99:1 + @99:1')])],
             [], [('parameter', 100)], ['parameter 100 field 7']),
            ('grid-system', [], ['grid-system 2 name-hex 47 main-along none u repeat 0 param:99:1 v repeat 0 27',
                                'boundary-vertex-keys 1 outer 1 2 3 4 next-key 5',
                                'grid-binding 2 on-boundary 1 from-system 2 vertex-key 1 cell 0 0 anchor 0 1 0 1',
                                'grid 3 on 1 from-binding 2'],
             [('grid-system', 2)], ['grid-system 2 u step']),
            ('guide', [], ['guide 2 1 u param:99:1+param:99:1'], [('guide', 2)], ['guide 2']),
            ('datum', [], ['datum 2 x param:99:1'], [('datum', 2)], ['datum 2']),
            ('engineering-grid', [{'op': 'set-source', 'target': {'kind': 'grid', 'id': 2, 'axis': 'u', 'field': 'panel'},
                                  'source': {'kind': 'parameter', 'parameterId': 99, 'fieldId': 1}}],
             ['grid 2 on 1 u panel 27 gap 3 from 0'], [('grid', 2)], ['grid 2 u panel']),
            ('engineering-timber', [{'op': 'set-source', 'target': {'kind': 'timber', 'id': 2, 'field': 'A'},
                                    'source': {'kind': 'parameter', 'parameterId': 99, 'fieldId': 1}}],
             ['timber 2 27 33 role boundary', 'place 2 on 1 at-face e0 +u +n'], [('timber', 2)], ['timber 2 A']),
        ]
        for label, ops, lines, expected, names in scenarios:
            with self.subTest(kind=label):
                self.assertTrue(case.load_scene(baseline)['ok'])
                for line in lines:
                    case.apply_line(line)
                if ops:
                    case.apply(ops)
                self.parameter_pair(case, 99, expected, names)

    def test_R205D_core_json_assembly_profile_and_whole_card_relations(self):
        case = self.fixture(assemblies.AssemblyRules)
        case.publish()
        value = assemblies.binding(); value['slots'][0]['A'] = {'kind': 'parameter', 'parameterId': 99, 'fieldId': 1}
        case.apply([parameters.card(99, 'source', [parameters.field(1, '27')]), {'op': 'put-binding', 'value': value}])
        self.parameter_pair(case, 99, [('assembly-binding', 1)], ['binding 1 slot 1.A'])
        case = self.fixture(profiles.SectionProfileNative)
        source = {'kind': 'parameter', 'parameterId': 99, 'fieldId': 1}
        case.apply([parameters.card(99, 'source', [parameters.field(1, '27')]),
                    profiles.put('profile', profiles.profile()), profiles.put('member', profiles.member(A=source, B=source)),
                    profiles.put('run', profiles.run(length=source))])
        rows = self.parameter_pair(case, 99, [('section-profile-member', 1), ('section-profile-member', 1), ('section-profile-run', 1)],
                                  ['section-profile member 1 A', 'section-profile member 1 B', 'section-profile run 1 length'], case.preview)
        self.assertEqual(['A', 'B', 'length'], [r['slot'] for r in rows], 'R205D_PROFILE_REAL_SLOTS')
        self.assertEqual([{'kind': 'profile-member', 'id': 1}, {'kind': 'profile-member', 'id': 1},
                          {'kind': 'profile-run', 'id': 1}], [r['navigationTarget'] for r in rows], 'R205D_PROFILE_NAVIGATION')
        case = self.fixture(card_refs.GridCardReference); case.seed()
        rows = self.parameter_pair(case, 10, [('grid-card-reference', 4)], ['grid-system 4 card-reference u field 3'])
        self.assertEqual([3, 8], [p['fieldId'] for p in rows[0]['paths']], 'R205D_CARD_UNIT_TWO_PATHS')


if __name__ == '__main__':
    unittest.main()
