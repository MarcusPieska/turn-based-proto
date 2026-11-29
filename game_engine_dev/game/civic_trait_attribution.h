//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CIVIC_TRAIT_ATTRIBUTION_H
#define CIVIC_TRAIT_ATTRIBUTION_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class CivicStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - CivicTraitAttribution -
//================================================================================================================================
//
//  Static multi-tag attribution of civics to CivTrait bits from ItemEffectsStruct boosters/produces,
//  resolved through TraitAffinityMap. begin scans CivicStaticData once; mask bit i is CivTrait raw i.
//  base(idx, owner) is the data-only token score for that owner (All flat + trait falloff).
//  lucky(idx) is the summed weight(Lucky) from tokens; used only for lucky-seat orderings.
//
//================================================================================================================================

class CivicTraitAttribution {
public:
    CivicTraitAttribution () = delete;

    static bool begin (const CivicStaticData& civics, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 civic_n ();
    static u8 mask (u16 civic_idx);
    static u16 base (u16 civic_idx, CivTrait owner);
    static u16 lucky (u16 civic_idx);
    static bool has (u16 civic_idx, CivTrait trait);
    static bool add_tag (u16 civic_idx, CivTrait trait);
    static u16 count_for (CivTrait trait);

private:
    static u8* m_masks;
    static u16* m_bases;
    static u16* m_lucky;
    static u16 m_n;
};

#endif // CIVIC_TRAIT_ATTRIBUTION_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
