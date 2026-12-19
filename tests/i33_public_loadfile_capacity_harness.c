/* The real bridge `loadfile` reply, with one allocation of the scene path failing on request.
 * Nothing in the product is replaced: only malloc/calloc as seen by this translation unit are wrapped,
 * and unarmed they are the plain allocators. Every verdict is drawn by the Python caller from the
 * reply's own fields; this file only reports what happened around each load. */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
static size_t capacity_fault_size;static int capacity_fault_arm=-1,capacity_fault_fired;
static bool capacity_fault_hit(size_t n)
{if(capacity_fault_size&&n==capacity_fault_size&&capacity_fault_arm>=0&&capacity_fault_arm--==0){capacity_fault_fired=1;return true;}return false;}
static void *capacity_fault_malloc(size_t n){return capacity_fault_hit(n)?NULL:malloc(n);}
static void *capacity_fault_calloc(size_t count,size_t n){return count==1&&capacity_fault_hit(n)?NULL:calloc(count,n);}
#define malloc capacity_fault_malloc
#define calloc capacity_fault_calloc
#define GEOMETRY_BRIDGE_ENTRYPOINT geometry_bridge_main
#include "../geometry-web/web_bridge.c"
#undef GEOMETRY_BRIDGE_ENTRYPOINT
#undef malloc
#undef calloc
/* argv is a script, run in order against one bridge session:
 *   load <scene>        the public loadfile; its reply line is followed by one {"probe":...} line
 *   arm world <n>       the next load loses its n-th (0-based) World-sized malloc
 *   arm pair <n>        the next load loses its n-th boundary-pair input frame
 *   drain               forget the cached World snapshots, so the next handler has to allocate one */
int main(int argc,char **argv)
{
    world_default(&g_world);
    World *before=malloc(sizeof *before);if(!before)return 3;
    for(int i=1;i<argc;++i){
        if(!strcmp(argv[i],"drain")){g_world_snapshot_cached=0;continue;}
        if(!strcmp(argv[i],"arm")&&i+2<argc){
            capacity_fault_size=!strcmp(argv[i+1],"world")?sizeof(World):!strcmp(argv[i+1],"pair")?sizeof(BoundaryPairInput):0;
            if(!capacity_fault_size)return 2;
            capacity_fault_arm=atoi(argv[i+2]);i+=2;continue;
        }
        if(strcmp(argv[i],"load")||i+1>=argc)return 2;
        memcpy(before,&g_world,sizeof *before);
        size_t undo=g_history.undo_count,redo=g_history.redo_count;unsigned long long revision=g_definition_revision;
        capacity_fault_fired=0;
        cmd_loadfile(argv[++i]);
        capacity_fault_arm=-1;
        printf("{\"probe\":{\"fired\":%s,\"world_unchanged\":%s,\"history_unchanged\":%s,\"revision_unchanged\":%s}}\n",
            capacity_fault_fired?"true":"false",!memcmp(before,&g_world,sizeof *before)?"true":"false",
            undo==g_history.undo_count&&redo==g_history.redo_count?"true":"false",revision==g_definition_revision?"true":"false");
    }
    free(before);return 0;
}
