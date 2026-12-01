"""Re-run the four v2 supplemental controls on this delivered checkout.

The real cold generator, undo/redo dispatch faults and zero-only display fault
are preserved. Only the driver packaging changes: no private commit pin or
obsolete 18-test census is required. Native builds, freshness, assertions and
deadlines still run through the delivered original diagnostic driver. The v2
history ok/dump/dispatch and cold real-generation observations are preserved.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
LOAD=b'            cmd_loadfile(arg);\n'
REAL_GENERATION=b'''            cmd_loadfile(arg);
            /* Diagnostic: execute the real generator, discard its plan. */
            if (g_world.wood.finish_surfaces.host_count) {
                const DerivedPlacement *host = &g_world.wood.finish_surfaces.hosts[0];
                const PanelFill *fill = pf_find(&g_world, host->fill_id);
                const FinishSurface *finish = fill ? fs_find(&g_world, fill->finish_id) : NULL;
                const SpaceBoundarySurface *source = finish ? world_find_boundary(&g_world, finish->boundary_id) : NULL;
                SurfaceRegion2 box;
                if (!source || !polygon_loop_bounds(&source->outline, &box)) {
                    fputs("R205D_COLD_GENERATOR_SETUP_FAILED\\n", stderr);
                    return 70;
                }
                int64_t bounds[4] = {box.min_u, box.min_v, box.max_u, box.max_v};
                WoodFlatParameters input = {{915, 1830}, 2, 27, 33, 367, 1, {false, false}};
                WoodFlatPlan *plan = calloc(1, sizeof *plan);
                if (!plan || !wood_flat_build(bounds, &input, plan)) {
                    fputs("R205D_COLD_GENERATOR_EXECUTION_FAILED\\n", stderr);
                    free(plan);
                    return 71;
                }
                ++g_framing_invocations;
                fprintf(stderr, "R205D_COLD_GENERATOR_EXECUTED function=wood_flat_build members=%zu invocations=%llu\\n",
                        plan->count, (unsigned long long)g_framing_invocations);
                free(plan);
            }
'''
HISTORY=b'    return apply_interactive_tokens(path, line_no, tokens, count, world);\n'
def history_fault(action):
    return (('    /* Diagnostic: retain ordinary ok response but skip this dispatch. */\n'
             '    if (count == 1 && strcmp(tokens[0], "'+action+'") == 0) {\n'
             '        fputs("R205D_HISTORY_DISPATCH_SKIPPED action='+action+'\\n", stderr);\n'
             '        return true;\n'
             '    }\n').encode()+HISTORY)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--kind',choices=['native','zero-ui'],required=True)
    args=parser.parse_args()
    out=args.out.resolve()
    script=Path(__file__).read_bytes()
    argv=sys.argv[:]
    try:
        sys.argv=[sys.argv[0],'--out',str(out)]
        if args.kind=='native':
            import derived_host_read_model_mutations as native
            import derived_host_session_observation as observation
            observer=Path(observation.__file__)
            observer_bytes=observer.read_bytes()
            original_run=native.command_run
            def observed_run(command,directory,name,env,timeout):
                if name=='test':
                    command=[sys.executable,'-B',str(observer),'--out',str(directory/'sessions'),'--test',command[-2]]
                run,record=original_run(command,directory,name,env,timeout)
                if name=='test':
                    phase=directory.name
                    control=directory.parent.name
                    detail=(observation.cold(directory/'sessions',phase) if control=='R205D_COLD_REEXECUTES_GENERATOR'
                            else observation.history(directory/'sessions','redo' if control=='R205D_REDO_IS_NOOP' else 'undo',phase))
                    observation.save(directory/'native-observation.json',detail)
                    record['nativeObservation']=detail
                    assert observer.read_bytes()==observer_bytes and Path(__file__).read_bytes()==script,'R205D_OBSERVER_CHANGED'
                return run,record
            native.command_run=observed_run
            native.MUTATIONS={
                'R205D_REDO_IS_NOOP':{'file':native.BRIDGE,'before':HISTORY,'after':history_fault('redo'),'test':'test_R205D_v1_host_dimensions_lifecycle','marker':'R205D_REDO_EXACT'},
                'R205D_UNDO_IS_NOOP':{'file':native.BRIDGE,'before':HISTORY,'after':history_fault('undo'),'test':'test_R205D_v1_host_dimensions_lifecycle','marker':'R205D_UNDO_EXACT'},
                'R205D_COLD_REEXECUTES_GENERATOR':{'file':native.BRIDGE,'before':LOAD,'after':REAL_GENERATION,'test':'test_R205D_v1_host_dimensions_lifecycle','marker':'R205D_COLD_NO_GENERATION'},
            }
            try:
                result=native.main()
            finally:
                native.command_run=original_run
        else:
            import derived_host_presentation_mutations as presentation
            presentation.MUTANTS=(('R205D_ZERO_USAGE_DISPLAYS_ONE','parameters.js','${usage(o.id).length}','${Math.max(1,usage(o.id).length)}','R205D_UNDO_UI_ZERO_USAGE'),)
            presentation.FAILURES={'R205D_ZERO_USAGE_DISPLAYS_ONE':['R205D_THREE_REAL_SLOTS_AND_CARD_REFERENCE_UNIT']}
            result=presentation.main()
        assert result==0,'R205D_SUPPLEMENTAL_CONTROLS_COMPLETED'
        return result
    finally:
        sys.argv=argv
        if out.exists():
            record={'schema':'r205d-supplemental-controls/3','base':__import__('subprocess').check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                    'kind':args.kind,'driver':str(Path(__file__).relative_to(ROOT)),'bytes':len(script),'sha256':hashlib.sha256(script).hexdigest(),
                    'driverUnchanged':Path(__file__).read_bytes()==script,'browserExecuted':False,'formalEvidence':False,
                    'scope':'fresh native/Node re-execution; the frozen v2 archive was read but not relabeled as this run'}
            (out/'supplemental-driver.json').write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':
    raise SystemExit(main())
