/* Program-only coordination geometry; no stock, fabrication or World state. */
#ifndef SC_NATIVE_TEMPLATE_H
#define SC_NATIVE_TEMPLATE_H
#include "../../geometry-core/kernel/grid.h"
#include <stdint.h>

#define SC_NATIVE_SCHEMA "suspended-ceiling-native-research/1"
#define SC_MAX_LINES 64
#define SC_MAX_MEMBERS 512
#define SC_NO_SUPPORT SIZE_MAX

typedef enum { SC_SOURCE_FACE=1, SC_SOURCE_RULES=2 } SCSourceKind;
typedef struct { SCSourceKind kind; uint64_t owner,id,revision; } SCSource;
typedef enum { SC_MAIN_U=0, SC_MAIN_V=1 } SCMainAxis;
typedef struct {
    SCSource source;
    SCMainAxis main_axis;
    GeoCoord module_across,module_along,first_across,first_along;
    unsigned main_every;
} SCRules;
typedef struct { SCSource source; GeoRegionView region; GeoFrame frame; } SCSelectedFace;
typedef enum { SC_PERIMETER=0, SC_MAIN=1, SC_CROSS=2, SC_SECONDARY=3 } SCMemberRole;
typedef struct {
    SCMemberRole role;
    int64_t line;
    size_t bay;
    GeoSegment2 local;
    GeoSegment3 world;
    GeoCoord span;
    size_t support_a,support_b,boundary_edge;
} SCMember;
typedef struct { SCMemberRole role; GeoCoord span; size_t count; GeoCoord total_span; } SCBomRow;
typedef struct {
    SCSource face_source;
    SCRules rules;
    GeoFrame frame;
    GeoPoint2 outline[4];
    size_t member_count,bom_count;
    GeoCoord total_span;
    SCMember members[SC_MAX_MEMBERS];
    SCBomRow bom[SC_MAX_MEMBERS];
} SCResult;
typedef enum {
    SC_OK=0, SC_INVALID_INPUT, SC_INVALID_SOURCE, SC_INVALID_REGION,
    SC_REGION_SCOPE, SC_INVALID_FRAME, SC_COORDINATE_RANGE,
    SC_INVALID_RULES, SC_NO_MAIN, SC_CAPACITY, SC_CORE_FAILURE
} SCStatus;
typedef struct { SCStatus status; GeoGridStatus grid_status; uint64_t required; } SCDiagnostic;

/* Every field is supplied. first_* is the first positive offset from the
 * selected rectangle's low across/along edge, in (0,module_*]. The first
 * across line and every main_every-th line thereafter are mains. Remaining
 * across lines are secondary spans between consecutive along lines. Crosses
 * connect mains/perimeter at each internal along line. No inferred defaults.
 * The bounded scope is one closed orthogonal rectangle without holes.
 * This fixed research recipe includes four perimeter coordination members in
 * the span table. It prescribes no physical wall fixing, joint or strength.
 * Support indices are coordination endpoints, not connection/strength proof.
 * A result owns copies of the source identities, revisions and all values;
 * this is not K3 persistence, a source graph or a formal World transaction.
 * Failure leaves *out byte-for-byte unchanged. Input/output/diagnostic storage
 * must not overlap. Only the diagnostic may change on failure. */
SCStatus sc_layout(const SCSelectedFace *face,const SCRules *rules,
    SCResult *out,SCDiagnostic *diagnostic);
const char *sc_status_code(SCStatus status);
#endif
