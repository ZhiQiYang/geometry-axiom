/* H adapter for the bounded W generator. All formal output is existing World
 * syntax. Recipes, ownership and generation counters are runtime/project data.
 * Private IDs are chosen against the candidate, never consumed by preview. */
#include "../geometry-templates/woodworking/native/flat_ceiling.h"
#include "../geometry-templates/woodworking/native/flat_ceiling_jig.h"
#include "../geometry-templates/woodworking/native/flat_ceiling_beam.h"
#include "../geometry-templates/woodworking/native/flat_ceiling_notch.h"
#include "../geometry-templates/woodworking/native/flat_ceiling_rbutt.h"
#include "../geometry-templates/woodworking/native/flat_ceiling_openings.h"
#include "../geometry-templates/woodworking/native/flat_ceiling_rc_column.h"
/* L511-2 W7_EXPLICIT_TEMPLATE_DISPATCH: every shipped (id, version) pair is listed with
 * its policy, read shape, generator and candidate contract. A pair not listed is refused
 * by name (SCHEMA) before any generator runs; there is no default generator or version. */
typedef enum {FRAMING_GENERATOR_COMMON,FRAMING_GENERATOR_FIXED_JIG,FRAMING_GENERATOR_NOTCH,
    FRAMING_GENERATOR_RBUTT,FRAMING_GENERATOR_OPENINGS,FRAMING_GENERATOR_COLUMN} FramingTemplateGenerator;
typedef struct {
    const char *id;uint32_t version,read_version;const char *policy,*scope;bool read_template;
    FramingTemplateGenerator generator;bool candidate_fingerprint,beam,enabled,reuse;
} FramingTemplateProfile;
static const FramingTemplateProfile g_framing_profiles[]={
    {"flat-ceiling",1,1,WOOD_FLAT_POLICY,"rectangle-common-policy",false,FRAMING_GENERATOR_COMMON,false,false,true,true},
    {"flat-ceiling",2,2,WOOD_FLAT_JIG_POLICY,"rectangle-fixed-jig-no-retreat",true,FRAMING_GENERATOR_FIXED_JIG,true,false,true,true},
    {"flat-ceiling",7,7,WOOD_FLAT_BEAM_POLICY,"single-through-beam",true,FRAMING_GENERATOR_FIXED_JIG,true,true,true,false},
    {"flat-ceiling",3,3,"8d734a5128ac6e9e7ed486dbd7f86fc22997bb9a0f38cefd2ad314ecf14f87fc","rectangle-or-single-notch-l-centered-no-retreat",true,FRAMING_GENERATOR_NOTCH,true,false,true,false},
    {"flat-ceiling-rbutt",1,2,"2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7","rectangle-rc-parallel-rbutt-no-retreat",true,FRAMING_GENERATOR_RBUTT,true,false,true,false},
    {"flat-ceiling",4,4,"48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225","rectangle-ordinary-openings-no-obstacles",true,FRAMING_GENERATOR_OPENINGS,true,false,true,false},
    {"flat-ceiling-rc-column",1,2,WOOD_FLAT_RC_COLUMN_POLICY,"rectangle-explicit-rc-column",true,FRAMING_GENERATOR_COLUMN,true,false,true,false},
};
#define FRAMING_PROFILE_COUNT (sizeof g_framing_profiles/sizeof *g_framing_profiles)
typedef struct {
    WoodFlatParameters parameters;WoodFlatPlan plan;WoodNotchPlan notch;
    bool notch_placed[WOOD_FLAT_MEMBERS];
    int64_t main_shifts[WOOD_FLAT_LINES];uint32_t main_guides[WOOD_FLAT_LINES];
    const FramingTemplateProfile *profile;char candidate_fingerprint[65];
    uint32_t boundary,on,finish,fill,host,grid,ids[WOOD_FLAT_MEMBERS],guides[WOOD_FLAT_LINES];
    EngVersionRef panel;ParameterRef threshold;bool reuse;
    int opening_kind;size_t opening_count;Coord opening_rect[4];
    char opening_source[513];
    bool beam_selected,beam_panel,beam_timber;uint32_t beam_id;
    Coord beam_rect[4],beam_q[2];RcBeam beam;size_t component_count;int64_t components[2][4];
    /* R⟨FT2⟩ independent columns: explicit typed ids, one N1 record each. */
    bool rc_column,rc_deferred;size_t column_count;WoodRcColumn columns[WOOD_RC_COLUMNS_MAX];Coord column_q[WOOD_RC_COLUMNS_MAX][2];
    Coord ceiling_z,thickness,x;WoodRcInfo rc;const char *detail;char rc_sources[16384],diagnostic[16384],plan_message[2048];
    char rc_outer_keys[WOOD_RC_ISSUES][128]; /* N6 / W-C6: R41 outer-ring key of the blocking wall/boundary member, "" when unknown */
    const World *before;const char *failure_code;
} FramingTemplateCall;
static char g_framing_context[65],g_framing_owner[65];
static uint32_t g_framing_token;
static uint64_t g_framing_invocations;
static bool framing_template_document(const char *path,GeoJson *j,char **text)
{
    size_t size;*text=eng_read_file(path,&size);
    if(!*text){eng_bridge_error("INPUT",g_engineering_error);return false;}
    if(memchr(*text,0,size)||!utf8_is_valid(*text)){free(*text);eng_bridge_error("INPUT","需完整 UTF-8 JSON，且不得含 NUL");return false;}
    if(!app_json_parse_n(j,*text,size)){eng_bridge_error("SCHEMA",j->error);geo_json_free(j);free(*text);return false;}
    for(int i=0;i<j->count;++i)if(j->tokens[i].type==GEO_J_STRING)
        for(const unsigned char *p=(const unsigned char*)j->tokens[i].string;*p;++p)if(*p<32||*p==127){
            eng_bridge_error("SCHEMA","JSON 字串不得含控制字元");geo_json_free(j);free(*text);return false;
        }
    return true;
}
static bool framing_template_word(GeoJson *j,int object,const char *key,const char *value)
{char out[128];return geo_json_string(j,geo_json_member(j,object,key),out,sizeof out)&&!strcmp(out,value);}
/* Exact table lookup of a {id,version,policyFingerprint} object; NULL for any unlisted pair. */
static const FramingTemplateProfile *framing_template_profile(GeoJson *j,int tpl)
{
    char id[128];uint32_t version;
    if(!geo_json_keys(j,tpl,"id,version,policyFingerprint","")||!geo_json_string(j,geo_json_member(j,tpl,"id"),id,sizeof id)||
       !eng_u32(j,geo_json_member(j,tpl,"version"),&version,false))return NULL;
    for(size_t i=0;i<FRAMING_PROFILE_COUNT;++i){const FramingTemplateProfile *p=&g_framing_profiles[i];
        if(!strcmp(id,p->id)&&version==p->version)return p->enabled&&framing_template_word(j,tpl,"policyFingerprint",p->policy)?p:NULL;}
    return NULL;
}
/* Read protocol and recipe version are independent; only an enabled exact pair may read. */
static const FramingTemplateProfile *framing_template_read_profile(GeoJson *j)
{
    char schema[64];
    if(geo_json_keys(j,0,"schema,boundaryId,template","")){
        const FramingTemplateProfile *p=framing_template_profile(j,geo_json_member(j,0,"template"));if(!p||!p->read_template)return NULL;
        snprintf(schema,sizeof schema,"framing-template-read/%u",p->read_version);return framing_template_word(j,0,"schema",schema)?p:NULL;
    }
    if(!geo_json_keys(j,0,"schema,boundaryId",""))return NULL;
    for(size_t i=0;i<FRAMING_PROFILE_COUNT;++i){const FramingTemplateProfile *p=&g_framing_profiles[i];if(!p->enabled||p->read_template)continue;
        snprintf(schema,sizeof schema,"framing-template-read/%u",p->read_version);if(framing_template_word(j,0,"schema",schema))return p;}
    return NULL;
}
static bool framing_template_context(void)
{
    if(g_framing_context[0]||timber_edit_random_key(g_framing_context))return true;
    eng_bridge_error("RANDOM","無法建立原生工作區擁有碼");return false;
}
static void framing_template_defaults(void)
{fputs("{\"panelWidth\":915,\"panelLength\":1830,\"gap\":2,\"timberWidth\":27,\"timberDepth\":33,\"maxSecondarySpacing\":367}",stdout);}
static const WoodGridApplication *framing_template_grid(const World *w,uint32_t id)
{
    for(size_t i=0;i<w->wood.grid_applications.count;++i)if(w->wood.grid_applications.items[i].id==id)return &w->wood.grid_applications.items[i];
    return NULL;
}
/* Offer complete typed chains, never bind the first matching geometry. The
 * selected frame and all layout compatibility are checked again on preview. */
static void framing_template_existing_sources(uint32_t boundary)
{
    bool first=true;fputs("],\"existing\":[",stdout);
    for(size_t i=0;i<g_world.wood.grid_applications.count;++i){const WoodGridApplication *g=&g_world.wood.grid_applications.items[i];
        if(!g->from_fill||g->from_binding||g->from_system||g->is_subgrid)continue;
        const PanelFill *f=pf_find(&g_world,g->fill_id);const FinishSurface *s=f?fs_find(&g_world,f->finish_id):NULL;
        const DerivedPlacement *d=dp_find(&g_world,g->placement_id);
        if(!s||s->boundary_id!=boundary||!d||d->fill_id!=f->id)continue;
        for(size_t k=0;k<world_placement_count(&g_world);++k){const PlacementSurface *p=world_placement_at(&g_world,k);
            if(p->boundary_id!=boundary||p->derived_fill_id)continue;
            printf("%s{\"fillId\":%u,\"hostId\":%u,\"gridId\":%u,\"on\":%u,\"sources\":{\"panel\":{\"id\":\"%s\",\"version\":%u},\"threshold\":{\"parameterId\":%u,\"fieldId\":%u}}}",first?"":",",f->id,d->id,g->id,p->id,f->panel.id,f->panel.version,f->threshold.parameter_id,f->threshold.field_id);first=false;
        }
    }
}
static void framing_template_beam_json(const RcBeam *b)
{
    printf("{\"id\":%u,\"ref\":\"b%u\",\"axis\":\"%c\",\"world\":{\"min\":[%lld,%lld,%lld],\"max\":[%lld,%lld,%lld]}}",
        b->id,b->id,b->axis?'y':'x',(long long)b->x_lo,(long long)b->y_lo,(long long)b->z_lo,
        (long long)b->x_hi,(long long)b->y_hi,(long long)b->z_hi);
}
static const char *framing_template_opening_word(int kind)
{return kind==WOOD_OPEN_LIGHT?"light_recessed":kind==WOOD_OPEN_LARGE?"large_opening":"loaded_equipment";}
static bool framing_template_source_present(const char *text)
{
    /* UTF-8 validity was checked at the document boundary. Match the UI's
     * nonblank requirement for Unicode spaces, not just ASCII U+0020. */
    const unsigned char *p=(const unsigned char*)text;
    while(*p){uint32_t c=*p++;
        if(c>=0xC0){unsigned more=c<0xE0?1:c<0xF0?2:3;c&=more==1?31:more==2?15:7;
            while(more--)c=(c<<6)|(*p++&63);
        }
        if(c!=32&&c!=0xA0&&c!=0x1680&&!(c>=0x2000&&c<=0x200A)&&c!=0x2028&&c!=0x2029&&c!=0x202F&&c!=0x205F&&c!=0x3000&&c!=0xFEFF)return true;
    }
    return false;
}
static bool framing_template_rect(const PolygonLoop2 *loop,Coord out[4])
{
    if(!loop||loop->count!=4)return false;
    out[0]=out[1]=INT64_MAX;out[2]=out[3]=INT64_MIN;
    for(size_t i=0;i<4;++i){SurfacePoint2 q=loop->v[i],r=loop->v[(i+1)%4];
        if((q.u==r.u)==(q.v==r.v))return false;
        if(q.u<out[0])out[0]=q.u;if(q.v<out[1])out[1]=q.v;if(q.u>out[2])out[2]=q.u;if(q.v>out[3])out[3]=q.v;
    }
    for(size_t i=0;i<4;++i)if((loop->v[i].u!=out[0]&&loop->v[i].u!=out[2])||(loop->v[i].v!=out[1]&&loop->v[i].v!=out[3]))return false;
    return out[0]<out[2]&&out[1]<out[3];
}
static void cmd_framing_template_read(const char *path)
{
    GeoJson j;char *text;if(!framing_template_document(path,&j,&text))return;
    uint32_t boundary;char hash[65];SpaceBoundarySurface read_surface;const SpaceBoundarySurface *surface;
    const FramingTemplateProfile *profile=framing_template_read_profile(&j);
    if(!profile||
       !eng_u32(&j,geo_json_member(&j,0,"boundaryId"),&boundary,false)||!(surface=app_boundary_read(&g_world,boundary,&read_surface)) /* R03B_READ_SURFACE_LIFETIME */){
        eng_bridge_error("SCHEMA",profile?"需明選的現有邊界（uint32 boundaryId）"
            :"未列出的模板組合：read schema、模板 id、版本與政策指紋必須是同一個已出貨模板的完整身分；不代換成其他版本");goto done;
    }
    if(profile->generator==FRAMING_GENERATOR_OPENINGS){Coord rect[4];if(surface->hole_count>1||!framing_template_rect(&surface->outline,rect)||(surface->hole_count&&!framing_template_rect(&surface->holes[0],rect))){
        eng_bridge_error("UNSUPPORTED_SCOPE","普通開口第一片只收矩形外環與零或一個軸向矩形真孔");goto done;
    }}
    if(!framing_template_context())goto done;
    if(!eng_definition_hash(&g_world,hash)){eng_bridge_error("IO","無法核對 World 定義指紋");goto done;}
    printf("{\"ok\":true,\"schema\":\"framing-template-read-result/%u\",\"revision\":\"%llu\",\"contextKey\":\"%s\",\"definitionFingerprint\":\"%s\",\"generatorInvocations\":%llu,\"source\":{\"boundaryId\":%u,\"outer\":",
        profile->read_version,(unsigned long long)g_definition_revision,g_framing_context,hash,(unsigned long long)g_framing_invocations,boundary);
    fs_json_loop(&surface->outline);printf(",\"holes\":%zu",surface->hole_count);
    if(profile->generator==FRAMING_GENERATOR_OPENINGS){fputs(",\"openings\":[",stdout);if(surface->hole_count){Coord r[4];framing_template_rect(&surface->holes[0],r);
        printf("{\"key\":\"h0\",\"rect\":[%lld,%lld,%lld,%lld]}",(long long)r[0],(long long)r[1],(long long)r[2],(long long)r[3]);}putchar(']');}
    fputs(",\"placements\":[",stdout);bool first=true;
    for(size_t i=0;i<world_placement_count(&g_world);++i){const PlacementSurface *p=world_placement_at(&g_world,i);
        if(p->boundary_id!=boundary||p->derived_fill_id)continue;
        printf("%s{\"id\":%u,\"frame\":{\"origin\":[%lld,%lld,%lld],\"u\":\"%s\",\"v\":\"%s\"}}",first?"":",",p->id,
            (long long)p->frame.origin.x,(long long)p->frame.origin.y,(long long)p->frame.origin.z,fs_axis_word(p->frame.axis_u),fs_axis_word(p->frame.axis_v));first=false;
    }
    /* X1 reuse is defined for the obstacle-free rectangle profiles only (flat-ceiling/1, /2);
       flat-ceiling/7 is never offered an existing chain (complete (id, version) dispatch). */
    if(profile->reuse)framing_template_existing_sources(boundary);
    printf("]},\"generator\":{\"id\":\"%s\",\"version\":%u,\"policyFingerprint\":\"%s\",\"scope\":\"%s\",\"defaults\":",profile->id,profile->version,profile->policy,profile->scope);
    framing_template_defaults();fputs("},\"sources\":{\"panels\":[",stdout);first=true;
    for(size_t i=0;i<g_world.wood.engineering.material_count;++i){const EngMaterialVersion *m=eng_material_at(&g_world,i);if(!m||m->kind!=0||!m->has_thickness)continue;
        printf("%s%.*s,\"fingerprint\":\"%s\"}",first?"":",",(int)strlen(m->content)-1,m->content,m->fingerprint);first=false;
    }
    fputs("],\"parameters\":[",stdout);
    for(size_t i=0;i<geo_parameters_card_count(&g_world.geo.parameters);++i){if(i)putchar(',');parameter_json_card(&g_world,&geo_parameters_cards(&g_world.geo.parameters)[i],stdout,true);}
    fputs("]",stdout);
    if(profile->beam){fputs(",\"beams\":[",stdout);for(size_t i=0;i<g_world.wood.beam_count;++i){if(i)putchar(',');framing_template_beam_json(&g_world.wood.beams[i]);}putchar(']');}
    if(profile->generator==FRAMING_GENERATOR_COLUMN){fputs(",\"columns\":[",stdout);
        for(size_t i=0;i<g_world.wood.column_count;++i){const RcColumn *q=&g_world.wood.columns[i];
            printf("%s{\"id\":%u,\"rect\":[%lld,%lld,%lld,%lld],\"bottom_z\":%lld,\"top_z\":%lld}",i?",":"",q->id,
                (long long)q->x_lo,(long long)q->y_lo,(long long)q->x_hi,(long long)q->y_hi,(long long)q->z_lo,(long long)q->z_hi);
        }putchar(']');
    }
    fputs("}}\n",stdout);
done:geo_json_free(&j);free(text);
}
/* The G context and obstacle in each item are the unchanged N1 adapter output.
 * H checks its binding to the explicitly selected typed native column; W alone
 * constructs members. No N1 values are adopted, persisted or promoted to an
 * identity receipt by this ephemeral selection check (B14: narrower than W-C1). */
