"""H3：真原生反射宿主的卡片、面內、3D 與料單逐值位置。

夾具只經既有 panel-fill 候選／確認與 line timber/place 建立。期望位置由
D2 框架及 references 的正式 D7 三軸獨立投影，不取前端 rect 當 oracle。
此檔實跑原生與 Node，不是 Chromium 收據。
"""
from copy import deepcopy
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for directory in (ROOT, ROOT / "tests", ROOT / "geometry-web", ROOT / "geometry-core"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from tests import test_panel_fill_host as hosts
from tests import test_panel_fill_layout as fills
from tests import binaries
from tests._bridge import BridgeSession
import space_modeling
from modeling import ModelError

NODE_VIEWS = r'''
const fs=require('node:fs'), vm=require('node:vm');
const root=process.argv[1], data=JSON.parse(fs.readFileSync(0,'utf8'));
const text=fs.readFileSync(root+'/geometry-web/app.js','utf8');
function fn(name){
  const start=text.indexOf('function '+name+'(');
  if(start<0)return '';
  const end=text.indexOf('\nfunction ',start+1);
  return text.slice(start,end<0?undefined:end);
}
const nodes=[], context={Number,Map,Set,Math,JSON,Array,
  oc:{sel:null,selection:[],skeleton:null,skeletonPick:null},fe:{zoom:1,sel:null,tool:'select'},
  el:(tag,attrs,parent)=>{const node={tag,attrs,parent};nodes.push(node);return node;}};
vm.createContext(context);
for(const name of ['emptyConfirmedSkeleton','buildConfirmedSkeleton','feTimberRect',
  'skeletonPickFor','drawConfirmedSkeleton','faceDerivedEdgeKey','faceDerivedHostVerified',
  'faceSkeletonSnapshot','drawFaceSkeleton']){
  const source=fn(name);if(source)vm.runInContext(source,context);
}
context.data=data;
const result=vm.runInContext(`(()=>{
  const skeleton=buildConfirmedSkeleton(data.surfaces,data.references.timbers);
  oc.skeleton=skeleton;
  const cards={};
  for(const [kind,id] of [['placement',10],['boundary',8]]){
    const key=kind+':'+id; drawConfirmedSkeleton({kind,id},null,1);
    cards[key]=skeleton.cards.get(key)||[];
  }
  const oldSurfaces=data.surfaces.map(s=>{const copy={...s};
    delete copy.readModel;delete copy.timbers;delete copy.measureEdges;return copy;});
  const legacy=buildConfirmedSkeleton(oldSurfaces,data.references.timbers);
  const face=typeof faceSkeletonSnapshot==='function'?faceSkeletonSnapshot(data.surfaces,8):null;
  const host=typeof faceSkeletonSnapshot==='function'?faceSkeletonSnapshot(data.surfaces,8,10):null;
  if(face){fe.skeleton=face;drawFaceSkeleton(null);}
  return {cards,face,host,legacy:Object.fromEntries(legacy.cards)};
})()`,context);
result.cardVisuals=nodes.filter(n=>n.attrs['data-skeleton-visual']!==undefined).map(n=>({
  id:n.attrs['data-skeleton-visual'],card:n.parent.attrs['data-skeleton-card'],
  rect:[n.attrs.x,n.attrs.y,n.attrs.x+n.attrs.width,n.attrs.y+n.attrs.height]}));
result.faceVisuals=nodes.filter(n=>n.attrs['data-face-skeleton-visual']!==undefined).map(n=>({
  id:n.attrs['data-face-skeleton-visual'],rect:[n.attrs.x,n.attrs.y,n.attrs.x+n.attrs.width,n.attrs.y+n.attrs.height]}));
const Schedule=require(root+'/geometry-web/timber-schedule.js');
result.schedule=Schedule.deriveSource(data.references,8);
async function locateNativeRows() {
  if(!data.projection)return [];
  const {createDOM}=require(root+'/tests/_model_update_dom.js'),{document,Element}=createDOM();
  const plain=value=>JSON.parse(JSON.stringify(value)),dataKey=name=>name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase());
  Element.prototype.getAttribute=function(name){
    if(name==='id')return this.id??null;
    if(name.startsWith('data-'))return this.dataset[dataKey(name)]===undefined?null:String(this.dataset[dataKey(name)]);
    return this.attributes[name]??null;
  };
  Element.prototype.hasAttribute=function(name){return this.getAttribute(name)!==null;};
  Element.prototype.matches=function(selector){
    if(selector.startsWith('#'))return this.id===selector.slice(1);
    const attrs=[...selector.matchAll(/\[([^=\]]+)(?:="([^\"]*)")?\]/g)];
    if(attrs.length)return attrs.every(([,key,value])=>this.hasAttribute(key)&&(value===undefined||this.getAttribute(key)===value));
    return this.tagName.toLowerCase()===selector;
  };
  Element.prototype.insertAdjacentHTML=function(position,html){
    if(position!=='beforeend')throw Error('H3_LOCATOR_UNEXPECTED_HTML_POSITION '+position);
    const container=document.createElement('div');container.innerHTML=html;this.append(...container.children);
  };
  const make=(tag,id)=>{const node=document.createElement(tag);node.id=id;document.body.append(node);return node;};
  for(const id of ['inspectorContent','inspectorEmpty'])make('div',id);
  const world=make('g','world'),cv=make('svg','cv');
  cv.getBoundingClientRect=()=>({left:0,top:0,right:800,bottom:600,width:800,height:600});
  const context={},frame={},history={frame,undo:[],redo:[],group:null},calls={reads:[],toasts:[],status:[],transforms:0};
  const state={layers:['face'],hidden:[],snapshot:null},env={
    document,console,Map,Set,Math,Number,Object,Array,JSON,structuredClone,innerWidth:1400,
    world,cv,view3:false,zoom:1,panX:0,panY:0,
    oc:{edit:{bid:8},focus:{t:'face',id:8,placementId:8},surfs:data.surfaces,navigationSequence:1,busy:false},
    fe:{timbers:[],timberReferenceData:data.references,scheduleView:null},
    connection:{phase:'ready',session:'h3-real-native'},TimberSchedule:Schedule,
    GeometryApplication:require(root+'/geometry-app/application.js'),
    ReferenceWorkspace:{context:()=>context,history,
      getProjectState:()=>({id:'h3-native-reflection',contextToken:'h3-reflection',revision:1}),
      getEvidenceState:()=>({nativeRevision:data.projection.revision}),
      escape:value=>String(value).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')},
    $:id=>document.getElementById(id),toast:message=>calls.toasts.push(String(message)),
    setStatus:message=>calls.status.push(message),applyTransform:()=>{calls.transforms++;},
    DraftGate:{ask:()=>true},addEventListener(){},
    async apiRequest(command){calls.reads.push(command);
      if(command==='references')return plain(data.references);
      if(command==='surfaces')return {ok:true,surfaces:plain(data.surfaces)};
      if(command==='objects')return plain(data.objects);
      throw Error('H3_LOCATOR_READ_ONLY_NATIVE_PORT '+command);
    },
    async setView3(value){env.view3=value;env.oc.focus=null;env.oc.edit=null;env.oc.navigationSequence++;},
    WorkspaceView:{state:()=>state,syncControls(){}},
    async render(current){
      if(current&&!current())return;
      state.snapshot=plain(data.projection);world.replaceChildren();let projection=null;
      for(const op of data.projection.ops){
        if(op.op==='begin'){projection=data.projection.layout.views.find(v=>v.viewId===op.viewId);continue;}
        if(op.op!=='poly'||op.owner?.kind!=='timber')continue;
        const node=document.createElement('polygon'),nativeView=projection;
        node.setAttribute('data-owner-kind',op.owner.kind);node.setAttribute('data-owner-id',op.owner.id);
        node.nativeProjection={viewId:nativeView.viewId,points:plain(op.p)};
        node.getBoundingClientRect=()=>{
          const xs=op.p.filter((_,i)=>i%2===0),ys=op.p.filter((_,i)=>i%2===1);
          const left=(Math.min(...xs)+nativeView.tx)*env.zoom+env.panX,top=(Math.min(...ys)+nativeView.ty)*env.zoom+env.panY;
          const width=(Math.max(...xs)-Math.min(...xs))*env.zoom,height=(Math.max(...ys)-Math.min(...ys))*env.zoom;
          return {left,top,right:left+width,bottom:top+height,width,height};
        };
        world.append(node);
      }
    }
  };
  env.window=env;vm.createContext(env);
  const declarations=()=>{const acorn={};vm.runInNewContext(process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'],{exports:acorn,module:{exports:acorn}});
    return acorn.parse(text,{ecmaVersion:'latest'}).body;};
  const declarationNodes=declarations();
  for(const name of ['feSurf','feSid','feTimberScheduleSnapshot','feScheduleModelGuard','feLocateScheduleTimber',
    'engineeringSourceSummary','timberInspectorHeadingHTML','feTbSelectedHTML']){
    const node=declarationNodes.find(n=>n.type==='FunctionDeclaration'&&n.id?.name===name);
    if(!node)throw Error('H3_LOCATOR_SHIPPING_FUNCTION_MISSING '+name);
    vm.runInContext(text.slice(node.start,node.end),env,{filename:root+'/geometry-web/app.js'});
  }
  for(const name of ['TB_ROLE_OPTS','timberRoleName','timberDirectionName']){
    const node=declarationNodes.find(n=>n.type==='VariableDeclaration'&&n.declarations.some(d=>d.id?.name===name));
    if(!node)throw Error('H3_LOCATOR_SHIPPING_DECLARATION_MISSING '+name);
    vm.runInContext(text.slice(node.start,node.end),env);
  }
  vm.runInContext(fs.readFileSync(root+'/geometry-web/workspace-properties.js','utf8'),env,{filename:root+'/geometry-web/workspace-properties.js'});
  const realSummary=env.feTbSelectedHTML;let presentation=null;
  env.feTbSelectedHTML=(bid,value)=>{presentation=plain(value);return realSummary(bid,value);};
  const located=[];
  for(const row of result.schedule.rows){
    env.oc.edit={bid:8};env.oc.focus={t:'face',id:8,placementId:8};env.view3=false;
    state.hidden=[{kind:'timber',id:row.id}];state.snapshot=null;presentation=null;
    const ok=await env.feLocateScheduleTimber(row.id,result.schedule),panel=document.getElementById('workspaceProperties');
    const nodes=world.querySelectorAll('[data-schedule-located="'+row.id+'"]');
    located.push({id:row.id,ok,target:plain(state.lastTarget||null),presentation,
      properties:panel?{dataset:plain(panel.dataset),text:panel.textContent,editDisabled:panel.querySelector('#workspacePropertiesEdit').disabled,
        inputs:panel.querySelectorAll('input').length,forms:panel.querySelectorAll('form').length}:null,
      projections:nodes.map(node=>node.nativeProjection),views:plain(state.views),hidden:plain(state.hidden),toasts:[...calls.toasts]});
  }
  return located;
}
if(data.model){
  const Viewer=require(root+'/geometry-web/model-viewer.js');
  const render=model=>Viewer.prepareObjects(Viewer.spacePreviewObjects(model,
    {space:false,walls:false,timbers:true})).objects.map(o=>({root:o.root,vertices:o.vertices}));
  result.model=render(data.model);
  const changed=JSON.parse(JSON.stringify(data.model));
  for(const object of changed.timbers.derived.objects)
    object.vertices_mm=object.vertices_mm.map(p=>[p[0]+97,p[1]-53,p[2]+29]);
  result.changedModel=render(changed);
}
locateNativeRows().then(rows=>{result.located=rows;console.log(JSON.stringify(result));}).catch(error=>{console.error(error);process.exitCode=1;});
'''

AXES = {"+X": [1, 0, 0], "-X": [-1, 0, 0], "+Y": [0, 1, 0],
        "-Y": [0, -1, 0], "+Z": [0, 0, 1], "-Z": [0, 0, -1]}
FRAMES = [
    {"origin": [17, -31, 2101], "U": "+X", "V": "+Y", "N": "+Z"},
    {"origin": [1703, -319, 2171], "U": "+Y", "V": "-X", "N": "+Z"},
    {"origin": [53, 107, -91], "U": "+Y", "V": "+Z", "N": "+X"},
]

def world_corners(geometry):
    """D7 三軸長方體的八頂點；與 producer 的 mesh 建構器無共用程式。"""
    sizes = [geometry["length"], geometry["A"], geometry["B"]]
    return sorted([geometry["origin"][axis] + sum(bit[k] * sizes[k] * geometry["axes"][k][axis]
                   for k in range(3)) for axis in range(3)]
                  for bit in itertools.product((0, 1), repeat=3))

def r29_surface_points(geometry, selected):
    """R29（公理層.md 2412/2413/2416）：同一請求的選定角材共用切分網格，回傳此箱表面格點。"""
    own = world_corners(geometry)
    lo = [min(p[a] for p in own) for a in range(3)]
    hi = [max(p[a] for p in own) for a in range(3)]
    axes = [sorted({p[a] for g in selected for p in world_corners(g) if lo[a] <= p[a] <= hi[a]} | {lo[a], hi[a]})
            for a in range(3)]
    return sorted([x, y, z] for x, y, z in itertools.product(*axes)
                  if x in (lo[0], hi[0]) or y in (lo[1], hi[1]) or z in (lo[2], hi[2]))

def projected_rect(points, origin, u, v):
    local = [[sum((p[i] - origin[i]) * axis[i] for i in range(3)) for axis in (u, v)] for p in points]
    return [min(p[0] for p in local), min(p[1] for p in local),
            max(p[0] for p in local), max(p[1] for p in local)]

class H3Reflection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        hosts.PanelFillHost.setUpClass()

    def fixture(self, side=-1, frame=None):
        case = hosts.PanelFillHost()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.host(side)
        frame = deepcopy(frame or FRAMES[0])
        value = case.read()["state"]["finishSurfaces"][0]
        definition = {key: value[key] for key in ("id", "name", "boundaryId", "structureSide", "obstacles")}
        case.apply([fills.put({**definition, "frame": frame})])
        origin = " ".join(map(str, frame["origin"]))
        reply = case.command(f"line placement 8 on boundary 8 origin {origin} u {frame['U'].lower()} v {frame['V'].lower()}")
        self.assertTrue(reply["ok"], ("H3_REFLECTION_NORMAL_SOURCE_PLACEMENT", reply))
        case.timbers()
        return case

    def data(self, command):
        surfaces, refs = command("surfaces"), command("references")
        self.assertTrue(surfaces["ok"] and refs["ok"], "H3_REFLECTION_NATIVE_READS")
        return {"surfaces": surfaces["surfaces"], "references": refs}

    def views(self, data):
        result = subprocess.run([os.environ.get("NODE", "node"), "-e", NODE_VIEWS, str(ROOT)],
                                input=json.dumps(data), capture_output=True, text=True, timeout=30)
        self.assertEqual(0, result.returncode, "H3_REFLECTION_SHIPPING_VIEW_EXECUTION: " + result.stderr)
        return json.loads(result.stdout)

    def navigation_data(self, command):
        objects, revision = command("objects"), command("engineering-read")
        self.assertTrue(objects["ok"] and revision["ok"], "H3_REFLECTION_LOCATOR_NATIVE_RECORDS")
        request = {"schema": "workspace-view/1", "expectedRevision": str(revision["revision"]),
                   "scope": {"kind": "project"}, "presentation": {"mode": "three", "focus": None},
                   "layers": ["timber"], "hidden": []}
        with tempfile.TemporaryDirectory(prefix="h3-reflection-locate-") as directory:
            path = Path(directory) / "view.json"
            path.write_text(json.dumps(request), encoding="utf-8")
            projection = command("view-read " + str(path))
        self.assertEqual("READY", projection.get("status"), "H3_REFLECTION_LOCATOR_NATIVE_VIEW_READY")
        return {"objects": objects, "projection": projection}

    def check_views(self, case, frame, side=-1, model=None):
        before = case.command("dump")["text"]
        data = self.data(case.command)
        if model is not None:
            data["model"] = model
        navigation = self.navigation_data(case.command)
        view = self.views({**data, **navigation})
        host, = [s for s in data["surfaces"] if s["id"] == 10]
        self.assertEqual(side, host["sourceVSign"], "H3_REFLECTION_FORMAL_SIDE")
        self.assertEqual(3, len(data["references"]["timbers"]), "H3_REFLECTION_THREE_NATIVE_MEMBERS")
        self.assertEqual("ready", (view["face"] or {}).get("status"), "H3_REFLECTION_FACE_SNAPSHOT_READY")
        self.assertEqual("ready", (view["host"] or {}).get("status"), "H3_REFLECTION_HOST_SNAPSHOT_READY")
        for t in data["references"]["timbers"]:
            identifier, geometry = t["id"], t["geometry"]
            points = world_corners(geometry)
            source_rect = projected_rect(points, frame["origin"], AXES[frame["U"]], AXES[frame["V"]])
            host_rect = projected_rect(points, host["origin"], host["u"], host["v"])
            for key, expected in (("boundary:8", source_rect), ("placement:10", host_rect)):
                actual, = [r for r in view["cards"][key] if r["id"] == identifier]
                self.assertEqual(expected, actual["rect"], "H3_REFLECTION_OBJECT_CARD_EXACT")
                legacy, = [r for r in view["legacy"][key] if r["id"] == identifier]
                self.assertEqual(expected, legacy["rect"], "H3_REFLECTION_LEGACY_SIDE_EXACT")
                visual, = [r for r in view["cardVisuals"] if r["id"] == identifier and r["card"] == key]
                self.assertEqual(expected, visual["rect"], "H3_REFLECTION_OBJECT_SVG_EXACT")
            member, = [r for r in view["face"]["members"] if r["id"] == identifier]
            self.assertEqual(source_rect, member["rect"], "H3_REFLECTION_FACE_PROJECTION_EXACT")
            visual, = [r for r in view["faceVisuals"] if r["id"] == identifier]
            self.assertEqual(source_rect, visual["rect"], "H3_REFLECTION_FACE_SVG_EXACT")
            host_member, = [r for r in view["host"]["members"] if r["id"] == identifier]
            self.assertEqual(host_rect, host_member["rect"], "H3_REFLECTION_HOST_PROJECTION_EXACT")
            row, = [r for r in view["schedule"]["rows"] if r["id"] == identifier]
            finish = [geometry["origin"][i] + geometry["axes"][0][i] * geometry["length"] for i in range(3)]
            self.assertEqual((geometry["origin"], finish), (row["origin"], row["finish"]), "H3_REFLECTION_SCHEDULE_WORLD_EXACT")
            self.assertEqual((geometry["length"], geometry["A"], geometry["B"]),
                             (member["length"], member["A"], member["B"]), "H3_REFLECTION_FACE_NATIVE_DIMENSIONS_EXACT")
            self.assertEqual((geometry["length"], geometry["A"], geometry["B"]),
                             (row["L"], row["A"], row["B"]), "H3_REFLECTION_SCHEDULE_NATIVE_DIMENSIONS_EXACT")
            located, = [r for r in view["located"] if r["id"] == identifier]
            actual_scope, = [s for s in data["references"]["scheduleScopes"]["scopes"] if s["surface"] == geometry["surface"]]
            target = {"root": {"kind": "timber", "id": identifier}, "placementId": geometry["surface"],
                      "boundaryId": actual_scope["boundaryId"], "memberFace": None}
            self.assertTrue(located["ok"], "H3_REFLECTION_SHIPPING_SCHEDULE_LOCATE: " + repr(located["toasts"]))
            self.assertEqual(target, located["target"], "H3_REFLECTION_LOCATOR_NATIVE_TYPED_HOST_ROOT")
            properties, presentation = located["properties"], located["presentation"]
            self.assertEqual({"readonly": "true", "propertiesKind": "timber", "propertiesId": str(identifier),
                              "placementId": str(geometry["surface"]), "boundaryId": "", "memberFace": ""},
                             properties["dataset"], "H3_REFLECTION_LOCATOR_READONLY_PROPERTIES_IDENTITY")
            self.assertEqual((True, 0, 0), (properties["editDisabled"], properties["inputs"], properties["forms"]),
                             "H3_REFLECTION_LOCATOR_NO_EDITABLE_CONTROLS")
            self.assertTrue(presentation["readonly"], "H3_REFLECTION_LOCATOR_SHIPPING_READONLY_PRESENTATION")
            self.assertEqual(geometry["surface"], presentation["surface"]["id"], "H3_REFLECTION_LOCATOR_ACTUAL_NATIVE_HOST")
            self.assertEqual(geometry, {key: presentation["timber"][key] for key in geometry},
                             "H3_REFLECTION_LOCATOR_WHOLE_NATIVE_GEOMETRY_EXACT")
            self.assertEqual(points, world_corners(presentation["timber"]), "H3_REFLECTION_LOCATOR_WORLD_POINTS_EXACT")
            self.assertIn(f"長度 {geometry['length']} mm", properties["text"], "H3_REFLECTION_LOCATOR_VISIBLE_NATIVE_LENGTH")
            self.assertIn("目前為唯讀屬性", properties["text"], "H3_REFLECTION_LOCATOR_VISIBLE_READONLY_LABEL")
            self.assertEqual([0, 1, 2], located["views"], "H3_REFLECTION_LOCATOR_ALL_NATIVE_VIEWS")
            self.assertNotIn(target["root"], located["hidden"], "H3_REFLECTION_LOCATOR_REVEALS_NATIVE_ROOT")
            frames = {f["viewId"]: f for f in navigation["projection"]["layout"]["views"]}
            self.assertEqual(set(frames), {p["viewId"] for p in located["projections"]},
                             "H3_REFLECTION_LOCATOR_HIGHLIGHTS_ALL_NATIVE_PROJECTIONS")
            for projection in located["projections"]:
                projection_frame = frames[projection["viewId"]]
                expected = projected_rect(points, [0, 0, 0], projection_frame["right"], projection_frame["down"])
                xs, ys = projection["points"][::2], projection["points"][1::2]
                self.assertEqual(expected, [min(xs), min(ys), max(xs), max(ys)],
                                 "H3_REFLECTION_LOCATOR_PAINTED_WORLD_PROJECTION_EXACT")
            if model is not None:
                mesh, = [r for r in view["model"] if r["root"] == {"kind": "timber", "id": identifier}]
                grid = r29_surface_points(geometry, [r["geometry"] for r in data["references"]["timbers"]])
                self.assertEqual(grid, sorted(mesh["vertices"]), "H3_REFLECTION_3D_WORLD_VERTICES_EXACT")
                moved, = [r for r in view["changedModel"] if r["root"] == mesh["root"]]
                self.assertEqual(sorted([[p[0]+97, p[1]-53, p[2]+29] for p in grid]), sorted(moved["vertices"]),
                                 "H3_REFLECTION_3D_FOLLOWS_NATIVE_REPLY")
        self.assertEqual(before, case.command("dump")["text"], "H3_REFLECTION_ALL_VIEWS_ZERO_WRITE")
        return data

    def test_H3_reflection_axes_and_two_sides_use_native_data(self):
        for side, frame in itertools.product((-1, 1), FRAMES):
            with self.subTest(side=side, frame=frame):
                self.check_views(self.fixture(side, frame), frame, side)

    def test_H3_reflection_model_and_native_reply_shift(self):
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=os.environ.get("GEOMETRY_MODEL_BASE"))
        if info.state != "fresh":
            raise RuntimeError("H3 reflection requires fresh official model-base: " + info.reason)
        for side, frame in itertools.product((-1, 1), FRAMES[:2]):
            with self.subTest(side=side, frame=frame):
                case = self.fixture(side, frame)
                request = {"mode": "plan", "base_scene": case.command("dump")["text"], "placement_id": 8,
                           "settings": {"bottom": 0, "height": 3000, "edges": [0, 1, 2, 3],
                                        "floor": "boundary", "ceiling": "boundary", "holes": "none", "wall_thickness": None},
                           "obstacles": [], "timbers": [{"kind": "timber", "id": i} for i in (1, 2, 3)]}
                try:
                    model = space_modeling.preview(request, base_executable=str(info.path))
                except ModelError as error:
                    if error.code != "CAPABILITY":
                        raise
                    self.fail("H3_REFLECTION_3D_DERIVED_HOST_SUPPORTED: " + str(error))
                self.check_views(case, frame, side, model)

    def test_H3_reflection_undo_redo_cold_reopen_and_workspace_clear(self):
        case = self.fixture(-1, FRAMES[0])
        before = self.check_views(case, FRAMES[0])
        text = case.command("dump")["text"]
        self.assertTrue(case.command("line undo")["ok"])
        undone = self.views(self.data(case.command))
        self.assertFalse(any(r["id"] == 3 for r in undone["face"]["members"]), "H3_REFLECTION_UNDO_NO_STALE_OVERLAY")
        self.assertTrue(case.command("line redo")["ok"])
        self.assertEqual(before, self.check_views(case, FRAMES[0]), "H3_REFLECTION_REDO_EXACT")
        saved = case.directory / "reflection.scene"
        saved.write_bytes(text.encode("utf-8"))
        with BridgeSession(case.binary, cwd=case.directory) as cold:
            self.assertTrue(cold.command("loadfile " + str(saved))["ok"])
            # Reload reconstructs the native container. Match every complete
            # row by typed identity; do not equate container order to geometry.
            def keyed(value):
                value = deepcopy(value)
                rows = value["surfaces"]
                value["surfaces"] = {("derived-host" if row.get("derived") else "placement", row["id"]): row
                                     for row in rows}
                self.assertEqual(len(rows), len(value["surfaces"]), "H3_REFLECTION_COLD_UNIQUE_TYPED_IDS")
                return value
            self.assertEqual(keyed(before), keyed(self.data(cold.command)), "H3_REFLECTION_COLD_NATIVE_EXACT")
            self.assertEqual(text, cold.command("dump")["text"], "H3_REFLECTION_COLD_NO_REWRITE")
        empty = {"surfaces": [], "references": {**before["references"], "timbers": [],
                 "scheduleScopes": {"schema": "native-timber-scopes/1", "ok": True,
                                    "scopes": [{"surface": 8, "boundaryId": 8, "hosts": [{"surface": 8}]}]}}}
        changed = self.views(empty)
        self.assertEqual([], changed["face"]["members"], "H3_REFLECTION_WORKSPACE_SWITCH_CLEARS")
        self.assertEqual([], changed["cardVisuals"], "H3_REFLECTION_OBJECT_SWITCH_CLEARS")

if __name__ == "__main__":
    unittest.main()
