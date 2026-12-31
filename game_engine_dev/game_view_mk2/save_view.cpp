//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <dirent.h>
#include <string>
#include <sys/stat.h>
#include <vector>

#include "game_array_simple.h"
#include "game_io.h"
#include "map_view.h"
#include "unit_add_vector.h"

static const char *G_SAV = "/home/w/Projects/game-saves";

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

struct Sav {
    std::string m_st;                                                               // save stem without .bin
    unsigned m_sd = 0;                                                              // seed
    unsigned m_pn = 0;                                                              // player count
    unsigned m_tn = 0;                                                              // turn
};

static int has_file (const std::string &path) {
    struct stat st;
    return stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode);
}

static int parse_sav (const char *nm, Sav &s) {
    unsigned sd = 0, pn = 0, tn = 0;
    char tail[8] = {};
    if (std::sscanf(nm, "game-loop-seed-%u-p%u-%u.bin%7s", &sd, &pn, &tn, tail) != 3) return 0;
    if (std::strcmp(nm + std::strlen(nm) - 4, ".bin")) return 0;
    s.m_sd = sd;
    s.m_pn = pn;
    s.m_tn = tn;
    s.m_st = std::string(G_SAV) + "/" + std::string(nm, std::strlen(nm) - 4);
    return 1;
}

static int sav_lt (const Sav &a, const Sav &b) {
    if (a.m_sd != b.m_sd) return a.m_sd < b.m_sd;
    if (a.m_pn != b.m_pn) return a.m_pn < b.m_pn;
    return a.m_tn < b.m_tn;
}

static void scan_sav (std::vector<Sav> &ls) {
    ls.clear();
    DIR *d = opendir(G_SAV);
    if (!d) return;
    while (dirent *e = readdir(d)) {
        Sav s;
        if (!parse_sav(e->d_name, s)) continue;
        if (!has_file(s.m_st + ".bin") || !has_file(s.m_st + "-units.bin") || !has_file(s.m_st + "-cities.bin")
            || !has_file(s.m_st + "-players.bin"))
            continue;
        ls.push_back(s);
    }
    closedir(d);
    std::sort(ls.begin(), ls.end(), sav_lt);
}

static int find_sav (const std::vector<Sav> &ls, const std::string &st) {
    for (size_t i = 0; i < ls.size(); i++)
        if (ls[i].m_st == st) return (int)i;
    return ls.empty() ? -1 : 0;
}

static int load_sav (const Sav &s, GameArraySimple &map, UnitAddVector &un) {
    const std::string tiles = s.m_st + ".bin", units = s.m_st + "-units.bin";
    if (!GameIo::load_map_tiles(tiles.c_str(), map)) return 0;
    if (!GameIo::load_units(units.c_str(), un)) return 0;
    std::printf("save seed %u p%u turn %u  map %ux%u  units %u\n", s.m_sd, s.m_pn, s.m_tn, map.width(), map.height(),
        un.get_head_unit_add_idx());
    std::fflush(stdout);
    return 1;
}

static int load_cty (const Sav &s, std::vector<uint16_t> &cx, std::vector<uint16_t> &cy) {
    cx.clear();
    cy.clear();
    FILE *f = std::fopen((s.m_st + "-cities.bin").c_str(), "rb");
    uint32_t magic = 0, ver = 0;
    uint16_t cn = 0;
    if (!f) return 0;
    if (std::fread(&magic, 4, 1, f) != 1 || std::fread(&ver, 4, 1, f) != 1 || std::fread(&cn, 2, 1, f) != 1
        || magic != 0x53495443u || ver < 2) {
        std::fclose(f);
        return 0;
    }
    for (uint16_t i = 0; i < cn; i++) {
        uint16_t rec[8] = {};
        if (std::fread(rec, 2, 8, f) != 8 || rec[0] != i) {
            std::fclose(f);
            cx.clear();
            cy.clear();
            return 0;
        }
        if (rec[1] == 65535 || rec[2] == 65535 || rec[3] == 65535) continue;
        cx.push_back(rec[2]);
        cy.push_back(rec[3]);
    }
    std::fclose(f);
    return 1;
}

static int put_cty (MapArt &m, const Sav &s) {
    std::vector<uint16_t> cx, cy;
    if (!load_cty(s, cx, cy)) return 0;
    m.city(cx.data(), cy.data(), (int)cx.size());
    std::printf("cities %zu\n", cx.size());
    std::fflush(stdout);
    return 1;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    int bm = MapArt::B_TW;
    for (int i = 1; i < argc; i++)
        if (!std::strcmp(argv[i], "tw") || !std::strcmp(argv[i], "jw")) bm = argv[i][0] == 'j' ? MapArt::B_JW : MapArt::B_TW;
    std::vector<Sav> ls;
    scan_sav(ls);
    if (ls.empty()) {
        std::fprintf(stderr, "no saves in %s\n", G_SAV);
        return 1;
    }
    int ix = 0;
    GameArraySimple map;
    UnitAddVector un;
    if (!load_sav(ls[ix], map, un)) {
        std::fprintf(stderr, "load failed: %s\n", ls[ix].m_st.c_str());
        return 1;
    }
    MapView v;
    v.bm(bm);
    if (!v.open() || !v.feed(map, nullptr, &un) || !put_cty(v.art(), ls[ix])) {
        std::fprintf(stderr, "view failed: %s\n", v.err().c_str());
        v.close();
        return 1;
    }
    int k = 0;
    while ((k = v.tick()) >= 0) {
        if (k != SDLK_n && k != SDLK_m) continue;
        const std::string cur = ls[ix].m_st;
        scan_sav(ls);
        if (ls.empty()) continue;
        ix = find_sav(ls, cur);
        if (ix < 0) ix = 0;
        if (k == SDLK_n) ix = (ix + 1) % (int)ls.size();
        else ix = (ix + (int)ls.size() - 1) % (int)ls.size();
        if (!load_sav(ls[ix], map, un) || !v.feed(map, nullptr, &un) || !put_cty(v.art(), ls[ix]))
            std::fprintf(stderr, "load failed: %s\n", ls[ix].m_st.c_str());
    }
    v.close();
    return 0;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
