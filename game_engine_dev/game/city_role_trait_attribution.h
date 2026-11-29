//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CITY_ROLE_TRAIT_ATTRIBUTION_H
#define CITY_ROLE_TRAIT_ATTRIBUTION_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class CityRoleStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - CityRoleTraitAttribution -
//================================================================================================================================
//
//  Static multi-tag attribution of city roles to CivTrait bits from BoosterTypeList entries, resolved
//  through TraitAffinityMap. begin scans CityRoleStaticData once; mask bit i is CivTrait raw i.
//  base(idx, owner) is the data-only token score for that owner (All flat + trait falloff).
//  lucky(idx) is the summed weight(Lucky) from tokens; used only for lucky-seat orderings.
//
//================================================================================================================================

class CityRoleTraitAttribution {
public:
    CityRoleTraitAttribution () = delete;

    static bool begin (const CityRoleStaticData& roles, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 role_n ();
    static u8 mask (u16 role_idx);
    static u16 base (u16 role_idx, CivTrait owner);
    static u16 lucky (u16 role_idx);
    static bool has (u16 role_idx, CivTrait trait);
    static bool add_tag (u16 role_idx, CivTrait trait);
    static u16 count_for (CivTrait trait);

private:
    static u8* m_masks;
    static u16* m_bases;
    static u16* m_lucky;
    static u16 m_n;
};

#endif // CITY_ROLE_TRAIT_ATTRIBUTION_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
