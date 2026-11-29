from __future__ import annotations
import importlib.util, json, os, unittest
from pathlib import Path
ROOT=Path(os.environ.get('GEOMETRY_R03_BEAM_LOW_ROOT',Path(__file__).resolve().parents[1]))
MODULE=ROOT/'geometry-web/framing_template_transport.py'

def load():
    spec=importlib.util.spec_from_file_location('framing_template_transport_low',MODULE)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

class BeamLowTransport(unittest.TestCase):
    def test_R03_BEAM_LOW_READ_PRESERVES_EXPLICIT_ID_VERSION_PAIR(self):
        module=load();calls=[]
        body=json.dumps({'schema':'framing-template-read/1','boundaryId':7,'template':{
            'id':'flat-ceiling-beam-low','version':1,'policyFingerprint':'4f1114c5dddc8c585fdab64e8c43e31fd6a7003ad897f3a5845dd9351f54339e'}},separators=(',',':')).encode()
        result=json.loads(module.request(body,lambda command:(calls.append(command) or b'{"ok":true}'),mode='read'))
        self.assertEqual(result,{'ok':True},'R03_BEAM_LOW_TRANSPORT_PAIR')
        self.assertEqual(len(calls),1,'R03_BEAM_LOW_TRANSPORT_FORWARDS_ONCE')
        self.assertTrue(calls[0].startswith('framing-template-read '))
    def test_R03_BEAM_LOW_TRANSPORT_DOES_NOT_ROUTE_BY_VERSION_ALONE(self):
        module=load();calls=[]
        body=json.dumps({'schema':'framing-template-read/1','boundaryId':7,'template':{
            'id':'not-shipped-but-syntactically-valid','version':1,'policyFingerprint':'a'*64}},separators=(',',':')).encode()
        result=json.loads(module.request(body,lambda command:(calls.append(command) or b'{"ok":false,"code":"SCHEMA"}'),mode='read'))
        self.assertEqual(result,{'ok':False,'code':'SCHEMA'},'R03_BEAM_LOW_C_AUTHORITY_REMAINS')
        self.assertEqual(len(calls),1,'R03_BEAM_LOW_TRANSPORT_MUST_NOT_SUBSTITUTE_FLAT_CEILING_ONE')
if __name__=='__main__': unittest.main()
