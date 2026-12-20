/* I8/I8a: one atomic entry point shared by file parser, CLI, GDI and bridge. */
static bool g_pair_internal;   /* D16a: set only while a boundary-pair route re-enters the parser */
/* I8b(c): token of the pair candidate the host entry built (0 = none), and the
 * host entry ending that candidate with its token and owner key. */
static uint32_t g_pair_host_token;
static bool g_pair_host_route;
typedef struct {
    bool ready, valid;
    bool engineering_batch, assembly_batch, profile_batch, finish_batch, definition_import, timber_batch, pair_batch, pf6_batch, panel_fill_snapshot_batch;
    AsmDiagnostic assembly_diagnostic;
    uint64_t revision;
    uint32_t token;
    AppWorldCandidate *transaction;
    char command[SCENE_MAX_LINE];
    ReferenceIssue issues[REFERENCE_MAX_ISSUES];
    size_t issue_count;
    AppIdentityKey identity_explicit[APP_IDENTITY_MARK_CAPACITY];
    size_t identity_explicit_count;
    bool identity_explicit_overflow;
} ReferencePreview;
static ReferencePreview g_preview;
static uint32_t g_preview_serial;
/* These retained candidates have an exclusive host lease and their own exact
 * cancellation capability. A feature tag identifies the cancellation route,
 * never authority for another request from that same feature to replace it.
 * Ordinary/reference and batch previews retain their existing soft replacement
 * contract. Scene load owns a separate slot and is deliberately absent here. */
static const char *reference_preview_exclusive_owner(void)
{
    if(!g_preview.ready)return NULL;
    if(g_preview.engineering_batch&&!strcmp(g_preview.command,"framing-template-transaction"))return "framing-template"; /* Y3_TYPED_R03_OWNER */
    if(g_preview.timber_batch)return "timber-edit";
    if(g_preview.pair_batch)return "boundary-pair";
    if(g_preview.pf6_batch)return "panel-fill-builder";
    if(g_preview.engineering_batch&&g_preview.panel_fill_snapshot_batch)return "panel-fill-snapshot";
    return NULL;
}
static bool g_reference_preview_blocked;
static bool reference_preview_pending(void) { return g_preview.ready; }
static bool reference_preview_valid(void) { return g_preview.ready && g_preview.valid; }
static uint32_t reference_preview_token(void) { return g_preview.token; }

typedef struct {
    const AppIdentityKey *keys;size_t count;bool overflow,scratch,activate;
} AppIdentityCommit;
static bool app_world_identity_finalize(AppWorldCandidate *candidate,void *opaque)
{
    const AppIdentityCommit *commit=opaque;
    char problem[192];
    if(candidate->before.app.identity_active&&!identity_check_world(&candidate->before,problem,sizeof problem)){
        identity_fail(problem);identity_drop_serials();set_revalidate_error(g_scene_last_error);return false;
    }
    if(commit->activate){
        if(candidate->before.app.identity_active||!candidate->after.app.identity_active){
            identity_fail("I71: 身分帳啟用候選與原狀態不符");
            identity_drop_serials();set_revalidate_error(g_scene_last_error);return false;
        }
    }else candidate->after.app.identity_active=candidate->before.app.identity_active;
    bool ok=commit->scratch?identity_prepare_scratch(&candidate->before,&candidate->after):
        identity_prepare(&candidate->before,&candidate->after,commit->keys,commit->count,commit->overflow);
    if(!ok)set_revalidate_error(g_scene_last_error);
    return ok;
}
/* Only retained confirmation uses this wrapper. Its recorded deletion keys
 * belong to the retained candidate; previews never prepare marks or serials. */
static bool app_world_candidate_revalidate_retained(AppWorldCandidate *candidate,const World *live)
{
    identity_drop_serials();
    if(candidate!=g_preview.transaction)return false;
    AppIdentityCommit commit={g_preview.identity_explicit,g_preview.identity_explicit_count,g_preview.identity_explicit_overflow,false,false};
    bool ok=app_world_candidate_revalidate_commit(candidate,live,app_world_identity_finalize,&commit);
    if(!ok)identity_drop_serials();
    return ok;
}

static void reference_pose_text(const World *w,int index,char *out,size_t cap)
{
    if (index<0 || !w->wood.timbers[index].placed) { snprintf(out,cap,"unavailable"); return; }
    const Timber *t=&w->wood.timbers[index];
    snprintf(out,cap,"surface %u origin [%lld,%lld,%lld] axes [%lld,%lld,%lld]/[%lld,%lld,%lld]/[%lld,%lld,%lld]",
        w->wood.anchors[index].placement_id,(long long)t->origin.x,(long long)t->origin.y,(long long)t->origin.z,
        (long long)t->axis_length.x,(long long)t->axis_length.y,(long long)t->axis_length.z,
        (long long)t->axis_a.x,(long long)t->axis_a.y,(long long)t->axis_a.z,
        (long long)t->axis_b.x,(long long)t->axis_b.y,(long long)t->axis_b.z);
}

static void reference_guide_text(const World *w,uint32_t id,char *out,size_t cap)
{
    const GuideLine *g=world_find_guide(w,id);
    const PlacementSurface *p=g?world_find_placement(w,g->placement_id):NULL;
    if (!g || !g->resolved || !p) { snprintf(out,cap,"unavailable"); return; }
    Vector3 along=g->direction==GUIDE_ALONG_U?p->frame.axis_u:p->frame.axis_v;
    Vector3 cross=g->direction==GUIDE_ALONG_U?p->frame.axis_v:p->frame.axis_u;
    snprintf(out,cap,"surface %u %c=%lld world [%lld,%lld,%lld] direction [%lld,%lld,%lld]",
        g->placement_id,g->direction==GUIDE_ALONG_U?'v':'u',(long long)g->offset,
        (long long)(p->frame.origin.x+cross.x*g->offset),(long long)(p->frame.origin.y+cross.y*g->offset),(long long)(p->frame.origin.z+cross.z*g->offset),
        (long long)along.x,(long long)along.y,(long long)along.z);
}

static bool reference_grid_changed(const World *,const World *,uint32_t);
static bool reference_guide_changed(const World *,const World *,uint32_t);
static void reference_subgrid_text(const World *,uint32_t,FILE *);
static void reference_object_preview(FILE *);

static bool grid_axis_stagger_equal(const GridAxisDef *,const GridAxisDef *);
static bool reference_axis_definition_equal(const GridAxisDef *a,const GridAxisDef *z)
{
    if (a->source!=z->source || a->card_length!=z->card_length || !grid_axis_stagger_equal(a,z)) return false;
    if (a->source==GRID_SRC_NONE) return true;
    if (a->source==GRID_SRC_EXPLICIT)
        return a->count==z->count && a->count<=GRID_MAX_LINES &&
            !memcmp(a->coords,z->coords,a->count*sizeof *a->coords);
    if (a->source==GRID_SRC_SERIES || a->source==GRID_SRC_REPEAT)
        return a->start==z->start && a->step==z->step &&
            (a->source==GRID_SRC_REPEAT || a->series_count==z->series_count);
    return a->body==z->body && a->gap==z->gap && a->anchor==z->anchor &&
        a->anchor_explicit==z->anchor_explicit;
}

static bool grid_axis_stagger_equal(const GridAxisDef *a,const GridAxisDef *z)
{
    if(a->stagger_set!=z->stagger_set || a->stagger!=z->stagger) return false;
    if(a->parameters[5].set!=z->parameters[5].set) return false;
    return !a->parameters[5].set || (a->parameters[5].parameter_id==z->parameters[5].parameter_id &&
        a->parameters[5].field_id==z->parameters[5].field_id);
}

static bool reference_system_changed(const World *before,const World *after,uint32_t id)
{
    const GridSystem *a=world_find_grid_system(before,id),*z=world_find_grid_system(after,id);
    if (!a || !z) return a!=z;
    const GridCardReference *ac=&a->card_reference,*zc=&z->card_reference;
    return ac->set!=zc->set || ac->parameter_id!=zc->parameter_id || ac->fields[0]!=zc->fields[0] || ac->fields[1]!=zc->fields[1] ||
        a->rule_count!=z->rule_count || a->next_rule_key!=z->next_rule_key ||
        memcmp(a->rules,z->rules,sizeof a->rules) || strcmp(a->name,z->name) || app_grid_system_main_along(before,id)!=app_grid_system_main_along(after,id) ||
        !reference_axis_definition_equal(&a->axis[0],&z->axis[0]) ||
        !reference_axis_definition_equal(&a->axis[1],&z->axis[1]);
}

static bool reference_boundary_geometry_changed(const SpaceBoundarySurface *a,const SpaceBoundarySurface *z)
{
    if (!a || !z) return a!=z;
    char ah[65],zh[65]; boundary_geometry_hash(a,ah); boundary_geometry_hash(z,zh);
    return a->id!=z->id || !ah[0] || !zh[0] || strcmp(ah,zh);
}

static bool reference_boundary_changed(const World *before,const World *after,uint32_t id)
{
    if (reference_boundary_geometry_changed(world_find_boundary(before,id),world_find_boundary(after,id))) return true;
    const BoundaryVertexKeys *a=world_find_vertex_keys(before,id),*z=world_find_vertex_keys(after,id);
    if (!a || !z) return a!=z;
    if (a->loop_count!=z->loop_count || a->next_key!=z->next_key) return true;
    for (size_t l=0;l<a->loop_count;++l)
        if (a->counts[l]!=z->counts[l] || memcmp(a->keys[l],z->keys[l],a->counts[l]*sizeof *a->keys[l])) return true;
    return false;
}

static bool reference_binding_changed(const World *before,const World *after,uint32_t id)
{
    const GridBinding *a=world_find_grid_binding(before,id),*z=world_find_grid_binding(after,id);
    if (!a || !z) return a!=z;
    if (a->boundary_id!=z->boundary_id || a->system_id!=z->system_id || a->vertex_key!=z->vertex_key ||
        memcmp(a->cell,z->cell,sizeof a->cell) || memcmp(a->anchor_num,z->anchor_num,sizeof a->anchor_num) ||
        memcmp(a->anchor_den,z->anchor_den,sizeof a->anchor_den) ||
        reference_system_changed(before,after,a->system_id) ||
        reference_boundary_geometry_changed(world_find_boundary(before,a->boundary_id),world_find_boundary(after,z->boundary_id))) return true;
    SurfacePoint2 av,zv;
    bool ap=boundary_vertex_by_key(before,a->boundary_id,a->vertex_key,&av);
    bool zp=boundary_vertex_by_key(after,z->boundary_id,z->vertex_key,&zv);
    return ap!=zp || !ap || av.u!=zv.u || av.v!=zv.v;
}
static void reference_guide_clip_text(const World *w,uint32_t id,FILE *out)
{
    const GuideLine *g=world_find_guide(w,id);
    const PlacementSurface *p=g?world_find_placement(w,g->placement_id):NULL;
    if (!g || !p || !g->resolved) { fputs("unavailable",out); return; }
    SurfaceSegment2 segs[GUIDE_MAX_SEGMENTS];
    size_t n=guide_line_get_local_segments(p,world_placement_boundary(w,p),g,segs,GUIDE_MAX_SEGMENTS);
    fputc('{',out);
    for (size_t i=0;i<n;++i) fprintf(out,"%s[%lld,%lld]-[%lld,%lld]",i?",":"",
        (long long)segs[i].start.u,(long long)segs[i].start.v,(long long)segs[i].end.u,(long long)segs[i].end.v);
    fputc('}',out);
}

