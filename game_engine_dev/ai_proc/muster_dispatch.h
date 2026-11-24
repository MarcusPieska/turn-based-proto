//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MUSTER_DISPATCH_H
#define MUSTER_DISPATCH_H

#include "game_primitives.h"
#include "sector_path_gradients.h"
#include "unit_add_vector_key.h"

class GameState;

//================================================================================================================================
//=> - MusterDispatch -
//================================================================================================================================
//
//  Capital-to-front dispatch: packs a path tape, accepts a peel head, walks to dest. On arrival,
//  merges into m_army if co-located, else repaths to the army's current tile. Owned by value under
//  EmpireMuster. Near-term: one dispatch per empire muster. Planned: several per muster point.
//
//================================================================================================================================

class MusterDispatch {
public:
    static const u16 k_front_cap = 4u; // Planned E/W/N/S (or similar) front slots

    enum class ArrRes : u8 {
        Merged = 0,
        Repath = 1,
        Parked = 2,
        Fail = 3
    };

    MusterDispatch ();
    ~MusterDispatch ();

    void clr ();
    bool set_dest (GameState& st, u16 seat, u16 dx, u16 dy);
    void set_army (u16 hd);
    u16 army () const;
    void drop ();
    bool busy () const;
    bool ok () const;
    bool take_hd (UnitAddKey hd);
    UnitAddKey hd () const;
    bool hd_at_dest (GameState& st) const;
    bool step_walk (GameState& st, u16 seat);
    bool repath_here (GameState& st, u16 seat);
    ArrRes try_arr (GameState& st, u16 seat);
    bool walk_tick (GameState& st, u16 seat);
    SectorPathGradients::StepRes peek (GameState& st, u16 x, u16 y) const;
    u16 dest_x () const;
    u16 dest_y () const;
    u16 front () const;
    void set_front (u16 fi);
    SectorPathGradients* feed ();
    u16 feed_i () const;

private:
    MusterDispatch (const MusterDispatch& o) = delete;
    MusterDispatch& operator= (const MusterDispatch& o) = delete;

    bool pack_path (GameState& st, u16 seat, u16 sx, u16 sy, u16 dx, u16 dy);

    SectorPathGradients* m_feed; // Non-owning SPG bank; tape released in drop()
    u16 m_feed_i; // Slot in m_feed; U16_KEY_NULL if none
    u16 m_hd; // Accepted peel head; U16_KEY_NULL if none
    u16 m_army; // Front army head to join; U16_KEY_NULL if none
    u16 m_dx; // Current path dest x
    u16 m_dy; // Current path dest y
    u16 m_front; // Front index; 0 now, up to k_front_cap later
    bool m_ok; // True while a path tape is leased
};

#endif // MUSTER_DISPATCH_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
