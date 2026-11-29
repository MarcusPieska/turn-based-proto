//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "small_wonder_planner.h"

#include "assert_log.h"
#include "city.h"
#include "city_role_small_wonder_map.h"
#include "city_role_trait_orderings.h"
#include "civ_static_data.h"
#include "civ_static_key.h"
#include "civ_trait_enum.h"
#include "game_state.h"
#include "item_reqs.h"
#include "log_dbg.h"
#include "runtime_statics.h"
#include "small_wonder_static_data.h"
#include "small_wonder_static_key.h"

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static CivTrait seat_trait (const GameState& state, u16 seat) {
    const PlayerState& ps = state.m_player_states[seat];
    if (state.m_statics == nullptr || ps.m_civ_index >= state.m_statics->civ().get_item_count()) {
        return CivTrait::Agricultural;
    }
    const CivStaticDataStruct& civ = state.m_statics->civ().get_item(CivStaticDataKey::from_raw(ps.m_civ_index));
    return static_cast<CivTrait>(civ.traits.indices[0]);
}

static bool sw_needs_tech (const SmallWonderStaticDataStruct& sw, u16 tech_idx) {
    for (u8 i = 0; i < MAX_PREREQ_COUNT; ++i) {
        if (sw.reqs.types[i] == ITEM_REQ_TYPE_TECH && sw.reqs.indices[i] == tech_idx) {
            return true;
        }
    }
    return false;
}

static bool sw_techs_met (const SmallWonderStaticDataStruct& sw, const BitArrayCL* techs) {
    if (techs == nullptr) {
        return false;
    }
    for (u8 i = 0; i < MAX_PREREQ_COUNT; ++i) {
        if (sw.reqs.types[i] != ITEM_REQ_TYPE_TECH) {
            continue;
        }
        const u16 t = sw.reqs.indices[i];
        if (static_cast<u32>(t) >= techs->get_count() || techs->get_bit(t) == 0) {
            return false;
        }
    }
    return true;
}

static u16 city_for_role (const PlayerState& ps, u16 role) {
    for (u16 i = 0; i < ps.m_city_role_n; ++i) {
        if (ps.m_city_roles[i].m_role == role) {
            return ps.m_city_roles[i].m_city;
        }
    }
    return U16_KEY_NULL;
}

static u16 best_role_city (GameState& state, u16 seat, u16 sw_idx) {
    if (!CityRoleSmallWonderMap::ready() || !CityRoleTraitOrderings::ready()) {
        return U16_KEY_NULL;
    }
    const PlayerState& ps = state.m_player_states[seat];
    const u16 trait_idx = static_cast<u16>(seat_trait(state, seat));
    const bool lucky = ps.m_lucky != 0u;
    const u16 rn = CityRoleTraitOrderings::role_n();
    for (u16 s = 0; s < rn; ++s) {
        const u16 role = CityRoleTraitOrderings::at(trait_idx, s, lucky);
        if (role == U16_KEY_NULL || !CityRoleSmallWonderMap::has(role, sw_idx)) {
            continue;
        }
        const u16 city = city_for_role(ps, role);
        if (city != U16_KEY_NULL) {
            return city;
        }
    }
    return U16_KEY_NULL;
}

static bool try_assign_one (GameState& state, u16 seat, u16 sw_idx, bool log_pending) {
    PlayerState& ps = state.m_player_states[seat];
    GAME_EXPECT_RET(ps.m_small_wonder_plan != nullptr, false, "SmallWonderPlanner plan");
    GAME_EXPECT_RET(ps.m_small_wonder_city != nullptr, false, "SmallWonderPlanner built");
    if (ps.m_small_wonder_city[sw_idx] != U16_KEY_NULL) {
        return false;
    }
    if (ps.m_small_wonder_plan[sw_idx] != U16_KEY_NULL) {
        return false;
    }
    const u16 city = best_role_city(state, seat, sw_idx);
    if (city == U16_KEY_NULL) {
        ps.m_small_wonder_plan[sw_idx] = U16_KEY_NULL;
        if (log_pending) {
            LOG_SW_PLAN::LOG(seat, sw_idx, U16_KEY_NULL);
        }
        return false;
    }
    ps.m_small_wonder_plan[sw_idx] = city;
    City* c = state.m_cities.get_city(city);
    if (c != nullptr) {
        c->set_needs_small_wonders(true);
    }
    LOG_SW_PLAN::LOG(seat, sw_idx, city);
    return true;
}

