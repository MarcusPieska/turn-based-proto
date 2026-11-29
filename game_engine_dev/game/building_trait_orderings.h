//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef BUILDING_TRAIT_ORDERINGS_H
#define BUILDING_TRAIT_ORDERINGS_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class BitArrayCL;
class BuildingStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - BuildingTraitOrderings -
//================================================================================================================================
//
//  Per-CivTrait preferred building index sequences. begin builds two full permutations of the building
//  catalog per trait from TraitAffinityMap data scores (All flat + trait falloff; higher first): one
//  normal and one with weight(Lucky) added. pick/at select the table via the lucky flag.
//
//================================================================================================================================

class BuildingTraitOrderings {
public:
    BuildingTraitOrderings () = delete;

    static bool begin (const BuildingStaticData& blds, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 building_n ();
    static u16 at (u16 trait_idx, u16 slot, bool lucky = false);
    static u16 pick (const BitArrayCL& available, u16 trait_idx, bool lucky = false, u16 start_slot = 0u);

private:
    static u16* m_orders;
    static u16* m_lucky_orders;
    static u16 m_n;
};

#endif // BUILDING_TRAIT_ORDERINGS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
