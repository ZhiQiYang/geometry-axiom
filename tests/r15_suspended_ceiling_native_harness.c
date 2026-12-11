/* Native fixture/transport only. Expected geometry is in the independent
 * Python oracle; this client never calls woodworking or the application. */
#include "../geometry-templates/suspended_ceiling/native.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(condition, message) do { if (!(condition)) { \
    fprintf(stderr, "R15_NATIVE_ASSERT:%s\n", message); return 1; } } while (0)

static void fixture(SCSelectedFace *face, SCRules *rules, GeoPoint2 points[4])
{
    points[0]=(GeoPoint2){0,0}; points[1]=(GeoPoint2){3600,0};
    points[2]=(GeoPoint2){3600,2400}; points[3]=(GeoPoint2){0,2400};
    *face=(SCSelectedFace){{SC_SOURCE_FACE,41,7,9},{{points,4},NULL,0},
        {{0,0,0},{1,0,0},{0,1,0},{0,0,1}}};
    *rules=(SCRules){{SC_SOURCE_RULES,82,13,6},SC_MAIN_V,600,600,600,600,2};
}

static void point2(GeoPoint2 p) { printf("[%" PRId64 ",%" PRId64 "]",p.u,p.v); }
static void point3(GeoPoint3 p) { printf("[%" PRId64 ",%" PRId64 ",%" PRId64 "]",p.x,p.y,p.z); }
static void vector3(GeoVector3 p) { printf("[%" PRId64 ",%" PRId64 ",%" PRId64 "]",p.x,p.y,p.z); }
static void index_or_null(size_t value) { if(value==SC_NO_SUPPORT)fputs("null",stdout);else printf("%zu",value); }
static void source(SCSource s)
{ printf("{\"kind\":%d,\"owner\":%" PRIu64 ",\"id\":%" PRIu64 ",\"revision\":%" PRIu64 "}",(int)s.kind,s.owner,s.id,s.revision); }

static void print_result(const SCResult *r)
{
    printf("{\"schema\":\"%s\",\"face_source\":",SC_NATIVE_SCHEMA); source(r->face_source);
    fputs(",\"rules\":{\"source\":",stdout); source(r->rules.source);
    printf(",\"main_axis\":%d,\"module_across\":%" PRId64 ",\"module_along\":%" PRId64
           ",\"first_across\":%" PRId64 ",\"first_along\":%" PRId64 ",\"main_every\":%u}",
           (int)r->rules.main_axis,r->rules.module_across,r->rules.module_along,
           r->rules.first_across,r->rules.first_along,r->rules.main_every);
    fputs(",\"frame\":{\"origin\":",stdout); point3(r->frame.origin);
    fputs(",\"u\":",stdout); vector3(r->frame.axis_u);
    fputs(",\"v\":",stdout); vector3(r->frame.axis_v);
    fputs(",\"normal\":",stdout); vector3(r->frame.normal);
    fputs("},\"outline\":[",stdout);
    for(size_t i=0;i<4;i++){if(i)putchar(',');point2(r->outline[i]);}
    printf("],\"member_count\":%zu,\"bom_count\":%zu,\"total_span\":%" PRId64 ",\"members\":[",
        r->member_count,r->bom_count,r->total_span);
    for(size_t i=0;i<r->member_count;i++){
        const SCMember *m=&r->members[i]; if(i)putchar(',');
        printf("{\"role\":%d,\"line\":%" PRId64 ",\"bay\":%zu,\"local\":[",(int)m->role,m->line,m->bay);
        point2(m->local.start);putchar(',');point2(m->local.end);
        fputs("],\"world\":[",stdout);point3(m->world.start);putchar(',');point3(m->world.end);
        printf("],\"span\":%" PRId64 ",\"support_a\":",m->span);index_or_null(m->support_a);
        fputs(",\"support_b\":",stdout);index_or_null(m->support_b);
        fputs(",\"boundary_edge\":",stdout);index_or_null(m->boundary_edge);putchar('}');
    }
    fputs("],\"bom\":[",stdout);
    for(size_t i=0;i<r->bom_count;i++){
        const SCBomRow *b=&r->bom[i];if(i)putchar(',');
        printf("{\"role\":%d,\"span\":%" PRId64 ",\"count\":%zu,\"total_span\":%" PRId64 "}",
            (int)b->role,b->span,b->count,b->total_span);
    }
    fputs("]}",stdout);
}

