"""Y1: actual native Q world compared with immutable Z2, FT02 none/R-butt false.

The test transport is reused; no test method is inherited. T-only main must
reach named candidate/acceptance assertions, never fail imports or fixtures.
"""
from copy import deepcopy
from fractions import Fraction
import importlib.util
import unittest

import test_framing_openings as q


class FramingOpeningsComposition(unittest.TestCase):
    setUpClass = classmethod(q.FramingOpeningsNative.setUpClass.__func__)
    setUp = q.FramingOpeningsNative.setUp
    finish = q.FramingOpeningsNative.finish
    ok = q.FramingOpeningsNative.ok
    packet = q.FramingOpeningsNative.packet
    surface = q.FramingOpeningsNative.surface
    snapshot = q.FramingOpeningsNative.snapshot
    read = q.FramingOpeningsNative.read
    request = q.FramingOpeningsNative.request
    terminal = q.FramingOpeningsNative.terminal

    def install_case(self, case, *, allow_boundary_refusal=False):
        """Explicit physical inputs; boundary geometry is never put in preview."""
        self.ok('reset')
        command='line surface 1 origin 0 0 '+str(case['ceiling_z'])+' u +x v +y outline '
        command+=' '.join(str(x)+','+str(y) for x,y in case['outer'])
        for obstacle in case['obstacles']:
            self.assertEqual('hole',obstacle['type'],'Q_Z2_FINITE_INPUT_SCOPE')
            x0,y0,x1,y1=obstacle['rect']
            command+=f' hole {x0},{y0} {x1},{y0} {x1},{y1} {x0},{y1}'
        before=self.snapshot()
        source_reply=self.session.command(command)
        if not source_reply.get('ok') and allow_boundary_refusal:
            self.assertEqual(before,self.snapshot(),'Q_Z2_D3_SOURCE_REJECTION_ZERO_WRITES')
            return source_reply
        self.assertTrue(source_reply.get('ok'),'Q_Z2_BOUNDARY_FIXTURE: '+repr(source_reply))
        p=case['params']
        threshold=p['X']
        if isinstance(threshold,dict):
            threshold=Fraction(threshold['num'],threshold['den'])
        revision=self.ok('engineering-read')['revision']
        transaction={'schema':'engineering-transaction/1','expectedRevision':revision,'operations':[
            {'op':'publish-material','value':{'id':'q-board','version':1,'kind':'panel','name':'Y1 explicit board',
                'width':p['P'],'length':p['L'],'thickness':str(p['t'])}},
            {'op':'put-parameter','value':{'id':90,'name':'Y1 exact X','fields':[
                {'id':1,'name':'X','type':'dimension','input':str(threshold)}]}}]}
        pending=self.packet('engineering-preview',transaction)
        self.assertTrue(pending.get('ok') and pending.get('preview',{}).get('valid'),'Q_Z2_INPUT_FIXTURE: '+repr(pending))
        self.ok('engineering-confirm '+str(pending['preview']['token']))

    def case_request(self, case, version=4):
        value=self.oracle.composition_input(case)
        hole=case['obstacles'][0] if case['obstacles'] else None
        request=self.request(hole['subtype'] if hole else None,version=version,
                             corner=value['layout']['corner'],along=value['layout']['lengthAlong'])
        p=case['params']
        request['parameters']={'panelWidth':p['P'],'panelLength':p['L'],'gap':p['gap'],
            'timberWidth':p['w'],'timberDepth':p['h'],'maxSecondarySpacing':p['M']}
        if hole and version==4:
            request['openings'][0]['classificationSource']=hole['classification_source']
        return request

    def compare_case(self, case, *, commit=True):
        oracle=self.oracle.expected(case)
        source_refusal=self.install_case(case,allow_boundary_refusal=True)
        if source_refusal is not None:
            self.assertEqual('rejected',oracle['status'],'Q_Z2_D3_REJECTS_ONLY_INVALID_GEOMETRY')
            self.assertNotIn('preview',source_refusal,'Q_Z2_D3_REJECTION_NO_CANDIDATE')
            return {'oracle_status':oracle['status'],'diagnostics':oracle['diagnostics'],
                    'checker':oracle['independent_failures'],'native':source_refusal,
                    'native_stage':'boundary-source','oracle_to_native_ids':[]}
        request=self.case_request(case)
        before=self.snapshot()
        reply=self.packet('framing-template-preview',request)
        wanted=oracle['status']=='geometry_ok'
        self.assertEqual(wanted,bool(reply.get('ok') and reply.get('preview',{}).get('valid')),
            'Q_Z2_NATIVE_ACCEPTANCE: '+repr({'reply':reply,'diagnostics':oracle['diagnostics'],
                                           'checker':oracle['independent_failures']}))
        if wanted:
            self.oracle.require_product(case,reply['preview'],request=request)
            self.assertEqual(before,self.snapshot(),'Q_Z2_PREVIEW_ZERO_WRITES')
            terminal=self.terminal(reply,cancel=not commit)
            self.assertTrue(terminal.get('ok'),'Q_Z2_NATIVE_TERMINAL: '+repr(terminal))
            if commit:
                references=self.ok('references')
                state=self.ok('panel-fill-read')['state']
                self.oracle.require_committed(case,reply['preview'],references,state,request=request)
        else:
            self.assertFalse(reply.get('ok'),'Q_Z2_REJECTION_IS_FAILURE')
            self.assertNotIn('preview',reply,'Q_Z2_REJECTION_NO_CANDIDATE')
            self.assertNotIn('ownerKey',reply,'Q_Z2_REJECTION_NO_OWNER')
            self.assertEqual(before,self.snapshot(),'Q_Z2_REJECTION_ZERO_WRITES')
            if case['obstacles'] and case['obstacles'][0]['subtype']=='loaded_equipment':
                self.assertEqual('UNSUPPORTED_CAPABILITY',reply.get('code'),'Q_Z2_LOADED_CAPABILITY')
        return {'oracle_status':oracle['status'],'diagnostics':oracle['diagnostics'],
                'checker':oracle['independent_failures'],'native':reply,'request':request,
                'oracle_to_native_ids':[m['id'] for m in self.oracle.ordered_members(oracle)] if wanted else []}

    def test_Y101_committed_anchors_all_members_material_and_sources(self):
        self.assertEqual(7,len(self.oracle.COMPOSITION_PINS))
        for name in ('rectangle','light_clear','large_frame'):
            with self.subTest(name=name):
                self.compare_case(self.oracle.fixtures()[name])

    def test_Y102_no_hole_is_v2_identity_in_all_eight_layouts(self):
        for axis in ('x','y'):
            for sa in ('min','max'):
                for sb in ('min','max'):
                    with self.subTest(axis=axis,a_start=sa,b_start=sb):
                        case=self.oracle.fixtures()['rectangle']
                        case['layout']=dict(A=axis,a_start=sa,b_start=sb)
                        self.install_case(case)
                        old_request=self.case_request(case,version=2)
                        old=self.packet('framing-template-preview',old_request)
                        self.assertTrue(old.get('ok') and old.get('preview',{}).get('valid'),'Q_Z2_EXISTING_V2_VALID')
                        self.oracle.require_product(case,old['preview'],request=old_request,version=2)
                        self.assertTrue(self.terminal(old,cancel=True).get('cancelled'))
                        request=self.case_request(case)
                        new=self.packet('framing-template-preview',request)
                        self.assertTrue(new.get('ok') and new.get('preview',{}).get('valid'),'Q_Z2_NEW_NO_HOLE_VALID: '+repr(new))
                        self.oracle.require_product(case,new['preview'],request=request)
                        for key in ('seams','marks','sources','definitionChain','supportComplete','support','definitionFingerprint'):
                            self.assertEqual(old['preview'][key],new['preview'][key],'Q_Z2_NO_HOLE_IDENTITY_'+key)
                        self.assertEqual(old['preview']['members'],[
                            {k:v for k,v in row.items() if k!='priority'} for row in new['preview']['members']],
                            'Q_Z2_NO_HOLE_COMPLETE_ORDERED_MEMBER_IDENTITY')
                        self.assertTrue(self.terminal(new,cancel=True).get('cancelled'))

    def test_Y103_openings_all_eight_layouts_keep_complete_sources(self):
        for name in ('light_clear','large_frame'):
            for axis in ('x','y'):
                for sa in ('min','max'):
                    for sb in ('min','max'):
                        with self.subTest(name=name,axis=axis,a_start=sa,b_start=sb):
                            case=self.oracle.fixtures()[name]
                            case['layout']=dict(A=axis,a_start=sa,b_start=sb)
                            if axis=='y':
                                r=case['obstacles'][0]['rect']
                                case['obstacles'][0]['rect']=[r[1],r[0],r[3],r[2]]
                            self.compare_case(case)

    def test_Y104_exact_threshold_boundary_is_not_rounded(self):
        for numerator,denominator in ((24,2),(25,2),(41,4)):
            with self.subTest(num=numerator,den=denominator):
                case=self.oracle.fixtures()['large_frame']
                case['params']['X']=Fraction(numerator,denominator)
                self.compare_case(case)

    def test_Y105_named_one_mm_boundaries_and_loaded_refusal(self):
        for name,case in self.oracle.fixtures().items():
            if name in ('rectangle','light_clear','large_frame'):
                continue
            with self.subTest(name=name):
                self.compare_case(case)

    def test_Y106_ft02_and_rbutt_domains_are_not_silently_enabled(self):
        for width in (3700,3709,3720):
            with self.subTest(width=width):
                case=self.oracle.fixtures()['rectangle']
                case['outer']=[[0,0],[width,0],[width,2000],[0,2000]]
                oracle=self.oracle.expected(case)
                self.assertEqual('rejected',oracle['status'],'Q_Z2_DISABLED_POLICY_DOMAIN')
                self.install_case(case)
                old=self.packet('framing-template-preview',self.case_request(case,version=2))
                self.assertFalse(old.get('ok'),'Q_Z2_EXISTING_V2_REFUSAL')
                self.compare_case(case)

    def test_Y107_negative_coordinates_and_odd_gap_remain_exact(self):
        for gap in (2,3):
            with self.subTest(gap=gap):
                case=self.oracle.fixtures()['large_frame']
                case['params']['gap']=gap
                case['outer']=[[x-2000,y-1700] for x,y in case['outer']]
                r=case['obstacles'][0]['rect']
                case['obstacles'][0]['rect']=[r[0]-2000,r[1]-1700,r[2]-2000,r[3]-1700]
                self.compare_case(case)


    def test_Y108_frozen_seed_reproduces_and_h2_values_keep_real_sources(self):
        path=q.ROOT / 'tests/diagnostics/r03q_h2_fixture_rebind.py'
        spec=importlib.util.spec_from_file_location('r03q_h2_seed_provenance',path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.check(q.ROOT)


if __name__=='__main__':
    unittest.main()
