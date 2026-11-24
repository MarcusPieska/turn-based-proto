//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef RESOLVE_PATH_STALL_H
#define RESOLVE_PATH_STALL_H

#include "game_primitives.h"

struct Event;

//================================================================================================================================
//=> - EvResolvePathStall -
//================================================================================================================================
//
//  Head + entry tile + optional follow-up. m_walk_fn == U16_KEY_NULL means no resume; otherwise
//  m_cont indexes a side-bank Event for the opaque walk payload.
//
//================================================================================================================================

struct EvResolvePathStall {
    u16 m_head; // Group head unit index
    u16 m_walk_fn; // Follow-up fn; U16_KEY_NULL if none
    u16 m_nx; // Blocked step x
    u16 m_ny; // Blocked step y
    u32 m_cont; // Continuation bank slot; U32_KEY_NULL if none
    u32 m_rsv; // Pad to 16 bytes
};

static_assert(sizeof(EvResolvePathStall) == 16, "EvResolvePathStall must be 16 bytes");

//================================================================================================================================
//=> - ResolvePathStall -
//================================================================================================================================
//
//  Entry-collision helper for pathing events. Runs TileEntryResolver on (head, nx, ny), steps if
//  cleared, then reschedules an opaque follow-up (via GroupMpRefill::ahead) unless sentinel.
//
//================================================================================================================================

class ResolvePathStall {
public:
    static const u16 FN = 8;
    static const u16 CONT_N = 256;

    static bool reg ();
    static bool try_clear (u16 head, u16 nx, u16 ny);
    static void arm (u16 head, u16 nx, u16 ny, u16 delay);
    static void ahead (u16 head, u16 nx, u16 ny, u16 delay, u16 walk_fn, const Event& walk);

private:
    ResolvePathStall () = delete;

    static void on_event (const Event& ev);
    static u16 claim_cont ();
    static void free_cont (u16 slot);
};

#endif // RESOLVE_PATH_STALL_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
