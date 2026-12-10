"""T6 只讀診斷：不經 UI，重現 R03 確認後「派生宿主」上各畫面取不到的錯誤值，並指出取值的程式位置。

用法：
  python3 -I diag_derived_host.py --bridge <bridge 執行檔> --repo <repo 根目錄> <scene> [<scene> ...]
          [--ui-result walk_repro.result.json --ui-scene <該次匯出的 scene>] [--t6-cases]

做法（只讀）：
  - 每個場景各起一支新的 bridge 子行程（私有記憶體世界），`loadfile` 載入，接著只送唯讀查詢
    `dump`、`objects`、`surfaces`、`references`、`panel-fill-read`，最後再 `dump`；前後 dump 必須逐字相同。
    不改原始輸入；每次載入只寫一份私有暫存快照，bridge 結束後刪除。
    不送 `line …`、`undo`、`redo` 或任何變更命令。
  - 前端取值用與 app.js／parameters.js 相同的運算式在 Python 重算（每項列出來源行，行號由下方程式片段在
    目前 repo 原始碼裡搜尋得出；找不到就標 MISSING，不猜）。
  - 有 --ui-result 時，先核新版收據格式、案例、路徑及實際載入 bytes，再比已宣告的 UI 子項。
    舊 T6 收據缺少新版身分欄位，不會事後補認證；UI 網格仍明列未確認。
結束碼：0＝原生診斷及已宣告 UI 子項通過（不是完整 UI 核對）；1＝否則。
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

# 片段：(代號, 相對路徑, 原文片段)。行號在執行時搜尋。
SNIPPETS = [
    ('core.rect', 'current_geometry.c', ' *   rect：boundary_id == 0 時的矩形有效範圍。'),
    ('core.struct', 'current_geometry.c', '    uint32_t derived_fill_id;'),
    ('dp.write', 'geometry-core/derived_placements.inc', 'PlacementSurface p={0};p.id=value->id;p.derived_fill_id=value->derived_fill_id;'),
    ('bridge.objects.placement', 'geometry-web/web_bridge.c', '    /* 自帶矩形（無邊界面）的承載面也是一張面卡。 */'),
    ('bridge.objects.rect', 'geometry-web/web_bridge.c', '               (long long)p->rect.min_u, (long long)p->rect.min_v,'),
    ('bridge.surfaces', 'geometry-web/web_bridge.c', '               (unsigned)p->id, (unsigned)p->boundary_id,'),
    ('bridge.parameterUses', 'geometry-web/web_bridge.c', 'fputs("],\\"parameterUses\\":",stdout);json_parameter_uses(&g_world);'),
    ('bridge.json_parameter_uses', 'geometry-web/parameter_bridge.inc', 'static void json_parameter_uses(const World *w)'),
    ('core.parameter_uses.panel_fill', 'geometry-core/parameters.inc', 'parameter_native_use(u,"panel-fill %u %s",fill->id,names[k]);'),
    ('app.renderObjects.parameterUses', 'geometry-web/app.js', '  oc.parameterUses = r.parameterUses || [];'),
    ('app.faceCard', 'geometry-web/app.js', 'function faceCard(f) {'),
    ('app.faceCard.sub', 'geometry-web/app.js', '  sub.textContent = f.kind === "placement" ? "自帶矩形 · 無邊界"'),
    ('app.faceCard.bw', 'geometry-web/app.js', '  const bw = Math.max(1, f.bbox[2] - f.bbox[0]), bh = Math.max(1, f.bbox[3] - f.bbox[1]);'),
    ('app.faceCard.footer', 'geometry-web/app.js', '  ft.textContent = `${bw}×${bh} mm · ${nv} 頂點`;'),
    ('app.inspector.bbox', 'geometry-web/app.js', '    (o.bbox ? `<div class="kv"><span>外框尺寸</span><b>${o.bbox[2] - o.bbox[0]} × ${o.bbox[3] - o.bbox[1]} mm</b></div>` : "") +'),
    ('app.inspector.enter', 'geometry-web/app.js', '  if (sel.kind === "placement") { be.disabled = true; be.title = "placement 面沒有邊界可編輯"; }'),
    ('app.feSurf', 'geometry-web/app.js', "    || oc.surfs.find(s=>s.boundary===bid) || null;"),
    ('app.feLoadGuides.timbers', 'geometry-web/app.js', '  const timbers = r.timbers.filter(t => t.geometry.surface === sid).map(t => ({'),
    ('app.feLoadGuides.grids', 'geometry-web/app.js', '  const grids = (r.grids || []).filter(g => g.surface === sid);'),
    ('app.threeView.desc', 'geometry-web/app.js', "      desc:target ? `${({boundary:'面',placement:'自帶矩形面',guide:'參考線',timber:'角材',column:'柱',beam:'樑'})[target.root.kind]} ${target.root.id}` : '',hover:r.hoverOps};"),
    ('params.usage', 'geometry-web/parameters.js', '  function usage(id) {'),
    ('params.usage.uses', 'geometry-web/parameters.js', '    for(const use of oc.parameterUses||[])if(use.parameterId===id)uses.push(use);'),
    ('params.card', 'geometry-web/parameters.js', "個欄位 · ${usage(o.id).length} 處使用`;"),
    ('app.objectRow.parameter', 'geometry-web/app.js', '處使用`});}'),
]
# 物件畫布三個繪製函式（整段搜尋是否引用 timber）
CANVAS_FUNCS = ['function faceCard(f) {', 'async function renderObjects(', 'function drawObjects(']


def read_text(repo, rel):
    with open(os.path.join(repo, rel), 'rb') as f:
        return f.read().replace(b'\r\n', b'\n').decode('utf-8')


def locate(repo):
    out, cache = {}, {}
    for key, rel, needle in SNIPPETS:
        text = cache.setdefault(rel, read_text(repo, rel))
        hits = [i + 1 for i, line in enumerate(text.split('\n')) if needle in line]
        out[key] = f'{rel}:{hits[0]}' if len(hits) == 1 else (f'MISSING {rel}' if not hits else f'AMBIGUOUS {rel}:{hits}')
    app = cache.setdefault('geometry-web/app.js', read_text(repo, 'geometry-web/app.js'))
    canvas = {}
    for head in CANVAS_FUNCS:
        i = app.find(head)
        if i < 0:
            canvas[head] = 'MISSING'
            continue
        j = app.find('\n}\n', i)
        body = app[i:j]
        canvas[head] = {'lines': f'geometry-web/app.js:{app[:i].count(chr(10)) + 1}-{app[:j].count(chr(10)) + 1}',
                        'mentionsTimber': 'timber' in body}
    return out, canvas


class Bridge:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding='utf-8')

    def send(self, cmd):
        self.p.stdin.write(cmd + '\n')
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            raise RuntimeError('bridge closed on ' + cmd.split(' ')[0])
        return json.loads(line)

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


def bbox_of(points):
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return [min(us), min(vs), max(us), max(vs)]


def diagnose(exe, scene):
    # Capture once. Hashing the caller path and later loading it would leave a
    # race in which bridge consumes different bytes with the same UI summary.
    with open(scene, 'rb') as f:
        scene_bytes = f.read()
    input_record = {'file': os.path.realpath(scene), 'bytes': len(scene_bytes),
                    'sha256': hashlib.sha256(scene_bytes).hexdigest()}
    with tempfile.TemporaryDirectory(prefix='geometry-t6-input-') as private:
        snapshot = os.path.join(private, 'input.scene')
        with open(snapshot, 'wb') as f:
            f.write(scene_bytes)
        b = Bridge(exe)
        try:
            loaded = b.send('loadfile ' + snapshot)
            if not loaded.get('ok'):
                return {'scene': scene, 'input': input_record, 'loaded': loaded}
            d0 = b.send('dump')['text']
            objects = b.send('objects')
            surfaces = b.send('surfaces')
            refs = b.send('references')
            pf = b.send('panel-fill-read')
            d1 = b.send('dump')['text']
        finally:
            b.close()
    state = pf.get('state') or {}
    hosts = {h['id']: h for h in state.get('derivedPlacements') or []}
    fills = state.get('panelFills') or []
    rep = {'scene': scene, 'input': input_record, 'loaded': True, 'readOnly': d0 == d1,
           'dumpLines': len([l for l in d0.split('\n') if l])}

    # 原生事實（取值來源）
    rep['native'] = {
        'objects.faces': [{k: f.get(k) for k in ('kind', 'id', 'bbox')} for f in objects['faces']],
        'surfaces': [{'id': s['id'], 'boundary': s['boundary']} for s in surfaces['surfaces']],
        'references.timbersBySurface': _count(t['geometry']['surface'] for t in refs.get('timbers') or []),
        'references.gridsBySurface': _count(g['surface'] for g in refs.get('grids') or []),
        'objects.timbersBySurface': _count(t['surface'] for t in objects.get('timbers') or []),
        'objects.parameterUses': objects.get('parameterUses'),
        'panel-fill-read.derivedPlacements': [{'id': h['id'], 'definition': h['definition'],
                                               'componentBboxes': [bbox_of(c['outline']) for c in h['derived']['components']]}
                                              for h in hosts.values()],
        'panel-fill-read.panelFillRefs': [{'id': f['definition']['id'],
                                           **{k: f['definition'][k] for k in ('gap', 'stagger', 'threshold') if isinstance(f['definition'].get(k), dict)}}
                                          for f in fills],
    }

    # 前端同式重算
    faces = objects['faces']
    sym = {}
    for f in faces:
        if f['kind'] != 'placement':
            continue
        bw0, bh0 = f['bbox'][2] - f['bbox'][0], f['bbox'][3] - f['bbox'][1]
        truth = hosts.get(f['id'])
        sym[f'S1 宿主卡尺寸（placement {f["id"]}）'] = {
            'ui': f'{max(1, bw0)}×{max(1, bh0)} mm', 'subtitle': '自帶矩形 · 無邊界',
            'objects.bbox': f['bbox'],
            'derivedHost': truth is not None,
            'truthComponentBbox': [bbox_of(c['outline']) for c in truth['derived']['components']] if truth else None}
        sym[f'S2 檢查器外框尺寸（placement {f["id"]}）'] = {'ui': f'{bw0} × {bh0} mm', 'objects.bbox': f['bbox']}
        sym[f'S6 進入面內工作區（placement {f["id"]}）'] = {'ui': 'disabled（kind === "placement" 一律停用）'}
    for f in faces:
        if f['kind'] != 'boundary':
            continue
        bid = f['id']
        sid = next((s['id'] for s in surfaces['surfaces'] if s['boundary'] == bid), None)
        tcount = sum(1 for t in refs.get('timbers') or [] if t['geometry']['surface'] == sid)
        gcount = sum(1 for g in refs.get('grids') or [] if g['surface'] == sid)
        sym[f'S3 面 {bid} 面內角材／網格'] = {
            'feSid': sid, 'uiTimbers': tcount, 'uiGrids': gcount,
            'timbersElsewhere': {k: v for k, v in rep['native']['references.timbersBySurface'].items() if k != sid},
            'gridsElsewhere': {k: v for k, v in rep['native']['references.gridsBySurface'].items() if k != sid}}
    for c in objects.get('parameters') or []:
        pid = c['id']
        uses_ui = [u for u in objects.get('parameterUses') or [] if u.get('parameterId') == pid]
        grid_sys = [g for g in objects.get('gridSystems') or [] for a in ('u', 'v')
                    for r in ((g.get(a + 'Definition') or {}).get('parameterRefs') or {}).values() if r.get('parameterId') == pid]
        card_refs = sum(1 for c2 in objects.get('parameters') or [] for fl in c2['card']['fields'] if _refs_param(fl.get('expression'), pid))
        truth = [(f['definition']['id'], k) for f in fills for k in ('gap', 'stagger', 'threshold')
                 if isinstance(f['definition'].get(k), dict) and f['definition'][k].get('parameterId') == pid]
        truth += [('host', h['id']) for h in hosts.values() if isinstance(h['definition'].get('h'), dict) and h['definition']['h'].get('parameterId') == pid]
        sym[f'S5 參數卡 {pid}「N 處使用」'] = {'ui': len(uses_ui) + len(grid_sys) + card_refs,
                                          'panelFillOrHostRefs': truth}
    sym['S4 物件畫布角材'] = {'ui': 0, 'note': '物件畫布只畫卡片；見 canvasFunctions（三個繪製函式都沒有引用 timber）',
                         'objects.timbersBySurface': rep['native']['objects.timbersBySurface']}
    sym['S7 三視圖選取說明'] = {'ui': '角材 <id>（app.threeView.desc 只用 owner 種類與 id）'}
    rep['symptoms'] = sym
    return rep


def _count(it):
    out = {}
    for k in it:
        out[k] = out.get(k, 0) + 1
    return out


def _refs_param(ast, pid):
    if not isinstance(ast, dict):
        return False
    if ast.get('op') == 'ref' and ast.get('parameterId') == pid:
        return True
    return _refs_param(ast.get('left'), pid) or _refs_param(ast.get('right'), pid)


def compare_ui(rep, ui):
    """與真 Chromium 讀到的畫面值逐項比對（只比本腳本重算得出的項目）。"""
    v, s = ui['view'], ui['sources']
    sym = rep['symptoms']
    host_card = next((c['text'] for c in v['cards'] if c['kind'] == 'placement'), '')
    param_row = next((r['text'] for r in v['rows'] if r['kind'] == 'parameter'), '')
    s1 = next(x for k, x in sym.items() if k.startswith('S1'))
    s2 = next(x for k, x in sym.items() if k.startswith('S2'))
    s3 = next(x for k, x in sym.items() if k.startswith('S3 面 1 '))
    s5 = next(x for k, x in sym.items() if k.startswith('S5'))
    return {
        'S1 卡片文字含重算值': [s1['ui'] in host_card, s1['ui'], host_card],
        'S1 卡片副標': [s1['subtitle'] in host_card, s1['subtitle']],
        'S2 檢查器文字含重算值': [('外框尺寸\n' + s2['ui']) in (v.get('hostInspector') or ''), s2['ui']],
        'S3 面 1 feSid 與 UI 相同': [s3['feSid'] == v.get('face1Sid'), s3['feSid'], v.get('face1Sid')],
        'S3 面 1 角材數與 UI 相同': [s3['uiTimbers'] == v.get('face1FeTimbers') and '尚無角材' in (v.get('face1Layers') or ''), s3['uiTimbers'], v.get('face1FeTimbers')],
        'S4 物件畫布角材元素': [v.get('objectCanvasTimberElements') == 0, v.get('objectCanvasTimberElements')],
        'S5 參數列文字': [f'{s5["ui"]} 處使用' in param_row and s5['ui'] == len(s['frontend']['parameterUsage1'] or []), s5['ui'], param_row],
        'S6 進入鈕停用': [bool(v.get('hostEnter', {}).get('disabled')), v.get('hostEnter')],
        'S7 三視圖說明': [v.get('threeViewPickInfo') == '角材 3', v.get('threeViewPickInfo')],
    }


def t6_cases_match(reports):
    """依序核對完整、刪行與一般宿主三組夾具；不是拿其中一組的輸出當另兩組的期望值。"""
    if len(reports) != 3:
        return False
    for rep, derived, n in zip(reports, (True, True, False), (53, 1, 5)):
        native = rep.get('native', {})
        surfaces = {(s['id'], s['boundary']) for s in native.get('surfaces', [])}
        hosts = [s['id'] for s in native.get('panel-fill-read.derivedPlacements', [])]
        timbers = {2 if derived else 1: n}
        if (surfaces != ({(1, 1), (2, 0)} if derived else {(1, 1)})
                or hosts != ([2] if derived else [])
                or native.get('references.timbersBySurface') != timbers
                or native.get('objects.timbersBySurface') != timbers
                or native.get('references.gridsBySurface') != ({2: 1} if derived else {})):
            return False
    return True


def full_ui_case_matches(rep):
    """The walk's full fixture is not the one-member minimal or control case."""
    native = rep.get('native', {})
    surfaces = {(s['id'], s['boundary']) for s in native.get('surfaces', [])}
    hosts = [s['id'] for s in native.get('panel-fill-read.derivedPlacements', [])]
    return (surfaces == {(1, 1), (2, 0)} and hosts == [2]
            and native.get('references.timbersBySurface') == {2: 53}
            and native.get('objects.timbersBySurface') == {2: 53}
            and native.get('references.gridsBySurface') == {2: 1})


