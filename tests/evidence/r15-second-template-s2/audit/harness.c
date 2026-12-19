#include "native.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

static int contains(GeoSegment2 s, GeoPoint2 p)
{
    GeoCoord u0=s.start.u<s.end.u?s.start.u:s.end.u;
    GeoCoord u1=s.start.u>s.end.u?s.start.u:s.end.u;
    GeoCoord v0=s.start.v<s.end.v?s.start.v:s.end.v;
    GeoCoord v1=s.start.v>s.end.v?s.start.v:s.end.v;
    return p.u>=u0&&p.u<=u1&&p.v>=v0&&p.v<=v1;
}

int main(void)
{
    static SCResult out,previous;
    unsigned success=0,refused=0;
    GeoFrame frames[]={
        {{0,0,0},{1,0,0},{0,1,0},{0,0,1}},
        {{123,-7,321},{0,-1,0},{0,0,1},{-1,0,0}},
        {{-55,33,12},{-1,0,0},{0,0,-1},{0,-1,0}}
    };
    for(unsigned main_axis=0;main_axis<2;main_axis++)
    for(unsigned reverse=0;reverse<2;reverse++)
    for(unsigned f=0;f<3;f++)
    for(unsigned n=1;n<=80;n++) {
        GeoCoord u0=-81,v0=-139,u1=u0+20+(n*71)%600,v1=v0+25+(n*97)%800;
        GeoPoint2 points[4]={{u0,v0},{u1,v0},{u1,v1},{u0,v1}};
        if(reverse){GeoPoint2 p=points[1];points[1]=points[3];points[3]=p;}
        SCSelectedFace face={{SC_SOURCE_FACE,1,2,3},{ {points,4},NULL,0},frames[f]};
        SCRules rules={{SC_SOURCE_RULES,5,6,7},(SCMainAxis)main_axis,
            1+n%25,1+(n*3)%29,1,1,1+n%5};
        rules.first_across=1+(n*7)%rules.module_across;
        rules.first_along=1+(n*11)%rules.module_along;
        memset(&out,0xA5,sizeof out);previous=out;SCDiagnostic d;
        SCStatus status=sc_layout(&face,&rules,&out,&d);
        if(status!=SC_OK){assert(memcmp(&out,&previous,sizeof out)==0);refused++;continue;}
        success++;assert(out.member_count<=SC_MAX_MEMBERS);
        GeoCoord total=0,bom_total=0;size_t bom_count=0;
        for(size_t i=0;i<out.member_count;i++){
            const SCMember *m=&out.members[i];
            assert(m->span>0&&m->span<=GEO_COORD_LIMIT);total+=m->span;
            GeoCoord du=m->local.end.u-m->local.start.u,dv=m->local.end.v-m->local.start.v;
            assert((du==0)!=(dv==0));assert(du+dv==m->span);
            if(m->role!=SC_PERIMETER){
                assert(m->support_a<out.member_count&&m->support_b<out.member_count);
                assert(m->support_a!=i&&m->support_b!=i);
                assert(contains(out.members[m->support_a].local,m->local.start));
                assert(contains(out.members[m->support_b].local,m->local.end));
            }else assert(m->boundary_edge<4);
            GeoPoint3 start=geo_frame_point(&face.frame,m->local.start.u,m->local.start.v,0);
            GeoPoint3 end=geo_frame_point(&face.frame,m->local.end.u,m->local.end.v,0);
            assert(start.x==m->world.start.x&&start.y==m->world.start.y&&start.z==m->world.start.z);
            assert(end.x==m->world.end.x&&end.y==m->world.end.y&&end.z==m->world.end.z);
        }
        for(size_t i=0;i<out.bom_count;i++){
            const SCBomRow *r=&out.bom[i];size_t actual=0;
            for(size_t j=0;j<out.member_count;j++)actual+=(out.members[j].role==r->role&&out.members[j].span==r->span);
            assert(actual==r->count);assert(r->total_span==r->span*(GeoCoord)r->count);
            bom_count+=r->count;bom_total+=r->total_span;
        }
        assert(bom_count==out.member_count&&bom_total==total&&total==out.total_span);
    }
    GeoPoint2 points[4]={{0,0},{100000000,0},{100000000,100000000},{0,100000000}};
    SCSelectedFace face={{SC_SOURCE_FACE,1,2,3},{{points,4},NULL,0},frames[0]};
    SCRules rules={{SC_SOURCE_RULES,5,6,7},SC_MAIN_U,20000000,20000000,10000000,10000000,UINT_MAX};
    SCDiagnostic d;assert(sc_layout(&face,&rules,&out,&d)==SC_OK);
    assert(out.total_span>GEO_COORD_LIMIT);
    rules.module_across=1;rules.first_across=1;previous=out;
    assert(sc_layout(&face,&rules,&out,&d)==SC_CAPACITY);
    assert(memcmp(&out,&previous,sizeof out)==0&&d.required==99999999);
    printf("INDEPENDENT_NATIVE_AUDIT success=%u rejected=%u bounds=2\n",success,refused);
    return 0;
}
