/* R⟨FT2⟩ independent RC column edge members over the flat-ceiling/2 fixed jig.
 * Pure W policy over explicit integer facts in the board-back frame. The H
 * adapter owns typed sources, the two R41 layers, R41 source keys, the D41
 * obstacle set and whole-World/R43 validation; the G oracle is test-only.
 * flat-ceiling/1, /2 identities, algorithms and order are unchanged. */
#ifndef GEO_WOOD_FLAT_CEILING_RC_COLUMN_H
#define GEO_WOOD_FLAT_CEILING_RC_COLUMN_H
#include "flat_ceiling_jig.h"
#define WOOD_FLAT_RC_COLUMN_POLICY "0d996e5ee5f0ff98faa8d57120bc6a434e122d03948408c08b2d075c642cfe53"
#define WOOD_FLAT_RC_COLUMN_POLICY_DESCRIPTOR "flat-ceiling-rc-column/1;R-FT2-W-C1..W-C8;G-policy-A-fixed-jig;rectangle-zero-or-more-disjoint-independent-columns;explicit-N1-record-per-typed-column;exact-world-aabb;U+X-V+Y-originXY0-normal+Z;timber-layer-positive-volume;timber-width27-min-piece-A;X-not-over-A;four-ordinary-D7-edges-R41-full-source-key;parallel-primary-perpendicular-secondary-between;order-boundary-wall-parallel-perpendicular-mains-secondaries;main-conflict-no-split;edge-no-room-no-share;tangent-zero-area-allowed;short-side-scope;supplied-row-not-replaced-no-move;full-native-and-R43-validation;atomic-new-candidate;no-N1-adoption;no-search-no-rbutt-no-retreat"
#define WOOD_FLAT_RC_COLUMN_SIDE 5 /* parallel to the main axis: primary/2 */
#define WOOD_FLAT_RC_COLUMN_CAP 6  /* perpendicular to the main axis: secondary/3, between the two sides */
#define WOOD_RC_COLUMNS_MAX 16
#define WOOD_RC_ISSUES 32
#define WOOD_RC_SUPPLIED 64
enum {WOOD_RC_ISSUE_MAIN=1,WOOD_RC_ISSUE_EDGE,WOOD_RC_ISSUE_SHORT,WOOD_RC_ISSUE_ROW,WOOD_RC_ISSUE_GAP};
enum {WOOD_RC_OTHER_NONE=0,WOOD_RC_OTHER_WALL,WOOD_RC_OTHER_BOUNDARY,WOOD_RC_OTHER_COLUMN,WOOD_RC_OTHER_EDGE};
typedef struct {uint32_t id;int64_t rect[4];bool panel_cut;} WoodRcColumn;
typedef struct {
    const char *detail;int what;
    int column,side;               /* column index, side 0:u- 1:u+ 2:v- 3:v+ (-1 none) */
    int other_kind,other,other_side;
    int64_t center,rect[4],span[2],blocked[2],need,have;
} WoodRcIssue;
typedef struct {int kind,column,side;int64_t center,rect[4];} WoodRcSupplied;
typedef struct {
    const char *detail;size_t issue_count,supplied_count;WoodRcIssue issues[WOOD_RC_ISSUES];
    WoodRcSupplied supplied[WOOD_RC_SUPPLIED];
    int8_t member_column[WOOD_FLAT_MEMBERS],member_side[WOOD_FLAT_MEMBERS];
} WoodRcInfo;
static const char *const wood_rc_side_names[4]={"u-","u+","v-","v+"};

