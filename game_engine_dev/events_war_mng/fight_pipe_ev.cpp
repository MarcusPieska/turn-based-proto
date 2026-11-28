//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "fight_pipe_ev.h"

#include "army_general.h"
#include "city.h"
#include "front_pipe_ev.h"
#include "generate_distance_p2p.h"
#include "game_state.h"
#include "log_dbg.h"
#include "runtime_statics.h"
#include "sector_path_gradients.h"
#include "unit_add_struct.h"
#include "unit_movement_mng.h"
#include "walk_p2p.h"

//================================================================================================================================
//=> - Static -
//================================================================================================================================

FightPipeEv::Slot* FightPipeEv::s_slots = nullptr;
u16 FightPipeEv::s_n = 0u;
GameState* FightPipeEv::s_st = nullptr;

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
//=> - FightPipeEv -
//================================================================================================================================

bool FightPipeEv::begin (GameState& st) {
    clear();
    if (st.m_player_n == 0u) {
        return false;
    }
    s_st = &st;
    s_n = st.m_player_n;
    s_slots = new Slot[s_n];
    for (u16 i = 0; i < s_n; ++i) {
        Slot& sl = s_slots[i];
        sl.m_board = nullptr;
        sl.m_spg = nullptr;
        sl.m_spg_i = U16_KEY_NULL;
        sl.m_army = U16_KEY_NULL;
        sl.m_sector = U16_KEY_NULL;
        sl.m_enemy = U16_KEY_NULL;
        sl.m_city_n = 0u;
        sl.m_city_i = 0u;
        sl.m_city = U16_KEY_NULL;
        sl.m_tx = 0u;
        sl.m_ty = 0u;
        sl.m_dx = 0u;
        sl.m_dy = 0u;
        sl.m_stay = U16_KEY_NULL;
        sl.m_occupy = U16_KEY_NULL;
        sl.m_bad_cn = 0u;
        sl.m_bad_en = 0u;
        sl.m_at_war = 0u;
        sl.m_via_spg = 0u;
        sl.m_lcsr = static_cast<u8>(CanStepFail::Ok);
        sl.m_lnx = 0u;
        sl.m_lny = 0u;
        sl.m_march = false;
        for (u16 j = 0; j < WarTargetPlan::k_city_cap; ++j) {
            sl.m_cities[j] = U16_KEY_NULL;
            sl.m_bad_c[j] = U16_KEY_NULL;
        }
        for (u16 j = 0; j < 16u; ++j) {
            sl.m_bad_e[j] = U16_KEY_NULL;
        }
    }
    return true;
}

void FightPipeEv::clear () {
    if (s_slots != nullptr) {
        for (u16 i = 0; i < s_n; ++i) {
            if (s_slots[i].m_spg != nullptr && s_slots[i].m_spg_i != U16_KEY_NULL) {
                s_slots[i].m_spg->release(s_slots[i].m_spg_i);
            }
            delete s_slots[i].m_board;
            s_slots[i].m_board = nullptr;
            s_slots[i].m_spg = nullptr;
            s_slots[i].m_spg_i = U16_KEY_NULL;
        }
        delete[] s_slots;
        s_slots = nullptr;
    }
    s_n = 0u;
    s_st = nullptr;
}

bool FightPipeEv::ok (u16 seat) {
    return s_slots != nullptr && seat < s_n && s_st != nullptr;
}

bool FightPipeEv::sync_army (GameState& st, u16 seat) {
    if (!ok(seat)) {
        return false;
    }
    Slot& sl = s_slots[seat];
    if (sl.m_army != U16_KEY_NULL) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(sl.m_army));
        if (u != nullptr && u->m_x != U16_KEY_NULL && u->m_player_idx == seat && u->m_health > 0u) {
            return true;
        }
    }
    const u16 fa = FrontPipeEv::army(seat);
    if (fa == U16_KEY_NULL) {
        sl.m_army = U16_KEY_NULL;
        return false;
    }
    const UnitAddStruct* au = st.m_units.get_unit_add(UnitAddKey::from_raw(fa));
    if (au == nullptr || au->m_x == U16_KEY_NULL || au->m_player_idx != seat) {
        sl.m_army = U16_KEY_NULL;
        return false;
    }
    sl.m_army = fa;
    return true;
}

