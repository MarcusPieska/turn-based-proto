//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "group_mp_refill.h"

#include "event_scheduler.h"
#include "game_state.h"
#include "general_move_boost.h"
#include "log_dbg.h"
#include "mvt_pts_boost_mng.h"
#include "runtime_statics.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

u64 GroupMpRefill::pack_xy (u16 x, u16 y) {
    return static_cast<u64>(x) | (static_cast<u64>(y) << 16);
}

void GroupMpRefill::unpack_xy (u64 m, u16* x, u16* y) {
    if (x != nullptr) {
        *x = static_cast<u16>(m & 0xffffull);
    }
    if (y != nullptr) {
        *y = static_cast<u16>((m >> 16) & 0xffffull);
    }
}

bool GroupMpRefill::under (GameState& st, u16 head) {
    if (st.m_statics == nullptr) {
        return false;
    }
    const u16 typ_n = st.m_statics->unit().get_item_count();
    UnitAddKey cur = UnitAddKey::from_raw(head);
    while (cur.is_valid()) {
        UnitAddStruct* u = st.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        if (u->m_unit_typ_idx < typ_n) {
            const i32 b = MvtPtsBoostMng::budget(st, *u);
            if (static_cast<i32>(u->m_mvt_points) < b) {
                return true;
            }
        }
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    return false;
}

void GroupMpRefill::fill_hd (GameState& st, u16 head) {
    if (st.m_statics == nullptr) {
        return;
    }
    const u16 typ_n = st.m_statics->unit().get_item_count();
    u16 seat = U16_KEY_NULL;
    const UnitAddStruct* hu = st.m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (hu != nullptr) {
        seat = static_cast<u16>(hu->m_player_idx);
    }
    UnitAddKey cur = UnitAddKey::from_raw(head);
    while (cur.is_valid()) {
        UnitAddStruct* u = st.m_units.get_unit_add(cur);
        if (u == nullptr) {
            break;
        }
        if (u->m_unit_typ_idx < typ_n) {
            const int before = static_cast<int>(u->m_mvt_points);
            const int budget = static_cast<int>(MvtPtsBoostMng::budget(st, *u));
            MvtPtsBoostMng::fill(st, u);
            LOG_WAR_MUSTER_REFILL_MP::LOG(
                SC_U32(seat), SC_U32(cur.value()), before, budget,
                static_cast<int>(u->m_mvt_points), SC_U32(st.m_current_turn));
        }
        if (u->m_next_unit_in_group == U16_KEY_NULL) {
            break;
        }
        cur = UnitAddKey::from_raw(u->m_next_unit_in_group);
    }
    GeneralMoveBoost::on_grp_refilled(st, UnitAddKey::from_raw(head));
}

//================================================================================================================================
//=> - GroupMpRefill -
//================================================================================================================================

void GroupMpRefill::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const u16 head = ev.m_mp_refill.m_head;
    if (head == U16_KEY_NULL) {
        return;
    }
    UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return;
    }
    u16 mx = 0u;
    u16 my = 0u;
    unpack_xy(ev.m_mp_refill.m_xy, &mx, &my);
    if (u->m_x != mx || u->m_y != my) {
        return;
    }
    if (!under(*st, head)) {
        return;
    }
    fill_hd(*st, head);
    u = st->m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (u == nullptr || u->m_x == U16_KEY_NULL || u->m_x != mx || u->m_y != my) {
        return;
    }
    if (under(*st, head)) {
        arm(head, 1u);
    }
}

bool GroupMpRefill::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void GroupMpRefill::arm (u16 head, u16 delay) {
    if (!EventScheduler::ready() || head == U16_KEY_NULL) {
        return;
    }
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        return;
    }
    Event ev{};
    ev.m_mp_refill.m_head = head;
    ev.m_mp_refill.m_xy = pack_xy(u->m_x, u->m_y);
    EventScheduler::schedule(delay, FN, ev);
}

void GroupMpRefill::ahead (u16 head, u16 delay, u16 walk_fn, const Event& walk) {
    arm(head, delay);
    EventScheduler::schedule(delay, walk_fn, walk);
}

void GroupMpRefill::arm_tile (GameState& st, u16 seat, u16 x, u16 y, u16 delay) {
    u16 hd = st.m_map.get_unit_hd(x, y);
    while (hd != U16_KEY_NULL) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(hd));
        if (u == nullptr) {
            break;
        }
        const u16 nxt = static_cast<u16>(u->m_next_unit_on_tile);
        if (u->m_player_idx == seat && u->m_x != U16_KEY_NULL) {
            arm(hd, delay);
        }
        hd = nxt;
    }
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
