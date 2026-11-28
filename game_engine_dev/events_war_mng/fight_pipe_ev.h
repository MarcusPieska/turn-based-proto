//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef FIGHT_PIPE_EV_H
#define FIGHT_PIPE_EV_H

#include "game_primitives.h"
#include "unit_add_vector_key.h"
#include "war_target_policy.h"

class GameState;

//================================================================================================================================
//=> - FightPipeEv -
//================================================================================================================================
//
//  Sticky fight state per seat for the event-path conquest pipe: synced front army, sector/city
//  plan, declare flag, march WalkP2P, and stay/occupy heads for ReJoin after a successful assault.
//
//================================================================================================================================

class FightPipeEv {
public:
    static bool begin (GameState& st);
    static void clear ();
    static bool ok (u16 seat);

    static bool sync_army (GameState& st, u16 seat);
    static u16 army (u16 seat);
    static void set_army (u16 seat, u16 hd);

    static u16 sector (u16 seat);
    static void set_sector (u16 seat, u16 sec);
    static u16 enemy (u16 seat);
    static void set_enemy (u16 seat, u16 foe);
    static bool at_war (u16 seat);
    static void set_at_war (u16 seat, bool v);

    static bool apply_plan (u16 seat, const WarTargetPlan& plan);
    static bool next_city (GameState& st, u16 seat, u16* out_idx, u16* ox, u16* oy);
    static bool set_city (GameState& st, u16 seat, u16 cidx);
    static void note_bad_city (u16 seat, u16 city);
    static void note_bad_enemy (u16 seat, u16 foe);
    static bool city_bad (u16 seat, u16 city);
    static bool enemy_bad (u16 seat, u16 foe);
    static u16 city_idx (u16 seat);
    static u16 city_x (u16 seat);
    static u16 city_y (u16 seat);

    static bool pack_march (GameState& st, u16 seat, u16 dx, u16 dy);
    static bool have_march (u16 seat, u16 dx, u16 dy);
    static bool step_march (GameState& st, u16 seat);
    static bool army_at (GameState& st, u16 seat, u16 x, u16 y);
    static bool peek_is (GameState& st, u16 seat, u16 x, u16 y);
    static bool peek_at (GameState& st, u16 seat, u16 x, u16 y, u16* nx, u16* ny);
    static void drop_march (u16 seat);
    static u8 last_csr (u16 seat);
    static u16 last_nx (u16 seat);
    static u16 last_ny (u16 seat);

    static u16 stay (u16 seat);
    static u16 occupy (u16 seat);
    static void set_split (u16 seat, u16 stay_hd, u16 occ_hd);
    static void clr_split (u16 seat);

private:
    FightPipeEv () = delete;

    struct Slot {
        class WalkP2P* m_board; // March field; null when idle
        class SectorPathGradients* m_spg; // SPG bank when WalkP2P fails
        u16 m_spg_i; // Leased SPG slot
        u16 m_army; // Fighting army head
        u16 m_sector; // Current sector plan
        u16 m_enemy; // Target seat
        u16 m_cities[WarTargetPlan::k_city_cap]; // City order
        u16 m_city_n; // Valid city count
        u16 m_city_i; // Next city cursor
        u16 m_city; // Active city index
        u16 m_tx; // Active city x
        u16 m_ty; // Active city y
        u16 m_dx; // March dest x
        u16 m_dy; // March dest y
        u16 m_stay; // Outside group after assault
        u16 m_occupy; // Inside city after assault
        u16 m_bad_c[WarTargetPlan::k_city_cap]; // Unreachable city idxs
        u16 m_bad_e[16]; // Unreachable enemy seats
        u16 m_bad_cn; // Bad city count
        u16 m_bad_en; // Bad enemy count
        u8 m_at_war; // Declared for this enemy
        u8 m_via_spg; // 1 = step via SPG peek
        u8 m_lcsr; // Last CanStepFail code
        u16 m_lnx; // Last can_step fail dest x
        u16 m_lny; // Last can_step fail dest y
        bool m_march; // Path board ready
    };

    static Slot* s_slots; // Length s_n
    static u16 s_n; // Player count
    static GameState* s_st; // Bound match
};

#endif // FIGHT_PIPE_EV_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
