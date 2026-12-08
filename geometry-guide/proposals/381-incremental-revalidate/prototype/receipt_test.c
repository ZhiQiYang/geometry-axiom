/* The safety oracle calls the unchanged production predicate independently.
 * Each case changes a real input, not an expected result or golden file. */
#define GEO381_INCREMENTAL_PROTOTYPE 1
#define GEOMETRY_BRIDGE_ENTRYPOINT geo381_unused_bridge_main
#include "../../../../geometry-web/web_bridge.c"

static World test_world;
static PlacementSurface test_surface;
static SpaceBoundarySurface test_boundary;
static Timber input_member;
static int failures;
static bool expect_reuse;
static unsigned extended_cases;
#define CHECK(c,label) do{if(!(c)){fprintf(stderr,"ASSERT:%s\n",label);++failures;}}while(0)

static void setup(void)
{
    memset(&test_surface,0,sizeof test_surface);memset(&test_boundary,0,sizeof test_boundary);
    test_surface.id=1;
    test_surface.frame=(GeoFrame){{0,0,0},{1,0,0},{0,1,0},{0,0,1}};
    test_surface.rect=(GeoRect2){0,0,1000,1000};
    test_boundary.id=1;test_boundary.outline.count=4;
    test_boundary.outline.v[0]=(GeoPoint2){0,0};test_boundary.outline.v[1]=(GeoPoint2){1000,0};
    test_boundary.outline.v[2]=(GeoPoint2){1000,1000};test_boundary.outline.v[3]=(GeoPoint2){0,1000};
    for(size_t i=0;i<4;++i)test_boundary.outline.fixity[i]=EDGE_FIXED;
    CHECK(timber_construct(1,0,27,33,true,TIMBER_ROLE_PRIMARY,0,&input_member),"construct");
    input_member.length=100;
}
static bool compare_at(uint64_t pass,const char *label,const SpaceBoundarySurface *boundary,GeoPoint2 uv,int direction,int depth)
{
    Timber expected,actual;memcpy(&expected,&input_member,sizeof expected);memcpy(&actual,&input_member,sizeof actual);
    bool full=timber_place_a0_on_surface(&expected,&test_surface,boundary,uv,(SurfaceDirection)direction,(SurfaceDepthSide)depth);
    bool incremental=geo381_validate_place(pass,&test_world,&actual,&test_surface,boundary,uv,direction,depth);
    CHECK(full==incremental,label);CHECK(!memcmp(&expected,&actual,sizeof actual),"member-output-bytes");
    return full;
}
static bool compare(const char *label,const SpaceBoundarySurface *boundary,GeoPoint2 uv,int direction,int depth)
{return compare_at(geo381_begin_pass(),label,boundary,uv,direction,depth);}
/* Assert both visible bytes and whether the current proof was usable. This
 * prevents an always-full implementation from passing the safety oracle. */
