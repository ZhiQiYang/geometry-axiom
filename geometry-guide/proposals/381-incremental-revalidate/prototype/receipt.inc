/* #381 research prototype, never compiled by the default product build.
 * Only the pure I5/I6 predicate has a receipt. The caller has ALREADY read
 * the host and member through the real providers in their original order.
 * No source value, source graph, diagnostic or World is restored from here.
 *
 * All records below are POD and owned copies. Full byte comparisons may
 * conservatively miss on padding; they cannot accept a changed input. The
 * in-process executable is the predicate version; receipts are not saved. */
typedef struct {
    uint64_t passes,place_calls,place_reused,place_executed,host_invalidations;
} Geo381Stats;
static Geo381Stats g_geo381_stats;
typedef struct {
    bool active,present;
    AppIdentityMark mark;
} Geo381Identity;
typedef struct {
    bool valid,has_boundary;
    uint64_t generation,checked_pass;
    PlacementSurface surface;
    SpaceBoundarySurface boundary;
    Geo381Identity placement_identity,boundary_identity;
} Geo381HostReceipt;
typedef struct {
    bool valid;
    uint64_t host_generation;
    Timber input,output;
    SurfacePoint2 uv;
    int direction,depth;
    Geo381Identity identity;
} Geo381MemberReceipt;
static Geo381HostReceipt *g_geo381_hosts[WORLD_MAX_PLACEMENTS];
static Geo381MemberReceipt g_geo381_members[WORLD_MAX_TIMBERS];
static uint64_t g_geo381_generation;
static bool geo381_enabled(void)
{
    const char *mode=getenv("GEOMETRY_381_REVALIDATE_MODE");
    return mode&&!strcmp(mode,"incremental");
}
static uint64_t geo381_begin_pass(void)
{
    /* Exhausted proof serials disable reuse; they never alias an older pass. */
    return g_geo381_stats.passes==UINT64_MAX?0:++g_geo381_stats.passes;
}
static Geo381Identity geo381_identity(const World *world,uint8_t kind,uint32_t id)
{
    Geo381Identity result;memset(&result,0,sizeof result);
    result.active=world->app.identity_active;
    if(result.active)for(size_t i=0;i<world->app.identity_mark_count&&i<APP_IDENTITY_MARK_CAPACITY;++i){
        const AppIdentityMark *mark=&world->app.identity_marks[i];
        if(mark->kind==kind&&mark->id==id&&!mark->field_id){
            result.present=true;memcpy(&result.mark,mark,sizeof *mark);break;
        }
    }
    return result;
}
static Geo381HostReceipt *geo381_host(uint64_t pass,const World *world,
    const PlacementSurface *surface,const SpaceBoundarySurface *boundary)
{
    if(!pass||!surface)return NULL;
    /* A test-only resource refusal uses the same safe path as calloc failure. */
    const char *disabled=getenv("GEOMETRY_381_NO_CACHE_ALLOC");
    if(disabled&&!strcmp(disabled,"1"))return NULL;
    size_t slot=surface->id%WORLD_MAX_PLACEMENTS;
    Geo381HostReceipt *receipt=g_geo381_hosts[slot];
    if(!receipt){
        receipt=calloc(1,sizeof *receipt);if(!receipt)return NULL;
        g_geo381_hosts[slot]=receipt;
    }
    /* world_validate_derived is read-only. Every call here uses the full
     * unselected host returned by app_validation_domain(id,NULL). Thus this
     * exact host's input bytes and identity are stable within this pass. */
    if(receipt->valid&&receipt->checked_pass==pass&&receipt->surface.id==surface->id)return receipt;
    Geo381Identity placement=geo381_identity(world,APP_IDENTITY_PLACEMENT,surface->id);
    Geo381Identity region=geo381_identity(world,APP_IDENTITY_BOUNDARY,surface->boundary_id);
    bool same=receipt->valid&&receipt->has_boundary==(boundary!=NULL)&&
        !memcmp(&receipt->surface,surface,sizeof *surface)&&
        (!boundary||!memcmp(&receipt->boundary,boundary,sizeof *boundary))&&
        !memcmp(&receipt->placement_identity,&placement,sizeof placement)&&
        !memcmp(&receipt->boundary_identity,&region,sizeof region);
    if(!same){
        if(g_geo381_generation==UINT64_MAX)return NULL;
        receipt->generation=++g_geo381_generation;
        memcpy(&receipt->surface,surface,sizeof *surface);
        receipt->has_boundary=boundary!=NULL;
        if(boundary)memcpy(&receipt->boundary,boundary,sizeof *boundary);
        memcpy(&receipt->placement_identity,&placement,sizeof placement);
        memcpy(&receipt->boundary_identity,&region,sizeof region);
        receipt->valid=true;++g_geo381_stats.host_invalidations;
    }
    receipt->checked_pass=pass;return receipt;
}
static bool geo381_validate_place(uint64_t pass,const World *world,Timber *member,
    const PlacementSurface *surface,const SpaceBoundarySurface *boundary,
    SurfacePoint2 uv,int direction,int depth)
{
    ++g_geo381_stats.place_calls;
    Geo381HostReceipt *host=geo381_enabled()?geo381_host(pass,world,surface,boundary):NULL;
    Geo381MemberReceipt *receipt=&g_geo381_members[member->id%WORLD_MAX_TIMBERS];
    Geo381Identity identity=geo381_identity(world,APP_IDENTITY_TIMBER,member->id);
    if(host&&receipt->valid&&receipt->host_generation==host->generation&&
        !memcmp(&receipt->input,member,sizeof *member)&&
        receipt->uv.u==uv.u&&receipt->uv.v==uv.v&&receipt->direction==direction&&receipt->depth==depth&&
        !memcmp(&receipt->identity,&identity,sizeof identity)){
        memcpy(member,&receipt->output,sizeof *member);
        ++g_geo381_stats.place_reused;return true;
    }
    Timber before;memcpy(&before,member,sizeof before);
    ++g_geo381_stats.place_executed;
    bool ok=timber_place_a0_on_surface(member,surface,boundary,uv,(SurfaceDirection)direction,(SurfaceDepthSide)depth);
    if(ok&&host){
        memcpy(&receipt->input,&before,sizeof before);memcpy(&receipt->output,member,sizeof *member);
        receipt->uv=uv;receipt->direction=direction;receipt->depth=depth;
        memcpy(&receipt->identity,&identity,sizeof identity);receipt->host_generation=host->generation;receipt->valid=true;
    }
    return ok;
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
