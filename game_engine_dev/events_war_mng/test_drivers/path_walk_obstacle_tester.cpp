//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <sys/stat.h>
#include <vector>

#include "circum_path_stall.h"
#include "event_scheduler.h"
#include "factory_game_array_simple.h"
#include "game_array_simple.h"
#include "game_map_defs.h"
#include "game_map_grid_defs.h"
#include "game_state.h"
#include "generate_distance_p2p.h"
#include "path_walk_ev.h"
#include "resolve_path_stall.h"
#include "runtime_static_loader.h"
#include "tile_entry_resolver.h"
#include "unit_add_struct.h"
#include "unit_add_vector_key.h"
#include "unit_movement_mng.h"
#include "unit_static_data.h"
#include "unit_static_key.h"
#include "walk_p2p.h"
#include "whiteboard_mng.h"

//================================================================================================================================
//=> - Globals -
//================================================================================================================================

typedef const char* cstr;

static const cstr G_TERR = "/home/w/Projects/simple-map-gen/p1-seed-43/terrain.ppm";
static const cstr G_CLIM = "/home/w/Projects/simple-map-gen/p1-seed-43/climate.ppm";
static const cstr G_RIV = "/home/w/Projects/simple-map-gen/p1-seed-43/rivers.ppm";
static const cstr G_RES = "/home/w/Projects/simple-map-gen/p1-seed-43/overlay.ppm";
static const cstr G_OUT = "/home/w/Projects/simple-map-gen/path-walk-obstacle";
static const cstr G_LIB = "../../data_io/runtime_static_loader_lib.so";
static const cstr G_DATA = "../../";

static RuntimeStaticLoader g_rt_loader;
static RuntimeStatics* g_rt_statics = nullptr;

int total_test_fails = 0;
int total_tests_run = 0;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static void note_result (bool cond, cstr msg) {
    total_tests_run++;
    if (cond) {
        std::printf("PASS %s\n", msg);
    } else {
        total_test_fails++;
        std::printf("FAIL %s\n", msg);
    }
}

static u32 tidx (u16 w, u16 x, u16 y) {
    return static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x);
}

static bool is_wtr (u8 t) {
    return t == TERR_OCEAN[0] || t == TERR_SEA[0] || t == TERR_COASTAL[0] || t == TERR_INLAND_SEA[0] || t == TERR_INLAND_LAKE[0];
}

static bool is_land (u8 t) {
    return t != TERR_MOUNTAINS[0] && !is_wtr(t);
}

static bool load_statics () {
    if (g_rt_statics != nullptr) {
        return true;
    }
    if (!g_rt_loader.load(G_LIB, G_DATA)) {
        return false;
    }
    g_rt_statics = &g_rt_loader.statics();
    return true;
}

static bool init_state (GameState* state) {
    if (state == nullptr || !load_statics()) {
        return false;
    }
    state->m_statics = g_rt_statics;
    if (!UnitMovementMng::setup_mvt_costs(*g_rt_statics)) {
        return false;
    }
    if (!Factory_GameArraySimple::load_map_gen_data(&state->m_map, G_TERR, G_CLIM, G_RIV)) {
        return false;
    }
    if (!Factory_GameArraySimple::load_res_dist_data(&state->m_map, G_RES)) {
        return false;
    }
    UnitMovementMng::bind_state(state);
    TileEntryResolver::bind_state(state);
    if (state->m_map.width() == 0 || state->m_map.height() == 0) {
        return false;
    }
    WhiteboardMng::init(state->m_map.width(), state->m_map.height());
    return true;
}

