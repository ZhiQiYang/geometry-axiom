/* Actual H host admission consumes a bound canonical K placement definition. */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdlib.h>
/* #118: fail exactly the n-th World-sized malloc after arming; unarmed it is plain malloc. */
static size_t host_oom_world_size;static int host_oom_arm=-1,host_oom_fired;
static void *host_oom_malloc(size_t n)
{if(host_oom_world_size&&n==host_oom_world_size&&host_oom_arm>=0&&host_oom_arm--==0){host_oom_fired=1;return NULL;}return malloc(n);}
#define malloc host_oom_malloc
/* #118: a scene stream that hands out host_read_budget bytes and then fails; unarmed it is the plain stream.
 * The failure is sticky like a real stream error and is not end-of-file. */
#include <stdio.h>
static long host_read_budget=-1;static int host_read_failed;
static int host_read_getc(FILE *in)
{if(host_read_budget<0)return getc(in);if(host_read_failed||host_read_budget==0){host_read_failed=1;return EOF;}--host_read_budget;return getc(in);}
static int host_read_ferror(FILE *in){return host_read_failed||ferror(in);}
#undef getc
#undef ferror
#define getc host_read_getc
#define ferror host_read_ferror
#define main geometry_cli_main
#include "../current_geometry.c"
#undef main
#undef malloc
#undef getc
#undef ferror
#define CHECK(tag,c) do{if(!(c)){fprintf(stderr,"ASSERT:%s\n",tag);return 1;}}while(0)
enum {HOST_INPUT=91,HOST_CONSUMER=92};
typedef struct {
    World world,before;ReferenceEval context;GeoPlacementDefinition actual;
    unsigned char content[GEO_PLACEMENT_DEFINITION_MAX_BYTES];size_t size;
    uint32_t id;unsigned calls,bindings,fault;
} HostDefinitionFixture;
static bool host_definition_describe(void *opaque,const GeoSourceRef *ref,GeoSourceDescriptor *out)
{
    HostDefinitionFixture *f=opaque;if(ref->key_size!=sizeof f->id||memcmp(ref->key,&f->id,sizeof f->id))return false;
    memset(out,0,sizeof *out);out->context.axis=-1;out->kind=ref->provider==HOST_INPUT?GEO_SOURCE_DEFINITION:GEO_SOURCE_QUANTITY;return true;
}
static bool host_definition_evaluate(void *opaque,GeoEvalContext *graph,const GeoSourceRef *ref,GeoSourceValue *out)
{
    HostDefinitionFixture *f=opaque;if(graph!=f->context.sources)return false;
    if(ref->provider==HOST_INPUT){++f->calls;if(f->fault==4)return false;
        out->kind=GEO_SOURCE_DEFINITION;out->as.definition=(GeoDefinitionValue){f->fault==1?"wrong/1":GEO_PLACEMENT_DEFINITION_SCHEMA,f->content,f->fault==3?f->size-1:f->size};return true;}
    bool derived=false;if(!reference_eng_placement(&f->context,f->id,&derived))return false;
    out->kind=GEO_SOURCE_QUANTITY;out->as.quantity=(GeoQuantity){derived?1:0,1,GEO_UNIT_SCALAR};return true;
}
static bool host_definition_binding(void *opaque,uint32_t id,GeoPlacementSourceKind kind,GeoSourceRef *out)
{
    HostDefinitionFixture *f=opaque;++f->bindings;if(id!=f->id||kind!=GEO_PLACEMENT_SOURCE_DEFINITION)return false;
    *out=(GeoSourceRef){HOST_INPUT,&f->id,sizeof f->id};return true;
}
static HostDefinitionFixture *host_definition_fixture(bool raw_derived,unsigned fault)
{
    HostDefinitionFixture *f=calloc(1,sizeof *f);if(!f)return NULL;f->id=7;f->fault=fault;
    PlacementSurface placement={.id=7,.frame={{0,0,30},{1,0,0},{0,1,0},{0,0,1}},.rect={0,0,100,100},.derived_fill_id=raw_derived?55:0};
    if(!app_placement_stage(&f->world,&placement))return NULL;
    f->actual=*geo_placements_find(&f->world.geo.placement_data,7);f->actual.domain=raw_derived?GEO_PLACEMENT_RECT:GEO_PLACEMENT_REGION_SET;
    f->actual.rect=(GeoRect2){0,0,100,100};if(fault==2)f->actual.id=8;
    f->size=geo_placement_definition_encode(&f->actual,f->content,sizeof f->content);if(!f->size)return NULL;
    memcpy(&f->before,&f->world,sizeof f->before);f->context.world=&f->world;f->context.sources=geo_eval_create(8191,0);if(!f->context.sources)return NULL;
    GeoSourceProvider input={HOST_INPUT,"test.host-definition","host-definition/1",f,host_definition_describe,host_definition_evaluate};
    GeoSourceProvider consumer={HOST_CONSUMER,"test.host-consumer","host-definition/1",f,host_definition_describe,host_definition_evaluate};
    if(!geo_eval_register(f->context.sources,&input))return NULL;
    f->context.placement_sources=geo_placement_sources_register(f->context.sources,&f->world.geo.placement_data,&f->world.geo.region_data,
        APP_SOURCE_PLACEMENT,APP_SOURCE_REGION,host_definition_binding,f);
    if(!f->context.placement_sources||!geo_eval_register(f->context.sources,&consumer))return NULL;
    f->context.sources_registered=true;return f;
}
static void host_definition_dispose(HostDefinitionFixture *f)
{reference_sources_dispose(&f->context);free(f);}
static bool host_definition_edge(GeoEvalContext *graph)
{
    for(size_t i=0;i<geo_eval_edge_count(graph);++i){GeoSourceEdge edge;GeoSourceNodeView a,b;GeoPlacementSourceKind kind;uint32_t id;
        if(geo_eval_edge_at(graph,i,&edge)&&edge.kind==GEO_DEPENDENCY_DEFINITION_REQUIRED&&geo_eval_node_at(graph,edge.consumer,&a)&&geo_eval_node_at(graph,edge.source,&b)&&
            a.source.provider==HOST_CONSUMER&&b.source.provider==APP_SOURCE_PLACEMENT&&geo_placement_source_decode(&b.source,&kind,&id)&&kind==GEO_PLACEMENT_SOURCE_DEFINITION&&id==7)return true;
    }return false;
}
static int host_definition_actual(void)
{
    for(unsigned raw=0;raw<2;++raw){HostDefinitionFixture *f=host_definition_fixture(raw!=0,0);CHECK("host-placement-fixture",f);GeoSourceValue value;
        CHECK("host-placement-actual-definition-controls-derived",geo_eval_source(f->context.sources,(GeoSourceRef){HOST_CONSUMER,&f->id,sizeof f->id},GEO_DEPENDENCY_VALUE_REQUIRED,&value)==GEO_SOURCE_OK&&value.as.quantity.num==!raw);
        CHECK("host-placement-definition-edge-no-geometry",host_definition_edge(f->context.sources)&&geo_eval_node_count(f->context.sources)==3&&f->calls==1&&f->bindings==1);
        CHECK("host-placement-null-output-keeps-definition-gate",reference_eng_placement(&f->context,7,NULL)&&f->calls==1&&f->bindings==1);
        memset(f->content,0,sizeof f->content);
        CHECK("host-placement-authored-world-unchanged",!memcmp(&f->world,&f->before,sizeof f->world));host_definition_dispose(f);
    }return 0;
}
static int host_definition_gates(void)
{
    HostDefinitionFixture *f=host_definition_fixture(false,0);CHECK("host-placement-gates-fixture",f);bool derived=true;
    CHECK("host-placement-missing-before-source",!reference_eng_placement(&f->context,8,&derived)&&!derived&&geo_eval_node_count(f->context.sources)==0&&f->calls==0);
    f->context.use_current_values=true;derived=true;
    CHECK("host-placement-snapshot-direct",reference_eng_placement(&f->context,7,&derived)&&!derived&&geo_eval_node_count(f->context.sources)==0&&f->calls==0);
    CHECK("host-placement-gates-world-unchanged",!memcmp(&f->world,&f->before,sizeof f->world));host_definition_dispose(f);return 0;
}
static int host_definition_malformed(void)
{
    for(unsigned fault=1;fault<=4;++fault){HostDefinitionFixture *f=host_definition_fixture(false,fault);CHECK("host-placement-malformed-fixture",f);bool derived=true;
        CHECK("host-placement-malformed-definition-rejects-atomically",!reference_eng_placement(&f->context,7,&derived)&&derived&&f->calls==1&&f->bindings==1&&!memcmp(&f->world,&f->before,sizeof f->world));
        host_definition_dispose(f);
    }return 0;
}
static int host_definition_derived(void)
{
    World *world=calloc(1,sizeof *world);CHECK("host-placement-derived-memory",world);
    PlacementSurface placement={.id=7,.frame={{0,0,30},{1,0,0},{0,1,0},{0,0,1}},.derived_fill_id=55};
    CHECK("host-placement-derived-stage",app_placement_stage(world,&placement));ReferenceEval context={0};context.world=world;bool derived=false;
    CHECK("host-placement-definition-avoids-derived-geometry",reference_eng_placement(&context,7,&derived)&&derived&&geo_eval_node_count(context.sources)==1&&geo_eval_edge_count(context.sources)==0);
    GeoSourceNodeView node;GeoPlacementSourceKind kind;uint32_t id;
    CHECK("host-placement-only-definition-evaluated",geo_eval_node_at(context.sources,0,&node)&&node.source.provider==APP_SOURCE_PLACEMENT&&geo_placement_source_decode(&node.source,&kind,&id)&&kind==GEO_PLACEMENT_SOURCE_DEFINITION&&node.value&&node.value->kind==GEO_SOURCE_DEFINITION);
    reference_sources_dispose(&context);free(world);return 0;
}
static bool host_oom_line(World *world,const char *text)
{char line[SCENE_MAX_LINE],*tokens[SCENE_MAX_TOKENS];snprintf(line,sizeof line,"%s",text);
 int count=split_tokens(line,tokens,SCENE_MAX_TOKENS);return apply_scene_line("placement-oom",1,tokens,count,world);}
