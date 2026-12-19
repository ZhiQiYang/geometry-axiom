/* Q: ordinary openings are not RC columns. Immutable flat-ceiling/4 composes
 * the unchanged /2 generator with one explicit rectangular cutout. This W
 * policy consumes facts only; the H adapter still builds ordinary definitions
 * and checks the complete native candidate and exact R43 support.
 */
#ifndef GEO_WOOD_FLAT_CEILING_OPENINGS_H
#define GEO_WOOD_FLAT_CEILING_OPENINGS_H
#include "flat_ceiling_jig.h"
#define WOOD_FLAT_OPENINGS_POLICY "48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225"
#define WOOD_FLAT_OPENINGS_POLICY_DESCRIPTOR "flat-ceiling/4;rectangle-zero-or-one-ordinary-rectangular-opening;explicit-hole-kind-and-classification-source;light-strict-single-panel-no-framing;large-primary-spanning-headers3-trimmers4-residual5;loaded-equipment-unsupported-capability;fixed-jig-v2-no-hole-member-identity;no-columns-beams-seam-retreat-r-butt;d3-hole-and-derived-edge-provenance;exact-x-and-full-native-validation;ordinary-world-definitions;no-search-on-load"
/* Existing kinds 0..4 retain their bytes and order. 7/8 retain their original
 * mark/seam positioning sources while acquiring ordinary custom priority 5. */
enum { WOOD_OPEN_HEADER=5, WOOD_OPEN_TRIMMER=6, WOOD_OPEN_RESIDUAL_MARK=7,
       WOOD_OPEN_RESIDUAL_SEAM=8 };
