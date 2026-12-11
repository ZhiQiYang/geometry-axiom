/* Structured I8a report, derived geometry for UI, and reference snapping. */
static void json_reference_grid(const World *w,const ReferenceGrid *g);
static void json_assembly_state(const World *w,bool geometry);
static void json_assembly_identity_fields(AsmIdentity identity)
{
    if(identity.kind==ASM_ID_PRIMARY)printf("\"primary\":%u",identity.key);
    else if(identity.kind==ASM_ID_SECONDARY)printf("\"secondary\":{\"line\":%u,\"left\":%u,\"right\":%u}",identity.key,identity.left,identity.right);
    else printf("\"memberId\":%u",identity.key);
}
static const AsmOwner *json_assembly_owner_find(const World *world,uint32_t timber)
{for(size_t i=0;i<world->wood.assembly.owner_count;++i)if(world->wood.assembly.owners[i].timber==timber)return &world->wood.assembly.owners[i];return NULL;}
static void json_assembly_owner_value(const AsmOwner *owner)
{if(!owner){fputs("null",stdout);return;}printf("{\"instance\":%u,\"identity\":{",owner->instance);json_assembly_identity_fields(wood_assembly_owner_identity(owner));fputs("}}",stdout);}
static void json_bay_issue(const AsmBayIssue *e)
{
    fputs("{\"category\":",stdout);js_string(e->category);fputs(",\"code\":",stdout);js_string(e->code);fputs(",\"clause\":",stdout);js_string(e->clause);
    printf(",\"instanceId\":%u",e->instance);if(e->primary)printf(",\"primaryKey\":%u",e->primary);if(e->line)printf(",\"lineKey\":%u",e->line);
    if(e->owned)printf(",\"ownedTimberId\":%u",e->owned);
    fputs(",\"expected\":",stdout);js_string(e->expected);fputs(",\"actual\":",stdout);js_string(e->actual);fputs(",\"message\":",stdout);js_string(e->actual);
    fputs(",\"dependencyPath\":[",stdout);for(size_t i=0;i<e->path_count;++i){const WoodAssemblyDependency *p=&e->path[i];const char *kind=p->kind==ASM_DEP_TIMBER?"timber":p->kind==ASM_DEP_GUIDE?"guide":p->kind==ASM_DEP_GRID?"grid":p->kind==ASM_DEP_DATUM?"datum":"outline";printf("%s{\"kind\":\"%s\",\"id\":%u}",i?",":"",kind,p->id);}fputs("]}",stdout);
}
static size_t json_bay_issues(bool comma)
{const AsmBayReport *r=&g_preview.transaction->bay_report;for(size_t i=0;i<r->issue_count;++i){if(comma||i)putchar(',');json_bay_issue(&r->issues[i]);}return r->issue_count;}
static void json_bay_cells(void)
{
    const AsmBayReport *report=&g_preview.transaction->bay_report;const World *after=&g_preview.transaction->after;putchar('[');
    for(size_t i=0;i<report->cell_count;++i){const AsmBayCellReport *cell=&report->cells[i];int index=cell->timber?reference_timber_index(after,cell->timber):-1;bool failed=!cell->omitted&&(index<0||!after->wood.timbers[index].placed);
        for(size_t k=0;k<g_preview.issue_count;++k)if(cell->timber&&g_preview.issues[k].timber==cell->timber)failed=true;
        for(size_t k=0;k<report->issue_count;++k){const AsmBayIssue *issue=&report->issues[k];if(issue->instance==cell->instance&&(issue->line==cell->line||(issue->primary&&(issue->primary==cell->left||issue->primary==cell->right))))failed=true;}
        printf("%s{\"instanceId\":%u,\"line\":%u,\"left\":%u,\"right\":%u,\"status\":\"%s\",\"timberId\":",i?",":"",cell->instance,cell->line,cell->left,cell->right,cell->omitted?"omitted":failed?"failed":"generated");
        if(cell->timber)printf("%u",cell->timber);else fputs("null",stdout);fputs(",\"violations\":[",stdout);bool first=true;
        for(size_t k=0;k<g_preview.issue_count;++k){const ReferenceIssue *issue=&g_preview.issues[k];if(!cell->timber||issue->timber!=cell->timber)continue;
            if(!first)putchar(',');first=false;fputs("{\"category\":\"INVALID\",\"code\":\"GEOMETRY_INVALID\",\"clause\":",stdout);js_string(issue->clause);fputs(",\"expected\":",stdout);js_string(issue->expected);fputs(",\"actual\":",stdout);js_string(issue->actual);putchar('}');}
        for(size_t k=0;k<report->issue_count;++k){const AsmBayIssue *issue=&report->issues[k];if(issue->instance!=cell->instance||(issue->line!=cell->line&&(!issue->primary||(issue->primary!=cell->left&&issue->primary!=cell->right))))continue;if(!first)putchar(',');first=false;json_bay_issue(issue);}
        fputs("]}",stdout);
    }putchar(']');
}
static void json_reference_geometry(const World *w,int i)
{
    if (i<0 || !w->wood.timbers[i].placed) { fputs("null",stdout); return; }
    const Timber *t=&w->wood.timbers[i]; const TimberAnchor *a=&w->wood.anchors[i];
    const PlacementSurface *p=world_find_placement(w,a->placement_id); SurfaceRegion2 f;
    if (!p || !timber_a0_footprint_uv(p,t,a,&f)) { fputs("null",stdout); return; }
    bool along=a->length_direction==SURFACE_DIRECTION_POS_V || a->length_direction==SURFACE_DIRECTION_NEG_V;
    Coord center=(along?f.min_u:f.min_v)+t->size_a/2;
    printf("{\"surface\":%u,\"centerline\":%lld,\"length\":%lld,\"u\":%lld,\"v\":%lld,\"dir\":\"%s\",\"side\":\"%s\",\"A\":%lld,\"B\":%lld,\"origin\":[%lld,%lld,%lld]",
        a->placement_id,(long long)center,(long long)t->length,(long long)a->uv.u,(long long)a->uv.v,
        length_dir_word(a->length_direction),depth_side_word(a->depth_side),(long long)t->size_a,(long long)t->size_b,
        (long long)t->origin.x,(long long)t->origin.y,(long long)t->origin.z);
    printf(",\"axes\":[[%lld,%lld,%lld],[%lld,%lld,%lld],[%lld,%lld,%lld]]",
        (long long)t->axis_length.x,(long long)t->axis_length.y,(long long)t->axis_length.z,
        (long long)t->axis_a.x,(long long)t->axis_a.y,(long long)t->axis_a.z,
        (long long)t->axis_b.x,(long long)t->axis_b.y,(long long)t->axis_b.z);
    /* D41 supplies a boundary, never a preferred placement or proximity match. */
    const PanelFill *fill=p->derived_fill_id?pf_find(w,p->derived_fill_id):NULL;
    const FinishSurface *finish=fill?fs_find(w,fill->finish_id):NULL;
    uint32_t boundary=finish?finish->boundary_id:p->boundary_id;
    fputs(",\"sourceBoundaryId\":",stdout);
    if(boundary)printf("%u",boundary);else fputs("null",stdout);
    fputs(",\"sourcePlacementIds\":[",stdout);bool first_source=true;
    if(!p->derived_fill_id)printf("%u",p->id);
    else if(finish){
        /* Sort without mutating the World; at most the existing D4 capacity. */
        uint32_t last=0;bool have_last=false;
        for(;;){uint32_t next=0;bool found=false;
            for(size_t k=0;k<world_placement_count(w);++k){const PlacementSurface *candidate=world_placement_at(w,k);
                if(candidate->derived_fill_id||candidate->boundary_id!=boundary||(have_last&&candidate->id<=last))continue;
                if(!found||candidate->id<next){next=candidate->id;found=true;}}
            if(!found)break;printf("%s%u",first_source?"":",",next);first_source=false;last=next;have_last=true;}
    }
    Point3 low=t->origin,high=t->origin;
    for(int face=0;face<TIMBER_FACE_COUNT;++face){Quad3 quad;timber_get_face_room(t,(TimberFaceId)face,&quad);
        for(size_t vertex=0;vertex<4;++vertex){Point3 q=quad.vertices[vertex];
            if(q.x<low.x)low.x=q.x;if(q.y<low.y)low.y=q.y;if(q.z<low.z)low.z=q.z;
            if(q.x>high.x)high.x=q.x;if(q.y>high.y)high.y=q.y;if(q.z>high.z)high.z=q.z;}}
    printf("],\"worldBounds\":{\"min\":[%lld,%lld,%lld],\"max\":[%lld,%lld,%lld]}}",
        (long long)low.x,(long long)low.y,(long long)low.z,(long long)high.x,(long long)high.y,(long long)high.z);
}
static void json_reference_guide(const World *w,size_t i)
{
    const GuideLine *g=&geo_guides_values(&w->geo.guide_lines)[i];
    const PlacementSurface *p=world_find_placement(w,g->placement_id);
    if (!g->resolved || !p) { fputs("null",stdout); return; }
    printf("{\"id\":%u,\"surface\":%u,\"source\":\"%s\",\"datum\":%u,\"axis\":\"%s\",\"off\":%lld,\"expression\":",
        g->id,g->placement_id,g->source==GUIDE_DATUM?"datum":"local",g->datum_id,
        g->direction==GUIDE_ALONG_U?"u":"v",(long long)g->offset);
    js_string(app_guide_expression(w,g->id));
    Vector3 along=g->direction==GUIDE_ALONG_U?p->frame.axis_u:p->frame.axis_v;
    Vector3 cross=g->direction==GUIDE_ALONG_U?p->frame.axis_v:p->frame.axis_u;
    printf(",\"worldPoint\":[%lld,%lld,%lld],\"worldDirection\":[%lld,%lld,%lld],\"segments\":[",
        (long long)(p->frame.origin.x+cross.x*g->offset),(long long)(p->frame.origin.y+cross.y*g->offset),(long long)(p->frame.origin.z+cross.z*g->offset),
        (long long)along.x,(long long)along.y,(long long)along.z);
    SurfaceSegment2 segments[GUIDE_MAX_SEGMENTS];
    size_t count=guide_line_get_local_segments(p,world_placement_boundary(w,p),g,segments,GUIDE_MAX_SEGMENTS);
    for (size_t j=0;j<count;++j) printf("%s[[%lld,%lld],[%lld,%lld]]",j?",":"",
        (long long)segments[j].start.u,(long long)segments[j].start.v,
        (long long)segments[j].end.u,(long long)segments[j].end.v);
    fputs("]}",stdout);
}
static void json_reference_datum(const World *w,const GeoDatum *d)
{
    if(!d){fputs("null",stdout);return;}
    printf("{\"id\":%u,\"axis\":\"%c\",\"position\":%lld,\"expression\":",d->id,'X'+d->axis,(long long)d->position);js_string(app_datum_expression(w,d->id));putchar('}');
}
/* Serialize the rebuilt candidate, including new and retired owned identities.
 * Existing-but-invalid geometry is not mislabeled as a deletion. */