#ifdef _WIN32
static bool reference_gdi_confirm(HWND window, World *world)
{
    if (!g_preview.ready) return false;
    char text[32768]; size_t used=0; bool truncated=false;
    int n=snprintf(text,sizeof text,"I8a 影響預覽：場景尚未改動。\n%s\n\n",g_preview.command);
    used=(size_t)n;
    FILE *details=tmpfile();
    if (!details) {
        MessageBoxW(window,L"無法產生完整預覽明細，未提交。請使用網頁或 CLI 檢視後確認。",L"需要完整預覽",MB_OK|MB_ICONWARNING);
        g_preview.ready=false; return false;
    }
    reference_object_preview(details);
    for (size_t i=0;i<geo_guides_count(&g_preview.transaction->before.geo.guide_lines);++i) {
        uint32_t id=geo_guides_values(&g_preview.transaction->before.geo.guide_lines)[i].id;
        if (!reference_guide_changed(&g_preview.transaction->before,&g_preview.transaction->after,id)) continue;
        fprintf(details,"guide %u visible: ",id);
        reference_guide_clip_text(&g_preview.transaction->before,id,details); fputs(" -> ",details);
        reference_guide_clip_text(&g_preview.transaction->after,id,details); fputc('\n',details);
    }
    long details_size=ftell(details);
    if (details_size<0 || (size_t)details_size>=sizeof text-used) truncated=true;
    else {
        rewind(details);
        size_t got=fread(text+used,1,(size_t)details_size,details);
        if (got!=(size_t)details_size) truncated=true;
        used+=got; text[used]='\0';
    }
    fclose(details);
    for (size_t i=0;i<g_preview.transaction->before.wood.timber_count;++i) {
        const Timber *t=&g_preview.transaction->before.wood.timbers[i]; if (!t->placed) continue;
        if (used+900>=sizeof text) { truncated=true; break; }
        int j=reference_timber_index(&g_preview.transaction->after,t->id); bool valid=j>=0 && g_preview.transaction->after.wood.timbers[j].placed;
        const TimberAnchor *a=&g_preview.transaction->before.wood.anchors[i];
        const PlacementSurface *p=world_find_placement(&g_preview.transaction->before,a->placement_id); SurfaceRegion2 f;
        bool along=a->length_direction==SURFACE_DIRECTION_POS_V || a->length_direction==SURFACE_DIRECTION_NEG_V;
        Coord old=0,newc=0;
        if (p && timber_a0_footprint_uv(p,t,a,&f)) old=(along?f.min_u:f.min_v)+t->size_a/2;
        if (valid) {
            const Timber *nt=&g_preview.transaction->after.wood.timbers[j]; const TimberAnchor *na=&g_preview.transaction->after.wood.anchors[j];
            p=world_find_placement(&g_preview.transaction->after,na->placement_id);
            if (p && timber_a0_footprint_uv(p,nt,na,&f)) newc=(along?f.min_u:f.min_v)+nt->size_a/2;
        }
        n=snprintf(text+used,sizeof text-used,"角材 %u：中線 %lld → %lld；長度 %lld → %lld mm%s\n",t->id,(long long)old,(long long)newc,(long long)t->length,
            valid?(long long)g_preview.transaction->after.wood.timbers[j].length:0,valid?"":"（已刪除或無法推導）"); used+=(size_t)n;
        char before[240],after[240];
        reference_pose_text(&g_preview.transaction->before,(int)i,before,sizeof before);
        reference_pose_text(&g_preview.transaction->after,j,after,sizeof after);
        n=snprintf(text+used,sizeof text-used,"  %s → %s\n",before,after); used+=(size_t)n;
    }
    for (size_t i=0;i<geo_guides_count(&g_preview.transaction->before.geo.guide_lines);++i) {
        uint32_t id=geo_guides_values(&g_preview.transaction->before.geo.guide_lines)[i].id; char before[240],after[240];
        reference_guide_text(&g_preview.transaction->before,id,before,sizeof before);
        reference_guide_text(&g_preview.transaction->after,id,after,sizeof after);
        if (!strcmp(before,after)) continue;
        if (used+600>=sizeof text) { truncated=true; break; }
        n=snprintf(text+used,sizeof text-used,"參考線 %u: %s → %s\n",id,before,after); used+=(size_t)n;
    }
    for (size_t i=0;i<g_preview.issue_count;++i) {
        if (used+600>=sizeof text) { truncated=true; break; }
        const ReferenceIssue *e=&g_preview.issues[i];
        n=snprintf(text+used,sizeof text-used,"\n角材 %u · %s\n預期：%s\n實際：%s\n",e->timber,e->clause,e->expected,e->actual); used+=(size_t)n;
    }
    if (truncated) {
        MessageBoxW(window,L"影響明細超過此視窗容量，未提交。請使用網頁或 CLI 檢視完整預覽後確認。",L"需要完整預覽",MB_OK|MB_ICONWARNING);
        g_preview.ready=false; return false;
    }
    WCHAR wide[32768]; utf8_to_wide(text,wide,32768);
    if (!g_preview.valid) { MessageBoxW(window,wide,L"變更無法套用",MB_OK|MB_ICONWARNING); g_preview.ready=false; return false; }
    if (MessageBoxW(window,wide,L"確認連動變更",MB_OKCANCEL|MB_ICONQUESTION)!=IDOK) { g_preview.ready=false; return false; }
    char command[64],*tokens[2]; snprintf(command,sizeof command,"confirm %u",g_preview.token);
    int count=split_tokens(command,tokens,2);
    return apply_interactive_tokens("confirm",1,tokens,count,world);
}
#endif

/* I8a: cells and visible clips are geometry, even without timber references. */
static bool reference_grid_changed(const World *before,const World *after,uint32_t id)
{
    const ReferenceGrid *a=world_find_grid(before,id),*z=world_find_grid(after,id);
    const PlacementSurface *ap=a?world_find_placement(before,a->placement_id):NULL;
    const PlacementSurface *zp=z?world_find_placement(after,z->placement_id):NULL;
    if (!a || !z || !ap || !zp || a->is_subgrid!=z->is_subgrid ||
        a->parent_id!=z->parent_id || a->placement_id!=z->placement_id || (!a->from_fill&&a->main_along!=z->main_along) ||
        a->from_system!=z->from_system || a->system_id!=z->system_id ||
        a->from_binding!=z->from_binding || a->binding_id!=z->binding_id ||
        a->from_fill!=z->from_fill || a->fill_id!=z->fill_id || a->fill_side!=z->fill_side ||
        a->lattice_cell!=z->lattice_cell || memcmp(a->lattice_cell_index,z->lattice_cell_index,sizeof a->lattice_cell_index) ||
        memcmp(a->cell_ref,z->cell_ref,sizeof a->cell_ref) || memcmp(a->divisions,z->divisions,sizeof a->divisions) ||
        memcmp(a->system_origin,z->system_origin,sizeof a->system_origin) ||
        ap->boundary_id!=zp->boundary_id || memcmp(&ap->rect,&zp->rect,sizeof ap->rect) ||
        memcmp(&ap->frame,&zp->frame,sizeof ap->frame)) return true;
    const SpaceBoundarySurface *ab=world_placement_boundary(before,ap),*zb=world_placement_boundary(after,zp);
    if (a->from_binding || a->from_fill) {
        if(a->from_fill){
            if(ap->component_count!=zp->component_count)return true;
            for(size_t c=0;c<ap->component_count;++c)if(reference_boundary_geometry_changed(&ap->components[c],&zp->components[c]))return true;
        }
        /* A finite/sample window cannot establish equality of an infinite
         * definition. Compare the exact lattice cache and the actual boundary,
         * including holes and fixity that a sample may never intersect. */
        return memcmp(a->lattice_base,z->lattice_base,sizeof a->lattice_base) ||
            memcmp(a->lattice_index,z->lattice_index,sizeof a->lattice_index) ||
            memcmp(a->lattice_step,z->lattice_step,sizeof a->lattice_step) ||
            !reference_axis_definition_equal(&a->axis[0],&z->axis[0]) ||
            !reference_axis_definition_equal(&a->axis[1],&z->axis[1]) ||
            (a->from_binding&&reference_binding_changed(before,after,a->binding_id)) ||
            reference_boundary_geometry_changed(ab,zb);
    }
    SurfaceRegion2 ac,zc;
    if (a->is_subgrid && (!grid_cell_bounds(before->wood.grid_applications.items,before->wood.grid_applications.count,a,ap,ab,&ac,NULL,0) ||
        !grid_cell_bounds(after->wood.grid_applications.items,after->wood.grid_applications.count,z,zp,zb,&zc,NULL,0) || memcmp(&ac,&zc,sizeof ac))) return true;
    for (int axis=0;axis<2;++axis) {
        Coord ax[GRID_MAX_LINES],zx[GRID_MAX_LINES]; size_t an=0,zn=0;
        bool av=grid_axis_lines_in(before->wood.grid_applications.items,before->wood.grid_applications.count,a,ap,ab,axis,ax,&an,NULL,0);
        bool zv=grid_axis_lines_in(after->wood.grid_applications.items,after->wood.grid_applications.count,z,zp,zb,axis,zx,&zn,NULL,0);
        if (!av || !zv || an!=zn || (an && memcmp(ax,zx,an*sizeof *ax))) return true;
        for (size_t k=0;k<an;++k) {
            SurfaceSegment2 as[GUIDE_MAX_SEGMENTS],zs[GUIDE_MAX_SEGMENTS];
            size_t na=grid_line_segments(before->wood.grid_applications.items,before->wood.grid_applications.count,a,ap,ab,axis,k,as,GUIDE_MAX_SEGMENTS);
            size_t nz=grid_line_segments(after->wood.grid_applications.items,after->wood.grid_applications.count,z,zp,zb,axis,k,zs,GUIDE_MAX_SEGMENTS);
            if (na!=nz || (na && memcmp(as,zs,na*sizeof *as))) return true;
        }
    }
    return false;
}

