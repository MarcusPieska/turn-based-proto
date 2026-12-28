//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "p1_make_map.h"

#include "p1_adj_grassland_loess_tiles.h"
#include "p1_adj_coast_fertility.h"
#include "p1_adj_ensure_adj_rules.h"
#include "p1_adj_ensure_coasts.h"
#include "p1_adj_ensure_mtn_foothills.h"
#include "p1_adj_ensure_river_valleys.h"
#include "p1_adj_ensure_seas.h"
#include "p1_adj_land_altitude.h"
#include "p1_adj_outline_fill.h"
#include "p1_gen_shaped_outline.h"
#include "p1_adj_coastal_mtn_rivers.h"
#include "p1_adj_delta_swamps.h"
#include "p1_adj_river_inlets.h"
#include "p1_adj_river_lakes.h"
#include "p1_gen_climate.h"
#include "p1_adj_desert_river_cull_mix.h"
#include "p1_gen_distance_to_river.h"
#include "p1_gen_land_depth.h"
#include "p1_gen_loess_boost.h"
#include "p1_gen_nearness_to_mtn.h"
#include "p1_gen_nearness_to_watershed_mtn.h"
#include "p1_gen_noise_perlin.h"
#include "p1_gen_cont_outlines.h"
#include "p1_gen_rich_coast_fertility.h"
#include "p1_gen_rain_orographic.h"
#include "p1_gen_river_lines.h"
#include "p1_gen_river_dist.h"
#include "p1_gen_ocean_index.h"
#include "p1_gen_river_network.h"
#include "p1_gen_river_dynamic_pts.h"
#include "p1_gen_river_prob.h"
#include "p1_gen_river_pts.h"
#include "p1_gen_river_sectors.h"
#include "p1_gen_river_sect_adj.h"
#include "p1_gen_coastal_mtn_limits.h"
#include "p1_gen_coastal_protrusion.h"
#include "p1_gen_forest_overlay.h"
#include "p1_map_summary_view.h"
#include "p1_proc_distributed_coastal_points.h"
#include "p1_wb_util.h"
#include "p1_gen_watershed_mountains.h"
#include "p1_gen_watershed_mountain_line_sets.h"
#include "p1_gen_wind_pattern_adv.h"
#include "map_terrain_data.h"
#include "game_map_defs.h"
#include "p1_tester_cli.h"
#include "p1_tester_util.h"
#include "r1_gen_std_res_dist.h"
#include "r1_gen_empty_resource_overlay.h"
#include "res_statics.h"
#include "runtime_statics.h"

#include <cstdio>
#include <ctime>
#include <cstring>

//================================================================================================================================
//=> - Private timing helpers -
//================================================================================================================================

#ifdef P1_ENABLE_TIMING

static void p1_mk_print_time (cstr step, double sec) {
    if (p1_tester_batch_export()) {
        return;
    }
    char lbl[128];
    std::snprintf(lbl, sizeof(lbl), "P1_MakeMap %s ", step);
    const size_t ll = std::strlen(lbl);
    const size_t col_wb = 44;
    const size_t col_time = 58;
    std::printf("%s", lbl);
    for (size_t p = ll; p < col_wb; ++p) {
        std::printf("-");
    }
    std::printf(" %03u / %03u", WhiteboardMng::slot_use(), WhiteboardMng::slab_n());
    for (size_t p = col_wb + 10; p < col_time; ++p) {
        std::printf("-");
    }
    const double ms = sec * 1000.0;
    if (ms < 1000.0) {
        std::printf(" %.2f ms\n", ms);
    } else {
        std::printf(" %.2f s\n", sec);
    }
}

struct P1_MkTimer {
    clock_t m_t0;
    cstr m_name;
    P1_MkTimer (cstr name) : m_t0(clock()), m_name(name) {}
    ~P1_MkTimer () {
        const clock_t t1 = clock();
        const double sec = static_cast<double>(t1 - m_t0) / static_cast<double>(CLOCKS_PER_SEC);
        p1_mk_print_time(m_name, sec);
    }
};

#define P1_MK_TIME(step) P1_MkTimer _p1_mk_t_##__LINE__(step)

#else

#define P1_MK_TIME(step)

#endif

static bool copy_u8_own (u8** dst, const u8* src, u32 n) {
    if (dst == nullptr) {
        return false;
    }
    delete[] *dst;
    *dst = nullptr;
    if (src == nullptr || n == 0u) {
        return false;
    }
    *dst = new u8[n];
    if (*dst == nullptr) {
        return false;
    }
    std::memcpy(*dst, src, static_cast<size_t>(n));
    return true;
}

static bool copy_u16_own (u16** dst, const u16* src, u32 n) {
    if (dst == nullptr) {
        return false;
    }
    delete[] *dst;
    *dst = nullptr;
    if (src == nullptr || n == 0u) {
        return false;
    }
    *dst = new u16[n];
    if (*dst == nullptr) {
        return false;
    }
    std::memcpy(*dst, src, static_cast<size_t>(n) * sizeof(u16));
    return true;
}

static void free_mk_early (u8* terrain, u8* river, u16* wshed, P1_TileFlags* flags) {
    delete[] flags;
    delete[] wshed;
    delete[] river;
    delete[] terrain;
}

static void raise_sunk_ocean_to_sea (
    u8* ter,
    const u8* clip,
    const u8* keep,
    const f32* rough,
    u32 n,
    u8 top_pct) 
{
    if (ter == nullptr || clip == nullptr || keep == nullptr || rough == nullptr || n == 0u) {
        return;
    }
    u8 pct = top_pct;
    if (pct == 0u) {
        pct = 40u;
    }
    if (pct > 100u) {
        pct = 100u;
    }
    u32 cand_n = 0;
    f32 vmin = 0.f;
    f32 vmax = 0.f;
    bool have = false;
    for (u32 i = 0; i < n; ++i) {
        if (clip[i] == 0 || keep[i] != 0 || ter[i] != TERR_OCEAN[0]) {
            continue;
        }
        const f32 v = rough[i];
        if (!have) {
            vmin = v;
            vmax = v;
            have = true;
        } else {
            if (v < vmin) {
                vmin = v;
            }
            if (v > vmax) {
                vmax = v;
            }
        }
        cand_n++;
    }
    if (cand_n == 0u || !have) {
        return;
    }
    f32 denom = vmax - vmin;
    if (denom < 1e-12f) {
        denom = 1.f;
    }
    static const u32 k_buck_n = 100u;
    u32 buck[k_buck_n];
    std::memset(buck, 0, sizeof(buck));
    for (u32 i = 0; i < n; ++i) {
        if (clip[i] == 0 || keep[i] != 0 || ter[i] != TERR_OCEAN[0]) {
            continue;
        }
        f32 t = (rough[i] - vmin) / denom;
        if (t < 0.f) {
            t = 0.f;
        }
        if (t > 1.f) {
            t = 1.f;
        }
        u32 b = static_cast<u32>(t * static_cast<f32>(k_buck_n));
        if (b >= k_buck_n) {
            b = k_buck_n - 1u;
        }
        buck[b]++;
    }
    const u32 want = (cand_n * static_cast<u32>(pct) + 50u) / 100u;
    u32 cum = 0;
    u32 cut_b = 0u;
    for (u32 bi = k_buck_n; bi > 0u;) {
        --bi;
        cum += buck[bi];
        if (cum >= want) {
            cut_b = bi;
            break;
        }
    }
    for (u32 i = 0; i < n; ++i) {
        if (clip[i] == 0 || keep[i] != 0 || ter[i] != TERR_OCEAN[0]) {
            continue;
        }
        f32 t = (rough[i] - vmin) / denom;
        if (t < 0.f) {
            t = 0.f;
        }
        if (t > 1.f) {
            t = 1.f;
        }
        u32 b = static_cast<u32>(t * static_cast<f32>(k_buck_n));
        if (b >= k_buck_n) {
            b = k_buck_n - 1u;
        }
        if (b < cut_b) {
            continue;
        }
        ter[i] = TERR_SEA[0];
    }
}

