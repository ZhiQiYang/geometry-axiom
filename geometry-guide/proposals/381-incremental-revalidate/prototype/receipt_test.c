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
static bool compare(const char *label,const SpaceBoundarySurface *boundary,GeoPoint2 uv,int direction,int depth)
{
    Timber expected,actual;memcpy(&expected,&input_member,sizeof expected);memcpy(&actual,&input_member,sizeof actual);
    bool full=timber_place_a0_on_surface(&expected,&test_surface,boundary,uv,(SurfaceDirection)direction,(SurfaceDepthSide)depth);
    bool incremental=geo381_validate_place(geo381_begin_pass(),&test_world,&actual,&test_surface,boundary,uv,direction,depth);
    CHECK(full==incremental,label);CHECK(!memcmp(&expected,&actual,sizeof actual),"member-output-bytes");
    return full;
}
int main(int argc,char **argv)
{
    setup();GeoPoint2 uv={100,100};
    CHECK(compare("initial",&test_boundary,uv,0,0),"initial-success");
    uint64_t before=g_geo381_stats.place_executed;
    CHECK(compare("repeat",&test_boundary,uv,0,0),"repeat-success");
    if(geo381_enabled()&&!(argc>1&&!strcmp(argv[1],"fallback"))){
        CHECK(g_geo381_stats.place_executed==before,"unchanged-member-does-not-revalidate");
        CHECK(g_geo381_stats.place_reused==1,"real-reuse-is-observed");
    }else CHECK(g_geo381_stats.place_executed==before+1,"default-or-fallback-executes");
    input_member.length=200;CHECK(compare("length-change",&test_boundary,uv,0,0),"length-success");
    uv.u=200;CHECK(compare("anchor-change",&test_boundary,uv,0,0),"anchor-success");
    CHECK(compare("direction-change",&test_boundary,uv,2,0),"direction-success");
    CHECK(compare("depth-change",&test_boundary,uv,2,1),"depth-success");
    test_surface.frame.origin.z=37;CHECK(compare("frame-change",&test_boundary,uv,2,1),"frame-success");
    /* Host changes must invalidate a cached success, including negative reads. */
    test_boundary.hole_count=1;test_boundary.holes[0].count=4;
    test_boundary.holes[0].v[0]=(GeoPoint2){205,205};test_boundary.holes[0].v[1]=(GeoPoint2){215,205};
    test_boundary.holes[0].v[2]=(GeoPoint2){215,215};test_boundary.holes[0].v[3]=(GeoPoint2){205,215};
    uv=(GeoPoint2){200,200};CHECK(!compare("new-hole",&test_boundary,uv,0,0),"hole-rejects");
    before=g_geo381_stats.place_executed;
    CHECK(!compare("repeat-rejection",&test_boundary,uv,0,0),"hole-still-rejects");
    CHECK(g_geo381_stats.place_executed==before+1,"rejection-not-cached");
    test_boundary.hole_count=0;CHECK(compare("remove-hole",&test_boundary,uv,0,0),"remove-hole-success");
    uv=(GeoPoint2){0,200};CHECK(compare("fixed-edge",&test_boundary,uv,0,0),"fixed-success");
    test_boundary.outline.fixity[3]=EDGE_FREE;
    CHECK(!compare("free-edge",&test_boundary,uv,0,0),"free-edge-rejects");
    uv=(GeoPoint2){100,100};CHECK(compare("boundary-absence",NULL,uv,0,0),"rectangle-success");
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
    printf("GEO381 receipt oracle: failures=%d calls=%llu executed=%llu reused=%llu\n",failures,
        (unsigned long long)g_geo381_stats.place_calls,(unsigned long long)g_geo381_stats.place_executed,
        (unsigned long long)g_geo381_stats.place_reused);
    geo381_write_stats();return failures?1:0;
}