static void json_candidate_timbers(const World *before,const World *after,bool include_new)
{
    putchar('[');bool first=true;
    for (int pass=0;pass<(include_new?2:1);++pass) {
        const World *w=pass?after:before;
        for (size_t i=0;i<w->wood.timber_count;++i) {
            const Timber *t=&w->wood.timbers[i];if (!t->placed&&!json_assembly_owner_find(w,t->id)) continue;
            int old=reference_timber_index(before,t->id),now=reference_timber_index(after,t->id);
            if (pass && old>=0 && (before->wood.timbers[old].placed||json_assembly_owner_find(before,t->id))) continue;
            if (!first) putchar(',');first=false;
            printf("{\"id\":%u,\"before\":",t->id);json_reference_geometry(before,old);
            fputs(",\"after\":",stdout);json_reference_geometry(after,now);
            const char *change=old<0?"created":now<0?"deleted":"kept";
            if(old>=0&&now>=0){const Timber *a=&before->wood.timbers[old],*b=&after->wood.timbers[now];
                if(a->placed!=b->placed||a->length!=b->length||a->size_a!=b->size_a||a->size_b!=b->size_b||memcmp(&a->origin,&b->origin,sizeof a->origin)||memcmp(&a->axis_length,&b->axis_length,sizeof a->axis_length)||memcmp(&a->axis_a,&b->axis_a,sizeof a->axis_a)||memcmp(&a->axis_b,&b->axis_b,sizeof a->axis_b)||before->wood.anchors[old].placement_id!=after->wood.anchors[now].placement_id)change="moved";}
            printf(",\"change\":\"%s\",\"owner\":",change);const AsmOwner *owner=json_assembly_owner_find(now>=0?after:before,t->id);json_assembly_owner_value(owner);putchar('}');
        }
    }
    putchar(']');
}
static void json_candidate_guides(const World *before,const World *after)
{
    putchar('[');
    for (size_t i=0;i<geo_guides_count(&before->geo.guide_lines);++i) {
        const GuideLine *g=&geo_guides_values(&before->geo.guide_lines)[i];
        printf("%s{\"id\":%u,\"before\":",i?",":"",g->id); json_reference_guide(before,i);
        fputs(",\"after\":",stdout); size_t j=0;
        while (j<geo_guides_count(&after->geo.guide_lines) && geo_guides_values(&after->geo.guide_lines)[j].id!=g->id) ++j;
        if (j==geo_guides_count(&after->geo.guide_lines)) fputs("null",stdout); else json_reference_guide(after,j);
        putchar('}');
    }
    bool first=geo_guides_count(&before->geo.guide_lines)==0;
    for (size_t i=0;i<geo_guides_count(&after->geo.guide_lines);++i) {
        const GuideLine *g=&geo_guides_values(&after->geo.guide_lines)[i];
        if (world_find_guide(before,g->id)) continue;
        printf("%s{\"id\":%u,\"before\":null,\"after\":",first?"":",",g->id); first=false;
        json_reference_guide(after,i); putchar('}');
    }
    putchar(']');
}
static void json_candidate_geometry(const World *before,const World *after)
{
    fputs("{\"schema\":\"candidate-geometry/1\",\"timbers\":",stdout);
    json_candidate_timbers(before,after,true);
    fputs(",\"guides\":",stdout);json_candidate_guides(before,after);putchar('}');
}
/* I8a/D16a: every group in the old or new candidate, with each member's
 * authored source, role, old/new interval and the actual central contact. */