static int emit(int argc,char **argv)
{
    CHECK(argc==17,"harness-arguments");
    GeoPoint2 points[4],ordered[4];SCSelectedFace face;SCRules rules;SCResult out,again;SCDiagnostic d;
    fixture(&face,&rules,points);
    GeoCoord w=strtoll(argv[2],NULL,10),h=strtoll(argv[3],NULL,10);
    GeoCoord u=strtoll(argv[4],NULL,10),v=strtoll(argv[5],NULL,10);
    points[0]=(GeoPoint2){u,v};points[1]=(GeoPoint2){u+w,v};
    points[2]=(GeoPoint2){u+w,v+h};points[3]=(GeoPoint2){u,v+h};
    rules.module_across=strtoll(argv[6],NULL,10);rules.module_along=strtoll(argv[7],NULL,10);
    rules.first_across=strtoll(argv[8],NULL,10);rules.first_along=strtoll(argv[9],NULL,10);
    rules.main_every=(unsigned)strtoul(argv[10],NULL,10);rules.main_axis=(SCMainAxis)atoi(argv[11]);
    if(atoi(argv[12]))face.frame=(GeoFrame){{130,-70,2400},{0,1,0},{-1,0,0},{0,0,1}};
    unsigned shift=(unsigned)atoi(argv[13]);bool reverse=atoi(argv[14])!=0;
    for(unsigned i=0;i<4;i++)ordered[i]=points[(shift+(reverse?4-i:i))%4];
    face.region.outline.v=ordered;
    face.source.revision=strtoull(argv[15],NULL,10);rules.source.revision=strtoull(argv[16],NULL,10);
    SCSelectedFace old_face=face;SCRules old_rules=rules;GeoPoint2 old_points[4];memcpy(old_points,ordered,sizeof ordered);
    memset(&out,0xA5,sizeof out);memset(&again,0x3C,sizeof again);
    SCStatus status=sc_layout(&face,&rules,&out,&d);
    CHECK(status==SC_OK,"valid-layout-rejected");CHECK(d.status==SC_OK,"success-diagnostic");
    CHECK(!memcmp(&face,&old_face,sizeof face)&&!memcmp(&rules,&old_rules,sizeof rules)&&
        !memcmp(ordered,old_points,sizeof ordered),"input-mutated");
    CHECK(sc_layout(&face,&rules,&again,NULL)==SC_OK,"null-diagnostic-rejected");
    CHECK(!memcmp(&out,&again,sizeof out),"nondeterministic-or-uninitialized-result");
    CHECK(!strcmp(sc_status_code(SC_OK),"OK"),"status-code");
    print_result(&out);putchar('\n');return 0;
}

static int ownership(void)
{
    GeoPoint2 points[4];SCSelectedFace face;SCRules rules;SCResult old,snapshot,updated;SCDiagnostic d;
    fixture(&face,&rules,points);CHECK(sc_layout(&face,&rules,&old,&d)==SC_OK,"owned-baseline");
    memcpy(&snapshot,&old,sizeof old);
    points[1].u=4200;points[2].u=4200;face.source.revision=10;face.frame.origin.x=29;
    rules.module_across=700;rules.first_across=350;rules.source.revision=7;
    CHECK(!memcmp(&snapshot,&old,sizeof old),"result-borrows-input");
    CHECK(sc_layout(&face,&rules,&updated,&d)==SC_OK,"owned-recompute");
    CHECK(!memcmp(&snapshot,&old,sizeof old),"prior-result-changed");
    fputs("{\"old\":",stdout);print_result(&old);fputs(",\"new\":",stdout);print_result(&updated);puts("}");return 0;
}

