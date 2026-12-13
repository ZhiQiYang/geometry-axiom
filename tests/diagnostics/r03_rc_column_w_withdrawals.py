#!/usr/bin/env python3
"""Named 0/1/0 checks of actual C W source in isolated include trees.

Each withdrawn executable must compile and run, then fail the independent-G
member assertion. Import, compile, timeout, signal and non-target failures do
not count as kills. No working-tree source or frozen oracle is modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from r03_rc_column_w import (
    ROOT, HEADER, assert_same, canonical, compile_probe, evaluate, frozen_cases, probe,
)

PARENT = 'geometry-templates/woodworking/native/'
TEST = 'test_framing_template_rc_column_w'
# (name, needle, replacement, unittest method, marker that must kill it, B item)
MUTANTS = (
    ('X5_W_B1_MAIN_THROUGH_COLUMN_NOT_RC_COLUMN',
     'if(wood_flat_rc_column_overlap(m->rect,columns[k].rect)){\n                WoodRcIssue *is=wood_flat_rc_issue(info,"RC_COLUMN"',
     'if(false){\n                WoodRcIssue *is=wood_flat_rc_issue(info,"RC_COLUMN"',
     'test_main_crossing_is_main_column_conflict_never_split', 'X5_W_C4_CODE_DETAIL', 'B1'),
    ('X5_W_B24_GRAZING_EDGE_MEMBER_UNCHECKED',
     'for(int e=0;e<4;++e)if(wood_flat_rc_column_overlap(m->rect,edges[k][e])){',
     'for(int e=0;e<4;++e)if(false){',
     'test_main_grazing_edge_member_is_main_column_conflict', 'X5_W_C4_EDGE_MEMBER', 'B24'),
    ('X5_W_B3_WALL_OVERLAP_UNCHECKED',
     'if((m->kind!=0&&m->kind!=2)||!wood_flat_rc_column_overlap(r,m->rect))continue;',
     'if(true)continue;',
     'test_wall_proximity_no_room_and_tangent', 'X5_W_C6_NO_ROOM', 'B2/B3'),
    ('X5_W_B4_TANGENT_COUNTED_AS_COLLISION',
     'if((m->kind!=0&&m->kind!=2)||!wood_flat_rc_column_overlap(r,m->rect))continue;',
     'if((m->kind!=0&&m->kind!=2)||!wood_flat_rc_column_touch(r,m->rect))continue;',
     'test_wall_proximity_no_room_and_tangent', 'X5_W_TANGENT_ZERO_AREA_OK', 'B4'),
    ('X5_W_B5_SUPPLIED_ROW_REPLACED',
     '                        continue;\n                    }\n                }\n                if(!wood_flat_add_ab(p,source?4:3',
     '                        ;\n                    }\n                }\n                if(!wood_flat_add_ab(p,source?4:3',
     'test_cap_over_mark_row_supplies_it_without_moving_marks', 'X5_W_COMPLETE_COLUMN_AVAILABLE', 'B5'),
    ('X5_W_B6_SHORT_SIDE_EQUAL_REFUSED',
     'if(length<w){', 'if(length<=w){',
     'test_narrow_strip_gets_no_sliver_and_short_side_is_scope', 'X5_W_COMPLETE_COLUMN_AVAILABLE', 'B6'),
    ('X5_W_B9_TOUCHING_NOT_COMPOSITE',
     'if(wood_flat_rc_column_touch(columns[k].rect,columns[q].rect)){',
     'if(wood_flat_rc_column_overlap(columns[k].rect,columns[q].rect)){',
     'test_multi_column_domain', 'X5_W_TOUCHING', 'B9'),
    ('X5_W_B12_PERPENDICULAR_BEFORE_PARALLEL',
     'for(int e=pass*2;e<pass*2+2;++e)', 'for(int e=(1-pass)*2;e<(1-pass)*2+2;++e)',
     'test_multi_column_domain', 'X5_W_C3_PARALLEL_BEFORE_PERPENDICULAR', 'B12'),
    ('X5_W_SHORTEN_PARALLEL_SIDE',
     'r[0][a]=c[a]-w;r[0][a+2]=c[a];r[0][b]=bounds[b]+w;r[0][b+2]=bounds[b+2]-w;',
     'r[0][a]=c[a]-w;r[0][a+2]=c[a];r[0][b]=bounds[b]+w;r[0][b+2]=bounds[b+2]-w-1;',
     'test_literal_74_rows_and_immutable_policy', 'X5_W_G_EVERY_MEMBER', 'W-C3'),
    ('X5_W_SHIFT_SECONDARY_ROW',
     'wood_flat_add_ab(p,source?4:3,a,a,low,bottom,high,top,center)',
     'wood_flat_add_ab(p,source?4:3,a,a,low,bottom+1,high,top+1,center+1)',
     'test_literal_74_rows_and_immutable_policy', 'X5_W_G_EVERY_MEMBER', 'W-C5'),
    # w596fix: B1 and the review's still-green withdrawals R03/R05/R06, N1.
    ('X5_W_B1_TIMBER_ONLY_SPAN_EXCLUDED',
     'if(c&&columns[central].panel_cut){ /* the column cuts the panel',
     'if(c){ /* the column cuts the panel',
     'test_timber_only_column_span_is_checked_against_gap_limit', 'X5_W_B1_TIMBER_ONLY_GAP_OVER_LIMIT_REFUSED', 'B1'),
    ('X5_W_R03_MAIN_TANGENT_COUNTED_AS_RC_COLUMN',
     'if(wood_flat_rc_column_overlap(m->rect,columns[k].rect)){\n                WoodRcIssue *is=wood_flat_rc_issue(info,"RC_COLUMN"',
     'if(wood_flat_rc_column_touch(m->rect,columns[k].rect)){\n                WoodRcIssue *is=wood_flat_rc_issue(info,"RC_COLUMN"',
     'test_main_tangent_to_column_is_not_rc_column', 'X5_W_R03_TANGENT_COLUMN_NOT_RC_COLUMN', 'R03'),
    ('X5_W_R05_PANEL_CUT_CLAMP_REMOVED',
     '                            if(columns[central].panel_cut){', '                            if(false){',
     'test_one_side_board_at_cut_column_edge', 'X5_W_COMPLETE_COLUMN_AVAILABLE', 'R05'),
    ('X5_W_R06_GAP_LIMIT_M_NOT_M_MINUS_W',
     'const int64_t gap_limit=v->maximum-w;', 'const int64_t gap_limit=v->maximum;',
     'test_gap_limit_is_m_minus_w_not_m', 'X5_W_R06_GAP_351_OVER_M_MINUS_W_REFUSED', 'R06'),
    ('X5_W_N1_WALL_NEGATIVE_AVAILABLE',
     'if(is->have<0)is->have=0; /* N1: overlapping the member', '; /* N1: overlapping the member',
     'test_no_room_available_width_is_never_negative', 'X5_W_N1_WALL_OVERLAP_ZERO', 'N1'),
    ('X5_W_N1_OFFSET_NEGATIVE_AVAILABLE',
     'if(is->have<0)is->have=0; /* N1: offset columns', '; /* N1: offset columns',
     'test_no_room_available_width_is_never_negative', 'X5_W_N1_NO_NEGATIVE_AVAILABLE', 'N1'),
    # w596fu: the second review's surviving "v only" B1 fix (M03).
    ('X5_W_B1_U_AXIS_SPAN_EXCLUDED',
     'if(c&&columns[central].panel_cut){ /* the column cuts the panel',
     'if(c&&(columns[central].panel_cut||b==0)){ /* the column cuts the panel',
     'test_timber_only_column_gap_along_u', 'X5_W_B1_U_TIMBER_ONLY_GAP_OVER_LIMIT_REFUSED', 'B1'),
)


def verify(binary, method):
    sys.path.insert(0, str(ROOT/'tests'))
    import unittest
    module = __import__(TEST)
    module.RcColumnPureW.setUpClass = classmethod(lambda cls: setattr(cls, 'binary', binary))
    suite = unittest.defaultTestLoader.loadTestsFromName('RcColumnPureW.'+method, module)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(suite)
    if result.errors:
        raise RuntimeError('X5_W_VERIFY_NOT_AN_ASSERTION')
    if result.failures:
        raise AssertionError('\n'.join(text for _, text in result.failures))
    print('X5_W_'+method+'_PASS')


def run_one(directory, header, method='test_literal_74_rows_and_immutable_policy'):
    include = directory/'include'
    for name in ('flat_ceiling.h', 'flat_ceiling_jig.h'):
        target = include/PARENT/name; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/PARENT/name).read_bytes())
    if header is not None:
        (include/HEADER).write_text(header)
    binary = compile_probe(directory, include)
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--verify', str(binary), '--method', method]
    environment = dict(os.environ)
    result = subprocess.run(command, capture_output=True, text=True, timeout=30, env=environment)
    (directory/'stdout').write_text(result.stdout); (directory/'stderr').write_text(result.stderr)
    return dict(command=command, cwd=os.getcwd(), env={key:environment[key] for key in ('PATH','CC','PYTHON','PYTHONDONTWRITEBYTECODE','TMPDIR','GEOMETRY_TEST_BRIDGE','GEOMETRY_FRAMING_RECEIPTS') if key in environment}, timeoutSeconds=30,
                exit=result.returncode, stdout=result.stdout, stderr=result.stderr,
                binarySha256=hashlib.sha256(binary.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--verify', type=Path)
    parser.add_argument('--method', default='test_literal_74_rows_and_immutable_policy')
    args = parser.parse_args()
    if args.verify:
        try:
            verify(args.verify, args.method); return 0
        except AssertionError as error:
            print(str(error), file=sys.stderr); return 1
    if args.out is None:
        parser.error('--out is required')
    args.out.mkdir(parents=True, exist_ok=True)
    source = (ROOT/HEADER).read_text(); before = hashlib.sha256((ROOT/HEADER).read_bytes()).hexdigest()
    results = []
    old = args.out/'T-without-product'; old.mkdir()
    old_result = run_one(old, None)
    if old_result['exit'] != 1 or 'X5_W_COMPLETE_COLUMN_AVAILABLE' not in old_result['stderr']:
        raise AssertionError('X5_W_T_NOT_TARGET_RED: '+canonical(old_result))
    for name, needle, replacement, method, marker, item in MUTANTS:
        if source.count(needle) != 1:
            raise AssertionError('X5_W_WITHDRAWAL_TARGET_NOT_UNIQUE: '+name)
        phases = []
        for phase, text in (('baseline', source), ('withdrawn', source.replace(needle,replacement)), ('restored',source)):
            directory = args.out/name/phase; directory.mkdir(parents=True)
            result = run_one(directory,text,method); result['phase']=phase; phases.append(result)
        exits = [item_['exit'] for item_ in phases]
        if exits != [0,1,0] or marker not in phases[1]['stderr']:
            raise AssertionError('X5_W_WITHDRAWAL_NOT_TARGET_010: '+canonical(dict(name=name, phases=phases)))
        results.append(dict(name=name, item=item, test=method, exits=exits, assertion=marker, phases=phases))
    if hashlib.sha256((ROOT/HEADER).read_bytes()).hexdigest() != before:
        raise AssertionError('X5_W_WORKTREE_SOURCE_CHANGED')
    report = dict(schema='x5-column-w-withdrawals/1', productHeaderSha256=before,
                  targetRed=old_result, withdrawals=results, acceptance=False,
                  limitations=['pure W only; native World lifecycle and browser require separate tests'])
    (args.out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(canonical(dict(targetRed=old_result['exit'], withdrawals=[dict(name=r['name'], item=r['item'], exits=r['exits'], assertion=r['assertion']) for r in results])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
