//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <sys/stat.h>

#include "city.h"
#include "city_array.h"
#include "draw_map_tile_ownership.h"
#include "eval_paths.h"
#include "flood_border_claim.h"
#include "game_array_simple.h"
#include "game_io.h"
#include "game_map_defs.h"
#include "runtime_static_loader.h"

//================================================================================================================================
//=> - Constants -
//================================================================================================================================

static const char* G_PATHS = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/eval_paths.txt";
static const char* G_OUT = "/home/w/Projects/simple-map-gen/flood-border-claim";
static const char* G_LIB = "../../data_io/runtime_static_loader_lib.so";
static const char* G_DATA = "../../";
static const u16 k_r_lo = 3;
static const u16 k_r_hi = 20;
static const u8 k_mtn_a = 230u;
static const u8 k_mtn_r = 42u;
static const u8 k_mtn_g = 24u;
static const u8 k_mtn_b = 12u;

//================================================================================================================================
//=> - Timing -
//================================================================================================================================

static cstr time_unit (u8 u) {
    if (u == 0u) {
        return "s";
    }
    if (u == 1u) {
        return "ms";
    }
    if (u == 2u) {
        return "us";
    }
    return "ns";
}

static double time_div (u8 u) {
    if (u == 0u) {
        return 1000000000.0;
    }
    if (u == 1u) {
        return 1000000.0;
    }
    if (u == 2u) {
        return 1000.0;
    }
    return 1.0;
}

static u8 pick_time_unit (double ns) {
    for (u8 u = 0u; u < 4u; ++u) {
        if ((ns / time_div(u)) > 1.0) {
            return u;
        }
    }
    return 3u;
}

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool mkdir_p (cstr path) {
    return path != nullptr && (::mkdir(path, 0755) == 0 || errno == EEXIST);
}

static void clear_own (GameArraySimple& map) {
    const u16 w = map.width();
    const u16 h = map.height();
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            map.set_civ_owner(x, y, U8_KEY_NULL);
        }
    }
}

struct CityTimes {
    double m_avg; // Mean per-city claim() ns for this r
    double m_min; // Fastest single-city claim() ns
    double m_max; // Slowest single-city claim() ns
    u32 m_n; // Timed city call count
};

static CityTimes claim_map_times (const CityArray& cities, u16 radius) {
    CityTimes out;
    out.m_avg = 0.0;
    out.m_min = 0.0;
    out.m_max = 0.0;
    out.m_n = 0;
    u64 sum = 0;
    u64 mn = 0;
    u64 mx = 0;
    const u16 cn = cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = cities.get_city(i);
        if (c == nullptr) {
            continue;
        }
        const u16 ox = c->get_x();
        const u16 oy = c->get_y();
        const u16 own = c->get_owner();
        if (ox == U16_KEY_NULL || oy == U16_KEY_NULL || own == U16_KEY_NULL || own > 255u) {
            continue;
        }
        const auto t0 = std::chrono::steady_clock::now();
        FloodBorderClaim::claim_disc(ox, oy, radius, static_cast<u8>(own));
        const auto t1 = std::chrono::steady_clock::now();
        const u64 ns = static_cast<u64>(
            std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count());
        sum = sum + ns;
        if (out.m_n == 0u || ns < mn) {
            mn = ns;
        }
        if (out.m_n == 0u || ns > mx) {
            mx = ns;
        }
        out.m_n = out.m_n + 1u;
    }
    if (out.m_n > 0u) {
        out.m_avg = static_cast<double>(sum) / static_cast<double>(out.m_n);
        out.m_min = static_cast<double>(mn);
        out.m_max = static_cast<double>(mx);
    }
    return out;
}

static void terr_rgb (u8 cls, u8* r, u8* g, u8* b) {
    if (overlay_is_water_terr(cls)) {
        *r = 40;
        *g = 90;
        *b = 200;
        return;
    }
    if (cls == TERR_MOUNTAINS[0] || cls == TERR_VOLCANO[0]) {
        *r = 120;
        *g = 75;
        *b = 40;
        return;
    }
    *r = 50;
    *g = 150;
    *b = 55;
}