u16 FightPipeEv::army (u16 seat) {
    return ok(seat) ? s_slots[seat].m_army : U16_KEY_NULL;
}

void FightPipeEv::set_army (u16 seat, u16 hd) {
    if (!ok(seat)) {
        return;
    }
    s_slots[seat].m_army = hd;
    FrontPipeEv::set_army(seat, hd);
}

u16 FightPipeEv::sector (u16 seat) {
    return ok(seat) ? s_slots[seat].m_sector : U16_KEY_NULL;
}

void FightPipeEv::set_sector (u16 seat, u16 sec) {
    if (ok(seat)) {
        s_slots[seat].m_sector = sec;
    }
}

u16 FightPipeEv::enemy (u16 seat) {
    return ok(seat) ? s_slots[seat].m_enemy : U16_KEY_NULL;
}

void FightPipeEv::set_enemy (u16 seat, u16 foe) {
    if (!ok(seat)) {
        return;
    }
    if (s_slots[seat].m_enemy != foe) {
        s_slots[seat].m_at_war = 0u;
    }
    s_slots[seat].m_enemy = foe;
}

bool FightPipeEv::at_war (u16 seat) {
    return ok(seat) && s_slots[seat].m_at_war != 0u;
}

void FightPipeEv::set_at_war (u16 seat, bool v) {
    if (ok(seat)) {
        s_slots[seat].m_at_war = v ? 1u : 0u;
    }
}

bool FightPipeEv::city_bad (u16 seat, u16 city) {
    if (!ok(seat) || city == U16_KEY_NULL) {
        return false;
    }
    const Slot& sl = s_slots[seat];
    for (u16 i = 0; i < sl.m_bad_cn; ++i) {
        if (sl.m_bad_c[i] == city) {
            return true;
        }
    }
    return false;
}

bool FightPipeEv::enemy_bad (u16 seat, u16 foe) {
    if (!ok(seat) || foe == U16_KEY_NULL) {
        return false;
    }
    const Slot& sl = s_slots[seat];
    for (u16 i = 0; i < sl.m_bad_en; ++i) {
        if (sl.m_bad_e[i] == foe) {
            return true;
        }
    }
    return false;
}

void FightPipeEv::note_bad_city (u16 seat, u16 city) {
    if (!ok(seat) || city == U16_KEY_NULL || city_bad(seat, city)) {
        return;
    }
    Slot& sl = s_slots[seat];
    if (sl.m_bad_cn < WarTargetPlan::k_city_cap) {
        sl.m_bad_c[sl.m_bad_cn++] = city;
    }
}

void FightPipeEv::note_bad_enemy (u16 seat, u16 foe) {
    if (!ok(seat) || foe == U16_KEY_NULL || enemy_bad(seat, foe)) {
        return;
    }
    Slot& sl = s_slots[seat];
    if (sl.m_bad_en < 16u) {
        sl.m_bad_e[sl.m_bad_en++] = foe;
    }
}

bool FightPipeEv::apply_plan (u16 seat, const WarTargetPlan& plan) {
    if (!ok(seat) || plan.m_n == 0u || enemy_bad(seat, plan.m_enemy)) {
        return false;
    }
    Slot& sl = s_slots[seat];
    u16 n = 0u;
    for (u16 i = 0; i < plan.m_n; ++i) {
        if (city_bad(seat, plan.m_cities[i])) {
            continue;
        }
        sl.m_cities[n++] = plan.m_cities[i];
    }
    if (n == 0u) {
        return false;
    }
    if (sl.m_enemy != plan.m_enemy) {
        sl.m_at_war = 0u;
    }
    sl.m_enemy = plan.m_enemy;
    sl.m_sector = plan.m_sector;
    sl.m_city_n = n;
    sl.m_city_i = 0u;
    sl.m_city = U16_KEY_NULL;
    return true;
}