enum { WOOD_OPEN_NONE=0, WOOD_OPEN_LIGHT=1, WOOD_OPEN_LARGE=2, WOOD_OPEN_LOADED=3 };
typedef struct { int64_t lo,hi; } WoodOpeningInterval;
static bool wood_opening_overlap(const int64_t r[4],const int64_t q[4])
{return r[0]<q[2]&&q[0]<r[2]&&r[1]<q[3]&&q[1]<r[3];}
static int wood_opening_interval_order(const void *a,const void *b)
{
    const WoodOpeningInterval *x=a,*y=b;
    if(x->lo!=y->lo)return (x->lo>y->lo)-(x->lo<y->lo);
    return (x->hi>y->hi)-(x->hi<y->hi);
}
static void wood_opening_rect(int a,int64_t a0,int64_t b0,int64_t a1,int64_t b1,int64_t r[4])
{r[a]=a0;r[a+2]=a1;r[1-a]=b0;r[3-a]=b1;}
static bool wood_opening_side_covers(const WoodFlatPlan *p,int a,int64_t at,bool left,int64_t lo,int64_t hi)
{
    int b=1-a;int64_t end=lo;
    /* A bounded monotone union walk. Each iteration advances to a member end. */
    for(size_t pass=0;pass<=p->count&&end<hi;++pass){
        int64_t next=end;
        for(size_t k=0;k<p->count;++k){const int64_t *r=p->members[k].rect;
            if(r[a+(left?2:0)]==at&&r[b]<=end&&r[b+2]>next)next=r[b+2];
        }
        if(next==end)return false;end=next;
    }
    return end>=hi;
}
static bool wood_opening_gap(const WoodFlatParameters *v,WoodFlatPlan *p,int a,int64_t x0,int64_t x1,int64_t lo,int64_t hi)
{
    if(hi-lo<=v->maximum-v->width)return true;
    /* Existing min-piece exception: a genuinely narrow strip may bridge
     * between two full real flanks. Arrangement points alone grant no waiver. */
    if(x1-x0<v->width&&wood_opening_side_covers(p,a,x0,true,lo,hi)&&
       wood_opening_side_covers(p,a,x1,false,lo,hi))return true;
    return wood_flat_fail(p,"OPENING_SECONDARY_SPACING","孔框留下超過 M-A 的連續無支承空檔；未另移治具或補任意木料");
}
static bool wood_opening_spacing(const WoodFlatParameters *v,const int64_t hole[4],WoodFlatPlan *p)
{
    int a=1-v->length_axis,b=v->length_axis;size_t n=0;
    int64_t cuts[2*WOOD_FLAT_MEMBERS+4];
    cuts[n++]=p->bounds[a];cuts[n++]=p->bounds[a+2];cuts[n++]=hole[a];cuts[n++]=hole[a+2];
    for(size_t i=0;i<p->count;++i){cuts[n++]=p->members[i].rect[a];cuts[n++]=p->members[i].rect[a+2];}
    qsort(cuts,n,sizeof cuts[0],wood_flat_i64_order);
    for(size_t i=0;i+1<n;++i){int64_t x0=cuts[i],x1=cuts[i+1];if(x0==x1)continue;
        WoodOpeningInterval material[2]={{p->bounds[b],p->bounds[b+2]},{0,0}},cover[WOOD_FLAT_MEMBERS];size_t regions=1,covered=0;
        if(hole[a]<=x0&&x1<=hole[a+2]){material[0].hi=hole[b];material[1]=(WoodOpeningInterval){hole[b+2],p->bounds[b+2]};regions=2;}
        for(size_t k=0;k<p->count;++k){const int64_t *r=p->members[k].rect;
            if(r[a]<=x0&&x1<=r[a+2])cover[covered++]=(WoodOpeningInterval){r[b],r[b+2]};
        }
        qsort(cover,covered,sizeof cover[0],wood_opening_interval_order);
        for(size_t j=0;j<regions;++j){int64_t end=material[j].lo,hi=material[j].hi;
            for(size_t k=0;k<covered&&end<hi;++k){
                int64_t low=cover[k].lo<hi?cover[k].lo:hi;
                if(low>end&&!wood_opening_gap(v,p,a,x0,x1,end,low))return false;
                if(cover[k].hi>end)end=cover[k].hi;
            }
            if(end<hi&&!wood_opening_gap(v,p,a,x0,x1,end,hi))return false;
        }
    }
    return true;
}
static bool wood_opening_clear_panel(const WoodFlatPlan *p,const WoodFlatParameters *v,const int64_t r[4])
{
    for(int axis=0;axis<2;++axis){int64_t lo=p->bounds[axis];bool found=false;
        for(size_t k=0;k<=p->seam_count[axis];++k){
            int64_t hi=k<p->seam_count[axis]?p->seams[axis][k]-v->gap/2:p->bounds[axis+2];
            if(lo<r[axis]&&r[axis+2]<hi){found=true;break;}
            if(k<p->seam_count[axis])lo=p->seams[axis][k]+v->gap-v->gap/2;
        }
        if(!found)return false;
    }
    return true;
}
static bool wood_flat_openings_build(const int64_t bounds[4],const WoodFlatParameters *v,
    const int64_t hole[4],int opening_kind,int64_t xnum,int64_t xden,WoodFlatPlan *p)
{
    if(opening_kind<WOOD_OPEN_NONE||opening_kind>WOOD_OPEN_LOADED||xnum<=0||xden<=0)
        return wood_flat_fail(p,"SCHEMA","需明選開口用途與正的精確承接門檻");
    if(opening_kind==WOOD_OPEN_LOADED) /* R03Q_LOADED_CAPABILITY */
        return wood_flat_fail(p,"UNSUPPORTED_CAPABILITY","有重量設備需要獨立吊筋、錨固及補強框；現有能力未涵蓋吊筋與樓板連接，不能確認部分骨架");
    if(!wood_flat_jig_build(bounds,v,p))return false;
    if(opening_kind==WOOD_OPEN_NONE)return true; /* R03Q_NO_HOLE_V2 */
    if(!hole||hole[0]>=hole[2]||hole[1]>=hole[3]||hole[0]<=bounds[0]||hole[1]<=bounds[1]||hole[2]>=bounds[2]||hole[3]>=bounds[3])
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","普通開口須為外環內部的正長矩形真孔");
    if(opening_kind==WOOD_OPEN_LIGHT){
        if(!wood_opening_clear_panel(p,v,hole)) /* R03Q_LIGHT_ONE_BOARD */
            return wood_flat_fail(p,"LIGHT_NOT_CLEAR_BOARD","輕型切口須嚴格位於同一塊板內，不能碰到板邊或跨縫");
        for(size_t k=0;k<p->count;++k)if(wood_opening_overlap(hole,p->members[k].rect)) /* R03Q_LIGHT_NO_WOOD */
            return wood_flat_fail(p,"LIGHT_NOT_CLEAR_BOARD","輕型切口侵入角材，請明選其他排向或修改真孔；本片不移孔或自動補框");
        return true;
    }
    if(!wood_flat_width_enough(v->width,xnum,xden))
        return wood_flat_fail(p,"OPENING_EDGE_SUPPORT","四周收邊寬度不足明選的精確 X");
    int a=1-v->length_axis,b=v->length_axis;int64_t w=v->width,lo=INT64_MIN,hi=INT64_MAX;
    if(hole[b+2]-hole[b]<w) /* R03Q_FRAME_MIN_PIECE */
        return wood_flat_fail(p,"OPENING_FRAME_SHORT_PIECE","孔兩側收邊材長度小於已定最短料 A");
    for(size_t k=0;k<p->count;++k){const WoodFlatMember *m=&p->members[k];
        if((m->kind!=1&&m->kind!=2)||m->axis!=b||m->rect[b]>hole[b]-w||m->rect[b+2]<hole[b+2]+w)continue;
        if(m->rect[a+2]<=hole[a]-w&&m->rect[a+2]>lo)lo=m->rect[a+2];
        if(m->rect[a]>=hole[a+2]+w&&m->rect[a]<hi)hi=m->rect[a];
    }
    if(lo==INT64_MIN||hi==INT64_MAX) /* R03Q_UNCUT_PRIMARY_BAY */
        return wood_flat_fail(p,"OPENING_NEEDS_UNCUT_PRIMARY_BAY","開口兩側沒有能完整承接上下框的既有主支；不切主支或假造 RC");
    int64_t frames[4][4],inner[4];
    wood_opening_rect(a,lo,hole[b]-w,hi,hole[b],frames[0]);
    wood_opening_rect(a,lo,hole[b+2],hi,hole[b+2]+w,frames[1]);
    wood_opening_rect(a,hole[a]-w,hole[b],hole[a],hole[b+2],frames[2]);
    wood_opening_rect(a,hole[a+2],hole[b],hole[a+2]+w,hole[b+2],frames[3]);
    wood_opening_rect(a,hole[a]-w,hole[b],hole[a+2]+w,hole[b+2],inner);
    for(size_t k=0;k<p->count;++k)if(p->members[k].kind<3){
        if(wood_opening_overlap(p->members[k].rect,hole))return wood_flat_fail(p,"OPENING_CANNOT_CUT_MAIN","普通孔不能截斷主支或沿牆材");
        for(int f=0;f<4;++f)if(wood_opening_overlap(p->members[k].rect,frames[f])) /* R03Q_FRAME_NO_MAIN_COLLISION */
            return wood_flat_fail(p,"OPENING_CANNOT_CUT_MAIN","孔框侵入主支或沿牆材；不能只看孔本體未碰撞");
    }
    WoodFlatPlan original=*p;p->count=0;
    for(size_t k=0;k<original.count;++k){const WoodFlatMember *m=&original.members[k];int64_t cut0=0,cut1=0;bool cut=false;
        if(m->kind>=3){
            if(wood_opening_overlap(m->rect,frames[0])||wood_opening_overlap(m->rect,frames[1])){cut=true;cut0=lo;cut1=hi;}
            else if(wood_opening_overlap(m->rect,inner)){cut=true;cut0=hole[a]-w;cut1=hole[a+2]+w;}
        }
        if(!cut){if(p->count==WOOD_FLAT_MEMBERS)return wood_flat_fail(p,"CAPACITY","完整骨架超過容量");p->members[p->count++]=*m;continue;}
        int64_t starts[2]={m->rect[a],cut1>m->rect[a]?cut1:m->rect[a]},ends[2]={cut0<m->rect[a+2]?cut0:m->rect[a+2],m->rect[a+2]};
        for(int part=0;part<2;++part)if(ends[part]-starts[part]>=w){
            int kind=m->kind==3?WOOD_OPEN_RESIDUAL_MARK:WOOD_OPEN_RESIDUAL_SEAM;
            if(!wood_flat_add_ab(p,kind,a,a,starts[part],m->rect[b],ends[part],m->rect[b+2],m->center))return false;
        }
    }
    for(int f=0;f<4;++f){int axis=f<2?a:b,cross=1-axis;
        if(!wood_flat_add(p,f<2?WOOD_OPEN_HEADER:WOOD_OPEN_TRIMMER,axis,frames[f][0],frames[f][1],frames[f][2],frames[f][3],frames[f][cross]+w/2))return false;
    }
    qsort(p->members,p->count,sizeof p->members[0],wood_flat_member_order);
    return wood_opening_spacing(v,hole,p); /* R03Q_TRUE_UNSUPPORTED_GAPS */
}
#endif
