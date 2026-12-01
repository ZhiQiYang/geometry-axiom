static void json_parameter_canvas_target(const World *w,uint32_t placement_id,bool *first)
{
    const PlacementSurface *p=world_find_placement(w,placement_id);if(!p)return;
    printf("%s{\"kind\":\"%s\",\"id\":%u}",*first?"":",",p->boundary_id?"boundary":"placement",p->boundary_id?p->boundary_id:p->id);*first=false;
}
static void json_parameter_ast_refs(const GeoJson *j,int t,ParameterRef refs[PARAM_NODE_MAX],size_t *count,int depth)
{
    if(depth>32)return;
    char op[16];if(!geo_json_string(j,geo_json_member(j,t,"op"),op,sizeof op))return;
    if(!strcmp(op,"ref")){int64_t id,field;
        if(!geo_json_integer(j,geo_json_member(j,t,"parameterId"),&id)||!geo_json_integer(j,geo_json_member(j,t,"fieldId"),&field))return;
        for(size_t i=0;i<*count;++i)if(refs[i].parameter_id==(uint32_t)id&&refs[i].field_id==(uint32_t)field)return;
        if(*count<PARAM_NODE_MAX)refs[(*count)++]=(ParameterRef){true,(uint32_t)id,(uint32_t)field};return;
    }
    int left=geo_json_member(j,t,"left"),right=geo_json_member(j,t,"right");
    if(left>=0)json_parameter_ast_refs(j,left,refs,count,depth+1);
    if(right>=0)json_parameter_ast_refs(j,right,refs,count,depth+1);
}
static void json_parameter_uses(const World *w)
{
    bool first=true;fputc('[',stdout);
    /* Preserve the existing one relation per consuming parameter field/card.
     * Repeated AST references are paths of that relation, not extra uses. */
    const ParameterField *fields=geo_parameters_fields(&w->geo.parameters);
    for(size_t i=0;i<geo_parameters_field_count(&w->geo.parameters);++i){const ParameterField *f=&fields[i];GeoJson j;
        if(!geo_json_parse_n(&j,f->expression,strlen(f->expression))){geo_json_free(&j);continue;}
        ParameterRef refs[PARAM_NODE_MAX];size_t ref_count=0;json_parameter_ast_refs(&j,0,refs,&ref_count,0);
        if(!ref_count){geo_json_free(&j);continue;}
        for(size_t p=0;p<geo_parameters_card_count(&w->geo.parameters);++p){const ParameterSet *source=&geo_parameters_cards(&w->geo.parameters)[p];bool hit=false;
            for(size_t k=0;k<ref_count;++k)if(refs[k].parameter_id==source->id){hit=true;break;}
            if(!hit)continue;
            printf("%s{\"parameterId\":%u,\"kind\":\"parameter\",\"id\":%u,\"ownerFieldId\":%u,\"slot\":\"expression\",\"label\":",first?"":",",source->id,f->parameter_id,f->id);first=false;
            /* Typed identity only: owner/field display names are composed by the
             * UI, so renaming a card never changes this read-model row. */
            char label[64];snprintf(label,sizeof label,"參數 %u · 欄位 %u",f->parameter_id,f->id);js_string(label);
            fputs(",\"paths\":[",stdout);bool path_first=true;
            for(size_t k=0;k<ref_count;++k)if(refs[k].parameter_id==source->id){
                printf("%s{\"fieldId\":%u}",path_first?"":",",refs[k].field_id);path_first=false;}
            printf("],\"navigationTarget\":{\"kind\":\"parameter\",\"id\":%u},\"canvasTargets\":[{\"kind\":\"parameter\",\"id\":%u}]}",f->parameter_id,f->parameter_id);
        }
        geo_json_free(&j);
    }
    for(size_t i=0;i<w->wood.engineering.binding_count;++i){const EngBinding *b=&w->wood.engineering.bindings[i];
        for(int override=0;override<2;++override){const EngDimensionSource *s=override?&b->override_value:&b->source;if((override&&!b->has_override)||s->kind!=ENG_PARAMETER)continue;
            printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"%s\",\"id\":%u,\"label\":",first?"":",",s->parameter.parameter_id,s->parameter.field_id,b->target.kind?"timber":"grid",b->target.id);first=false;
            char label[120];snprintf(label,sizeof label,"%s %u · %s%s",b->target.kind?"角材":"網格",b->target.id,b->target.kind?(b->target.field?"B":"A"):(b->target.field?"gap":"panel"),override?" 覆寫":"");js_string(label);
            printf(",\"slot\":\"%s\",\"axis\":\"%c\",\"override\":%s,\"navigationTarget\":{\"kind\":\"%s\",\"id\":%u}",b->target.kind?(b->target.field?"B":"A"):(b->target.field?"gap":"panel"),b->target.axis?'v':'u',override?"true":"false",b->target.kind?"timber":"grid",b->target.id);
            fputs(",\"canvasTargets\":[",stdout);bool target_first=true;
            if(b->target.kind){for(size_t k=0;k<w->wood.timber_count;++k)if(w->wood.timbers[k].id==b->target.id)json_parameter_canvas_target(w,w->wood.anchors[k].placement_id,&target_first);}
            else for(size_t k=0;k<w->wood.grid_applications.count;++k)if(w->wood.grid_applications.items[k].id==b->target.id)json_parameter_canvas_target(w,w->wood.grid_applications.items[k].placement_id,&target_first);
            fputs("]}",stdout);
        }
    }
    for(size_t i=0;i<w->wood.assembly.binding_count;++i){const AsmBinding *b=&w->wood.assembly.bindings[i];GeoJson j;
        if(app_json_parse(&j,b->content)){int slots=geo_json_member(&j,0,"slots");
            for(int k=0;k<geo_json_size(&j,slots);++k){int slot=geo_json_at(&j,slots,k);uint32_t sid=0;eng_u32(&j,geo_json_member(&j,slot,"slotId"),&sid,true);
                for(int axis=0;axis<2;++axis){EngDimensionSource src;int t=geo_json_member(&j,slot,axis?"B":"A");
                    if(geo_json_is_null(&j,t)||!eng_source_parse(&j,t,&src,false)||src.kind!=ENG_PARAMETER)continue;
                    printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"assembly-binding\",\"id\":%u,\"label\":",first?"":",",src.parameter.parameter_id,src.parameter.field_id,b->id);first=false;
                    char label[160];snprintf(label,sizeof label,"組構配置 %u · 槽位 %u.%c",b->id,sid,axis?'B':'A');js_string(label);
                    printf(",\"slotId\":%u,\"slot\":\"%c\",\"navigationTarget\":{\"kind\":\"assembly-binding\",\"id\":%u}",sid,axis?'B':'A',b->id);
                    printf(",\"canvasTargets\":[{\"kind\":\"assembly-binding\",\"id\":%u}]}",b->id);
                }
            }
        }geo_json_free(&j);
    }
    for(int kind=0;kind<2;++kind){size_t n=kind?geo_datums_count(&w->geo.datum_planes):geo_guides_count(&w->geo.guide_lines);
        for(size_t i=0;i<n;++i){const char *expr=kind?app_datum_expression(w,geo_datums_at(&w->geo.datum_planes,i)->id):app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id);uint32_t id=kind?geo_datums_at(&w->geo.datum_planes,i)->id:geo_guides_values(&w->geo.guide_lines)[i].id;
            for(size_t fi=0;fi<geo_parameters_field_count(&w->geo.parameters);++fi){const ParameterField *f=&fields[fi];
                if(!parameter_text_uses(expr,f->parameter_id,f->id))continue;ParameterRef r={true,f->parameter_id,f->id};
                printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"%s\",\"id\":%u,\"label\":",first?"":",",r.parameter_id,r.field_id,kind?"datum":"guide",id);first=false;char label[100];snprintf(label,sizeof label,"%s %u",kind?"基準面":"參考線",id);js_string(label);
                printf(",\"slot\":\"expression\",\"navigationTarget\":{\"kind\":\"%s\",\"id\":%u}",kind?"datum":"guide",id);
                fputs(",\"canvasTargets\":[",stdout);bool target_first=true;
                if(!kind)json_parameter_canvas_target(w,geo_guides_values(&w->geo.guide_lines)[i].placement_id,&target_first);
                else for(size_t k=0;k<geo_guides_count(&w->geo.guide_lines);++k)if(geo_guides_values(&w->geo.guide_lines)[k].source==GUIDE_DATUM&&geo_guides_values(&w->geo.guide_lines)[k].datum_id==id)json_parameter_canvas_target(w,geo_guides_values(&w->geo.guide_lines)[k].placement_id,&target_first);
                fputs("]}",stdout);
            }
        }
    }
    for(size_t i=0;i<geo_grid_systems_count(&w->geo.grid_store);++i){const GridSystem *s=geo_grid_systems_at(&w->geo.grid_store,i);const GridCardReference *r=&s->card_reference;if(!r->set)continue;
        printf("%s{\"parameterId\":%u,\"kind\":\"grid-card-reference\",\"id\":%u,\"paths\":[",first?"":",",r->parameter_id,s->id);first=false;
        for(int a=0;a<2;++a)printf("%s{\"fieldId\":%u,\"axis\":\"%c\",\"slot\":\"%s\"}",a?",":"",r->fields[a],a?'v':'u',s->axis[a].source==GRID_SRC_REPEAT?"step":"panel");
        printf("],\"label\":");char label[120];snprintf(label,sizeof label,"網格 %u · 整卡來源",s->id);js_string(label);
        printf(",\"navigationTarget\":{\"kind\":\"grid-system\",\"id\":%u},\"canvasTargets\":[{\"kind\":\"grid-system\",\"id\":%u}]}",s->id,s->id);
    }
    static const char *const axis_fields[6]={"phase","step","panel","gap","anchor","stagger"};
    for(size_t i=0;i<geo_grid_systems_count(&w->geo.grid_store);++i){const GridSystem *s=geo_grid_systems_at(&w->geo.grid_store,i);
        for(int axis=0;axis<2;++axis)for(int k=0;k<6;++k){const ParameterRef *r=&s->axis[axis].parameters[k];if(!r->set)continue;
            printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"grid-system\",\"id\":%u,\"axis\":\"%c\",\"slot\":\"%s\",\"label\":",first?"":",",r->parameter_id,r->field_id,s->id,axis?'v':'u',axis_fields[k]);first=false;
            /* Typed identity only (see the parameter-expression row above). */
            char label[64];snprintf(label,sizeof label,"網格系統 %u · %c %s",s->id,axis?'v':'u',axis_fields[k]);js_string(label);
            printf(",\"navigationTarget\":{\"kind\":\"grid-system\",\"id\":%u},\"canvasTargets\":[{\"kind\":\"grid-system\",\"id\":%u}]}",s->id,s->id);
        }
    }
    /* D44/R33: count actual definition slots, never copies in a from-fill grid. */
    for(size_t i=0;i<w->wood.finish_surfaces.fill_count;++i){const PanelFill *fill=&w->wood.finish_surfaces.fills[i];
        const ParameterRef *refs[3]={&fill->gap_ref,&fill->stagger_ref,&fill->threshold};
        static const char *const slots[3]={"gap","stagger","threshold"};
        static const char *const labels[3]={"縫寬","錯縫","承接門檻 X"};
        const FinishSurface *finish=fs_find(w,fill->finish_id);
        for(int k=0;k<3;++k){const ParameterRef *r=refs[k];if(!r->set)continue;
            printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"panel-fill\",\"id\":%u,\"slot\":\"%s\",\"label\":",
                   first?"":",",r->parameter_id,r->field_id,fill->id,slots[k]);first=false;
            char label[128];snprintf(label,sizeof label,"鋪排 %u · %s",fill->id,labels[k]);js_string(label);
            fputs(",\"navigationTarget\":",stdout);
            if(finish)printf("{\"kind\":\"boundary\",\"id\":%u}",finish->boundary_id);else fputs("null",stdout);
            fputs(",\"canvasTargets\":[",stdout);bool target_first=true;
            if(finish){printf("{\"kind\":\"boundary\",\"id\":%u}",finish->boundary_id);target_first=false;}
            for(size_t h=0;h<w->wood.finish_surfaces.host_count;++h){const DerivedPlacement *host=&w->wood.finish_surfaces.hosts[h];
                if(host->fill_id==fill->id)json_parameter_canvas_target(w,host->id,&target_first);}
            fputs("]}",stdout);
        }
    }
    for(size_t i=0;i<w->wood.finish_surfaces.host_count;++i){const DerivedPlacement *host=&w->wood.finish_surfaces.hosts[i];
        if(host->h.kind!=ENG_PARAMETER)continue;const ParameterRef *r=&host->h.parameter;
        printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"derived-placement\",\"id\":%u,\"slot\":\"h\",\"label\":",
               first?"":",",r->parameter_id,r->field_id,host->id);first=false;
        char label[128];snprintf(label,sizeof label,"派生宿主 %u · 角材截面高 h",host->id);js_string(label);
        printf(",\"navigationTarget\":{\"kind\":\"placement\",\"id\":%u},\"canvasTargets\":[",host->id);
        bool target_first=true;json_parameter_canvas_target(w,host->id,&target_first);fputs("]}",stdout);
    }
    for(size_t i=0;i<w->wood.section_profiles.member_count;++i){const ProfileMember *m=&w->wood.section_profiles.members[i];
        const EngDimensionSource *sources[2]={&m->a_source,&m->b_source};
        for(int k=0;k<2;++k){const EngDimensionSource *s=sources[k];if(s->kind!=ENG_PARAMETER)continue;const ParameterRef *r=&s->parameter;
            printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"section-profile-member\",\"id\":%u,\"slot\":\"%c\",\"label\":",first?"":",",r->parameter_id,r->field_id,m->id,k?'B':'A');first=false;
            char label[128];snprintf(label,sizeof label,"斷面構件 %u · %c",m->id,k?'B':'A');js_string(label);
            printf(",\"navigationTarget\":{\"kind\":\"profile-member\",\"id\":%u},\"canvasTargets\":[]}",m->id);
        }
    }
    for(size_t i=0;i<w->wood.section_profiles.run_count;++i){const ProfileRun *run=&w->wood.section_profiles.runs[i];const EngDimensionSource *s=&run->length_source;
        if(s->kind!=ENG_PARAMETER)continue;const ParameterRef *r=&s->parameter;
        printf("%s{\"parameterId\":%u,\"fieldId\":%u,\"kind\":\"section-profile-run\",\"id\":%u,\"slot\":\"length\",\"label\":",first?"":",",r->parameter_id,r->field_id,run->id);first=false;
        char label[128];snprintf(label,sizeof label,"拉伸件 %u · 長度",run->id);js_string(label);
        printf(",\"navigationTarget\":{\"kind\":\"profile-run\",\"id\":%u},\"canvasTargets\":[]}",run->id);
    }
    putchar(']');
}
