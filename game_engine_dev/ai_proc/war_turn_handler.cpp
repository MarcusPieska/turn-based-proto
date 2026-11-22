//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "war_turn_handler.h"

#include "army_general.h"
#include "army_upgrade_mng.h"
#include "army_reassembler.h"
#include "border_turn_handler.h"
#include "city_attack_manager.h"
#include "city.h"
#include "city_array.h"
#include "civ_relations.h"
#include "civ_static_key.h"
#include "game_array_simple.h"
#include "generate_distance_p2p.h"
#include "generate_exposure.h"
#include "gen_land_sector_network.h"
#include "gen_land_sectors.h"
#include "game_state.h"
#include "general_move_boost.h"
#include "game_map_defs.h"
#include "mvt_pts_boost_mng.h"
#include "expansion_state.h"
#include "land_sector_adj.h"
#include "land_sector_network.h"
#include "log_dbg.h"
#include "empire_muster.h"
#include "mock_muster_siege.h"
#include "negotiate_peace.h"
#include "runtime_statics.h"
#include "sect_select.h"
#include "sect_select_defensible.h"
#include "sect_select_walk.h"
#include "sector_support.h"
#include "target_ordering_flood.h"
#include "tile_entry_resolver.h"
#include "tile_transfer.h"
#include "unit_action_enum.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_group_management.h"
#include "unit_movement_mng.h"
#include "war_target_policy.h"
#include "unit_static_key.h"
#include "unit_turn_handler.h"
#include "unit_type_action_map.h"
#include "unit_type_static_key.h"
#include "unit_utility_helper.h"
#include "whiteboard_mng.h"

#include <cstring>

//================================================================================================================================
//=> - Muster pull kinds (LOG_WAR_MUSTER_PULL) -
//================================================================================================================================

static const unsigned k_mpull_staging = 0u;
static const unsigned k_mpull_pack_ok = 3u;
static const unsigned k_mpull_arr_front = 4u;
static const unsigned k_mpull_busy = 5u;

//================================================================================================================================
//=> - WarTurnHandler -
//================================================================================================================================

WarTurnHandler::WarTurnHandler (GameState& s, u16 seat) :
    m_st(s),
    m_seat(seat),
    m_feed(nullptr),
    m_feed_i(U16_KEY_NULL),
    m_grp_n(0),
    m_armies(s, seat),
    m_tgt_n(0),
    m_tgt_i(0),
    m_sx(0),
    m_sy(0),
    m_tx(0),
    m_ty(0),
    m_re_i(U16_KEY_NULL),
    m_hold_sx(0),
    m_hold_sy(0),
    m_enemy(U8_KEY_NULL),
    m_sector(U16_KEY_NULL),
    m_assign_busy(false),
    m_ready(false),
    m_feed_ok(false) {
}

WarTurnHandler::~WarTurnHandler () {
    feed_drop();
    m_armies.path_drop_all();
}

void WarTurnHandler::path_drop (u16 army_i) {
    m_armies.path_drop(army_i);
}

void WarTurnHandler::feed_drop () {
    EmpireMuster* emp = EmpireMuster::at(m_seat);
    if (emp != nullptr) {
        emp->disp().drop();
    } else if (m_feed != nullptr && m_feed_i != U16_KEY_NULL) {
        m_feed->release(m_feed_i);
    }
    m_feed = nullptr;
    m_feed_i = U16_KEY_NULL;
    m_feed_ok = false;
}

bool WarTurnHandler::feed_busy () const {
    return m_feed_ok && m_grp_n > 0u;
}

bool WarTurnHandler::ok () const {
    return m_st.m_statics != nullptr
        && m_st.m_player_states != nullptr
        && m_seat < m_st.m_player_n;
}

u16 WarTurnHandler::grp_use_n () const {
    return m_armies.grp_use_n();
}

bool WarTurnHandler::set_goal_army (u16 army_i, u16 x2, u16 y2) {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok() || army_i >= k_grp_use || army_i >= k_atk_cap || m_armies.at(army_i).m_hd == U16_KEY_NULL) {
        LOG_WAR_SET_GOAL_FAIL::LOG(SC_U32(m_seat), SC_U32(x2), SC_U32(y2), SC_U32(m_st.m_current_turn));
        return false;
    }
    u16 ax = m_sx;
    u16 ay = m_sy;
    const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(m_armies.at(army_i).m_hd));
    if (u != nullptr && u->m_x != U16_KEY_NULL) {
        ax = u->m_x;
        ay = u->m_y;
    }
    const Whiteboard_2B* wb = sec_wb();
    u16 to = m_sector;
    if (to == U16_KEY_NULL) {
        to = WarTurnHandlerHelper::sec_at(wb, x2, y2);
    }
    const u16 from = WarTurnHandlerHelper::own_seed_sec(m_seat, to, sec_adj());
    u16 secs[2];
    u16 sn = 0u;
    if (from != U16_KEY_NULL) {
        secs[sn++] = from;
    }
    if (to != U16_KEY_NULL && (sn == 0u || secs[0] != to)) {
        secs[sn++] = to;
    }
    path_drop(army_i);
    u16 slot = U16_KEY_NULL;
    SectorPathGradients* spg = SectorPathGradients::pool_acq(&slot);
    if (spg == nullptr || slot == U16_KEY_NULL) {
        LOG_WAR_SET_GOAL_FAIL::LOG(SC_U32(m_seat), SC_U32(x2), SC_U32(y2), SC_U32(m_st.m_current_turn));
        return false;
    }
    const u8 acc = GenerateDistanceP2P::k_acc_non_peace;
    bool ok = false;
    if (sn == 1u) {
        ok = spg->lease(slot, secs[0])
            && spg->fill(slot, m_st, *m_st.m_statics, ax, ay, x2, y2, m_seat, acc)
            && spg->ok(slot);
    } else if (sn == 2u) {
        ok = spg->lease_multi(slot, secs, sn)
            && spg->fill(slot, m_st, *m_st.m_statics, ax, ay, x2, y2, m_seat, acc)
            && spg->ok(slot);
    }
    if (!ok) {
        spg->release(slot);
        ok = WarTurnHandlerHelper::pack_path_acc(spg, slot, m_st, m_seat, ax, ay, x2, y2, acc);
    }
    if (!ok) {
        ok = WarTurnHandlerHelper::pack_path_acc(spg, slot, m_st, m_seat, ax, ay, x2, y2, GenerateDistanceP2P::k_acc_none);
    }
    if (!ok) {
        spg->release(slot);
        LOG_WAR_SET_GOAL_FAIL::LOG(SC_U32(m_seat), SC_U32(x2), SC_U32(y2), SC_U32(m_st.m_current_turn));
        return false;
    }
    m_armies.at(army_i).m_path_i = slot;
    m_armies.at(army_i).m_paths = spg;
    m_armies.at(army_i).m_tx = x2;
    m_armies.at(army_i).m_ty = y2;
    return true;
}

bool WarTurnHandler::set_goal (u16 x1, u16 y1, u16 x2, u16 y2) {
    PROF_TH_WAR_ENTER(__func__);
    (void)x1;
    (void)y1;
    m_ready = false;
    if (!ok()) {
        LOG_WAR_SET_GOAL_FAIL::LOG(SC_U32(m_seat), SC_U32(x2), SC_U32(y2), SC_U32(m_st.m_current_turn));
        return false;
    }
    const u16 n = grp_use_n();
    if (n == 0u) {
        if (!set_goal_army(0u, x2, y2)) {
            return false;
        }
        m_ready = true;
        return true;
    }
    for (u16 i = 0; i < n; ++i) {
        if (m_armies.at(i).m_hd == U16_KEY_NULL) {
            continue;
        }
        if (!set_goal_army(i, x2, y2)) {
            return false;
        }
    }
    m_ready = true;
    return true;
}

bool WarTurnHandler::make_muster_gradient (u16 x, u16 y) {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok()) {
        LOG_WAR_MUSTER_GRAD_FAIL::LOG(SC_U32(m_seat), SC_U32(x), SC_U32(y), SC_U32(m_st.m_current_turn));
        return false;
    }
    if (m_armies.stg_on()) {
        x = m_armies.stg_x();
        y = m_armies.stg_y();
    } else if (!m_armies.lock_stg(x, y)) {
        LOG_WAR_MUSTER_GRAD_FAIL::LOG(SC_U32(m_seat), SC_U32(x), SC_U32(y), SC_U32(m_st.m_current_turn));
        return false;
    }
    if (feed_busy()) {
        LOG_WAR_MUSTER_PULL::LOG(
            SC_U32(m_seat), SC_U32(x), SC_U32(y), k_mpull_busy, SC_U32(m_st.m_current_turn));
        LOG_WAR_MUSTER_GRAD_FAIL::LOG(SC_U32(m_seat), SC_U32(x), SC_U32(y), SC_U32(m_st.m_current_turn));
        return false;
    }
    feed_drop();
    m_grp_n = 0;
    EmpireMuster* emp = EmpireMuster::at(m_seat);
    if (emp == nullptr || !emp->set_front_dest(x, y) || !emp->disp().ok()) {
        LOG_WAR_MUSTER_GRAD_FAIL::LOG(SC_U32(m_seat), SC_U32(x), SC_U32(y), SC_U32(m_st.m_current_turn));
        return false;
    }
    m_feed = emp->disp().feed();
    m_feed_i = emp->disp().feed_i();
    m_sx = x;
    m_sy = y;
    m_feed_ok = true;
    LOG_WAR_MUSTER_PULL::LOG(
        SC_U32(m_seat), SC_U32(x), SC_U32(y), k_mpull_pack_ok, SC_U32(m_st.m_current_turn));
    LOG_SECTOR_PATH_GRADS::LOG(
        SC_U32(m_st.m_current_turn), SC_U32(m_seat), SC_U32(m_feed_i), SC_U32(0u));
    return true;
}

u16 WarTurnHandler::do_total_muster () {
    PROF_TH_WAR_ENTER(__func__);
    m_grp_n = 0;
    if (!ok() || !m_feed_ok) {
        return 0;
    }
    muster_pull_city_armies();
    if (m_st.m_player_states == nullptr || m_seat >= m_st.m_player_n) {
        return m_grp_n;
    }
    const u16 ci = m_st.m_player_states[m_seat].m_muster_city;
    if (ci == U16_KEY_NULL || m_grp_n >= k_grp_cap) {
        return m_grp_n;
    }
    const City* c = m_st.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != m_seat) {
        return m_grp_n;
    }
    UnitAddKey head = UnitAddKey::None();
    if (!UnitMovementMng::muster_leave_one_defense(m_st, c->get_x(), c->get_y(), m_seat, &head)) {
        return m_grp_n;
    }
    if (!WarTurnHandlerHelper::filt_land_army_grp(m_st, &head)) {
        return m_grp_n;
    }
    UnitMovementMng::set_grp_campaign(m_st, head, 1u);
    m_grp[m_grp_n].m_hd = head.value();
    m_grp[m_grp_n].m_exp = GenerateExposure::k_none;
    m_grp_n++;
    u32 unit_n = 0u;
    u32 size_sum = 0u;
    muster_units(&unit_n, &size_sum);
    LOG_WAR_MUSTER::LOG(
        SC_U32(m_seat), SC_U32(m_enemy), SC_U32(c->get_x()), SC_U32(c->get_y()),
        SC_U32(unit_n), SC_U32(size_sum), SC_U32(m_grp_n), SC_U32(m_st.m_current_turn));
    return m_grp_n;
}

bool WarTurnHandler::determine_exposure (u16 enemy) {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok() || m_grp_n == 0u) {
        LOG_WAR_EXPOSURE_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn));
        return false;
    }
    Whiteboard_1B board("WarTurnHandler", "exp", 0u);
    if (!GenerateExposure::generate(m_st, m_seat, enemy, board)) {
        LOG_WAR_EXPOSURE_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn));
        for (u16 i = 0; i < m_grp_n; ++i) {
            m_grp[i].m_exp = GenerateExposure::k_none;
        }
        return true;
    }
    for (u16 i = 0; i < m_grp_n; ++i) {
        const UnitAddKey key = UnitAddKey::from_raw(m_grp[i].m_hd);
        const UnitAddStruct* u = m_st.m_units.get_unit_add(key);
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            m_grp[i].m_exp = GenerateExposure::k_none;
            continue;
        }
        m_grp[i].m_exp = board.rd(u->m_x, u->m_y);
    }
    return true;
}

