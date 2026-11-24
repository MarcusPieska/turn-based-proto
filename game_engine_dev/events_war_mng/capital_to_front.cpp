//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "capital_to_front.h"

#include "city.h"
#include "event_scheduler.h"
#include "front_pipe_ev.h"
#include "game_state.h"
#include "group_mp_refill.h"
#include "circum_path_stall.h"
#include "resolve_path_stall.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_movement_mng.h"

//================================================================================================================================
//=> - Dest pick -
//================================================================================================================================

bool DepartFront::pick_dest (GameState& st, u16 seat, u16* dx, u16* dy) {
    if (dx == nullptr || dy == nullptr || st.m_player_states == nullptr || seat >= st.m_player_n) {
        return false;
    }
    const u16 army = FrontPipeEv::army(seat);
    if (army != U16_KEY_NULL) {
        const UnitAddStruct* au = st.m_units.get_unit_add(UnitAddKey::from_raw(army));
        if (au != nullptr && au->m_x != U16_KEY_NULL && au->m_player_idx == seat) {
            *dx = au->m_x;
            *dy = au->m_y;
            return true;
        }
    }
    const u16 mi = st.m_player_states[seat].m_muster_city;
    if (mi == U16_KEY_NULL) {
        return false;
    }
    const City* cap = st.m_cities.get_city(mi);
    if (cap == nullptr) {
        return false;
    }
    const u16 cx = cap->get_x();
    const u16 cy = cap->get_y();
    u32 best_d = 0u;
    u16 bx = U16_KEY_NULL;
    u16 by = U16_KEY_NULL;
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        if (i == mi) {
            continue;
        }
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        const u32 dx2 = static_cast<u32>(c->get_x() > cx ? c->get_x() - cx : cx - c->get_x());
        const u32 dy2 = static_cast<u32>(c->get_y() > cy ? c->get_y() - cy : cy - c->get_y());
        const u32 d = dx2 * dx2 + dy2 * dy2;
        if (d > best_d) {
            best_d = d;
            bx = c->get_x();
            by = c->get_y();
        }
    }
    if (bx != U16_KEY_NULL) {
        *dx = bx;
        *dy = by;
        return true;
    }
    static const i16 k_off[][2] = {
        {8, 0}, {-8, 0}, {0, 8}, {0, -8},
        {6, 6}, {-6, 6}, {6, -6}, {-6, -6},
        {12, 0}, {-12, 0}, {0, 12}, {0, -12},
        {10, 5}, {-10, 5}, {10, -5}, {-10, -5}
    };
    const i32 w = static_cast<i32>(st.m_map.width());
    const i32 h = static_cast<i32>(st.m_map.height());
    for (u16 i = 0; i < static_cast<u16>(sizeof(k_off) / sizeof(k_off[0])); ++i) {
        const i32 x = static_cast<i32>(cx) + static_cast<i32>(k_off[i][0]);
        const i32 y = static_cast<i32>(cy) + static_cast<i32>(k_off[i][1]);
        if (x < 0 || y < 0 || x >= w || y >= h) {
            continue;
        }
        const u16 tx = static_cast<u16>(x);
        const u16 ty = static_cast<u16>(y);
        if (st.m_map.get_civ_owner(tx, ty) != static_cast<u8>(seat)) {
            continue;
        }
        *dx = tx;
        *dy = ty;
        return true;
    }
    return false;
}

//================================================================================================================================
//=> - DepartFront -
//================================================================================================================================