static bool is_sea_wat (u8 t) {
    return t == TERR_OCEAN[0] || t == TERR_SEA[0] || t == TERR_COASTAL[0];
}

static bool sea_at (const u8* ter, u16 w, u16 h, i32 x, i32 y) {
    if (ter == nullptr) {
        return false;
    }
    if (x < 0 || y < 0 || static_cast<u32>(x) >= static_cast<u32>(w) || static_cast<u32>(y) >= static_cast<u32>(h)) {
        return false;
    }
    const u32 i = static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x);
    return is_sea_wat(ter[i]);
}

static bool save_mouth_pts (
    const P1_Gen_RiverPtsRslt& pts,
    const P1_Gen_RiverNetworkRslt& net,
    u16** mx,
    u16** my,
    u16* mn) 
{
    if (mx == nullptr || my == nullptr || mn == nullptr || net.m_downstream == nullptr || !pts.m_que.ok()) {
        return false;
    }
    *mx = nullptr;
    *my = nullptr;
    *mn = 0;
    u16 n = 0;
    for (u16 si = 0; si < net.m_sector_n; ++si) {
        if (net.m_downstream[si] == static_cast<u16>(P1_RIVER_DOWN_MOUTH) && si < pts.m_n) {
            ++n;
        }
    }
    if (n == 0u) {
        return true;
    }
    *mx = new u16[n];
    *my = new u16[n];
    if (*mx == nullptr || *my == nullptr) {
        delete[] *mx;
        delete[] *my;
        *mx = nullptr;
        *my = nullptr;
        return false;
    }
    u16 k = 0;
    for (u16 si = 0; si < net.m_sector_n; ++si) {
        if (net.m_downstream[si] != static_cast<u16>(P1_RIVER_DOWN_MOUTH) || si >= pts.m_n) {
            continue;
        }
        (*mx)[k] = pts.m_que.x_at(si);
        (*my)[k] = pts.m_que.y_at(si);
        ++k;
    }
    *mn = n;
    return true;
}

static bool save_cmr_pts (const P1_Adj_CoastalMtnRivers& cmr, u16** mx, u16** my, u16* mn) {
    if (mx == nullptr || my == nullptr || mn == nullptr) {
        return false;
    }
    *mx = nullptr;
    *my = nullptr;
    *mn = 0;
    const u32 n = cmr.cst_n();
    if (n == 0u) {
        return true;
    }
    if (n > 65535u) {
        return false;
    }
    *mx = new u16[n];
    *my = new u16[n];
    if (*mx == nullptr || *my == nullptr) {
        delete[] *mx;
        delete[] *my;
        *mx = nullptr;
        *my = nullptr;
        return false;
    }
    for (u32 i = 0; i < n; ++i) {
        (*mx)[i] = cmr.cst_x(i);
        (*my)[i] = cmr.cst_y(i);
    }
    *mn = static_cast<u16>(n);
    return true;
}

static void hook_ocean_mouths (u8* river, const u8* terrain, u16 w, u16 h, const u16* mx, const u16* my, u16 mn) {
    static const i32 k_dx4[4] = {-1, 1, 0, 0};
    static const i32 k_dy4[4] = {0, 0, -1, 1};
    if (river == nullptr || terrain == nullptr || mn == 0u || mx == nullptr || my == nullptr) {
        return;
    }
    Whiteboard_2B wb_vis("P1_MakeMap", "mouth_vis", 0u);
    if (!wb_vis.ok()) {
        return;
    }
    WB_QueXY que;
    if (!que.ok()) {
        return;
    }
    u16* vis = wb_vis.get_iter_ptr();
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    for (u32 i = 0; i < n; ++i) {
        vis[i] = 0;
    }
    u16 tag = 1;
    for (u16 si = 0; si < mn; ++si) {
        const i32 sx0 = static_cast<i32>(mx[si]);
        const i32 sy0 = static_cast<i32>(my[si]);
        if (sx0 < 0 || sy0 < 0 || static_cast<u32>(sx0) >= static_cast<u32>(w) || static_cast<u32>(sy0) >= static_cast<u32>(h)) {
            continue;
        }
        que.clear();
        i32 best_d = 0x7FFFFFFF;
        i32 bx = -1;
        i32 by = -1;
        for (i32 dy = -16; dy <= 16; ++dy) {
            for (i32 dx = -16; dx <= 16; ++dx) {
                const i32 sx = sx0 + dx;
                const i32 sy = sy0 + dy;
                if (sx < 0 || sy < 0 || static_cast<u32>(sx) >= static_cast<u32>(w)
                    || static_cast<u32>(sy) >= static_cast<u32>(h)) {
                    continue;
                }
                const u32 sidx = static_cast<u32>(sy) * static_cast<u32>(w) + static_cast<u32>(sx);
                if (river[sidx] == 0) {
                    continue;
                }
                const i32 d = dx * dx + dy * dy;
                if (d < best_d) {
                    best_d = d;
                    bx = sx;
                    by = sy;
                }
            }
        }
        if (bx >= 0) {
            const u32 sidx = static_cast<u32>(by) * static_cast<u32>(w) + static_cast<u32>(bx);
            vis[sidx] = tag;
            if (!que.push(static_cast<u16>(bx), static_cast<u16>(by))) {
                return;
            }
        }
        bool have = false;
        i32 hx = -1;
        i32 hy = -1;
        while (que.count() > 0 && !have) {
            const u16 px = que.x_at(0);
            const u16 py = que.y_at(0);
            que.drop(1);
            for (i32 k = 0; k < 4; ++k) {
                const i32 nx = static_cast<i32>(px) + k_dx4[k];
                const i32 ny = static_cast<i32>(py) + k_dy4[k];
                if (nx < 0 || ny < 0 || static_cast<u32>(nx) >= static_cast<u32>(w)
                    || static_cast<u32>(ny) >= static_cast<u32>(h)) {
                    continue;
                }
                const u32 ni = static_cast<u32>(ny) * static_cast<u32>(w) + static_cast<u32>(nx);
                if (sea_at(terrain, w, h, nx, ny)) {
                    if (river[ni] != 0) {
                        have = true;
                        break;
                    }
                    if (hx < 0) {
                        hx = nx;
                        hy = ny;
                    }
                    continue;
                }
                if (river[ni] == 0 || vis[ni] == tag) {
                    continue;
                }
                vis[ni] = tag;
                if (!que.push(static_cast<u16>(nx), static_cast<u16>(ny))) {
                    return;
                }
            }
        }
        if (!have && hx >= 0) {
            river[static_cast<u32>(hy) * static_cast<u32>(w) + static_cast<u32>(hx)] = 1;
        }
        if (tag == 0xFFFFu) {
            for (u32 i = 0; i < n; ++i) {
                vis[i] = 0;
            }
            tag = 1;
        } else {
            ++tag;
        }
    }
}

