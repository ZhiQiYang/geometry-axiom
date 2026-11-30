/* X5 bounded column policy. This W module consumes integer facts only.
 * N1/current-native identity, the two R41 layers, actual D7 source keys and
 * whole-World validation belong to the H adapter. The G oracle is test-only.
 * Old v1/v2 identities, algorithms and sort order are unchanged. */
#ifndef GEO_WOOD_FLAT_CEILING_RC_COLUMN_H
#define GEO_WOOD_FLAT_CEILING_RC_COLUMN_H
#include "flat_ceiling_jig.h"
#define WOOD_FLAT_RC_COLUMN_POLICY "c168340bcb42fda02fc7b5207db0e33ee08a5d404153b731a5e568ed9091dbbf"
#define WOOD_FLAT_RC_COLUMN_POLICY_DESCRIPTOR "flat-ceiling-rc-column/1;G-policy-A-fixed-jig;rectangle-one-interior-column-between-uninterrupted-mains;one-explicit-N1-record-and-current-native-column;exact-world-aabb;U+X-V+Y-originXY0-normal+Z;R41-both-layers;timber-width27-min-piece27;ordinary-D7-derived-RC-edge-keys;full-native-and-R43-validation;atomic-existing-candidate;no-N1-adoption;no-search-no-main-split-no-rbutt-no-retreat"
#define WOOD_FLAT_RC_COLUMN_SIDE 5
#define WOOD_FLAT_RC_COLUMN_CAP 6

static bool wood_flat_rc_column_overlap(const int64_t a[4],const int64_t b[4])
{return a[0]<b[2]&&b[0]<a[2]&&a[1]<b[3]&&b[1]<a[3];}

static int wood_flat_rc_column_rank(int kind)
{
    switch(kind){case 0:return 0;case 1:return 1;case 2:return 2;
    case WOOD_FLAT_RC_COLUMN_SIDE:return 3;case WOOD_FLAT_RC_COLUMN_CAP:return 4;
    case 3:return 5;default:return 6;}
}
static int wood_flat_rc_column_order(const void *a,const void *b)
{
    const WoodFlatMember *x=a,*y=b;
    int q=wood_flat_rc_column_rank(x->kind),r=wood_flat_rc_column_rank(y->kind);
    if(q!=r)return(q>r)-(q<r);
    for(int i=0;i<4;++i)if(x->rect[i]!=y->rect[i])return(x->rect[i]>y->rect[i])-(x->rect[i]<y->rect[i]);
    return 0;
}

static bool wood_flat_rc_column_gap(WoodFlatPlan *p,int a,int b,
    int64_t lo,int64_t hi,int64_t begin,int64_t end,int64_t maximum)
{
    int64_t cursor=begin;
    while(cursor<end){
        int64_t nearest=end,covered=cursor;
        for(size_t i=0;i<p->count;++i){const WoodFlatMember *m=&p->members[i];
            if(m->axis!=a||m->rect[a]>lo||m->rect[a+2]<hi)continue;
            int64_t low=m->rect[b],high=m->rect[b+2];
            if(high<=cursor||low>=end)continue;
            if(low<=cursor){if(high>covered)covered=high;}
            else if(low<nearest)nearest=low;
        }
        if(covered>cursor){cursor=covered;continue;}
        if(nearest-cursor>maximum)
            return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_FILL_REQUIRED: 柱旁固定治具留下超限空檔；本片不改記號或補位");
        cursor=nearest;
    }
    return true;
}