/* #118 item 4: a valid redeclare whose World-sized allocations fail one at a time.
 * Every rejection can only come from the injected fault, so it must keep the World and say CAPACITY.
 * The same loop drives every public spelling of the redeclare; tag[] names the assertions of one spelling.
 * dependents says which route the spelling must take: a redeclare nothing depends on is accepted outright and
 * refused straight through scene_last_error(); only one with dependents may go through the impact preview. */
enum {OOM_MEMORY,OOM_SETUP,OOM_CONTROL,OOM_UNCHANGED,OOM_CAPACITY,OOM_EXHAUSTED,OOM_REACHED,OOM_TAGS};
static const char *host_oom_scene;
static bool host_oom_setup(World *world,const char *setup)
{return setup?host_oom_line(world,setup):host_oom_scene&&parse_scene_file(host_oom_scene,world);}
/* A redeclare with dependents is refused into an impact preview: its reason is the preview issue, and the
 * unfaulted control is accepted by confirming that preview. Without dependents neither route is open. */
static bool host_oom_reports_capacity(bool dependents)
{
    if(strstr(scene_last_error(),"CAPACITY"))return true;
    if(!dependents)return false;
    for(size_t i=0;g_preview.ready&&!g_preview.valid&&i<g_preview.issue_count;++i)if(strstr(g_preview.issues[i].actual,"CAPACITY"))return true;
    return false;
}
static bool host_oom_confirm(World *world,bool dependents)
{char line[64];if(!dependents||!reference_preview_valid())return false;snprintf(line,sizeof line,"confirm %u",(unsigned)reference_preview_token());return host_oom_line(world,line);}
static int host_redeclare_oom(const char *setup,const char *redeclare,const char *const tag[OOM_TAGS],bool dependents)
{
    World *world=calloc(1,sizeof *world),*before=calloc(1,sizeof *before);CHECK(tag[OOM_MEMORY],world&&before);
    g_scene_error_muted=true;host_oom_world_size=sizeof(World);unsigned rejected=0;bool exhausted=false;
    for(int nth=0;nth<64&&!exhausted;++nth){
        memset(world,0,sizeof *world);
        CHECK(tag[OOM_SETUP],host_oom_setup(world,setup));
        memcpy(before,world,sizeof *world);host_oom_fired=0;host_oom_arm=nth;
        bool ok=host_oom_line(world,redeclare);host_oom_arm=-1;
        if(!host_oom_fired){CHECK(tag[OOM_CONTROL],(ok||host_oom_confirm(world,dependents))&&memcmp(before,world,sizeof *world));exhausted=true;continue;}
        if(ok)continue;++rejected;
        CHECK(tag[OOM_UNCHANGED],!memcmp(before,world,sizeof *world));
        CHECK(tag[OOM_CAPACITY],host_oom_reports_capacity(dependents));
    }
    CHECK(tag[OOM_EXHAUSTED],exhausted);
    CHECK(tag[OOM_REACHED],rejected>0);
    free(before);free(world);return 0;
}
static int host_placement_redeclare_oom(void)
{
    static const char *const tag[OOM_TAGS]={"placement-oom-memory","placement-oom-setup","placement-oom-unfaulted-control-accepts",
        "placement-oom-world-unchanged","placement-redeclare-oom-reports-capacity","placement-oom-fault-points-exhausted","placement-oom-required-allocation-reached"};
    return host_redeclare_oom("placement 1 origin 0 0 0 u +x v +y rect 0 0 100 100","placement 1 origin 1 0 0 u +x v +y rect 0 0 100 100",tag,false);
}
/* The outline-free `surface` spelling is the same redeclare through a second public entry. */
static int host_surface_redeclare_oom(void)
{
    static const char *const tag[OOM_TAGS]={"surface-oom-memory","surface-oom-setup","surface-oom-unfaulted-control-accepts",
        "surface-oom-world-unchanged","surface-redeclare-oom-reports-capacity","surface-oom-fault-points-exhausted","surface-oom-required-allocation-reached"};
    return host_redeclare_oom("surface 1 origin 0 0 0 u +x v +y rect 0 0 100 100","surface 1 origin 1 0 0 u +x v +y rect 0 0 100 100",tag,false);
}
/* The combined `surface ... outline` redeclare replaces a boundary and its placement in one line and has no
 * World-sized allocation of its own once a snapshot is cached; the one it can lose belongs to the full
 * revalidation of a World that holds a boundary pair. argv[2] is that World as a scene file. */