static bool reference_guide_changed(const World *before,const World *after,uint32_t id)
{
    const GuideLine *a=world_find_guide(before,id),*z=world_find_guide(after,id);
    const PlacementSurface *ap=a?world_find_placement(before,a->placement_id):NULL;
    const PlacementSurface *zp=z?world_find_placement(after,z->placement_id):NULL;
    if (!a || !z || !ap || !zp || !a->resolved || !z->resolved ||
        a->placement_id!=z->placement_id || a->direction!=z->direction || a->offset!=z->offset ||
        memcmp(&ap->frame,&zp->frame,sizeof ap->frame)) return true;
    SurfaceSegment2 as[GUIDE_MAX_SEGMENTS],zs[GUIDE_MAX_SEGMENTS];
    size_t na=guide_line_get_local_segments(ap,world_placement_boundary(before,ap),a,as,GUIDE_MAX_SEGMENTS);
    size_t nz=guide_line_get_local_segments(zp,world_placement_boundary(after,zp),z,zs,GUIDE_MAX_SEGMENTS);
    return na!=nz || (na && memcmp(as,zs,na*sizeof *as));
}

static void reference_query_text(const World *w,const char *kind,uint32_t id,const Coord rect[4],FILE *out)
{
    GridQueryAxis *axes=calloc(2,sizeof *axes); char error[256]="";
    if (!axes || !grid_query(w,kind,id,rect,GRID_MAX_LINES,true,axes,error,sizeof error)) {
        fprintf(out," sample unavailable: %s",error[0]?error:"query memory unavailable");
        free(axes); return;
    }
    fputs(" sample (not complete geometry)",out);
    for (int axis=0;axis<2;++axis) {
        const GridQueryAxis *q=&axes[axis];
        fprintf(out," %c stride %llu total %llu:",axis?'v':'u',
            (unsigned long long)q->stride,(unsigned long long)q->total);
        if (!q->defined) { fputs(" undefined",out); continue; }
        for (size_t i=0;i<q->count;++i) {
            const GridQueryLine *line=&q->lines[i];
            fprintf(out," k=%lld@%lld{",(long long)line->index,(long long)line->coordinate);
            for (size_t k=0;k<line->segment_count;++k) {
                const SurfaceSegment2 *s=&line->segments[k];
                fprintf(out,"%s[%lld,%lld]-[%lld,%lld]",k?",":"",
                    (long long)s->start.u,(long long)s->start.v,(long long)s->end.u,(long long)s->end.v);
            }
            fputc('}',out);
        }
    }
    free(axes);
}

static void reference_subgrid_text(const World *w,uint32_t id,FILE *out)
{
    const ReferenceGrid *g=world_find_grid(w,id);
    const PlacementSurface *p=g?world_find_placement(w,g->placement_id):NULL;
    SurfaceRegion2 c;
    if (!g || !p) { fprintf(out,"grid %u unavailable",id); return; }
    if (g->is_subgrid) {
        if (!grid_cell_bounds(w->wood.grid_applications.items,w->wood.grid_applications.count,g,p,world_placement_boundary(w,p),&c,NULL,0)) {
            fprintf(out,"subgrid %u unavailable",id); return;
        }
        fprintf(out,"subgrid %u parent %u cell [%lld,%lld]-[%lld,%lld]",id,g->parent_id,
            (long long)c.min_u,(long long)c.min_v,(long long)c.max_u,(long long)c.max_v);
        if (g->lattice_cell) fprintf(out," lattice-cell %lld %lld",
            (long long)g->lattice_cell_index[0],(long long)g->lattice_cell_index[1]);
    } else {
        fprintf(out,"grid %u on %u",id,g->placement_id);
        if (g->from_system) fprintf(out," from-system %u origin %lld %lld",g->system_id,
            (long long)g->system_origin[0],(long long)g->system_origin[1]);
        if (g->from_fill) fprintf(out," from-fill %u index-space lattice",g->fill_id);
        if (g->from_binding) fprintf(out," from-binding %u index-space lattice",g->binding_id);
    }
    SurfaceRegion2 bounds;
    if (placement_local_bounds(p,world_placement_boundary(w,p),&bounds)) {
        Coord rect[4]={bounds.min_u,bounds.min_v,bounds.max_u,bounds.max_v};
        reference_query_text(w,"grid",id,rect,out);
    } else fputs(" sample unavailable: invalid bounds",out);
}

static void reference_system_text(const World *w,uint32_t id,FILE *out)
{
    const GridSystem *s=world_find_grid_system(w,id);
    if (!s) { fprintf(out,"grid-system %u unavailable",id); return; }
    fprintf(out,"grid-system %u name %s mode %s main-along %s",id,s->name,
        grid_system_is_infinite(s)?"infinite":"legacy-finite",app_grid_system_main_along(w,s->id)==1?"u":app_grid_system_main_along(w,s->id)==2?"v":"none");
    if(s->card_reference.set)fprintf(out," card-reference %u u-field %u v-field %u",s->card_reference.parameter_id,s->card_reference.fields[0],s->card_reference.fields[1]);
    for (int axis=0;axis<2;++axis) {
        const GridAxisDef *a=&s->axis[axis]; fprintf(out," %c",axis?'v':'u');
        if (a->source==GRID_SRC_NONE) fputs(" none",out);
        else if (a->source==GRID_SRC_EXPLICIT) {
            fputs(" explicit",out);
            for (size_t k=0;k<a->count;++k) fprintf(out," %lld",(long long)a->coords[k]);
        } else if (a->source==GRID_SRC_SERIES)
            fprintf(out," series %lld %lld %u",(long long)a->start,(long long)a->step,(unsigned)a->series_count);
        else if (a->source==GRID_SRC_REPEAT)
            fprintf(out," repeat %lld %lld",(long long)a->start,(long long)a->step);
        else fprintf(out," %s %lld gap %lld from %lld",a->source==GRID_SRC_REPEAT_PANEL?"repeat-panel":"panel",
            (long long)a->body,(long long)a->gap,(long long)a->anchor);
    }
    fprintf(out," rule-next %u",s->next_rule_key);
    for(size_t k=0;k<s->rule_count;++k){
        const GridSubdivisionRule *r=&s->rules[k];
        fprintf(out," rule %u name %s selector",r->key,r->name);
        if(r->all_cells)fputs(" all-cells",out);
        else fprintf(out," cell [%lld,%lld]",(long long)r->cell[0],(long long)r->cell[1]);
        fprintf(out," divide %u %u",r->divisions[0],r->divisions[1]);
    }
}

static void reference_boundary_text(const World *w,uint32_t id,FILE *out)
{
    const SpaceBoundarySurface *b=world_find_boundary(w,id);
    if (!b) { fprintf(out,"boundary %u unavailable",id); return; }
    const BoundaryVertexKeys *keys=world_find_vertex_keys(w,id); char hash[65];
    boundary_geometry_hash(b,hash);
    fprintf(out,"boundary %u geometry-hash %s kind %u",id,hash,(unsigned)b->kind);
    if (keys) fprintf(out," next-key %u",keys->next_key);
    for (size_t l=0;l<=b->hole_count;++l) {
        const PolygonLoop2 *loop=l?&b->holes[l-1]:&b->outline;
        fprintf(out," %s",l?"hole":"outer");
        for (size_t i=0;i<loop->count;++i) {
            if (keys && l<keys->loop_count && i<keys->counts[l]) fprintf(out," %u:",keys->keys[l][i]);
            else fputs(" unkeyed:",out);
            fprintf(out,"%lld,%lld/fixity=%u",(long long)loop->v[i].u,(long long)loop->v[i].v,(unsigned)loop->fixity[i]);
        }
    }
}

static void reference_binding_text(const World *w,uint32_t id,FILE *out)
{
    const GridBinding *b=world_find_grid_binding(w,id);
    if (!b) { fprintf(out,"grid-binding %u unavailable",id); return; }
    fprintf(out,"grid-binding %u boundary %u system %u vertex-key %u cell [%lld,%lld] anchor [%u/%u,%u/%u]",
        id,b->boundary_id,b->system_id,b->vertex_key,(long long)b->cell[0],(long long)b->cell[1],
        b->anchor_num[0],b->anchor_den[0],b->anchor_num[1],b->anchor_den[1]);
    SurfacePoint2 vertex; Coord translation[2];
    if (boundary_vertex_by_key(w,b->boundary_id,b->vertex_key,&vertex))
        fprintf(out," vertex [%lld,%lld]",(long long)vertex.u,(long long)vertex.v);
    else fputs(" vertex unavailable",out);
    if (grid_binding_translation(w,b,translation))
        fprintf(out," translation [%lld,%lld]",(long long)translation[0],(long long)translation[1]);
    else fputs(" translation unavailable (not representable or invalid candidate)",out);
    const SpaceBoundarySurface *boundary=world_find_boundary(w,b->boundary_id);
    if (boundary && boundary->outline.count) {
        char hash[65]; boundary_geometry_hash(boundary,hash); fprintf(out," geometry-hash %s",hash);
        Coord rect[4]={boundary->outline.v[0].u,boundary->outline.v[0].v,boundary->outline.v[0].u,boundary->outline.v[0].v};
        for (size_t i=1;i<boundary->outline.count;++i) {
            rect[0]=coord_min(rect[0],boundary->outline.v[i].u); rect[2]=coord_max(rect[2],boundary->outline.v[i].u);
            rect[1]=coord_min(rect[1],boundary->outline.v[i].v); rect[3]=coord_max(rect[3],boundary->outline.v[i].v);
        }
        reference_query_text(w,"binding",id,rect,out);
    } else fputs(" sample unavailable: missing boundary",out);
}

static void reference_object_preview(FILE *out)
{
    const World *before=&g_preview.transaction->before,*after=&g_preview.transaction->after;
    for (int pass=0;pass<2;++pass) {
        const World *w=pass?after:before;
        for (size_t i=0;i<geo_grid_systems_count(&w->geo.grid_store);++i) {
            uint32_t id=(*geo_grid_systems_at(&w->geo.grid_store,i)).id;
            if (pass?world_find_grid_system(before,id)!=NULL:!reference_system_changed(before,after,id)) continue;
            reference_system_text(before,id,out); fputs(" -> ",out); reference_system_text(after,id,out); fputc('\n',out);
        }
        for (size_t i=0;i<world_boundary_count(w);++i) {
            uint32_t id=geo_regions_at(&w->geo.region_data,i)->id;
            if (pass?world_find_boundary(before,id)!=NULL:!reference_boundary_changed(before,after,id)) continue;
            reference_boundary_text(before,id,out); fputs(" -> ",out); reference_boundary_text(after,id,out); fputc('\n',out);
        }
        for (size_t i=0;i<geo_grid_bindings_count(&w->geo.grid_store);++i) {
            uint32_t id=(*geo_grid_bindings_at(&w->geo.grid_store,i)).id;
            if (pass?world_find_grid_binding(before,id)!=NULL:!reference_binding_changed(before,after,id)) continue;
            reference_binding_text(before,id,out); fputs(" -> ",out); reference_binding_text(after,id,out); fputc('\n',out);
        }
        for (size_t i=0;i<w->wood.grid_applications.count;++i) {
            uint32_t id=w->wood.grid_applications.items[i].id;
            if (pass?world_find_grid(before,id)!=NULL:!reference_grid_changed(before,after,id)) continue;
            reference_subgrid_text(before,id,out); fputs(" -> ",out); reference_subgrid_text(after,id,out); fputc('\n',out);
        }
    }
}