static bool has_land_nbr (const GameState& s, u16 w, u16 h, u16 x, u16 y) {
    for (u32 k = 0; k < MAP_NBR4_N; ++k) {
        const i32 nx = static_cast<i32>(x) + MAP_NBR4_DX[k];
        const i32 ny = static_cast<i32>(y) + MAP_NBR4_DY[k];
        if (nx < 0 || ny < 0) {
            continue;
        }
        const u16 tx = static_cast<u16>(nx);
        const u16 ty = static_cast<u16>(ny);
        if (tx >= w || ty >= h) {
            continue;
        }
        if (is_land(s.m_map.get_terrain(tx, ty))) {
            return true;
        }
    }
    return false;
}

static bool pick_src_dst (const GameState& s, u16* sx, u16* sy, u16* dx, u16* dy) {
    const u16 w = s.m_map.width();
    const u16 h = s.m_map.height();
    const u32 tn = s.m_map.tile_n();
    std::vector<u16> dep(tn, 0xffffu);
    std::vector<u32> q(tn);
    u32 qn = 0;
    u16 seed_x = 0;
    u16 seed_y = 0;
    bool have = false;
    for (u16 y = 0; y < h && !have; ++y) {
        for (u16 x = 0; x < w; ++x) {
            if (is_land(s.m_map.get_terrain(x, y)) && has_land_nbr(s, w, h, x, y)) {
                seed_x = x;
                seed_y = y;
                have = true;
                break;
            }
        }
    }
    if (!have) {
        return false;
    }
    const u32 si = tidx(w, seed_x, seed_y);
    dep[si] = 0;
    q[qn++] = si;
    for (u32 qi = 0; qi < qn; ++qi) {
        const u32 ci = q[qi];
        const u16 cx = static_cast<u16>(ci % w);
        const u16 cy = static_cast<u16>(ci / w);
        const u16 cd = dep[ci];
        for (u32 k = 0; k < MAP_NBR4_N; ++k) {
            const i32 nx = static_cast<i32>(cx) + MAP_NBR4_DX[k];
            const i32 ny = static_cast<i32>(cy) + MAP_NBR4_DY[k];
            if (nx < 0 || ny < 0) {
                continue;
            }
            const u16 tx = static_cast<u16>(nx);
            const u16 ty = static_cast<u16>(ny);
            if (tx >= w || ty >= h) {
                continue;
            }
            const u32 ni = tidx(w, tx, ty);
            if (dep[ni] != 0xffffu || !is_land(s.m_map.get_terrain(tx, ty))) {
                continue;
            }
            dep[ni] = static_cast<u16>(cd + 1u);
            q[qn++] = ni;
        }
    }
    u16 best = 0;
    bool got = false;
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            const u16 d = dep[tidx(w, x, y)];
            if (d == 0xffffu || d < 40u) {
                continue;
            }
            if (!got || d > best) {
                best = d;
                *sx = x;
                *sy = y;
                got = true;
            }
        }
    }
    *dx = seed_x;
    *dy = seed_y;
    return got;
}

static bool write_ppm (cstr path, const std::vector<u8>& rgb, u16 w, u16 h) {
    FILE* f = std::fopen(path, "wb");
    if (f == nullptr) {
        return false;
    }
    std::fprintf(f, "P6\n%u %u\n255\n", w, h);
    const bool ok = std::fwrite(rgb.data(), 1, rgb.size(), f) == rgb.size();
    std::fclose(f);
    return ok;
}

static void paint_base (const GameState& s, std::vector<u8>& rgb) {
    const u16 w = s.m_map.width();
    const u16 h = s.m_map.height();
    rgb.assign(static_cast<size_t>(w) * h * 3u, 0);
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            u8* px = rgb.data() + tidx(w, x, y) * 3u;
            const u8 t = s.m_map.get_terrain(x, y);
            if (is_wtr(t) && s.m_map.get_river(x, y) == 0u) {
                px[0] = 30;
                px[1] = 110;
                px[2] = 220;
            } else if (t == TERR_MOUNTAINS[0]) {
                px[0] = 120;
                px[1] = 80;
                px[2] = 40;
            } else {
                px[0] = 255;
                px[1] = 255;
                px[2] = 255;
            }
        }
    }
}

