//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "war_target_policy_sector_flood.h"

#include "city.h"
#include "expansion_state.h"
#include "game_state.h"
#include "land_sector_adj.h"
#include "log_dbg.h"
#include "sector_support.h"
#include "war_turn_handler.h"

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

bool war_target_flood_sector (GameState& st, u16 seat, u16 sector, WarTargetPlan* io) {
    if (io == nullptr || seat >= st.m_player_n || st.m_player_states == nullptr) {
        return false;
    }
    io->m_n = 0u;
    io->m_enemy = U16_KEY_NULL;
    io->m_sector = sector;
    u16 sx = 0u;
    u16 sy = 0u;
    if (!SectorSupport::find_own_seed(seat, sector, &sx, &sy)) {
        return false;
    }
    const u16 tn = SectorSupport::flood_foreign(seat, sector, sx, sy, io->m_cities, WarTargetPlan::k_city_cap);
    if (tn == 0u) {
        return false;
    }
    io->m_n = tn;
    const City* c0 = st.m_cities.get_city(io->m_cities[0]);
    if (c0 == nullptr) {
        io->m_n = 0u;
        return false;
    }
    io->m_enemy = c0->get_owner();
    return true;
}

static u8 flood_skip_reason (GameState& st, u16 seat, u16 sector, WarTargetPlan* io) {
    if (io == nullptr) {
        return 2u;
    }
    io->m_n = 0u;
    io->m_enemy = U16_KEY_NULL;
    io->m_sector = sector;
    u16 sx = 0u;
    u16 sy = 0u;
    if (!SectorSupport::find_own_seed(seat, sector, &sx, &sy)) {
        return 0u;
    }
    const u16 tn = SectorSupport::flood_foreign(
        seat, sector, sx, sy, io->m_cities, WarTargetPlan::k_city_cap);
    if (tn == 0u) {
        return 1u;
    }
    io->m_n = tn;
    const City* c0 = st.m_cities.get_city(io->m_cities[0]);
    if (c0 == nullptr) {
        io->m_n = 0u;
        return 2u;
    }
    io->m_enemy = c0->get_owner();
    return 255u;
}

static void note_select (u16 seat, u16 sector) {
    ExpansionState* exp = WarTurnHandler::sec_exp(seat);
    if (exp == nullptr || !exp->ok() || sector >= exp->sec_n()) {
        return;
    }
    if (!exp->visited(sector)) {
        exp->mark(sector);
        (void)exp->path_push(sector);
    }
    exp->set_cur(sector);
    exp->set_have(false);
}

static bool gather_adj_cands (u16 seat, u16* out, u16 cap, u16* out_n) {
    if (out == nullptr || out_n == nullptr || cap == 0u) {
        return false;
    }
    *out_n = 0u;
    const LandSectorAdj* adj = WarTurnHandler::sec_adj();
    const Whiteboard_2B* wb = WarTurnHandler::sec_wb();
    if (adj == nullptr || wb == nullptr || !wb->ok()) {
        return false;
    }
    const u16 sec_n = adj->sec_n();
    if (sec_n == 0u) {
        return false;
    }
    u8* ctrl = new u8[sec_n];
    u8* seen = new u8[sec_n];
    if (ctrl == nullptr || seen == nullptr) {
        delete[] ctrl;
        delete[] seen;
        return false;
    }
    for (u16 i = 0; i < sec_n; ++i) {
        ctrl[i] = 0u;
        seen[i] = 0u;
    }
    for (u16 i = 0; i < sec_n; ++i) {
        if (SectorSupport::has_own_city(seat, i)) {
            ctrl[i] = 1u;
        }
    }
    for (u16 s = 0; s < sec_n; ++s) {
        if (ctrl[s] == 0u) {
            continue;
        }
        if (seen[s] == 0u && *out_n < cap) {
            seen[s] = 1u;
            out[*out_n] = s;
            *out_n = static_cast<u16>(*out_n + 1u);
        }
        for (u16 e = adj->hd(s); e != U16_KEY_NULL; e = adj->nx(e)) {
            const u16 t = adj->to(e);
            if (t >= sec_n || seen[t] != 0u) {
                continue;
            }
            if (*out_n >= cap) {
                break;
            }
            seen[t] = 1u;
            out[*out_n] = t;
            *out_n = static_cast<u16>(*out_n + 1u);
        }
    }
    delete[] ctrl;
    delete[] seen;
    return *out_n > 0u;
}

//================================================================================================================================
//=> - war_target_pick_sector_flood -
//================================================================================================================================

bool war_target_pick_sector_flood (
    GameState& st,
    u16 seat,
    u16 from_x,
    u16 from_y,
    WarTargetPlan* io) {
    if (io == nullptr || seat >= st.m_player_n || st.m_player_states == nullptr) {
        return false;
    }
    const u16 locked = io->m_enemy;
    io->m_n = 0u;
    io->m_sector = U16_KEY_NULL;
    u16 cands[512];
    u16 cand_n = 0u;
    u16 skip_n = 0u;
    if (gather_adj_cands(seat, cands, 512u, &cand_n)) {
        for (u16 i = 0; i < cand_n; ++i) {
            const u16 sector = cands[i];
            const u8 reason = flood_skip_reason(st, seat, sector, io);
            if (reason == 255u) {
                note_select(seat, sector);
                LOG_WAR_SECT_SELECT::LOG(SC_U32(seat), SC_U32(sector), SC_U32(st.m_current_turn));
                return true;
            }
            LOG_WAR_SECT_SKIP::LOG(
                SC_U32(seat), SC_U32(sector), SC_U32(st.m_current_turn), SC_U32(reason));
            skip_n = static_cast<u16>(skip_n + 1u);
        }
    }
    LOG_WAR_SECT_EXHAUST::LOG(SC_U32(seat), SC_U32(st.m_current_turn), SC_U32(skip_n));
    (void)locked;
    (void)from_x;
    (void)from_y;
    st.m_player_states[seat].m_only_lucky_seats_left = 1u;
    io->m_enemy = U16_KEY_NULL;
    io->m_n = 0u;
    io->m_sector = U16_KEY_NULL;
    return false;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
