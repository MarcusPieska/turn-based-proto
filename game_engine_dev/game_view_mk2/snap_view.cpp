//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>
#include <SDL2/SDL_image.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <dirent.h>
#include <fstream>
#include <string>
#include <sys/stat.h>
#include <vector>

#include "game_array_simple.h"
#include "game_io.h"
#include "map_art.h"
#include "unit_add_vector.h"

static const char *G_SAV = "/home/w/Projects/game-saves";
static const char *G_OUT = "/home/w/Projects";
static const char *G_LST = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/snap_view.txt";
static const char *G_CFG = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/view.cfg";
static const char *G_DAT = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk1";
static const char *G_ART = "/home/w/Projects/img-content/hill/art_noise/ex-02-add";
static const char *G_BLD = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/dia_blend";
static const char *G_MATE = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/board4-12o16-e19.mtnmate";
static const char *G_TEX = "/home/w/Projects/img-content";
static const int W_W = 1600;
static const int W_H = 900;
static const int Z_MIN = 50;
static const int Z_MAX = 200;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

struct Sav {
    std::string m_st;
    unsigned m_sd = 0;
    unsigned m_pn = 0;
    unsigned m_tn = 0;
};

struct Shot {
    std::string m_sv;
    int m_r = -1;
    int m_c = -1;
    int m_x = 0;
    int m_y = 0;
    int m_xy = 0;
    int m_z = 100;
    int m_g = 0;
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

static int find_sav (const std::vector<Sav> &ls, const std::string &sv, Sav &out) {
    if (sv.find('/') != std::string::npos) {
        std::string st = sv;
        if (st.size() > 4 && st.substr(st.size() - 4) == ".bin") st = st.substr(0, st.size() - 4);
        if (!has_file(st + ".bin")) return 0;
        out.m_st = st;
        parse_sav((st.substr(st.find_last_of('/') + 1) + ".bin").c_str(), out);
        out.m_st = st;
        return 1;
    }
    unsigned tn = 0;
    const int num = std::sscanf(sv.c_str(), "%u", &tn) == 1 && sv.find_first_not_of("0123456789") == std::string::npos;
    int hit = -1;
    for (size_t i = 0; i < ls.size(); i++) {
        if (num) {
            if (ls[i].m_tn != tn) continue;
            if (ls[i].m_sd == 43 && ls[i].m_pn == 100) {
                out = ls[i];
                return 1;
            }
            if (hit < 0) hit = (int)i;
        } else if (ls[i].m_st.size() >= sv.size()
            && ls[i].m_st.compare(ls[i].m_st.size() - sv.size(), sv.size(), sv) == 0) {
            out = ls[i];
            return 1;
        }
    }
    if (hit < 0) return 0;
    out = ls[hit];
    return 1;
}

static int load_sav (const Sav &s, GameArraySimple &map, UnitAddVector &un) {
    if (!GameIo::load_map_tiles((s.m_st + ".bin").c_str(), map)) return 0;
    if (!GameIo::load_units((s.m_st + "-units.bin").c_str(), un)) return 0;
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

static int kv_int (const std::string &ln, const char *k, int &v) {
    const std::string p = std::string(k) + "=";
    const size_t i = ln.find(p);
    if (i == std::string::npos) return 0;
    v = std::atoi(ln.c_str() + i + p.size());
    return 1;
}

static int kv_str (const std::string &ln, const char *k, std::string &v) {
    const std::string p = std::string(k) + "=";
    const size_t i = ln.find(p);
    if (i == std::string::npos) return 0;
    size_t a = i + p.size(), b = a;
    while (b < ln.size() && ln[b] != ' ' && ln[b] != '\t') b++;
    v = ln.substr(a, b - a);
    return 1;
}

static int parse_shot (const std::string &ln, Shot &s) {
    if (ln.find('=') != std::string::npos) {
        kv_str(ln, "save", s.m_sv);
        kv_int(ln, "r", s.m_r);
        kv_int(ln, "c", s.m_c);
        if (kv_int(ln, "x", s.m_x)) s.m_xy = 1;
        if (kv_int(ln, "y", s.m_y)) s.m_xy = 1;
        kv_int(ln, "zoom", s.m_z);
        kv_int(ln, "grid", s.m_g);
        return !s.m_sv.empty() && (s.m_xy || (s.m_r >= 0 && s.m_c >= 0));
    }
    char sv[256] = {};
    int r = -1, c = -1, z = 100, g = 0;
    if (std::sscanf(ln.c_str(), "%255s %d %d %d %d", sv, &r, &c, &z, &g) < 3) return 0;
    s.m_sv = sv;
    s.m_r = r;
    s.m_c = c;
    s.m_z = z;
    s.m_g = g;
    return 1;
}

static int read_lst (const char *path, std::vector<Shot> &sh) {
    std::ifstream f(path);
    std::string ln;
    if (!f) return 0;
    while (std::getline(f, ln)) {
        const size_t h = ln.find('#');
        if (h != std::string::npos) ln = ln.substr(0, h);
        Shot s;
        if (parse_shot(ln, s)) sh.push_back(s);
    }
    return !sh.empty();
}

static void read_nb (int &nb, int &lm) {
    std::ifstream cf(G_CFG);
    std::string ln;
    nb = 0;
    lm = 100;
    while (std::getline(cf, ln)) {
        if (ln.compare(0, 25, "coast_farm_native_blend==") == 0) nb = std::atoi(ln.c_str() + 25) ? 1 : 0;
        if (ln.compare(0, 30, "coast_farm_native_blend_limit=") == 0) lm = std::atoi(ln.c_str() + 30);
    }
}

static void view_sz (int w, int h, int z, int &vw, int &vh) {
    vw = std::max(1, w * 100 / z);
    vh = std::max(1, h * 100 / z);
}

static int to_scr (int wld, int view, int win) {
    return (int)((long)wld * win / std::max(1, view));
}

static void tile_xy (int r, int c, int &cx, int &cy) {
    cx = (c - r) * MapArt::U_DX;
    cy = (c + r) * MapArt::U_DY;
}

static void clamp (const MapArt &m, int vw, int vh, int &x, int &y) {
    x = std::max(m.wx0(), std::min(x, m.wx1() - vw));
    y = std::max(m.wy0(), std::min(y, m.wy1() - vh));
}

static void draw_dia (SDL_Renderer *rd, int camx, int camy, int vw, int vh, int w, int h, int r, int c) {
    int cx = 0, cy = 0;
    tile_xy(r, c, cx, cy);
    const int sx = to_scr(cx - camx, vw, w), sy = to_scr(cy - camy, vh, h);
    const int hx = std::max(1, to_scr(MapArt::U_DX, vw, w)), hy = std::max(1, to_scr(MapArt::U_DY, vh, h));
    SDL_RenderDrawLine(rd, sx, sy - hy, sx + hx, sy);
    SDL_RenderDrawLine(rd, sx + hx, sy, sx, sy + hy);
    SDL_RenderDrawLine(rd, sx, sy + hy, sx - hx, sy);
    SDL_RenderDrawLine(rd, sx - hx, sy, sx, sy - hy);
}

static void draw_grid (SDL_Renderer *rd, const MapArt &m, int camx, int camy, int vw, int vh, int w, int h) {
    const int xs[4] = {camx, camx + vw, camx, camx + vw};
    const int ys[4] = {camy, camy, camy + vh, camy + vh};
    int r0 = m.rows(), r1 = 0, c0 = m.cols(), c1 = 0;
    for (int i = 0; i < 4; i++) {
        const double fu = xs[i] / (double)MapArt::U_DX, fv = ys[i] / (double)MapArt::U_DY;
        const int rr = (int)std::floor((fv - fu) * 0.5), cc = (int)std::floor((fv + fu) * 0.5);
        r0 = std::min(r0, rr);
        r1 = std::max(r1, rr);
        c0 = std::min(c0, cc);
        c1 = std::max(c1, cc);
    }
    r0 = std::max(0, r0 - 4);
    c0 = std::max(0, c0 - 4);
    r1 = std::min(m.rows() - 1, r1 + 4);
    c1 = std::min(m.cols() - 1, c1 + 4);
    SDL_SetRenderDrawColor(rd, 20, 20, 20, 180);
    for (int r = r0; r <= r1; r++)
        for (int c = c0; c <= c1; c++) {
            const int kd = m.kd(r, c);
            if (kd == 2) continue;
            if (kd == 1) {
                int ox = 0, oy = 0, n = 0;
                const uint8_t *xy = nullptr;
                if (!m.hbd(r, c, ox, oy, xy, n)) continue;
                for (int i = 0; i < n; i++) {
                    const int wx = ox + xy[i * 2], wy = oy + xy[i * 2 + 1];
                    const int sx = to_scr(wx - camx, vw, w), sy = to_scr(wy - camy, vh, h);
                    const int ex = to_scr(wx - camx + 1, vw, w), ey = to_scr(wy - camy + 1, vh, h);
                    const SDL_Rect pr = {sx, sy, std::max(1, ex - sx), std::max(1, ey - sy)};
                    SDL_RenderFillRect(rd, &pr);
                }
                continue;
            }
            int cx = 0, cy = 0;
            tile_xy(r, c, cx, cy);
            if (cx + MapArt::U_DX < camx || cx - MapArt::U_DX >= camx + vw) continue;
            if (cy + MapArt::U_DY < camy || cy - MapArt::U_DY >= camy + vh) continue;
            draw_dia(rd, camx, camy, vw, vh, w, h, r, c);
        }
}

static int save_png (const char *path, SDL_Surface *s) {
    return IMG_SavePNG(s, path) == 0;
}

static std::string out_name (const Sav &sv, const Shot &sh, int nb, int lm, int r, int c) {
    char ts[32], nm[512];
    const std::time_t t = std::time(nullptr);
    std::strftime(ts, sizeof(ts), "%Y%m%d-%H%M%S", std::localtime(&t));
    std::snprintf(nm, sizeof(nm), "%s/snap_s%u_p%u_t%04u_r%d_c%d_z%d_g%d_nb%d_lm%d_%s.png", G_OUT, sv.m_sd, sv.m_pn, sv.m_tn,
        r, c, sh.m_z, sh.m_g, nb, lm, ts);
    std::string path = nm;
    for (int k = 2; has_file(path); k++) {
        std::snprintf(nm, sizeof(nm), "%s/snap_s%u_p%u_t%04u_r%d_c%d_z%d_g%d_nb%d_lm%d_%s_%d.png", G_OUT, sv.m_sd, sv.m_pn,
            sv.m_tn, r, c, sh.m_z, sh.m_g, nb, lm, ts, k);
        path = nm;
    }
    return path;
}

static int take_shot (MapArt &m, const Sav &sv, const Shot &sh, int nb, int lm) {
    const int z = std::max(Z_MIN, std::min(Z_MAX, sh.m_z));
    int vw = 0, vh = 0, x = sh.m_x, y = sh.m_y, r = sh.m_r, c = sh.m_c;
    view_sz(W_W, W_H, z, vw, vh);
    if (!sh.m_xy) {
        int cx = 0, cy = 0;
        tile_xy(r, c, cx, cy);
        x = cx - vw / 2;
        y = cy - vh / 2;
    } else {
        const int u = (int)std::floor((x + vw / 2) / (double)MapArt::U_DX + 0.5);
        const int v = (int)std::floor((y + vh / 2) / (double)MapArt::U_DY + 0.5), k = (u + v) & 1;
        r = (v + k - u) / 2;
        c = (v + k + u) / 2;
    }
    clamp(m, vw, vh, x, y);
    std::vector<uint8_t> raw((size_t)vw * vh * 4);
    m.draw(raw.data(), vw, vh, x, y);
    SDL_Surface *src = SDL_CreateRGBSurfaceWithFormatFrom(raw.data(), vw, vh, 32, vw * 4, SDL_PIXELFORMAT_RGBA32);
    SDL_Surface *dst = SDL_CreateRGBSurfaceWithFormat(0, W_W, W_H, 32, SDL_PIXELFORMAT_RGBA32);
    if (!src || !dst) {
        if (src) SDL_FreeSurface(src);
        if (dst) SDL_FreeSurface(dst);
        return 0;
    }
    SDL_BlitScaled(src, nullptr, dst, nullptr);
    SDL_FreeSurface(src);
    if (sh.m_g) {
        SDL_Renderer *rd = SDL_CreateSoftwareRenderer(dst);
        if (rd) {
            SDL_SetRenderDrawBlendMode(rd, SDL_BLENDMODE_BLEND);
            draw_grid(rd, m, x, y, vw, vh, W_W, W_H);
            SDL_DestroyRenderer(rd);
        }
    }
    Shot hz = sh;
    hz.m_z = z;
    const std::string path = out_name(sv, hz, nb, lm, r, c);
    const int ok = save_png(path.c_str(), dst);
    SDL_FreeSurface(dst);
    if (!ok) return 0;
    std::printf("snap %s\n", path.c_str());
    std::fflush(stdout);
    return 1;
}

//================================================================================================================================
//=> - Main -
//================================================================================================================================

int main (int argc, char **argv) {
    int bm = MapArt::B_TW;
    const char *lst = G_LST;
    for (int i = 1; i < argc; i++) {
        if (!std::strcmp(argv[i], "tw") || !std::strcmp(argv[i], "jw")) bm = argv[i][0] == 'j' ? MapArt::B_JW : MapArt::B_TW;
        else lst = argv[i];
    }
    std::vector<Shot> sh;
    std::vector<Sav> ls;
    if (!read_lst(lst, sh)) {
        std::fprintf(stderr, "no shots in %s\n", lst);
        return 1;
    }
    scan_sav(ls);
    if (SDL_Init(SDL_INIT_VIDEO) != 0) {
        std::fprintf(stderr, "sdl: %s\n", SDL_GetError());
        return 1;
    }
    int nb = 0, lm = 100;
    read_nb(nb, lm);
    MapArt art;
    GameArraySimple map;
    UnitAddVector un;
    std::string cur;
    int n = 0;
    for (size_t i = 0; i < sh.size(); i++) {
        Sav sv;
        if (!find_sav(ls, sh[i].m_sv, sv) || !has_file(sv.m_st + ".bin")) {
            std::fprintf(stderr, "save not found: %s\n", sh[i].m_sv.c_str());
            continue;
        }
        if (sv.m_st != cur) {
            if (!load_sav(sv, map, un)) {
                std::fprintf(stderr, "load failed: %s\n", sv.m_st.c_str());
                continue;
            }
            if (!art.cols()) {
                if (!art.load(map, G_DAT, G_ART, G_MATE, G_TEX, G_BLD, bm)) {
                    std::fprintf(stderr, "art failed: %s\n", art.err().c_str());
                    SDL_Quit();
                    return 1;
                }
            } else if (!art.maps(map)) {
                std::fprintf(stderr, "map failed: %s\n", art.err().c_str());
                continue;
            }
            if (!put_cty(art, sv)) {
                std::fprintf(stderr, "cities failed: %s\n", sv.m_st.c_str());
                continue;
            }
            cur = sv.m_st;
        }
        if (!take_shot(art, sv, sh[i], nb, lm)) std::fprintf(stderr, "snap failed: %s\n", IMG_GetError());
        else n++;
    }
    SDL_Quit();
    std::printf("wrote %d snaps\n", n);
    return n ? 0 : 1;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