static void paint_disk (std::vector<u8>& rgb, u16 w, u16 h, u16 cx, u16 cy, u16 rad) {
    const i32 r2 = static_cast<i32>(rad) * static_cast<i32>(rad);
    const i32 x0 = static_cast<i32>(cx) - static_cast<i32>(rad);
    const i32 y0 = static_cast<i32>(cy) - static_cast<i32>(rad);
    const i32 x1 = static_cast<i32>(cx) + static_cast<i32>(rad);
    const i32 y1 = static_cast<i32>(cy) + static_cast<i32>(rad);
    for (i32 y = y0; y <= y1; ++y) {
        if (y < 0 || y >= static_cast<i32>(h)) {
            continue;
        }
        for (i32 x = x0; x <= x1; ++x) {
            if (x < 0 || x >= static_cast<i32>(w)) {
                continue;
            }
            const i32 ddx = x - static_cast<i32>(cx);
            const i32 ddy = y - static_cast<i32>(cy);
            if (ddx * ddx + ddy * ddy > r2) {
                continue;
            }
            u8* px = rgb.data() + tidx(w, static_cast<u16>(x), static_cast<u16>(y)) * 3u;
            px[0] = static_cast<u8>((static_cast<u32>(px[0]) * 5u + 220u * 3u) / 8u);
            px[1] = static_cast<u8>((static_cast<u32>(px[1]) * 5u + 40u * 3u) / 8u);
            px[2] = static_cast<u8>((static_cast<u32>(px[2]) * 5u + 40u * 3u) / 8u);
        }
    }
}

static void paint_path (std::vector<u8>& rgb, const std::vector<u8>& path_m) {
    const u32 tn = static_cast<u32>(path_m.size());
    for (u32 i = 0; i < tn; ++i) {
        if (path_m[i] == 0u) {
            continue;
        }
        u8* px = rgb.data() + i * 3u;
        px[0] = 0;
        px[1] = 0;
        px[2] = 0;
    }
}

static void paint_sq (std::vector<u8>& rgb, u16 w, u16 h, u16 cx, u16 cy, u16 sz) {
    const i32 off = static_cast<i32>((sz - 1u) / 2u);
    for (u16 dy = 0; dy < sz; ++dy) {
        for (u16 dx = 0; dx < sz; ++dx) {
            const i32 x = static_cast<i32>(cx) - off + static_cast<i32>(dx);
            const i32 y = static_cast<i32>(cy) - off + static_cast<i32>(dy);
            if (x < 0 || y < 0 || x >= static_cast<i32>(w) || y >= static_cast<i32>(h)) {
                continue;
            }
            u8* px = rgb.data() + tidx(w, static_cast<u16>(x), static_cast<u16>(y)) * 3u;
            px[0] = 220;
            px[1] = 20;
            px[2] = 20;
        }
    }
}

static void set_sq (GameState& st, u16 cx, u16 cy, u16 sz, u8 terr, std::vector<u8>* old_t) {
    const i32 off = static_cast<i32>((sz - 1u) / 2u);
    u32 n = 0;
    for (u16 dy = 0; dy < sz; ++dy) {
        for (u16 dx = 0; dx < sz; ++dx) {
            const i32 x = static_cast<i32>(cx) - off + static_cast<i32>(dx);
            const i32 y = static_cast<i32>(cy) - off + static_cast<i32>(dy);
            GameTileSimple* tile = nullptr;
            if (x >= 0 && y >= 0) {
                tile = st.m_map.tile(static_cast<u16>(x), static_cast<u16>(y));
            }
            if (old_t != nullptr) {
                if (n < old_t->size()) {
                    (*old_t)[n] = (tile != nullptr) ? static_cast<u8>(tile->m_terr) : 0u;
                }
                n++;
            }
            if (tile != nullptr) {
                tile->m_terr = terr;
            }
        }
    }
}

