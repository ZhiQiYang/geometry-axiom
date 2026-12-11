/* W8-S1: one sealed H candidate for an ordered set of explicitly selected
 * faces. Geometry stays in the existing immutable W generators; the batch
 * owns no saved definition, result cache, recipe owner or second ID space. */
#define FRAMING_BATCH_MAX WORLD_MAX_PLACEMENTS

/* H2/W8_NATIVE_CAPACITY: batch-only read; existing single-face wire is unchanged.
 * Values are read from the same native structures/macros used by preflight. */
static void cmd_framing_template_batch_read(void)
{
    char fingerprint[65];
    if(!framing_template_context())return;
    if(!eng_definition_hash(&g_world,fingerprint)){eng_bridge_error("FINGERPRINT","無法讀取完整 World 指紋");return;}
    printf("{\"ok\":true,\"history_changed\":false,\"schema\":\"framing-template-batch-read/1\",\"revision\":\"%llu\",\"contextKey\":\"%s\",\"definitionFingerprint\":\"%s\",\"maxFaces\":%u,\"templates\":[\"flat-ceiling/1\",\"flat-ceiling/2\"],\"boundaries\":[",
        (unsigned long long)g_definition_revision,g_framing_context,fingerprint,FRAMING_BATCH_MAX);
    for(size_t i=0;i<world_boundary_count(&g_world);++i)printf("%s%u",i?",":"",world_boundary_at(&g_world,i)->id);
    struct {const char *name;size_t used,limit;} resources[]={
        {"timbers",g_world.wood.timber_count,WORLD_MAX_TIMBERS},
        {"guides",geo_guides_count(&g_world.geo.guide_lines),WORLD_MAX_GUIDES},
        {"placements",world_placement_count(&g_world),WORLD_MAX_PLACEMENTS},
        {"grids",g_world.wood.grid_applications.count,WORLD_MAX_GRIDS},
        {"finishSurfaces",g_world.wood.finish_surfaces.count,FS_MAX},
        {"panelFills",g_world.wood.finish_surfaces.fill_count,FS_MAX},
        {"derivedPlacements",g_world.wood.finish_surfaces.host_count,FS_MAX},
        {"namedValues",geo_named_values_count(&g_world.geo.named_values),GEO_NAMED_VALUE_CAPACITY},
    };
    fputs("],\"resources\":{",stdout);
    for(size_t i=0;i<sizeof resources/sizeof resources[0];++i){
        if(i)putchar(',');js_string(resources[i].name);
        printf(":{\"used\":%zu,\"limit\":%zu}",resources[i].used,resources[i].limit);
    }
    fputs("}}\n",stdout);
}

typedef struct {
    FramingTemplateCall call;
    const char *code,*resource;
    char error[512];
    size_t cumulative,required,limit;
    bool planned;
} FramingBatchFace;
typedef struct {
    FramingBatchFace faces[FRAMING_BATCH_MAX];
    size_t count,added,existing;
    int failed;
    const char *global_code; /* request-wide seal failure: no culprit face */
    bool counts_complete;
    const World *before;
} FramingBatchCall;

static void framing_batch_failure(FramingBatchCall *b,size_t i,const char *code,const char *error)
{
    FramingBatchFace *f=&b->faces[i];f->code=code;
    snprintf(f->error,sizeof f->error,"%s",error&&*error?error:"完整批次候選不成立");
    if(b->failed<0)b->failed=(int)i;
}
static void framing_batch_limit(FramingBatchCall *b,size_t i,const char *resource,size_t required,size_t limit)
{
    if(required<=limit||b->faces[i].code)return;
    char error[256];snprintf(error,sizeof error,"CAPACITY: face %zu boundary %u exceeds %s: %zu > %zu; no face committed",
        i,b->faces[i].call.boundary,resource,required,limit);
    framing_batch_failure(b,i,"CAPACITY",error);
    b->faces[i].resource=resource;b->faces[i].required=required;b->faces[i].limit=limit;
}
/* W8_GLOBAL_SEAL: the shared revision/context/fingerprint belong to the whole
 * request, so a stale or foreign seal is reported once with failedFace null. */
