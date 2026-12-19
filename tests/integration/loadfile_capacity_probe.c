/* B528-01 / I33: what the public `loadfile` reply says when an allocation fails during the load.
 *
 * No product file is modified. This is the whole bridge as one translation unit (kernel included), with every
 * allocation call routed through a counter that can fail the n-th counted one exactly once. The scene stream
 * counts the newlines the parser has consumed, so a fault can be placed on the scene line being applied.
 *
 *   loadfile_capacity_probe world|pair-frame|preview|any <n> <scene> [line [next-scene]]
 *     world       count only World-sized allocations (the snapshot a redeclare takes)
 *     pair-frame  count only allocations the size of the scene file's boundary-pair input frame
 *     preview     count only allocations the size of the reference preview the load sets aside
 *     any         count every allocation
 *     n           zero-based index of the counted allocation to fail; -1 or past the end = unfaulted control
 *     line        count only allocations made while this scene line is being applied (before end of file); -1 = any line
 *     next-scene  loaded afterwards in the same process with no fault: a second reply line, same bridge state
 *
 * stdout carries the product's reply untouched. stderr ends with one PROBE line:
 *   fired          the fault was delivered
 *   line/closing   newlines consumed when it was delivered; closing=1 once the parser had reached end of file
 *   *_unchanged    World bytes, undo/redo depth and definition revision equal their values before the load */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdlib.h>
#include <stdio.h>
static size_t probe_only_size;
static int probe_on,probe_only_line=-1,probe_arm=-1,probe_seen,probe_fired,probe_lines,probe_eof,probe_fired_line=-1,probe_fired_closing;
static int probe_hit(size_t n)
{
    if(!probe_on||(probe_only_size&&n!=probe_only_size))return 0;
    if(probe_only_line>=0&&(probe_eof||probe_lines!=probe_only_line))return 0;
    if(probe_seen++!=probe_arm)return 0;
    probe_fired=1;probe_fired_line=probe_lines;probe_fired_closing=probe_eof;return 1;
}
static void *probe_malloc(size_t n){return probe_hit(n)?NULL:malloc(n);}
static void *probe_calloc(size_t count,size_t size){return probe_hit(count*size)?NULL:calloc(count,size);}
static void *probe_realloc(void *p,size_t n){return probe_hit(n)?NULL:realloc(p,n);}
static int probe_getc(FILE *in)
{int c=getc(in);if(probe_on){if(c=='\n')++probe_lines;if(c==EOF)probe_eof=1;}return c;}
#define malloc probe_malloc
#define calloc probe_calloc
#define realloc probe_realloc
#undef getc
#define getc probe_getc
#define GEOMETRY_BRIDGE_ENTRYPOINT loadfile_capacity_bridge_main
#include "../../geometry-web/web_bridge.c"
#undef malloc
#undef calloc
#undef realloc
#undef getc
int main(int argc,char **argv)
{
    if(argc<4||argc>6)return 2;
    size_t only=0;
    if(!strcmp(argv[1],"world"))only=sizeof(World);
    else if(!strcmp(argv[1],"pair-frame"))only=sizeof(BoundaryPairInput);
    else if(!strcmp(argv[1],"preview"))only=sizeof(ReferencePreview);
    else if(strcmp(argv[1],"any"))return 2;
    if(!world_default(&g_world))return 3;
    World *before=malloc(sizeof *before);
    if(!before)return 3;
    memcpy(before,&g_world,sizeof *before);
    size_t undo=g_history.undo_count,redo=g_history.redo_count;
    uint64_t revision=g_definition_revision;
    probe_only_size=only;probe_arm=atoi(argv[2]);
    if(argc>=5)probe_only_line=atoi(argv[4]);
    probe_on=1;
    cmd_loadfile(argv[3]);
    probe_on=0;
    if(argc==6)cmd_loadfile(argv[5]);
    fflush(stdout);
    fprintf(stderr,"PROBE fired=%d line=%d closing=%d world_unchanged=%d history_unchanged=%d revision_unchanged=%d\n",
        probe_fired,probe_fired_line,probe_fired_closing,!memcmp(before,&g_world,sizeof *before),
        undo==g_history.undo_count&&redo==g_history.redo_count,revision==g_definition_revision);
    free(before);return 0;
}
