//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sys/stat.h>

#include "add_access_helper.h"
#include "factory_game_array_simple.h"
#include "flood_border_claim.h"
#include "game_array_simple.h"
#include "game_map_defs.h"
#include "tile_imp_helper.h"

bool TileImpHelper::add_idx_ok (u16, u16) { return true; }
u16 AddAccessHelper::empty_add (u16) { return 0; }

//================================================================================================================================
//=> - Constants -
//================================================================================================================================

static const char* k_root = "/home/w/Projects/simple-map-gen/p1-seed-42";
static const char* k_out_dir = "/home/w/Projects/simple-map-gen/flood-border-claim";
static const char* k_pick_py = "/home/w/Projects/rts-proto/game_engine_dev/game/test_drivers/flood_border_claim_pick.py";
static const u32 k_seed = 42u;
static const u8 k_owner = 1u;
static const u8 k_blend = 150u;
static const u16 k_r_max = 20;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool is_land (u8 cls) {
    return !overlay_is_water_terr(cls) && cls != TERR_MOUNTAINS[0] && cls != TERR_VOLCANO[0] && cls != TERR_NONE[0];
}

static bool pick_land (const GameArraySimple& map, u32 seed, u16* ox, u16* oy) {
    const u16 w = map.width();
    const u16 h = map.height();
    if (w == 0 || h == 0 || ox == nullptr || oy == nullptr) {
        return false;
    }
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u32 s = seed * 1664525u + 1013904223u;
    for (u32 tries = 0; tries < n; ++tries) {
        s = s * 1664525u + 1013904223u;
        const u32 i = s % n;
        const u16 x = static_cast<u16>(i % static_cast<u32>(w));
        const u16 y = static_cast<u16>(i / static_cast<u32>(w));
        if (!is_land(map.get_terrain(x, y))) {
            continue;
        }
        *ox = x;
        *oy = y;
        return true;
    }
    return false;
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

static void blend_red (u8* p) {
    const u16 t = static_cast<u16>(255u - k_blend);
    p[0] = static_cast<u8>((static_cast<u16>(p[0]) * t + 140u * k_blend) / 255u);
    p[1] = static_cast<u8>((static_cast<u16>(p[1]) * t + 20u * k_blend) / 255u);
    p[2] = static_cast<u8>((static_cast<u16>(p[2]) * t + 20u * k_blend) / 255u);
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

static void fill_base (const GameArraySimple& map, u8* rgb) {
    const u16 w = map.width();
    const u16 h = map.height();
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            u8 r = 0;
            u8 g = 0;
            u8 b = 0;
            terr_rgb(map.get_terrain(x, y), &r, &g, &b);
            const u32 i = (static_cast<u32>(y) * w + static_cast<u32>(x)) * 3u;
            rgb[i + 0] = r;
            rgb[i + 1] = g;
            rgb[i + 2] = b;
        }
    }
}

static void clear_own (GameArraySimple* map) {
    const u16 w = map->width();
    const u16 h = map->height();
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            map->set_civ_owner(x, y, U8_KEY_NULL);
        }
    }
}

static bool write_claim_img (GameArraySimple& map, const u8* base, u16 cx, u16 cy, u16 radius, cstr path) {
    clear_own(&map);
    FloodBorderClaim::claim_disc(cx, cy, radius, k_owner);
    const u16 w = map.width();
    const u16 h = map.height();
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* rgb = new u8[static_cast<size_t>(n) * 3u];
    if (rgb == nullptr) {
        return false;
    }
    std::memcpy(rgb, base, static_cast<size_t>(n) * 3u);
    u32 claimed = 0;
    for (u16 y = 0; y < h; ++y) {
        for (u16 x = 0; x < w; ++x) {
            if (map.get_civ_owner(x, y) != k_owner) {
                continue;
            }
            blend_red(&rgb[(static_cast<u32>(y) * w + static_cast<u32>(x)) * 3u]);
            ++claimed;
        }
    }
    rgb[(static_cast<u32>(cy) * w + static_cast<u32>(cx)) * 3u + 0] = 0;
    rgb[(static_cast<u32>(cy) * w + static_cast<u32>(cx)) * 3u + 1] = 0;
    rgb[(static_cast<u32>(cy) * w + static_cast<u32>(cx)) * 3u + 2] = 0;
    const bool ok = save_ppm(path, rgb, w, h);
    delete[] rgb;
    std::printf("r=%u claimed=%u %s\n", (unsigned)radius, claimed, ok ? path : "fail");
    return ok;
}

