//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "city_role_assigner.h"

#include "assert_log.h"
#include "city.h"
#include "city_role_trait_orderings.h"
#include "civ_static_data.h"
#include "civ_static_key.h"
#include "civ_trait_enum.h"
#include "game_state.h"
#include "log_dbg.h"
#include "runtime_statics.h"
#include "small_wonder_planner.h"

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

static bool role_taken (const PlayerState& ps, u16 role) {
    for (u16 i = 0; i < ps.m_city_role_n; ++i) {
        if (ps.m_city_roles[i].m_role == role) {
            return true;
        }
    }
    return false;
}

static bool city_taken (const PlayerState& ps, u16 city) {
    for (u16 i = 0; i < ps.m_city_role_n; ++i) {
        if (ps.m_city_roles[i].m_city == city) {
            return true;
        }
    }
    return false;
}

//================================================================================================================================
//=> - CityRoleAssigner -
//================================================================================================================================

void CityRoleAssigner::handle (GameState& state, u16 seat) {
    GAME_EXPECT(state.m_statics != nullptr, "CityRoleAssigner statics");
    GAME_EXPECT(state.m_player_states != nullptr, "CityRoleAssigner seats");
    GAME_EXPECT(seat < state.m_player_n, "CityRoleAssigner seat");
    if (!CityRoleTraitOrderings::ready()) {
        return;
    }
    PlayerState& ps = state.m_player_states[seat];
    if (ps.m_city_roles == nullptr || ps.m_city_role_cap == 0) {
        return;
    }
    const u16 role_n = CityRoleTraitOrderings::role_n();
    if (role_n == 0 || role_n > ps.m_city_role_cap) {
        return;
    }

    const u16 trait_idx = static_cast<u16>(seat_trait(state, seat));
    const bool lucky = ps.m_lucky != 0u;
    const u16 city_n = state.m_cities.get_city_count();
    u16 added = 0;
    for (u16 s = 0; s < role_n && ps.m_city_role_n < role_n; ++s) {
        const u16 role = CityRoleTraitOrderings::at(trait_idx, s, lucky);
        if (role == U16_KEY_NULL || role_taken(ps, role)) {
            continue;
        }
        u16 pick = U16_KEY_NULL;
        for (u16 c = 0; c < city_n; ++c) {
            City* city = state.m_cities.get_city(c);
            if (city == nullptr || city->get_owner() != seat) {
                continue;
            }
            if (city_taken(ps, c)) {
                continue;
            }
            pick = c;
            break;
        }
        if (pick == U16_KEY_NULL) {
            break;
        }
        ps.m_city_roles[ps.m_city_role_n].m_role = role;
        ps.m_city_roles[ps.m_city_role_n].m_city = pick;
        ps.m_city_role_n = static_cast<u16>(ps.m_city_role_n + 1u);
        ++added;
        LOG_CITY_ROLE_ASSIGN::LOG(seat, role, pick);
    }
    if (added != 0) {
        SmallWonderPlanner::retry_pending(state, seat);
    }
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
