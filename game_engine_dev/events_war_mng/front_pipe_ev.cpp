//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "front_pipe_ev.h"

#include "army_general.h"
#include "city.h"
#include "generate_distance_p2p.h"
#include "game_state.h"
#include "log_dbg.h"
#include "runtime_statics.h"
#include "unit_add_struct.h"
#include "unit_group_management.h"
#include "unit_movement_mng.h"
#include "unit_static_key.h"
#include "unit_utility_helper.h"
#include "walk_p2p.h"

//================================================================================================================================
//=> - Static -
//================================================================================================================================

FrontPipeEv::Slot* FrontPipeEv::s_slots = nullptr;
u16 FrontPipeEv::s_n = 0u;
u16 FrontPipeEv::s_min_n = 10u;
GameState* FrontPipeEv::s_st = nullptr;

namespace {
static unsigned board_reach (const WalkP2P* board, u16 x, u16 y) {
    if (board == nullptr || !board->ok()) {
        return 2u;
    }
    const u16* tarr = board->turn();
    const u16 bw = board->w();
    const u16 bh = board->h();
    if (tarr == nullptr || x >= bw || y >= bh) {
        return 2u;
    }
    const u32 i = static_cast<u32>(y) * static_cast<u32>(bw) + static_cast<u32>(x);
    return (tarr[i] != GenerateDistanceP2P::k_turn_sent) ? 1u : 0u;
}

cstr knm (u8 k) {
    switch (k) {
    case 0u: return "no_board";
    case 1u: return "dead";
    case 2u: return "peek";
    case 3u: return "can_step";
    case 4u: return "apply";
    default: return "?";
    }
}
cstr pnm (u8 r) {
    switch (r) {
    case 0u: return "Ok";
    case 1u: return "NotReady";
    case 2u: return "BadPos";
    case 3u: return "Unreach";
    case 4u: return "NoDown";
    case 5u: return "Cost";
    default: return "?";
    }
}
cstr snm (u8 r) {
    switch (r) {
    case 0u: return "Ok";
    case 1u: return "BadUnit";
    case 2u: return "Extending";
    case 3u: return "Oob";
    case 4u: return "SameTile";
    case 5u: return "Domain";
    case 6u: return "Cost";
    case 7u: return "NoMp";
    case 8u: return "Entry";
    default: return "?";
    }
}
}

//================================================================================================================================
//=> - FrontPipeEv -
//================================================================================================================================

bool FrontPipeEv::begin (GameState& st) {
    clear();
    if (st.m_player_n == 0u) {
        return false;
    }
    s_st = &st;
    s_n = st.m_player_n;
    s_slots = new Slot[s_n];
    for (u16 i = 0; i < s_n; ++i) {
        s_slots[i].m_board = nullptr;
        s_slots[i].m_hd = U16_KEY_NULL;
        s_slots[i].m_army = U16_KEY_NULL;
        s_slots[i].m_lnx = 0u;
        s_slots[i].m_lny = 0u;
        s_slots[i].m_lcsr = static_cast<u8>(CanStepFail::Ok);
        s_slots[i].m_dx = 0u;
        s_slots[i].m_dy = 0u;
        s_slots[i].m_ok = false;
    }
    return true;
}

void FrontPipeEv::clear () {
    if (s_slots != nullptr) {
        for (u16 i = 0; i < s_n; ++i) {
            delete s_slots[i].m_board;
            s_slots[i].m_board = nullptr;
        }
        delete[] s_slots;
        s_slots = nullptr;
    }
    s_n = 0u;
    s_st = nullptr;
}

bool FrontPipeEv::ok (u16 seat) {
    return s_slots != nullptr && seat < s_n && s_st != nullptr;
}

bool FrontPipeEv::busy (u16 seat) {
    if (!ok(seat)) {
        return false;
    }
    return s_slots[seat].m_ok && s_slots[seat].m_hd != U16_KEY_NULL;
}

u16 FrontPipeEv::army (u16 seat) {
    return ok(seat) ? s_slots[seat].m_army : U16_KEY_NULL;
}