static void check_call(uint64_t pass,const char *label,const SpaceBoundarySurface *boundary,
    GeoPoint2 uv,int direction,int depth,bool wanted,bool reuse)
{
    uint64_t executed=g_geo381_stats.place_executed,reused=g_geo381_stats.place_reused;
    CHECK(compare_at(pass,label,boundary,uv,direction,depth)==wanted,label);
    bool hit=expect_reuse&&reuse;
    CHECK(g_geo381_stats.place_executed==executed+(hit?0:1),label);
    CHECK(g_geo381_stats.place_reused==reused+(hit?1:0),label);
    ++extended_cases;
}
#define CALL(label,b,u,d,z,ok,hit) check_call(geo381_begin_pass(),label,b,u,d,z,ok,hit)
static void additional_cases(void)
{
    memset(&test_world,0,sizeof test_world);setup();input_member.id=9;
    GeoPoint2 uv={100,100};
    CALL("key-warm",&test_boundary,uv,0,0,true,false);
    CALL("key-repeat",&test_boundary,uv,0,0,true,true);
    /* Change one scalar at a time while every host byte stays fixed. Fields
     * not used by containment still survive in the returned Member bytes. */
    ++input_member.length;CALL("key-length",&test_boundary,uv,0,0,true,false);
    ++input_member.size_a;CALL("key-width",&test_boundary,uv,0,0,true,false);
    ++input_member.size_b;CALL("key-depth-size",&test_boundary,uv,0,0,true,false);
    input_member.role=TIMBER_ROLE_CUSTOM;CALL("key-role",&test_boundary,uv,0,0,true,false);
    ++input_member.cut_priority;CALL("key-priority",&test_boundary,uv,0,0,true,false);
    input_member.auto_length=!input_member.auto_length;CALL("key-auto-length",&test_boundary,uv,0,0,true,false);
    ++uv.u;CALL("key-u-only",&test_boundary,uv,0,0,true,false);
    ++uv.v;CALL("key-v-only",&test_boundary,uv,0,0,true,false);
    CALL("key-direction-only",&test_boundary,uv,2,0,true,false);
    CALL("key-depth-side-only",&test_boundary,uv,2,1,true,false);
    CALL("key-all-repeat",&test_boundary,uv,2,1,true,true);

    /* The failed predicate leaves its output unchanged, never replaces a
     * successful receipt and cannot itself become a successful cache hit. */
    GeoPoint2 outside={2000,2000};
    CALL("failed-predicate",&test_boundary,outside,2,1,false,false);
    CALL("failed-predicate-again",&test_boundary,outside,2,1,false,false);
    CALL("success-after-failure",&test_boundary,uv,2,1,true,true);

    /* The optional boundary changes the actual domain; removing it must not
     * reuse success from a larger polygon when the own rectangle is small. */
    setup();input_member.id=10;uv=(GeoPoint2){100,100};test_surface.rect.max_u=50;
    CALL("presence-warm",&test_boundary,uv,0,0,true,false);
    CALL("presence-repeat",&test_boundary,uv,0,0,true,true);
    CALL("presence-removed",NULL,uv,0,0,false,false);
    CALL("presence-removed-again",NULL,uv,0,0,false,false);
    CALL("presence-restored",&test_boundary,uv,0,0,true,false);

    /* No leaf may alias another host that occupies the same direct-map slot.
     * Both logical hosts remain unchanged while this one pass alternates. */
    setup();input_member.id=11;uint32_t first_host=test_surface.id;
    uint64_t pass=geo381_begin_pass();
    check_call(pass,"same-pass-first",NULL,uv,0,0,true,false);
    check_call(pass,"same-pass-repeat",NULL,uv,0,0,true,true);
    test_surface.id=first_host+WORLD_MAX_PLACEMENTS;test_surface.rect.max_u=50;
    check_call(pass,"host-slot-collision",NULL,uv,0,0,false,false);
    test_surface.id=first_host;test_surface.rect.max_u=1000;
    check_call(pass,"host-slot-return",NULL,uv,0,0,true,false);
    check_call(pass,"host-slot-return-repeat",NULL,uv,0,0,true,true);

    /* Member slots are likewise an index, not identity. A collision must not
     * copy the old id, role or dimensions into a different member. */
    setup();input_member.id=13;uint32_t first_member=input_member.id;
    CALL("member-slot-first",NULL,uv,0,0,true,false);
    input_member.id=first_member+WORLD_MAX_TIMBERS;
    CALL("member-slot-collision",NULL,uv,0,0,true,false);
    CALL("member-slot-collision-repeat",NULL,uv,0,0,true,true);
    input_member.id=first_member;
    CALL("member-slot-return",NULL,uv,0,0,true,false);

    /* A frame can change the world pose with identical local coordinates. */
    setup();input_member.id=15;
    CALL("frame-warm",NULL,uv,0,0,true,false);
    ++test_surface.frame.origin.x;CALL("frame-x",NULL,uv,0,0,true,false);
    ++test_surface.frame.origin.y;CALL("frame-y",NULL,uv,0,0,true,false);
    ++test_surface.frame.origin.z;CALL("frame-z",NULL,uv,0,0,true,false);
    test_surface.frame.axis_u=(GeoVector3){0,1,0};test_surface.frame.axis_v=(GeoVector3){-1,0,0};
    CALL("frame-quarter-turn",NULL,uv,0,0,true,false);

    /* Component membership is a negative dependency: adding a second domain
     * can make a formerly impossible placement succeed; removing it rejects. */
    setup();input_member.id=17;test_surface.derived_fill_id=17;test_surface.component_count=1;
    memcpy(&test_surface.components[0],&test_boundary,sizeof test_boundary);
    test_surface.components[0].outline.v[1].u=50;test_surface.components[0].outline.v[2].u=50;
    CALL("component-missing",NULL,uv,0,0,false,false);
    memcpy(&test_surface.components[1],&test_boundary,sizeof test_boundary);test_surface.component_count=2;
    CALL("component-added",NULL,uv,0,0,true,false);
    CALL("component-added-repeat",NULL,uv,0,0,true,true);
    test_surface.component_count=1;
    CALL("component-removed",NULL,uv,0,0,false,false);

    /* Identity data does not change this pure geometry, but the conservative
     * receipt contract requires a fresh proof on activation, absence, an ABA
     * recreation, and the placement/boundary identities as well as the member. */
    memset(&test_world,0,sizeof test_world);setup();input_member.id=19;test_surface.boundary_id=1;
    CALL("identity-inactive",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_active=true;
    CALL("identity-activated-absent",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_mark_count=3;
    test_world.app.identity_marks[0]=(AppIdentityMark){.kind=APP_IDENTITY_TIMBER,.id=19,.serial=1};
    test_world.app.identity_marks[1]=(AppIdentityMark){.kind=APP_IDENTITY_PLACEMENT,.id=1,.serial=1};
    test_world.app.identity_marks[2]=(AppIdentityMark){.kind=APP_IDENTITY_BOUNDARY,.id=1,.serial=1};
    CALL("identity-present",&test_boundary,uv,0,0,true,false);
    CALL("identity-present-repeat",&test_boundary,uv,0,0,true,true);
    ++test_world.app.identity_marks[0].serial;
    CALL("identity-member-serial",&test_boundary,uv,0,0,true,false);
    --test_world.app.identity_marks[0].serial;
    CALL("identity-member-aba",&test_boundary,uv,0,0,true,false);
    ++test_world.app.identity_marks[0].epoch[0];
    CALL("identity-member-epoch",&test_boundary,uv,0,0,true,false);
    ++test_world.app.identity_marks[1].serial;
    CALL("identity-placement-serial",&test_boundary,uv,0,0,true,false);
    ++test_world.app.identity_marks[2].serial;
    CALL("identity-boundary-serial",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_mark_count=2;
    CALL("identity-boundary-absent",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_mark_count=3;
    CALL("identity-boundary-restored",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_marks[0].kind=APP_IDENTITY_FIELD;
    CALL("identity-member-absent",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_marks[0].kind=APP_IDENTITY_TIMBER;
    CALL("identity-member-restored",&test_boundary,uv,0,0,true,false);
    test_world.app.identity_active=false;
    CALL("identity-deactivated",&test_boundary,uv,0,0,true,false);

    /* Zero, exhausted passes and exhausted generations fall back to the real
     * predicate. The counters are injected only in this unit oracle, restored
     * after the final calls, and are never touched in the benchmark. */
    check_call(0,"zero-pass",&test_boundary,uv,0,0,true,false);
    check_call(0,"zero-pass-repeat",&test_boundary,uv,0,0,true,false);
    uint64_t saved_passes=g_geo381_stats.passes,saved_generation=g_geo381_generation;
    g_geo381_stats.passes=UINT64_MAX;
    CHECK(geo381_begin_pass()==0,"exhausted-pass-has-no-proof");
    CALL("exhausted-pass",&test_boundary,uv,0,0,true,false);
    CHECK(g_geo381_stats.passes==UINT64_MAX,"pass-does-not-wrap");
    g_geo381_stats.passes=saved_passes;g_geo381_generation=UINT64_MAX;
    ++test_surface.frame.origin.z;
    CALL("exhausted-generation",&test_boundary,uv,0,0,true,false);
    CALL("exhausted-generation-repeat",&test_boundary,uv,0,0,true,false);
    CHECK(g_geo381_generation==UINT64_MAX,"generation-does-not-wrap");
    g_geo381_generation=saved_generation;
    if(!expect_reuse)CHECK(g_geo381_stats.place_reused==0,"disabled-or-noalloc-never-reuses");
}
int main(int argc,char **argv)
{
    const char *noalloc=getenv("GEOMETRY_381_NO_CACHE_ALLOC");
    expect_reuse=geo381_enabled()&&!(argc>1&&!strcmp(argv[1],"fallback"))&&!(noalloc&&!strcmp(noalloc,"1"));
    setup();GeoPoint2 uv={100,100};
    CHECK(compare("initial",&test_boundary,uv,0,0),"initial-success");
    uint64_t before=g_geo381_stats.place_executed;
    CHECK(compare("repeat",&test_boundary,uv,0,0),"repeat-success");
    if(expect_reuse){
        CHECK(g_geo381_stats.place_executed==before,"unchanged-member-does-not-revalidate");
        CHECK(g_geo381_stats.place_reused==1,"real-reuse-is-observed");
    }else CHECK(g_geo381_stats.place_executed==before+1,"default-or-fallback-executes");
    input_member.length=200;CHECK(compare("length-change",&test_boundary,uv,0,0),"length-success");
    uv.u=200;CHECK(compare("anchor-change",&test_boundary,uv,0,0),"anchor-success");
    CHECK(compare("direction-change",&test_boundary,uv,2,0),"direction-success");
    CHECK(compare("depth-change",&test_boundary,uv,2,1),"depth-success");
    test_surface.frame.origin.z=37;CHECK(compare("frame-change",&test_boundary,uv,2,1),"frame-success");
    /* Host changes must invalidate a cached success, including negative reads. */
    uv=(GeoPoint2){200,200};CHECK(compare("before-new-hole",&test_boundary,uv,0,0),"before-hole-success");
    test_boundary.hole_count=1;test_boundary.holes[0].count=4;
    test_boundary.holes[0].v[0]=(GeoPoint2){205,205};test_boundary.holes[0].v[1]=(GeoPoint2){215,205};
    test_boundary.holes[0].v[2]=(GeoPoint2){215,215};test_boundary.holes[0].v[3]=(GeoPoint2){205,215};
    CHECK(!compare("new-hole",&test_boundary,uv,0,0),"hole-rejects");
    before=g_geo381_stats.place_executed;
    CHECK(!compare("repeat-rejection",&test_boundary,uv,0,0),"hole-still-rejects");
    CHECK(g_geo381_stats.place_executed==before+1,"rejection-not-cached");
    test_boundary.hole_count=0;CHECK(compare("remove-hole",&test_boundary,uv,0,0),"remove-hole-success");
    uv=(GeoPoint2){0,200};CHECK(compare("fixed-edge",&test_boundary,uv,0,0),"fixed-success");
    test_boundary.outline.fixity[3]=EDGE_FREE;
    CHECK(!compare("free-edge",&test_boundary,uv,0,0),"free-edge-rejects");
    uv=(GeoPoint2){100,100};CHECK(compare("before-boundary-absence",&test_boundary,uv,0,0),"before-absence-success");
    CHECK(compare("boundary-absence",NULL,uv,0,0),"rectangle-success");
    test_surface.rect.max_u=150;CHECK(!compare("rectangle-shrink",NULL,uv,0,0),"rectangle-rejects");
    setup();test_surface.derived_fill_id=99;test_surface.component_count=1;
    memcpy(&test_surface.components[0],&test_boundary,sizeof test_boundary);
    CHECK(compare("derived-component",NULL,uv,0,0),"derived-success");
    test_surface.components[0].outline.v[1].u=150;test_surface.components[0].outline.v[2].u=150;
    CHECK(!compare("derived-component-shrink",NULL,uv,0,0),"derived-rejects");
    setup();test_world.app.identity_active=true;test_world.app.identity_mark_count=1;
    test_world.app.identity_marks[0]=(AppIdentityMark){.kind=APP_IDENTITY_TIMBER,.id=1,.serial=1};
    CHECK(compare("identity-first",&test_boundary,uv,0,0),"identity-first-success");
    before=g_geo381_stats.place_executed;++test_world.app.identity_marks[0].serial;
    CHECK(compare("identity-recreated",&test_boundary,uv,0,0),"identity-recreated-success");
    CHECK(g_geo381_stats.place_executed==before+1,"identity-recreation-invalidates");
    additional_cases();
    printf("GEO381 extended single-input/collision/lifetime cases: %u\n",extended_cases);
    printf("GEO381 receipt oracle: failures=%d calls=%llu executed=%llu reused=%llu\n",failures,
        (unsigned long long)g_geo381_stats.place_calls,(unsigned long long)g_geo381_stats.place_executed,
        (unsigned long long)g_geo381_stats.place_reused);
    geo381_write_stats();return failures?1:0;
}