static void rest_sq (GameState& st, u16 cx, u16 cy, u16 sz, const std::vector<u8>& old_t) {
    const i32 off = static_cast<i32>((sz - 1u) / 2u);
    u32 n = 0;
    for (u16 dy = 0; dy < sz; ++dy) {
        for (u16 dx = 0; dx < sz; ++dx) {
            const i32 x = static_cast<i32>(cx) - off + static_cast<i32>(dx);
            const i32 y = static_cast<i32>(cy) - off + static_cast<i32>(dy);
            if (x >= 0 && y >= 0 && n < old_t.size()) {
                GameTileSimple* tile = st.m_map.tile(static_cast<u16>(x), static_cast<u16>(y));
                if (tile != nullptr) {
                    tile->m_terr = old_t[n];
                }
            }
            n++;
        }
    }
}

static u16 land_unit_typ () {
    if (g_rt_statics == nullptr) {
        return 0;
    }
    const u16 un = g_rt_statics->unit().get_item_count();
    for (u16 i = 0; i < un; ++i) {
        const u16 ut = g_rt_statics->unit().get_item(UnitStaticDataKey::from_raw(i)).type;
        if (g_rt_statics->unit_type_action_map().unit_type_can_do(ut, 0u)) {
            return i;
        }
    }
    return 0;
}

static bool spawn_unit (GameState& st, u16 x, u16 y, u16* out_idx) {
    const UnitAddKey key = st.m_units.get_next_new_unit_add_key();
    UnitAddStruct* u = st.m_units.get_unit_add(key);
    if (u == nullptr || out_idx == nullptr) {
        return false;
    }
    u->m_x = x;
    u->m_y = y;
    u->m_unit_typ_idx = land_unit_typ();
    u->m_player_idx = 0;
    u->m_health = UNIT_HEALTH;
    u->m_mvt_points = 30000;
    u->m_next_unit_on_tile = U16_KEY_NULL;
    u->m_next_unit_in_group = U16_KEY_NULL;
    (void)st.m_map.set_unit_hd(x, y, key.value());
    *out_idx = key.value();
    return true;
}

static void clear_unit (GameState& st, u16 idx) {
    UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(idx));
    if (u == nullptr) {
        return;
    }
    if (u->m_x != U16_KEY_NULL) {
        (void)st.m_map.set_unit_hd(static_cast<u16>(u->m_x), static_cast<u16>(u->m_y), U16_KEY_NULL);
    }
    u->m_x = U16_KEY_NULL;
    u->m_y = U16_KEY_NULL;
}

static bool trace_ideal (
    WalkP2P& walk,
    GameState& st,
    u16 sx,
    u16 sy,
    u16 dx,
    u16 dy,
    std::vector<u8>& path_m,
    std::vector<u32>& path_xy) {
    const u16 w = st.m_map.width();
    path_m.assign(st.m_map.tile_n(), 0);
    path_xy.clear();
    u16 x = sx;
    u16 y = sy;
    for (u32 n = 0; n < 200000u; ++n) {
        path_m[tidx(w, x, y)] = 1;
        path_xy.push_back((static_cast<u32>(x) << 16) | y);
        if (x == dx && y == dy) {
            return true;
        }
        const WalkP2P::StepRes r = walk.peek(st, x, y);
        if (!r.have) {
            return false;
        }
        x = r.nx;
        y = r.ny;
    }
    return false;
}

static bool reg_walk_fns () {
    return ResolvePathStall::reg() && CircumPathStall::reg() && PathWalkEv::reg();
}

