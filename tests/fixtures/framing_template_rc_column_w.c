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
    int64_t n[17];if(argc!=18)return 2;
    for(int i=0;i<17;++i){char *end;errno=0;n[i]=strtoll(argv[i+1],&end,10);if(errno||!argv[i+1][0]||*end)return 2;}
    WoodFlatParameters v={{n[8],n[9]},n[10],n[11],n[12],n[13],(int)n[14],{n[15]!=0,n[16]!=0}};
    WoodFlatPlan p;bool ok=false;memset(&p,0,sizeof p);
#ifdef WOOD_FLAT_RC_COLUMN_POLICY
    ok=wood_flat_rc_column_build(n,n+4,&v,&p);
    printf("{\"available\":true,\"policy\":\"%s\",",WOOD_FLAT_RC_COLUMN_POLICY);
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