bool FightPipeEv::next_city (GameState& st, u16 seat, u16* out_idx, u16* ox, u16* oy) {
    if (!ok(seat) || out_idx == nullptr || ox == nullptr || oy == nullptr) {
        return false;
    }
    Slot& sl = s_slots[seat];
    while (sl.m_city_i < sl.m_city_n) {
        const u16 cidx = sl.m_cities[sl.m_city_i++];
        if (city_bad(seat, cidx)) {
            continue;
        }
        City* c = st.m_cities.get_city(cidx);
        if (c == nullptr) {
            continue;
        }
        const u16 own = c->get_owner();
        if (own == seat || own >= st.m_player_n || enemy_bad(seat, own)) {
            continue;
        }
        if (st.m_player_states != nullptr
            && (st.m_player_states[own].m_is_active == 0u
                || st.m_player_states[own].m_lucky != 0u)) {
            continue;
        }
        sl.m_city = cidx;
        sl.m_tx = c->get_x();
        sl.m_ty = c->get_y();
        if (sl.m_enemy == U16_KEY_NULL || sl.m_enemy != own) {
            if (sl.m_enemy != own) {
                sl.m_at_war = 0u;
            }
            sl.m_enemy = own;
        }
        *out_idx = cidx;
        *ox = sl.m_tx;
        *oy = sl.m_ty;
        return true;
    }
    sl.m_city = U16_KEY_NULL;
    return false;
}

bool FightPipeEv::set_city (GameState& st, u16 seat, u16 cidx) {
    if (!ok(seat) || cidx == U16_KEY_NULL) {
        return false;
    }
    City* c = st.m_cities.get_city(cidx);
    if (c == nullptr) {
        return false;
    }
    const u16 own = c->get_owner();
    if (own == seat || own >= st.m_player_n) {
        return false;
    }
    Slot& sl = s_slots[seat];
    if (sl.m_enemy != own) {
        sl.m_at_war = 0u;
        sl.m_enemy = own;
    }
    sl.m_city = cidx;
    sl.m_tx = c->get_x();
    sl.m_ty = c->get_y();
    return true;
}

u16 FightPipeEv::city_idx (u16 seat) {
    return ok(seat) ? s_slots[seat].m_city : U16_KEY_NULL;
}

u16 FightPipeEv::city_x (u16 seat) {
    return ok(seat) ? s_slots[seat].m_tx : 0u;
}

u16 FightPipeEv::city_y (u16 seat) {
    return ok(seat) ? s_slots[seat].m_ty : 0u;
}

