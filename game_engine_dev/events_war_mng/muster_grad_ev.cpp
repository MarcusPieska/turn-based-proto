//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "muster_grad_ev.h"

#include "city.h"
#include "generate_distance_p2p.h"
#include "game_state.h"
#include "lucky_seat_turn.h"
#include "runtime_statics.h"
#include "unit_add_struct.h"
#include "unit_movement_mng.h"
#include "unit_static_key.h"
#include "unit_utility_helper.h"
#include "whiteboard_mng.h"

//================================================================================================================================
//=> - Static -
//================================================================================================================================

static MusterGradEv* g_mg = nullptr;

//================================================================================================================================
//=> - MusterGradEv -
//================================================================================================================================

MusterGradEv::MusterGradEv () : m_st(nullptr), m_ok(false) {
}

MusterGradEv::~MusterGradEv () {
    clr();
}

void MusterGradEv::clr () {
    m_st = nullptr;
    m_ok = false;
}

bool MusterGradEv::bind (GameState* st) {
    clr();
    if (st == nullptr || st->m_statics == nullptr || st->m_player_states == nullptr || st->m_player_n == 0u) {
        return false;
    }
    if (!m_board.ok()) {
        return false;
    }
    m_st = st;
    return true;
}

u16 MusterGradEv::muster_city (u16 seat) const {
    if (m_st == nullptr || seat >= m_st->m_player_n || m_st->m_player_states == nullptr) {
        return U16_KEY_NULL;
    }
    return m_st->m_player_states[seat].m_muster_city;
}

bool MusterGradEv::set_caps () {
    if (m_st == nullptr || m_st->m_player_states == nullptr) {
        return false;
    }
    for (u16 s = 0; s < m_st->m_player_n; ++s) {
        m_st->m_player_states[s].m_muster_city = U16_KEY_NULL;
    }
    const u16 cn = m_st->m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = m_st->m_cities.get_city(i);
        if (c == nullptr) {
            continue;
        }
        const u16 own = c->get_owner();
        if (own >= m_st->m_player_n) {
            continue;
        }
        if (m_st->m_player_states[own].m_muster_city == U16_KEY_NULL) {
            m_st->m_player_states[own].m_muster_city = i;
        }
    }
    return true;
}

void MusterGradEv::init_sent () {
    u16* turn = m_board.turn();
    u16* rem = m_board.rem();
    if (turn == nullptr || rem == nullptr || m_st == nullptr) {
        return;
    }
    const u32 n = m_st->m_map.tile_n();
    for (u32 i = 0; i < n; ++i) {
        turn[i] = GenerateDistanceP2P::k_turn_sent;
        rem[i] = 0u;
    }
}

void MusterGradEv::mark_flood (u16 seat) {
    if (m_st == nullptr) {
        return;
    }
    const u16 cn = m_st->m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        City* c = m_st->m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        c->set_new_muster_flood(true);
        c->set_in_muster_reach(false);
    }
}

bool MusterGradEv::flood_seat (u16 seat) {
    if (m_st == nullptr || seat >= m_st->m_player_n) {
        return false;
    }
    mark_flood(seat);
    const u16 ci = m_st->m_player_states[seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return true;
    }
    const City* c = m_st->m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != seat) {
        m_st->m_player_states[seat].m_muster_city = U16_KEY_NULL;
        return true;
    }
    u16 dmax = 0u;
    if (!GenerateDistanceP2P::generate(
            *m_st, *m_st->m_statics, c->get_x(), c->get_y(), m_board, seat,
            GenerateDistanceP2P::k_acc_own, &dmax)) {
        m_st->m_player_states[seat].m_muster_city = U16_KEY_NULL;
        return true;
    }
    return true;
}

bool MusterGradEv::build () {
    m_ok = false;
    if (m_st == nullptr || m_st->m_statics == nullptr || !m_board.ok()) {
        return false;
    }
    if (WhiteboardMng::width() != m_st->m_map.width() || WhiteboardMng::height() != m_st->m_map.height()) {
        return false;
    }
    init_sent();
    const u16 seat = LuckySeatTurn::at(*m_st, m_st->m_current_turn);
    if (seat != U16_KEY_NULL && !flood_seat(seat)) {
        return false;
    }
    m_ok = true;
    return true;
}

