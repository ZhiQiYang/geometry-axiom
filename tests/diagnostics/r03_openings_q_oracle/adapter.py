#!/usr/bin/env python3
"""Test-only Q projection of the byte-pinned Z2 composition oracle.

The original G witnesses remain immutable. Acceptance uses one Z2 pipeline with
explicit FT02=none / R-butt=false; no product implementation is imported. The
native protocol's kind/rectangle order is an explicit, bijective permutation of
oracle IDs. Product rows are never sorted to make a comparison pass.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from fractions import Fraction
import re
import sys
import types

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCE = 'geometry-core/framing-template/oracle/framing_oracle.py'
PINS = {
    'obstacle_oracle.py': '40458176160c02a1c119bf791f1466512e9ba096965f79292cabb14c35c73f55',
    'obstacle_check.py': 'e5a906eb986cab31485287235b838c51c829f3a1d976b4c5fcc02f9ec170ef26',
    'fixtures.py': '7f3b3ace0dfbc9dcc8e0a009c3519bf264df2dad2af63c70b1fe877695c2eb07',
}
REFERENCE_PIN = '7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359'
COMPOSITION_PINS = {
    '__init__.py': '44f2425dc3a741e7fe4c5d8f35454e00ce80d6e1b51c240614dfaa20808a5e5c',
    # #533 adds only the /2 beam dispatch; Q still supplies /1 cases.
    # The old /1 evaluator body and the other six source pins are unchanged.
    'api.py': 'a7d2c0e1f61476089876346bd2185e238e61ee8ab3d376d6c30a1e71bf72665d',
    'contract.py': 'b419fcf4ccc5895f9be013e7e42abca20bdc10dfc7f5c2d8ff64f027bd98e111',
    'generator.py': '0dae38aae1871d0741e3d7611958a73df029b7c96b32696af5e32a6a4bb24e4f',
    'geometry_helpers.py': 'b2c4abe5033c2236c121a793ee59b7b9dff65f7fc75cc9fd64a18d4892d2cde2',
    'checker.py': 'b2471fde0ef1a020893c40aae0d5f5f242017f7803b013e98bba3d37b8caf465',
    'checker_geometry.py': 'c158c4fe3c4c500716c42e4d58a07d3736e769486c2c6966e0b25f5e69102f59',
}
Q_POLICY = '48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225'
V2_POLICY = '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58'
_PACKAGES = {}
_RESULTS = {}


def verify_sources(repo=ROOT):
    hashes = {}
    for name, digest in PINS.items():
        data = (HERE/name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        assert actual == digest, 'R03Q_G_SOURCE_BYTES_CHANGED: '+name
        hashes[name] = actual
    data = (Path(repo)/REFERENCE).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    assert actual == REFERENCE_PIN, 'R03Q_G_REFERENCE_BYTES_CHANGED'
    hashes[REFERENCE] = actual
    for name, digest in COMPOSITION_PINS.items():
        data = (Path(repo)/'tests/r03_composition'/name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        assert actual == digest, 'R03Q_Z2_SOURCE_BYTES_CHANGED: '+name
        hashes['tests/r03_composition/'+name] = actual
    return hashes


def _load(name):
    path = HERE/name
    spec = importlib.util.spec_from_file_location('r03q_'+path.stem, path)
    module = importlib.util.module_from_spec(spec)
    # Execute the same bytes that were hashed, rather than a pyc cache.
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINS[name], 'R03Q_G_SOURCE_BYTES_CHANGED: '+name
    exec(compile(data, str(path), 'exec'), module.__dict__)
    return module


def fixtures():
    """Q's rectangle/no-column/no-beam acceptance and 1-mm refusal inputs."""
    verify_sources()
    module = _load('fixtures.py')
    originals = module.cases()
    names = ('rectangle', 'light_clear', 'large_frame', 'equipment_frame',
             'equipment_missing_suspension', 'light_hits_main',
             'light_crosses_board_joint', 'large_cuts_main')
    cases = {name: deepcopy(originals[name]) for name in names}
    probes = {
        'light_wood_touch': ('light_recessed', [930,500,940,580]),
        'light_wood_intrudes_1mm': ('light_recessed', [929,500,939,580]),
        'light_hits_secondary': ('light_recessed', [200,717,280,744]),
        'large_trimmer_touch': ('large_opening', [850,500,876,900]),
        'large_trimmer_intrudes_main_1mm': ('large_opening', [850,500,877,900]),
        'large_height27': ('large_opening', [200,500,500,527]),
        'large_height26': ('large_opening', [200,500,500,526]),
        'large_no_primary_bay': ('large_opening', [10,500,500,900]),
        'large_frame_crosses_outer': ('large_opening', [200,10,500,900]),
        'large_gap340': ('large_opening', [200,377,500,777]),
        'large_gap341': ('large_opening', [200,376,500,776]),
        'light_touches_outer': ('light_recessed', [0,500,80,580]),
    }
    for name, (subtype, rect) in probes.items():
        case = module.rectangle()
        case['obstacles'] = [module.hole(subtype,rect)]
        cases[name] = case
    return cases