static bool reference_geometry_changed(const World *before,const World *after)
{
    /* Replay may append independent definitions without editing any earlier
     * geometry. Existing bindings still protect both changes and deletion;
     * interactive creation is separately guarded by binding_edit below. */
    for (size_t i=0;i<geo_grid_bindings_count(&before->geo.grid_store);++i)
        if (reference_binding_changed(before,after,(*geo_grid_bindings_at(&before->geo.grid_store,i)).id)) return true;
    for (size_t i=0;i<before->wood.grid_applications.count;++i)
        if ((before->wood.grid_applications.items[i].is_subgrid || before->wood.grid_applications.items[i].from_system || before->wood.grid_applications.items[i].from_binding || before->wood.grid_applications.items[i].from_fill || eng_object_bound(before,0,before->wood.grid_applications.items[i].id)) && reference_grid_changed(before,after,before->wood.grid_applications.items[i].id)) return true;
    bool has_child=false;
    for (size_t i=0;i<before->wood.grid_applications.count;++i) if (before->wood.grid_applications.items[i].is_subgrid) has_child=true;
    if (has_child) for (size_t i=0;i<geo_guides_count(&before->geo.guide_lines);++i)
        if (reference_guide_changed(before,after,geo_guides_values(&before->geo.guide_lines)[i].id)) return true;
    for (size_t i=0;i<before->wood.timber_count;++i) {
        const Timber *t=&before->wood.timbers[i]; if (!t->placed) continue;
        int j=reference_timber_index(after,t->id);
        if (j<0 || !after->wood.timbers[j].placed ||
            memcmp(t,&after->wood.timbers[j],sizeof *t) ||
            memcmp(&before->wood.anchors[i],&after->wood.anchors[j],sizeof(TimberAnchor))) return true;
    }
    return false;
}
static bool reference_may_affect(const World *w,char **tokens,int count)
{
    bool placed=false;
    for (size_t i=0;i<w->wood.timber_count;++i) if (w->wood.timbers[i].placed) placed=true;
    bool referenced=geo_grid_bindings_count(&w->geo.grid_store)>0;
    for (size_t i=0;i<w->wood.grid_applications.count;++i) if (w->wood.grid_applications.items[i].is_subgrid || w->wood.grid_applications.items[i].from_system || w->wood.grid_applications.items[i].from_binding || w->wood.grid_applications.items[i].from_fill) referenced=true;
    if ((!placed && !referenced && !w->wood.engineering.binding_count) || !count) return false;
    const char *c=tokens[0];
    if (!strcmp(c,"move") || !strcmp(c,"spec") || !strcmp(c,"datum") || !strcmp(c,"boundary") || !strcmp(c,"surface") ||
        !strcmp(c,"boundary-keyed") || !strcmp(c,"grid-binding") ||
        !strcmp(c,"placement") || !strcmp(c,"grid") || !strcmp(c,"grid-system") || !strcmp(c,"grid-source-rule") || !strcmp(c,"subgrid") || !strcmp(c,"guide") || !strcmp(c,"apply-proj") || !strcmp(c,"delete")) return true;
    if ((!strcmp(c,"place") || !strcmp(c,"timber")) && count>1) {
        uint32_t id;
        if (parse_u32(tokens[1],&id)) { int i=reference_timber_index(w,id); return i>=0 && w->wood.timbers[i].placed; }
    }
    return false;
}
/* I8a: parameter bindings need approval even without downstream geometry.
 * Inspect the previous expression as well, so removing a binding is guarded. */
static const GeoDatum *world_find_datum(const World *w,uint32_t id)
{return geo_datums_find(&w->geo.datum_planes,id);}
static bool parameter_reference_edit(const World *w,char **tokens,int count)
{
    if(g_parsing_scene_file || count<2)return false;
    const char *command=tokens[0];
    if(!strcmp(command,"guide") || !strcmp(command,"move") || !strcmp(command,"datum") || !strcmp(command,"grid-system")){
        for(int i=1;i<count;++i)if(strstr(tokens[i],"param:") || !strcmp(tokens[i],"card-reference"))return true;
        uint32_t id;if(!parse_u32(tokens[1],&id))return false;
        if(!strcmp(command,"guide") || !strcmp(command,"move")){
            const GuideLine *g=world_find_guide(w,id);return g && strstr(app_guide_expression(w,g->id),"param:")!=NULL;
        }
        if(!strcmp(command,"datum")){
            const GeoDatum *d=world_find_datum(w,id);return d && strstr(app_datum_expression(w,d->id),"param:")!=NULL;
        }
    }
    if(!strcmp(command,"delete") && count==3){
        char *edit[]={tokens[1],tokens[2]};return parameter_reference_edit(w,edit,2);
    }
    return false;
}
static bool reference_stage(AppWorldCandidate *transaction,char **tokens,int count,bool valid)
{
    /* Last atomic barrier: no caller may destroy or retag an exclusive owner,
     * allocate a replacement token, or implicitly supersede its own family. */
    g_reference_preview_blocked=reference_preview_exclusive_owner()!=NULL;
    if(g_reference_preview_blocked)return false; /* Y3_RETAIN_EXCLUSIVE_SLOT */
    /* Every public preview/load token shares this non-reusing namespace. */
    if(g_preview_serial==UINT32_MAX)return false;
    if(g_preview.transaction!=transaction)app_world_candidate_destroy(g_preview.transaction);
    g_preview.transaction=transaction;
    g_preview.ready=true; g_preview.valid=valid; g_preview.token=++g_preview_serial;
    g_preview.assembly_diagnostic=(AsmDiagnostic){0};
    g_preview.engineering_batch=false; g_preview.assembly_batch=false; g_preview.profile_batch=false; g_preview.finish_batch=false; g_preview.definition_import=false; g_preview.timber_batch=false; g_preview.pair_batch=false; g_preview.pf6_batch=false; g_preview.panel_fill_snapshot_batch=false; g_preview.revision=g_definition_revision;
    g_preview.issue_count=g_reference_issue_count;
    memcpy(g_preview.issues,g_reference_issues,g_preview.issue_count*sizeof(ReferenceIssue));
    if (!valid && !g_preview.issue_count) {
        ReferenceIssue *e=&g_preview.issues[g_preview.issue_count++]; e->timber=0;
        snprintf(e->clause,sizeof e->clause,"I8");
        snprintf(e->expected,sizeof e->expected,"all world invariants pass");
        snprintf(e->actual,sizeof e->actual,"%s",scene_last_error()[0]?scene_last_error():"candidate rejected");
    }
    g_preview.command[0]='\0'; size_t used=0;
    for (int i=0;i<count;++i) {
        int n=snprintf(g_preview.command+used,sizeof g_preview.command-used,"%s%s",i?" ":"",tokens[i]);
        if (n<0 || (size_t)n>=sizeof g_preview.command-used) { g_preview.valid=false; break; }
        used+=(size_t)n;
    }
    identity_explicit_capture(g_preview.identity_explicit,APP_IDENTITY_MARK_CAPACITY,&g_preview.identity_explicit_count,&g_preview.identity_explicit_overflow);
    return true;
}
static void reference_preview_text(void)
{
    fprintf(stderr,"I8a preview %u: %s\n",g_preview.token,g_preview.valid?"valid; confirm token to apply":"invalid; cannot apply");
    reference_object_preview(stderr);
    for (size_t i=0;i<g_preview.transaction->before.wood.timber_count;++i) {
        const Timber *t=&g_preview.transaction->before.wood.timbers[i]; if (!t->placed) continue;
        int j=reference_timber_index(&g_preview.transaction->after,t->id);
        const TimberAnchor *a=&g_preview.transaction->before.wood.anchors[i];
        const PlacementSurface *p=world_find_placement(&g_preview.transaction->before,a->placement_id);
        SurfaceRegion2 f; Coord old=0,newc=0;
        bool along=a->length_direction==SURFACE_DIRECTION_POS_V || a->length_direction==SURFACE_DIRECTION_NEG_V;
        if (p && timber_a0_footprint_uv(p,t,a,&f)) old=(along?f.min_u:f.min_v)+t->size_a/2;
        bool valid=j>=0 && g_preview.transaction->after.wood.timbers[j].placed;
        if (valid) {
            const TimberAnchor *na=&g_preview.transaction->after.wood.anchors[j]; const Timber *nt=&g_preview.transaction->after.wood.timbers[j];
            p=world_find_placement(&g_preview.transaction->after,na->placement_id);
            if (p && timber_a0_footprint_uv(p,nt,na,&f)) newc=(along?f.min_u:f.min_v)+nt->size_a/2;
        }
        fprintf(stderr," timber %u center %lld -> %lld length %lld -> %lld%s\n",t->id,(long long)old,(long long)newc,(long long)t->length,
            valid?(long long)g_preview.transaction->after.wood.timbers[j].length:0,valid?"":" (unavailable/deleted)");
        char before[240],after[240];
        reference_pose_text(&g_preview.transaction->before,(int)i,before,sizeof before);
        reference_pose_text(&g_preview.transaction->after,j,after,sizeof after);
        fprintf(stderr,"  %s -> %s\n",before,after);
    }
    for (size_t i=0;i<geo_guides_count(&g_preview.transaction->before.geo.guide_lines);++i) {
        uint32_t id=geo_guides_values(&g_preview.transaction->before.geo.guide_lines)[i].id; char before[240],after[240];
        reference_guide_text(&g_preview.transaction->before,id,before,sizeof before);
        reference_guide_text(&g_preview.transaction->after,id,after,sizeof after);
        if (reference_guide_changed(&g_preview.transaction->before,&g_preview.transaction->after,id)) {
            fprintf(stderr," guide %u: %s -> %s\n visible: ",id,before,after);
            reference_guide_clip_text(&g_preview.transaction->before,id,stderr); fputs(" -> ",stderr);
            reference_guide_clip_text(&g_preview.transaction->after,id,stderr); fputc('\n',stderr);
        }
    }
    for (size_t i=0;i<g_preview.issue_count;++i) {
        const ReferenceIssue *e=&g_preview.issues[i];
        fprintf(stderr," timber %u %s expected: %s; actual: %s\n",e->timber,e->clause,e->expected,e->actual);
    }
}

static bool app_scene_direct_dimensions_allowed(const char *path,int line_no,char **tokens,int count,const World *world)
{
    if (count>1 && (!strcmp(tokens[0],"grid") || !strcmp(tokens[0],"timber"))) {
        uint32_t id;
        if (parse_u32(tokens[1],&id) && eng_object_bound(world,!strcmp(tokens[0],"timber"),id)) {
            scene_error(path,line_no,"D28: this object has engineering sources; edit its engineering source or explicit override instead of replacing it with direct dimensions"); return false;
        }
    }
    return true;
}
typedef struct {
    const char *path;int line_no;char **tokens;int count;World *before;
    AppWorldCandidate *transaction;bool explicit_preview,finalized,identity_failed;
} AppSceneCandidateCall;
/* GEO-300: a direct statement whose handler already ran the full World
 * revalidation as its last step finalizes identity on that validation instead
 * of validating the identical bytes a second time. Every mismatch, preview
 * requirement or keyed update leaves the original commit path in charge. */