//================================================================================================================================
//=> - SmallWonderPlanner -
//================================================================================================================================

void SmallWonderPlanner::on_tech (GameState& state, u16 seat, u16 tech_idx) {
    GAME_EXPECT(state.m_statics != nullptr, "SmallWonderPlanner on_tech statics");
    GAME_EXPECT(state.m_player_states != nullptr, "SmallWonderPlanner on_tech seats");
    GAME_EXPECT(seat < state.m_player_n, "SmallWonderPlanner on_tech seat");
    PlayerState& ps = state.m_player_states[seat];
    if (ps.m_small_wonder_plan == nullptr || ps.m_small_wonder_city == nullptr) {
        return;
    }
    const SmallWonderStaticData& sws = state.m_statics->small_wonder();
    const u16 sn = sws.get_item_count();
    if (sn == 0 || sn != state.m_small_wonder_count) {
        return;
    }
    for (u16 i = 0; i < sn; ++i) {
        const SmallWonderStaticDataStruct& row = sws.get_item(SmallWonderStaticDataKey::from_raw(i));
        if (!sw_needs_tech(row, tech_idx)) {
            continue;
        }
        if (!sw_techs_met(row, ps.m_techs_researched)) {
            continue;
        }
        (void)try_assign_one(state, seat, i, true);
    }
}

void SmallWonderPlanner::retry_pending (GameState& state, u16 seat) {
    GAME_EXPECT(state.m_statics != nullptr, "SmallWonderPlanner retry statics");
    GAME_EXPECT(state.m_player_states != nullptr, "SmallWonderPlanner retry seats");
    GAME_EXPECT(seat < state.m_player_n, "SmallWonderPlanner retry seat");
    PlayerState& ps = state.m_player_states[seat];
    if (ps.m_small_wonder_plan == nullptr || ps.m_small_wonder_city == nullptr) {
        return;
    }
    const SmallWonderStaticData& sws = state.m_statics->small_wonder();
    const u16 sn = sws.get_item_count();
    if (sn == 0 || sn != state.m_small_wonder_count) {
        return;
    }
    for (u16 i = 0; i < sn; ++i) {
        if (ps.m_small_wonder_city[i] != U16_KEY_NULL) {
            continue;
        }
        if (ps.m_small_wonder_plan[i] != U16_KEY_NULL) {
            continue;
        }
        const SmallWonderStaticDataStruct& row = sws.get_item(SmallWonderStaticDataKey::from_raw(i));
        if (!sw_techs_met(row, ps.m_techs_researched)) {
            continue;
        }
        (void)try_assign_one(state, seat, i, false);
    }
}

void SmallWonderPlanner::refresh_city_flag (GameState& state, u16 seat, u16 city_idx) {
    GAME_EXPECT(state.m_player_states != nullptr, "SmallWonderPlanner refresh seats");
    GAME_EXPECT(seat < state.m_player_n, "SmallWonderPlanner refresh seat");
    PlayerState& ps = state.m_player_states[seat];
    City* city = state.m_cities.get_city(city_idx);
    if (city == nullptr || ps.m_small_wonder_plan == nullptr || ps.m_small_wonder_city == nullptr) {
        return;
    }
    bool need = false;
    const u16 sn = state.m_small_wonder_count;
    for (u16 i = 0; i < sn; ++i) {
        if (ps.m_small_wonder_plan[i] == city_idx && ps.m_small_wonder_city[i] == U16_KEY_NULL) {
            need = true;
            break;
        }
    }
    city->set_needs_small_wonders(need);
}

u16 SmallWonderPlanner::first_planned_for_city (const GameState& state, u16 seat, u16 city_idx) {
    if (state.m_player_states == nullptr || seat >= state.m_player_n) {
        return U16_KEY_NULL;
    }
    const PlayerState& ps = state.m_player_states[seat];
    if (ps.m_small_wonder_plan == nullptr || ps.m_small_wonder_city == nullptr) {
        return U16_KEY_NULL;
    }
    const u16 sn = state.m_small_wonder_count;
    for (u16 i = 0; i < sn; ++i) {
        if (ps.m_small_wonder_plan[i] == city_idx && ps.m_small_wonder_city[i] == U16_KEY_NULL) {
            return i;
        }
    }
    return U16_KEY_NULL;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
