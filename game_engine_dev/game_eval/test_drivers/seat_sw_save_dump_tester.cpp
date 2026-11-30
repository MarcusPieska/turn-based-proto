//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "bit_array.h"
#include "city.h"
#include "city_array.h"
#include "city_role_static_key.h"
#include "eval_driver.h"
#include "eval_need.h"
#include "game_io.h"
#include "game_state.h"
#include "item_reqs.h"
#include "runtime_static_loader.h"
#include "runtime_statics.h"
#include "small_wonder_static_key.h"
#include "tech_age_mng.h"
#include "tech_static_key.h"

//================================================================================================================================
//=> - Paths -
//================================================================================================================================

static const char* G_PATHS = "/home/w/Projects/rts-proto/game_engine_dev/game_eval/eval_paths.txt";
static const char* G_RT_LIB = "/home/w/Projects/rts-proto/game_engine_dev/data_io/runtime_static_loader_lib.so";
static const char* G_RT_DATA = "/home/w/Projects/rts-proto/game_engine_dev/";

//================================================================================================================================
//=> - Seat arg -
//================================================================================================================================

static u16 g_seat = U16_KEY_NULL;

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

static cstr sw_name (const RuntimeStatics& st, u16 sw) {
    const u16 n = st.small_wonder().get_item_count();
    if (sw >= n) {
        return "?";
    }
    cstr nm = st.small_wonder().get_name(SmallWonderStaticDataKey::from_raw(sw));
    return (nm != nullptr) ? nm : "?";
}

static cstr role_name (const RuntimeStatics& st, u16 role) {
    const u16 n = st.city_role().get_item_count();
    if (role >= n) {
        return "?";
    }
    cstr nm = st.city_role().get_name(CityRoleStaticDataKey::from_raw(role));
    return (nm != nullptr) ? nm : "?";
}

static cstr tech_name (const RuntimeStatics& st, u16 t) {
    const u16 n = st.tech().get_item_count();
    if (t >= n) {
        return "?";
    }
    cstr nm = st.tech().get_name(TechStaticDataKey::from_raw(t));
    return (nm != nullptr) ? nm : "?";
}

static bool techs_met (const SmallWonderStaticDataStruct& sw, const BitArrayCL* techs) {
    if (techs == nullptr) {
        return false;
    }
    for (u8 i = 0; i < MAX_PREREQ_COUNT; ++i) {
        if (sw.reqs.types[i] != ITEM_REQ_TYPE_TECH) {
            continue;
        }
        const u16 t = sw.reqs.indices[i];
        if (static_cast<u32>(t) >= techs->get_count() || techs->get_bit(t) == 0) {
            return false;
        }
    }
    return true;
}

static void print_city_ref (const CityArray& cities, u16 city_idx) {
    const City* c = cities.get_city(city_idx);
    if (c == nullptr) {
        std::printf("city=%u (missing)", static_cast<u32>(city_idx));
        return;
    }
    std::printf("city=%u xy=(%u,%u) own=%u",
        static_cast<u32>(city_idx),
        static_cast<u32>(c->get_x()),
        static_cast<u32>(c->get_y()),
        static_cast<u32>(c->get_owner()));
}

static void print_tech_reqs (const RuntimeStatics& st, const SmallWonderStaticDataStruct& sw,
        const BitArrayCL* techs) {
    u16 n = 0u;
    for (u8 i = 0; i < MAX_PREREQ_COUNT; ++i) {
        if (sw.reqs.types[i] != ITEM_REQ_TYPE_TECH) {
            continue;
        }
        const u16 t = sw.reqs.indices[i];
        const bool ok = (techs != nullptr
            && static_cast<u32>(t) < techs->get_count()
            && techs->get_bit(t) != 0);
        if (n == 0u) {
            std::printf("    tech_reqs:");
        }
        std::printf(" %s%s", tech_name(st, t), ok ? "+" : "-");
        n = static_cast<u16>(n + 1u);
    }
    if (n == 0u) {
        std::printf("    tech_reqs: (none)");
    }
    std::printf("\n");
}

