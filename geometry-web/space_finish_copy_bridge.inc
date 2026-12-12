/* H: saved-space finish copy (D41a / I52a / R41a; D9 and D63 additions).
 *
 * One retained batch candidate creates, in the current World, a fresh D3
 * boundary, an ordinary D4 placement on that boundary and a D41 finish surface
 * on the same boundary.  Both faces use the target frame O_t=O_s-d*n with
 * n=s*N; U/V/N and every local loop coordinate stay unchanged.
 *
 * Source values come only from the server transport, which rebuilds the saved
 * plan model from its stored definitions (D63/I31) before it writes this
 * request; /api refuses this command so that no client path reaches it.
 * Native re-derives the source value fingerprint, never reads model ids as
 * World identity and allocates every target id inside the candidate.
 * Preview, rejection and cancel keep World, ids and history unchanged; a
 * confirm is one native history step (batch_confirm).
 *
 * I52a: the operation capability is declared separately.  It is declared
 * together with the reader (space-finish-provenance.js DECLARED), which saves
 * the attachment (取值說明) in the same history step as this confirm. */
#define SFC_SCHEMA "saved-space-finish-copy-transaction/1"
#define SFC_PREVIEW_SCHEMA "saved-space-finish-copy-preview/1"
#define SFC_SOURCE_SCHEMA "saved-space-finish-source/1"
#define SFC_PROVENANCE_SCHEMA "saved-space-finish-provenance/1"
#define SFC_CAPABILITY "saved-space-finish-copy/1"
#define SFC_CAPABILITY_DECLARED 1
#define SFC_OPERATION "create-saved-space-finish-copy"
#define SFC_FACE_KIND "generated-face"
#define SFC_MODEL_ID_MAX 128
#define SFC_TEXT_MAX 32768

typedef struct {
    char model_id[SFC_MODEL_ID_MAX + 1], input_sha[65], result_sha[65], source_sha[65];
    uint32_t face_placement;
    GeoFrame source_frame, target_frame;
    int32_t side;
    int64_t retreat;
    uint32_t boundary_id, placement_id, finish_id;
    char boundary_sha[65], placement_sha[65], finish_sha[65];
} SfcPlan;
static SfcPlan g_sfc;              /* written by the operation of the candidate being previewed */
static SfcPlan g_sfc_staged;       /* the plan of the retained candidate g_sfc_token */
static uint32_t g_sfc_token;
static const char *g_sfc_code;     /* stable diagnostic code of the last rejection */

