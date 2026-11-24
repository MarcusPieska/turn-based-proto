//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CIRCUM_PATH_STALL_H
#define CIRCUM_PATH_STALL_H

#include "game_primitives.h"

struct Event;
class GameState;

//================================================================================================================================
//=> - EvCircumPathStall -
//================================================================================================================================
//
//  O absolute; D and three blockers as (i4,i4) packed in u8 from O. m_follow is a provisioned
//  scheduler slot (opaque resume A). m_phase: bit7 = ccw, low7 = steps (cap STEP_N).
//
//================================================================================================================================

struct EvCircumPathStall {
    u16 m_head; // Walker head
    u16 m_ox; // Obstacle x
    u32 m_follow; // Provisioned opaque follow-up event index
    u16 m_oy; // Obstacle y
    u8 m_d; // Downstream (i4,i4) from O
    u8 m_b0; // Blocker 0 (i4,i4) from O
    u8 m_b1; // Blocker 1 (i4,i4) from O
    u8 m_b2; // Blocker 2 (i4,i4) from O
    u8 m_phase; // bit7 ccw, low7 step count
    u8 m_pad; // Align to 16 bytes
};

static_assert(sizeof(EvCircumPathStall) == 16, "EvCircumPathStall must be 16 bytes");

//================================================================================================================================
//=> - CircumPeek -
//================================================================================================================================
//
//  Result of a dry-run skirt probe. Caller peeks before kick; kick consumes this plan.
//
//================================================================================================================================

struct CircumPeek {
    u8 m_ccw; // 0 CW, 1 CCW
    u8 m_d; // Downstream (i4,i4) from O
    u8 m_b0; // First path tile (i4,i4) from O
    u8 m_b1; // Second path tile
    u8 m_b2; // Third path tile
    u8 m_n; // Peeked step count
};

//================================================================================================================================
//=> - CircumPathStall -
//================================================================================================================================
//
//  Peek CW and CCW O-ring skirts for a 1-tile obstacle; caller schedules kick only if peek works.
//
//================================================================================================================================

class CircumPathStall {
public:
    static const u16 FN = 21;
    static const u16 STEP_N = 20;

    static bool reg ();
    static bool peek (u16 head, u16 ox, u16 oy, u16 dx, u16 dy, CircumPeek* out);
    static void kick (u16 head, u16 ox, u16 oy, const CircumPeek& plan, u16 walk_fn, const Event& walk);

private:
    CircumPathStall () = delete;

    static void on_event (const Event& ev);
    static void resume (u16 head, u32 follow);
    static bool peek_dir (
        GameState& st,
        u16 head,
        u16 hx,
        u16 hy,
        u16 ox,
        u16 oy,
        u16 dx,
        u16 dy,
        u8 ccw,
        u8* b0,
        u8* b1,
        u8* b2,
        u16* out_n);
    static bool next_step (
        GameState& st,
        u16 head,
        u16 ox,
        u16 oy,
        u16 px,
        u16 py,
        u16 lx,
        u16 ly,
        u8 ccw,
        u8 b0,
        u8 b1,
        u8 b2,
        u16* nx,
        u16* ny);
};

#endif // CIRCUM_PATH_STALL_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