def validate_ui_receipt(ui, receipt_path, selected_scene, scenes):
    """Fail closed on identity or required observation fields; never infer them."""
    errors = []
    def reject(code, detail):
        errors.append({'code': code, 'detail': detail})
    if not isinstance(ui, dict):
        reject('T6_UI_RECEIPT_SCHEMA', 'receipt must be an object')
        return errors
    if ui.get('schema') != 'geometry-derived-host-ui/1':
        reject('T6_UI_RECEIPT_SCHEMA', 'requires geometry-derived-host-ui/1; legacy receipts are not recertified')
    if ui.get('case') != 'r03-fixed-full':
        reject('T6_UI_RECEIPT_CASE', 'requires the full r03-fixed case, not the minimal or control case')
    if ui.get('exportSceneFile') != 'r03-fixed.export.scene':
        reject('T6_UI_RECEIPT_PATH', 'requires the walk export filename relative to this receipt')
    else:
        expected = os.path.realpath(os.path.join(os.path.dirname(receipt_path), ui['exportSceneFile']))
        if os.path.realpath(selected_scene) != expected:
            reject('T6_UI_SCENE_PATH', 'selected scene is not the export next to this receipt')
    selected = [s for s in scenes if os.path.realpath(s) == os.path.realpath(selected_scene)]
    if len(selected) != 1:
        reject('T6_UI_SCENE_UNIQUE', 'the selected export must occur exactly once in the diagnostic inputs')
    digest = ui.get('exportSceneSha256')
    size = ui.get('exportSceneBytes')
    if not isinstance(digest, str) or re.fullmatch(r'[0-9a-f]{64}', digest) is None \
            or type(size) is not int or size < 0:
        reject('T6_UI_RECEIPT_DIGEST', 'requires a lowercase SHA-256 and a nonnegative integer byte count')
    view = ui.get('view')
    view_ok = isinstance(view, dict)
    if view_ok:
        for key, kind in (('cards', 'placement'), ('rows', 'parameter')):
            records = view.get(key)
            valid = isinstance(records, list) and all(
                isinstance(r, dict) and isinstance(r.get('kind'), str) and isinstance(r.get('text'), str)
                for r in records)
            view_ok = view_ok and valid and sum(r['kind'] == kind for r in records) == 1
        for key in ('hostInspector', 'face1Layers', 'threeViewPickInfo'):
            view_ok = view_ok and isinstance(view.get(key), str)
        for key in ('face1Sid', 'face1FeTimbers', 'objectCanvasTimberElements'):
            value = view.get(key)
            view_ok = view_ok and type(value) is int and value >= (1 if key == 'face1Sid' else 0)
        view_ok = view_ok and isinstance(view.get('hostEnter'), dict) \
            and type(view['hostEnter'].get('disabled')) is bool
    if not view_ok:
        reject('T6_UI_VIEW_SCHEMA', 'required declared UI observations are missing, ambiguous or mistyped')
    sources = ui.get('sources')
    frontend = sources.get('frontend') if isinstance(sources, dict) else None
    if not isinstance(frontend, dict) or not isinstance(frontend.get('parameterUsage1'), list):
        reject('T6_UI_SOURCES_SCHEMA', 'requires the observed frontend parameterUsage1 list')
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bridge', required=True)
    ap.add_argument('--repo', required=True)
    ap.add_argument('--t6-cases', action='store_true', help='依序傳入完整匯出、最小場景、一般宿主，核對宿主與角材／網格數')
    ap.add_argument('--ui-result')
    ap.add_argument('--ui-scene', help='與 --ui-result 同一次走查匯出的場景（只比對這一份）')
    ap.add_argument('scenes', nargs='+')
    a = ap.parse_args()
    ui_requested = bool(a.ui_result or a.ui_scene)
    out = {'sourceLocations': {}, 'canvasFunctions': {}, 'scenes': [], 'errors': [],
           'okScope': 'native-diagnostics-and-declared-ui-subchecks' if ui_requested else 'native-diagnostics'}
    if ui_requested:
        out.update({'uiComparison': {}, 'uiComplete': False, 'uiUnverified': [{
            'code': 'T6_UI_GRID_NOT_OBSERVED', 'state': 'unverified',
            'detail': 'S3 UI grid count is not an observed field in this comparison; native grid counts do not certify it.'}]})
        if not a.ui_result or not a.ui_scene:
            out['errors'].append({'code': 'T6_UI_ARGUMENT_PAIR', 'detail': '--ui-result and --ui-scene must be supplied together'})
        else:
            try:
                with open(a.ui_result, encoding='utf-8') as f:
                    ui = json.load(f)
                out['errors'].extend(validate_ui_receipt(ui, a.ui_result, a.ui_scene, a.scenes))
            except (OSError, ValueError) as exc:
                out['errors'].append({'code': 'T6_UI_RECEIPT_READ', 'detail': str(exc)})
        if out['errors']:
            out['ok'] = False
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 1
    where, canvas = locate(a.repo)
    out.update({'sourceLocations': where, 'canvasFunctions': canvas})
    ok = all(not v.startswith(('MISSING', 'AMBIGUOUS')) for v in where.values()) and \
        all(isinstance(c, dict) and not c['mentionsTimber'] for c in canvas.values())
    for scene in a.scenes:
        rep = diagnose(a.bridge, scene)
        ok = ok and rep.get('loaded') is True and rep.get('readOnly') is True
        out['scenes'].append(rep)
    if a.t6_cases:
        out['t6CasesMatch'] = t6_cases_match(out['scenes'])
        ok = ok and out['t6CasesMatch']
    if a.ui_result:
        rep = next(r for r in out['scenes'] if os.path.realpath(r['scene']) == os.path.realpath(a.ui_scene))
        actual = rep['input']
        if actual['bytes'] != ui['exportSceneBytes']:
            out['errors'].append({'code': 'T6_UI_SCENE_BYTES', 'detail': 'loaded snapshot byte count differs from the UI export'})
        if actual['sha256'] != ui['exportSceneSha256']:
            out['errors'].append({'code': 'T6_UI_SCENE_SHA256', 'detail': 'loaded snapshot SHA-256 differs from the UI export'})
        if not full_ui_case_matches(rep):
            out['errors'].append({'code': 'T6_UI_CASE_INPUT', 'detail': 'native input is not the declared full 53-member fixture'})
        if rep.get('loaded') is True and not out['errors']:
            cmp_ = compare_ui(rep, ui)
            out['uiComparison'][rep['scene']] = cmp_
            ok = ok and all(v[0] for v in cmp_.values())
        else:
            ok = False
        ok = ok and not out['errors']
    out['ok'] = ok
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