static bool sfc_fail(const char *code,const char *format,...)
{
    g_sfc_code=code;
    va_list args;va_start(args,format);vsnprintf(g_engineering_error,sizeof g_engineering_error,format,args);va_end(args);
    utf8_trim_tail(g_engineering_error);return false;
}
/* Keep the message an existing validator already wrote; only classify it. */
static bool sfc_fail_kept(const char *code)
{ g_sfc_code=code;return false; }
static char sfc_axis_letter(GeoVector3 a)
{ return a.x?'X':a.y?'Y':'Z'; }
static char sfc_axis_sign(GeoVector3 a)
{ return (a.x+a.y+a.z)>0?'+':'-'; }
static bool sfc_hex64(GeoJson *j,int t,char out[65])
{
    if(!geo_json_string(j,t,out,65)||strlen(out)!=64)return false;
    for(int i=0;i<64;++i)if(!((out[i]>='0'&&out[i]<='9')||(out[i]>='a'&&out[i]<='f')))return false;
    return true;
}
static bool sfc_frame(GeoJson *j,int t,GeoFrame *out)
{
    int origin=geo_json_member(j,t,"origin");int64_t xyz[3];
    if(!geo_json_is_object(j,t)||!geo_json_keys(j,t,"origin,U,V,N","")||!geo_json_is_array(j,origin)||geo_json_size(j,origin)!=3)return false;
    for(int i=0;i<3;++i)if(!geo_json_integer(j,geo_json_at(j,origin,i),&xyz[i])||!geo_coord_in_range(xyz[i]))return false;
    memset(out,0,sizeof *out);out->origin=(GeoPoint3){xyz[0],xyz[1],xyz[2]};
    return wood_sp_axis(j,geo_json_member(j,t,"U"),&out->axis_u)&&wood_sp_axis(j,geo_json_member(j,t,"V"),&out->axis_v)&&
           wood_sp_axis(j,geo_json_member(j,t,"N"),&out->normal)&&geo_frame_is_valid(out);
}
static bool sfc_loop(GeoJson *j,int t,PolygonLoop2 *out,const char *what)
{
    memset(out,0,sizeof *out);
    int n=geo_json_size(j,t);
    if(!geo_json_is_array(j,t)||n<4)return sfc_fail("SOURCE_INCOMPLETE","D41a/I2: %s needs at least four integer u,v vertices",what);
    if(n>POLY_MAX_VERTICES)return sfc_fail("CAPACITY","I33 CAPACITY: %s is limited to %d vertices",what,POLY_MAX_VERTICES);
    for(int i=0;i<n;++i){int p=geo_json_at(j,t,i);int64_t u,v;
        if(!geo_json_is_array(j,p)||geo_json_size(j,p)!=2||!geo_json_integer(j,geo_json_at(j,p,0),&u)||!geo_json_integer(j,geo_json_at(j,p,1),&v))
            return sfc_fail("SOURCE_INCOMPLETE","D41a/D1: %s vertices must be integer mm pairs",what);
        if(!geo_coord_in_range(u)||!geo_coord_in_range(v))return sfc_fail("RANGE","I52a/D1: %s vertex is outside D1",what);
        out->v[i]=(GeoPoint2){u,v};
    }
    out->count=(size_t)n;return true;
}
static bool sfc_fixity(GeoJson *j,int t,PolygonLoop2 *loop,const char *what)
{
    if(!geo_json_is_array(j,t)||geo_json_size(j,t)!=(int)loop->count)
        return sfc_fail("FIXITY_REQUIRED","D41a/I3: explicit fixity for every %s edge is required (%u edges)",what,(unsigned)loop->count);
    for(size_t i=0;i<loop->count;++i){char word[8];
        if(!geo_json_string(j,geo_json_at(j,t,(int)i),word,sizeof word)||(strcmp(word,"FIXED")&&strcmp(word,"FREE")))
            return sfc_fail("FIXITY_REQUIRED","D41a/D3: %s fixity entries must be FIXED or FREE",what);
        loop->fixity[i]=strcmp(word,"FREE")?EDGE_FIXED:EDGE_FREE;
    }
    return true;
}
typedef struct { char *text; size_t used, capacity; bool ok; } SfcText;
static void sfc_put(SfcText *s,const char *format,...)
{
    if(!s->ok)return;
    va_list args;va_start(args,format);int n=vsnprintf(s->text+s->used,s->capacity-s->used,format,args);va_end(args);
    if(n<0||(size_t)n>=s->capacity-s->used){s->ok=false;return;}
    s->used+=(size_t)n;
}
static void sfc_put_frame(SfcText *s,const char *origin_word,const GeoFrame *f)
{
    sfc_put(s,"%s %lld %lld %lld\naxes %c%c %c%c %c%c\n",origin_word,(long long)f->origin.x,(long long)f->origin.y,(long long)f->origin.z,
        sfc_axis_sign(f->axis_u),sfc_axis_letter(f->axis_u),sfc_axis_sign(f->axis_v),sfc_axis_letter(f->axis_v),sfc_axis_sign(f->normal),sfc_axis_letter(f->normal));
}
static void sfc_put_loop(SfcText *s,const char *word,const PolygonLoop2 *l,bool fixity)
{
    sfc_put(s,"%s",word);
    for(size_t i=0;i<l->count;++i)sfc_put(s," %lld,%lld",(long long)l->v[i].u,(long long)l->v[i].v);
    if(fixity){sfc_put(s," fixity");for(size_t i=0;i<l->count;++i)sfc_put(s," %s",l->fixity[i]==EDGE_FREE?"FREE":"FIXED");}
    sfc_put(s,"\n");
}
/* The transport computes the same bytes from the rebuilt source face. */
static bool sfc_source_sha(const GeoFrame *frame,const PolygonLoop2 *outline,const PolygonLoop2 *holes,size_t hole_count,char out[65])
{
    char *buffer=malloc(SFC_TEXT_MAX);if(!buffer)return false;
    SfcText s={buffer,0,SFC_TEXT_MAX,true};
    sfc_put(&s,SFC_SOURCE_SCHEMA "\n");sfc_put_frame(&s,"origin",frame);sfc_put_loop(&s,"outline",outline,false);
    for(size_t h=0;h<hole_count;++h)sfc_put_loop(&s,"hole",&holes[h],false);
    if(s.ok)geo_sha256(buffer,s.used,out);
    free(buffer);return s.ok;
}
static const char *sfc_kind_word(BoundaryKind kind)
{ return kind==BOUNDARY_ROOM_PLAN?"room_plan":kind==BOUNDARY_WALL_ELEVATION?"wall_elevation":"unspecified"; }
/* Definition fingerprints only identify the historical target (D41a); they are
 * computed from the candidate records, never from the request. */
