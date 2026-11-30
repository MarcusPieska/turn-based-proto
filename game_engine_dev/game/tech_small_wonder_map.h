//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef TECH_SMALL_WONDER_MAP_H
#define TECH_SMALL_WONDER_MAP_H

#include "game_primitives.h"

class BitArrayCL;
class SmallWonderStaticData;

//================================================================================================================================
//=> - TechSmallWonderMap -
//================================================================================================================================
//
//  Static tech-indexed array of BitArrayCL rows. Each row has one bit per small wonder and marks
//  wonders that list that tech as a TECH prereq. m_any is one bit per tech (set iff that row has
//  any SW). begin builds both once from SmallWonderStaticData.
//
//================================================================================================================================

class TechSmallWonderMap {
public:
    TechSmallWonderMap () = delete;

    static bool begin (u16 tech_n, const SmallWonderStaticData& sw);
    static void clear ();
    static bool ready ();
    static u16 tech_n ();
    static u16 sw_n ();
    static bool yields_any (u16 tech_idx);
    static const BitArrayCL* row (u16 tech_idx);
    static bool has (u16 tech_idx, u16 sw_idx);

private:
    static BitArrayCL** m_rows;
    static BitArrayCL* m_any; // One bit per tech; 1 iff row has >=1 SW
    static u16 m_tech_n;
    static u16 m_sw_n;
};

#endif // TECH_SMALL_WONDER_MAP_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
