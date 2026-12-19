/* Y3 final-stage invariant witness. The bridge suite establishes the real R03,
 * R11, R17 and PF6 entry/receipt paths. This narrower C witness installs their
 * documented retained-slot tags around real evaluated and sealed candidates,
 * then calls the common last write barrier directly, independently of every
 * transport's early guard. It never supplies a fake transaction or World. */
#ifdef _WIN32
#undef _WIN32
#endif
#define GEOMETRY_BRIDGE_ENTRYPOINT y3_unused_bridge_main
#include "../geometry-web/web_bridge.c"
#undef GEOMETRY_BRIDGE_ENTRYPOINT

#define CHECK(c,n) do { if(!(c)){fprintf(stderr,"ASSERT:%s\n",n);return 1;} } while(0)

static AppWorldCandidate *y3_candidate(const char *name)
{
    AppWorldCandidate *candidate=app_world_candidate_create(&g_world);
    if(!candidate)return NULL;
    char *tokens[]={"spec",(char *)name,"25"};
    AppSceneCandidateCall call={"y3-native",1,tokens,3,&g_world,candidate,true,false,false};
    if(app_world_candidate_evaluate(candidate,app_scene_candidate_apply,&call)!=GEO_CANDIDATE_OK||
       !app_world_candidate_seal(candidate)){app_world_candidate_destroy(candidate);return NULL;}
    return candidate;
}

static int stage_case(const char *owner,bool same_family)
{
    memset(&g_world,0,sizeof g_world);
    CHECK(feed_line("y3-native",1,"spec y3_live 1",&g_world),"Y3_NATIVE_LIVE_SETUP");
    CHECK(feed_line("y3-native",2,"spec y3_history 2",&g_world),"Y3_NATIVE_HISTORY_SETUP");
    CHECK(history_undo(&g_world),"Y3_NATIVE_REDO_SETUP");
    AppWorldCandidate *first=y3_candidate("y3_owner"),*second=y3_candidate("y3_peer");
    CHECK(first&&second,"Y3_NATIVE_REAL_SEALED_CANDIDATES");
    char *label=!strcmp(owner,"r03")?"framing-template-transaction":
        !strcmp(owner,"r11")?"timber-edit-transaction":
        !strcmp(owner,"r17")?"boundary-pair begin 1 2":"panel-fill-builder";
    CHECK(reference_stage(first,&label,1,true),"Y3_NATIVE_FIRST_STAGE");
    if(strcmp(owner,"r17"))g_preview.engineering_batch=true;
    if(!strcmp(owner,"r11"))g_preview.timber_batch=true;
    else if(!strcmp(owner,"r17"))g_preview.pair_batch=true;
    else if(!strcmp(owner,"pf6"))g_preview.pf6_batch=true;
    else CHECK(!strcmp(owner,"r03"),"Y3_NATIVE_KNOWN_OWNER");
    ReferencePreview *saved=malloc(sizeof *saved);World *live=malloc(sizeof *live);
    CHECK(saved&&live,"Y3_NATIVE_SNAPSHOT_MEMORY");
    *saved=g_preview;*live=g_world;
    AppHistory history=g_history;
    uint32_t token_serial=g_preview_serial;uint64_t identity_serial=g_identity_next_serial,revision=g_definition_revision;
    char *incoming=same_family?label:"engineering-transaction";
    CHECK(!reference_stage(second,&incoming,1,true),"Y3_NATIVE_STAGE_REJECTS_EXCLUSIVE_OWNER");
    CHECK(!memcmp(saved,&g_preview,sizeof *saved),"Y3_NATIVE_REJECT_RETAINS_EXACT_SLOT_BYTES");
    CHECK(g_preview_serial==token_serial,"Y3_NATIVE_REJECT_DOES_NOT_ALLOCATE_TOKEN");
    CHECK(!memcmp(live,&g_world,sizeof *live),"Y3_NATIVE_REJECT_WORLD_ZERO_WRITE");
    CHECK(!memcmp(&history,&g_history,sizeof history)&&g_definition_revision==revision,
          "Y3_NATIVE_REJECT_HISTORY_REVISION_ZERO_WRITE");
    CHECK(g_identity_next_serial==identity_serial&&!g_identity_pending_count,"Y3_NATIVE_REJECT_ID_ZERO_WRITE");
    CHECK(app_world_candidate_current(first,&g_world),"Y3_NATIVE_ORIGINAL_SEAL_REACHABLE");
    CHECK(app_world_candidate_revalidate_retained(first,&g_world),"Y3_NATIVE_ORIGINAL_REVALIDATION_REACHABLE");
    identity_drop_serials();app_world_candidate_destroy(second);
    g_preview.ready=false;g_preview.transaction=NULL;app_world_candidate_destroy(first);
    free(saved);free(live);return 0;
}

static int soft_case(void)
{
    memset(&g_world,0,sizeof g_world);
    AppWorldCandidate *first=y3_candidate("y3_soft_a"),*second=y3_candidate("y3_soft_b");
    CHECK(first&&second,"Y3_NATIVE_SOFT_REAL_CANDIDATES");
    char *label="engineering-transaction";
    CHECK(reference_stage(first,&label,1,true),"Y3_NATIVE_SOFT_FIRST_STAGE");
    g_preview.engineering_batch=true;uint32_t token=g_preview.token;
    label="panel-fill-transaction";
    CHECK(reference_stage(second,&label,1,true),"Y3_NATIVE_SOFT_REPLACEMENT_REMAINS_ALLOWED");
    CHECK(g_preview.transaction==second&&g_preview.token!=token,"Y3_NATIVE_SOFT_REPLACEMENT_FRESH_TOKEN");
    CHECK(app_world_candidate_current(second,&g_world),"Y3_NATIVE_SOFT_REPLACEMENT_SEALED");
    g_preview.ready=false;g_preview.transaction=NULL;app_world_candidate_destroy(second);return 0;
}

static int fake_label_case(void)
{
    memset(&g_world,0,sizeof g_world);
    CHECK(feed_line("y3-native",1,"preview framing-template-transaction",&g_world),"Y3_NATIVE_FAKE_LABEL_REAL_ENTRY");
    CHECK(g_preview.ready&&!g_preview.valid&&!g_preview.engineering_batch,"Y3_NATIVE_FAKE_LABEL_IS_ORDINARY_INVALID");
    AppWorldCandidate *second=y3_candidate("y3_soft_recovery");
    CHECK(second,"Y3_NATIVE_FAKE_LABEL_REAL_RECOVERY");
    char *label="engineering-transaction";
    CHECK(reference_stage(second,&label,1,true),"Y3_NATIVE_FAKE_LABEL_SOFT_REPLACEMENT_ALLOWED");
    CHECK(g_preview.transaction==second&&app_world_candidate_current(second,&g_world),"Y3_NATIVE_FAKE_LABEL_RECOVERY_SEALED");
    g_preview.ready=false;g_preview.transaction=NULL;app_world_candidate_destroy(second);return 0;
}

int main(int argc,char **argv)
{
    if(argc==1)return 0; /* Registry smoke: launch only. */
    if(argc==2&&!strcmp(argv[1],"soft"))return soft_case();
    if(argc==3&&!strcmp(argv[1],"fake-label"))return fake_label_case();
    if(argc==3)return stage_case(argv[1],!strcmp(argv[2],"same"));
    return 2;
}