static bool framing_template_rc_coord(GeoJson *j,int token,Coord *value)
{return geo_json_integer(j,token,value)&&*value>=-GEO_COORD_LIMIT&&*value<=GEO_COORD_LIMIT;}
static bool framing_template_rc_item(GeoJson *j,FramingTemplateCall *c,int rc,size_t index)
{
    int adapter=geo_json_member(j,rc,"adapter"),input=geo_json_member(j,adapter,"input");
    int provenance=geo_json_member(j,adapter,"provenance"),obstacles=geo_json_member(j,input,"obstacles");
    int outer=geo_json_member(j,input,"outer"),layout=geo_json_member(j,input,"layout"),params=geo_json_member(j,input,"params");
    char target[16],fingerprint[65],rid[128],oid[128];int64_t revision;uint32_t space;FinishObstacleRef ref;
    c->failure_code="SCHEMA";
    if(!geo_json_keys(j,rc,"adapter,target,recordFingerprint","")||!geo_json_keys(j,adapter,"input,provenance","")||
       !geo_json_keys(j,input,"outer,layout,params,ceiling_z,obstacles","")||
       !geo_json_keys(j,layout,"A,a_start,b_start","")||!geo_json_keys(j,params,"P,L,gap,w,h,t,M,X,min_piece","")||
       !geo_json_is_array(j,outer)||geo_json_size(j,outer)!=4||
       !geo_json_is_array(j,provenance)||geo_json_size(j,provenance)!=1||
       !geo_json_is_array(j,obstacles)||geo_json_size(j,obstacles)!=1||
       !geo_json_string(j,geo_json_member(j,rc,"target"),target,sizeof target)||
       !fs_obstacle_parse(target,&ref)||ref.kind!=FS_OBSTACLE_COLUMN||
       !geo_json_string(j,geo_json_member(j,rc,"recordFingerprint"),fingerprint,sizeof fingerprint)||!boundary_pair_host_key(fingerprint))
        return eng_fail("X5: 每根柱需一筆原樣 N1 adapter input/provenance、明選 c<ID> 與本次 record 指紋");
    for(size_t k=0;k<index;++k)if(c->columns[k].id==ref.id)return eng_fail("X5: 同一正式柱不得重複明選");
    int o=geo_json_at(j,obstacles,0),pv=geo_json_at(j,provenance,0),rect=geo_json_member(j,o,"rect");
    int space_token=geo_json_member(j,pv,"spaceId");
    if(!geo_json_keys(j,o,"id,type,rect,bottom_z,top_z","")||!framing_template_word(j,o,"type","column")||
       !geo_json_string(j,geo_json_member(j,o,"id"),oid,sizeof oid)||!oid[0]||
       !geo_json_keys(j,pv,"recordId,revision,spaceId,status,worldIdentity","")||
       !geo_json_string(j,geo_json_member(j,pv,"recordId"),rid,sizeof rid)||strcmp(rid,oid)||
       !geo_json_integer(j,geo_json_member(j,pv,"revision"),&revision)||revision<1||revision>9007199254740991LL||
       !(geo_json_is_null(j,space_token)||eng_u32(j,space_token,&space,true))||
       !framing_template_word(j,pv,"status","research-candidate")||!framing_template_word(j,pv,"worldIdentity","unproven")||
       !geo_json_is_array(j,rect)||geo_json_size(j,rect)!=4)
        return eng_fail("X5: 原樣 N1 柱來源與研究 provenance 不完整；不接受身分升格");
    Coord lo[3],hi[3],bottom,top,column[4];
    for(int k=0;k<4;++k)if(!framing_template_rc_coord(j,geo_json_at(j,rect,k),&column[k]))return eng_fail("X5: N1 柱端點必須是 D1 整數");
    if(!framing_template_rc_coord(j,geo_json_member(j,o,"bottom_z"),&bottom)||!framing_template_rc_coord(j,geo_json_member(j,o,"top_z"),&top))return eng_fail("X5: 柱底頂必須是 D1 整數");
    c->failure_code="RC_SOURCE_MISMATCH";
    if(!fs_obstacle_box(&g_world,&ref,lo,hi)||
       lo[0]!=column[0]||lo[1]!=column[1]||hi[0]!=column[2]||hi[1]!=column[3]||lo[2]!=bottom||hi[2]!=top) /* X5_EXACT_NATIVE_COLUMN */
        return eng_fail("X5: 本次明選正式柱的六個端點與 N1 轉接結果不一致；未建立採用或身分收據");
    SpaceBoundarySurface boundary_value;const SpaceBoundarySurface *boundary=app_boundary_read(&g_world,c->boundary,&boundary_value);const PlacementSurface *source=world_find_placement(&g_world,c->on);
    c->failure_code="RC_CONTEXT_MISMATCH";
    if(!boundary||!source||boundary->outline.count!=4)return eng_fail("X5: N1 context 需明選的四邊來源面");
    for(int k=0;k<4;++k){int q=geo_json_at(j,outer,k);Coord u,v;
        if(!geo_json_is_array(j,q)||geo_json_size(j,q)!=2||!framing_template_rc_coord(j,geo_json_at(j,q,0),&u)||!framing_template_rc_coord(j,geo_json_at(j,q,1),&v)||u!=boundary->outline.v[k].u||v!=boundary->outline.v[k].v)
            return eng_fail("X5: N1 outer 與本次明選邊界不同");
    }
    int b=c->parameters.length_axis,a=1-b;Coord ceiling;
    if(!framing_template_word(j,layout,"A",a?"y":"x")||
       !framing_template_word(j,layout,"a_start",c->parameters.start_max[a]?"max":"min")||
       !framing_template_word(j,layout,"b_start",c->parameters.start_max[b]?"max":"min")||
       !framing_template_rc_coord(j,geo_json_member(j,input,"ceiling_z"),&ceiling)||ceiling!=source->frame.origin.z)
        return eng_fail("X5: N1 排向或天花高度與本次框架／配方不一致");
    c->ceiling_z=ceiling;
    const EngMaterialVersion *m=eng_material(&g_world,c->panel.id,c->panel.version);WoodEngineeringContext context=app_eng_context(&g_world);GeoQuantity x;
    if(!m||!wood_eng_material_integer(&context,m,WOOD_ENG_VERSION_THICKNESS,1,GEO_COORD_LIMIT,&c->thickness)||
       !parameter_value(&g_world,c->threshold,&x)||x.unit!=GEO_UNIT_LENGTH||x.den<=0||x.num<=0||x.num%x.den)
        return eng_fail("X5: 固定板厚及明選 X 必須可求得正整數，不作四捨五入");
    const char *keys[]={"P","L","gap","w","h","t","M","X","min_piece"};
    Coord expected[]={c->parameters.panel[a],c->parameters.panel[b],c->parameters.gap,c->parameters.width,c->parameters.depth,c->thickness,c->parameters.maximum,x.num/x.den,c->parameters.width};
    for(int k=0;k<9;++k){Coord value;if(!eng_coord(j,geo_json_member(j,params,keys[k]),&value,false)||value!=expected[k])return eng_fail("X5: N1 G params 與明選板材／X／配方不同；不接受第二套數值");}
    c->columns[index].id=ref.id;memcpy(c->columns[index].rect,column,sizeof column);
    return true;
}
static bool framing_template_rc_input(GeoJson *j,FramingTemplateCall *c,int sources)
{
    int rc=geo_json_member(j,sources,"rc");int count=geo_json_size(j,rc);
    c->failure_code="SCHEMA";
    if(!geo_json_is_array(j,rc)||count<0)return eng_fail("X5: sources.rc 需逐根明選的陣列；零根柱明示空陣列");
    if(count>WOOD_RC_COLUMNS_MAX){c->failure_code="CAPACITY";return eng_fail("I33: 本片每面至多 16 支明選獨立柱");}
    for(int i=0;i<count;++i)if(!framing_template_rc_item(j,c,geo_json_at(j,rc,i),(size_t)i))return false;
    c->column_count=(size_t)count;
    /* Whole-template X and frame checks are independent of the column count. */
    const PlacementSurface *source=world_find_placement(&g_world,c->on);GeoQuantity x;
    c->failure_code="UNSUPPORTED_SCOPE";
    if(!source)return eng_fail("需明選此邊界的一個既有普通框架來源");
    c->ceiling_z=source->frame.origin.z;
    const EngMaterialVersion *m=eng_material(&g_world,c->panel.id,c->panel.version);WoodEngineeringContext context=app_eng_context(&g_world);
    if(!m||!wood_eng_material_integer(&context,m,WOOD_ENG_VERSION_THICKNESS,1,GEO_COORD_LIMIT,&c->thickness)||
       !parameter_value(&g_world,c->threshold,&x)||x.unit!=GEO_UNIT_LENGTH||x.den<=0||x.num<=0||x.num%x.den){
        c->failure_code="RC_CONTEXT_MISMATCH";return eng_fail("X5: 固定板厚及明選 X 必須可求得正整數，不作四捨五入");}
    c->x=x.num/x.den;
    if(c->x>c->parameters.width) /* X5_G_PARAMETER_DOMAIN; B19: column-perimeter edge support relies on X<=A */
        return eng_fail("X5: 本版本要求 X 不大於角材寬；柱周板邊承接以四支料寬 A 不小於 X 成立");
    Coord low=c->parameters.width/2-c->parameters.gap/2;
    Coord high=c->parameters.width-c->parameters.width/2-(c->parameters.gap-c->parameters.gap/2);
    if(!wood_flat_width_enough(low,x.num,x.den)||!wood_flat_width_enough(high,x.num,x.den)){ /* X5_G_GLOBAL_MAIN_BEARING */
        c->failure_code="POLICY_RULE_CONFLICT";
        return eng_fail("X5: 主支兩側可承接寬度小於 X；沒有有效板縫的小面也不能跳過此固定政策");
    }
    if(c->parameters.width!=27||source->frame.origin.x||source->frame.origin.y||source->frame.axis_u.x!=1||source->frame.axis_v.y!=1||source->frame.normal.z!=1) /* X5_WORLD_LOCAL_FRAME */
        return eng_fail("X5 首版需寬 27、U=+X、V=+Y、原點 XY=0、N=+Z；不把 World 座標猜成面座標");
    if(!geo_json_canonical(j,rc,c->rc_sources,sizeof c->rc_sources)){c->failure_code="CAPACITY";return eng_fail("X5: 本次 N1 來源核對資料超過 16383 bytes");}
    return true;
}
static bool framing_template_rc_hole_composite(FramingTemplateCall *c,const SpaceBoundarySurface *b,const PlacementSurface *p);
static bool framing_template_parse_at(GeoJson *j,int root,int seal,FramingTemplateCall *c,bool batch)
{
    char context[65],hash[65],actual[65],corner[16],axis[4];uint64_t revision;
    int tpl=geo_json_member(j,root,"template"),p=geo_json_member(j,root,"parameters"),layout=geo_json_member(j,root,"layout"),material=geo_json_member(j,root,"material"),sources=geo_json_member(j,root,"sources");
    int panel=geo_json_member(j,sources,"panel"),threshold=geo_json_member(j,sources,"threshold");
    c->profile=framing_template_profile(j,tpl);if(!c->profile)return eng_fail("需已啟用的完整模板 id、版本與政策指紋");
    c->rc_column=c->profile->generator==FRAMING_GENERATOR_COLUMN;
    if(!geo_json_keys(j,root,batch?"boundaryId,on,template,parameters,layout,material,sources":c->profile->generator==FRAMING_GENERATOR_OPENINGS?"schema,expectedRevision,contextKey,definitionFingerprint,boundaryId,on,template,parameters,layout,material,sources,openings":"schema,expectedRevision,contextKey,definitionFingerprint,boundaryId,on,template,parameters,layout,material,sources",batch?"":"existing")||
       (!batch&&!framing_template_word(j,root,"schema","framing-template-generate/1"))||!timber_edit_revision(j,geo_json_member(j,seal,"expectedRevision"),&revision)||
       !geo_json_string(j,geo_json_member(j,seal,"contextKey"),context,sizeof context)||!boundary_pair_host_key(context)||
       !geo_json_string(j,geo_json_member(j,seal,"definitionFingerprint"),hash,sizeof hash)||!boundary_pair_host_key(hash)||
       !eng_u32(j,geo_json_member(j,root,"boundaryId"),&c->boundary,false)||!eng_u32(j,geo_json_member(j,root,"on"),&c->on,false)||
       !geo_json_keys(j,p,"panelWidth,panelLength,gap,timberWidth,timberDepth,maxSecondarySpacing","")||
       !geo_json_keys(j,layout,"corner,lengthAlong","")||!geo_json_string(j,geo_json_member(j,layout,"corner"),corner,sizeof corner)||
       !geo_json_string(j,geo_json_member(j,layout,"lengthAlong"),axis,sizeof axis)||
       !geo_json_keys(j,material,"boundary,timber","")||!framing_template_word(j,material,"boundary","rc")||!framing_template_word(j,material,"timber","literal")||
       !geo_json_keys(j,sources,c->profile->beam?"panel,threshold,obstacles":c->rc_column?"panel,threshold,rc":"panel,threshold","")||!geo_json_keys(j,panel,"id,version","")||
       !wood_eng_ref_parse(j,panel,&c->panel,false)||!geo_json_keys(j,threshold,"parameterId,fieldId","")||
       !eng_u32(j,geo_json_member(j,threshold,"parameterId"),&c->threshold.parameter_id,false)||
       !eng_u32(j,geo_json_member(j,threshold,"fieldId"),&c->threshold.field_id,false))
        return eng_fail("需完整明選來源、固定模板版本與政策指紋，不接受缺欄、額外欄或推測材料");
    c->threshold.set=true;
    int existing=geo_json_member(j,root,"existing");c->reuse=existing>=0;
    if(c->reuse&&(!geo_json_keys(j,existing,"fillId,hostId,gridId","")||
       !eng_u32(j,geo_json_member(j,existing,"fillId"),&c->fill,false)||
       !eng_u32(j,geo_json_member(j,existing,"hostId"),&c->host,false)||
       !eng_u32(j,geo_json_member(j,existing,"gridId"),&c->grid,false)))
        return eng_fail("沿用鋪排需明選完整的 fillId、hostId、gridId，不猜測或替換來源");
    if(c->reuse&&!c->profile->reuse){c->failure_code="UNSUPPORTED_SCOPE";
        if(c->rc_column)return eng_fail("沿用既有鋪排只適用 flat-ceiling/1、/2 的無障礙矩形；獨立 RC 柱 flat-ceiling-rc-column/1 不沿用既有鏈，只建新宿主；請取消「沿用既有鋪排」後重新預覽"); /* N4 */
        return eng_fail("沿用既有鋪排只適用 flat-ceiling/1、/2 的無障礙矩形；單一直樑 flat-ceiling/7 不沿用既有鏈");}
    if(c->profile->beam){
        int obstacles=geo_json_member(j,sources,"obstacles");
        if(!geo_json_is_array(j,obstacles))return eng_fail("需明選障礙集合；無樑須明示空陣列");
        int count=geo_json_size(j,obstacles);
        if(count>1){
            for(int i=0;i<count&&i<FS_OBSTACLE_MAX;++i){char ref[32];FinishObstacleRef typed;
                if(geo_json_string(j,geo_json_at(j,obstacles,i),ref,sizeof ref)&&fs_obstacle_parse(ref,&typed)&&typed.kind!=FS_OBSTACLE_BEAM){
                    c->failure_code="BEAM_COMBINATION";return eng_fail("本片不接受樑與柱的組合");}
            }
            c->failure_code="BEAM_MULTIPLE";return eng_fail("本片只接受一根正式直樑；多樑與交叉樑另片");
        }
        if(count==1){char ref[32];FinishObstacleRef typed;
            if(!geo_json_string(j,geo_json_at(j,obstacles,0),ref,sizeof ref)||!fs_obstacle_parse(ref,&typed)){
                c->failure_code="BEAM_SOURCE";return eng_fail("需現有正式 b<id> 樑來源，不接受研究紀錄或虛構尺寸");}
            if(typed.kind!=FS_OBSTACLE_BEAM){c->failure_code="BEAM_COMBINATION";return eng_fail("本片不接受柱或樑柱組合");}
            c->beam_selected=true;c->beam_id=typed.id;bool found=false;
            for(size_t i=0;i<g_world.wood.beam_count;++i)if(g_world.wood.beams[i].id==typed.id){c->beam=g_world.wood.beams[i];found=true;break;}
            if(!found){c->failure_code="BEAM_SOURCE";return eng_fail("明選的正式 RC 樑不存在，請重新讀取");}
        }
    }
    if(!g_framing_context[0]||strcmp(context,g_framing_context)){c->failure_code="CONTEXT";return eng_fail("工作區 contextKey 已失效，請重新讀取");}
    if(revision!=g_definition_revision||!eng_definition_hash(&g_world,actual)||strcmp(hash,actual)){c->failure_code="STALE";return eng_fail("來源或 World 指紋已變更，請重新讀取");}
    if(c->profile->generator==FRAMING_GENERATOR_OPENINGS){
        int openings=geo_json_member(j,root,"openings"),count=geo_json_size(j,openings);char kind[40];
        if(!geo_json_is_array(j,openings)||count<0)return eng_fail("普通開口須為完整陣列");
        if(count>1){c->failure_code="UNSUPPORTED_SCOPE";return eng_fail("普通開口第一片只收零或一個真孔");}
        c->opening_count=(size_t)count;
        if(count){int item=geo_json_at(j,openings,0);
            if(!geo_json_keys(j,item,"key,kind,classificationSource","")||!framing_template_word(j,item,"key","h0")||
               !geo_json_string(j,geo_json_member(j,item,"kind"),kind,sizeof kind)||
               !geo_json_string(j,geo_json_member(j,item,"classificationSource"),c->opening_source,sizeof c->opening_source))
                return eng_fail("開口需本次真孔鍵、明選用途與非空分類依據；不接受另一份 rect");
            if(!framing_template_source_present(c->opening_source))return eng_fail("開口分類依據不可空白");
            c->opening_kind=!strcmp(kind,"light_recessed")?WOOD_OPEN_LIGHT:!strcmp(kind,"large_opening")?WOOD_OPEN_LARGE:!strcmp(kind,"loaded_equipment")?WOOD_OPEN_LOADED:-1;
            if(c->opening_kind<0)return eng_fail("未知普通開口用途，不自動改類");
        }
    }
    if(strcmp(axis,"u")&&strcmp(axis,"v"))return eng_fail("板長軸必須明選 u 或 v");
    c->parameters.length_axis=!strcmp(axis,"v");
    if(strcmp(corner,"min-min")&&strcmp(corner,"max-min")&&strcmp(corner,"min-max")&&strcmp(corner,"max-max"))return eng_fail("起鋪角無效");
    c->parameters.start_max[0]=!strncmp(corner,"max",3);c->parameters.start_max[1]=!strcmp(corner+4,"max");
    Coord width,length;
    if(!eng_coord(j,geo_json_member(j,p,"panelWidth"),&width,true)||!eng_coord(j,geo_json_member(j,p,"panelLength"),&length,true)||
       !eng_coord(j,geo_json_member(j,p,"gap"),&c->parameters.gap,false)||!eng_coord(j,geo_json_member(j,p,"timberWidth"),&c->parameters.width,true)||
       !eng_coord(j,geo_json_member(j,p,"timberDepth"),&c->parameters.depth,true)||!eng_coord(j,geo_json_member(j,p,"maxSecondarySpacing"),&c->parameters.maximum,true))
        return eng_fail("尺寸只能是 D1 整數，gap 不得為負");
    const EngMaterialVersion *m=eng_material(&g_world,c->panel.id,c->panel.version);GeoQuantity x;
    if(!m||m->kind!=0||!m->has_thickness||m->width!=width||m->length!=length)return eng_fail("板寬、板長及板厚必須來自同一明選的固定 panel 版本");
    if(!parameter_value(&g_world,c->threshold,&x)||x.unit!=GEO_UNIT_LENGTH||x.num<=0||x.den<=0)return eng_fail("X 必須明選現存正 dimension ParameterRef；不可補隱藏預設");
    c->parameters.panel[c->parameters.length_axis]=length;c->parameters.panel[1-c->parameters.length_axis]=width;
    if(c->rc_column){
        SpaceBoundarySurface source_boundary;
        const SpaceBoundarySurface *source=app_boundary_read(&g_world,c->boundary,&source_boundary);
        if(!source||source->hole_count||source->outline.count!=4){
            /* N5 / W-C1 para 2: name an exact column/hole contact as COMPOSITE_RC_BOUNDARY;
             * when the selection cannot be read or no contact is exact, the original refusal stands. */
            const PlacementSurface *placement=world_find_placement(&g_world,c->on);
            if(source&&source->hole_count&&source->outline.count==4&&placement&&
               framing_template_rc_input(j,c,sources)&&framing_template_rc_hole_composite(c,source,placement))return false;
            c->failure_code="UNSUPPORTED_SCOPE";c->detail=NULL;c->diagnostic[0]=0;
            return eng_fail("W-C1: 首版只收單一矩形外環、無孔面；L 形與孔柱組合未支援，未建立候選");
        }
        if(!framing_template_rc_input(j,c,sources))return false;
    }
    return true;
}
static bool framing_template_parse(GeoJson *j,FramingTemplateCall *c)
{return framing_template_parse_at(j,0,0,c,false);}
static bool framing_template_frame_equal(const GeoFrame *a,const GeoFrame *b)
{
    return a->origin.x==b->origin.x&&a->origin.y==b->origin.y&&a->origin.z==b->origin.z&&
        a->axis_u.x==b->axis_u.x&&a->axis_u.y==b->axis_u.y&&a->axis_u.z==b->axis_u.z&&
        a->axis_v.x==b->axis_v.x&&a->axis_v.y==b->axis_v.y&&a->axis_v.z==b->axis_v.z&&
        a->normal.x==b->normal.x&&a->normal.y==b->normal.y&&a->normal.z==b->normal.z;
}
typedef struct {
    const PanelFill *fill;
    const FinishSurface *finish;
    const DerivedPlacement *derived;
    const PlacementSurface *host;
    const WoodGridApplication *grid;
} FramingTemplateExisting;

