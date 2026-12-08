/* #381 research prototype, never compiled by the default product build.
 * T baseline: count actual pure predicate calls before adding reuse. */
typedef struct {
    uint64_t passes,place_calls,place_reused,place_executed,host_invalidations;
} Geo381Stats;
static Geo381Stats g_geo381_stats;
static bool geo381_enabled(void)
{
    const char *mode=getenv("GEOMETRY_381_REVALIDATE_MODE");
    return mode&&!strcmp(mode,"incremental");
}
static uint64_t geo381_begin_pass(void)
{return ++g_geo381_stats.passes;}
static bool geo381_validate_place(uint64_t pass,const World *world,Timber *member,
    const PlacementSurface *surface,const SpaceBoundarySurface *boundary,
    SurfacePoint2 uv,int direction,int depth)
{
    (void)pass;(void)world;
    ++g_geo381_stats.place_calls;++g_geo381_stats.place_executed;
    return timber_place_a0_on_surface(member,surface,boundary,uv,(SurfaceDirection)direction,(SurfaceDepthSide)depth);
}
static void geo381_write_stats(void)
{
    const char *path=getenv("GEOMETRY_381_STATS_FILE");if(!path||!*path)return;
    FILE *out=fopen(path,"wb");if(!out)return;
    fprintf(out,"{\"mode\":\"%s\",\"passes\":%llu,\"place_calls\":%llu,\"place_reused\":%llu,\"place_executed\":%llu,\"host_invalidations\":%llu}\n",
        geo381_enabled()?"incremental":"full",(unsigned long long)g_geo381_stats.passes,
        (unsigned long long)g_geo381_stats.place_calls,(unsigned long long)g_geo381_stats.place_reused,
        (unsigned long long)g_geo381_stats.place_executed,(unsigned long long)g_geo381_stats.host_invalidations);
    fclose(out);
}
