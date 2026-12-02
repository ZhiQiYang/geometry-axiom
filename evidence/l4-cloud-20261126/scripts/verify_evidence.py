#!/usr/bin/env python3
"""Verify complete historical R16/R03 evidence without changing recorded UI results.

Usage: python3 -I verify_evidence.py <directory containing r16/ and r03/>
Exit 0 = complete and all checks pass; 1 = integrity/coverage failure;
2 = complete evidence with recorded product failures. This does not rerun the
browser/oracle or certify provenance before first push.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ITEMS = ['corner-max-min', 'corner-min-max', 'corner-max-max', 'along-u', 'size-2500x3000', 'recipes']
SIZES = ((1400, 900), (390, 844), (320, 844))
STATES = {'main': ('teaching-open', 'normal'), 'face': ('teaching-open', 'normal'),
          'space-plan': ('normal',), 'space-projection': ('normal',), 'three-view': ('normal',),
          'full-grid': ('teaching-open', 'normal'), '3d': ('normal',)}
MEASURES = ('VIEWPORT', 'HEIGHT', 'UNOBSCURED', 'NO_PAGE_OVERFLOW', 'CONTROLS_CENTER')
EXTRA_R16 = ('FIXTURE_ROOM_BOX', 'ZERO_WRITE_CANVAS_FACE_SPACE_VIEW', 'ZERO_WRITE_GRID_DISCARD',
             'ZERO_WRITE_3D_PREVIEW', 'NO_PAGE_ERRORS')
PHASE1_CHECKS = ('RECT_PLACED', 'SOURCES_READY_V2', 'PREVIEW_MEMBER_COUNT', 'PREVIEW_REQUEST_LAYOUT',
                 'PREVIEW_TABLE_MATCHES_DIAGRAM', 'PREVIEW_ZERO_WRITE', 'CANCEL_ZERO_WRITE',
                 'CANCEL_SENT_NO_CONFIRM', 'PREVIEW2_SAME_AND_ZERO_WRITE', 'CONFIRM_ONE_HISTORY',
                 'CONFIRM_LIVE_DEFINITIONS', 'UNDO_ONE_STEP', 'UNDO_GENERAL_VIEW_EQUALS_BEFORE_PREVIEW',
                 'UNDO_GENERAL_VIEW_ZERO_WRITE', 'REDO_SAME_COMMIT_NO_SEARCH',
                 'REDO_THREE_VIEW_SHOWS_ALL', 'SAVE_IS_COMMITTED_STATE')
CRUD_CHECKS = ('CRUD_SAVE_A_ONE_HISTORY', 'CRUD_NEW_DRAFT_ZERO_WRITE', 'CRUD_NEW_SAVED_SECOND_RECIPE',
               'CRUD_COPY_DRAFT_ZERO_WRITE', 'CRUD_COPY_SAVED_NEW_ID', 'CRUD_DELETE_ONE_HISTORY',
               'CRUD_PICK_COPY_FOR_GENERATION')
PHASE2_CHECKS = ('FRESH_PROCESS_AND_PROFILE', 'COLD_FILE_IS_SAVED_FILE', 'COLD_SCENE_EXACT',
                 'COLD_RECIPE_EXACT', 'COLD_NO_SEARCH', 'COLD_THREE_VIEW_SHOWS_ALL',
                 'COLD_FORM_RECIPE_SOURCES_BLANK_ZERO_WRITE', 'COLD_FORM_NO_GENERATION')
PARAMS = {'P': 915, 'L': 1830, 'gap': 2, 'w': 27, 'M': 367, 'X': 8, 'min_piece': 27}
DEFAULTS = {'panelWidth': 915, 'panelLength': 1830, 'gap': 2, 'timberWidth': 27,
            'timberDepth': 33, 'maxSecondarySpacing': 367}
RUNTIME_KEYS = ('schema', 'version', 'fresh', 'root', 'pid', 'session')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
PROJECT_CONTROLS = ('#projectBar [data-project-action="save"]', '#projectInfoButton')
COMMON_CONTROLS = PROJECT_CONTROLS + ('#fileMenuBtn',)
HISTORY_CONTROLS = ('#faceUndoButton', '#faceRedoButton')
# Fixed selector inventory from walk_r16_height.js / P1231, not from the receipt.
CONTROLS = {
    'main': COMMON_CONTROLS + ('#btnUndo', '#btnRedo', '#btnObj', '#btnCanvasView',
        '#canvasDrawToolbar [data-tool="select"]', '#canvasDrawToolbar [data-tool="pan"]',
        '#btnNewRect', '#btnNewPoly', '#zoomOutButton', '#zoomLevelButton', '#zoomInButton',
        '#btnZoom', '#snapToggle', '#gridToggle', '#minimapToggle'),
    'face': COMMON_CONTROLS + ('#workspaceBackButton',) + HISTORY_CONTROLS + ('#workspaceFitButton',
        '#faceWorkspaceTools [data-face-tool="select"]', '#faceWorkspaceTools [data-face-tool="redraw"]',
        '#shapeToolButton', '#faceWorkspaceTools [data-face-tool="guide"]', '#faceWorkspaceTools [data-face-tool="hole"]',
        '#faceWorkspaceTools [data-face-tool="timber"]', '#faceWorkspaceTools [data-face-tool="grid"]',
        '#faceWorkspaceTools [data-face-tool="pan"]', '#feSelectionSummaryHelp', '#feZoomOut',
        '#feZoomLevel', '#feZoomIn', '#feZoomFit', '.mini-toggle:has(#faceSnapToggle)',
        '.mini-toggle:has(#faceGridToggle)', '#faceGridSizeSelect'),
    'space-plan': COMMON_CONTROLS + ('#workspaceBackButton',) + HISTORY_CONTROLS + (
        '#spaceStageTabs [data-ss-tab="plan"]', '#spaceStageTabs [data-ss-tab="proj"]', '#spacePlaceColumn', '#spacePlaceBeam'),
    'space-projection': COMMON_CONTROLS + ('#workspaceBackButton',) + HISTORY_CONTROLS + (
        '#spaceStageTabs [data-ss-tab="plan"]', '#spaceStageTabs [data-ss-tab="proj"]'),
    'three-view': COMMON_CONTROLS + ('#btnUndo', '#btnRedo', '#btnObj', '#btnCanvasView',
        '#viewToolbar [data-v3-tool="view"]', '#viewToolbar [data-v3-tool="rect"]',
        '#viewToolbar [data-v3-tool="hole"]', '#viewToolbar [data-v3-tool="edit"]',
        '#v3ZoomOut', '#v3ZoomLevel', '#v3ZoomIn', '#v3ZoomFit'),
    'full-grid': PROJECT_CONTROLS + ('#igClose', '#igZoomOut', '#igZoomIn', '#igFit', '#igSaveSource', '#igDiscardDraft', '#igName'),
    '3d': PROJECT_CONTROLS + ('#smClose', '#smFit', '[data-sm-view="iso"]', '[data-sm-view="top"]',
                            '[data-sm-view="bottom"]', '[data-sm-view="front"]'),
}


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def observations(row, workspace, requested, by_code, require, complete):
    """Recompute measured predicates from saved observations, not pass flags."""
    label, state = workspace['label'], row.get('state')
    width, height = requested.get('width'), requested.get('height')
    if (width, height) not in SIZES or state not in STATES[label]:
        return  # Separate identity/coverage checks reject these records.
    suffix = f'{label}_{state}_{width}'
    claim = lambda kind: by_code.get(f'R16_{kind}_{suffix}', {})
    bounds = row.get('bounds') if isinstance(row.get('bounds'), dict) else {}
    clipped = row.get('clipped') if isinstance(row.get('clipped'), dict) else {}
    viewport = row.get('viewport') if isinstance(row.get('viewport'), dict) else {}
    # Archived rows omitted these three fields. Recompute all available geometry
    # from their saved rectangles; new complete output must record the flags/count.
    exists = row.get('exists', bool(bounds))
    visible = row.get('visible', bool(bounds) and finite(bounds.get('width')) and bounds['width'] > 0
                      and finite(bounds.get('height')) and bounds['height'] > 0)
    samples = row.get('sampleCount', 25)
    schema_ok = (type(exists) is bool and type(visible) is bool and type(samples) is int
                 and samples == (25 if exists else 0)
                 and (not complete or all(key in row for key in ('exists', 'visible', 'sampleCount'))))
    if not require(schema_ok, 'L4_R16_OBSERVATION_SCHEMA', suffix):
        return

    control_rows = workspace.get('controlsTeaching' if state == 'teaching-open' else 'controls')
    valid_controls = (isinstance(control_rows, list)
                      and all(isinstance(c, dict) and isinstance(c.get('selector'), str) for c in control_rows))
    bad_controls = []
    if valid_controls:
        valid_controls = Counter(c['selector'] for c in control_rows) == Counter(CONTROLS[label])
        for control in control_rows:
            points = control.get('points')
            flags = all(type(control.get(key)) is bool for key in ('exists', 'visible', 'centerHit'))
            points_ok = (isinstance(points, list) and all(isinstance(p, dict) and type(p.get('hit')) is bool for p in points))
            center_hit = points[0]['hit'] if points_ok and points else False
            valid_controls = valid_controls and flags and points_ok and control.get('centerHit') is center_hit
            if not (control.get('exists') is True and control.get('visible') is True and control.get('centerHit') is True):
                detail = {'s': control['selector'], 'exists': control.get('exists'), 'visible': control.get('visible'),
                          'center': control.get('centerTarget'), 'rect': control.get('rect'),
                          'wheel': control.get('wheelContainers')}
                if 'tabObservation' in control:
                    detail['tab'] = control['tabObservation']
                bad_controls.append(detail)
    control_claim = claim('CONTROLS_CENTER')
    require(valid_controls and control_claim.get('n') == len(control_rows)
            and control_claim.get('bad') == bad_controls
            and control_claim.get('pass') is (not bad_controls),
            'L4_R16_CONTROL_OBSERVATION', suffix)

    rectangle_ok = ((exists is False and not clipped)
                    or (exists is True and all(finite(clipped.get(key)) for key in
                                               ('left', 'top', 'right', 'bottom', 'width', 'height'))
                        and clipped['width'] == max(0, clipped['right'] - clipped['left'])
                        and clipped['height'] == max(0, clipped['bottom'] - clipped['top'])))
    require(rectangle_ok, 'L4_R16_RECTANGLE_OBSERVATION', suffix)

    minimum = height - (128 if width <= 560 else 88)
    usable, canvas_width = clipped.get('height'), clipped.get('width')
    height_ok = (exists is True and visible is True and finite(usable) and finite(canvas_width)
                 and usable >= minimum and canvas_width > 0)
    height_claim = claim('HEIGHT')
    require(row.get('minimum') == minimum and row.get('usableHeight') == usable
            and height_claim.get('minimum') == minimum and height_claim.get('usable') == usable
            and height_claim.get('width') == canvas_width and height_claim.get('pass') is height_ok,
            'L4_R16_HEIGHT_OBSERVATION', suffix)

    viewport_claim = claim('VIEWPORT')
    viewport_ok = exists is True and viewport.get('innerWidth') == width and viewport.get('innerHeight') == height
    require(viewport_claim.get('innerWidth') == viewport.get('innerWidth')
            and viewport_claim.get('innerHeight') == viewport.get('innerHeight')
            and viewport_claim.get('pass') is viewport_ok, 'L4_R16_VIEWPORT_OBSERVATION', suffix)

    obstructions, misses = row.get('obstructions'), row.get('sampleMisses')
    observed_lists = (isinstance(obstructions, list) and all(isinstance(o, dict) for o in obstructions)
                      and isinstance(misses, list) and all(isinstance(m, dict) and m.get('hit') is False for m in misses))
    obstruction_summary = ([{'id': o.get('id'), 'cls': str(o.get('className', ''))[:60], 'overlap': o.get('overlap')}
                            for o in obstructions] if observed_lists else None)
    unobscured_ok = exists is True and observed_lists and not obstructions and not misses
    unobscured_claim = claim('UNOBSCURED')
    require(observed_lists and len(misses) <= samples and unobscured_claim.get('obstructions') == obstruction_summary
            and unobscured_claim.get('misses') == len(misses) and unobscured_claim.get('pass') is unobscured_ok,
            'L4_R16_UNOBSCURED_OBSERVATION', suffix)

    overflow = row.get('pageOverflow')
    overflow_claim = claim('NO_PAGE_OVERFLOW')
    require(type(overflow) is bool and overflow_claim.get('scroll') is overflow
            and overflow_claim.get('pass') is (overflow is False), 'L4_R16_OVERFLOW_OBSERVATION', suffix)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result


def refs(value):
    if isinstance(value, dict):
        if isinstance(value.get('file'), str) and value['file'].startswith('screens/'):
            yield value
        for child in value.values():
            yield from refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from refs(child)


def expected_r16_checks():
    codes = []
    for width, _ in SIZES:
        codes += [f'R16_{name}_{width}' for name in EXTRA_R16]
        for label, states in STATES.items():
            codes += [f'R16_{measure}_{label}_{state}_{width}' for state in states for measure in MEASURES]
            if 'teaching-open' in states:
                codes.append(f'R16_LESSON_DISMISSED_{label}_{width}')
    return codes


def main(directory):
    root = Path(directory).resolve()
    bad, failed_checks, versions = [], [], set()
    ok = 0

    def require(condition, marker, detail):
        nonlocal ok
        if condition:
            ok += 1
        else:
            bad.append(f'{marker} {detail}')
        return bool(condition)

    def regular(relative):
        path = root / relative
        return path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)

    def load(relative):
        try:
            if not regular(relative):
                raise ValueError('missing or non-regular evidence file')
            result = json.loads((root / relative).read_bytes(), object_pairs_hook=unique_object)
            if not isinstance(result, dict):
                raise ValueError('JSON root must be an object')
            return result
        except (OSError, ValueError, UnicodeError) as error:
            require(False, 'L4_JSON_READ', f'{relative}: {error}')
            return None

    def checks(result, expected, name):
        entries = result.get('checks')
        valid = (isinstance(entries, list) and bool(entries)
                 and all(isinstance(c, dict) and isinstance(c.get('code'), str)
                         and type(c.get('pass')) is bool for c in entries))
        if not require(valid, 'L4_CHECK_SCHEMA', name):
            return
        require(Counter(c['code'] for c in entries) == Counter(expected), 'L4_CHECK_COVERAGE', name)
        count = sum(c['pass'] for c in entries)
        require(result.get('passed') == f'{count}/{len(entries)}' and not result.get('fatal'),
                'L4_CHECK_COUNTS', name)
        failed_checks.extend(f'{name}: {c["code"]}' for c in entries if not c['pass'])
        for ref in refs(result):
            relative = str(Path(name).parent / ref['file'])
            require(regular(relative) and sha(root / relative) == ref.get('sha256'),
                    'L4_SCREENSHOT_HASH', relative)

    def signature(runtime):
        return tuple(runtime.get(k) for k in RUNTIME_KEYS) if isinstance(runtime, dict) else None

    results = {}
    r16_name = 'r16/walk_r16_height.result.json'
    r16 = results[r16_name] = load(r16_name)
    if r16 is not None:
        checks(r16, expected_r16_checks(), r16_name)
        recorded_checks = r16.get('checks') if isinstance(r16.get('checks'), list) else []
        by_code = {c.get('code'): c for c in recorded_checks if isinstance(c, dict) and isinstance(c.get('code'), str)}
        require(r16.get('mode') in (None, 'complete'), 'L4_R16_MODE', r16_name)
        sizes = r16.get('sizes')
        if not isinstance(sizes, list):
            sizes = []
        dimensions = [(s.get('requested', {}).get('width'), s.get('requested', {}).get('height'))
                      for s in sizes if isinstance(s, dict) and isinstance(s.get('requested'), dict)]
        require(len(dimensions) == len(sizes) and Counter(dimensions) == Counter(SIZES), 'L4_R16_SIZES', r16_name)
        for size in sizes:
            if not isinstance(size, dict):
                continue
            requested = size.get('requested', {})
            workspaces = size.get('workspaces', [])
            if not isinstance(workspaces, list):
                workspaces = []
            labels = [w.get('label') for w in workspaces if isinstance(w, dict)]
            require(len(labels) == len(workspaces) and Counter(labels) == Counter(STATES.keys()),
                    'L4_R16_WORKSPACES', str(requested))
            require(not size.get('fatal'), 'L4_R16_SIZE_FATAL', str(requested))
            for workspace in workspaces:
                if not isinstance(workspace, dict) or workspace.get('label') not in STATES:
                    continue
                label = workspace['label']
                rows = workspace.get('rows', [])
                if not isinstance(rows, list):
                    rows = []
                states = [row.get('state') for row in rows if isinstance(row, dict)]
                require(len(states) == len(rows) and Counter(states) == Counter(STATES[label]),
                        'L4_R16_STATES', f'{requested} {label}')
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    viewport = row.get('viewport', {})
                    require(row.get('label') == label and row.get('requested') == requested
                            and isinstance(viewport, dict)
                            and viewport.get('innerWidth') == requested.get('width')
                            and viewport.get('innerHeight') == requested.get('height'),
                            'L4_R16_ROW_IDENTITY', f'{requested} {label} {row.get("state")}')
                    observations(row, workspace, requested, by_code, require, r16.get('mode') == 'complete')

    for item in ITEMS:
        for phase in (1, 2):
            name = f'r03/walk_r03b.{item}.phase{phase}.result.json'
            result = results[name] = load(name)
            if result is None:
                continue
            require(result.get('item') == item and result.get('phase') == str(phase),
                    'L4_RESULT_IDENTITY', name)
            expected = PHASE2_CHECKS if phase == 2 else PHASE1_CHECKS + (
                CRUD_CHECKS if item == 'recipes' else ('SAVE_RECIPE_V2_ONE_HISTORY',))
            checks(result, expected, name)
        phase1 = results.get(f'r03/walk_r03b.{item}.phase1.result.json')
        phase2 = results.get(f'r03/walk_r03b.{item}.phase2.result.json')
        project = f'r03/{item}.gcanvas'
        if phase1 is not None:
            saved = phase1.get('saved', {})
            require(isinstance(saved, dict) and regular(project)
                    and sha(root / project) == saved.get('sha256')
                    and (root / project).stat().st_size == saved.get('bytes'), 'L4_SAVED_BYTES', project)
            if phase2 is not None:
                require(isinstance(saved, dict) and phase2.get('fileSha256AtOpen') == saved.get('sha256'),
                        'L4_COLD_OPEN_HASH', item)

    probe_names = ['r16/runtime-probe.json', 'r16/runtime-probe.after.json'] + [
        f'r03/runtime-probe.{item}.phase{phase}.json' for item in ITEMS for phase in (1, 2)]
    actual_probes = [str(path.relative_to(root)) for sub in ('r16', 'r03')
                     for path in (root / sub).glob('runtime-probe*.json')]
    require(Counter(actual_probes) == Counter(probe_names), 'L4_PROBE_COVERAGE', 'expected exactly 14 named probes')
    probes = {name: load(name) for name in probe_names}
    for name, probe in probes.items():
        if probe is None:
            continue
        version = probe.get('version')
        valid = (probe.get('schema') == 'geometry-runtime/1' and probe.get('fresh') is True
                 and isinstance(version, str) and HEX64.fullmatch(version) is not None
                 and isinstance(probe.get('root'), str) and Path(probe['root']).is_absolute()
                 and type(probe.get('pid')) is int and probe['pid'] > 1
                 and isinstance(probe.get('session'), str) and bool(probe['session'].strip()))
        require(valid, 'L4_RUNTIME_IDENTITY', name)
        if isinstance(version, str):
            versions.add(version)
    require(len(versions) == 1 and all(HEX64.fullmatch(v) for v in versions),
            'L4_RUNTIME_IDENTITY', 'all probes must name the same nonempty runtime version')
    first_r16 = probes['r16/runtime-probe.json']
    require(first_r16 is not None and signature(first_r16) == signature(probes['r16/runtime-probe.after.json']),
            'L4_RUNTIME_BINDING', 'R16 before/after service identity')
    if r16 is not None and isinstance(r16.get('sizes'), list):
        for size in r16['sizes']:
            require(isinstance(size, dict) and first_r16 is not None
                    and signature(size.get('runtime')) == signature(first_r16),
                    'L4_RUNTIME_BINDING', 'R16 result/probe identity')
    for item in ITEMS:
        signatures = []
        for phase, field in ((1, 'runtimeAtStart'), (2, 'runtime')):
            probe = probes[f'r03/runtime-probe.{item}.phase{phase}.json']
            result = results.get(f'r03/walk_r03b.{item}.phase{phase}.result.json')
            if result is not None:
                require(probe is not None and signature(result.get(field)) == signature(probe),
                        'L4_RUNTIME_BINDING', f'{item} phase{phase} result/probe identity')
            signatures.append(signature(probe))
        if all(s is not None for s in signatures):
            require(signatures[0][4] != signatures[1][4] and signatures[0][5] != signatures[1][5],
                    'L4_RUNTIME_BINDING', f'{item} cold open must have a different pid and session')

    oracle = load('r03/oracle-compare.json')
    if oracle is not None:
        items = oracle.get('items')
        require(isinstance(items, dict) and set(items) == set(ITEMS), 'L4_ORACLE_CASES', 'exactly six named cases')
        require(oracle.get('schema') == 'r03b-l4-oracle-compare/1' and oracle.get('ok') is True
                and oracle.get('params') == PARAMS, 'L4_ORACLE_RESULT', 'schema, fixed parameters and top-level result')
        for item in ITEMS:
            entry = items.get(item) if isinstance(items, dict) else None
            result = results.get(f'r03/walk_r03b.{item}.phase1.result.json')
            if not isinstance(entry, dict) or result is None:
                require(False, 'L4_ORACLE_RESULT', item)
                continue
            inp = entry.get('input', {})
            filename = f'walk_r03b.{item}.phase1.result.json'
            file = root / 'r03' / filename
            require(isinstance(inp, dict) and inp.get('file') == filename, 'L4_ORACLE_INPUT_PATH', item)
            require(isinstance(inp, dict) and inp.get('sha256') == sha(file), 'L4_ORACLE_INPUT_HASH', item)
            require(isinstance(inp, dict) and ('bytes' not in inp or inp['bytes'] == file.stat().st_size),
                    'L4_ORACLE_INPUT_BYTES', item)
            recipe = result.get('recipeUsed', {})
            preference = recipe.get('preference', {}) if isinstance(recipe, dict) else {}
            corner, along = preference.get('corner', ''), preference.get('lengthAlong')
            starts = corner.split('-') if isinstance(corner, str) else []
            valid_preference = len(starts) == 2 and all(s in ('min', 'max') for s in starts) and along in ('u', 'v')
            layout = ({'A': 'x' if along == 'v' else 'y', 'a_start': starts[0 if along == 'v' else 1],
                       'b_start': starts[1 if along == 'v' else 0]} if valid_preference else None)
            preview, config = result.get('preview1'), result.get('config', {})
            valid_preview = isinstance(preview, list) and bool(preview) and all(isinstance(m, dict) for m in preview)
            claim = (valid_preview and isinstance(config, dict) and valid_preference
                     and recipe.get('defaults') == DEFAULTS
                     and entry.get('ok') is True and entry.get('multisetEqual') is True
                     and entry.get('allAxB27x33') is True and all(m.get('AxB') == '27 × 33' for m in preview)
                     and type(entry.get('appMembers')) is int and type(entry.get('oracleMembers')) is int
                     and entry['appMembers'] == entry['oracleMembers'] == len(preview) == config.get('n')
                     and entry.get('outline') == result.get('outline')
                     and entry.get('preference') == preference and entry.get('layout') == layout
                     and all(entry.get(key) == [] for key in ('oracleCheckFailures', 'oracleConflicts',
                                                            'oracleCoreLimits', 'onlyInApp', 'onlyInOracle')))
            if item == 'along-u':
                frozen = entry.get('frozenGolden', {})
                claim = (claim and isinstance(frozen, dict) and frozen.get('found') is True
                         and frozen.get('equalAfterShift') is True and frozen.get('room') == 'F4走道'
                         and frozen.get('members') == len(preview) and frozen.get('goldenDims') == [1680, 3880])
            require(claim, 'L4_ORACLE_RESULT', item)

    for failure in bad:
        print('FAIL', failure)
    for failure in failed_checks:
        print('CHECK-FAIL', failure)
    print(json.dumps({'integrityOk': ok, 'integrityFail': len(bad), 'checkFail': len(failed_checks),
                      'runtimeVersion': sorted(versions)}))
    return 1 if bad else (2 if failed_checks else 0)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: verify_evidence.py <output directory>')
    sys.exit(main(sys.argv[1]))
