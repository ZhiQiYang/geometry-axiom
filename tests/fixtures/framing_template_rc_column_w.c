/* Test-only pure-W probe. The missing-product branch makes T fail a named
 * semantic assertion, not a preprocessor/import error on the old base. */
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "geometry-templates/woodworking/native/flat_ceiling_jig.h"
#if defined(__has_include)
#if __has_include("geometry-templates/woodworking/native/flat_ceiling_rc_column.h")
#include "geometry-templates/woodworking/native/flat_ceiling_rc_column.h"
#endif
#endif
int main(int argc,char **argv)
{
    /* bounds[4] panel[2] gap w h M b starts[2] X n, then n x (id rect[4] panel_cut) */
    int64_t n[16*6+15];if(argc<16)return 2;int count=argc-1;if(count>(int)(sizeof n/sizeof n[0]))return 2;
    for(int i=0;i<count;++i){char *end;errno=0;n[i]=strtoll(argv[i+1],&end,10);if(errno||!argv[i+1][0]||*end)return 2;}
    if(n[14]<0||n[14]>16||count!=15+6*n[14])return 2;
    WoodFlatParameters v={{n[4],n[5]},n[6],n[7],n[8],n[9],(int)n[10],{n[11]!=0,n[12]!=0}};
    WoodFlatPlan p;bool ok=false;memset(&p,0,sizeof p);
#ifdef WOOD_FLAT_RC_COLUMN_POLICY
    static WoodRcInfo info;WoodRcColumn columns[16];
    for(int64_t k=0;k<n[14];++k){const int64_t *c=n+15+6*k;columns[k].id=(uint32_t)c[0];
        for(int e=0;e<4;++e)columns[k].rect[e]=c[1+e];
        columns[k].panel_cut=c[5]!=0;}
    ok=wood_flat_rc_column_build(n,columns,(size_t)n[14],&v,n[13],&p,&info);
    printf("{\"available\":true,\"policy\":\"%s\",\"detail\":%s%s%s,\"issues\":[",WOOD_FLAT_RC_COLUMN_POLICY,
        info.detail?"\"":"",info.detail?info.detail:"null",info.detail?"\"":"");
    for(size_t k=0;k<info.issue_count;++k){const WoodRcIssue *i=&info.issues[k];
        printf("%s{\"detail\":%s%s%s,\"what\":%d,\"column\":%d,\"side\":%d,\"otherKind\":%d,\"other\":%d,\"need\":%" PRId64 ",\"have\":%" PRId64 ",\"rect\":[%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 "]}",
            k?",":"",i->detail?"\"":"",i->detail?i->detail:"null",i->detail?"\"":"",i->what,i->column,i->side,i->other_kind,i->other,i->need,i->have,i->rect[0],i->rect[1],i->rect[2],i->rect[3]);}
    printf("],\"supplied\":%zu,",info.supplied_count);
#else
    (void)v;wood_flat_fail(&p,"UNSUPPORTED_SCOPE","X5_RC_COLUMN_W_NOT_IMPLEMENTED");
    fputs("{\"available\":false,",stdout);
#endif
    printf("\"ok\":%s,\"code\":\"%s\",\"reason\":\"%s\",\"origin\":[%" PRId64 ",%" PRId64 "],\"seams\":[",ok?"true":"false",p.code?p.code:"",p.reason?p.reason:"",p.origin[0],p.origin[1]);
    for(int a=0;a<2;++a){if(a)putchar(',');putchar('[');for(size_t k=0;k<p.seam_count[a];++k)printf("%s%" PRId64,k?",":"",p.seams[a][k]);putchar(']');}
    fputs("],\"marks\":[",stdout);for(size_t k=0;k<p.mark_count;++k)printf("%s%" PRId64,k?",":"",p.marks[k]);fputs("],\"members\":[",stdout);
    for(size_t k=0;k<p.count;++k){const WoodFlatMember *m=&p.members[k];
        printf("%s{\"kind\":%d,\"axis\":%d,\"rect\":[%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 "],\"length\":%" PRId64 ",\"center\":%" PRId64 "}",k?",":"",m->kind,m->axis,m->rect[0],m->rect[1],m->rect[2],m->rect[3],m->rect[m->axis+2]-m->rect[m->axis],m->center);
    }
    fputs("]}\n",stdout);return 0;
}