static void app_scene_candidate_commit_validated(AppSceneCandidateCall *call,World *candidate)
{
    AppWorldCandidate *transaction=call->transaction;const World *world=call->before;
    char **tokens=call->tokens;int count=call->count;
    if(!transaction||call->explicit_preview||g_parsing_scene_file||!strcmp(tokens[0],"canvas-pos"))return;
    if(transaction!=g_active_app_candidate||candidate!=&transaction->after)return;
    if(g_validated_target!=candidate||g_validated_baseline!=world||g_validated_keyed||
       g_boundary_keyed_update||transaction->operation.boundary_keyed)return;
    GeoEvalContext *sources=geo_candidate_sources(app_candidate_core(transaction->control));
    if(geo_eval_node_count(sources)!=g_validated_nodes||geo_eval_edge_count(sources)!=g_validated_edges)return;
    if(memcmp(candidate,&g_validated_after,sizeof *candidate)||memcmp(world,&transaction->before,sizeof *world))return;
    uint32_t system_edit_id;
    if(!strcmp(tokens[0],"engineering")||memcmp(&world->wood.engineering,&candidate->wood.engineering,sizeof world->wood.engineering)||
       memcmp(&world->wood.assembly,&candidate->wood.assembly,sizeof world->wood.assembly)||
       memcmp(&world->wood.section_profiles,&candidate->wood.section_profiles,sizeof world->wood.section_profiles)||
       assembly_dimensions_changed(world,candidate)||
       (count>1&&!strcmp(tokens[0],"grid-system")&&parse_u32(tokens[1],&system_edit_id)&&world_find_grid_system(world,system_edit_id))||
       (count>4&&!strcmp(tokens[0],"grid")&&(!strcmp(tokens[4],"from-system")||!strcmp(tokens[4],"from-binding")))||
       !strcmp(tokens[0],"grid-binding")||!strcmp(tokens[0],"grid-source-rule")||!strcmp(tokens[0],"boundary-keyed")||
       parameter_reference_edit(world,tokens,count)||
       (reference_may_affect(world,tokens,count)&&reference_geometry_changed(world,candidate)))return;
    identity_drop_serials();
    bool activate=count==2&&!strcmp(tokens[0],"identity-ledger")&&!strcmp(tokens[1],"activate");
    AppIdentityCommit commit={NULL,0,false,true,activate};
    call->finalized=app_world_identity_finalize(transaction,&commit);
    call->identity_failed=!call->finalized;
}
static bool app_scene_candidate_apply(void *after,GeoEvalContext *sources,void *opaque)
{
    (void)sources;AppSceneCandidateCall *call=opaque;World *candidate=after;
    identity_explicit_reset();
    g_reference_trial=*candidate;g_reference_capturing=true;g_validated_target=NULL;
    const World *previous_baseline=g_subgrid_before;g_subgrid_before=call->before;
    bool ok=apply_scene_line_unchecked(call->path,call->line_no,call->tokens,call->count,candidate);
    g_subgrid_before=previous_baseline;g_reference_capturing=false;
    if(ok)app_scene_candidate_commit_validated(call,candidate);
    return ok&&!call->identity_failed;
}
static bool apply_scene_line_candidate(const char *path,int line_no,char *tokens[],int count,World *world,AppWorldCandidate *transaction,bool *retained)
{
    World *candidate=&transaction->after;
    identity_drop_serials();
    if (!count) return true;
    if (!strcmp(tokens[0],"cancel-preview")) {
        if (count!=1) {scene_error(path,line_no,"I8a: cancel-preview takes no arguments");return false;}
        if(g_preview.ready&&g_preview.pf6_batch){scene_error(path,line_no,"PF-6 cancellation requires its own token");return false;}
        if(g_preview.ready&&g_preview.engineering_batch&&g_preview.panel_fill_snapshot_batch){scene_error(path,line_no,"PF-4B snapshot cancellation requires its own engineering token");return false;}
        if(g_preview.ready&&g_preview.engineering_batch&&!strcmp(g_preview.command,"framing-template-transaction")){scene_error(path,line_no,"Framing template cancellation requires its own token and owner key");return false;} /* Y3_TYPED_R03_CANCEL */
        if(g_preview.ready&&g_preview.timber_batch){scene_error(path,line_no,"Timber cancellation requires its own token");return false;}
        if(g_preview.ready&&g_preview.pair_batch&&!g_pair_internal){scene_error(path,line_no,"D16a: boundary-pair 預覽請用 boundary-pair cancel");return false;}
        g_preview.ready=false;
        if(g_preview.transaction)app_world_candidate_discard(g_preview.transaction);
        return true;
    }
    if (!strcmp(tokens[0],"confirm")) {
        uint32_t token;
        if (count!=2 || !parse_u32(tokens[1],&token) || !g_preview.ready || token!=g_preview.token || !g_preview.valid || g_preview.engineering_batch || g_preview.definition_import ||
            (g_preview.pair_batch && !g_pair_internal)) {
            scene_error(path,line_no,"I8a: missing/invalid preview token; cannot apply"); return false;
        }
        /* Canvas layout does not invalidate geometry approval (D12/I14). */
        if (g_preview.revision!=g_definition_revision || !app_world_candidate_current(g_preview.transaction,world)) {
            g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);
            scene_error(path,line_no,"I8a: preview is stale; preview again against the current world"); return false;
        }
        if(!app_world_candidate_revalidate(g_preview.transaction,world)){
            g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);scene_error(path,line_no,g_revalidate_error[0]?g_revalidate_error:"I8: invalid definition/reference; World unchanged");return false;
        }
        bool issued=g_identity_pending_count!=0;
        bool changed=!world_definitions_equal(world,&g_preview.transaction->after)||issued;
        if(!app_world_candidate_publish(g_preview.transaction,world,true)){
            identity_drop_serials();
            g_preview.ready=false;app_world_candidate_discard(g_preview.transaction);scene_error(path,line_no,"I8a: preview is stale; preview again against the current world");return false;
        }
        g_preview.ready=false;app_world_candidate_clear_stagger(g_preview.transaction);
        if((changed||issued)&&!g_parsing_scene_file){identity_commit_serials();++g_definition_revision;}
        else identity_drop_serials();
        return true;
    }
    bool explicit_preview=!strcmp(tokens[0],"preview");
    if (explicit_preview) {
        if (count<2 || !strcmp(tokens[1],"preview") || !strcmp(tokens[1],"confirm")) {
            scene_error(path,line_no,"I8a: preview <command>; preview cannot wrap preview or confirm (World unchanged)");return false;
        }
        ++tokens; --count;
        /* D12/I14: presentation data is not a transaction. A token here would
         * confirm "successfully" while publication keeps the live position. */
        if(!strcmp(tokens[0],"canvas-pos")){
            scene_error(path,line_no,"I14/D12: canvas-pos is presentation data and takes no preview; send canvas-pos directly (no token, World unchanged)");return false;
        }
    }
    if(!app_scene_direct_dimensions_allowed(path,line_no,tokens,count,world))return false;
    g_scene_last_error[0]='\0'; g_engineering_error[0]='\0'; g_reference_issue_count=0;
    AppSceneCandidateCall call={path,line_no,tokens,count,world,transaction,explicit_preview,false,false};
    bool saved_identity_preview=g_identity_explicit_preview;
    if(explicit_preview)g_identity_explicit_preview=true;
    bool ok=app_world_candidate_evaluate(transaction,app_scene_candidate_apply,&call)==GEO_CANDIDATE_OK;
    g_identity_explicit_preview=saved_identity_preview;
    if(call.identity_failed){
        char identity_failure[512];
        snprintf(identity_failure,sizeof identity_failure,"%s",g_scene_last_error[0]?g_scene_last_error:
            g_revalidate_error[0]?g_revalidate_error:"I8: candidate seal failed; World unchanged");
        identity_drop_serials();scene_error(path,line_no,identity_failure);return false;
    }
    bool affects=reference_may_affect(world,tokens,count);
    const World *impact_candidate=ok?candidate:&g_reference_trial;
    bool engineering_edit=!g_parsing_scene_file && (!strcmp(tokens[0],"engineering") || memcmp(&world->wood.engineering,&candidate->wood.engineering,sizeof world->wood.engineering) || memcmp(&world->wood.assembly,&candidate->wood.assembly,sizeof world->wood.assembly) || memcmp(&world->wood.section_profiles,&impact_candidate->wood.section_profiles,sizeof world->wood.section_profiles));
    uint32_t system_edit_id;
    bool system_edit=!g_parsing_scene_file && count>1 && !strcmp(tokens[0],"grid-system") &&
        parse_u32(tokens[1],&system_edit_id) && world_find_grid_system(world,system_edit_id);
    bool application_edit=!g_parsing_scene_file && count>4 && !strcmp(tokens[0],"grid") &&
        (!strcmp(tokens[4],"from-system") || !strcmp(tokens[4],"from-binding"));
    bool binding_edit=!g_parsing_scene_file && !strcmp(tokens[0],"grid-binding");
    bool rule_edit=!g_parsing_scene_file && !strcmp(tokens[0],"grid-source-rule");
    bool keyed_edit=!g_parsing_scene_file && !strcmp(tokens[0],"boundary-keyed");
    if (!call.finalized && (explicit_preview ||
        (engineering_edit || assembly_dimensions_changed(world,candidate) || system_edit || application_edit || binding_edit || rule_edit || keyed_edit || parameter_reference_edit(world,tokens,count) ||
        (affects && (!ok || reference_geometry_changed(world,candidate)))))) {
        char replay_error[512];snprintf(replay_error,sizeof replay_error,"%s",g_scene_last_error);
        if(ok&&!app_world_candidate_seal(transaction)){ok=false;scene_error(path,line_no,"I8: candidate seal failed; World unchanged");}
        if(!ok)transaction->after=g_reference_trial;
        if(!reference_stage(transaction,tokens,count,ok)){
            scene_error(path,line_no,g_reference_preview_blocked?
                "目前有待確認候選；請回原操作確認或取消後再預覽。":
                "I8a: preview token capacity exhausted; restart service before another preview (World unchanged)");
            return false;
        }
        *retained=true;
        reference_preview_text();
        if (explicit_preview) return true;
        if(g_parsing_scene_file&&!ok&&replay_error[0]){
            char message[768];snprintf(message,sizeof message,"I8a: impact preview required (World unchanged); %s",replay_error);
            scene_error(path,line_no,message);
        }
        else scene_error(path,line_no,"I8a: impact preview required; inspect preview, then confirm token (World unchanged)");
        return false;
    }
    if (!ok) {
        if (!g_scene_last_error[0]) scene_error(path,line_no,"I8: invalid definition/reference; World unchanged");
        return false;
    }
    bool skip_identity=g_parsing_scene_file||!strcmp(tokens[0],"canvas-pos");
    char identity_error[512];
    if(!skip_identity&&!call.finalized){
        identity_drop_serials();
        bool activate=count==2&&!strcmp(tokens[0],"identity-ledger")&&!strcmp(tokens[1],"activate");
        AppIdentityCommit commit={NULL,0,false,true,activate};
        bool prepared=app_world_candidate_seal(transaction)&&
            app_world_candidate_revalidate_commit(transaction,world,app_world_identity_finalize,&commit);
        if(!prepared){
            const char *problem=g_scene_last_error[0]?g_scene_last_error:
                g_revalidate_error[0]?g_revalidate_error:"I8: candidate seal failed; World unchanged";
            snprintf(identity_error,sizeof identity_error,"%s",problem);
            identity_drop_serials();
            scene_error(path,line_no,identity_error);
            return false;
        }
    }
    bool issued=!skip_identity&&g_identity_pending_count!=0;
    bool changed=!g_parsing_scene_file&&strcmp(tokens[0],"canvas-pos")&&(!world_definitions_equal(world,candidate)||issued);
    if(((skip_identity||call.finalized)&&!app_world_candidate_seal(transaction))||!app_world_candidate_publish(transaction,world,false)){
        identity_drop_serials();
        scene_error(path,line_no,"I8: candidate seal failed; World unchanged");return false;
    }
    if((changed||issued)&&!g_parsing_scene_file){identity_commit_serials();++g_definition_revision;}
    else identity_drop_serials();
    return true;
}

