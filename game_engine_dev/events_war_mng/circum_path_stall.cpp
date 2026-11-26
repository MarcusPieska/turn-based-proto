//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "circum_path_stall.h"

#include "event_scheduler.h"
#include "game_array_simple.h"
#include "game_map_defs.h"
#include "game_state.h"
#include "log_dbg.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_movement_mng.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static const i8 k_ring_dx[8] = { 1, 1, 0, -1, -1, -1, 0, 1 };
static const i8 k_ring_dy[8] = { 0, 1, 1, 1, 0, -1, -1, -1 };

static bool in_b (const GameState& st, u16 x, u16 y) {
    return x < st.m_map.width() && y < st.m_map.height();
}

static bool is_wtr (u8 t) {
    return t == TERR_OCEAN[0] || t == TERR_SEA[0] || t == TERR_COASTAL[0] || t == TERR_INLAND_SEA[0] || t == TERR_INLAND_LAKE[0];
}

static bool is_mtn (const GameState& st, u16 x, u16 y) {
    return in_b(st, x, y) && st.m_map.get_terrain(x, y) == TERR_MOUNTAINS[0];
}

static bool land_ok (const GameState& st, u16 x, u16 y) {
    if (!in_b(st, x, y)) {
        return false;
    }
    const u8 t = st.m_map.get_terrain(x, y);
    return t != TERR_MOUNTAINS[0] && !is_wtr(t);
}

static bool adj8 (u16 ax, u16 ay, u16 bx, u16 by) {
    const i32 dx = static_cast<i32>(ax) - static_cast<i32>(bx);
    const i32 dy = static_cast<i32>(ay) - static_cast<i32>(by);
    if (dx < -1 || dx > 1 || dy < -1 || dy > 1) {
        return false;
    }
    return dx != 0 || dy != 0;
}

static bool touches_mtn (const GameState& st, u16 x, u16 y) {
    for (u16 k = 0; k < 8u; ++k) {
        const i32 nx = static_cast<i32>(x) + k_ring_dx[k];
        const i32 ny = static_cast<i32>(y) + k_ring_dy[k];
        if (nx < 0 || ny < 0) {
            continue;
        }
        if (is_mtn(st, static_cast<u16>(nx), static_cast<u16>(ny))) {
            return true;
        }
    }
    return false;
}

static bool dir_i (u16 ax, u16 ay, u16 bx, u16 by, u16* out_i) {
    if (out_i == nullptr || !adj8(ax, ay, bx, by)) {
        return false;
    }
    const i32 dx = static_cast<i32>(bx) - static_cast<i32>(ax);
    const i32 dy = static_cast<i32>(by) - static_cast<i32>(ay);
    for (u16 k = 0; k < 8u; ++k) {
        if (k_ring_dx[k] == dx && k_ring_dy[k] == dy) {
            *out_i = k;
            return true;
        }
    }
    return false;
}

static bool i4_ok (i32 v) {
    return v >= -8 && v <= 7;
}

static u8 pack_i4 (i8 x, i8 y) {
    return static_cast<u8>(((static_cast<u8>(x) & 0x0fu) << 4) | (static_cast<u8>(y) & 0x0fu));
}

static void pull_i4 (u8 p, i8* x, i8* y) {
    const i8 hx = static_cast<i8>(static_cast<u8>(p >> 4) << 4) >> 4;
    const i8 hy = static_cast<i8>(static_cast<u8>(p & 0x0fu) << 4) >> 4;
    if (x != nullptr) {
        *x = hx;
    }
    if (y != nullptr) {
        *y = hy;
    }
}

static bool pack_from (u16 ox, u16 oy, u16 x, u16 y, u8* out) {
    if (out == nullptr) {
        return false;
    }
    const i32 dx = static_cast<i32>(x) - static_cast<i32>(ox);
    const i32 dy = static_cast<i32>(y) - static_cast<i32>(oy);
    if (!i4_ok(dx) || !i4_ok(dy)) {
        return false;
    }
    *out = pack_i4(static_cast<i8>(dx), static_cast<i8>(dy));
    return true;
}

