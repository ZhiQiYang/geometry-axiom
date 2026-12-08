/* H2-S1: actual subgrid handler allocation meter and transaction witnesses.
 * The product is included unchanged. libc is included before the macros so
 * fortification cannot rename our meter into a libc inline implementation. */
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <time.h>
static void *h2_malloc(size_t);
static void *h2_calloc(size_t,size_t);
static void *h2_memset(void *,int,size_t);
static void h2_free(void *);
#ifndef H2_UNMETERED
#define malloc h2_malloc
#define calloc h2_calloc
#define memset h2_memset
#define free h2_free
#endif
#define main geometry_program_main
#include "../current_geometry.c"
#undef main
#undef malloc
#undef calloc
#undef memset
#undef free

/* Linker interposition is invisible to the optimizer's memcpy side-effect
 * model. Volatile makes the measurement interval and counters observable. */
static volatile int h2_track;
static int h2_fail_world;
static size_t h2_world_calls,h2_world_bytes;
static World h2_world,h2_saved[4];
/* Y4 counts zero-initialization requests, not physical memory traffic:
 * libc may satisfy calloc from pages already known to be zero. Poisoning is
 * confined to this test allocator and never enters the timing build. */
static int h2_candidate_track,h2_candidate_poison,h2_candidate_fail_outer,h2_candidate_fail_control;
static size_t h2_candidate_calls,h2_candidate_frees,h2_candidate_zero_requests,h2_candidate_world_zero_requests;
static void *h2_candidate_block;
#ifdef H2_COPY_METER
static volatile size_t h2_copy_calls,h2_copy_bytes;
extern void *__real_memcpy(void *,const void *,size_t);
void *__wrap_memcpy(void *destination,const void *source,size_t size)
{
    if(h2_track&&size==sizeof(World)){++h2_copy_calls;h2_copy_bytes+=size;}
    return __real_memcpy(destination,source,size);
}
#endif
static void *h2_malloc(size_t size)
{
    if(h2_candidate_track&&size==sizeof(AppWorldCandidate)){
        ++h2_candidate_calls;
        if(h2_candidate_fail_outer)return NULL;
        void *block=malloc(size);
        if(block&&h2_candidate_poison)memset(block,0xa5,size);
        h2_candidate_block=block;return block;
    }
    if(h2_candidate_track&&h2_candidate_fail_control&&size==sizeof(AppCandidate))return NULL;
    if(h2_track&&size==sizeof(World)){
        ++h2_world_calls;h2_world_bytes+=size;
        if(h2_fail_world)return NULL;
    }
    return malloc(size);
}
static void *h2_calloc(size_t count,size_t size)
{
    if(h2_candidate_track&&count&&size==sizeof(AppWorldCandidate)/count&&count*size==sizeof(AppWorldCandidate)){
        ++h2_candidate_calls;
        if(h2_candidate_fail_outer)return NULL;
        void *block=calloc(count,size);h2_candidate_block=block;
        if(block){
            h2_candidate_zero_requests+=count*size;
            h2_candidate_world_zero_requests+=offsetof(AppWorldCandidate,after)+sizeof(World);
        }
        return block;
    }
    if(h2_candidate_track&&h2_candidate_fail_control&&count&&
       size==sizeof(AppCandidate)/count&&count*size==sizeof(AppCandidate))return NULL;
    if(h2_track&&count&&size==sizeof(World)/count&&count*size==sizeof(World)){
        ++h2_world_calls;h2_world_bytes+=count*size;
        if(h2_fail_world)return NULL;
    }
    return calloc(count,size);
}
static size_t h2_overlap_bytes(uintptr_t start,size_t size,uintptr_t base,size_t length)
{
    uintptr_t low=start>base?start:base,high=start+size<base+length?start+size:base+length;
    return high>low?(size_t)(high-low):0;
}
static void *h2_memset(void *destination,int value,size_t size)
{
    if(h2_candidate_track&&h2_candidate_block&&value==0){
        uintptr_t base=(uintptr_t)h2_candidate_block,start=(uintptr_t)destination;
        h2_candidate_zero_requests+=h2_overlap_bytes(start,size,base,sizeof(AppWorldCandidate));
        h2_candidate_world_zero_requests+=h2_overlap_bytes(start,size,base,
            offsetof(AppWorldCandidate,after)+sizeof(World));
    }
    return memset(destination,value,size);
}
static void h2_free(void *block)
{
    if(h2_candidate_track&&block&&block==h2_candidate_block){
        ++h2_candidate_frees;h2_candidate_block=NULL;
    }
    free(block);
}
#define CHECK(value,name) do{if(!(value)){fprintf(stderr,"ASSERT:%s\n%s\n",name,scene_last_error());return 1;}}while(0)

static void h2_empty_cache(void)
{while(g_world_snapshot_cached)free(g_world_snapshot_cache[--g_world_snapshot_cached]);}
static bool h2_command(const char *input,bool interactive)
{
    char text[SCENE_MAX_LINE],*tokens[SCENE_MAX_TOKENS];
    snprintf(text,sizeof text,"%s",input);int count=split_tokens(text,tokens,SCENE_MAX_TOKENS);
    return interactive?apply_interactive_tokens("h2",1,tokens,count,&h2_world):
        apply_scene_line("h2",1,tokens,count,&h2_world);
}
static bool h2_child(unsigned id,unsigned du,bool raw)
{
    char text[256],*tokens[SCENE_MAX_TOKENS];
    snprintf(text,sizeof text,"subgrid %u parent 1 cell u line:0 line:1 v line:0 line:1 divisions u %u v 2",id,du);
    if(!raw)return h2_command(text,true);
    int count=split_tokens(text,tokens,SCENE_MAX_TOKENS);
    return apply_subgrid_line_with_snapshot("h2",1,tokens,count,&h2_world);
}
static bool h2_setup(bool child)
{
    g_scene_error_muted=true;
    if(!h2_command("surface 1 origin 0 0 2500 u +x v +y outline 0,0 1200,0 1200,800 0,800",false)||
       !h2_command("grid 1 on 1 u 300 900 v 100 700",false))return false;
    if(child&&!h2_child(2,3,true))return false;
    history_clear();return true;
}
static void h2_digest(const char *label,const World *world)
{
    char hash[65];geo_sha256(world,sizeof *world,hash);
    printf("H2_WORLD %s %s\n",label,hash);
}
static void h2_meter_begin(void)
{
    h2_world_calls=h2_world_bytes=0;
#ifdef H2_COPY_METER
    h2_copy_calls=h2_copy_bytes=0;
#endif
    h2_track=1;
}