static FramingTemplateExisting framing_template_existing(const FramingTemplateCall *c)
{
    const PanelFill *f=pf_find(&g_world,c->fill);const DerivedPlacement *d=dp_find(&g_world,c->host);
    const PlacementSurface *host=world_find_placement(&g_world,c->host);
    const WoodGridApplication *g=framing_template_grid(&g_world,c->grid);
    const FinishSurface *s=f?fs_find(&g_world,f->finish_id):NULL;
    if(!f||!s||!d||!host||!g||s->boundary_id!=c->boundary||d->fill_id!=c->fill||host->derived_fill_id!=c->fill||
       !g->from_fill||g->from_system||g->from_binding||g->is_subgrid||g->placement_id!=c->host||g->fill_id!=c->fill)
        return (FramingTemplateExisting){0};
    return (FramingTemplateExisting){f,s,d,host,g};
}
static bool framing_template_reuse_check(FramingTemplateCall *c,const PlacementSurface *source,const int64_t bounds[4],
                                         const FramingTemplateExisting *selected)
{
    const PanelFill *f=selected->fill;const DerivedPlacement *d=selected->derived;
    const PlacementSurface *host=selected->host;const WoodGridApplication *g=selected->grid;
    const FinishSurface *s=selected->finish;
    c->failure_code="EXISTING_SOURCE_MISMATCH";
    if(!s)return eng_fail("鋪排、宿主與來源主格不是明選的完整來源鏈；請重新讀取並明選，不會猜測替換 ID");
    c->finish=s->id;c->failure_code="EXISTING_LAYOUT_MISMATCH";
    if(!framing_template_frame_equal(&s->frame,&source->frame)||s->side!=1||
       strcmp(f->panel.id,c->panel.id)||f->panel.version!=c->panel.version||!f->threshold.set||
       f->threshold.parameter_id!=c->threshold.parameter_id||f->threshold.field_id!=c->threshold.field_id||
       f->gap_ref.set||f->gap!=c->parameters.gap||f->stagger_axis!=-1||f->length_axis!=c->parameters.length_axis||
       d->h.kind!=ENG_LITERAL||host->derived_h!=c->parameters.depth||g->main_along!=c->parameters.length_axis+1||g->fill_side!=1)
        return eng_fail("既有鋪排的框架、結構側、固定板材／門檻來源、直排板縫、宿主高度或主格軸與配方不一致；請回鋪排確認，或重新保存相符配方");
    for(int axis=0;axis<2;++axis){Coord origin=c->parameters.start_max[axis]?bounds[axis+2]-c->parameters.panel[axis]:bounds[axis];
        if(f->origin[axis]!=origin)return eng_fail("既有鋪排起點與本次明選起鋪角不一致；請回鋪排確認，或重新保存相符配方");
    }
    for(size_t i=0;i<g_world.wood.finish_surfaces.count;++i){const FinishSurface *other=&g_world.wood.finish_surfaces.items[i];
        if(other->boundary_id==c->boundary&&other->id!=s->id)return eng_fail("同邊界另有完成面；此片只沿用單一既有鋪排鏈，請重新確認來源範圍");
    }
    for(size_t i=0;i<g_world.wood.finish_surfaces.fill_count;++i){const PanelFill *other=&g_world.wood.finish_surfaces.fills[i];
        if(other->finish_id==s->id&&other->id!=f->id)return eng_fail("同完成面另有鋪排；此片只沿用單一既有鋪排鏈，請重新確認來源範圍");
    }
    c->failure_code="EXISTING_CONTENT";
    for(size_t i=0;i<g_world.wood.timber_count;++i)if(g_world.wood.timbers[i].placed&&g_world.wood.anchors[i].placement_id==c->host)
        return eng_fail("既有鋪排宿主已有角材；此片不覆寫或重排，請重新確認既有物件");
    for(size_t i=0;i<geo_guides_count(&g_world.geo.guide_lines);++i)if(geo_guides_values(&g_world.geo.guide_lines)[i].placement_id==c->host)
        return eng_fail("既有鋪排宿主已有輔助線；此片不混入外部記號，請重新確認既有物件");
    for(size_t i=0;i<g_world.wood.grid_applications.count;++i){const WoodGridApplication *other=&g_world.wood.grid_applications.items[i];
        if(other->placement_id==c->host&&other->id!=c->grid)return eng_fail("既有鋪排宿主另有格；此片不混用來源，請重新確認既有物件");
    }
    return true;
}
/* R⟨FT2⟩ W-C1 source/layer classification over every World RC. Columns are
 * those explicitly selected; any other RC with positive volume in the two
 * layers inside F is not silently omitted (narrower than the text: no
 * implicit D41 membership). */
static int64_t framing_template_k(const FramingTemplateCall *c,int axis,Coord coordinate);
/* W-C4/W-C6/W-C5 diagnostics: typed sources, sides, exact intersections and the
 * layout inputs that may be reselected. Candidate-only ids are reported when
 * the candidate exists (W-C4 deferred), else null. Text is appended to the
 * human message so a refusal names the column, member, reason and next step. */
static void framing_template_rc_diagnostic(FramingTemplateCall *c,const World *w)
{
    char *o=c->diagnostic;size_t cap=sizeof c->diagnostic,n=0;
#define RCD(...) do{int r_=snprintf(o+n,cap>n?cap-n:0,__VA_ARGS__);if(r_>0)n+=(size_t)r_;if(n>=cap)n=cap-1;}while(0)
    const WoodRcInfo *info=&c->rc;int b=c->parameters.length_axis,a=1-b;
    static const char *corners[]={"min-min","max-min","min-max","max-max"};
    char corner[8];snprintf(corner,sizeof corner,"%s-%s",c->parameters.start_max[0]?"max":"min",c->parameters.start_max[1]?"max":"min");
    if(w)RCD("{\"fillId\":%u,\"hostId\":%u,\"gridId\":%u",c->fill,c->host,c->grid);else RCD("{\"fillId\":null,\"hostId\":null,\"gridId\":null");
    RCD(",\"layout\":{\"corner\":\"%s\",\"lengthAlong\":\"%c\",\"reselect\":{\"corner\":[",corner,b?'v':'u');
    bool first=true;for(int i=0;i<4;++i)if(strcmp(corners[i],corner)){RCD("%s\"%s\"",first?"":",",corners[i]);first=false;}
    RCD("],\"lengthAlong\":[\"%c\"]}},\"A\":%lld,\"B\":%lld,\"X\":%lld,\"items\":[",b?'u':'v',(long long)c->parameters.width,(long long)c->parameters.depth,(long long)c->x);
    char message[1024]="";size_t m=0;
    for(size_t i=0;i<info->issue_count;++i){const WoodRcIssue *is=&info->issues[i];
        const WoodRcColumn *col=is->column>=0?&c->columns[is->column]:NULL;
        RCD("%s{",i?",":"");
        if(is->detail)RCD("\"detail\":\"%s\",",is->detail);else RCD("\"detail\":null,");
        if(col)RCD("\"column\":\"c%u\",",col->id);
        if(col&&is->side>=0)RCD("\"side\":\"%s\",\"sourceKey\":[[\"c%u:%s\",0,1]],",wood_rc_side_names[is->side],col->id,wood_rc_side_names[is->side]); /* key shape: complete R41 key, as the at-face reference and the wall side */
        RCD("\"intersection\":[%lld,%lld,%lld,%lld]",(long long)is->rect[0],(long long)is->rect[1],(long long)is->rect[2],(long long)is->rect[3]);
        if(is->what==WOOD_RC_ISSUE_MAIN){
            long long k=(long long)framing_template_k(c,a,is->center);
            RCD(",\"main\":{\"axis\":\"%c\",\"k\":%lld,\"center\":%lld,\"source\":",a?'v':'u',k,(long long)is->center);
            if(w)RCD("{\"grid\":%u,\"axis\":\"%c\",\"k\":%lld}",c->grid,a?'v':'u',k);else RCD("null");
            RCD(",\"direction\":\"+%c\",\"A\":%lld,\"B\":%lld,\"J\":[%lld,%lld]},\"blocked\":[%lld,%lld]",b?'v':'u',(long long)c->parameters.width,(long long)c->parameters.depth,
                (long long)is->span[0],(long long)is->span[1],(long long)is->blocked[0],(long long)is->blocked[1]);
            if(!i)m+=(size_t)snprintf(message+m,sizeof message-m,"主支（%c=%lld，k=%lld）%s柱 c%u%s%s；請改起鋪角（目前 %s）或板長方向後重新預覽。",a?'v':'u',(long long)is->center,k,
                strcmp(is->detail,"RC_COLUMN")?"擦到":"穿過",col?col->id:0,strcmp(is->detail,"RC_COLUMN")?" 的柱邊料 ":"",strcmp(is->detail,"RC_COLUMN")?wood_rc_side_names[is->side]:"",corner);
        }else if(is->what==WOOD_RC_ISSUE_EDGE){
            const char *kinds[]={"none","wall","boundary","column","columnEdge"};
            RCD(",\"other\":{\"kind\":\"%s\"",kinds[is->other_kind]);
            if(is->other>=0)RCD(",\"column\":\"c%u\"",c->columns[is->other].id);
            if(is->other_side>=0)RCD(",\"side\":\"%s\"",wood_rc_side_names[is->other_side]);
            bool wall=is->other_kind==WOOD_RC_OTHER_WALL||is->other_kind==WOOD_RC_OTHER_BOUNDARY;
            if(wall){RCD(",\"sourceKey\":");if(c->rc_outer_keys[i][0])RCD("%s",c->rc_outer_keys[i]);else RCD("null");} /* N6: typed outer-ring R41 key */
            if(is->other_kind==WOOD_RC_OTHER_EDGE&&is->other>=0&&is->other_side>=0)
                RCD(",\"sourceKey\":[[\"c%u:%s\",0,1]]",c->columns[is->other].id,wood_rc_side_names[is->other_side]);
            RCD("},\"need\":%lld,\"have\":%lld,\"span\":[%lld,%lld]",(long long)is->need,(long long)is->have,(long long)is->span[0],(long long)is->span[1]);
            if(!i){if(is->other_kind==WOOD_RC_OTHER_COLUMN&&is->detail&&!strcmp(is->detail,"COMPOSITE_RC_BOUNDARY"))
                    m+=(size_t)snprintf(message+m,sizeof message-m,"柱 c%u 與柱 c%u 相接，形成混合孔，不是獨立柱；請確認 R13 柱紀錄的位置與尺寸；本版本不移柱、不截短、不共用。",col?col->id:0,c->columns[is->other].id);
                else{ /* N1 / W-C6: actual need and available width; an overlap is named as one, never a negative width */
                    char what[160];
                    if(wall)snprintf(what,sizeof what,"%s",is->have>0?"離牆太近":"料帶與牆邊料重疊");
                    else if(is->other_kind==WOOD_RC_OTHER_COLUMN)snprintf(what,sizeof what,is->have>0?"與柱 c%u 太近":"料帶與柱 c%u 重疊",c->columns[is->other].id);
                    else snprintf(what,sizeof what,is->have>0?"與柱 c%u 的 %s 側柱邊料太近":"料帶與柱 c%u 的 %s 側柱邊料重疊",c->columns[is->other].id,is->other_side>=0?wood_rc_side_names[is->other_side]:"");
                    m+=(size_t)snprintf(message+m,sizeof message-m,"柱 c%u 的 %s 側柱邊料放不下：%s（需要 %lld mm，可用 %lld mm），重疊區 %c=%lld 至 %lld、%c=%lld 至 %lld；請確認 R13 柱紀錄的位置與尺寸；本版本不移柱、不截短、不共用。",
                        col?col->id:0,is->side>=0?wood_rc_side_names[is->side]:"",what,(long long)is->need,(long long)is->have,
                        'u',(long long)is->rect[0],(long long)is->rect[2],'v',(long long)is->rect[1],(long long)is->rect[3]);}}
        }else if(is->what==WOOD_RC_ISSUE_SHORT){
            RCD(",\"length\":%lld,\"minPiece\":%lld",(long long)is->have,(long long)is->need);
            if(!i)m+=(size_t)snprintf(message+m,sizeof message-m,"柱 c%u 的 %s 側柱邊料只有 %lld mm，短於料寬 %lld mm；本版本不生成短料；請確認 R13 柱紀錄的位置與尺寸。",col?col->id:0,wood_rc_side_names[is->side],(long long)is->have,(long long)is->need);
        }else if(is->what==WOOD_RC_ISSUE_ROW){
            RCD(",\"row\":{\"kind\":\"secondary:seam\",\"center\":%lld},\"required\":[%lld,%lld],\"edge\":[%lld,%lld],\"minBearing\":%lld",(long long)is->center,
                (long long)is->span[0],(long long)is->span[1],(long long)is->blocked[0],(long long)is->blocked[1],(long long)is->have);
            if(!i)m+=(size_t)snprintf(message+m,sizeof message-m,"板縫副支（%c=%lld）撞到柱 c%u 的 %s 側柱邊料，柱邊料托不滿兩側各 X=%lld mm；本版本不挪副支；請改起鋪角或板長方向後重新預覽。",b?'v':'u',(long long)is->center,col?col->id:0,wood_rc_side_names[is->side],(long long)c->x);
        }else if(is->what==WOOD_RC_ISSUE_GAP){
            RCD(",\"unsupported\":[%lld,%lld],\"gap\":%lld,\"limit\":%lld",(long long)is->rect[b],(long long)is->rect[b+2],(long long)is->have,(long long)is->need);
            if(col)RCD(",\"panelUnderColumn\":true"); /* B1: the column does not cut the panel layer */
            if(!i&&col){ /* B1: the reason states the rule; this states the facts and a next step that can work */
                long long across=(long long)(col->rect[a+2]-col->rect[a]);
                m+=(size_t)snprintf(message+m,sizeof message-m,"柱 c%u：%c=%lld 至 %lld 沒有角材，空檔 %lld mm，超過 %lld mm。下一步：若柱實際伸入面材層，請修正 R13 柱紀錄的柱底高度；",
                    col->id,b?'v':'u',(long long)is->rect[b],(long long)is->rect[b+2],(long long)is->have,(long long)is->need);
                if(m>=sizeof message){} /* truncated: nothing more is appended */
                else if(across<=(long long)is->need) /* the run under the column along the other axis is the column's other side */
                    m+=(size_t)snprintf(message+m,sizeof message-m,"或把板長方向改為沿 %c（柱沿 %c 只有 %lld mm，不超過上限），再重新預覽。",b?'u':'v',b?'u':'v',across);
                else m+=(size_t)snprintf(message+m,sizeof message-m,"再重新預覽。柱的兩個邊長（u %lld mm、v %lld mm）都超過上限，改板長方向也無法承接，本版本無法為這支柱生成。",
                    (long long)(col->rect[2]-col->rect[0]),(long long)(col->rect[3]-col->rect[1]));
            }
            else if(!i)m+=(size_t)snprintf(message+m,sizeof message-m,"柱旁 %c=%lld 至 %lld 的空檔 %lld mm 超過間距上限 %lld mm；本版本不補位；請改起鋪角或板長方向後重新預覽。",b?'v':'u',(long long)is->rect[b],(long long)is->rect[b+2],(long long)is->have,(long long)is->need);
        }
        RCD("}");
    }
    RCD("],\"supplied\":[");
    for(size_t i=0;i<info->supplied_count;++i){const WoodRcSupplied *sp=&info->supplied[i];
        RCD("%s{\"kind\":\"%s\",\"center\":%lld,\"column\":\"c%u\",\"side\":\"%s\"}",i?",":"",sp->kind==4?"secondary:seam":"secondary:mark",(long long)sp->center,c->columns[sp->column].id,wood_rc_side_names[sp->side]);}
    RCD("]}");
#undef RCD
    if(message[0]){char full[sizeof c->plan_message];snprintf(full,sizeof full,"%s %s",c->plan.reason?c->plan.reason:"",message); /* the named column, widths and next step are not cut at the 256-byte engine buffer */snprintf(c->plan_message,sizeof c->plan_message,"%s",full);c->plan.reason=c->plan_message;}
}
/* N5 / W-C1 para 2: a selected column touching or crossing an RC beam, another
 * effective RC column or an original hole forms a mixed hole ->
 * UNSUPPORTED_SCOPE / COMPOSITE_RC_BOUNDARY. Reported only when exact: closed
 * projected rectangles touch and both cut one common layer (W-C1 para 3: the
 * layers' obstacle sets are evaluated separately), or the hole is an axis
 * rectangle (holes cut both layers). Anything else keeps its original refusal
 * without a detail. other_json: the typed other source after "kind";
 * other_text: how the message names it. */
