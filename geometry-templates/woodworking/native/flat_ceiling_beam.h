/* W7: preserve the immutable v2 lattice and consume R41's actual rectangular
 * components. This policy neither clips a room itself nor invents a height,
 * changes a seam, or creates other finish surfaces. Native H still validates
 * every D7 source, endpoint, collision and R43 support before publication. */
#ifndef GEO_WOOD_FLAT_CEILING_BEAM_H
#define GEO_WOOD_FLAT_CEILING_BEAM_H
#include "flat_ceiling_jig.h"
#define WOOD_FLAT_BEAM_POLICY "927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15"
#define WOOD_FLAT_BEAM_POLICY_DESCRIPTOR "flat-ceiling/7;single-explicit-through-beam;rectangle-no-holes;fixed-jig-global-origin-and-lines;separate-board-and-timber-layers;same-cut-or-clear;component-boundary-support;no-seam-retreat;no-r-butt;no-auto-wrap;formal-beam-source;whole-candidate-native-validation;ordinary-world-definitions;no-search-on-load"
#define WOOD_FLAT_BEAM_LOW_POLICY "4f1114c5dddc8c585fdab64e8c43e31fd6a7003ad897f3a5845dd9351f54339e"
#define WOOD_FLAT_BEAM_LOW_POLICY_DESCRIPTOR "flat-ceiling-beam-low/1;single-explicit-straight-beam;explicit-horizontal-finish;selected-beam-plan-equals-face;timber-top-touches-beam-soffit;rectangle-no-holes;fixed-jig-global-origin-and-lines;separate-board-and-timber-layers;no-side-seal;no-corner-policy;no-auto-height;formal-beam-source;whole-candidate-native-validation;ordinary-world-definitions;no-search-on-load"
/* The low face is already an explicit D41 frame. This helper only checks the
 * selected D14 beam against that face and the actual panel/timber thicknesses;
 * it never derives a height from the upper ceiling or another face. */