static bool json_pair_member_facts(const World *w,uint32_t id,SurfaceRegion2 *f,bool *along,bool *positive)
{
    int i=reference_timber_index(w,id);if(i<0||!w->wood.timbers[i].placed)return false;
    const TimberAnchor *a=&w->wood.anchors[i];const PlacementSurface *p=world_find_placement(w,a->placement_id);
    if(!p||!timber_a0_footprint_uv(p,&w->wood.timbers[i],a,f))return false;
    *along=a->length_direction==SURFACE_DIRECTION_POS_V||a->length_direction==SURFACE_DIRECTION_NEG_V;
    *positive=a->length_direction==SURFACE_DIRECTION_POS_U||a->length_direction==SURFACE_DIRECTION_POS_V;return true;
}
static void json_pair_member(const World *w,uint32_t id)
{
    int i=reference_timber_index(w,id);
    if(i<0){fputs("null",stdout);return;}
    const Timber *t=&w->wood.timbers[i];const TimberAnchor *a=&w->wood.anchors[i];
    printf("{\"id\":%u,\"role\":\"%s\",\"A\":%lld,\"B\":%lld,\"source\":{\"surface\":%u,\"kind\":\"at-face\",\"edge\":\"e%d\",\"dir\":\"%s\",\"side\":\"%s\"},\"order\":%llu",
        t->id,timber_role_name(t->role),(long long)t->size_a,(long long)t->size_b,a->placement_id,a->ref_edge,
        length_dir_word(a->length_direction),depth_side_word(a->depth_side),(unsigned long long)a->order);
    SurfaceRegion2 f;bool along,positive;
    if(json_pair_member_facts(w,id,&f,&along,&positive))
        printf(",\"interval\":[%lld,%lld],\"cross\":[%lld,%lld]",(long long)(along?f.min_v:f.min_u),(long long)(along?f.max_v:f.max_u),
            (long long)(along?f.min_u:f.min_v),(long long)(along?f.max_u:f.max_v));
    else fputs(",\"interval\":null,\"cross\":null",stdout);
    fputs(",\"geometry\":",stdout);json_reference_geometry(w,i);putchar('}');
}
static void json_pair_contacts(const World *w,uint32_t first,uint32_t second)
{
    putchar('[');SurfaceRegion2 f[2];bool along[2],positive[2];
    if(json_pair_member_facts(w,first,&f[0],&along[0],&positive[0])&&json_pair_member_facts(w,second,&f[1],&along[1],&positive[1])&&along[0]==along[1]){
        uint32_t ids[2]={first,second};bool any=false;
        for(int k=0;k<2;++k){int o=1-k;
            Coord hi=along[k]?f[k].max_v:f[k].max_u,lo_other=along[o]?f[o].min_v:f[o].min_u;
            if(hi!=lo_other)continue;
            Coord c0=along[k]?f[k].min_u:f[k].min_v,c1=along[k]?f[k].max_u:f[k].max_v;
            Coord d0=along[o]?f[o].min_u:f[o].min_v,d1=along[o]?f[o].max_u:f[o].max_v;
            Coord lo=c0>d0?c0:d0,top=c1<d1?c1:d1;if(top<=lo)continue;
            printf("%s{\"member\":%u,\"end\":\"%s\",\"peer\":%u,\"peerEnd\":\"%s\",\"plane\":%lld,\"contact\":[%lld,%lld]}",any?",":"",
                ids[k],positive[k]?"END":"START",ids[o],positive[o]?"START":"END",(long long)hi,(long long)lo,(long long)top);any=true;
        }
    }
    putchar(']');
}
static bool json_pair_equal(const World *a,const World *b,uint32_t id)
{
    int i=reference_timber_index(a,id),j=reference_timber_index(b,id);
    if(i<0||j<0)return false;
    const Timber *x=&a->wood.timbers[i],*y=&b->wood.timbers[j];const TimberAnchor *p=&a->wood.anchors[i],*q=&b->wood.anchors[j];
    return x->size_a==y->size_a&&x->size_b==y->size_b&&x->role==y->role&&p->placement_id==q->placement_id&&p->ref_edge==q->ref_edge&&
        p->length_direction==q->length_direction&&p->depth_side==q->depth_side&&p->order==q->order;
}
static void json_boundary_pair_preview(void)
{
    const World *before=&g_preview.transaction->before,*after=&g_preview.transaction->after;
    fputs(",\"boundaryPairs\":[",stdout);bool first=true;
    for(int pass=0;pass<2;++pass){const World *w=pass?after:before;
        for(size_t i=0;i<w->wood.boundary_pair_count;++i){
            uint32_t a=w->wood.boundary_pairs[i].first,b=w->wood.boundary_pairs[i].second;
            int in_before=boundary_pair_index(before,a),in_after=boundary_pair_index(after,a);
            bool old_pair=in_before>=0&&before->wood.boundary_pairs[in_before].second==b;
            bool new_pair=in_after>=0&&after->wood.boundary_pairs[in_after].second==b;
            if(pass&&old_pair)continue;
            const char *change=!old_pair?"created":!new_pair?"removed":
                json_pair_equal(before,after,a)&&json_pair_equal(before,after,b)?"unchanged":"redeclared";
            printf("%s{\"first\":%u,\"second\":%u,\"capability\":\"boundary-pair/1\",\"change\":\"%s\",\"before\":",first?"":",",a,b,change);first=false;
            if(old_pair){printf("{\"members\":[");json_pair_member(before,a);putchar(',');json_pair_member(before,b);fputs("],\"contacts\":",stdout);json_pair_contacts(before,a,b);putchar('}');}
            else fputs("null",stdout);
            fputs(",\"after\":",stdout);
            if(new_pair){printf("{\"members\":[");json_pair_member(after,a);putchar(',');json_pair_member(after,b);fputs("],\"contacts\":",stdout);json_pair_contacts(after,a,b);putchar('}');}
            else fputs("null",stdout);
            putchar('}');
        }
    }
    putchar(']');
}
/* I8a/D16a: every timber the candidate changes, with its own authored role,
 * source and the actual end contacts, not only its moved geometry. */