static bool framing_template_rc_composite(FramingTemplateCall *c,uint32_t column_id,const int64_t column[4],
    bool timber,bool panel,const char *other_kind,const char *other_json,const char *other_text,const int64_t other[4],bool other_timber,bool other_panel)
{
    if(!(timber||panel)||!((timber&&other_timber)||(panel&&other_panel))||!wood_flat_rc_column_touch(column,other))return false;
    int64_t cut[4];wood_flat_rc_column_cut(column,other,cut);
    c->failure_code="UNSUPPORTED_SCOPE";c->detail="COMPOSITE_RC_BOUNDARY";
    snprintf(c->diagnostic,sizeof c->diagnostic,"{\"fillId\":null,\"hostId\":null,\"gridId\":null,\"items\":[{\"detail\":\"COMPOSITE_RC_BOUNDARY\",\"column\":\"c%u\",\"intersection\":[%lld,%lld,%lld,%lld],\"other\":{\"kind\":\"%s\",%s}}],\"supplied\":[]}",
        column_id,(long long)cut[0],(long long)cut[1],(long long)cut[2],(long long)cut[3],other_kind,other_json);
    const char *noun=!strcmp(other_kind,"beam")?"樑":!strcmp(other_kind,"column")?"柱":"孔";
    char text[640];snprintf(text,sizeof text,"W-C1: 柱 c%u 與%s%s相接或相交，形成混合孔，不是本款獨立柱；本版本不按 bbox 補料、不以普通孔替代；請確認 R13 柱紀錄與%s的位置，或改用其他已支援的模板。",
        column_id,other_text,strcmp(other_kind,"hole")?" ":"",noun);
    eng_fail(text);return true;
}
/* An unselected effective RC is never omitted. N5 / N5a: an unselected beam or
 * column (both are in the D41 obstacle set) touching a selected column in a
 * common layer is named as the mixed hole it forms. */
static bool framing_template_rc_unselected(FramingTemplateCall *c,int kind,uint32_t id,const int64_t rect[4],bool timber,bool panel,
    const bool seen[WOOD_RC_COLUMNS_MAX],const bool in_timber[WOOD_RC_COLUMNS_MAX])
{
    char json[48],text[48];snprintf(json,sizeof json,"\"ref\":\"%c%u\"",kind?'b':'c',id);snprintf(text,sizeof text,"%s %c%u",kind?"樑":"柱",kind?'b':'c',id);
    for(size_t k=0;k<c->column_count;++k)if(seen[k]&&
        framing_template_rc_composite(c,c->columns[k].id,c->columns[k].rect,in_timber[k],c->columns[k].panel_cut,kind?"beam":"column",json,text,rect,timber,panel))return false;
    return eng_fail("本面兩層內另有未明選的有效 RC；本片不忽略它，也不替使用者加入來源");
}
/* Key shape / W-C1 para 1: an original hole is named by the R41 source names
 * h<i>e<j> (D3 hole and edge index) of its edges that meet the column, never by
 * a bare hole sequence number. The touching hole edge leaves no derived edge in
 * the mixed hole, so only source names are exact here (no segment/total).
 * Positive-length contact first; a point-only contact names the edges through
 * that point. */
static bool framing_template_rc_hole_composite_at(FramingTemplateCall *c,uint32_t column_id,const int64_t column[4],bool timber,bool panel,
    const PolygonLoop2 *loop,size_t hole)
{
    Coord rect[4];if(!framing_template_rect(loop,rect)||!wood_flat_rc_column_touch(column,rect))return false;
    char json[160]="\"sources\":[",text[192]="原孔（R41 來源 ";
    for(int positive=1;positive>=0;--positive){size_t named=0,nj=strlen(json),nt=strlen(text);
        for(size_t e=0;e<loop->count;++e){SurfacePoint2 p=loop->v[e],q=loop->v[(e+1)%loop->count];
            int64_t segment[4]={p.u<q.u?p.u:q.u,p.v<q.v?p.v:q.v,p.u>q.u?p.u:q.u,p.v>q.v?p.v:q.v},cut[4];
            if(!wood_flat_rc_column_touch(segment,column))continue;
            wood_flat_rc_column_cut(segment,column,cut);
            if(positive&&cut[2]-cut[0]+cut[3]-cut[1]<=0)continue;
            snprintf(json+nj,sizeof json-nj,"%s\"h%zue%zu\"",named?",":"",hole,e);nj=strlen(json);
            snprintf(text+nt,sizeof text-nt,"%sh%zue%zu",named?"、":"",hole,e);nt=strlen(text);++named;
        }
        if(named)break;
    }
    snprintf(json+strlen(json),sizeof json-strlen(json),"]");snprintf(text+strlen(text),sizeof text-strlen(text),"）");
    return framing_template_rc_composite(c,column_id,column,timber,panel,"hole",json,text,rect,true,true);
}
/* N5: the hole branch runs before the column views exist; evaluate each
 * selected column's projection here only to name an exact column/hole
 * contact. N5h: an unselected effective column meeting the hole forms the same
 * mixed hole on this face (W-C1 para 2, 原孔與障礙). */