static bool sfc_target_shas(const World *w,SfcPlan *plan)
{
    SpaceBoundarySurface b;PlacementSurface p;const FinishSurface *f=fs_find(w,plan->finish_id);
    if(!app_boundary_read(w,plan->boundary_id,&b)||!app_placement_read(w,plan->placement_id,&p)||!f)return false;
    char *buffer=malloc(SFC_TEXT_MAX);if(!buffer)return false;
    SfcText s={buffer,0,SFC_TEXT_MAX,true};
    sfc_put(&s,"boundary %u kind %s\n",(unsigned)b.id,sfc_kind_word(b.kind));sfc_put_loop(&s,"outline",&b.outline,true);
    for(size_t h=0;h<b.hole_count;++h)sfc_put_loop(&s,"hole",&b.holes[h],true);
    if(s.ok)geo_sha256(buffer,s.used,plan->boundary_sha);
    bool ok=s.ok;s=(SfcText){buffer,0,SFC_TEXT_MAX,true};
    sfc_put(&s,"placement %u on boundary %u\n",(unsigned)p.id,(unsigned)p.boundary_id);sfc_put_frame(&s,"origin",&p.frame);
    if(s.ok)geo_sha256(buffer,s.used,plan->placement_sha);
    ok=ok&&s.ok;s=(SfcText){buffer,0,SFC_TEXT_MAX,true};
    sfc_put(&s,"finish-surface %u on boundary %u side %s\n",(unsigned)f->id,(unsigned)f->boundary_id,f->side>0?"+n":"-n");
    sfc_put_frame(&s,"origin",&f->frame);sfc_put(&s,"obstacles");
    for(uint32_t k=0;k<f->obstacle_count;++k){char text[16];fs_obstacle_text(&f->obstacles[k],text);sfc_put(&s," %s",text);}
    sfc_put(&s,"\nname-hex ");for(size_t k=0;f->name[k];++k)sfc_put(&s,"%02x",(unsigned char)f->name[k]);sfc_put(&s,"\n");
    if(s.ok)geo_sha256(buffer,s.used,plan->finish_sha);
    ok=ok&&s.ok;free(buffer);return ok;
}
/* Target loops placed in a frame stay inside D1 in world coordinates
 * (I52a: source or new-face coordinates out of range are refused). */