static int reject(const char *name)
{
    GeoPoint2 points[4],special[6]={{0,0},{3600,0},{3600,1200},{1800,1200},{1800,2400},{0,2400}};
    GeoPoint2 hole_points[4]={{900,600},{1200,600},{1200,900},{900,900}};
    GeoLoop2View hole={hole_points,4};SCSelectedFace face;SCRules rules;SCResult out,old;SCDiagnostic d;
    const SCSelectedFace *f=&face;const SCRules *r=&rules;SCResult *o=&out;SCStatus expected=SC_INVALID_RULES;
    fixture(&face,&rules,points);memset(&out,0xA5,sizeof out);memcpy(&old,&out,sizeof out);
    if(!strcmp(name,"null-face")){f=NULL;expected=SC_INVALID_INPUT;}
    else if(!strcmp(name,"null-rules")){r=NULL;expected=SC_INVALID_INPUT;}
    else if(!strcmp(name,"null-output")){o=NULL;expected=SC_INVALID_INPUT;}
    else if(!strcmp(name,"face-kind")){face.source.kind=SC_SOURCE_RULES;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"face-owner")){face.source.owner=0;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"face-id")){face.source.id=0;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"face-revision")){face.source.revision=0;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"rules-kind")){rules.source.kind=SC_SOURCE_FACE;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"rules-owner")){rules.source.owner=0;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"rules-id")){rules.source.id=0;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"rules-revision")){rules.source.revision=0;expected=SC_INVALID_SOURCE;}
    else if(!strcmp(name,"module-across"))rules.module_across=0;
    else if(!strcmp(name,"module-along"))rules.module_along=0;
    else if(!strcmp(name,"negative-module"))rules.module_across=-1;
    else if(!strcmp(name,"module-overflow"))rules.module_along=GEO_COORD_LIMIT+1;
    else if(!strcmp(name,"first-across"))rules.first_across=0;
    else if(!strcmp(name,"first-along"))rules.first_along=0;
    else if(!strcmp(name,"phase-across"))rules.first_across=601;
    else if(!strcmp(name,"phase-along"))rules.first_along=601;
    else if(!strcmp(name,"main-every"))rules.main_every=0;
    else if(!strcmp(name,"main-axis"))rules.main_axis=(SCMainAxis)99;
    else if(!strcmp(name,"concave")){face.region.outline=(GeoLoop2View){special,6};expected=SC_REGION_SCOPE;}
    else if(!strcmp(name,"hole")){face.region.holes=&hole;face.region.hole_count=1;expected=SC_REGION_SCOPE;}
    else if(!strcmp(name,"slanted")){points[2].u=3599;expected=SC_INVALID_REGION;}
    else if(!strcmp(name,"degenerate")){points[2]=points[1];expected=SC_INVALID_REGION;}
    else if(!strcmp(name,"frame")){face.frame.axis_u=(GeoVector3){1,1,0};expected=SC_INVALID_FRAME;}
    else if(!strcmp(name,"world-range")){face.frame.origin.x=GEO_COORD_LIMIT-10;expected=SC_COORDINATE_RANGE;}
    else if(!strcmp(name,"no-main")){points[1].u=100;points[2].u=100;expected=SC_NO_MAIN;}
    else if(!strcmp(name,"line-capacity")){rules.module_across=1;rules.first_across=1;expected=SC_CAPACITY;}
    else if(!strcmp(name,"member-capacity")){rules.module_across=100;rules.module_along=100;rules.first_across=100;rules.first_along=100;expected=SC_CAPACITY;}
    else CHECK(false,"unknown-rejection-case");
    SCSelectedFace saved_face=face;SCRules saved_rules=rules;GeoPoint2 saved_points[4];memcpy(saved_points,points,sizeof points);
    SCStatus status=sc_layout(f,r,o,&d);
    if(status!=expected)fprintf(stderr,"expected=%d actual=%d case=%s\n",(int)expected,(int)status,name);
    CHECK(status==expected,"rejection-status");CHECK(d.status==status,"rejection-diagnostic");
    CHECK(!memcmp(&out,&old,sizeof out),"rejection-published-partial-result");
    CHECK(!memcmp(&face,&saved_face,sizeof face)&&!memcmp(&rules,&saved_rules,sizeof rules)&&
        !memcmp(points,saved_points,sizeof points),"rejection-mutated-input");
    printf("R15_NATIVE_REJECT:%s:%s:unchanged\n",name,sc_status_code(status));return 0;
}

int main(int argc,char **argv)
{
    CHECK(argc>=2,"harness-mode");
    if(!strcmp(argv[1],"emit"))return emit(argc,argv);
    if(!strcmp(argv[1],"ownership"))return ownership();
    if(argc==3&&!strcmp(argv[1],"reject"))return reject(argv[2]);
    CHECK(false,"unknown-harness-mode");
}