void WarTurnHandler::refill_grp (u16 head_idx) {
    if (m_st.m_statics == nullptr) {
        return;
    }
    const u16 typ_n = m_st.m_statics->unit().get_item_count();
    UnitAddKey cur = UnitAddKey::from_raw(head_idx);
    while (cur.is_valid()) {
        UnitAddStruct* u = m_st.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        if (u->m_unit_typ_idx < typ_n) {
            const int before = static_cast<int>(u->m_mvt_points);
            const int budget = static_cast<int>(MvtPtsBoostMng::budget(m_st, *u));
            MvtPtsBoostMng::fill(m_st, u);
            LOG_WAR_MUSTER_REFILL_MP::LOG(
                SC_U32(m_seat),
                SC_U32(cur.value()),
                before,
                budget,
                static_cast<int>(u->m_mvt_points),
                SC_U32(m_st.m_current_turn));
        }
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    GeneralMoveBoost::on_grp_refilled(m_st, UnitAddKey::from_raw(head_idx));
    {
        UnitAddStruct* hu = m_st.m_units.get_unit_add(UnitAddKey::from_raw(head_idx));
        if (hu != nullptr) {
            LOG_WAR_MUSTER_REFILL_MP::LOG(
                SC_U32(m_seat),
                SC_U32(head_idx),
                static_cast<int>(hu->m_mvt_points),
                static_cast<int>(MvtPtsBoostMng::budget(m_st, *hu)),
                static_cast<int>(hu->m_mvt_points),
                SC_U32(m_st.m_current_turn));
        }
    }
}

void WarTurnHandler::muster_pull_city_armies () {
    PROF_TH_WAR_ENTER(__func__);
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (i == m_armies.flag_i() || m_armies.at(i).m_hd == U16_KEY_NULL) {
            continue;
        }
        if (!WarTurnHandlerHelper::army_in_own_city(m_st, m_armies, m_seat, i)) {
            continue;
        }
        const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(m_armies.at(i).m_hd));
        if (u != nullptr && u->m_x == m_sx && u->m_y == m_sy) {
            (void)merge_into_flag(i);
            continue;
        }
        (void)park_army(i);
    }
}

bool WarTurnHandler::walk_muster () {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok() || !m_feed_ok || m_feed == nullptr || m_feed_i == U16_KEY_NULL) {
        LOG_WAR_WALK_MUSTER_FAIL::LOG(SC_U32(m_seat), SC_U32(m_st.m_current_turn));
        feed_drop();
        return false;
    }
    bool pending = false;
    for (u16 i = 0; i < m_grp_n; ++i) {
        if (m_grp[i].m_hd == U16_KEY_NULL) {
            continue;
        }
        const UnitAddKey key = UnitAddKey::from_raw(m_grp[i].m_hd);
        UnitMovementMng::set_grp_campaign(m_st, key, 1u);
        refill_grp(m_grp[i].m_hd);
        UnitAddStruct* u = m_st.m_units.get_unit_add(key);
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            continue;
        }
        if (u->m_x == m_sx && u->m_y == m_sy) {
            continue;
        }
        pending = true;
        for (;;) {
            u = m_st.m_units.get_unit_add(key);
            if (u == nullptr || u->m_x == U16_KEY_NULL) {
                break;
            }
            if (u->m_x == m_sx && u->m_y == m_sy) {
                break;
            }
            const u16 ux = u->m_x;
            const u16 uy = u->m_y;
            const SectorPathGradients::StepRes step = m_feed->peek(m_feed_i, m_st, ux, uy);
            if (!step.have) {
                LOG_WAR_MUSTER_PEEK_FAIL::LOG(
                    SC_U32(m_seat), SC_U32(key.value()), SC_U32(static_cast<u8>(step.reason)),
                    SC_U32(ux), SC_U32(uy), SC_U32(m_st.m_current_turn));
                break;
            }
            i16 step_cost = 0;
            const CanStepFail csr = UnitMovementMng::can_step_reason(m_st, key, step.nx, step.ny, &step_cost);
            if (csr == CanStepFail::Ok) {
                if (!UnitMovementMng::apply_step(m_st, key, step.nx, step.ny)) {
                    break;
                }
                ArmyGeneral::stamp_moved(m_st, m_seat, m_grp[i].m_hd);
                continue;
            }
            if (csr != CanStepFail::Entry) {
                const i16 mp_now = (u != nullptr) ? u->m_mvt_points : static_cast<i16>(0);
                const i16 gmin = UnitMovementMng::grp_min_mvt(m_st, key);
                const i16 cost_now = UnitMovementMng::tile_cost(m_st, ux, uy, step.nx, step.ny);
                const u16 nxt = (u != nullptr) ? static_cast<u16>(u->m_next_unit_in_group) : U16_KEY_NULL;
                LOG_WAR_MUSTER_CAN_STEP_FAIL::LOG(
                    SC_U32(m_seat), SC_U32(key.value()), SC_U32(static_cast<u8>(csr)),
                    SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                    SC_U32(m_st.m_current_turn));
                LOG_WAR_MUSTER_CAN_STEP_DIAG::LOG(
                    SC_U32(m_seat), SC_U32(key.value()), SC_U32(static_cast<u8>(csr)),
                    static_cast<int>(mp_now), static_cast<int>(gmin), static_cast<int>(cost_now),
                    SC_U32(nxt), SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                    SC_U32(m_st.m_current_turn));
                (void)step_cost;
                break;
            }
            if (TileEntryResolver::resolve(key.value(), step.nx, step.ny) != TileEntryRes::BlockRemains) {
                if (UnitMovementMng::can_step(m_st, key, step.nx, step.ny, nullptr)
                    && UnitMovementMng::apply_step(m_st, key, step.nx, step.ny)) {
                    ArmyGeneral::stamp_moved(m_st, m_seat, m_grp[i].m_hd);
                    continue;
                }
            }
            LOG_WAR_MUSTER_CAN_STEP_FAIL::LOG(
                SC_U32(m_seat), SC_U32(key.value()), SC_U32(static_cast<u8>(csr)),
                SC_U32(ux), SC_U32(uy), SC_U32(step.nx), SC_U32(step.ny),
                SC_U32(m_st.m_current_turn));
            break;
        }
    }
    if (pending) {
        return true;
    }
    if (!WarTurnHandlerHelper::seat_on_tile(m_st, m_seat, m_sx, m_sy)) {
        return true;
    }
    LOG_WAR_MUSTER_PULL::LOG(
        SC_U32(m_seat), SC_U32(m_sx), SC_U32(m_sy), k_mpull_arr_front, SC_U32(m_st.m_current_turn));
    feed_drop();
    return false;
}

bool WarTurnHandler::flatten_muster () {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok() || m_grp_n == 0u) {
        return false;
    }
    UnitAddKey heads[k_grp_cap];
    u16 hn = 0u;
    for (u16 i = 0; i < m_grp_n; ++i) {
        if (m_grp[i].m_hd == U16_KEY_NULL) {
            continue;
        }
        const UnitAddKey key = UnitAddKey::from_raw(m_grp[i].m_hd);
        const UnitAddStruct* u = m_st.m_units.get_unit_add(key);
        if (u == nullptr || u->m_x != m_sx || u->m_y != m_sy) {
            continue;
        }
        heads[hn++] = key;
    }
    if (hn == 0u) {
        return false;
    }
    UnitAddKey flat = UnitAddKey::None();
    if (!UnitMovementMng::flatten_groups(m_st, heads, hn, &flat)) {
        return false;
    }
    m_grp[0].m_hd = flat.value();
    m_grp[0].m_exp = GenerateExposure::k_none;
    m_grp_n = 1u;
    return true;
}

static bool wth_is_land_def_typ (const GameState& st, u16 typ_idx) {
    if (st.m_statics == nullptr) {
        return false;
    }
    const u16 un = st.m_statics->unit().get_item_count();
    if (typ_idx >= un) {
        return false;
    }
    const u16 ut = st.m_statics->unit().get_item(UnitStaticDataKey::from_raw(typ_idx)).type;
    cstr nm = st.m_statics->unit_type().get_name(UnitTypeStaticDataKey::from_raw(ut));
    return nm != nullptr && std::strcmp(nm, "LAND_DEFENSE") == 0;
}

static void wth_form_tile_stats (
    const GameState& st,
    u16 seat,
    u16 x,
    u16 y,
    u16* heads,
    u16* units,
    u16* land_n,
    u16* def_typ_n,
    u16* city_def_n,
    u16* camp_n,
    u16* army_n) {
    u16 hd_n = 0u;
    u16 un = 0u;
    u16 land = 0u;
    u16 def_t = 0u;
    u16 city_d = 0u;
    u16 camp = 0u;
    u16 army = 0u;
    u16 cur = st.m_map.get_unit_hd(x, y);
    while (cur != U16_KEY_NULL && hd_n < 4096u) {
        const UnitAddStruct* hu = st.m_units.get_unit_add(UnitAddKey::from_raw(cur));
        if (hu == nullptr) {
            break;
        }
        const u16 nxt_tile = hu->m_next_unit_on_tile;
        if (static_cast<u16>(hu->m_player_idx) == seat && hu->m_x != U16_KEY_NULL) {
            ++hd_n;
            UnitAddKey g = UnitAddKey::from_raw(cur);
            while (g.is_valid() && un < 4096u) {
                const UnitAddStruct* u = st.m_units.get_unit_add(g);
                if (u == nullptr) {
                    break;
                }
                ++un;
                if (u->m_is_city_defense != 0u) {
                    ++city_d;
                }
                if (u->m_in_campaign != 0u) {
                    ++camp;
                }
                if (u->m_in_army != 0u) {
                    ++army;
                }
                if (wth_is_land_def_typ(st, u->m_unit_typ_idx)) {
                    ++def_t;
                }
                if (st.m_statics != nullptr) {
                    const u16 typ_n = st.m_statics->unit().get_item_count();
                    if (u->m_unit_typ_idx < typ_n) {
                        const u16 ut = st.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u->m_unit_typ_idx)).type;
                        if (UnitUtilityHelper::is_type_for_land_army(ut)) {
                            ++land;
                        }
                    }
                }
                if (u->m_next_unit_in_group == U16_KEY_NULL) {
                    break;
                }
                g = UnitAddKey::from_raw(u->m_next_unit_in_group);
            }
        }
        cur = nxt_tile;
    }
    if (heads != nullptr) {
        *heads = hd_n;
    }
    if (units != nullptr) {
        *units = un;
    }
    if (land_n != nullptr) {
        *land_n = land;
    }
    if (def_typ_n != nullptr) {
        *def_typ_n = def_t;
    }
    if (city_def_n != nullptr) {
        *city_def_n = city_d;
    }
    if (camp_n != nullptr) {
        *camp_n = camp;
    }
    if (army_n != nullptr) {
        *army_n = army;
    }
}