static bool wood_flat_rc_column_overlap(const int64_t a[4],const int64_t b[4])
{return a[0]<b[2]&&b[0]<a[2]&&a[1]<b[3]&&b[1]<a[3];}
static bool wood_flat_rc_column_touch(const int64_t a[4],const int64_t b[4])
{return a[0]<=b[2]&&b[0]<=a[2]&&a[1]<=b[3]&&b[1]<=a[3];}
static void wood_flat_rc_column_cut(const int64_t a[4],const int64_t b[4],int64_t out[4])
{out[0]=a[0]>b[0]?a[0]:b[0];out[1]=a[1]>b[1]?a[1]:b[1];out[2]=a[2]<b[2]?a[2]:b[2];out[3]=a[3]<b[3]?a[3]:b[3];}
static WoodRcIssue *wood_flat_rc_issue(WoodRcInfo *info,const char *detail,int what,int column,int side)
{
    if(info->issue_count==WOOD_RC_ISSUES)return NULL;
    WoodRcIssue *i=&info->issues[info->issue_count++];memset(i,0,sizeof *i);
    i->detail=detail;i->what=what;i->column=column;i->side=side;i->other=-1;i->other_side=-1;return i;
}
/* The four required edge footprints of one column, in board-back u/v. */
static void wood_flat_rc_column_edges(const int64_t bounds[4],const int64_t c[4],int a,int b,int64_t w,int64_t out[4][4],int kind[4],int side[4])
{
    int64_t r[4][4]={{0}};
    /* parallel to the main axis b: full continuous span between the outer boundaries */
    r[0][a]=c[a]-w;r[0][a+2]=c[a];r[0][b]=bounds[b]+w;r[0][b+2]=bounds[b+2]-w;
    r[1][a]=c[a+2];r[1][a+2]=c[a+2]+w;r[1][b]=bounds[b]+w;r[1][b+2]=bounds[b+2]-w;
    /* perpendicular: between the two parallel edges, over the whole column side */
    r[2][a]=c[a];r[2][a+2]=c[a+2];r[2][b]=c[b]-w;r[2][b+2]=c[b];
    r[3][a]=c[a];r[3][a+2]=c[a+2];r[3][b]=c[b+2];r[3][b+2]=c[b+2]+w;
    memcpy(out,r,sizeof r);
    kind[0]=kind[1]=WOOD_FLAT_RC_COLUMN_SIDE;kind[2]=kind[3]=WOOD_FLAT_RC_COLUMN_CAP;
    side[0]=2*a;side[1]=2*a+1;side[2]=2*b;side[3]=2*b+1;
}
/* Unsupported run along the main axis inside one strip, after all actual rows.
 * column >= 0: the strip runs under a column that does not cut the panel layer;
 * a run over that column's own span is reported against it (B1). */
static bool wood_flat_rc_column_gap(WoodFlatPlan *p,WoodRcInfo *info,int a,int b,
    int64_t lo,int64_t hi,int64_t begin,int64_t end,int64_t maximum,const WoodRcColumn *columns,int column)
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
        if(nearest-cursor>maximum){
            WoodRcIssue *i=wood_flat_rc_issue(info,NULL,WOOD_RC_ISSUE_GAP,-1,-1);
            if(i){i->rect[a]=lo;i->rect[a+2]=hi;i->rect[b]=cursor;i->rect[b+2]=nearest;i->need=maximum;i->have=nearest-cursor;
                if(column>=0&&cursor<columns[column].rect[b+2]&&nearest>columns[column].rect[b])i->column=column;}
            if(i&&i->column>=0)
                return wood_flat_fail(p,"POLICY_RULE_CONFLICT","W-C5: 柱只在角材層、柱下面材連續；柱下無角材的空檔超過固定治具間距上限（M−w）；本版本不以柱底面承接面材，不補副支");
            return wood_flat_fail(p,"POLICY_RULE_CONFLICT","W-C5: 柱邊料已放後，固定治具留下超過間距上限的無支承空檔；首版不自動平移、縮短、拆分或補副支");
        }
        cursor=nearest;
    }
    return true;
}
static int wood_flat_rc_column_edge_order(const WoodRcColumn *columns,int x,int sx,int y,int sy)
{
    if(columns[x].id!=columns[y].id)return columns[x].id<columns[y].id?-1:1;
    return strcmp(wood_rc_side_names[sx],wood_rc_side_names[sy]);
}