void FrontPipeEv::set_army (u16 seat, u16 hd) {
    if (ok(seat)) {
        s_slots[seat].m_army = hd;
    }
}

u16 FrontPipeEv::dest_x (u16 seat) {
    return ok(seat) ? s_slots[seat].m_dx : 0u;
}

u16 FrontPipeEv::dest_y (u16 seat) {
    return ok(seat) ? s_slots[seat].m_dy : 0u;
}

UnitAddKey FrontPipeEv::hd (u16 seat) {
    if (!ok(seat) || s_slots[seat].m_hd == U16_KEY_NULL) {
        return UnitAddKey::None();
    }
    return UnitAddKey::from_raw(s_slots[seat].m_hd);
}

void FrontPipeEv::drop (u16 seat) {
    if (!ok(seat)) {
        return;
    }
    delete s_slots[seat].m_board;
    s_slots[seat].m_board = nullptr;
    s_slots[seat].m_ok = false;
}

u16 FrontPipeEv::min_n () {
    return s_min_n;
}

u16 FrontPipeEv::count_cap (GameState& st, u16 seat) {
    if (st.m_player_states == nullptr || st.m_statics == nullptr || seat >= st.m_player_n) {
        return 0u;
    }
    const u16 ci = st.m_player_states[seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return 0u;
    }
    const City* c = st.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != seat) {
        return 0u;
    }
    u16 n = 0u;
    u16 cur = st.m_map.get_unit_hd(c->get_x(), c->get_y());
    while (cur != U16_KEY_NULL) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        const u16 next_tile = u->m_next_unit_on_tile;
        if (u->m_player_idx == seat && u->m_health > 0u && u->m_in_campaign == 0u && u->m_in_army == 0u) {
            UnitAddKey g = UnitAddKey::from_raw(cur);
            while (g.is_valid()) {
                const UnitAddStruct* gu = st.m_units.get_unit_add(g);
                if (gu == nullptr) {
                    break;
                }
                if (gu->m_player_idx == seat && gu->m_health > 0u) {
                    const u16 ut = st.m_statics->unit().get_item(
                        UnitStaticDataKey::from_raw(gu->m_unit_typ_idx)).type;
                    if (UnitUtilityHelper::is_type_for_land_army(ut)) {
                        n = static_cast<u16>(n + 1u);
                    }
                }
                if (gu->m_next_unit_in_group == U16_KEY_NULL) {
                    break;
                }
                g = UnitAddKey::from_raw(gu->m_next_unit_in_group);
            }
        }
        cur = next_tile;
    }
    return n;
}

bool FrontPipeEv::peel_cap (GameState& st, u16 seat, UnitAddKey* out_hd) {
    if (out_hd == nullptr || st.m_player_states == nullptr || seat >= st.m_player_n) {
        return false;
    }
    const u16 ci = st.m_player_states[seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return false;
    }
    const City* c = st.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != seat) {
        return false;
    }
    UnitAddKey head = UnitAddKey::None();
    if (!UnitGroupManagement::muster_peel_to_front(st, c->get_x(), c->get_y(), seat, &head)) {
        return false;
    }
    if (!head.is_valid()) {
        return false;
    }
    *out_hd = head;
    return true;
}