bool WarTurnHandler::form_army () {
    PROF_TH_WAR_ENTER(__func__);
    auto log_fail = [this] (u16 reason) {
        u16 heads = 0u;
        u16 units = 0u;
        u16 land_n = 0u;
        u16 def_typ_n = 0u;
        u16 city_def_n = 0u;
        u16 camp_n = 0u;
        u16 army_n = 0u;
        wth_form_tile_stats(
            m_st, m_seat, m_sx, m_sy,
            &heads, &units, &land_n, &def_typ_n, &city_def_n, &camp_n, &army_n);
        LOG_WAR_FORM_ARMY_FAIL_TILE::LOG(
            SC_U32(m_seat), SC_U32(m_enemy), SC_U32(m_st.m_current_turn), SC_U32(reason),
            SC_U32(m_sx), SC_U32(m_sy), SC_U32(heads), SC_U32(units),
            SC_U32(land_n), SC_U32(def_typ_n), SC_U32(city_def_n), SC_U32(camp_n), SC_U32(army_n));
    };
    if (!ok()) {
        log_fail(0u);
        return false;
    }
    UnitAddKey head = UnitAddKey::None();
    if (!UnitGroupManagement::campaign_form_land_army(m_st, m_sx, m_sy, m_seat, &head)) {
        UnitAddKey from_grp[k_grp_cap];
        u16 gn = 0u;
        for (u16 i = 0; i < m_grp_n && gn < k_grp_cap; ++i) {
            if (m_grp[i].m_hd == U16_KEY_NULL) {
                continue;
            }
            const UnitAddKey gk = UnitAddKey::from_raw(m_grp[i].m_hd);
            const UnitAddStruct* gu = m_st.m_units.get_unit_add(gk);
            if (gu == nullptr || gu->m_x != m_sx || gu->m_y != m_sy) {
                continue;
            }
            from_grp[gn++] = gk;
        }
        if (gn == 0u || !UnitMovementMng::flatten_groups(m_st, from_grp, gn, &head) || !head.is_valid()) {
            if (!UnitGroupManagement::form_one_tile_army(m_st, m_sx, m_sy, m_seat, &head) || !head.is_valid()) {
                log_fail(1u);
                return false;
            }
        } else {
            UnitMovementMng::set_grp_campaign(m_st, head, 1u);
        }
    }
    {
        UnitAddKey one = UnitAddKey::None();
        if (UnitGroupManagement::form_one_tile_army(m_st, m_sx, m_sy, m_seat, &one) && one.is_valid()) {
            head = one;
        }
    }
    if (!head.is_valid()) {
        log_fail(1u);
        return false;
    }
    m_grp_n = 0;
    if (!m_armies.bind_formed_head(head, m_tx, m_ty)) {
        log_fail(2u);
        return false;
    }
    u32 army_n = 0u;
    u32 size_sum = 0u;
    UnitAddKey cur = head;
    while (cur.is_valid()) {
        const UnitAddStruct* u = m_st.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        ++army_n;
        size_sum += static_cast<u32>(u->m_unit_size);
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    EVAL_ARMY_STATE_TO_WAR::EVAL(m_st, head.value());
    LOG_WAR_ARMY_SIZE::LOG(SC_U32(m_seat), SC_U32(army_n), SC_U32(size_sum), SC_U32(m_sx), SC_U32(m_sy), SC_U32(m_st.m_current_turn));
    LOG_WAR_ARMY_GROUPS::LOG(SC_U32(m_seat), SC_U32(m_armies.atk_n()), SC_U32(m_st.m_current_turn));
    return true;
}


bool WarTurnHandler::ensure_war (u16 other) {
    if (other >= m_st.m_player_n || other == m_seat || m_st.m_player_states == nullptr) {
        return false;
    }
    const CivStaticDataKey a = CivStaticDataKey::from_raw(m_seat);
    const CivStaticDataKey b = CivStaticDataKey::from_raw(other);
    if (m_st.m_civ_relations.get(a, b) != CivRel::CIV_REL_WAR) {
        m_st.m_civ_relations.set(a, b, CivRel::CIV_REL_WAR);
    }
    m_st.m_player_states[m_seat].m_at_war = 1u;
    m_enemy = static_cast<u8>(other);
    return true;
}

bool WarTurnHandler::apply_plan (const WarTargetPlan& plan) {
    const u16 n = (plan.m_n < k_tgt_cap) ? plan.m_n : k_tgt_cap;
    for (u16 i = 0; i < n; ++i) {
        m_tgts[i] = plan.m_cities[i];
    }
    m_tgt_n = n;
    m_tgt_i = 0u;
    m_sector = plan.m_sector;
    if (plan.m_enemy < m_st.m_player_n) {
        m_enemy = static_cast<u8>(plan.m_enemy);
    } else {
        m_enemy = U8_KEY_NULL;
    }
    return m_tgt_n > 0u;
}

bool WarTurnHandler::refill_targets (u16 enemy) {
    PROF_TH_WAR_ENTER(__func__);
    (void)enemy;
    m_tgt_n = 0;
    m_tgt_i = 0;
    m_enemy = U8_KEY_NULL;
    if (m_sector != U16_KEY_NULL) {
        WarTargetPlan cur;
        cur.m_enemy = U16_KEY_NULL;
        cur.m_sector = m_sector;
        cur.m_n = 0u;
        if (war_target_flood_sector(m_st, m_seat, m_sector, &cur) && cur.m_n > 0u) {
            return apply_plan(cur);
        }
        LOG_WAR_SECT_DONE::LOG(SC_U32(m_seat), SC_U32(m_sector), SC_U32(m_st.m_current_turn));
        m_sector = U16_KEY_NULL;
    }
    WarTargetPlan plan;
    plan.m_enemy = U16_KEY_NULL;
    plan.m_sector = U16_KEY_NULL;
    plan.m_n = 0u;
    if (!war_target_pick(m_st, m_seat, m_sx, m_sy, &plan) || plan.m_n == 0u) {
        LOG_WAR_REFILL_TARGETS_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 1u);
        return false;
    }
    return apply_plan(plan);
}

bool WarTurnHandler::next_enemy_city (u16 enemy, u16* ox, u16* oy) {
    PROF_TH_WAR_ENTER(__func__);
    if (ox == nullptr || oy == nullptr) {
        return false;
    }
    if (m_tgt_n == 0u || m_tgt_i >= m_tgt_n) {
        if (!refill_targets(enemy)) {
            return false;
        }
    }
    while (m_tgt_i < m_tgt_n) {
        const u16 cidx = m_tgts[m_tgt_i++];
        City* c = m_st.m_cities.get_city(cidx);
        if (c == nullptr) {
            continue;
        }
        const u16 own = c->get_owner();
        if (own == m_seat || own >= m_st.m_player_n) {
            continue;
        }
        if (m_st.m_player_states != nullptr
            && (m_st.m_player_states[own].m_is_active == 0u
                || m_st.m_player_states[own].m_lucky != 0u)) {
            continue;
        }
        *ox = c->get_x();
        *oy = c->get_y();
        return true;
    }
    return false;
}

bool WarTurnHandler::assign_army_city (u16 army_i, u16 enemy, u16* ox, u16* oy) {
    PROF_TH_WAR_ENTER(__func__);
    m_assign_busy = false;
    if (army_i >= grp_use_n() || m_armies.at(army_i).m_hd == U16_KEY_NULL) {
        return false;
    }
    if (m_tgt_i >= m_tgt_n) {
        if (!refill_targets(enemy)) {
            return false;
        }
    }
    bool saw_busy = false;
    bool saw_path = false;
    const u16 budget = (m_tgt_n > 0u) ? m_tgt_n : k_tgt_cap;
    for (u16 tries = 0; tries < budget; ++tries) {
        u16 tx = 0u;
        u16 ty = 0u;
        if (!next_enemy_city(enemy, &tx, &ty)) {
            if (m_tgt_n == 0u) {
                return false;
            }
            if (!refill_targets(enemy)) {
                return false;
            }
            continue;
        }
        if (WarTurnHandlerHelper::city_in_use(m_armies, tx, ty, army_i)) {
            saw_busy = true;
            continue;
        }
        if (!set_goal_army(army_i, tx, ty)) {
            saw_path = true;
            continue;
        }
        const u8 own = m_st.m_map.get_civ_owner(tx, ty);
        if (own != U8_KEY_NULL) {
            (void)ensure_war(static_cast<u16>(own));
        }
        m_armies.at(army_i).m_phase = ArmyPhase::March;
        m_armies.at(army_i).m_assault = WarAssault::Fail;
        m_armies.at(army_i).m_stall = false;
        m_tx = tx;
        m_ty = ty;
        if (ox != nullptr) {
            *ox = tx;
        }
        if (oy != nullptr) {
            *oy = ty;
        }
        return true;
    }
    m_assign_busy = saw_busy && !saw_path;
    return false;
}

bool WarTurnHandler::park_army (u16 army_i) {
    PROF_TH_WAR_ENTER(__func__);
    if (army_i >= grp_use_n() || m_armies.at(army_i).m_hd == U16_KEY_NULL) {
        return false;
    }
    const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(m_armies.at(army_i).m_hd));
    if (u != nullptr && u->m_x == m_sx && u->m_y == m_sy) {
        m_armies.at(army_i).m_tx = m_sx;
        m_armies.at(army_i).m_ty = m_sy;
        m_armies.at(army_i).m_phase = ArmyPhase::Idle;
        m_armies.at(army_i).m_assault = WarAssault::Fail;
        m_armies.at(army_i).m_stall = false;
        LOG_WAR_PARK::LOG(SC_U32(m_seat), SC_U32(army_i), SC_U32(m_sx), SC_U32(m_sy), SC_U32(m_st.m_current_turn));
        return true;
    }
    if (!set_goal_army(army_i, m_sx, m_sy)) {
        return false;
    }
    m_armies.at(army_i).m_phase = ArmyPhase::Park;
    m_armies.at(army_i).m_assault = WarAssault::Fail;
    m_armies.at(army_i).m_stall = false;
    LOG_WAR_PARK::LOG(SC_U32(m_seat), SC_U32(army_i), SC_U32(m_sx), SC_U32(m_sy), SC_U32(m_st.m_current_turn));
    return true;
}

bool WarTurnHandler::merge_into_flag (u16 army_i) {
    PROF_TH_WAR_ENTER(__func__);
    if (m_armies.flag_i() == U16_KEY_NULL || army_i == m_armies.flag_i() || army_i >= k_atk_cap) {
        return false;
    }
    if (m_armies.at(m_armies.flag_i()).m_hd == U16_KEY_NULL || m_armies.at(army_i).m_hd == U16_KEY_NULL) {
        return false;
    }
    u16 fx = 0u;
    u16 fy = 0u;
    if (!WarTurnHandlerHelper::flag_xy(m_st, m_armies, m_sx, m_sy, &fx, &fy)) {
        return false;
    }
    const UnitAddStruct* ou = m_st.m_units.get_unit_add(UnitAddKey::from_raw(m_armies.at(army_i).m_hd));
    if (ou == nullptr || ou->m_x != fx || ou->m_y != fy) {
        return rejoin_flag(army_i);
    }
    UnitAddKey heads[2];
    heads[0] = UnitAddKey::from_raw(m_armies.at(m_armies.flag_i()).m_hd);
    heads[1] = UnitAddKey::from_raw(m_armies.at(army_i).m_hd);
    UnitAddKey flat = UnitAddKey::None();
    if (!UnitMovementMng::flatten_groups(m_st, heads, 2u, &flat) || !flat.is_valid()) {
        return false;
    }
    UnitMovementMng::set_grp_army(m_st, flat, 1u);
    UnitMovementMng::set_grp_campaign(m_st, flat, 1u);
    m_armies.at(m_armies.flag_i()).m_hd = flat.value();
    m_armies.at(m_armies.flag_i()).m_split = U16_KEY_NULL;
    m_armies.at(army_i).m_hd = U16_KEY_NULL;
    m_armies.at(army_i).m_split = U16_KEY_NULL;
    m_armies.at(army_i).m_phase = ArmyPhase::Idle;
    m_armies.at(army_i).m_front = U16_KEY_NULL;
    LOG_WAR_MERGE_FLAG::LOG(
        SC_U32(m_seat), SC_U32(army_i), SC_U32(m_armies.flag_i()), SC_U32(m_st.m_current_turn));
    return true;
}

