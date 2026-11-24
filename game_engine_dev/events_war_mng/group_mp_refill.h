//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef GROUP_MP_REFILL_H
#define GROUP_MP_REFILL_H

#include "game_primitives.h"

struct Event;
class GameState;

//================================================================================================================================
//=> - EvGroupMpRefill -
//================================================================================================================================
//
//  Two u64 words: head + arm-time tile xy in the second word.
//
//================================================================================================================================

struct EvGroupMpRefill {
    u16 m_head; // Group head unit index
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_xy; // pack_xy(x, y) at arm
};

static_assert(sizeof(EvGroupMpRefill) == 16, "EvGroupMpRefill must be 16 bytes");

//================================================================================================================================
//=> - GroupMpRefill -
//================================================================================================================================
//
//  Tops up walk MP for a group head before unit walk events. Meta stores the tile at arm time;
//  fire cancels if the head moved. Fills the whole chain (plus general boost); reschedules +1
//  while under budget. arm/ahead schedule this event before a paired walk fn on the same delay.
//
//================================================================================================================================

class GroupMpRefill {
public:
    static const u16 FN = 9;

    static bool reg ();
    static void arm (u16 head, u16 delay);
    static void ahead (u16 head, u16 delay, u16 walk_fn, const Event& walk);
    static void arm_tile (GameState& st, u16 seat, u16 x, u16 y, u16 delay);

private:
    GroupMpRefill () = delete;

    static void on_event (const Event& ev);
    static u64 pack_xy (u16 x, u16 y);
    static void unpack_xy (u64 m, u16* x, u16* y);
    static bool under (GameState& st, u16 head);
    static void fill_hd (GameState& st, u16 head);
};

#endif // GROUP_MP_REFILL_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
