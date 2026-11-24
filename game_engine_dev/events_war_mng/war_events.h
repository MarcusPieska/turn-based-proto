//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef WAR_EVENTS_H
#define WAR_EVENTS_H

#include "game_primitives.h"

class GameState;

//================================================================================================================================
//=> - WarEvents -
//================================================================================================================================
//
//  Event-path war bootstrap. Owns MusterGradEv / FrontPipeEv / FightPipeEv lifetime. Each kick
//  pulses the capital muster field, seeds DepartFront once per lucky seat, and seeds PickSector
//  once a front army exists. Logs capital and front piles.
//
//================================================================================================================================

class WarEvents {
public:
    static bool reg ();
    static void end ();
    static void kick (GameState& state);

private:
    WarEvents () = delete;

    static void log_cap (GameState& state);
    static void log_front (GameState& state);
};

#endif // WAR_EVENTS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