static u8 mtn4_n (const u8* terrain, u16 w, u16 h, u16 x, u16 y) {
    static const i32 k_dx4[4] = {-1, 1, 0, 0};
    static const i32 k_dy4[4] = {0, 0, -1, 1};
    u8 n = 0;
    for (i32 k = 0; k < 4; ++k) {
        const i32 nx = static_cast<i32>(x) + k_dx4[k];
        const i32 ny = static_cast<i32>(y) + k_dy4[k];
        if (nx < 0 || ny < 0 || static_cast<u32>(nx) >= static_cast<u32>(w) || static_cast<u32>(ny) >= static_cast<u32>(h)) {
            continue;
        }
        const u32 j = static_cast<u32>(ny) * static_cast<u32>(w) + static_cast<u32>(nx);
        if (terrain[j] == TERR_MOUNTAINS[0]) {
            ++n;
        }
    }
    return n;
}

static void forest_new_mtn_hills (u8* overlay, const u8* terrain, const u8* climate, const u8* ter_pre, u16 w, u16 h, u32 seed) {
    if (overlay == nullptr || terrain == nullptr || climate == nullptr || ter_pre == nullptr) {
        return;
    }
    u32 rng = seed ^ 0x2C91E4B7u;
    if (rng == 0u) {
        rng = 1u;
    }
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    for (u32 i = 0; i < n; ++i) {
        if (terrain[i] != TERR_HILLS[0] || climate[i] == CLIMATE_DESERT || overlay[i] != OV_NONE[0]) {
            continue;
        }
        const u16 x = static_cast<u16>(i % static_cast<u32>(w));
        const u16 y = static_cast<u16>(i / static_cast<u32>(w));
        const u8 nm = mtn4_n(terrain, w, h, x, y);
        if (nm > 1u) {
            overlay[i] = OV_FOREST[0];
        } else if (nm == 1u && ter_pre[i] != TERR_HILLS[0]) {
            rng = rng * 1664525u + 1013904223u;
            if ((rng % 3u) != 0u) {
                overlay[i] = OV_FOREST[0];
            }
        }
    }
}

//================================================================================================================================
//=> - Map-gen statics session -
//================================================================================================================================

static const RuntimeStatics* g_p1_inj_statics = nullptr;

void p1_map_gen_set_statics (const RuntimeStatics* statics) {
    g_p1_inj_statics = statics;
}

static bool p1_rt_statics_ok () {
    if (g_p1_inj_statics != nullptr) {
        return true;
    }
    return ResStatics::is_ready();
}

static const RuntimeStatics& p1_rt_statics () {
    if (g_p1_inj_statics != nullptr) {
        return *g_p1_inj_statics;
    }
    return ResStatics::shared();
}

bool p1_map_gen_init (const RuntimeStatics* statics) {
    if (statics != nullptr) {
        p1_map_gen_set_statics(statics);
        return true;
    }
    p1_map_gen_set_statics(nullptr);
    return ResStatics::ensure_loaded(G_RT_LIB, G_RT_DATA);
}

//================================================================================================================================
//=> - P1_MakeMap -
//================================================================================================================================

P1_MakeMap::P1_MakeMap (const P1_RunPrm& prm, const MapConfig& cfg) :
    m_prm(prm),
    m_cfg(cfg),
    m_mp(p1_make_map_prm_from_cfg(cfg)),
    m_valid_generation(false) {
    m_rslt.m_w = 0;
    m_rslt.m_h = 0;
    m_rslt.m_terrain = nullptr;
    m_rslt.m_climate = nullptr;
    m_rslt.m_rivers = nullptr;
    m_rslt.m_wshed = nullptr;
    m_rslt.m_wind_dir = nullptr;
    m_rslt.m_wind_str = nullptr;
    m_rslt.m_loess = nullptr;
    m_rslt.m_rain = nullptr;
    m_rslt.m_near_mtn = nullptr;
    m_rslt.m_overlay = nullptr;
    m_rslt.m_resources = nullptr;
    m_rslt.m_flags = nullptr;
}

P1_MakeMap::P1_MakeMap (const P1_RunPrm& prm, const MapConfig& cfg, const P1_MakeMapPrm& mp) :
    m_prm(prm),
    m_cfg(cfg),
    m_mp(mp),
    m_valid_generation(false) {
    m_rslt.m_w = 0;
    m_rslt.m_h = 0;
    m_rslt.m_terrain = nullptr;
    m_rslt.m_climate = nullptr;
    m_rslt.m_rivers = nullptr;
    m_rslt.m_wshed = nullptr;
    m_rslt.m_wind_dir = nullptr;
    m_rslt.m_wind_str = nullptr;
    m_rslt.m_loess = nullptr;
    m_rslt.m_rain = nullptr;
    m_rslt.m_near_mtn = nullptr;
    m_rslt.m_overlay = nullptr;
    m_rslt.m_resources = nullptr;
    m_rslt.m_flags = nullptr;
}

P1_MakeMap::~P1_MakeMap () {
    free_rslt(&m_rslt);
}

void P1_MakeMap::free_rslt (P1_MakeMapRslt* rslt) {
    if (rslt == nullptr) {
        return;
    }
    delete[] rslt->m_terrain;
    delete[] rslt->m_climate;
    delete[] rslt->m_rivers;
    delete[] rslt->m_wshed;
    delete[] rslt->m_wind_dir;
    delete[] rslt->m_wind_str;
    delete[] rslt->m_loess;
    delete[] rslt->m_rain;
    delete[] rslt->m_near_mtn;
    delete[] rslt->m_overlay;
    delete[] rslt->m_resources;
    delete[] rslt->m_flags;
    rslt->m_terrain = nullptr;
    rslt->m_climate = nullptr;
    rslt->m_rivers = nullptr;
    rslt->m_wshed = nullptr;
    rslt->m_wind_dir = nullptr;
    rslt->m_wind_str = nullptr;
    rslt->m_loess = nullptr;
    rslt->m_rain = nullptr;
    rslt->m_near_mtn = nullptr;
    rslt->m_overlay = nullptr;
    rslt->m_resources = nullptr;
    rslt->m_flags = nullptr;
    rslt->m_w = 0;
    rslt->m_h = 0;
}

