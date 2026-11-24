//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef SETTLER_EVENTS_H
#define SETTLER_EVENTS_H

#include "game_primitives.h"

class GameState;

//================================================================================================================================
//=> - EvSettler -
//================================================================================================================================
//
//  Two u64 words: unit index in the low half of the first word.
//
//================================================================================================================================

struct EvSettler {
    u16 m_unit; // Settler unit index
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

static_assert(sizeof(EvSettler) == 16, "EvSettler must be 16 bytes");

//================================================================================================================================
//=> - SettlerEvents -
//================================================================================================================================
//
//  Scheduler bridge for settlers. Does not change SettlerTurnHandler / SettlerMissionManager; each
//  live settler is kicked once per turn into FN_STEP, which calls SettlerTurnHandler::handle.
//  FN_SELECT / FN_SETTLE are reserved ids for a later phase split; handle still owns those phases.
//
//================================================================================================================================

class SettlerEvents {
public:
    static const u16 FN_SELECT = 1;
    static const u16 FN_STEP = 2;
    static const u16 FN_SETTLE = 3;

    static bool reg ();
    static void kick (GameState& state);

private:
    SettlerEvents () = delete;
};

#endif // SETTLER_EVENTS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