static bool from_pack (u16 ox, u16 oy, u8 p, u16* x, u16* y) {
    if (x == nullptr || y == nullptr) {
        return false;
    }
    i8 dx = 0;
    i8 dy = 0;
    pull_i4(p, &dx, &dy);
    const i32 tx = static_cast<i32>(ox) + static_cast<i32>(dx);
    const i32 ty = static_cast<i32>(oy) + static_cast<i32>(dy);
    if (tx < 0 || ty < 0 || tx > 65535 || ty > 65535) {
        return false;
    }
    *x = static_cast<u16>(tx);
    *y = static_cast<u16>(ty);
    return true;
}

static bool is_blk (u16 ox, u16 oy, u8 b0, u8 b1, u8 b2, u16 x, u16 y) {
    u16 bx = 0;
    u16 by = 0;
    if (from_pack(ox, oy, b0, &bx, &by) && bx == x && by == y) {
        return true;
    }
    if (from_pack(ox, oy, b1, &bx, &by) && bx == x && by == y) {
        return true;
    }
    if (from_pack(ox, oy, b2, &bx, &by) && bx == x && by == y) {
        return true;
    }
    return false;
}

static void top_mp (GameState& st, u16 head) {
    UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (u != nullptr) {
        u->m_mvt_points = 30000;
    }
}

static u8 phase_pack (u8 ccw, u8 steps) {
    return static_cast<u8>(((ccw & 1u) << 7) | (steps & 0x7fu));
}

static u8 phase_ccw (u8 phase) {
    return static_cast<u8>((phase >> 7) & 1u);
}

static u8 phase_steps (u8 phase) {
    return static_cast<u8>(phase & 0x7fu);
}

//================================================================================================================================
//=> - CircumPathStall -
//================================================================================================================================

void CircumPathStall::resume (u16 head, u32 follow) {
    GameState* st = EventScheduler::state();
    if (st != nullptr) {
        top_mp(*st, head);
        LOG_CIRCUM_PATH::LOG(
            4u, SC_U32(head), 0u, 0u, 0u, 0u, 0u, 0u, SC_U32(st->m_current_turn));
    }
    if (follow == U32_KEY_NULL || !EventScheduler::ready()) {
        return;
    }
    if (!EventScheduler::arm(follow, 1u)) {
        EventScheduler::drop(follow);
    }
}

bool CircumPathStall::next_step (
    GameState& st,
    u16 head,
    u16 ox,
    u16 oy,
    u16 px,
    u16 py,
    u16 lx,
    u16 ly,
    u8 ccw,
    u8 b0,
    u8 b1,
    u8 b2,
    u16* nx,
    u16* ny) {
    if (nx == nullptr || ny == nullptr) {
        return false;
    }
    const UnitAddKey key = UnitAddKey::from_raw(head);
    u16 o_idx = 0u;
    if (dir_i(ox, oy, px, py, &o_idx)) {
        for (u16 s = 1; s < 8u; ++s) {
            const u16 k = (ccw == 0u) ? static_cast<u16>((o_idx + s) % 8u) : static_cast<u16>((o_idx + 8u - s) % 8u);
            const i32 tx = static_cast<i32>(ox) + k_ring_dx[k];
            const i32 ty = static_cast<i32>(oy) + k_ring_dy[k];
            if (tx < 0 || ty < 0) {
                continue;
            }
            const u16 x = static_cast<u16>(tx);
            const u16 y = static_cast<u16>(ty);
            if (!land_ok(st, x, y) || !adj8(px, py, x, y)) {
                continue;
            }
            if (is_blk(ox, oy, b0, b1, b2, x, y)) {
                continue;
            }
            if (!UnitMovementMng::can_step(st, key, x, y, nullptr)) {
                continue;
            }
            *nx = x;
            *ny = y;
            return true;
        }
    }
    u16 face = 0u;
    if (lx != U16_KEY_NULL && dir_i(lx, ly, px, py, &face)) {
    } else if (!dir_i(px, py, ox, oy, &face) && !dir_i(ox, oy, px, py, &face)) {
        face = 0u;
    }
    for (u16 pass = 0; pass < 2u; ++pass) {
        for (u16 s = 0; s < 8u; ++s) {
            const u16 rel = (ccw == 0u) ? static_cast<u16>((2u + s) % 8u) : static_cast<u16>((6u + 8u - s) % 8u);
            const u16 k = static_cast<u16>((face + rel) % 8u);
            const i32 tx = static_cast<i32>(px) + k_ring_dx[k];
            const i32 ty = static_cast<i32>(py) + k_ring_dy[k];
            if (tx < 0 || ty < 0) {
                continue;
            }
            const u16 x = static_cast<u16>(tx);
            const u16 y = static_cast<u16>(ty);
            if (!land_ok(st, x, y)) {
                continue;
            }
            if (pass == 0u && !touches_mtn(st, x, y)) {
                continue;
            }
            if (is_blk(ox, oy, b0, b1, b2, x, y)) {
                continue;
            }
            if (!UnitMovementMng::can_step(st, key, x, y, nullptr)) {
                continue;
            }
            *nx = x;
            *ny = y;
            return true;
        }
    }
    return false;
}