static bool framing_template_rc_hole_composite(FramingTemplateCall *c,const SpaceBoundarySurface *b,const PlacementSurface *p)
{
    FinishSurface finish={0};finish.id=1;finish.boundary_id=c->boundary;finish.frame=p->frame;finish.side=1;
    Coord t=c->thickness,top=c->thickness+c->parameters.depth,bounds[4];
    for(size_t k=0;k<c->column_count;++k){
        bool found=false;for(size_t i=0;i<g_world.wood.column_count;++i)if(g_world.wood.columns[i].id==c->columns[k].id)found=true;
        if(!found)continue;
        FinishObstacleRef ref={FS_OBSTACLE_COLUMN,c->columns[k].id};FsObstacleView view;
        if(!fs_obstacle_view(&g_world,&finish,&ref,&view))continue;
        bool timber=view.q[0]<top&&view.q[1]>t,panel=view.q[0]<t&&view.q[1]>0;
        for(size_t h=0;h<b->hole_count;++h)
            if(framing_template_rc_hole_composite_at(c,c->columns[k].id,view.rect,timber,panel,&b->holes[h],h))return true;
    }
    if(!framing_template_rect(&b->outline,bounds))return false;
    for(size_t i=0;i<g_world.wood.column_count;++i){uint32_t id=g_world.wood.columns[i].id;bool selected=false;
        for(size_t k=0;k<c->column_count;++k)if(c->columns[k].id==id)selected=true;
        FinishObstacleRef ref={FS_OBSTACLE_COLUMN,id};FsObstacleView view;
        if(selected||!fs_obstacle_view(&g_world,&finish,&ref,&view))continue;
        bool face=view.rect[0]<bounds[2]&&view.rect[2]>bounds[0]&&view.rect[1]<bounds[3]&&view.rect[3]>bounds[1];
        bool timber=view.q[0]<top&&view.q[1]>t,panel=view.q[0]<t&&view.q[1]>0;
        if(!face||!(timber||panel))continue; /* the same effective-RC test as the scope pass */
        for(size_t h=0;h<b->hole_count;++h)
            if(framing_template_rc_hole_composite_at(c,id,view.rect,timber,panel,&b->holes[h],h))return true;
    }
    return false;
}
static bool framing_template_rc_scope(FramingTemplateCall *c,const PlacementSurface *p,const int64_t bounds[4])
{
    FinishSurface finish={0};finish.id=1;finish.boundary_id=c->boundary;finish.frame=p->frame;finish.side=1;
    Coord t=c->thickness,top=c->thickness+c->parameters.depth;
    c->failure_code="UNSUPPORTED_SCOPE";
    bool seen[WOOD_RC_COLUMNS_MAX]={false},in_timber[WOOD_RC_COLUMNS_MAX]={false};
    /* N5a: pass 0 evaluates every selected column, pass 1 the unselected
     * columns and pass 2 the beams, so an unselected RC meets every selected
     * column's projection whatever the World order. */
    for(int pass=0;pass<3;++pass){int kind=pass==2;size_t count=kind?g_world.wood.beam_count:g_world.wood.column_count;
        for(size_t i=0;i<count;++i){FinishObstacleRef ref={kind?FS_OBSTACLE_BEAM:FS_OBSTACLE_COLUMN,kind?g_world.wood.beams[i].id:g_world.wood.columns[i].id};
            int selected=-1;if(!kind)for(size_t k=0;k<c->column_count;++k)if(c->columns[k].id==ref.id)selected=(int)k;
            if(!kind&&(pass==0)!=(selected>=0))continue;
            FsObstacleView view;
            if(!fs_obstacle_view(&g_world,&finish,&ref,&view)){c->failure_code=g_fs_diagnostic==FS_DIAGNOSTIC_CAPACITY?"CAPACITY":"RC_SOURCE_MISMATCH";return eng_fail("正式 RC 來源的投影無法求值");}
            bool face=view.rect[0]<bounds[2]&&view.rect[2]>bounds[0]&&view.rect[1]<bounds[3]&&view.rect[3]>bounds[1];
            bool timber=view.q[0]<top&&view.q[1]>t,panel=view.q[0]<t&&view.q[1]>0;
            if(selected<0){
                if(face&&(timber||panel)) /* H2_COLUMN_RC_ZERO_INTERSECTION: only zero-volume RC is skipped */
                    return framing_template_rc_unselected(c,kind,ref.id,view.rect,timber,panel,seen,in_timber);
                continue;
            }
            memcpy(c->columns[selected].rect,view.rect,sizeof view.rect);c->column_q[selected][0]=view.q[0];c->column_q[selected][1]=view.q[1];
            c->columns[selected].panel_cut=panel;seen[selected]=true;in_timber[selected]=timber;
            if(!face||(!timber&&!panel&&!(view.q[0]==top||view.q[1]==t)))
                return eng_fail("W-C1: 明選的柱與本面兩層都沒有相交；本面沒有這支獨立柱");
            if(!timber){
                c->detail="COLUMN_LAYER_SCOPE";
                snprintf(c->diagnostic,sizeof c->diagnostic,"{\"column\":\"c%u\",\"q\":[%lld,%lld],\"panelLayer\":[0,%lld],\"timberLayer\":[%lld,%lld],\"panelIntersects\":%s,\"timberIntersects\":false}",
                    ref.id,(long long)view.q[0],(long long)view.q[1],(long long)t,(long long)t,(long long)top,panel?"true":"false");
                return eng_fail("W-C1: 柱只接觸角材層或只與面材層相交；本模板尚無板材單側邊承接政策，不生成四支柱邊料");
            }
            if(view.relation!=FS_INTERIOR)return eng_fail("W-C1: 柱與外環接觸或超出，不是獨立柱；本版本只收單一矩形外環內互離的獨立柱");
        }
    }
    return true;
}
static bool framing_template_scope(FramingTemplateCall *c)
{
    const SpaceBoundarySurface *b=world_find_boundary(&g_world,c->boundary);const PlacementSurface *p=world_find_placement(&g_world,c->on);
    c->failure_code="UNSUPPORTED_SCOPE";
    if(!b||!p||p->boundary_id!=c->boundary||p->derived_fill_id)return eng_fail("需明選此邊界的一個既有普通框架來源");
    FramingTemplateExisting selected=c->reuse?framing_template_existing(c):(FramingTemplateExisting){0};
    /* A typed obstacle implies a World column/beam. Name the selected finish's
       incompatibility before the broader RC scope refusal, without relaxing it. */
    if(!b->hole_count&&b->outline.count==4&&selected.finish&&selected.finish->obstacle_count){
        c->failure_code="EXISTING_LAYOUT_MISMATCH";
        return eng_fail("明選的既有完成面含障礙物；此片只沿用無障礙的鋪排，請重新確認來源範圍");
    }
    if(c->profile->beam&&b->hole_count){
        if(c->beam_selected){c->failure_code="BEAM_COMBINATION";return eng_fail("本片不接受樑與孔的組合");}
        return eng_fail("無樑路徑只接受無孔矩形");
    }
    bool notch=c->profile->generator==FRAMING_GENERATOR_NOTCH;
    bool openings=c->profile->generator==FRAMING_GENERATOR_OPENINGS;
    if((openings?b->hole_count>1:b->hole_count!=0)||(notch?(b->outline.count!=4&&b->outline.count!=6):b->outline.count!=4)||(!c->profile->beam&&!c->rc_column&&(g_world.wood.column_count||g_world.wood.beam_count))){ /* R03_WHOLE_MAIN_SCOPE */
        if(c->rc_column)return eng_fail("獨立 RC 柱第一版只接受無孔矩形；非矩形或孔柱組合須分片處理");
        if(openings)return eng_fail(b->hole_count>1?"普通孔第一片只接受零或一個矩形真孔；多孔組合尚未支援":
            b->outline.count!=4?"普通孔第一片只接受矩形外環；L 形或其他非矩形與孔的組合尚未支援":
            "普通孔第一片不支援柱樑組合；不能忽略目前 World 的 RC 來源後生成");
        if(c->profile->generator==FRAMING_GENERATOR_RBUTT)return eng_fail(b->hole_count?"沿 RC 對接第一片不支援有孔面；本片只接受無孔矩形":
            b->outline.count!=4?"沿 RC 對接第一片不支援 L 形或其他非矩形；本片只接受無孔矩形":
            "沿 RC 對接第一片不支援柱樑組合；不能忽略目前 World 的 RC 來源後生成");
        return eng_fail(notch?"第三片只接受無孔矩形或單一角落凹口 L 形、且 World 無柱樑；U 形與多凹口尚未支援":"第一片只接受無孔矩形、且 World 無柱樑；主支不因障礙被切成多段");
    }
    if(openings){
        if(c->opening_count!=b->hole_count){c->failure_code="SCHEMA";return eng_fail("必須逐一明選目前真孔的用途，不能遺漏或憑空新增");}
        if(b->hole_count&&!framing_template_rect(&b->holes[0],c->opening_rect))return eng_fail("本片普通孔只收軸向矩形");
    }
    if(p->frame.normal.z!=1||p->frame.axis_u.z||p->frame.axis_v.z)return eng_fail("平釘天花首片只接受結構側朝上的水平框架");
    int64_t bounds[4]={INT64_MAX,INT64_MAX,INT64_MIN,INT64_MIN};
    for(size_t i=0;i<b->outline.count;++i){SurfacePoint2 q=b->outline.v[i],r=b->outline.v[(i+1)%b->outline.count];
        if(b->outline.fixity[i]!=EDGE_FIXED||(q.u!=r.u&&q.v!=r.v)||(q.u==r.u&&q.v==r.v))return eng_fail(notch?"每條輪廓邊都須為正長軸向 FIXED RC 邊":"邊界需恰四個正長軸向 FIXED RC 邊");
        if(q.u<bounds[0])bounds[0]=q.u;if(q.v<bounds[1])bounds[1]=q.v;if(q.u>bounds[2])bounds[2]=q.u;if(q.v>bounds[3])bounds[3]=q.v;
    }
    if(!notch)for(size_t i=0;i<4;++i){SurfacePoint2 q=b->outline.v[i];if((q.u!=bounds[0]&&q.u!=bounds[2])||(q.v!=bounds[1]&&q.v!=bounds[3]))return eng_fail("不是完整軸向矩形");}
    if(c->profile->beam&&c->beam_selected){
        c->failure_code="BEAM_SCOPE";
        if(c->beam.axis!=0&&c->beam.axis!=1)return eng_fail("本片只接受與牆平行的水平直樑；不接受斜樑");
        FinishSurface finish={0};finish.boundary_id=c->boundary;finish.frame=p->frame;finish.side=1;
        FinishObstacleRef ref={FS_OBSTACLE_BEAM,c->beam_id};FsObstacleView view;
        if(!fs_obstacle_view(&g_world,&finish,&ref,&view)){c->failure_code="BEAM_SOURCE";return eng_fail("正式樑的投影或座標無法求值");}
        memcpy(c->beam_rect,view.rect,sizeof c->beam_rect);memcpy(c->beam_q,view.q,sizeof c->beam_q);
        int axis=(c->beam.axis?p->frame.axis_u.y:p->frame.axis_u.x)?0:1,cross=1-axis;
        if(view.relation!=FS_INTERIOR||view.rect[axis]>bounds[axis]||view.rect[axis+2]<bounds[axis+2]||
           view.rect[cross]<=bounds[cross]||view.rect[cross+2]>=bounds[cross+2])
            return eng_fail("本片需單樑貫穿整個房間，且兩側都留在房間內；短樑、貼牆樑及斜樑另片");
        c->failure_code="UNSUPPORTED_SCOPE";
    }
    for(size_t i=0;i<g_world.wood.grid_applications.count;++i)if(g_world.wood.grid_applications.items[i].placement_id==c->on)return eng_fail("來源面已有主格；不覆寫或猜測替換");
    for(size_t i=0;i<g_world.wood.timber_count;++i)if(g_world.wood.timbers[i].placed&&g_world.wood.anchors[i].placement_id==c->on)return eng_fail("來源面已有角材；第一片不重排既有正式物件");
    if(c->reuse&&!framing_template_reuse_check(c,p,bounds,&selected))return false;
    if(!c->reuse)for(size_t i=0;i<g_world.wood.finish_surfaces.count;++i)if(g_world.wood.finish_surfaces.items[i].boundary_id==c->boundary)
        return eng_fail("邊界已有完成面或已生成骨架；第一片不在另一宿主重複排同一邊界");
    if(c->rc_column&&!framing_template_rc_scope(c,p,bounds))return false;
    if(notch){
        int64_t points[6][2];GeoQuantity threshold;
        for(size_t i=0;i<b->outline.count;++i){points[i][0]=b->outline.v[i].u;points[i][1]=b->outline.v[i].v;}
        if(!parameter_value(&g_world,c->threshold,&threshold))return eng_fail(g_parameter_error);
        bool built=wood_notch_build(points,b->outline.count,&c->parameters,threshold.num,threshold.den,&c->notch);
        c->plan=c->notch.base;
        if(!built){c->failure_code=c->plan.code;return eng_fail(c->plan.reason);}
        return true;
    }
    if(c->profile->generator==FRAMING_GENERATOR_RBUTT){
        GeoQuantity threshold;if(!parameter_value(&g_world,c->threshold,&threshold))return eng_fail(g_parameter_error);
        if(!wood_flat_rbutt_build(bounds,&c->parameters,threshold.num,threshold.den,&c->plan,c->main_shifts)){
            c->failure_code=c->plan.code;return eng_fail(c->plan.reason);
        }
        return true;
    }
    GeoQuantity x;if(!parameter_value(&g_world,c->threshold,&x))return eng_fail(g_parameter_error);
    bool built=false;
    switch(c->profile->generator){
    case FRAMING_GENERATOR_OPENINGS:built=wood_flat_openings_build(bounds,&c->parameters,c->opening_rect,c->opening_kind,x.num,x.den,&c->plan);break;
    case FRAMING_GENERATOR_COMMON:built=wood_flat_build(bounds,&c->parameters,&c->plan);break;
    case FRAMING_GENERATOR_FIXED_JIG:built=wood_flat_jig_build(bounds,&c->parameters,&c->plan);break;
    case FRAMING_GENERATOR_COLUMN:built=wood_flat_rc_column_build(bounds,c->columns,c->column_count,&c->parameters,c->x,&c->plan,&c->rc);
        if(!built&&!strcmp(c->plan.code,"MAIN_COLUMN_CONFLICT")){c->rc_deferred=true;built=true;} /* W-C4 diagnostics need the candidate fill/host/grid keys */
        else if(!built&&!strcmp(c->plan.code,"COLUMN_EDGE_NO_ROOM")){ /* N6 / W-C6: the wall side's typed source is an R41 outer-ring key of the candidate host */
            for(size_t i=0;i<c->rc.issue_count;++i)if(c->rc.issues[i].other_kind==WOOD_RC_OTHER_WALL||c->rc.issues[i].other_kind==WOOD_RC_OTHER_BOUNDARY){c->rc_deferred=true;built=true;break;}
        }
        break;
    case FRAMING_GENERATOR_NOTCH:case FRAMING_GENERATOR_RBUTT:
        c->failure_code="UNSUPPORTED_TEMPLATE";return eng_fail("此配方身分已登記，但本片尚未啟用其生成器");
    }
    if(!built){c->failure_code=c->plan.code;if(c->rc_column){c->detail=c->rc.detail;framing_template_rc_diagnostic(c,NULL);}return eng_fail(c->plan.reason);}
    if(c->rc_deferred)return true;
    /* Existing oracle's R-butt can relocate a near-wall center. That policy
     * differs from this immutable from-fill center; reject the computed case. */
    int a=1-c->parameters.length_axis;Coord w=c->parameters.width,gl=c->parameters.gap/2,gu=c->parameters.gap-gl;
    Coord lh=w/2,hh=w-lh;
    for(size_t i=0;i<c->plan.seam_count[a];++i){Coord center=c->plan.seams[a][i],left=center-lh-bounds[a]-w,right=bounds[a+2]-w-center-hh;
        if((left>0&&wood_flat_width_enough(hh-gu-left,x.num,x.den))||(right>0&&wood_flat_width_enough(lh-gl-right,x.num,x.den))){c->failure_code="POLICY_RULE_CONFLICT";return eng_fail("此縫在舊 R-butt 會移主支中心；目前共同域不接受不同位置");}
    }
    return true;
}
static bool framing_template_operation(World *w,const char *text)
{
    GeoJson j;if(!app_json_parse_n(&j,text,strlen(text))){eng_fail(j.error);geo_json_free(&j);return false;}
    bool ok=fs_operation(w,&j,0);geo_json_free(&j);return ok;
}
static const char *framing_template_axis(Vector3 axis)
{return axis.x>0?"+X":axis.x<0?"-X":axis.y>0?"+Y":axis.y<0?"-Y":axis.z>0?"+Z":"-Z";}
static bool framing_template_line(World *w,char *text)
{
    char *tokens[64];int n=split_tokens(text,tokens,64);if(!n)return false;
    if(!strcmp(tokens[0],"grid"))return apply_grid_line("framing-template",1,tokens,n,w);
    if(!strcmp(tokens[0],"guide"))return apply_guide_line("framing-template",1,tokens,n,w);
    if(!strcmp(tokens[0],"timber"))return apply_timber_line("framing-template",1,tokens,n,w);
    if(!strcmp(tokens[0],"spec"))return apply_spec_line("framing-template",1,tokens,n,w);
    if(!strcmp(tokens[0],"place")){
        TimberAnchor a;int i;if(!reference_place_parse("framing-template",1,tokens,n,w,&a,&i))return false;
        if(w->app.next_order==UINT64_MAX)return eng_fail("CAPACITY: placement order exhausted");
        a.order=++w->app.next_order;w->wood.anchors[i]=a;w->wood.timbers[i].placed=true;return true;
    }
    return false;
}
static int framing_template_edge(const SpaceBoundarySurface *b,int axis,Coord value)
{
    for(size_t i=0;i<b->outline.count;++i){SurfacePoint2 a=b->outline.v[i],z=b->outline.v[(i+1)%b->outline.count];
        if((axis?a.v:a.u)==value&&(axis?z.v:z.u)==value)return (int)i;}
    return -1;
}
static bool framing_template_edge_key(const World *w,uint32_t host,int edge,char text[256])
{
    const PlacementSurface *p=world_find_placement(w,host);char key[96];
    if(!p||edge<0||!dp_edge_key(w,p,0,-1,(size_t)edge,key,sizeof key))return false;
    size_t n=strlen(key);if(n>115)return false;memcpy(text,"key-hex:",8);
    for(size_t i=0;i<n;++i)snprintf(text+8+2*i,3,"%02x",(unsigned char)key[i]);return true;
}
static int64_t framing_template_k(const FramingTemplateCall *c,int axis,Coord coordinate)
{return (coordinate-c->plan.origin[axis]-c->parameters.panel[axis]-c->parameters.gap/2)/(c->parameters.panel[axis]+c->parameters.gap);}
static bool framing_template_beam_plan(const World *w,FramingTemplateCall *c)
{
    const PlacementSurface *host=world_find_placement(w,c->host);
    const PanelFill *fill=pf_find(w,c->fill);PfLayout layout={0};
    if(!host||!fill||!pf_values(w,fill,&layout))return eng_fail("R41: 無法求得明選完成面的板厚與木層");
    Coord t=layout.t;pf_free(&layout);
    if(c->beam_selected){
        c->beam_panel=c->beam_q[0]<t&&c->beam_q[1]>0;
        c->beam_timber=c->beam_q[0]<t+c->parameters.depth&&c->beam_q[1]>t;
        if(c->beam_panel!=c->beam_timber){ /* W7_SEPARATE_LAYER_GATE */
            char message[256];const PlacementSurface *source=world_find_placement(w,c->on);
            snprintf(message,sizeof message,"板層與角材層的樑裁切不同，本片拒絕；完成面 %lld、板厚 %lld、角材高 %lld、樑底 %lld mm；樑下水平面最高可明設 %lld mm，未自動降高",
                (long long)source->frame.origin.z,(long long)t,(long long)c->parameters.depth,(long long)c->beam.z_lo,
                (long long)(c->beam.z_lo-t-c->parameters.depth));
            c->failure_code="BEAM_LAYER_MISMATCH";return eng_fail(message);
        }
    }
    { /* W7_UNSELECTED_RC_SCOPE: D41 不把未列入者猜入障礙集合；本片範圍因此只接受
       * 未列入的 D13／D14 依 R41 開區間判式與 int(F) 及板層或角材層皆無正體積交集，
       * 否則整面拒絕，不產生穿過未選 RC 的角材（/2 的 R03_WHOLE_MAIN_SCOPE 之 /7 收窄版）。 */
        const PlacementSurface *source=world_find_placement(w,c->on);
        FinishSurface finish={0};finish.boundary_id=c->boundary;finish.frame=source->frame;finish.side=1;
        const SpaceBoundarySurface *room=world_find_boundary(w,c->boundary);
        if(!room||room->hole_count||room->outline.count!=4){c->failure_code="BEAM_NATIVE_DOMAIN";return eng_fail("本片的 F 必須是完整無孔矩形");}
        Coord face[4]={room->outline.v[0].u,room->outline.v[0].v,room->outline.v[0].u,room->outline.v[0].v};
        for(size_t i=1;i<4;++i){SurfacePoint2 q=room->outline.v[i];
            if(q.u<face[0])face[0]=q.u;if(q.v<face[1])face[1]=q.v;if(q.u>face[2])face[2]=q.u;if(q.v>face[3])face[3]=q.v;}
        for(int kind=0;kind<2;++kind){
            size_t n=kind==FS_OBSTACLE_BEAM?w->wood.beam_count:w->wood.column_count;
            for(size_t i=0;i<n;++i){
                uint32_t id=kind==FS_OBSTACLE_BEAM?w->wood.beams[i].id:w->wood.columns[i].id;
                if(kind==FS_OBSTACLE_BEAM&&c->beam_selected&&id==c->beam_id)continue;
                FinishObstacleRef ref={(uint32_t)kind,id};FsObstacleView view;
                { /* W7_UNSELECTED_RC_SEPARATE_FIRST: F 是完整無孔軸向矩形、RC 是軸向盒，兩者在本框架下
                   * 都是精確整數區間。與 F 的包圍矩形或兩層合併區間 [0,t+h] 嚴格分離（連接觸都沒有）者，
                   * 必然沒有正體積交集，不影響本次結果；先排除它，不因它在本框架下的局部座標超出 D1 而
                   * 拒絕整面。接觸與相交者仍交給下面的 R41 求值與開區間判式決定。 */
                    Coord lo[3],hi[3],pu[2],pv[2],pn[2];
                    if(!fs_obstacle_box(w,&ref,lo,hi)){c->failure_code="BEAM_SOURCE";return eng_fail("未明選的 RC 來源不存在");}
                    geo_aabb_project_interval(lo,hi,source->frame.origin,source->frame.axis_u,pu);
                    geo_aabb_project_interval(lo,hi,source->frame.origin,source->frame.axis_v,pv);
                    geo_aabb_project_interval(lo,hi,source->frame.origin,source->frame.normal,pn);
                    if(pn[0]>t+c->parameters.depth||pn[1]<0||pu[0]>face[2]||pu[1]<face[0]||pv[0]>face[3]||pv[1]<face[1])continue;
                }
                if(!fs_obstacle_view(w,&finish,&ref,&view)){
                    c->failure_code=g_fs_diagnostic==FS_DIAGNOSTIC_CAPACITY?"CAPACITY":"BEAM_SOURCE";
                    return eng_fail("未明選的 RC 投影或座標無法求值");
                }
                if(view.relation==FS_INTERIOR&&view.q[0]<t+c->parameters.depth&&view.q[1]>0){
                    char message[256];
                    snprintf(message,sizeof message,"未明選的 %c%u 與本完成面的板層或角材層相交；本片不把它猜入障礙，也不讓角材穿過，請明選或改用其他範圍",
                        kind==FS_OBSTACLE_BEAM?'b':'c',(unsigned)id);
                    c->failure_code="BEAM_UNSELECTED_RC";return eng_fail(message);
                }
            }
        }
    }
    size_t expected=c->beam_timber?2:1;
    if(host->component_count!=expected||host->component_count>2){c->failure_code="BEAM_NATIVE_DOMAIN";return eng_fail("R41 原生分層結果不在本片的一或二個矩形範圍");}
    c->component_count=host->component_count;
    for(size_t k=0;k<c->component_count;++k){
        const SpaceBoundarySurface *b=&host->components[k];int64_t *r=c->components[k];
        r[0]=r[1]=INT64_MAX;r[2]=r[3]=INT64_MIN;
        if(b->hole_count||b->outline.count!=4){c->failure_code="BEAM_NATIVE_DOMAIN";return eng_fail("R41 分量不是完整無孔矩形");}
        for(size_t i=0;i<4;++i){SurfacePoint2 q=b->outline.v[i],z=b->outline.v[(i+1)%4];
            if(b->outline.fixity[i]!=EDGE_FIXED||(q.u!=z.u&&q.v!=z.v)){c->failure_code="BEAM_NATIVE_DOMAIN";return eng_fail("R41 分量需要四個軸向 FIXED 邊");}
            if(q.u<r[0])r[0]=q.u;if(q.v<r[1])r[1]=q.v;if(q.u>r[2])r[2]=q.u;if(q.v>r[3])r[3]=q.v;
        }
        for(size_t i=0;i<4;++i){SurfacePoint2 q=b->outline.v[i];
            if((q.u!=r[0]&&q.u!=r[2])||(q.v!=r[1]&&q.v!=r[3])){c->failure_code="BEAM_NATIVE_DOMAIN";return eng_fail("R41 分量不是完整矩形");}
        }
    }
    int64_t bounds[4];memcpy(bounds,c->plan.bounds,sizeof bounds);
    if(!wood_flat_beam_components(bounds,&c->parameters,c->components,c->component_count,&c->plan)){
        c->failure_code=c->plan.code;return eng_fail(c->plan.reason);
    }
    return true;
}
static bool framing_template_beam_edge_key(const World *w,uint32_t host,const WoodFlatMember *m,
                                          int normal_axis,Coord at,char text[256],bool *positive)
{
    const PlacementSurface *p=world_find_placement(w,host);int along=1-normal_axis;bool found=false;
    if(!p)return eng_fail("R41: missing derived host");
    for(size_t c=0;c<p->component_count;++c){const SpaceBoundarySurface *b=&p->components[c];
        for(size_t e=0;e<b->outline.count;++e){SurfacePoint2 a=b->outline.v[e],z=b->outline.v[(e+1)%b->outline.count];
            Coord av=normal_axis?a.v:a.u,zv=normal_axis?z.v:z.u,x=along?a.v:a.u,y=along?z.v:z.u;
            Coord lo=x<y?x:y,hi=x>y?x:y;
            if(av!=at||zv!=at||m->rect[along]<lo||m->rect[along+2]>hi||b->outline.fixity[e]!=EDGE_FIXED)continue;
            if(found)return eng_fail("R41: ambiguous component edge");
            char key[96];if(!dp_edge_key(w,p,c,-1,e,key,sizeof key))return eng_fail("R41: full persistent component edge key unavailable");
            size_t n=strlen(key);if(n>115)return eng_fail("R41: component edge key exceeds placement token capacity");
            memcpy(text,"key-hex:",8);for(size_t i=0;i<n;++i)snprintf(text+8+2*i,3,"%02x",(unsigned char)key[i]);
            if(positive)*positive=y>x;found=true;
        }
    }
    return found?true:eng_fail("R41: member has no unique complete FIXED component edge");
}
/* H stages the generator's new named marks in their original order. The
 * ordinary path keeps each parser's full validation; only the bounded batch
 * below lends this helper a deferred scope. No flag escapes this call. */
