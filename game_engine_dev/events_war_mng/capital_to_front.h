//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef CAPITAL_TO_FRONT_H
#define CAPITAL_TO_FRONT_H

#include "game_primitives.h"

struct Event;
class GameState;

//================================================================================================================================
//=> - Ev capital-to-front payloads -
//================================================================================================================================

struct EvDepartFront {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

struct EvPathToFront {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_stall; // Path stall counter
};

struct EvMergeFront {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

static_assert(sizeof(EvDepartFront) == 16, "EvDepartFront must be 16 bytes");
static_assert(sizeof(EvPathToFront) == 16, "EvPathToFront must be 16 bytes");
static_assert(sizeof(EvMergeFront) == 16, "EvMergeFront must be 16 bytes");

//================================================================================================================================
//=> - DepartFront / PathToFront / MergeFront -
//================================================================================================================================
//
//  Capital-to-front reinforcement cycle (notes.ai_war_procs). Sticky peel/army/path state lives on
//  FrontPipeEv per seat. Depart peels a balanced capital group when ready (or reschedules itself);
//  Path walks one turn; Merge joins the front army or repaths when the front has moved, then
//  schedules Depart again on success.
//
//================================================================================================================================

class DepartFront {
public:
    static const u16 FN = 11;

    static bool reg ();
    static void kick (u16 seat);

private:
    DepartFront () = delete;

    static void on_event (const Event& ev);
    static bool pick_dest (GameState& st, u16 seat, u16* dx, u16* dy);
};

class PathToFront {
public:
    static const u16 FN = 12;

    static bool reg ();
    static void kick (u16 seat);

private:
    PathToFront () = delete;

    static void on_event (const Event& ev);
};

class MergeFront {
public:
    static const u16 FN = 13;

    static bool reg ();
    static void kick (u16 seat);

private:
    MergeFront () = delete;

    static void on_event (const Event& ev);
};

#endif // CAPITAL_TO_FRONT_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