bool P1_MakeMap::copy_rslt (P1_MakeMapRslt* dst, const P1_MakeMapRslt& src) {
    if (dst == nullptr || src.m_w == 0 || src.m_h == 0) {
        return false;
    }
    const u32 npx = static_cast<u32>(src.m_w) * static_cast<u32>(src.m_h);
    free_rslt(dst);
    if (!copy_u8_own(&dst->m_terrain, src.m_terrain, npx) || !copy_u8_own(&dst->m_rivers, src.m_rivers, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_wshed != nullptr && !copy_u16_own(&dst->m_wshed, src.m_wshed, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_climate != nullptr && !copy_u8_own(&dst->m_climate, src.m_climate, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_wind_dir != nullptr && !copy_u8_own(&dst->m_wind_dir, src.m_wind_dir, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_wind_str != nullptr && !copy_u8_own(&dst->m_wind_str, src.m_wind_str, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_loess != nullptr && !copy_u8_own(&dst->m_loess, src.m_loess, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_rain != nullptr && !copy_u8_own(&dst->m_rain, src.m_rain, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_near_mtn != nullptr && !copy_u8_own(&dst->m_near_mtn, src.m_near_mtn, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_overlay != nullptr && !copy_u8_own(&dst->m_overlay, src.m_overlay, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_resources != nullptr && !copy_u16_own(&dst->m_resources, src.m_resources, npx)) {
        free_rslt(dst);
        return false;
    }
    if (src.m_flags != nullptr) {
        dst->m_flags = new P1_TileFlags[npx];
        if (dst->m_flags == nullptr) {
            free_rslt(dst);
            return false;
        }
        std::memcpy(dst->m_flags, src.m_flags, static_cast<size_t>(npx) * sizeof(P1_TileFlags));
    }
    dst->m_w = src.m_w;
    dst->m_h = src.m_h;
    return true;
}

bool P1_MakeMap::generate (u16 last_step) {
    m_valid_generation = false;
    free_rslt(&m_rslt);
    if (!p1_run_prm_ok(m_prm)) {
        return false;
    }
    const u16 w = m_prm.m_w;
    const u16 h = m_prm.m_h;
    const u32 npx = static_cast<u32>(w) * static_cast<u32>(h);
    if (WhiteboardMng::tile_n() == 0u) {
        p1_wb_init(w, h);
    }
    u8* terrain = new u8[npx];
    if (terrain == nullptr) {
        return false;
    }
    P1_TileFlags* flags = new P1_TileFlags[npx];
    if (flags == nullptr) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    std::memset(flags, 0, static_cast<size_t>(npx) * sizeof(P1_TileFlags));
    u8* river = nullptr;
    u16* wshed = nullptr;
    u8* climate_copy = nullptr;
    u16* mouth_x = nullptr;
    u16* mouth_y = nullptr;
    u16 mouth_n = 0;
    u16* cmr_x = nullptr;
    u16* cmr_y = nullptr;
    u16 cmr_n = 0;
    bool ok = true;
    f32* perlin_f32 = nullptr;
    {
        const u8* noise = nullptr;
        const u8* ov = nullptr;
        const u16* land_depth = nullptr;
        P1_Gen_NoisePerlin noise_gen(m_prm);
        MapArrayOverlay ov_map;
        P1_Gen_LandDepth depth_gen(m_prm);
        P1_Gen_DistanceToRiver dist_gen(m_prm);
        P1_Gen_NearnessToWatershedMtn near_gen(m_prm);
        P1_Gen_RiverLines lin_gen(m_prm);
        P1_Gen_RiverNetwork net_gen(m_prm);
        const P1_Gen_NoisePerlinPrm nprm = p1_gen_noise_perlin_prm_from_cfg(m_cfg, w, h);
        perlin_f32 = new f32[npx];
        if (perlin_f32 == nullptr) {
            free_mk_early(terrain, nullptr, nullptr, flags);
            return false;
        }
    {
        P1_MK_TIME("03 noise_perlin");
        ok = noise_gen.generate_with_combo(m_prm.m_seed, nprm, perlin_f32) && noise_gen.is_valid();
        if (ok) {
            noise = noise_gen.result().m_ov.data();
            ok = noise != nullptr;
        }
    }
    if (!ok) {
        delete[] perlin_f32;
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("01 cont_outline");
        ok = p1_gen_step01_ov(m_prm, &ov_map);
        if (ok) {
            ov = ov_map.data();
            ok = ov != nullptr && ov_map.width() == w && ov_map.height() == h;
        }
    }
    if (!ok) {
        delete[] perlin_f32;
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("04 land_depth");
        ok = depth_gen.generate(ov, w, h) && depth_gen.is_valid();
        if (ok) {
            land_depth = depth_gen.result().m_dist.data();
            ok = land_depth != nullptr;
        }
    }
    if (!ok) {
        delete[] perlin_f32;
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("02 outline_fill");
        P1_Adj_OutlineFill fill(m_prm);
        ok = fill.adjust(terrain, w, h, ov) && fill.is_valid();
    }
    if (!ok) {
        delete[] perlin_f32;
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        const u32 npx_sh = static_cast<u32>(w) * static_cast<u32>(h);
        u8* near_ter = new u8[npx_sh];
        u8* far_ter = new u8[npx_sh];
        if (near_ter == nullptr || far_ter == nullptr) {
            delete[] far_ter;
            delete[] near_ter;
            delete[] perlin_f32;
            free_mk_early(terrain, nullptr, nullptr, flags);
            return false;
        }
        std::memcpy(near_ter, terrain, static_cast<size_t>(npx_sh));
        std::memcpy(far_ter, terrain, static_cast<size_t>(npx_sh));
        P1_Gen_ShapedOutline shaped(m_prm);
        shaped.bind_perlin_field(perlin_f32, w, h);
        {
            P1_MK_TIME("05 shaped_outline_near");
            ok = shaped.generate_layer(near_ter, w, h, ov, land_depth, m_mp.m_shaped.m_radial_near, m_mp.m_shaped.m_shelf_near)
                && shaped.is_valid();
        }
        if (!ok) {
            delete[] far_ter;
            delete[] near_ter;
            delete[] perlin_f32;
            free_mk_early(terrain, nullptr, nullptr, flags);
            return false;
        }
        {
            P1_MK_TIME("06 shaped_outline_far");
            ok = shaped.generate_layer(far_ter, w, h, ov, land_depth, m_mp.m_shaped.m_radial_far, m_mp.m_shaped.m_shelf_far)
                && shaped.is_valid();
        }
        if (!ok) {
            delete[] far_ter;
            delete[] near_ter;
            delete[] perlin_f32;
            free_mk_early(terrain, nullptr, nullptr, flags);
            return false;
        }
        {
            P1_MK_TIME("07 shaped_outline_merge");
            ok = shaped.merge_layers(terrain, w, h, ov, land_depth, near_ter, far_ter)
                && shaped.is_valid();
        }
        delete[] far_ter;
        delete[] near_ter;
    }
    if (!ok) {
        delete[] perlin_f32;
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_CoastPtTrip trips[16];
        u32 trips_n = 0u;
        {
            P1_MK_TIME("70 coastal_points");
            P1_Proc_DistributedCoastalPoints pts_proc(m_prm);
            trips_n = pts_proc.generate(terrain, w, h, trips, 16u);
            ok = trips_n > 0u;
        }
        if (!ok) {
            delete[] perlin_f32;
            free_mk_early(terrain, nullptr, nullptr, flags);
            return false;
        }
        {
            P1_MK_TIME("71 coastal_protrusion");
            P1_Gen_CoastalProtrusion prot(m_prm);
            ok = prot.generate(terrain, perlin_f32, w, h, trips, trips_n) && prot.is_valid();
            if (ok) {
                const u8* keep = prot.result().m_ov.data();
                const u8* clip = prot.result().m_clip.data();
                ok = keep != nullptr && clip != nullptr;
                if (ok) {
                    for (u32 i = 0; i < npx; ++i) {
                        if (keep[i] == 0 || !overlay_is_water_terr(terrain[i])) {
                            continue;
                        }
                        terrain[i] = TERR_PLAINS[0];
                        flags[i].island_chain = 1u;
                    }
                    raise_sunk_ocean_to_sea(terrain, clip, keep, perlin_f32, npx, 40u);
                }
            }
        }
    }
    delete[] perlin_f32;
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    P1_Gen_RiverProb prob_gen(m_prm);
    P1_Gen_RiverDynamicPts pts_gen(m_prm);
    P1_Gen_OceanIndex ocn_gen(m_prm);
    P1_Gen_RiverSectors sec_gen(m_prm);
    P1_Gen_RiverSectAdj adj_gen(m_prm);
    P1_Gen_CoastalMtnLimits coast_lim(m_prm);
    {
        P1_MK_TIME("08 river_prob");
        ok = prob_gen.generate(terrain, w, h) && prob_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("09 ocean_index");
        ok = ocn_gen.generate(terrain, w, h) && ocn_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    const P1_OceanIndexRef ocn_ref = p1_ocean_ref_from_rslt(ocn_gen.result());
    {
        P1_MK_TIME("10 river_pts");
        ok = pts_gen.generate(terrain, w, h, prob_gen.result(), ocn_ref) && pts_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("11 river_sectors");
        ok = sec_gen.generate(terrain, w, h, pts_gen.result(), ocn_ref) && sec_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("12 river_sect_adj");
        ok = adj_gen.generate(sec_gen.result()) && adj_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("13 coastal_mtn_limits");
        ok = coast_lim.generate(terrain, w, h, sec_gen.result(), adj_gen.result()) && coast_lim.is_valid();
        if (ok) {
            const u8* lim = coast_lim.result().m_limit_ov.data();
            if (lim == nullptr) {
                ok = false;
            } else {
                for (u32 i = 0; i < npx; ++i) {
                    if (lim[i] == static_cast<u8>(P1_COASTAL_MTN_OV_SEL)) {
                        flags[i].defensible_mtn = 1u;
                    }
                }
            }
        }
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    {
        P1_MK_TIME("14 river_network");
        ok = net_gen.generate(terrain, w, h, pts_gen.result(), sec_gen.result(), adj_gen.result(), coast_lim.result(), ocn_ref) && net_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    wshed = new u16[npx];
    if (wshed == nullptr) {
        free_mk_early(terrain, nullptr, nullptr, flags);
        return false;
    }
    std::memcpy(wshed, net_gen.result().m_ov, static_cast<size_t>(npx) * sizeof(u16));
    {
        P1_MK_TIME("15 river_lines");
        ok = lin_gen.generate(terrain, w, h, const_cast<P1_Gen_RiverPtsRslt&>(pts_gen.result()), sec_gen.result(), net_gen.result(), ocn_ref)
            && lin_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, nullptr, wshed, flags);
        return false;
    }
    river = new u8[npx];
    if (river == nullptr) {
        free_mk_early(terrain, nullptr, wshed, flags);
        return false;
    }
    std::memcpy(river, lin_gen.result().m_ov, static_cast<size_t>(npx));
    {
        P1_MK_TIME("16 coastal_mtn_rivers");
        P1_Adj_CoastalMtnRivers cmr(m_prm);
        ok = cmr.adjust(terrain, w, h, river, sec_gen.result(), coast_lim.result()) && cmr.is_valid();
        if (ok && (last_step > k_p1_step_foothills || last_step == k_p1_step_seed_export)) {
            ok = save_cmr_pts(cmr, &cmr_x, &cmr_y, &cmr_n);
        }
    }
    if (!ok) {
        delete[] cmr_x;
        delete[] cmr_y;
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("17 river_lakes");
        P1_Adj_RiverLakes lakes(m_prm);
        ok = lakes.adjust(terrain, w, h, river) && lakes.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("18 river_inlets");
        P1_Adj_RiverInlets inlets(m_prm);
        ok = inlets.adjust(terrain, w, h, river, wshed) && inlets.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    u8* dist_riv = nullptr;
    {
        P1_MK_TIME("19 distance_to_river");
        ok = dist_gen.generate(terrain, w, h, river) && dist_gen.is_valid();
        if (ok) {
            dist_riv = const_cast<u8*>(dist_gen.result().m_ov.data());
            ok = dist_riv != nullptr;
        }
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    const u8* near_mtn = nullptr;
    P1_Gen_WatershedMountains border_gen(m_prm);
    P1_Gen_WatershedMountainLineSets line_gen(m_prm);
    {
        P1_MK_TIME("19 watershed_mountains");
        ok = border_gen.generate(terrain, w, h, net_gen.result(), pts_gen.result(), noise) && border_gen.is_valid();
        if (ok) {
            const u16* bov = border_gen.result().m_ov;
            if (bov == nullptr) {
                ok = false;
            } else {
                for (u32 i = 0; i < npx; ++i) {
                    if (bov[i] != 0u) {
                        flags[i].watershed_lim = 1u;
                    }
                }
            }
        }
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("19 watershed_mountain_line_sets");
        ok = line_gen.generate(border_gen.result()) && line_gen.is_valid();
        if (ok) {
            const u16* lov = line_gen.result().m_ov;
            if (lov == nullptr) {
                ok = false;
            } else {
                for (u32 i = 0; i < npx; ++i) {
                    if (lov[i] != 0u) {
                        flags[i].defensible_mtn = 1u;
                    }
                }
            }
        }
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("22 nearness_watershed_mtn");
        ok = near_gen.generate(terrain, w, h, line_gen.result(), coast_lim.result()) && near_gen.is_valid();
        if (ok) {
            near_mtn = near_gen.result().m_ov.data();
            ok = near_mtn != nullptr;
        }
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("23 land_altitude");
        P1_Adj_LandAltitude alt_gen(m_prm, m_mp.m_lap);
        ok = alt_gen.adjust(terrain, w, h, noise, dist_riv, near_mtn) && alt_gen.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("23 ensure_coasts");
        P1_Adj_EnsureCoasts coasts(m_prm);
        ok = coasts.adjust(terrain, w, h) && coasts.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("24 ensure_seas");
        P1_Adj_EnsureSeas seas(m_prm);
        ok = seas.adjust(terrain, w, h) && seas.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("25 ensure_river_valleys");
        P1_Gen_RiverDist riv_dist_gen(m_prm);
        ok = riv_dist_gen.generate(terrain, w, h, river, sec_gen.result(), net_gen.result())
            && riv_dist_gen.is_valid();
        const u16* dist_dn = nullptr;
        if (ok) {
            dist_dn = riv_dist_gen.result().m_dn.data();
            ok = dist_dn != nullptr;
        }
        P1_Adj_EnsureRiverValleys valleys(m_prm);
        if (ok) {
            ok = valleys.adjust(terrain, w, h, river, dist_dn) && valleys.is_valid();
        }
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    {
        P1_MK_TIME("26 ensure_mtn_foothills");
        P1_Adj_EnsureMtnFoothills foothills(m_prm);
        ok = foothills.adjust(terrain, w, h) && foothills.is_valid();
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    if (last_step > k_p1_step_foothills || last_step == k_p1_step_seed_export) {
        ok = save_mouth_pts(pts_gen.result(), net_gen.result(), &mouth_x, &mouth_y, &mouth_n);
    }
    if (!ok) {
        free_mk_early(terrain, river, wshed, flags);
        return false;
    }
    }
    m_rslt.m_w = w;
    m_rslt.m_h = h;
    m_rslt.m_terrain = terrain;
    m_rslt.m_rivers = river;
    m_rslt.m_wshed = wshed;
    m_rslt.m_flags = flags;
    if (last_step <= k_p1_step_foothills) {
        m_valid_generation = true;
        return true;
    }
    {
        P1_MK_TIME("34 nearness_mtn");
        P1_Gen_NearnessToMtnPrm near_sp = m_mp.m_near_mtn;
        if (near_sp.m_stop == 0) {
            near_sp.m_stop = p1_gen_nearness_to_mtn_stop_from_w(w);
        }
        P1_Gen_NearnessToMtn near_gen(m_prm, near_sp);
        ok = near_gen.generate(terrain, w, h) && near_gen.is_valid();
        if (ok) {
            const u8* nov = near_gen.result().m_ov.data();
            ok = nov != nullptr && copy_u8_own(&m_rslt.m_near_mtn, nov, npx);
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step == k_p1_step_near_mtn) {
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_wind) {
        P1_MK_TIME("27 wind_pattern_adv");
        P1_Gen_WindPatternAdv wind_gen(m_prm, m_mp.m_wind);
        ok = wind_gen.generate(terrain, w, h) && wind_gen.is_valid();
        if (ok) {
            const u8* wdir = wind_gen.result().m_dir.data();
            const u8* wstr = wind_gen.result().m_str.data();
            ok = wdir != nullptr && wstr != nullptr
                && copy_u8_own(&m_rslt.m_wind_dir, wdir, npx)
                && copy_u8_own(&m_rslt.m_wind_str, wstr, npx);
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_wind) {
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_rain) {
        P1_MK_TIME("28 rain_orographic");
        P1_Gen_RainOrographic rain_gen(m_prm, m_mp.m_rain_finish, m_mp.m_slope_finish, m_mp.m_rain);
        ok = rain_gen.generate(terrain, m_rslt.m_wind_dir, m_rslt.m_wind_str, w, h) && rain_gen.is_valid();
        if (ok) {
            const u8* rov = rain_gen.result().m_rain.data();
            ok = rov != nullptr && copy_u8_own(&m_rslt.m_rain, rov, npx);
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_rain) {
        m_valid_generation = true;
        return true;
    }
    const u8* climate = nullptr;
    if (last_step >= k_p1_step_climate) {
        P1_MK_TIME("29 climate");
        P1_Gen_Climate climate_gen(m_prm, m_mp.m_climate);
        ok = climate_gen.generate(terrain, w, h, river, m_rslt.m_rain, m_rslt.m_near_mtn)
            && climate_gen.is_valid();
        if (ok) {
            climate = climate_gen.result().m_ov.data();
            const u8* hot = climate_gen.result().m_hot.data();
            ok = climate != nullptr && hot != nullptr;
            if (ok) {
                for (u32 i = 0; i < npx; ++i) {
                    if (hot[i] != 0) {
                        flags[i].hot_desert = 1u;
                    }
                }
            }
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_climate) {
        climate_copy = new u8[npx];
        if (climate_copy == nullptr) {
            free_rslt(&m_rslt);
            return false;
        }
        std::memcpy(climate_copy, climate, static_cast<size_t>(npx));
        m_rslt.m_climate = climate_copy;
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_desert_cull) {
        P1_MK_TIME("30 desert_river_cull");
        P1_Adj_DesertRiverCullMix cull_mix(m_prm);
        ok = cull_mix.adjust(river, w, h, terrain, climate, flags) && cull_mix.is_valid();
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_desert_cull) {
        climate_copy = new u8[npx];
        if (climate_copy == nullptr) {
            free_rslt(&m_rslt);
            return false;
        }
        std::memcpy(climate_copy, climate, static_cast<size_t>(npx));
        m_rslt.m_climate = climate_copy;
        m_valid_generation = true;
        return true;
    }
    climate_copy = new u8[npx];
    if (climate_copy == nullptr) {
        free_rslt(&m_rslt);
        return false;
    }
    std::memcpy(climate_copy, climate, static_cast<size_t>(npx));
    m_rslt.m_climate = climate_copy;
    if (last_step >= k_p1_step_loess) {
        P1_MK_TIME("31 loess_boost");
        P1_Gen_LoessBoost loess_gen(m_prm, m_mp.m_loess);
        ok = loess_gen.generate(climate_copy, m_rslt.m_wind_dir, m_rslt.m_wind_str, w, h) && loess_gen.is_valid();
        if (ok) {
            const u8* lov = loess_gen.result().m_ov.data();
            ok = lov != nullptr && copy_u8_own(&m_rslt.m_loess, lov, npx);
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_loess) {
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_grass_loess) {
        P1_MK_TIME("32 grassland_loess_tiles");
        P1_Adj_GrasslandLoessTiles grass_adj(m_prm, m_mp.m_grass_loess);
        ok = grass_adj.adjust(terrain, climate_copy, m_rslt.m_loess, m_rslt.m_rain, w, h) && grass_adj.is_valid();
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_grass_loess && last_step != k_p1_step_seed_export) {
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_rich_coast_fert || last_step == k_p1_step_seed_export) {
        P1_MK_TIME("35 rich_coast_fertility");
        P1_Gen_RichCoastFertility fert_gen(m_prm, m_mp.m_rich_coast);
        ok = fert_gen.generate(terrain, w, h) && fert_gen.is_valid();
        const u16* coast_fert = ok ? fert_gen.result().m_ov : nullptr;
        if (ok && (last_step >= k_p1_step_coast_fert_adj || last_step == k_p1_step_seed_export)) {
            P1_MK_TIME("36 coast_fertility_adj");
            P1_Adj_CoastFertility cf_adj(m_prm, m_mp.m_coast_fert);
            ok = coast_fert != nullptr
                && cf_adj.adjust(climate_copy, w, h, coast_fert) && cf_adj.is_valid();
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_coast_fert_adj && last_step != k_p1_step_seed_export) {
        m_valid_generation = true;
        return true;
    }
    u8* overlay = nullptr;
    if (last_step >= k_p1_step_forest_overlay || last_step == k_p1_step_seed_export) {
        overlay = new u8[npx];
        if (overlay == nullptr) {
            free_rslt(&m_rslt);
            return false;
        }
        for (u32 i = 0; i < npx; ++i) {
            overlay[i] = OV_NONE[0];
        }
        {
            P1_MK_TIME("39 forest_overlay");
            P1_Gen_ForestOverlay forest_gen(m_prm);
            ok = forest_gen.generate(terrain, climate_copy, overlay, w, h) && forest_gen.is_valid();
        }
    }
    if (!ok) {
        delete[] overlay;
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_forest_overlay && last_step != k_p1_step_seed_export) {
        m_rslt.m_overlay = overlay;
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_delta_swamps || last_step == k_p1_step_seed_export) {
        P1_MK_TIME("40 delta_swamps");
        P1_Adj_DeltaSwampsIn ds_in;
        ds_in.m_wshed = wshed;
        ds_in.m_terrain = terrain;
        ds_in.m_climate = climate_copy;
        ds_in.m_res_ov = overlay;
        ds_in.m_riv = river;
        P1_Adj_DeltaSwamps swamp_adj(m_prm, p1_adj_delta_swamps_prm_from_cfg(m_cfg));
        ok = swamp_adj.adjust(ds_in, w, h) && swamp_adj.is_valid();
    }
    if (!ok) {
        delete[] overlay;
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_delta_swamps && last_step != k_p1_step_seed_export) {
        m_rslt.m_overlay = overlay;
        m_valid_generation = true;
        return true;
    }
    m_rslt.m_overlay = overlay;
    u8* ter_pre = nullptr;
    if (last_step >= k_p1_step_ensure_adj || last_step == k_p1_step_seed_export) {
        ter_pre = new u8[npx];
        if (ter_pre == nullptr) {
            free_rslt(&m_rslt);
            return false;
        }
        std::memcpy(ter_pre, terrain, static_cast<size_t>(npx));
        P1_MK_TIME("41 ensure_adj_rules");
        P1_Adj_EnsureAdjRules adj_rules(m_prm);
        ok = adj_rules.adjust(terrain, climate_copy, river, w, h) && adj_rules.is_valid();
        if (ok) {
            forest_new_mtn_hills(overlay, terrain, climate_copy, ter_pre, w, h, m_prm.m_seed);
            hook_ocean_mouths(river, terrain, w, h, mouth_x, mouth_y, mouth_n);
            hook_ocean_mouths(river, terrain, w, h, cmr_x, cmr_y, cmr_n);
        }
        delete[] ter_pre;
        delete[] mouth_x;
        delete[] mouth_y;
        delete[] cmr_x;
        delete[] cmr_y;
        mouth_x = nullptr;
        mouth_y = nullptr;
        cmr_x = nullptr;
        cmr_y = nullptr;
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_ensure_adj && last_step != k_p1_step_seed_export) {
        m_valid_generation = true;
        return true;
    }
    if (last_step >= k_p1_step_resources || last_step == k_p1_step_seed_export) {
        P1_MK_TIME("42 resources");
        if (!p1_rt_statics_ok()) {
            ok = false;
        } else {
            ResPlcMapCtx ctx = {};
            ctx.m_w = w;
            ctx.m_h = h;
            ctx.m_terrain = terrain;
            ctx.m_climate = climate_copy;
            ctx.m_river = river;
            ctx.m_overlay = overlay;
            R1_Gen_StdResDist res_gen;
            ok = res_gen.generate(ctx, p1_rt_statics(), m_mp.m_res_base_n, m_prm.m_seed) && res_gen.is_valid();
            if (ok) {
                m_rslt.m_resources = res_gen.take_overlay();
            }
        }
    }
    if (!ok) {
        free_rslt(&m_rslt);
        return false;
    }
    if (last_step <= k_p1_step_resources && last_step != k_p1_step_seed_export) {
        m_valid_generation = true;
        return true;
    }
    m_valid_generation = true;
    if (last_step >= k_p1_step_seed_export) {
        P1_MK_TIME("34 seed_export");
        if (!save_seed_export()) {
            free_rslt(&m_rslt);
            m_valid_generation = false;
            return false;
        }
    }
    return true;
}

bool P1_MakeMap::is_valid () const {
    return m_valid_generation;
}

const P1_MakeMapRslt& P1_MakeMap::result () const {
    return m_rslt;
}

bool P1_MakeMap::save_terrain_ppm (cstr path) const {
    if (!m_valid_generation || path == nullptr || m_rslt.m_terrain == nullptr) {
        return false;
    }
    MapTerrainData map;
    if (!map.assign_copy(m_rslt.m_w, m_rslt.m_h, m_rslt.m_terrain)) {
        return false;
    }
    return map.save_terrain_ppm(path);
}

static bool save_rgb_ppm (cstr path, const u8* rgb, u16 wi, u16 hi) {
    if (path == nullptr || rgb == nullptr || wi == 0 || hi == 0) {
        return false;
    }
    std::FILE* fp = std::fopen(path, "wb");
    if (fp == nullptr) {
        return false;
    }
    std::fprintf(fp, "P6\n%u %u\n255\n", (unsigned)wi, (unsigned)hi);
    const size_t nbytes = static_cast<size_t>(wi) * static_cast<size_t>(hi) * 3u;
    const bool ok = std::fwrite(rgb, 1, nbytes, fp) == nbytes;
    std::fclose(fp);
    return ok;
}

bool P1_MakeMap::save_climate_ppm (cstr path) const {
    if (!m_valid_generation || path == nullptr || m_rslt.m_climate == nullptr) {
        return false;
    }
    const u16 w = m_rslt.m_w;
    const u16 h = m_rslt.m_h;
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* rgb = new u8[static_cast<size_t>(n) * 3u];
    if (rgb == nullptr) {
        return false;
    }
    for (u32 i = 0; i < n; ++i) {
        u8 r = 0;
        u8 g = 0;
        u8 b = 0;
        climate_to_rgb(m_rslt.m_climate[i], &r, &g, &b);
        rgb[i * 3u + 0] = r;
        rgb[i * 3u + 1] = g;
        rgb[i * 3u + 2] = b;
    }
    const bool ok = save_rgb_ppm(path, rgb, w, h);
    delete[] rgb;
    return ok;
}

bool P1_MakeMap::save_rivers_ppm (cstr path) const {
    if (!m_valid_generation || path == nullptr || m_rslt.m_rivers == nullptr) {
        return false;
    }
    const u16 w = m_rslt.m_w;
    const u16 h = m_rslt.m_h;
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* rgb = new u8[static_cast<size_t>(n) * 3u];
    if (rgb == nullptr) {
        return false;
    }
    for (u32 i = 0; i < n; ++i) {
        const u8 v = m_rslt.m_rivers[i] != 0 ? 255 : 0;
        rgb[i * 3u + 0] = v;
        rgb[i * 3u + 1] = v;
        rgb[i * 3u + 2] = v;
    }
    const bool ok = save_rgb_ppm(path, rgb, w, h);
    delete[] rgb;
    return ok;
}

bool P1_MakeMap::save_overlay_ppm (cstr path) const {
    if (!m_valid_generation || path == nullptr || m_rslt.m_overlay == nullptr || m_rslt.m_terrain == nullptr) {
        return false;
    }
    const u16 w = m_rslt.m_w;
    const u16 h = m_rslt.m_h;
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* rgb = new u8[static_cast<size_t>(n) * 3u];
    if (rgb == nullptr) {
        return false;
    }
    for (u32 i = 0; i < n; ++i) {
        u8 r = 0;
        u8 g = 0;
        u8 b = 0;
        overlay_viz_to_rgb(m_rslt.m_terrain[i], m_rslt.m_overlay[i], &r, &g, &b);
        rgb[i * 3u + 0] = r;
        rgb[i * 3u + 1] = g;
        rgb[i * 3u + 2] = b;
    }
    const bool ok = save_rgb_ppm(path, rgb, w, h);
    delete[] rgb;
    return ok;
}

bool P1_MakeMap::save_resources_ppm (cstr path) const {
    if (!m_valid_generation || path == nullptr || m_rslt.m_resources == nullptr || m_rslt.m_terrain == nullptr) {
        return false;
    }
    ResPlcMapCtx ctx = {};
    ctx.m_w = m_rslt.m_w;
    ctx.m_h = m_rslt.m_h;
    ctx.m_terrain = m_rslt.m_terrain;
    ctx.m_climate = m_rslt.m_climate;
    ctx.m_river = m_rslt.m_rivers;
    ctx.m_overlay = m_rslt.m_overlay;
    return R1_Gen_EmptyResourceOverlay::save_ppm(path, ctx, m_rslt.m_resources, m_rslt.m_w, m_rslt.m_h, 255u);
}

bool P1_MakeMap::save_flags_data_ppm (cstr path) const {
    if (!m_valid_generation || path == nullptr || m_rslt.m_flags == nullptr) {
        return false;
    }
    const u16 w = m_rslt.m_w;
    const u16 h = m_rslt.m_h;
    const u32 npx = static_cast<u32>(w) * static_cast<u32>(h);
    std::FILE* fp = std::fopen(path, "wb");
    if (fp == nullptr) {
        return false;
    }
    std::fprintf(fp, "P6\n%u %u\n255\n", static_cast<unsigned>(w), static_cast<unsigned>(h));
    for (u32 i = 0; i < npx; ++i) {
        u8 v = 0u;
        std::memcpy(&v, &m_rslt.m_flags[i], sizeof(u8));
        const u8 mark = (v == 0u) ? 0u : 255u;
        const u8 px[3] = {v, mark, mark};
        if (std::fwrite(px, 1, 3, fp) != 3) {
            std::fclose(fp);
            return false;
        }
    }
    std::fclose(fp);
    return true;
}

bool P1_MakeMap::save_flags_ppm (cstr dir) const {
    if (!m_valid_generation || dir == nullptr || m_rslt.m_flags == nullptr
        || m_rslt.m_terrain == nullptr || m_rslt.m_climate == nullptr) {
        return false;
    }
    if (!p1_ensure_dir(dir)) {
        return false;
    }
    const u16 w = m_rslt.m_w;
    const u16 h = m_rslt.m_h;
    const u32 npx = static_cast<u32>(w) * static_cast<u32>(h);
    Whiteboard_1B wb_mark("P1_MakeMap", "flag_mark", m_prm.m_seed);
    P1_WB_CHK(wb_mark);
    u8* mark = wb_mark.raw();
    const cstr names[4] = {"defensible_mtn", "watershed_lim", "island_chain", "hot_desert"};
    for (u32 fi = 0; fi < 4u; ++fi) {
        std::memset(mark, 0, static_cast<size_t>(npx));
        for (u32 i = 0; i < npx; ++i) {
            const bool on = (fi == 0u)
                ? (m_rslt.m_flags[i].defensible_mtn != 0u)
                : (fi == 1u)
                    ? (m_rslt.m_flags[i].watershed_lim != 0u)
                    : (fi == 2u)
                        ? (m_rslt.m_flags[i].island_chain != 0u)
                        : (m_rslt.m_flags[i].hot_desert != 0u);
            if (on) {
                mark[i] = 1;
            }
        }
        char path[320];
        std::snprintf(path, sizeof(path), "%s/%s.ppm", dir, names[fi]);
        if (!P1_MapSummaryView::save_bleached_mark(
                path, m_rslt.m_terrain, m_rslt.m_climate, m_rslt.m_rivers, mark, w, h)) {
            return false;
        }
    }
    return true;
}

bool P1_MakeMap::save_seed_export () const {
    if (!m_valid_generation) {
        return false;
    }
    const bool batch = p1_tester_batch_export();
    char terr_path[320];
    char clim_path[320];
    char riv_path[320];
    char ov_path[320];
    char res_path[320];
    char flags_dir[320];
    if (batch) {
        if (!p1_make_batch_export_path(m_prm.m_seed, "terrain", terr_path, sizeof(terr_path))
            || !p1_make_batch_export_path(m_prm.m_seed, "climate", clim_path, sizeof(clim_path))
            || !p1_make_batch_export_path(m_prm.m_seed, "rivers", riv_path, sizeof(riv_path))
            || !p1_make_batch_export_path(m_prm.m_seed, "overlay", ov_path, sizeof(ov_path))
            || !p1_make_batch_export_path(m_prm.m_seed, "resources", res_path, sizeof(res_path))) {
            return false;
        }
        if (!p1_ensure_dir(P1_OUT_ROOT) || !p1_ensure_dir(P1_MAPS_ROOT)) {
            return false;
        }
        std::snprintf(flags_dir, sizeof(flags_dir), "%s/seed-%04u-flags", P1_MAPS_ROOT,
            static_cast<unsigned>(m_prm.m_seed));
    } else {
        if (!p1_make_final_export_path(m_prm.m_seed, "terrain", terr_path, sizeof(terr_path))
            || !p1_make_final_export_path(m_prm.m_seed, "climate", clim_path, sizeof(clim_path))
            || !p1_make_final_export_path(m_prm.m_seed, "rivers", riv_path, sizeof(riv_path))
            || !p1_make_final_export_path(m_prm.m_seed, "overlay", ov_path, sizeof(ov_path))
            || !p1_make_final_export_path(m_prm.m_seed, "resources", res_path, sizeof(res_path))) {
            return false;
        }
        char dir[256];
        std::snprintf(dir, sizeof(dir), "%s/p1-seed-%u", P1_OUT_ROOT, static_cast<unsigned>(m_prm.m_seed));
        if (!p1_ensure_dir(P1_OUT_ROOT) || !p1_ensure_dir(dir)) {
            return false;
        }
        std::snprintf(flags_dir, sizeof(flags_dir), "%s/flags", dir);
    }
    if (!save_terrain_ppm(terr_path)) {
        if (batch) {
            std::fprintf(stderr, "failed to save terrain: %s\n", terr_path);
        } else {
            std::printf("failed to save terrain: %s\n", terr_path);
        }
        return false;
    }
    if (!batch) {
        std::printf("saved: %s\n", terr_path);
    }
    if (!save_climate_ppm(clim_path)) {
        if (batch) {
            std::fprintf(stderr, "failed to save climate: %s\n", clim_path);
        } else {
            std::printf("failed to save climate: %s\n", clim_path);
        }
        return false;
    }
    if (!batch) {
        std::printf("saved: %s\n", clim_path);
    }
    if (!save_rivers_ppm(riv_path)) {
        if (batch) {
            std::fprintf(stderr, "failed to save rivers: %s\n", riv_path);
        } else {
            std::printf("failed to save rivers: %s\n", riv_path);
        }
        return false;
    }
    if (!batch) {
        std::printf("saved: %s\n", riv_path);
    }
    if (!save_overlay_ppm(ov_path)) {
        if (batch) {
            std::fprintf(stderr, "failed to save overlay: %s\n", ov_path);
        } else {
            std::printf("failed to save overlay: %s\n", ov_path);
        }
        return false;
    }
    if (!batch) {
        std::printf("saved: %s\n", ov_path);
    }
    if (!save_resources_ppm(res_path)) {
        if (batch) {
            std::fprintf(stderr, "failed to save resources: %s\n", res_path);
        } else {
            std::printf("failed to save resources: %s\n", res_path);
        }
        return false;
    }
    if (!batch) {
        std::printf("saved: %s\n", res_path);
    }
    if (!save_flags_ppm(flags_dir)) {
        if (batch) {
            std::fprintf(stderr, "failed to save flags viz: %s/\n", flags_dir);
        } else {
            std::printf("failed to save flags viz: %s/\n", flags_dir);
        }
        return false;
    }
    if (!batch) {
        std::printf("saved: %s/defensible_mtn.ppm\n", flags_dir);
        std::printf("saved: %s/watershed_lim.ppm\n", flags_dir);
        std::printf("saved: %s/island_chain.ppm\n", flags_dir);
        std::printf("saved: %s/hot_desert.ppm\n", flags_dir);
    }
    return true;
}

//================================================================================================================================
//=> - End -
//================================================================================================================================