static int host_surface_outline_redeclare_oom(const char *scene)
{
    static const char *const tag[OOM_TAGS]={"surface-outline-oom-memory","surface-outline-oom-setup","surface-outline-oom-unfaulted-control-accepts",
        "surface-outline-oom-world-unchanged","surface-outline-redeclare-oom-reports-capacity","surface-outline-oom-fault-points-exhausted","surface-outline-oom-required-allocation-reached"};
    host_oom_scene=scene;
    return host_redeclare_oom(NULL,"surface 1 origin 0 0 2600 u +x v +y outline 0,0 500,0 500,13 1000,13 1000,1000 0,1000",tag,true);
}
/* #118: the scene stream fails after every possible prefix of a valid two-line scene. A read failure is the
 * only reason any of these loads can be refused, so each must say so, whatever the bytes read so far look like. */
static int host_scene_read_partial_failure(const char *scene)
{
    World *world=calloc(1,sizeof *world);CHECK("scene-read-memory",world);
    g_scene_error_muted=true;
    CHECK("scene-read-unfaulted-control-accepts",parse_scene_file(scene,world)&&world_placement_count(world)==2);
    FILE *in=fopen(scene,"rb");CHECK("scene-read-fixture",in);long size=0;while(fgetc(in)!=EOF)++size;fclose(in);
    CHECK("scene-read-fixture-two-lines",size>8);
    for(long budget=0;budget<size;++budget){
        memset(world,0,sizeof *world);host_read_failed=0;host_read_budget=budget;
        bool ok=parse_scene_file(scene,world);bool failed=host_read_failed!=0;host_read_budget=-1;host_read_failed=0;
        CHECK("scene-read-fault-reached",failed);
        if(ok||!strstr(scene_last_error(),"讀取場景檔失敗"))fprintf(stderr,"after %ld bytes: ok=%d error=%s\n",budget,(int)ok,ok?"":scene_last_error());
        CHECK("scene-read-partial-failure-rejects",!ok);
        CHECK("scene-read-partial-failure-reports-read-failure",strstr(scene_last_error(),"讀取場景檔失敗")!=NULL);
    }
    memset(world,0,sizeof *world);
    CHECK("scene-read-unfaulted-control-accepts-after-faults",parse_scene_file(scene,world)&&world_placement_count(world)==2);
    free(world);return 0;
}
int main(int argc,char **argv)
{if(argc==3&&!strcmp(argv[1],"surface-outline-redeclare-oom"))return host_surface_outline_redeclare_oom(argv[2]);if(argc==3&&!strcmp(argv[1],"scene-read-partial-failure"))return host_scene_read_partial_failure(argv[2]);if(argc!=2)return 2;if(!strcmp(argv[1],"redeclare-oom"))return host_placement_redeclare_oom();if(!strcmp(argv[1],"surface-redeclare-oom"))return host_surface_redeclare_oom();return !strcmp(argv[1],"actual")?host_definition_actual():!strcmp(argv[1],"gates")?host_definition_gates():!strcmp(argv[1],"malformed")?host_definition_malformed():!strcmp(argv[1],"derived")?host_definition_derived():2;}