bool MusterGradEv::refresh_sched () {
    if (m_st == nullptr || m_st->m_statics == nullptr || !m_board.ok()) {
        m_ok = false;
        return false;
    }
    if (WhiteboardMng::width() != m_st->m_map.width() || WhiteboardMng::height() != m_st->m_map.height()) {
        m_ok = false;
        return false;
    }
    if (m_st->m_current_turn == 0u) {
        return build();
    }
    const u16 seat = LuckySeatTurn::at(*m_st, m_st->m_current_turn);
    if (seat == U16_KEY_NULL) {
        m_ok = true;
        return true;
    }
    if (!flood_seat(seat)) {
        m_ok = false;
        return false;
    }
    m_ok = true;
    return true;
}

bool MusterGradEv::feed_unit (const UnitAddStruct& u) const {
    if (m_st == nullptr || m_st->m_statics == nullptr) {
        return false;
    }
    if (u.m_in_campaign != 0u || u.m_in_army != 0u || u.m_being_extended != 0u) {
        return false;
    }
    if (u.m_x == U16_KEY_NULL || u.m_y == U16_KEY_NULL) {
        return false;
    }
    const u16 typ_n = m_st->m_statics->unit().get_item_count();
    if (u.m_unit_typ_idx >= typ_n) {
        return false;
    }
    const u16 ut = m_st->m_statics->unit().get_item(UnitStaticDataKey::from_raw(u.m_unit_typ_idx)).type;
    return UnitUtilityHelper::is_type_for_land_army(ut);
}

bool MusterGradEv::step_one (UnitAddKey key) {
    if (!m_ok || m_st == nullptr || !key.is_valid()) {
        return false;
    }
    UnitAddStruct* u = m_st->m_units.get_unit_add(key);
    if (u == nullptr || !feed_unit(*u)) {
        return false;
    }
    const u16 seat = u->m_player_idx;
    const u16 mi = muster_city(seat);
    if (mi == U16_KEY_NULL) {
        return false;
    }
    const City* m = m_st->m_cities.get_city(mi);
    if (m == nullptr) {
        return false;
    }
    if (u->m_x == m->get_x() && u->m_y == m->get_y()) {
        return false;
    }
    const u16* turn = m_board.turn();
    if (turn == nullptr) {
        return false;
    }
    const u16 w = m_st->m_map.width();
    const u32 i = static_cast<u32>(u->m_y) * static_cast<u32>(w) + static_cast<u32>(u->m_x);
    if (turn[i] == GenerateDistanceP2P::k_turn_sent) {
        return false;
    }
    bool any = false;
    for (;;) {
        u = m_st->m_units.get_unit_add(key);
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            break;
        }
        if (u->m_x == m->get_x() && u->m_y == m->get_y()) {
            break;
        }
        const WalkP2P::StepRes step = m_board.peek(*m_st, u->m_x, u->m_y);
        if (!step.have) {
            break;
        }
        if (!UnitMovementMng::can_step(*m_st, key, step.nx, step.ny, nullptr)) {
            break;
        }
        if (!UnitMovementMng::apply_step(*m_st, key, step.nx, step.ny)) {
            break;
        }
        any = true;
        u = m_st->m_units.get_unit_add(key);
        if (u != nullptr && u->m_x == m->get_x() && u->m_y == m->get_y()) {
            break;
        }
    }
    return any;
}

bool MusterGradEv::begin (GameState& st) {
    clear();
    g_mg = new MusterGradEv();
    if (!g_mg->bind(&st) || !g_mg->set_caps() || !g_mg->build()) {
        clear();
        return false;
    }
    return true;
}

void MusterGradEv::clear () {
    if (g_mg != nullptr) {
        delete g_mg;
        g_mg = nullptr;
    }
}

void MusterGradEv::pulse (GameState& st) {
    if (g_mg == nullptr || g_mg->m_st != &st) {
        return;
    }
    if (!g_mg->set_caps() || !g_mg->refresh_sched()) {
        g_mg->m_ok = false;
    }
}

bool MusterGradEv::step_feed (UnitAddKey key) {
    if (g_mg == nullptr) {
        return false;
    }
    return g_mg->step_one(key);
}

bool MusterGradEv::at_muster (UnitAddKey key) {
    if (g_mg == nullptr || g_mg->m_st == nullptr || !key.is_valid()) {
        return false;
    }
    const UnitAddStruct* u = g_mg->m_st->m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL || u->m_y == U16_KEY_NULL) {
        return false;
    }
    const u16 mi = g_mg->muster_city(u->m_player_idx);
    if (mi == U16_KEY_NULL) {
        return false;
    }
    const City* m = g_mg->m_st->m_cities.get_city(mi);
    if (m == nullptr) {
        return false;
    }
    return u->m_x == m->get_x() && u->m_y == m->get_y();
}

bool MusterGradEv::ok () {
    return g_mg != nullptr && g_mg->m_ok;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
