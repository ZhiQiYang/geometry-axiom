/* D19/I25: declaration is a complete, atomic child definition. */
static bool grid_cell_ref_parse(const char *s,int *out)
{
    if (!strcmp(s,"min")) { *out=GRID_CELL_MIN; return true; }
    if (!strcmp(s,"max")) { *out=GRID_CELL_MAX; return true; }
    uint32_t n;
    if (strncmp(s,"line:",5) || !parse_u32(s+5,&n) || n>=GRID_MAX_LINES) return false;
    *out=(int)n; return true;
}

static bool subgrid_divisions_parse(const char *token,uint32_t *value,uint32_t id,uint32_t parent,int axis,char *detail,size_t cap)
{
    if(parse_u32(token,value)) return true;
    snprintf(detail,cap,"D19/I25: subgrid %u parent %u divisions %c=%.80s must be a uint32 integer (I25 range 1..65)",id,parent,axis?'v':'u',token);
    return false;
}

static bool apply_subgrid_line(const char *path,int line_no,char **t,int count,World *world,WorldSnapshot *snapshot)
{
    ReferenceGrid candidate={0}; uint32_t du,dv; char detail[256]="";
    bool header=count>=5 && parse_u32(t[1],&candidate.id) && !strcmp(t[2],"parent") &&
        parse_u32(t[3],&candidate.parent_id);
    bool lattice=header && !strcmp(t[4],"lattice-cell");
    bool valid=header && (lattice ?
        (count==12 && parse_i64(t[5],&candidate.lattice_cell_index[0]) &&
            parse_i64(t[6],&candidate.lattice_cell_index[1]) && !strcmp(t[7],"divisions") &&
            !strcmp(t[8],"u") && subgrid_divisions_parse(t[9],&du,candidate.id,candidate.parent_id,0,detail,sizeof detail) && !strcmp(t[10],"v") && subgrid_divisions_parse(t[11],&dv,candidate.id,candidate.parent_id,1,detail,sizeof detail)) :
        (count==16 && !strcmp(t[4],"cell") && !strcmp(t[5],"u") &&
            grid_cell_ref_parse(t[6],&candidate.cell_ref[0][0]) && grid_cell_ref_parse(t[7],&candidate.cell_ref[0][1]) &&
            !strcmp(t[8],"v") && grid_cell_ref_parse(t[9],&candidate.cell_ref[1][0]) &&
            grid_cell_ref_parse(t[10],&candidate.cell_ref[1][1]) && !strcmp(t[11],"divisions") &&
            !strcmp(t[12],"u") && subgrid_divisions_parse(t[13],&du,candidate.id,candidate.parent_id,0,detail,sizeof detail) && !strcmp(t[14],"v") && subgrid_divisions_parse(t[15],&dv,candidate.id,candidate.parent_id,1,detail,sizeof detail)));
    if (!valid) {
        scene_error(path,line_no,detail[0]?detail:"D19/I25: subgrid id parent id cell u lo hi v lo hi divisions u NU v NV; lattice parent uses lattice-cell I J divisions u NU v NV");
        return false;
    }
    ReferenceGrid *existing=world_find_grid_mut(world,candidate.id);
    WoodGridContext context=app_grid_context(world);char prepare_error[256]="";
    if(!wood_grid_prepare_child(&context,&candidate,lattice,du,dv,prepare_error,sizeof prepare_error)){
        scene_error(path,line_no,prepare_error);return false;
    }
    /* One scoped lease owns both the I8a trial and the rollback image. Capture
     * copies the trial; restore its one changed slot before reusing the image
     * as the exact before bytes, including an unused new-child slot. */
    World *backup=world_snapshot_take(snapshot,world);
    if(!backup){scene_error(path,line_no,"I32: subgrid trial allocation failed");return false;}
    size_t index=existing?(size_t)(existing-world->wood.grid_applications.items):world->wood.grid_applications.count;
    if(index<WORLD_MAX_GRIDS){
        backup->wood.grid_applications.items[index]=candidate;
        if(!existing)++backup->wood.grid_applications.count;
    }
    reference_capture_trial(backup);
    if(index<WORLD_MAX_GRIDS)
        memcpy(&backup->wood.grid_applications.items[index],&world->wood.grid_applications.items[index],sizeof candidate);
    backup->wood.grid_applications.count=world->wood.grid_applications.count;
    char err[256]="";
    if(!wood_grid_child_check(&context,&candidate,err,sizeof err)){scene_error(path,line_no,err);return false;}
    if(existing)*existing=candidate;
    else world->wood.grid_applications.items[world->wood.grid_applications.count++]=candidate;
    /* The full revalidator may open its own H candidate. Keep its released
     * raw block in the existing bounded pool; construction still copies both
     * Worlds in full. Restore the caller's pool policy before any exit. */
    bool candidate_pool_enabled=g_app_world_candidate_pool_enabled;
    g_app_world_candidate_pool_enabled=true;
    bool revalidated=world_revalidate(world);
    g_app_world_candidate_pool_enabled=candidate_pool_enabled;
    if(!revalidated){
        *world=*backup;
        scene_error(path,line_no,g_revalidate_error[0]?g_revalidate_error:
            (existing?"I25：子格變更導致引用失效，已回滾":"I25：新子格不合法，已回滾"));
        return false;
    }
    return true;
}
WORLD_SNAPSHOT_HANDLER(apply_subgrid_line);

static bool grid_guide_references(const World *world,const GuideLine *guide,uint32_t id)
{
    char rule_key[48];snprintf(rule_key,sizeof rule_key,"gridrule:%u:",id);
    if(strstr(app_guide_expression(world,guide->id),rule_key))return true;
    char key[40]; snprintf(key,sizeof key,"grid:%u:",id);
    const char *at=app_guide_expression(world,guide->id);
    while ((at=strstr(at,key))!=NULL) {
        if (at==app_guide_expression(world,guide->id) || at[-1]=='+' || at[-1]=='-' || at[-1]=='*') return true;
        ++at;
    }
    return false;
}
