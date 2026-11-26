//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef FIGHT_EVENTS_H
#define FIGHT_EVENTS_H

#include "game_primitives.h"
#include "tile_entry_resolver.h"

struct Event;
class GameState;

TileEntryRes fight_city_entry_atk (u16 self_seat, u16 unit_idx, u16 x, u16 y, u16 foe_seat);

//================================================================================================================================
//=> - Ev fight payloads -
//================================================================================================================================

struct EvPickSector {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

struct EvPickCity {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

struct EvDeclareWar {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

struct EvAssessSiege {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

struct EvMarchArmy {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_stall; // Path stall counter
};

struct EvAssaultCity {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

struct EvReJoinCityOccupation {
    u16 m_seat; // Player seat
    u16 m_rsv0; // Spare
    u32 m_rsv1; // Spare
    u64 m_rsv2; // Spare
};

static_assert(sizeof(EvPickSector) == 16, "EvPickSector must be 16 bytes");
static_assert(sizeof(EvPickCity) == 16, "EvPickCity must be 16 bytes");
static_assert(sizeof(EvDeclareWar) == 16, "EvDeclareWar must be 16 bytes");
static_assert(sizeof(EvAssessSiege) == 16, "EvAssessSiege must be 16 bytes");
static_assert(sizeof(EvMarchArmy) == 16, "EvMarchArmy must be 16 bytes");
static_assert(sizeof(EvAssaultCity) == 16, "EvAssaultCity must be 16 bytes");
static_assert(sizeof(EvReJoinCityOccupation) == 16, "EvReJoinCityOccupation must be 16 bytes");

//================================================================================================================================
//=> - Fight events -
//================================================================================================================================
//
//  Conquest pipe (notes.ai_war_procs): PickSector → PickCity → DeclareWar → AssessSiege →
//  MarchArmy → AssaultCity → ReJoinCityOccupation. Sticky plan/army/split lives on FightPipeEv.
//
//================================================================================================================================

class PickSector {
public:
    static const u16 FN = 14;

    static bool reg ();
    static void kick (u16 seat);

private:
    PickSector () = delete;
    static void on_event (const Event& ev);
};

class PickCity {
public:
    static const u16 FN = 15;

    static bool reg ();
    static void kick (u16 seat);

private:
    PickCity () = delete;
    static void on_event (const Event& ev);
};

class DeclareWar {
public:
    static const u16 FN = 16;

    static bool reg ();
    static void kick (u16 seat);

private:
    DeclareWar () = delete;
    static void on_event (const Event& ev);
};

class AssessSiege {
public:
    static const u16 FN = 17;

    static bool reg ();
    static void kick (u16 seat);

private:
    AssessSiege () = delete;
    static void on_event (const Event& ev);
};

class MarchArmy {
public:
    static const u16 FN = 18;

    static bool reg ();
    static void kick (u16 seat);

private:
    MarchArmy () = delete;
    static void on_event (const Event& ev);
};

class AssaultCity {
public:
    static const u16 FN = 19;

    static bool reg ();
    static void kick (u16 seat);

private:
    AssaultCity () = delete;
    static void on_event (const Event& ev);
};

class ReJoinCityOccupation {
public:
    static const u16 FN = 20;

    static bool reg ();
    static void kick (u16 seat);

private:
    ReJoinCityOccupation () = delete;
    static void on_event (const Event& ev);
};

#endif // FIGHT_EVENTS_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