static bool pick_manual (GameArraySimple& map, const u8* base, u16* cx, u16* cy) {
    char base_path[320];
    char pick_path[320];
    std::snprintf(base_path, sizeof(base_path), "%s/base.ppm", k_out_dir);
    std::snprintf(pick_path, sizeof(pick_path), "%s/pick.txt", k_out_dir);
    if (!save_ppm(base_path, base, map.width(), map.height())) {
        std::printf("fail write base %s\n", base_path);
        return false;
    }
    std::remove(pick_path);
    char cmd[1200];
    std::snprintf(cmd, sizeof(cmd), "python3 \"%s\" \"%s\" \"%s\"", k_pick_py, base_path, pick_path);
    const int rc = std::system(cmd);
    if (rc != 0) {
        std::printf("manual pick failed rc=%d\n", rc);
        return false;
    }
    FILE* fp = std::fopen(pick_path, "r");
    if (fp == nullptr) {
        std::printf("fail read %s\n", pick_path);
        return false;
    }
    unsigned x = 0;
    unsigned y = 0;
    const int n = std::fscanf(fp, "%u %u", &x, &y);
    std::fclose(fp);
    if (n != 2 || x >= map.width() || y >= map.height()) {
        std::printf("bad pick coords\n");
        return false;
    }
    *cx = static_cast<u16>(x);
    *cy = static_cast<u16>(y);
    return true;
}

//================================================================================================================================
//=> - main -
//================================================================================================================================

int main (int argc, char** argv) {
    bool manual = false;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "manual") == 0) {
            manual = true;
        }
    }
    char terr[320];
    char clim[320];
    char riv[320];
    std::snprintf(terr, sizeof(terr), "%s/terrain.ppm", k_root);
    std::snprintf(clim, sizeof(clim), "%s/climate.ppm", k_root);
    std::snprintf(riv, sizeof(riv), "%s/rivers.ppm", k_root);
    GameArraySimple map;
    if (!Factory_GameArraySimple::load_map_gen_data(&map, terr, clim, riv, nullptr)) {
        std::printf("fail load map\n");
        return 1;
    }
    mkdir(k_out_dir, 0755);
    const u16 w = map.width();
    const u16 h = map.height();
    const u32 n = static_cast<u32>(w) * static_cast<u32>(h);
    u8* base = new u8[static_cast<size_t>(n) * 3u];
    if (base == nullptr) {
        return 1;
    }
    fill_base(map, base);
    u16 cx = 0;
    u16 cy = 0;
    if (manual) {
        if (!pick_manual(map, base, &cx, &cy)) {
            delete[] base;
            return 1;
        }
    } else if (!pick_land(map, k_seed, &cx, &cy)) {
        std::printf("fail pick land\n");
        delete[] base;
        return 1;
    }
    FloodBorderClaim::bind_map(&map);
    std::printf("center=(%u,%u) manual=%d\n", cx, cy, manual ? 1 : 0);
    for (u16 r = 0; r <= k_r_max; ++r) {
        char path[320];
        std::snprintf(path, sizeof(path), "%s/r%02u.ppm", k_out_dir, (unsigned)r);
        if (!write_claim_img(map, base, cx, cy, r, path)) {
            delete[] base;
            return 1;
        }
    }
    delete[] base;
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