static bool framing_template_marks_stage(World *w,FramingTemplateCall *c,bool defer)
{
    char text[4096];bool ok=true,previous_deferred=g_reference_validation_deferred;
    g_reference_validation_deferred=defer; /* X7_MARKS_DEFER_SCOPE */
    for(size_t k=0;k<c->plan.mark_count&&ok;++k){
        WORLD_NEXT_ID(c->guides[k],geo_guides_values(&w->geo.guide_lines),geo_guides_count(&w->geo.guide_lines),false);
        int b=c->parameters.length_axis;bool anchored=false;
        for(size_t q=0;q<c->plan.seam_count[b];++q)if(c->plan.seams[b][q]==c->plan.mark_anchor[k])anchored=true;
        /* D6a accepts references, never naked numeric offsets. These ordinary
         * D6b sources preserve each accepted mark's fixed construction input;
         * the grid term stays live, without rerunning the template on load. */
        char name[64];unsigned suffix=0;
        do{snprintf(name,sizeof name,"r03_mark_%u_%u",c->guides[k],suffix++);}while(geo_named_values_find(&w->geo.named_values,name)&&suffix);
        if(!suffix){ok=eng_fail("CAPACITY: no unclaimed mark source name");break;}
        snprintf(text,sizeof text,"spec %s %lld",name,(long long)(anchored?c->plan.mark_delta[k]:c->plan.marks[k]));
        if(!(ok=framing_template_line(w,text)))break;
        if(anchored)snprintf(text,sizeof text,"guide %u %u %c grid:%u:%c:%lld+spec:%s",c->guides[k],c->host,b?'u':'v',c->grid,b?'v':'u',(long long)framing_template_k(c,b,c->plan.mark_anchor[k]),name);
        else snprintf(text,sizeof text,"guide %u %u %c spec:%s",c->guides[k],c->host,b?'u':'v',name);
        ok=framing_template_line(w,text);
    }
    g_reference_validation_deferred=previous_deferred;
    return ok;
}
static bool framing_template_marks(World *w,FramingTemplateCall *c)
{
    AppWorldCandidate *candidate=g_active_app_candidate;
    bool previous_deferred=g_reference_validation_deferred;
    if(c->profile->beam||!c->plan.mark_count||previous_deferred||g_reference_active||!candidate||
       w!=&candidate->after||geo_candidate_state(app_candidate_core(candidate->control))!=GEO_CANDIDATE_EVALUATING)
        return framing_template_marks_stage(w,c,previous_deferred); /* X7_MARKS_BATCH_SCOPE */
    /* Repeat planning has candidate-only reports and retired identities outside
     * World. Retain its ordinary per-line path rather than snapshotting or
     * reusing those operation facts in this narrow marks optimization. */
    for(size_t i=0;i<w->wood.assembly.instance_count;++i)
        if(w->wood.assembly.instances[i].bay_repeat)return framing_template_marks_stage(w,c,previous_deferred);
    WorldSnapshot snapshot={NULL};World *checkpoint=world_snapshot_take(&snapshot,w);
    if(!checkpoint)return framing_template_marks_stage(w,c,previous_deferred); /* X7_MARKS_SNAPSHOT_FALLBACK */
    char scene_error_before[sizeof g_scene_last_error],revalidate_error_before[sizeof g_revalidate_error];
    char engineering_error_before[sizeof g_engineering_error],parameter_error_before[sizeof g_parameter_error];
    char rule_error_before[sizeof g_rule_reference_error];
    memcpy(scene_error_before,g_scene_last_error,sizeof scene_error_before);
    memcpy(revalidate_error_before,g_revalidate_error,sizeof revalidate_error_before);
    memcpy(engineering_error_before,g_engineering_error,sizeof engineering_error_before);
    memcpy(parameter_error_before,g_parameter_error,sizeof parameter_error_before);
    memcpy(rule_error_before,g_rule_reference_error,sizeof rule_error_before);
    size_t issues_before=g_reference_issue_count;
    ParameterRef dimension_error_before=g_parameter_dimension_error;
    AsmDiagnostic assembly_diagnostic_before=g_asm_diagnostic;
    FsDiagnosticKind finish_diagnostic_before=g_fs_diagnostic;
    bool previous_muted=g_scene_error_muted;
    g_scene_error_muted=true; /* X7_MARKS_MUTED_ATTEMPT */
    bool ok=framing_template_marks_stage(w,c,true);
    if(ok)ok=world_revalidate(w); /* X7_MARKS_COMPLETE_VALIDATION */
    if(ok){g_scene_error_muted=previous_muted;world_snapshot_release(&snapshot);return true;}
    /* Failed speculative providers must not observe the restored definitions.
     * The replay will construct a fresh graph by its ordinary full validation. */
    GeoEvalContext *sources=geo_candidate_sources(app_candidate_core(candidate->control));
    app_candidate_set_evaluation_state(candidate->control,NULL,NULL);
    bool reset=sources&&geo_eval_reset(sources); /* X7_MARKS_SOURCE_RESET */
    memcpy(w,checkpoint,sizeof *w); /* X7_MARKS_WORLD_ROLLBACK */
    g_validated_target=NULL;
    memcpy(g_scene_last_error,scene_error_before,sizeof scene_error_before);
    memcpy(g_revalidate_error,revalidate_error_before,sizeof revalidate_error_before);
    memcpy(g_engineering_error,engineering_error_before,sizeof engineering_error_before);
    memcpy(g_parameter_error,parameter_error_before,sizeof parameter_error_before);
    memcpy(g_rule_reference_error,rule_error_before,sizeof rule_error_before);
    g_reference_issue_count=issues_before; /* X7_MARKS_DIAGNOSTIC_RESTORE */
    g_parameter_dimension_error=dimension_error_before;g_asm_diagnostic=assembly_diagnostic_before;g_fs_diagnostic=finish_diagnostic_before;
    g_scene_error_muted=previous_muted;
    world_snapshot_release(&snapshot);
    if(!reset)return eng_fail("I8: framing mark source reset failed; candidate unchanged");
    return framing_template_marks_stage(w,c,previous_deferred); /* X7_MARKS_FALLBACK_REPLAY */
}
/* Derived rings may rotate their first vertex. Match the entire source edge,
 * not its old array index or a supporting infinite line. */
static bool framing_template_notch_edge(const World *w,uint32_t host,const SpaceBoundarySurface *boundary,int edge,char key[256],bool *positive)
{
    const PlacementSurface *p=world_find_placement(w,host);
    if(!p||p->component_count!=1||edge<0||(size_t)edge>=boundary->outline.count)return false;
    SurfacePoint2 a=boundary->outline.v[edge],b=boundary->outline.v[(edge+1)%boundary->outline.count];
    const PolygonLoop2 *ring=&p->components[0].outline;int match=-1;
    for(size_t i=0;i<ring->count;++i){SurfacePoint2 q=ring->v[i],r=ring->v[(i+1)%ring->count];
        bool same=(a.u==q.u&&a.v==q.v&&b.u==r.u&&b.v==r.v)||(a.u==r.u&&a.v==r.v&&b.u==q.u&&b.v==q.v);
        if(same){if(match>=0)return false;match=(int)i;}}
    if(match<0||!framing_template_edge_key(w,host,match,key))return false;
    if(positive){SurfacePoint2 q=ring->v[match],r=ring->v[(match+1)%ring->count];*positive=q.u==r.u?r.v>q.v:r.u>q.u;}
    return true;
}
static bool framing_template_notch_member(World *w,FramingTemplateCall *c,size_t k,const SpaceBoundarySurface *boundary)
{
    const WoodFlatMember *m=&c->plan.members[k];const WoodNotchSource *s=&c->notch.source[k];
    const char *roles[]={"boundary","primary","secondary","custom"};
    char text[4096],anchor[256],stops[2][256];bool positive=true;int axis=m->axis,cross=1-axis;
    if(s->role<0||s->role>3)return eng_fail("R03B: invalid candidate role");
    WORLD_NEXT_ID(c->ids[k],w->wood.timbers,w->wood.timber_count,false);
    if(s->role==3)snprintf(text,sizeof text,"timber %u %lld %lld role custom priority %d",c->ids[k],(long long)c->parameters.width,(long long)c->parameters.depth,s->priority);
    else snprintf(text,sizeof text,"timber %u %lld %lld role %s",c->ids[k],(long long)c->parameters.width,(long long)c->parameters.depth,roles[s->role]);
    if(!framing_template_line(w,text))return false;
    if(s->anchor_edge>=0){
        if((size_t)s->anchor_edge>=boundary->outline.count)return eng_fail("R03B: candidate edge is outside source ring");
        char key[256];if(!framing_template_notch_edge(w,c->host,boundary,s->anchor_edge,key,&positive))return eng_fail("R03B: exact derived edge is unavailable");
        snprintf(anchor,sizeof anchor,"at-face %.240s",key);
    }else if(m->kind==3){
        size_t mark=0;while(mark<c->plan.mark_count&&c->plan.marks[mark]!=m->center)++mark;
        if(mark==c->plan.mark_count)return eng_fail("R03B: accepted jig mark has no source");
        snprintf(anchor,sizeof anchor,"at-line guide %u",c->guides[mark]);
    }else snprintf(anchor,sizeof anchor,"at-line grid %u %c %lld",c->grid,cross?'v':'u',(long long)framing_template_k(c,cross,m->center));
    for(int end=0;end<2;++end){
        int index=s->stop_index[end];
        if(s->stop_kind[end]==0){
            if(!framing_template_notch_edge(w,c->host,boundary,index,stops[end],NULL))return eng_fail("R03B: candidate wall stop has no exact edge source");
        }else if(s->stop_kind[end]==1){
            if(index<0||(size_t)index>=c->plan.count||!c->notch_placed[index])return eng_fail("R03B: candidate stops must precede their user");
            snprintf(stops[end],sizeof stops[end],"t%u",c->ids[index]);
        }else return eng_fail("R03B: candidate stop kind is invalid");
    }
    snprintf(text,sizeof text,"place %u on %u %s between %s %s %c%c +n",c->ids[k],c->host,anchor,stops[0],stops[1],positive?'+':'-',axis?'v':'u');
    bool ok=framing_template_line(w,text);if(ok)c->notch_placed[k]=true;return ok;
}
static bool framing_template_opening_guide(World *w,const FramingTemplateCall *c,const WoodFlatMember *m,uint32_t *id)
{
    const PlacementSurface *host=world_find_placement(w,c->host);int cross=1-m->axis;char key[128],hex[256],text[1024],name[64];
    if(!host||host->component_count!=1||host->components[0].hole_count!=1)return eng_fail("R03Q: missing unique derived opening source");
    const PolygonLoop2 *loop=&host->components[0].holes[0];int edge=-1;Coord face=0;
    /* Select the actual derived edge at the corresponding original hole face.
     * Its persistent R41 key is stored in the guide. No numeric coordinate is
     * saved as an alternative hole or detached generated result. */
    for(size_t i=0;i<loop->count;++i){SurfacePoint2 p=loop->v[i],q=loop->v[(i+1)%loop->count];Coord a=cross?p.v:p.u,b=cross?q.v:q.u;
        if(a!=b)continue;
        if((a==c->opening_rect[cross]&&m->rect[cross+2]==a)||(a==c->opening_rect[cross+2]&&m->rect[cross]==a)){edge=(int)i;face=a;break;}
    }
    if(edge<0||!dp_edge_key(w,host,0,0,(size_t)edge,key,sizeof key))return eng_fail("R03Q: opening frame has no real derived edge key");
    size_t n=strlen(key);if(n*2+1>sizeof hex)return eng_fail("CAPACITY: opening edge key too long");
    for(size_t i=0;i<n;++i)snprintf(hex+2*i,3,"%02x",(unsigned char)key[i]);
    WORLD_NEXT_ID(*id,geo_guides_values(&w->geo.guide_lines),geo_guides_count(&w->geo.guide_lines),false);
    unsigned suffix=0;do{snprintf(name,sizeof name,"r03_opening_%u_%u",*id,suffix++);}while(geo_named_values_find(&w->geo.named_values,name)&&suffix);
    if(!suffix)return eng_fail("CAPACITY: opening offset source name exhausted");
    snprintf(text,sizeof text,"spec %s %lld",name,(long long)(m->center-face));
    if(!framing_template_line(w,text))return false;
    snprintf(text,sizeof text,"guide %u %u %c edge-key:%s:%c+spec:%s",*id,c->host,m->axis?'v':'u',hex,cross?'v':'u',name);
    return framing_template_line(w,text); /* R03Q_REAL_HOLE_SOURCE */
}
/* H2/W8 shared stages are extracted from the preceding single-face source.
 * All shape-specific generation, immutable policies and final checks remain.
 * Batch admission (framing_template_batch_bridge.inc) independently permits
 * only flat-ceiling/1 and /2. */
static bool framing_template_put_host(World *w,FramingTemplateCall *c)
{
    const PlacementSurface *source=world_find_placement(c->before,c->on);
    char text[4096];
    WORLD_NEXT_ID(c->finish,w->wood.finish_surfaces.items,w->wood.finish_surfaces.count,false);
    WORLD_NEXT_ID(c->fill,w->wood.finish_surfaces.fills,w->wood.finish_surfaces.fill_count,false);
    WORLD_NEXT_ID_AT(c->host,world_placement_at(w,i_),world_placement_count(w),false);
    char obstacles[32*WOOD_RC_COLUMNS_MAX]="";if(c->beam_selected)snprintf(obstacles,sizeof obstacles,"\"b%u\"",c->beam_id);
    if(c->rc_column){uint32_t ids[WOOD_RC_COLUMNS_MAX];size_t used=0;for(size_t k=0;k<c->column_count;++k){size_t at=k;ids[k]=c->columns[k].id;while(at&&ids[at-1]>ids[at]){uint32_t t=ids[at];ids[at]=ids[at-1];ids[at-1]=t;--at;}}
        for(size_t k=0;k<c->column_count;++k){int r=snprintf(obstacles+used,sizeof obstacles-used,"%s\"c%u\"",k?",":"",ids[k]);if(r>0)used+=(size_t)r;}} /* D41 obstacle set: exactly the selected typed columns, R41 order */
    snprintf(text,sizeof text,"{\"op\":\"put-finish-surface\",\"value\":{\"id\":%u,\"name\":\"R03 ceiling\",\"boundaryId\":%u,\"frame\":{\"origin\":[%lld,%lld,%lld],\"U\":\"%s\",\"V\":\"%s\",\"N\":\"%s\"},\"structureSide\":1,\"obstacles\":[%s]}}",
        c->finish,c->boundary,(long long)source->frame.origin.x,(long long)source->frame.origin.y,(long long)source->frame.origin.z,framing_template_axis(source->frame.axis_u),framing_template_axis(source->frame.axis_v),framing_template_axis(source->frame.normal),obstacles);
    if(!framing_template_operation(w,text))return false;
    snprintf(text,sizeof text,"{\"op\":\"put-panel-fill\",\"value\":{\"id\":%u,\"finishSurfaceId\":%u,\"panel\":{\"id\":\"%s\",\"version\":%u},\"lengthAlong\":\"%c\",\"origin\":[%lld,%lld],\"gap\":%lld,\"pattern\":\"straight\",\"threshold\":{\"parameterId\":%u,\"fieldId\":%u}}}",
        c->fill,c->finish,c->panel.id,c->panel.version,c->parameters.length_axis?'v':'u',(long long)c->plan.origin[0],(long long)c->plan.origin[1],(long long)c->parameters.gap,c->threshold.parameter_id,c->threshold.field_id);
    if(!framing_template_operation(w,text))return false;
    snprintf(text,sizeof text,"{\"op\":\"put-derived-placement\",\"value\":{\"id\":%u,\"fillId\":%u,\"h\":%lld}}",c->host,c->fill,(long long)c->parameters.depth);
    return framing_template_operation(w,text);
}
static bool framing_template_put_grid(World *w,FramingTemplateCall *c,bool staged)
{
    if(c->reuse)return true;
    WORLD_NEXT_ID(c->grid,w->wood.grid_applications.items,w->wood.grid_applications.count,false);
    if(staged){ /* W8: bounded batch stage; the whole batch is revalidated after all grids/marks. */
        WoodGridContext context=app_grid_context(w);char error[256]="";
        ReferenceGrid grid={0};grid.id=c->grid;grid.placement_id=c->host;grid.fill_id=c->fill;
        grid.main_along=c->parameters.length_axis?2:1;
        return wood_grid_apply_fill(&context,&grid,error,sizeof error)||eng_fail(error);
    }
    char text[128];snprintf(text,sizeof text,"grid %u on %u from-fill %u main-along %c",c->grid,c->host,c->fill,c->parameters.length_axis?'v':'u');
    return framing_template_line(w,text);
}
static bool framing_template_put_marks(World *w,FramingTemplateCall *c)
{
    char text[4096];bool ok=true;int main_cross=1-c->parameters.length_axis;
    if(!(ok=framing_template_marks(w,c)))goto done; /* stack site kept for the X7 observer */
    for(size_t k=0;k<c->plan.seam_count[main_cross]&&ok;++k)if(c->main_shifts[k]){
        WORLD_NEXT_ID(c->main_guides[k],geo_guides_values(&w->geo.guide_lines),geo_guides_count(&w->geo.guide_lines),false);
        char name[64];unsigned suffix=0;
        do{snprintf(name,sizeof name,"r03_butt_%u_%u",c->main_guides[k],suffix++);}while(geo_named_values_find(&w->geo.named_values,name)&&suffix);
        if(!suffix){ok=eng_fail("CAPACITY: no unclaimed R-butt source name");break;}
        snprintf(text,sizeof text,"spec %s %lld",name,(long long)c->main_shifts[k]);
        if(!(ok=framing_template_line(w,text)))break;
        /* The selected offset is an ordinary named definition. Its grid
         * source is the original signed seam key, never the shifted center. */
        snprintf(text,sizeof text,"guide %u %u %c grid:%u:%c:%lld+spec:%s",c->main_guides[k],c->host,main_cross?'u':'v',c->grid,main_cross?'v':'u',
            (long long)framing_template_k(c,main_cross,c->plan.seams[main_cross][k]),name); /* R03R_LIVE_ORIGINAL_SEAM */
        ok=framing_template_line(w,text);
    }
done:
    return ok;
}
/* B13 / W-C1: a column side is found by its R41 full source key — exactly one
 * source "c<id>:<side>", segment 0 of total 1 — never by name, bbox or position. */