static void json_reference_timber_definition(const Timber *,const TimberAnchor *);
static void reference_timber_placement_text(const TimberAnchor *,char *,size_t,char *,size_t);
static void json_impact_dimensions(const World *,int);
static bool json_impact_dimensions_changed(const World *,int,const World *,int);
typedef struct {int end;Coord at;int kind;uint32_t timber;int edge,hole,fixity;Coord lo,hi;} ImpactContact;
enum { IMPACT_CONTACT_CAPACITY=64 };
static int json_impact_contact_list(const World *w,int i,ImpactContact *out)
{
    const Timber *t=&w->wood.timbers[i];const TimberAnchor *a=&w->wood.anchors[i];
    const PlacementSurface *p=world_find_placement(w,a->placement_id);SurfaceRegion2 f;
    if(!t->placed||!p||!timber_a0_footprint_uv(p,t,a,&f))return -1;
    bool along=a->length_direction==SURFACE_DIRECTION_POS_V||a->length_direction==SURFACE_DIRECTION_NEG_V;
    bool positive=a->length_direction==SURFACE_DIRECTION_POS_U||a->length_direction==SURFACE_DIRECTION_POS_V;
    SpaceBoundarySurface effective;
    const SpaceBoundarySurface *b=placement_boundary_for_rect(p,placement_effective_boundary(p,world_placement_boundary(w,p),&effective),&f);
    static StopFace faces[STOP_FACE_MAX];size_t n=collect_stop_faces(w,p,b,along,t,faces,STOP_FACE_MAX);
    Coord lo=along?f.min_u:f.min_v,hi=along?f.max_u:f.max_v,ends[2]={along?f.min_v:f.min_u,along?f.max_v:f.max_u};
    int count=0;
    for(int k=0;k<2;++k)for(size_t j=0;j<n&&count<IMPACT_CONTACT_CAPACITY;++j){
        const StopFace *face=&faces[j];if(face->fixed!=ends[k])continue;
        Coord c0=face->lo>lo?face->lo:lo,c1=face->hi<hi?face->hi:hi;if(c1<=c0)continue;
        ImpactContact c;memset(&c,0,sizeof c);c.end=(k==0)==positive?0:1;c.at=ends[k];c.kind=face->kind;
        if(face->kind==WOOD_STOP_MEMBER_SIDE)c.timber=face->timber_id;else{c.edge=face->edge_index;c.hole=face->hole_index;c.fixity=face->fixity;}
        c.lo=c0;c.hi=c1;out[count++]=c;
    }
    return count;
}
static void json_impact_contacts(const World *w,int i)
{
    ImpactContact list[IMPACT_CONTACT_CAPACITY];int n=json_impact_contact_list(w,i,list);
    if(n<0){fputs("null",stdout);return;}
    putchar('[');
    for(int k=0;k<n;++k){const ImpactContact *c=&list[k];
        printf("%s{\"end\":\"%s\",\"at\":%lld,\"kind\":\"%s\"",k?",":"",c->end?"END":"START",(long long)c->at,
            c->kind==WOOD_STOP_MEMBER_SIDE?"timber":c->kind==WOOD_STOP_HOLE_EDGE?"hole-edge":"outline-edge");
        if(c->kind==WOOD_STOP_MEMBER_SIDE)printf(",\"timber\":%u",c->timber);
        else printf(",\"edge\":%d,\"hole\":%d,\"fixed\":%s",c->edge,c->hole,c->fixity?"true":"false");
        printf(",\"contact\":[%lld,%lld]}",(long long)c->lo,(long long)c->hi);
    }
    putchar(']');
}
static bool json_impact_contacts_changed(const World *before,int old,const World *after,int now)
{
    ImpactContact x[IMPACT_CONTACT_CAPACITY],y[IMPACT_CONTACT_CAPACITY];
    int n=json_impact_contact_list(before,old,x),m=json_impact_contact_list(after,now,y);
    return n!=m||(n>0&&memcmp(x,y,(size_t)n*sizeof x[0]));
}
static void json_impact_source(const World *w,int i)
{
    const Timber *t=&w->wood.timbers[i];const TimberAnchor *a=&w->wood.anchors[i];
    char anchor[1100],selector[2200];reference_timber_placement_text(a,anchor,sizeof anchor,selector,sizeof selector);
    /* Preserve the existing source keys; authored facts do not depend on a
     * successful geometry result. The common definition reader stays unchanged. */
    fputs("{\"anchor\":",stdout);js_string(anchor);fputs(",\"selector\":",stdout);js_string(selector);
    printf(",\"priority\":%lld,\"surface\":%u,\"dir\":\"%s\",\"side\":\"%s\",\"dimensions\":",
        (long long)t->cut_priority,a->placement_id,length_dir_word(a->length_direction),depth_side_word(a->depth_side));
    json_impact_dimensions(w,i);putchar('}');
}
static void json_impact_side(const World *w,int i)
{
    if(i<0){fputs("null",stdout);return;}
    const Timber *t=&w->wood.timbers[i];int pair=boundary_pair_index(w,t->id);
    printf("{\"role\":\"%s\",\"A\":%lld,\"B\":%lld,\"source\":",timber_role_name(t->role),(long long)t->size_a,(long long)t->size_b);
    json_impact_source(w,i);
    printf(",\"order\":%llu,\"boundaryPair\":",(unsigned long long)w->wood.anchors[i].order);
    if(pair>=0)printf("[%u,%u]",w->wood.boundary_pairs[pair].first,w->wood.boundary_pairs[pair].second);else fputs("null",stdout);
    SurfaceRegion2 footprint;bool along,positive;
    if(json_pair_member_facts(w,t->id,&footprint,&along,&positive))
        printf(",\"interval\":[%lld,%lld],\"cross\":[%lld,%lld]",
            (long long)(along?footprint.min_v:footprint.min_u),(long long)(along?footprint.max_v:footprint.max_u),
            (long long)(along?footprint.min_u:footprint.min_v),(long long)(along?footprint.max_u:footprint.max_v));
    else fputs(",\"interval\":null,\"cross\":null",stdout);
    fputs(",\"geometry\":",stdout);json_reference_geometry(w,i);
    fputs(",\"contacts\":",stdout);json_impact_contacts(w,i);putchar('}');
}
static bool json_impact_changed(const World *before,int old,const World *after,int now)
{
    if(old<0||now<0)return old!=now;
    const Timber *a=&before->wood.timbers[old],*b=&after->wood.timbers[now];
    const TimberAnchor *p=&before->wood.anchors[old],*q=&after->wood.anchors[now];
    return a->placed!=b->placed||a->length!=b->length||a->size_a!=b->size_a||a->size_b!=b->size_b||a->role!=b->role||a->cut_priority!=b->cut_priority||
        memcmp(&a->origin,&b->origin,sizeof a->origin)||memcmp(&a->axis_length,&b->axis_length,sizeof a->axis_length)||
        p->placement_id!=q->placement_id||p->anchor_kind!=q->anchor_kind||p->ref_edge!=q->ref_edge||p->ref_hole!=q->ref_hole||
        p->ref_guide!=q->ref_guide||p->ref_timber!=q->ref_timber||p->ref_is_timber!=q->ref_is_timber||p->length_direction!=q->length_direction||
        p->depth_side!=q->depth_side||p->order!=q->order||(boundary_pair_index(before,a->id)>=0)!=(boundary_pair_index(after,b->id)>=0)||
        json_impact_dimensions_changed(before,old,after,now)||json_impact_contacts_changed(before,old,after,now);
}
static void json_timber_impacts(void)
{
    const World *before=&g_preview.transaction->before,*after=&g_preview.transaction->after;
    if(!before->wood.boundary_pair_count&&!after->wood.boundary_pair_count)return;
    fputs(",\"timberImpacts\":[",stdout);bool first=true;
    for(int pass=0;pass<2;++pass){const World *w=pass?after:before;
        for(size_t i=0;i<w->wood.timber_count;++i){uint32_t id=w->wood.timbers[i].id;
            int old=reference_timber_index(before,id),now=reference_timber_index(after,id);
            if(pass&&old>=0)continue;
            bool changed=json_impact_changed(before,old,after,now);
            /* I8a lists both members with every actual endpoint contact even
             * when one member, or the complete redeclaration, is unchanged. */
            if(!changed&&boundary_pair_index(before,id)<0&&boundary_pair_index(after,id)<0)continue;
            printf("%s{\"id\":%u,\"change\":\"%s\",\"before\":",first?"":",",id,old<0?"created":now<0?"deleted":changed?"changed":"unchanged");first=false;
            json_impact_side(before,old);fputs(",\"after\":",stdout);json_impact_side(after,now);putchar('}');
        }
    }
    putchar(']');
}
static void json_reference_preview_payload(bool token_available)
{
    if(token_available)printf("\"token\":%u",g_preview.token);else fputs("\"token\":null",stdout);
    printf(",\"valid\":%s,\"command\":",g_preview.valid?"true":"false");
    js_string(g_preview.command);fputs(",\"timbers\":",stdout);
    json_candidate_timbers(&g_preview.transaction->before,&g_preview.transaction->after,true);
    fputs(",\"guides\":",stdout);json_candidate_guides(&g_preview.transaction->before,&g_preview.transaction->after);
    fputs(",\"grids\":[",stdout); bool first=true;
    for (size_t i=0;i<g_preview.transaction->before.wood.grid_applications.count;++i) {
        const ReferenceGrid *g=&g_preview.transaction->before.wood.grid_applications.items[i];
        const ReferenceGrid *after=world_find_grid(&g_preview.transaction->after,g->id);
        printf("%s{\"id\":%u,\"before\":",first?"":",",g->id); first=false;
        json_reference_grid(&g_preview.transaction->before,g);
        fputs(",\"after\":",stdout);
        if (after) json_reference_grid(&g_preview.transaction->after,after); else fputs("null",stdout);
        putchar('}');
    }
    for (size_t i=0;i<g_preview.transaction->after.wood.grid_applications.count;++i) {
        const ReferenceGrid *g=&g_preview.transaction->after.wood.grid_applications.items[i];
        if (world_find_grid(&g_preview.transaction->before,g->id)) continue;
        printf("%s{\"id\":%u,\"before\":null,\"after\":",first?"":",",g->id); first=false;
        json_reference_grid(&g_preview.transaction->after,g); putchar('}');
    }
    fputs("],\"datums\":[",stdout);first=true;
    for(int pass=0;pass<2;++pass){const World *w=pass?&g_preview.transaction->after:&g_preview.transaction->before;
        for(size_t i=0;i<geo_datums_count(&w->geo.datum_planes);++i){uint32_t id=geo_datums_at(&w->geo.datum_planes,i)->id;
            const GeoDatum *before=world_find_datum(&g_preview.transaction->before,id),*after=world_find_datum(&g_preview.transaction->after,id);
            if(pass && before)continue;
            printf("%s{\"id\":%u,\"before\":",first?"":",",id);first=false;json_reference_datum(&g_preview.transaction->before,before);fputs(",\"after\":",stdout);json_reference_datum(&g_preview.transaction->after,after);putchar('}');
        }
    }putchar(']');
    json_grid_system_preview();
    json_grid_binding_preview();
    json_boundary_preview();
    json_boundary_pair_preview();
    json_timber_impacts();
    fputs(",\"assembly\":{\"before\":",stdout);json_assembly_state(&g_preview.transaction->before,false);
    fputs(",\"after\":",stdout);json_assembly_state(&g_preview.transaction->after,false);putchar('}');
    fputs(",\"bayCells\":",stdout);json_bay_cells();
    json_section_profile_impact(&g_preview.transaction->before,&g_preview.transaction->after);
    fputs(",\"violations\":[",stdout);
    size_t bay_issues=json_bay_issues(false);
    for (size_t i=0;i<g_preview.issue_count;++i) {
        const ReferenceIssue *e=&g_preview.issues[i];
        printf("%s{\"timber\":%u,\"clause\":",(i||bay_issues)?",":"",e->timber); js_string(e->clause);
        fputs(",\"expected\":",stdout); js_string(e->expected);
        fputs(",\"actual\":",stdout); js_string(e->actual); putchar('}');
    }
    putchar(']');
}
static void json_reference_preview_fields(void)
{
    json_reference_preview_payload(true);
}
static void json_reference_preview(void)
{
    putchar('{');json_reference_preview_fields();putchar('}');
}
static void cmd_reference_result(bool ok,uint32_t old_token,uint64_t before_revision)
{
    printf("{\"ok\":%s",ok?"true":"false");
    printf(",\"history_changed\":%s,\"revision\":%llu,\"before_revision\":%llu",
        ok&&g_definition_revision!=before_revision?"true":"false",
        (unsigned long long)g_definition_revision,(unsigned long long)before_revision);
    if (!ok) { if(g_reference_preview_blocked)json_preview_pending_fields();else{fputs(",\"error\":",stdout);js_string(scene_last_error());} }
    if (g_preview.ready && g_preview.token!=old_token) { fputs(",\"preview\":",stdout); json_reference_preview(); }
    fputs("}\n",stdout);
}
/* Inspect quantity terms, not substrings: grid 1 must never match grid 10.
 * This reports direct dependencies; the core remains the deletion authority. */
