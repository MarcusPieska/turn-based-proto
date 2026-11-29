//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CITY_ROLE_ASSIGNER_H
#define CITY_ROLE_ASSIGNER_H

#include "game_primitives.h"

class GameState;

//================================================================================================================================
//=> - CityRoleAssigner -
//================================================================================================================================
//
//  Assigns city roles to the first N owned cities (N = role catalog size), in CityRoleTraitOrderings
//  order for the seat's primary civ trait. After any new assignment, retries SmallWonderPlanner
//  pending (U16_KEY_NULL) plans so unlocked SWs can bind to the new role cities.
//
//================================================================================================================================

class CityRoleAssigner {
public:
    CityRoleAssigner () = delete;

    static void handle (GameState& state, u16 seat);
};

#endif // CITY_ROLE_ASSIGNER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
