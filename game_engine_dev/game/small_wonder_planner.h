//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef SMALL_WONDER_PLANNER_H
#define SMALL_WONDER_PLANNER_H

#include "game_primitives.h"

class GameState;

//================================================================================================================================
//=> - SmallWonderPlanner -
//================================================================================================================================
//
//  On tech finish, finds newly unlocked small wonders, picks the highest-rated matching city role
//  (CityRoleTraitOrderings + CityRoleSmallWonderMap), and writes PlayerState::m_small_wonder_plan.
//  U16_KEY_NULL in the plan means unlocked but not yet assignable. retry_pending re-walks those
//  after CityRoleAssigner fills roles. refresh_city_flag keeps MiscCityData::m_needs_small_wonders
//  accurate when multiple SWs target one city.
//
//================================================================================================================================

class SmallWonderPlanner {
public:
    SmallWonderPlanner () = delete;

    static void on_tech (GameState& state, u16 seat, u16 tech_idx);
    static void retry_pending (GameState& state, u16 seat);
    static void refresh_city_flag (GameState& state, u16 seat, u16 city_idx);
    static u16 first_planned_for_city (const GameState& state, u16 seat, u16 city_idx);
};

#endif // SMALL_WONDER_PLANNER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
