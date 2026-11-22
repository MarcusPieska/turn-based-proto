//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cctype>
#include <cerrno>
#include <chrono>
#include <new>
#include <sys/stat.h>
#include <sys/types.h>

#include "ai_proc_toggles.h"
#include "city.h"
#include "city_array.h"
#include "city_muster_grad.h"
#include "empire_muster.h"
#include "combat_mng.h"
#include "eval_paths.h"
#include "game_array_simple.h"
#include "game_io.h"
#include "game_state.h"
#include "map_own_save_snap.h"
#include "mock_muster_siege.h"
#include "mvt_pts_boost_mng.h"
#include "player_ledger.h"
#include "prof_dbg_setup.h"
#include "runtime_static_loader.h"
#include "runtime_trace_dbg.h"
#include "tech_age_mng.h"
#include "tile_attr_tables.h"
#include "tile_entry_resolver.h"
#include "unit_add_struct.h"
#include "unit_add_vector.h"
#include "unit_add_vector_key.h"
#include "unit_movement_mng.h"
#include "unit_roster_mng.h"
#include "unit_static_data.h"
#include "unit_static_key.h"
#include "unit_type_static_data.h"
#include "unit_type_static_key.h"
#include "unit_utility_helper.h"
#include "war_turn_handler.h"
#include "whiteboard_mng.h"

//================================================================================================================================
//=> - Defaults -
//================================================================================================================================

static const char* G_PATHS = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/eval_paths.txt";
static const char* G_RT_LIB = "/home/w/Projects/rts-proto/game_engine_dev/data_io/runtime_static_loader_lib.so";
static const char* G_RT_DATA = "/home/w/Projects/rts-proto/game_engine_dev/";
static const char* G_DATA = "war-harness-save-mk2";
static const u32 G_TURN = 500u;
static const u32 G_RUN = 1000u;
static const u32 G_FEED_WARM = 80u;
static const u32 G_GEN_INT = 10u;
static const char* G_COMP = "Spearman,Swordsman,Catapult";
static const u16 G_OTHER_N[3] = {2u, 0u, 0u};
static const u16 k_own_cap = 4096u;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static bool mkdir_p (cstr path) {
    return path != nullptr && (::mkdir(path, 0755) == 0 || errno == EEXIST);
}

static bool mkdir_deep (cstr path) {
    if (path == nullptr || path[0] == 0) {
        return false;
    }
    char tmp[512];
    if (std::snprintf(tmp, sizeof(tmp), "%s", path) <= 0) {
        return false;
    }
    const u32 n = static_cast<u32>(std::strlen(tmp));
    for (u32 i = 1u; i < n; ++i) {
        if (tmp[i] != '/') {
            continue;
        }
        tmp[i] = 0;
        if (!mkdir_p(tmp)) {
            return false;
        }
        tmp[i] = '/';
    }
    return mkdir_p(tmp);
}

static bool ieq (cstr a, cstr b) {
    if (a == nullptr || b == nullptr) {
        return false;
    }
    while (*a != 0 && *b != 0) {
        const int ca = std::tolower(static_cast<unsigned char>(*a++));
        const int cb = std::tolower(static_cast<unsigned char>(*b++));
        if (ca != cb) {
            return false;
        }
    }
    return *a == 0 && *b == 0;
}

static u16 unit_typ (const RuntimeStatics& st, cstr name) {
    const u16 n = st.unit().get_item_count();
    for (u16 i = 0u; i < n; ++i) {
        cstr nm = st.unit().get_name(UnitStaticDataKey::from_raw(i));
        if (ieq(nm, name)) {
            return i;
        }
    }
    return U16_KEY_NULL;
}

static bool parse_comp (cstr s, char out[3][64]) {
    if (s == nullptr) {
        return false;
    }
    char buf[256];
    if (std::snprintf(buf, sizeof(buf), "%s", s) <= 0) {
        return false;
    }
    u16 k = 0u;
    char* tok = std::strtok(buf, ",");
    while (tok != nullptr && k < 3u) {
        while (*tok == ' ' || *tok == '\t' || *tok == '[') {
            ++tok;
        }
        char* e = tok + std::strlen(tok);
        while (e > tok && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == ']')) {
            --e;
            *e = 0;
        }
        if (std::snprintf(out[k], 64, "%s", tok) <= 0) {
            return false;
        }
        ++k;
        tok = std::strtok(nullptr, ",");
    }
    return k == 3u;
}

static bool arg_val (cstr a, cstr key, cstr* out) {
    if (a == nullptr || key == nullptr || out == nullptr) {
        return false;
    }
    const u32 kn = static_cast<u32>(std::strlen(key));
    if (std::strncmp(a, key, kn) != 0 || a[kn] != '=') {
        return false;
    }
    *out = a + kn + 1u;
    return true;
}

static void set_target_unit_lvl (GameState& st, u8 lvl) {
    const u16 head = st.m_units.get_head_unit_add_idx();
    for (u16 k = 0u; k < head; ++k) {
        UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(k));
        if (u == nullptr || u->m_x == U16_KEY_NULL) {
            continue;
        }
        const u16 seat = static_cast<u16>(u->m_player_idx);
        if (seat >= st.m_player_n || st.m_player_states[seat].m_lucky != 0u) {
            continue;
        }
        u->m_level = lvl;
    }
}