def _composition(repo=ROOT):
    """Execute precisely the checked bytes, never an unverified pyc cache."""
    verify_sources(repo)
    root = Path(repo).resolve()
    if root not in _PACKAGES:
        name = '_r03q_z2_'+hashlib.sha256(str(root).encode()).hexdigest()[:12]
        directory = root/'tests/r03_composition'
        package = types.ModuleType(name)
        package.__path__ = [str(directory)]
        package.__package__ = name
        package.__file__ = str(directory/'__init__.py')
        sys.modules[name] = package
        exec(compile((directory/'__init__.py').read_bytes(), package.__file__, 'exec'), package.__dict__)
        for stem in ('contract','checker_geometry','geometry_helpers','generator','checker','api'):
            module = types.ModuleType(name+'.'+stem)
            module.__package__ = name
            module.__file__ = str(directory/(stem+'.py'))
            sys.modules[module.__name__] = module
            setattr(package, stem, module)
            data = Path(module.__file__).read_bytes()
            assert hashlib.sha256(data).hexdigest() == COMPOSITION_PINS[stem+'.py']
            exec(compile(data,module.__file__,'exec'),module.__dict__)
        _PACKAGES[root] = package
    return _PACKAGES[root]


def composition_input(case):
    """Explicit Q policy; G's historical default retreat/R-butt is not reused."""
    p = case['params']
    x = p['X']
    assert isinstance(x, (int, Fraction, dict)) and not isinstance(x,bool), 'R03Q_EXACT_THRESHOLD'
    if isinstance(x,dict):
        assert set(x) == {'num','den'}
        assert all(type(x[k]) is int for k in x)
        x = Fraction(x['num'],x['den'])
    else:
        x = Fraction(x)
    a = 0 if case['layout']['A']=='x' else 1
    starts = [None,None]
    starts[a], starts[1-a] = case['layout']['a_start'], case['layout']['b_start']
    return dict(schema='r03-composition/1',room={'outer':deepcopy(case['outer'])},
                obstacles=deepcopy(case['obstacles']),ceiling_z=case['ceiling_z'],
                parameters={k:p[k] for k in ('P','L','gap','w','h','t','M','min_piece')},
                threshold={'num':x.numerator,'den':x.denominator},
                layout={'corner':'-'.join(starts),'lengthAlong':'uv'[1-a]},
                policies={'seam_retreat':'none','r_butt':False,'mark_mode':'fixed_jig','opening_rule':'g_research'},
                limits={'members':512,'panels':4225,'seams_per_axis':64})


def expected(case, repo=ROOT):
    package = _composition(repo)
    value = composition_input(case)
    key = (str(Path(repo).resolve()),json.dumps(value,sort_keys=True,separators=(',',':')))
    if key not in _RESULTS:
        _RESULTS[key] = package.api.evaluate(value)
    return deepcopy(_RESULTS[key])


def _oracle_kind(member):
    if member.get('opening_trim'):
        return 'opening:residual'
    if member['kind'] == 'opening_header':
        return 'opening:header'
    if member['kind'] == 'opening_trimmer':
        return 'opening:trimmer'
    if member['kind'] == 'secondary':
        return 'secondary:'+member['mark_role']
    return member['kind']


def _native_axis(geometry):
    direction = geometry['dir']
    assert direction in ('+u','-u','+v','-v'), 'R03Q_NATIVE_LENGTH_DIRECTION'
    return 'x' if direction[-1] == 'u' else 'y'


