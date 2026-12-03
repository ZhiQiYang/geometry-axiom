/* H1: compile the real product with observation-only entry probes.  The Python
 * driver makes the temporary include; no product counter or alternate World. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static int h1r_active, h1r_reference_active, h1r_use_legacy, h1r_limit_hit;
static unsigned long long h1r_ready_calls, h1r_emit_calls, h1r_legacy_calls, h1r_limit;
static unsigned long long h1r_store_calls, h1r_lookup_steps, h1r_sort_comparisons;
static unsigned long long h1r_outside_store_calls, h1r_outside_lookup_steps, h1r_outside_sort_comparisons;
static uintptr_t h1r_stack_low, h1r_stack_high;
static void h1r_stack(const volatile void *address)
{
    uintptr_t p=(uintptr_t)address;
    if (!h1r_stack_low || p<h1r_stack_low) h1r_stack_low=p;
    if (p>h1r_stack_high) h1r_stack_high=p;
}
static int h1r_probe(int emit,const volatile void *address)
{
    if (!h1r_active) return 1;
    h1r_stack(address);
    if (emit==2) return 1;
    if (emit) {++h1r_emit_calls;return 1;}
    ++h1r_ready_calls;
    /* A test-only finite-work fuse turns the old exponential traversal into
     * an ordinary named assertion failure, never a timeout/crash verdict. */
    if (h1r_limit && h1r_ready_calls>h1r_limit) {h1r_limit_hit=1;return 0;}
    return 1;
}
static void h1r_legacy_probe(void) {if (h1r_active) ++h1r_legacy_calls;}
static void h1r_store_probe(void)
{
    if (h1r_active && !h1r_use_legacy) {
        if (h1r_reference_active) ++h1r_store_calls;
        else ++h1r_outside_store_calls;
    }
}
static void h1r_lookup_probe(void)
{
    if (h1r_active && !h1r_use_legacy) {
        if (h1r_reference_active) ++h1r_lookup_steps;
        else ++h1r_outside_lookup_steps;
    }
}
static void h1r_sort_probe(void)
{
    if (h1r_active && !h1r_use_legacy) {
        if (h1r_reference_active) ++h1r_sort_comparisons;
        else ++h1r_outside_sort_comparisons;
    }
}

#define main h1r_product_main
#include "reference_dump_product.c"
#undef main
#include "reference_dump_legacy_instrumented.inc"
#include "grid_subdivision_used_legacy.inc"

static void h1r_dump_dispatch(const World *w,FILE *out)
{
    int previous=h1r_reference_active;
    h1r_reference_active=1;
    if (h1r_use_legacy) legacy_reference_dump(w,out);
    else reference_dump(w,out);
    h1r_reference_active=previous;
}

static World h1r_world, h1r_replayed;
static double h1r_now(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC,&now)!=0) {perror("H1_MONOTONIC_CLOCK");exit(9);}
    return (double)now.tv_sec+(double)now.tv_nsec/1000000000.0;
}
static int h1r_write(const char *path,const World *w)
{
    volatile unsigned char caller_marker=0;
    if (h1r_active && !h1r_use_legacy) h1r_stack(&caller_marker);
    FILE *out=fopen(path,"wb");
    if (!out) return 0;
    world_dump_dsl(w,out);
    int ok=!ferror(out);
    if (fclose(out)!=0) ok=0;
    return ok;
}
int main(int argc,char **argv)
{
    if (argc!=6) return 64;
    if (!parse_scene_file(argv[1],&h1r_world)) return 3;
    World *before=malloc(sizeof *before);
    if (!before) return 4;
    memcpy(before,&h1r_world,sizeof *before);
    int gridrule_used=grid_subdivision_used(&h1r_world);
    int legacy_gridrule_used=legacy_grid_subdivision_used(&h1r_world);
    h1r_limit=strtoull(argv[4],NULL,10);
    h1r_active=1;
    double start=h1r_now();
    if (!h1r_write(argv[2],&h1r_world)) return 5;
    double elapsed=h1r_now()-start;
    h1r_active=0;
    int unchanged=memcmp(before,&h1r_world,sizeof *before)==0;
    if (strcmp(argv[3],"-")) {
        h1r_use_legacy=1;h1r_active=1;
        if (!h1r_write(argv[3],&h1r_world)) return 6;
        h1r_active=0;h1r_use_legacy=0;
        unchanged=unchanged && memcmp(before,&h1r_world,sizeof *before)==0;
    }
    int replayed=0;
    if (!h1r_limit_hit) {
        if (!parse_scene_file(argv[2],&h1r_replayed)) return 7;
        if (!h1r_write(argv[5],&h1r_replayed)) return 8;
        replayed=1;
    }
    printf("{\"guide_count\":%zu,\"ready_calls\":%llu,\"emit_calls\":%llu,"
           "\"legacy_calls\":%llu,\"limit_hit\":%d,\"world_unchanged\":%d,"
           "\"replayed\":%d,\"dump_seconds\":%.9f,\"observed_reference_stack_span\":%llu,"
           "\"guide_store_calls\":%llu,\"lookup_steps\":%llu,\"sort_comparisons\":%llu,"
           "\"outside_reference_store_calls\":%llu,\"outside_reference_lookup_steps\":%llu,"
           "\"outside_reference_sort_comparisons\":%llu,\"gridrule_used\":%d,\"legacy_gridrule_used\":%d}\n",
        geo_guides_count(&h1r_world.geo.guide_lines),h1r_ready_calls,h1r_emit_calls,
        h1r_legacy_calls,h1r_limit_hit,unchanged,replayed,elapsed,
        (unsigned long long)(h1r_stack_high-h1r_stack_low),
        h1r_store_calls,h1r_lookup_steps,h1r_sort_comparisons,
        h1r_outside_store_calls,h1r_outside_lookup_steps,h1r_outside_sort_comparisons,
        gridrule_used,legacy_gridrule_used);
    free(before);
    return 0;
}