static bool framing_template_column_edge(const World *w,const FramingTemplateCall *c,size_t k,char out[256],bool *positive)
{
    const PlacementSurface *p=world_find_placement(w,c->host);size_t matches=0;char key[256],want[96];
    if(!p||!p->derived_fill_id)return eng_fail("X5: 柱側來源需正式 R41 衍生宿主");
    int column=c->rc.member_column[k],side=c->rc.member_side[k];
    if(column<0||side<0)return eng_fail("X5: 柱邊料缺少柱與側別");
    snprintf(want,sizeof want,"[[\"c%u:%s\",0,1]]",c->columns[column].id,wood_rc_side_names[side]);
    for(size_t component=0;component<p->component_count;++component){const SpaceBoundarySurface *region=&p->components[component];
        for(size_t hole=0;hole<region->hole_count;++hole){const PolygonLoop2 *loop=&region->holes[hole];
            for(size_t edge=0;edge<loop->count;++edge){
                if(!dp_edge_key(w,p,component,(int)hole,edge,key,sizeof key))return eng_fail("X5: 柱側來源 R41 key 無法重算");
                if(strcmp(key,want))continue;
                int resolved_hole,resolved_edge;if(!dp_edge_resolve(w,p,key,&resolved_hole,&resolved_edge))return eng_fail("X5: 柱側來源 R41 key 不唯一");
                SurfacePoint2 a=loop->v[edge],z=loop->v[(edge+1)%loop->count];int axis=c->plan.members[k].axis;
                ++matches;*positive=(axis?z.v:z.u)>(axis?a.v:a.u);size_t n=strlen(key);if(n>115)return eng_fail("X5: 柱側來源 R41 key 超過端擋欄位容量");
                memcpy(out,"key-hex:",8);for(size_t i=0;i<n;++i)snprintf(out+8+2*i,3,"%02x",(unsigned char)key[i]);
            }
        }
    }
    return matches==1||eng_fail("X5: 本次柱側需恰一條 R41 完整來源鍵（段號 0、總段數 1）的衍生孔邊");
}
static bool framing_template_rc_outer_key(const World *w,const FramingTemplateCall *c,int cross,Coord value,char out[256],bool *positive)
{
    const PlacementSurface *p=world_find_placement(w,c->host);size_t matches=0;int axis=1-cross;char key[256];
    if(!p||p->component_count!=1)return eng_fail("X5: 柱片需一個完整衍生分量");
    const PolygonLoop2 *loop=&p->components[0].outline;
    /* Derived R41 loops may rotate their starting edge or normalize winding.
     * Resolve the actual full segment, never reuse the source edge index. */
    for(size_t edge=0;edge<loop->count;++edge){SurfacePoint2 a=loop->v[edge],z=loop->v[(edge+1)%loop->count];
        Coord aa=axis?a.v:a.u,za=axis?z.v:z.u,ac=cross?a.v:a.u,zc=cross?z.v:z.u;
        if(ac!=value||zc!=value||((aa<za?aa:za)!=c->plan.bounds[axis])||((aa>za?aa:za)!=c->plan.bounds[axis+2]))continue;
        int hole,resolved_edge;
        if(!dp_edge_key(w,p,0,-1,edge,key,sizeof key)||!dp_edge_resolve(w,p,key,&hole,&resolved_edge))return eng_fail("X5: 真外環來源鍵不唯一");
        ++matches;if(positive)*positive=za>aa;size_t n=strlen(key);if(n>115)return eng_fail("X5: 真外環來源鍵超過欄位容量");
        memcpy(out,"key-hex:",8);for(size_t i=0;i<n;++i)snprintf(out+8+2*i,3,"%02x",(unsigned char)key[i]);
    }
    return matches==1||eng_fail("X5: 真外環線段無唯一完整衍生來源");
}
/* N6 / W-C6: for each wall/boundary NO_ROOM item, the R41 outer-ring key the
 * blocking member is at-face to, as JSON (decoded from the at-face hex form).
 * Diagnostic only: any failure leaves that key null; the refusal stays W-C6. */