def canonical_members(result, product=False):
    """kind, role, priority, chosen axis, exact rect/length and wood-layer Z."""
    rows = []
    for member in result['members']:
        if product:
            geometry = member['geometry']
            axis = _native_axis(geometry)
            assert geometry['length'] == member['length'], 'R03Q_NATIVE_LENGTH_REPORT'
            z = [geometry['origin'][2] + i*geometry['length']*geometry['axes'][0][2]
                 + j*geometry['A']*geometry['axes'][1][2]
                 + k*geometry['B']*geometry['axes'][2][2]
                 for i in (0,1) for j in (0,1) for k in (0,1)]
            kind, z0, z1 = member['kind'], min(z), max(z)
        else:
            axis = member['axis']
            kind, z0, z1 = _oracle_kind(member), member['z0'], member['z1']
        rows.append((kind,member['role'],member['priority'],axis,
                     *member['rect'],member['length'],z0,z1))
    return sorted(rows)


def _equal(actual, wanted, label):
    assert actual == wanted, label+': '+json.dumps({'expected':wanted,'actual':actual},separators=(',',':'))


def _native_order(member):
    if member.get('opening_trim'):
        kind = 7 if member['mark_role']=='mark' else 8
    else:
        kind = {'boundary':0,'main':1,'rc_parallel':2,'secondary:mark':3,
                'secondary:seam':4,'opening:header':5,'opening:trimmer':6}[_oracle_kind(member)]
    return (kind,*member['rect'])


def ordered_members(oracle):
    rows = oracle['members']
    assert len({m['id'] for m in rows}) == len(rows), 'R03Q_Z2_UNIQUE_MEMBER_IDS'
    assert len({_native_order(m) for m in rows}) == len(rows), 'R03Q_Z2_BIJECTIVE_NATIVE_ORDER'
    # This is the native protocol's declared kind/rectangle order, not a sort
    # of product data. The returned IDs retain the oracle-to-native mapping.
    return sorted(rows,key=_native_order)


def _grid(case):
    p = case['params']
    a = 0 if case['layout']['A']=='x' else 1
    sizes = [None,None]
    starts = [None,None]
    sizes[a],sizes[1-a] = p['P'],p['L']
    starts[a],starts[1-a] = case['layout']['a_start'],case['layout']['b_start']
    box = [min(v[k] for v in case['outer']) for k in (0,1)]+[max(v[k] for v in case['outer']) for k in (0,1)]
    origin = [box[k] if starts[k]=='min' else box[k+2]-sizes[k] for k in (0,1)]
    return origin,sizes,[s+p['gap'] for s in sizes]


def _seam_k(case, axis, center):
    origin,sizes,pitches = _grid(case)
    n = center-origin[axis]-sizes[axis]-case['params']['gap']//2
    assert n % pitches[axis] == 0, 'R03Q_ORIGINAL_SIGNED_SEAM_KEY'
    return n//pitches[axis]


def _geometry(case, member):
    """Expected local frame and global vertices for the declared +X/+Y host."""
    axis = 'xy'.index(member['axis'])
    r,p = member['rect'],case['params']
    sign = 1
    if member['kind'] in ('boundary','rc_parallel'):
        edges = [(s,t) for s,t in zip(case['outer'],case['outer'][1:]+case['outer'][:1])
                 if s[1-axis]==t[1-axis]==member['rc_line'] and s[axis]!=t[axis]]
        assert len(edges)==1, 'R03Q_EXACT_OUTER_EDGE_SOURCE'
        sign = 1 if edges[0][1][axis]>edges[0][0][axis] else -1
    direction = ('+' if sign>0 else '-')+'uv'[axis]
    anchors = {'+u':(r[0],r[1]),'-u':(r[2],r[3]),'+v':(r[2],r[1]),'-v':(r[0],r[3])}
    u,v = anchors[direction]
    length_axis = [sign,0,0] if axis==0 else [0,sign,0]
    cross_axis = [-length_axis[1],length_axis[0],0]
    return dict(centerline=r[1-axis]+p['w']//2,length=member['length'],u=u,v=v,
                dir=direction,side='+n',A=p['w'],B=p['h'],origin=[u,v,member['z0']],
                axes=[length_axis,cross_axis,[0,0,1]],**_source_range(member))


# Every Q case seeds exactly `line surface 1` (FramingTemplateHarness.surface and
# the explicit commands in test_framing_openings.py), i.e. boundary 1 with its one
# ordinary placement 1.
CASE_BOUNDARY_ID, CASE_PLACEMENT_IDS = 1, [1]


