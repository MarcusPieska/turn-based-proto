//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CITY_ROLE_TRAIT_ORDERINGS_H
#define CITY_ROLE_TRAIT_ORDERINGS_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class BitArrayCL;
class CityRoleStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - CityRoleTraitOrderings -
//================================================================================================================================
//
//  Per-CivTrait preferred city-role index sequences. begin builds two full permutations
//  of the catalog per trait (normal and weight(Lucky)-augmented). pick/at select via the lucky flag.
//
//================================================================================================================================

class CityRoleTraitOrderings {
public:
    CityRoleTraitOrderings () = delete;

    static bool begin (const CityRoleStaticData& roles, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 role_n ();
    static u16 at (u16 trait_idx, u16 slot, bool lucky = false);
    static u16 pick (const BitArrayCL& available, u16 trait_idx, bool lucky = false, u16 start_slot = 0u);

private:
    static u16* m_orders;
    static u16* m_lucky_orders;
    static u16 m_n;
};

#endif // CITY_ROLE_TRAIT_ORDERINGS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