static bool run_sched_walk (
    GameState& st,
    WalkP2P& walk,
    u16 sx,
    u16 sy,
    u16 dx,
    u16 dy,
    u32 tick_cap,
    std::vector<u8>* trail,
    double* ms_out,
    u32* ticks_out) {
    u16 unit = U16_KEY_NULL;
    if (!spawn_unit(st, sx, sy, &unit)) {
        return false;
    }
    PathWalkEv::bind(&walk, dx, dy);
    PathWalkEv::reset_step_calls();
    EventScheduler::end();
    if (!EventScheduler::begin(&st) || !reg_walk_fns()) {
        clear_unit(st, unit);
        return false;
    }
    PathWalkEv::kick(unit);
    const auto mark = [&]() {
        if (trail == nullptr) {
            return;
        }
        const UnitAddStruct* uu = st.m_units.get_unit_add(UnitAddKey::from_raw(unit));
        if (uu != nullptr && uu->m_x != U16_KEY_NULL) {
            (*trail)[tidx(st.m_map.width(), static_cast<u16>(uu->m_x), static_cast<u16>(uu->m_y))] = 1;
        }
    };
    mark();
    const clock_t t0 = std::clock();
    u32 guard = 0;
    while (!PathWalkEv::done() && guard < tick_cap) {
        EventScheduler::tick();
        mark();
        guard++;
    }
    mark();
    const clock_t t1 = std::clock();
    if (ms_out != nullptr) {
        *ms_out = 1000.0 * static_cast<double>(t1 - t0) / static_cast<double>(CLOCKS_PER_SEC);
    }
    if (ticks_out != nullptr) {
        *ticks_out = guard;
    }
    const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(unit));
    const bool at = u != nullptr && u->m_x == dx && u->m_y == dy;
    clear_unit(st, unit);
    EventScheduler::end();
    PathWalkEv::clear();
    return at;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char** argv) {
    (void)argc;
    (void)argv;
    setvbuf(stdout, nullptr, _IONBF, 0);
    const u16 obst_sz = 1u;
    std::srand(43u);
    std::printf("obstacle side=1 (1-tile) circum_step_cap=%u\n", CircumPathStall::STEP_N);
    mkdir(G_OUT, 0755);
    GameState st;
    note_result(init_state(&st), "init state");
    u16 sx = 0;
    u16 sy = 0;
    u16 dx = 0;
    u16 dy = 0;
    note_result(pick_src_dst(st, &sx, &sy, &dx, &dy), "pick src/dst");
    WalkP2P walk;
    u16 dmax = 0;
    note_result(
        GenerateDistanceP2P::generate(
            st, *g_rt_statics, sx, sy, dx, dy, walk, 0u, GenerateDistanceP2P::k_acc_none, &dmax),
        "dial path");
    std::vector<u8> ideal;
    std::vector<u32> path_xy;
    note_result(trace_ideal(walk, st, sx, sy, dx, dy, ideal, path_xy), "trace ideal path");
    std::printf("path tiles=%zu src=(%u,%u) dst=(%u,%u)\n", path_xy.size(), sx, sy, dx, dy);

    std::vector<u8> rgb;
    paint_base(st, rgb);
    paint_path(rgb, ideal);
    char base_path[384];
    std::snprintf(base_path, sizeof(base_path), "%s/path_clear.ppm", G_OUT);
    note_result(write_ppm(base_path, rgb, st.m_map.width(), st.m_map.height()), base_path);

    const u32 n_path = static_cast<u32>(path_xy.size());
    const u32 tick_cap = n_path + 60u;
    double ms = 0.0;
    u32 ticks = 0;
    note_result(run_sched_walk(st, walk, sx, sy, dx, dy, tick_cap, nullptr, &ms, &ticks), "clear sched walk");
    std::printf("clear walk: steps=%u ticks=%u cap=%u ms=%.3f\n", PathWalkEv::step_calls(), ticks, tick_cap, ms);

    struct OkShot {
        u16 ox;
        u16 oy;
        std::vector<u8> trail;
    };
    std::vector<OkShot> ok_res;
    ok_res.reserve(10u);
    u32 tried = 0;
    u32 ok_n = 0;
    u32 fail_n = 0;
    u32 shown_fail = 0;
    std::vector<u8> trail(st.m_map.tile_n(), 0);
    std::vector<u8> old_terr(static_cast<size_t>(obst_sz) * obst_sz, 0);
    for (u32 i = 1; i + 1u < n_path; ++i) {
        const u16 ox = static_cast<u16>(path_xy[i] >> 16);
        const u16 oy = static_cast<u16>(path_xy[i] & 0xffffu);
        if (st.m_map.tile(ox, oy) == nullptr) {
            continue;
        }
        set_sq(st, ox, oy, obst_sz, TERR_MOUNTAINS[0], &old_terr);
        tried++;
        std::fill(trail.begin(), trail.end(), 0);
        const bool reached = run_sched_walk(st, walk, sx, sy, dx, dy, tick_cap, &trail, nullptr, nullptr);
        if (reached) {
            ok_n++;
            if (ok_res.size() < 10u) {
                OkShot s;
                s.ox = ox;
                s.oy = oy;
                s.trail = trail;
                ok_res.push_back(std::move(s));
            } else {
                const u32 j = static_cast<u32>(std::rand()) % ok_n;
                if (j < 10u) {
                    ok_res[j].ox = ox;
                    ok_res[j].oy = oy;
                    ok_res[j].trail = trail;
                }
            }
        } else {
            fail_n++;
            paint_base(st, rgb);
            paint_disk(rgb, st.m_map.width(), st.m_map.height(), ox, oy, 10u);
            paint_path(rgb, trail);
            paint_sq(rgb, st.m_map.width(), st.m_map.height(), ox, oy, obst_sz);
            char op[384];
            std::snprintf(
                op, sizeof(op), "%s/obst_fail_%03u_%u_%u.ppm", G_OUT, shown_fail, ox, oy);
            (void)write_ppm(op, rgb, st.m_map.width(), st.m_map.height());
            shown_fail++;
        }
        rest_sq(st, ox, oy, obst_sz, old_terr);
        if ((tried % 50u) == 0u) {
            std::printf(
                "obstacle progress tried=%u ok=%u fail=%u\n", tried, ok_n, fail_n);
        }
    }
    for (u32 s = 0; s < static_cast<u32>(ok_res.size()); ++s) {
        set_sq(st, ok_res[s].ox, ok_res[s].oy, obst_sz, TERR_MOUNTAINS[0], &old_terr);
        paint_base(st, rgb);
        paint_disk(rgb, st.m_map.width(), st.m_map.height(), ok_res[s].ox, ok_res[s].oy, 10u);
        paint_path(rgb, ok_res[s].trail);
        paint_sq(rgb, st.m_map.width(), st.m_map.height(), ok_res[s].ox, ok_res[s].oy, obst_sz);
        char op[384];
        std::snprintf(
            op, sizeof(op), "%s/obst_ok_%03u_%u_%u.ppm", G_OUT, s, ok_res[s].ox, ok_res[s].oy);
        (void)write_ppm(op, rgb, st.m_map.width(), st.m_map.height());
        rest_sq(st, ok_res[s].ox, ok_res[s].oy, obst_sz, old_terr);
    }
    const double ok_pct = (tried > 0u) ? (100.0 * static_cast<double>(ok_n) / static_cast<double>(tried)) : 0.0;
    std::printf(
        "obstacle trials=%u ok=%u fail=%u success=%.2f%% shown_ok=%zu shown_fail=%u\n",
        tried, ok_n, fail_n, ok_pct, ok_res.size(), shown_fail);
    note_result(tried > 0u, "ran obstacle trials");
    note_result(ok_n > 0u, "at least one circum walk reached");

    WhiteboardMng::terminate();
    std::printf("=======================================================\n");
    std::printf(" PATH WALK OBSTACLE: FAILURES %d/%d\n", total_test_fails, total_tests_run);
    std::printf("=======================================================\n");
    return total_test_fails;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