def _source_range(member):
    """H3 source range and world box (#563 d2 P, reference_bridge.inc:55-77),
    derived from the case alone, as tests/property_y7_oracle.py does.

    Every R03 member lives on the derived host made from the fill on the
    finish surface of the case boundary (finish-surface -> panel-fill ->
    derived-placement; D41 keeps a D3 boundary reference), so its source
    boundary is that boundary and its source placements are the ordinary
    placements on it, ascending. worldBounds is the axis-aligned box of the
    oracle's own member: the +X/+Y host rect and the oracle wood-layer Z.
    """
    r = member['rect']
    return dict(sourceBoundaryId=CASE_BOUNDARY_ID, sourcePlacementIds=list(CASE_PLACEMENT_IDS),
                worldBounds=dict(min=[r[0], r[1], member['z0']], max=[r[2], r[3], member['z1']]))


def support_rows(case, oracle, repo=ROOT):
    """All true R43 runs, measured by the independently authored Z2 checker."""
    geometry = _composition(repo).checker_geometry
    p = case['params']
    a = 0 if case['layout']['A']=='x' else 1
    seams = {a:oracle['seams_a'],1-a:oracle['seams_b']}
    rows = []
    for axis in (0,1):
        along = 1-axis
        for seam in sorted(seams[axis]):
            left_at,right_at=seam-p['gap']//2,seam+(p['gap']+1)//2
            left = [(q['cells'],e) for q in oracle['panels'] if q['nominal'][axis+2]==left_at
                    for e in geometry._edges(q['cells']) if (e['axis'],e['sign'],e['at'])==(axis,1,left_at)]
            right = [(q['cells'],e) for q in oracle['panels'] if q['nominal'][axis]==right_at
                     for e in geometry._edges(q['cells']) if (e['axis'],e['sign'],e['at'])==(axis,-1,right_at)]
            seam_rows=[]
            for lc,le in left:
                for rc,re_ in right:
                    low,high=max(le['span'][0],re_['span'][0]),min(le['span'][1],re_['span'][1])
                    if low>=high:
                        continue
                    cuts=sorted({low,high}|{v for r in lc+rc+[m['rect'] for m in oracle['members']]
                                           for v in (r[along],r[along+2]) if low<v<high})
                    for begin,end in zip(cuts,cuts[1:]):
                        mid=Fraction(begin+end,2)
                        dl,_=geometry._bearing_at(le,lc,oracle['members'],mid)
                        dr,_=geometry._bearing_at(re_,rc,oracle['members'],mid)
                        seam_rows.append(dict(axis='uv'[axis],k=str(_seam_k(case,axis,seam)),
                                              range=[begin,end],left=dl,right=dr,supported=True))
            for row in sorted(seam_rows,key=lambda r:r['range']):
                if rows and all(rows[-1][k]==row[k] for k in ('axis','k','left','right','supported')) and rows[-1]['range'][1]==row['range'][0]:
                    rows[-1]['range'][1]=row['range'][1]
                else:
                    rows.append(row)
    return rows


def require_product(case, product, repo=ROOT, request=None, version=4):
    """Ordered, complete preview projection; material/source checks follow commit."""
    oracle=expected(case,repo)
    assert oracle['status']=='geometry_ok', 'R03Q_Z2_EXPECTED_GEOMETRY_OK: '+str(oracle.get('independent_failures'))
    assert oracle['input']['policies']==dict(seam_retreat='none',r_butt=False,mark_mode='fixed_jig',opening_rule='g_research')
    rows=ordered_members(oracle)
    _equal(len(product['members']),len(rows),'R03Q_Z2_MEMBER_COUNT')
    surfaces=set()
    for i,(actual,wanted) in enumerate(zip(product['members'],rows)):
        expected_row=dict(handle='new:'+str(i),kind=_oracle_kind(wanted),role=wanted['role'],
                          rect=wanted['rect'],length=wanted['length'],A=case['params']['w'],B=case['params']['h'])
        if version==4:
            expected_row['priority']=wanted['priority']
        _equal({k:v for k,v in actual.items() if k!='geometry'},expected_row,'R03Q_Z2_ORDERED_MEMBER_'+str(i))
        geometry=actual['geometry']
        assert type(geometry.get('surface')) is int and geometry['surface']>0, 'R03Q_DECLARED_HOST_ID'
        surfaces.add(geometry['surface'])
        _equal({k:v for k,v in geometry.items() if k!='surface'},_geometry(case,wanted),'R03Q_Z2_COMPLETE_GEOMETRY_'+str(i))
    assert len(surfaces)==1, 'R03Q_SINGLE_DECLARED_HOST'
    a='u' if case['layout']['A']=='x' else 'v'
    _equal(product['seams'],{a:sorted(oracle['seams_a']),('v' if a=='u' else 'u'):sorted(oracle['seams_b'])},'R03Q_Z2_SEAMS')
    marks=sorted({m['at'] for m in oracle['policy_a_members'] if m['kind']=='secondary' and m.get('mark_role')=='mark'})
    _equal(product['marks'],marks,'R03Q_Z2_ORIGINAL_MARKS')
    _equal(product['support'],support_rows(case,oracle,repo),'R03Q_Z2_ALL_R43_RUNS')
    assert product['supportComplete'] is True and product['valid'] is True, 'R03Q_NATIVE_COMPLETE_VALID'
    _equal(product['definitionChain'],['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'],'R03Q_DEFINITION_CHAIN')
    _equal(product['template'],dict(id='flat-ceiling',version=version,policyFingerprint=Q_POLICY if version==4 else V2_POLICY),'R03Q_IMMUTABLE_TUPLE')
    assert re.fullmatch('[0-9a-f]{64}',product['definitionFingerprint']), 'R03Q_DEFINITION_FINGERPRINT'
    if request is not None:
        _equal(product['sources'],request['sources'],'R03Q_EXPLICIT_SOURCES')
        if version==4:
            _equal(product['openings'],request['openings'],'R03Q_EXPLICIT_CLASSIFICATION')
    return oracle