static void wipe_unit_hds (GameArraySimple& map) {
    const u16 w = map.width();
    const u16 h = map.height();
    for (u16 y = 0u; y < h; ++y) {
        for (u16 x = 0u; x < w; ++x) {
            (void)map.set_unit_hd(x, y, U16_KEY_NULL);
        }
    }
}

static void reset_units (GameState& st) {
    wipe_unit_hds(st.m_map);
    st.m_units.~UnitAddVector();
    new (&st.m_units) UnitAddVector();
}

static u16 city_n_owner (const CityArray& cities, u16 seat) {
    u16 n = 0u;
    const u16 cn = cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = cities.get_city(i);
        if (c != nullptr && c->get_owner() == seat) {
            ++n;
        }
    }
    return n;
}

static u16 city_n_other (const CityArray& cities, u16 seat) {
    u16 n = 0u;
    const u16 cn = cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = cities.get_city(i);
        if (c != nullptr && c->get_owner() != seat && c->get_owner() != U16_KEY_NULL) {
            ++n;
        }
    }
    return n;
}

static void cache_land_type_idxs (GameState& st) {
    st.m_land_settler_type_idx = U16_KEY_NULL;
    st.m_land_worker_type_idx = U16_KEY_NULL;
    st.m_land_scout_type_idx = U16_KEY_NULL;
    st.m_land_defense_type_idx = U16_KEY_NULL;
    st.m_land_attack_type_idx = U16_KEY_NULL;
    st.m_land_mobile_type_idx = U16_KEY_NULL;
    st.m_land_artillery_type_idx = U16_KEY_NULL;
    st.m_land_paradrop_type_idx = U16_KEY_NULL;
    if (st.m_statics == nullptr) {
        return;
    }
    const u16 n = st.m_statics->unit_type().get_item_count();
    for (u16 i = 0u; i < n; ++i) {
        cstr nm = st.m_statics->unit_type().get_name(UnitTypeStaticDataKey::from_raw(i));
        if (nm == nullptr) {
            continue;
        }
        if (std::strcmp(nm, "LAND_SETTLER") == 0) {
            st.m_land_settler_type_idx = i;
        } else if (std::strcmp(nm, "LAND_WORKER") == 0) {
            st.m_land_worker_type_idx = i;
        } else if (std::strcmp(nm, "LAND_SCOUT") == 0) {
            st.m_land_scout_type_idx = i;
        } else if (std::strcmp(nm, "LAND_DEFENSE") == 0) {
            st.m_land_defense_type_idx = i;
        } else if (std::strcmp(nm, "LAND_ATTACK") == 0) {
            st.m_land_attack_type_idx = i;
        } else if (std::strcmp(nm, "LAND_MOBILE") == 0) {
            st.m_land_mobile_type_idx = i;
        } else if (std::strcmp(nm, "LAND_ARTILLERY") == 0) {
            st.m_land_artillery_type_idx = i;
        } else if (std::strcmp(nm, "LAND_PARADROP") == 0) {
            st.m_land_paradrop_type_idx = i;
        }
    }
}

static bool seat_cap_xy (const GameState& st, u16 seat, u16* ox, u16* oy) {
    if (ox == nullptr || oy == nullptr || st.m_player_states == nullptr || seat >= st.m_player_n) {
        return false;
    }
    const u16 mi = st.m_player_states[seat].m_muster_city;
    if (mi != U16_KEY_NULL) {
        const City* mc = st.m_cities.get_city(mi);
        if (mc != nullptr && mc->get_owner() == seat) {
            *ox = mc->get_x();
            *oy = mc->get_y();
            return true;
        }
    }
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        *ox = c->get_x();
        *oy = c->get_y();
        return true;
    }
    return false;
}

static bool is_muster_city (const GameState& st, u16 seat, u16 city_idx) {
    if (st.m_player_states == nullptr || seat >= st.m_player_n) {
        return false;
    }
    return st.m_player_states[seat].m_muster_city == city_idx;
}

static void assign_muster_caps (GameState& st) {
    if (st.m_player_states == nullptr) {
        return;
    }
    for (u16 s = 0u; s < st.m_player_n; ++s) {
        st.m_player_states[s].m_muster_city = U16_KEY_NULL;
    }
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr) {
            continue;
        }
        const u16 own = c->get_owner();
        if (own >= st.m_player_n) {
            continue;
        }
        if (st.m_player_states[own].m_muster_city == U16_KEY_NULL) {
            st.m_player_states[own].m_muster_city = i;
        }
    }
}

static bool pick_near_enemy (const GameState& st, u16 seat, u16* out_enemy) {
    if (out_enemy == nullptr || st.m_player_states == nullptr) {
        return false;
    }
    u16 sx = 0u;
    u16 sy = 0u;
    if (!seat_cap_xy(st, seat, &sx, &sy)) {
        return false;
    }
    u32 best_d = 0xFFFFFFFFu;
    u16 best = U16_KEY_NULL;
    for (u16 e = 0u; e < st.m_player_n; ++e) {
        if (e == seat || st.m_player_states[e].m_is_active == 0u) {
            continue;
        }
        if (st.m_player_states[e].m_lucky != 0u) {
            continue;
        }
        u16 ex = 0u;
        u16 ey = 0u;
        if (!seat_cap_xy(st, e, &ex, &ey)) {
            continue;
        }
        const u32 adx = sx > ex ? static_cast<u32>(sx - ex) : static_cast<u32>(ex - sx);
        const u32 ady = sy > ey ? static_cast<u32>(sy - ey) : static_cast<u32>(ey - sy);
        const u32 d = adx + ady;
        if (d < best_d) {
            best_d = d;
            best = e;
        }
    }
    if (best == U16_KEY_NULL) {
        return false;
    }
    *out_enemy = best;
    return true;
}

