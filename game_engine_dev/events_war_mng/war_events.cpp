//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "war_events.h"

#include "capital_to_front.h"
#include "city.h"
#include "event_scheduler.h"
#include "fight_events.h"
#include "fight_pipe_ev.h"
#include "front_pipe_ev.h"
#include "game_state.h"
#include "group_mp_refill.h"
#include "lucky_seat_turn.h"
#include "muster_grad_ev.h"
#include "circum_path_stall.h"
#include "path_to_muster.h"
#include "path_walk_ev.h"
#include "resolve_path_stall.h"
#include "tile_entry_resolver.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "war_target_policy.h"

#include "log_dbg.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

extern void (*g_army_spawn_hook)(u16);

static u8 s_depart_seed[256];
static u8 s_fight_seed[256];

//================================================================================================================================
//=> - WarEvents -
//================================================================================================================================

bool WarEvents::reg () {
    for (u16 i = 0; i < 256u; ++i) {
        s_depart_seed[i] = 0u;
        s_fight_seed[i] = 0u;
    }
    GameState* st = EventScheduler::state();
    if (st == nullptr
        || !MusterGradEv::begin(*st)
        || !FrontPipeEv::begin(*st)
        || !FightPipeEv::begin(*st)
        || !GroupMpRefill::reg()
        || !ResolvePathStall::reg()
        || !CircumPathStall::reg()
        || !PathWalkEv::reg()
        || !PathToMuster::reg()
        || !DepartFront::reg()
        || !PathToFront::reg()
        || !MergeFront::reg()
        || !PickSector::reg()
        || !PickCity::reg()
        || !DeclareWar::reg()
        || !AssessSiege::reg()
        || !MarchArmy::reg()
        || !AssaultCity::reg()
        || !ReJoinCityOccupation::reg()) {
        end();
        return false;
    }
    TileEntryResolver::bind_city_atk(&fight_city_entry_atk);
    war_target_set_kind(WarTargetKind::SectorFlood);
    return true;
}

void WarEvents::end () {
    g_army_spawn_hook = nullptr;
    TileEntryResolver::bind_city_atk(nullptr);
    FightPipeEv::clear();
    FrontPipeEv::clear();
    MusterGradEv::clear();
}

void WarEvents::log_cap (GameState& state) {
    if (state.m_player_states == nullptr || (state.m_current_turn % 25u) != 0u) {
        return;
    }
    u16 lucky[LuckySeatTurn::k_cap];
    const u16 ln = LuckySeatTurn::fill(state, lucky, LuckySeatTurn::k_cap);
    if (ln == 0u) {
        LOG_WAR_MUSTER_CAP::LOG(SC_U32(U16_KEY_NULL), 0u, 0u, 0u, SC_U32(state.m_current_turn));
        return;
    }
    for (u16 i = 0; i < ln; ++i) {
        const u16 seat = lucky[i];
        if (seat >= state.m_player_n) {
            continue;
        }
        const u16 mi = state.m_player_states[seat].m_muster_city;
        if (mi == U16_KEY_NULL) {
            continue;
        }
        const City* m = state.m_cities.get_city(mi);
        if (m == nullptr) {
            continue;
        }
        u32 n = 0u;
        u16 hd = state.m_map.get_unit_hd(m->get_x(), m->get_y());
        while (hd != U16_KEY_NULL) {
            const UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(hd));
            if (u == nullptr) {
                break;
            }
            if (u->m_player_idx == seat) {
                n = n + 1u;
            }
            hd = static_cast<u16>(u->m_next_unit_on_tile);
        }
        LOG_WAR_MUSTER_CAP::LOG(
            SC_U32(seat), SC_U32(n), SC_U32(m->get_x()), SC_U32(m->get_y()),
            SC_U32(state.m_current_turn));
    }
}

void WarEvents::log_front (GameState& state) {
    if (state.m_player_states == nullptr || (state.m_current_turn % 25u) != 0u) {
        return;
    }
    u16 lucky[LuckySeatTurn::k_cap];
    const u16 ln = LuckySeatTurn::fill(state, lucky, LuckySeatTurn::k_cap);
    for (u16 i = 0; i < ln; ++i) {
        const u16 seat = lucky[i];
        if (seat >= state.m_player_n || !FrontPipeEv::ok(seat)) {
            continue;
        }
        const u16 army = FrontPipeEv::army(seat);
        if (army == U16_KEY_NULL) {
            continue;
        }
        const UnitAddStruct* au = state.m_units.get_unit_add(UnitAddKey::from_raw(army));
        if (au == nullptr || au->m_x == U16_KEY_NULL) {
            continue;
        }
        const u16 mi = state.m_player_states[seat].m_muster_city;
        if (mi != U16_KEY_NULL) {
            const City* m = state.m_cities.get_city(mi);
            if (m != nullptr && m->get_x() == au->m_x && m->get_y() == au->m_y) {
                continue;
            }
        }
        u32 n = 0u;
        u16 hd = state.m_map.get_unit_hd(au->m_x, au->m_y);
        while (hd != U16_KEY_NULL) {
            const UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(hd));
            if (u == nullptr) {
                break;
            }
            const u16 nxt = static_cast<u16>(u->m_next_unit_on_tile);
            if (u->m_player_idx == seat) {
                UnitAddKey g = UnitAddKey::from_raw(hd);
                while (g.is_valid()) {
                    const UnitAddStruct* gu = state.m_units.get_unit_add(g);
                    if (gu == nullptr) {
                        break;
                    }
                    n = n + 1u;
                    if (gu->m_next_unit_in_group == U16_KEY_NULL) {
                        break;
                    }
                    g = UnitAddKey::from_raw(gu->m_next_unit_in_group);
                }
            }
            hd = nxt;
        }
        LOG_WAR_FRONT_PILE::LOG(
            SC_U32(seat), SC_U32(n), SC_U32(au->m_x), SC_U32(au->m_y), SC_U32(army),
            SC_U32(state.m_current_turn));
    }
}

void WarEvents::kick (GameState& state) {
    if (!EventScheduler::ready()) {
        return;
    }
    MusterGradEv::pulse(state);
    u16 lucky[LuckySeatTurn::k_cap];
    const u16 ln = LuckySeatTurn::fill(state, lucky, LuckySeatTurn::k_cap);
    for (u16 i = 0; i < ln; ++i) {
        const u16 seat = lucky[i];
        if (seat >= 256u || s_depart_seed[seat] != 0u) {
            continue;
        }
        s_depart_seed[seat] = 1u;
        DepartFront::kick(seat);
    }
    for (u16 i = 0; i < ln; ++i) {
        const u16 seat = lucky[i];
        if (seat >= 256u || s_fight_seed[seat] != 0u || !FrontPipeEv::ok(seat)) {
            continue;
        }
        const u16 army = FrontPipeEv::army(seat);
        if (army == U16_KEY_NULL) {
            continue;
        }
        const UnitAddStruct* au = state.m_units.get_unit_add(UnitAddKey::from_raw(army));
        if (au == nullptr || au->m_x == U16_KEY_NULL || au->m_player_idx != seat) {
            continue;
        }
        s_fight_seed[seat] = 1u;
        LOG_FIGHT_SEED::LOG(SC_U32(seat), SC_U32(army), SC_U32(au->m_x), SC_U32(au->m_y), SC_U32(state.m_current_turn));
        PickSector::kick(seat);
    }
    log_cap(state);
    log_front(state);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