bool CircumPathStall::peek_dir (
    GameState& st,
    u16 head,
    u16 hx,
    u16 hy,
    u16 ox,
    u16 oy,
    u16 dx,
    u16 dy,
    u8 ccw,
    u8* b0,
    u8* b1,
    u8* b2,
    u16* out_n) {
    if (b0 == nullptr || b1 == nullptr || b2 == nullptr || out_n == nullptr) {
        return false;
    }
    u16 px = hx;
    u16 py = hy;
    u16 lx = hx;
    u16 ly = hy;
    u8 blk0 = 0u;
    u8 blk1 = 0u;
    u8 blk2 = 0u;
    u8 first[3] = { 0u, 0u, 0u };
    u16 first_n = 0u;
    u16 n = 0u;
    if (!pack_from(ox, oy, hx, hy, &blk0)) {
        return false;
    }
    blk1 = blk0;
    blk2 = blk0;
    for (u16 s = 0; s < STEP_N; ++s) {
        if (px == dx && py == dy) {
            break;
        }
        u16 nx = U16_KEY_NULL;
        u16 ny = U16_KEY_NULL;
        if (adj8(px, py, dx, dy) && UnitMovementMng::can_step(st, UnitAddKey::from_raw(head), dx, dy, nullptr)) {
            nx = dx;
            ny = dy;
        } else if (!next_step(st, head, ox, oy, px, py, lx, ly, ccw, blk0, blk1, blk2, &nx, &ny)) {
            return false;
        }
        u8 pb = 0u;
        if (!pack_from(ox, oy, nx, ny, &pb)) {
            return false;
        }
        if (first_n < 3u) {
            first[first_n] = pb;
            first_n = static_cast<u16>(first_n + 1u);
        }
        lx = px;
        ly = py;
        px = nx;
        py = ny;
        blk0 = blk1;
        blk1 = blk2;
        blk2 = pb;
        n = static_cast<u16>(n + 1u);
        if (px == dx && py == dy) {
            break;
        }
    }
    if (px != dx || py != dy) {
        return false;
    }
    if (first_n == 0u) {
        first[0] = blk0;
        first_n = 1u;
    }
    while (first_n < 3u) {
        first[first_n] = first[first_n - 1u];
        first_n = static_cast<u16>(first_n + 1u);
    }
    *b0 = first[0];
    *b1 = first[1];
    *b2 = first[2];
    *out_n = n;
    return true;
}

