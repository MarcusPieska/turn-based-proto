//================================================================================================================================
//=> - Includes -
//================================================================================================================================

#include "game_loop_bench_mng.h"

#include <cstdio>

#include "bit_array.h"
#include "city.h"
#include "city_array.h"
#include "eval_paths.h"
#include "game_array_simple.h"
#include "game_io.h"
#include "game_map_defs.h"
#include "game_state.h"
#include "map_overlay_enum.h"
#include "runtime_statics.h"
#include "tech_age_mng.h"
#include "unit_add_struct.h"
#include "unit_add_vector.h"
#include "unit_add_vector_key.h"

//================================================================================================================================
//=> - Locals -
//================================================================================================================================

static const char* const G_COLS[GameLoopBenchMng::COL_N] = {
    "cities",
    "units",
    "bld",
    "techs",
    "farms",
    "mines",
    "plantations",
    "forts",
    "roads",
    "tiles_owned",
    "cities_conquered"
};

struct PrevCity {
    u16 m_x;
    u16 m_y;
    u16 m_own;
};

static void free_seats (PlayerState*& seats, u16& n) {
    if (seats == nullptr) {
        n = 0;
        return;
    }
    for (u16 i = 0; i < n; ++i) {
        delete[] seats[i].m_small_wonder_city;
        seats[i].m_small_wonder_city = nullptr;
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

static u32 count_set (const BitArrayCL* ba) {
    if (ba == nullptr) {
        return 0;
    }
    u32 n = 0;
    const u32 lim = ba->get_count();
    for (u32 i = 0; i < lim; ++i) {
        if (ba->get_bit(i) != 0) {
            n = n + 1u;
        }
    }
    return n;
}

static u32 pop16 (u16 bits) {
    return static_cast<u32>(__builtin_popcount(static_cast<unsigned>(bits)));
}

static u32 add_score (const GameTileSimple* t, MapOverlay want) {
    if (t == nullptr || static_cast<u16>(t->m_ov) != static_cast<u16>(want)) {
        return 0;
    }
    return 1u + pop16(static_cast<u16>(t->m_add_idx));
}

static u32 city_bld_n (const City& city, u16 city_idx, u16 bld_n) {
    u32 n = 0;
    for (u16 bi = 0; bi < bld_n; ++bi) {
        if (city.has_building(city_idx, bi)) {
            n = n + 1u;
        }
    }
    return n;
}

static u32 count_conq (const CityArray& cur, const PrevCity* prev, u16 prev_n) {
    if (prev == nullptr || prev_n == 0) {
        return 0;
    }
    u32 n = 0;
    const u16 cn = cur.get_city_count();
    for (u16 ci = 0; ci < cn; ++ci) {
        const City* c = cur.get_city(ci);
        if (c == nullptr || c->get_owner() == U16_KEY_NULL) {
            continue;
        }
        const u16 x = c->get_x();
        const u16 y = c->get_y();
        for (u16 pi = 0; pi < prev_n; ++pi) {
            if (prev[pi].m_x != x || prev[pi].m_y != y) {
                continue;
            }
            if (prev[pi].m_own != U16_KEY_NULL && prev[pi].m_own != c->get_owner()) {
                n = n + 1u;
            }
            break;
        }
    }
    return n;
}

static bool snap_cities (const CityArray& cities, PrevCity*& out, u16& out_n) {
    delete[] out;
    out = nullptr;
    out_n = 0;
    const u16 cn = cities.get_city_count();
    if (cn == 0) {
        return true;
    }
    out = new PrevCity[cn];
    u16 n = 0;
    for (u16 ci = 0; ci < cn; ++ci) {
        const City* c = cities.get_city(ci);
        if (c == nullptr || c->get_owner() == U16_KEY_NULL) {
            continue;
        }
        out[n].m_x = c->get_x();
        out[n].m_y = c->get_y();
        out[n].m_own = c->get_owner();
        n = static_cast<u16>(n + 1u);
    }
    out_n = n;
    return true;
}

//================================================================================================================================
//=> - GameLoopBenchMng -
//================================================================================================================================

GameLoopBenchMng::GameLoopBenchMng ()
    : m_v(nullptr),
      m_save_n(0) {
}

GameLoopBenchMng::~GameLoopBenchMng () {
    clr();
}

void GameLoopBenchMng::clr () {
    delete[] m_v;
    m_v = nullptr;
    m_save_n = 0;
}

bool GameLoopBenchMng::setup (u16 save_n) {
    clr();
    if (save_n == 0) {
        return false;
    }
    m_v = new u32[static_cast<u32>(save_n) * COL_N];
    m_save_n = save_n;
    for (u32 i = 0; i < static_cast<u32>(save_n) * COL_N; ++i) {
        m_v[i] = 0;
    }
    return true;
}

bool GameLoopBenchMng::fill (const EvalPaths& paths, const RuntimeStatics& st) {
    if (m_v == nullptr || !paths.ok() || paths.save_turn_n() != m_save_n) {
        return false;
    }
    const u16 bld_n = st.building().get_item_count();
    PrevCity* prev = nullptr;
    u16 prev_n = 0;
    PlayerState* seats = nullptr;
    u16 seat_n = 0;
    for (u16 si = 0; si < m_save_n; ++si) {
        const u32 turn = paths.save_turn_at(si);
        char map_p[512];
        char units_p[512];
        char cities_p[512];
        char players_p[512];
        if (!paths.map_path(turn, map_p, sizeof(map_p))
            || !paths.units_path(turn, units_p, sizeof(units_p))
            || !paths.cities_path(turn, cities_p, sizeof(cities_p))
            || !paths.players_path(turn, players_p, sizeof(players_p))) {
            free_seats(seats, seat_n);
            delete[] prev;
            return false;
        }
        u32 cities = 0;
        u32 units = 0;
        u32 bld = 0;
        u32 techs = 0;
        u32 farms = 0;
        u32 mines = 0;
        u32 plant = 0;
        u32 forts = 0;
        u32 roads = 0;
        u32 tiles = 0;
        u32 conq = 0;
        {
            CityArray city_arr;
            if (!GameIo::load_cities(cities_p, city_arr)) {
                free_seats(seats, seat_n);
                delete[] prev;
                return false;
            }
            conq = count_conq(city_arr, prev, prev_n);
            const u16 cn = city_arr.get_city_count();
            for (u16 ci = 0; ci < cn; ++ci) {
                const City* c = city_arr.get_city(ci);
                if (c == nullptr || c->get_owner() == U16_KEY_NULL) {
                    continue;
                }
                cities = cities + 1u;
                bld = bld + city_bld_n(*c, ci, bld_n);
            }
            if (!snap_cities(city_arr, prev, prev_n)) {
                free_seats(seats, seat_n);
                delete[] prev;
                return false;
            }
        }
        {
            UnitAddVector uv;
            if (!GameIo::load_units(units_p, uv)) {
                free_seats(seats, seat_n);
                delete[] prev;
                return false;
            }
            const u16 head = uv.get_head_unit_add_idx();
            for (u16 k = 0; k < head; ++k) {
                const UnitAddStruct* u = uv.get_unit_add(UnitAddKey::from_raw(k));
                if (u != nullptr) {
                    units = units + 1u;
                }
            }
        }
        free_seats(seats, seat_n);
        if (!GameIo::load_players(players_p, seats, seat_n)) {
            delete[] prev;
            return false;
        }
        for (u16 p = 0; p < seat_n; ++p) {
            techs = techs + count_set(seats[p].m_techs_researched);
        }
        {
            GameArraySimple map;
            if (!GameIo::load_map_tiles(map_p, map)) {
                free_seats(seats, seat_n);
                delete[] prev;
                return false;
            }
            const u16 w = map.width();
            const u16 h = map.height();
            for (u16 y = 0; y < h; ++y) {
                for (u16 x = 0; x < w; ++x) {
                    const GameTileSimple* t = map.tile(x, y);
                    if (t == nullptr) {
                        continue;
                    }
                    if (t->m_civ_owner != U8_KEY_NULL) {
                        tiles = tiles + 1u;
                    }
                    if (road_is_built(map.get_road_typ(x, y))) {
                        roads = roads + 1u;
                    }
                    farms = farms + add_score(t, MapOverlay::Farm);
                    mines = mines + add_score(t, MapOverlay::Mine);
                    plant = plant + add_score(t, MapOverlay::Plantation);
                    forts = forts + add_score(t, MapOverlay::Fort);
                }
            }
        }
        const u32 base = static_cast<u32>(si) * COL_N;
        m_v[base + COL_CITIES] = cities;
        m_v[base + COL_UNITS] = units;
        m_v[base + COL_BLD] = bld;
        m_v[base + COL_TECHS] = techs;
        m_v[base + COL_FARMS] = farms;
        m_v[base + COL_MINES] = mines;
        m_v[base + COL_PLANT] = plant;
        m_v[base + COL_FORTS] = forts;
        m_v[base + COL_ROADS] = roads;
        m_v[base + COL_TILES] = tiles;
        m_v[base + COL_CONQ] = conq;
    }
    free_seats(seats, seat_n);
    delete[] prev;
    return true;
}

bool GameLoopBenchMng::write (cstr path, const EvalPaths& paths) const {
    if (m_v == nullptr || path == nullptr || !paths.ok() || paths.save_turn_n() != m_save_n) {
        return false;
    }
    std::FILE* fp = std::fopen(path, "w");
    if (fp == nullptr) {
        return false;
    }
    std::fprintf(fp, "# game_loop_bench\n");
    std::fprintf(fp, "# turns");
    for (u16 si = 0; si < m_save_n; ++si) {
        std::fprintf(fp, " %u", paths.save_turn_at(si));
    }
    std::fprintf(fp, "\n");
    std::fprintf(fp, "#");
    for (u16 c = 0; c < COL_N; ++c) {
        std::fprintf(fp, "%s%s", (c == 0) ? " " : ":", G_COLS[c]);
    }
    std::fprintf(fp, "\n");
    for (u16 si = 0; si < m_save_n; ++si) {
        const u32 base = static_cast<u32>(si) * COL_N;
        for (u16 c = 0; c < COL_N; ++c) {
            if (c > 0) {
                std::fprintf(fp, ":");
            }
            std::fprintf(fp, "%u", m_v[base + c]);
        }
        std::fprintf(fp, "\n");
    }
    std::fclose(fp);
    return true;
}

u16 GameLoopBenchMng::save_n () const {
    return m_save_n;
}

u32 GameLoopBenchMng::at (u16 save_i, u16 col) const {
    if (m_v == nullptr || save_i >= m_save_n || col >= COL_N) {
        return 0;
    }
    return m_v[static_cast<u32>(save_i) * COL_N + col];
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
