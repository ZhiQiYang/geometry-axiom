#include "source.h"
#include <stdlib.h>
#include <string.h>

typedef struct GeoSourceEdgeScope GeoSourceEdgeScope;
typedef struct {
    GeoSourceRef source;
    GeoSourceDescriptor descriptor;
    GeoSourceValue value;
    GeoSourceState state;
    GeoSourceStatus status;
    size_t provider;
    size_t edge_consumer;
    unsigned edge_kinds;
    bool described;
    /* Candidate-local provider call frames may prove their own membership;
     * no mark survives the frame that borrowed it. */
    GeoSourceEdgeScope *edge_scope;
    unsigned edge_scope_kinds;
    bool outgoing_seen;
} GeoSourceNode;
struct GeoEvalContext {
    uint64_t candidate_id,base_revision;
    GeoSourceProvider *providers;
    size_t provider_count;
    GeoSourceNode **nodes;
    size_t node_count, node_capacity;
    uint32_t *node_index;
    size_t node_index_capacity;
    size_t node_hint[4096];
    GeoSourceEdge *edges;
    size_t edge_count, edge_capacity;
    uint32_t *edge_index;
    size_t edge_index_capacity;
    size_t active;
    GeoSourceEdgeScope *edge_scope;
    bool edge_index_dirty;
    bool started, sealed;
};
typedef struct {
    size_t source;
    GeoSourceEdgeScope *previous;
    unsigned kinds;
} GeoSourceEdgeUndo;
struct GeoSourceEdgeScope {
    GeoSourceEdgeScope *previous;
    size_t consumer,count,capacity;
    GeoSourceEdgeUndo *undo;
    GeoSourceEdgeUndo inline_undo[4];
    bool complete;
};
/* Only a consumer with no previous outgoing edges starts with an empty set.
 * Nested calls borrow source-node marks and restore them on every return.
 * Retry failures keep their prior public edges and use the complete index. */
static void geo_source_scope_begin(GeoEvalContext *ctx,GeoSourceEdgeScope *scope,size_t consumer)
{
    scope->previous=ctx->edge_scope;scope->consumer=consumer;
    scope->count=0;scope->capacity=sizeof scope->inline_undo/sizeof *scope->inline_undo;
    scope->undo=scope->inline_undo;scope->complete=!ctx->nodes[consumer]->outgoing_seen;
    ctx->edge_scope=scope;
}
static bool geo_source_scope_reserve(GeoSourceEdgeScope *scope)
{
    if(scope->count<scope->capacity)return true;
    if(scope->capacity>SIZE_MAX/2)return false;
    size_t next=scope->capacity*2;
    if(next>SIZE_MAX/sizeof *scope->undo)return false;
    GeoSourceEdgeUndo *grown;
    if(scope->undo==scope->inline_undo){
        grown=malloc(next*sizeof *grown);
        if(grown)memcpy(grown,scope->undo,scope->count*sizeof *grown);
    }else grown=realloc(scope->undo,next*sizeof *grown);
    if(!grown)return false;
    scope->undo=grown;scope->capacity=next;return true;
}
static void geo_source_scope_record(GeoEvalContext *ctx,GeoSourceEdgeScope *scope,size_t source,unsigned kind)
{
    GeoSourceNode *node=ctx->nodes[source];
    if(node->edge_scope==scope){node->edge_scope_kinds|=kind;return;}
    /* Optional storage failure disables this hint, never the successful edge.
     * Unrecorded marks must not be published: unwind still owns its prefix. */
    if(!geo_source_scope_reserve(scope)){scope->complete=false;return;}
    scope->undo[scope->count++]=(GeoSourceEdgeUndo){source,node->edge_scope,node->edge_scope_kinds};
    node->edge_scope=scope;node->edge_scope_kinds=kind;
}
static void geo_source_scope_end(GeoEvalContext *ctx,GeoSourceEdgeScope *scope)
{
    while(scope->count){
        GeoSourceEdgeUndo old=scope->undo[--scope->count];GeoSourceNode *node=ctx->nodes[old.source];
        node->edge_scope=old.previous;node->edge_scope_kinds=old.kinds;
    }
    if(scope->undo!=scope->inline_undo)free(scope->undo);
    ctx->edge_scope=scope->previous;
}
static void geo_source_scope_invalidate(GeoEvalContext *ctx,size_t consumer)
{
    /* Conservative for an out-of-scope write into any live consumer; a
     * partially disabled child must not leave a parent's proof stale. */
    for(GeoSourceEdgeScope *scope=ctx->edge_scope;scope;scope=scope->previous)
        if(scope->consumer==consumer)scope->complete=false;
}
/* 索引只保存插入序號加一，零為空槽；陣列仍是唯一的列舉順序。
 * 可選槽用 32 位序號；超出可表示範圍或配置失敗時退回線性查找，
 * ordered 陣列及其 size_t 身分不變，不新增 CAPACITY/MEMORY 結果。 */
