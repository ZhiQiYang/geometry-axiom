"""Prepare exact native mutation anchors; this file does not mutate or execute product code."""
import ast
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'tests'))
AXIOMS = {}
for number, line in enumerate((ROOT/'公理層.md').read_text().splitlines(), 1):
    match = re.match(r'^(?:\*\*)?([DIR]\d+[a-z]?)\s', line)
    if match:
        AXIOMS[match.group(1)] = {'line': number}
ROWS = []

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tests' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def add(clause, file, old, new, tests, reason, *, also=(), patches=None, witness=None, provenance=None):
    patches = patches or [[file, old, new]]
    hashes = []
    for path, before, after in patches:
        raw = (ROOT / path).read_bytes()
        text = raw.decode()
        assert text.count(before) == 1, (clause, path, text.count(before), before)
        assert before != after
        hashes.append(dict(file=path, line=text[:text.index(before)].count('\n') + 1,
                           source_sha256=hashlib.sha256(raw).hexdigest(),
                           mutant_sha256=hashlib.sha256(text.replace(before, after, 1).encode()).hexdigest()))
    test_hashes = {}
    for test in tests:
        parts = test.split('.')
        path = Path(*parts[:-2]).with_suffix('.py')
        raw = (ROOT / path).read_bytes()
        module = ast.parse(raw.decode())
        owner = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == parts[-2])
        assert any(isinstance(n, ast.FunctionDef) and n.name == parts[-1] for n in owner.body), test
        test_hashes[str(path)] = hashlib.sha256(raw).hexdigest()
    row = dict(id='N2_' + clause, clause=clause, also_clauses=list(also), binary='bridge', file=file,
               old=old, new=new, patches=patches, tests=tests, reason=reason,
               source_patches=hashes, test_sha256=test_hashes,
               axiom_lf_lines={c: AXIOMS[c]['line'] for c in (clause, *also)},
               status='prepared_not_executed',
               scope='Only the named existing bridge methods; no claim about unselected suites or the entire clause.')
    if witness: row['expected_witness'] = witness
    if provenance: row['existing_mutation_definition'] = provenance
    ROWS.append(row)

ENG = 'geometry-templates/woodworking/native/engineering.c'
ASM = 'geometry-templates/woodworking/native/assembly.c'
SP = 'geometry-templates/woodworking/native/section_profile.c'
FS = 'geometry-templates/woodworking/native/finish.c'
EC = 'tests.test_engineering_core.EngineeringCore.'
AC = 'tests.test_assembly_rules.AssemblyRules.'
AG = 'tests.test_assembly_generation.Generation.'
SC = 'tests.test_section_profile_native.SectionProfileNative.'
IG = 'tests.test_infinite_grid_contract.InfiniteGridContract.'
PC = 'tests.test_parameters_core.ParametersCore.'
PL = 'tests.test_panel_fill_layout.PanelFillLayout.'
PS = 'tests.test_panel_fill_support.PanelFillSupport.'
FS_TEST = 'tests.test_panel_fill_finish_surface.FinishSurfaceNative.'
PG = 'tests.test_panel_fill_grid_source.PanelFillGridSource.'

add('D26', ENG,
    'wood_eng_version_definition(0,&m.ref,m.content,fingerprint?fingerprint:m.fingerprint,fields,count,key)',
    'wood_eng_version_definition(0,&m.ref,m.content,m.fingerprint,fields,count,key)',
    [EC+'test_supplied_fingerprints_are_recomputed_and_failed_import_is_atomic'],
    'Ignore a supplied external material fingerprint and silently replace it with the recomputed hash, accepting a forged import.', also=['I34'])
add('D27', ENG,
    'fields[0]=(GeoVersionField){WOOD_ENG_VERSION_LONG_AXIS,{m.long_axis,1,GEO_UNIT_SCALAR}};',
    'fields[0]=(GeoVersionField){WOOD_ENG_VERSION_LONG_AXIS,{1,1,GEO_UNIT_SCALAR}};',
    [EC+'test_fixed_versions_face_and_object_overrides_preserve_concrete_anchors'],
    'Persist a method long-axis field as u regardless of the explicit v setting; the fixed method content then resolves to wrong dimensions.')
add('D28', ENG,
    'return wood_eng_resolve_terminal(w,b->has_override?&b->override_value:&b->source,&b->target,pid,role,value,path,cap,terminal);',
    'return wood_eng_resolve_terminal(w,&b->source,&b->target,pid,role,value,path,cap,terminal);',
    [EC+'test_fixed_versions_face_and_object_overrides_preserve_concrete_anchors'],
    'Ignore explicit object overrides and resolve the base source instead of the declared highest-priority source.', also=['R31'])