static void base_terr_rgb (const GameArraySimple& map, u16 x, u16 y, u8* r, u8* g, u8* b) {
    const u8 terr = map.get_terrain(x, y);
    if (overlay_is_water_terr(terr)) {
        if (terr == TERR_OCEAN[0]) {
            *r = TERR_OCEAN[1]; *g = TERR_OCEAN[2]; *b = TERR_OCEAN[3];
        } else if (terr == TERR_SEA[0]) {
            *r = TERR_SEA[1]; *g = TERR_SEA[2]; *b = TERR_SEA[3];
        } else if (terr == TERR_COASTAL[0]) {
            *r = TERR_COASTAL[1]; *g = TERR_COASTAL[2]; *b = TERR_COASTAL[3];
        } else if (terr == TERR_INLAND_SEA[0]) {
            *r = TERR_INLAND_SEA[1]; *g = TERR_INLAND_SEA[2]; *b = TERR_INLAND_SEA[3];
        } else {
            *r = TERR_INLAND_LAKE[1]; *g = TERR_INLAND_LAKE[2]; *b = TERR_INLAND_LAKE[3];
        }
        return;
    }
    if (terr == TERR_MOUNTAINS[0]) {
        *r = TERR_MOUNTAINS[1]; *g = TERR_MOUNTAINS[2]; *b = TERR_MOUNTAINS[3];
        return;
    }
    if (terr == TERR_VOLCANO[0]) {
        *r = TERR_VOLCANO[1]; *g = TERR_VOLCANO[2]; *b = TERR_VOLCANO[3];
        return;
    }
    if (terr == TERR_HILLS[0]) {
        *r = TERR_HILLS[1]; *g = TERR_HILLS[2]; *b = TERR_HILLS[3];
        return;
    }
    climate_to_rgb(map.get_climate(x, y), r, g, b);
}

static bool save_ppm (cstr path, const u8* rgb, u16 w, u16 h) {
    FILE* fp = std::fopen(path, "wb");
    if (fp == nullptr) {
        return false;
    }
    std::fprintf(fp, "P6\n%u %u\n255\n", (unsigned)w, (unsigned)h);
    const size_t nbytes = static_cast<size_t>(w) * static_cast<size_t>(h) * 3u;
    const bool ok = std::fwrite(rgb, 1, nbytes, fp) == nbytes;
    std::fclose(fp);
    return ok;
}

static bool wr_ref_ppm (cstr path, const GameArraySimple& map, const CityArray& cities) {
    const u16 w = map.width();
    const u16 h = map.height();
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* rgb = new u8[static_cast<size_t>(n) * 3u];
    if (rgb == nullptr) {
        return false;
    }
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            const u32 i = (static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x)) * 3u;
            u8 r = 0;
            u8 g = 0;
            u8 b = 0;
            const u8 terr = map.get_terrain(x, y);
            base_terr_rgb(map, x, y, &r, &g, &b);
            if (map.get_river(x, y) != 0 && !overlay_is_water_terr(terr)) {
                r = 40;
                g = 100;
                b = 220;
            }
            rgb[i + 0u] = r;
            rgb[i + 1u] = g;
            rgb[i + 2u] = b;
        }
    }
    const u16 cn = cities.get_city_count();
    for (u16 i = 0; i < cn; ++i) {
        const City* c = cities.get_city(i);
        if (c == nullptr) {
            continue;
        }
        const u16 x = c->get_x();
        const u16 y = c->get_y();
        if (x == U16_KEY_NULL || y == U16_KEY_NULL || x >= w || y >= h) {
            continue;
        }
        const u32 p = (static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x)) * 3u;
        rgb[p + 0u] = 0;
        rgb[p + 1u] = 0;
        rgb[p + 2u] = 0;
    }
    const bool ok = save_ppm(path, rgb, w, h);
    delete[] rgb;
    return ok;
}

static bool mtn_rim (const GameArraySimple& map, u16 x, u16 y) {
    static const i32 dx[4] = {1, -1, 0, 0};
    static const i32 dy[4] = {0, 0, 1, -1};
    const u16 w = map.width();
    const u16 h = map.height();
    for (u8 k = 0; k < 4u; ++k) {
        const i32 nx = static_cast<i32>(x) + dx[k];
        const i32 ny = static_cast<i32>(y) + dy[k];
        if (nx < 0 || ny < 0 || nx >= static_cast<i32>(w) || ny >= static_cast<i32>(h)) {
            return true;
        }
        if (map.get_terrain(static_cast<u16>(nx), static_cast<u16>(ny)) != TERR_MOUNTAINS[0]) {
            return true;
        }
    }
    return false;
}

static void paint_mountains (u8* rgb, const GameArraySimple& map) {
    const u16 w = map.width();
    const u16 h = map.height();
    const u8 a = k_mtn_a;
    const u8 ia = static_cast<u8>(255u - a);
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            if (map.get_terrain(x, y) != TERR_MOUNTAINS[0]) {
                continue;
            }
            const u32 i = (static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x)) * 3u;
            rgb[i + 0u] = static_cast<u8>((static_cast<u16>(k_mtn_r) * a + static_cast<u16>(rgb[i + 0u]) * ia) / 255u);
            rgb[i + 1u] = static_cast<u8>((static_cast<u16>(k_mtn_g) * a + static_cast<u16>(rgb[i + 1u]) * ia) / 255u);
            rgb[i + 2u] = static_cast<u8>((static_cast<u16>(k_mtn_b) * a + static_cast<u16>(rgb[i + 2u]) * ia) / 255u);
        }
    }
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            if (map.get_terrain(x, y) != TERR_MOUNTAINS[0] || !mtn_rim(map, x, y)) {
                continue;
            }
            const u32 i = (static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x)) * 3u;
            rgb[i + 0u] = 0;
            rgb[i + 1u] = 0;
            rgb[i + 2u] = 0;
        }
    }
}