bool FightPipeEv::pack_march (GameState& st, u16 seat, u16 dx, u16 dy) {
    if (!ok(seat) || st.m_statics == nullptr || s_slots[seat].m_army == U16_KEY_NULL) {
        return false;
    }
    Slot& sl = s_slots[seat];
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(sl.m_army));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    drop_march(seat);
    static const u8 k_acc[3] = {
        GenerateDistanceP2P::k_acc_non_peace,
        GenerateDistanceP2P::k_acc_own_free,
        GenerateDistanceP2P::k_acc_none
    };
    if (sl.m_board == nullptr) {
        sl.m_board = new WalkP2P();
    }
    if (sl.m_board != nullptr && sl.m_board->ok()) {
        u16 dmax = 0u;
        for (u16 i = 0; i < 3u; ++i) {
            if (GenerateDistanceP2P::generate(
                    st, *st.m_statics, u->m_x, u->m_y, dx, dy, *sl.m_board, seat, k_acc[i], &dmax)) {
                sl.m_dx = dx;
                sl.m_dy = dy;
                sl.m_via_spg = 0u;
                sl.m_march = true;
                LOG_PATH_PACK::LOG(
                    1u, SC_U32(seat), SC_U32(u->m_x), SC_U32(u->m_y), SC_U32(dx), SC_U32(dy), 1u,
                    SC_U32(st.m_current_turn));
                return true;
            }
        }
    }
    u16 slot = U16_KEY_NULL;
    SectorPathGradients* spg = SectorPathGradients::pool_acq(&slot);
    if (spg == nullptr || slot == U16_KEY_NULL) {
        sl.m_march = false;
        LOG_PATH_PACK::LOG(
            1u, SC_U32(seat), SC_U32(u->m_x), SC_U32(u->m_y), SC_U32(dx), SC_U32(dy), 0u,
            SC_U32(st.m_current_turn));
        return false;
    }
    bool packed = false;
    for (u16 i = 0; i < 3u; ++i) {
        if (spg->pack_path(slot, st, *st.m_statics, u->m_x, u->m_y, dx, dy, seat, k_acc[i])
            && spg->ok(slot)) {
            packed = true;
            break;
        }
        spg->release(slot);
        slot = U16_KEY_NULL;
        spg = SectorPathGradients::pool_acq(&slot);
        if (spg == nullptr || slot == U16_KEY_NULL) {
            break;
        }
    }
    if (!packed) {
        if (spg != nullptr && slot != U16_KEY_NULL) {
            spg->release(slot);
        }
        sl.m_march = false;
        LOG_PATH_PACK::LOG(
            1u, SC_U32(seat), SC_U32(u->m_x), SC_U32(u->m_y), SC_U32(dx), SC_U32(dy), 0u,
            SC_U32(st.m_current_turn));
        return false;
    }
    sl.m_spg = spg;
    sl.m_spg_i = slot;
    sl.m_dx = dx;
    sl.m_dy = dy;
    sl.m_via_spg = 1u;
    sl.m_march = true;
    LOG_PATH_PACK::LOG(
        1u, SC_U32(seat), SC_U32(u->m_x), SC_U32(u->m_y), SC_U32(dx), SC_U32(dy), 1u,
        SC_U32(st.m_current_turn));
    return true;
}

bool FightPipeEv::have_march (u16 seat, u16 dx, u16 dy) {
    if (!ok(seat) || !s_slots[seat].m_march || s_slots[seat].m_dx != dx || s_slots[seat].m_dy != dy) {
        return false;
    }
    if (s_slots[seat].m_via_spg != 0u) {
        return s_slots[seat].m_spg != nullptr && s_slots[seat].m_spg_i != U16_KEY_NULL;
    }
    return s_slots[seat].m_board != nullptr;
}

u8 FightPipeEv::last_csr (u16 seat) {
    return ok(seat) ? s_slots[seat].m_lcsr : static_cast<u8>(CanStepFail::Ok);
}

u16 FightPipeEv::last_nx (u16 seat) {
    return ok(seat) ? s_slots[seat].m_lnx : 0u;
}

u16 FightPipeEv::last_ny (u16 seat) {
    return ok(seat) ? s_slots[seat].m_lny : 0u;
}

