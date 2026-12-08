/* A1 comparator oracle and ordered public graph transcript. The test driver
 * supplies a private current or withdrawn source.c beside this client. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "source.c"

#define REQUIRE(label,expr) do { if(!(expr)){ \
    fprintf(stderr,"ASSERT:%s line=%d expr=%s\n",label,__LINE__,#expr);return 1;} } while(0)

static bool original_equal(GeoSourceRef a,GeoSourceRef b)
{
    return a.provider==b.provider&&a.key_size==b.key_size&&
        (!a.key_size||!memcmp(a.key,b.key,a.key_size));
}
static int compare_keys(const char *name,GeoSourceRef a,GeoSourceRef b,size_t offset,long position)
{
    bool expected=original_equal(a,b),actual=geo_source_ref_equal(a,b);
    printf("KEY %s providers=%"PRIu32",%"PRIu32" sizes=%zu,%zu offset=%zu position=%ld expected=%d actual=%d\n",
        name,a.provider,b.provider,a.key_size,b.key_size,offset,position,expected,actual);
    if(actual!=expected){
        fprintf(stderr,"ASSERT:R381_KEY_EXACT_BYTES length=%zu offset=%zu position=%ld case=%s\n",
            a.key_size,offset,position,name);return 1;
    }
    return 0;
}
static int keys_case(void)
{
    static const size_t lengths[]={4,5,17,1,3,6,8,12,16,18,32,64,255};
    union { uint64_t align;unsigned char bytes[264]; } left,right;
    const GeoProviderToken providers[]={0,17,29,UINT32_C(0x80000011),UINT32_MAX};
    for(size_t s=0;s<sizeof lengths/sizeof *lengths;++s)for(size_t offset=0;offset<8;++offset){
        size_t n=lengths[s];unsigned char *a=left.bytes+offset,*b=right.bytes+7-offset;
        for(size_t i=0;i<n;++i)a[i]=b[i]=(unsigned char)(i*53+n*7);
        GeoSourceRef x={17,a,n},y={17,b,n};
        if(compare_keys("equal",x,y,offset,-1))return 1;
        for(size_t i=0;i<n;++i)for(unsigned bit=1;bit<=128;bit*=128){
            b[i]^=(unsigned char)bit;
            if(compare_keys("one-byte",x,y,offset,(long)i))return 1;
            b[i]^=(unsigned char)bit;
        }
        /* y retains its address while its contents change, then are restored. */
        b[n/2]^=0x5a;if(compare_keys("same-address-changed",x,y,offset,(long)n/2))return 1;
        b[n/2]^=0x5a;if(compare_keys("same-address-restored",x,y,offset,(long)n/2))return 1;
        for(size_t p=0;p<sizeof providers/sizeof *providers;++p){
            y.provider=providers[p];if(compare_keys("provider",x,y,offset,-1))return 1;
        }
        y.provider=17;y.key_size=n-1;if(compare_keys("size",x,y,offset,-1))return 1;
    }
    GeoSourceRef empty={17,NULL,0},alias={17,left.bytes,0};
    if(compare_keys("zero-null",empty,empty,0,-1)||compare_keys("zero-alias",empty,alias,0,-1))return 1;
    /* These unequal identities must short-circuit without reading NULL keys. */
    if(compare_keys("provider-short-circuit",(GeoSourceRef){17,NULL,17},(GeoSourceRef){29,NULL,17},0,-1)||
       compare_keys("size-short-circuit",(GeoSourceRef){17,NULL,4},(GeoSourceRef){17,NULL,5},0,-1))return 1;
    puts("PASS keys");return 0;
}

enum { REF_COUNT=9 };
static unsigned char graph_keys[REF_COUNT][64];
static GeoSourceRef graph_refs[REF_COUNT];
static unsigned event_count;
static int callback_failed;
typedef struct { int64_t offset;unsigned failures; } ProviderState;

