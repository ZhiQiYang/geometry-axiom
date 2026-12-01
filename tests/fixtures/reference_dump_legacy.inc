/* D9/R4: emit declarations first, then reference nodes in evaluation order. */
static void reference_dump_guide(const World *w,FILE *out,size_t i,bool *done)
{
    if (done[i]) return;
    done[i]=true;
    const char *p=app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id);
    while ((p=strstr(p,"guide:"))!=NULL) {
        char *end; unsigned long id=strtoul(p+6,&end,10);
        for (size_t j=0;j<geo_guides_count(&w->geo.guide_lines);++j) if (geo_guides_values(&w->geo.guide_lines)[j].id==id) reference_dump_guide(w,out,j,done);
        p=end>p?end:p+6;
    }
    const GuideLine *g=&geo_guides_values(&w->geo.guide_lines)[i];
    if (g->source==GUIDE_DATUM) fprintf(out,"guide %u %u datum %u\n",g->id,g->placement_id,g->datum_id);
    else fprintf(out,"guide %u %u %s %s\n",g->id,g->placement_id,g->direction==GUIDE_ALONG_U?"u":"v",app_guide_expression(w,g->id));
}
static bool reference_guide_ready(const World *w,size_t i,const bool *placed,unsigned depth)
{
    if (depth>WORLD_MAX_GUIDES) return false;
    const char *p=app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id);
    while ((p=strstr(p,"timber:"))!=NULL) {
        char *end; unsigned long id=strtoul(p+7,&end,10);
        int ti=reference_timber_index(w,(uint32_t)id);
        if (ti>=0 && end[0]==':' && end[1]!='A' && end[1]!='B' && !placed[ti]) return false;
        /* D16a/R4: a grouped member is declared inside its closed unit, so even an
         * A/B dimension reference waits until the whole group has been written. */
        if (ti>=0 && !placed[ti] && boundary_pair_index(w,(uint32_t)id)>=0) return false;
        p=end>p?end:p+7;
    }
    p=app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id);
    while ((p=strstr(p,"guide:"))!=NULL) {
        char *end; unsigned long id=strtoul(p+6,&end,10);
        for (size_t j=0;j<geo_guides_count(&w->geo.guide_lines);++j)
            if (geo_guides_values(&w->geo.guide_lines)[j].id==id && !reference_guide_ready(w,j,placed,depth+1)) return false;
        p=end>p?end:p+6;
    }
    return true;
}
static void reference_dump_place(const World *,FILE *,size_t,bool);
static void reference_dump(const World *w,FILE *out)
{
    bool gd[WORLD_MAX_GUIDES]={0},placed[WORLD_MAX_TIMBERS]={0};
    for (size_t i=0;i<geo_datums_count(&w->geo.datum_planes);++i)
        fprintf(out,"datum %u %c %s\n",geo_datums_at(&w->geo.datum_planes,i)->id,"xyz"[geo_datums_at(&w->geo.datum_planes,i)->axis],app_datum_expression(w,geo_datums_at(&w->geo.datum_planes,i)->id));
    for (size_t i=0;i<w->wood.timber_count;++i) {
        const Timber *t=&w->wood.timbers[i];
        if (boundary_pair_index(w,t->id)>=0) continue;
        if (engineering_dump_timber(w,t,out)) continue;
        assembly_owned_prefix(w,t->id,"timber",out);
        fprintf(out,"timber %u %lld %lld role %s",t->id,(long long)t->size_a,(long long)t->size_b,timber_role_name(t->role));
        if (t->role==TIMBER_ROLE_CUSTOM) fprintf(out," priority %lld",(long long)t->cut_priority);
        fputc('\n',out);
    }
    for (size_t k=0;k<=w->wood.timber_count;++k) {
        for (size_t i=0;i<geo_guides_count(&w->geo.guide_lines);++i) if (!gd[i] && reference_guide_ready(w,i,placed,0)) reference_dump_guide(w,out,i,gd);
        size_t at=w->wood.timber_count; uint64_t order=UINT64_MAX;
        for (size_t i=0;i<w->wood.timber_count;++i) if (w->wood.timbers[i].placed && !placed[i] && w->wood.anchors[i].order<order) { at=i; order=w->wood.anchors[i].order; }
        if (at==w->wood.timber_count) break;
        int pair=boundary_pair_index(w,w->wood.timbers[at].id);
        if (pair>=0) {
            /* R4: the whole group once, in its World position; records by id. */
            const WoodBoundaryPair *g=&w->wood.boundary_pairs[pair];size_t members[2];
            members[0]=(size_t)reference_timber_index(w,g->first);members[1]=(size_t)reference_timber_index(w,g->second);
            fprintf(out,"boundary-pair begin %u %u\n",g->first,g->second);
            for (int k=0;k<2;++k) {
                const Timber *m=&w->wood.timbers[members[k]];
                fprintf(out,"timber %u %lld %lld role %s\n",m->id,(long long)m->size_a,(long long)m->size_b,timber_role_name(m->role));
            }
            for (int k=0;k<2;++k) reference_dump_place(w,out,members[k],false);
            fputs("boundary-pair end\n",out);
            for (int k=0;k<2;++k) { reference_dump_place(w,out,members[k],true); placed[members[k]]=true; }
            continue;
        }
        reference_dump_place(w,out,at,false);reference_dump_place(w,out,at,true);
        placed[at]=true;
    }
}