static bool wood_flat_rc_column_build(const int64_t bounds[4],const int64_t column[4],
    const WoodFlatParameters *v,WoodFlatPlan *p)
{
    memset(p,0,sizeof *p);
    if(v->width!=27)
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_WIDTH: 本片角材寬及最短料長固定為 27 mm");
    for(int i=0;i<4;++i)if(column[i]<-100000000||column[i]>100000000)
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_D1: 柱面座標超出 D1");
    if(column[0]>=column[2]||column[1]>=column[3])
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_RECT: 柱必須是正面積矩形");
    if(!wood_flat_jig_build(bounds,v,p))return false;
    int a=1-v->length_axis,b=v->length_axis;
    int64_t w=v->width,lh=w/2,hh=w-lh;
    if(v->maximum<w)
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_SPACING: 間距上限不得小於角材寬");
    if(column[a]-bounds[a]<2*w||bounds[a+2]-column[a+2]<2*w||
       column[b]-bounds[b]<2*w||bounds[b+2]-column[b+2]<2*w)
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_INTERIOR: 本片只接受與四邊材分離的內柱；貼牆柱另片處理");
    if(column[a+2]-column[a]<w)
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_MIN_PIECE: 柱面橫材短於 27 mm；本片不省略或替代柱面材");

    /* Preserve all original mains and wall members. Never cut a main into
     * separately terminating pieces at a column. */
    size_t kept=0;
    for(size_t i=0;i<p->count;++i){WoodFlatMember m=p->members[i];
        if(m.kind>=3)continue;
        if(m.kind==1&&wood_flat_rc_column_overlap(m.rect,column)) /* X5_RC_COLUMN_MAIN_UNCUT */
            return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_CROSSES_MAIN: 柱碰到既有主骨；本片不切斷或平移主骨");
        p->members[kept++]=m;
    }
    p->count=kept;
    if(!wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_SIDE,b,a,column[a]-w,bounds[b]+w,column[a],bounds[b+2]-w,column[a])||
       !wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_SIDE,b,a,column[a+2],bounds[b]+w,column[a+2]+w,bounds[b+2]-w,column[a+2]))return false;

    /* All parallel members span the whole room. A new side must leave one
     * complete min-piece gap to its neighbour; touching/doubling/relocation
     * is a different policy domain. This is a general interval rule. */
    int64_t strips[WOOD_FLAT_LINES+4][2];size_t strip_count=0;
    for(size_t i=0;i<p->count;++i)if(p->members[i].axis==b){
        if(strip_count==WOOD_FLAT_LINES+4)
            return wood_flat_fail(p,"CAPACITY","X5_RC_COLUMN_STRIPS: 完整主支集合超過容量");
        strips[strip_count][0]=p->members[i].rect[a];strips[strip_count++][1]=p->members[i].rect[a+2];
    }
    for(size_t i=1;i<strip_count;++i)for(size_t j=i;j&&strips[j][0]<strips[j-1][0];--j){
        int64_t l=strips[j][0],h=strips[j][1];strips[j][0]=strips[j-1][0];strips[j][1]=strips[j-1][1];strips[j-1][0]=l;strips[j-1][1]=h;
    }
    for(size_t i=0;i+1<strip_count;++i){
        int64_t gap=strips[i+1][0]-strips[i][1];
        if(gap<0)return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_SIDE_OVERLAP: 沿柱整支料碰到主支或沿牆料；不併料或平移");
        bool column_side=(strips[i][1]==column[a]||strips[i][0]==column[a+2]||
                          strips[i+1][1]==column[a]||strips[i+1][0]==column[a+2]);
        if(column_side&&gap<w)
            return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_SIDE_GAP: 沿柱料與相鄰主支間不足一支最短副支；本片不處理併料");
    }
    if(!wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_CAP,a,a,column[a],column[b]-w,column[a+2],column[b],column[b])||
       !wood_flat_add_ab(p,WOOD_FLAT_RC_COLUMN_CAP,a,a,column[a],column[b+2],column[a+2],column[b+2]+w,column[b+2]))return false; /* X5_RC_COLUMN_CAPS_REQUIRED */

    for(size_t i=0;i+1<strip_count;++i){
        int64_t low=strips[i][1],high=strips[i+1][0];if(high-low<w)continue;
        bool central=low==column[a]&&high==column[a+2];
        for(int source=0;source<2;++source){
            size_t count=source?p->seam_count[b]:p->mark_count;
            for(size_t k=0;k<count;++k){
                int64_t center=source?p->seams[b][k]:p->marks[k],bottom=center-lh,top=center+hh;
                if(central){
                    bool cap_overlap=(bottom<column[b]&&top>column[b]-w)||
                                     (bottom<column[b+2]+w&&top>column[b+2]);
                    if(cap_overlap) /* X5_RC_COLUMN_FIXED_MARKS */
                        return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_CAP_COLLISION: 柱面橫材碰到固定治具或板縫副支；本片不改位或補位");
                    if(bottom>=column[b]&&top<=column[b+2])continue;
                    if(bottom<column[b+2]&&top>column[b])
                        return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_PARTIAL_ROW: 柱邊切過整寬副支；本片不裁半寬料");
                }
                if(!wood_flat_add_ab(p,source?4:3,a,a,low,bottom,high,top,center))return false;
            }
        }
        if(central){
            if(!wood_flat_rc_column_gap(p,a,b,low,high,bounds[b]+w,column[b]-w,v->maximum-w)||
               !wood_flat_rc_column_gap(p,a,b,low,high,column[b+2]+w,bounds[b+2]-w,v->maximum-w))return false;
        }else if(!wood_flat_rc_column_gap(p,a,b,low,high,bounds[b]+w,bounds[b+2]-w,v->maximum-w))return false;
    }
    for(size_t i=0;i<p->count;++i){
        if(wood_flat_rc_column_overlap(p->members[i].rect,column))
            return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_SOLID: 完整候選與 RC 柱正面積相交");
        for(size_t j=i+1;j<p->count;++j)if(wood_flat_rc_column_overlap(p->members[i].rect,p->members[j].rect))
            return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_MEMBER_OVERLAP: 完整候選角材正面積相交");
    }
    qsort(p->members,p->count,sizeof p->members[0],wood_flat_rc_column_order);
    return true;
}
#endif
