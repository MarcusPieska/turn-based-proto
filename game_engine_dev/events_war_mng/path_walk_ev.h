//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef PATH_WALK_EV_H
#define PATH_WALK_EV_H

#include "game_primitives.h"

struct Event;
class GameState;
class WalkP2P;

//================================================================================================================================
//=> - EvPathWalk -
//================================================================================================================================

struct EvPathWalk {
    u16 m_unit; // Walker unit index
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_stall; // Stall counter
};

static_assert(sizeof(EvPathWalk) == 16, "EvPathWalk must be 16 bytes");

//================================================================================================================================
//=> - PathWalkEv -
//================================================================================================================================
//
//  Thin scheduler pather over a bound WalkP2P board. On Entry calls ResolvePathStall::try_clear;
//  if the step is still blocked, kicks CircumPathStall with O/D then resumes itself.
//
//================================================================================================================================

class PathWalkEv {
public:
    static const u16 FN = 22;

    static bool reg ();
    static void bind (WalkP2P* board, u16 dest_x, u16 dest_y);
    static void clear ();
    static bool done ();
    static u16 last_nx ();
    static u16 last_ny ();
    static u8 last_csr ();
    static void kick (u16 unit_idx);
    static u32 step_calls ();
    static void reset_step_calls ();

private:
    PathWalkEv () = delete;

    static void on_event (const Event& ev);
    static bool peek_down (GameState& st, u16 x, u16 y, u16* nx, u16* ny);
};

#endif // PATH_WALK_EV_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
