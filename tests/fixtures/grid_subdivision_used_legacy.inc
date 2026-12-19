static bool grid_subdivision_used(const World *w)
{
    for(size_t i=0;i<geo_grid_systems_count(&w->geo.grid_store);++i)if((*geo_grid_systems_at(&w->geo.grid_store,i)).rule_count || (*geo_grid_systems_at(&w->geo.grid_store,i)).next_rule_key!=1)return true;
    for(size_t i=0;i<geo_guides_count(&w->geo.guide_lines);++i)if(strstr(app_guide_expression(w,geo_guides_values(&w->geo.guide_lines)[i].id),"gridrule:"))return true;
    for(size_t i=0;i<w->wood.timber_count;++i)if(w->wood.timbers[i].placed && w->wood.anchors[i].anchor_kind==ANCHOR_AT_RULE)return true;
    return false;
}