void DepartFront::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || st->m_player_states == nullptr) {
        return;
    }
    const u16 seat = ev.m_depart_front.m_seat;
    if (seat >= st->m_player_n || st->m_player_states[seat].m_lucky == 0u
        || st->m_player_states[seat].m_is_active == 0u) {
        return;
    }
    if (!FrontPipeEv::ok(seat)) {
        Event nev{};
        nev.m_depart_front.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    if (FrontPipeEv::busy(seat)) {
        Event nev{};
        nev.m_depart_front.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    u16 dx = 0u;
    u16 dy = 0u;
    if (!pick_dest(*st, seat, &dx, &dy) || !FrontPipeEv::try_depart(*st, seat, dx, dy)) {
        Event nev{};
        nev.m_depart_front.m_seat = seat;
        EventScheduler::schedule(1, FN, nev);
        return;
    }
    const u16 mi = st->m_player_states[seat].m_muster_city;
    if (mi != U16_KEY_NULL) {
        const City* cap = st->m_cities.get_city(mi);
        if (cap != nullptr) {
            GroupMpRefill::arm_tile(*st, seat, cap->get_x(), cap->get_y(), 1u);
        }
    }
    PathToFront::kick(seat);
}

bool DepartFront::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void DepartFront::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_depart_front.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - PathToFront -
//================================================================================================================================

void PathToFront::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const u16 seat = ev.m_path_front.m_seat;
    if (!FrontPipeEv::ok(seat) || !FrontPipeEv::busy(seat)) {
        DepartFront::kick(seat);
        return;
    }
    if (FrontPipeEv::hd_at_dest(*st, seat)) {
        MergeFront::kick(seat);
        return;
    }
    const UnitAddKey key = FrontPipeEv::hd(seat);
    UnitAddStruct* u0 = st->m_units.get_unit_add(key);
    const u16 x0 = (u0 != nullptr) ? u0->m_x : U16_KEY_NULL;
    const u16 y0 = (u0 != nullptr) ? u0->m_y : U16_KEY_NULL;
    (void)FrontPipeEv::step_walk(*st, seat);
    if (!FrontPipeEv::busy(seat)) {
        DepartFront::kick(seat);
        return;
    }
    if (FrontPipeEv::hd_at_dest(*st, seat)) {
        MergeFront::kick(seat);
        return;
    }
    u64 stall = ev.m_path_front.m_stall;
    UnitAddStruct* u1 = st->m_units.get_unit_add(FrontPipeEv::hd(seat));
    if (u1 != nullptr && u1->m_x == x0 && u1->m_y == y0) {
        stall = stall + 1ull;
        const u8 csr = FrontPipeEv::last_csr(seat);
        if (csr == static_cast<u8>(CanStepFail::Domain) || (stall % 8ull) == 0ull) {
            (void)FrontPipeEv::repath_here(*st, seat);
        }
        if (stall >= 40ull) {
            FrontPipeEv::drop(seat);
            DepartFront::kick(seat);
            return;
        }
        if (csr == static_cast<u8>(CanStepFail::Entry)
            || csr == static_cast<u8>(CanStepFail::Domain)) {
            const u16 hd = FrontPipeEv::hd(seat).value();
            const u16 ox = FrontPipeEv::last_nx(seat);
            const u16 oy = FrontPipeEv::last_ny(seat);
            Event walk{};
            walk.m_path_front.m_seat = seat;
            walk.m_path_front.m_stall = stall;
            if (csr == static_cast<u8>(CanStepFail::Entry)) {
                (void)ResolvePathStall::try_clear(hd, ox, oy);
                if (UnitMovementMng::can_step(*st, FrontPipeEv::hd(seat), ox, oy, nullptr)) {
                    (void)UnitMovementMng::apply_step(*st, FrontPipeEv::hd(seat), ox, oy);
                    GroupMpRefill::ahead(hd, 1u, FN, walk);
                    return;
                }
            }
            u16 dnx = U16_KEY_NULL;
            u16 dny = U16_KEY_NULL;
            CircumPeek plan{};
            if (FrontPipeEv::peek_at(*st, seat, ox, oy, &dnx, &dny)
                && CircumPathStall::peek(hd, ox, oy, dnx, dny, &plan)) {
                CircumPathStall::kick(hd, ox, oy, plan, FN, walk);
                return;
            }
        }
    } else {
        stall = 0ull;
    }
    Event walk{};
    walk.m_path_front.m_seat = seat;
    walk.m_path_front.m_stall = stall;
    GroupMpRefill::ahead(FrontPipeEv::hd(seat).value(), 1u, FN, walk);
}

bool PathToFront::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void PathToFront::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event walk{};
    walk.m_path_front.m_seat = seat;
    GroupMpRefill::ahead(FrontPipeEv::hd(seat).value(), 0u, FN, walk);
}

//================================================================================================================================
//=> - MergeFront -
//================================================================================================================================

void MergeFront::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr) {
        return;
    }
    const u16 seat = ev.m_merge_front.m_seat;
    if (!FrontPipeEv::ok(seat) || !FrontPipeEv::busy(seat)) {
        DepartFront::kick(seat);
        return;
    }
    const FrontPipeEv::ArrRes res = FrontPipeEv::try_arr(*st, seat);
    if (res == FrontPipeEv::ArrRes::Repath) {
        PathToFront::kick(seat);
        return;
    }
    DepartFront::kick(seat);
}

bool MergeFront::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void MergeFront::kick (u16 seat) {
    if (!EventScheduler::ready()) {
        return;
    }
    Event nev{};
    nev.m_merge_front.m_seat = seat;
    EventScheduler::schedule(0, FN, nev);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
