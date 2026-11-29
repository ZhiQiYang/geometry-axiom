#!/usr/bin/env python3
"""issue #381 diagnostic: bucket gdb backtrace samples (gdbsample.py output) into the cost classes
named by the second design (graph / collector / strip / DTO+pair validation / World copy / other).

usage: cat_stacks.py <stacks.txt>
Each busy sample is attributed by its innermost non-libc frame (libc mem*/malloc/free are charged to
their caller).  Also prints inclusive shares for a few named functions.
"""
import re, sys, collections
LIBC = re.compile(r'^(__mem|mem|_int_|malloc|free|calloc|realloc|brk|__brk|sbrk|__sbrk|systrim|__GI_|__libc_|unlink_chunk|sysmalloc|__default_morecore|tcache|alloc_perturb|_IO_|__strchrnul)')
CLASSES = [
    ('graph: source nodes/edges/depend hints/alloc+free', re.compile(r'^(geo_source_|geo_eval_(depend_hint|node_at|clear|destroy)|geo_eval_source$)')),
    ('strip: geo_strip_intervals and rect/region kernel', re.compile(r'^(geo_strip_intervals|geo_rect_|geo_region_)')),
    ('collector: contact facts/stop index/coverage/sources', re.compile(r'^(contact_|wood_contact_|reference_contact_facts|app_contact_|wood_stop_|app_fs_obstacle_box|sp_json_rect)')),
    ('DTO reads + final pairwise validation', re.compile(r'^(reference_member_|app_member_reference|app_anchor_memo|app_footprint_memo|app_validation_|wood_world_validate_members|reference_check_all|reference_host_read|app_placement_|wd_|reference_eval_|app_grid_host_value|reference_source|reference_rebuild|reference_place|wood_member_|reference_compute|resolve_auto_span|collect_stop_faces)')),
    ('World copy/compare/hash, candidate & history plumbing', re.compile(r'^(app_candidate_|geo_candidate_|app_history_|history_record|world_definitions_equal|app_world_candidate_|app_scene_candidate_|cmd_|main$|feed_line|apply_)')),
]
txt = open(sys.argv[1]).read()
busy = []
for block in txt.strip().split('\n\n'):
    fr = [m.group(1) for m in (re.match(r'#\d+\s+(?:0x[0-9a-f]+ in )?([^\s(]+)', l) for l in block.splitlines()) if m]
    if fr and not any(f in ('read', '__GI___libc_read', '__read_nocancel', 'fgets', '_IO_fgets') for f in fr[:6]):
        busy.append(fr)
N = len(busy)
cnt = collections.Counter(); other = collections.Counter()
for s in busy:
    k = next((f for f in s if not LIBC.match(f)), s[0])
    c = next((name for name, rx in CLASSES if rx.match(k)), None)
    cnt[c or 'other'] += 1
    if not c: other[k] += 1
print('busy samples %d' % N)
for name, c in cnt.most_common():
    print('  %5.1f%%  %4d  %s' % (100.0 * c / N, c, name))
print('  other, top frames: ' + ', '.join('%s %d' % kv for kv in other.most_common(8)))
print('inclusive:')
for f in sys.argv[2:] or ['geo_strip_intervals', 'wood_member_resolve_span', 'resolve_auto_span', 'geo_eval_clear', 'app_candidate_destroy',
                          'wood_contact_collect_stops', 'contact_face_index_build', 'geo_eval_depend_hint', 'geo_source_edge', 'geo_source_node',
                          'app_candidate_capture_snapshot', 'app_history_record', 'reference_member_footprint', 'app_footprint_memo_read']:
    c = sum(1 for s in busy if f in s)
    print('  %5.1f%%  %4d  %s' % (100.0 * c / N, c, f))