def _integer(value):
    assert type(value) is int or isinstance(value,str) and re.fullmatch('-?(0|[1-9][0-9]*)',value), 'R03Q_EXACT_INTEGER_WIRE'
    return int(value)


def _ring_cells(fragment, geometry):
    rings=[fragment['outer'],*fragment['holes']]
    rings=[[[ _integer(v) for v in point] for point in ring] for ring in rings]
    for ring in rings:
        assert len(ring)>=4 and len({tuple(p) for p in ring})==len(ring), 'R03Q_SIMPLE_MATERIAL_LOOP'
        assert all((s[0]==t[0]) != (s[1]==t[1]) for s,t in zip(ring,ring[1:]+ring[:1])), 'R03Q_ORTHOGONAL_MATERIAL_LOOP'
    xs=sorted({p[0] for ring in rings for p in ring})
    ys=sorted({p[1] for ring in rings for p in ring})
    cells=[]
    for x0,x1 in zip(xs,xs[1:]):
        for y0,y1 in zip(ys,ys[1:]):
            point=(Fraction(x0+x1,2),Fraction(y0+y1,2))
            if geometry._point_in_polygon(rings[0],*point) and not any(geometry._point_in_polygon(r,*point) for r in rings[1:]):
                cells.append([x0,y0,x1,y1])
    _equal(_integer(fragment['area']),sum((r[2]-r[0])*(r[3]-r[1]) for r in cells),'R03Q_FRAGMENT_EXACT_AREA')
    return cells