static bool spawn_xy (
    GameState& st,
    u16 seat,
    u16 x,
    u16 y,
    const u16* typ,
    const u16* cnt,
    u16 typ_n,
    bool arty_first) {
    for (u16 i = 0u; i < typ_n; ++i) {
        const u16 t = arty_first ? static_cast<u16>(typ_n - 1u - i) : i;
        if (cnt[t] == 0u || typ[t] == U16_KEY_NULL) {
            continue;
        }
        for (u16 k = 0u; k < cnt[t]; ++k) {
            if (!st.spawn(x, y, seat, &typ[t], 1u)) {
                return false;
            }
        }
    }
    return true;
}

static bool spawn_seat (
    GameState& st,
    u16 seat,
    const u16* typ,
    const u16* cnt,
    u16 typ_n,
    bool skip_muster) {
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != seat) {
            continue;
        }
        if (skip_muster && is_muster_city(st, seat, i)) {
            continue;
        }
        if (!spawn_xy(st, seat, c->get_x(), c->get_y(), typ, cnt, typ_n, false)) {
            return false;
        }
    }
    return true;
}

static u16 fill_own_cities (const GameState& st, u16 seat, u16* out, u16 cap) {
    if (out == nullptr || cap == 0u) {
        return 0u;
    }
    u16 n = 0u;
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0u; i < cn && n < cap; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c != nullptr && c->get_owner() == seat) {
            out[n++] = i;
        }
    }
    return n;
}

static bool spawn_one (
    GameState& st,
    u16 seat,
    u16 x,
    u16 y,
    u16 typ,
    bool as_def) {
    if (typ == U16_KEY_NULL) {
        return false;
    }
    UnitAddKey key = UnitAddKey::None();
    if (!UnitMovementMng::place_on_tile(st, x, y, seat, typ, &key) || !key.is_valid()) {
        return false;
    }
    if (as_def) {
        UnitAddStruct* u = st.m_units.get_unit_add(key);
        if (u == nullptr) {
            return false;
        }
        u->m_is_city_defense = 1u;
    }
    return true;
}

static bool spawn_def_screen (GameState& st, u16 seat, u16 def_typ) {
    u16 own[k_own_cap];
    const u16 own_n = fill_own_cities(st, seat, own, k_own_cap);
    for (u16 i = 0u; i < own_n; ++i) {
        const City* c = st.m_cities.get_city(own[i]);
        if (c == nullptr) {
            return false;
        }
        if (!spawn_one(st, seat, c->get_x(), c->get_y(), def_typ, true)) {
            return false;
        }
    }
    return true;
}

static bool seed_units (GameState& st, const u16 typ[3], u16 target) {
    reset_units(st);
    if (target >= st.m_player_n || st.m_player_states[target].m_is_active == 0u) {
        return false;
    }
    u16 def_typ = st.m_land_defense_type_idx;
    if (def_typ == U16_KEY_NULL) {
        def_typ = typ[0];
    }
    if (!spawn_def_screen(st, target, def_typ)) {
        return false;
    }
    for (u16 seat = 0u; seat < st.m_player_n; ++seat) {
        if (seat == target || st.m_player_states[seat].m_is_active == 0u) {
            continue;
        }
        if (!spawn_seat(st, seat, typ, G_OTHER_N, 3u, false)) {
            return false;
        }
    }
    return true;
}

static void inject_turn (
    GameState& st,
    u16 seat,
    const u16 typ[3],
    u32 gen_int,
    u16* rot,
    u32 inj[3]) {
    if (rot == nullptr || inj == nullptr || gen_int == 0u) {
        return;
    }
    u16 own[k_own_cap];
    const u16 own_n = fill_own_cities(st, seat, own, k_own_cap);
    for (u16 i = 0u; i < own_n; ++i) {
        if ((static_cast<u32>(i) % gen_int) != 0u) {
            continue;
        }
        const City* c = st.m_cities.get_city(own[i]);
        if (c == nullptr) {
            continue;
        }
        const u16 ti = static_cast<u16>((*rot) % 3u);
        *rot = static_cast<u16>((*rot + 1u) % 3u);
        if (typ[ti] == U16_KEY_NULL) {
            continue;
        }
        if (!spawn_one(st, seat, c->get_x(), c->get_y(), typ[ti], false)) {
            continue;
        }
        ++inj[ti];
    }
}

static void tick_city_feed (GameState& st) {
    CityMusterGrad::handle(st);
}

static void tick_war_pipe (GameState& st) {
    CityMusterGrad::handle(st);
    EmpireMuster::handle(st);
    WarTurnHandler::handle(st);
}

