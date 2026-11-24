//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "worker_events.h"

#include "event_scheduler.h"
#include "game_state.h"
#include "runtime_statics.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_static_key.h"
#include "worker_build_progress.h"
#include "worker_turn_handler_mk2.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static bool unit_is_worker (GameState& state, const UnitAddStruct* u) {
    if (u == nullptr || state.m_statics == nullptr) {
        return false;
    }
    const u16 ut = state.m_statics->unit().get_item(UnitStaticDataKey::from_raw(u->m_unit_typ_idx)).type;
    return ut == state.m_land_worker_type_idx;
}

static void on_act (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const u16 unit_idx = ev.m_worker.m_unit;
    UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
    if (u == nullptr || u->m_x == U16_KEY_NULL || !unit_is_worker(*st, u)) {
        return;
    }
    WorkerBuildProgress::refill_mp(*st, unit_idx);
    WorkerTurnHandlerMk2::handle(*st, unit_idx);
}

//================================================================================================================================
//=> - WorkerEvents -
//================================================================================================================================

bool WorkerEvents::reg () {
    return EventScheduler::reg_fn(FN_ACT, on_act);
}

void WorkerEvents::kick (GameState& state) {
    if (!EventScheduler::ready() || state.m_statics == nullptr) {
        return;
    }
    const u32 scan_n = static_cast<u32>(state.m_units.get_head_unit_add_idx());
    for (u32 idx = 0; idx < scan_n; ++idx) {
        const u16 unit_idx = static_cast<u16>(idx);
        UnitAddStruct* u = state.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
        if (u == nullptr || u->m_x == U16_KEY_NULL || !unit_is_worker(state, u)) {
            continue;
        }
        Event ev{};
        ev.m_worker.m_unit = unit_idx;
        EventScheduler::schedule(0, FN_ACT, ev);
    }
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
