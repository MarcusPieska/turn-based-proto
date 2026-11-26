//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "path_walk_ev.h"

#include "circum_path_stall.h"
#include "event_scheduler.h"
#include "game_map_defs.h"
#include "game_state.h"
#include "generate_distance_p2p.h"
#include "log_dbg.h"
#include "resolve_path_stall.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_movement_mng.h"
#include "walk_p2p.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static WalkP2P* s_board = nullptr;
static u16 s_dx = U16_KEY_NULL;
static u16 s_dy = U16_KEY_NULL;
static u16 s_lnx = U16_KEY_NULL;
static u16 s_lny = U16_KEY_NULL;
static u8 s_lcsr = 0u;
static u8 s_done = 0u;
static u32 s_steps = 0u;

static unsigned board_reach (const WalkP2P* board, u16 x, u16 y) {
    if (board == nullptr || !board->ok()) {
        return 2u;
    }
    const u16* tarr = board->turn();
    const u16 bw = board->w();
    const u16 bh = board->h();
    if (tarr == nullptr || x >= bw || y >= bh) {
        return 2u;
    }
    const u32 i = static_cast<u32>(y) * static_cast<u32>(bw) + static_cast<u32>(x);
    return (tarr[i] != GenerateDistanceP2P::k_turn_sent) ? 1u : 0u;
}

static void top_mp (GameState& st, u16 unit_idx) {
    UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(unit_idx));
    if (u != nullptr) {
        u->m_mvt_points = 30000;
    }
}

static void resume_self (u16 unit_idx, u64 stall, u16 delay) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || !EventScheduler::ready()) {
        return;
    }
    top_mp(*st, unit_idx);
    Event walk{};
    walk.m_path_walk.m_unit = unit_idx;
    walk.m_path_walk.m_stall = stall;
    EventScheduler::schedule(delay, PathWalkEv::FN, walk);
}

//================================================================================================================================
 //=> - PathWalkEv -
//================================================================================================================================

bool PathWalkEv::peek_down (GameState& st, u16 x, u16 y, u16* nx, u16* ny) {
    if (s_board == nullptr || nx == nullptr || ny == nullptr) {
        return false;
    }
    const WalkP2P::StepRes r = s_board->peek(st, x, y);
    if (!r.have) {
        return false;
    }
    *nx = r.nx;
    *ny = r.ny;
    return true;
}

void PathWalkEv::on_event (const Event& ev) {
    GameState* st = EventScheduler::state();
    if (st == nullptr || s_board == nullptr || s_done != 0u) {
        return;
    }
    const u16 unit_idx = ev.m_path_walk.m_unit;
    u64 stall = ev.m_path_walk.m_stall;
    const UnitAddKey key = UnitAddKey::from_raw(unit_idx);
    UnitAddStruct* u = st->m_units.get_unit_add(key);
    if (u == nullptr || u->m_x == U16_KEY_NULL) {
        s_done = 1u;
        return;
    }
    if (u->m_x == s_dx && u->m_y == s_dy) {
        s_done = 1u;
        return;
    }
    const u16 x0 = u->m_x;
    const u16 y0 = u->m_y;
    const WalkP2P::StepRes step = s_board->peek(*st, x0, y0);
    s_steps = s_steps + 1u;
    if (!step.have) {
        s_done = 1u;
        return;
    }
    s_lnx = step.nx;
    s_lny = step.ny;
    const CanStepFail fail = UnitMovementMng::can_step_reason(*st, key, step.nx, step.ny, nullptr);
    if (fail != CanStepFail::Ok) {
        s_lcsr = static_cast<u8>(fail);
        if (fail != CanStepFail::NoMp) {
            LOG_PATH_STEP_TILE::LOG(
                2u, 0u, SC_U32(unit_idx), SC_U32(x0), SC_U32(y0),
                SC_U32(step.nx), SC_U32(step.ny), SC_U32(st->m_map.get_terrain(step.nx, step.ny)),
                board_reach(s_board, step.nx, step.ny), SC_U32(static_cast<u8>(fail)),
                SC_U32(st->m_current_turn));
        }
        stall = stall + 1ull;
        Event walk{};
        walk.m_path_walk.m_unit = unit_idx;
        walk.m_path_walk.m_stall = stall;
        if (fail == CanStepFail::Entry) {
            (void)ResolvePathStall::try_clear(unit_idx, step.nx, step.ny);
            if (UnitMovementMng::can_step(*st, key, step.nx, step.ny, nullptr)) {
                (void)UnitMovementMng::apply_step(*st, key, step.nx, step.ny);
                resume_self(unit_idx, stall, 1u);
                return;
            }
        }
        u16 cx = step.nx;
        u16 cy = step.ny;
        u16 dnx = U16_KEY_NULL;
        u16 dny = U16_KEY_NULL;
        bool got_d = false;
        for (u32 g = 0; g < 16u; ++g) {
            u16 nx = U16_KEY_NULL;
            u16 ny = U16_KEY_NULL;
            if (!peek_down(*st, cx, cy, &nx, &ny)) {
                break;
            }
            const u8 tt = st->m_map.get_terrain(nx, ny);
            const bool wtr = tt == TERR_OCEAN[0] || tt == TERR_SEA[0] || tt == TERR_COASTAL[0]
                || tt == TERR_INLAND_SEA[0] || tt == TERR_INLAND_LAKE[0];
            if (tt != TERR_MOUNTAINS[0] && !wtr) {
                dnx = nx;
                dny = ny;
                got_d = true;
                break;
            }
            cx = nx;
            cy = ny;
        }
        CircumPeek plan{};
        if (got_d && CircumPathStall::peek(unit_idx, step.nx, step.ny, dnx, dny, &plan)) {
            CircumPathStall::kick(unit_idx, step.nx, step.ny, plan, FN, walk);
            return;
        }
        if (stall >= 40ull) {
            s_done = 1u;
            return;
        }
        resume_self(unit_idx, stall, 1u);
        return;
    }
    s_lcsr = static_cast<u8>(CanStepFail::Ok);
    (void)UnitMovementMng::apply_step(*st, key, step.nx, step.ny);
    u = st->m_units.get_unit_add(key);
    if (u != nullptr && u->m_x == s_dx && u->m_y == s_dy) {
        s_done = 1u;
        return;
    }
    resume_self(unit_idx, 0ull, 1u);
}

bool PathWalkEv::reg () {
    return EventScheduler::reg_fn(FN, on_event);
}

void PathWalkEv::bind (WalkP2P* board, u16 dest_x, u16 dest_y) {
    s_board = board;
    s_dx = dest_x;
    s_dy = dest_y;
    s_lnx = U16_KEY_NULL;
    s_lny = U16_KEY_NULL;
    s_lcsr = 0u;
    s_done = 0u;
}

void PathWalkEv::clear () {
    s_board = nullptr;
    s_dx = U16_KEY_NULL;
    s_dy = U16_KEY_NULL;
    s_done = 1u;
}

bool PathWalkEv::done () {
    return s_done != 0u;
}

u16 PathWalkEv::last_nx () {
    return s_lnx;
}

u16 PathWalkEv::last_ny () {
    return s_lny;
}

u8 PathWalkEv::last_csr () {
    return s_lcsr;
}

void PathWalkEv::kick (u16 unit_idx) {
    if (!EventScheduler::ready() || unit_idx == U16_KEY_NULL || s_board == nullptr) {
        return;
    }
    s_done = 0u;
    resume_self(unit_idx, 0ull, 0u);
}

u32 PathWalkEv::step_calls () {
    return s_steps;
}

void PathWalkEv::reset_step_calls () {
    s_steps = 0u;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