static void print_ref(GeoSourceRef ref)
{
    printf("provider=%"PRIu32" size=%zu key=",ref.provider,ref.key_size);
    for(size_t i=0;i<ref.key_size;++i)printf("%02x",((const unsigned char *)ref.key)[i]);
}
static int ref_number(GeoSourceRef ref)
{
    for(int i=0;i<REF_COUNT;++i)if(original_equal(ref,graph_refs[i]))return i;
    return -1;
}
static bool describe_key(void *opaque,const GeoSourceRef *ref,GeoSourceDescriptor *out)
{
    ProviderState *state=opaque;int number=ref_number(*ref);
    printf("EVENT %u describe offset=%"PRId64" ",++event_count,state->offset);print_ref(*ref);putchar('\n');
    *out=(GeoSourceDescriptor){0};out->kind=GEO_SOURCE_QUANTITY;out->unit=GEO_UNIT_SCALAR;
    out->context=(GeoSourceContext){true,ref->provider,(int)(ref->key_size%3)-1};
    out->retry_failure=number==4;
    return number!=5;
}
static bool evaluate_key(void *opaque,GeoEvalContext *ctx,const GeoSourceRef *ref,GeoSourceValue *out)
{
    ProviderState *state=opaque;int number=ref_number(*ref);
    printf("EVENT %u evaluate offset=%"PRId64" ",++event_count,state->offset);print_ref(*ref);putchar('\n');
    if(number==0){
        size_t hint=0;
        for(int kind=0;kind<3;++kind)for(int repeat=0;repeat<2;++repeat){
            GeoSourceStatus status=geo_eval_depend_hint(ctx,graph_refs[1],(GeoDependencyKind)kind,&hint);
            printf("CALL depend kind=%d repeat=%d status=%d hint=%zu\n",kind,repeat,status,hint);
            if(status!=GEO_SOURCE_OK)callback_failed=1;
        }
        GeoSourceValue value={0};GeoSourceStatus status=geo_eval_source(ctx,graph_refs[3],GEO_DEPENDENCY_VALUE_REQUIRED,&value);
        printf("CALL nested status=%d\n",status);if(status!=GEO_SOURCE_OK)callback_failed=1;
        status=geo_eval_depend(ctx,graph_refs[2],GEO_DEPENDENCY_EVALUATE_BEFORE);
        printf("CALL parent-restored status=%d\n",status);if(status!=GEO_SOURCE_OK)callback_failed=1;
    }else if(number==3){
        GeoSourceValue value={0};GeoSourceStatus status=geo_eval_source(ctx,graph_refs[0],GEO_DEPENDENCY_VALUE_REQUIRED,&value);
        printf("CALL cycle status=%d\n",status);if(status!=GEO_SOURCE_CYCLE)callback_failed=1;
        size_t hint=0;status=geo_eval_depend_hint(ctx,graph_refs[2],GEO_DEPENDENCY_DEFINITION_REQUIRED,&hint);
        printf("CALL child-depend status=%d hint=%zu\n",status,hint);if(status!=GEO_SOURCE_OK)callback_failed=1;
    }
    if(number==4&&!state->failures++){puts("CALL retry-first-failure");return false;}
    *out=(GeoSourceValue){0};out->kind=GEO_SOURCE_QUANTITY;
    int64_t value=state->offset+(int64_t)ref->provider;
    for(size_t i=0;i<ref->key_size;++i)value+=(int64_t)((const unsigned char *)ref->key)[i]*(int64_t)(i+1);
    out->as.quantity=(GeoQuantity){value,(int64_t)ref->key_size+1,GEO_UNIT_SCALAR};return true;
}
static int transcript(GeoEvalContext *ctx,const char *phase)
{
    printf("GRAPH %s candidate=%"PRIu64" revision=%"PRIu64" sealed=%d providers=%zu nodes=%zu edges=%zu\n",
        phase,geo_eval_candidate_id(ctx),geo_eval_base_revision(ctx),geo_eval_is_sealed(ctx),
        geo_eval_provider_count(ctx),geo_eval_node_count(ctx),geo_eval_edge_count(ctx));
    for(size_t i=0;i<geo_eval_provider_count(ctx);++i){
        const GeoSourceProvider *p=geo_eval_provider_at(ctx,i);REQUIRE("R381_GRAPH_PROVIDER_READ",p);
        printf("PROVIDER %zu token=%"PRIu32" namespace=%s implementation=%s\n",i,p->token,p->name_space,p->implementation_fingerprint);
    }
    for(size_t i=0;i<geo_eval_node_count(ctx);++i){
        GeoSourceNodeView n;REQUIRE("R381_GRAPH_NODE_READ",geo_eval_node_at(ctx,i,&n));
        printf("NODE %zu ",i);print_ref(n.source);
        printf(" state=%d status=%d described=%d descriptor=%d,%d,%d,%"PRIu32",%d,%d,%d value=",
            n.state,n.status,n.described,n.descriptor.kind,n.descriptor.unit,n.descriptor.context.has_placement,
            n.descriptor.context.placement,n.descriptor.context.axis,n.descriptor.retry_failure,n.descriptor.context_from_value);
        if(n.value){
            REQUIRE("R381_GRAPH_QUANTITY_VALUE",n.value->kind==GEO_SOURCE_QUANTITY);
            printf("%d,%"PRId64",%"PRId64",%d",n.value->kind,n.value->as.quantity.num,n.value->as.quantity.den,n.value->as.quantity.unit);
        }else printf("none");
        putchar('\n');
    }
    for(size_t i=0;i<geo_eval_edge_count(ctx);++i){
        GeoSourceEdge e;REQUIRE("R381_GRAPH_EDGE_READ",geo_eval_edge_at(ctx,i,&e));
        printf("EDGE %zu consumer=%zu source=%zu kind=%d\n",i,e.consumer,e.source,e.kind);
    }
    return 0;
}
static int register_providers(GeoEvalContext *ctx,ProviderState *state)
{
    GeoSourceProvider providers[]={
        {17,"r381.first","fixture/1",state,describe_key,evaluate_key},
        {29,"r381.second","fixture/1",state,describe_key,evaluate_key},
        {UINT32_C(0x80000011),"r381.high","fixture/1",state,describe_key,evaluate_key}};
    bool ok=geo_eval_register_many(ctx,providers,3);printf("OP register result=%d\n",ok);
    REQUIRE("R381_GRAPH_REGISTER",ok);return 0;
}
static int source_operation(GeoEvalContext *ctx,const char *name,GeoSourceRef ref,GeoSourceStatus expected)
{
    GeoSourceValue value={0};value.kind=GEO_SOURCE_QUANTITY;value.as.quantity=(GeoQuantity){-77,3,GEO_UNIT_LENGTH};
    GeoSourceStatus status=geo_eval_source(ctx,ref,GEO_DEPENDENCY_VALUE_REQUIRED,&value);
    printf("OP %s status=%d value=%d,%"PRId64",%"PRId64",%d\n",name,status,value.kind,value.as.quantity.num,value.as.quantity.den,value.as.quantity.unit);
    REQUIRE("R381_GRAPH_OPERATION_STATUS",status==expected);REQUIRE("R381_GRAPH_CALLBACK_STATUS",!callback_failed);
    if(status!=GEO_SOURCE_OK)REQUIRE("R381_GRAPH_FAILURE_OUTPUT_UNCHANGED",value.kind==GEO_SOURCE_QUANTITY&&value.as.quantity.num==-77&&value.as.quantity.den==3&&value.as.quantity.unit==GEO_UNIT_LENGTH);
    return transcript(ctx,name);
}
static int graph_case(void)
{
    const size_t sizes[REF_COUNT]={4,5,17,32,17,5,0,4,64};
    for(size_t i=0;i<REF_COUNT;++i){
        for(size_t j=0;j<sizes[i];++j)graph_keys[i][j]=(unsigned char)(i*23+j*17+1);
        graph_refs[i]=(GeoSourceRef){i==3||i==5||i==8?29:17,graph_keys[i],sizes[i]};
    }
    memcpy(graph_keys[7],graph_keys[0],4);graph_refs[7].provider=UINT32_C(0x80000011);
    ProviderState state={13,0};GeoEvalContext *ctx=geo_eval_create(381,7);REQUIRE("R381_GRAPH_CREATE",ctx);
    if(register_providers(ctx,&state)||source_operation(ctx,"root",graph_refs[0],GEO_SOURCE_OK))return 1;
    for(size_t i=1;i<REF_COUNT;++i){
        char name[32];snprintf(name,sizeof name,"source-%zu",i);
        if(source_operation(ctx,name,graph_refs[i],i==4?GEO_SOURCE_FAILED:i==5?GEO_SOURCE_MISSING:GEO_SOURCE_OK))return 1;
    }
    if(source_operation(ctx,"retry",graph_refs[4],GEO_SOURCE_OK))return 1;
    size_t hint=1;GeoSourceStatus status=geo_eval_depend_hint(ctx,graph_refs[2],GEO_DEPENDENCY_VALUE_REQUIRED,&hint);
    printf("OP wrong-hint status=%d hint=%zu\n",status,hint);REQUIRE("R381_GRAPH_HINT_STATUS",status==GEO_SOURCE_OK);
    status=geo_eval_depend_hint(ctx,graph_refs[2],GEO_DEPENDENCY_DEFINITION_REQUIRED,&hint);
    printf("OP warm-hint status=%d hint=%zu\n",status,hint);REQUIRE("R381_GRAPH_WARM_STATUS",status==GEO_SOURCE_OK);
    unsigned char alias[17];memcpy(alias,graph_keys[2],17);GeoSourceRef changed={17,alias,17};
    alias[16]^=0x80;status=geo_eval_depend_hint(ctx,changed,GEO_DEPENDENCY_VALUE_REQUIRED,&hint);
    printf("OP same-address-new status=%d hint=%zu\n",status,hint);REQUIRE("R381_GRAPH_CHANGED_HINT",status==GEO_SOURCE_OK);
    alias[16]^=0x80;if(source_operation(ctx,"same-address-old",changed,GEO_SOURCE_OK))return 1;
    status=geo_eval_depend_hint(ctx,(GeoSourceRef){17,NULL,17},GEO_DEPENDENCY_VALUE_REQUIRED,&hint);
    printf("OP invalid-key status=%d hint=%zu\n",status,hint);REQUIRE("R381_GRAPH_INVALID_KEY",status==GEO_SOURCE_INVALID);
    if(transcript(ctx,"failure-prefix"))return 1;
    bool sealed=geo_eval_seal(ctx);printf("OP seal result=%d\n",sealed);REQUIRE("R381_GRAPH_SEAL",sealed);
    status=geo_eval_depend_hint(ctx,graph_refs[2],GEO_DEPENDENCY_VALUE_REQUIRED,&hint);
    printf("OP sealed-hint status=%d hint=%zu\n",status,hint);REQUIRE("R381_GRAPH_SEALED_HINT",status==GEO_SOURCE_INVALID);
    if(source_operation(ctx,"sealed-value",graph_refs[2],GEO_SOURCE_OK)||
       source_operation(ctx,"sealed-missing",(GeoSourceRef){999,NULL,0},GEO_SOURCE_INVALID))return 1;
    bool reset=geo_eval_reset(ctx);printf("OP sealed-reset result=%d\n",reset);REQUIRE("R381_GRAPH_SEALED_RESET",!reset);
    geo_eval_destroy(ctx);state.offset=101;ctx=geo_eval_create(382,8);REQUIRE("R381_GRAPH_SECOND_CONTEXT",ctx);
    if(register_providers(ctx,&state)||source_operation(ctx,"other-context",graph_refs[2],GEO_SOURCE_OK))return 1;
    reset=geo_eval_reset(ctx);printf("OP reset result=%d\n",reset);REQUIRE("R381_GRAPH_RESET",reset);
    if(transcript(ctx,"empty-reset")||register_providers(ctx,&state))return 1;
    status=geo_eval_depend_hint(ctx,graph_refs[0],GEO_DEPENDENCY_VALUE_REQUIRED,&hint);
    printf("OP stale-reset-hint status=%d hint=%zu\n",status,hint);REQUIRE("R381_GRAPH_RESET_HINT",status==GEO_SOURCE_OK&&hint==1);
    if(transcript(ctx,"reset-new-identity"))return 1;
    geo_eval_destroy(ctx);puts("PASS graph");return 0;
}
int main(int argc,char **argv)
{
    if(argc==2&&!strcmp(argv[1],"keys"))return keys_case();
    if(argc==2&&!strcmp(argv[1],"graph"))return graph_case();
    return 2;
}