static bool reference_expression_uses_grid(const char *expression,uint32_t id)
{
    const char *cursor=expression;
    while (*cursor) {
        if (*cursor=='+' || *cursor=='-') ++cursor;
        const char *end=cursor;
        while (*end && *end!='+' && *end!='-') ++end;
        const char *quantity=cursor;
        for (const char *p=cursor;p<end;++p) if (*p=='*') quantity=p+1;
        const char *number=NULL;
        if ((size_t)(end-quantity)>=5 && !strncmp(quantity,"grid:",5)) number=quantity+5;
        else if ((size_t)(end-quantity)>=6 && !strncmp(quantity,"panel:",6)) number=quantity+6;
        else if ((size_t)(end-quantity)>=4 && !strncmp(quantity,"gap:",4)) number=quantity+4;
        if (number) {
            const char *stop=number;
            while (stop<end && *stop>='0' && *stop<='9') ++stop;
            if (stop>number && stop<end && *stop==':' && (size_t)(stop-number)<16) {
                char value[16]; uint32_t found;
                memcpy(value,number,(size_t)(stop-number)); value[stop-number]='\0';
                if (parse_u32(value,&found) && found==id) return true;
            }
        }
        cursor=end;
    }
    return false;
}
static void json_grid_dependencies(const World *w,const ReferenceGrid *g)
{
    fputs(",\"dependencies\":{\"children\":[",stdout); bool first=true;
    for (size_t i=0;i<w->wood.grid_applications.count;++i) {
        if (!w->wood.grid_applications.items[i].is_subgrid || w->wood.grid_applications.items[i].parent_id!=g->id) continue;
        printf("%s%u",first?"":",",w->wood.grid_applications.items[i].id); first=false;
    }
    fputs("],\"guides\":[",stdout); first=true;
    for (size_t i=0;i<geo_guides_count(&w->geo.guide_lines);++i) {
        if (!reference_expression_uses_grid(app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id),g->id) && !grid_guide_references(w,&geo_guides_values(&w->geo.guide_lines)[i],g->id)) continue;
        printf("%s%u",first?"":",",geo_guides_values(&w->geo.guide_lines)[i].id); first=false;
    }
    fputs("],\"timbers\":[",stdout); first=true;
    for (size_t i=0;i<w->wood.timber_count;++i) {
        if (!w->wood.timbers[i].placed || !((w->wood.anchors[i].anchor_kind==ANCHOR_AT_GRID && w->wood.anchors[i].ref_grid==g->id) ||
            (w->wood.anchors[i].anchor_kind==ANCHOR_AT_RULE && w->wood.anchors[i].ref_rule.grid_id==g->id))) continue;
        printf("%s%u",first?"":",",w->wood.timbers[i].id); first=false;
    }
    fputs("]}",stdout);
}
static void json_reference_grid(const World *w,const ReferenceGrid *g)
{
    const PlacementSurface *p=world_find_placement(w,g->placement_id);
    const SpaceBoundarySurface *b=p?world_placement_boundary(w,p):NULL;
    printf("{\"id\":%u,\"surface\":%u",g->id,g->placement_id);
    fputs(",\"bindingId\":",stdout);
    if (g->from_binding) printf("%u",g->binding_id); else fputs("null",stdout);
    printf(",\"indexSpace\":\"%s\"",(g->from_binding||g->from_fill)?"lattice":"ordinal");
    if(g->from_fill)printf(",\"fillId\":%u,\"fillSide\":%d,\"bandIndexSpace\":\"panel-row\"",g->fill_id,g->fill_side);
    if(g->from_fill){
        int axis=g->axis[0].stagger_set?0:g->axis[1].stagger_set?1:-1;
        printf(",\"evaluatedFill\":{\"side\":%d,\"staggerAxis\":",g->fill_side);
        if(axis<0)fputs("null",stdout);else printf("\"%c\"",axis?'v':'u');
        printf(",\"staggerDelta\":%lld,\"bandIndexSpace\":\"panel-row\"}",
            axis<0?0LL:(long long)g->axis[axis].stagger*(axis==1?g->fill_side:1));
    }
    fputs(",\"sourceSystem\":",stdout);
    const GridBinding *binding=g->from_binding?world_find_grid_binding(w,g->binding_id):NULL;
    if (binding) printf("%u",binding->system_id);
    else if (g->from_system) printf("%u",g->system_id); else fputs("null",stdout);
    printf(",\"origin\":[%lld,%lld]",g->from_system?(long long)g->system_origin[0]:0LL,
        g->from_system?(long long)g->system_origin[1]:0LL);
    printf(",\"kind\":\"%s\",\"parentId\":",g->is_subgrid?"subgrid":"main");
    if (g->is_subgrid) {
        printf("%u,\"latticeCell\":",g->parent_id);
        if (g->lattice_cell) {
            printf("[\"%lld\",\"%lld\"],\"cellMode\":\"lattice\",\"cell\":{\"i\":\"%lld\",\"j\":\"%lld\"}",
                (long long)g->lattice_cell_index[0],(long long)g->lattice_cell_index[1],
                (long long)g->lattice_cell_index[0],(long long)g->lattice_cell_index[1]);
        } else {
            fputs("null,\"cellMode\":\"ordinal\",\"cell\":{",stdout);
            for (int axis=0;axis<2;++axis) {
                printf("%s\"%c\":[",axis?",":"",axis?'v':'u');
                for (int side=0;side<2;++side) {
                    char ref[32]; grid_cell_ref_format(g->cell_ref[axis][side],ref,sizeof ref);
                    if (side) putchar(','); js_string(ref);
                }
                putchar(']');
            }
            putchar('}');
        }
        printf(",\"divisions\":{\"u\":%u,\"v\":%u}",g->divisions[0],g->divisions[1]);
    } else fputs("null,\"cell\":null,\"divisions\":null",stdout);
    SurfaceRegion2 bounds;
    bool has_bounds=p && (g->is_subgrid?
        grid_cell_bounds(w->wood.grid_applications.items,w->wood.grid_applications.count,g,p,b,&bounds,NULL,0):
        placement_local_bounds(p,b,&bounds));
    fputs(",\"bounds\":",stdout);
    if (has_bounds) printf("{\"u\":[%lld,%lld],\"v\":[%lld,%lld]}",
        (long long)bounds.min_u,(long long)bounds.max_u,(long long)bounds.min_v,(long long)bounds.max_v);
    else fputs("null",stdout);
    if (!g->is_subgrid && g->main_along==1) fputs(",\"mainAlong\":\"u\"",stdout);
    else if (!g->is_subgrid && g->main_along==2) fputs(",\"mainAlong\":\"v\"",stdout);
    else fputs(",\"mainAlong\":null",stdout);
    GridQueryAxis *sampled=NULL; bool query_ok=false;
    if (g->from_binding || g->from_fill) {
        Coord rect[4]={0}; char error[256]="";
        sampled=calloc(2,sizeof *sampled);
        if (has_bounds) {
            rect[0]=bounds.min_u; rect[1]=bounds.min_v; rect[2]=bounds.max_u; rect[3]=bounds.max_v;
            if (sampled) query_ok=grid_query(w,"grid",g->id,rect,GRID_MAX_LINES,true,sampled,error,sizeof error);
        }
        fputs(",\"geometryMode\":\"sample\",\"geometryExact\":false,\"query\":",stdout);
        if (query_ok) json_grid_query_result(sampled,rect,true);
        else json_grid_query_error(error[0]?error:"無法產生主格預覽");
    } else fputs(",\"geometryMode\":\"exact\",\"geometryExact\":true",stdout);
    for (int axis=0;axis<2;++axis) {
        const GridAxisDef *d=&g->axis[axis];
        Coord values[GRID_MAX_LINES]; size_t count=0;
        if (g->from_binding || g->from_fill) {
            if (query_ok) { count=sampled[axis].count; for (size_t k=0;k<count;++k) values[k]=sampled[axis].lines[k].coordinate; }
        } else if (p) grid_axis_lines_in(w->wood.grid_applications.items,w->wood.grid_applications.count,g,p,b,axis,values,&count,NULL,0);
        printf(",\"%c\":[",axis?'v':'u');
        for (size_t k=0;k<count;++k) printf("%s%lld",k?",":"",(long long)values[k]);
        printf("],\"%cDefinition\":",axis?'v':'u');
        if(g->from_fill)printf("{\"mode\":\"from-fill\",\"fillId\":%u,\"axis\":\"%c\"}",g->fill_id,axis?'v':'u');
        else json_grid_axis_definition(d,g->is_subgrid,g->divisions[axis]);
    }
    if (g->from_binding || g->from_fill) {
        fputs(",\"indices\":{",stdout);
        for (int axis=0;axis<2;++axis) {
            printf("%s\"%c\":[",axis?",":"",axis?'v':'u');
            if (query_ok) for (size_t k=0;k<sampled[axis].count;++k)
                printf("%s\"%lld\"",k?",":"",(long long)sampled[axis].lines[k].index);
            putchar(']');
        }
        fputs("},\"lattice\":{",stdout);
        for (int axis=0;axis<2;++axis) {
            printf("%s\"%c\":{\"defined\":%s,\"pitch\":%lld,\"baseIndex\":\"%lld\",\"baseCoordinate\":%lld}",
                axis?",":"",axis?'v':'u',g->lattice_step[axis]>0?"true":"false",
                (long long)g->lattice_step[axis]*(g->from_fill&&axis==1?g->fill_side:1),(long long)g->lattice_index[axis],(long long)g->lattice_base[axis]*(g->from_fill&&axis==1?g->fill_side:1));
        }
        putchar('}');
    }
    fputs(",\"lines\":[",stdout);
    bool first=true;
    for (int axis=0;axis<2;++axis) {
        Coord values[GRID_MAX_LINES]; size_t count=0;
        if (g->from_binding || g->from_fill) {
            if (query_ok) { count=sampled[axis].count; for (size_t k=0;k<count;++k) values[k]=sampled[axis].lines[k].coordinate; }
        } else if (p) grid_axis_lines_in(w->wood.grid_applications.items,w->wood.grid_applications.count,g,p,b,axis,values,&count,NULL,0);
        for (size_t k=0;k<count;++k) {
            if (!first) putchar(',');
            first=false;
            printf("{\"axis\":\"%c\",\"index\":",axis?'v':'u');
            if (g->from_binding || g->from_fill) printf("\"%lld\"",(long long)sampled[axis].lines[k].index);
            else printf("%zu",k);
            printf(",\"coordinate\":%lld,\"role\":",(long long)values[k]);
            int role=g->is_subgrid?3:g->main_along==0?0:((g->main_along==1&&axis==1)||(g->main_along==2&&axis==0)?2:3);
            if (role==2) fputs("\"primary\",\"priority\":2",stdout);
            else if (role==3) fputs("\"secondary\",\"priority\":3",stdout);
            else fputs("null,\"priority\":null",stdout);
            fputs(",\"segments\":[",stdout);
            SurfaceSegment2 finite_segments[GUIDE_MAX_SEGMENTS];
            const SurfaceSegment2 *segments=finite_segments; size_t n;
            if (g->from_binding || g->from_fill) { segments=sampled[axis].lines[k].segments; n=sampled[axis].lines[k].segment_count; }
            else n=grid_line_segments(w->wood.grid_applications.items,w->wood.grid_applications.count,g,p,b,axis,k,finite_segments,GUIDE_MAX_SEGMENTS);
            for (size_t j=0;j<n;++j) {
                printf("%s[[%lld,%lld],[%lld,%lld]",j?",":"",
                    (long long)segments[j].start.u,(long long)segments[j].start.v,
                    (long long)segments[j].end.u,(long long)segments[j].end.v);
                if ((g->from_binding || g->from_fill) && sampled[axis].lines[k].segment_has_band[j])
                    printf(",\"%lld\"",(long long)sampled[axis].lines[k].segment_band[j]);
                fputs("]",stdout);
            }
            fputs("]}",stdout);
        }
    }
    putchar(']');
    free(sampled);
    json_grid_dependencies(w,g);
    putchar('}');
}
/* Read-only draft: run the canonical grid parser and expander on a World copy. */
static void cmd_grid_preview(const char *command)
{
    if (!command || strlen(command)>=SCENE_MAX_LINE || !utf8_is_valid(command)) {
        fputs("{\"ok\":false,\"error\":\"網格指令過長或編碼無效\"}\n",stdout); return;
    }
    char line[SCENE_MAX_LINE]; snprintf(line,sizeof line,"%s",command);
    char *tokens[SCENE_MAX_TOKENS];
    int count=split_tokens(line,tokens,SCENE_MAX_TOKENS);
    bool subgrid=count>0 && !strcmp(tokens[0],"subgrid");
    if (count<5 || (strcmp(tokens[0],"grid")!=0 && !subgrid)) {
        fputs("{\"ok\":false,\"error\":\"預覽需要 grid 或 subgrid 指令\"}\n",stdout); return;
    }
    World *draft=(World *)malloc(sizeof *draft);
    if (!draft) { fputs("{\"ok\":false,\"error\":\"預覽記憶體不足\"}\n",stdout); return; }
    *draft=g_world;
    g_scene_last_error[0]='\0';
    bool ok=subgrid?apply_subgrid_line_with_snapshot("preview",0,tokens,count,draft):apply_grid_line("preview",0,tokens,count,draft);
    uint32_t id=0;
    if (ok && !parse_u32(tokens[1],&id)) ok=false;
    ReferenceGrid *grid=ok?world_find_grid_mut(draft,id):NULL;
    if (!grid) {
        fputs("{\"ok\":false,\"error\":",stdout); js_string(scene_last_error()); fputs("}\n",stdout);
    } else {
        fputs("{\"ok\":true,\"grid\":",stdout); json_reference_grid(draft,grid); fputs("}\n",stdout);
    }
    free(draft);
}
static void reference_face_text(char *out,size_t size,const ReferenceFace *r)
{
    if(r->kind==2){size_t n=strlen(r->key);if(n*2+9>size){out[0]=0;return;}memcpy(out,"key-hex:",8);for(size_t i=0;i<n;++i)snprintf(out+8+i*2,size-8-i*2,"%02x",(unsigned char)r->key[i]);}
    else if (r->kind==1) snprintf(out,size,"t%u",r->timber);
    else if (r->hole>=0) snprintf(out,size,"h%de%d",r->hole,r->edge);
    else snprintf(out,size,"e%d",r->edge);
}
/* Return stored I13 references; derived uv is never used to reconstruct an anchor. */
static void reference_timber_placement_text(const TimberAnchor *a,char *anchor,size_t anchor_size,char *selector,size_t selector_size)
{
    char face[1040];selector[0]=0;
    if (a->anchor_kind==ANCHOR_AT_LINE) snprintf(anchor,anchor_size,"at-line guide %u",a->ref_guide);
    else if (a->anchor_kind==ANCHOR_AT_GRID) {
        if (a->ref_grid_has_band)
            snprintf(anchor,anchor_size,"at-line grid %u %c %lld band %lld",a->ref_grid,a->ref_grid_axis==0?'u':'v',(long long)a->ref_grid_index,(long long)a->ref_grid_band);
        else
            snprintf(anchor,anchor_size,"at-line grid %u %c %lld",a->ref_grid,a->ref_grid_axis==0?'u':'v',(long long)a->ref_grid_index);
    }
    else if(a->anchor_kind==ANCHOR_AT_RULE){
        const GridRuleLineRef *r=&a->ref_rule;
        snprintf(anchor,anchor_size,"at-line rule %u %u %u %lld %lld %c %u",r->grid_id,r->system_id,r->rule_key,
            (long long)r->cell[0],(long long)r->cell[1],r->axis?'v':'u',r->inner_index);
    }
    else {
        ReferenceFace ref={a->ref_derived_key[0]?2:a->ref_is_timber?1:0,a->ref_hole,a->ref_edge,a->ref_timber,{0}};
        snprintf(ref.key,sizeof ref.key,"%s",a->ref_derived_key);
        reference_face_text(face,sizeof face,&ref); snprintf(anchor,anchor_size,"at-face %s",face);
    }
    if (a->has_through) snprintf(selector,selector_size,"through %lld",(long long)a->through);
    else if (a->has_between) {
        char other[1040]; reference_face_text(face,sizeof face,&a->between[0]);
        reference_face_text(other,sizeof other,&a->between[1]);
        snprintf(selector,selector_size,"between %s %s",face,other);
    }
}
static void json_reference_timber_definition(const Timber *t,const TimberAnchor *a)
{
    char anchor[1100],selector[2200];reference_timber_placement_text(a,anchor,sizeof anchor,selector,sizeof selector);
    fputs("{\"anchor\":",stdout); js_string(anchor);
    fputs(",\"selector\":",stdout); js_string(selector);
    printf(",\"priority\":%lld}",(long long)t->cut_priority);
}
#include "timber_support_projection.inc"
/* Both readers serialize one authoritative World and its already checked hash.
 * No newline here: saved-source indexing embeds this same read-only payload. */