bool WarTurnHandler::rejoin_flag (u16 army_i) {
    PROF_TH_WAR_ENTER(__func__);
    if (army_i >= grp_use_n() || m_armies.at(army_i).m_hd == U16_KEY_NULL) {
        return false;
    }
    if (m_armies.flag_i() == U16_KEY_NULL || army_i == m_armies.flag_i() || m_armies.at(m_armies.flag_i()).m_hd == U16_KEY_NULL) {
        return park_army(army_i);
    }
    u16 fx = 0u;
    u16 fy = 0u;
    if (!WarTurnHandlerHelper::flag_xy(m_st, m_armies, m_sx, m_sy, &fx, &fy)) {
        return park_army(army_i);
    }
    const UnitAddStruct* u = m_st.m_units.get_unit_add(UnitAddKey::from_raw(m_armies.at(army_i).m_hd));
    if (u != nullptr && u->m_x == fx && u->m_y == fy) {
        return merge_into_flag(army_i);
    }
    if (!set_goal_army(army_i, fx, fy)) {
        return park_army(army_i);
    }
    m_armies.at(army_i).m_phase = ArmyPhase::Rally;
    m_armies.at(army_i).m_assault = WarAssault::Fail;
    m_armies.at(army_i).m_stall = false;
    LOG_WAR_RALLY::LOG(SC_U32(m_seat), SC_U32(army_i), SC_U32(fx), SC_U32(fy), SC_U32(m_st.m_current_turn));
    return true;
}

bool WarTurnHandler::absorb_muster_to_flag () {
    PROF_TH_WAR_ENTER(__func__);
    if (m_armies.flag_i() == U16_KEY_NULL || m_armies.flag_i() >= k_atk_cap || m_armies.at(m_armies.flag_i()).m_hd == U16_KEY_NULL) {
        return false;
    }
    UnitAddKey heads[k_grp_cap];
    u16 hn = 0u;
    heads[hn++] = UnitAddKey::from_raw(m_armies.at(m_armies.flag_i()).m_hd);
    for (u16 i = 0; i < m_grp_n && hn < k_grp_cap; ++i) {
        if (m_grp[i].m_hd == U16_KEY_NULL) {
            continue;
        }
        const UnitAddKey key = UnitAddKey::from_raw(m_grp[i].m_hd);
        const UnitAddStruct* u = m_st.m_units.get_unit_add(key);
        if (u == nullptr || u->m_x != m_sx || u->m_y != m_sy) {
            UnitMovementMng::set_grp_campaign(m_st, key, 0u);
            continue;
        }
        heads[hn++] = key;
    }
    if (hn <= 1u) {
        m_grp_n = 0u;
        return hn == 1u;
    }
    UnitAddKey flat = UnitAddKey::None();
    if (!UnitMovementMng::flatten_groups(m_st, heads, hn, &flat) || !flat.is_valid()) {
        m_grp_n = 0u;
        return false;
    }
    UnitMovementMng::set_grp_army(m_st, flat, 1u);
    UnitMovementMng::set_grp_campaign(m_st, flat, 1u);
    m_armies.at(m_armies.flag_i()).m_hd = flat.value();
    m_armies.at(m_armies.flag_i()).m_split = U16_KEY_NULL;
    m_grp_n = 0u;
    return true;
}

bool WarTurnHandler::queue_pending () const {
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (m_armies.at(i).m_hd == U16_KEY_NULL) {
            continue;
        }
        if (m_armies.at(i).m_phase == ArmyPhase::Park || m_armies.at(i).m_phase == ArmyPhase::Rally) {
            return true;
        }
    }
    return false;
}

bool WarTurnHandler::set_target_city (u16 enemy, u16* ox, u16* oy) {
    PROF_TH_WAR_ENTER(__func__);
    m_ready = false;
    if (!ok() || enemy >= m_st.m_player_n || enemy == m_seat) {
        LOG_WAR_SET_TARGET_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 0u);
        return false;
    }
    bool any = false;
    u16 first_tx = 0u;
    u16 first_ty = 0u;
    if (m_armies.flag_i() != U16_KEY_NULL && m_armies.flag_i() < grp_use_n() && m_armies.at(m_armies.flag_i()).m_hd != U16_KEY_NULL) {
        u16 tx = 0u;
        u16 ty = 0u;
        if (assign_army_city(m_armies.flag_i(), enemy, &tx, &ty)) {
            first_tx = tx;
            first_ty = ty;
            any = true;
        } else {
            LOG_WAR_SET_TARGET_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 2u);
            return false;
        }
    }
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (i == m_armies.flag_i() || m_armies.at(i).m_hd == U16_KEY_NULL) {
            continue;
        }
        u16 tx = 0u;
        u16 ty = 0u;
        if (assign_army_city(i, enemy, &tx, &ty)) {
            if (!any) {
                first_tx = tx;
                first_ty = ty;
                any = true;
            }
            continue;
        }
        if (!rejoin_flag(i) && !any) {
            LOG_WAR_SET_TARGET_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 2u);
            return false;
        }
    }
    if (!any) {
        LOG_WAR_SET_TARGET_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 2u);
        return false;
    }
    m_ready = true;
    if (ox != nullptr) {
        *ox = first_tx;
    }
    if (oy != nullptr) {
        *oy = first_ty;
    }
    return true;
}

bool WarTurnHandler::retarget_idle (u16 enemy, u16* ox, u16* oy) {
    PROF_TH_WAR_ENTER(__func__);
    m_ready = false;
    if (!ok() || enemy >= m_st.m_player_n || enemy == m_seat) {
        LOG_WAR_SET_TARGET_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 0u);
        return false;
    }
    bool any = false;
    bool got_enemy = false;
    u16 first_tx = 0u;
    u16 first_ty = 0u;
    auto drop = [this] (u16 i) {
        UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(m_armies.at(i).m_hd), 0u);
        UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(m_armies.at(i).m_hd), 0u);
        drop_army(i);
    };
    auto try_one = [&] (u16 i) {
        if (m_armies.at(i).m_hd == U16_KEY_NULL || m_armies.at(i).m_phase != ArmyPhase::Idle) {
            return;
        }
        u16 tx = 0u;
        u16 ty = 0u;
        if (assign_army_city(i, enemy, &tx, &ty)) {
            if (!any) {
                first_tx = tx;
                first_ty = ty;
            }
            any = true;
            got_enemy = true;
            return;
        }
        if (m_assign_busy) {
            any = true;
            return;
        }
        if (i != m_armies.flag_i()) {
            if (rejoin_flag(i)) {
                any = true;
                return;
            }
        }
        drop(i);
    };
    if (m_armies.flag_i() != U16_KEY_NULL && m_armies.flag_i() < grp_use_n()) {
        try_one(m_armies.flag_i());
    }
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (i == m_armies.flag_i()) {
            continue;
        }
        try_one(i);
    }
    if (m_armies.flag_i() == U16_KEY_NULL) {
        for (u16 i = 0; i < grp_use_n(); ++i) {
            if (m_armies.at(i).m_hd != U16_KEY_NULL) {
                m_armies.set_flag_i(i);
                break;
            }
        }
    }
    if (!got_enemy && queue_pending()) {
        m_ready = true;
        if (ox != nullptr) {
            *ox = m_tx;
        }
        if (oy != nullptr) {
            *oy = m_ty;
        }
        return true;
    }
    if (!got_enemy && m_assign_busy && any) {
        m_ready = true;
        if (ox != nullptr) {
            *ox = m_tx;
        }
        if (oy != nullptr) {
            *oy = m_ty;
        }
        return true;
    }
    if (!any || !got_enemy) {
        LOG_WAR_SET_TARGET_FAIL::LOG(SC_U32(m_seat), SC_U32(enemy), SC_U32(m_st.m_current_turn), 2u);
        return false;
    }
    m_ready = true;
    if (ox != nullptr) {
        *ox = first_tx;
    }
    if (oy != nullptr) {
        *oy = first_ty;
    }
    return true;
}

ArmyTurnRslt WarTurnHandler::army_handle (u16 army_i) {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok() || army_i >= grp_use_n() || m_armies.at(army_i).m_hd == U16_KEY_NULL) {
        return ArmyTurnRslt::Stop;
    }
    const bool rallying = (m_armies.at(army_i).m_phase == ArmyPhase::Rally);
    const bool parking = (m_armies.at(army_i).m_phase == ArmyPhase::Park);
    const ArmyTurnRslt r = ArmyTurnHandler::handle(m_st, m_seat, m_enemy, m_armies.at(army_i));
    if ((rallying || parking) && r == ArmyTurnRslt::NeedTarget) {
        if (merge_into_flag(army_i)) {
            return ArmyTurnRslt::Busy;
        }
        if (rejoin_flag(army_i)) {
            return ArmyTurnRslt::Busy;
        }
    }
    if (m_armies.at(army_i).m_phase == ArmyPhase::Rejoin || r == ArmyTurnRslt::NeedTarget) {
        sync_from_army(army_i);
    }
    return r;
}

void WarTurnHandler::sync_from_army (u16 army_i) {
    if (army_i >= k_atk_cap) {
        return;
    }
    m_tx = m_armies.at(army_i).m_tx;
    m_ty = m_armies.at(army_i).m_ty;
    if (army_i != m_armies.flag_i()) {
        return;
    }
    if (m_sx == m_armies.at(army_i).m_tx && m_sy == m_armies.at(army_i).m_ty) {
        return;
    }
    m_sx = m_armies.at(army_i).m_tx;
    m_sy = m_armies.at(army_i).m_ty;
    m_armies.force_stg(m_sx, m_sy);
    LOG_WAR_MUSTER_PULL::LOG(
        SC_U32(m_seat), SC_U32(m_sx), SC_U32(m_sy), k_mpull_staging, SC_U32(m_st.m_current_turn));
}

bool WarTurnHandler::stalled () const {
    return m_armies.atk_n() > 0u && m_armies.at(0).m_stall;
}

u32 WarTurnHandler::br_tot () const {
    return (m_armies.atk_n() > 0u) ? m_armies.at(0).m_br_tot : 0u;
}

u32 WarTurnHandler::br_last () const {
    return (m_armies.atk_n() > 0u) ? m_armies.at(0).m_br_last : 0u;
}

bool WarTurnHandler::pick_staging_city (const GameState& s, u16 seat, u16 enemy, u16* ox, u16* oy) {
    return WarTurnHandlerHelper::pick_staging_city(s, seat, enemy, ox, oy);
}

u16 WarTurnHandler::muster_n () const {
    return m_grp_n;
}

void WarTurnHandler::muster_units (u32* unit_n, u32* size_sum) const {
    WarTurnHandlerHelper::muster_units(m_st, m_grp, m_grp_n, unit_n, size_sum);
}

bool WarTurnHandler::is_exposed (u16 i) const {
    return i < m_grp_n && m_grp[i].m_exp < k_exp_lim;
}

ArmyGroupManager& WarTurnHandler::armies () {
    return m_armies;
}

const ArmyGroupManager& WarTurnHandler::armies () const {
    return m_armies;
}

WarArmy* WarTurnHandler::army (u16 i) {
    return m_armies.army(i);
}

const WarArmy* WarTurnHandler::army (u16 i) const {
    return m_armies.army(i);
}

u16 WarTurnHandler::atk_hd (u16 i) const {
    return m_armies.atk_hd(i);
}

u16 WarTurnHandler::split_hd (u16 i) const {
    return m_armies.split_hd(i);
}

void WarTurnHandler::clr_campaign () {
    feed_drop();
    m_tgt_n = 0u;
    m_tgt_i = 0u;
    m_sector = U16_KEY_NULL;
    m_assign_busy = false;
    for (u16 i = 0; i < m_grp_n; ++i) {
        if (m_grp[i].m_hd != U16_KEY_NULL) {
            EVAL_ARMY_STATE_PEACE::EVAL(m_st, m_grp[i].m_hd);
            UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(m_grp[i].m_hd), 0u);
        }
    }
    for (u16 i = 0; i < k_atk_cap; ++i) {
        if (m_armies.at(i).m_hd != U16_KEY_NULL) {
            EVAL_ARMY_STATE_PEACE::EVAL(m_st, m_armies.at(i).m_hd);
        }
        if (m_armies.at(i).m_split != U16_KEY_NULL) {
            EVAL_ARMY_STATE_PEACE::EVAL(m_st, m_armies.at(i).m_split);
        }
    }
    m_armies.clr_campaign();
    m_armies.path_drop_all();
}

void WarTurnHandler::clr_army_flags () {
    for (u16 i = 0; i < m_grp_n; ++i) {
        if (m_grp[i].m_hd != U16_KEY_NULL) {
            UnitMovementMng::set_grp_army(m_st, UnitAddKey::from_raw(m_grp[i].m_hd), 0u);
        }
    }
    m_armies.clr_army_flags();
}