static const char *framing_batch_seal(GeoJson *j)
{
    char context[65],hash[65],actual[65];uint64_t revision;
    if(!timber_edit_revision(j,geo_json_member(j,0,"expectedRevision"),&revision)||
       !geo_json_string(j,geo_json_member(j,0,"contextKey"),context,sizeof context)||!boundary_pair_host_key(context)||
       !geo_json_string(j,geo_json_member(j,0,"definitionFingerprint"),hash,sizeof hash)||!boundary_pair_host_key(hash)){
        eng_fail("共同來源封印需 expectedRevision、contextKey 與 definitionFingerprint");return "SCHEMA";
    }
    if(!g_framing_context[0]||strcmp(context,g_framing_context)){eng_fail("工作區 contextKey 已失效，請重新讀取");return "CONTEXT";}
    if(revision!=g_definition_revision||!eng_definition_hash(&g_world,actual)||strcmp(hash,actual)){eng_fail("來源或 World 指紋已變更，請重新讀取");return "STALE";}
    return NULL;
}
static bool framing_batch_parse(GeoJson *j,FramingBatchCall *b)
{
    int faces=geo_json_member(j,0,"faces");
    if(!geo_json_keys(j,0,"schema,expectedRevision,contextKey,definitionFingerprint,faces","")||
       !framing_template_word(j,0,"schema","framing-template-batch-generate/1")||
       faces<0||j->tokens[faces].type!=GEO_J_ARRAY||j->tokens[faces].size<1||j->tokens[faces].size>FRAMING_BATCH_MAX)
        {char error[192];snprintf(error,sizeof error,"需 framing-template-batch-generate/1、共同來源封印與 1–%u 個明選面",FRAMING_BATCH_MAX);return eng_fail(error);}
    b->existing=g_world.wood.timber_count;b->failed=-1;
    if((b->global_code=framing_batch_seal(j))){b->count=0;b->counts_complete=false;return true;}
    b->count=(size_t)j->tokens[faces].size;b->counts_complete=true;size_t marks=0,planned=0;
    for(size_t i=0;i<b->count;++i){
        FramingBatchFace *f=&b->faces[i];FramingTemplateCall *c=&f->call;int row=geo_json_at(j,faces,(int)i);
        int tpl=geo_json_member(j,row,"template");uint32_t version=0;
        c->failure_code="SCHEMA";g_engineering_error[0]=0;
        /* Batch admission is intentionally independent of future single-face
         * parser extensions (#477/#478/#503). Unknown capabilities never opt in. */
        bool complete_template=tpl>=0&&eng_u32(j,geo_json_member(j,tpl,"version"),&version,false);
        bool allowed_tuple=complete_template&&framing_template_word(j,tpl,"id","flat-ceiling")&&(version==1||version==2); /* H2_BATCH_FULL_TUPLE */
        if(complete_template&&!allowed_tuple){
            (void)eng_u32(j,geo_json_member(j,row,"boundaryId"),&c->boundary,false);
            (void)eng_u32(j,geo_json_member(j,row,"on"),&c->on,false);
            framing_batch_failure(b,i,"UNSUPPORTED_SCOPE","整批僅開放完整 flat-ceiling/1 與 flat-ceiling/2 配方；L 形、R-butt、普通孔、單樑與單柱須另有整批組合驗證");
        }else if(!framing_template_parse_at(j,row,0,c,true)){
            framing_batch_failure(b,i,c->failure_code,g_engineering_error);
        }else{
            for(size_t k=0;k<i;++k)if(b->faces[k].call.boundary==c->boundary){
                framing_batch_failure(b,i,"DUPLICATE_BOUNDARY","同批不得重複邊界，另選框架也不能將同一邊界生成兩次");break;
            }
            if(!f->code){
                if(!framing_template_scope(c))framing_batch_failure(b,i,c->failure_code,g_engineering_error);
                else f->planned=true;
            }
        }
        if(f->planned){++planned;b->added+=c->plan.count;marks+=c->plan.mark_count;}
        else b->counts_complete=false;
        f->cumulative=b->existing+b->added;
        framing_batch_limit(b,i,"timbers",f->cumulative,WORLD_MAX_TIMBERS);
        framing_batch_limit(b,i,"guides",geo_guides_count(&g_world.geo.guide_lines)+marks,WORLD_MAX_GUIDES);
        framing_batch_limit(b,i,"placements",world_placement_count(&g_world)+planned,WORLD_MAX_PLACEMENTS);
        framing_batch_limit(b,i,"grids",g_world.wood.grid_applications.count+planned,WORLD_MAX_GRIDS);
        framing_batch_limit(b,i,"finishSurfaces",g_world.wood.finish_surfaces.count+planned,FS_MAX);
        framing_batch_limit(b,i,"panelFills",g_world.wood.finish_surfaces.fill_count+planned,FS_MAX);
        framing_batch_limit(b,i,"derivedPlacements",g_world.wood.finish_surfaces.host_count+planned,FS_MAX);
        framing_batch_limit(b,i,"namedValues",geo_named_values_count(&g_world.geo.named_values)+marks,GEO_NAMED_VALUE_CAPACITY);
    }
    return true;
}
static bool framing_batch_evaluate(void *after,GeoEvalContext *sources,void *opaque)
{
    (void)sources;FramingBatchCall *b=opaque;World *w=after;bool ok=true;size_t at=0;
    const World *previous=g_subgrid_before;bool capturing=g_reference_capturing,deferred=g_reference_validation_deferred;
    g_subgrid_before=b->before;g_reference_capturing=true;
    for(at=0;at<b->count&&ok;++at)ok=b->faces[at].call.reuse||framing_template_put_host(w,&b->faces[at].call);
    if(!ok){--at;goto failed;}
    if(!(ok=world_revalidate(w)))goto failed; /* W8_HOSTS_COMPLETE */
    /* Only ordinary spec/guide parsing is deferred, on this private candidate.
     * Grid admission uses the same W function as the single-face parser. */
    g_reference_validation_deferred=true;
    for(at=0;at<b->count&&ok;++at)ok=framing_template_put_grid(w,&b->faces[at].call,true)&&framing_template_put_marks(w,&b->faces[at].call);
    g_reference_validation_deferred=deferred;
    if(!ok){--at;goto failed;}
    if(!(ok=world_revalidate(w)))goto failed; /* W8_LINES_COMPLETE */
    for(at=0;at<b->count&&ok;++at)ok=framing_template_put_members(w,&b->faces[at].call);
    if(!ok){--at;goto failed;}
    if(!(ok=world_revalidate(w)))goto failed; /* W8_COMPLETE_NATIVE_VALIDATION */
    for(at=0;at<b->count&&ok;++at)ok=framing_template_check_values(w,&b->faces[at].call);
    if(!ok){--at;goto failed;}
    goto done;
failed:
    /* A global validator failure is a batch failure, not an invented culprit.
     * A local stage/check failure retains the exact face that produced it. */
    if(at<b->count)framing_batch_failure(b,at,"NATIVE_INVALID",g_engineering_error[0]?g_engineering_error:g_revalidate_error[0]?g_revalidate_error:scene_last_error());
done:
    if(!ok&&!g_engineering_error[0])eng_fail(g_revalidate_error[0]?g_revalidate_error:scene_last_error()[0]?scene_last_error():"完整批次原生驗證失敗");
    g_reference_validation_deferred=deferred;g_subgrid_before=previous;g_reference_capturing=capturing;return ok;
}
static void framing_batch_json(const FramingBatchCall *b,const World *w,bool valid)
{
    printf("{\"schema\":\"framing-template-batch-preview/1\",\"valid\":%s,\"token\":",valid?"true":"false");
    if(valid)printf("%u",g_preview.token);else fputs("null",stdout);
    printf(",\"revision\":\"%llu\",\"existingMembers\":%zu,\"addedMembers\":%zu,\"totalMembers\":%zu,\"capacity\":%u,\"countsComplete\":%s,\"failedFace\":",
        (unsigned long long)g_definition_revision,b->existing,b->added,b->existing+b->added,WORLD_MAX_TIMBERS,b->counts_complete?"true":"false");
    if(b->failed>=0)printf("%d",b->failed);else fputs("null",stdout);
    fputs(",\"faces\":[",stdout);
    for(size_t i=0;i<b->count;++i){const FramingBatchFace *f=&b->faces[i];const FramingTemplateCall *c=&f->call;
        printf("%s{\"index\":%zu,\"boundaryId\":%u,\"on\":%u,\"memberCount\":%zu,\"cumulativeMembers\":%zu,\"code\":",i?",":"",i,c->boundary,c->on,f->planned?c->plan.count:0,f->cumulative);
        js_string(f->code?f->code:valid?"OK":"PLANNED");fputs(",\"error\":",stdout);js_string(f->error);
        if(f->resource){fputs(",\"resource\":",stdout);js_string(f->resource);printf(",\"required\":%zu,\"limit\":%zu",f->required,f->limit);}
        if(valid){fputs(",\"preview\":",stdout);framing_template_json_preview(c,w);}
        putchar('}');
    }
    fputs("]}",stdout);
}
static void framing_batch_reject(const FramingBatchCall *b,const char *code,const char *error)
{
    fputs("{\"ok\":false,\"history_changed\":false,\"code\":",stdout);js_string(code);
    fputs(",\"error\":",stdout);js_string(error);fputs(",\"preview\":",stdout);framing_batch_json(b,NULL,false);fputs("}\n",stdout);
}
static void cmd_framing_template_batch_preview(const char *path)
{
    if(g_history.grouping){eng_bridge_error("HISTORY_GROUP","請先結束目前歷史群組");return;}
    if(g_preview.ready||g_pair_interactive.active){preview_pending_error();return;}
    GeoJson j;char *text;if(!framing_template_document(path,&j,&text))return;
    FramingBatchCall *b=calloc(1,sizeof *b);if(!b){eng_bridge_error("CAPACITY","批次候選記憶體不足");goto done;}
    g_engineering_error[0]=0;g_revalidate_error[0]=0;g_scene_last_error[0]=0;g_reference_issue_count=0;
    if(!framing_batch_parse(&j,b)){eng_bridge_error("SCHEMA",g_engineering_error);goto free_batch;}
    if(b->global_code){framing_batch_reject(b,b->global_code,g_engineering_error);goto free_batch;}
    if(b->failed>=0){const FramingBatchFace *f=&b->faces[b->failed];framing_batch_reject(b,f->code,f->error);goto free_batch;}
    if(!timber_edit_random_key(g_framing_owner)){eng_bridge_error("RANDOM","無法建立批次候選擁有碼");goto free_batch;}
    AppWorldCandidate *transaction=app_world_candidate_create(&g_world);
    if(!transaction){eng_bridge_error("CAPACITY","完整 World 候選記憶體不足");goto free_batch;}
    b->before=&transaction->before;
    for(size_t i=0;i<b->count;++i)b->faces[i].call.before=b->before;
    g_framing_invocations+=b->count;identity_drop_serials();
    bool valid=app_world_candidate_evaluate(transaction,framing_batch_evaluate,b)==GEO_CANDIDATE_OK;
    if(valid)valid=app_world_candidate_seal(transaction);
    char hash[65];if(valid)valid=eng_definition_hash(&transaction->after,hash);
    if(!valid){framing_batch_reject(b,"NATIVE_INVALID",g_engineering_error[0]?g_engineering_error:"完整批次候選封存失敗");app_world_candidate_destroy(transaction);identity_drop_serials();goto free_batch;}
    for(size_t i=0;i<b->count;++i)snprintf(b->faces[i].call.candidate_fingerprint,65,"%s",hash);
    char *label="framing-template-batch-transaction";
    if(!reference_stage(transaction,&label,1,true)){
        app_world_candidate_destroy(transaction);identity_drop_serials();
        if(g_reference_preview_blocked)preview_pending_error();else eng_bridge_error("CAPACITY","Preview token capacity exhausted; restart the service");goto free_batch;
    }
    g_preview.engineering_batch=true;g_framing_token=g_preview.token;
    printf("{\"ok\":true,\"history_changed\":false,\"ownerKey\":\"%s\",\"preview\":",g_framing_owner);
    framing_batch_json(b,&transaction->after,true);fputs("}\n",stdout);
free_batch:free(b);
done:geo_json_free(&j);free(text);
}
static void cmd_framing_template_batch_token(const char *arg,bool cancel)
{framing_template_token(arg,cancel,"framing-template-batch-transaction");}
