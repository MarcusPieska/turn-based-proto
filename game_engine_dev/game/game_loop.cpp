//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "game_loop.h"
#include "assert_log.h"
#include "log_dbg.h"

#include <cstring>
#include "build_adds_array.h"
#include "city.h"
#include "flood_border_claim.h"
#include "city_muster_grad.h"
#include "empire_muster.h"

#if GAME_LOOP_USE_EVENT_SCHED
#include "event_scheduler.h"
#include "settler_events.h"
#include "war_events.h"
#include "worker_events.h"
#endif

#include "city_tracer.h"
#include "city_role_assigner.h"
#include "city_turn_handler.h"
#include "combat_mng.h"
#include "defensive_unit_turn_handler.h"
#include "derived_statics_io.h"
#include "game_array_simple.h"
#include "game_map_defs.h"
#include "game_state.h"
#include "army_general_turn_handler.h"
#include "mock_muster_siege.h"
#include "mvt_pts_boost_mng.h"
#include "profile_time_opt.h"
#include "ledger_balance_turn_handler.h"
#include "lucky_seat_turn.h"
#include "research_turn_handler.h"
#include "resource_turn_handler.h"
#include "runtime_statics.h"
#include "runtime_trace_dbg.h"
#include "settler_turn_handler.h"
#include "tile_attr_tables.h"
#include "unit_add_struct.h"
#include "unit_add_vector.h"
#include "unit_add_vector_key.h"
#include "unit_domain_enum.h"
#include "unit_movement_mng.h"
#include "unit_roster_mng.h"
#include "unit_static_key.h"
#include "unit_turn_handler.h"
#include "unit_utility_helper.h"
#include "war_turn_handler.h"
#include "whiteboard_mng.h"
#include "worker_build_progress.h"
#include "worker_turn_handler_mk2.h"

//================================================================================================================================
//=> - Constants -
//================================================================================================================================

#define WAR_DECLARE_MIN_ARMY 20u
#define WAR_DECLARE_MIN_BARRAGE 10u

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static const u16 k_claim_cult = 25u;

static bool unit_is_land_army (GameState& s, const UnitAddStruct& u) {
    if (s.m_statics == nullptr) {
        return false;
    }
    const u16 typ_n = s.m_statics->unit().get_item_count();
    if (u.m_unit_typ_idx >= typ_n) {
        return false;
    }
    const u16 ut = s.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u.m_unit_typ_idx)).type;
    return UnitUtilityHelper::is_type_for_land_army(ut);
}

static u16 muster_city_army_n (GameState& s, u16 seat) {
    if (s.m_player_states == nullptr || seat >= s.m_player_n) {
        return 0u;
    }
    const u16 ci = s.m_player_states[seat].m_muster_city;
    if (ci == U16_KEY_NULL) {
        return 0u;
    }
    const City* c = s.m_cities.get_city(ci);
    if (c == nullptr || c->get_owner() != seat) {
        return 0u;
    }
    static const u16 k_cap = 64u;
    UnitAddKey keys[k_cap];
    u16 n = 0u;
    if (!UnitMovementMng::muster_collect_depart(s, c->get_x(), c->get_y(), seat, keys, k_cap, &n) || n == 0u) {
        return 0u;
    }
    u16 units = 0u;
    for (u16 i = 0u; i < n; ++i) {
        UnitAddKey cur = keys[i];
        while (cur.is_valid()) {
            const UnitAddStruct* u = s.m_units.get_unit_add(cur);
            if (u == nullptr) {
                break;
            }
            if (unit_is_land_army(s, *u)) {
                ++units;
            }
            if (u->m_next_unit_in_group == U16_KEY_NULL) {
                break;
            }
            cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
        }
    }
    return units;
}

static void arm_settling (GameState& state) {
    GAME_EXPECT(state.m_player_states != nullptr, "GameLoop arm_settling got nullptr player states");
    for (u16 p = 0; p < state.m_player_n; ++p) {
        state.m_player_states[p].m_target_settlements = SETTLER_MISSION_SLOTS;
    }
}

static void claim_city_borders (GameState& state) {
    const u16 cn = state.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        City* c = state.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() == U16_KEY_NULL) {
            continue;
        }
        FloodBorderClaim::claim_expand(c->get_x(), c->get_y(), 0, k_claim_cult, static_cast<u8>(c->get_owner()));
    }
}

