#include "native.h"
#include <string.h>

static SCStatus reject(SCDiagnostic *diagnostic,SCStatus status)
{ diagnostic->status=status; return status; }

const char *sc_status_code(SCStatus status)
{
    static const char *const codes[]={
        "OK","INVALID_INPUT","INVALID_SOURCE","INVALID_REGION","REGION_SCOPE",
        "INVALID_FRAME","COORDINATE_RANGE","INVALID_RULES","NO_MAIN","CAPACITY","CORE_FAILURE"
    };
    return status>=SC_OK && status<=SC_CORE_FAILURE ? codes[status] : "UNKNOWN_STATUS";
}

static bool source_valid(SCSource source,SCSourceKind kind)
{ return source.kind==kind && source.owner && source.id && source.revision; }

static bool point_equal(GeoPoint2 a,GeoPoint2 b)
{ return a.u==b.u && a.v==b.v; }

static GeoPoint2 local_point(SCMainAxis axis,GeoCoord across,GeoCoord along)
{ return axis==SC_MAIN_V ? (GeoPoint2){across,along} : (GeoPoint2){along,across}; }

static bool world_in_range(GeoPoint3 point)
{ return geo_coord_in_range(point.x) && geo_coord_in_range(point.y) && geo_coord_in_range(point.z); }

static SCStatus lines(GeoCoord low,GeoCoord high,GeoCoord first,GeoCoord pitch,
    GeoLatticeLine out[SC_MAX_LINES],size_t *count,SCDiagnostic *diagnostic)
{
    /* Validated local bounds and positive offsets keep this sum in int64.
     * Querying from the supplied first line deliberately excludes negative
     * indices. No forward sequence, phase or coordinate is recomputed here. */
    GeoCoord start=low+first;
    *count=0;
    if(start>=high)return SC_OK;
    GeoLattice lattice={start,pitch,0};
    GeoLatticeWindow window={0};
    window.lines=out; window.capacity=SC_MAX_LINES;
    diagnostic->grid_status=geo_lattice_window(&lattice,start,high-1,SC_MAX_LINES,false,&window);
    if(diagnostic->grid_status==GEO_GRID_CAPACITY){
        diagnostic->required=window.total;
        return reject(diagnostic,SC_CAPACITY);
    }
    if(diagnostic->grid_status!=GEO_GRID_OK)return reject(diagnostic,SC_CORE_FAILURE);
    *count=window.count;
    return SC_OK;
}

static size_t boundary_edge(const GeoLoop2View *loop,GeoSegment2 segment)
{
    for(size_t i=0;i<loop->count;i++){
        GeoPoint2 a=loop->v[i],b=loop->v[(i+1)%loop->count];
        if((point_equal(a,segment.start)&&point_equal(b,segment.end)) ||
           (point_equal(b,segment.start)&&point_equal(a,segment.end)))return i;
    }
    return SC_NO_SUPPORT;
}

static bool append_member(SCResult *result,const SCSelectedFace *face,
    SCMemberRole role,int64_t line,size_t bay,GeoSegment2 local,size_t a,size_t b)
{
    if(result->member_count==SC_MAX_MEMBERS ||
       !geo_region_contains_point(&face->region,local.start) ||
       !geo_region_contains_point(&face->region,local.end))return false;
    /* K supplied the exact orthogonal endpoints; the template measures the
     * selected axis span, without a joint allowance or stock segmentation. */
    GeoCoord du=local.end.u-local.start.u,dv=local.end.v-local.start.v;
    if(du<0 || dv<0 || (du==0)==(dv==0))return false;
    GeoCoord span=du+dv;
    if(!geo_coord_in_range(span))return false;
    GeoPoint3 wa=geo_frame_point(&face->frame,local.start.u,local.start.v,0);
    GeoPoint3 wb=geo_frame_point(&face->frame,local.end.u,local.end.v,0);
    if(!world_in_range(wa)||!world_in_range(wb))return false;
    SCMember *member=&result->members[result->member_count++];
    member->role=role; member->line=line; member->bay=bay;
    member->local=local; member->world=(GeoSegment3){wa,wb}; member->span=span;
    member->support_a=a; member->support_b=b;
    member->boundary_edge=role==SC_PERIMETER ? boundary_edge(&face->region.outline,local) : SC_NO_SUPPORT;
    if(role==SC_PERIMETER && member->boundary_edge==SC_NO_SUPPORT)return false;
    size_t row=0;
    while(row<result->bom_count && (result->bom[row].role<role ||
          (result->bom[row].role==role && result->bom[row].span<span)))row++;
    if(row==result->bom_count || result->bom[row].role!=role || result->bom[row].span!=span){
        memmove(result->bom+row+1,result->bom+row,(result->bom_count-row)*sizeof *result->bom);
        memset(result->bom+row,0,sizeof *result->bom);
        result->bom[row].role=role; result->bom[row].span=span; result->bom_count++;
    }
    result->bom[row].count++;
    result->bom[row].total_span+=span;
    result->total_span+=span;
    return true;
}