void CircumPathStall::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    const u16 head = ev.m_circum.m_head;
    const u32 follow = ev.m_circum.m_follow;
    const u16 ox = ev.m_circum.m_ox;
    const u16 oy = ev.m_circum.m_oy;
    const u8 ccw = phase_ccw(ev.m_circum.m_phase);
    const u8 steps = phase_steps(ev.m_circum.m_phase);
    u16 dx = 0;
    u16 dy = 0;
    if (st == nullptr || head == U16_KEY_NULL || !from_pack(ox, oy, ev.m_circum.m_d, &dx, &dy)) {
        resume(head, follow);
        return;
    }
    UnitAddStruct* u = st->m_units.get_unit_add(UnitAddKey::from_raw(head));
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        resume(head, follow);
        return;
    }
    const u16 px = u->m_x;
    const u16 py = u->m_y;
    if (px == dx && py == dy) {
        resume(head, follow);
        return;
    }
    if (steps >= STEP_N) {
        resume(head, follow);
        return;
    }
    const UnitAddKey key = UnitAddKey::from_raw(head);
    top_mp(*st, head);
    if (adj8(px, py, dx, dy) && UnitMovementMng::can_step(*st, key, dx, dy, nullptr)) {
        (void)UnitMovementMng::apply_step(*st, key, dx, dy);
        resume(head, follow);
        return;
    }
    u8 b0 = ev.m_circum.m_b0;
    u8 b1 = ev.m_circum.m_b1;
    u8 b2 = ev.m_circum.m_b2;
    u16 nx = U16_KEY_NULL;
    u16 ny = U16_KEY_NULL;
    bool got = false;
    if (steps < 3u) {
        const u8 tgt = (steps == 0u) ? b0 : ((steps == 1u) ? b1 : b2);
        u16 tx = 0;
        u16 ty = 0;
        if (from_pack(ox, oy, tgt, &tx, &ty) && adj8(px, py, tx, ty)
            && UnitMovementMng::can_step(*st, key, tx, ty, nullptr)) {
            nx = tx;
            ny = ty;
            got = true;
        } else {
            resume(head, follow);
            return;
        }
    }
    if (!got) {
        u16 lx = U16_KEY_NULL;
        u16 ly = U16_KEY_NULL;
        (void)from_pack(ox, oy, b1, &lx, &ly);
        if (!next_step(*st, head, ox, oy, px, py, lx, ly, ccw, b0, b1, b2, &nx, &ny)) {
            resume(head, follow);
            return;
        }
    }
    if (!UnitMovementMng::apply_step(*st, key, nx, ny)) {
        resume(head, follow);
        return;
    }
    LOG_CIRCUM_PATH::LOG(
        3u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy),
        SC_U32(nx), SC_U32(ny), SC_U32(st->m_current_turn));
    Event nev = ev;
    if (steps >= 2u) {
        u8 nb = 0u;
        if (!pack_from(ox, oy, nx, ny, &nb)) {
            resume(head, follow);
            return;
        }
        nev.m_circum.m_b0 = b1;
        nev.m_circum.m_b1 = b2;
        nev.m_circum.m_b2 = nb;
    }
    nev.m_circum.m_phase = phase_pack(ccw, static_cast<u8>(steps + 1u));
    UnitAddStruct* u2 = st->m_units.get_unit_add(key);
    if (u2 != nullptr && u2->m_x == dx && u2->m_y == dy) {
        resume(head, follow);
        return;
    }
    EventScheduler::schedule(1, FN, nev);
}

bool CircumPathStall::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