static void refill_mp (GameState& state, u16 unit_idx) {
    UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));

    GAME_EXPECT(u != nullptr, "GameLoop refill_mp got nullptr unit");
    GAME_EXPECT(state.m_statics != nullptr, "GameLoop refill_mp got nullptr statics");
    MvtPtsBoostMng::fill(state, u);
}

static void after_city_turns (GameState& state) {
    GAME_EXPECT(state.m_player_states != nullptr, "GameLoop after_city_turns got nullptr player states");
    for (u16 p = 0; p < state.m_player_n; ++p) {
        City::refresh_city_worker_flags(state, p);
        PlayerState& ps = state.m_player_states[p];

        ps.m_last_turn_population_count = ps.m_this_turn_population_count;
        ps.m_last_turn_city_count = ps.m_this_turn_city_count;
        ps.m_this_turn_population_count = 0;
        ps.m_this_turn_city_count = 0;

        ps.m_last_turn_new_land_unit_build_support = ps.m_this_turn_new_land_unit_build_support;
        ps.m_last_turn_new_naval_unit_build_support = ps.m_this_turn_new_naval_unit_build_support;
        ps.m_this_turn_new_land_unit_build_support = 0;
        ps.m_this_turn_new_naval_unit_build_support = 0;

        ps.m_last_turn_settler_build_n = ps.m_this_turn_settler_build_n;
        ps.m_this_turn_settler_build_n = 0;
        ps.m_last_turn_settler_count = 0;
        ps.m_defensive_unit_count = 0;
    }
}

static void run_research_pulse (GameState& state) {
    GAME_EXPECT(state.m_player_states != nullptr, "GameLoop run_research_pulse null player states");
    for (u16 p = 0; p < state.m_player_n; ++p) {
        PlayerState& ps = state.m_player_states[p];
        LOG_PLAYER_COMMERCE_RAW::LOG(p, ps.m_commerce_from_turn);
        LedgerBalanceTurnHandler::handle(state, p);
        LOG_PLAYER_RESEARCH_PERC::LOG(p, ps.m_research_spending_perc);
        ResearchTurnHandler::handle(state, p);
        LOG_PLAYER_COMMERCE::LOG(p, ps.m_commerce);
        LOG_PLAYER_SCIENCE::LOG(p, ps.m_research);
    }
}

static void run_city_turns (GameState& state) {
    PTO_START(PtoId::PTO_CITY_LOOP);
    SettlerTurnHandler::refresh_targets(state);
    GAME_EXPECT(state.m_player_states != nullptr, "GameLoop run_city_turns got nullptr player states");
    for (u16 p = 0; p < state.m_player_n; ++p) {
        PlayerState& ps = state.m_player_states[p];
        ps.m_free_land_unit_support = 0;
        ps.m_free_naval_unit_support = 0;
        ps.m_land_unit_upkeep_needed = 0;
        ps.m_naval_unit_upkeep_needed = 0;
        CityRoleAssigner::handle(state, p);
    }
    const u16 cn = state.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        GAME_EXPECT(state.m_cities.get_city(i) != nullptr, "GameLoop run_city_turns got nullptr city");
        CityTurnHandler::handle(state, i);
    }
    LOG_CITY_FLUSH(());
    after_city_turns(state);
    PTO_STOP(PtoId::PTO_CITY_LOOP);
}

static void add_upkeep (u16* dst, u16 cost) {
    const u32 sum = static_cast<u32>(*dst) + static_cast<u32>(cost);
    *dst = sum > 65535u ? 65535u : static_cast<u16>(sum);
}