u32 WarTurnHandler::army_size (u16 army_i) const {
    return m_armies.army_size(army_i);
}

u16 WarTurnHandler::weakest_army () const {
    u16 best = U16_KEY_NULL;
    u32 best_sz = 0xFFFFFFFFu;
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (m_armies.at(i).m_hd == U16_KEY_NULL || m_armies.at(i).m_front == U16_KEY_NULL) {
            continue;
        }
        const u32 sz = army_size(i);
        if (sz < best_sz) {
            best_sz = sz;
            best = i;
        }
    }
    return best;
}

bool WarTurnHandler::bind_standing (u16 i, u16 hd, u16 front) {
    return m_armies.bind_standing(i, hd, front);
}

u16 WarTurnHandler::flag_i () const {
    return m_armies.flag_i();
}

void WarTurnHandler::drop_army (u16 army_i) {
    m_armies.drop_army(army_i);
}

bool WarTurnHandler::has_armies () const {
    return m_armies.has_armies();
}

bool WarTurnHandler::tick_reassemble (BorderFront* fronts, u16 n) {
    if (fronts == nullptr || n == 0u) {
        return false;
    }
    bool need = false;
    bool moved = false;
    for (u16 f = 0; f < n; ++f) {
        if (!BorderTurnHandler::slot_city(fronts[f].m_city)) {
            continue;
        }
        const City* c = m_st.m_cities.get_city(fronts[f].m_city);
        if (c == nullptr || c->get_owner() != m_seat) {
            continue;
        }
        u16 heads[k_grp_use];
        u16 hn = 0u;
        for (u16 i = 0; i < grp_use_n(); ++i) {
            if (m_armies.at(i).m_hd == U16_KEY_NULL || m_armies.at(i).m_front != f) {
                continue;
            }
            heads[hn++] = m_armies.at(i).m_hd;
        }
        if (hn == 0u) {
            continue;
        }
        ArmyReassembler re;
        if (!re.begin(m_st, m_seat, c->get_x(), c->get_y())) {
            continue;
        }
        if (re.at_goal(m_st, heads, hn)) {
            continue;
        }
        need = true;
        if (re.tick(m_st, m_seat, heads, hn)) {
            moved = true;
        }
    }
    return need && moved;
}

bool WarTurnHandler::try_peel_fronts (BorderFront* fronts, u16 n) {
    (void)fronts;
    (void)n;
    return false;
}

bool WarTurnHandler::start_reinforce (BorderFront* fronts, u16 n) {
    if (fronts == nullptr || n == 0u || m_re_i != U16_KEY_NULL || feed_busy()) {
        return false;
    }
    const u16 wi = weakest_army();
    if (wi == U16_KEY_NULL) {
        return false;
    }
    const u16 fi = m_armies.at(wi).m_front;
    if (fi >= n || !BorderTurnHandler::slot_city(fronts[fi].m_city)) {
        return false;
    }
    const City* c = m_st.m_cities.get_city(fronts[fi].m_city);
    if (c == nullptr || c->get_owner() != m_seat) {
        return false;
    }
    u16 dx = c->get_x();
    u16 dy = c->get_y();
    u16 fx = 0u;
    u16 fy = 0u;
    if (WarTurnHandlerHelper::flag_xy(m_st, m_armies, m_sx, m_sy, &fx, &fy)) {
        dx = fx;
        dy = fy;
    }
    m_hold_sx = m_sx;
    m_hold_sy = m_sy;
    m_armies.unlock_stg();
    if (!make_muster_gradient(dx, dy)) {
        m_sx = m_hold_sx;
        m_sy = m_hold_sy;
        m_armies.force_stg(m_hold_sx, m_hold_sy);
        return false;
    }
    if (do_total_muster() == 0u) {
        feed_drop();
        m_sx = m_hold_sx;
        m_sy = m_hold_sy;
        m_armies.force_stg(m_hold_sx, m_hold_sy);
        return false;
    }
    m_re_i = wi;
    return true;
}

bool WarTurnHandler::finish_reinforce () {
    feed_drop();
    if (m_re_i == U16_KEY_NULL || m_re_i >= k_atk_cap || m_armies.at(m_re_i).m_hd == U16_KEY_NULL) {
        for (u16 i = 0; i < m_grp_n; ++i) {
            if (m_grp[i].m_hd != U16_KEY_NULL) {
                UnitMovementMng::set_grp_campaign(m_st, UnitAddKey::from_raw(m_grp[i].m_hd), 0u);
            }
        }
        m_re_i = U16_KEY_NULL;
        m_grp_n = 0u;
        m_sx = m_hold_sx;
        m_sy = m_hold_sy;
        m_armies.force_stg(m_hold_sx, m_hold_sy);
        return false;
    }
    u16 fx = 0u;
    u16 fy = 0u;
    const bool flag_here = WarTurnHandlerHelper::flag_xy(m_st, m_armies, m_sx, m_sy, &fx, &fy) && fx == m_sx && fy == m_sy;
    if (flag_here) {
        UnitAddKey heads[k_grp_cap];
        u16 hn = 0u;
        heads[hn++] = UnitAddKey::from_raw(m_armies.at(m_re_i).m_hd);
        for (u16 i = 0; i < m_grp_n && hn < k_grp_cap; ++i) {
            if (m_grp[i].m_hd == U16_KEY_NULL) {
                continue;
            }
            const UnitAddKey key = UnitAddKey::from_raw(m_grp[i].m_hd);
            const UnitAddStruct* u = m_st.m_units.get_unit_add(key);
            if (u == nullptr || u->m_x != m_sx || u->m_y != m_sy) {
                UnitMovementMng::set_grp_campaign(m_st, key, 0u);
                continue;
            }
            heads[hn++] = key;
        }
        if (hn > 1u) {
            UnitAddKey flat = UnitAddKey::None();
            if (UnitMovementMng::flatten_groups(m_st, heads, hn, &flat) && flat.is_valid()) {
                UnitMovementMng::set_grp_army(m_st, flat, 1u);
                UnitMovementMng::set_grp_campaign(m_st, flat, 1u);
                m_armies.at(m_re_i).m_hd = flat.value();
            }
        }
    } else {
        for (u16 i = 0; i < m_grp_n; ++i) {
            if (m_grp[i].m_hd == U16_KEY_NULL) {
                continue;
            }
            const UnitAddKey key = UnitAddKey::from_raw(m_grp[i].m_hd);
            const UnitAddStruct* u = m_st.m_units.get_unit_add(key);
            if (u == nullptr || u->m_x != m_sx || u->m_y != m_sy) {
                UnitMovementMng::set_grp_campaign(m_st, key, 0u);
                continue;
            }
            u16 slot = U16_KEY_NULL;
            for (u16 a = 0; a < k_grp_use; ++a) {
                if (m_armies.at(a).m_hd == U16_KEY_NULL) {
                    slot = a;
                    break;
                }
            }
            if (slot == U16_KEY_NULL) {
                UnitMovementMng::set_grp_campaign(m_st, key, 0u);
                continue;
            }
            UnitMovementMng::set_grp_army(m_st, key, 1u);
            UnitMovementMng::set_grp_campaign(m_st, key, 1u);
            m_armies.at(slot).m_hd = key.value();
            m_armies.at(slot).m_split = U16_KEY_NULL;
            m_armies.at(slot).m_front = m_armies.at(m_re_i).m_front;
            if (slot >= m_armies.atk_n()) {
                m_armies.set_atk_n(static_cast<u16>(slot + 1u));
            }
            (void)rejoin_flag(slot);
        }
    }
    m_grp_n = 0u;
    m_re_i = U16_KEY_NULL;
    m_sx = m_hold_sx;
    m_sy = m_hold_sy;
    m_armies.force_stg(m_hold_sx, m_hold_sy);
    return true;
}

bool WarTurnHandler::tick_reinforce (BorderFront* fronts, u16 n) {
    if (m_re_i == U16_KEY_NULL) {
        return start_reinforce(fronts, n);
    }
    if (walk_muster()) {
        return true;
    }
    (void)finish_reinforce();
    return false;
}

u16 WarTurnHandler::seat () const {
    return m_seat;
}

u16 WarTurnHandler::enemy () const {
    return m_enemy;
}

u16 WarTurnHandler::staging_x () const {
    return m_armies.stg_on() ? m_armies.stg_x() : m_sx;
}

u16 WarTurnHandler::staging_y () const {
    return m_armies.stg_on() ? m_armies.stg_y() : m_sy;
}

u16 WarTurnHandler::target_x () const {
    return m_tx;
}

u16 WarTurnHandler::target_y () const {
    return m_ty;
}

//================================================================================================================================
//=> - Eval prep -
//================================================================================================================================

#if defined(LOG_DBG_FORCE_ALL) || (defined(LOG_DBG_ENABLE) && defined(ENABLED_EVAL_ARMY_STATE_MUSTER_GROUP))
void prep_eval_muster_grps (const WarTurnHandler& camp) {
    u16 heads[WarTurnHandler::k_grp_cap];
    u16 n = 0u;
    for (u16 i = 0; i < camp.m_grp_n; ++i) {
        if (camp.m_grp[i].m_hd == U16_KEY_NULL) {
            continue;
        }
        heads[n++] = camp.m_grp[i].m_hd;
    }
    EVAL_ARMY_STATE_MUSTER_GROUP::EVAL(camp.m_st, camp.m_sx, camp.m_sy, heads, n);
}
#else
void prep_eval_muster_grps (const WarTurnHandler& camp) {
    (void)camp;
}
#endif

//================================================================================================================================
//=> - Hot-path orchestration -
//================================================================================================================================

enum class WarPhase : u8 {
    Idle = 0,
    Muster = 1,
    Form = 2,
    Army = 3,
    Retarget = 4,
    Reassemble = 5,
    BuildUp = 6
};

struct WarSlot {
    WarTurnHandler* m_camp;
    MockMusterSiege* m_mock;
    u16 m_enemy;
    u16 m_front_i; // Index into g_fronts[seat]; U16_KEY_NULL if none
    WarPhase m_phase;
};

static WarSlot g_war[WarTurnHandler::k_seat_cap];
static BorderFront g_fronts[WarTurnHandler::k_seat_cap][WarTurnHandler::k_front_use];
static GameState* g_war_st = nullptr;
static u16 g_war_n = 0u;
static GenLandSectors* g_gls = nullptr;
static LandSectorSeeds g_seeds = {};
static LandSectorNetwork* g_net = nullptr;
static LandSectorAdj* g_adj = nullptr;
static ExpansionState g_exp[WarTurnHandler::k_seat_cap];
static const u32 k_sec_rng = 43u;

static void fronts_idle_seat (u16 seat) {
    if (seat >= WarTurnHandler::k_seat_cap) {
        return;
    }
    for (u16 i = 0; i < WarTurnHandler::k_front_use; ++i) {
        g_fronts[seat][i].m_city = BorderTurnHandler::k_front_idle;
        g_fronts[seat][i].m_pl = U16_KEY_NULL;
    }
}

static void fronts_idle_all (u16 n) {
    const u16 lim = (n < WarTurnHandler::k_seat_cap) ? n : WarTurnHandler::k_seat_cap;
    for (u16 s = 0; s < lim; ++s) {
        fronts_idle_seat(s);
    }
}

static u16 front_find_pl (u16 seat, u16 pl) {
    if (seat >= WarTurnHandler::k_seat_cap || pl == U16_KEY_NULL) {
        return U16_KEY_NULL;
    }
    for (u16 i = 0; i < WarTurnHandler::k_front_use; ++i) {
        if (!BorderTurnHandler::slot_city(g_fronts[seat][i].m_city)) {
            continue;
        }
        if (g_fronts[seat][i].m_pl == pl) {
            return i;
        }
    }
    return U16_KEY_NULL;
}

static u16 front_find_idle (u16 seat) {
    if (seat >= WarTurnHandler::k_seat_cap) {
        return U16_KEY_NULL;
    }
    for (u16 i = 0; i < WarTurnHandler::k_front_use; ++i) {
        if (BorderTurnHandler::slot_idle(g_fronts[seat][i].m_city)) {
            return i;
        }
    }
    return U16_KEY_NULL;
}