static void print_roles (const PlayerState& ps, const RuntimeStatics& st, const CityArray& cities) {
    std::printf("roles n=%u/%u\n",
        static_cast<u32>(ps.m_city_role_n), static_cast<u32>(ps.m_city_role_cap));
    if (ps.m_city_roles == nullptr) {
        return;
    }
    for (u16 i = 0; i < ps.m_city_role_n; ++i) {
        const CityRoleAssign& a = ps.m_city_roles[i];
        std::printf("  %s -> ", role_name(st, a.m_role));
        print_city_ref(cities, a.m_city);
        std::printf("\n");
    }
}

static cstr sw_status (u16 built, u16 plan, bool unlocked) {
    if (built != U16_KEY_NULL) {
        return "built";
    }
    if (plan != U16_KEY_NULL) {
        return "planned";
    }
    if (unlocked) {
        return "pending";
    }
    return "locked";
}

static void print_sw_line (
    const PlayerState& ps,
    const CityArray& cities,
    const RuntimeStatics& st,
    u16 s,
    bool show_plan) {
    const SmallWonderStaticDataStruct& row = st.small_wonder().get_item(SmallWonderStaticDataKey::from_raw(s));
    const u16 built = (ps.m_small_wonder_city != nullptr) ? ps.m_small_wonder_city[s] : U16_KEY_NULL;
    const u16 plan = (ps.m_small_wonder_plan != nullptr) ? ps.m_small_wonder_plan[s] : U16_KEY_NULL;
    const bool unlocked = techs_met(row, ps.m_techs_researched);
    std::printf("  [%u] %s cost=%u status=%s\n",
        static_cast<u32>(s), sw_name(st, s), static_cast<u32>(row.cost),
        sw_status(built, plan, unlocked));
    print_tech_reqs(st, row, ps.m_techs_researched);
    if (show_plan) {
        if (plan != U16_KEY_NULL) {
            std::printf("    plan: ");
            print_city_ref(cities, plan);
            std::printf("\n");
        } else if (unlocked) {
            std::printf("    plan: (none / waiting role city)\n");
        }
    }
}

static void print_sw_table (
    const PlayerState& ps,
    u16 seat,
    const CityArray& cities,
    const RuntimeStatics& st) {
    const u16 sw_n = st.small_wonder().get_item_count();
    u16 built_n = 0u;
    u16 plan_n = 0u;
    u16 pending_n = 0u;
    u16 locked_n = 0u;
    u16 city_ids[256];
    u16 city_n = 0u;
    for (u16 s = 0; s < sw_n; ++s) {
        const u16 built = (ps.m_small_wonder_city != nullptr) ? ps.m_small_wonder_city[s] : U16_KEY_NULL;
        const u16 plan = (ps.m_small_wonder_plan != nullptr) ? ps.m_small_wonder_plan[s] : U16_KEY_NULL;
        const SmallWonderStaticDataStruct& row =
            st.small_wonder().get_item(SmallWonderStaticDataKey::from_raw(s));
        const bool unlocked = techs_met(row, ps.m_techs_researched);
        if (built != U16_KEY_NULL) {
            built_n = static_cast<u16>(built_n + 1u);
            bool seen = false;
            for (u16 i = 0; i < city_n; ++i) {
                if (city_ids[i] == built) {
                    seen = true;
                    break;
                }
            }
            if (!seen && city_n < 256u) {
                city_ids[city_n] = built;
                city_n = static_cast<u16>(city_n + 1u);
            }
        } else if (plan != U16_KEY_NULL) {
            plan_n = static_cast<u16>(plan_n + 1u);
        } else if (unlocked) {
            pending_n = static_cast<u16>(pending_n + 1u);
        } else {
            locked_n = static_cast<u16>(locked_n + 1u);
        }
    }
    std::printf("--- small wonders seat=%u catalog_n=%u (by city) ---\n",
        static_cast<u32>(seat), static_cast<u32>(sw_n));
    for (u16 i = 0; i < city_n; ++i) {
        const u16 city = city_ids[i];
        std::printf("city: ");
        print_city_ref(cities, city);
        std::printf("\n");
        for (u16 s = 0; s < sw_n; ++s) {
            const u16 built = (ps.m_small_wonder_city != nullptr) ? ps.m_small_wonder_city[s] : U16_KEY_NULL;
            if (built != city) {
                continue;
            }
            print_sw_line(ps, cities, st, s, false);
        }
    }
    std::printf("city: None\n");
    for (u16 s = 0; s < sw_n; ++s) {
        const u16 built = (ps.m_small_wonder_city != nullptr) ? ps.m_small_wonder_city[s] : U16_KEY_NULL;
        if (built != U16_KEY_NULL) {
            continue;
        }
        print_sw_line(ps, cities, st, s, true);
    }
    std::printf("--- summary built=%u planned=%u pending=%u locked=%u cities=%u ---\n",
        static_cast<u32>(built_n), static_cast<u32>(plan_n),
        static_cast<u32>(pending_n), static_cast<u32>(locked_n),
        static_cast<u32>(city_n));
}

