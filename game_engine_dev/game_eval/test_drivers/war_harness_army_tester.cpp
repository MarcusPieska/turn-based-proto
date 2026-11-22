//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "city.h"
#include "city_array.h"
#include "eval_paths.h"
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
static const u16 G_HIST = 64u;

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

static bool is_dep (const UnitAddStruct& u) {
    return u.m_in_campaign != 0u || u.m_in_army != 0u;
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

static void mark_chain (const UnitAddVector& units, u16 hd, u8* seen, u16 cap) {
    u16 cur = hd;
    u16 guard = 0u;
    while (cur != U16_KEY_NULL && guard < 4096u) {
        if (cur < cap) {
            seen[cur] = 1u;
        }
        const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        cur = u->m_next_unit_in_group;
        ++guard;
    }
}

static void chain_def_counts (const UnitAddVector& units, u16 hd, u16* def_n, u16* non_def_n) {
    u16 d = 0u;
    u16 nd = 0u;
    u16 cur = hd;
    u16 guard = 0u;
    while (cur != U16_KEY_NULL && guard < 4096u) {
        const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        if (u->m_is_city_defense != 0u) {
            ++d;
        } else {
            ++nd;
        }
        cur = u->m_next_unit_in_group;
        ++guard;
    }
    if (def_n != nullptr) {
        *def_n = d;
    }
    if (non_def_n != nullptr) {
        *non_def_n = nd;
    }
}

static void dump_city_stacks (const UnitAddVector& units, const CityArray& cities, u16 seat) {
    const u16 head_n = units.get_head_unit_add_idx();
    const u16 cn = cities.get_city_count();
    u32 city_n = 0u;
    u32 multi_grp_n = 0u;
    u32 multi_unit_n = 0u;
    u32 tot_def = 0u;
    u32 tot_single_nd = 0u;
    std::printf("--- city stacks (non-defense chains with len>1) ---\n");
    for (u16 ci = 0u; ci < cn; ++ci) {
        const City* c = cities.get_city(ci);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        const u16 cx = c->get_x();
        const u16 cy = c->get_y();
        u32 def_n = 0u;
        u32 single_nd = 0u;
        u32 multi_n = 0u;
        for (u16 k = 0u; k < head_n; ++k) {
            const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(k));
            if (u == nullptr || static_cast<u16>(u->m_player_idx) != seat) {
                continue;
            }
            if (u->m_x != cx || u->m_y != cy) {
                continue;
            }
            const u16 len = chain_len(units, k);
            u16 cd = 0u;
            u16 cnd = 0u;
            chain_def_counts(units, k, &cd, &cnd);
            def_n = def_n + static_cast<u32>(cd);
            if (len == 1u && cnd > 0u) {
                ++single_nd;
            }
            if (len > 1u && cnd > 0u) {
                ++multi_n;
            }
        }
        tot_def = tot_def + def_n;
        tot_single_nd = tot_single_nd + single_nd;
        if (def_n == 0u && single_nd == 0u && multi_n == 0u) {
            continue;
        }
        ++city_n;
        std::printf(
            "city#%u idx=%u xy=(%u,%u) def=%u single_non_def=%u multi_non_def_grps=%u\n",
            static_cast<unsigned>(city_n), static_cast<unsigned>(ci),
            static_cast<unsigned>(cx), static_cast<unsigned>(cy),
            static_cast<unsigned>(def_n), static_cast<unsigned>(single_nd),
            static_cast<unsigned>(multi_n));
        if (multi_n == 0u) {
            continue;
        }
        u16 g = 0u;
        for (u16 k = 0u; k < head_n; ++k) {
            const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(k));
            if (u == nullptr || static_cast<u16>(u->m_player_idx) != seat) {
                continue;
            }
            if (u->m_x != cx || u->m_y != cy) {
                continue;
            }
            const u16 len = chain_len(units, k);
            u16 cd = 0u;
            u16 cnd = 0u;
            chain_def_counts(units, k, &cd, &cnd);
            if (len <= 1u || cnd == 0u) {
                continue;
            }
            ++g;
            ++multi_grp_n;
            multi_unit_n = multi_unit_n + static_cast<u32>(len);
            std::printf(
                "  grp#%u hd=%u xy=(%u,%u) len=%u non_def=%u def=%u camp=%u army=%u typ=%u hp=%u\n",
                static_cast<unsigned>(g), static_cast<unsigned>(k),
                static_cast<unsigned>(cx), static_cast<unsigned>(cy),
                static_cast<unsigned>(len), static_cast<unsigned>(cnd),
                static_cast<unsigned>(cd),
                static_cast<unsigned>(u->m_in_campaign), static_cast<unsigned>(u->m_in_army),
                static_cast<unsigned>(u->m_unit_typ_idx), static_cast<unsigned>(u->m_health));
        }
    }
    std::printf(
        "city_stack_summary cities=%u multi_grps=%u multi_units=%u def=%u single_non_def=%u\n",
        static_cast<unsigned>(city_n), static_cast<unsigned>(multi_grp_n),
        static_cast<unsigned>(multi_unit_n), static_cast<unsigned>(tot_def),
        static_cast<unsigned>(tot_single_nd));
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char** argv) {
    std::printf("./war_harness_army_comp [seat=N] [mk=1|2] [data=...] [dir=...] (loads sN_end_units.bin + sN_end_cities.bin)\n");
    u16 seat = U16_KEY_NULL;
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
                std::printf("war_harness_army: bad mk='%s' (want 1 or 2)\n", v);
                return 1;
            }
            if (std::snprintf(data_s, sizeof(data_s), "war-harness-save-mk%u", mk) <= 0) {
                std::printf("war_harness_army: data build failed\n");
                return 1;
            }
            continue;
        }
        std::printf("war_harness_army: bad arg '%s'\n", argv[i]);
        return 1;
    }
    if (seat == U16_KEY_NULL) {
        std::printf("war_harness_army: need seat=N\n");
        return 1;
    }
    if (dir_s[0] == '\0') {
        EvalPaths paths;
        if (!paths.load(G_PATHS) || !paths.ok()) {
            std::printf("war_harness_army: EvalPaths load failed\n");
            return 1;
        }
        char eval_dir[512];
        if (!paths.eval_dir(eval_dir, sizeof(eval_dir))) {
            std::printf("war_harness_army: eval_dir failed\n");
            return 1;
        }
        const char* data = (data_s[0] != '\0') ? data_s : G_DATA;
        if (std::snprintf(dir_s, sizeof(dir_s), "%s/%s", eval_dir, data) <= 0) {
            std::printf("war_harness_army: dir build failed\n");
            return 1;
        }
    }
    char units_p[768];
    char cities_p[768];
    if (std::snprintf(units_p, sizeof(units_p), "%s/s%u_end_units.bin", dir_s,
            static_cast<unsigned>(seat)) <= 0
        || std::snprintf(cities_p, sizeof(cities_p), "%s/s%u_end_cities.bin", dir_s,
            static_cast<unsigned>(seat)) <= 0) {
        std::printf("war_harness_army: path failed\n");
        return 1;
    }
    UnitAddVector units;
    if (!GameIo::load_units(units_p, units)) {
        std::printf("war_harness_army: load units failed (%s)\n", units_p);
        return 1;
    }
    CityArray cities;
    if (!GameIo::load_cities(cities_p, cities)) {
        std::printf("war_harness_army: load cities failed (%s)\n", cities_p);
        return 1;
    }
    const u16 head_n = units.get_head_unit_add_idx();
    u8* seen = new u8[head_n > 0u ? head_n : 1u]();
    u16 hist[G_HIST];
    for (u16 i = 0u; i < G_HIST; ++i) {
        hist[i] = 0u;
    }
    u32 dep_n = 0u;
    u32 head_n_dep = 0u;
    u32 chain_sum = 0u;
    u32 max_len = 0u;
    u32 orphan_n = 0u;
    std::printf("war_harness_army seat=%u units=%s cities=%s pool_head=%u\n",
        static_cast<unsigned>(seat), units_p, cities_p, static_cast<unsigned>(head_n));
    std::printf("--- deployed groups (heads with map xy) ---\n");
    for (u16 k = 0u; k < head_n; ++k) {
        const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(k));
        if (u == nullptr || static_cast<u16>(u->m_player_idx) != seat || !is_dep(*u)) {
            continue;
        }
        ++dep_n;
        if (u->m_x == U16_KEY_NULL) {
            continue;
        }
        const u16 len = chain_len(units, k);
        mark_chain(units, k, seen, head_n);
        ++head_n_dep;
        chain_sum = chain_sum + static_cast<u32>(len);
        if (static_cast<u32>(len) > max_len) {
            max_len = static_cast<u32>(len);
        }
        if (len < G_HIST) {
            hist[len] = static_cast<u16>(hist[len] + 1u);
        } else {
            hist[G_HIST - 1u] = static_cast<u16>(hist[G_HIST - 1u] + 1u);
        }
        std::printf(
            "grp#%u hd=%u xy=(%u,%u) len=%u camp=%u army=%u typ=%u hp=%u\n",
            static_cast<unsigned>(head_n_dep), static_cast<unsigned>(k),
            static_cast<unsigned>(u->m_x), static_cast<unsigned>(u->m_y),
            static_cast<unsigned>(len),
            static_cast<unsigned>(u->m_in_campaign), static_cast<unsigned>(u->m_in_army),
            static_cast<unsigned>(u->m_unit_typ_idx), static_cast<unsigned>(u->m_health));
    }
    for (u16 k = 0u; k < head_n; ++k) {
        const UnitAddStruct* u = units.get_unit_add(UnitAddKey::from_raw(k));
        if (u == nullptr || static_cast<u16>(u->m_player_idx) != seat || !is_dep(*u)) {
            continue;
        }
        if (seen[k] != 0u) {
            continue;
        }
        ++orphan_n;
        std::printf(
            "orphan key=%u xy=(%u,%u) camp=%u army=%u nxt_grp=%u\n",
            static_cast<unsigned>(k), static_cast<unsigned>(u->m_x), static_cast<unsigned>(u->m_y),
            static_cast<unsigned>(u->m_in_campaign), static_cast<unsigned>(u->m_in_army),
            static_cast<unsigned>(u->m_next_unit_in_group));
    }
    std::printf("--- summary ---\n");
    std::printf(
        "dep_units=%u heads=%u chain_sum=%u max_len=%u orphans=%u avg_len=%.2f\n",
        static_cast<unsigned>(dep_n), static_cast<unsigned>(head_n_dep),
        static_cast<unsigned>(chain_sum), static_cast<unsigned>(max_len),
        static_cast<unsigned>(orphan_n),
        (head_n_dep == 0u) ? 0.0 : (static_cast<double>(chain_sum) / static_cast<double>(head_n_dep)));
    std::printf("len histogram (len:count):\n");
    for (u16 i = 1u; i < G_HIST; ++i) {
        if (hist[i] == 0u) {
            continue;
        }
        if (i + 1u == G_HIST) {
            std::printf("  >=%u:%u\n", static_cast<unsigned>(i), static_cast<unsigned>(hist[i]));
        } else {
            std::printf("  %u:%u\n", static_cast<unsigned>(i), static_cast<unsigned>(hist[i]));
        }
    }
    dump_city_stacks(units, cities, seat);
    delete[] seen;
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
