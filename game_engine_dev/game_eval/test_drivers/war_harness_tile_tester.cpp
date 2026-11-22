//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "city.h"
#include "city_array.h"
#include "eval_paths.h"
#include "game_array_simple.h"
#include "game_io.h"
#include "game_primitives.h"
#include "unit_add_struct.h"
#include "unit_add_vector.h"
#include "unit_add_vector_key.h"

//================================================================================================================================
//=> - Defaults -
//================================================================================================================================

static const char* G_PATHS = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/eval_paths.txt";
static const char* G_DATA = "war-harness-save";

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool arg_val (cstr a, cstr key, cstr* out) {
    if (a == nullptr || key == nullptr || out == nullptr) {
        return false;
    }
    const size_t kn = std::strlen(key);
    if (std::strncmp(a, key, kn) != 0 || a[kn] != '=') {
        return false;
    }
    *out = a + kn + 1;
    return true;
}

static u16 chain_len (const UnitAddVector& units, u16 hd) {
    u16 n = 0u;
    u16 cur = hd;
    while (cur != U16_KEY_NULL && n < 4096u) {
        const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        ++n;
        cur = u->m_next_unit_in_group;
    }
    return n;
}

static void dump_tile (
    const GameArraySimple& map,
    const UnitAddVector& units,
    const CityArray& cities,
    u16 x,
    u16 y,
    u16 focus_seat) {
    const u8 civ = map.get_civ_owner(x, y);
    u16 city_i = U16_KEY_NULL;
    const u16 cn = cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = cities.get_city(i);
        if (c != nullptr && c->get_x() == x && c->get_y() == y) {
            city_i = i;
            break;
        }
    }
    std::printf("--- tile (%u,%u) civ=%u city_idx=%u ---\n",
        static_cast<unsigned>(x), static_cast<unsigned>(y),
        static_cast<unsigned>(civ),
        (city_i == U16_KEY_NULL) ? 65535u : static_cast<unsigned>(city_i));
    u16 cur = map.get_unit_hd(x, y);
    u32 hd_n = 0u;
    u32 unit_n = 0u;
    u32 seat_n = 0u;
    if (cur == U16_KEY_NULL) {
        std::printf("map_hd=null\n");
    }
    while (cur != U16_KEY_NULL && hd_n < 4096u) {
        const UnitAddStruct* hu = units.get_unit_add(UnitAddKey::from_raw(cur));
        if (hu == nullptr) {
            std::printf("broken_hd=%u\n", static_cast<unsigned>(cur));
            break;
        }
        const u16 nxt = hu->m_next_unit_on_tile;
        const u16 len = chain_len(units, cur);
        const u16 seat = static_cast<u16>(hu->m_player_idx);
        if (seat == focus_seat) {
            ++seat_n;
        }
        ++hd_n;
        unit_n = unit_n + static_cast<u32>(len);
        std::printf(
            "hd=%u seat=%u xy=(%u,%u) len=%u camp=%u army=%u def=%u typ=%u hp=%u size=%u nxt_tile=%u\n",
            static_cast<unsigned>(cur), static_cast<unsigned>(seat),
            static_cast<unsigned>(hu->m_x), static_cast<unsigned>(hu->m_y),
            static_cast<unsigned>(len),
            static_cast<unsigned>(hu->m_in_campaign), static_cast<unsigned>(hu->m_in_army),
            static_cast<unsigned>(hu->m_is_city_defense),
            static_cast<unsigned>(hu->m_unit_typ_idx), static_cast<unsigned>(hu->m_health),
            static_cast<unsigned>(hu->m_unit_size), static_cast<unsigned>(nxt));
        cur = nxt;
    }
    std::printf("tile_summary heads=%u units=%u focus_seat_heads=%u\n",
        static_cast<unsigned>(hd_n), static_cast<unsigned>(unit_n), static_cast<unsigned>(seat_n));
    const u16 pool = units.get_head_unit_add_idx();
    u32 claim_n = 0u;
    for (u16 k = 0u; k < pool; ++k) {
        const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(k));
        if (u == nullptr || u->m_x != x || u->m_y != y) {
            continue;
        }
        bool on_tile = false;
        u16 t = map.get_unit_hd(x, y);
        while (t != U16_KEY_NULL) {
            if (t == k) {
                on_tile = true;
                break;
            }
            const UnitAddStruct* tu = units.get_unit_add(UnitAddKey::from_raw(t));
            if (tu == nullptr) {
                break;
            }
            t = tu->m_next_unit_on_tile;
        }
        if (on_tile) {
            continue;
        }
        ++claim_n;
        std::printf(
            "xy_claim_not_on_map_hd key=%u seat=%u camp=%u army=%u typ=%u hp=%u nxt_grp=%u nxt_tile=%u\n",
            static_cast<unsigned>(k), static_cast<unsigned>(u->m_player_idx),
            static_cast<unsigned>(u->m_in_campaign), static_cast<unsigned>(u->m_in_army),
            static_cast<unsigned>(u->m_unit_typ_idx), static_cast<unsigned>(u->m_health),
            static_cast<unsigned>(u->m_next_unit_in_group),
            static_cast<unsigned>(u->m_next_unit_on_tile));
    }
    if (claim_n == 0u) {
        std::printf("xy_claims_off_map_hd=0\n");
    }
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char** argv) {
    std::printf(
        "./war_harness_tile_comp [seat=N] [mk=1|2] [x=] [y=] [r=0] [data=...] [dir=...]\n");
    u16 seat = U16_KEY_NULL;
    u16 x = U16_KEY_NULL;
    u16 y = U16_KEY_NULL;
    u16 r = 0u;
    char dir_s[512];
    char data_s[128];
    dir_s[0] = '\0';
    data_s[0] = '\0';
    for (int i = 1; i < argc; ++i) {
        cstr v = nullptr;
        if (arg_val(argv[i], "seat", &v)) {
            seat = static_cast<u16>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "x", &v)) {
            x = static_cast<u16>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "y", &v)) {
            y = static_cast<u16>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "r", &v)) {
            r = static_cast<u16>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "dir", &v)) {
            std::snprintf(dir_s, sizeof(dir_s), "%s", v);
            continue;
        }
        if (arg_val(argv[i], "data", &v)) {
            std::snprintf(data_s, sizeof(data_s), "%s", v);
            continue;
        }
        if (arg_val(argv[i], "mk", &v)) {
            const unsigned mk = static_cast<unsigned>(std::strtoul(v, nullptr, 10));
            if (mk != 1u && mk != 2u) {
                std::printf("war_harness_tile: bad mk='%s' (want 1 or 2)\n", v);
                return 1;
            }
            if (std::snprintf(data_s, sizeof(data_s), "war-harness-save-mk%u", mk) <= 0) {
                std::printf("war_harness_tile: data build failed\n");
                return 1;
            }
            continue;
        }
        std::printf("war_harness_tile: bad arg '%s'\n", argv[i]);
        return 1;
    }
    if (seat == U16_KEY_NULL || x == U16_KEY_NULL || y == U16_KEY_NULL) {
        std::printf("war_harness_tile: need seat=N x=X y=Y\n");
        return 1;
    }
    if (dir_s[0] == '\0') {
        EvalPaths paths;
        if (!paths.load(G_PATHS) || !paths.ok()) {
            std::printf("war_harness_tile: EvalPaths load failed\n");
            return 1;
        }
        char eval_dir[512];
        if (!paths.eval_dir(eval_dir, sizeof(eval_dir))) {
            std::printf("war_harness_tile: eval_dir failed\n");
            return 1;
        }
        const char* data = (data_s[0] != '\0') ? data_s : G_DATA;
        if (std::snprintf(dir_s, sizeof(dir_s), "%s/%s", eval_dir, data) <= 0) {
            std::printf("war_harness_tile: dir build failed\n");
            return 1;
        }
    }
    char map_p[768];
    char units_p[768];
    char cities_p[768];
    if (std::snprintf(map_p, sizeof(map_p), "%s/s%u_end_map.bin", dir_s, static_cast<unsigned>(seat)) <= 0
        || std::snprintf(units_p, sizeof(units_p), "%s/s%u_end_units.bin", dir_s, static_cast<unsigned>(seat)) <= 0
        || std::snprintf(cities_p, sizeof(cities_p), "%s/s%u_end_cities.bin", dir_s, static_cast<unsigned>(seat)) <= 0) {
        std::printf("war_harness_tile: path failed\n");
        return 1;
    }
    GameArraySimple map;
    if (!GameIo::load_map_tiles(map_p, map)) {
        std::printf("war_harness_tile: load map failed (%s)\n", map_p);
        return 1;
    }
    UnitAddVector units;
    if (!GameIo::load_units(units_p, units)) {
        std::printf("war_harness_tile: load units failed (%s)\n", units_p);
        return 1;
    }
    CityArray cities;
    if (!GameIo::load_cities(cities_p, cities)) {
        std::printf("war_harness_tile: load cities failed (%s)\n", cities_p);
        return 1;
    }
    std::printf("war_harness_tile seat=%u mk_dir=%s map=%s focus=(%u,%u) r=%u\n",
        static_cast<unsigned>(seat), dir_s, map_p,
        static_cast<unsigned>(x), static_cast<unsigned>(y), static_cast<unsigned>(r));
    const int x0 = static_cast<int>(x) - static_cast<int>(r);
    const int y0 = static_cast<int>(y) - static_cast<int>(r);
    const int x1 = static_cast<int>(x) + static_cast<int>(r);
    const int y1 = static_cast<int>(y) + static_cast<int>(r);
    for (int yy = y0; yy <= y1; ++yy) {
        for (int xx = x0; xx <= x1; ++xx) {
            if (xx < 0 || yy < 0) {
                continue;
            }
            dump_tile(map, units, cities, static_cast<u16>(xx), static_cast<u16>(yy), seat);
        }
    }
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