//================================================================================================================================
//=> - SeatSwSaveDumpTester -
//================================================================================================================================

class SeatSwSaveDumpTester : public EvalDriver {
public:
    SeatSwSaveDumpTester ();

protected:
    int run () override;
};

static EvalNeed make_need () {
    EvalNeed n;
    n.save_seq();
    return n;
}

SeatSwSaveDumpTester::SeatSwSaveDumpTester ()
    : EvalDriver(make_need()) {
}

int SeatSwSaveDumpTester::run () {
    if (g_seat == U16_KEY_NULL) {
        std::printf("seat_sw_save_dump: need seat=N\n");
        return 1;
    }
    const u16 save_n = paths().save_turn_n();
    if (save_n < 1) {
        std::printf("seat_sw_save_dump: bad sizes saves=%u\n", static_cast<u32>(save_n));
        return 1;
    }
    const u32 turn = paths().save_turn_at(static_cast<u16>(save_n - 1u));
    RuntimeStaticLoader loader;
    if (!loader.load(G_RT_LIB, G_RT_DATA)) {
        std::printf("seat_sw_save_dump: cannot load runtime statics\n");
        return 1;
    }
    if (!TechAgeMng::setup(loader.statics())) {
        std::printf("seat_sw_save_dump: TechAgeMng::setup failed\n");
        return 1;
    }
    char players_p[512];
    char cities_p[512];
    if (!paths().players_path(turn, players_p, sizeof(players_p))
        || !paths().cities_path(turn, cities_p, sizeof(cities_p))) {
        std::printf("seat_sw_save_dump: bad players/cities path turn=%u\n", turn);
        TechAgeMng::clear();
        return 1;
    }
    PlayerState* seats = nullptr;
    u16 seat_n = 0;
    if (!GameIo::load_players(players_p, seats, seat_n)) {
        std::printf("seat_sw_save_dump: load_players failed %s\n", players_p);
        TechAgeMng::clear();
        return 1;
    }
    if (g_seat >= seat_n) {
        std::printf("seat_sw_save_dump: seat=%u out of range seat_n=%u\n",
            static_cast<u32>(g_seat), static_cast<u32>(seat_n));
        free_seats(seats, seat_n);
        TechAgeMng::clear();
        return 1;
    }
    CityArray cities;
    if (!GameIo::load_cities(cities_p, cities)) {
        std::printf("seat_sw_save_dump: load_cities failed %s\n", cities_p);
        free_seats(seats, seat_n);
        TechAgeMng::clear();
        return 1;
    }
    const PlayerState& ps = seats[g_seat];
    const RuntimeStatics& st = loader.statics();
    std::printf("seat_sw_save_dump turn=%u seat=%u lucky=%u civ=%u active=%u\n",
        turn,
        static_cast<u32>(g_seat),
        static_cast<u32>(ps.m_lucky),
        static_cast<u32>(ps.m_civ_index),
        static_cast<u32>(ps.m_is_active));
    print_roles(ps, st, cities);
    print_sw_table(ps, g_seat, cities, st);
    free_seats(seats, seat_n);
    TechAgeMng::clear();
    std::printf("seat_sw_save_dump ok\n");
    return 0;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
        cstr v = nullptr;
        if (arg_val(argv[i], "seat", &v)) {
            g_seat = static_cast<u16>(std::strtoul(v, nullptr, 10));
            continue;
        }
        std::printf("seat_sw_save_dump: bad arg '%s' (want seat=N)\n", argv[i]);
        return 1;
    }
    if (g_seat == U16_KEY_NULL) {
        std::printf("./seat_sw_save_dump_comp seat=N\n");
        return 1;
    }
    SeatSwSaveDumpTester t;
    return t.go(G_PATHS);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