add('D30', 'geometry-core/grid_bindings.inc',
    'if(!b || !boundary_geometry_hash_matches(b,t[at+2])){',
    'if(!b){', [IG+'test_geometry_hash_rejects_stale_initial_pick_and_keyed_edit'],
    'Accept a first selected vertex against stale ordered boundary geometry and initialize keys from the wrong selection.')
add('D31', 'geometry-core/kernel/parameters.c',
    'if(s->fields[i].parameter_id==id&&s->fields[i].id==field)return (int)i;',
    'if(s->fields[i].id==field)return (int)i;',
    [PC+'test_field_level_graph_and_stable_identity', PC+'test_exact_units_cross_card_and_native_roundtrip'],
    'Resolve a field by its local field id alone, silently aliasing fields on different parameter cards.', also=['R33'])
add('D32', ASM,
    'if(old)return !strcmp(old->fingerprint,rule.fingerprint)||wood_asm_rule_immutable(w,rule.id,rule.version);',
    'if(old)return true;', [AC+'test_immutable_version_rename_reorder_and_fixed_binding'],
    'Treat publishing changed content under an existing immutable rule version as successful idempotent publication.')
assembly = load('assembly_mutation_check')
for name, patches, method, witness in assembly.CASES:
    clause = {'conflict':'I40','missing-source':'D33','cancelled-preview':'R34'}[name]
    add(clause, *patches[0], [AC+method],
        {'conflict':'Allow conflicting duplicated joint scopes.',
         'missing-source':'Skip resolution of a selected typed binding source, incorrectly admitting invalid instead of merely unselected inputs.',
         'cancelled-preview':'Allow consuming the same cancelled assembly transaction by removing readiness and discard checks.'}[name],
        patches=patches, witness='KILLER['+witness+']', provenance='tests/assembly_mutation_check.py:'+name)
add('D34', ASM, 'value.timber[m]=old->timber[at];', 'value.timber[m]=old->timber[m];',
    [AG+'test_reorder_rename_keeps_member_to_timber_mapping'],
    'On an instance edit, pair generated timber identity by array index instead of stable member id.')
add('D35', SP,
    'if(!wood_sp_loop_valid(&p.outline))return wood_sp_error(w,"I43: profile %u outline is not a simple closed orthogonal polygon",p.id);',
    'if(false)return wood_sp_error(w,"I43: profile %u outline is not a simple closed orthogonal polygon",p.id);',
    [SC+'test_profile_geometry_and_coordinate_rejections'],
    'Remove the orthogonal simple-outline validation of the section definition; this samples D35 geometry, not material or placement isolation.')
add('I35', ENG,
    'if (b->has_override && b->source.kind!=ENG_APPLICATION) {',
    'if (false && b->has_override && b->source.kind!=ENG_APPLICATION) {',
    [EC+'test_unused_face_override_and_hidden_bad_source_rejected'],
    'Skip validating the base non-application reference when an object override is present; a hidden missing material version must still reject.')
add('I37', 'geometry-core/kernel/grid.c', 'if(out->total>limit && !sample) {', 'if(false && out->total>limit && !sample) {',
    [IG+'test_dense_definitions_remain_valid_exact_rejects_and_sample_is_honest'],
    'Remove exact-query capacity rejection; the existing bounded output loop then truncates lines while claiming exact success.', also=['R32'])
add('I39', 'geometry-core/parameters.inc',
    'for(size_t i=0;i<geo_parameters_card_count(&w->geo.parameters);++i){const ParameterSet *c=&geo_parameters_cards(&w->geo.parameters)[i];char q[600];geo_json_quote(c->name,q,sizeof q);char record[900],encoded[1300];size_t n;',
    'for(size_t i=1;i<geo_parameters_card_count(&w->geo.parameters);++i){const ParameterSet *c=&geo_parameters_cards(&w->geo.parameters)[i];char q[600];geo_json_quote(c->name,q,sizeof q);char record[900],encoded[1300];size_t n;',
    [PC+'test_matrix_scene_block_integrity_and_canvas_position_survive_reopen', PC+'test_exact_units_cross_card_and_native_roundtrip'],
    'Omit the first committed parameter card and its field definitions from scene saving, including unused cards.')