/* Only app_scene_load_evaluate opts into this private file replay frame.
 * The retained outer owns all definitions; each line still has its own before
 * bytes and resolver lifetime. Interactive and standalone parser callers do not. */
typedef struct {
    AppWorldCandidate *owner;GeoEvalContext *sources;World *before;
    /* GEO-300 deferred run: World before its first line, the exact lines, and
     * the last place line whose ordinary handler validates the whole run. */
    World *checkpoint;char *lines;int *line_numbers;size_t pending;long last_place;
} AppSceneFileReplay;
enum { APP_SCENE_DEFER_LINE=512,APP_SCENE_DEFER_LINES=1100 };static bool app_scene_file_defer_safe(const World *,char **,int);
static AppSceneFileReplay *g_scene_file_replay;
static bool app_scene_file_graph_empty(const AppSceneFileReplay *frame)
{
    return !app_candidate_evaluation_state(frame->owner->control)&&
        !geo_eval_provider_count(frame->sources)&&!geo_eval_node_count(frame->sources)&&!geo_eval_edge_count(frame->sources);
}
static bool app_scene_file_line_eligible(World *world,char **tokens,int count)
{
    AppSceneFileReplay *frame=g_scene_file_replay;
    if(!frame||!frame->before||frame->owner!=g_active_app_candidate||world!=&frame->owner->after||
       frame->sources!=geo_candidate_sources(app_candidate_core(frame->owner->control))||
       geo_candidate_state(app_candidate_core(frame->owner->control))!=GEO_CANDIDATE_EVALUATING||
       !g_parsing_scene_file||!count||!app_scene_file_graph_empty(frame))return false;
    return strcmp(tokens[0],"preview")&&strcmp(tokens[0],"confirm")&&strcmp(tokens[0],"cancel-preview")&&
        !world->wood.assembly.binding_count&&!reference_may_affect(world,tokens,count);
}
static bool app_scene_file_sources_ready(AppWorldCandidate *owner)
{
    if(!app_world_candidate_describe_sources(owner))return false;
    GeoEvalContext *sources=geo_candidate_sources(app_candidate_core(owner->control));
    for(size_t i=0;i<geo_eval_node_count(sources);++i){GeoSourceNodeView node;
        if(!geo_eval_node_at(sources,i,&node)||node.state==GEO_NODE_ACTIVE)return false;
    }
    return true;
}
static bool app_scene_file_line(const char *path,int line_no,char **tokens,int count,World *world)
{
    AppSceneFileReplay *frame=g_scene_file_replay;
    if(!app_scene_direct_dimensions_allowed(path,line_no,tokens,count,world))return false;
    memcpy(frame->before,world,sizeof *world);
    unsigned char operation[sizeof frame->owner->operation];
    memcpy(operation,&frame->owner->operation,sizeof operation);
    g_scene_last_error[0]='\0';g_engineering_error[0]='\0';g_reference_issue_count=0;
    AppSceneCandidateCall call={path,line_no,tokens,count,frame->before};
    bool ok=app_scene_candidate_apply(world,frame->sources,&call);
    if(ok&&!app_scene_file_sources_ready(frame->owner)){
        ok=false;scene_error(path,line_no,"I8: candidate seal failed; World unchanged");
    }
    memcpy(&frame->owner->operation,operation,sizeof operation);
    app_candidate_set_evaluation_state(frame->owner->control,NULL,NULL);
    if(!geo_eval_reset(frame->sources)){
        if(ok)scene_error(path,line_no,"I8: candidate seal failed; World unchanged");
        ok=false;
    }
    if(!ok){
        memcpy(world,frame->before,sizeof *world);
        if(!g_scene_last_error[0])scene_error_rollback(path,line_no,"I8: invalid definition/reference; World unchanged");
    }
    return ok;
}

/* Only declarations and placements are buffered; their tokens contain no
 * blanks, so one blank between tokens reproduces the same split. */
static bool app_scene_file_defer_text(char **tokens,int count,char *out)
{
    if(strcmp(tokens[0],"place")&&strcmp(tokens[0],"timber"))return false;
    size_t used=0;
    for(int i=0;i<count;++i){
        size_t length=strlen(tokens[i]);
        if(used+length+2>APP_SCENE_DEFER_LINE)return false;
        if(i)out[used++]=' ';
        memcpy(out+used,tokens[i],length);used+=length;
    }
    out[used]='\0';return true;
}
static bool app_scene_file_replay_line(AppSceneFileReplay *frame,size_t index,const char *path,World *world)
{
    char text[APP_SCENE_DEFER_LINE];char *tokens[SCENE_MAX_TOKENS];
    const char *saved=frame->lines+index*APP_SCENE_DEFER_LINE;memcpy(text,saved,strlen(saved)+1);
    int count=split_tokens(text,tokens,SCENE_MAX_TOKENS);
    return count>0&&app_scene_file_line(path,frame->line_numbers[index],tokens,count,world);
}
/* The last buffered place runs its ordinary handler again: same anchor, same
 * order, and the full World validation it always ended with. If that fails,
 * the run is replayed from its first line exactly as before this change, so
 * the first invalid line reports its own number and message. */
static bool app_scene_file_flush(const char *path,World *world)
{
    AppSceneFileReplay *frame=g_scene_file_replay;
    if(!frame||!frame->pending)return true;
    size_t pending=frame->pending;long last=frame->last_place;
    frame->pending=0;frame->last_place=-1;
    if(last<0)return true;g_scene_error_muted=true;bool valid=app_scene_file_replay_line(frame,(size_t)last,path,world);g_scene_error_muted=false;if(valid)return true;
    memcpy(world,frame->checkpoint,sizeof *world);
    for(size_t i=0;i<pending;++i)if(!app_scene_file_replay_line(frame,i,path,world))return false;
    return true;
}
/* D16a/R4: boundary-pair input frames. Interactive input belongs to the
 * session; a scene file has its own frame for the duration of the parse.
 * Body lines are only buffered here; `end` hands the closed package to the
 * one commit record, as a preview (interactive) or a load-candidate unit. */
static BoundaryPairInput g_pair_interactive,*g_pair_file_input;
/* Optional synchronous, read-only host diagnostics. The observer runs while
 * this failed candidate is alive; the native route still discards it and
 * returns false immediately afterwards. CLI/file callers leave it unset. */
