/* Inline woodworking document state. All fields belong to the woodworking
 * template; neutral geometry stores and application metadata are separate.
 * The aggregate retains every bounded slot, cache and inactive field so a
 * candidate snapshot can copy the complete value without reconstruction. */
#ifndef GEOMETRY_WOODWORKING_DOCUMENT_H
#define GEOMETRY_WOODWORKING_DOCUMENT_H
#include "boundary_policy.h"
#include "grid_application.h"
#include "members.h"
#include "member_placement.h"
#include "obstacles.h"
#include "section_profile.h"
#include "assembly.h"
#include "engineering.h"
#include "finish.h"

enum {
    WOOD_DOCUMENT_BOUNDARY_CAPACITY = GEO_REGION_CAPACITY,
    WOOD_DOCUMENT_PLACEMENT_CAPACITY = GEO_PLACEMENT_CAPACITY,
    /* WOOD_MEMBER_CAPACITY is declared in members.h. */
    WOOD_OBSTACLE_CAPACITY = 32
};

/* D16a boundary-pair/1: an unordered pair of two ordinary boundary members,
 * stored canonically with the smaller timber id first. The relation and the
 * members' sources are definitions; contacts and geometry stay derived. */
typedef struct {
    uint32_t first, second;
} WoodBoundaryPair;

typedef struct {
    WoodBoundaryPolicy boundary_policy[WOOD_DOCUMENT_BOUNDARY_CAPACITY];
    WoodPlacementPolicy placement_policy[WOOD_DOCUMENT_PLACEMENT_CAPACITY];
    WoodGridState grid_applications;

    WoodMember timbers[WOOD_MEMBER_CAPACITY];
    WoodMemberPlacement anchors[WOOD_MEMBER_CAPACITY];
    size_t timber_count;

    WoodColumn columns[WOOD_OBSTACLE_CAPACITY];
    size_t column_count;

    WoodBeam beams[WOOD_OBSTACLE_CAPACITY];
    size_t beam_count;

    SectionProfileState section_profiles;
    AssemblyState assembly;
    EngineeringState engineering;
    FinishSurfaceState finish_surfaces;

    WoodBoundaryPair boundary_pairs[WOOD_MEMBER_CAPACITY / 2];
    size_t boundary_pair_count;
} WoodDocument;

#endif