static void charge_unit_upkeep (GameState& state, UnitAddStruct* u) {
    GAME_EXPECT(u != nullptr, "GameLoop charge_unit_upkeep null unit");
    GAME_EXPECT(state.m_statics != nullptr, "GameLoop charge_unit_upkeep null statics");
    GAME_EXPECT(state.m_player_states != nullptr, "GameLoop charge_unit_upkeep null player states");
    const u16 player = u->m_player_idx;
    GAME_EXPECT(player < state.m_player_n, "GameLoop charge_unit_upkeep player out of bounds");
    PlayerState& ps = state.m_player_states[player];
    const UnitStaticDataStruct& us = state.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u->m_unit_typ_idx));
    const bool is_land = us.domain == static_cast<u16>(UnitDomain::LAND);
    const bool is_sea = us.domain == static_cast<u16>(UnitDomain::SEA);
    if (!is_land && !is_sea) {
        return;
    }
    City* city = nullptr;
    if (state.m_map.get_add_typ(u->m_x, u->m_y) == BUILD_ADD_CITY) {
        const u16 city_idx = state.m_map.get_add_idx(u->m_x, u->m_y);
        City* c = state.m_cities.get_city(city_idx);
        if (c != nullptr && c->get_owner() == player) {
            city = c;
        }
    }
    if (is_land) {
        if (city != nullptr) {
            city->refund_land_unit_upkeep(*u, &ps);
        } else {
            add_upkeep(&ps.m_land_unit_upkeep_needed, static_cast<u16>(1u + static_cast<u16>(u->m_unit_size)));
        }
        return;
    }
    if (city != nullptr) {
        city->refund_naval_unit_upkeep(*u, &ps);
    } else {
        add_upkeep(&ps.m_naval_unit_upkeep_needed, 1u);
    }
}

static void settle_unit_upkeep (GameState& state) {
    GAME_EXPECT(state.m_player_states != nullptr, "GameLoop settle_unit_upkeep null player states");
    for (u16 p = 0; p < state.m_player_n; ++p) {
        PlayerState& ps = state.m_player_states[p];
        if (ps.m_land_unit_upkeep_needed > ps.m_free_land_unit_support) {
            ps.m_target_new_land_unit_support = 0;
            ps.m_land_unit_upkeep_needed = static_cast<u16>(ps.m_land_unit_upkeep_needed - ps.m_free_land_unit_support);
        } else {
            ps.m_target_new_land_unit_support = static_cast<u16>(ps.m_free_land_unit_support - ps.m_land_unit_upkeep_needed);
            ps.m_land_unit_upkeep_needed = 0;
        }
        if (ps.m_naval_unit_upkeep_needed > ps.m_free_naval_unit_support) {
            ps.m_target_new_naval_unit_support = 0;
            ps.m_naval_unit_upkeep_needed = static_cast<u16>(ps.m_naval_unit_upkeep_needed - ps.m_free_naval_unit_support);
        } else {
            ps.m_target_new_naval_unit_support = static_cast<u16>(ps.m_free_naval_unit_support - ps.m_naval_unit_upkeep_needed);
            ps.m_naval_unit_upkeep_needed = 0;
        }
        const u32 cost = static_cast<u32>(ps.m_land_unit_upkeep_needed) + static_cast<u32>(ps.m_naval_unit_upkeep_needed);
        LOG_PLAYER_COMMERCE_RAW::LOG(p, ps.m_commerce_from_turn);
        LedgerBalanceTurnHandler::handle(state, p);
        LOG_PLAYER_RESEARCH_PERC::LOG(p, ps.m_research_spending_perc);
        u32 from = ps.m_commerce_from_turn;
        u32 pay = cost;
        if (pay > from) {
            // TODO: signed treasury deficit + next-turn unit disband when cost exceeds turn income
            pay = from;
        }
        ps.m_commerce_from_turn = from - pay;
        ResearchTurnHandler::handle(state, p);
        LOG_PLAYER_COMMERCE::LOG(p, ps.m_commerce);
        LOG_PLAYER_SCIENCE::LOG(p, ps.m_research);
    }
}

static bool seat_cap_xy (const GameState& state, u16 seat, u16* ox, u16* oy) {
    if (ox == nullptr || oy == nullptr || seat >= state.m_player_n) {
        return false;
    }
    const u16 cn = state.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = state.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        *ox = c->get_x();
        *oy = c->get_y();
        return true;
    }
    return false;
}

static bool pick_near_non_lucky (const GameState& state, u16 seat, u16* out_enemy) {
    if (out_enemy == nullptr || state.m_player_states == nullptr) {
        return false;
    }
    u16 sx = 0u;
    u16 sy = 0u;
    if (!seat_cap_xy(state, seat, &sx, &sy)) {
        return false;
    }
    u32 best_d = 0xFFFFFFFFu;
    u16 best = U16_KEY_NULL;
    for (u16 e = 0; e < state.m_player_n; ++e) {
        if (e == seat || state.m_player_states[e].m_lucky != 0u) {
            continue;
        }
        if (state.m_player_states[e].m_is_active == 0u) {
            continue;
        }
        u16 ex = 0u;
        u16 ey = 0u;
        if (!seat_cap_xy(state, e, &ex, &ey)) {
            continue;
        }
        const u32 adx = sx > ex ? static_cast<u32>(sx - ex) : static_cast<u32>(ex - sx);
        const u32 ady = sy > ey ? static_cast<u32>(sy - ey) : static_cast<u32>(ey - sy);
        const u32 d = adx + ady;
        if (d < best_d) {
            best_d = d;
            best = e;
        }
    }
    if (best == U16_KEY_NULL) {
        return false;
    }
    *out_enemy = best;
    return true;
}

