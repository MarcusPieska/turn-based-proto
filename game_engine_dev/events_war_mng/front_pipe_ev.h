//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef FRONT_PIPE_EV_H
#define FRONT_PIPE_EV_H

#include "game_primitives.h"
#include "unit_add_vector_key.h"

class GameState;

//================================================================================================================================
//=> - FrontPipeEv -
//================================================================================================================================
//
//  Event-path capital-to-front pipe per seat: peel a balanced group, Dial a WalkP2P to the front
//  dest (acc fallbacks), walk one turn, merge/repath/park on arrival. Sticky peel/army/dest live
//  here — no EmpireMuster / MusterDispatch.
//
//================================================================================================================================

class FrontPipeEv {
public:
    enum class ArrRes : u8 {
        Merged = 0,
        Repath = 1,
        Parked = 2,
        Fail = 3
    };

    static bool begin (GameState& st);
    static void clear ();
    static bool ok (u16 seat);
    static bool busy (u16 seat);
    static u16 army (u16 seat);
    static void set_army (u16 seat, u16 hd);
    static u16 dest_x (u16 seat);
    static u16 dest_y (u16 seat);
    static UnitAddKey hd (u16 seat);
    static bool hd_at_dest (GameState& st, u16 seat);
    static bool try_depart (GameState& st, u16 seat, u16 dx, u16 dy);
    static bool step_walk (GameState& st, u16 seat);
    static bool repath_here (GameState& st, u16 seat);
    static ArrRes try_arr (GameState& st, u16 seat);
    static void drop (u16 seat);
    static u16 min_n ();
    static u16 count_cap (GameState& st, u16 seat);
    static u8 last_csr (u16 seat);
    static u16 last_nx (u16 seat);
    static u16 last_ny (u16 seat);
    static bool peek_at (GameState& st, u16 seat, u16 x, u16 y, u16* nx, u16* ny);

private:
    FrontPipeEv () = delete;

    struct Slot {
        class WalkP2P* m_board; // Path field while busy; null when idle
        u16 m_hd; // Peel head
        u16 m_army; // Front army head
        u16 m_dx; // Path dest x
        u16 m_dy; // Path dest y
        u16 m_lnx; // Last can_step fail dest x
        u16 m_lny; // Last can_step fail dest y
        u8 m_lcsr; // Last CanStepFail code
        bool m_ok; // Path board ready
    };

    static bool pack_path (GameState& st, u16 seat, u16 sx, u16 sy, u16 dx, u16 dy);
    static bool peel_cap (GameState& st, u16 seat, UnitAddKey* out_hd);

    static Slot* s_slots; // Length s_n
    static u16 s_n; // Player count
    static u16 s_min_n; // Capital count gate before peel
    static GameState* s_st; // Bound match
};

#endif // FRONT_PIPE_EV_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
