//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef BUILDING_TRAIT_ATTRIBUTION_H
#define BUILDING_TRAIT_ATTRIBUTION_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class BuildingStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - BuildingTraitAttribution -
//================================================================================================================================
//
//  Static multi-tag attribution of buildings to CivTrait bits from ItemEffectsStruct boosters/produces,
//  resolved through TraitAffinityMap. begin scans BuildingStaticData once; mask bit i is CivTrait raw
//  i. base(idx, owner) is the data-only token score for that owner (All flat + trait falloff).
//  lucky(idx) is the summed weight(Lucky) from tokens; used only for lucky-seat orderings.
//
//================================================================================================================================

class BuildingTraitAttribution {
public:
    BuildingTraitAttribution () = delete;

    static bool begin (const BuildingStaticData& blds, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 building_n ();
    static u8 mask (u16 bld_idx);
    static u16 base (u16 bld_idx, CivTrait owner);
    static u16 lucky (u16 bld_idx);
    static bool has (u16 bld_idx, CivTrait trait);
    static bool add_tag (u16 bld_idx, CivTrait trait);
    static u16 count_for (CivTrait trait);

private:
    static u8* m_masks;
    static u16* m_bases;
    static u16* m_lucky;
    static u16 m_n;
};

#endif // BUILDING_TRAIT_ATTRIBUTION_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