bool FightPipeEv::step_march (GameState& st, u16 seat) {
    if (!ok(seat) || !s_slots[seat].m_march) {
        return false;
    }
    Slot& sl = s_slots[seat];
    sl.m_lcsr = static_cast<u8>(CanStepFail::Ok);
    sl.m_lnx = 0u;
    sl.m_lny = 0u;
    if (sl.m_army == U16_KEY_NULL) {
        LOG_FIGHT_WALK_STALL::LOG(
            SC_U32(seat), 0u, 0u, 0u, 0u, 0u, SC_U32(sl.m_dx), SC_U32(sl.m_dy),
            0u, knm(0u), 0u, pnm(0u), 0u, snm(0u), 0, 0, 0, SC_U32(st.m_current_turn));
        return false;
    }
    const UnitAddKey key = UnitAddKey::from_raw(sl.m_army);
    UnitMovementMng::set_grp_campaign(st, key, 1u);
    UnitAddStruct* u = st.m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        LOG_FIGHT_WALK_STALL::LOG(
            SC_U32(seat), SC_U32(sl.m_army), 0u, 0u, 0u, 0u, SC_U32(sl.m_dx), SC_U32(sl.m_dy),
            1u, knm(1u), 0u, pnm(0u), 0u, snm(0u), 0, 0, 0, SC_U32(st.m_current_turn));
        return false;
    }
    if (u->m_x == sl.m_dx && u->m_y == sl.m_dy) {
        return false;
    }
    bool any = false;
    for (;;) {
        u = st.m_units.get_unit_add(key);
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            LOG_FIGHT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_army), 0u, 0u, 0u, 0u, SC_U32(sl.m_dx), SC_U32(sl.m_dy),
                1u, knm(1u), 0u, pnm(0u), 0u, snm(0u), 0, 0, 0, SC_U32(st.m_current_turn));
            break;
        }
        const u16 ux = u->m_x;
        const u16 uy = u->m_y;
        if (ux == sl.m_dx && uy == sl.m_dy) {
            break;
        }
        WalkP2P::StepRes step;
        step.have = false;
        step.nx = 0u;
        step.ny = 0u;
        step.reason = PeekFail::NotReady;
        if (sl.m_via_spg != 0u && sl.m_spg != nullptr && sl.m_spg_i != U16_KEY_NULL) {
            step = sl.m_spg->peek(sl.m_spg_i, st, ux, uy);
        } else if (sl.m_board != nullptr) {
            step = sl.m_board->peek(st, ux, uy);
        } else {
            const u8 pr = static_cast<u8>(PeekFail::NotReady);
            LOG_FIGHT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_army), SC_U32(ux), SC_U32(uy), 0u, 0u,
                SC_U32(sl.m_dx), SC_U32(sl.m_dy), 0u, knm(0u), SC_U32(pr), pnm(pr), 0u, snm(0u),
                static_cast<int>(u->m_mvt_points), 0, 0, SC_U32(st.m_current_turn));
            break;
        }
        if (!step.have) {
            const i16 gmin = UnitMovementMng::grp_min_mvt(st, key);
            const u8 pr = static_cast<u8>(step.reason);
            LOG_FIGHT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_army), SC_U32(ux), SC_U32(uy), 0u, 0u,
                SC_U32(sl.m_dx), SC_U32(sl.m_dy), 2u, knm(2u), SC_U32(pr), pnm(pr), 0u, snm(0u),
                static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), 0,
                SC_U32(st.m_current_turn));
            LOG_WAR_MUSTER_PEEK_FAIL::LOG(
                SC_U32(seat), SC_U32(key.value()), SC_U32(pr),
                SC_U32(ux), SC_U32(uy), SC_U32(st.m_current_turn));
            break;
        }
        if (step.nx == sl.m_tx && step.ny == sl.m_ty) {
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
                LOG_FIGHT_WALK_STALL::LOG(
                    SC_U32(seat), SC_U32(sl.m_army), SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                    SC_U32(sl.m_dx), SC_U32(sl.m_dy), 3u, knm(3u), SC_U32(pr), pnm(pr), SC_U32(sr), snm(sr),
                    static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), static_cast<int>(cost_now),
                    SC_U32(st.m_current_turn));
                const unsigned reach = (sl.m_via_spg != 0u) ? 2u : board_reach(sl.m_board, step.nx, step.ny);
                LOG_PATH_STEP_TILE::LOG(
                    1u, SC_U32(seat), SC_U32(sl.m_army), SC_U32(ux), SC_U32(uy),
                    SC_U32(step.nx), SC_U32(step.ny), SC_U32(st.m_map.get_terrain(step.nx, step.ny)),
                    reach, SC_U32(sr), SC_U32(st.m_current_turn));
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
            LOG_FIGHT_WALK_STALL::LOG(
                SC_U32(seat), SC_U32(sl.m_army), SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                SC_U32(sl.m_dx), SC_U32(sl.m_dy), 4u, knm(4u), 0u, pnm(0u), 0u, snm(0u),
                static_cast<int>(u->m_mvt_points), static_cast<int>(gmin), static_cast<int>(step_cost),
                SC_U32(st.m_current_turn));
            break;
        }
        ArmyGeneral::stamp_moved(st, seat, sl.m_army);
        any = true;
    }
    if (!any) {
        u = st.m_units.get_unit_add(key);
        const u16 ux = (u != nullptr && u->m_x != U16_KEY_NULL) ? u->m_x : 0u;
        const u16 uy = (u != nullptr && u->m_x != U16_KEY_NULL) ? u->m_y : 0u;
        LOG_WAR_ARMY_WALK_STALL::LOG(
            SC_U32(seat), SC_U32(sl.m_army), SC_U32(ux), SC_U32(uy),
            SC_U32(sl.m_dx), SC_U32(sl.m_dy), 3u, SC_U32(st.m_current_turn));
    }
    return true;
}