static void h2_candidate_meter_begin(void)
{
    h2_candidate_calls=h2_candidate_frees=h2_candidate_zero_requests=h2_candidate_world_zero_requests=0;
    h2_candidate_block=NULL;h2_candidate_track=1;
}
static bool h2_bytes_are(const void *memory,size_t size,unsigned char expected)
{
    const unsigned char *bytes=memory;
    for(size_t i=0;i<size;++i)if(bytes[i]!=expected)return false;
    return true;
}
static bool h2_candidate_metadata_empty(const AppWorldCandidate *candidate)
{
    size_t worlds=offsetof(AppWorldCandidate,after)+sizeof(World);
    size_t control=offsetof(AppWorldCandidate,control);
    const unsigned char *bytes=(const unsigned char *)candidate;
    for(size_t i=worlds;i<sizeof *candidate;++i){
        if(i>=control&&i<control+sizeof candidate->control)continue;
        if(bytes[i])return false;
    }
    return candidate->control!=NULL;
}
static void h2_candidate_empty_pool(void)
{while(g_app_world_candidate_pool_count)free(g_app_world_candidate_pool[--g_app_world_candidate_pool_count]);}
static int h2_candidate_calibration(void)
{
    h2_candidate_poison=1;h2_candidate_meter_begin();
    void *block=h2_malloc(sizeof(AppWorldCandidate));
    CHECK(block&&h2_bytes_are(block,sizeof(AppWorldCandidate),0xa5),"H2_CANDIDATE_METER_POISON");
    size_t worlds=offsetof(AppWorldCandidate,after)+sizeof(World);
    h2_memset(block,0,13);h2_memset((unsigned char *)block+worlds,0,17);
    CHECK(h2_candidate_calls==1&&h2_candidate_zero_requests==30&&h2_candidate_world_zero_requests==13,
        "H2_CANDIDATE_METER_ZERO_RANGE");
    h2_free(block);
    CHECK(h2_candidate_frees==1,"H2_CANDIDATE_METER_FREE");
    h2_candidate_meter_begin();block=h2_calloc(1,sizeof(AppWorldCandidate));
    CHECK(block&&h2_bytes_are(block,sizeof(AppWorldCandidate),0),"H2_CANDIDATE_METER_CALLOC");
    CHECK(h2_candidate_calls==1&&h2_candidate_zero_requests==sizeof(AppWorldCandidate)&&
        h2_candidate_world_zero_requests==worlds,"H2_CANDIDATE_METER_CALLOC_REQUEST");
    h2_free(block);h2_candidate_track=0;h2_candidate_poison=0;
    printf("H2_CANDIDATE_METER calibrated Candidate=%zu Worlds=%zu metadata=%zu\n",
        sizeof(AppWorldCandidate),worlds,sizeof(AppWorldCandidate)-worlds);return 0;
}

