//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef ARMY_GROUP_MANAGER_H
#define ARMY_GROUP_MANAGER_H

#include "army_group_state.h"
#include "game_primitives.h"
#include "unit_add_vector_key.h"

class GameState;
class WarTurnHandler;

//================================================================================================================================
//=> - ArmyGroupManager -
//================================================================================================================================
//
//  Sole owner of fighting group slots for one campaign (ArmyGroupState array + flag). Also owns
//  seat-level DepTrack / stand registries so heads stay tracked across camp rebuilds without a
//  second live copy of slot state. Locks capital-to-front staging for one muster until unlock.
//  WarTurnHandler holds one manager by value.
//
//================================================================================================================================

class ArmyGroupManager {
public:
    static const u16 k_atk_cap = 20u;
    static const u16 k_grp_use = 20u;
    static const u16 k_seat_cap = 256u;
    static const u16 k_dep_army = 8u;
    static const u16 k_dep_rf = 4u;
    static const u16 k_dep_split = 4u;

    ArmyGroupManager (GameState& st, u16 seat);
    ~ArmyGroupManager ();

    ArmyGroupManager (const ArmyGroupManager& o) = delete;
    ArmyGroupManager& operator= (const ArmyGroupManager& o) = delete;

    void reset_slots ();
    void path_drop (u16 army_i);
    void path_drop_all ();

    ArmyGroupState* army (u16 i);
    const ArmyGroupState* army (u16 i) const;
    ArmyGroupState& at (u16 i);
    const ArmyGroupState& at (u16 i) const;

    u16 atk_n () const;
    void set_atk_n (u16 n);
    u16 flag_i () const;
    void set_flag_i (u16 i);
    u16 grp_use_n () const;
    u16 atk_hd (u16 i) const;
    u16 split_hd (u16 i) const;
    bool has_armies () const;

    bool bind_standing (u16 i, u16 hd, u16 front);
    void drop_army (u16 army_i);
    bool bind_formed_head (UnitAddKey head, u16 tx, u16 ty);
    void clr_campaign ();
    void clr_army_flags ();
    u32 army_size (u16 army_i) const;

    bool lock_stg (u16 x, u16 y);
    void force_stg (u16 x, u16 y);
    void unlock_stg ();
    bool stg_on () const;
    u16 stg_x () const;
    u16 stg_y () const;

    void dep_note_army (u16 hd);
    void dep_note_split (u16 hd);
    void dep_note_xy (u16 x, u16 y);
    void dep_note_army_xy (u16 x, u16 y);
    void dep_del_army (u16 hd);
    void dep_sync_from_slots ();
    void dep_sync_rf ();
    void dep_clr_tile (u16 x, u16 y);
    void dep_release ();
    bool try_rebind (u16 front, u16 staging_x, u16 staging_y, u16 target_x, u16 target_y);

    static void seat_idle (u16 seat);
    static void seat_idle_all (u16 n);
    static void dep_clr_tile_seat (GameState& st, u16 seat, u16 x, u16 y);
    static void dep_release_seat (GameState& st, u16 seat);
    static void stand_save (u16 seat, ArmyGroupManager* camp);
    static void stand_clear_front (GameState& st, u16 seat, u16 fi);
    static u16 stand_load (ArmyGroupManager& camp, u16 seat);

private:
    struct DepTrack {
        u16 m_army[k_dep_army];
        u16 m_rf[k_dep_rf];
        u16 m_split[k_dep_split];
        u16 m_cx;
        u16 m_cy;
        u16 m_ax;
        u16 m_ay;
    };

    struct StandArmy {
        u16 m_hd;
        u16 m_front;
    };

    static void dep_add (u16* arr, u16 cap, u16 hd);
    static void dep_del (u16* arr, u16 cap, u16 hd);
    static void dep_idle_seat (u16 seat);
    bool try_form_xy (u16 front, u16 x, u16 y);
    bool try_form_adj (u16 front, u16 cx, u16 cy);
    bool try_bind_hds (u16 front, const u16* arr, u16 cap);
    bool try_tracked_hds (u16 front, const u16* arr, u16 cap);
    bool cap_xy (u16* ox, u16* oy) const;

    GameState& m_st;
    u16 m_seat;
    ArmyGroupState m_atk[k_atk_cap];
    u16 m_atk_n;
    u16 m_flag_i;
    u16 m_stg_x; // Locked capital-to-front staging x
    u16 m_stg_y; // Locked capital-to-front staging y
    bool m_stg_on; // True while staging must not retarget

    static DepTrack s_dep[k_seat_cap];
    static StandArmy s_stand[k_seat_cap][k_grp_use];
};

#endif // ARMY_GROUP_MANAGER_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