bool FrontPipeEv::pack_path (GameState& st, u16 seat, u16 sx, u16 sy, u16 dx, u16 dy) {
    if (!ok(seat) || st.m_statics == nullptr) {
        return false;
    }
    Slot& sl = s_slots[seat];
    if (sl.m_board == nullptr) {
        sl.m_board = new WalkP2P();
    }
    if (!sl.m_board->ok()) {
        delete sl.m_board;
        sl.m_board = nullptr;
        sl.m_ok = false;
        return false;
    }
    static const u8 k_acc[3] = {
        GenerateDistanceP2P::k_acc_own_free,
        GenerateDistanceP2P::k_acc_non_peace,
        GenerateDistanceP2P::k_acc_none
    };
    u16 dmax = 0u;
    bool packed = false;
    for (u16 i = 0; i < 3u; ++i) {
        if (GenerateDistanceP2P::generate(
                st, *st.m_statics, sx, sy, dx, dy, *sl.m_board, seat, k_acc[i], &dmax)) {
            packed = true;
            break;
        }
    }
    if (!packed) {
        sl.m_ok = false;
        LOG_PATH_PACK::LOG(
            0u, SC_U32(seat), SC_U32(sx), SC_U32(sy), SC_U32(dx), SC_U32(dy), 0u,
            SC_U32(st.m_current_turn));
        return false;
    }
    sl.m_dx = dx;
    sl.m_dy = dy;
    sl.m_ok = true;
    LOG_PATH_PACK::LOG(
        0u, SC_U32(seat), SC_U32(sx), SC_U32(sy), SC_U32(dx), SC_U32(dy), 1u,
        SC_U32(st.m_current_turn));
    return true;
}

bool FrontPipeEv::try_depart (GameState& st, u16 seat, u16 dx, u16 dy) {
    if (!ok(seat) || busy(seat)) {
        return false;
    }
    if (count_cap(st, seat) < s_min_n) {
        return false;
    }
    u16 cx = 0u;
    u16 cy = 0u;
    if (st.m_player_states == nullptr) {
        return false;
    }
    const u16 ci = st.m_player_states[seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return false;
    }
    const City* c = st.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != seat) {
        return false;
    }
    cx = c->get_x();
    cy = c->get_y();
    if (!pack_path(st, seat, cx, cy, dx, dy)) {
        return false;
    }
    UnitAddKey head = UnitAddKey::None();
    if (!peel_cap(st, seat, &head)) {
        drop(seat);
        return false;
    }
    UnitMovementMng::set_grp_campaign(st, head, 1u);
    s_slots[seat].m_hd = head.value();
    return true;
}

bool FrontPipeEv::hd_at_dest (GameState& st, u16 seat) {
    if (!busy(seat)) {
        return false;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(s_slots[seat].m_hd));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    return u->m_x == s_slots[seat].m_dx && u->m_y == s_slots[seat].m_dy;
}

u8 FrontPipeEv::last_csr (u16 seat) {
    return ok(seat) ? s_slots[seat].m_lcsr : static_cast<u8>(CanStepFail::Ok);
}

u16 FrontPipeEv::last_nx (u16 seat) {
    return ok(seat) ? s_slots[seat].m_lnx : 0u;
}

u16 FrontPipeEv::last_ny (u16 seat) {
    return ok(seat) ? s_slots[seat].m_lny : 0u;
}

bool FrontPipeEv::peek_at (GameState& st, u16 seat, u16 x, u16 y, u16* nx, u16* ny) {
    if (!busy(seat) || s_slots[seat].m_board == nullptr || nx == nullptr || ny == nullptr) {
        return false;
    }
    const WalkP2P::StepRes r = s_slots[seat].m_board->peek(st, x, y);
    if (!r.have) {
        return false;
    }
    *nx = r.nx;
    *ny = r.ny;
    return true;
}

