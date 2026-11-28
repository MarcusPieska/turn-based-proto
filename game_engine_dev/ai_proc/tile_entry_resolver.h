//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef TILE_ENTRY_RESOLVER_H
#define TILE_ENTRY_RESOLVER_H

#include "game_primitives.h"

class GameState;

//================================================================================================================================
//=> - TileEntryRes -
//================================================================================================================================
//
//  Result of TileEntryResolver::resolve. Callers only need BlockRemains vs cleared.
//
//================================================================================================================================

enum class TileEntryRes : u8 {
    BlockRemains = 0, // Tile still blocked; caller may path around
    Cleared = 1 // Block removed (capture for now)
};

//================================================================================================================================
//=> - TileEntryResolver -
//================================================================================================================================
//
//  Resolves foreign units blocking a step (CanStepFail::Entry). Prefer capture of capturable
//  stacks; unarmed foes are expelled to their capital as singleton groups. Armed city tiles in the
//  active fight sector go through bind_city_atk (retarget + AssessSiege pipe); other armed cases stay TODO.
//  bind_state wires the active GameState.
//
//================================================================================================================================

class TileEntryResolver {
public:
    using CityAtkFn = TileEntryRes (*)(u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat);

    static void bind_state (GameState* state);
    static void bind_city_atk (CityAtkFn fn);
    static TileEntryRes resolve (u16 unit_idx, u16 x, u16 y);

private:
    TileEntryResolver () = delete;

    static bool stack_all_capturable (u16 x, u16 y, u16 foe_seat);
    static void stack_flip_owner (u16 x, u16 y, u16 self_seat);
    static bool city_at (u16 x, u16 y, u16* out_foe);
    static TileEntryRes try_capture (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat);
    static TileEntryRes try_attack (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat);
    static TileEntryRes try_expel (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat);

    static GameState* m_st; // Bound match state; null when idle
    static CityAtkFn m_city_atk; // Fight-pipe city assault; null when unbound
};

#endif // TILE_ENTRY_RESOLVER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