static bool front_ensure (GameState& st, u16 seat, u16 enemy, u16* out_fi) {
    if (out_fi == nullptr || seat >= WarTurnHandler::k_seat_cap) {
        return false;
    }
    u16 fi = front_find_pl(seat, enemy);
    if (fi != U16_KEY_NULL) {
        *out_fi = fi;
        return true;
    }
    fi = front_find_idle(seat);
    if (fi == U16_KEY_NULL) {
        return false;
    }
    g_fronts[seat][fi].m_city = BorderTurnHandler::k_front_need;
    g_fronts[seat][fi].m_pl = U16_KEY_NULL;
    BorderTurnHandler bth;
    if (!bth.begin(st.m_map, st.m_cities) || !bth.handle(seat, g_fronts[seat], WarTurnHandler::k_front_use)) {
        g_fronts[seat][fi].m_city = BorderTurnHandler::k_front_idle;
        g_fronts[seat][fi].m_pl = U16_KEY_NULL;
        return false;
    }
    const u16 matched = front_find_pl(seat, enemy);
    if (matched != U16_KEY_NULL) {
        *out_fi = matched;
        return true;
    }
    if (BorderTurnHandler::slot_city(g_fronts[seat][fi].m_city)) {
        g_fronts[seat][fi].m_pl = enemy;
        *out_fi = fi;
        return true;
    }
    u16 sx = 0u;
    u16 sy = 0u;
    bool got_xy = WarTurnHandlerHelper::pick_staging_city(st, seat, enemy, &sx, &sy);
    if (!got_xy && st.m_player_states != nullptr && seat < st.m_player_n) {
        const u16 mci = st.m_player_states[seat].m_muster_city;
        if (mci != U16_KEY_NULL) {
            const City* mc = st.m_cities.get_city(mci);
            if (mc != nullptr && mc->get_owner() == seat) {
                sx = mc->get_x();
                sy = mc->get_y();
                got_xy = true;
            }
        }
        if (!got_xy) {
            const u16 cn = st.m_cities.get_city_count();
            for (u16 i = 0; i < cn; ++i) {
                const City* c = st.m_cities.get_city(i);
                if (c == nullptr || c->get_owner() != seat) {
                    continue;
                }
                sx = c->get_x();
                sy = c->get_y();
                got_xy = true;
                break;
            }
        }
    }
    if (!got_xy) {
        g_fronts[seat][fi].m_city = BorderTurnHandler::k_front_idle;
        g_fronts[seat][fi].m_pl = U16_KEY_NULL;
        return false;
    }
    const u16 ci = WarTurnHandlerHelper::city_at_xy(st, seat, sx, sy);
    if (ci == U16_KEY_NULL) {
        g_fronts[seat][fi].m_city = BorderTurnHandler::k_front_idle;
        g_fronts[seat][fi].m_pl = U16_KEY_NULL;
        return false;
    }
    g_fronts[seat][fi].m_city = ci;
    g_fronts[seat][fi].m_pl = enemy;
    *out_fi = fi;
    return true;
}


static bool front_staging_xy (const GameState& st, u16 seat, u16 fi, u16* ox, u16* oy) {
    if (ox == nullptr || oy == nullptr || seat >= WarTurnHandler::k_seat_cap || fi >= WarTurnHandler::k_front_use) {
        return false;
    }
    if (!BorderTurnHandler::slot_city(g_fronts[seat][fi].m_city)) {
        return false;
    }
    const City* c = st.m_cities.get_city(g_fronts[seat][fi].m_city);
    if (c == nullptr || c->get_owner() != seat) {
        return false;
    }
    *ox = c->get_x();
    *oy = c->get_y();
    return true;
}

static void front_clear (u16 seat, u16 fi) {
    if (seat >= WarTurnHandler::k_seat_cap || fi >= WarTurnHandler::k_front_use) {
        return;
    }
    g_fronts[seat][fi].m_city = BorderTurnHandler::k_front_idle;
    g_fronts[seat][fi].m_pl = U16_KEY_NULL;
}

static void war_sec_clr () {
    SectorPathGradients::pool_teardown();
    SectorSupport::clr();
    for (u16 i = 0; i < WarTurnHandler::k_seat_cap; ++i) {
        g_exp[i].clr();
    }
    GenLandSectors::free_seeds(&g_seeds);
    delete g_gls;
    g_gls = nullptr;
    delete g_net;
    g_net = nullptr;
    delete g_adj;
    g_adj = nullptr;
}

static bool war_exp_begin_seat (u16 seat, u32 rng) {
    if (g_adj == nullptr || !g_adj->ok() || seat >= WarTurnHandler::k_seat_cap) {
        return false;
    }
    switch (sect_select_get_kind()) {
    case SectSelectKind::Walk:
        return SectorSelect_Walk::begin(g_exp[seat], *g_adj, g_seeds.m_pts, g_seeds.m_n, rng);
    case SectSelectKind::Defensible:
    default:
        return SectorSelect_Defensible::begin(g_exp[seat], *g_adj, g_seeds.m_pts, g_seeds.m_n, rng);
    }
}

static bool war_sec_begin (GameState& st) {
    PROF_TH_WAR_ENTER(__func__);
    war_sec_clr();
    g_gls = new GenLandSectors();
    if (g_gls == nullptr || !g_gls->begin(st.m_map)) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 0u);
        war_sec_clr();
        return false;
    }
    if (!g_gls->gen_seeds(k_sec_rng, &g_seeds) || g_seeds.m_n == 0u) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 1u);
        war_sec_clr();
        return false;
    }
    g_net = new LandSectorNetwork();
    if (g_net == nullptr
        || !GenLandSectorNetwork::build(g_gls->sectors(), g_gls->sector_n(), st.m_map, g_net)
        || !g_net->ok()) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 2u);
        war_sec_clr();
        return false;
    }
    g_adj = new LandSectorAdj();
    if (g_adj == nullptr || !g_adj->build(*g_net, g_gls->sector_n())) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 3u);
        war_sec_clr();
        return false;
    }
    if (!SectorSupport::bind(&st, &g_gls->sectors(), &g_seeds, g_net)) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 4u);
        war_sec_clr();
        return false;
    }
    if (!SectorPathGradients::pool_setup(g_gls->sectors(), g_gls->sector_n())) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 4u);
        war_sec_clr();
        return false;
    }
    if (st.m_player_states == nullptr) {
        LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 5u);
        war_sec_clr();
        return false;
    }
    for (u16 s = 0; s < st.m_player_n && s < WarTurnHandler::k_seat_cap; ++s) {
        if (st.m_player_states[s].m_lucky == 0u) {
            continue;
        }
        const u32 rng = k_sec_rng + 0x9E3779B9u * static_cast<u32>(s + 1u);
        if (!war_exp_begin_seat(s, rng)) {
            LOG_WAR_SEC_BEGIN_FAIL::LOG(SC_U32(st.m_current_turn), 6u);
            war_sec_clr();
            return false;
        }
        LOG_WAR_SECT_BEGIN::LOG(SC_U32(s), SC_U32(g_exp[s].start()), SC_U32(st.m_current_turn));
    }
    war_target_set_kind(WarTargetKind::SectorFlood);
    return true;
}

ExpansionState* WarTurnHandler::sec_exp (u16 seat) {
    if (seat >= k_seat_cap || !g_exp[seat].ok()) {
        return nullptr;
    }
    return &g_exp[seat];
}

const LandSectorAdj* WarTurnHandler::sec_adj () {
    return (g_adj != nullptr && g_adj->ok()) ? g_adj : nullptr;
}

const LandSectorSeedPt* WarTurnHandler::sec_pts () {
    return (g_seeds.m_pts != nullptr && g_seeds.m_n > 0u) ? g_seeds.m_pts : nullptr;
}

const Whiteboard_2B* WarTurnHandler::sec_wb () {
    if (g_gls == nullptr || !g_gls->ok()) {
        return nullptr;
    }
    return &g_gls->sectors();
}

u16 WarTurnHandler::sec_n () {
    return (g_gls != nullptr && g_gls->ok()) ? g_gls->sector_n() : 0u;
}

static void war_slot_reset (WarSlot* s) {
    if (s == nullptr) {
        return;
    }
    if (s->m_camp != nullptr) {
        s->m_camp->clr_campaign();
    }
    delete s->m_camp;
    s->m_camp = nullptr;
    delete s->m_mock;
    s->m_mock = nullptr;
    s->m_enemy = U16_KEY_NULL;
    s->m_front_i = U16_KEY_NULL;
    s->m_phase = WarPhase::Idle;
}

static void war_finish (GameState& st, u16 seat, WarSlot* s, bool no_tgts) {
    if (s == nullptr) {
        return;
    }
    const u16 enemy = s->m_enemy;
    for (u16 i = 0; i < st.m_player_n; ++i) {
        if (i == seat) {
            continue;
        }
        if (st.m_civ_relations.get(CivStaticDataKey::from_raw(seat), CivStaticDataKey::from_raw(i))
            != CivRel::CIV_REL_WAR) {
            continue;
        }
        if (i == enemy) {
            (void)NegotiatePeace::deal(st, seat, i);
        } else {
            st.m_civ_relations.set(
                CivStaticDataKey::from_raw(seat),
                CivStaticDataKey::from_raw(i),
                CivRel::CIV_REL_PEACE);
        }
    }
    if (st.m_player_states != nullptr && seat < st.m_player_n) {
        st.m_player_states[seat].m_at_war = 0u;
    }
    if (no_tgts) {
        if (s->m_camp != nullptr) {
            for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
                const WarArmy* a = s->m_camp->army(i);
                if (a != nullptr && a->m_hd != U16_KEY_NULL) {
                    ArmyGroupManager::stand_clear_front(st, seat, a->m_front);
                    front_clear(seat, a->m_front);
                }
            }
            s->m_camp->clr_army_flags();
        }
        ArmyGroupManager::stand_clear_front(st, seat, s->m_front_i);
        front_clear(seat, s->m_front_i);
    } else {
        ArmyGroupManager::stand_save(seat, (s->m_camp != nullptr) ? &s->m_camp->armies() : nullptr);
    }
    if (s->m_camp != nullptr) {
        ArmyGroupManager::dep_clr_tile_seat(st, seat, s->m_camp->staging_x(), s->m_camp->staging_y());
        ArmyGroupManager::dep_clr_tile_seat(st, seat, s->m_camp->target_x(), s->m_camp->target_y());
    }
    ArmyGroupManager::dep_release_seat(st, seat);
    war_slot_reset(s);
}


static void war_peace_mock (GameState& st, u16 seat, WarSlot* s, u16 tx, u16 ty) {
    LOG_WAR_PEACE_MOCK::LOG(SC_U32(seat), SC_U32(tx), SC_U32(ty), SC_U32(st.m_current_turn));
    war_finish(st, seat, s, false);
}

static bool war_begin_buildup (
    GameState& st,
    u16 seat,
    WarSlot* s,
    u16 tx,
    u16 ty,
    u16 army_n,
    u16 barrage_n) {
    PROF_TH_WAR_ENTER(__func__);
    if (s == nullptr || s->m_camp == nullptr) {
        return false;
    }
    WarTurnHandler& camp = *s->m_camp;
    LOG_WAR_SIEGE_FAIL_BUILDUP::LOG(
        SC_U32(seat), SC_U32(s->m_enemy), SC_U32(tx), SC_U32(ty), SC_U32(st.m_current_turn),
        SC_U32(army_n), SC_U32(barrage_n));
    const u16 sx = camp.staging_x();
    const u16 sy = camp.staging_y();
    if (!camp.make_muster_gradient(sx, sy)) {
        if (!camp.has_armies()) {
            return false;
        }
        s->m_phase = WarPhase::Army;
        return true;
    }
    if (camp.do_total_muster() == 0u) {
        if (camp.has_armies()) {
            s->m_phase = WarPhase::Army;
            return true;
        }
        return false;
    }
    s->m_phase = WarPhase::BuildUp;
    return true;
}

