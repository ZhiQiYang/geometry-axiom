#!/usr/bin/env python3
"""Bounded X5 native 0/1/0 withdrawals in isolated source trees and binaries.

No shared binaries.py output or live working-tree product is changed. The
compiler's own local include closure and the named tests' runtime inputs are
copied and hashed before execution. Compile/import/timeout/signal errors do
not count as a target assertion kill. This is local evidence, not CI acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
BRIDGE = 'geometry-web/framing_template_bridge.inc'
COMPILE_SECONDS = 360  # H2 series outer compile gate; stricter than binaries.py.
TEST_SECONDS = 60
MUTANTS = (
    dict(name='X5_NATIVE_DROP_FORMAL_RC_FINISH',
         needle='if(c->rc_column){uint32_t ids[WOOD_RC_COLUMNS_MAX];',
         replacement='if(false){uint32_t ids[WOOD_RC_COLUMNS_MAX];',
         test='test_X5_N02_every_member_g_oracle_and_native_vertices',
         assertion='X5_NATIVE_COMPLETE_COLUMN', item='W-C1 D41',
         claim='Removing the explicit typed RC finish obstacle set prevents the complete native column candidate; it does not produce a partial success.'),
    dict(name='X5_NATIVE_DROP_COLUMN_X_MATCH',
         needle='lo[0]!=column[0]||', replacement='',
         test='test_X5_N05_source_and_context_corruption_refuse_zero_write',
         assertion='X5_SOURCE_CONTEXT_EARLY_GUARD', item='W-C1 source',
         claim='Removing the selected native column X endpoint equality is detected by the early-source-code assertion.'),
    dict(name='X5_NATIVE_DROP_GLOBAL_MAIN_BEARING',
         needle='if(!wood_flat_width_enough(low,x.num,x.den)||!wood_flat_width_enough(high,x.num,x.den)){ /* X5_G_GLOBAL_MAIN_BEARING */',
         replacement='if(false){ /* X5_G_GLOBAL_MAIN_BEARING */',
         test='test_X5_N14_global_main_bearing_guard_without_seams',
         assertion='X5_G_GLOBAL_MAIN_BEARING_NO_VACUOUS_SUPPORT', item='W-C5',
         claim='The original G global bearing policy remains mandatory on a small face without effective seams.'),
    dict(name='X5_NATIVE_B6_LAYER_SCOPE_DETAIL_DROPPED',
         needle='c->detail="COLUMN_LAYER_SCOPE";', replacement=';',
         test='test_X5_N06_r41_layer_scope_and_main_conflict_codes',
         assertion='X5_R41_PANEL_ONLY_LAYER_SCOPE', item='B6/B8',
         claim='W-C1 para 3: panel-only or touch-only columns must carry detail COLUMN_LAYER_SCOPE.'),
    dict(name='X5_NATIVE_B1_MAIN_CONFLICT_RECLASSIFIED',
         needle='c->failure_code="MAIN_COLUMN_CONFLICT";c->detail=c->rc.detail;framing_template_rc_diagnostic(c,w);',
         replacement='c->failure_code="UNSUPPORTED_SCOPE";c->detail=c->rc.detail;framing_template_rc_diagnostic(c,w);',
         test='test_X5_N06c_main_conflict_lists_w_c4_items',
         assertion='X5_W_C4_CODE_DETAIL', item='B1',
         claim='W-C8: a main through a column is MAIN_COLUMN_CONFLICT; reclassifying it as scope is detected.'),
    dict(name='X5_NATIVE_B8_DETAIL_NOT_ON_WIRE',
         needle='fputs(",\\"detail\\":",stdout);if(c->detail)js_string(c->detail);else fputs("null",stdout);',
         replacement='',
         test='test_X5_E02_short_side_equal_accepted',
         assertion='X5_SHORT_SIDE_DETAIL', item='B6/B8',
         claim='The failure reply must carry the W-C6 detail field.'),
    dict(name='X5_NATIVE_B13_SOURCE_KEY_TOTAL',
         needle='snprintf(want,sizeof want,"[[\\"c%u:%s\\",0,1]]"',
         replacement='snprintf(want,sizeof want,"[[\\"c%u:%s\\",0,2]]"',
         test='test_X5_N02_every_member_g_oracle_and_native_vertices',
         assertion='X5_NATIVE_COMPLETE_COLUMN', item='B13',
         claim='Column edges are anchored only on the exact R41 full source key (segment 0, total 1).'),
    dict(name='X5_NATIVE_A10_UNSELECTED_RC_SKIPPED',
         needle='if(face&&(timber||panel)) /* H2_COLUMN_RC_ZERO_INTERSECTION',
         replacement='if(false&&face&&(timber||panel)) /* H2_COLUMN_RC_ZERO_INTERSECTION',
         test='test_X5_N07b_non_interior_unselected_rc_is_not_skipped',
         assertion='X5_WALL_RC_NOT_SKIPPED', item='A10',
         claim='An unselected wall-touching RC that cuts the layers is refused by scope, not left to a later native reason.'),
    dict(name='X5_NATIVE_B19_X_OVER_WIDTH',
         needle='if(c->x>c->parameters.width) /* X5_G_PARAMETER_DOMAIN',
         replacement='if(false) /* X5_G_PARAMETER_DOMAIN',
         test='test_X5_N12_g_parameter_domain_even_without_effective_seams',
         assertion='X5_G_PARAMETER_DOMAIN_REASON', item='B19',
         claim='Without the X<=A guard the case is still refused, but as POLICY_RULE_CONFLICT; the guard keeps it a named scope refusal.'),
    dict(name='X5_NATIVE_NO_ROOM_NEXT_STEP_DROPPED',
         needle='重疊區 %c=%lld 至 %lld、%c=%lld 至 %lld；請確認 R13 柱紀錄的位置與尺寸；本版本不移柱、不截短、不共用。"',
         replacement='重疊區 %c=%lld 至 %lld、%c=%lld 至 %lld。"',
         test='test_X5_E01_wall_proximity_both_axes',
         assertion='X5_USER_MESSAGE_NO_ROOM_NEXT_STEP', item='UI-MSG',
         claim='A no-room refusal tells the user what to check next, not only the code.'),
    dict(name='X5_NATIVE_B9_SECOND_COLUMN_DROPPED',
         needle='c->column_count=(size_t)count;', replacement='c->column_count=count?1:0;',
         test='test_X5_M01_two_disjoint_columns_complete',
         assertion='X5_TWO_COLUMNS_COMPLETE', item='B9',
         claim='Every explicitly selected disjoint column is used; dropping one is detected.'),
    # w596fix: review N1-N6, R10, R12 and the B1 message.
    dict(name='X5_NATIVE_B1_MESSAGE_CUT_AT_ENGINE_BUFFER',
         needle='char full[sizeof c->plan_message];', replacement='char full[sizeof g_engineering_error];',
         test='test_X5_N06b_timber_layer_only_column_is_independent',
         assertion='X5_B1_USER_MESSAGE_COLUMN_GAP_LIMIT_NEXT_STEP', item='B1',
         claim='The B1 refusal names the column, the gap, the limit and the next step; cutting it at the 256-byte engine buffer is detected.'),
    dict(name='X5_NATIVE_N1_OVERLAP_READ_AS_NEAR',
         needle='snprintf(what,sizeof what,"%s",is->have>0?"離牆太近":"料帶與牆邊料重疊");',
         replacement='snprintf(what,sizeof what,"%s","離牆太近");',
         test='test_X5_E01b_wall_overlap_reports_zero_not_negative',
         assertion='X5_N1_MESSAGE_NAMES_OVERLAP', item='N1',
         claim='W-C6: an overlap with the wall member is reported as an overlap with 0 mm available.'),
    dict(name='X5_NATIVE_N3_SEARCH_RANGE_DROPPED',
         needle='printf(",\\"search\\":{', replacement='if(0)printf(",\\"search\\":{',
         test='test_X5_N17_preview_lists_executed_search_range',
         assertion='X5_N3_SEARCH_RANGE_IS_THE_SELECTED_LAYOUT', item='N3',
         claim='W-C7: the preview lists the executed search range (none; the one selected layout).'),
    dict(name='X5_NATIVE_N4_EXISTING_NAMES_BEAM_TEMPLATE',
         needle='if(c->rc_column)return eng_fail("沿用既有鋪排只適用', replacement='if(false)return eng_fail("沿用既有鋪排只適用',
         test='test_X5_K01_no_existing_host_so_no_member_to_keep',
         assertion='X5_N4_EXISTING_NAMES_THIS_TEMPLATE', item='N4',
         claim='The existing-layout refusal names this template, not flat-ceiling/7.'),
    dict(name='X5_NATIVE_N5_COMPOSITE_DETAIL_DROPPED',
         needle='c->failure_code="UNSUPPORTED_SCOPE";c->detail="COMPOSITE_RC_BOUNDARY";',
         replacement='c->failure_code="UNSUPPORTED_SCOPE";c->detail=NULL;c->diagnostic[0]=0;',
         test='test_X5_N16_column_touching_beam_or_hole_is_composite',
         assertion='X5_N5_COMPOSITE_DETAIL', item='N5',
         claim='W-C1 para 2: a column touching a beam or an original hole carries COMPOSITE_RC_BOUNDARY.'),
    # w2-g596n6: N6 reads the keys from the host the ordinary chain already
    # builds and validates (geo314 I24 inventory stays at two validations).
    dict(name='X5_NATIVE_N6_WALL_KEY_DROPPED',
         needle='if(no_room){framing_template_rc_wall_keys(w,c);ok=false;goto done;}',
         replacement='if(no_room){ok=false;goto done;}',
         test='test_X5_E01_wall_proximity_both_axes',
         assertion='X5_N6_WALL_SIDE_R41_OUTER_KEY', item='N6',
         claim='W-C6: the wall side of a no-room item names its R41 outer-ring key.'),
    dict(name='X5_NATIVE_N6_KEY_BEFORE_SHARED_VALIDATION',
         needle='if(!(ok=world_revalidate(w)))goto done;\n        if(no_room){framing_template_rc_wall_keys(w,c);ok=false;goto done;}',
         replacement='if(no_room){framing_template_rc_wall_keys(w,c);ok=false;goto done;}\n        if(!(ok=world_revalidate(w)))goto done;',
         test='test_X5_E01_wall_proximity_both_axes',
         assertion='X5_N6_WALL_SIDE_R41_OUTER_KEY', item='N6',
         claim='W-C6: the outer-ring key needs the R41 host the existing validation step rebuilds; read before it, the key is null.'),
    dict(name='X5_NATIVE_N6_DONE_FINALIZE_DROPPED',
         needle='    if(no_room){ /* Diagnostic only:', replacement='    if(0){ /* Diagnostic only:',
         test='test_X5_E01_wall_proximity_both_axes',
         assertion='X5_WALL_NO_ROOM', item='N6',
         claim='W-C6/W-C8: sharing the validation step does not change the refusal code; it stays COLUMN_EDGE_NO_ROOM.'),
    dict(name='X5_NATIVE_R10_SUPPLIED_ROWS_EMPTIED',
         needle='for(size_t i=0;i<c->rc.supplied_count;++i){const WoodRcSupplied *sp=&c->rc.supplied[i];\n            printf(',
         replacement='for(size_t i=0;i<0;++i){const WoodRcSupplied *sp=&c->rc.supplied[i];\n            printf(',
         test='test_X5_N18_preview_lists_supplied_rows',
         assertion='X5_R10_PREVIEW_SUPPLIED_ROW', item='R10',
         claim='W-C7: rows supplied by a column edge are listed in the native preview.'),
    dict(name='X5_NATIVE_R12_ZERO_VOLUME_AS_LAYER_SCOPE',
         needle='if(!face||(!timber&&!panel&&!(view.q[0]==top||view.q[1]==t)))', replacement='if(!face)',
         test='test_X5_N19_selected_zero_volume_column_is_not_layer_scope',
         assertion='X5_R12_ZERO_VOLUME_NOT_LAYER_SCOPE', item='R12',
         claim='W-C1: a selected column with no volume in either layer is not reclassified as COLUMN_LAYER_SCOPE.'),
    # w596fu: review 2 survivors (M03, M05, M18), N5a/N5h, key shape, B1 message.
    dict(name='X5_NATIVE_B1_U_AXIS_SPAN_EXCLUDED', file='geometry-templates/woodworking/native/flat_ceiling_rc_column.h',
         needle='if(c&&columns[central].panel_cut){ /* the column cuts the panel',
         replacement='if(c&&(columns[central].panel_cut||b==0)){ /* the column cuts the panel',
         test='test_X5_N06e_timber_only_column_gap_along_u',
         assertion='X5_B1_U_TIMBER_ONLY_GAP_REFUSED', item='B1 (w596rev2 M03)',
         claim='W-C5: the run under a timber-layer-only column is checked with the board length along u as well as along v.'),
    dict(name='X5_NATIVE_N5_COMMON_LAYER_DROPPED',
         needle='if(!(timber||panel)||!((timber&&other_timber)||(panel&&other_panel))||!wood_flat_rc_column_touch(column,other))return false;',
         replacement='if(!(timber||panel)||!wood_flat_rc_column_touch(column,other))return false;',
         test='test_X5_N16b_composite_needs_a_common_layer',
         assertion='X5_N5_COMMON_LAYER_REQUIRED', item='N5 (w596rev2 M05)',
         claim='W-C1 para 3: a mixed hole forms only within one layer; no common layer is not COMPOSITE_RC_BOUNDARY.'),
    dict(name='X5_NATIVE_N3_SEARCH_CORNER_UV_SWAPPED',
         needle='c->parameters.start_max[0]?"max":"min",c->parameters.start_max[1]?"max":"min",c->parameters.length_axis?',
         replacement='c->parameters.start_max[1]?"max":"min",c->parameters.start_max[0]?"max":"min",c->parameters.length_axis?',
         test='test_X5_N17_preview_lists_executed_search_range',
         assertion='X5_N3_SEARCH_RANGE_IS_THE_SELECTED_LAYOUT', item='N3 (w596rev2 M18)',
         claim='W-C7: the listed corner is the selected one; its u and v parts are not swapped.'),
    dict(name='X5_NATIVE_N5A_UNSELECTED_COLUMN_NOT_COMPOSITE',
         needle='for(size_t k=0;k<c->column_count;++k)if(seen[k]&&',
         replacement='for(size_t k=0;k<c->column_count;++k)if(kind&&seen[k]&&',
         test='test_X5_N16c_unselected_column_touching_selected_column_is_composite',
         assertion='X5_N5A_COLUMN_COLUMN_COMPOSITE', item='N5a',
         claim='W-C1 para 2: an unselected column touching a selected column in a common layer is COMPOSITE_RC_BOUNDARY.'),
    dict(name='X5_NATIVE_N5A_WORLD_ORDER_DECIDES',
         needle='if(!kind&&(pass==0)!=(selected>=0))continue;', replacement='if(!kind&&pass==1)continue;',
         test='test_X5_N16c_unselected_column_touching_selected_column_is_composite',
         assertion='X5_N5A_COLUMN_COLUMN_COMPOSITE', item='N5a',
         claim='The COMPOSITE naming does not depend on the World order of the two columns.'),
    dict(name='X5_NATIVE_N5H_HOLE_UNSELECTED_COLUMN_SKIPPED',
         needle='if(!face||!(timber||panel))continue; /* the same effective-RC test as the scope pass */',
         replacement='continue; /* the same effective-RC test as the scope pass */',
         test='test_X5_N16_column_touching_beam_or_hole_is_composite',
         assertion='X5_N5_COMPOSITE_DETAIL', item='N5h',
         claim='W-C1 para 2: an original hole meeting an unselected effective column is COMPOSITE_RC_BOUNDARY.'),
    dict(name='X5_NATIVE_HOLE_NAMED_BY_SEQUENCE',
         needle='snprintf(json+nj,sizeof json-nj,"%s\\"h%zue%zu\\"",named?",":"",hole,e);',
         replacement='snprintf(json+nj,sizeof json-nj,"%s\\"h%zu\\"",named?",":"",hole);',
         test='test_X5_N16_column_touching_beam_or_hole_is_composite',
         assertion='X5_N5_TWO_TYPED_SOURCES', item='key shape',
         claim='W-C1/W-C6: the hole is named by its R41 source names h<i>e<j>, not a bare hole sequence number.'),
    dict(name='X5_NATIVE_HOLE_POINT_EDGES_LISTED',
         needle='if(positive&&cut[2]-cut[0]+cut[3]-cut[1]<=0)continue;', replacement=';',
         test='test_X5_N16_column_touching_beam_or_hole_is_composite',
         assertion='X5_N5_TWO_TYPED_SOURCES', item='key shape',
         claim='Hole edges with positive-length contact are named; edges meeting only at a point are named only for a point contact.'),
    dict(name='X5_NATIVE_KEY_SHAPE_SIDE_SINGLE_TRIPLE',
         needle='RCD("\\"side\\":\\"%s\\",\\"sourceKey\\":[[\\"c%u:%s\\",0,1]],",',
         replacement='RCD("\\"side\\":\\"%s\\",\\"sideKey\\":[\\"c%u:%s\\",0,1],",',
         test='test_X5_N06d_main_grazing_column_edge_member',
         assertion='X5_W_C4_SIDE_KEY', item='key shape',
         claim='The column side carries the complete R41 key form, the same as the wall side.'),
    dict(name='X5_NATIVE_KEY_SHAPE_OTHER_SINGLE_TRIPLE',
         needle='RCD(",\\"sourceKey\\":[[\\"c%u:%s\\",0,1]]",c->columns[is->other].id',
         replacement='RCD(",\\"sideKey\\":[\\"c%u:%s\\",0,1]",c->columns[is->other].id',
         test='test_X5_M02_aligned_columns_no_room',
         assertion='X5_KEY_SHAPE_BOTH_SIDES_FULL_R41_KEY', item='key shape',
         claim="The other column's edge side carries the complete R41 key form."),
    dict(name='X5_NATIVE_KEY_SHAPE_PREVIEW_SINGLE_TRIPLE',
         needle='\\"sourceKey\\":[[\\"c%u:%s\\",0,1]]}",first?"":",",i,',
         replacement='\\"sourceKey\\":[\\"c%u:%s\\",0,1]}",first?"":",",i,',
         test='test_X5_N06b_timber_layer_only_column_is_independent',
         assertion='X5_KEY_SHAPE_PREVIEW_EDGE_FULL_R41_KEY', item='key shape',
         claim="A preview edge's sourceKey is the complete R41 key its at-face reference uses."),
    dict(name='X5_NATIVE_B1_DIRECTION_HINT_ALWAYS',
         needle='else if(across<=(long long)is->need)', replacement='else if(true)',
         test='test_X5_N06f_b1_message_once_and_direction_hint_only_when_it_helps',
         assertion='X5_B1_NO_USELESS_DIRECTION_HINT', item='B1 message',
         claim='Changing the board length direction is not suggested when the column exceeds the limit both ways.'),
    dict(name='X5_NATIVE_B1_DIRECTION_HINT_NEVER',
         needle='else if(across<=(long long)is->need)', replacement='else if(false)',
         test='test_X5_N06f_b1_message_once_and_direction_hint_only_when_it_helps',
         assertion='X5_B1_DIRECTION_HINT_WHEN_IT_HELPS', item='B1 message',
         claim='When the other side is within the limit the direction change is offered.'),
    dict(name='X5_NATIVE_B1_MESSAGE_REPEATS_REASON',
         needle='"柱 c%u：%c=%lld 至 %lld 沒有角材', replacement='"柱 c%u 只在角材層：%c=%lld 至 %lld 沒有角材',
         test='test_X5_N06f_b1_message_once_and_direction_hint_only_when_it_helps',
         assertion='X5_B1_MESSAGE_NO_REPEATED_CLAUSE', item='B1 message',
         claim='The B1 message states each clause once.'),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def recorded(command, cwd, directory, prefix, timeout, env=None):
    environment = dict(os.environ if env is None else env)
    begin = time.monotonic(); process = subprocess.Popen(command, cwd=cwd, env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True; os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
    (directory/(prefix+'.stdout')).write_bytes(stdout)
    (directory/(prefix+'.stderr')).write_bytes(stderr)
    result = dict(command=command, cwd=str(cwd), env={key:environment[key] for key in ('PATH','CC','PYTHON','PYTHONDONTWRITEBYTECODE','TMPDIR','GEOMETRY_TEST_BRIDGE','GEOMETRY_FRAMING_RECEIPTS') if key in environment}, exit=process.returncode,
                  timedOut=timed_out, timeoutSeconds=timeout,
                  seconds=round(time.monotonic()-begin,3),
                  stdoutFile=prefix+'.stdout', stderrFile=prefix+'.stderr',
                  stdoutSha256=digest(stdout), stderrSha256=digest(stderr))
    (directory/(prefix+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    return result, stdout.decode(errors='replace'), stderr.decode(errors='replace')


def source_closure(directory):
    command = [os.environ.get('CC','cc'), '-std=c11', '-MM', 'geometry-web/web_bridge.c']
    result, stdout, stderr = recorded(command,ROOT,directory,'dependency',60)
    if result['timedOut'] or result['exit']:
        raise RuntimeError('X5_NATIVE_DEPENDENCY_INFRA_FAILURE: '+stderr)
    paths = set()
    for word in shlex.split(stdout.replace('\\\n',' ').split(':',1)[1]):
        path = (ROOT/word).resolve(); relative = path.relative_to(ROOT)
        paths.add(str(relative))
    runtime = {
        'tests/test_framing_template_rc_column.py', 'tests/test_framing_template.py',
        'tests/test_timber_edit.py', 'tests/fixtures/r03_rc_column_input.cjs',
        'tests/r03_rc_column_oracle/api.py', 'tests/r03_rc_column_oracle/reference_adapter.py',
        'tests/r03_rc_column_oracle/obstacle_oracle.py', 'tests/r03_rc_column_oracle/obstacle_check.py',
        'tests/r03_rc_column_oracle/fixtures.py',
        'geometry-core/framing-template/oracle/framing_oracle.py',
        'geometry-web/framing_template_transport.py',
        'tests/diagnostics/r03_rc_column_native_withdrawals.py',
    }
    pending = ['tests/fixtures/r03_rc_column_input.cjs']; visited = set()
    while pending:
        relative = pending.pop()
        if relative in visited:
            continue
        visited.add(relative); runtime.add(relative)
        for request in re.findall(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", (ROOT/relative).read_text()):
            if request.startswith('.'):
                path = ((ROOT/relative).parent/request).resolve()
                if not path.is_file():
                    raise RuntimeError('X5_NATIVE_RUNTIME_CLOSURE_MISSING: '+str(path))
                pending.append(str(path.relative_to(ROOT)))
    paths |= runtime
    contents = {path:(ROOT/path).read_bytes() for path in sorted(paths)}
    manifest = [dict(path=path,bytes=len(data),sha256=digest(data),
                     role='runtime' if path in runtime else 'compiler-include')
                for path,data in contents.items()]
    for path,data in contents.items():
        if (ROOT/path).read_bytes() != data:
            raise RuntimeError('X5_NATIVE_SNAPSHOT_CHANGED_DURING_READ: '+path)
    (directory/'source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return contents, manifest


def phase(directory, contents, bridge, test, reuse=None, path=BRIDGE):
    directory.mkdir(parents=True); tree=directory/'source'; tree.mkdir()
    for relative,data in contents.items():
        target=tree/relative; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(bridge if relative==path else data)
    binary=directory/'bridge'
    if reuse is None:
        command=[os.environ.get('CC','cc'),'-std=c11','-O2','geometry-web/web_bridge.c','-o',str(binary),'-lm']
        compilation,_,stderr=recorded(command,tree,directory,'compile',COMPILE_SECONDS)
        if compilation['timedOut'] or compilation['exit']:
            raise RuntimeError('X5_NATIVE_COMPILE_INFRA_FAILURE: '+stderr)
    else:
        old_directory, old_phase, compiler_paths = reuse
        for relative in compiler_paths:
            expected = bridge if relative==path else contents[relative]
            if (old_directory/'source'/relative).read_bytes()!=expected:
                raise RuntimeError('X5_NATIVE_REUSE_SOURCE_MISMATCH: '+relative)
        old_binary=old_directory/'bridge'
        if digest(old_binary.read_bytes())!=old_phase['binarySha256']:
            raise RuntimeError('X5_NATIVE_REUSE_BINARY_MISMATCH')
        if old_phase['compile']['exit'] or old_phase['compile']['timedOut']:
            raise RuntimeError('X5_NATIVE_REUSE_ORIGINAL_COMPILE_NOT_GREEN')
        shutil.copy2(old_binary,binary)
        compilation=dict(reused=True,originDirectory=str(old_directory),
                         originCompile=old_phase['compile'],
                         originCompileReceiptSha256=digest((old_directory/'compile.json').read_bytes()),
                         binarySha256=digest(binary.read_bytes()),
                         matchedCompilerSourceFiles=len(compiler_paths))
        (directory/'compile-reuse.json').write_text(json.dumps(compilation,indent=2)+'\n')
    env=dict(os.environ,GEOMETRY_TEST_BRIDGE=str(binary),
             GEOMETRY_FRAMING_RECEIPTS=str(directory/'receipts'))
    command=[sys.executable,'-B','-m','unittest','-v',
             'test_framing_template_rc_column.FramingRcColumnNative.'+test]
    run,stdout,stderr=recorded(command,tree/'tests',directory,'test',TEST_SECONDS,env)
    return dict(compile=compilation,test=run,binarySha256=digest(binary.read_bytes()),
                file=path, bridgeSha256=digest(bridge), stdout=stdout,stderr=stderr)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--only',action='append')
    parser.add_argument('--reuse-compiled',type=Path,
                        help='Reuse earlier phase binaries only after exact compiler-input and binary hash checks; keep earlier evidence unchanged.')
    args=parser.parse_args(); args.out=args.out.resolve(); args.out.mkdir(parents=True)
    contents,manifest=source_closure(args.out); original=contents[BRIDGE]
    previous=None; reuse_report=None
    compiler_paths={row['path'] for row in manifest if row['role']=='compiler-include'}
    if args.reuse_compiled:
        args.reuse_compiled=args.reuse_compiled.resolve()
        previous=json.loads((args.reuse_compiled/'summary.json').read_text())
        old_manifest=json.loads((args.reuse_compiled/'source-manifest.json').read_text())
        old_by_path={row['path']:row for row in old_manifest}
        if previous['originalBridgeSha256']!=digest(original):
            raise RuntimeError('X5_NATIVE_REUSE_PRODUCT_CHANGED')
        old_compiler={row['path'] for row in old_manifest if row['role']=='compiler-include'}
        if compiler_paths!=old_compiler or any(digest(contents[p])!=old_by_path[p]['sha256'] for p in compiler_paths):
            raise RuntimeError('X5_NATIVE_REUSE_COMPILER_CLOSURE_CHANGED')
        runtime_changes=[dict(path=row['path'],previousSha256=old_by_path.get(row['path'],{}).get('sha256'),
                              currentSha256=row['sha256']) for row in manifest
                         if row['role']=='runtime' and old_by_path.get(row['path'],{}).get('sha256')!=row['sha256']]
        reuse_report=dict(originDirectory=str(args.reuse_compiled),
                          originSummarySha256=digest((args.reuse_compiled/'summary.json').read_bytes()),
                          originManifestSha256=digest((args.reuse_compiled/'source-manifest.json').read_bytes()),
                          compilerInputsUnchanged=True,runtimeChanges=runtime_changes)
    report=[]
    for mutant in MUTANTS:
        if args.only and mutant['name'] not in args.only:
            continue
        needle=mutant['needle']; path=mutant.get('file',BRIDGE)  # w596fu: a W header withdrawal runs the same native test
        text=contents[path].decode('utf-8')
        if text.count(needle)!=1:
            raise AssertionError('X5_NATIVE_WITHDRAWAL_TARGET_NOT_UNIQUE: '+mutant['name'])
        changed=text.replace(needle,mutant['replacement']).encode('utf-8'); phases=[]
        for name,bridge in (('baseline',contents[path]),('withdrawn',changed),('restored',contents[path])):
            print(mutant['name']+' '+name+' start',flush=True)
            reuse=None
            if previous:
                old_row=next(row for row in previous['withdrawals'] if row['name']==mutant['name'])
                old_phase=next(row for row in old_row['phases'] if row['phase']==name)
                reuse=(args.reuse_compiled/mutant['name']/name,old_phase,compiler_paths)
            result=phase(args.out/mutant['name']/name,contents,bridge,mutant['test'],reuse,path); result['phase']=name
            code=result['test']['exit']; stderr=result['stderr']
            if result['test']['timedOut'] or code<0 or 'ERROR:' in stderr or 'skipped=' in stderr:
                raise RuntimeError('X5_NATIVE_TEST_INFRA_FAILURE: '+json.dumps(result,ensure_ascii=False))
            if name=='withdrawn':
                if code!=1 or mutant['assertion'] not in stderr or 'FAILED (failures=' not in stderr:
                    raise AssertionError('X5_NATIVE_NOT_TARGET_ASSERTION_KILL: '+json.dumps(result,ensure_ascii=False))
            elif code or not re.search(r'\nOK\s*$',stderr):
                raise AssertionError('X5_NATIVE_BASELINE_OR_RESTORE_NOT_GREEN: '+json.dumps(result,ensure_ascii=False))
            phases.append(result); print(mutant['name']+' '+name+' exit '+str(code),flush=True)
        row=dict(name=mutant['name'],assertion=mutant['assertion'],claim=mutant['claim'],
                 exits=[p['test']['exit'] for p in phases],phases=phases)
        report.append(row)
        (args.out/mutant['name']/'summary.json').write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n')
    summary=dict(schema='x5-column-native-withdrawals/1',sourceManifestSha256=digest((args.out/'source-manifest.json').read_bytes()),
                 originalBridgeSha256=digest(original),sourceCount=len(manifest),withdrawals=report,
                 acceptance=False,sharedBinaryDirectoryUsed=False,
                 reusedCompilation=reuse_report,
                 limits=dict(compileSeconds=COMPILE_SECONDS,testSeconds=TEST_SECONDS))
    (args.out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(sourceCount=len(manifest),withdrawals=[{k:r[k] for k in ('name','assertion','exits','claim')} for r in report]),ensure_ascii=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