typedef void (*BoundaryPairInvalidReport)(const char *message,void *context);
static BoundaryPairInvalidReport g_pair_invalid_report;
static void *g_pair_invalid_report_context;
static BoundaryPairInput *boundary_pair_input(void){return g_parsing_scene_file?g_pair_file_input:&g_pair_interactive;}
static bool boundary_pair_route_refuse(BoundaryPairInput *in,const char *path,int line_no,const char *message)
{if(in)in->active=false;scene_error(path,line_no,message);return false;}
static void boundary_pair_discard_preview(void)
{g_preview.ready=false;if(g_preview.transaction)app_world_candidate_discard(g_preview.transaction);}
static bool boundary_pair_internal_line(const char *path,int line_no,char **tokens,int count,World *world)
{
    bool saved=g_pair_internal;g_pair_internal=true;
    bool ok=apply_scene_line(path,line_no,tokens,count,world);
    g_pair_internal=saved;return ok;
}
/* Interactive end/delete stage a read-only preview; a refused candidate keeps no token. */
static bool boundary_pair_stage(const char *path,int line_no,char **tokens,int count,World *world,const char *source)
{
    uint32_t before=g_preview.token;bool before_ready=g_preview.ready;
    bool ok=boundary_pair_internal_line(path,line_no,tokens,count,world);
    bool staged=g_preview.ready&&(!before_ready||g_preview.token!=before);
    if(!ok||!staged){if(staged)boundary_pair_discard_preview();if(ok)scene_error(path,line_no,"D16a: 無法建立 boundary-pair 預覽");return false;}
    /* Both valid previews and read-only failure reports name the authored package. */
    snprintf(g_preview.command,sizeof g_preview.command,"%s",source);
    if(!g_preview.valid){
        char reason[512];snprintf(reason,sizeof reason,"%s",g_scene_last_error[0]?g_scene_last_error:g_revalidate_error[0]?g_revalidate_error:"D16a: 候選不合法");
        if(g_pair_invalid_report)g_pair_invalid_report(reason,g_pair_invalid_report_context);
        boundary_pair_discard_preview();scene_error(path,line_no,reason);return false;
    }
    g_preview.pair_batch=true;return true;
}
static bool boundary_pair_route(const char *path,int line_no,char *tokens[],int count,World *world,bool *handled)
{
    *handled=false;
    if(g_pair_internal||!count)return true;
    bool pair=!strcmp(tokens[0],"boundary-pair");
    BoundaryPairInput *in=boundary_pair_input();
    if(!in){if(!pair)return true;*handled=true;scene_error(path,line_no,"CAPACITY: boundary-pair input frame unavailable");return false;}
    if(!in->active&&!pair){
        /* D16a: a grouped member is never re-placed, re-roled or deleted alone. */
        uint32_t id;bool member=false;const char *refusal=NULL;
        if(!strcmp(tokens[0],"place")&&count>1&&parse_u32(tokens[1],&id)&&boundary_pair_index(world,id)>=0){member=true;
            refusal="D16a: 已成組的 timber 不得單支重新 place；請以 boundary-pair begin … end 完整重宣告整組";}
        else if(!strcmp(tokens[0],"delete")&&count==3&&!strcmp(tokens[1],"timber")&&parse_u32(tokens[2],&id)&&boundary_pair_index(world,id)>=0){member=true;
            refusal="D16a: 已成組的 timber 不得單支刪除；請用 boundary-pair delete <a> <b> 整組刪除";}
        else if(!strcmp(tokens[0],"timber")&&count>5&&parse_u32(tokens[1],&id)&&boundary_pair_index(world,id)>=0&&strcmp(tokens[5],"boundary")){member=true;
            refusal="D16a: 已成組的 timber 不得改成其他角色";}
        if(!member)return true;
        *handled=true;scene_error(path,line_no,refusal);return false;
    }
    *handled=true;
    if(in->active&&!g_parsing_scene_file&&in->revision!=g_definition_revision)
        return boundary_pair_route_refuse(in,path,line_no,"D16a: 輸入期間 World 已改變；未完成的 boundary-pair 輸入已丟棄");
    if(in->active){
        if(!pair){
            if(strcmp(tokens[0],"timber")&&strcmp(tokens[0],"place"))
                return boundary_pair_route_refuse(in,path,line_no,"D16a/R4: boundary-pair 包內只接受 timber 與 place，不可混入其他命令（整包拒絕）");
            if(in->count>=BOUNDARY_PAIR_RECORDS){in->overflow=true;return true;}
            size_t used=0;char *line=in->lines[in->count];
            for(int i=0;i<count;++i){size_t length=strlen(tokens[i]);
                if(used+length+2>SCENE_MAX_LINE)return boundary_pair_route_refuse(in,path,line_no,"D16a: 包內記錄太長");
                if(i)line[used++]=' ';memcpy(line+used,tokens[i],length);used+=length;}
            line[used]='\0';in->line_numbers[in->count++]=line_no;return true;
        }
        if(count==2&&!strcmp(tokens[1],"end")){
            in->active=false;const BoundaryPairInput *saved=g_pair_commit_input;g_pair_commit_input=in;bool ok;
            if(g_parsing_scene_file){char *commit[2]={"boundary-pair","commit"};ok=boundary_pair_internal_line(path,line_no,commit,2,world);}
            else{
                char source[SCENE_MAX_LINE];size_t used=(size_t)snprintf(source,sizeof source,"boundary-pair begin %u %u",in->ids[0],in->ids[1]);
                for(size_t k=0;k<in->count&&used<sizeof source;++k)used+=(size_t)snprintf(source+used,sizeof source-used,"\n%s",in->lines[k]);
                if(used<sizeof source)snprintf(source+used,sizeof source-used,"\nboundary-pair end");
                char *commit[3]={"preview","boundary-pair","commit"};ok=boundary_pair_stage(path,line_no,commit,3,world,source);
            }
            g_pair_commit_input=saved;return ok;
        }
        if(count==2&&!strcmp(tokens[1],"cancel")&&!g_parsing_scene_file){in->active=false;return true;}
        return boundary_pair_route_refuse(in,path,line_no,"D16a/R4: boundary-pair 不可嵌套或在包內使用其他子命令（輸入已丟棄）");
    }
    const char *verb=count>1?tokens[1]:"";uint32_t a,b;
    if(!strcmp(verb,"begin")){
        if(count!=4||!parse_u32(tokens[2],&a)||!parse_u32(tokens[3],&b))
            return boundary_pair_route_refuse(NULL,path,line_no,"D16a: boundary-pair begin <timber-id-a> <timber-id-b>");
        if(g_parsing_scene_file&&!g_pair_scene_required)
            return boundary_pair_route_refuse(NULL,path,line_no,"I32: boundary-pair 語法需要先宣告 requires boundary-pair/1");
        if(!g_parsing_scene_file&&g_preview.ready)
            return boundary_pair_route_refuse(NULL,path,line_no,"D16a: 預覽尚未結束（確認或取消後才能 begin）");
        memset(in,0,offsetof(BoundaryPairInput,lines));
        in->active=true;in->ids[0]=a;in->ids[1]=b;in->begin_line=line_no;in->revision=g_definition_revision;return true;
    }
    if(!strcmp(verb,"end"))return boundary_pair_route_refuse(NULL,path,line_no,"D16a: 沒有進行中的 boundary-pair 輸入");
    if(g_parsing_scene_file&&(!strcmp(verb,"confirm")||!strcmp(verb,"cancel")))
        return boundary_pair_route_refuse(NULL,path,line_no,"D16a/R4: 場景檔不保存 token；confirm／cancel 只用於互動");
    if((!strcmp(verb,"cancel")||!strcmp(verb,"confirm"))&&!g_pair_host_route&&
        g_preview.ready&&g_preview.pair_batch&&g_pair_host_token&&g_preview.token==g_pair_host_token)
        return boundary_pair_route_refuse(NULL,path,line_no,"I8b: 這份兩支互頂壁邊材候選由宿主入口建立；請回兩支互頂壁邊材原操作以 token 及擁有碼確認或取消");
    if(!strcmp(verb,"cancel")&&count==2){
        if(g_preview.ready&&g_preview.pair_batch){boundary_pair_discard_preview();return true;}
        return boundary_pair_route_refuse(NULL,path,line_no,"D16a: 沒有可取消的 boundary-pair 輸入或預覽");
    }
    if(!strcmp(verb,"confirm")&&count==3){
        uint32_t token;
        if(!parse_u32(tokens[2],&token)||!g_preview.ready||!g_preview.pair_batch||token!=g_preview.token)
            return boundary_pair_route_refuse(NULL,path,line_no,"D16a: token 無效、已失效或不是 boundary-pair 預覽");
        char *confirm[2]={"confirm",tokens[2]};return boundary_pair_internal_line(path,line_no,confirm,2,world);
    }
    if(!strcmp(verb,"delete")&&count==4&&parse_u32(tokens[2],&a)&&parse_u32(tokens[3],&b)){
        if(!g_parsing_scene_file&&g_preview.ready)
            return boundary_pair_route_refuse(NULL,path,line_no,"D16a: 預覽尚未結束（確認或取消後才能準備刪除）");
        bool saved=g_pair_remove_armed;g_pair_remove_armed=true;bool ok;
        if(g_parsing_scene_file){char *remove[4]={"boundary-pair","remove",tokens[2],tokens[3]};ok=boundary_pair_internal_line(path,line_no,remove,4,world);}
        else{char source[96];snprintf(source,sizeof source,"boundary-pair delete %u %u",a,b);
            char *remove[5]={"preview","boundary-pair","remove",tokens[2],tokens[3]};ok=boundary_pair_stage(path,line_no,remove,5,world,source);}
        g_pair_remove_armed=saved;return ok;
    }
    return boundary_pair_route_refuse(NULL,path,line_no,"D16a: boundary-pair begin <a> <b>|end|confirm <token>|cancel|delete <a> <b>");
}
static bool apply_scene_line(const char *path,int line_no,char *tokens[],int count,World *world)
{
    g_reference_preview_blocked=false;
    {bool handled;bool routed=boundary_pair_route(path,line_no,tokens,count,world,&handled);if(handled)return routed;}
    if(app_scene_file_line_eligible(world,tokens,count)){
        AppSceneFileReplay *frame=g_scene_file_replay;char text[APP_SCENE_DEFER_LINE];
        if(frame->checkpoint&&app_scene_file_defer_safe(world,tokens,count)&&app_scene_file_defer_text(tokens,count,text)){
            if(frame->pending==APP_SCENE_DEFER_LINES&&!app_scene_file_flush(path,world))return false;
            if(!frame->pending)memcpy(frame->checkpoint,world,sizeof *world);
            g_reference_validation_deferred=true;g_scene_error_muted=true;
            bool ok=app_scene_file_line(path,line_no,tokens,count,world);
            g_reference_validation_deferred=false;g_scene_error_muted=false;
            if(ok){
                memcpy(frame->lines+frame->pending*APP_SCENE_DEFER_LINE,text,strlen(text)+1);
                frame->line_numbers[frame->pending]=line_no;
                if(!strcmp(tokens[0],"place"))frame->last_place=(long)frame->pending;
                ++frame->pending;return true;
            }
            /* An earlier invalid buffered line reports first; else this line fails again, unmuted, on the ordinary path. */
            if(!app_scene_file_flush(path,world))return false;
            char *again[SCENE_MAX_TOKENS];int again_count=split_tokens(text,again,SCENE_MAX_TOKENS);
            return again_count>0&&app_scene_file_line(path,line_no,again,again_count,world);
        }
        if(!app_scene_file_flush(path,world))return false;
        return app_scene_file_line(path,line_no,tokens,count,world);
    }
    if(!app_scene_file_flush(path,world))return false;
    AppWorldCandidate *candidate=app_world_candidate_create(world);
    if(!candidate){scene_error(path,line_no,"I32: candidate World allocation failed");return false;}
    bool retained=false;bool ok=apply_scene_line_candidate(path,line_no,tokens,count,world,candidate,&retained);
    if(!retained)app_world_candidate_destroy(candidate);return ok;
}

/* Optional scratch allocation: failure preserves the original per-line path.
 * parse_scene_file keeps its full closing validation outside the line frames,
 * so the final outer resolver is retained for the normal seal/publication. */
static bool app_scene_replay_file(const char *path,World *world)
{
    AppSceneFileReplay frame={0},*previous=g_scene_file_replay;
    frame.owner=g_active_app_candidate;
    if(frame.owner&&world==&frame.owner->after&&
       geo_candidate_state(app_candidate_core(frame.owner->control))==GEO_CANDIDATE_EVALUATING){
        frame.sources=geo_candidate_sources(app_candidate_core(frame.owner->control));
        if(frame.sources&&app_scene_file_graph_empty(&frame))frame.before=malloc(sizeof *frame.before);
    }
    frame.last_place=-1;
    if(frame.before){
        frame.checkpoint=malloc(sizeof *frame.checkpoint);
        frame.lines=malloc((size_t)APP_SCENE_DEFER_LINES*APP_SCENE_DEFER_LINE);
        frame.line_numbers=malloc((size_t)APP_SCENE_DEFER_LINES*sizeof *frame.line_numbers);
        if(!frame.checkpoint||!frame.lines||!frame.line_numbers){free(frame.checkpoint);frame.checkpoint=NULL;}
    }
    g_scene_file_replay=frame.before?&frame:NULL;
    bool ok=parse_scene_file(path,world);
    g_scene_file_replay=previous;free(frame.before);
    free(frame.checkpoint);free(frame.lines);free(frame.line_numbers);return ok;
}

/* Private closed-program replay for the bridge's built-in default only.
 * Keep the file-replay policy separate: scene_loading remains false here. */