add('I42', ENG,
    'if(target->kind&&w->member_owned(w->user,target->id))return wood_eng_fail(w,"I42: owned timber dimensions come from its assembly binding");',
    'if(false)return wood_eng_fail(w,"I42: owned timber dimensions come from its assembly binding");',
    [AG+'test_owned_members_refuse_native_place_delete_dimensions_and_record_ingress'],
    'Remove the general engineering entry-point guard against independently changing assembly-owned member dimensions.')
add('I50', 'geometry-templates/woodworking/native/section_profile_sources.c',
    'if(am->profile_id!=bm->profile_id||r.min_u>=r.max_u||r.min_v>=r.max_v)return true;',
    'if(r.min_u>=r.max_u||r.min_v>=r.max_v)return true;',
    [SC+'test_touch_edges_points_and_cross_kind_overlap'],
    'Widen the pair-overlap predicate across distinct section-profile identities. This only samples explicit cross-profile isolation; other cross-system pairs remain unmeasured.')
section = load('section_profile_mutation_check')
spm33 = next(c for c in section.CASES if c['id']=='SPM33')
add('R37', spm33['file'], spm33['before'], spm33['after'], [SC+t for t in spm33['tests']],
    spm33['desc'], patches=spm33['patches'], provenance='tests/section_profile_mutation_check.py:SPM33')
add('R40', SP,
    'm->rect=(GeoRect2){m->u0,m->v0,m->u0+width,m->v0+height};m->resolved=true;',
    'm->rect=(GeoRect2){0,m->v0,width,m->v0+height};m->resolved=true;',
    [SC+'test_named_sources_rebuild_and_explicit_dependency_transaction'],
    'Reconstruct member rectangles from u=0 instead of their saved direct local origin; positioned members must keep u0 during source edits.')
add('D41', FS, 'f->side=(int32_t)side;', 'f->side=1;',
    [FS_TEST+'test_world_position_follows_frame_and_structure_side'],
    'Discard the explicit negative structure-side sign on a real completed-surface definition.')
add('D42', FS, 'p->length_axis=axis-1;p->stagger_axis=-1;', 'p->length_axis=0;p->stagger_axis=-1;',
    [PL+'test_PF03_coverage_matches_independent_integer_cell_oracle', PG+'test_C0_oracle_F3_F4_all_eight_layouts_have_every_native_member'],
    'Ignore the explicitly selected lengthAlong mapping and always place length on u; exercise unequal dimensions and both mappings.')
add('I52', FS,
    'return wood_fs_error(w,"I52: panel-fill thickness must be explicitly set positive integer mm in D1; no rounding");',
    'value=1;', [PL+'test_PF13_thickness_required_even_without_obstacles'],
    'Replace missing or nonintegral material thickness with an invented 1 mm geometry value instead of rejecting the fill.')
add('I54', 'geometry-core/panel_fill_support.inc',
    'bool ok=pf_build(w,p,&d)&&pf_support_build(w,p,&d,&s);pf_support_free(&s);pf_free(&d);if(!ok)return false;',
    'bool ok=pf_build(w,p,&d)&&pf_support_build(w,p,&d,&s);for(size_t q=0;q<s.part_count;++q)if(!s.parts[q].supported)ok=false;pf_support_free(&s);pf_free(&d);if(!ok)return false;',
    [PS+'test_PF05_insufficient_can_save_and_X9_recomputes'],
    'Incorrectly turn a geometrically valid insufficient-support comparison into a transaction rejection.')
add('I56', 'geometry-core/finish_surfaces.inc',
    'return !fs_scene_required||(fs_scene_engineering&&fs_scene_parameters);',
    'return true;', [FS_TEST+'test_reopen_rejects_tampered_or_undeclared_records'],
    'Permit a panel-fill scene capability declaration without the mandatory engineering capability when there are no records to trigger the per-record guard.')
add('R35', ASM,
    'for(int phase=0;phase<2;++phase)for(int m=0;m<3;++m)if(a->secondary[m]==(phase!=0)){',
    'for(int phase=0;phase<2;++phase)for(int m=0;m<3;++m)if(a->secondary[m]==(phase==0)){',
    [AG+'test_preview_then_create_exact_three_native_timbers'],
    'Reverse the reconstruction phases so secondary members resolve before the primary members supporting them.')