static void check_start_wars (GameState& state) {
    if (state.m_player_states == nullptr || state.m_player_n == 0u) {
        return;
    }
    const u32 turn = state.m_current_turn;
    if (turn == 0u) {
        return;
    }
    const u16 seat = LuckySeatTurn::at(state, turn);
    if (seat == U16_KEY_NULL) {
        return;
    }
    PlayerState& ps = state.m_player_states[seat];
    if (ps.m_at_war != 0u || WarTurnHandler::is_engaged(seat)) {
        LOG_WAR_DECLARE_FAIL::LOG(SC_U32(seat), SC_U32(U16_KEY_NULL), SC_U32(turn), 0u); 
        return;
    }
    u16 enemy = U16_KEY_NULL;
    if (!WarTurnHandler::pick_enemy(state, seat, &enemy)) {
        if (!pick_near_non_lucky(state, seat, &enemy)) {
            LOG_WAR_DECLARE_FAIL::LOG(SC_U32(seat), SC_U32(U16_KEY_NULL), SC_U32(turn), 1u);
            return;
        }
    }
    MockMusterSiege mock;
    if (!mock.collect(state, seat)) {
        LOG_WAR_DECLARE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(turn), 2u);
        return;
    }
    if (muster_city_army_n(state, seat) < WAR_DECLARE_MIN_ARMY) {
        LOG_WAR_DECLARE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(turn), 5u);
        return;
    }
    if (mock.barrage_n(state) <= WAR_DECLARE_MIN_BARRAGE) {
        u16 taken = 0u;
        u16 foe_n = 0u;
        u16 war_turns = 0u;
        if (!mock.campaign(state, enemy, &taken, &foe_n, &war_turns) || taken == 0u) {
            LOG_WAR_DECLARE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(turn), 3u);
            return;
        }
    }
    if (!WarTurnHandler::engage(state, seat, enemy)) {
        LOG_WAR_DECLARE_FAIL::LOG(SC_U32(seat), SC_U32(enemy), SC_U32(turn), 4u);
        return;
    }
    ps.m_at_war = 1u;
}

static void run_unit_turns (GameState& state) {
    PTO_START(PtoId::PTO_UNIT_LOOP);
    GAME_EXPECT(state.m_statics != nullptr, "GameLoop run_unit_turns got nullptr statics");
    MvtPtsBoostMng::refresh(state);

    const u32 scan_n = static_cast<u32>(state.m_units.get_head_unit_add_idx());
    for (u32 idx = 0; idx < scan_n; ++idx) {
        const u16 unit_idx = static_cast<u16>(idx);
        UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
        
        // This check is needed because the unit vector can have gaps in the index due to recycling
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            continue;
        }
        charge_unit_upkeep(state, u);
        const u16 ut = state.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u->m_unit_typ_idx)).type;
        if (ut == state.m_land_settler_type_idx) {
            refill_mp(state, unit_idx);
            SettlerTurnHandler::handle(state, unit_idx);
        } else if (ut == state.m_land_worker_type_idx) {
            WorkerBuildProgress::refill_mp(state, unit_idx);
            WorkerTurnHandlerMk2::handle(state, unit_idx);
        } else if (ut == state.m_land_defense_type_idx) {
            refill_mp(state, unit_idx);
            DefensiveUnitTurnHandler::handle(state, unit_idx);
        } else {
            refill_mp(state, unit_idx);
        }
        UnitTurnHandler::handle(state, unit_idx);
    }
    settle_unit_upkeep(state);
    EVAL_ARMY_UNIT_SUPPORT::EVAL(state);
    EVAL_NAVY_UNIT_SUPPORT::EVAL(state);
    PTO_STOP(PtoId::PTO_UNIT_LOOP);
}

//================================================================================================================================
//=> - GameLoop -
//================================================================================================================================

GameLoop::GameLoop () :
    m_state(nullptr) {
}