static uint64_t geo_source_hash_size(uint64_t hash,size_t value)
{
    hash^=(uint64_t)value;hash*=UINT64_C(11400714785074694791);
    return hash^(hash>>32);
}
static uint64_t geo_source_node_hash(GeoSourceRef source)
{
    uint64_t hash=geo_source_hash_size(UINT64_C(14695981039346656037),source.provider);
    hash=geo_source_hash_size(hash,source.key_size);
    const unsigned char *key=source.key;size_t i=0;
    /* 雜湊只選記憶體索引槽；身分仍完整比對每個位元組。
     * memcpy 可讀未對齊的鍵；主機端序只影響碰撞排列。 */
    while(source.key_size-i>=sizeof(uint64_t)){
        uint64_t word;memcpy(&word,key+i,sizeof word);
        hash^=word;hash*=UINT64_C(11400714785074694791);hash^=hash>>32;
        i+=sizeof word;
    }
    for(;i<source.key_size;++i){hash^=key[i];hash*=UINT64_C(1099511628211);}
    return hash;
}
static uint64_t geo_source_edge_hash(GeoSourceEdge edge)
{
    uint64_t hash=geo_source_hash_size(UINT64_C(14695981039346656037),edge.consumer);
    hash=geo_source_hash_size(hash,edge.source);
    return geo_source_hash_size(hash,(size_t)edge.kind);
}
inline static bool geo_source_key_equal(const void *a,const void *b,size_t size)
{
    /* Exact short-key identity. memcpy permits unaligned keys without aliasing
     * or reading past their size; integer equality preserves every key bit. */
    if(size==5){
        uint32_t x,y;
        memcpy(&x,a,sizeof x);memcpy(&y,b,sizeof y);
        return !((x^y)|(uint32_t)(((const unsigned char*)a)[4]^((const unsigned char*)b)[4]));
    }
    if(size==4){
        uint32_t x,y;
        memcpy(&x,a,sizeof x);memcpy(&y,b,sizeof y);
        return x==y;
    }
    if(size==17){
        uint64_t x0,x1,y0,y1;
        memcpy(&x0,a,sizeof x0);memcpy(&y0,b,sizeof y0);
        memcpy(&x1,(const unsigned char*)a+8,sizeof x1);
        memcpy(&y1,(const unsigned char*)b+8,sizeof y1);
        return !((x0^y0)|(x1^y1)|
                 (uint64_t)(((const unsigned char*)a)[16]^((const unsigned char*)b)[16]));
    }
    return !memcmp(a,b,size);
}
inline static bool geo_source_ref_equal(GeoSourceRef a,GeoSourceRef b)
{
    return a.provider==b.provider&&a.key_size==b.key_size&&
        (!a.key_size||geo_source_key_equal(a.key,b.key,a.key_size));
}
static bool geo_source_edge_equal(GeoSourceEdge a,GeoSourceEdge b)
{return a.consumer==b.consumer&&a.source==b.source&&a.kind==b.kind;}
static size_t geo_source_find_node(const GeoEvalContext *ctx,GeoSourceRef source,size_t *empty_slot,uint64_t hash)
{
    if(ctx->node_index_capacity){
        size_t mask=ctx->node_index_capacity-1,slot=(size_t)hash&mask;
        while(ctx->node_index[slot]){
            size_t i=ctx->node_index[slot]-1;
            if(geo_source_ref_equal(ctx->nodes[i]->source,source))return i;
            slot=(slot+1)&mask;
        }
        if(empty_slot)*empty_slot=slot;
    }else for(size_t i=0;i<ctx->node_count;++i)
        if(geo_source_ref_equal(ctx->nodes[i]->source,source))return i;
    return SIZE_MAX;
}
static bool geo_source_find_edge(const GeoEvalContext *ctx,GeoSourceEdge edge,size_t *empty_slot)
{
    if(ctx->edge_index_capacity){
        size_t mask=ctx->edge_index_capacity-1,slot=(size_t)geo_source_edge_hash(edge)&mask;
        while(ctx->edge_index[slot]){
            if(geo_source_edge_equal(ctx->edges[ctx->edge_index[slot]-1],edge))return true;
            slot=(slot+1)&mask;
        }
        *empty_slot=slot;
    }else for(size_t i=0;i<ctx->edge_count;++i)
        if(geo_source_edge_equal(ctx->edges[i],edge))return true;
    return false;
}
/* 負載最多一半；新表建好才換入。失敗後舊表不完整，須改走線性搜尋。 */
static void geo_source_index_append_at(GeoEvalContext *ctx,bool nodes,size_t empty_slot)
{
    uint32_t **table=nodes?&ctx->node_index:&ctx->edge_index;
    size_t *capacity=nodes?&ctx->node_index_capacity:&ctx->edge_index_capacity;
    size_t count=nodes?ctx->node_count:ctx->edge_count,first=count-1;
    if(count>UINT32_MAX)goto fallback;
    if(count>*capacity/2){
        size_t next=*capacity?*capacity:16;
        while(count>next/2){if(next>SIZE_MAX/2)goto fallback;next*=2;}
        if(next>SIZE_MAX/sizeof **table)goto fallback;
        uint32_t *fresh=calloc(next,sizeof *fresh);
        if(!fresh)goto fallback;
        free(*table);*table=fresh;*capacity=next;first=0;
    }else if(empty_slot!=SIZE_MAX&&empty_slot<*capacity){
        /* 身分查找已走到這個空槽；期間僅有必要的 node/key/array 配置，
         * 沒有 provider 回呼或索引改動。原序號守門先跑，擴表仍重建全表。 */
        if(!(*table)[empty_slot]){
            (*table)[empty_slot]=(uint32_t)count;return;
        }
    }
    for(size_t i=first;i<count;++i){
        uint64_t hash=nodes?geo_source_node_hash(ctx->nodes[i]->source):geo_source_edge_hash(ctx->edges[i]);
        size_t mask=*capacity-1,slot=(size_t)hash&mask;
        while((*table)[slot])slot=(slot+1)&mask;
        (*table)[slot]=(uint32_t)(i+1);
    }
    return;
fallback:
    free(*table);*table=NULL;*capacity=0;
}
/* 保留一般追加入口；沒有已驗空槽的邊及測試仍走原探測／降級。 */
static void geo_source_index_append(GeoEvalContext *ctx,bool nodes)
{geo_source_index_append_at(ctx,nodes,SIZE_MAX);}
/* Scoped appends leave the public array authoritative. Rebuild the optional
 * table only when a general lookup/insertion needs its complete prefix. */