static void framing_template_rc_wall_keys(const World *w,FramingTemplateCall *c)
{
    for(size_t i=0;i<c->rc.issue_count&&i<WOOD_RC_ISSUES;++i){const WoodRcIssue *is=&c->rc.issues[i];char hex[256];
        c->rc_outer_keys[i][0]=0;
        if(is->other_kind!=WOOD_RC_OTHER_WALL&&is->other_kind!=WOOD_RC_OTHER_BOUNDARY)continue;
        if(!framing_template_rc_outer_key(w,c,is->other_side/2,is->center,hex,NULL)||strncmp(hex,"key-hex:",8))continue;
        size_t n=strlen(hex+8)/2;if(n>=sizeof c->rc_outer_keys[i])continue;
        for(size_t k=0;k<n;++k){unsigned v;if(sscanf(hex+8+2*k,"%2x",&v)!=1){n=0;break;}c->rc_outer_keys[i][k]=(char)v;}
        c->rc_outer_keys[i][n]=0;
    }
    g_engineering_error[0]=0;
}
static bool framing_template_put_members(World *w,FramingTemplateCall *c)
{
    const SpaceBoundarySurface *boundary=world_find_boundary(c->before,c->boundary);
    char text[4096];bool ok=true;
    for(size_t position=0;position<c->plan.count&&ok;++position){
        size_t k=c->profile->generator==FRAMING_GENERATOR_NOTCH?c->notch.order[position]:position;
        if(c->profile->generator==FRAMING_GENERATOR_NOTCH){ok=framing_template_notch_member(w,c,k,boundary);continue;}
        const WoodFlatMember *m=&c->plan.members[k];int axis=m->axis,cross=1-axis;char anchor[256],stop0[256],stop1[256];
        WORLD_NEXT_ID(c->ids[k],w->wood.timbers,w->wood.timber_count,false);
        bool opening_custom=c->profile->generator==FRAMING_GENERATOR_OPENINGS&&m->kind>=WOOD_OPEN_TRIMMER;
        const char *role=opening_custom?"custom":m->kind==0?"boundary":(m->kind<3||(c->rc_column&&m->kind==WOOD_FLAT_RC_COLUMN_SIDE))?"primary":"secondary"; /* W-C2: parallel primary/2, perpendicular secondary/3 */
        if(opening_custom)snprintf(text,sizeof text,"timber %u %lld %lld role custom priority %d",c->ids[k],(long long)c->parameters.width,(long long)c->parameters.depth,m->kind==WOOD_OPEN_TRIMMER?4:5); /* R03Q_NORMAL_FRAME_PRIORITY */
        else snprintf(text,sizeof text,"timber %u %lld %lld role %s",c->ids[k],(long long)c->parameters.width,(long long)c->parameters.depth,role);
        if(!(ok=framing_template_line(w,text)))break;
        bool positive=true;
        if(c->rc_column&&(m->kind==WOOD_FLAT_RC_COLUMN_SIDE||m->kind==WOOD_FLAT_RC_COLUMN_CAP)){
            if(!(ok=framing_template_column_edge(w,c,k,anchor,&positive)))break;
            char key[256];snprintf(key,sizeof key,"%s",anchor);snprintf(anchor,sizeof anchor,"at-face %.240s",key);
        }else if(m->kind==0||m->kind==2){
            if(c->profile->beam){if(!(ok=framing_template_beam_edge_key(w,c->host,m,cross,m->center,anchor,&positive)))break;}
            else if(c->rc_column){if(!(ok=framing_template_rc_outer_key(w,c,cross,m->center,anchor,&positive)))break;}
            else {
            int edge=framing_template_edge(boundary,cross,m->center);
            if(!(ok=framing_template_edge_key(w,c->host,edge,anchor)))break;
            SurfacePoint2 from=boundary->outline.v[edge],to=boundary->outline.v[(edge+1)%4];positive=(axis?to.v:to.u)>(axis?from.v:from.u);
            }
            char key[256];snprintf(key,sizeof key,"%s",anchor);snprintf(anchor,sizeof anchor,"at-face %.240s",key);
        }else if(c->profile->generator==FRAMING_GENERATOR_OPENINGS&&(m->kind==WOOD_OPEN_HEADER||m->kind==WOOD_OPEN_TRIMMER)){
            uint32_t guide;if(!(ok=framing_template_opening_guide(w,c,m,&guide)))break;
            snprintf(anchor,sizeof anchor,"at-line guide %u",guide);
        }else if(m->kind==3||(c->profile->generator==FRAMING_GENERATOR_OPENINGS&&m->kind==WOOD_OPEN_RESIDUAL_MARK)){
            size_t mark=0;while(mark<c->plan.mark_count&&c->plan.marks[mark]!=m->center)++mark;
            if(mark==c->plan.mark_count){ok=false;break;}snprintf(anchor,sizeof anchor,"at-line guide %u",c->guides[mark]);
        }else if(c->profile->generator==FRAMING_GENERATOR_RBUTT&&m->kind==1){
            size_t seam=0;while(seam<c->plan.seam_count[cross]&&c->plan.seams[cross][seam]!=m->center)++seam;
            if(seam==c->plan.seam_count[cross]){ok=eng_fail("R03R: main lacks its original seam");break;}
            if(c->main_shifts[seam])snprintf(anchor,sizeof anchor,"at-line guide %u",c->main_guides[seam]); /* R03R_GUIDE_ANCHOR */
            else snprintf(anchor,sizeof anchor,"at-line grid %u %c %lld",c->grid,cross?'v':'u',(long long)framing_template_k(c,cross,m->center));
        }else snprintf(anchor,sizeof anchor,"at-line grid %u %c %lld",c->grid,cross?'v':'u',(long long)framing_template_k(c,cross,m->center));
        if(m->kind==0){
            if(c->profile->beam)ok=framing_template_beam_edge_key(w,c->host,m,axis,m->rect[axis],stop0,NULL)&&
               framing_template_beam_edge_key(w,c->host,m,axis,m->rect[axis+2],stop1,NULL);
            else if(c->rc_column)ok=framing_template_rc_outer_key(w,c,axis,m->rect[axis],stop0,NULL)&&
               framing_template_rc_outer_key(w,c,axis,m->rect[axis+2],stop1,NULL);
            else ok=framing_template_edge_key(w,c->host,framing_template_edge(boundary,axis,m->rect[axis]),stop0)&&
               framing_template_edge_key(w,c->host,framing_template_edge(boundary,axis,m->rect[axis+2]),stop1);
        }else{
            int stops[2]={-1,-1};
            for(size_t q=0;q<k;++q){const WoodFlatMember *s=&c->plan.members[q];
                if(s->rect[cross]<=m->rect[cross]&&s->rect[cross+2]>=m->rect[cross+2]){
                    if(s->rect[axis+2]==m->rect[axis])stops[0]=(int)q;
                    if(s->rect[axis]==m->rect[axis+2])stops[1]=(int)q;
                }
            }
            if(stops[0]<0||stops[1]<0){ok=eng_fail("R6: candidate end face lacks one full-width timber stop");break;}
            snprintf(stop0,sizeof stop0,"t%u",c->ids[stops[0]]);snprintf(stop1,sizeof stop1,"t%u",c->ids[stops[1]]);
        }
        if(!ok)break;
        snprintf(text,sizeof text,"place %u on %u %s between %s %s %c%c +n",c->ids[k],c->host,anchor,stop0,stop1,positive?'+':'-',axis?'v':'u');
        ok=framing_template_line(w,text);
    }
    return ok;
}
static bool framing_template_check_values(World *w,const FramingTemplateCall *c)
{
    bool ok=true;
    if(ok){
        const PlacementSurface *host=world_find_placement(w,c->host);
        for(size_t k=0;k<c->plan.count&&ok;++k){int i=reference_timber_index(w,c->ids[k]);SurfaceRegion2 f;const WoodFlatMember *m=&c->plan.members[k];
            ok=i>=0&&w->wood.timbers[i].placed&&timber_a0_footprint_uv(host,&w->wood.timbers[i],&w->wood.anchors[i],&f)&&
                f.min_u==m->rect[0]&&f.min_v==m->rect[1]&&f.max_u==m->rect[2]&&f.max_v==m->rect[3]&&w->wood.timbers[i].length==m->rect[m->axis+2]-m->rect[m->axis];
            if(!ok)eng_fail("R03: native D7 footprint differs from complete independent W candidate");
        }
    }
    if(ok){
        const PanelFill *fill=pf_find(w,c->fill);PfLayout layout;PfSupport support={0};
        ok=fill&&pf_build(w,fill,&layout);
        if(ok){ok=pf_support_build(w,fill,&layout,&support);
            for(size_t i=0;i<support.part_count&&ok;++i)if(!support.parts[i].supported){
                const PfSupportPart *part=&support.parts[i];const PfEffectiveSeam *seam=&support.seams[part->seam];const WoodPanelSeamLine *line=&layout.layout.seams[seam->line];GeoQuantity x;
                if(!pf_support_threshold(w,fill,&x)){ok=eng_fail(g_parameter_error);break;}
                char message[320];snprintf(message,sizeof message,"R43: %c k=%lld segment [%lld,%lld] has left/right %lld/%lld mm, X=%lld/%lld mm; complete candidate refused",line->axis?'v':'u',(long long)line->k,(long long)part->range[0],(long long)part->range[1],(long long)part->left,(long long)part->right,(long long)x.num,(long long)x.den);
                ok=eng_fail(message);
            }
            pf_support_free(&support);pf_free(&layout);
        }
    }
    return ok;
}
static bool framing_template_evaluate(void *after,GeoEvalContext *sources,void *opaque)
{
    (void)sources;FramingTemplateCall *c=opaque;World *w=after;char text[4096];bool ok=true;
    const World *previous=g_subgrid_before;bool capturing=g_reference_capturing;g_subgrid_before=c->before;g_reference_capturing=true;
    size_t shifted=0;int main_cross=1-c->parameters.length_axis;
    for(size_t i=0;i<c->plan.seam_count[main_cross];++i)if(c->main_shifts[i])++shifted;
    /* R03R_GUIDE_CAPACITY: marks, R-butt shifted mains and large-opening guides. */
    size_t guides_added=c->plan.mark_count+shifted+(c->profile->generator==FRAMING_GENERATOR_OPENINGS&&c->opening_kind==WOOD_OPEN_LARGE?4:0);
    /* N6 / W-C6: the wall side's typed source is an R41 outer-ring key of the
     * candidate host. It is read from the host the ordinary chain below already
     * builds and validates; no separate validation and nothing else is built. */
    bool no_room=c->rc_deferred&&!strcmp(c->plan.code,"COLUMN_EDGE_NO_ROOM");
    if(!c->profile->beam&&!no_room){
        if(w->wood.timber_count+c->plan.count>WORLD_MAX_TIMBERS){
            c->failure_code="CAPACITY";
            snprintf(text,sizeof text,"位置：面 #%u 的下角材。原因：目前 %zu 支，本次新增 %zu 支，上限 %u 支。修改：請刪除未引用的角材，或拆分專案。",
                (unsigned)c->boundary,w->wood.timber_count,c->plan.count,(unsigned)WORLD_MAX_TIMBERS);
            ok=eng_fail(text);goto done;
        }
        if(geo_guides_count(&w->geo.guide_lines)+guides_added>WORLD_MAX_GUIDES){
            c->failure_code="CAPACITY";
            snprintf(text,sizeof text,"位置：面 #%u 的下角材輔助線。原因：目前 %zu 條，本次新增 %zu 條，上限 %u 條。修改：請刪除未引用的輔助線，或拆分專案。",
                (unsigned)c->boundary,geo_guides_count(&w->geo.guide_lines),guides_added,(unsigned)WORLD_MAX_GUIDES);
            ok=eng_fail(text);goto done;
        }
    }
    if(!c->reuse){ /* X1_REUSE_CHAIN: retain authored R02 definitions and IDs. */
        if(!(ok=framing_template_put_host(w,c)))goto done;
        if(!(ok=world_revalidate(w)))goto done;
        if(no_room){framing_template_rc_wall_keys(w,c);ok=false;goto done;} /* finished at done: */
        if(c->profile->beam){
            if(!(ok=framing_template_beam_plan(w,c)))goto done;
            if(w->wood.timber_count+c->plan.count>WORLD_MAX_TIMBERS||geo_guides_count(&w->geo.guide_lines)+c->plan.mark_count>WORLD_MAX_GUIDES){c->failure_code="CAPACITY";ok=eng_fail("完整樑側骨架超過 World 容量，沒有截短清單");goto done;}
        }
        if(!(ok=framing_template_put_grid(w,c,false)))goto done;
        if(c->rc_deferred){ /* W-C4: the conflict is reported with this candidate's fill/host/grid line keys */
            c->failure_code="MAIN_COLUMN_CONFLICT";c->detail=c->rc.detail;framing_template_rc_diagnostic(c,w);ok=eng_fail(c->plan.reason);goto done;
        }
    }
    if(!(ok=framing_template_put_marks(w,c)&&framing_template_put_members(w,c)))goto done;
    if(ok)ok=world_revalidate(w); /* R03_COMPLETE_NATIVE_VALIDATION */
    if(ok)ok=framing_template_check_values(w,c);
done:
    if(no_room){ /* Diagnostic only: a host that cannot be built or validated leaves the keys null; the refusal stays W-C6. */
        c->failure_code="COLUMN_EDGE_NO_ROOM";c->detail=c->rc.detail;framing_template_rc_diagnostic(c,NULL);ok=eng_fail(c->plan.reason);
    }
    if(!ok&&!g_engineering_error[0])eng_fail(g_revalidate_error[0]?g_revalidate_error:scene_last_error()[0]?scene_last_error():"R03: complete native candidate rejected");
    g_subgrid_before=previous;g_reference_capturing=capturing;return ok;
}
static const char *framing_template_member_kind(const FramingTemplateCall *c,const WoodFlatMember *m)
{
    const char *common[]={"boundary","main","rc_parallel","secondary:mark","secondary:seam"};
    const char *opening[]={"boundary","main","rc_parallel","secondary:mark","secondary:seam","opening:header","opening:trimmer","opening:residual","opening:residual"};
    const char *column[]={"boundary","main","rc_parallel","secondary:mark","secondary:seam","column:parallel","column:perpendicular"};
    return c->profile->generator==FRAMING_GENERATOR_OPENINGS?opening[m->kind]:
        c->profile->generator==FRAMING_GENERATOR_COLUMN?column[m->kind]:common[m->kind];
}
static void framing_template_json_preview(const FramingTemplateCall *c,const World *w)
{
    printf("{\"schema\":\"framing-template-preview/1\",\"token\":%u,\"valid\":true,\"revision\":\"%llu\",\"members\":[",g_preview.token,(unsigned long long)g_definition_revision);
    for(size_t k=0;k<c->plan.count;++k){const WoodFlatMember *m=&c->plan.members[k];int i=reference_timber_index(w,c->ids[k]);
        printf("%s{\"handle\":\"new:%zu\",\"kind\":\"%s\",\"role\":\"%s\",\"rect\":[%lld,%lld,%lld,%lld],\"length\":%lld,\"A\":%lld,\"B\":%lld,\"geometry\":",k?",":"",k,framing_template_member_kind(c,m),timber_role_name(w->wood.timbers[i].role),
            (long long)m->rect[0],(long long)m->rect[1],(long long)m->rect[2],(long long)m->rect[3],(long long)w->wood.timbers[i].length,(long long)w->wood.timbers[i].size_a,(long long)w->wood.timbers[i].size_b);
        json_reference_geometry(w,i);if(c->profile->generator==FRAMING_GENERATOR_NOTCH)printf(",\"priority\":%d",c->notch.source[k].priority);else if(c->profile->generator==FRAMING_GENERATOR_OPENINGS)printf(",\"priority\":%d",(int)w->wood.timbers[i].cut_priority);putchar('}');
    }
    fputs("],\"seams\":{",stdout);
    for(int axis=0;axis<2;++axis){printf("%s\"%c\":[",axis?",":"",axis?'v':'u');for(size_t k=0;k<c->plan.seam_count[axis];++k)printf("%s%lld",k?",":"",(long long)c->plan.seams[axis][k]);putchar(']');}
    fputs("},\"marks\":[",stdout);for(size_t k=0;k<c->plan.mark_count;++k)printf("%s%lld",k?",":"",(long long)c->plan.marks[k]);
    printf("],\"sources\":{\"panel\":{\"id\":\"%s\",\"version\":%u},\"threshold\":{\"parameterId\":%u,\"fieldId\":%u}",c->panel.id,c->panel.version,c->threshold.parameter_id,c->threshold.field_id);
    if(c->profile->beam){fputs(",\"obstacles\":[",stdout);if(c->beam_selected)printf("\"b%u\"",c->beam_id);putchar(']');}
    if(c->rc_column)printf(",\"rc\":%s",c->rc_sources);
    fputs("},\"definitionChain\":[\"finish-surface\",\"panel-fill\",\"derived-placement\",\"from-fill\",\"guide\",\"timber\",\"place\"],\"supportComplete\":true,\"support\":",stdout);
    const PanelFill *fill=pf_find(w,c->fill);PfLayout layout;PfSupport support={0};
    if(fill&&pf_build(w,fill,&layout)){
        if(pf_support_build(w,fill,&layout,&support)){putchar('[');for(size_t i=0;i<support.part_count;++i){const PfSupportPart *p=&support.parts[i];const PfEffectiveSeam *s=&support.seams[p->seam];const WoodPanelSeamLine *l=&layout.layout.seams[s->line];
            printf("%s{\"axis\":\"%c\",\"k\":\"%lld\",\"range\":[%lld,%lld],\"left\":%lld,\"right\":%lld,\"supported\":%s}",i?",":"",l->axis?'v':'u',(long long)l->k,(long long)p->range[0],(long long)p->range[1],(long long)p->left,(long long)p->right,p->supported?"true":"false");}putchar(']');}
        else fputs("null",stdout);pf_support_free(&support);pf_free(&layout);
    }else fputs("null",stdout);
    if(c->reuse)printf(",\"existing\":{\"fillId\":%u,\"hostId\":%u,\"gridId\":%u}",c->fill,c->host,c->grid);
    if(c->profile->candidate_fingerprint)printf(",\"template\":{\"id\":\"%s\",\"version\":%u,\"policyFingerprint\":\"%s\"},\"definitionFingerprint\":\"%s\"",c->profile->id,c->profile->version,c->profile->policy,c->candidate_fingerprint);
    if(c->profile->generator==FRAMING_GENERATOR_RBUTT){
        fputs(",\"rbuttShifts\":[",stdout);
        int a=1-c->parameters.length_axis;bool first=true;
        for(size_t i=0;i<c->plan.seam_count[a];++i)if(c->main_shifts[i]){
            printf("%s{\"axis\":\"%c\",\"k\":%lld,\"seamCenter\":%lld,\"shift\":%lld,\"guideId\":%u}",first?"":",",a?'v':'u',
                (long long)framing_template_k(c,a,c->plan.seams[a][i]),(long long)c->plan.seams[a][i],(long long)c->main_shifts[i],c->main_guides[i]);first=false;
        }
        fputs("],\"panelLayout\":",stdout);pf_json_layout(w,fill); /* R03R_REAL_PANEL_LAYOUT */
    }
    if(c->rc_column){ /* W-C7: sources, column evidence and rows not re-placed (W-C5) */
        fputs(",\"columns\":[",stdout);
        for(size_t k=0;k<c->column_count;++k){const WoodRcColumn *q=&c->columns[k];
            printf("%s{\"ref\":\"c%u\",\"rect\":[%lld,%lld,%lld,%lld],\"q\":[%lld,%lld],\"panelIntersects\":%s,\"edges\":[",k?",":"",q->id,
                (long long)q->rect[0],(long long)q->rect[1],(long long)q->rect[2],(long long)q->rect[3],(long long)c->column_q[k][0],(long long)c->column_q[k][1],q->panel_cut?"true":"false");
            bool first=true;for(size_t i=0;i<c->plan.count;++i)if(c->rc.member_column[i]==(int)k){
                printf("%s{\"handle\":\"new:%zu\",\"side\":\"%s\",\"sourceKey\":[[\"c%u:%s\",0,1]]}",first?"":",",i,wood_rc_side_names[c->rc.member_side[i]],q->id,wood_rc_side_names[c->rc.member_side[i]]);first=false;}
            fputs("]}",stdout);
        }
        fputs("],\"columnSupplied\":[",stdout);
        for(size_t i=0;i<c->rc.supplied_count;++i){const WoodRcSupplied *sp=&c->rc.supplied[i];
            printf("%s{\"kind\":\"%s\",\"center\":%lld,\"column\":\"c%u\",\"side\":\"%s\"}",i?",":"",sp->kind==4?"secondary:seam":"secondary:mark",(long long)sp->center,c->columns[sp->column].id,wood_rc_side_names[sp->side]);}
        putchar(']');
        /* N3 / W-C7 "已執行搜索範圍": this template does not search; the range is
         * exactly the one explicitly selected layout that was evaluated. */
        printf(",\"search\":{\"kind\":\"none\",\"layouts\":[{\"corner\":\"%s-%s\",\"lengthAlong\":\"%c\"}]}",
            c->parameters.start_max[0]?"max":"min",c->parameters.start_max[1]?"max":"min",c->parameters.length_axis?'v':'u');
    }
    if(c->profile->generator==FRAMING_GENERATOR_OPENINGS){
        fputs(",\"openings\":[",stdout);
        if(c->opening_count){fputs("{\"key\":\"h0\",\"kind\":",stdout);js_string(framing_template_opening_word(c->opening_kind));fputs(",\"classificationSource\":",stdout);js_string(c->opening_source);putchar('}');}
        putchar(']');
    }
    if(c->profile->beam){
        fputs(",\"beam\":",stdout);
        if(!c->beam_selected)fputs("null",stdout);
        else {
            printf("{\"ref\":\"b%u\",\"world\":{\"min\":[%lld,%lld,%lld],\"max\":[%lld,%lld,%lld]},\"projectedRect\":[%lld,%lld,%lld,%lld],\"normalInterval\":[%lld,%lld],\"panelIntersects\":%s,\"timberIntersects\":%s,\"mode\":\"%s\",\"components\":[",
                c->beam_id,(long long)c->beam.x_lo,(long long)c->beam.y_lo,(long long)c->beam.z_lo,(long long)c->beam.x_hi,(long long)c->beam.y_hi,(long long)c->beam.z_hi,
                (long long)c->beam_rect[0],(long long)c->beam_rect[1],(long long)c->beam_rect[2],(long long)c->beam_rect[3],
                (long long)c->beam_q[0],(long long)c->beam_q[1],c->beam_panel?"true":"false",c->beam_timber?"true":"false",c->beam_timber?"split":"clear");
            for(size_t i=0;i<c->component_count;++i)printf("%s[%lld,%lld,%lld,%lld]",i?",":"",(long long)c->components[i][0],(long long)c->components[i][1],(long long)c->components[i][2],(long long)c->components[i][3]);
            fputs("]}",stdout);
        }
    }
    putchar('}');
}
/* Failure wire: unchanged {ok,code,error} unless an R⟨FT2⟩ detail or
 * diagnostic exists; then detail/diagnostic are added (W-C4/W-C6/W-C1). */
static void framing_template_failure(const FramingTemplateCall *c,const char *code,const char *message)
{
    if(!c||!c->rc_column||(!c->detail&&!c->diagnostic[0])){eng_bridge_error(code,message);return;}
    fputs("{\"ok\":false,\"code\":",stdout);js_string(code);fputs(",\"error\":",stdout);js_string(c->plan_message[0]?c->plan_message:message);
    fputs(",\"detail\":",stdout);if(c->detail)js_string(c->detail);else fputs("null",stdout);
    if(c->diagnostic[0])printf(",\"diagnostic\":%s",c->diagnostic);
    fputs("}\n",stdout);
}
static void cmd_framing_template_preview(const char *path)
{
    if(g_history.grouping){eng_bridge_error("HISTORY_GROUP","請先結束目前歷史群組");return;}
    if(g_preview.ready||g_pair_interactive.active){preview_pending_error();return;}
    GeoJson j;char *text;if(!framing_template_document(path,&j,&text))return;
    FramingTemplateCall *c=calloc(1,sizeof *c);if(!c){eng_bridge_error("CAPACITY","候選記憶體不足");goto done;}
    c->failure_code="SCHEMA";g_engineering_error[0]=0;g_revalidate_error[0]=0;g_scene_last_error[0]=0;g_reference_issue_count=0;
    if(!framing_template_parse(&j,c)||!framing_template_scope(c)){framing_template_failure(c,c->failure_code,g_engineering_error);goto free_call;}
    if(!timber_edit_random_key(g_framing_owner)){eng_bridge_error("RANDOM","無法建立候選擁有碼");goto free_call;}
    AppWorldCandidate *transaction=app_world_candidate_create(&g_world);if(!transaction){eng_bridge_error("CAPACITY","完整 World 候選記憶體不足");goto free_call;}
    c->before=&transaction->before;c->failure_code="NATIVE_INVALID";++g_framing_invocations;identity_drop_serials();
    bool valid=app_world_candidate_evaluate(transaction,framing_template_evaluate,c)==GEO_CANDIDATE_OK;
    if(valid)valid=app_world_candidate_seal(transaction);
    if(valid&&c->profile->candidate_fingerprint)valid=eng_definition_hash(&transaction->after,c->candidate_fingerprint);
    if(!valid){
        const char *message=g_engineering_error[0]?g_engineering_error:"原生完整候選封存失敗";
        if(!c->profile->beam&&!strcmp(c->failure_code,"CAPACITY"))eng_bridge_capacity_error(message);
        else framing_template_failure(c,c->profile->beam||(c->rc_column&&c->detail)?c->failure_code:"NATIVE_INVALID",message);
        app_world_candidate_destroy(transaction);identity_drop_serials();goto free_call;
    }
    char *label="framing-template-transaction";
    if(!reference_stage(transaction,&label,1,true)){
        app_world_candidate_destroy(transaction);identity_drop_serials();
        if(g_reference_preview_blocked)preview_pending_error();else eng_bridge_error("CAPACITY","Preview token capacity exhausted; restart the service");goto free_call;
    }
    g_preview.engineering_batch=true;g_framing_token=g_preview.token;
    printf("{\"ok\":true,\"history_changed\":false,\"ownerKey\":\"%s\",\"preview\":",g_framing_owner);framing_template_json_preview(c,&transaction->after);fputs("}\n",stdout);
free_call:free(c);
done:geo_json_free(&j);free(text);
}
static void framing_template_token(const char *arg,bool cancel,const char *kind)
{
    char text[112],*parts[3];uint32_t token;
    if(!arg||strlen(arg)>=sizeof text){eng_bridge_error("TOKEN","需候選 token 與擁有碼");return;}
    snprintf(text,sizeof text,"%s",arg);int count=split_tokens(text,parts,3);
    if(count!=2||!parse_u32(parts[0],&token)||!boundary_pair_host_key(parts[1])||!g_preview.ready||!g_preview.valid||
       strcmp(g_preview.command,kind)||g_preview.token!=token||g_framing_token!=token||strcmp(g_framing_owner,parts[1])){
        eng_bridge_error("TOKEN","候選失效、類型不符或擁有碼不符");return;
    }
    identity_drop_serials();uint64_t before=g_definition_revision;
    if(cancel){ /* R03_CANCEL_ZERO_WRITE */
        g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);g_framing_token=0;
        printf("{\"ok\":true,\"cancelled\":true,\"history_changed\":false,\"revision\":\"%llu\"}\n",(unsigned long long)before);return;
    }
    if(g_history.grouping||g_preview.revision!=before||!app_world_candidate_current(g_preview.transaction,&g_world)){
        g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);eng_bridge_error("STALE","來源或歷史已變更，請重新預覽");return;
    }
    if(before==UINT64_MAX||!app_world_candidate_revalidate(g_preview.transaction,&g_world)){
        identity_drop_serials();g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);eng_bridge_error("NATIVE_INVALID",g_revalidate_error);return;
    }
    history_record(&g_world);
    if(!app_world_candidate_publish(g_preview.transaction,&g_world,true)){
        history_unrecord();identity_drop_serials();g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);eng_bridge_error("STALE","候選封存已變更");return;
    }
    identity_commit_serials();++g_definition_revision;g_preview.ready=false;g_framing_token=0;app_world_candidate_clear_stagger(g_preview.transaction);
    printf("{\"ok\":true,\"history_changed\":true,\"revision\":\"%llu\",\"before_revision\":\"%llu\",\"transaction_id\":%u}\n",(unsigned long long)g_definition_revision,(unsigned long long)before,token);
}
static void cmd_framing_template_token(const char *arg,bool cancel)
{framing_template_token(arg,cancel,"framing-template-transaction");}