add('R41', FS,
    'out->q[0]=f->side>0?n[0]:-n[1];out->q[1]=f->side>0?n[1]:-n[0];',
    'out->q[0]=n[0];out->q[1]=n[1];',
    [FS_TEST+'test_world_position_follows_frame_and_structure_side'],
    'Compare obstacle normal-depth intervals without mapping q=s*w for negative structure side.')
pf3 = load('pf3_mutation_check')
for name, patches, method, witness in pf3.CASES:
    if name not in ['two-sides','unplaced']: continue
    clause = {'two-sides':'D43','unplaced':'R43'}[name]
    add(clause, *patches[0], [PS+method],
        {'two-sides':'Output an effective seam even if a board exists on only one side.',
         'unplaced':'Count unplaced timber footprints as support for a zero-id host.'}[name],
        also=['R42'] if name=='two-sides' else [], patches=patches, witness='KILLER['+witness+']',
        provenance='tests/pf3_mutation_check.py:'+name)
add('R44', 'geometry-templates/woodworking/native/grid_application.c',
    'a->anchor=fill.origin[axis];a->anchor_explicit=true;',
    'a->anchor=0;a->anchor_explicit=true;',
    [PG+'test_C0_R44_source_change_cancel_and_history'],
    'Rebuild a live from-fill grid at zero instead of the updated source origin, leaving referenced guides at old coordinates.')

add('I55', 'geometry-core/panel_fill_support.inc',
    'pf_support_evaluate(d,rects,count,threshold,s);',
    'pf_support_evaluate(d,rects,count,(GeoQuantity){8,1,GEO_UNIT_LENGTH},s);',
    [PS+'test_PF05_insufficient_can_save_and_X9_recomputes'],
    'Freeze the actual support comparison at X=8 instead of using the recomputed live ParameterRef threshold after X changes to 9.')
add('I57', 'geometry-templates/woodworking/native/grid_cells.c',
    'if(g->from_fill){if(!geo_i64_add(band,-1,&first))return false;}',
    'if(g->from_fill){if(!geo_i64_add(band,0,&first))return false;}',
    [PG+'test_C0_D43_bands_use_panel_rows_on_both_axes_and_sides'],
    'Remove the explicit minus-one offset converting fill row bands to D29 cell indices.')
add('R46', 'geometry-core/panel_fill_layout.inc',
    'for(uint64_t i=0;i<w->wood.finish_surfaces.fill_count;++i){const PanelFill *p=&w->wood.finish_surfaces.fills[i];fprintf(out,"panel-fill %u definition-hex ",p->id);',
    'for(uint64_t i=1;i<w->wood.finish_surfaces.fill_count;++i){const PanelFill *p=&w->wood.finish_surfaces.fills[i];fprintf(out,"panel-fill %u definition-hex ",p->id);',
    [PL+'test_PF11_native_dump_reopen_definitions_only'],
    'Omit a committed fill definition from the scene, so a native save/reopen cannot reproduce the original fill and derived pieces.')
add('D39', 'geometry-web/section_profile_bridge.inc',
    'js_string(r->placed?"world":"local");', 'js_string("world");',
    [SC+'test_ac01_03_08_independent_rectangles_volumes_and_scope'],
    'Mislabel a native unplaced-run preview as world coordinates. This samples the native preview disclosure only; exclusion from D24 world-model solids is separately covered by model-only SPM40.')
add('R39', 'geometry-web/section_profile_bridge.inc',
    'end?r->length:0);', 'end?r->length-1:0);',
    [SC+'test_ac01_03_08_independent_rectangles_volumes_and_scope'],
    'Report each native preview member bound one mm short along its run. This samples the preview extent, not the model-only reference-envelope material-volume oracle SPM37.')
official = load('mutate')
for clause, identifier in [('D45','PF6_UNSELECTED_CREATES'), ('I53','PF6_OMIT_DEPENDENT_REVALIDATION'), ('R45','PF6_PARTIAL_SUCCESS_WRITES')]:
    mutation = next(c for c in official.MUTANTS if c['id']==identifier)
    add(clause, mutation['file'], mutation['old'], mutation['new'], mutation['tests'], mutation['desc'],
        witness=identifier, provenance='tests/mutate.py:'+identifier)

if __name__ == '__main__':
    (HERE/'native-second.json').write_text(json.dumps(ROWS, ensure_ascii=False, indent=2)+'\n')
    (HERE/'native-second-tail.json').write_text(json.dumps(ROWS[28:], ensure_ascii=False, indent=2)+'\n')
    print(f'{len(ROWS)} validated exact mutation definitions; not executed by this preparation script')