static bool wood_flat_beam_low_validate(const int64_t bounds[4],const Coord projected[4],
                                        const Coord normal[2],Coord panel_thickness,
                                        Coord timber_depth,WoodFlatPlan *p)
{
    if(!bounds||!projected||!normal||panel_thickness<=0||timber_depth<=0||
       panel_thickness>INT64_MAX-timber_depth||normal[0]>=normal[1])
        return wood_flat_fail(p,"BEAM_LOW_SOURCE","樑下低面需要可求值的正式樑、正板厚與正角材高");
    for(int i=0;i<4;++i)if(projected[i]!=bounds[i])
        return wood_flat_fail(p,"BEAM_LOW_PLAN","樑下低面的明設矩形必須逐邊等於所選直樑投影；不以外接盒或自動延伸補齊");
    Coord top=panel_thickness+timber_depth;
    if(normal[0]<top)return wood_flat_fail(p,"BEAM_LOW_OVERLAP","樑底侵入樑下低面的板層或角材層；不自動降低完成面");
    if(normal[0]>top)return wood_flat_fail(p,"BEAM_LOW_CONTACT","角材頂面未貼到所選樑底；裸 RC 或空隙不能代替完整承接");
    return true;
}
static bool wood_flat_beam_components(const int64_t bounds[4],const WoodFlatParameters *v,
                                     const int64_t components[2][4],size_t n,WoodFlatPlan *p)
{
    if(!wood_flat_jig_build(bounds,v,p))return false;
    if(n==1&&!memcmp(bounds,components[0],sizeof p->bounds))return true;
    if(n!=2)return wood_flat_fail(p,"BEAM_SCOPE","本片只接受樑分成的兩個完整矩形區域");
    bool through=false;
    for(int cut=0;cut<2;++cut){int along=1-cut;
        if(components[0][along]!=bounds[along]||components[1][along]!=bounds[along]||
           components[0][along+2]!=bounds[along+2]||components[1][along+2]!=bounds[along+2])continue;
        for(size_t first=0;first<2;++first){size_t last=1-first;
            if(components[first][cut]==bounds[cut]&&components[last][cut+2]==bounds[cut+2]&&
               components[first][cut+2]<components[last][cut])through=true;
        }
    }
    if(!through)return wood_flat_fail(p,"BEAM_SCOPE","原生分量不是由同一貫穿直樑分出的兩個完整區域");
    int a=1-v->length_axis,b=v->length_axis;int64_t w=v->width,lh=w/2,hh=w-lh;
    bool mark_used[WOOD_FLAT_LINES]={false};p->count=0;
    for(size_t c=0;c<n;++c){
        const int64_t *r=components[c];
        if(r[0]<bounds[0]||r[1]<bounds[1]||r[2]>bounds[2]||r[3]>bounds[3]||
           r[2]-r[0]<=2*w||r[3]-r[1]<=2*w)
            return wood_flat_fail(p,"BEAM_RULE_CONFLICT","樑側餘寬不足以容納完整沿 RC 材與骨架");
        int64_t A0=r[a],A1=r[a+2],B0=r[b],B1=r[b+2];
        if(B1-B0-2*w<w)return wood_flat_fail(p,"BEAM_RULE_CONFLICT","樑側主支完整跨短於角材實寬，本片不產生短料");
        if(!wood_flat_add_ab(p,0,a,a,A0,B0,A1,B0+w,B0)||
           !wood_flat_add_ab(p,0,a,a,A0,B1-w,A1,B1,B1))return false;
        int64_t edges[WOOD_FLAT_LINES+2][2];size_t ne=1;
        edges[0][0]=A0;edges[0][1]=A0+w;
        for(size_t i=0;i<p->seam_count[a];++i){
            int64_t center=p->seams[a][i],low=center-lh,high=center+hh;
            if(center<=A0||center>=A1)continue;
            if(low<A0+w||high>A1-w) /* W7_KEEP_GLOBAL_MAIN_CENTER */
                return wood_flat_fail(p,"BEAM_RULE_CONFLICT","原板縫主支與樑側貼料相撞；本片不移縫或改主支位置");
            if(!wood_flat_add_ab(p,1,b,a,low,B0+w,high,B1-w,center))return false;
            edges[ne][0]=low;edges[ne++][1]=high;
        }
        if(!wood_flat_add_ab(p,2,b,a,A0,B0+w,A0+w,B1-w,A0)||
           !wood_flat_add_ab(p,2,b,a,A1-w,B0+w,A1,B1-w,A1))return false;
        edges[ne][0]=A1-w;edges[ne++][1]=A1;
        for(size_t i=0;i+1<ne;++i){
            int64_t left=edges[i][1],right=edges[i+1][0];
            if(right-left<w)continue;
            for(size_t k=0;k<p->mark_count;++k){
                int64_t center=p->marks[k];if(center<=B0||center>=B1)continue;
                if(center-lh<B0+w||center+hh>B1-w) /* W7_KEEP_GLOBAL_MARK */
                    return wood_flat_fail(p,"BEAM_RULE_CONFLICT","原治具記號與樑側貼料相撞；本片不重新分配記號");
                if(!wood_flat_add_ab(p,3,a,a,left,center-lh,right,center+hh,center))return false;
                mark_used[k]=true;
            }
            for(size_t k=0;k<p->seam_count[b];++k){
                int64_t center=p->seams[b][k];if(center<=B0||center>=B1)continue;
                if(center-lh<B0+w||center+hh>B1-w)
                    return wood_flat_fail(p,"BEAM_RULE_CONFLICT","原板縫副支與樑側貼料相撞；本片不退縫");
                if(!wood_flat_add_ab(p,4,a,a,left,center-lh,right,center+hh,center))return false;
            }
        }
    }
    size_t kept=0;
    for(size_t k=0;k<p->mark_count;++k)if(mark_used[k]){
        p->marks[kept]=p->marks[k];p->mark_anchor[kept]=p->mark_anchor[k];
        p->mark_delta[kept++]=p->mark_delta[k];
    }
    p->mark_count=kept;
    qsort(p->members,p->count,sizeof p->members[0],wood_flat_member_order);
    return true;
}
#endif