static bool clipped(const GeoLoop2View *loop,bool along_u,GeoCoord offset,GeoSegment2 *segment)
{
    size_t count=0;
    return geo_loop_clip_line(loop,along_u,offset,segment,1,&count)==GEO_GEOMETRY_OK && count==1;
}

SCStatus sc_layout(const SCSelectedFace *face,const SCRules *rules,
    SCResult *out,SCDiagnostic *diagnostic)
{
    SCDiagnostic local_diagnostic;
    SCDiagnostic *d=diagnostic ? diagnostic : &local_diagnostic;
    memset(d,0,sizeof *d);
    if(!face || !rules || !out)return reject(d,SC_INVALID_INPUT);
    if(!source_valid(face->source,SC_SOURCE_FACE) || !source_valid(rules->source,SC_SOURCE_RULES))
        return reject(d,SC_INVALID_SOURCE);
    if(!geo_region_is_valid(&face->region))return reject(d,SC_INVALID_REGION);
    if(face->region.outline.count!=4 || face->region.hole_count)return reject(d,SC_REGION_SCOPE);
    if(!geo_frame_is_valid(&face->frame))return reject(d,SC_INVALID_FRAME);
    GeoCoord min_u,min_v,max_u,max_v;
    geo_loop_bbox(&face->region.outline,&min_u,&min_v,&max_u,&max_v);
    if(!geo_coord_in_range(max_u-min_u) || !geo_coord_in_range(max_v-min_v))
        return reject(d,SC_COORDINATE_RANGE);
    if(!geo_region_contains_rect(&face->region,min_u,min_v,max_u,max_v))
        return reject(d,SC_REGION_SCOPE);
    for(size_t i=0;i<4;i++){
        GeoPoint2 point=face->region.outline.v[i];
        if(!world_in_range(geo_frame_point(&face->frame,point.u,point.v,0)))
            return reject(d,SC_COORDINATE_RANGE);
    }
    if((rules->main_axis!=SC_MAIN_U && rules->main_axis!=SC_MAIN_V) ||
       rules->module_across<=0 || rules->module_along<=0 ||
       !geo_coord_in_range(rules->module_across) || !geo_coord_in_range(rules->module_along) ||
       rules->first_across<=0 || rules->first_across>rules->module_across ||
       rules->first_along<=0 || rules->first_along>rules->module_along || !rules->main_every)
        return reject(d,SC_INVALID_RULES);
    bool main_u=rules->main_axis==SC_MAIN_U;
    GeoCoord low_a=main_u?min_v:min_u,high_a=main_u?max_v:max_u;
    GeoCoord low_b=main_u?min_u:min_v,high_b=main_u?max_u:max_v;
    GeoLatticeLine across[SC_MAX_LINES],along[SC_MAX_LINES];
    size_t across_count=0,along_count=0;
    SCStatus status=lines(low_a,high_a,rules->first_across,rules->module_across,across,&across_count,d);
    if(status!=SC_OK)return status;
    if(!across_count)return reject(d,SC_NO_MAIN);
    status=lines(low_b,high_b,rules->first_along,rules->module_along,along,&along_count,d);
    if(status!=SC_OK)return status;
    GeoCoord mains[SC_MAX_LINES];
    size_t main_indices[SC_MAX_LINES],main_count=0;
    for(size_t i=0;i<across_count;i++)
        if(across[i].index%(int64_t)rules->main_every==0)mains[main_count++]=across[i].coordinate;
    uint64_t required=4+main_count+along_count*(main_count+1)+(across_count-main_count)*(along_count+1);
    if(required>SC_MAX_MEMBERS){d->required=required;return reject(d,SC_CAPACITY);}

    SCResult candidate;
    memset(&candidate,0,sizeof candidate);
    candidate.face_source=face->source; candidate.rules=*rules; candidate.frame=face->frame;
    memcpy(candidate.outline,face->region.outline.v,sizeof candidate.outline);
    GeoSegment2 edges[4]={
        {local_point(rules->main_axis,low_a,low_b),local_point(rules->main_axis,low_a,high_b)},
        {local_point(rules->main_axis,high_a,low_b),local_point(rules->main_axis,high_a,high_b)},
        {local_point(rules->main_axis,low_a,low_b),local_point(rules->main_axis,high_a,low_b)},
        {local_point(rules->main_axis,low_a,high_b),local_point(rules->main_axis,high_a,high_b)}
    };
    for(size_t i=0;i<4;i++)
        if(!append_member(&candidate,face,SC_PERIMETER,-1,i,edges[i],SC_NO_SUPPORT,SC_NO_SUPPORT))
            return reject(d,SC_CORE_FAILURE);
    size_t m=0;
    for(size_t i=0;i<across_count;i++){
        if(across[i].index%(int64_t)rules->main_every!=0)continue;
        GeoSegment2 segment;
        if(!clipped(&face->region.outline,main_u,across[i].coordinate,&segment))
            return reject(d,SC_CORE_FAILURE);
        main_indices[m++]=candidate.member_count;
        if(!append_member(&candidate,face,SC_MAIN,across[i].index,0,segment,2,3))
            return reject(d,SC_CORE_FAILURE);
    }
    size_t cross_start=candidate.member_count;
    for(size_t i=0;i<along_count;i++){
        GeoSegment2 full;
        if(!clipped(&face->region.outline,!main_u,along[i].coordinate,&full))
            return reject(d,SC_CORE_FAILURE);
        GeoCoord start=main_u?full.start.v:full.start.u;
        for(size_t bay=0;bay<=main_count;bay++){
            GeoCoord end=bay<main_count?mains[bay]:(main_u?full.end.v:full.end.u);
            GeoSegment2 segment={local_point(rules->main_axis,start,along[i].coordinate),
                                 local_point(rules->main_axis,end,along[i].coordinate)};
            if(!append_member(&candidate,face,SC_CROSS,along[i].index,bay,segment,
                bay?main_indices[bay-1]:0,bay<main_count?main_indices[bay]:1))
                return reject(d,SC_CORE_FAILURE);
            start=end;
        }
    }
    for(size_t i=0;i<across_count;i++){
        if(across[i].index%(int64_t)rules->main_every==0)continue;
        GeoSegment2 full;
        if(!clipped(&face->region.outline,main_u,across[i].coordinate,&full))
            return reject(d,SC_CORE_FAILURE);
        size_t bay=0;
        while(bay<main_count && mains[bay]<across[i].coordinate)bay++;
        GeoCoord start=main_u?full.start.u:full.start.v;
        for(size_t j=0;j<=along_count;j++){
            GeoCoord end=j<along_count?along[j].coordinate:(main_u?full.end.u:full.end.v);
            GeoSegment2 segment={local_point(rules->main_axis,across[i].coordinate,start),
                                 local_point(rules->main_axis,across[i].coordinate,end)};
            size_t a=j?cross_start+(j-1)*(main_count+1)+bay:2;
            size_t b=j<along_count?cross_start+j*(main_count+1)+bay:3;
            if(!append_member(&candidate,face,SC_SECONDARY,across[i].index,j,segment,a,b))
                return reject(d,SC_CORE_FAILURE);
            start=end;
        }
    }
    candidate.bom[0].total_span+=1;
    *out=candidate;
    memset(d,0,sizeof *d);
    return SC_OK;
}
