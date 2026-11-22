//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef WAR_TURN_HANDLER_HELPER_H
#define WAR_TURN_HANDLER_HELPER_H

#include "game_primitives.h"
#include "unit_add_vector_key.h"

class ArmyGroupManager;
class GameState;
class LandSectorAdj;
class SectorPathGradients;
class Whiteboard_2B;

struct MusterCity;

//================================================================================================================================
//=> - WarTurnHandlerHelper -
//================================================================================================================================
//
//  Static data helpers for war campaigns: group filter/rebuild, path pack, sector/whiteboard lookups,
//  city/capital/seed queries, muster aggregates, and general-slot limits. Decision and phase logic stays
//  on WarTurnHandler.
//
//================================================================================================================================

class WarTurnHandlerHelper {
public:
    static bool filt_land_army_grp (GameState& s, UnitAddKey* head_io);
    static bool pack_path_acc (
        SectorPathGradients* spg,
        u16 slot,
        GameState& st,
        u16 seat,
        u16 sx,
        u16 sy,
        u16 dx,
        u16 dy,
        u8 acc);
    
    static u16 sec_at (const Whiteboard_2B* wb, u16 x, u16 y);
    static u16 own_seed_sec (u16 seat, u16 tgt, const LandSectorAdj* adj);
    static bool cap_xy (const GameState& st, u16 seat, u16* ox, u16* oy);
    static u16 city_at_xy (const GameState& st, u16 seat, u16 x, u16 y);
    static bool find_enemy_seed (const GameState& st, u16 seat, u16 enemy, u16 from_x, u16 from_y, u16* ox, u16* oy);
    static bool city_in_use (const ArmyGroupManager& armies, u16 x, u16 y, u16 skip_army);
    static void muster_units (const GameState& st, const MusterCity* grp, u16 grp_n, u32* unit_n, u32* size_sum);
    static u16 gen_lim (GameState& st, u16 seat);
    static bool flag_xy (const GameState& st, const ArmyGroupManager& armies, u16 sx, u16 sy, u16* ox, u16* oy);
    static bool army_in_own_city (const GameState& st, const ArmyGroupManager& armies, u16 seat, u16 army_i);
    static bool pick_staging_city (const GameState& s, u16 seat, u16 enemy, u16* ox, u16* oy);
    static bool seat_on_tile (const GameState& st, u16 seat, u16 x, u16 y);

private:
    WarTurnHandlerHelper () = delete;
};

#endif // WAR_TURN_HANDLER_HELPER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