static bool sfc_loop_in_world_range(const GeoFrame *f,const PolygonLoop2 *loop)
{
    for(size_t i=0;i<loop->count;++i){GeoCoord u=loop->v[i].u,v=loop->v[i].v;
        GeoCoord x=f->origin.x+u*f->axis_u.x+v*f->axis_v.x,y=f->origin.y+u*f->axis_u.y+v*f->axis_v.y,z=f->origin.z+u*f->axis_u.z+v*f->axis_v.z;
        if(!geo_coord_in_range(x)||!geo_coord_in_range(y)||!geo_coord_in_range(z))return false;}
    return true;
}
static bool sfc_operation(World *w,GeoJson *j,int t)
{
    char op[48],text[SFC_MODEL_ID_MAX+2],purpose[16],face_kind[24],kind_word[24];
    int value=geo_json_member(j,t,"value"),source=geo_json_member(j,value,"source"),target=geo_json_member(j,value,"target");
    memset(&g_sfc,0,sizeof g_sfc);g_sfc_code="INVALID";
    if(!geo_json_keys(j,t,"op,value","")||!geo_json_string(j,geo_json_member(j,t,"op"),op,sizeof op)||strcmp(op,SFC_OPERATION)||
       !geo_json_keys(j,value,"source,target",""))
        return sfc_fail("SCHEMA","D41a: the transaction carries exactly one " SFC_OPERATION " with source and target");
    /* ---- target inputs first: d is required and never defaulted (D41a/I52a) ---- */
    int retreat=geo_json_member(j,target,"retreat");
    if(!geo_json_is_object(j,target))return sfc_fail("SCHEMA","D41a: target must be an object");
    if(retreat<0||geo_json_is_null(j,retreat))
        return sfc_fail("RETREAT_REQUIRED","D41a/I52a: retreat distance d is required; it is never defaulted to 0");
    if(!geo_json_integer(j,retreat,&g_sfc.retreat))
        return sfc_fail("RETREAT_NOT_INTEGER","D41a/I52a: retreat distance d must be an integer number of mm");
    if(g_sfc.retreat<0)return sfc_fail("RETREAT_NEGATIVE","D41a/I52a: retreat distance d must be non-negative");
    if(!geo_coord_in_range(g_sfc.retreat))return sfc_fail("RANGE","D1/I52a: retreat distance d is an input size and must lie within D1");
    if(!geo_json_keys(j,target,"name,kind,fixity,structureSide,retreat,obstacles",""))
        return sfc_fail("SCHEMA","D41a: target needs exactly name, kind, fixity, structureSide, retreat and obstacles");
    int64_t side;
    if(!geo_json_integer(j,geo_json_member(j,target,"structureSide"),&side)||(side!=1&&side!=-1))
        return sfc_fail("SIDE_REQUIRED","D41a/D41: structure side s must be explicitly 1 or -1");
    g_sfc.side=(int32_t)side;
    int kind;
    if(!geo_json_string(j,geo_json_member(j,target,"kind"),kind_word,sizeof kind_word)||!lookup_keyword(kind_word,BOUNDARY_KIND_WORDS,&kind))
        return sfc_fail("KIND_REQUIRED","D41a/D3: boundary kind must be explicitly room_plan, wall_elevation or unspecified");
    /* ---- source: complete values of the rebuilt face ---- */
    if(!geo_json_is_object(j,source)||!geo_json_keys(j,source,"modelId,inputSha256,resultSha256,faceKey,purpose,sourceSha256,frame,outline,holes",""))
        return sfc_fail("SOURCE_INCOMPLETE","D41a: source needs modelId, inputSha256, resultSha256, faceKey, purpose, sourceSha256, frame, outline and holes");
    if(!geo_json_string(j,geo_json_member(j,source,"modelId"),text,sizeof text)||!text[0]||strlen(text)>SFC_MODEL_ID_MAX)
        return sfc_fail("SOURCE_INCOMPLETE","D41a: source modelId must be a non-empty string of at most %d bytes",SFC_MODEL_ID_MAX);
    snprintf(g_sfc.model_id,sizeof g_sfc.model_id,"%s",text);
    if(!sfc_hex64(j,geo_json_member(j,source,"inputSha256"),g_sfc.input_sha)||!sfc_hex64(j,geo_json_member(j,source,"resultSha256"),g_sfc.result_sha)||
       !sfc_hex64(j,geo_json_member(j,source,"sourceSha256"),g_sfc.source_sha))
        return sfc_fail("SOURCE_INCOMPLETE","D41a: source fingerprints must be lowercase SHA-256 hex");
    int face=geo_json_member(j,source,"faceKey");int64_t face_id;
    if(!geo_json_is_object(j,face)||!geo_json_keys(j,face,"kind,placementId","")||!geo_json_string(j,geo_json_member(j,face,"kind"),face_kind,sizeof face_kind)||
       strcmp(face_kind,SFC_FACE_KIND)||!geo_json_integer(j,geo_json_member(j,face,"placementId"),&face_id)||face_id<0||face_id>UINT32_MAX)
        return sfc_fail("SOURCE_INCOMPLETE","D41a: source faceKey must be a typed generated-face key with the model placementId");
    g_sfc.face_placement=(uint32_t)face_id;
    if(!geo_json_string(j,geo_json_member(j,source,"purpose"),purpose,sizeof purpose)||strcmp(purpose,"boundary"))
        return sfc_fail("SOURCE_ROLE","D41a: only a generated face whose purpose is boundary is a source; calculation caps are outside this capability");
    if(!sfc_frame(j,geo_json_member(j,source,"frame"),&g_sfc.source_frame))
        return sfc_fail("SOURCE_INCOMPLETE","D41a/D2: source frame needs a D1 origin and unit integer axes with U x V = N");
    SpaceBoundarySurface b;memset(&b,0,sizeof b);
    if(!sfc_loop(j,geo_json_member(j,source,"outline"),&b.outline,"source outline"))return false;
    int holes=geo_json_member(j,source,"holes"),hole_count=geo_json_size(j,holes);
    if(!geo_json_is_array(j,holes))return sfc_fail("SOURCE_INCOMPLETE","D41a: source holes must list every hole loop");
    if(hole_count>POLY_MAX_HOLES)return sfc_fail("CAPACITY","I33 CAPACITY: a boundary is limited to %d holes",POLY_MAX_HOLES);
    for(int h=0;h<hole_count;++h)if(!sfc_loop(j,geo_json_at(j,holes,h),&b.holes[h],"source hole"))return false;
    b.hole_count=(size_t)hole_count;
    char actual[65];
    if(!sfc_source_sha(&g_sfc.source_frame,&b.outline,b.holes,b.hole_count,actual))return sfc_fail("CAPACITY","I33 CAPACITY: source fingerprint text");
    if(strcmp(actual,g_sfc.source_sha))
        return sfc_fail("SOURCE_FINGERPRINT","I52a: source values do not match the verified source fingerprint; read the saved model again");
    /* ---- remaining explicit target choices ---- */
    int fixity=geo_json_member(j,target,"fixity"),hole_fixity=geo_json_member(j,fixity,"holes");
    if(!geo_json_is_object(j,fixity)||!geo_json_keys(j,fixity,"outline,holes","")||!geo_json_is_array(j,hole_fixity)||geo_json_size(j,hole_fixity)!=hole_count)
        return sfc_fail("FIXITY_REQUIRED","D41a: fixity needs one explicit list for the outline and one for each hole");
    if(!sfc_fixity(j,geo_json_member(j,fixity,"outline"),&b.outline,"outline"))return false;
    for(int h=0;h<hole_count;++h)if(!sfc_fixity(j,geo_json_at(j,hole_fixity,h),&b.holes[h],"hole"))return false;
    b.kind=(BoundaryKind)kind;
    int name=geo_json_member(j,target,"name"),obstacles=geo_json_member(j,target,"obstacles");
    if(!geo_json_valid_token(j,name)||j->tokens[name].type!=GEO_J_STRING)return sfc_fail("NAME_REQUIRED","D41a: the new face name must be a string");
    if(!geo_json_is_array(j,obstacles))return sfc_fail("SCHEMA","D41a: obstacles must be an explicit array of current c<id> / b<id>; use [] for none");
    /* ---- O_t = O_s - d*n, n = s*N; U/V/N unchanged ---- */
    GeoVector3 n=g_sfc.source_frame.normal;GeoCoord d=(GeoCoord)g_sfc.retreat*g_sfc.side;
    g_sfc.target_frame=g_sfc.source_frame;
    g_sfc.target_frame.origin=(GeoPoint3){g_sfc.source_frame.origin.x-d*n.x,g_sfc.source_frame.origin.y-d*n.y,g_sfc.source_frame.origin.z-d*n.z};
    if(!geo_coord_in_range(g_sfc.target_frame.origin.x)||!geo_coord_in_range(g_sfc.target_frame.origin.y)||!geo_coord_in_range(g_sfc.target_frame.origin.z))
        return sfc_fail("RANGE","I52a/D1: the target origin O_t is outside D1");
    for(size_t h=0;h<=b.hole_count;++h){const PolygonLoop2 *loop=h?&b.holes[h-1]:&b.outline;
        if(!sfc_loop_in_world_range(&g_sfc.source_frame,loop)||!sfc_loop_in_world_range(&g_sfc.target_frame,loop))
            return sfc_fail("RANGE","I52a/D1: a source or new-face vertex lies outside D1 in world coordinates");}
    /* ---- fresh target identities, allocated only inside this candidate ---- */
    if(world_boundary_count(w)>=WORLD_MAX_BOUNDARIES||world_placement_count(w)>=WORLD_MAX_PLACEMENTS)
        return sfc_fail("CAPACITY","I33 CAPACITY: boundary or placement limit reached; nothing was created");
    uint32_t surface_id,finish_id;
    /* The bridge's single surface-id rule (newid), applied to the candidate. */
    if(!next_surface_ids(w,&surface_id,1))return sfc_fail("CAPACITY","I33 CAPACITY: no free boundary/placement id");
    WORLD_NEXT_ID(finish_id,w->wood.finish_surfaces.items,w->wood.finish_surfaces.count,true);
    b.id=surface_id;
    if(!boundary_is_valid(&b))return sfc_fail("INVALID","D41a/I2: the source outline and holes do not form one legal D3 region");
    PlacementSurface p;memset(&p,0,sizeof p);p.id=surface_id;p.boundary_id=surface_id;p.frame=g_sfc.target_frame;
    if(!placement_is_valid(&p))return sfc_fail("INVALID","D41a/I1: the target frame is not a legal D2 frame");
    if(!app_boundary_stage(w,&b)||!app_placement_stage(w,&p))return sfc_fail("CAPACITY","I33 CAPACITY: boundary/placement store");
    /* W owns D41 parsing, name/obstacle policy and the store: the same
     * put-finish-surface value a panel-fill transaction would carry. */
    char *put=malloc(SFC_TEXT_MAX);if(!put)return sfc_fail("CAPACITY","I33 CAPACITY: finish surface value memory");
    SfcText put_text={put,0,SFC_TEXT_MAX,true};const GeoFrame *o=&g_sfc.target_frame;
    sfc_put(&put_text,"{\"id\":%u,\"boundaryId\":%u,\"structureSide\":%d,\"frame\":{\"origin\":[%lld,%lld,%lld],\"U\":\"%c%c\",\"V\":\"%c%c\",\"N\":\"%c%c\"},\"name\":",
        (unsigned)finish_id,(unsigned)surface_id,(int)g_sfc.side,(long long)o->origin.x,(long long)o->origin.y,(long long)o->origin.z,
        sfc_axis_sign(o->axis_u),sfc_axis_letter(o->axis_u),sfc_axis_sign(o->axis_v),sfc_axis_letter(o->axis_v),sfc_axis_sign(o->normal),sfc_axis_letter(o->normal));
    if(put_text.ok&&geo_json_canonical(j,name,put+put_text.used,put_text.capacity-put_text.used))put_text.used+=strlen(put+put_text.used);else put_text.ok=false;
    sfc_put(&put_text,",\"obstacles\":");
    if(put_text.ok&&geo_json_canonical(j,obstacles,put+put_text.used,put_text.capacity-put_text.used))put_text.used+=strlen(put+put_text.used);else put_text.ok=false;
    sfc_put(&put_text,"}");
    GeoJson finish;bool parsed=put_text.ok&&app_json_parse_n(&finish,put,put_text.used);free(put);
    if(!parsed){if(put_text.ok)geo_json_free(&finish);return sfc_fail("CAPACITY","I33 CAPACITY: finish surface value");}
    bool put_ok=fs_put(w,&finish,0);geo_json_free(&finish);
    if(!put_ok)return sfc_fail_kept(g_fs_diagnostic==FS_DIAGNOSTIC_CAPACITY?"CAPACITY":"INVALID");
    g_sfc.boundary_id=surface_id;g_sfc.placement_id=surface_id;g_sfc.finish_id=finish_id;
    if(!sfc_target_shas(w,&g_sfc))return sfc_fail("CAPACITY","I33 CAPACITY: target definition fingerprint text");
    g_sfc_code=NULL;return true;
}
static int g_sfc_operations;
static bool sfc_batch_operation(World *candidate,GeoJson *j,int t)
{
    /* One explicit copy per candidate: R41a never batches several new faces. */
    if(++g_sfc_operations>1)return sfc_fail("SCHEMA","R41a: one saved-space finish copy per candidate; preview another copy separately");
    return sfc_operation(candidate,j,t);
}
static void sfc_json_frame(const GeoFrame *f)
{
    printf("{\"origin\":[%lld,%lld,%lld],\"U\":\"%c%c\",\"V\":\"%c%c\",\"N\":\"%c%c\"}",
        (long long)f->origin.x,(long long)f->origin.y,(long long)f->origin.z,
        sfc_axis_sign(f->axis_u),sfc_axis_letter(f->axis_u),sfc_axis_sign(f->axis_v),sfc_axis_letter(f->axis_v),sfc_axis_sign(f->normal),sfc_axis_letter(f->normal));
}
static void sfc_json_loop(const PolygonLoop2 *l,bool fixity)
{
    fputs("{\"vertices\":[",stdout);
    for(size_t i=0;i<l->count;++i)printf("%s[%lld,%lld]",i?",":"",(long long)l->v[i].u,(long long)l->v[i].v);
    fputs("]",stdout);
    if(fixity){fputs(",\"fixity\":[",stdout);for(size_t i=0;i<l->count;++i)printf("%s\"%s\"",i?",":"",l->fixity[i]==EDGE_FREE?"FREE":"FIXED");putchar(']');}
    putchar('}');
}
/* Non-geometric explanation for the same history step (D41a). The project id
 * is the caller's: it is bound by the project attachment, not by the World. */