bool FrontPipeEv::step_walk (GameState& st, u16 seat) {
    if (!busy(seat) || s_slots[seat].m_board == nullptr) {
        drop(seat);
        return false;
    }
    Slot& sl = s_slots[seat];
    sl.m_lcsr = static_cast<u8>(CanStepFail::Ok);
    sl.m_lnx = 0u;
    sl.m_lny = 0u;
    const UnitAddKey key = UnitAddKey::from_raw(sl.m_hd);
    UnitMovementMng::set_grp_campaign(st, key, 1u);
    UnitAddStruct* u = st.m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        LOG_FRONT_WALK_STALL::LOG(
            SC_U32(seat), SC_U32(sl.m_hd), 0u, 0u, 0u, 0u, SC_U32(sl.m_dx), SC_U32(sl.m_dy),
            1u, knm(1u), 0u, pnm(0u), 0u, snm(0u), 0, 0, 0, SC_U32(st.m_current_turn));
        sl.m_hd = U16_KEY_NULL;
        drop(seat);
        return false;
    }
    if (u->m_x == sl.m_dx && u->m_y == sl.m_dy) {
        return false;
    }
    bool any = false;
    for (;;) {
        u = st.m_units.get_unit_add(key);
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            LOG_FRONT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_hd), 0u, 0u, 0u, 0u, SC_U32(sl.m_dx), SC_U32(sl.m_dy),
                1u, knm(1u), 0u, pnm(0u), 0u, snm(0u), 0, 0, 0, SC_U32(st.m_current_turn));
            break;
        }
        const u16 ux = u->m_x;
        const u16 uy = u->m_y;
        if (ux == sl.m_dx && uy == sl.m_dy) {
            break;
        }
        const WalkP2P::StepRes step = sl.m_board->peek(st, ux, uy);
        if (!step.have) {
            const i16 gmin = UnitMovementMng::grp_min_mvt(st, key);
            const u8 pr = static_cast<u8>(step.reason);
            LOG_FRONT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_hd), SC_U32(ux), SC_U32(uy), 0u, 0u,
                SC_U32(sl.m_dx), SC_U32(sl.m_dy), 2u, knm(2u), SC_U32(pr), pnm(pr), 0u, snm(0u),
                static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), 0,
                SC_U32(st.m_current_turn));
            LOG_WAR_MUSTER_PEEK_FAIL::LOG(
                SC_U32(seat), SC_U32(key.value()), SC_U32(pr),
                SC_U32(ux), SC_U32(uy), SC_U32(st.m_current_turn));
            break;
        }
        i16 step_cost = 0;
        const CanStepFail csr = UnitMovementMng::can_step_reason(st, key, step.nx, step.ny, &step_cost);
        if (csr != CanStepFail::Ok) {
            sl.m_lcsr = static_cast<u8>(csr);
            sl.m_lnx = step.nx;
            sl.m_lny = step.ny;
            const i16 gmin = UnitMovementMng::grp_min_mvt(st, key);
            const i16 cost_now = UnitMovementMng::tile_cost(st, ux, uy, step.nx, step.ny);
            const u8 pr = static_cast<u8>(step.reason);
            const u8 sr = static_cast<u8>(csr);
            if (csr != CanStepFail::NoMp) {
                LOG_FRONT_WALK_STALL::LOG(
                    SC_U32(seat), SC_U32(sl.m_hd), SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                    SC_U32(sl.m_dx), SC_U32(sl.m_dy), 3u, knm(3u), SC_U32(pr), pnm(pr), SC_U32(sr), snm(sr),
                    static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), static_cast<int>(cost_now),
                    SC_U32(st.m_current_turn));
                LOG_PATH_STEP_TILE::LOG(
                    0u, SC_U32(seat), SC_U32(sl.m_hd), SC_U32(ux), SC_U32(uy),
                    SC_U32(step.nx), SC_U32(step.ny), SC_U32(st.m_map.get_terrain(step.nx, step.ny)),
                    board_reach(sl.m_board, step.nx, step.ny), SC_U32(sr), SC_U32(st.m_current_turn));
                LOG_WAR_MUSTER_CAN_STEP_FAIL::LOG(
                    SC_U32(seat), SC_U32(key.value()), SC_U32(sr),
                    SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                    SC_U32(st.m_current_turn));
                LOG_WAR_MUSTER_CAN_STEP_DIAG::LOG(
                    SC_U32(seat), SC_U32(key.value()), SC_U32(sr),
                    static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), static_cast<int>(cost_now),
                    SC_U32(static_cast<u16>(u->m_next_unit_in_group)), SC_U32(ux), SC_U32(uy),
                    SC_U32(step.nx), SC_U32(step.ny), SC_U32(st.m_current_turn));
            }
            (void)step_cost;
            break;
        }
        if (!UnitMovementMng::apply_step(st, key, step.nx, step.ny)) {
            const i16 gmin = UnitMovementMng::grp_min_mvt(st, key);
            LOG_FRONT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_hd), SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                SC_U32(sl.m_dx), SC_U32(sl.m_dy), 4u, knm(4u), 0u, pnm(0u), 0u, snm(0u),
                static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), static_cast<int>(step_cost),
                SC_U32(st.m_current_turn));
            break;
        }
        ArmyGeneral::stamp_moved(st, seat, sl.m_hd);
        any = true;
    }
    (void)any;
    return !hd_at_dest(st, seat) && busy(seat);
}

