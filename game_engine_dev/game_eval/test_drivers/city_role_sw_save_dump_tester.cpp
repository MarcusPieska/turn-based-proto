//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cerrno>
#include <sys/stat.h>
#include <sys/types.h>

#include "city.h"
#include "city_array.h"
#include "city_role_static_key.h"
#include "eval_driver.h"
#include "eval_need.h"
#include "game_array_simple.h"
#include "game_io.h"
#include "game_state.h"
#include "map_own_save_snap.h"
#include "runtime_static_loader.h"
#include "runtime_statics.h"
#include "small_wonder_static_key.h"
#include "tech_age_mng.h"

//================================================================================================================================
//=> - Paths -
//================================================================================================================================

static const char* G_PATHS = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/eval_paths.txt";
static const char* G_DATA_NAME = "city-role-sw-save-dump";
static const char* G_PLOT = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/test_drivers/annotate_map.py";
static const char* G_RT_LIB = "/home/w/Projects/rts-proto/game_engine_dev/data_io/runtime_static_loader_lib.so";
static const char* G_RT_DATA = "/home/w/Projects/rts-proto/game_engine_dev/";

//================================================================================================================================
//=> - Seat filter -
//================================================================================================================================

static u16 g_seat_filter = U16_KEY_NULL;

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

static bool mkdir_p (cstr path) {
    if (path == nullptr) {
        return false;
    }
    return ::mkdir(path, 0755) == 0 || errno == EEXIST;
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
    for (u32 i = 1; i < n; ++i) {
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

static void free_seats (PlayerState*& seats, u16& n) {
    if (seats == nullptr) {
        n = 0;
        return;
    }
    for (u16 i = 0; i < n; ++i) {
        delete[] seats[i].m_small_wonder_city;
        seats[i].m_small_wonder_city = nullptr;
        delete[] seats[i].m_small_wonder_plan;
        seats[i].m_small_wonder_plan = nullptr;
        delete[] seats[i].m_city_roles;
        seats[i].m_city_roles = nullptr;
        seats[i].m_city_role_n = 0;
        seats[i].m_city_role_cap = 0;
        delete seats[i].m_explored_overlay;
        seats[i].m_explored_overlay = nullptr;
        delete seats[i].m_techs_researched;
        seats[i].m_techs_researched = nullptr;
        delete seats[i].m_civics_adopted;
        seats[i].m_civics_adopted = nullptr;
        delete seats[i].m_tech_age;
        seats[i].m_tech_age = nullptr;
        seats[i].m_res_ledger.clear();
    }
    delete[] seats;
    seats = nullptr;
    n = 0;
}

static cstr role_name (const RuntimeStatics& st, u16 role) {
    const u16 n = st.city_role().get_item_count();
    if (role >= n) {
        return "?";
    }
    cstr nm = st.city_role().get_name(CityRoleStaticDataKey::from_raw(role));
    return (nm != nullptr) ? nm : "?";
}

static cstr sw_name (const RuntimeStatics& st, u16 sw) {
    const u16 n = st.small_wonder().get_item_count();
    if (sw >= n) {
        return "?";
    }
    cstr nm = st.small_wonder().get_name(SmallWonderStaticDataKey::from_raw(sw));
    return (nm != nullptr) ? nm : "?";
}

static void print_seat (
    const PlayerState& ps,
    u16 seat,
    const CityArray& cities,
    const RuntimeStatics& st,
    u16 sw_n) {
    std::printf("seat=%u role_n=%u/%u\n",
        static_cast<u32>(seat),
        static_cast<u32>(ps.m_city_role_n),
        static_cast<u32>(ps.m_city_role_cap));
    if (ps.m_city_roles == nullptr || ps.m_city_role_n == 0u) {
        return;
    }
    for (u16 i = 0; i < ps.m_city_role_n; ++i) {
        const CityRoleAssign& a = ps.m_city_roles[i];
        const City* c = cities.get_city(a.m_city);
        if (c == nullptr) {
            std::printf("  role=%s city=%u (missing)\n",
                role_name(st, a.m_role), static_cast<u32>(a.m_city));
            continue;
        }
        std::printf("  role=%s city=%u xy=(%u,%u)\n",
            role_name(st, a.m_role),
            static_cast<u32>(a.m_city),
            static_cast<u32>(c->get_x()),
            static_cast<u32>(c->get_y()));
        u16 built_n = 0u;
        if (ps.m_small_wonder_city != nullptr) {
            for (u16 s = 0; s < sw_n; ++s) {
                if (ps.m_small_wonder_city[s] != a.m_city) {
                    continue;
                }
                std::printf("    built SW: %s\n", sw_name(st, s));
                built_n = static_cast<u16>(built_n + 1u);
            }
        }
        if (built_n == 0u) {
            std::printf("    built SW: (none)\n");
        }
    }
}

static bool wr_role_anno (
    cstr path,
    u32 turn,
    const PlayerState* seats,
    u16 seat_n,
    const CityArray& cities,
    u16 seat_filter) {
    if (path == nullptr || seats == nullptr) {
        return false;
    }
    std::FILE* fp = std::fopen(path, "w");
    if (fp == nullptr) {
        return false;
    }
    std::fprintf(fp, "# city_role_sw_save_dump roles turn=%u\n", turn);
    std::fprintf(fp, "# fmt: x y @20  (red heat-dot; annotate --dot-r-in=3 --dot-r-out=4)\n");
    u16 wrote = 0u;
    for (u16 seat = 0; seat < seat_n; ++seat) {
        if (seat_filter != U16_KEY_NULL && seat != seat_filter) {
            continue;
        }
        const PlayerState& ps = seats[seat];
        if (ps.m_city_roles == nullptr) {
            continue;
        }
        for (u16 i = 0; i < ps.m_city_role_n; ++i) {
            const City* c = cities.get_city(ps.m_city_roles[i].m_city);
            if (c == nullptr) {
                continue;
            }
            std::fprintf(fp, "%u %u @20\n",
                static_cast<u32>(c->get_x()), static_cast<u32>(c->get_y()));
            wrote = static_cast<u16>(wrote + 1u);
        }
    }
    (void)wrote;
    std::fclose(fp);
    return true;
}

static bool run_annotate (cstr img, cstr anno, cstr out) {
    char cmd[1536];
    if (std::snprintf(cmd, sizeof(cmd),
            "python3 \"%s\" \"%s\" \"%s\" \"%s\" --dot-r-in 3 --dot-r-out 4",
            G_PLOT, img, anno, out) <= 0) {
        return false;
    }
    return std::system(cmd) == 0;
}

//================================================================================================================================
//=> - CityRoleSwSaveDumpTester -
//================================================================================================================================

class CityRoleSwSaveDumpTester : public EvalDriver {
public:
    CityRoleSwSaveDumpTester ();

protected:
    int run () override;
};

static EvalNeed make_need () {
    EvalNeed n;
    n.save_seq();
    return n;
}

CityRoleSwSaveDumpTester::CityRoleSwSaveDumpTester ()
    : EvalDriver(make_need()) {
}

int CityRoleSwSaveDumpTester::run () {
    const u16 save_n = paths().save_turn_n();
    if (save_n < 1) {
        std::printf("city_role_sw_save_dump: bad sizes saves=%u\n", static_cast<u32>(save_n));
        return 1;
    }
    const u32 turn = paths().save_turn_at(static_cast<u16>(save_n - 1u));
    RuntimeStaticLoader loader;
    if (!loader.load(G_RT_LIB, G_RT_DATA)) {
        std::printf("city_role_sw_save_dump: cannot load runtime statics\n");
        return 1;
    }
    if (!TechAgeMng::setup(loader.statics())) {
        std::printf("city_role_sw_save_dump: TechAgeMng::setup failed\n");
        return 1;
    }
    char eval_dir[512];
    char data_dir[512];
    if (!paths().eval_dir(eval_dir, sizeof(eval_dir))
        || !paths().data_dir(G_DATA_NAME, data_dir, sizeof(data_dir))) {
        std::printf("city_role_sw_save_dump: bad out paths\n");
        TechAgeMng::clear();
        return 1;
    }
    if (!mkdir_deep(eval_dir) || !mkdir_deep(data_dir)) {
        std::printf("city_role_sw_save_dump: cannot mkdir under %s\n", paths().out_root());
        TechAgeMng::clear();
        return 1;
    }
    char map_p[512];
    char players_p[512];
    char cities_p[512];
    if (!paths().map_path(turn, map_p, sizeof(map_p))
        || !paths().players_path(turn, players_p, sizeof(players_p))
        || !paths().cities_path(turn, cities_p, sizeof(cities_p))) {
        std::printf("city_role_sw_save_dump: bad map/players/cities path turn=%u\n", turn);
        TechAgeMng::clear();
        return 1;
    }
    char img_p[512];
    char anno_p[512];
    char out_p[512];
    if (std::snprintf(img_p, sizeof(img_p), "%s/map_own_t%04u.ppm", eval_dir, turn) <= 0
        || std::snprintf(anno_p, sizeof(anno_p), "%s/anno_roles_t%04u.txt", data_dir, turn) <= 0
        || std::snprintf(out_p, sizeof(out_p), "%s/city_role_sw_t%04u.png", eval_dir, turn) <= 0) {
        std::printf("city_role_sw_save_dump: bad out paths\n");
        TechAgeMng::clear();
        return 1;
    }
    std::printf("city_role_sw_save_dump turn=%u seat_filter=%s\n",
        turn,
        (g_seat_filter == U16_KEY_NULL) ? "all" : "set");
    if (g_seat_filter != U16_KEY_NULL) {
        std::printf("city_role_sw_save_dump seat=%u\n", static_cast<u32>(g_seat_filter));
    }
    GameArraySimple map;
    if (!GameIo::load_map_tiles(map_p, map)) {
        std::printf("city_role_sw_save_dump: load_map failed %s\n", map_p);
        TechAgeMng::clear();
        return 1;
    }
    if (!MapOwnSaveSnap::write(img_p, map)) {
        std::printf("city_role_sw_save_dump: map write failed\n");
        TechAgeMng::clear();
        return 1;
    }
    std::printf("wrote %s\n", img_p);
    PlayerState* seats = nullptr;
    u16 seat_n = 0;
    if (!GameIo::load_players(players_p, seats, seat_n)) {
        std::printf("city_role_sw_save_dump: load_players failed %s\n", players_p);
        TechAgeMng::clear();
        return 1;
    }
    CityArray cities;
    if (!GameIo::load_cities(cities_p, cities)) {
        std::printf("city_role_sw_save_dump: load_cities failed %s\n", cities_p);
        free_seats(seats, seat_n);
        TechAgeMng::clear();
        return 1;
    }
    if (g_seat_filter != U16_KEY_NULL && g_seat_filter >= seat_n) {
        std::printf("city_role_sw_save_dump: seat=%u out of range seat_n=%u\n",
            static_cast<u32>(g_seat_filter), static_cast<u32>(seat_n));
        free_seats(seats, seat_n);
        TechAgeMng::clear();
        return 1;
    }
    const RuntimeStatics& st = loader.statics();
    const u16 sw_n = st.small_wonder().get_item_count();
    std::printf("--- role cities / built SWs ---\n");
    for (u16 seat = 0; seat < seat_n; ++seat) {
        if (g_seat_filter != U16_KEY_NULL && seat != g_seat_filter) {
            continue;
        }
        print_seat(seats[seat], seat, cities, st, sw_n);
    }
    if (!wr_role_anno(anno_p, turn, seats, seat_n, cities, g_seat_filter)) {
        std::printf("city_role_sw_save_dump: anno write failed\n");
        free_seats(seats, seat_n);
        TechAgeMng::clear();
        return 1;
    }
    free_seats(seats, seat_n);
    std::printf("wrote %s\n", anno_p);
    std::fflush(stdout);
    if (!run_annotate(img_p, anno_p, out_p)) {
        std::printf("city_role_sw_save_dump: annotate failed\n");
        TechAgeMng::clear();
        return 1;
    }
    TechAgeMng::clear();
    std::printf("city_role_sw_save_dump ok turn=%u map=%s\n", turn, out_p);
    return 0;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
        cstr v = nullptr;
        if (arg_val(argv[i], "seat", &v)) {
            g_seat_filter = static_cast<u16>(std::strtoul(v, nullptr, 10));
            continue;
        }
        std::printf("city_role_sw_save_dump: bad arg '%s' (want seat=N)\n", argv[i]);
        return 1;
    }
    CityRoleSwSaveDumpTester t;
    return t.go(G_PATHS);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
