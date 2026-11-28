#include <stdio.h>
#include <inttypes.h>
#include "flat_ceiling_openings.h"

int main(void)
{
    int64_t bounds[4], hole[4], xnum, xden;
    WoodFlatParameters v;
    int s0,s1,kind;
    int n=scanf("%"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64
                " %"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64
                " %d %d %d %d %"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64" %"SCNd64,
                &bounds[0],&bounds[1],&bounds[2],&bounds[3],
                &v.panel[0],&v.panel[1],&v.gap,&v.width,&v.depth,&v.maximum,
                &v.length_axis,&s0,&s1,&kind,&hole[0],&hole[1],&hole[2],&hole[3],&xnum,&xden);
    if(n!=20)return 2;
    v.start_max[0]=s0;v.start_max[1]=s1;
    WoodFlatPlan p={0},old={0};
    bool ok=wood_flat_openings_build(bounds,&v,kind?hole:NULL,kind,xnum,xden,&p);
    bool old_ok=wood_flat_jig_build(bounds,&v,&old);
    printf("{\"ok\":%s,\"code\":\"%s\",\"old_ok\":%s,\"no_hole_memcmp\":%s,\"members\":[",ok?"true":"false",p.code?p.code:"",old_ok?"true":"false",kind==0&&old_ok&&ok&&!memcmp(&p,&old,sizeof p)?"true":"false");
    for(size_t i=0;i<p.count;++i){const WoodFlatMember*m=&p.members[i];
        printf("%s[%d,%d,%"PRId64",%"PRId64",%"PRId64",%"PRId64",%"PRId64"]",i?",":"",m->kind,m->axis,m->rect[0],m->rect[1],m->rect[2],m->rect[3],m->center);
    }
    printf("]}\n");
    return 0;
}