def require_material(case, panel_state, oracle, repo=ROOT):
    """Compare every signed tile and connected material fragment, not bbox/area."""
    geometry=_composition(repo).checker_geometry
    fills=panel_state['panelFills']
    _equal(len(fills),1,'R03Q_ONE_ACTUAL_FILL')
    fill=fills[0]
    definition,derived=fill['definition'],fill['derived']
    fill_id=_integer(definition['id'])
    origin,sizes,pitches=_grid(case)
    _equal([_integer(v) for v in definition['origin']],origin,'R03Q_PANEL_ORIGINAL_ORIGIN')
    _equal(definition['lengthAlong'],composition_input(case)['layout']['lengthAlong'],'R03Q_PANEL_ORIENTATION')
    _equal(_integer(definition['gap']),case['params']['gap'],'R03Q_PANEL_GAP')
    _equal(_integer(derived['thickness']),case['params']['t'],'R03Q_PANEL_THICKNESS')
    tiles=derived['tiles']
    wanted=[]
    for panel in oracle['panels']:
        index=[(Fraction(panel['nominal'][k]+panel['nominal'][k+2],2)-origin[k])//pitches[k] for k in (0,1)]
        body=[origin[k]+index[k]*pitches[k] for k in (0,1)]
        body += [body[k]+sizes[k] for k in (0,1)]
        wanted.append((tuple(index),body,panel))
    wanted.sort(key=lambda row:row[0])
    _equal(len(tiles),len(wanted),'R03Q_R42_TILE_COUNT')
    assert len({tuple(_integer(v) for v in t['key']) for t in tiles})==len(tiles), 'R03Q_UNIQUE_TILE_KEYS'
    fragments=whole=0
    for tile,(index,body,panel) in zip(tiles,wanted):
        _equal([_integer(v) for v in tile['key']],[fill_id,*index],'R03Q_R42_SIGNED_TILE_KEY_ORDER')
        _equal([_integer(tile['i']),_integer(tile['j'])],list(index),'R03Q_R42_TILE_INDEX')
        _equal([_integer(v) for v in tile['body']],body,'R03Q_R42_UNCLIPPED_TILE_BODY')
        components=[[panel['cells'][i] for i in c['cell_indices']] for c in panel['components']]
        components.sort(key=lambda cells:min((c[0],c[1]) for c in cells))
        _equal(len(tile['fragments']),len(components),'R03Q_R42_COMPONENT_COUNT')
        material=[]
        for i,(fragment,cells) in enumerate(zip(tile['fragments'],components)):
            _equal([_integer(v) for v in fragment['key']],[fill_id,*index,i],'R03Q_R42_FRAGMENT_KEY_ORDER')
            actual=_ring_cells(fragment,geometry)
            assert geometry._same_union(actual,cells,body), 'R03Q_R42_EXACT_CONNECTED_MATERIAL: '+str(fragment['key'])
            material+=actual
            fragments+=1
        is_whole=geometry._same_union(panel['cells'],[body],body)
        assert tile['whole'] is is_whole, 'R03Q_R42_WHOLE_FLAG'
        whole+=is_whole
        assert geometry._same_union(material,panel['cells'],body), 'R03Q_R42_COMPLETE_MATERIAL_UNION'
    for key,value in (('tileCount',len(tiles)),('fragmentCount',fragments),('wholeCount',whole),('cutCount',fragments-whole)):
        _equal(_integer(derived[key]),value,'R03Q_R42_'+key)
    a=0 if case['layout']['A']=='x' else 1
    seams={a:oracle['seams_a'],1-a:oracle['seams_b']}
    wanted_seams=[dict(axis='uv'[axis],k=_seam_k(case,axis,s),coordinate=s) for axis in (0,1) for s in sorted(seams[axis])]
    actual_seams=[dict(axis=s['axis'],k=_integer(s['k']),coordinate=_integer(s['coordinate'])) for s in derived['seamLines']]
    _equal(actual_seams,wanted_seams,'R03Q_R42_ALL_SIGNED_SEAMS')
    return fill


def _source_edge(case,axis,coordinate):
    edges=[i for i,(s,t) in enumerate(zip(case['outer'],case['outer'][1:]+case['outer'][:1]))
           if s[axis]==t[axis]==coordinate]
    assert len(edges)==1, 'R03Q_UNIQUE_EXACT_SOURCE_EDGE'
    return [['e'+str(edges[0]),0,1]]


def _key_text(key):
    return 'key-hex:'+json.dumps(key,separators=(',',':')).encode().hex()


def require_committed(case, product, references, panel_state, repo=ROOT, request=None, version=4):
    """Check actual R42 material, host chain and every member's saved sources."""
    oracle=require_product(case,product,repo,request,version)
    fill=require_material(case,panel_state,oracle,repo)
    rows=ordered_members(oracle)
    actual=references['timbers']
    _equal(len(actual),len(rows),'R03Q_COMMITTED_MEMBER_COUNT')
    _equal(references['sourceFingerprint'],product['definitionFingerprint'],'R03Q_COMMITTED_SOURCE_FINGERPRINT')
    assert len({r['id'] for r in actual})==len(actual), 'R03Q_UNIQUE_COMMITTED_IDS'
    ids={m['id']:r['id'] for m,r in zip(rows,actual)}
    host=_integer(fill['derived']['derivedPlacement'])
    placements=[p for p in panel_state['derivedPlacements'] if _integer(p['id'])==host]
    _equal(len(placements),1,'R03Q_DERIVED_HOST_EXISTS')
    _equal(placements[0]['definition'],dict(id=host,fillId=fill['definition']['id'],h=case['params']['h']),'R03Q_HOST_FILL_CHAIN')
    grid=[g for g in references['grids'] if g['surface']==host and g['fillId']==fill['definition']['id']]
    _equal(len(grid),1,'R03Q_ONE_FROM_FILL_GRID')
    grid=grid[0]
    # reference_bridge's origin is system_origin for from-system grids only;
    # from-fill grids serialize [0,0] there. The effective signed origin lives
    # in panel-fill.definition and the actual lattice base/indices below.
    _equal(grid['origin'],[0,0],'R03Q_FROM_FILL_NO_DETACHED_SYSTEM_ORIGIN')
    _equal(grid['sourceSystem'],None,'R03Q_FROM_FILL_NO_SYSTEM_SUBSTITUTION')
    _equal(grid['mainAlong'],composition_input(case)['layout']['lengthAlong'],'R03Q_GRID_MAIN_ORIENTATION')
    origin,sizes,pitches=_grid(case)
    a=0 if case['layout']['A']=='x' else 1
    for axis,seams in ((a,oracle['seams_a']),(1-a,oracle['seams_b'])):
        name='uv'[axis]
        seam_values=sorted(seams)
        signed=[_seam_k(case,axis,s) for s in seam_values]
        _equal(grid[name+'Definition'],dict(mode='from-fill',fillId=fill['definition']['id'],axis=name),'R03Q_GRID_LIVE_FILL_SOURCE')
        _equal(grid[name],seam_values,'R03Q_GRID_ALL_SEAM_VALUES')
        _equal([_integer(k) for k in grid['indices'][name]],signed,'R03Q_GRID_SIGNED_SEAM_INDICES')
        lattice=grid['lattice'][name]
        _equal(_integer(lattice['pitch']),pitches[axis],'R03Q_GRID_EXACT_PITCH')
        _equal(_integer(lattice['baseCoordinate'])-_integer(lattice['baseIndex'])*pitches[axis],
               origin[axis]+sizes[axis]+case['params']['gap']//2,'R03Q_GRID_EFFECTIVE_ORIGINAL_ORIGIN')
        query=grid['query']['axes'][name]
        _equal(_integer(query['total']),len(seam_values),'R03Q_GRID_QUERY_NOT_TRUNCATED')
        _equal([( _integer(line['index']),_integer(line['coordinate'])) for line in query['lines']],
               list(zip(signed,seam_values)),'R03Q_GRID_ACTUAL_QUERY_SIGNED_LINES')
    guides={g['id']:g for g in references['guides']}
    assert len(guides)==len(references['guides']), 'R03Q_UNIQUE_GUIDE_IDS'
    specs={s['name']:s['value'] for s in references['specs']}
    for i,(m,r) in enumerate(zip(rows,actual)):
        _equal(r['geometry'],product['members'][i]['geometry'],'R03Q_COMMITTED_GEOMETRY_'+str(i))
        _equal(r['geometry']['surface'],host,'R03Q_COMMITTED_HOST_'+str(i))
        _equal(r['role'],m['role'],'R03Q_COMMITTED_ROLE_'+str(i))
        _equal(r['definition']['priority'],m['priority'],'R03Q_COMMITTED_PRIORITY_'+str(i))
        axis='xy'.index(m['axis']); cross=1-axis; rect=m['rect']
        stops=[]
        for high in (False,True):
            coordinate=rect[axis+2 if high else axis]
            if m['kind']=='boundary':
                stops.append(_key_text(_source_edge(case,axis,coordinate)))
            else:
                owners=[other for other in rows if other['priority']<m['priority']
                        and other['rect'][axis if high else axis+2]==coordinate
                        and other['rect'][cross]<=rect[cross] and other['rect'][cross+2]>=rect[cross+2]]
                assert len(owners)==1, 'R03Q_UNIQUE_FULL_END_SOURCE: '+str(m['id'])
                stops.append('t'+str(ids[owners[0]['id']]))
        _equal(r['definition']['selector'],'between '+' '.join(stops),'R03Q_ACTUAL_ENDPOINT_SOURCES_'+str(i))
        if m['kind'] in ('boundary','rc_parallel'):
            anchor='at-face '+_key_text(_source_edge(case,cross,m['rc_line']))
            _equal(r['definition']['anchor'],anchor,'R03Q_ACTUAL_RC_SOURCE_'+str(i))
        elif m['kind']=='main' or m['kind']=='secondary' and m.get('mark_role')=='seam':
            center=rect[cross]+case['params']['w']//2
            anchor='at-line grid '+str(grid['id'])+' '+'uv'[cross]+' '+str(_seam_k(case,cross,center))
            _equal(r['definition']['anchor'],anchor,'R03Q_ORIGINAL_SEAM_SOURCE_'+str(i))
        else:
            match=re.fullmatch(r'at-line guide ([1-9][0-9]*)',r['definition']['anchor'])
            assert match and int(match[1]) in guides, 'R03Q_REAL_GUIDE_SOURCE_'+str(i)
            guide=guides[int(match[1])]
            center=rect[cross]+case['params']['w']//2
            _equal((guide['surface'],guide['axis'],guide['off']),(host,'uv'[axis],center),'R03Q_GUIDE_GEOMETRY_'+str(i))
            if m['kind'] in ('opening_header','opening_trimmer'):
                match=re.fullmatch(r'edge-key:([0-9a-f]+):([uv])\+spec:(\w+)',guide['expression'])
                assert match, 'R03Q_REAL_HOLE_EDGE_SOURCE_'+str(i)
                key=json.loads(bytes.fromhex(match[1]))
                _equal(match[2],'uv'[cross],'R03Q_HOLE_EDGE_AXIS')
                edges=[e for component in placements[0]['derived']['components'] for e in component['edges'] if e['key']==key]
                _equal(len(edges),1,'R03Q_HOLE_EDGE_KEY_RESOLVES')
                edge=edges[0]
                assert len(key)==1 and re.fullmatch(r'h0e[0-3]',key[0][0]), 'R03Q_TRUE_HOLE_KEY'
                face=edge['start'][cross]
                _equal(edge['end'][cross],face,'R03Q_HOLE_SOURCE_PARALLEL')
                assert face in (rect[cross],rect[cross+2]), 'R03Q_HOLE_FRAME_ON_EXACT_FACE'
                _equal(specs[match[3]],center-face,'R03Q_HOLE_OFFSET_EXACT_SOURCE')
            else:
                match=re.fullmatch(r'grid:([0-9]+):([uv]):(-?[0-9]+)\+spec:(\w+)',guide['expression'])
                assert match, 'R03Q_MARK_RETAINS_GRID_AND_SPEC_SOURCE'
                _equal((int(match[1]),match[2]),(grid['id'],'uv'[cross]),'R03Q_MARK_ORIGINAL_GRID')
                origin,sizes,pitches=_grid(case)
                seam=origin[cross]+sizes[cross]+case['params']['gap']//2+int(match[3])*pitches[cross]
                _equal(specs[match[4]],center-seam,'R03Q_MARK_EXACT_SPEC_OFFSET')
                if m.get('opening_trim'):
                    source=[s for s in oracle['policy_a_members'] if s['id']==m['source_member']]
                    _equal(len(source),1,'R03Q_RESIDUAL_ORIGINAL_MEMBER_EXISTS')
                    _equal(source[0]['at'],center,'R03Q_RESIDUAL_ORIGINAL_MARK')
    if request is not None:
        _equal(fill['definition']['panel'],request['sources']['panel'],'R03Q_FILL_PANEL_SOURCE')
        _equal(fill['definition']['threshold'],request['sources']['threshold'],'R03Q_FILL_THRESHOLD_SOURCE')
    return oracle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=sorted(fixtures()), default='large_frame')
    parser.add_argument('--browser-golden', action='store_true')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.browser_golden:
        sources = verify_sources()
        rows = []
        for name in ('rectangle','light_clear','large_frame'):
            case = fixtures()[name]
            result = expected(case)
            assert result['status'] == 'geometry_ok', 'R03Q_BROWSER_GOLDEN_G_CHECKER'
            members = [dict(kind=row[0],role=row[1],priority=row[2],axis=row[3],
                            rect=list(row[4:8]),length=row[8])
                       for row in canonical_members(result)]
            opening = case['obstacles'][0] if case['obstacles'] else None
            rows.append(dict(id=name,kind=opening['subtype'] if opening else None,
                             rect=opening['rect'] if opening else None,
                             input=case,members=members))
        assert verify_sources() == sources, 'R03Q_BROWSER_GOLDEN_SOURCE_STABLE'
        artifact = dict(schema='r03q-openings-browser-fixture/1',sources=sources,cases=rows)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        data=(json.dumps(artifact,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
        args.out.write_bytes(data)
        print(json.dumps({'cases':[r['id'] for r in rows], 'members':[len(r['members']) for r in rows],
                          'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}))
        return 0
    case = fixtures()[args.case]
    result = expected(case)
    artifact = {'schema':'r03q-g-oracle-fixture/1','case_name':args.case,
                'sources':verify_sources(),'case':case,'result':result,
                'canonical_members':canonical_members(result)}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    data=(json.dumps(artifact,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    args.out.write_bytes(data)
    print(json.dumps({'case':args.case,'status':result['status'],'members':len(result['members']),
                      'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}))
    return 0 if result['status']=='geometry_ok' else 1


if __name__ == '__main__':
    raise SystemExit(main())