static u32 unit_n_cap (const GameState& st, u16 seat) {
    u16 x = 0u;
    u16 y = 0u;
    if (!seat_cap_xy(st, seat, &x, &y)) {
        return 0u;
    }
    u32 n = 0u;
    u16 cur = st.m_map.get_unit_hd(x, y);
    while (cur != U16_KEY_NULL) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(cur));
        if (u == nullptr) {
            break;
        }
        const u16 nxt = u->m_next_unit_on_tile;
        if (static_cast<u16>(u->m_player_idx) == seat && u->m_x != U16_KEY_NULL) {
            UnitAddKey g = UnitAddKey::from_raw(cur);
            while (g.is_valid()) {
                const UnitAddStruct* gu = st.m_units.get_unit_add(g);
                if (gu == nullptr) {
                    break;
                }
                if (static_cast<u16>(gu->m_player_idx) == seat && gu->m_health > 0u) {
                    ++n;
                }
                if (gu->m_next_unit_in_group == U16_KEY_NULL) {
                    break;
                }
                g = UnitAddKey::from_raw(gu->m_next_unit_in_group);
            }
        }
        cur = nxt;
    }
    return n;
}

static u16 find_lucky (const GameState& st) {
    for (u16 s = 0u; s < st.m_player_n; ++s) {
        if (st.m_player_states[s].m_lucky != 0u && st.m_player_states[s].m_is_active != 0u) {
            return s;
        }
    }
    return U16_KEY_NULL;
}

static u16 collect_luckies (const GameState& st, u16* out, u16 cap) {
    if (out == nullptr || cap == 0u) {
        return 0u;
    }
    u16 n = 0u;
    for (u16 s = 0u; s < st.m_player_n && n < cap; ++s) {
        if (st.m_player_states[s].m_lucky != 0u && st.m_player_states[s].m_is_active != 0u) {
            out[n++] = s;
        }
    }
    return n;
}

static u32 unit_n_seat (const GameState& st, u16 seat) {
    u32 n = 0u;
    const u16 head = st.m_units.get_head_unit_add_idx();
    for (u16 k = 0u; k < head; ++k) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(k));
        if (u != nullptr && u->m_x != U16_KEY_NULL && static_cast<u16>(u->m_player_idx) == seat) {
            ++n;
        }
    }
    return n;
}

static u32 unit_n_dep (const GameState& st, u16 seat) {
    u32 n = 0u;
    const u16 head = st.m_units.get_head_unit_add_idx();
    for (u16 k = 0u; k < head; ++k) {
        const UnitAddStruct* u = st.m_units.get_unit_add(UnitAddKey::from_raw(k));
        if (u == nullptr || u->m_x == U16_KEY_NULL || static_cast<u16>(u->m_player_idx) != seat) {
            continue;
        }
        if (u->m_in_campaign != 0u || u->m_in_army != 0u) {
            ++n;
        }
    }
    return n;
}

static bool save_end_state (GameState& st, cstr out_dir, u16 seat) {
    if (out_dir == nullptr) {
        return false;
    }
    char map_p[768];
    char units_p[768];
    char cities_p[768];
    char players_p[768];
    const unsigned s = static_cast<unsigned>(seat);
    if (std::snprintf(map_p, sizeof(map_p), "%s/s%u_end_map.bin", out_dir, s) <= 0
        || std::snprintf(units_p, sizeof(units_p), "%s/s%u_end_units.bin", out_dir, s) <= 0
        || std::snprintf(cities_p, sizeof(cities_p), "%s/s%u_end_cities.bin", out_dir, s) <= 0
        || std::snprintf(players_p, sizeof(players_p), "%s/s%u_end_players.bin", out_dir, s) <= 0) {
        return false;
    }
    if (!GameIo::save_map_tiles(map_p, st.m_map)
        || !GameIo::save_units(units_p, st.m_units)
        || !GameIo::save_cities(cities_p, st.m_cities)
        || !GameIo::save_players(players_p, st)) {
        return false;
    }
    std::printf(
        "end_save: %s\n          %s\n          %s\n          %s\n",
        map_p, units_p, cities_p, players_p);
    return true;
}

static void probe_mock_siege (GameState& st, u16 lucky, u16 enemy) {
    if (enemy == U16_KEY_NULL) {
        return;
    }
    MockMusterSiege mock;
    if (!mock.collect(st, lucky) || !mock.ok()) {
        std::printf("mock_probe collect fail army_n=%u\n", static_cast<unsigned>(mock.army_n()));
        return;
    }
    const u16 an0 = mock.army_n();
    const u16 br0 = mock.barrage_n(st);
    u16 tx = 0u;
    u16 ty = 0u;
    bool got = false;
    const u16 cn = st.m_cities.get_city_count();
    for (u16 i = 0u; i < cn; ++i) {
        const City* c = st.m_cities.get_city(i);
        if (c == nullptr || c->get_owner() != enemy) {
            continue;
        }
        tx = c->get_x();
        ty = c->get_y();
        got = true;
        break;
    }
    if (!got) {
        std::printf("mock_probe no enemy city army_n=%u barrage=%u\n",
            static_cast<unsigned>(an0), static_cast<unsigned>(br0));
        return;
    }
    MockSiegeRslt r = {};
    const bool ok = mock.siege(st, tx, ty, &r);
    std::printf(
        "mock_probe city=(%u,%u) collect_n=%u barrage=%u ok=%u taken=%u army0=%u live=%u def0=%u def_live=%u after_n=%u\n",
        static_cast<unsigned>(tx), static_cast<unsigned>(ty),
        static_cast<unsigned>(an0), static_cast<unsigned>(br0),
        ok ? 1u : 0u, r.m_taken ? 1u : 0u,
        static_cast<unsigned>(r.m_army_n0), static_cast<unsigned>(r.m_army_live),
        static_cast<unsigned>(r.m_def_n0), static_cast<unsigned>(r.m_def_live),
        static_cast<unsigned>(mock.army_n()));
}

