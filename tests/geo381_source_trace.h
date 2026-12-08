/* Test-only complete source-graph transcript. Include in a private source.c
 * after GeoEvalContext is defined. In the private product harness, call at the
 * START of reference_sources_dispose when ctx->sources is non-NULL, before any
 * provider owner is released. geo_eval_clear is too late for borrowed graphs:
 * their provider-owned values may already be freed. Never include this in the
 * product; partial registration and failed graphs retain their full transcript.
 *
 * Format: each observation starts with the NUL-terminated magic below; all
 * scalars are eight-byte little-endian integers (signed values modulo 2^64).
 * Blobs carry length and a non-NULL flag, followed by the exact bytes. Strings
 * use the same encoding, without their terminator. No pointer or padding bytes
 * are emitted. Nodes and edges retain their public ordinal order. Geometry
 * views contain coordinates only; definition/feature bytes retain any encoded
 * fixity, source identity or other provider metadata without decoding it.
 *
 * Each process/run must receive its own initially absent trace path. This is
 * a correctness instrument, never a performance measurement instrument. */
#ifndef GEO381_SOURCE_TRACE_H
#define GEO381_SOURCE_TRACE_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static void geo381_trace_fail(const char *reason)
{fprintf(stderr,"GEO381_GRAPH_TRACE_ERROR:%s\n",reason);exit(2);}
static void geo381_trace_u64(FILE *out,uint64_t value)
{
    unsigned char bytes[8];
    for(unsigned i=0;i<8;++i)bytes[i]=(unsigned char)(value>>(i*8));
    if(fwrite(bytes,1,sizeof bytes,out)!=sizeof bytes)geo381_trace_fail("write");
}
static void geo381_trace_blob(FILE *out,const void *data,size_t size)
{
    geo381_trace_u64(out,(uint64_t)size);geo381_trace_u64(out,data!=NULL);
    if(size&&!data)geo381_trace_fail("missing-blob");
    if(size&&fwrite(data,1,size,out)!=size)geo381_trace_fail("write-blob");
}
static void geo381_trace_text(FILE *out,const char *text)
{geo381_trace_blob(out,text,text?strlen(text):0);}
static void geo381_trace_xyz(FILE *out,GeoCoord x,GeoCoord y,GeoCoord z)
{
    geo381_trace_u64(out,(uint64_t)x);geo381_trace_u64(out,(uint64_t)y);
    geo381_trace_u64(out,(uint64_t)z);
}
static void geo381_trace_frame(FILE *out,const GeoFrame *frame)
{
    geo381_trace_xyz(out,frame->origin.x,frame->origin.y,frame->origin.z);
    geo381_trace_xyz(out,frame->axis_u.x,frame->axis_u.y,frame->axis_u.z);
    geo381_trace_xyz(out,frame->axis_v.x,frame->axis_v.y,frame->axis_v.z);
    geo381_trace_xyz(out,frame->normal.x,frame->normal.y,frame->normal.z);
}
static void geo381_trace_source_context(FILE *out,GeoSourceContext context)
{
    geo381_trace_u64(out,context.has_placement);
    geo381_trace_u64(out,context.placement);
    geo381_trace_u64(out,(uint64_t)(int64_t)context.axis);
}
static void geo381_trace_loop(FILE *out,GeoLoop2View loop)
{
    geo381_trace_u64(out,loop.count);geo381_trace_u64(out,loop.v!=NULL);
    if(loop.count&&!loop.v)geo381_trace_fail("missing-loop");
    for(size_t i=0;i<loop.count;++i){
        geo381_trace_u64(out,(uint64_t)loop.v[i].u);
        geo381_trace_u64(out,(uint64_t)loop.v[i].v);
    }
}
static void geo381_trace_value(FILE *out,const GeoSourceValue *value)
{
    geo381_trace_u64(out,value!=NULL);if(!value)return;
    geo381_trace_u64(out,value->kind);
    switch(value->kind){
    case GEO_SOURCE_QUANTITY:
        geo381_trace_u64(out,(uint64_t)value->as.quantity.num);
        geo381_trace_u64(out,(uint64_t)value->as.quantity.den);
        geo381_trace_u64(out,value->as.quantity.unit);break;
    case GEO_SOURCE_AXIS_POSITION:
        geo381_trace_u64(out,(uint64_t)value->as.position.coordinate);
        geo381_trace_source_context(out,value->as.position.context);break;
    case GEO_SOURCE_FRAME:geo381_trace_frame(out,&value->as.frame);break;
    case GEO_SOURCE_REGION_SET:{
        const GeoRegionSetView *set=&value->as.regions;
        geo381_trace_u64(out,set->count);geo381_trace_u64(out,set->regions!=NULL);
        if(set->count&&!set->regions)geo381_trace_fail("missing-regions");
        for(size_t i=0;i<set->count;++i){const GeoRegionView *region=&set->regions[i];
            geo381_trace_loop(out,region->outline);
            geo381_trace_u64(out,region->hole_count);
            geo381_trace_u64(out,region->holes!=NULL);
            if(region->hole_count&&!region->holes)geo381_trace_fail("missing-holes");
            for(size_t j=0;j<region->hole_count;++j)geo381_trace_loop(out,region->holes[j]);
        }
        break;}
    case GEO_SOURCE_BOX:
        geo381_trace_frame(out,&value->as.box.frame);
        for(unsigned i=0;i<3;++i)geo381_trace_u64(out,(uint64_t)value->as.box.extent[i]);
        break;
    case GEO_SOURCE_FEATURE:{
        const GeoFeatureValue *feature=&value->as.feature;
        geo381_trace_blob(out,feature->key,feature->key_size);
        geo381_trace_xyz(out,feature->segment.start.x,feature->segment.start.y,feature->segment.start.z);
        geo381_trace_xyz(out,feature->segment.end.x,feature->segment.end.y,feature->segment.end.z);
        break;}
    case GEO_SOURCE_DEFINITION:
        geo381_trace_text(out,value->as.definition.schema);
        geo381_trace_blob(out,value->as.definition.content,value->as.definition.content_size);
        break;
    default:geo381_trace_fail("unknown-value-kind");
    }
}
static void geo381_trace_context(const GeoEvalContext *ctx)
{
    const char *path=getenv("GEO381_GRAPH_TRACE");if(!path||!*path)return;
    if(!ctx)geo381_trace_fail("missing-context");
    FILE *out=fopen(path,"ab");if(!out)geo381_trace_fail("open");
    static const char magic[]="GEO381-SOURCE-TRACE/1";
    if(fwrite(magic,1,sizeof magic,out)!=sizeof magic)geo381_trace_fail("write-magic");
    geo381_trace_u64(out,geo_eval_candidate_id(ctx));
    geo381_trace_u64(out,geo_eval_base_revision(ctx));
    geo381_trace_u64(out,ctx->started);geo381_trace_u64(out,geo_eval_is_sealed(ctx));
    geo381_trace_u64(out,ctx->active==SIZE_MAX?UINT64_MAX:(uint64_t)ctx->active);
    size_t providers=geo_eval_provider_count(ctx),nodes=geo_eval_node_count(ctx),edges=geo_eval_edge_count(ctx);
    geo381_trace_u64(out,providers);geo381_trace_u64(out,nodes);geo381_trace_u64(out,edges);
    for(size_t i=0;i<providers;++i){const GeoSourceProvider *provider=geo_eval_provider_at(ctx,i);
        if(!provider)geo381_trace_fail("provider-at");
        geo381_trace_u64(out,i);geo381_trace_u64(out,provider->token);
        geo381_trace_text(out,provider->name_space);
        geo381_trace_text(out,provider->implementation_fingerprint);
        /* Opaque candidate state and function addresses are not graph values. */
        geo381_trace_u64(out,provider->candidate_state!=NULL);
        geo381_trace_u64(out,provider->describe!=NULL);geo381_trace_u64(out,provider->evaluate!=NULL);
    }
    for(size_t i=0;i<nodes;++i){GeoSourceNodeView node;
        if(!geo_eval_node_at(ctx,i,&node))geo381_trace_fail("node-at");
        geo381_trace_u64(out,i);geo381_trace_u64(out,node.source.provider);
        geo381_trace_blob(out,node.source.key,node.source.key_size);
        geo381_trace_u64(out,node.descriptor.kind);geo381_trace_u64(out,node.descriptor.unit);
        geo381_trace_source_context(out,node.descriptor.context);
        geo381_trace_u64(out,node.descriptor.retry_failure);
        geo381_trace_u64(out,node.descriptor.context_from_value);
        geo381_trace_u64(out,node.state);geo381_trace_u64(out,node.status);
        geo381_trace_u64(out,node.described);geo381_trace_value(out,node.value);
    }
    for(size_t i=0;i<edges;++i){GeoSourceEdge edge;
        if(!geo_eval_edge_at(ctx,i,&edge))geo381_trace_fail("edge-at");
        geo381_trace_u64(out,i);geo381_trace_u64(out,edge.consumer);
        geo381_trace_u64(out,edge.source);geo381_trace_u64(out,edge.kind);
    }
    if(ferror(out))geo381_trace_fail("stream");
    if(fclose(out))geo381_trace_fail("close");
}
#endif