/* x_num: the explicit integer X (mm). Returns false with p->code and info->detail. */
static bool wood_flat_rc_column_build(const int64_t bounds[4],const WoodRcColumn *columns,size_t n,
    const WoodFlatParameters *v,int64_t x,WoodFlatPlan *p,WoodRcInfo *info)
{
    memset(info,0,sizeof *info);
    memset(p,0,sizeof *p);
    if(v->width!=27) /* B15: first-version narrower scope */
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_WIDTH: 首版角材寬固定 27 mm；柱邊料 min_piece 等於料寬");
    if(n>WOOD_RC_COLUMNS_MAX)return wood_flat_fail(p,"CAPACITY","I33: 本片每面至多 16 支獨立柱");
    for(size_t k=0;k<n;++k){
        for(int i=0;i<4;++i)if(columns[k].rect[i]<-100000000||columns[k].rect[i]>100000000)
            return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_D1: 柱面座標超出 D1");
        if(columns[k].rect[0]>=columns[k].rect[2]||columns[k].rect[1]>=columns[k].rect[3])
            return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_RECT: 柱必須是正面積矩形");
        /* W-C1: R completely inside F, not touching the outer ring. */
        if(columns[k].rect[0]<=bounds[0]||columns[k].rect[1]<=bounds[1]||columns[k].rect[2]>=bounds[2]||columns[k].rect[3]>=bounds[3])
            return wood_flat_fail(p,"UNSUPPORTED_SCOPE","W-C1: 柱與外環接觸或超出，不是獨立柱；本版本只收單一矩形外環內互離的獨立柱");
        for(size_t q=0;q<k;++q)if(wood_flat_rc_column_touch(columns[k].rect,columns[q].rect)){
            info->detail="COMPOSITE_RC_BOUNDARY";
            WoodRcIssue *i=wood_flat_rc_issue(info,"COMPOSITE_RC_BOUNDARY",WOOD_RC_ISSUE_EDGE,(int)k,-1);
            if(i){i->other_kind=WOOD_RC_OTHER_COLUMN;i->other=(int)q;wood_flat_rc_column_cut(columns[k].rect,columns[q].rect,i->rect);}
            return wood_flat_fail(p,"UNSUPPORTED_SCOPE","W-C1: 柱與柱相接或相交形成混合孔，不是本款獨立柱；不按 bbox 補料");
        }
    }
    if(!wood_flat_jig_build(bounds,v,p))return false;
    int a=1-v->length_axis,b=v->length_axis;
    int64_t w=v->width,lh=w/2,hh=w-lh,gl=v->gap/2,gu=v->gap-gl;
    if(v->maximum<w)return wood_flat_fail(p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_SPACING: 間距上限不得小於角材寬");
    const int64_t gap_limit=v->maximum-w; /* the fixed jig's unsupported-run limit M−w */
    int64_t edges[WOOD_RC_COLUMNS_MAX][4][4];int kinds[4],sides[4];
    for(size_t k=0;k<n;++k)wood_flat_rc_column_edges(bounds,columns[k].rect,a,b,w,edges[k],kinds,sides);

    /* W-C6 first paragraph: positive-area overlap of a required edge band with
     * the outer members, another RC or another column's edge band. Zero-area
     * tangency is not a collision. Mains are W-C4, below. */
    for(size_t k=0;k<n;++k)for(int e=0;e<4;++e){
        const int64_t *r=edges[k][e];
        for(size_t i=0;i<p->count;++i){const WoodFlatMember *m=&p->members[i];
            if((m->kind!=0&&m->kind!=2)||!wood_flat_rc_column_overlap(r,m->rect))continue;
            WoodRcIssue *is=wood_flat_rc_issue(info,"COLUMN_EDGE_NO_ROOM",WOOD_RC_ISSUE_EDGE,(int)k,sides[e]);
            if(is){int axis=m->kind==2?a:b;
                is->other_kind=m->kind==2?WOOD_RC_OTHER_WALL:WOOD_RC_OTHER_BOUNDARY;
                is->other_side=2*axis+(m->rect[axis]>columns[k].rect[axis]);
                is->center=m->center; /* N6: the outer R41 edge this wall/boundary member is at-face to */
                wood_flat_rc_column_cut(r,m->rect,is->rect);is->need=w;
                is->have=is->other_side&1?m->rect[axis]-columns[k].rect[axis+2]:columns[k].rect[axis]-m->rect[axis+2];
                if(is->have<0)is->have=0; /* N1: overlapping the member leaves 0 mm, never a negative width */
                is->span[0]=r[1-axis];is->span[1]=r[1-axis+2];}
        }
        for(size_t q=0;q<n;++q){if(q==k)continue;
            if(wood_flat_rc_column_overlap(r,columns[q].rect)){
                WoodRcIssue *is=wood_flat_rc_issue(info,"COLUMN_EDGE_NO_ROOM",WOOD_RC_ISSUE_EDGE,(int)k,sides[e]);
                if(is){is->other_kind=WOOD_RC_OTHER_COLUMN;is->other=(int)q;wood_flat_rc_column_cut(r,columns[q].rect,is->rect);is->need=w;
                    int axis=sides[e]/2;is->have=sides[e]&1?columns[q].rect[axis]-columns[k].rect[axis+2]:columns[k].rect[axis]-columns[q].rect[axis+2];
                    if(is->have<0)is->have=0; /* N1: offset columns: the other RC lies in the band at the face */
                    is->span[0]=r[1-axis];is->span[1]=r[1-axis+2];}
            }
            if(q<k)for(int f=0;f<4;++f)if(wood_flat_rc_column_overlap(r,edges[q][f])){
                WoodRcIssue *is=wood_flat_rc_issue(info,"COLUMN_EDGE_NO_ROOM",WOOD_RC_ISSUE_EDGE,(int)k,sides[e]);
                if(is){is->other_kind=WOOD_RC_OTHER_EDGE;is->other=(int)q;is->other_side=sides[f];wood_flat_rc_column_cut(r,edges[q][f],is->rect);is->need=2*w;
                    int axis=sides[e]/2;
                    if(sides[e]/2==sides[f]/2&&(sides[e]&1)!=(sides[f]&1))
                        is->have=sides[e]&1?columns[q].rect[axis]-columns[k].rect[axis+2]:columns[k].rect[axis]-columns[q].rect[axis+2];
                    else{is->need=w;is->have=0;}
                    is->span[0]=r[1-axis];is->span[1]=r[1-axis+2];}
            }
        }
    }
    if(info->issue_count){info->detail="COLUMN_EDGE_NO_ROOM";
        return wood_flat_fail(p,"COLUMN_EDGE_NO_ROOM","W-C6: 柱邊料帶與牆邊料、其他柱或其他柱邊料正面積重疊；不共用、不縮料寬、不移柱、不省略一邊");}

    /* W-C6 second paragraph: perpendicular edges are as long as the column side. */
    for(size_t k=0;k<n;++k){int64_t length=columns[k].rect[a+2]-columns[k].rect[a];
        if(length<w){
            WoodRcIssue *is=wood_flat_rc_issue(info,"COLUMN_SHORT_SIDE",WOOD_RC_ISSUE_SHORT,(int)k,sides[2]);
            if(is){memcpy(is->rect,edges[k][2],sizeof is->rect);is->need=w;is->have=length;}
            is=wood_flat_rc_issue(info,"COLUMN_SHORT_SIDE",WOOD_RC_ISSUE_SHORT,(int)k,sides[3]);
            if(is){memcpy(is->rect,edges[k][3],sizeof is->rect);is->need=w;is->have=length;}
        }
    }
    if(info->issue_count){info->detail="COLUMN_SHORT_SIDE";
        return wood_flat_fail(p,"UNSUPPORTED_SCOPE","W-C6: 必要柱邊料實際料長短於 min_piece（料寬）；本版本不以鄰料承接取代四支完整件");}

    /* W-C4: every original continuous main (full J, full width band S) is
     * checked against the column projection and the four edge footprints
     * before any split. Never cut, shorten, end at the column or omit it. */
    for(size_t i=0;i<p->count;++i){const WoodFlatMember *m=&p->members[i];if(m->kind!=1)continue;
        for(size_t k=0;k<n;++k){
            if(wood_flat_rc_column_overlap(m->rect,columns[k].rect)){
                WoodRcIssue *is=wood_flat_rc_issue(info,"RC_COLUMN",WOOD_RC_ISSUE_MAIN,(int)k,-1);
                if(is){is->center=m->center;wood_flat_rc_column_cut(m->rect,columns[k].rect,is->rect);
                    is->span[0]=m->rect[b];is->span[1]=m->rect[b+2];is->blocked[0]=is->rect[b];is->blocked[1]=is->rect[b+2];}
                continue;
            }
            for(int e=0;e<4;++e)if(wood_flat_rc_column_overlap(m->rect,edges[k][e])){
                WoodRcIssue *is=wood_flat_rc_issue(info,"COLUMN_EDGE_MEMBER",WOOD_RC_ISSUE_MAIN,(int)k,sides[e]);
                if(is){is->center=m->center;wood_flat_rc_column_cut(m->rect,edges[k][e],is->rect);
                    is->span[0]=m->rect[b];is->span[1]=m->rect[b+2];is->blocked[0]=is->rect[b];is->blocked[1]=is->rect[b+2];}
            }
        }
    }
    if(info->issue_count){info->detail=info->issues[0].detail;
        return wood_flat_fail(p,"MAIN_COLUMN_CONFLICT","W-C4: 固定排板的連續主支與獨立柱或柱邊料正面積相交；不切成兩段、不在柱面終止、不移柱，請重選起鋪角或板長方向");}

    /* W-C3 order: boundary, wall-parallel, all parallel column edges, all
     * perpendicular column edges (column id, R41 side key), then mains and
     * the R45/fixed-jig secondaries. */
    WoodFlatMember kept[WOOD_FLAT_MEMBERS];size_t count=0,mains=0;WoodFlatMember main_rows[WOOD_FLAT_LINES];
    for(int pass=0;pass<2;++pass)for(size_t i=0;i<p->count;++i){const WoodFlatMember *m=&p->members[i];
        if(m->kind==(pass?2:0)){info->member_column[count]=-1;info->member_side[count]=-1;kept[count++]=*m;}}
    for(size_t i=0;i<p->count;++i)if(p->members[i].kind==1)main_rows[mains++]=p->members[i];
    for(int pass=0;pass<2;++pass){
        int order[WOOD_RC_COLUMNS_MAX*2][2];size_t used=0;
        for(size_t k=0;k<n;++k)for(int e=pass*2;e<pass*2+2;++e){order[used][0]=(int)k;order[used][1]=e;++used;}
        for(size_t i=1;i<used;++i)for(size_t j=i;j&&wood_flat_rc_column_edge_order(columns,order[j][0],sides[order[j][1]],order[j-1][0],sides[order[j-1][1]])<0;--j){
            int t0=order[j][0],t1=order[j][1];order[j][0]=order[j-1][0];order[j][1]=order[j-1][1];order[j-1][0]=t0;order[j-1][1]=t1;}
        for(size_t i=0;i<used;++i){int k=order[i][0],e=order[i][1];const int64_t *r=edges[k][e];
            if(count==WOOD_FLAT_MEMBERS)return wood_flat_fail(p,"CAPACITY","完整骨架超過 512 支容量；未截去任何成員");
            int axis=kinds[e]==WOOD_FLAT_RC_COLUMN_SIDE?b:a;
            info->member_column[count]=(int8_t)k;info->member_side[count]=(int8_t)sides[e];
            kept[count++]=(WoodFlatMember){kinds[e],axis,{r[0],r[1],r[2],r[3]},columns[k].rect[sides[e]/2+2*(sides[e]&1)]};
        }
    }
    for(size_t i=0;i<mains;++i){info->member_column[count]=-1;info->member_side[count]=-1;kept[count++]=main_rows[i];}
    memcpy(p->members,kept,count*sizeof kept[0]);p->count=count;

    /* Strips between all members parallel to the main axis. */
    int64_t strips[WOOD_FLAT_LINES+2*WOOD_RC_COLUMNS_MAX+2][2];size_t strip_count=0;
    for(size_t i=0;i<p->count;++i)if(p->members[i].axis==b){
        strips[strip_count][0]=p->members[i].rect[a];strips[strip_count++][1]=p->members[i].rect[a+2];
    }
    for(size_t i=1;i<strip_count;++i)for(size_t j=i;j&&strips[j][0]<strips[j-1][0];--j){
        int64_t l=strips[j][0],h=strips[j][1];strips[j][0]=strips[j-1][0];strips[j][1]=strips[j-1][1];strips[j-1][0]=l;strips[j-1][1]=h;
    }
    size_t first_row=p->count;
    for(size_t i=0;i+1<strip_count;++i){
        int64_t low=strips[i][1],high=strips[i+1][0];
        if(high-low<w)continue; /* 2026-10-18 general narrow gap: no sliver secondary (W-C5 last sentence) */
        int central=-1;
        for(size_t k=0;k<n;++k)if(low==columns[k].rect[a]&&high==columns[k].rect[a+2])central=(int)k;
        const int64_t *c=central>=0?columns[central].rect:NULL;
        for(int source=0;source<2;++source){
            size_t total=source?p->seam_count[b]:p->mark_count;
            for(size_t k=0;k<total;++k){
                int64_t center=source?p->seams[b][k]:p->marks[k],bottom=center-lh,top=center+hh;
                if(c){
                    if(bottom>=c[b]&&top<=c[b+2])continue; /* row lies on the column itself */
                    int cap=-1;int64_t cl=0,ch=0;
                    if(bottom<c[b]&&top>c[b]-w){cap=2;cl=c[b]-w;ch=c[b];}
                    else if(bottom<c[b+2]+w&&top>c[b+2]){cap=3;cl=c[b+2];ch=c[b+2]+w;}
                    if(cap>=0){
                        /* W-C5 / J8-4A: a perpendicular column edge already there;
                         * not re-placed when its actual footprint fully supplies the
                         * seam's two board edges (X each side) or the jig spacing
                         * (checked below). Never moved, shortened or split. */
                        bool supplied=true;
                        if(source){
                            int64_t need_lo=center-gl-x,need_hi=center+gu+x;
                            if(columns[central].panel_cut){
                                if(cap==2&&need_hi>c[b])need_hi=c[b];
                                if(cap==3&&need_lo<c[b+2])need_lo=c[b+2];
                            }
                            supplied=cl<=need_lo&&ch>=need_hi;
                            if(!supplied){
                                WoodRcIssue *is=wood_flat_rc_issue(info,NULL,WOOD_RC_ISSUE_ROW,central,sides[cap]);
                                if(is){is->center=center;int64_t row[4];row[a]=low;row[a+2]=high;row[b]=bottom;row[b+2]=top;
                                    wood_flat_rc_column_cut(row,edges[central][cap],is->rect);is->span[0]=need_lo;is->span[1]=need_hi;
                                    is->blocked[0]=cl;is->blocked[1]=ch;is->need=x;
                                    int64_t dl=center-gl>=cl&&center-gl<=ch?center-gl-cl:0,dr=center+gu>=cl&&center+gu<=ch?ch-center-gu:0;
                                    is->have=dl<dr?dl:dr;}
                                return wood_flat_fail(p,"POLICY_RULE_CONFLICT","W-C5: 板縫副支與垂直柱邊料相撞，柱邊料足跡未完整供應兩側板邊 X；首版不自動平移、縮短或拆分副支");
                            }
                        }
                        if(info->supplied_count<WOOD_RC_SUPPLIED){WoodRcSupplied *s=&info->supplied[info->supplied_count++];
                            s->kind=source?4:3;s->column=central;s->side=sides[cap];s->center=center;
                            s->rect[a]=low;s->rect[a+2]=high;s->rect[b]=bottom;s->rect[b+2]=top;}
                        continue;
                    }
                }
                if(!wood_flat_add_ab(p,source?4:3,a,a,low,bottom,high,top,center))return false;
                info->member_column[p->count-1]=-1;info->member_side[p->count-1]=-1;
            }
        }
        /* B1 / W-C5 para 2 / W-C3 para 2: a timber-layer-only column leaves the
         * panel continuous beneath it; that board run is checked like any other
         * and the bare RC underside never stands in for timber (W-C5 para 1). */
        if(c&&columns[central].panel_cut){ /* the column cuts the panel: no board under it */
            if(!wood_flat_rc_column_gap(p,info,a,b,low,high,bounds[b]+w,c[b]-w,gap_limit,columns,-1)||
               !wood_flat_rc_column_gap(p,info,a,b,low,high,c[b+2]+w,bounds[b+2]-w,gap_limit,columns,-1))return false;
        }else if(!wood_flat_rc_column_gap(p,info,a,b,low,high,bounds[b]+w,bounds[b+2]-w,gap_limit,columns,central))return false;
    }
    /* Secondaries keep the jig's (kind, rect) order. */
    for(size_t i=first_row+1;i<p->count;++i)for(size_t j=i;j>first_row&&wood_flat_member_order(&p->members[j],&p->members[j-1])<0;--j){
        WoodFlatMember t=p->members[j];p->members[j]=p->members[j-1];p->members[j-1]=t;}
    /* Defensive: the complete candidate never overlaps a column or itself. */
    for(size_t i=0;i<p->count;++i){
        for(size_t k=0;k<n;++k)if(wood_flat_rc_column_overlap(p->members[i].rect,columns[k].rect))
            return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_SOLID: 完整候選與 RC 柱正面積相交");
        for(size_t j=i+1;j<p->count;++j)if(wood_flat_rc_column_overlap(p->members[i].rect,p->members[j].rect))
            return wood_flat_fail(p,"POLICY_RULE_CONFLICT","X5_RC_COLUMN_MEMBER_OVERLAP: 完整候選角材正面積相交");
    }
    return true;
}
#endif