GameLoop::~GameLoop () {
    end();
}

bool GameLoop::begin (GameState* state, cstr trace_path) {
    end();
    GAME_EXPECT(state != nullptr, "GameLoop begin got nullptr state");
    GAME_EXPECT(trace_path != nullptr, "GameLoop begin got nullptr trace path");
    GAME_EXPECT(state->m_turn_limit != 0, "GameLoop begin turn limit");
    if (state == nullptr || trace_path == nullptr || state->m_turn_limit == 0) {
        return false;
    }
    const u16 w = state->m_map.width();
    const u16 h = state->m_map.height();
    GAME_EXPECT(w != 0 && h != 0, "GameLoop begin map size");
    if (w == 0 || h == 0) {
        return false;
    }
    TRACE_SETUP((trace_path));
    { 
        char prof_dir[512];
        prof_dir[0] = '.';
        prof_dir[1] = 0;
        const char* slash = std::strrchr(trace_path, '/');
        if (slash != nullptr && slash > trace_path) {
            const u32 n = static_cast<u32>(slash - trace_path);
            if (n + 1u < sizeof(prof_dir)) {
                std::memcpy(prof_dir, trace_path, n);
                prof_dir[n] = 0;
            }
        }
        ProfDbgSetup::setup(prof_dir);
    }
    if (WhiteboardMng::width() != w || WhiteboardMng::height() != h) {
        if (WhiteboardMng::chkout() != 0u) {
            return false;
        }
        WhiteboardMng::terminate();
        WhiteboardMng::init(w, h);
    }
    if (state->m_statics == nullptr) {
        return false;
    }
    if (!TileAttrTables::ready() && !TileAttrTables::setup(*state->m_statics)) {
        return false;
    }
    if (!UnitMovementMng::setup_mvt_costs(*state->m_statics)) {
        return false;
    }
    if (!MvtPtsBoostMng::setup(state->m_player_n)) {
        return false;
    }
    MvtPtsBoostMng::refresh(*state);
    if (!CombatMng::setup(*state->m_statics)) {
        return false;
    }
    if (!UnitRosterMng::setup(*state->m_statics)) {
        CombatMng::clear();
        return false;
    }
    if (!UnitUtilityHelper::setup(*state->m_statics)) {
        UnitRosterMng::clear();
        CombatMng::clear();
        return false;
    }
    if (!SettlerTurnHandler::begin(*state)) {
        UnitUtilityHelper::clear();
        UnitRosterMng::clear();
        CombatMng::clear();
        WhiteboardMng::terminate();
        return false;
    }
    if (!WarTurnHandler::begin(*state)) {
        SettlerTurnHandler::clear();
        UnitUtilityHelper::clear();
        UnitRosterMng::clear();
        CombatMng::clear();
        WhiteboardMng::terminate();
        return false;
    }
    if (!CityMusterGrad::begin(*state)) {
        WarTurnHandler::clear();
        SettlerTurnHandler::clear();
        UnitUtilityHelper::clear();
        UnitRosterMng::clear();
        CombatMng::clear();
        WhiteboardMng::terminate();
        return false;
    }
    arm_settling(*state);
    ResearchTurnHandler::begin(*state);
    claim_city_borders(*state);
#if GAME_LOOP_USE_EVENT_SCHED
    if (!EventScheduler::begin(state)
        || !SettlerEvents::reg()
        || !WorkerEvents::reg()
        || !WarEvents::reg()) {
        EventScheduler::end();
        CityMusterGrad::clear();
        WarTurnHandler::clear();
        SettlerTurnHandler::clear();
        UnitUtilityHelper::clear();
        UnitRosterMng::clear();
        CombatMng::clear();
        WhiteboardMng::terminate();
        return false;
    }
#endif
    {
        char der_path[512];
        der_path[0] = '.';
        der_path[1] = '/';
        der_path[2] = 0;
        const char* slash = std::strrchr(trace_path, '/');
        if (slash != nullptr && slash > trace_path) {
            const u32 n = static_cast<u32>(slash - trace_path);
            if (n + 1u + 19u < sizeof(der_path)) {
                std::memcpy(der_path, trace_path, n);
                der_path[n] = '/';
                std::memcpy(der_path + n + 1u, "derived_statics.bin", 20u);
            }
        } else {
            std::memcpy(der_path, "derived_statics.bin", 20u);
        }
        const Whiteboard_2B* wb = WarTurnHandler::sec_wb();
        const u16 sec_n = WarTurnHandler::sec_n();
        if (wb != nullptr && wb->ok() && sec_n != 0u && wb->get_iter_ptr() != nullptr) {
            (void)DerivedStaticsIO::write(der_path, wb->get_iter_ptr(), wb->w(), wb->h(), sec_n);
        }
    }
    m_state = state;
    return true;
}