static bool wr_own_ppm (cstr path, const GameArraySimple& map) {
    const u16 w = map.width();
    const u16 h = map.height();
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* rgb = new u8[static_cast<size_t>(n) * 3u];
    u8* seats = new u8[n];
    if (rgb == nullptr || seats == nullptr) {
        delete[] rgb;
        delete[] seats;
        return false;
    }
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            const u32 i = static_cast<u32>(y) * static_cast<u32>(w) + static_cast<u32>(x);
            u8 r = 0;
            u8 g = 0;
            u8 b = 0;
            terr_rgb(map.get_terrain(x, y), &r, &g, &b);
            rgb[i * 3u + 0u] = r;
            rgb[i * 3u + 1u] = g;
            rgb[i * 3u + 2u] = b;
            seats[i] = map.get_civ_owner(x, y);
        }
    }
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            DrawMapTileOwnership::blend(rgb, w, h, x, y, seats);
        }
    }
    paint_mountains(rgb, map);
    const bool ok = save_ppm(path, rgb, w, h);
    delete[] seats;
    delete[] rgb;
    return ok;
}

//================================================================================================================================
//=> - main -
//================================================================================================================================

int main () {
    if (!mkdir_p(G_OUT)) {
        std::printf("flood_border_claim_bench: mkdir fail %s\n", G_OUT);
        return 1;
    }
    EvalPaths paths;
    if (!paths.load(G_PATHS) || !paths.scan_saves() || paths.save_turn_n() == 0u) {
        std::printf("flood_border_claim_bench: no saves\n");
        return 1;
    }
    const u32 turn = paths.save_turn_at(static_cast<u16>(paths.save_turn_n() - 1u));
    char map_p[512];
    char cities_p[512];
    if (!paths.map_path(turn, map_p, sizeof(map_p)) || !paths.cities_path(turn, cities_p, sizeof(cities_p))) {
        std::printf("flood_border_claim_bench: path fail turn=%u\n", turn);
        return 1;
    }
    RuntimeStaticLoader loader;
    if (!loader.load(G_LIB, G_DATA)) {
        std::printf("flood_border_claim_bench: statics load fail\n");
        return 1;
    }
    RuntimeStatics& rst = loader.statics();
    GameArraySimple map;
    CityArray cities;
    if (!cities.bind_statics(rst)) {
        std::printf("flood_border_claim_bench: cities bind fail\n");
        return 1;
    }
    if (!GameIo::load_map_tiles(map_p, map)) {
        std::printf("flood_border_claim_bench: map load fail %s\n", map_p);
        return 1;
    }
    if (!GameIo::load_cities(cities_p, cities)) {
        std::printf("flood_border_claim_bench: cities load fail %s\n", cities_p);
        return 1;
    }
    FloodBorderClaim::bind_map(&map);
    std::printf("flood_border_claim_bench turn=%u cities=%u\n",
        turn, static_cast<unsigned>(cities.get_city_count()));
    char ref_p[640];
    std::snprintf(ref_p, sizeof(ref_p), "%s/bench_ref.ppm", G_OUT);
    if (!wr_ref_ppm(ref_p, map, cities)) {
        std::printf("flood_border_claim_bench: write fail %s\n", ref_p);
        return 1;
    }
    std::printf("wrote %s\n", ref_p);

    CityTimes times[k_r_hi + 1u];
    for (u16 r = k_r_lo; r <= k_r_hi; ++r) {
        clear_own(map);
        times[r] = claim_map_times(cities, r);
    }

    double peak = times[k_r_lo].m_avg;
    for (u16 r = k_r_lo; r <= k_r_hi; ++r) {
        if (times[r].m_avg > peak) {
            peak = times[r].m_avg;
        }
        if (times[r].m_max > peak) {
            peak = times[r].m_max;
        }
    }
    const u8 u = pick_time_unit(peak);
    const double div = time_div(u);
    cstr un = time_unit(u);
    for (u16 r = k_r_lo; r <= k_r_hi; ++r) {
        std::printf("r=%u  avg=%.2f %s  min=%.2f %s  max=%.2f %s\n",
            static_cast<unsigned>(r),
            times[r].m_avg / div, un,
            times[r].m_min / div, un,
            times[r].m_max / div, un);
    }

    char out_p[640];
    std::snprintf(out_p, sizeof(out_p), "%s/bench_r%02u.ppm", G_OUT, static_cast<unsigned>(k_r_hi));
    if (!wr_own_ppm(out_p, map)) {
        std::printf("flood_border_claim_bench: write fail %s\n", out_p);
        return 1;
    }
    std::printf("wrote %s\n", out_p);
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
