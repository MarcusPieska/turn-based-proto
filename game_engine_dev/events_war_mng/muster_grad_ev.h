//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MUSTER_GRAD_EV_H
#define MUSTER_GRAD_EV_H

#include "game_primitives.h"
#include "unit_add_vector_key.h"
#include "walk_p2p.h"

class GameState;
struct UnitAddStruct;

//================================================================================================================================
//=> - MusterGradEv -
//================================================================================================================================
//
//  Event-path empire-to-capital muster field (own-land Dial into a shared WalkP2P). One lucky seat
//  is re-flooded per turn via LuckySeatTurn::at without wiping other seats' cells. step_feed walks
//  one land-army unit downhill for the turn; at_muster tests capital stack arrival.
//
//================================================================================================================================

class MusterGradEv {
public:
    static bool begin (GameState& st);
    static void clear ();
    static void pulse (GameState& st);
    static bool step_feed (UnitAddKey key);
    static bool at_muster (UnitAddKey key);
    static bool ok ();

private:
    MusterGradEv ();
    ~MusterGradEv ();
    MusterGradEv (const MusterGradEv& o) = delete;
    MusterGradEv& operator= (const MusterGradEv& o) = delete;

    bool bind (GameState* st);
    void clr ();
    bool set_caps ();
    bool build ();
    bool refresh_sched ();
    bool flood_seat (u16 seat);
    void init_sent ();
    void mark_flood (u16 seat);
    bool step_one (UnitAddKey key);
    bool feed_unit (const UnitAddStruct& u) const;
    u16 muster_city (u16 seat) const;

    GameState* m_st; // Bound match
    WalkP2P m_board; // Shared capital-muster field
    bool m_ok; // True after a successful flood/build
};

#endif // MUSTER_GRAD_EV_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