static u16 try_engage (GameState& st, u16 lucky) {
    if (lucky >= st.m_player_n || WarTurnHandler::is_engaged(lucky)) {
        return U16_KEY_NULL;
    }
    if (st.m_player_states[lucky].m_at_war != 0u) {
        st.m_player_states[lucky].m_at_war = 0u;
    }
    u16 enemy = U16_KEY_NULL;
    if (!WarTurnHandler::pick_enemy(st, lucky, &enemy)) {
        if (!pick_near_enemy(st, lucky, &enemy)) {
            return U16_KEY_NULL;
        }
    }
    if (WarTurnHandler::engage(st, lucky, enemy)) {
        st.m_player_states[lucky].m_at_war = 1u;
        return enemy;
    }
    return U16_KEY_NULL;
}

static int run_one_seat (
    const RuntimeStatics& rst,
    cstr map_p,
    cstr cities_p,
    cstr players_p,
    cstr out_dir,
    const u16 typ[3],
    const char names[3][64],
    u16 target,
    u32 turn0,
    u32 run_n,
    u32 feed_warm,
    u32 gen_int,
    u32 unit_lvl) {
    if (!TechAgeMng::ready() && !TechAgeMng::setup(rst)) {
        std::printf("war_harness_save_mk2: TechAgeMng::setup failed seat=%u\n", static_cast<unsigned>(target));
        return 1;
    }
    GameState st;
    st.m_statics = &rst;
    if (!GameIo::load_map_tiles(map_p, st.m_map)) {
        std::printf("war_harness_save_mk2: load map failed seat=%u (%s)\n",
            static_cast<unsigned>(target), map_p);
        st.clear();
        return 1;
    }
    if (!GameIo::load_cities(cities_p, st.m_cities)) {
        std::printf("war_harness_save_mk2: load cities failed seat=%u (%s)\n",
            static_cast<unsigned>(target), cities_p);
        st.clear();
        return 1;
    }
    if (!GameIo::load_players(players_p, st)) {
        std::printf("war_harness_save_mk2: load players failed seat=%u (%s)\n",
            static_cast<unsigned>(target), players_p);
        st.clear();
        return 1;
    }
    if (target >= st.m_player_n || st.m_player_states[target].m_is_active == 0u) {
        std::printf("war_harness_save_mk2: bad target_seat=%u\n", static_cast<unsigned>(target));
        st.clear();
        return 1;
    }
    st.m_current_turn = turn0;
    st.m_turn_limit = turn0 + run_n + feed_warm;
    st.m_players_remaining = st.m_player_n;
    if (!st.m_combat_mods.setup(rst)) {
        std::printf("war_harness_save_mk2: CombatMods::setup failed seat=%u\n", static_cast<unsigned>(target));
        st.clear();
        return 1;
    }
    cache_land_type_idxs(st);
    assign_muster_caps(st);
    if (!seed_units(st, typ, target)) {
        std::printf("war_harness_save_mk2: seed_units failed seat=%u\n", static_cast<unsigned>(target));
        st.clear();
        return 1;
    }
    {
        const u16 lvl_n = rst.unit_level().get_item_count();
        u8 lvl = static_cast<u8>(unit_lvl);
        if (lvl_n > 0u && unit_lvl >= static_cast<u32>(lvl_n)) {
            lvl = static_cast<u8>(lvl_n - 1u);
        }
        set_target_unit_lvl(st, lvl);
    }
    for (u16 s = 0u; s < st.m_player_n; ++s) {
        st.m_player_states[s].m_at_war = 0u;
        st.m_player_states[s].m_ai_controlled = (s == target) ? 1u : 0u;
    }
    const u16 w = st.m_map.width();
    const u16 h = st.m_map.height();
    WhiteboardMng::init(w, h);
    if (!TileAttrTables::ready() && !TileAttrTables::setup(rst)) {
        std::printf("war_harness_save_mk2: TileAttrTables failed seat=%u\n", static_cast<unsigned>(target));
        WhiteboardMng::terminate();
        st.clear();
        return 1;
    }
    if (!UnitMovementMng::setup_mvt_costs(rst)
        || !MvtPtsBoostMng::setup(st.m_player_n)
        || !CombatMng::setup(rst)
        || !UnitRosterMng::setup(rst)
        || !UnitUtilityHelper::setup(rst)) {
        std::printf("war_harness_save_mk2: combat/mvt setup failed seat=%u\n", static_cast<unsigned>(target));
        CombatMng::clear();
        UnitRosterMng::clear();
        UnitUtilityHelper::clear();
        WhiteboardMng::terminate();
        st.clear();
        return 1;
    }
    UnitMovementMng::bind_state(&st);
    TileEntryResolver::bind_state(&st);
    PlayerLedger::bind_state(&st);
    City::bind_player_states(st.m_player_states, st.m_player_n);
    MvtPtsBoostMng::refresh(st);
    ProfDbgSetup::setup(out_dir);
    if (!WarTurnHandler::begin(st)) {
        std::printf("war_harness_save_mk2: WarTurnHandler::begin failed seat=%u\n", static_cast<unsigned>(target));
        UnitUtilityHelper::clear();
        UnitRosterMng::clear();
        CombatMng::clear();
        MvtPtsBoostMng::clear();
        WhiteboardMng::terminate();
        st.clear();
        return 1;
    }
    if (!CityMusterGrad::begin(st)) {
        std::printf("war_harness_save_mk2: CityMusterGrad::begin failed seat=%u\n", static_cast<unsigned>(target));
        WarTurnHandler::clear();
        UnitUtilityHelper::clear();
        UnitRosterMng::clear();
        CombatMng::clear();
        MvtPtsBoostMng::clear();
        WhiteboardMng::terminate();
        st.clear();
        return 1;
    }
    const u16 c0 = city_n_owner(st.m_cities, target);
    const u16 o0 = city_n_other(st.m_cities, target);
    const u32 u0 = unit_n_seat(st, target);
    u16 inj_rot = 0u;
    u32 inj[3] = {0u, 0u, 0u};
    char img0[768];
    char img1[768];
    char trace_p[768];
    std::snprintf(img0, sizeof(img0), "%s/s%u_own_t%04u_start.ppm", out_dir,
        static_cast<unsigned>(target), turn0);
    std::snprintf(img1, sizeof(img1), "%s/s%u_own_t%04u_end.ppm", out_dir,
        static_cast<unsigned>(target), turn0 + run_n);
    std::snprintf(trace_p, sizeof(trace_p), "%s/s%u_war_harness.trace", out_dir,
        static_cast<unsigned>(target));
    if (!MapOwnSaveSnap::write(img0, st.m_map)) {
        std::printf("war_harness_save_mk2: write start map failed seat=%u\n", static_cast<unsigned>(target));
    }
    TRACE_SETUP((trace_p));
    std::printf(
        "\n=== target_seat=%u cities0=%u units0=%u feed_warm=%u gen_int=%u ===\n",
        static_cast<unsigned>(target), static_cast<unsigned>(c0), static_cast<unsigned>(u0),
        static_cast<unsigned>(feed_warm), static_cast<unsigned>(gen_int));
    std::printf(
        "land_def=%u land_atk=%u land_art=%u\n",
        static_cast<unsigned>(st.m_land_defense_type_idx),
        static_cast<unsigned>(st.m_land_attack_type_idx),
        static_cast<unsigned>(st.m_land_artillery_type_idx));
    for (u32 w_i = 0u; w_i < feed_warm; ++w_i) {
        st.m_current_turn = st.m_current_turn + 1u;
        MvtPtsBoostMng::refresh(st);
        inject_turn(st, target, typ, gen_int, &inj_rot, inj);
        tick_city_feed(st);
    }
    const u32 u_warm = unit_n_seat(st, target);
    const u32 u_cap = unit_n_cap(st, target);
    std::printf(
        "feed_warm done turn=%u units=%u cap_units=%u\n",
        static_cast<unsigned>(st.m_current_turn), static_cast<unsigned>(u_warm),
        static_cast<unsigned>(u_cap));
    u16 cur_enemy = try_engage(st, target);
    probe_mock_siege(st, target, cur_enemy);
    u32 engage_n = (cur_enemy != U16_KEY_NULL) ? 1u : 0u;
    u16 last_cities = c0;
    u16 peak_cities = c0;
    u32 gain_events = 0u;
    u32 disengage_n = 0u;
    if (cur_enemy != U16_KEY_NULL) {
        std::printf(
            "engage turn=%u enemy=%u enemy_cities=%u seat_cities=%u units=%u cap=%u\n",
            static_cast<unsigned>(st.m_current_turn), static_cast<unsigned>(cur_enemy),
            static_cast<unsigned>(city_n_owner(st.m_cities, cur_enemy)),
            static_cast<unsigned>(c0), static_cast<unsigned>(u_warm),
            static_cast<unsigned>(unit_n_cap(st, target)));
    }
    const auto t0 = std::chrono::steady_clock::now();
    for (u32 i = 0u; i < run_n; ++i) {
        st.m_current_turn = st.m_current_turn + 1u;
        MvtPtsBoostMng::refresh(st);
        const bool eng0 = WarTurnHandler::is_engaged(target);
        const u16 new_e = try_engage(st, target);
        if (new_e != U16_KEY_NULL) {
            cur_enemy = new_e;
            ++engage_n;
            std::printf(
                "\nengage turn=%u enemy=%u enemy_cities=%u seat_cities=%u units=%u cap=%u\n",
                st.m_current_turn, static_cast<unsigned>(cur_enemy),
                static_cast<unsigned>(city_n_owner(st.m_cities, cur_enemy)),
                static_cast<unsigned>(city_n_owner(st.m_cities, target)),
                static_cast<unsigned>(unit_n_seat(st, target)),
                static_cast<unsigned>(unit_n_cap(st, target)));
        }
        inject_turn(st, target, typ, gen_int, &inj_rot, inj);
        tick_war_pipe(st);
        const bool eng1 = WarTurnHandler::is_engaged(target);
        if (eng0 && !eng1) {
            ++disengage_n;
            std::printf(
                "\ndisengage turn=%u enemy=%u seat_cities=%u units=%u\n",
                st.m_current_turn,
                static_cast<unsigned>(cur_enemy),
                static_cast<unsigned>(city_n_owner(st.m_cities, target)),
                static_cast<unsigned>(unit_n_seat(st, target)));
            cur_enemy = U16_KEY_NULL;
        }
        const u16 cn = city_n_owner(st.m_cities, target);
        if (cn > last_cities) {
            ++gain_events;
            last_cities = cn;
            if (cn > peak_cities) {
                peak_cities = cn;
            }
        } else if (cn < last_cities) {
            last_cities = cn;
        }
        std::printf(
            "\rseat=%u turn %u/%u \033[92mcities=%u\033[0m units=%u dep=%u eng=%u enemy=%u  ",
            static_cast<unsigned>(target),
            st.m_current_turn, turn0 + feed_warm + run_n,
            static_cast<unsigned>(cn),
            static_cast<unsigned>(unit_n_seat(st, target)),
            static_cast<unsigned>(unit_n_dep(st, target)),
            eng1 ? 1u : 0u,
            static_cast<unsigned>(cur_enemy));
        std::fflush(stdout);
        (void)eng0;
    }
    std::printf("\n");
    const auto t1 = std::chrono::steady_clock::now();
    const double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    if (!MapOwnSaveSnap::write(img1, st.m_map)) {
        std::printf("war_harness_save_mk2: write end map failed seat=%u\n", static_cast<unsigned>(target));
    }
    const u16 c1 = city_n_owner(st.m_cities, target);
    const u32 u1 = unit_n_seat(st, target);
    const u16 gained = (c1 > c0) ? static_cast<u16>(c1 - c0) : 0u;
    const double pct = (o0 == 0u) ? 0.0 : (100.0 * static_cast<double>(gained) / static_cast<double>(o0));
    std::printf(
        "war_harness_save_mk2 turn0=%u run=%u target_seat=%u units=%u,%u,%u\n",
        turn0, run_n, static_cast<unsigned>(target),
        static_cast<unsigned>(typ[0]), static_cast<unsigned>(typ[1]), static_cast<unsigned>(typ[2]));
    std::printf(
        "cities seat %u -> %u (gained=%u peak=%u) other0=%u conquest_pct=%.2f loop_ms=%.1f\n",
        static_cast<unsigned>(c0), static_cast<unsigned>(c1), static_cast<unsigned>(gained),
        static_cast<unsigned>(peak_cities), static_cast<unsigned>(o0), pct, ms);
    std::printf(
        "units %u -> %u dep=%u engages=%u disengages=%u capture_events=%u\n",
        static_cast<unsigned>(u0), static_cast<unsigned>(u1),
        static_cast<unsigned>(unit_n_dep(st, target)),
        static_cast<unsigned>(engage_n), static_cast<unsigned>(disengage_n),
        static_cast<unsigned>(gain_events));
    const u32 inj_tot = inj[0] + inj[1] + inj[2];
    std::printf(
        "inject total=%u %s=%u %s=%u %s=%u gen_int=%u\n",
        static_cast<unsigned>(inj_tot),
        names[0], static_cast<unsigned>(inj[0]),
        names[1], static_cast<unsigned>(inj[1]),
        names[2], static_cast<unsigned>(inj[2]),
        static_cast<unsigned>(gen_int));
    std::printf("maps: %s\n      %s\ntrace: %s\n", img0, img1, trace_p);
    if (!save_end_state(st, out_dir, target)) {
        std::printf("war_harness_save_mk2: end save failed seat=%u\n", static_cast<unsigned>(target));
    }
    CityMusterGrad::clear();
    EmpireMuster::clear();
    WarTurnHandler::clear();
    UnitUtilityHelper::clear();
    UnitRosterMng::clear();
    CombatMng::clear();
    MvtPtsBoostMng::clear();
    WhiteboardMng::terminate();
    st.clear();
    return 0;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char** argv) {
    std::printf(
        "./war_harness_save_mk2_comp [turn=%u] [run_n=%u] [feed_warm=%u] [gen_int=%u] [target_seat=N|all] [composition=%s] [unit_lvl=0]\n",
        G_TURN, G_RUN, G_FEED_WARM, G_GEN_INT, G_COMP);
#if defined(LUCKY_SEAT_INSTANT_COMBAT_WIN)
    std::printf("instant_win=ON\n");
#else
    std::printf("instant_win=OFF\n");
#endif
    u32 turn0 = G_TURN;
    u32 run_n = G_RUN;
    u32 feed_warm = G_FEED_WARM;
    u32 gen_int = G_GEN_INT;
    u32 unit_lvl = 0u;
    char comp_s[256];
    char seat_s[64];
    seat_s[0] = '\0';
    std::snprintf(comp_s, sizeof(comp_s), "%s", G_COMP);
    for (int i = 1; i < argc; ++i) {
        cstr v = nullptr;
        if (arg_val(argv[i], "turn", &v)) {
            turn0 = static_cast<u32>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "run_n", &v)) {
            run_n = static_cast<u32>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "feed_warm", &v)) {
            feed_warm = static_cast<u32>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "gen_int", &v)) {
            gen_int = static_cast<u32>(std::strtoul(v, nullptr, 10));
            continue;
        }
        if (arg_val(argv[i], "target_seat", &v)) {
            std::snprintf(seat_s, sizeof(seat_s), "%s", v);
            continue;
        }
        if (arg_val(argv[i], "composition", &v)) {
            std::snprintf(comp_s, sizeof(comp_s), "%s", v);
            continue;
        }
        if (arg_val(argv[i], "unit_lvl", &v)) {
            unit_lvl = static_cast<u32>(std::strtoul(v, nullptr, 10));
            continue;
        }
        std::printf("war_harness_save_mk2: bad arg '%s' (want name=value)\n", argv[i]);
        return 1;
    }
    std::printf(
        "spawn target=def_screen_only other=%u/%u/%u per city; gen_int=%u; feed_warm=%u; unit_lvl=%u\n",
        static_cast<unsigned>(G_OTHER_N[0]), static_cast<unsigned>(G_OTHER_N[1]),
        static_cast<unsigned>(G_OTHER_N[2]), static_cast<unsigned>(gen_int),
        static_cast<unsigned>(feed_warm), static_cast<unsigned>(unit_lvl));
    char names[3][64];
    if (!parse_comp(comp_s, names)) {
        std::printf("war_harness_save_mk2: bad composition '%s' (want a,b,c)\n", comp_s);
        return 1;
    }
    EvalPaths paths;
    if (!paths.load(G_PATHS) || !paths.ok()) {
        std::printf("war_harness_save_mk2: EvalPaths load failed\n");
        return 1;
    }
    char map_p[512];
    char cities_p[512];
    char players_p[512];
    if (!paths.map_path(turn0, map_p, sizeof(map_p))
        || !paths.cities_path(turn0, cities_p, sizeof(cities_p))
        || !paths.players_path(turn0, players_p, sizeof(players_p))) {
        std::printf("war_harness_save_mk2: path build failed\n");
        return 1;
    }
    {
        std::FILE* fp = std::fopen(map_p, "rb");
        if (fp == nullptr) {
            std::printf("war_harness_save_mk2: missing save turn=%u (%s)\n", turn0, map_p);
            return 1;
        }
        std::fclose(fp);
    }
    char eval_dir[512];
    char data_dir[512];
    char out_dir[512];
    if (!paths.eval_dir(eval_dir, sizeof(eval_dir))
        || !paths.data_dir(G_DATA, data_dir, sizeof(data_dir))) {
        std::printf("war_harness_save_mk2: out path failed\n");
        return 1;
    }
    if (std::snprintf(out_dir, sizeof(out_dir), "%s/%s", eval_dir, G_DATA) <= 0
        || !mkdir_deep(out_dir) || !mkdir_deep(data_dir)) {
        std::printf("war_harness_save_mk2: mkdir failed\n");
        return 1;
    }
    RuntimeStaticLoader loader;
    if (!loader.load(G_RT_LIB, G_RT_DATA)) {
        std::printf("war_harness_save_mk2: runtime statics failed\n");
        return 1;
    }
    const RuntimeStatics& rst = loader.statics();
    if (!TechAgeMng::setup(rst)) {
        std::printf("war_harness_save_mk2: TechAgeMng::setup failed\n");
        return 1;
    }
    u16 typ[3] = {U16_KEY_NULL, U16_KEY_NULL, U16_KEY_NULL};
    for (u16 i = 0u; i < 3u; ++i) {
        typ[i] = unit_typ(rst, names[i]);
        if (typ[i] == U16_KEY_NULL) {
            std::printf("war_harness_save_mk2: unknown unit '%s'\n", names[i]);
            TechAgeMng::clear();
            return 1;
        }
    }
    GameState peek;
    peek.m_statics = &rst;
    if (!GameIo::load_map_tiles(map_p, peek.m_map)
        || !GameIo::load_cities(cities_p, peek.m_cities)
        || !GameIo::load_players(players_p, peek)) {
        std::printf("war_harness_save_mk2: peek load failed turn=%u\n", turn0);
        peek.clear();
        TechAgeMng::clear();
        return 1;
    }
    u16 luckies[64];
    const u16 lucky_n = collect_luckies(peek, luckies, 64u);
    const u16 def_seat = find_lucky(peek);
    peek.clear();
    if (!TechAgeMng::setup(rst)) {
        std::printf("war_harness_save_mk2: TechAgeMng::setup after peek failed\n");
        return 1;
    }
    if (def_seat == U16_KEY_NULL || lucky_n == 0u) {
        std::printf("war_harness_save_mk2: no lucky seat\n");
        TechAgeMng::clear();
        return 1;
    }
    u16 run_seats[64];
    u16 run_n_seats = 0u;
    const bool seat_all = (seat_s[0] != '\0' && std::strcmp(seat_s, "all") == 0);
    if (seat_all) {
        for (u16 i = 0u; i < lucky_n; ++i) {
            run_seats[run_n_seats++] = luckies[i];
        }
    } else if (seat_s[0] != '\0') {
        const u16 want = static_cast<u16>(std::strtoul(seat_s, nullptr, 10));
        bool ok = false;
        for (u16 i = 0u; i < lucky_n; ++i) {
            if (luckies[i] == want) {
                ok = true;
                break;
            }
        }
        if (!ok) {
            std::printf("war_harness_save_mk2: target_seat=%u is not an active lucky seat\n",
                static_cast<unsigned>(want));
            TechAgeMng::clear();
            return 1;
        }
        run_seats[run_n_seats++] = want;
    } else {
        run_seats[run_n_seats++] = def_seat;
    }
    std::printf("target_seat mode=%s run_n_seats=%u default=%u luckies=%u\n",
        seat_all ? "all" : (seat_s[0] != '\0' ? seat_s : "default"),
        static_cast<unsigned>(run_n_seats), static_cast<unsigned>(def_seat),
        static_cast<unsigned>(lucky_n));
    int rc = 0;
    for (u16 i = 0u; i < run_n_seats; ++i) {
        const int one = run_one_seat(
            rst, map_p, cities_p, players_p, out_dir, typ, names, run_seats[i],
            turn0, run_n, feed_warm, gen_int, unit_lvl);
        if (one != 0) {
            rc = one;
        }
    }
    TechAgeMng::clear();
    return rc;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
