//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef TECH_TRAIT_ORDERINGS_H
#define TECH_TRAIT_ORDERINGS_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class BitArrayCL;
class BuildingStaticData;
class TechStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - TechTraitOrderings -
//================================================================================================================================
//
//  Per-CivTrait preferred tech index sequences for research picks. begin ranks the full tech catalog
//  twice from TechTraitAttribution::score_tree (normal and lucky-augmented). pick/at select via the
//  lucky flag (U16_KEY_NULL if none).
//
//================================================================================================================================

class TechTraitOrderings {
public:
    TechTraitOrderings () = delete;

    static bool begin (const TechStaticData& techs, const BuildingStaticData& blds, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 tech_n ();
    static u16 at (u16 trait_idx, u16 slot, bool lucky = false);
    static u16 pick (const BitArrayCL& available, u16 trait_idx, bool lucky = false);

private:
    static u16* m_orders;
    static u16* m_lucky_orders;
    static u16 m_n;
};

#endif // TECH_TRAIT_ORDERINGS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