/* U1: these are observation scopes, not new owners. D41 names a boundary,
 * not a particular placement of it. Keep each timber's actual D4 host and
 * include only hosts whose typed fill -> finish -> boundary chain matches.
 * No names, proximity, cached rects, or canvas positions establish a link. */
static bool reference_schedule_chains_valid(const World *w)
{
    for(size_t i=0;i<world_placement_count(w);++i){
        const PlacementSurface *host=world_placement_at(w,i);
        if(!host->derived_fill_id){
            if(host->boundary_id&&!world_find_boundary(w,host->boundary_id))return false;
            continue;
        }
        const PanelFill *fill=pf_find(w,host->derived_fill_id);
        const FinishSurface *finish=fill?fs_find(w,fill->finish_id):NULL;
        if(!finish||!world_find_boundary(w,finish->boundary_id))return false;
    }
    return true;
}
static bool reference_schedule_next_host(const World *w,bool has_after,uint32_t after,PlacementSurface *out)
{
    bool found=false;
    for(size_t i=0;i<world_placement_count(w);++i){
        const PlacementSurface *p=world_placement_at(w,i);
        /* world_placement_at is an H value adapter with temporary storage. */
        if((!has_after||p->id>after)&&(!found||p->id<out->id)){*out=*p;found=true;}
    }
    return found;
}
static void json_reference_schedule_scopes(const World *w)
{
    fputs("{\"schema\":\"native-timber-scopes/1\",\"ok\":",stdout);
    if(!reference_schedule_chains_valid(w)){
        fputs("false,\"code\":\"SOURCE_CHAIN_INVALID\",\"scopes\":[]}",stdout);return;
    }
    fputs("true,\"scopes\":[",stdout);bool first=true;
    PlacementSurface source={0};
    while(reference_schedule_next_host(w,!first,source.id,&source)){
        printf("%s{\"surface\":%u,\"boundaryId\":",first?"":",",source.id);first=false;
        if(source.derived_fill_id||!source.boundary_id)fputs("null",stdout);
        else printf("%u",source.boundary_id);
        printf(",\"hosts\":[{\"surface\":%u}",source.id);
        if(!source.derived_fill_id&&source.boundary_id){
            PlacementSurface host={0};bool has_host=false;
            while(reference_schedule_next_host(w,has_host,host.id,&host)){
                has_host=true;
                if(!host.derived_fill_id)continue;
                const PanelFill *fill=pf_find(w,host.derived_fill_id);
                const FinishSurface *finish=fs_find(w,fill->finish_id);
                if(finish->boundary_id!=source.boundary_id)continue;
                printf(",{\"surface\":%u,\"fillId\":%u,\"finishId\":%u}",host.id,fill->id,finish->id);
            }
        }
        fputs("]}",stdout);
    }
    fputs("]}",stdout);
}
static void json_references_world(const World *w,const char *fingerprint)
{
    printf("{\"ok\":true,\"sourceFingerprint\":\"%s\",\"guides\":[",fingerprint);
    for (size_t i=0;i<geo_guides_count(&w->geo.guide_lines);++i) {
        if (i) putchar(','); json_reference_guide(w,i);
    }
    fputs("],\"grids\":[",stdout);
    for (size_t i=0;i<w->wood.grid_applications.count;++i) {
        const ReferenceGrid *g=&w->wood.grid_applications.items[i];
        if (i) putchar(',');
        json_reference_grid(w,g);
    }
    fputs("],\"timbers\":[",stdout); bool first=true;
    for (size_t i=0;i<w->wood.timber_count;++i) {
        if (!w->wood.timbers[i].placed) continue;
        printf("%s{\"id\":%u,\"role\":",first?"":",",w->wood.timbers[i].id); first=false;
        js_string(timber_role_name(w->wood.timbers[i].role)); fputs(",\"geometry\":",stdout);
        json_reference_geometry(w,(int)i);
        fputs(",\"definition\":",stdout); json_reference_timber_definition(&w->wood.timbers[i],&w->wood.anchors[i]); putchar('}');
    }
    fputs("],\"timberSupports\":",stdout);
    json_timber_supports(w,fingerprint);
    fputs(",\"specs\":[",stdout);
    for (size_t i=0;i<geo_named_values_count(&w->geo.named_values);++i) {
        printf("%s{\"name\":",i?",":""); js_string(geo_named_values_at(&w->geo.named_values,i)->name);
        printf(",\"value\":%lld}",(long long)geo_named_values_at(&w->geo.named_values,i)->value);
    }
    fputs("],\"datums\":[",stdout);
    for (size_t i=0;i<geo_datums_count(&w->geo.datum_planes);++i) {
        const GeoDatum *d=geo_datums_at(&w->geo.datum_planes,i);
        printf("%s{\"id\":%u,\"axis\":\"%c\",\"position\":%lld,\"expression\":",i?",":"",d->id,"XYZ"[d->axis],(long long)d->position);
        js_string(app_datum_expression(w,d->id)); fputs(",\"guides\":[",stdout); bool first=true;
        for (size_t j=0;j<geo_guides_count(&w->geo.guide_lines);++j) if (geo_guides_values(&w->geo.guide_lines)[j].source==GUIDE_DATUM && geo_guides_values(&w->geo.guide_lines)[j].datum_id==d->id) {
            printf("%s%u",first?"":",",geo_guides_values(&w->geo.guide_lines)[j].id); first=false;
        }
        fputs("]}",stdout);
    }
    fputs("],\"engineeringSources\":",stdout);json_engineering_sources(w);
    /* Reuse the authoritative typed read: owned timbers inherit binding
       sources and must not be described as independent literal dimensions. */
    fputs(",\"assembly\":",stdout);json_assembly_state(w,false);
    fputs(",\"scheduleScopes\":",stdout);json_reference_schedule_scopes(w);putchar('}');
}
static void cmd_references(void)
{
    char fingerprint[65];
    if (!eng_definition_hash(&g_world,fingerprint)) {
        fputs("{\"ok\":false,\"error\":\"無法核對來源定義\"}\n",stdout);
        return;
    }
    json_references_world(&g_world,fingerprint);putchar('\n');
}
static void cmd_snap_reference(const char *args)
{
    unsigned pid,exclude; char dir; long long at,radius; char tail;
    if (sscanf(args,"%u %c %u %lld %lld %c",&pid,&dir,&exclude,&at,&radius,&tail)!=5 ||
        (dir!='u' && dir!='v') || !coord_in_range(at) || radius<0 || radius>COORD_LIMIT) {
        fputs("{\"ok\":false,\"error\":\"snap surface u|v excludeGuide at radius\"}\n",stdout); return;
    }
    char expr[REF_EXPR_MAX];
    if (!reference_snap(&g_world,pid,dir=='u'?GUIDE_ALONG_U:GUIDE_ALONG_V,exclude,at,radius,expr)) {
        fputs("{\"ok\":false,\"error\":\"R5: 附近沒有合法引用，請先宣告具名規格或選擇既有邊／線\"}\n",stdout); return;
    }
    fputs("{\"ok\":true,\"expression\":",stdout); js_string(expr); fputs("}\n",stdout);
}