static bool war_try_mocks (GameState& st, u16 seat, WarSlot* s, WarTurnHandler& camp) {
    PROF_TH_WAR_ENTER(__func__);
    if (s == nullptr || s->m_mock == nullptr) {
        war_peace_mock(st, seat, s, camp.target_x(), camp.target_y());
        return false;
    }
    {
        UnitAddKey heads[WarTurnHandler::k_grp_use];
        u16 hn = 0u;
        for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
            const u16 hd = camp.atk_hd(i);
            if (hd == U16_KEY_NULL) {
                continue;
            }
            heads[hn++] = UnitAddKey::from_raw(hd);
        }
        if (hn == 0u || !s->m_mock->collect_grps(st, seat, heads, hn) || !s->m_mock->ok()) {
            war_peace_mock(st, seat, s, camp.target_x(), camp.target_y());
            return false;
        }
    }
    u16 tx = camp.target_x();
    u16 ty = camp.target_y();
    if (camp.flag_i() != U16_KEY_NULL) {
        WarArmy* fl = camp.army(camp.flag_i());
        if (fl != nullptr && fl->m_hd != U16_KEY_NULL) {
            tx = fl->m_tx;
            ty = fl->m_ty;
        }
    }
    {
        const u16 army_n0 = s->m_mock->army_n();
        const u16 barrage_n0 = s->m_mock->barrage_n(st);
        u32 size_sum = 0u;
        for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
            const u16 hd = camp.atk_hd(i);
            if (hd == U16_KEY_NULL) {
                continue;
            }
            UnitAddKey cur = UnitAddKey::from_raw(hd);
            while (cur.is_valid()) {
                const UnitAddStruct* u = st.m_units.get_unit_add(cur);
                if (u == nullptr) {
                    break;
                }
                size_sum += static_cast<u32>(u->m_unit_size);
                if (u->m_next_unit_in_group == U16_KEY_NULL) {
                    break;
                }
                cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
            }
        }
        LOG_WAR_MOCK_PREP::LOG(
            SC_U32(seat), SC_U32(s->m_enemy), SC_U32(tx), SC_U32(ty), SC_U32(st.m_current_turn),
            SC_U32(army_n0), SC_U32(barrage_n0), SC_U32(size_sum));
    }
    if (camp.prep_mocks(*s->m_mock)) {
        LOG_WAR_MOCK_PREP_RSLT::LOG(
            SC_U32(seat), SC_U32(s->m_enemy), SC_U32(st.m_current_turn), 1u,
            SC_U32(s->m_mock->army_n()), SC_U32(s->m_mock->barrage_n(st)));
        return true;
    }
    LOG_WAR_MOCK_PREP_RSLT::LOG(
        SC_U32(seat), SC_U32(s->m_enemy), SC_U32(st.m_current_turn), 0u,
        SC_U32(s->m_mock->army_n()), SC_U32(s->m_mock->barrage_n(st)));
    const u16 army_n = s->m_mock->army_n();
    const u16 barrage_n = s->m_mock->barrage_n(st);
    if (!war_begin_buildup(st, seat, s, tx, ty, army_n, barrage_n)) {
        war_peace_mock(st, seat, s, tx, ty);
    }
    return false;
}

bool WarTurnHandler::prep_mocks (MockMusterSiege& mock) {
    PROF_TH_WAR_ENTER(__func__);
    if (!ok() || !mock.ok()) {
        return false;
    }
    static const u16 k_min_barrage = 10u;
    if (mock.barrage_n(m_st) > k_min_barrage) {
        if (m_armies.flag_i() == U16_KEY_NULL) {
            return has_armies();
        }
        return m_armies.flag_i() < k_atk_cap && m_armies.at(m_armies.flag_i()).m_hd != U16_KEY_NULL;
    }
    bool flag_ok = (m_armies.flag_i() == U16_KEY_NULL);
    const u16 enemy = static_cast<u16>(m_enemy);
    for (u16 i = 0; i < grp_use_n(); ++i) {
        if (m_armies.at(i).m_hd == U16_KEY_NULL) {
            continue;
        }
        MockSiegeRslt r = {};
        if (mock.siege(m_st, m_armies.at(i).m_tx, m_armies.at(i).m_ty, &r) && r.m_taken) {
            if (i == m_armies.flag_i()) {
                flag_ok = true;
            }
            continue;
        }
        bool got = false;
        const u16 budget = (m_tgt_n > 0u) ? m_tgt_n : k_tgt_cap;
        for (u16 t = 0; t < budget; ++t) {
            u16 tx = 0u;
            u16 ty = 0u;
            if (!assign_army_city(i, enemy, &tx, &ty)) {
                break;
            }
            r = {};
            if (mock.siege(m_st, tx, ty, &r) && r.m_taken) {
                got = true;
                if (i == m_armies.flag_i()) {
                    flag_ok = true;
                }
                break;
            }
        }
        if (got) {
            continue;
        }
        if (i == m_armies.flag_i()) {
            continue;
        }
        (void)rejoin_flag(i);
    }
    return flag_ok;
}

static bool war_start_camp (GameState& st, u16 seat, u16 enemy, WarSlot* s) {
    PROF_TH_WAR_ENTER(__func__);
    EVAL_COUNT_ARTILLERY::EVAL(st, seat);
    if (s == nullptr || seat >= st.m_player_n || enemy >= st.m_player_n || seat == enemy) {
        LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 0u);
        return false;
    }
    u16 fi = U16_KEY_NULL;
    if (!front_ensure(st, seat, enemy, &fi)) {
        LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 1u);
        return false;
    }
    u16 sx = 0u;
    u16 sy = 0u;
    if (!front_staging_xy(st, seat, fi, &sx, &sy)) {
        front_clear(seat, fi);
        LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 1u);
        return false;
    }
    if (s->m_camp != nullptr) {
        s->m_camp->clr_campaign();
    }
    delete s->m_camp;
    s->m_camp = nullptr;
    delete s->m_mock;
    s->m_mock = nullptr;
    WarTurnHandler* camp = new WarTurnHandler(st, seat);
    if (camp == nullptr || !camp->ok()) {
        LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 2u);
        delete camp;
        return false;
    }
    u16 stood = ArmyGroupManager::stand_load(camp->armies(), seat);
    if (stood == 0u) {
        UnitAddKey hd = UnitAddKey::None();
        if (UnitGroupManagement::form_one_tile_army(st, sx, sy, seat, &hd) && hd.is_valid()
            && camp->bind_standing(0u, hd.value(), fi)) {
            stood = 1u;
            camp->armies().dep_note_army(hd.value());
        } else {
            u16 cx = 0u;
            u16 cy = 0u;
            if (st.m_player_states != nullptr && seat < st.m_player_n) {
                const u16 mci = st.m_player_states[seat].m_muster_city;
                if (mci != U16_KEY_NULL) {
                    const City* mc = st.m_cities.get_city(mci);
                    if (mc != nullptr && mc->get_owner() == seat) {
                        cx = mc->get_x();
                        cy = mc->get_y();
                    }
                }
            }
            if (cx != 0u || cy != 0u) {
                hd = UnitAddKey::None();
                if (UnitGroupManagement::form_one_tile_army(st, cx, cy, seat, &hd) && hd.is_valid()
                    && camp->bind_standing(0u, hd.value(), fi)) {
                    stood = 1u;
                    camp->armies().dep_note_army(hd.value());
                }
            }
        }
    }
    WarPhase phase = WarPhase::Muster;
    if (stood > 0u) {
        phase = WarPhase::Reassemble;
    } else {
        if (!camp->make_muster_gradient(sx, sy)) {
            LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 3u);
            delete camp;
            return false;
        }
        if (camp->do_total_muster() == 0u) {
            LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 5u);
            delete camp;
            return false;
        }
        if (!camp->determine_exposure(enemy)) {
            LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 4u);
            delete camp;
            return false;
        }
    }
    MockMusterSiege* mock = new MockMusterSiege();
    bool mock_ok = false;
    if (mock != nullptr && stood > 0u) {
        UnitAddKey heads[WarTurnHandler::k_grp_use];
        u16 hn = 0u;
        for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
            const u16 raw = camp->atk_hd(i);
            if (raw == U16_KEY_NULL) {
                continue;
            }
            heads[hn++] = UnitAddKey::from_raw(raw);
        }
        mock_ok = (hn > 0u) && mock->collect_grps(st, seat, heads, hn);
    } else if (mock != nullptr) {
        mock_ok = mock->collect(st, seat);
    }
    if (!mock_ok) {
        LOG_WAR_START_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(st.m_current_turn), 5u);
        if (camp != nullptr) {
            camp->clr_army_flags();
            camp->clr_campaign();
        }
        delete mock;
        delete camp;
        return false;
    }

    s->m_camp = camp;
    s->m_mock = mock;
    s->m_enemy = enemy;
    s->m_front_i = fi;
    s->m_phase = phase;
    u32 unit_n = 0u;
    u32 size_sum = 0u;
    camp->muster_units(&unit_n, &size_sum);
    LOG_WAR_MUSTER::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(sx), SC_U32(sy), SC_U32(unit_n), SC_U32(size_sum), SC_U32(camp->muster_n()), SC_U32(st.m_current_turn));
    return true;
}

static void bind_generals (GameState& st, u16 seat, WarSlot* s) {
    if (st.m_player_states == nullptr || seat >= st.m_player_n) {
        return;
    }
    PlayerState& ps = st.m_player_states[seat];
    for (u16 i = 0; i < static_cast<u16>(GENERAL_SLOTS); ++i) {
        ps.m_generals[i].unasgn();
    }
    if (s == nullptr || s->m_camp == nullptr) {
        return;
    }
    WarTurnHandler& camp = *s->m_camp;
    const u16 lim = WarTurnHandlerHelper::gen_lim(st, seat);
    u16 slot = 0u;
    for (u16 i = 0; i < WarTurnHandler::k_grp_use && slot < lim; ++i) {
        const u16 hd = camp.atk_hd(i);
        if (hd == U16_KEY_NULL) {
            continue;
        }
        ps.m_generals[slot].asgn(hd);
        ++slot;
    }
}

static void push_front_sync (GameState& st, u16 seat, WarSlot* s) {
    if (s == nullptr || s->m_camp == nullptr) {
        return;
    }
    EmpireMuster* emp = EmpireMuster::at(seat);
    if (emp == nullptr) {
        return;
    }
    WarTurnHandler& camp = *s->m_camp;
    camp.armies().dep_sync_rf();
    const u16 fi = camp.flag_i();
    if (fi == U16_KEY_NULL) {
        return;
    }
    WarArmy* fl = camp.army(fi);
    if (fl == nullptr || fl->m_hd == U16_KEY_NULL) {
        return;
    }
    const u16 ah = emp->disp().army();
    if (ah != U16_KEY_NULL && ah != fl->m_hd) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(ah));
        if (u != nullptr && u->m_player_idx == seat && u->m_x != U16_KEY_NULL) {
            fl->m_hd = ah;
        }
    }
    emp->disp().set_army(fl->m_hd);
    camp.armies().dep_note_army(fl->m_hd);
    const UnitAddStruct* fu = st.m_units.get_unit_add(UnitAddKey::from_raw(fl->m_hd));
    if (fu == nullptr || fu->m_x == U16_KEY_NULL) {
        return;
    }
    (void)emp->set_front_dest(fu->m_x, fu->m_y);
}

static void war_stop (GameState& st, u16 seat, WarSlot* s, bool no_tgts) {
    PROF_TH_WAR_ENTER(__func__);
    war_finish(st, seat, s, no_tgts);
}