bool FrontPipeEv::repath_here (GameState& st, u16 seat) {
    if (!busy(seat)) {
        return false;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(s_slots[seat].m_hd));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    const u16 sx = u->m_x;
    const u16 sy = u->m_y;
    const u16 dx = s_slots[seat].m_dx;
    const u16 dy = s_slots[seat].m_dy;
    const u16 saved_hd = s_slots[seat].m_hd;
    const u16 saved_army = s_slots[seat].m_army;
    if (!pack_path(st, seat, sx, sy, dx, dy)) {
        s_slots[seat].m_hd = saved_hd;
        s_slots[seat].m_army = saved_army;
        return false;
    }
    s_slots[seat].m_hd = saved_hd;
    s_slots[seat].m_army = saved_army;
    return true;
}

FrontPipeEv::ArrRes FrontPipeEv::try_arr (GameState& st, u16 seat) {
    if (!busy(seat)) {
        return ArrRes::Fail;
    }
    Slot& sl = s_slots[seat];
    const UnitAddKey peel = UnitAddKey::from_raw(sl.m_hd);
    UnitAddStruct* pu = st.m_units.get_unit_add(peel);
    if (pu == nullptr || pu->m_x == U16_KEY_NULL) {
        sl.m_hd = U16_KEY_NULL;
        drop(seat);
        return ArrRes::Fail;
    }
    const u16 px = pu->m_x;
    const u16 py = pu->m_y;
    UnitMovementMng::set_grp_army(st, peel, 1u);
    UnitMovementMng::set_grp_campaign(st, peel, 1u);
    UnitAddStruct* au = nullptr;
    if (sl.m_army != U16_KEY_NULL) {
        au = st.m_units.get_unit_add(UnitAddKey::from_raw(sl.m_army));
        if (au == nullptr || au->m_x == U16_KEY_NULL || au->m_player_idx != seat) {
            au = nullptr;
        }
    }
    if (au != nullptr && au->m_x == px && au->m_y == py) {
        UnitAddKey one = UnitAddKey::None();
        if (!UnitGroupManagement::form_one_tile_army(st, px, py, seat, &one) || !one.is_valid()) {
            UnitAddKey heads[2];
            heads[0] = UnitAddKey::from_raw(sl.m_army);
            heads[1] = peel;
            if (sl.m_army != sl.m_hd
                && UnitMovementMng::flatten_groups(st, heads, 2u, &one) && one.is_valid()) {
                UnitMovementMng::set_grp_army(st, one, 1u);
                UnitMovementMng::set_grp_campaign(st, one, 1u);
            } else {
                one = peel;
            }
        }
        sl.m_army = one.value();
        sl.m_hd = U16_KEY_NULL;
        drop(seat);
        return ArrRes::Merged;
    }
    if (au != nullptr) {
        const u16 ax = au->m_x;
        const u16 ay = au->m_y;
        if (!pack_path(st, seat, px, py, ax, ay)) {
            UnitAddKey one = UnitAddKey::None();
            if (UnitGroupManagement::form_one_tile_army(st, px, py, seat, &one) && one.is_valid()) {
                sl.m_army = one.value();
            } else {
                sl.m_army = sl.m_hd;
            }
            sl.m_hd = U16_KEY_NULL;
            return ArrRes::Parked;
        }
        return ArrRes::Repath;
    }
    UnitAddKey one = UnitAddKey::None();
    if (UnitGroupManagement::form_one_tile_army(st, px, py, seat, &one) && one.is_valid()) {
        sl.m_army = one.value();
    } else {
        sl.m_army = sl.m_hd;
    }
    sl.m_hd = U16_KEY_NULL;
    drop(seat);
    return ArrRes::Parked;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