static int h2_candidate_fresh(void)
{
    g_scene_error_muted=true;memset(&h2_world,0,sizeof h2_world);
    /* An unused slot also carries nonzero bytes. The full-byte comparison
     * covers all active fields, unused storage and structure padding. */
    memset(&h2_world.wood.grid_applications.items[WORLD_MAX_GRIDS-1],0x3c,
        sizeof h2_world.wood.grid_applications.items[0]);
    h2_saved[0]=h2_world;
    g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();
    h2_candidate_poison=1;h2_candidate_meter_begin();
    AppWorldCandidate *candidate=app_world_candidate_create(&h2_world);
    h2_candidate_track=0;h2_candidate_poison=0;
    CHECK(candidate!=NULL,"H2_CANDIDATE_FRESH_CREATED");
    CHECK(h2_candidate_calls==1,"H2_CANDIDATE_FRESH_ONE_ALLOCATION");
    CHECK(!memcmp(&candidate->before,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_BEFORE_COMPLETE_BYTES");
    CHECK(!memcmp(&candidate->after,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_AFTER_COMPLETE_BYTES");
    CHECK(h2_candidate_metadata_empty(candidate),"H2_CANDIDATE_FRESH_METADATA_RESET");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_FRESH_LIVE_UNCHANGED");
    size_t worlds=offsetof(AppWorldCandidate,after)+sizeof(World);
    printf("H2_CANDIDATE_FRESH calls=%zu zero_request_bytes=%zu world_zero_request_bytes=%zu metadata_bytes=%zu\n",
        h2_candidate_calls,h2_candidate_zero_requests,h2_candidate_world_zero_requests,sizeof *candidate-worlds);
    app_world_candidate_destroy(candidate);
    return 0;
}
static int h2_candidate_reuse(void)
{
    /* No command-based setup: the complete-copy withdrawal must reach its
     * named byte assertion, instead of breaking an earlier setup command. */
    g_scene_error_muted=true;memset(&h2_world,0,sizeof h2_world);
    memset(&h2_world.wood.grid_applications.items[WORLD_MAX_GRIDS-1],0x3c,
        sizeof h2_world.wood.grid_applications.items[0]);
    h2_saved[0]=h2_world;
    h2_candidate_empty_pool();g_app_world_candidate_pool_enabled=true;
    AppWorldCandidate *old=app_world_candidate_create(&h2_world);
    CHECK(old!=NULL,"H2_CANDIDATE_POOL_SEED");
    app_world_candidate_destroy(old);
    CHECK(g_app_world_candidate_pool_count==1&&g_app_world_candidate_pool[0]==old,"H2_CANDIDATE_POOL_OWNED");
    /* The pool owns this allocation, but all its former resources have been
     * destroyed. Poison the entire retired object before the real reuse. */
    memset(old,0x5a,sizeof *old);
    h2_candidate_meter_begin();h2_candidate_block=old;
    AppWorldCandidate *candidate=app_world_candidate_create(&h2_world);
    h2_candidate_track=0;
    CHECK(candidate==old&&!g_app_world_candidate_pool_count,"H2_CANDIDATE_POOL_SAME_OWNER");
    CHECK(h2_candidate_calls==0,"H2_CANDIDATE_POOL_NO_FRESH_ALLOCATION");
    CHECK(!memcmp(&candidate->before,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_POOL_BEFORE_BYTES");
    CHECK(!memcmp(&candidate->after,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_POOL_AFTER_BYTES");
    CHECK(h2_candidate_metadata_empty(candidate),"H2_CANDIDATE_POOL_METADATA_RESET");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_POOL_LIVE_UNCHANGED");
    size_t worlds=offsetof(AppWorldCandidate,after)+sizeof(World);
    CHECK(h2_candidate_world_zero_requests==0&&h2_candidate_zero_requests<=sizeof *candidate-worlds,
        "H2_CANDIDATE_POOL_ONLY_METADATA_ZERO_REQUESTS");
    printf("H2_CANDIDATE_POOL calls=%zu zero_request_bytes=%zu world_zero_request_bytes=%zu same_owner=1\n",
        h2_candidate_calls,h2_candidate_zero_requests,h2_candidate_world_zero_requests);
    app_world_candidate_destroy(candidate);g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();return 0;
}
static int h2_candidate_oom(void)
{
    CHECK(h2_setup(true),"H2_SETUP");
    h2_saved[0]=h2_world;
    CHECK(h2_command("spec previous 77",true),"H2_CANDIDATE_OOM_HISTORY_SEED");h2_saved[1]=h2_world;
    CHECK(h2_command("undo",true)&&!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_OOM_REDO_SEED");
    size_t undo=g_history.undo_count,redo=g_history.redo_count;
    uint64_t revision=g_definition_revision,identity=g_identity_next_serial,serial=g_app_candidate_serial;
    g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();
    h2_candidate_fail_outer=1;h2_candidate_meter_begin();
    AppWorldCandidate *candidate=app_world_candidate_create(&h2_world);
    h2_candidate_track=0;h2_candidate_fail_outer=0;
    CHECK(!candidate&&h2_candidate_calls==1&&!h2_candidate_frees,"H2_CANDIDATE_OUTER_OOM");
    CHECK(g_app_candidate_serial==serial&&!g_app_world_candidate_pool_count,"H2_CANDIDATE_OUTER_OOM_NO_OWNER");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_OUTER_OOM_LIVE_BYTES");
    h2_candidate_poison=1;h2_candidate_fail_control=1;h2_candidate_meter_begin();
    candidate=app_world_candidate_create(&h2_world);
    h2_candidate_track=0;h2_candidate_fail_control=0;h2_candidate_poison=0;
    CHECK(!candidate&&h2_candidate_calls==1&&h2_candidate_frees==1&&!h2_candidate_block,
        "H2_CANDIDATE_CONTROL_OOM_RELEASES_OWNER");
    /* This constructor has always consumed an internal candidate serial
     * after acquiring the outer object; it is not an identity-ledger id. */
    CHECK(g_app_candidate_serial==serial+1&&!g_app_world_candidate_pool_count,"H2_CANDIDATE_CONTROL_OOM_SERIAL");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_CANDIDATE_CONTROL_OOM_LIVE_BYTES");
    CHECK(g_history.undo_count==undo&&g_history.redo_count==redo&&!g_history.grouping,"H2_CANDIDATE_OOM_HISTORY");
    CHECK(g_definition_revision==revision&&g_identity_next_serial==identity&&!g_identity_pending_count,
        "H2_CANDIDATE_OOM_DEFINITION_AND_IDENTITY");
    candidate=app_world_candidate_create(&h2_world);
    CHECK(candidate&&h2_candidate_metadata_empty(candidate)&&!memcmp(&candidate->before,&h2_world,sizeof(World))&&
        !memcmp(&candidate->after,&h2_world,sizeof(World)),"H2_CANDIDATE_OOM_RETRY");
    app_world_candidate_destroy(candidate);
    CHECK(h2_command("redo",true)&&!memcmp(&h2_world,&h2_saved[1],sizeof(World)),"H2_CANDIDATE_OOM_REDO_BYTES");
    puts("H2_CANDIDATE_OOM outer=refused control=refused+freed live=unchanged history=unchanged retry=ok");return 0;
}

static int h2_subgrid_candidate_pool(void)
{
    CHECK(h2_setup(true),"H2_SETUP");
    for(int enabled=0;enabled<2;++enabled){
        g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();h2_empty_cache();
        g_app_world_candidate_pool_enabled=enabled!=0;
        for(int pass=0;pass<3;++pass){
            /* Pass 0: both pools empty. Pass 1: both warm. Pass 2: empty
             * only the WorldSnapshot pool, exactly as H2 timing cold does. */
            if(pass==2)h2_empty_cache();
            AppWorldCandidate *active=g_active_app_candidate;
            h2_meter_begin();h2_candidate_meter_begin();
            bool accepted=h2_child(2,2,true);
            h2_track=0;h2_candidate_track=0;
            CHECK(accepted,"H2_SUBGRID_POOL_ACCEPTED");
            CHECK(g_app_world_candidate_pool_enabled==(enabled!=0),"H2_SUBGRID_POOL_FLAG_RESTORED");
            CHECK(g_active_app_candidate==active,"H2_SUBGRID_POOL_ACTIVE_OWNER_RESTORED");
            CHECK(h2_candidate_calls==(pass==0?1:0),pass==0?
                "H2_SUBGRID_POOL_COLD_ONE_CANDIDATE":"H2_SUBGRID_POOL_WARM_NO_FRESH_CANDIDATE");
            CHECK(h2_world_calls==(pass==1?2:3),"H2_SUBGRID_POOL_WORLD_BUDGET_UNCHANGED");
            CHECK(g_app_world_candidate_pool_count<=APP_WORLD_CANDIDATE_POOL_MAX,"H2_SUBGRID_POOL_BOUND");
            printf("H2_SUBGRID_POOL enabled=%d pass=%d candidate_calls=%zu world_calls=%zu cached=%zu retained_bytes=%zu bound_bytes=%zu\n",
                enabled,pass,h2_candidate_calls,h2_world_calls,g_app_world_candidate_pool_count,
                g_app_world_candidate_pool_count*sizeof(AppWorldCandidate),APP_WORLD_CANDIDATE_POOL_MAX*sizeof(AppWorldCandidate));
        }
        CHECK(g_app_world_candidate_pool_count==1,"H2_SUBGRID_POOL_ONE_SEQUENTIAL_OWNER");
    }
    g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();return 0;
}
static int h2_subgrid_candidate_pool_failure(void)
{
    CHECK(h2_setup(true),"H2_SETUP");
    CHECK(h2_command("guide 1 1 v grid:2:u:1",false),"H2_SUBGRID_POOL_GUIDE_SETUP");
    h2_saved[0]=h2_world;
    for(int enabled=0;enabled<2;++enabled){
        g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();
        g_app_world_candidate_pool_enabled=enabled!=0;g_revalidate_error[0]='\0';
        AppWorldCandidate *active=g_active_app_candidate;
        h2_candidate_meter_begin();bool accepted=h2_child(2,2,true);h2_candidate_track=0;
        CHECK(!accepted&&g_revalidate_error[0]&&h2_candidate_calls==1,"H2_SUBGRID_POOL_REACHED_FULL_VALIDATOR");
        CHECK(g_app_world_candidate_pool_enabled==(enabled!=0),"H2_SUBGRID_POOL_FAILURE_FLAG_RESTORED");
        CHECK(g_active_app_candidate==active,"H2_SUBGRID_POOL_FAILURE_ACTIVE_RESTORED");
        CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_SUBGRID_POOL_FAILURE_LIVE_BYTES");
        CHECK(g_app_world_candidate_pool_count==1,"H2_SUBGRID_POOL_FAILURE_RETURNED_OWNER");
        AppWorldCandidate *retired=g_app_world_candidate_pool[0];
        CHECK(!retired->stagger_facts&&!retired->stagger_capacity&&!retired->operation.stagger_count&&
            !retired->operation.stagger_steps,"H2_SUBGRID_POOL_FAILURE_NO_STAGGER_RESOURCE");
        printf("H2_SUBGRID_POOL_FAILURE enabled=%d flag=restored active=restored live=unchanged\n",enabled);
    }
    g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();return 0;
}
static int h2_subgrid_candidate_pool_oom(void)
{
    CHECK(h2_setup(true),"H2_SETUP");h2_saved[0]=h2_world;
    size_t undo=g_history.undo_count,redo=g_history.redo_count;
    uint64_t revision=g_definition_revision,identity=g_identity_next_serial;
    for(int enabled=0;enabled<2;++enabled){
        for(int inner=0;inner<2;++inner){
            h2_world=h2_saved[0];
            g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();h2_empty_cache();
            g_app_world_candidate_pool_enabled=enabled!=0;
            h2_candidate_fail_outer=!inner;h2_candidate_fail_control=inner;
            AppWorldCandidate *active=g_active_app_candidate;
            h2_candidate_meter_begin();bool accepted=h2_child(2,2,true);h2_candidate_track=0;
            h2_candidate_fail_outer=h2_candidate_fail_control=0;
            CHECK(!accepted&&h2_candidate_calls==1&&h2_candidate_frees==(size_t)inner,"H2_SUBGRID_POOL_OOM_REFUSED_AND_RELEASED");
            CHECK(strstr(scene_last_error(),"I32: candidate World allocation failed")!=NULL,
                "H2_SUBGRID_POOL_OOM_PRIMARY_ERROR");
            CHECK(g_app_world_candidate_pool_enabled==(enabled!=0),"H2_SUBGRID_POOL_OOM_FLAG_RESTORED");
            CHECK(g_active_app_candidate==active&&!g_app_world_candidate_pool_count,"H2_SUBGRID_POOL_OOM_OWNER_RESTORED");
            CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_SUBGRID_POOL_OOM_LIVE_BYTES");
            CHECK(g_history.undo_count==undo&&g_history.redo_count==redo&&!g_history.grouping,
                "H2_SUBGRID_POOL_OOM_HISTORY");
            CHECK(g_definition_revision==revision&&g_identity_next_serial==identity&&!g_identity_pending_count,
                "H2_SUBGRID_POOL_OOM_COUNTERS");
            CHECK(h2_child(2,2,true),"H2_SUBGRID_POOL_OOM_RETRY");
            CHECK(g_app_world_candidate_pool_enabled==(enabled!=0),"H2_SUBGRID_POOL_OOM_RETRY_FLAG");
            printf("H2_SUBGRID_POOL_OOM enabled=%d inner=%d flag=restored live=unchanged retry=ok\n",enabled,inner);
        }
        h2_world=h2_saved[0];
        g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();h2_empty_cache();
        g_app_world_candidate_pool_enabled=enabled!=0;
        h2_candidate_meter_begin();bool accepted=h2_child(2,0,true);h2_candidate_track=0;
        CHECK(!accepted&&!h2_candidate_calls,"H2_SUBGRID_POOL_CHILD_REFUSAL_BEFORE_SCOPE");
        CHECK(g_app_world_candidate_pool_enabled==(enabled!=0)&&!g_active_app_candidate,
            "H2_SUBGRID_POOL_CHILD_REFUSAL_FLAG");
        CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_SUBGRID_POOL_CHILD_REFUSAL_BYTES");
        h2_empty_cache();h2_fail_world=1;h2_meter_begin();h2_candidate_meter_begin();
        accepted=h2_child(2,2,true);h2_track=0;h2_candidate_track=0;h2_fail_world=0;
        CHECK(!accepted&&!h2_candidate_calls&&h2_world_calls==1,"H2_SUBGRID_POOL_SNAPSHOT_OOM_BEFORE_SCOPE");
        CHECK(g_app_world_candidate_pool_enabled==(enabled!=0)&&!g_active_app_candidate,
            "H2_SUBGRID_POOL_SNAPSHOT_OOM_FLAG");
        CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_SUBGRID_POOL_SNAPSHOT_OOM_BYTES");
    }
    g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();return 0;
}
typedef struct {
    AppWorldCandidate *owner;
    size_t cached;
    unsigned divisions;
    bool entered,owner_before,owner_after,flag_restored,pool_unchanged;
} H2ExactAfter;
static bool h2_subgrid_exact_after_evaluate(void *after,GeoEvalContext *sources,void *opaque)
{
    H2ExactAfter *witness=opaque;witness->entered=true;
    witness->owner_before=g_active_app_candidate==witness->owner&&after==&witness->owner->after&&
        sources==geo_candidate_sources(app_candidate_core(witness->owner->control));
    if(!witness->owner_before)return false;
    char text[160];snprintf(text,sizeof text,
        "subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions u %u v 2",witness->divisions);
    char *tokens[SCENE_MAX_TOKENS];int count=split_tokens(text,tokens,SCENE_MAX_TOKENS);
    bool accepted=apply_subgrid_line_with_snapshot("h2",1,tokens,count,(World *)after);
    witness->owner_after=g_active_app_candidate==witness->owner;
    witness->flag_restored=!g_app_world_candidate_pool_enabled;
    witness->pool_unchanged=g_app_world_candidate_pool_count==witness->cached;
    return accepted;
}
static int h2_subgrid_candidate_exact_after(bool setup)
{
    if(setup)CHECK(h2_setup(true),"H2_SETUP");
    g_app_world_candidate_pool_enabled=false;h2_saved[0]=h2_world;
    AppWorldCandidate *outer=app_world_candidate_create(&h2_world);
    CHECK(outer!=NULL,"H2_SUBGRID_POOL_EXACT_AFTER_SETUP");
    H2ExactAfter witness={0};witness.owner=outer;witness.cached=g_app_world_candidate_pool_count;
    const ReferenceGrid *child=world_find_grid(&h2_world,2);
    CHECK(child!=NULL,"H2_SUBGRID_POOL_EXACT_AFTER_CHILD");
    witness.divisions=child->divisions[0]==2?3:2;
    AppWorldCandidate *previous=g_active_app_candidate;
    /* A real evaluation creates the source graph before the callback. Merely
     * setting the active pointer would invent an invalid candidate lifecycle. */
    h2_candidate_meter_begin();
    GeoCandidateStatus status=app_world_candidate_evaluate(outer,h2_subgrid_exact_after_evaluate,&witness);
    h2_candidate_track=0;
    CHECK(witness.entered&&witness.owner_before,"H2_SUBGRID_POOL_EXACT_AFTER_REAL_EVALUATION");
    CHECK(status==GEO_CANDIDATE_OK&&!h2_candidate_calls&&g_app_world_candidate_pool_count==witness.cached,
        "H2_SUBGRID_POOL_EXACT_AFTER_NO_ALLOCATION_OR_POOL_CHANGE");
    CHECK(witness.owner_after&&witness.flag_restored&&witness.pool_unchanged&&
        !g_app_world_candidate_pool_enabled&&g_active_app_candidate==previous,
        "H2_SUBGRID_POOL_EXACT_AFTER_OWNER_AND_FLAG");
    CHECK(!memcmp(&outer->before,&h2_saved[0],sizeof(World)),"H2_SUBGRID_POOL_EXACT_AFTER_BEFORE_UNCHANGED");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_SUBGRID_POOL_EXACT_AFTER_LIVE_UNCHANGED");
    child=world_find_grid(&outer->after,2);
    CHECK(child&&child->divisions[0]==witness.divisions,"H2_SUBGRID_POOL_EXACT_AFTER_DEFINITION_CHANGED");
    app_world_candidate_destroy(outer);h2_candidate_empty_pool();
    puts("H2_SUBGRID_POOL_EXACT_AFTER evaluation=real candidate_calls=0 pool=unchanged owner=restored before=unchanged live=unchanged");
    return 0;
}
static int h2_subgrid_candidate_pool_owner(void)
{
    CHECK(h2_setup(true),"H2_SETUP");
    g_app_world_candidate_pool_enabled=false;h2_candidate_empty_pool();
    AppWorldCandidate *outer=app_world_candidate_create(&h2_world);
    CHECK(outer!=NULL,"H2_SUBGRID_POOL_OUTER_SETUP");
    outer->operation.boundary_keyed=true;outer->operation.boundary_id=77;
    outer->stagger_facts=malloc(sizeof *outer->stagger_facts);
    CHECK(outer->stagger_facts!=NULL,"H2_SUBGRID_POOL_OUTER_SIDECAR");
    memset(outer->stagger_facts,0x6d,sizeof *outer->stagger_facts);
    outer->stagger_capacity=outer->operation.stagger_count=1;outer->operation.stagger_steps=11;
    AppWorldCandidate *saved=malloc(sizeof *saved);
    CHECK(saved!=NULL,"H2_SUBGRID_POOL_OUTER_WITNESS");memcpy(saved,outer,sizeof *saved);
    g_active_app_candidate=outer;
    h2_candidate_meter_begin();bool accepted=h2_child(2,2,true);h2_candidate_track=0;
    CHECK(accepted&&h2_candidate_calls==1,"H2_SUBGRID_POOL_INNER_DISTINCT_CREATED");
    CHECK(!g_app_world_candidate_pool_enabled&&g_active_app_candidate==outer,
        "H2_SUBGRID_POOL_NESTED_OWNER_AND_FLAG");
    CHECK(g_app_world_candidate_pool_count==1&&g_app_world_candidate_pool[0]!=outer,
        "H2_SUBGRID_POOL_LIVE_OWNER_NOT_CACHED");
    CHECK(!memcmp(outer,saved,sizeof *outer)&&h2_bytes_are(outer->stagger_facts,sizeof *outer->stagger_facts,0x6d),
        "H2_SUBGRID_POOL_OUTER_COMPLETE_BYTES_AND_SIDECAR");
    free(saved);g_active_app_candidate=NULL;app_world_candidate_destroy(outer);
    /* Exercise the existing exact-after branch with a real active owner.
     * It needs no inner allocation and must leave the pool inventory alone. */
    int exact=h2_subgrid_candidate_exact_after(false);if(exact)return exact;
    puts("H2_SUBGRID_POOL_OWNER nested=distinct outer-bytes=unchanged sidecar=unchanged exact-after=zero-allocation");return 0;
}

static int h2_cost(bool existing,bool warm)
{
    CHECK(h2_setup(existing),"H2_SETUP");
    h2_empty_cache();g_reference_capturing=true;
    if(warm)CHECK(h2_child(existing?2:3,2,true),"H2_WARM_SETUP");
    h2_meter_begin();bool ok=h2_child(2,2,true);h2_track=0;
    CHECK(ok,"H2_SUBGRID_ACCEPTED");
    printf("H2_COST existing=%d warm=%d World=%zu calls=%zu bytes=%zu\n",existing,warm,sizeof(World),h2_world_calls,h2_world_bytes);
#ifdef H2_COPY_METER
    printf("H2_COPY calls=%zu bytes=%zu\n",h2_copy_calls,h2_copy_bytes);
#endif
    h2_digest("accepted",&h2_world);
    /* Direct invocation opens its own AppCandidate during revalidation. Its
     * two immutable byte witnesses are included: one handler snapshot + two
     * witnesses when cold, and only those two witnesses when warm. */
    CHECK(h2_world_calls==(warm?2:3),warm?"H2_SUBGRID_WARM_REUSES_ONE_SNAPSHOT":"H2_SUBGRID_COLD_ALLOCATES_ONE_WORLD");
    return 0;
}
static int h2_calibration(void)
{
    h2_meter_begin();void *a=h2_malloc(sizeof(World)),*b=h2_calloc(1,sizeof(World)),*c=h2_malloc(17);h2_track=0;
    CHECK(a&&b&&c,"H2_METER_ALLOCATION");free(a);free(b);free(c);
    CHECK(h2_world_calls==2&&h2_world_bytes==2*sizeof(World),"H2_METER_EXACT_SIZE");
    h2_fail_world=1;h2_meter_begin();a=h2_malloc(sizeof(World));h2_track=0;h2_fail_world=0;
    CHECK(!a&&h2_world_calls==1,"H2_METER_OOM_INJECTOR");
#ifdef H2_COPY_METER
    h2_saved[0].app.canvas_pos_count=13;
    h2_saved[1].app.canvas_pos_count=17;
    h2_meter_begin();
    h2_saved[0]=h2_saved[1];
    memcpy(&h2_saved[1],&h2_saved[0],sizeof(World));
    h2_track=0;
    printf("H2_COPY_METER assignment+memcpy calls=%zu bytes=%zu\n",h2_copy_calls,h2_copy_bytes);
    CHECK(h2_copy_calls==2&&h2_copy_bytes==2*sizeof(World)&&h2_saved[0].app.canvas_pos_count==17,"H2_COPY_METER_SEES_ASSIGNMENT_AND_MEMCPY");
#endif
    printf("H2_METER calibrated World=%zu\n",sizeof(World));return h2_candidate_calibration();
}
static int h2_oom(bool existing,bool nested)
{
    CHECK(h2_setup(existing),"H2_SETUP");
    /* A real redo entry must survive the refused operation. */
    h2_saved[0]=h2_world;
    CHECK(h2_command("spec previous 77",true),"H2_HISTORY_SETUP");h2_saved[1]=h2_world;
    CHECK(h2_command("undo",true)&&!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_HISTORY_REDO_SEED");
    size_t undo=g_history.undo_count,redo=g_history.redo_count;
    uint64_t revision=g_definition_revision,serial=g_identity_next_serial;
    WorldSnapshot outer[2]={{NULL},{NULL}};
    h2_empty_cache();
    if(nested){
        CHECK(world_snapshot_take(&outer[0],&h2_world)&&world_snapshot_take(&outer[1],&h2_world),"H2_OUTER_LEASE_SETUP");
        outer[0].copy->app.canvas_pos_count=7;outer[1].copy->app.canvas_pos_count=9;
        h2_saved[2]=*outer[0].copy;h2_saved[3]=*outer[1].copy;
    }
    h2_fail_world=1;h2_meter_begin();bool accepted=h2_child(2,2,true);h2_track=0;h2_fail_world=0;
    CHECK(!accepted&&h2_world_calls==1,"H2_OOM_DIRECT_ALLOCATION");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_OOM_DIRECT_ZERO_WRITE");
    CHECK(strstr(scene_last_error(),"I32: subgrid trial allocation failed")!=NULL,"H2_OOM_DIRECT_PRIMARY_ERROR");
    h2_fail_world=1;h2_meter_begin();accepted=h2_child(2,2,false);h2_track=0;h2_fail_world=0;
    /* Public candidate capture attempts its optional before-byte witness
     * first and falls back to a digest; the handler's required lease then
     * refuses. Both are real allocator calls, not a forged handler result. */
    CHECK(!accepted&&h2_world_calls==2,"H2_OOM_ACTUAL_ALLOCATION");
    if(existing){
        CHECK(reference_preview_pending()&&!reference_preview_valid(),"H2_OOM_INVALID_IMPACT_PREVIEW");
        CHECK(g_preview.issue_count==1&&strstr(g_preview.issues[0].actual,"I32: subgrid trial allocation failed"),"H2_OOM_PREVIEW_PRIMARY_ERROR");
    }else CHECK(strstr(scene_last_error(),"I32: subgrid trial allocation failed")!=NULL,"H2_OOM_PRIMARY_ERROR");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_OOM_WORLD_BYTES");
    CHECK(g_history.undo_count==undo&&g_history.redo_count==redo&&!g_history.grouping,"H2_OOM_HISTORY_COUNTS");
    CHECK(g_definition_revision==revision&&g_identity_next_serial==serial&&!g_identity_pending_count,"H2_OOM_COUNTERS");
    if(nested){
        CHECK(!memcmp(outer[0].copy,&h2_saved[2],sizeof(World))&&!memcmp(outer[1].copy,&h2_saved[3],sizeof(World)),"H2_NESTED_LEASE_BYTES");
        world_snapshot_release(&outer[1]);world_snapshot_release(&outer[0]);
    }
    if(existing)CHECK(h2_command("cancel-preview",true),"H2_OOM_CANCEL_INVALID_PREVIEW");
    CHECK(h2_command("redo",true)&&!memcmp(&h2_world,&h2_saved[1],sizeof(World)),"H2_OOM_REDO_BYTES");
    CHECK(h2_command("undo",true)&&!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_OOM_UNDO_BYTES");
    CHECK(h2_child(2,2,true),"H2_OOM_RETRY");
    printf("H2_OOM existing=%d nested=%d world=unchanged history=unchanged counters=unchanged retry=ok\n",existing,nested);return 0;
}
static int h2_rollback(void)
{
    CHECK(h2_setup(true),"H2_SETUP");
    CHECK(h2_command("guide 1 1 v grid:2:u:1",false),"H2_GUIDE_SETUP");
    h2_saved[0]=h2_world;g_reference_capturing=true;
    CHECK(!h2_child(2,2,true),"H2_DEPENDENT_REJECTED");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_ROLLBACK_WORLD_BYTES");
    const ReferenceGrid *trial=world_find_grid(&g_reference_trial,2);
    CHECK(trial&&trial->divisions[0]==2,"H2_TRIAL_RETAINS_REJECTED_DEFINITION");
    printf("H2_REFUSAL %s\n",scene_last_error());h2_digest("rollback",&h2_world);
    /* New-child rollback after a downstream full-world failure also needs the
     * original unused slot bytes, not merely a decremented item count. */
    /* Inject an invalid pre-existing child after the handler's local check
     * boundary. The new child uses a different, valid cell, so duplicate-cell
     * rejection cannot accidentally satisfy this full-validator witness. */
    world_find_grid_mut(&h2_world,2)->divisions[0]=0;
    h2_saved[0]=h2_world;
    char text[]="subgrid 3 parent 1 cell u min line:0 v line:0 line:1 divisions u 2 v 2";
    char *tokens[SCENE_MAX_TOKENS];int count=split_tokens(text,tokens,SCENE_MAX_TOKENS);
    g_revalidate_error[0]='\0';
    CHECK(!apply_subgrid_line_with_snapshot("h2",1,tokens,count,&h2_world),"H2_NEW_FULL_VALIDATION_REJECTED");
    CHECK(g_revalidate_error[0]&&strstr(g_revalidate_error,"I25"),"H2_NEW_FAILURE_REACHED_FULL_VALIDATOR");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_NEW_ROLLBACK_UNUSED_SLOT_BYTES");
    puts("H2_ROLLBACK existing=ok new=ok");return 0;
}
static int h2_rejections(void)
{
    CHECK(h2_setup(true),"H2_SETUP");h2_saved[0]=h2_world;g_reference_capturing=true;
    CHECK(!h2_child(2,0,true),"H2_INVALID_DIVISIONS_REJECTED");
    CHECK(!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_INVALID_DIVISIONS_ZERO_WRITE");
    CHECK(strstr(scene_last_error(),"I25")!=NULL,"H2_INVALID_DIVISIONS_REASON");
    const ReferenceGrid *trial=world_find_grid(&g_reference_trial,2);
    CHECK(trial&&trial->divisions[0]==0,"H2_INVALID_TRIAL_NOT_OLD_DEFINITION");
    printf("H2_REFUSAL %s\n",scene_last_error());h2_digest("rejected",&h2_world);
    return 0;
}
static int h2_public(void)
{
    CHECK(h2_setup(false),"H2_SETUP");
    char error[192];CHECK(identity_set_epoch(&h2_world,"0123456789abcdef0123456789abcdef",error,sizeof error),"H2_EPOCH");
    CHECK(h2_command("identity-ledger activate",true),"H2_IDENTITY_ACTIVE");history_clear();
    h2_saved[0]=h2_world;
    CHECK(h2_child(2,3,false),"H2_CREATE_PUBLIC");h2_saved[1]=h2_world;
    CHECK(g_history.undo_count==1&&!g_history.redo_count,"H2_CREATE_ONE_HISTORY");
    CHECK(h2_command("undo",true)&&!memcmp(&h2_world,&h2_saved[0],sizeof(World)),"H2_PUBLIC_UNDO_BYTES");
    CHECK(h2_command("redo",true)&&!memcmp(&h2_world,&h2_saved[1],sizeof(World)),"H2_PUBLIC_REDO_BYTES");
    uint64_t serial=g_identity_next_serial,revision=g_definition_revision;
    CHECK(h2_command("preview subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions u 2 v 2",true),"H2_EXPLICIT_PREVIEW");
    CHECK(reference_preview_valid()&&!memcmp(&h2_world,&h2_saved[1],sizeof(World)),"H2_PREVIEW_ZERO_WRITE");
    CHECK(g_identity_next_serial==serial&&g_definition_revision==revision&&g_history.undo_count==1,"H2_PREVIEW_ZERO_COUNTERS");
    CHECK(h2_command("cancel-preview",true)&&!memcmp(&h2_world,&h2_saved[1],sizeof(World)),"H2_CANCEL_BYTES");
    CHECK(h2_command("preview subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions u 2 v 2",true),"H2_PREVIEW_AGAIN");
    char confirm[64];snprintf(confirm,sizeof confirm,"confirm %u",reference_preview_token());
    CHECK(h2_command(confirm,true),"H2_CONFIRM");h2_saved[2]=h2_world;
    CHECK(g_history.undo_count==2&&!g_history.redo_count,"H2_CONFIRM_ONE_HISTORY");
    CHECK(h2_command("undo",true)&&!memcmp(&h2_world,&h2_saved[1],sizeof(World)),"H2_CONFIRM_UNDO_BYTES");
    CHECK(h2_command("redo",true)&&!memcmp(&h2_world,&h2_saved[2],sizeof(World)),"H2_CONFIRM_REDO_BYTES");
    CHECK(h2_command("history-begin",true),"H2_GROUP_BEGIN");
    CHECK(h2_command("subgrid 3 parent 1 cell u min line:0 v line:0 line:1 divisions u 2 v 2",true),"H2_GROUP_FIRST_STEP");
    CHECK(h2_command("timber 77 20 20 role primary",true),"H2_GROUP_IDENTITY_STEP");
    uint64_t group_serial=g_identity_next_serial;
    CHECK(group_serial>serial,"H2_GROUP_ISSUED_SERIAL");
    h2_empty_cache();h2_fail_world=1;h2_meter_begin();
    bool accepted=h2_command("subgrid 4 parent 1 cell u line:1 max v line:0 line:1 divisions u 2 v 2",true);
    h2_track=0;h2_fail_world=0;
    CHECK(!accepted&&!memcmp(&h2_world,&h2_saved[2],sizeof(World)),"H2_GROUP_FAILURE_ROLLBACK");
    CHECK(!g_history.grouping&&g_history.undo_count==2&&!g_history.redo_count,"H2_GROUP_FAILURE_HISTORY");
    CHECK(g_identity_next_serial==group_serial,"H2_GROUP_PRESERVES_COMMITTED_HIGH_WATER");
    h2_digest("public-final",&h2_world);world_dump_dsl(&h2_world,stdout);
    puts("H2_PUBLIC preview=cancel+confirm history=undo+redo group=atomic identity=unchanged-on-failure");return 0;
}
static int h2_benchmark(unsigned rounds,bool existing,bool capture,bool cold)
{
    CHECK(h2_setup(existing),"H2_SETUP");h2_empty_cache();g_reference_capturing=capture;
    h2_saved[0]=h2_world;
    clock_t start=clock();
    for(unsigned i=0;i<rounds;++i){
        if(cold)h2_empty_cache();
        if(!existing)h2_world=h2_saved[0];
        CHECK(h2_child(2,2,true),"H2_BENCH_ACCEPTED");
    }
    double elapsed=(double)(clock()-start)/CLOCKS_PER_SEC;
    printf("H2_BENCH rounds=%u existing=%d capture=%d cold=%d cpu_seconds=%.9f\n",rounds,existing,capture,cold,elapsed);
    h2_digest("benchmark-final",&h2_world);return 0;
}
int main(int argc,char **argv)
{
    if(argc<2)return 64;
    const char *mode=argv[1];
    if(!strcmp(mode,"calibration"))return h2_calibration();
    if(!strcmp(mode,"cost-create"))return h2_cost(false,false);
    if(!strcmp(mode,"cost-redeclare"))return h2_cost(true,false);
    if(!strcmp(mode,"cost-warm"))return h2_cost(true,true);
    if(!strcmp(mode,"oom-create"))return h2_oom(false,false);
    if(!strcmp(mode,"oom-redeclare"))return h2_oom(true,false);
    if(!strcmp(mode,"oom-nested"))return h2_oom(true,true);
    if(!strcmp(mode,"rollback"))return h2_rollback();
    if(!strcmp(mode,"rejections"))return h2_rejections();
    if(!strcmp(mode,"public"))return h2_public();
    if(!strcmp(mode,"candidate-fresh"))return h2_candidate_fresh();
    if(!strcmp(mode,"candidate-bytes"))return h2_candidate_fresh();
    if(!strcmp(mode,"candidate-reuse"))return h2_candidate_reuse();
    if(!strcmp(mode,"candidate-oom"))return h2_candidate_oom();
    if(!strcmp(mode,"subgrid-pool"))return h2_subgrid_candidate_pool();
    if(!strcmp(mode,"subgrid-pool-failure"))return h2_subgrid_candidate_pool_failure();
    if(!strcmp(mode,"subgrid-pool-oom"))return h2_subgrid_candidate_pool_oom();
    if(!strcmp(mode,"subgrid-pool-owner"))return h2_subgrid_candidate_pool_owner();
    if(!strcmp(mode,"subgrid-pool-exact-after"))return h2_subgrid_candidate_exact_after(true);
    if(!strcmp(mode,"benchmark")&&argc==6)return h2_benchmark((unsigned)strtoul(argv[2],NULL,10),atoi(argv[3]),atoi(argv[4]),atoi(argv[5]));
    return 64;
}