static void sfc_json_provenance(const SfcPlan *p)
{
    fputs("{\"schema\":\"" SFC_PROVENANCE_SCHEMA "\",\"modelId\":",stdout);js_string(p->model_id);
    printf(",\"inputSha256\":\"%s\",\"resultSha256\":\"%s\",\"faceKey\":{\"kind\":\"" SFC_FACE_KIND "\",\"placementId\":%u},\"sourceSha256\":\"%s\",\"sourceFrame\":",
        p->input_sha,p->result_sha,(unsigned)p->face_placement,p->source_sha);
    sfc_json_frame(&p->source_frame);
    printf(",\"structureSide\":%d,\"retreat\":%lld,\"targetFrame\":",(int)p->side,(long long)p->retreat);sfc_json_frame(&p->target_frame);
    printf(",\"targets\":[{\"type\":\"boundary\",\"id\":%u,\"definitionSha256\":\"%s\"},{\"type\":\"placement\",\"id\":%u,\"definitionSha256\":\"%s\"},"
           "{\"type\":\"finish-surface\",\"id\":%u,\"definitionSha256\":\"%s\"}]}",
        (unsigned)p->boundary_id,p->boundary_sha,(unsigned)p->placement_id,p->placement_sha,(unsigned)p->finish_id,p->finish_sha);
}
static void json_space_finish_copy_preview(void)
{
    char error[sizeof g_engineering_error];snprintf(error,sizeof error,"%s",g_engineering_error[0]?g_engineering_error:scene_last_error());
    const World *after=&g_preview.transaction->after;
    printf("{\"token\":%u,\"valid\":%s,\"revision\":%llu,\"schema\":\"" SFC_PREVIEW_SCHEMA "\",\"capability\":%s",
        g_preview.token,g_preview.valid?"true":"false",(unsigned long long)g_preview.revision,SFC_CAPABILITY_DECLARED?"\"" SFC_CAPABILITY "\"":"null");
    if(g_preview.valid){
        g_sfc_staged=g_sfc;g_sfc_token=g_preview.token;
        SpaceBoundarySurface b;PlacementSurface p;const FinishSurface *f=fs_find(after,g_sfc.finish_id);
        app_boundary_read(after,g_sfc.boundary_id,&b);app_placement_read(after,g_sfc.placement_id,&p);
        GeoVector3 n=g_sfc.source_frame.normal;if(g_sfc.side<0)n=geo_vector_negate(n);
        printf(",\"retreat\":{\"distance\":%lld,\"structureSide\":%d,\"n\":\"%c%c\",\"direction\":\"%s\"}",
            (long long)g_sfc.retreat,(int)g_sfc.side,sfc_axis_sign(n),sfc_axis_letter(n),g_sfc.retreat?"-n":"coplanar");
        fputs(",\"sourceFrame\":",stdout);sfc_json_frame(&g_sfc.source_frame);
        fputs(",\"targetFrame\":",stdout);sfc_json_frame(&g_sfc.target_frame);
        printf(",\"created\":{\"boundary\":{\"id\":%u,\"kind\":\"%s\",\"outline\":",(unsigned)b.id,sfc_kind_word(b.kind));sfc_json_loop(&b.outline,true);
        fputs(",\"holes\":[",stdout);for(size_t h=0;h<b.hole_count;++h){if(h)putchar(',');sfc_json_loop(&b.holes[h],true);}
        printf("]},\"placement\":{\"id\":%u,\"boundaryId\":%u,\"frame\":",(unsigned)p.id,(unsigned)p.boundary_id);sfc_json_frame(&p.frame);
        printf("},\"finishSurface\":{\"id\":%u,\"boundaryId\":%u,\"name\":",(unsigned)f->id,(unsigned)f->boundary_id);js_string(f->name);
        fputs(",\"frame\":",stdout);sfc_json_frame(&f->frame);printf(",\"structureSide\":%d,\"obstacles\":[",(int)f->side);
        for(uint32_t k=0;k<f->obstacle_count;++k){char text[16];fs_obstacle_text(&f->obstacles[k],text);printf("%s\"%s\"",k?",":"",text);}
        fputs("]}},\"provenance\":",stdout);sfc_json_provenance(&g_sfc);
    }
    fputs(",\"violations\":[",stdout);
    if(!g_preview.valid){
        size_t n=strcspn(error,": ");char clause[24];snprintf(clause,sizeof clause,"%.*s",(int)(n<sizeof clause-1?n:sizeof clause-1),error);
        fputs("{\"status\":",stdout);js_string(g_sfc_code&&!strcmp(g_sfc_code,"CAPACITY")?"UNSUPPORTED":"INVALID");
        fputs(",\"code\":",stdout);js_string(g_sfc_code?g_sfc_code:"INVALID");
        fputs(",\"clause\":",stdout);js_string(clause);fputs(",\"message\":",stdout);js_string(error);putchar('}');
    }
    fputs("]}",stdout);
}
/* Called by batch_confirm after kind 4 publishes the exact sealed candidate. */
static void json_space_finish_copy_confirmed(uint32_t token)
{
    if(g_sfc_token!=token)return;
    fputs(",\"provenance\":",stdout);sfc_json_provenance(&g_sfc_staged);
}
static void cmd_space_finish_copy_read(void)
{
    printf("{\"ok\":true,\"schema\":\"" SFC_SCHEMA "\",\"capability\":%s,\"declared\":%s,\"revision\":%llu,"
           "\"capacity\":{\"boundaries\":%d,\"placements\":%d,\"finishSurfaces\":%d,\"holes\":%d,\"vertices\":%d,\"obstacles\":%d,\"nameBytes\":%d}}\n",
        SFC_CAPABILITY_DECLARED?"\"" SFC_CAPABILITY "\"":"null",SFC_CAPABILITY_DECLARED?"true":"false",(unsigned long long)g_definition_revision,
        WORLD_MAX_BOUNDARIES,WORLD_MAX_PLACEMENTS,FS_MAX,POLY_MAX_HOLES,POLY_MAX_VERTICES,FS_OBSTACLE_MAX,FS_NAME_MAX);
}
static void cmd_space_finish_copy_preview(const char *path)
{
    g_sfc_code=NULL;g_sfc_operations=0;
    batch_preview(path,SFC_SCHEMA,"Expected " SFC_SCHEMA ", expectedRevision and one operation",
        "World changed; read the saved model and preview again","Cannot allocate saved-space finish copy candidate","saved-space-finish-copy",4,
        sfc_batch_operation,json_space_finish_copy_preview);
}
static void cmd_space_finish_copy_confirm(const char *arg)
{ batch_confirm(arg,4,"Missing, invalid or unrelated saved-space finish copy token","Saved-space finish copy preview expired; read and preview again"); }
static void cmd_space_finish_copy_cancel(const char *arg)
{ batch_cancel(arg,4,"Cancel requires a saved-space finish copy token"); }