typedef struct {
    AppWorldCandidate *owner;GeoEvalContext *sources;World *before;
    size_t next_line;bool fixed_lines;
} AppDefaultReplay;
static AppDefaultReplay *g_default_replay;
static const char *const app_default_replay_lines[]={
    "surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000",
    "timber 1 27 33 role boundary", "place 1 on 1 at-face e0 +u +n",
    "timber 2 27 33 role boundary", "place 2 on 1 at-face e2 +u +n",
    "spec 主支中線 500", "guide 1 1 v spec:主支中線",
    "timber 3 27 33 role primary", "place 3 on 1 at-line guide 1 +v +n"
};
static bool app_default_replay_lines_match(const char *const *lines,size_t count)
{
    if(count!=sizeof app_default_replay_lines/sizeof app_default_replay_lines[0])return false;
    for(size_t i=0;i<count;++i)if(strcmp(lines[i],app_default_replay_lines[i]))return false;
    return true;
}
static bool app_default_replay_line_eligible(World *world,size_t index,char **tokens,int count)
{
    AppDefaultReplay *frame=g_default_replay;
    if(!frame||!frame->fixed_lines)return false;
    if(!frame->before||!frame->owner||!frame->sources||frame->owner!=g_active_app_candidate||world!=&frame->owner->after||
       frame->sources!=geo_candidate_sources(app_candidate_core(frame->owner->control))||
       geo_candidate_state(app_candidate_core(frame->owner->control))!=GEO_CANDIDATE_EVALUATING||
       g_parsing_scene_file||g_scene_file_replay||index!=frame->next_line||
       index>=sizeof app_default_replay_lines/sizeof app_default_replay_lines[0]||
       app_candidate_evaluation_state(frame->owner->control)||geo_eval_provider_count(frame->sources)||
       geo_eval_node_count(frame->sources)||geo_eval_edge_count(frame->sources)||
       memcmp(frame->before,world,sizeof *world)){
        frame->fixed_lines=false;return false;
    }
    char text[SCENE_MAX_LINE],*expected[SCENE_MAX_TOKENS];
    snprintf(text,sizeof text,"%s",app_default_replay_lines[index]);
    int wanted=split_tokens(text,expected,SCENE_MAX_TOKENS);
    if(count!=wanted||count<=0){frame->fixed_lines=false;return false;}
    for(int i=0;i<count;++i)if(strcmp(tokens[i],expected[i])){frame->fixed_lines=false;return false;}
    const EngineeringState *engineering=&world->wood.engineering;
    const AssemblyState *assembly=&world->wood.assembly;
    const SectionProfileState *profiles=&world->wood.section_profiles;
    if(engineering->material_count||engineering->method_count||engineering->application_count||engineering->binding_count||
       assembly->rule_count||assembly->binding_count||assembly->instance_count||assembly->owner_count||
       assembly->generation_required||assembly->bay_required||assembly->loading||profiles->profile_count||profiles->member_count||profiles->run_count){
        frame->fixed_lines=false;return false;
    }
    /* The two reference-sensitive additions always use the original inner. */
    if(index==5||index==6)return false;
    if(reference_may_affect(world,tokens,count)||parameter_reference_edit(world,tokens,count)){
        frame->fixed_lines=false;return false;
    }
    return true;
}
static bool app_default_replay_line(const char *path,int line_no,char **tokens,int count,World *world,size_t index)
{
    AppDefaultReplay *frame=g_default_replay;
    if(!frame)return apply_scene_line(path,line_no,tokens,count,world);
    if(strcmp(path,"default")||line_no!=(int)index+1)frame->fixed_lines=false;
    if(!app_default_replay_line_eligible(world,index,tokens,count)){
        bool ok=apply_scene_line(path,line_no,tokens,count,world);
        if(ok){memcpy(frame->before,world,sizeof *world);++frame->next_line;}
        return ok;
    }
    if(!app_scene_direct_dimensions_allowed(path,line_no,tokens,count,world))return false;
    unsigned char operation[sizeof frame->owner->operation];
    memcpy(operation,&frame->owner->operation,sizeof operation);
    g_scene_last_error[0]='\0';g_engineering_error[0]='\0';g_reference_issue_count=0;
    AppSceneCandidateCall call={path,line_no,tokens,count,frame->before};
    bool ok=app_scene_candidate_apply(world,frame->sources,&call);
    const World *impact=ok?world:&g_reference_trial;
    /* The closed seven-line program cannot edit these three empty domains.
     * Keep the original post-evaluation checks explicit, including failure's
     * trial snapshot. A broken premise rejects; it never retries evaluation or
     * claims to reproduce a general retained-preview transaction. All other
     * stage command classes are excluded by the exact literal/token guard. */
    bool stage=memcmp(&frame->before->wood.engineering,&world->wood.engineering,sizeof world->wood.engineering)||
        memcmp(&frame->before->wood.assembly,&world->wood.assembly,sizeof world->wood.assembly)||
        memcmp(&frame->before->wood.section_profiles,&impact->wood.section_profiles,sizeof world->wood.section_profiles)||
        assembly_dimensions_changed(frame->before,world)||parameter_reference_edit(frame->before,tokens,count)||
        (reference_may_affect(frame->before,tokens,count)&&(!ok||reference_geometry_changed(frame->before,world)));
    if(stage){
        frame->fixed_lines=false;ok=false;
        if(!g_scene_last_error[0])scene_error(path,line_no,"I8a: default replay invariant changed; World unchanged");
    }
    if(ok&&!app_scene_file_sources_ready(frame->owner)){
        ok=false;scene_error(path,line_no,"I8: candidate seal failed; World unchanged");
    }
    bool changed=ok&&!g_parsing_scene_file&&strcmp(tokens[0],"canvas-pos")&&!world_definitions_equal(frame->before,world);
    memcpy(&frame->owner->operation,operation,sizeof operation);
    app_candidate_set_evaluation_state(frame->owner->control,NULL,NULL);
    if(!geo_eval_reset(frame->sources)){
        if(ok)scene_error(path,line_no,"I8: candidate seal failed; World unchanged");
        ok=false;
    }
    if(!ok){
        memcpy(world,frame->before,sizeof *world);
        if(!g_scene_last_error[0])scene_error(path,line_no,"I8: invalid definition/reference; World unchanged");
        return false;
    }
    if(changed)++g_definition_revision;
    memcpy(frame->before,world,sizeof *world);++frame->next_line;
    return true;
}


static bool reference_default_world(World *world)
{
    const char *lines[]={
        "surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000",
        "timber 1 27 33 role boundary", "place 1 on 1 at-face e0 +u +n",
        "timber 2 27 33 role boundary", "place 2 on 1 at-face e2 +u +n",
        "spec 主支中線 500", "guide 1 1 v spec:主支中線",
        "timber 3 27 33 role primary", "place 3 on 1 at-line guide 1 +v +n"
    };
    AppDefaultReplay *frame=g_default_replay;
    if(frame){frame->fixed_lines=app_default_replay_lines_match(lines,sizeof lines/sizeof lines[0]);frame->next_line=0;}
    memset(world,0,sizeof *world);
    if(frame)memcpy(frame->before,world,sizeof *world);
    for (size_t i=0;i<sizeof lines/sizeof lines[0];++i) {
        char buf[SCENE_MAX_LINE],*tokens[SCENE_MAX_TOKENS];
        snprintf(buf,sizeof buf,"%s",lines[i]); int n=split_tokens(buf,tokens,SCENE_MAX_TOKENS);
        bool ok=frame?app_default_replay_line("default",(int)i+1,tokens,n,world,i):apply_scene_line("default",(int)i+1,tokens,n,world);
        if(!ok)return false;
    }
    return true;
}

/* Optional scratch OOM preserves all nine original inner transactions. The
 * caller restores its entry revision before the final world_revalidate; that
 * final graph is intentionally outside this line frame and remains retained. */
static bool reference_default_world_owned(World *world)
{
    AppDefaultReplay frame={0},*previous=g_default_replay;
    frame.owner=g_active_app_candidate;
    if(!g_parsing_scene_file&&!g_scene_file_replay&&frame.owner&&world==&frame.owner->after&&
       geo_candidate_state(app_candidate_core(frame.owner->control))==GEO_CANDIDATE_EVALUATING){
        frame.sources=geo_candidate_sources(app_candidate_core(frame.owner->control));
        if(frame.sources&&!app_candidate_evaluation_state(frame.owner->control)&&!geo_eval_provider_count(frame.sources)&&
           !geo_eval_node_count(frame.sources)&&!geo_eval_edge_count(frame.sources))frame.before=malloc(sizeof *frame.before);
    }
    g_default_replay=frame.before?&frame:NULL;
    bool ok=reference_default_world(world);
    g_default_replay=previous;free(frame.before);return ok;
}

/* GEO-300: which scene-file lines may wait for the validation of their run.
 * A run may only add things; it must never change a value that an earlier
 * buffered placement was computed from (ChatGPT review 6809384650, B1).
 * - timber: only a new id. Redeclaring an existing member can change A/B
 *   read by a guide or by a buffered placement, so it validates at once.
 * - place: every field after the surface is a known word, an integer, an
 *   outline or hole edge, or a member that is already placed (earlier
 *   order). A member that is not placed yet is a forward reference and is
 *   judged immediately on the ordinary path, as before. */
static bool app_scene_file_defer_digits(const char *text)
{
    if(!*text)return false;
    for(;*text;++text)if(*text<'0'||*text>'9')return false;
    return true;
}
static bool app_scene_file_defer_safe(const World *world,char **tokens,int count)
{
    uint32_t id;
    if(!strcmp(tokens[0],"timber"))
        return count>1&&parse_u32(tokens[1],&id)&&reference_timber_index(world,id)<0;
    if(strcmp(tokens[0],"place")||count<5)return false;
    static const char *const words[]={"at-line","at-face","guide","grid","rule","u","v","band","through","between"};
    for(int i=4;i<count;++i){
        const char *token=tokens[i];bool known=false;
        for(size_t k=0;k<sizeof words/sizeof *words;++k)if(!strcmp(token,words[k]))known=true;
        if(known)continue;
        if((token[0]=='+'||token[0]=='-')&&((token[1]>='a'&&token[1]<='z'&&!token[2])||app_scene_file_defer_digits(token+1)))continue;
        if(app_scene_file_defer_digits(token))continue;
        if(token[0]=='e'&&app_scene_file_defer_digits(token+1))continue;
        if(token[0]=='h'){
            const char *edge=strchr(token,'e');size_t hole=edge?(size_t)(edge-token-1):0;char digits[16];
            if(!edge||!hole||hole>=sizeof digits)return false;
            memcpy(digits,token+1,hole);digits[hole]='\0';
            if(app_scene_file_defer_digits(digits)&&app_scene_file_defer_digits(edge+1))continue;
            return false;
        }
        if(token[0]=='t'&&app_scene_file_defer_digits(token+1)&&parse_u32(token+1,&id)){
            int index=reference_timber_index(world,id);
            if(index>=0&&world->wood.timbers[index].placed)continue;
        }
        return false;
    }
    return true;
}
