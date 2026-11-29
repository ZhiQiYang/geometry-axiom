#!/usr/bin/env python3
"""issue #381 diagnostic: build a bridge with CPU stage timers (never a product binary).

usage: build_staged.py <repo-root> <scratch-dir> [extra cc flags...]

Copies exactly two sources (geometry-web/web_bridge.c, current_geometry.c) into <scratch-dir>/src,
injects timers at byte anchors that must each match exactly once, and compiles the unity build with
-I pointing back at the repo for every other file.  stdout/stderr of the bridge are untouched; the
timers write JSONL to the file named by $GEO381_PROF (nothing is written when it is unset).

Per full revalidation ("r" rows): declared/placed member counts, result, CPU seconds per stage of
world_revalidate_candidate, and inclusive CPU + call counts of three callbacks living in
current_geometry.c.  Per bridge command ("c" rows): CPU seconds, CPU inside revalidation, and
bytes/CPU of large (>=64 KiB) memcmp/memcpy/memmove/memset outside vs inside revalidation.
"""
import os, re, subprocess, sys

STAGES = [
    # (name, exact expression inside world_revalidate_candidate)
    ('boundary_keys_reconcile', b'boundary_keys_reconcile(candidate,g_subgrid_before,grid_error,sizeof grid_error)'),
    ('assembly_bay_prepare', b'assembly_bay_prepare(candidate)'),
    ('reference_parameters_rebuild', b'reference_parameters_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('engineering_rebuild', b'engineering_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('assembly_rebuild', b'assembly_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('sp_rebuild', b'sp_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('fs_rebuild', b'fs_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('grid_systems_rebuild', b'grid_systems_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('grid_stagger_submission_valid', b'grid_stagger_submission_valid(candidate,grid_error,sizeof grid_error)'),
    ('grid_bindings_rebuild', b'grid_bindings_rebuild(candidate,grid_error,sizeof grid_error)'),
    ('assembly_generation_prepare', b'assembly_generation_prepare(candidate)'),
    ('grid_rules_world_valid', b'grid_rules_world_valid(candidate,grid_error,sizeof grid_error)'),
    ('subgrid_world_valid', b'subgrid_world_valid(candidate,grid_error,sizeof grid_error)'),
    ('reference_rebuild', b'reference_rebuild(candidate)'),
    ('reference_check_all', b'reference_check_all(candidate)'),
    ('boundary_pair_check_all', b'boundary_pair_check_all(candidate)'),
    ('pf_support_rebuild', b'pf_support_rebuild(candidate)'),
    ('world_validate_derived', b'world_validate_derived(candidate)'),
    ('assembly_generation_check', b'assembly_generation_check(candidate)'),
    ('app_reference_sources_valid', b'app_reference_sources_valid(candidate)'),
]
EXTRA = ['reference_capture_trial', 'enclosure_loop', 'derived.wood_world_validate_members', 'derived.app_world_obstacles_valid']
NAMES = [s[0] for s in STAGES] + EXTRA
SUBS = ['collect_stop_faces', 'resolve_auto_span']
SUB_DEFS = [
    (b'collect_stop_faces',
     b"static size_t collect_stop_faces(const World *world,const PlacementSurface *placement,\r\n"
     b"    const SpaceBoundarySurface *boundary,bool along_v,const Timber *exclude,StopFace out[],size_t out_cap)\r\n{",
     b"static size_t collect_stop_faces(const World *world,const PlacementSurface *placement,\n"
     b"    const SpaceBoundarySurface *boundary,bool along_v,const Timber *exclude,StopFace out[],size_t out_cap)\n{\n"
     b"    if(g381_depth<=0)return collect_stop_faces_g381_impl(world,placement,boundary,along_v,exclude,out,out_cap);\n"
     b"    return G381_SUB(%d,collect_stop_faces_g381_impl(world,placement,boundary,along_v,exclude,out,out_cap));\n}\n"),
    (b'resolve_auto_span',
     b"static SpanStatus resolve_auto_span(\r\n    const World *world,\r\n",
     b"static SpanStatus resolve_auto_span(const World *world,const PlacementSurface *placement,const SpaceBoundarySurface *boundary,\n"
     b"    bool along_v,Coord cross_lo,Coord cross_hi,bool has_contact,Coord contact_lo,Coord contact_hi,bool has_through,Coord through,\n"
     b"    const StopFaceRef *between,const SurfaceRegion2 *scope,Coord *out_start,Coord *out_end,char *err,size_t err_cap,const Timber *self)\n{\n"
     b"    if(g381_depth<=0)return resolve_auto_span_g381_impl(world,placement,boundary,along_v,cross_lo,cross_hi,has_contact,contact_lo,contact_hi,\n"
     b"        has_through,through,between,scope,out_start,out_end,err,err_cap,self);\n"
     b"    return G381_SUB(%d,resolve_auto_span_g381_impl(world,placement,boundary,along_v,cross_lo,cross_hi,has_contact,contact_lo,contact_hi,\n"
     b"        has_through,through,between,scope,out_start,out_end,err,err_cap,self));\n}\n"),
]

PRELUDE = r'''
/* ---- issue #381 diagnostic prelude (scratch copy only) ---- */
#include <time.h>
#define G381_NSTAGE %(nstage)d
#define G381_NSUB %(nsub)d
static double g381_stage[G381_NSTAGE];static double g381_sub[G381_NSUB];static unsigned long long g381_subn[G381_NSUB];
static int g381_depth;static unsigned long long g381_seq,g381_cmd;static double g381_reval_cpu;static unsigned g381_revals;
static double g381_big[2][3];static unsigned long long g381_bigbytes[2][3],g381_bign[2][3];
static FILE *g381_file;static int g381_tried;
static const char *const g381_names[G381_NSTAGE]={%(names)s};
static const char *const g381_subnames[G381_NSUB]={%(subnames)s};
static inline double g381_cpu(void){struct timespec t;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t);return (double)t.tv_sec+1e-9*(double)t.tv_nsec;}
static FILE *g381_out(void){if(!g381_tried){const char *p=getenv("GEO381_PROF");g381_tried=1;if(p)g381_file=fopen(p,"w");}return g381_file;}
#define G381_STAGE(i,expr) __extension__({double g381_t=g381_cpu();__typeof__(expr) g381_r=(expr);g381_stage[i]+=g381_cpu()-g381_t;g381_r;})
#define G381_VOID(i,stmt) do{double g381_t=g381_cpu();stmt;g381_stage[i]+=g381_cpu()-g381_t;}while(0)
#define G381_SUB(i,expr) __extension__({double g381_t=g381_cpu();__typeof__(expr) g381_r=(expr);g381_sub[i]+=g381_cpu()-g381_t;++g381_subn[i];g381_r;})
#define G381_BIG 65536u
static inline int g381_memcmp(const void *a,const void *b,size_t n){if(n<G381_BIG)return memcmp(a,b,n);
    double t=g381_cpu();int r=memcmp(a,b,n);int in=g381_depth>0;g381_big[in][0]+=g381_cpu()-t;g381_bigbytes[in][0]+=n;++g381_bign[in][0];return r;}
static inline void *g381_memcpy(void *a,const void *b,size_t n){if(n<G381_BIG)return memcpy(a,b,n);
    double t=g381_cpu();void *r=memcpy(a,b,n);int in=g381_depth>0;g381_big[in][1]+=g381_cpu()-t;g381_bigbytes[in][1]+=n;++g381_bign[in][1];return r;}
static inline void *g381_memmove(void *a,const void *b,size_t n){if(n<G381_BIG)return memmove(a,b,n);
    double t=g381_cpu();void *r=memmove(a,b,n);int in=g381_depth>0;g381_big[in][1]+=g381_cpu()-t;g381_bigbytes[in][1]+=n;++g381_bign[in][1];return r;}
static inline void *g381_memset(void *a,int c,size_t n){if(n<G381_BIG)return memset(a,c,n);
    double t=g381_cpu();void *r=memset(a,c,n);int in=g381_depth>0;g381_big[in][2]+=g381_cpu()-t;g381_bigbytes[in][2]+=n;++g381_bign[in][2];return r;}
#define memcmp(a,b,n) g381_memcmp((a),(b),(n))
#define memcpy(a,b,n) g381_memcpy((a),(b),(n))
#define memmove(a,b,n) g381_memmove((a),(b),(n))
#define memset(a,c,n) g381_memset((a),(c),(n))
/* ---- end prelude ---- */
'''

WRAPPER = r'''
static bool world_revalidate_candidate(World *world,World *candidate)
{
    FILE *f=g381_out();
    if(!f||g381_depth>0){++g381_depth;bool nested=world_revalidate_candidate_g381_impl(world,candidate);--g381_depth;return nested;}
    size_t declared=candidate->wood.timber_count,placed=0;
    for(size_t i=0;i<declared;++i)if(candidate->wood.timbers[i].placed)++placed;
    double stage0[G381_NSTAGE],sub0[G381_NSUB],big0[3];unsigned long long subn0[G381_NSUB];
    memcpy(stage0,g381_stage,sizeof stage0);memcpy(sub0,g381_sub,sizeof sub0);memcpy(subn0,g381_subn,sizeof subn0);
    for(int k=0;k<3;++k)big0[k]=g381_big[1][k];
    ++g381_depth;double t=g381_cpu();
    bool ok=world_revalidate_candidate_g381_impl(world,candidate);
    double total=g381_cpu()-t;--g381_depth;g381_reval_cpu+=total;++g381_revals;
    fprintf(f,"{\"k\":\"r\",\"seq\":%llu,\"cmd\":%llu,\"declared\":%zu,\"placed\":%zu,\"ok\":%d,\"total\":%.9f,\"stage\":{",++g381_seq,g381_cmd,declared,placed,(int)ok,total);
    for(int i=0;i<G381_NSTAGE;++i)fprintf(f,"%s\"%s\":%.9f",i?",":"",g381_names[i],g381_stage[i]-stage0[i]);
    fprintf(f,"},\"sub\":{");
    for(int i=0;i<G381_NSUB;++i)fprintf(f,"%s\"%s\":[%.9f,%llu]",i?",":"",g381_subnames[i],g381_sub[i]-sub0[i],g381_subn[i]-subn0[i]);
    fprintf(f,"},\"bigmem\":[%.9f,%.9f,%.9f]}\n",g381_big[1][0]-big0[0],g381_big[1][1]-big0[1],g381_big[1][2]-big0[2]);
    return ok;
}
'''

CMD_BEGIN = (b"        size_t n = strlen(line);\n        /* ",
             b"        double g381_c0=g381_cpu();double g381_r0=g381_reval_cpu;unsigned g381_n0=g381_revals;double g381_b0[2][3];unsigned long long g381_y0[2][3];\n"
             b"        for(int g381_i=0;g381_i<2;++g381_i)for(int g381_j=0;g381_j<3;++g381_j){g381_b0[g381_i][g381_j]=g381_big[g381_i][g381_j];g381_y0[g381_i][g381_j]=g381_bigbytes[g381_i][g381_j];}\n"
             b"        ++g381_cmd;\n")
CMD_END = (b"        fflush(stdout);\n    }\n    return 0;\n}",
           b"        fflush(stdout);\n"
           b"        {FILE *g381_f=g381_out();if(g381_f){fprintf(g381_f,\"{\\\"k\\\":\\\"c\\\",\\\"cmd\\\":%llu,\\\"declared\\\":%zu,\\\"cpu\\\":%.9f,\\\"reval_cpu\\\":%.9f,\\\"revals\\\":%u,\\\"world_bytes\\\":%zu,\"\n"
           b"            \"\\\"big_out\\\":[%.9f,%.9f,%.9f],\\\"big_out_bytes\\\":[%llu,%llu,%llu],\\\"big_in\\\":[%.9f,%.9f,%.9f],\\\"big_in_bytes\\\":[%llu,%llu,%llu]}\\n\",\n"
           b"            g381_cmd,(size_t)g_world.wood.timber_count,g381_cpu()-g381_c0,g381_reval_cpu-g381_r0,g381_revals-g381_n0,sizeof(World),\n"
           b"            g381_big[0][0]-g381_b0[0][0],g381_big[0][1]-g381_b0[0][1],g381_big[0][2]-g381_b0[0][2],\n"
           b"            g381_bigbytes[0][0]-g381_y0[0][0],g381_bigbytes[0][1]-g381_y0[0][1],g381_bigbytes[0][2]-g381_y0[0][2],\n"
           b"            g381_big[1][0]-g381_b0[1][0],g381_big[1][1]-g381_b0[1][1],g381_big[1][2]-g381_b0[1][2],\n"
           b"            g381_bigbytes[1][0]-g381_y0[1][0],g381_bigbytes[1][1]-g381_y0[1][1],g381_bigbytes[1][2]-g381_y0[1][2]);fflush(g381_f);}}\n"
           b"    }\n    return 0;\n}")


def one(data, old, new, what=None):
    assert data.count(old) == 1, (what or old, data.count(old))
    return data.replace(old, new)


def patch_bridge(data):
    inc = b'#include "../current_geometry.c"'
    prelude = (PRELUDE % dict(nstage=len(NAMES), nsub=len(SUBS),
                              names=','.join('"%s"' % n for n in NAMES),
                              subnames=','.join('"%s"' % n for n in SUBS))).encode()
    crlf = b'\r\n' in data
    assert not crlf, 'web_bridge.c expected LF'
    data = one(data, inc, b'#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n' + prelude + inc)
    data = one(data, CMD_BEGIN[0], CMD_BEGIN[1] + CMD_BEGIN[0])
    data = one(data, CMD_END[0], CMD_END[1])
    return data


def patch_geometry(data):
    assert data.count(b'\r\n') == data.count(b'\n'), 'current_geometry.c expected uniform CRLF'
    head = b"static bool world_revalidate_candidate(World *world,World *candidate)\r\n{"
    tail = b"\r\n/* GEO-300: the exact bytes, baseline, keyed state and source graph size of"
    a = data.index(head); assert data.count(head) == 1
    b = data.index(tail, a); assert data.count(tail) == 1
    body = data[a:b]
    for i, (name, expr) in enumerate(STAGES):
        body = one(body, expr, b'G381_STAGE(%d,%s)' % (i, expr), name)
    i_trial = NAMES.index('reference_capture_trial')
    n_trial = body.count(b'reference_capture_trial(candidate);')
    assert n_trial == 12, n_trial
    body = body.replace(b'reference_capture_trial(candidate);', b'G381_VOID(%d,reference_capture_trial(candidate));' % i_trial)
    i_loop = NAMES.index('enclosure_loop')
    body = one(body, b"    for(size_t i=0;i<geo_enclosures_count(&candidate->geo.enclosures);++i){",
               b"    double g381_loop=g381_cpu();\r\n    for(size_t i=0;i<geo_enclosures_count(&candidate->geo.enclosures);++i){")
    body = one(body, b"    if (!G381_STAGE(%d,world_validate_derived(candidate))) {" % NAMES.index('world_validate_derived'),
               b"    g381_stage[%d]+=g381_cpu()-g381_loop;\r\n    if (!G381_STAGE(%d,world_validate_derived(candidate))) {" % (i_loop, NAMES.index('world_validate_derived')))
    body = one(body, head, b"static bool world_revalidate_candidate_g381_impl(World *world,World *candidate)\r\n{")
    data = data[:a] + body + WRAPPER.replace('\n', '\r\n').encode() + data[b:]
    # world_validate_derived internals
    data = one(data, b"if(!wood_world_validate_members(&context,error,sizeof error)){",
               b"if(!G381_STAGE(%d,wood_world_validate_members(&context,error,sizeof error))){" % NAMES.index('derived.wood_world_validate_members'))
    data = one(data, b"    return app_world_obstacles_valid(world);\r\n}",
               b"    return G381_STAGE(%d,app_world_obstacles_valid(world));\r\n}" % NAMES.index('derived.app_world_obstacles_valid'))
    # two callbacks defined in current_geometry.c: rename the definition, add a timed wrapper after it
    for k, (name, head, wrapper) in enumerate(SUB_DEFS):
        at = data.index(head); assert data.count(head) == 1, name
        end = data.index(b"\r\n}\r\n", at) + 5
        defn = data[at:end].replace(name + b'(', name + b'_g381_impl(', 1)
        data = data[:at] + defn + (wrapper % k).replace(b'\n', b'\r\n') + data[end:]
    return data


def main():
    root, scratch = sys.argv[1], sys.argv[2]
    flags = sys.argv[3:] or ['-O2']
    src = os.path.join(scratch, 'src')
    os.makedirs(os.path.join(src, 'geometry-web'), exist_ok=True)
    raw = open(os.path.join(root, 'geometry-web/web_bridge.c'), 'rb').read()
    open(os.path.join(src, 'geometry-web/web_bridge.c'), 'wb').write(patch_bridge(raw))
    raw = open(os.path.join(root, 'current_geometry.c'), 'rb').read()
    out = patch_geometry(raw)
    assert out.count(b'\r\n') == out.count(b'\n')
    open(os.path.join(src, 'current_geometry.c'), 'wb').write(out)
    exe = os.path.join(scratch, 'bridge-staged')
    cmd = ['cc', '-std=gnu11', *flags, '-I', root, '-I', os.path.join(root, 'geometry-web'),
           os.path.join(src, 'geometry-web/web_bridge.c'), '-lm', '-o', exe]
    r = subprocess.run(cmd, capture_output=True, text=True)
    errs = [l for l in r.stderr.splitlines() if 'error' in l]
    print('build', r.returncode, exe, errs[:12])
    sys.exit(r.returncode)


if __name__ == '__main__':
    main()
