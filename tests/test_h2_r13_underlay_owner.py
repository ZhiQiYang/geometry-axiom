"""Actual app/R13 HTML ownership seam; this is not Chromium acceptance."""
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROBE = r'''
const fs=require('node:fs'),R=require('./geometry-web/reconstruction-data.js'),P=require('./geometry-web/project-store.js');
const source=fs.readFileSync(process.env.GEOMETRY_H2_UNDERLAY_APP_SOURCE||'geometry-web/app.js','utf8');
const start=source.indexOf('function feUnderlayPaneHTML('),end=source.indexOf('\nfunction ',start+1);
if(start<0||end<0)throw Error('real app renderer missing');
const renderSource=source.slice(start,end);
const value=R.edit(R.empty(),{type:'create',kind:'rc-column',name:'H2 source ownership'});
const features=[P.Features.record(R.KIND,value),P.Features.record('framing-template-recipes',{schema:'framing-template-recipes/1',recipes:[]})];
P.Features.validate({schema:P.Features.SCHEMA,records:features},true);
const context={sources:new Map([['source',{meta:{type:'image/png'}}]]),featureAttachments:features};
const ReferenceWorkspace={context:()=>context,readFeatureAttachment:()=>value,
  active:()=>({calibration:{}}),reconstructionState:()=> 'unreviewed',
  statusHTML:()=>'<p>source status</p>',paneHTML:()=>'<button id="refImport">import</button>'};
const window={GeometryReconstructionValues:require('./geometry-core/reconstruction-values.js'),addEventListener(){}};
new Function('window','ReferenceWorkspace','GeometryReconstructionData',fs.readFileSync('geometry-web/reconstruction-workspace.js','utf8'))(window,ReferenceWorkspace,R);
const rows=[];
for(const shared of [false,true]){
  const RoomCollectionWorkspace={roomForBoundary:()=>shared?{id:'room'}:null,paneHTML:()=>shared?'<button id="refImport">import</button>':''};
  window.RoomCollectionWorkspace=RoomCollectionWorkspace;
  const RoomOutlineWorkspace={paneHTML:()=>''},ul={locked:false,sourceId:'source',opacity:.5,x:0,y:0,rot:0,mmPerPx:10};
  const oc={underlays:{7:ul}},fe={fiTab:'underlay',ulCalib:null};
  const render=new Function('window','ReferenceWorkspace','RoomCollectionWorkspace','RoomOutlineWorkspace','oc','fe',renderSource+'\nreturn feUnderlayPaneHTML;')(window,ReferenceWorkspace,RoomCollectionWorkspace,RoomOutlineWorkspace,oc,fe);
  const beforeFeatures=JSON.stringify(context.featureAttachments),before=render(7);
  delete oc.underlays[7];
  rows.push({shared,before,after:render(7),beforeFeatures,afterFeatures:JSON.stringify(context.featureAttachments)});
}
console.log(JSON.stringify(rows));
'''


class ParsedHTML(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
            'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self, text):
        super().__init__()
        self.nodes, self.stack = [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        row = dict(tag=tag, attrs=dict(attrs), ancestors=tuple(self.stack))
        self.nodes.append(row)
        if tag not in self.VOID:
            self.stack.append(row)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]['tag'] == tag:
                del self.stack[index:]
                return

    @staticmethod
    def within(node, ancestor):
        return any(parent is ancestor for parent in node['ancestors'])

    def controls(self):
        return [node for node in self.nodes
                if node['tag'] in ('input', 'select', 'button', 'textarea')]


class H2R13UnderlayOwner(unittest.TestCase):
    def test_ordinary_and_shared_routes_keep_exact_independent_control_owners(self):
        self.assertTrue((ROOT / 'geometry-web/reconstruction-data.js').is_file(),
                        'H2_R13_N1_DEPENDENCY_PRESENT')
        process = subprocess.run(['node', '-e', PROBE], cwd=ROOT, env=os.environ.copy(),
                                 capture_output=True, text=True, timeout=30)
        self.assertEqual(0, process.returncode, process.stderr)
        rows = json.loads(process.stdout)
        self.assertEqual([False, True], [row['shared'] for row in rows])
        common = {'ulCalibStart', 'ulCalibDist', 'ulCalibUnit', 'ulCalibApply',
                  'ulOpacity', 'ulLock', 'ulX', 'ulY', 'ulRot'}
        persistent = {'ulFile', 'refImport', 'refChoosePage', 'refCalibrateStep',
                      'refDrawOutline', 'refGoPlace'}
        for row in rows:
            with self.subTest(shared=row['shared']):
                before, after = ParsedHTML(row['before']), ParsedHTML(row['after'])
                owners = [node for node in before.nodes
                          if 'data-underlay-controls' in node['attrs']]
                self.assertEqual(1, len(owners), 'H2_R13_UNDERLAY_CONTROLS_HAVE_ONE_OWNER')
                owned = {node['attrs'].get('id') for node in before.controls()
                         if before.within(node, owners[0])}
                self.assertEqual(common | (set() if row['shared'] else {'ulRemove'}), owned,
                                 'H2_R13_ALL_AND_ONLY_UNDERLAY_ADJUSTMENT_CONTROLS')
                for parsed in (before, after):
                    groups = [node for node in parsed.nodes if node['attrs'].get('id') == 'rdSourceGroup']
                    panels = [node for node in parsed.nodes if node['attrs'].get('id') == 'rdPanel']
                    self.assertEqual(1, len(groups), 'H2_R13_ONE_INDEPENDENT_SOURCE_GROUP')
                    self.assertEqual(1, len(panels), 'H2_R13_ONE_INDEPENDENT_EDITOR')
                    self.assertTrue(parsed.within(panels[0], groups[0]))
                    rc = [node for node in parsed.controls() if node['attrs'].get('id', '').startswith('rd')]
                    self.assertGreater(len(rc), 10, 'H2_R13_REAL_NONEMPTY_EDITOR_CONTROLS')
                    self.assertTrue(all(parsed.within(node, groups[0]) for node in rc),
                                    'H2_R13_CONTROLS_DO_NOT_BECOME_UNDERLAY_ADJUSTMENTS')
                    unexplained = [node['attrs'].get('id') for node in parsed.controls()
                                   if node['attrs'].get('id') not in persistent
                                   and not parsed.within(node, groups[0])
                                   and not any(parsed.within(node, owner) for owner in owners)]
                    self.assertEqual([], unexplained, 'H2_R13_NO_UNOWNED_CONTROL_EXCLUDED')
                self.assertEqual([], [node for node in after.nodes if 'data-underlay-controls' in node['attrs']],
                                 'H2_R13_REMOVED_UNDERLAY_LEAVES_NO_ADJUSTMENT_OWNER')
                self.assertFalse(common & {node['attrs'].get('id') for node in after.controls()},
                                 'H2_R13_NO_ORPHANED_UNDERLAY_CONTROLS')
                self.assertEqual(row['beforeFeatures'], row['afterFeatures'],
                                 'H2_R13_RENDER_PRESERVES_FULL_ORDERED_ATTACHMENTS')


if __name__ == '__main__':
    unittest.main()
