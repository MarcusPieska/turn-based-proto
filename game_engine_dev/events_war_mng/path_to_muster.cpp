//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "path_to_muster.h"

#include "city.h"
#include "event_scheduler.h"
#include "game_state.h"
#include "group_mp_refill.h"
#include "muster_grad_ev.h"
#include "runtime_statics.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_static_key.h"
#include "unit_utility_helper.h"

//================================================================================================================================
//=> - Spawn hook (set from city.cpp) -
//================================================================================================================================

extern void (*g_army_spawn_hook)(u16);

//================================================================================================================================
//=> - PathToMuster -
//================================================================================================================================

bool PathToMuster::feed_ok (GameState& st, const UnitAddStruct& u) {
    if (st.m_statics == nullptr) {
        return false;
    }
    if (u.m_is_city_defense != 0u || u.m_in_campaign != 0u || u.m_in_army != 0u || u.m_being_extended != 0u) {
        return false;
    }
    if (u.m_x == U16_KEY_NULL || u.m_y == U16_KEY_NULL) {
        return false;
    }
    const u16 typ_n = st.m_statics->unit().get_item_count();
    if (u.m_unit_typ_idx >= typ_n) {
        return false;
    }
    const u16 ut = st.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u.m_unit_typ_idx)).type;
    return UnitUtilityHelper::is_type_for_land_army(ut);
}

void PathToMuster::inj (GameState& st, u16 unit_idx) {
    (void)st;
    (void)unit_idx;
}

void PathToMuster::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const u16 unit_idx = ev.m_path_muster.m_unit;
    const UnitAddKey key = UnitAddKey::from_raw(unit_idx);
    UnitAddStruct* u = st->m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL || !feed_ok(*st, *u)) {
        return;
    }
    if (MusterGradEv::at_muster(key)) {
        inj(*st, unit_idx);
        return;
    }
    (void)MusterGradEv::step_feed(key);
    u = st->m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL || !feed_ok(*st, *u)) {
        return;
    }
    if (MusterGradEv::at_muster(key)) {
        inj(*st, unit_idx);
        return;
    }
    Event walk{};
    walk.m_path_muster.m_unit = unit_idx;
    GroupMpRefill::ahead(unit_idx, 1u, FN, walk);
}

bool PathToMuster::reg () {
    if (!EventScheduler::reg_fn(FN, on_event)) {
        return false;
    }
    g_army_spawn_hook = spawn;
    return true;
}

void PathToMuster::spawn (u16 unit_idx) {
    if (!EventScheduler::ready()) {
        return;
    }
    GameState* st = EventScheduler::state();
    if (st == nullptr || st->m_player_states == nullptr) {
        return;
    }
    const UnitAddKey key = UnitAddKey::from_raw(unit_idx);
    const UnitAddStruct* u = st->m_units.get_unit_add(key);
    if (u == nullptr || !feed_ok(*st, *u)) {
        return;
    }
    if (u->m_player_idx >= st->m_player_n || st->m_player_states[u->m_player_idx].m_lucky == 0u) {
        return;
    }
    if (MusterGradEv::at_muster(key)) {
        inj(*st, unit_idx);
        return;
    }
    Event walk{};
    walk.m_path_muster.m_unit = unit_idx;
    GroupMpRefill::ahead(unit_idx, 0u, FN, walk);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
