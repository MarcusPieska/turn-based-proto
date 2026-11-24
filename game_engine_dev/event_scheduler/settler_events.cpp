//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "settler_events.h"

#include "event_scheduler.h"
#include "game_state.h"
#include "mvt_pts_boost_mng.h"
#include "runtime_statics.h"
#include "settler_turn_handler.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_static_key.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static void refill_mp (GameState& state, u16 unit_idx) {
    UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
    if (u == nullptr) {
        return;
    }
    MvtPtsBoostMng::fill(state, u);
}

static bool unit_is_settler (GameState& state, const UnitAddStruct* u) {
    if (u == nullptr || state.m_statics == nullptr) {
        return false;
    }
    const u16 ut = state.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u->m_unit_typ_idx)).type;
    return ut == state.m_land_settler_type_idx;
}

static void on_step (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const u16 unit_idx = ev.m_settler.m_unit;
    UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
    if (u == nullptr || u->m_x == U16_KEY_NULL || !unit_is_settler(*st, u)) {
        return;
    }
    refill_mp(*st, unit_idx);
    SettlerTurnHandler::handle(*st, unit_idx);
}

static void on_select (const Event& ev) {
    on_step(ev);
}

static void on_settle (const Event& ev) {
    on_step(ev);
}

//================================================================================================================================
//=> - SettlerEvents -
//================================================================================================================================

bool SettlerEvents::reg () {
    if (!EventScheduler::reg_fn(FN_SELECT, on_select)
        || !EventScheduler::reg_fn(FN_STEP, on_step)
        || !EventScheduler::reg_fn(FN_SETTLE, on_settle)) {
        return false;
    }
    return true;
}

void SettlerEvents::kick (GameState& state) {
    if (!EventScheduler::ready() || state.m_statics == nullptr) {
        return;
    }
    const u32 scan_n = static_cast<u32>(state.m_units.get_head_unit_add_idx());
    for (u32 idx = 0; idx < scan_n; ++idx) {
        const u16 unit_idx = static_cast<u16>(idx);
        UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
        if (u == nullptr || u->m_x == U16_KEY_NULL || !unit_is_settler(state, u)) {
            continue;
        }
        Event ev{};
        ev.m_settler.m_unit = unit_idx;
        EventScheduler::schedule(0, FN_STEP, ev);
    }
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
