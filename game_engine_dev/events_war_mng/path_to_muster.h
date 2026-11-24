//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef PATH_TO_MUSTER_H
#define PATH_TO_MUSTER_H

#include "game_primitives.h"

struct Event;
class GameState;
struct UnitAddStruct;

//================================================================================================================================
//=> - EvPathToMuster -
//================================================================================================================================

struct EvPathToMuster {
    u16 m_unit; // Unit index
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

static_assert(sizeof(EvPathToMuster) == 16, "EvPathToMuster must be 16 bytes");

//================================================================================================================================
//=> - PathToMuster -
//================================================================================================================================
//
//  One event: walk a non-defense land army unit downhill on the capital muster gradient until it
//  stacks on the muster city tile. Spawned from city unit completion; pulse rebuilds the gradient
//  each turn before tick. Path failures reschedule for the next turn; hard dead units drop.
//
//================================================================================================================================

class PathToMuster {
public:
    static const u16 FN = 10;

    static bool reg ();
    static void spawn (u16 unit_idx);

private:
    PathToMuster () = delete;

    static void on_event (const Event& ev);
    static bool feed_ok (GameState& st, const UnitAddStruct& u);
    static void inj (GameState& st, u16 unit_idx);
};

#endif // PATH_TO_MUSTER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
