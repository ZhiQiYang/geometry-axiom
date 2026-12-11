"""Actual app/R13 HTML ownership seam; this is not Chromium acceptance."""
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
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


# Executes the actual P42-9 JavaScript predicate on a small DOM projection of
# the real renderer HTML. This is a parser/VM diagnostic, not Chromium or UI
# acceptance. Unsupported selectors fail explicitly instead of being ignored.
P42_VM = r'''
const fs=require('node:fs');
const rows=JSON.parse(fs.readFileSync(0,'utf8'));
const source=fs.readFileSync('geometry-web/cdp_test.js','utf8');
const start=source.indexOf('  const ul9 = await eval_'+'('+'`');
const end=source.indexOf("  console.log('=== P43.",start);
if(start<0||end<0)throw Error('P42-9 source block missing');
const block=source.slice(start,end),probe=/const ul9 = await eval_\(`([\s\S]*?)`\);/.exec(block);
if(!probe)throw Error('P42-9 actual evaluation expression missing');
const assertion=block.slice(block.indexOf("check('P42-9"));
const condition=assertion.slice(assertion.indexOf(',')+1,assertion.lastIndexOf(', ul9);'));
function dom(data){
  const nodes=data.map(row=>({tagName:row.tag.toUpperCase(),id:row.attrs.id||'',attrs:row.attrs,parents:row.parents,
    dataset:Object.fromEntries(Object.entries(row.attrs).filter(([key])=>key.startsWith('data-')).map(([key,value])=>[key.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase()),value])),
    value:row.attrs.value||''}));
  const simple=(node,selector)=>{
    const m=/^([a-z][\w-]*|\*)?(?:#([\w-]+))?(?:\[([\w-]+)(?:="([^"]*)")?\])?$/.exec(selector);
    if(!m||!selector)throw Error('unsupported DOM projection selector: '+selector);
    return (!m[1]||m[1]==='*'||node.tagName.toLowerCase()===m[1])&&(!m[2]||node.id===m[2])&&
      (!m[3]||Object.hasOwn(node.attrs,m[3])&&(m[4]===undefined||node.attrs[m[3]]===m[4]));
  };
  const matches=(node,selector)=>{
    const pieces=selector.trim().split(/\s+/);
    if(!simple(node,pieces.pop()))return false;
    let ancestors=node.parents.map(i=>nodes[i]).reverse();
    while(pieces.length){
      const target=pieces.pop(),i=ancestors.findIndex(parent=>simple(parent,target));
      if(i<0)return false;
      ancestors=ancestors.slice(i+1);
    }
    return true;
  };
  const query=(pool,selector)=>pool.filter(node=>selector.split(',').some(part=>matches(node,part)));
  nodes.forEach((node,index)=>{
    node.querySelectorAll=selector=>query(nodes.filter(child=>child.parents.includes(index)),selector);
    node.querySelector=selector=>node.querySelectorAll(selector)[0]||null;
    node.closest=selector=>[node,...node.parents.map(i=>nodes[i]).reverse()].find(parent=>matches(parent,selector))||null;
    node.contains=child=>child===node||child.parents.includes(index);
    node.getAttribute=name=>node.attrs[name]??null;
    node.hasAttribute=name=>Object.hasOwn(node.attrs,name);
  });
  return {querySelectorAll:selector=>query(nodes,selector),querySelector:selector=>query(nodes,selector)[0]||null,
    getElementById:id=>nodes.find(node=>node.id===id)||null};
}
const result=rows.map(row=>{
  let current=dom(row.before);
  let active=row.beforeActive||null;
  const document={querySelectorAll:s=>current.querySelectorAll(s),querySelector:s=>current.querySelector(s),
    getElementById:id=>current.getElementById(id)};
  const features=JSON.parse(row.beforeFeatures);
  const ReferenceWorkspace={context:()=>({featureAttachments:features}),
    active:()=>active,
    readFeatureAttachment:kind=>features.find(value=>value.kind===kind)?.value||null};
  const ul9=new Function('document','ReferenceWorkspace','feUnderlayRemove','return '+probe[1])(
    document,ReferenceWorkspace,()=>{current=dom(row.after);active=row.afterActive||null;});
  return {name:row.name,accepted:!!new Function('ul9','return ('+condition+');')(ul9),ul9};
});
process.stdout.write(JSON.stringify(result));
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
    @staticmethod
    def renderer_rows():
        process = subprocess.run(['node', '-e', PROBE], cwd=ROOT, env=os.environ.copy(),
                                 capture_output=True, text=True, timeout=30)
        if process.returncode:
            raise RuntimeError(process.stderr)
        return json.loads(process.stdout)

    @staticmethod
    def projected_dom(text):
        parsed = ParsedHTML(text)
        indexes = {id(node): index for index, node in enumerate(parsed.nodes)}
        return [dict(tag=node['tag'], attrs=node['attrs'],
                     parents=[indexes[id(parent)] for parent in node['ancestors']])
                for node in parsed.nodes]

    def test_p42_9_rejects_controls_hidden_under_r13_owner(self):
        """Real P42-9 predicate, actual renderer HTML, parser/VM only."""
        normal = next(row for row in self.renderer_rows() if not row['shared'])
        owner = '<details class="ref-section rd-source-group" id="rdSourceGroup" open><summary>來源與補資料</summary>'
        cases = [('BASELINE', ''),
                 ('ULREMOVE', '<button id="ulRemove" type="button">殘留底圖控制</button>'),
                 ('UNKNOWN', '<button id="rdUnexpected" type="button">未登錄控制</button>'),
                 ('DUPLICATE', '<button id="rdAdd" type="button">重複控制</button>')]
        rows = []
        for name, extra in cases:
            self.assertEqual(1, normal['before'].count(owner))
            self.assertEqual(1, normal['after'].count(owner))
            rows.append(dict(name=name, before=self.projected_dom(normal['before'].replace(owner, owner+extra)),
                             after=self.projected_dom(normal['after'].replace(owner, owner+extra)),
                             beforeFeatures=normal['beforeFeatures']))
        pane = '<div data-fi-pane="underlay">'
        for tag in ('button', 'textarea'):
            extra = '<'+tag+' id="unknownOutsideOwner"></'+tag+'>'
            rows.append(dict(name='OUTSIDE_'+tag.upper(),
                             before=self.projected_dom(normal['before'].replace(pane, pane+extra, 1)),
                             after=self.projected_dom(normal['after'].replace(pane, pane+extra, 1)),
                             beforeFeatures=normal['beforeFeatures']))
        # Explicit bound-reference fixture: these six existing controls plus
        # one remove button for the actual record are legitimate before
        # removal. The projection does not claim to execute bindPane.
        legacy = ('<details id="refRecordDetails">'
                  '<input id="refRecordLabel"><input id="refRecordLocation">'
                  '<input id="refRecordValue"><select id="refRecordUnit"></select>'
                  '<input id="refRecordDatum"><button id="refRecordAdd"></button>'
                  '<button data-ref-remove-record="record-1"></button></details>')
        for name, extra, record_id in (
                ('LEGACY_VALID', '', 'record-1'),
                ('LEGACY_UNKNOWN', '<button id="refUnexpected"></button>', 'record-1'),
                ('LEGACY_WRONG_RECORD', '', 'record-2'),
                ('LEGACY_DUPLICATE', '<button data-ref-remove-record="record-1"></button>', 'record-1')):
            markup = legacy.replace('record-1', record_id).replace('</details>', extra+'</details>')
            rows.append(dict(name=name,
                             before=self.projected_dom(normal['before'].replace(owner, owner+markup)),
                             after=self.projected_dom(normal['after']),
                             beforeFeatures=normal['beforeFeatures'],
                             beforeActive=dict(records=[dict(id='record-1')]), afterActive=None))
        process = subprocess.run(['node', '-e', P42_VM], cwd=ROOT, env=os.environ.copy(),
                                 input=json.dumps(rows), capture_output=True, text=True, timeout=30)
        self.assertEqual(0, process.returncode, process.stderr)
        results = json.loads(process.stdout)
        self.assertTrue(results[0]['accepted'], 'H2_P42_9_ACCEPTS_REAL_RENDERER: '+str(results[0]))
        for result in results[1:]:
            with self.subTest(case=result['name']):
                if result['name'] == 'LEGACY_VALID':
                    self.assertTrue(result['accepted'], 'H2_P42_9_ACCEPTS_LEGACY_CONTROLS: '+str(result))
                else:
                    self.assertFalse(result['accepted'],
                                     'H2_P42_9_REJECTS_R13_'+result['name']+': '+str(result))

    def test_renderer_owner_guard_rejects_controls_hidden_under_r13_owner(self):
        """A bad real renderer must make the existing owner assertion fail."""
        source = (ROOT / 'geometry-web/app.js').read_text()
        anchor = '${window.ReconstructionWorkspace?.paneHTML(bid) || ""}</details>'
        self.assertEqual(1, source.count(anchor), 'H2_R13_REAL_RENDERER_ANCHOR')
        cases = [('ULREMOVE', '<button id="ulRemove" type="button">殘留底圖控制</button>',
                  'H2_R13_NO_ORPHANED_UNDERLAY_CONTROLS'),
                 ('UNKNOWN', '<button id="rdUnexpected" type="button">未登錄控制</button>',
                  'H2_R13_SOURCE_GROUP_EXACT_CONTROLS'),
                 ('DUPLICATE', '<button id="rdAdd" type="button">重複控制</button>',
                  'H2_R13_CONTROL_IDS_UNIQUE')]
        with tempfile.TemporaryDirectory(prefix='h2-r13-owner-') as folder:
            for name, extra, marker in cases:
                with self.subTest(case=name):
                    path = Path(folder) / ('app-'+name.lower()+'.js')
                    path.write_text(source.replace(anchor, anchor[:-10]+extra+'</details>'))
                    env = os.environ.copy()
                    env['GEOMETRY_H2_UNDERLAY_APP_SOURCE'] = str(path)
                    process = subprocess.run(
                        [sys.executable, str(Path(__file__).resolve()),
                         'H2R13UnderlayOwner.test_ordinary_and_shared_routes_keep_exact_independent_control_owners'],
                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(1, process.returncode,
                                     'H2_R13_GUARD_MUST_REJECT_'+name+': '+process.stdout+process.stderr)
                    self.assertIn(marker, process.stderr, 'H2_R13_GUARD_WRONG_FAILURE_'+name)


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
        all_underlay = common | {'ulRemove'}
        # This fixture has no selected R13 record: the ordinary room-height
        # editor still renders all of its controls, including hidden fields.
        expected_rc = [('select', 'rdKind'), ('button', 'rdAdd'), ('select', 'rdSelect'),
                       ('input', 'rdName'), ('button', 'rdConfirmDerived'),
                       ('button', 'rdAdopt'), ('button', 'rdDelete'), ('button', 'rdReload')]
        for stem in ('Bottom', 'Top', 'Height', 'WallThickness'):
            expected_rc.extend([('textarea', 'rd'+stem+'Raw'), ('select', 'rd'+stem+'Unit'),
                                ('button', 'rdConfirm'+stem)])
            if stem in ('Bottom', 'Top'):
                expected_rc.extend([('select', 'rd'+stem+'Basis'), ('input', 'rd'+stem+'Note')])
        persistent = {'ulFile', 'refImport', 'refChoosePage', 'refCalibrateStep',
                      'refDrawOutline', 'refGoPlace'}
        for row in rows:
            with self.subTest(shared=row['shared']):
                before, after = ParsedHTML(row['before']), ParsedHTML(row['after'])
                self.assertFalse(all_underlay & {node['attrs'].get('id') for node in after.controls()},
                                 'H2_R13_NO_ORPHANED_UNDERLAY_CONTROLS')
                owners = [node for node in before.nodes
                          if 'data-underlay-controls' in node['attrs']]
                self.assertEqual(1, len(owners), 'H2_R13_UNDERLAY_CONTROLS_HAVE_ONE_OWNER')
                owned = {node['attrs'].get('id') for node in before.controls()
                         if before.within(node, owners[0])}
                self.assertEqual(common | (set() if row['shared'] else {'ulRemove'}), owned,
                                 'H2_R13_ALL_AND_ONLY_UNDERLAY_ADJUSTMENT_CONTROLS')
                for parsed in (before, after):
                    ids = [node['attrs']['id'] for node in parsed.controls() if node['attrs'].get('id')]
                    self.assertEqual(len(ids), len(set(ids)), 'H2_R13_CONTROL_IDS_UNIQUE')
                    groups = [node for node in parsed.nodes if node['attrs'].get('id') == 'rdSourceGroup']
                    panels = [node for node in parsed.nodes if node['attrs'].get('id') == 'rdPanel']
                    self.assertEqual(1, len(groups), 'H2_R13_ONE_INDEPENDENT_SOURCE_GROUP')
                    self.assertEqual(1, len(panels), 'H2_R13_ONE_INDEPENDENT_EDITOR')
                    self.assertTrue(parsed.within(panels[0], groups[0]))
                    group_controls = [node for node in parsed.controls() if parsed.within(node, groups[0])]
                    self.assertEqual(sorted(expected_rc),
                                     sorted((node['tag'], node['attrs'].get('id', '')) for node in group_controls),
                                     'H2_R13_SOURCE_GROUP_EXACT_CONTROLS')
                    self.assertTrue(all(parsed.within(node, panels[0]) for node in group_controls),
                                    'H2_R13_KNOWN_CONTROLS_BELONG_TO_EDITOR')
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