static void war_do_form (GameState& st, u16 seat, WarSlot* s) {
    PROF_TH_WAR_ENTER(__func__);
    if (s == nullptr || s->m_camp == nullptr) {
        return;
    }
    WarTurnHandler& camp = *s->m_camp;
    s->m_phase = WarPhase::Form;
    if (!camp.form_army()) {
        LOG_WAR_FORM_ARMY_FAIL::LOG(SC_U32(seat), SC_U32(s->m_enemy), SC_U32(st.m_current_turn));
        war_stop(st, seat, s, false);
        return;
    }
    for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
        WarArmy* slot = camp.army(i);
        if (slot == nullptr || slot->m_hd == U16_KEY_NULL) {
            continue;
        }
        slot->m_front = s->m_front_i;
        (void)ArmyUpgradeMng::upgrade_all(st, seat, slot->m_hd, camp.staging_x(), camp.staging_y());
    }
    camp.armies().dep_sync_from_slots();
    u16 tx = 0u;
    u16 ty = 0u;
    if (!camp.set_target_city(s->m_enemy, &tx, &ty)) {
        war_stop(st, seat, s, true);
        return;
    }
    camp.armies().dep_note_xy(tx, ty);
    if (camp.enemy() != U8_KEY_NULL) {
        s->m_enemy = camp.enemy();
    }
    if (!war_try_mocks(st, seat, s, camp)) {
        return;
    }
    s->m_phase = WarPhase::Army;
    push_front_sync(st, seat, s);
}

static void war_advance (GameState& st, u16 seat, WarSlot* s) {
    PROF_TH_WAR_ENTER(__func__);
    if (s == nullptr || s->m_camp == nullptr || s->m_enemy == U16_KEY_NULL) {
        return;
    }
    WarTurnHandler& camp = *s->m_camp;
    switch (s->m_phase) {
    case WarPhase::Reassemble: {
        if (camp.tick_reassemble(g_fronts[seat], WarTurnHandler::k_front_use)) {
            break;
        }
        if (!camp.has_armies()) {
            war_stop(st, seat, s, false);
            break;
        }
        u16 tx = 0u;
        u16 ty = 0u;
        if (!camp.set_target_city(s->m_enemy, &tx, &ty)) {
            war_stop(st, seat, s, true);
            break;
        }
        if (camp.enemy() != U8_KEY_NULL) {
            s->m_enemy = camp.enemy();
        }
        if (!war_try_mocks(st, seat, s, camp)) {
            break;
        }
        s->m_phase = WarPhase::Army;
        push_front_sync(st, seat, s);
        break;
    }
    case WarPhase::Muster:
        if (!camp.walk_muster()) {
            prep_eval_muster_grps(camp);
            (void)camp.flatten_muster();
            war_do_form(st, seat, s);
        }
        break;
    case WarPhase::Form:
        war_do_form(st, seat, s);
        break;
    case WarPhase::BuildUp: {
        if (camp.walk_muster()) {
            break;
        }
        prep_eval_muster_grps(camp);
        (void)camp.flatten_muster();
        (void)camp.absorb_muster_to_flag();
        for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
            WarArmy* slot = camp.army(i);
            if (slot == nullptr || slot->m_hd == U16_KEY_NULL) {
                continue;
            }
            (void)ArmyUpgradeMng::upgrade_all(st, seat, slot->m_hd, camp.staging_x(), camp.staging_y());
        }
        if (s->m_mock == nullptr || !s->m_mock->collect(st, seat)) {
            war_stop(st, seat, s, false);
            break;
        }
        if (!war_try_mocks(st, seat, s, camp)) {
            break;
        }
        s->m_phase = WarPhase::Army;
        break;
    }
    case WarPhase::Army: {
        push_front_sync(st, seat, s);
        camp.armies().dep_sync_from_slots();
        (void)camp.tick_reinforce(g_fronts[seat], WarTurnHandler::k_front_use);
        bool busy = false;
        bool need = false;
        u16 live = 0u;
        for (u16 i = 0; i < WarTurnHandler::k_grp_use; ++i) {
            WarArmy* slot = camp.army(i);
            if (slot == nullptr || slot->m_hd == U16_KEY_NULL) {
                continue;
            }
            camp.armies().dep_note_xy(slot->m_tx, slot->m_ty);
            if (slot->m_split != U16_KEY_NULL) {
                camp.armies().dep_note_split(slot->m_split);
            }
            const UnitAddStruct* hu = st.m_units.get_unit_add(UnitAddKey::from_raw(slot->m_hd));
            if (hu == nullptr || hu->m_x == U16_KEY_NULL || hu->m_health == 0u) {
                camp.armies().dep_del_army(slot->m_hd);
                slot->m_hd = U16_KEY_NULL;
                camp.drop_army(i);
                continue;
            }
            camp.armies().dep_note_army(slot->m_hd);
            camp.armies().dep_note_army_xy(hu->m_x, hu->m_y);
            ++live;
            if (slot->m_phase == ArmyPhase::Idle) {
                need = true;
                continue;
            }
            const ArmyTurnRslt ar = camp.army_handle(i);
            if (ar == ArmyTurnRslt::Busy) {
                busy = true;
                continue;
            }
            if (ar == ArmyTurnRslt::NeedTarget) {
                need = true;
                continue;
            }
            hu = st.m_units.get_unit_add(UnitAddKey::from_raw(slot->m_hd));
            if (hu == nullptr || hu->m_x == U16_KEY_NULL || hu->m_health == 0u) {
                camp.armies().dep_del_army(slot->m_hd);
                slot->m_hd = U16_KEY_NULL;
            } else {
                camp.armies().dep_note_army(slot->m_hd);
                camp.armies().dep_note_army_xy(hu->m_x, hu->m_y);
            }
            if (slot->m_split != U16_KEY_NULL) {
                camp.armies().dep_note_split(slot->m_split);
            }
            camp.armies().dep_note_xy(slot->m_tx, slot->m_ty);
            camp.drop_army(i);
            --live;
        }
        if (busy) {
            break;
        }
        if (need) {
            s->m_phase = WarPhase::Retarget;
            break;
        }
        if (live == 0u) {
            if (camp.armies().try_rebind(s->m_front_i, camp.staging_x(), camp.staging_y(), camp.target_x(), camp.target_y())) {
                s->m_phase = WarPhase::Retarget;
                break;
            }
            ArmyGroupManager::dep_clr_tile_seat(st, seat, camp.staging_x(), camp.staging_y());
            ArmyGroupManager::dep_release_seat(st, seat);
            war_stop(st, seat, s, false);
        }
        break;
    }
    case WarPhase::Retarget: {
        u16 tx = 0u;
        u16 ty = 0u;
        if (!camp.retarget_idle(s->m_enemy, &tx, &ty)) {
            LOG_WAR_RETARGET_FAIL::LOG(SC_U32(seat), SC_U32(s->m_enemy), SC_U32(st.m_current_turn));
            war_stop(st, seat, s, true);
            break;
        }
        if (camp.enemy() != U8_KEY_NULL) {
            s->m_enemy = camp.enemy();
        }
        if (!war_try_mocks(st, seat, s, camp)) {
            break;
        }
        s->m_phase = WarPhase::Army;
        break;
    }
    case WarPhase::Idle:
    default:
        break;
    }
}

bool WarTurnHandler::begin (GameState& state) {
    PROF_TH_WAR_ENTER(__func__);
    clear();
    if (state.m_player_n == 0u || state.m_player_n > k_seat_cap) {
        LOG_WAR_BEGIN_FAIL::LOG(SC_U32(state.m_player_n), SC_U32(state.m_current_turn));
        return false;
    }
    g_war_st = &state;
    g_war_n = state.m_player_n;
    fronts_idle_all(g_war_n);
    ArmyGroupManager::seat_idle_all(g_war_n);
    for (u16 i = 0u; i < g_war_n; ++i) {
        g_war[i].m_camp = nullptr;
        g_war[i].m_mock = nullptr;
        g_war[i].m_enemy = U16_KEY_NULL;
        g_war[i].m_front_i = U16_KEY_NULL;
        g_war[i].m_phase = WarPhase::Idle;
    }
    (void)war_sec_begin(state);
    (void)EmpireMuster::setup(10u);
    if (!EmpireMuster::begin(state)) {
        LOG_WAR_BEGIN_FAIL::LOG(SC_U32(state.m_player_n), SC_U32(state.m_current_turn));
        clear();
        return false;
    }
    return true;
}

void WarTurnHandler::clear () {
    for (u16 i = 0u; i < g_war_n && i < k_seat_cap; ++i) {
        war_slot_reset(&g_war[i]);
    }
    fronts_idle_all(g_war_n);
    ArmyGroupManager::seat_idle_all(g_war_n);
    g_war_st = nullptr;
    g_war_n = 0u;
    EmpireMuster::clear();
    war_sec_clr();
}

bool WarTurnHandler::pick_enemy (GameState& state, u16 seat, u16* out_enemy) {
    PROF_TH_WAR_ENTER(__func__);
    if (out_enemy == nullptr || g_war_st != &state || seat >= g_war_n || state.m_player_states == nullptr) {
        LOG_WAR_PICK_ENEMY_FAIL::LOG(SC_U32(seat), SC_U32(state.m_current_turn), 0u);
        return false;
    }
    u16 fx = 0u;
    u16 fy = 0u;
    bool have = false;
    const u16 cn = state.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = state.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        fx = c->get_x();
        fy = c->get_y();
        have = true;
        break;
    }
    if (!have) {
        LOG_WAR_PICK_ENEMY_FAIL::LOG(SC_U32(seat), SC_U32(state.m_current_turn), 1u);
        return false;
    }
    WarTargetPlan plan;
    plan.m_enemy = U16_KEY_NULL;
    plan.m_n = 0u;
    if (!war_target_pick(state, seat, fx, fy, &plan)) {
        LOG_WAR_PICK_ENEMY_FAIL::LOG(SC_U32(seat), SC_U32(state.m_current_turn), 1u);
        return false;
    }
    if (plan.m_enemy >= state.m_player_n || plan.m_enemy == seat) {
        LOG_WAR_PICK_ENEMY_FAIL::LOG(SC_U32(seat), SC_U32(state.m_current_turn), 2u);
        return false;
    }
    if (state.m_player_states[plan.m_enemy].m_lucky != 0u
        || state.m_player_states[plan.m_enemy].m_is_active == 0u) {
        LOG_WAR_PICK_ENEMY_FAIL::LOG(SC_U32(seat), SC_U32(state.m_current_turn), 3u);
        return false;
    }
    *out_enemy = plan.m_enemy;
    return true;
}

bool WarTurnHandler::engage (GameState& state, u16 seat, u16 enemy) {
    PROF_TH_WAR_ENTER(__func__);
    if (g_war_st != &state || seat >= g_war_n || enemy >= g_war_n || seat == enemy) {
        LOG_WAR_ENGAGE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(state.m_current_turn), 0u);
        return false;
    }
    if (state.m_player_states == nullptr) {
        LOG_WAR_ENGAGE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(state.m_current_turn), 1u);
        return false;
    }
    war_slot_reset(&g_war[seat]);
    if (!war_start_camp(state, seat, enemy, &g_war[seat])) {
        LOG_WAR_ENGAGE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(state.m_current_turn), 2u);
        return false;
    }
    return true;
}

bool WarTurnHandler::is_engaged (u16 seat) {
    return seat < g_war_n && g_war[seat].m_enemy != U16_KEY_NULL;
}

const SectorPathGradients* WarTurnHandler::path_grads (u16 pool_i) {
    return SectorPathGradients::pool_bank(pool_i);
}

void WarTurnHandler::handle (GameState& state) {
    PROF_TH_WAR_ENTER(__func__);
    if (g_war_st != &state || state.m_player_states == nullptr) {
        return;
    }
    for (u16 seat = 0u; seat < g_war_n; ++seat) {
        PlayerState& ps = state.m_player_states[seat];
        if (ps.m_is_active == 0u || ps.m_ai_controlled == 0u) {
            continue;
        }
        WarSlot& s = g_war[seat];
        if (s.m_enemy == U16_KEY_NULL) {
            continue;
        }
        if (s.m_camp == nullptr) {
            if (!war_start_camp(state, seat, s.m_enemy, &s)) {
                LOG_WAR_HANDLE_CAMP_FAIL::LOG(SC_U32(seat), SC_U32(s.m_enemy), SC_U32(state.m_current_turn));
                war_stop(state, seat, &s, false);
                continue;
            }
        }
        bind_generals(state, seat, &s);
        war_advance(state, seat, &s);
    }
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