bool CircumPathStall::peek (u16 head, u16 ox, u16 oy, u16 dx, u16 dy, CircumPeek* out) {
    if (out == nullptr || head == U16_KEY_NULL || !EventScheduler::ready()) {
        return false;
    }
    GameState* st = EventScheduler::state();
    const UnitAddStruct* u = (st != nullptr) ? st->m_units.get_unit_add(UnitAddKey::from_raw(head)) : nullptr;
    if (st == nullptr || u == nullptr || u->m_x == U16_KEY_NULL) {
        return false;
    }
    const unsigned turn = SC_U32(st->m_current_turn);
    u8 d_pack = 0u;
    if (!pack_from(ox, oy, dx, dy, &d_pack)) {
        LOG_CIRCUM_PATH::LOG(0u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy), 0u, 0u, turn);
        return false;
    }
    const u16 hx = u->m_x;
    const u16 hy = u->m_y;
    u8 cw_b0 = 0u;
    u8 cw_b1 = 0u;
    u8 cw_b2 = 0u;
    u8 ccw_b0 = 0u;
    u8 ccw_b1 = 0u;
    u8 ccw_b2 = 0u;
    u16 cw_n = 0u;
    u16 ccw_n = 0u;
    const bool cw_ok = peek_dir(*st, head, hx, hy, ox, oy, dx, dy, 0u, &cw_b0, &cw_b1, &cw_b2, &cw_n);
    const bool ccw_ok = peek_dir(*st, head, hx, hy, ox, oy, dx, dy, 1u, &ccw_b0, &ccw_b1, &ccw_b2, &ccw_n);
    if (!cw_ok && !ccw_ok) {
        LOG_CIRCUM_PATH::LOG(0u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy), 0u, 0u, turn);
        return false;
    }
    u8 use_ccw = 0u;
    u8 b0 = cw_b0;
    u8 b1 = cw_b1;
    u8 b2 = cw_b2;
    u16 n = cw_n;
    if (cw_ok && ccw_ok) {
        if (ccw_n < cw_n) {
            use_ccw = 1u;
            b0 = ccw_b0;
            b1 = ccw_b1;
            b2 = ccw_b2;
            n = ccw_n;
        }
    } else if (ccw_ok) {
        use_ccw = 1u;
        b0 = ccw_b0;
        b1 = ccw_b1;
        b2 = ccw_b2;
        n = ccw_n;
    }
    out->m_ccw = use_ccw;
    out->m_d = d_pack;
    out->m_b0 = b0;
    out->m_b1 = b1;
    out->m_b2 = b2;
    out->m_n = static_cast<u8>(n > 255u ? 255u : n);
    LOG_CIRCUM_PATH::LOG(1u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy), 0u, 0u, turn);
    return true;
}

void CircumPathStall::kick (u16 head, u16 ox, u16 oy, const CircumPeek& plan, u16 walk_fn, const Event& walk) {
    if (!EventScheduler::ready() || head == U16_KEY_NULL || walk_fn == U16_KEY_NULL) {
        return;
    }
    GameState* st = EventScheduler::state();
    const unsigned turn = (st != nullptr) ? SC_U32(st->m_current_turn) : 0u;
    u16 dx = 0u;
    u16 dy = 0u;
    (void)from_pack(ox, oy, plan.m_d, &dx, &dy);
    const u32 follow = EventScheduler::provision(walk_fn, walk);
    if (follow == U32_KEY_NULL) {
        LOG_CIRCUM_PATH::LOG(5u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy), 0u, 0u, turn);
        EventScheduler::schedule(1, walk_fn, walk);
        return;
    }
    Event ev{};
    ev.m_circum.m_head = head;
    ev.m_circum.m_ox = ox;
    ev.m_circum.m_follow = follow;
    ev.m_circum.m_oy = oy;
    ev.m_circum.m_d = plan.m_d;
    ev.m_circum.m_b0 = plan.m_b0;
    ev.m_circum.m_b1 = plan.m_b1;
    ev.m_circum.m_b2 = plan.m_b2;
    ev.m_circum.m_phase = phase_pack(plan.m_ccw, 0u);
    ev.m_circum.m_pad = 0u;
    if (EventScheduler::schedule(0, FN, ev) == U32_KEY_NULL) {
        EventScheduler::drop(follow);
        LOG_CIRCUM_PATH::LOG(5u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy), 0u, 0u, turn);
        EventScheduler::schedule(1, walk_fn, walk);
        return;
    }
    LOG_CIRCUM_PATH::LOG(2u, SC_U32(head), SC_U32(ox), SC_U32(oy), SC_U32(dx), SC_U32(dy), 0u, 0u, turn);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