static void geo_source_edge_index_complete(GeoEvalContext *ctx)
{
    if(!ctx->edge_index_dirty)return;
    free(ctx->edge_index);ctx->edge_index=NULL;ctx->edge_index_capacity=0;
    if(ctx->edge_count)geo_source_index_append(ctx,false);
    ctx->edge_index_dirty=false;
}
static void *geo_source_grow(void *data,size_t count,size_t *capacity,size_t item_size)
{
    if(count<*capacity)return data;
    size_t limit=SIZE_MAX/item_size,next=*capacity?*capacity:8;
    if(next<=limit/2)next*=2;else next=limit;
    if(next>limit)next=limit;
    void *grown=realloc(data,next*item_size);
    /* 倍增失敗仍重試舊實作需要的大小，不擴大 MEMORY 的條件。 */
    if(!grown&&next!=count+1){next=count+1;grown=realloc(data,next*item_size);}
    if(grown)*capacity=next;
    return grown;
}
static char *geo_source_copy_text(const char *text)
{
    if(!text||!*text)return NULL;
    size_t length=strlen(text);char *copy=malloc(length+1);
    if(copy)memcpy(copy,text,length+1);return copy;
}
GeoEvalContext *geo_eval_create(uint64_t candidate_id,uint64_t base_revision)
{
    GeoEvalContext *ctx=calloc(1,sizeof *ctx);
    if(ctx){ctx->candidate_id=candidate_id;ctx->base_revision=base_revision;ctx->active=SIZE_MAX;}
    return ctx;
}
static void geo_eval_clear(GeoEvalContext *ctx)
{
    for(size_t i=0;i<ctx->provider_count;++i){free((void *)ctx->providers[i].name_space);free((void *)ctx->providers[i].implementation_fingerprint);}
    for(size_t i=0;i<ctx->node_count;++i){free((void *)ctx->nodes[i]->source.key);free(ctx->nodes[i]);}
    free(ctx->providers);free(ctx->nodes);free(ctx->edges);
    free(ctx->node_index);free(ctx->edge_index);
    ctx->providers=NULL;ctx->nodes=NULL;ctx->edges=NULL;
    ctx->node_index=NULL;ctx->edge_index=NULL;
    memset(ctx->node_hint,0,sizeof ctx->node_hint);
    ctx->provider_count=ctx->node_count=ctx->edge_count=0;
    ctx->node_capacity=ctx->edge_capacity=ctx->node_index_capacity=ctx->edge_index_capacity=0;
    ctx->active=SIZE_MAX;ctx->started=false;ctx->sealed=false;
    ctx->edge_scope=NULL;ctx->edge_index_dirty=false;
}
void geo_eval_destroy(GeoEvalContext *ctx)
{if(ctx){geo_eval_clear(ctx);free(ctx);}}
bool geo_eval_register(GeoEvalContext *ctx,const GeoSourceProvider *provider)
{return geo_eval_register_many(ctx,provider,1);}
bool geo_eval_register_many(GeoEvalContext *ctx,const GeoSourceProvider *providers,size_t count)
{
    if(!ctx||ctx->started||ctx->sealed||!providers||!count||count>SIZE_MAX/sizeof *providers-ctx->provider_count)return false;
    for(size_t n=0;n<count;++n){const GeoSourceProvider *p=&providers[n];
        if(!p->describe||!p->evaluate||!p->name_space||!*p->name_space||!p->implementation_fingerprint||!*p->implementation_fingerprint)return false;
        for(size_t i=0;i<ctx->provider_count;++i)
            if(ctx->providers[i].token==p->token||!strcmp(ctx->providers[i].name_space,p->name_space))return false;
        for(size_t i=0;i<n;++i)
            if(providers[i].token==p->token||!strcmp(providers[i].name_space,p->name_space))return false;
    }
    GeoSourceProvider *next=calloc(ctx->provider_count+count,sizeof *next);if(!next)return false;
    if(ctx->provider_count)memcpy(next,ctx->providers,ctx->provider_count*sizeof *next);
    for(size_t n=0;n<count;++n){GeoSourceProvider *p=&next[ctx->provider_count+n];*p=providers[n];
        p->name_space=geo_source_copy_text(providers[n].name_space);
        p->implementation_fingerprint=geo_source_copy_text(providers[n].implementation_fingerprint);
        if(!p->name_space||!p->implementation_fingerprint){
            for(size_t i=0;i<=n;++i){free((void *)next[ctx->provider_count+i].name_space);free((void *)next[ctx->provider_count+i].implementation_fingerprint);}
            free(next);return false;
        }
    }
    free(ctx->providers);ctx->providers=next;ctx->provider_count+=count;return true;
}
uint64_t geo_eval_candidate_id(const GeoEvalContext *ctx){return ctx?ctx->candidate_id:0;}
uint64_t geo_eval_base_revision(const GeoEvalContext *ctx){return ctx?ctx->base_revision:0;}
size_t geo_eval_provider_count(const GeoEvalContext *ctx){return ctx?ctx->provider_count:0;}
const GeoSourceProvider *geo_eval_provider_at(const GeoEvalContext *ctx,size_t i){return ctx&&i<ctx->provider_count?&ctx->providers[i]:NULL;}
static GeoSourceStatus geo_source_node(GeoEvalContext *ctx,GeoSourceRef source,size_t *index)
{
    if(!ctx||!index||(source.key_size&&!source.key))return GEO_SOURCE_INVALID;
    ctx->started=true;
    /* 僅以完整 hash 選既有提示槽；命中仍比對 provider、大小與全部鍵。
     * 同次 miss 將 hash 傳入原查找，不再重算；不跨呼叫借用 caller key。 */
    uint64_t hash=geo_source_node_hash(source);
    size_t slot=(size_t)hash&(sizeof ctx->node_hint/sizeof *ctx->node_hint-1);
    size_t hint=ctx->node_hint[slot];
    if(hint&&hint<=ctx->node_count&&geo_source_ref_equal(ctx->nodes[hint-1]->source,source)){
        *index=hint-1;return GEO_SOURCE_OK;
    }
    size_t empty_slot=SIZE_MAX;
    size_t found=geo_source_find_node(ctx,source,&empty_slot,hash);
    if(found!=SIZE_MAX){ctx->node_hint[slot]=found+1;*index=found;return GEO_SOURCE_OK;}
    size_t provider=0;while(provider<ctx->provider_count&&ctx->providers[provider].token!=source.provider)++provider;
    if(provider==ctx->provider_count)return GEO_SOURCE_MISSING;
    if(ctx->node_count==SIZE_MAX/sizeof *ctx->nodes)return GEO_SOURCE_MEMORY;
    GeoSourceNode *node=calloc(1,sizeof *node);
    if(!node)return GEO_SOURCE_MEMORY;
    if(source.key_size){void *key=malloc(source.key_size);if(!key){free(node);return GEO_SOURCE_MEMORY;}memcpy(key,source.key,source.key_size);source.key=key;}
    else source.key=NULL;
    GeoSourceNode **next=geo_source_grow(ctx->nodes,ctx->node_count,&ctx->node_capacity,sizeof *next);
    if(!next){free((void *)source.key);free(node);return GEO_SOURCE_MEMORY;}
    ctx->nodes=next;node->source=source;node->provider=provider;node->status=GEO_SOURCE_OK;
    *index=ctx->node_count;next[ctx->node_count++]=node;
    geo_source_index_append_at(ctx,true,empty_slot);ctx->node_hint[slot]=*index+1;return GEO_SOURCE_OK;
}
static GeoSourceStatus geo_source_edge(GeoEvalContext *ctx,size_t source,GeoDependencyKind kind)
{
    if(kind<GEO_DEPENDENCY_VALUE_REQUIRED||kind>GEO_DEPENDENCY_EVALUATE_BEFORE)return GEO_SOURCE_INVALID;
    if(ctx->active==SIZE_MAX)return GEO_SOURCE_OK;
    GeoSourceEdge edge={ctx->active,source,kind};
    GeoSourceNode *node=ctx->nodes[source];
    unsigned kind_bit=1u<<(unsigned)kind;
    size_t empty_slot=SIZE_MAX;
    GeoSourceEdgeScope *scope=ctx->edge_scope;
    bool scoped=scope&&scope->consumer==ctx->active&&scope->complete;
    if(scoped&&node->edge_scope==scope&&(node->edge_scope_kinds&kind_bit))return GEO_SOURCE_OK;
    /* 每個 source 只記已成功追加的最大 consumer 及其 kind。
     * 更大的 consumer 尚無邊；同一個 consumer 可直接判斷 kind；
     * 巢狀回呼返回較早 consumer 時仍由完整索引判斷，不省略任何邊。 */
    if(!scoped){
        if(node->edge_kinds&&ctx->active<node->edge_consumer){
            geo_source_edge_index_complete(ctx);
            if(geo_source_find_edge(ctx,edge,&empty_slot))return GEO_SOURCE_OK;
        }else if(node->edge_kinds&&ctx->active==node->edge_consumer&&
                 (node->edge_kinds&kind_bit))return GEO_SOURCE_OK;
    }
    if(ctx->edge_count==SIZE_MAX/sizeof *ctx->edges)return GEO_SOURCE_MEMORY;
    GeoSourceEdge *next=geo_source_grow(ctx->edges,ctx->edge_count,&ctx->edge_capacity,sizeof *next);
    if(!next)return GEO_SOURCE_MEMORY;
    ctx->edges=next;next[ctx->edge_count++]=edge;
    /* 查找已取得空槽；兩步間只有 edges 配置，不會改動索引或呼叫 provider。
     * 不需擴表時直接寫入同槽，避免對新邊再雜湊與探測一次。
     * 無索引、擴表及配置失敗的降級仍由原路徑處理。 */
    ctx->nodes[ctx->active]->outgoing_seen=true;
    if(scoped){
        if(!ctx->edge_index_dirty){
            free(ctx->edge_index);ctx->edge_index=NULL;ctx->edge_index_capacity=0;
        }
        ctx->edge_index_dirty=true;
        geo_source_scope_record(ctx,scope,source,kind_bit);
    }else{
        geo_source_scope_invalidate(ctx,ctx->active);
        if(ctx->edge_index_dirty)geo_source_edge_index_complete(ctx);
        else if(empty_slot!=SIZE_MAX&&ctx->edge_count<=UINT32_MAX&&ctx->edge_count<=ctx->edge_index_capacity/2)
            ctx->edge_index[empty_slot]=(uint32_t)ctx->edge_count;
        else geo_source_index_append_at(ctx,false,empty_slot);
    }
    /* 必須晚於必要的 edges 配置／追加；MEMORY 不能留下不存在的邊提示。 */
    if(!node->edge_kinds||ctx->active>node->edge_consumer){
        node->edge_consumer=ctx->active;node->edge_kinds=kind_bit;
    }else if(ctx->active==node->edge_consumer)node->edge_kinds|=kind_bit;
    return GEO_SOURCE_OK;
}
static bool geo_source_descriptor_valid(const GeoSourceDescriptor *d)
{
    return d->kind>=GEO_SOURCE_QUANTITY&&d->kind<=GEO_SOURCE_DEFINITION&&
        (d->unit==GEO_UNIT_SCALAR||d->unit==GEO_UNIT_LENGTH)&&
        d->context.axis>=-1&&d->context.axis<=2&&
        (!d->context_from_value||d->kind==GEO_SOURCE_AXIS_POSITION);
}
static bool geo_source_context_equal(GeoSourceContext a,GeoSourceContext b)
{
    return a.has_placement==b.has_placement&&a.axis==b.axis&&(!a.has_placement||a.placement==b.placement);
}
static bool geo_source_value_matches(const GeoSourceDescriptor *d,const GeoSourceValue *v)
{
    if(v->kind!=d->kind)return false;
    if(v->kind==GEO_SOURCE_QUANTITY)return v->as.quantity.den>0&&v->as.quantity.unit==d->unit;
    if(v->kind==GEO_SOURCE_AXIS_POSITION)return d->context_from_value?
        v->as.position.context.axis>=0&&v->as.position.context.axis<=2:
        geo_source_context_equal(d->context,v->as.position.context);
    if(v->kind==GEO_SOURCE_REGION_SET)return !v->as.regions.count||v->as.regions.regions!=NULL;
    if(v->kind==GEO_SOURCE_FEATURE)return !v->as.feature.key_size||v->as.feature.key!=NULL;
    if(v->kind==GEO_SOURCE_DEFINITION)return v->as.definition.schema&&*v->as.definition.schema&&
        (!v->as.definition.content_size||v->as.definition.content!=NULL);
    return true;
}
GeoSourceStatus geo_eval_describe(GeoEvalContext *ctx,GeoSourceRef source,GeoSourceDescriptor *out)
{
    if(!ctx||!out||(source.key_size&&!source.key))return GEO_SOURCE_INVALID;
    size_t index=0;
    if(ctx->sealed){
        index=geo_source_find_node(ctx,source,NULL,geo_source_node_hash(source));
        if(index==SIZE_MAX||!ctx->nodes[index]->described)return GEO_SOURCE_INVALID;
    }else{
        GeoSourceStatus status=geo_source_node(ctx,source,&index);
        if(status!=GEO_SOURCE_OK)return status;
    }
    GeoSourceNode *node=ctx->nodes[index];
    if(!node->described){
        GeoSourceProvider *provider=&ctx->providers[node->provider];
        GeoSourceDescriptor descriptor={0};
        if(!provider->describe(provider->candidate_state,&node->source,&descriptor))return GEO_SOURCE_MISSING;
        if(!geo_source_descriptor_valid(&descriptor))return GEO_SOURCE_INVALID;
        node->descriptor=descriptor;node->described=true;
    }
    if(!geo_source_descriptor_valid(&node->descriptor))return GEO_SOURCE_INVALID;
    *out=node->descriptor;return GEO_SOURCE_OK;
}
GeoSourceStatus geo_eval_depend(GeoEvalContext *ctx,GeoSourceRef source,GeoDependencyKind kind)
{
    if(ctx&&ctx->sealed)return GEO_SOURCE_INVALID;
    size_t index;GeoSourceStatus result=geo_source_node(ctx,source,&index);
    if(result!=GEO_SOURCE_OK)return result;
    return geo_source_edge(ctx,index,kind);
}
GeoSourceStatus geo_eval_depend_hint(GeoEvalContext *ctx,GeoSourceRef source,GeoDependencyKind kind,size_t *hint)
{
    if(!hint)return geo_eval_depend(ctx,source,kind);
    if(!ctx||ctx->sealed||(source.key_size&&!source.key))return GEO_SOURCE_INVALID;
    size_t index=*hint;
    if(index&&index<=ctx->node_count&&geo_source_ref_equal(ctx->nodes[index-1]->source,source))
        return geo_source_edge(ctx,index-1,kind);
    GeoSourceStatus result=geo_source_node(ctx,source,&index);
    if(result!=GEO_SOURCE_OK)return result;
    result=geo_source_edge(ctx,index,kind);
    if(result==GEO_SOURCE_OK)*hint=index+1;
    return result;
}
GeoSourceStatus geo_eval_source(GeoEvalContext *ctx,GeoSourceRef source,GeoDependencyKind kind,GeoSourceValue *out)
{
    if(!out)return GEO_SOURCE_INVALID;
    if(ctx&&ctx->sealed){
        if((source.key_size&&!source.key)||kind<GEO_DEPENDENCY_VALUE_REQUIRED||kind>GEO_DEPENDENCY_EVALUATE_BEFORE)return GEO_SOURCE_INVALID;
        size_t i=geo_source_find_node(ctx,source,NULL,geo_source_node_hash(source));
        if(i==SIZE_MAX||ctx->nodes[i]->state!=GEO_NODE_VALID)return GEO_SOURCE_INVALID;
        *out=ctx->nodes[i]->value;return GEO_SOURCE_OK;
    }
    size_t index;GeoSourceStatus result=geo_source_node(ctx,source,&index);
    if(result!=GEO_SOURCE_OK)return result;
    result=geo_source_edge(ctx,index,kind);if(result!=GEO_SOURCE_OK)return result;
    GeoSourceNode *node=ctx->nodes[index];
    if(node->state==GEO_NODE_ACTIVE)return GEO_SOURCE_CYCLE;
    if(node->state==GEO_NODE_VALID){*out=node->value;return GEO_SOURCE_OK;}
    if(node->state==GEO_NODE_FAILED&&(!node->described||!node->descriptor.retry_failure))return node->status;
    GeoSourceProvider *provider=&ctx->providers[node->provider];
    if(!node->described){
        node->described=provider->describe(provider->candidate_state,&node->source,&node->descriptor);
        if(!node->described||!geo_source_descriptor_valid(&node->descriptor)){
            node->state=GEO_NODE_FAILED;node->status=node->described?GEO_SOURCE_INVALID:GEO_SOURCE_MISSING;return node->status;}
    }
    if(!geo_source_descriptor_valid(&node->descriptor))return GEO_SOURCE_INVALID;
    size_t previous=ctx->active;ctx->active=index;node->state=GEO_NODE_ACTIVE;
    GeoSourceEdgeScope scope;geo_source_scope_begin(ctx,&scope,index);
    GeoSourceValue value={0};bool ok=provider->evaluate(provider->candidate_state,ctx,&node->source,&value);
    geo_source_scope_end(ctx,&scope);
    ctx->active=previous;node->state=GEO_NODE_FAILED;node->status=GEO_SOURCE_FAILED;
    if(!ok)return node->status;
    if(!geo_source_value_matches(&node->descriptor,&value)){node->status=GEO_SOURCE_INVALID;return node->status;}
    if(node->descriptor.context_from_value){node->descriptor.context=value.as.position.context;node->descriptor.context_from_value=false;}
    node->value=value;node->state=GEO_NODE_VALID;node->status=GEO_SOURCE_OK;
    *out=node->value;return GEO_SOURCE_OK;
}
size_t geo_eval_node_count(const GeoEvalContext *ctx){return ctx?ctx->node_count:0;}
bool geo_eval_node_at(const GeoEvalContext *ctx,size_t i,GeoSourceNodeView *out)
{
    if(!ctx||i>=ctx->node_count||!out)return false;
    const GeoSourceNode *node=ctx->nodes[i];
    *out=(GeoSourceNodeView){node->source,node->descriptor,node->state,node->status,node->state==GEO_NODE_VALID?&node->value:NULL,node->described};return true;
}
size_t geo_eval_edge_count(const GeoEvalContext *ctx){return ctx?ctx->edge_count:0;}
bool geo_eval_edge_at(const GeoEvalContext *ctx,size_t i,GeoSourceEdge *out)
{if(!ctx||i>=ctx->edge_count||!out)return false;*out=ctx->edges[i];return true;}
bool geo_eval_seal(GeoEvalContext *ctx)
{
    if(!ctx)return false;
    for(size_t i=0;i<ctx->node_count;++i)if(ctx->nodes[i]->state==GEO_NODE_ACTIVE)return false;
    ctx->sealed=true;ctx->started=true;return true;
}
bool geo_eval_is_sealed(const GeoEvalContext *ctx){return ctx&&ctx->sealed;}
bool geo_eval_reset(GeoEvalContext *ctx)
{
    if(!ctx||ctx->sealed||ctx->active!=SIZE_MAX)return false;
    geo_eval_clear(ctx);return true;
}