void GameLoop::end () {
    if (m_state == nullptr) {
        return;
    }
#if GAME_LOOP_USE_EVENT_SCHED
    WarEvents::end();
    EventScheduler::end();
#endif
    CityMusterGrad::clear();
    WarTurnHandler::clear();
    SettlerTurnHandler::clear();
    UnitUtilityHelper::clear();
    UnitRosterMng::clear();
    CombatMng::clear();
    MvtPtsBoostMng::clear();
    if (WhiteboardMng::chkout() == 0u) {
        WhiteboardMng::terminate();
    }
    m_state = nullptr;
}

bool GameLoop::step () {
    PROF_GAME_LOOP_ENTER(__func__);
    GAME_EXPECT(m_state != nullptr, "GameLoop step got nullptr state");
    GAME_EXPECT(m_state->m_current_turn < m_state->m_turn_limit, "GameLoop step turn limit");
    m_state->m_current_turn = m_state->m_current_turn + 1u;
    LOG_NEW_TURN::LOG(static_cast<u16>(m_state->m_current_turn));
    { PROF_GAME_LOOP_ENTER("run_city_turns"); run_city_turns(*m_state); }
#if GAME_LOOP_USE_EVENT_SCHED
    { PROF_GAME_LOOP_ENTER("run_research_pulse"); run_research_pulse(*m_state); }
    MvtPtsBoostMng::refresh(*m_state);
    { PROF_GAME_LOOP_ENTER("SettlerEvents::kick"); SettlerEvents::kick(*m_state); }
    { PROF_GAME_LOOP_ENTER("WorkerEvents::kick"); WorkerEvents::kick(*m_state); }
    { PROF_GAME_LOOP_ENTER("WarEvents::kick"); WarEvents::kick(*m_state); }
    { PROF_GAME_LOOP_ENTER("EventScheduler::tick"); EventScheduler::tick(); }
#else
    { PROF_GAME_LOOP_ENTER("check_start_wars"); check_start_wars(*m_state); }
    { PROF_GAME_LOOP_ENTER("ResourceTurnHandler"); ResourceTurnHandler::handle(*m_state); }
    { PROF_GAME_LOOP_ENTER("run_unit_turns"); run_unit_turns(*m_state); }
    { PROF_GAME_LOOP_ENTER("CityMusterGrad"); CityMusterGrad::handle(*m_state); }
    { PROF_GAME_LOOP_ENTER("EmpireMuster"); EmpireMuster::handle(*m_state); }
    { PROF_GAME_LOOP_ENTER("ArmyGeneralTurnHandler"); ArmyGeneralTurnHandler::handle(*m_state); }
    { PROF_GAME_LOOP_ENTER("WarTurnHandler"); WarTurnHandler::handle(*m_state); }
    {
        const u32 tn = WhiteboardMng::tile_n();
        const u32 alloc_kb = (tn == 0u)
            ? 0u
            : static_cast<u32>((static_cast<u64>(WhiteboardMng::slab_n()) * static_cast<u64>(tn) * 8ull) / 1024ull);
        const u32 chkout_kb = (tn == 0u)
            ? 0u
            : static_cast<u32>((static_cast<u64>(WhiteboardMng::slot_use()) * static_cast<u64>(tn)) / 1024ull);
        LOG_WB_MNG::LOG(m_state->m_current_turn, alloc_kb, chkout_kb);
        for (u16 i = 0u; i < SectorPathGradients::k_pool_n; ++i) {
            const SectorPathGradients* spg = WarTurnHandler::path_grads(i);
            if (spg == nullptr) {
                continue;
            }
            LOG_SECTOR_PATH_GRADS::LOG(
                m_state->m_current_turn,
                SC_U32(i),
                SC_U32(spg->chunk_n()),
                SC_U32(spg->wb_n()));
        }
        EVAL_WB_CHECKOUT::EVAL(m_state->m_current_turn);
    }
#endif
    return true;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
