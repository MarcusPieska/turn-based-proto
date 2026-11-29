//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CITY_ROLE_SMALL_WONDER_MAP_H
#define CITY_ROLE_SMALL_WONDER_MAP_H

#include "game_primitives.h"

class BitArrayCL;
class CityRoleStaticData;
class SmallWonderStaticData;

//================================================================================================================================
//=> - CityRoleSmallWonderMap -
//================================================================================================================================
//
//  Static role-indexed array of BitArrayCL rows. Each row has one bit per small wonder and marks wonders
//  whose ItemEffectsStruct boosters intersect that role's BoosterTypeList. begin builds the table once
//  from CityRoleStaticData and SmallWonderStaticData.
//
//================================================================================================================================

class CityRoleSmallWonderMap {
public:
    CityRoleSmallWonderMap () = delete;

    static bool begin (const CityRoleStaticData& roles, const SmallWonderStaticData& sw);
    static void clear ();
    static bool ready ();
    static u16 role_n ();
    static u16 sw_n ();
    static const BitArrayCL* row (u16 role_idx);
    static bool has (u16 role_idx, u16 sw_idx);
    static u16 count_for (u16 role_idx);

private:
    static BitArrayCL** m_rows;
    static u16 m_role_n;
    static u16 m_sw_n;
};

#endif // CITY_ROLE_SMALL_WONDER_MAP_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
