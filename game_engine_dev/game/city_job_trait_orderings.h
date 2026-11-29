//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CITY_JOB_TRAIT_ORDERINGS_H
#define CITY_JOB_TRAIT_ORDERINGS_H

#include "civ_trait_enum.h"
#include "game_primitives.h"

class BitArrayCL;
class CityJobStaticData;
class TraitAffinityMap;

//================================================================================================================================
//=> - CityJobTraitOrderings -
//================================================================================================================================
//
//  Per-CivTrait preferred city-job index sequences. begin builds two full permutations
//  of the catalog per trait (normal and weight(Lucky)-augmented). pick/at select via the lucky flag.
//
//================================================================================================================================

class CityJobTraitOrderings {
public:
    CityJobTraitOrderings () = delete;

    static bool begin (const CityJobStaticData& jobs, const TraitAffinityMap& aff);
    static void clear ();
    static bool ready ();
    static u16 job_n ();
    static u16 at (u16 trait_idx, u16 slot, bool lucky = false);
    static u16 pick (const BitArrayCL& available, u16 trait_idx, bool lucky = false, u16 start_slot = 0u);

private:
    static u16* m_orders;
    static u16* m_lucky_orders;
    static u16 m_n;
};

#endif // CITY_JOB_TRAIT_ORDERINGS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