bool FightPipeEv::army_at (GameState& st, u16 seat, u16 x, u16 y) {
    if (!ok(seat) || s_slots[seat].m_army == U16_KEY_NULL) {
        return false;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(s_slots[seat].m_army));
    return u != nullptr && u->m_x == x && u->m_y == y;
}

bool FightPipeEv::peek_is (GameState& st, u16 seat, u16 x, u16 y) {
    if (!ok(seat) || !s_slots[seat].m_march) {
        return false;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(s_slots[seat].m_army));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    WalkP2P::StepRes step;
    step.have = false;
    Slot& sl = s_slots[seat];
    if (sl.m_via_spg != 0u && sl.m_spg != nullptr && sl.m_spg_i != U16_KEY_NULL) {
        step = sl.m_spg->peek(sl.m_spg_i, st, u->m_x, u->m_y);
    } else if (sl.m_board != nullptr) {
        step = sl.m_board->peek(st, u->m_x, u->m_y);
    }
    return step.have && step.nx == x && step.ny == y;
}

bool FightPipeEv::peek_at (GameState& st, u16 seat, u16 x, u16 y, u16* nx, u16* ny) {
    if (!ok(seat) || !s_slots[seat].m_march || nx == nullptr || ny == nullptr) {
        return false;
    }
    Slot& sl = s_slots[seat];
    WalkP2P::StepRes step;
    step.have = false;
    if (sl.m_via_spg != 0u && sl.m_spg != nullptr && sl.m_spg_i != U16_KEY_NULL) {
        step = sl.m_spg->peek(sl.m_spg_i, st, x, y);
    } else if (sl.m_board != nullptr) {
        step = sl.m_board->peek(st, x, y);
    }
    if (!step.have) {
        return false;
    }
    *nx = step.nx;
    *ny = step.ny;
    return true;
}

void FightPipeEv::drop_march (u16 seat) {
    if (!ok(seat)) {
        return;
    }
    Slot& sl = s_slots[seat];
    if (sl.m_spg != nullptr && sl.m_spg_i != U16_KEY_NULL) {
        sl.m_spg->release(sl.m_spg_i);
    }
    sl.m_spg = nullptr;
    sl.m_spg_i = U16_KEY_NULL;
    sl.m_via_spg = 0u;
    sl.m_march = false;
}

u16 FightPipeEv::stay (u16 seat) {
    return ok(seat) ? s_slots[seat].m_stay : U16_KEY_NULL;
}

u16 FightPipeEv::occupy (u16 seat) {
    return ok(seat) ? s_slots[seat].m_occupy : U16_KEY_NULL;
}

void FightPipeEv::set_split (u16 seat, u16 stay_hd, u16 occ_hd) {
    if (!ok(seat)) {
        return;
    }
    s_slots[seat].m_stay = stay_hd;
    s_slots[seat].m_occupy = occ_hd;
}

void FightPipeEv::clr_split (u16 seat) {
    if (!ok(seat)) {
        return;
    }
    s_slots[seat].m_stay = U16_KEY_NULL;
    s_slots[seat].m_occupy = U16_KEY_NULL;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
