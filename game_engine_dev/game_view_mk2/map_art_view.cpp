//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <SDL2/SDL.h>
#include <SDL2/SDL_image.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fstream>
#include <sstream>
#include <sys/stat.h>

#include "game_map_defs.h"
#include "map_loader.h"
#include "map_terrain_data.h"
#include "map_art.h"
#include "game_array_simple.h"
#include "map_overlay_enum.h"

static const char *G_BANK[MapArt::N_BANK] = {"desert", "plains", "grassland", "blacksoil", "ocean", "sea", "coast"};
static const int G_TB[TERRAIN_N] = {0, 1, 2, 3, 4, 5, 6, 5, 6};
static const char *G_LAND[MapArt::N_CL] = {"desert1", "plains2", "grassland3", "grassland4"};
static const char *G_SHEET[MapArt::N_SH] = {"s1", "s2", "s4", "s2s1", "s4s2", "s4s1d"};
static const char *G_FDIR = "/home/w/Projects/rts-proto/gen_decal/forest_place";
static const char *G_CFG = "/home/w/Projects/rts-proto/game_engine_dev/game_view_mk2/view.cfg";
static const char *G_FSH = "/home/w/Projects/img-content/forest_place";
static const char *G_FMIX[4] = {"pine", "broad", "mixlo", "mixhi"};
static const int G_FQR[4] = {-1, -1, 1, 1};
static const int G_FQC[4] = {-1, 1, 1, -1};
static const int G_SN[MapArt::N_SH] = {4, 8, 16, 8, 16, 16};
static const int G_DR[4] = {-1, 0, 1, 0};
static const int G_DC[4] = {0, 1, 0, -1};
static const int G_QD[4][2] = {{0, 3}, {0, 1}, {2, 3}, {2, 1}};
static const int E_OFF = 0, E_S2 = 1, E_S1 = 2;
static const int F_OFF = 0, F_S4 = 1, F_S2 = 2, F_S1 = 3;
static const int D_OFF = 0, D_S4 = 1, D_S2 = 2, D_S1 = 3, D_BODY = 4, D_N = 5;
static const uint32_t G_BG = 0xff2a2a2au;
static const uint8_t G_MTN[3] = {140, 120, 105};
static const uint8_t G_OUT[3] = {20, 20, 20};

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static inline int fdiv (int a, int b) {
    return a >= 0 ? a / b : -((-a + b - 1) / b);
}

static inline int modp (int v, int n) {
    v %= n;
    return v < 0 ? v + n : v;
}

static bool rd_ppm (const std::string &path, int &w, int &h, std::vector<uint8_t> &rgb) {
    std::ifstream f(path, std::ios::binary);
    std::string mg;
    int mx = 0;
    if (!(f >> mg >> w >> h >> mx) || mg != "P6" || mx != 255 || w <= 0 || h <= 0) return false;
    f.get();
    rgb.resize((size_t)w * h * 3);
    return (bool)f.read((char *)rgb.data(), (std::streamsize)rgb.size());
}

static int ter_of (u8 t, u8 cl) {
    if (t == TERR_OCEAN[0]) return TER_OCEAN;
    if (t == TERR_SEA[0]) return TER_SEA;
    if (t == TERR_COASTAL[0]) return TER_COAST;
    if (t == TERR_INLAND_SEA[0]) return TER_INLAND_SEA;
    if (t == TERR_INLAND_LAKE[0]) return TER_INLAND_LAKE;
    if (cl == CLIMATE_DESERT) return TER_DESERT;
    if (cl == CLIMATE_GRASSLAND) return TER_GRASSLANDS;
    if (cl == CLIMATE_BLACK_SOIL) return TER_BLACKSOIL;
    return TER_PLAINS;
}

static int mask (int g, int dr, int dc, int al, int nb) {
    const int ok = al & nb;
    if (g == 4)
        return (dr < 2 ? ok & 1 : ok & 4) | (dc < 2 ? ok & 8 : ok & 2);
    const int m = (dr > 0 ? 1 : 0) | (dc < g - 1 ? 2 : 0) | (dr < g - 1 ? 4 : 0) | (dc > 0 ? 8 : 0);
    return m | (dr == 0 ? ok & 1 : 0) | (dc == g - 1 ? ok & 2 : 0) | (dr == g - 1 ? ok & 4 : 0) | (dc == 0 ? ok & 8 : 0);
}

static bool face2 (int dr, int dc, int d) {
    const int *q = G_QD[(dr % 2) * 2 + dc % 2];
    return d == q[0] || d == q[1];
}

static bool face4 (int dr, int dc, int d) {
    return d == 0 ? dr < 2 : (d == 1 ? dc >= 2 : (d == 2 ? dr >= 2 : dc < 2));
}

static uint16_t pk (int sh, int col, int r, int c) {
    const int n = G_SN[sh];
    return (uint16_t)((sh << 13) | (col << 8) | ((r % n) * n + c % n));
}

//================================================================================================================================
//=> - MapArt: load -
//================================================================================================================================

bool MapArt::fail (const std::string &e) {
    m_err = e;
    return false;
}

bool MapArt::bank (const std::string &path, Bank &b) {
    std::ifstream f(path, std::ios::binary);
    uint16_t hd[2] = {0, 0};
    if (!f.read((char *)hd, 4) || !hd[0] || !hd[1]) return false;
    b.m_rows = hd[0];
    b.m_cols = hd[1];
    const int n = b.m_rows * b.m_cols, sz = T_W * T_H * 3;
    b.m_px.resize((size_t)n * sz);
    b.m_rn.assign((size_t)n * T_H * 2, 0);
    double sm[3] = {0, 0, 0}, k = 0;
    for (int i = 0; i < n; i++) {
        uint32_t h = 0;
        uint8_t *p = b.m_px.data() + (size_t)i * sz;
        if (!f.read((char *)&h, 4) || (int)((h >> 1) & 0x7fffu) != sz || !f.read((char *)p, sz)) return false;
        if (!(h & 1u) && i + 1 < n) return false;
        for (int y = 0; y < T_H; y++) {
            int a = T_W, e = 0;
            for (int x = 0; x < T_W; x++) {
                const uint8_t *q = p + (y * T_W + x) * 3;
                if (q[0] == 255 && q[1] == 0 && q[2] == 255) continue;
                a = std::min(a, x);
                e = x + 1;
                if (i) continue;
                for (int j = 0; j < 3; j++) sm[j] += q[j];
                k++;
            }
            b.m_rn[((size_t)i * T_H + y) * 2] = (uint8_t)(a < e ? a : 0);
            b.m_rn[((size_t)i * T_H + y) * 2 + 1] = (uint8_t)(a < e ? e : 0);
        }
    }
    for (int j = 0; j < 3 && k > 0; j++) b.m_mc[j] = (uint8_t)(sm[j] / k);
    return true;
}

bool MapArt::mate (const std::string &path) {
    std::ifstream f(path);
    std::string ln;
    int n = 4;
    while (std::getline(f, ln)) {
        std::istringstream s(ln);
        std::string t;
        if (!(s >> t) || t[0] == '#') continue;
        if (t == "n") s >> n;
        if (t[0] != 'r' || n != 4) continue;
        const int r = std::atoi(t.c_str() + 1);
        for (int c = 0; c < 4 && r >= 0 && r < 4; c++) s >> m_mb[r][c];
    }
    if (n != 4) return false;
    for (int r = 0; r < 4; r++)
        for (int c = 0; c < 4; c++)
            for (int d = 0; d < 4; d++)
                if (m_mb[r][c] & (1 << d)) m_mb[modp(r + G_DR[d], 4)][modp(c + G_DC[d], 4)] |= 1 << ((d + 2) & 3);
    return true;
}

bool MapArt::tex (const std::string &path, int k) {
    SDL_Surface *s = IMG_Load(path.c_str());
    SDL_Surface *t = s ? SDL_ConvertSurfaceFormat(s, SDL_PIXELFORMAT_RGB24, 0) : nullptr;
    if (s) SDL_FreeSurface(s);
    if (!t) return false;
    std::vector<uint8_t> px((size_t)t->w * t->h * 3);
    for (int y = 0; y < t->h; y++) memcpy(&px[(size_t)y * t->w * 3], (const uint8_t *)t->pixels + (size_t)y * t->pitch, t->w * 3);
    m_lx[k] = m_art.lands(t->w, t->h, px.data());
    SDL_FreeSurface(t);
    return m_lx[k] > 0;
}

bool MapArt::load (const std::string &terr, const std::string &clim, const std::string &dat, const std::string &art,
    const std::string &mate_path, const std::string &tex_root, const std::string &bld, int bm) {
    MapTerrainData td;
    if (!MapLoader::load_terrain_ppm(terr.c_str(), td)) return fail("terrain " + terr);
    m_w = td.width();
    m_h = td.height();
    int cw = 0, ch = 0;
    std::vector<uint8_t> rgb;
    if (!rd_ppm(clim, cw, ch, rgb) || cw != m_w || ch != m_h) return fail("climate " + clim);
    const size_t n = (size_t)m_w * m_h;
    m_kd.assign(n, 0);
    m_ti.assign(n, 0);
    m_ow.clear();
    for (size_t i = 0; i < n; i++) {
        const u8 t = td.data()[i];
        const u8 cl = climate_from_rgb(rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2], nullptr);
        m_ti[i] = (uint8_t)ter_of(t, cl);
        m_kd[i] = t == TERR_HILLS[0] ? 1 : ((t == TERR_MOUNTAINS[0] || t == TERR_VOLCANO[0]) ? 2 : 0);
    }
    for (int k = 0; k < N_BANK; k++)
        if (!bank(dat + "/tile_" + G_BANK[k] + ".dat15", m_bk[k])) return fail(dat + "/tile_" + G_BANK[k] + ".dat15");
    m_bm = bm;
    if (m_bm == B_JW && !m_jw.load(terr, clim, tex_root, bld)) return fail("mk8 jw " + m_jw.err());
    if (m_bm != B_JW && !m_tw.load(terr, clim, tex_root, bld)) return fail("mk8 tw " + m_tw.err());
    if (!mate(mate_path)) return fail("mate " + mate_path);
    if (!m_art.load(art)) return fail("art " + m_art.err());
    for (int k = 0; k < N_CL; k++) {
        const std::string nm = std::string(G_LAND[k]);
        const std::string p = tex_root + "/texture-" + nm + "/colors-" + nm + "_palette_texture_blurred.png";
        if (!tex(p, k)) return fail("land " + p);
    }
    int hd = 0;
    for (int g = 0; g < N_SH; g++) {
        m_sh[g] = m_art.find(G_SHEET[g]);
        const int s = G_SN[g];
        if (m_sh[g] < 0 || m_art.sheet(m_sh[g], 0).rows() < s * s || m_art.sheet(m_sh[g], 1).rows() < s * s)
            return fail(std::string("sheet ") + G_SHEET[g]);
        hd = std::max({hd, m_art.sheet(m_sh[g], 0).hd(), m_art.sheet(m_sh[g], 1).hd()});
    }
    m_top = hd + A_FT;
    if (!gbld()) return false;
    picks();
    {
        const size_t p = art.rfind("/art_noise/");
        const std::string hill = p == std::string::npos ? art : art.substr(0, p);
        tload(hill + "/sprite_trees/dense1");
    }
    if (!sload()) return fail(m_err.empty() ? "flat trees" : m_err);
    {
        const size_t sl = terr.rfind('/');
        const std::string ov = sl == std::string::npos ? "overlay.ppm" : terr.substr(0, sl + 1) + "overlay.ppm";
        if (!fload(ov)) return fail(m_err.empty() ? "forest" : m_err);
    }
    if (!rload()) return fail(m_err.empty() ? "river" : m_err);
    if (!fmload()) return fail(m_err.empty() ? "farm" : m_err);
    if (!bdload()) return fail(m_err.empty() ? "border" : m_err);
    if (!ctload()) return fail(m_err.empty() ? "city" : m_err);
    cfgw();
    tmsk();
    if (m_bm != B_JW) m_tw.ld_fm(m_fm.data());
    m_x0 = -m_h * U_DX;
    m_x1 = m_w * U_DX;
    m_y0 = -m_top;
    m_y1 = (m_w + m_h) * U_DY;
    m_err.clear();
    return true;
}

bool MapArt::maps (const std::string &terr, const std::string &clim) {
    MapTerrainData td;
    if (!m_w || !MapLoader::load_terrain_ppm(terr.c_str(), td)) return fail("terrain " + terr);
    if (td.width() != m_w || td.height() != m_h) return fail("terrain size");
    int cw = 0, ch = 0;
    std::vector<uint8_t> rgb;
    if (!rd_ppm(clim, cw, ch, rgb) || cw != m_w || ch != m_h) return fail("climate " + clim);
    const size_t n = (size_t)m_w * m_h;
    for (size_t i = 0; i < n; i++) {
        const u8 t = td.data()[i];
        const u8 cl = climate_from_rgb(rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2], nullptr);
        m_ti[i] = (uint8_t)ter_of(t, cl);
        m_kd[i] = t == TERR_HILLS[0] ? 1 : ((t == TERR_MOUNTAINS[0] || t == TERR_VOLCANO[0]) ? 2 : 0);
    }
    if (m_bm == B_JW && !m_jw.ld_map(terr, clim)) return fail("mk8 jw " + m_jw.err());
    if (m_bm != B_JW && !m_tw.ld_map(terr, clim)) return fail("mk8 tw " + m_tw.err());
    picks();
    m_ow.clear();
    const size_t sl = terr.rfind('/');
    const std::string ov = sl == std::string::npos ? "overlay.ppm" : terr.substr(0, sl + 1) + "overlay.ppm";
    if (!marks(ov, 0)) return false;
    if (m_bm != B_JW) m_tw.ld_fm(m_fm.data());
    fprep();
    m_pn.clear();
    m_err.clear();
    return true;
}

bool MapArt::take (const GameArraySimple &map, std::vector<uint8_t> &terr, std::vector<uint8_t> &clim) {
    if (map.width() < 1 || map.height() < 1) return fail("map");
    if (m_w && (map.width() != m_w || map.height() != m_h)) return fail("map size");
    m_w = map.width();
    m_h = map.height();
    const size_t n = (size_t)m_w * m_h;
    terr.assign(n, 0);
    clim.assign(n, 0);
    m_kd.assign(n, 0);
    m_ti.assign(n, 0);
    m_ow.assign(n, 255);
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            const u8 t = map.get_terrain((u16)c, (u16)r), cl = map.get_climate((u16)c, (u16)r);
            terr[i] = t;
            clim[i] = cl;
            m_ti[i] = (uint8_t)ter_of(t, cl);
            m_kd[i] = t == TERR_HILLS[0] ? 1 : ((t == TERR_MOUNTAINS[0] || t == TERR_VOLCANO[0]) ? 2 : 0);
            m_ow[i] = map.get_civ_owner((u16)c, (u16)r);
        }
    return true;
}

bool MapArt::arts (const std::string &dat, const std::string &art, const std::string &mate_path, const std::string &tex_root,
    const std::string &bld, int bm) {
    for (int k = 0; k < N_BANK; k++)
        if (!bank(dat + "/tile_" + G_BANK[k] + ".dat15", m_bk[k])) return fail(dat + "/tile_" + G_BANK[k] + ".dat15");
    m_bm = bm;
    if (m_bm == B_JW && !(m_jw.ld_tex(tex_root) && m_jw.bake(bld))) return fail("mk8 jw " + m_jw.err());
    if (m_bm != B_JW && !(m_tw.ld_tex(tex_root) && m_tw.bake(bld))) return fail("mk8 tw " + m_tw.err());
    if (m_bm != B_JW) {
        int fnb = 0, flm = 100;
        std::ifstream cf(G_CFG);
        std::string ln;
        while (std::getline(cf, ln)) {
            if (ln.compare(0, 25, "coast_farm_native_blend==") == 0) fnb = std::atoi(ln.c_str() + 25);
            if (ln.compare(0, 30, "coast_farm_native_blend_limit=") == 0) flm = std::atoi(ln.c_str() + 30);
        }
        m_tw.fnb(fnb, flm);
    }
    if (!mate(mate_path)) return fail("mate " + mate_path);
    if (!m_art.load(art)) return fail("art " + m_art.err());
    for (int k = 0; k < N_CL; k++) {
        const std::string nm = std::string(G_LAND[k]);
        const std::string p = tex_root + "/texture-" + nm + "/colors-" + nm + "_palette_texture_blurred.png";
        if (!tex(p, k)) return fail("land " + p);
    }
    int hd = 0;
    for (int g = 0; g < N_SH; g++) {
        m_sh[g] = m_art.find(G_SHEET[g]);
        const int s = G_SN[g];
        if (m_sh[g] < 0 || m_art.sheet(m_sh[g], 0).rows() < s * s || m_art.sheet(m_sh[g], 1).rows() < s * s)
            return fail(std::string("sheet ") + G_SHEET[g]);
        hd = std::max({hd, m_art.sheet(m_sh[g], 0).hd(), m_art.sheet(m_sh[g], 1).hd()});
    }
    m_top = hd + A_FT;
    if (!gbld()) return false;
    {
        const size_t p = art.rfind("/art_noise/");
        const std::string hill = p == std::string::npos ? art : art.substr(0, p);
        tload(hill + "/sprite_trees/dense1");
    }
    if (!sload()) return fail(m_err.empty() ? "flat trees" : m_err);
    cfgw();
    tmsk();
    return true;
}

bool MapArt::load (const GameArraySimple &map, const std::string &dat, const std::string &art, const std::string &mate_path,
    const std::string &tex_root, const std::string &bld, int bm) {
    std::vector<uint8_t> terr, clim;
    if (!take(map, terr, clim)) return false;
    if (!marks(map, 1)) return false;
    if (!arts(dat, art, mate_path, tex_root, bld, bm)) return false;
    if (m_bm == B_JW && !m_jw.ld_map(m_w, m_h, terr.data(), clim.data())) return fail("mk8 jw " + m_jw.err());
    if (m_bm != B_JW && !m_tw.ld_map(m_w, m_h, terr.data(), clim.data())) return fail("mk8 tw " + m_tw.err());
    picks();
    if (!fpack()) return fail(m_err.empty() ? "forest" : m_err);
    if (!rload()) return fail(m_err.empty() ? "river" : m_err);
    if (!fmload()) return fail(m_err.empty() ? "farm" : m_err);
    if (!bdload()) return fail(m_err.empty() ? "border" : m_err);
    if (!ctload()) return fail(m_err.empty() ? "city" : m_err);
    if (m_bm != B_JW) m_tw.ld_fm(m_fm.data());
    m_x0 = -m_h * U_DX;
    m_x1 = m_w * U_DX;
    m_y0 = -m_top;
    m_y1 = (m_w + m_h) * U_DY;
    m_err.clear();
    return true;
}

bool MapArt::maps (const GameArraySimple &map) {
    std::vector<uint8_t> terr, clim;
    if (!m_w || !take(map, terr, clim)) return fail(m_err.empty() ? "map" : m_err);
    if (m_bm == B_JW && !m_jw.ld_map(m_w, m_h, terr.data(), clim.data())) return fail("mk8 jw " + m_jw.err());
    if (m_bm != B_JW && !m_tw.ld_map(m_w, m_h, terr.data(), clim.data())) return fail("mk8 tw " + m_tw.err());
    picks();
    if (!marks(map, 1)) return false;
    if (m_bm != B_JW) m_tw.ld_fm(m_fm.data());
    fprep();
    m_pn.clear();
    m_err.clear();
    return true;
}

//================================================================================================================================
//=> - MapArt: picks -
//================================================================================================================================

bool MapArt::on (int k, int r, int c) const {
    if (r < 0 || c < 0 || r >= m_h || c >= m_w) return false;
    const uint8_t v = m_kd[(size_t)r * m_w + c];
    return k ? v != 0 : v == 2;
}

bool MapArt::blk (int k, int r, int c, int s) const {
    if (r < 0 || c < 0) return false;
    const int r0 = r / s * s, c0 = c / s * s;
    if (r0 + s > m_h || c0 + s > m_w) return false;
    for (int dr = 0; dr < s; dr++)
        for (int dc = 0; dc < s; dc++)
            if (!on(k, r0 + dr, c0 + dc)) return false;
    return true;
}

bool MapArt::mt (int r, int c, int d) const {
    return (m_mb[r % 4][c % 4] & (1 << d)) != 0;
}

int MapArt::e2 (int k, int r, int c, int d) const {
    const int nr = r + G_DR[d], nc = c + G_DC[d];
    if (!on(k, nr, nc)) return E_OFF;
    if ((nr / 2 != r / 2 || nc / 2 != c / 2) && blk(k, nr, nc, 2)) {
        if (mt(r / 2, c / 2, d)) return E_S2;
        return m_rc && mt(r, c, d) ? E_S1 : E_OFF;
    }
    return mt(r, c, d) ? E_S1 : E_OFF;
}

int MapArt::e4 (int k, int r, int c, int d) const {
    const int sr = r / 4 * 4, sc = c / 4 * 4;
    const int nr = d == 0 ? sr - 1 : (d == 2 ? sr + 4 : r), nc = d == 1 ? sc + 4 : (d == 3 ? sc - 1 : c);
    if (!on(k, nr, nc)) return F_OFF;
    if (blk(k, nr, nc, 4)) {
        if (mt(r / 4, c / 4, d)) return F_S4;
        return m_rc && mt(r / 2, c / 2, d) ? F_S2 : F_OFF;
    }
    if (blk(k, nr, nc, 2)) {
        if (mt(r / 2, c / 2, d)) return F_S2;
        return m_rc && mt(r, c, d) ? F_S1 : F_OFF;
    }
    return mt(r, c, d) ? F_S1 : F_OFF;
}

int MapArt::ef (int k, int r, int c, int d) const {
    const int dr = r % 4, dc = c % 4, m = e4(k, r, c, d);
    if (m == F_S1 && face2(dr, dc, d)) return D_S1;
    if (m == F_S2) return face2(dr, dc, d) ? D_S2 : D_BODY;
    return m == F_S4 && face4(dr, dc, d) ? D_S4 : D_OFF;
}

uint16_t MapArt::pick (int k, int r, int c) const {
    if (!on(k, r, c)) return P_NONE;
    const int gi = blk(k, r, c, 4) ? 2 : (blk(k, r, c, 2) ? 1 : 0), g = 1 << gi;
    if (gi == 1) {
        const int *q = G_QD[(r % 2) * 2 + c % 2], m0 = e2(k, r, c, q[0]), m1 = e2(k, r, c, q[1]);
        if (m0 == E_S1 || m1 == E_S1) return pk(3, m0 + 3 * m1, r, c);
    }
    if (gi == 2) {
        const int *q = G_QD[(r % 4 / 2) * 2 + c % 4 / 2];
        const int d0 = ef(k, r, c, q[0]), d1 = ef(k, r, c, q[1]);
        if (d0 == D_S1 || d1 == D_S1) return pk(5, d0 + D_N * d1, r, c);
        int m0 = e4(k, r, c, q[0]), m1 = e4(k, r, c, q[1]);
        m0 = m0 == F_S2 || m0 == F_S4 ? m0 : F_OFF;
        m1 = m1 == F_S2 || m1 == F_S4 ? m1 : F_OFF;
        if (m0 == F_S2 || m1 == F_S2) return pk(4, m0 + 3 * m1, r, c);
    }
    const int sr = r / g, sc = c / g;
    int nb = 0;
    for (int d = 0; d < 4; d++)
        if (blk(k, (sr + G_DR[d]) * g, (sc + G_DC[d]) * g, g)) nb |= 1 << d;
    return pk(gi, mask(g, r % g, c % g, m_mb[sr % 4][sc % 4] & 15, nb), r, c);
}

bool MapArt::gbld () {
    m_bxy.clear();
    for (int g = 0; g < N_SH; g++) {
        const ArtSheet &s = m_art.sheet(m_sh[g], 1);
        const int rows = s.rows(), cols = s.cols(), cw = s.cw(), oh = s.oh();
        if (cw < 1 || oh < 1 || cw > 255 || oh > 255) return fail("hill cell");
        const int n = rows * cols;
        m_bo[g].assign((size_t)n, 0);
        m_bc[g].assign((size_t)n, 0);
        std::vector<uint8_t> occ((size_t)cw * oh, 0);
        for (int row = 0; row < rows; row++)
            for (int col = 0; col < cols; col++) {
                const uint8_t *b = s.cell(row, col);
                const size_t i = (size_t)row * cols + col;
                m_bo[g][i] = (uint32_t)(m_bxy.size() / 2);
                if (!b) continue;
                const int boh = (int)b[0] | ((int)b[1] << 8), bcw = (int)b[2] | ((int)b[3] << 8);
                if (boh != oh || bcw != cw) return fail("hill span");
                std::fill(occ.begin(), occ.end(), (uint8_t)0);
                const uint8_t *off = b + 8, *ent = off + (oh + 1) * 2;
                for (int y = 0; y < oh; y++) {
                    const unsigned a = (unsigned)off[y * 2] | ((unsigned)off[y * 2 + 1] << 8);
                    const unsigned e1 = (unsigned)off[y * 2 + 2] | ((unsigned)off[y * 2 + 3] << 8);
                    int x = -1;
                    for (unsigned e = a; e < e1; e++) {
                        x += ent[(size_t)e * 4];
                        if (x >= 0 && x < cw) occ[(size_t)y * cw + x] = 1;
                    }
                }
                int cnt = 0;
                for (int y = 0; y < oh; y++)
                    for (int x = 0; x < cw; x++) {
                        if (!occ[(size_t)y * cw + x]) continue;
                        const int yu = y - 1;
                        int top = yu < 0;
                        if (!top) {
                            const int xl = x - 1, xr = x + 1;
                            if (xl < 0 || !occ[(size_t)yu * cw + xl]) top = 1;
                            else if (!occ[(size_t)yu * cw + x]) top = 1;
                            else if (xr >= cw || !occ[(size_t)yu * cw + xr]) top = 1;
                        }
                        if (!top) continue;
                        m_bxy.push_back((uint8_t)x);
                        m_bxy.push_back((uint8_t)y);
                        cnt++;
                    }
                if (cnt > 65535) return fail("hill border");
                m_bc[g][i] = (uint16_t)cnt;
            }
    }
    return true;
}

int MapArt::kd (int r, int c) const {
    if (r < 0 || c < 0 || r >= m_h || c >= m_w) return -1;
    return m_kd[(size_t)r * m_w + c];
}

bool MapArt::hbd (int r, int c, int &ox, int &oy, const uint8_t *&xy, int &n) const {
    xy = nullptr;
    n = 0;
    if (r < 0 || c < 0 || r >= m_h || c >= m_w) return false;
    const size_t i = (size_t)r * m_w + c;
    if (m_kd[i] != 1 || m_ph.empty() || m_ph[i] == P_NONE) return false;
    const uint16_t ph = m_ph[i];
    const int g = ph >> 13, row = ph & 255, col = (ph >> 8) & 31;
    if (g < 0 || g >= N_SH || m_sh[g] < 0 || m_bc[g].empty()) return false;
    const ArtSheet &s = m_art.sheet(m_sh[g], 1);
    if (row >= s.rows() || col >= s.cols()) return false;
    const size_t k = (size_t)row * s.cols() + col;
    n = m_bc[g][k];
    if (n) xy = m_bxy.data() + (size_t)m_bo[g][k] * 2;
    ox = (c - r) * U_DX - s.cw() / 2;
    oy = (c + r) * U_DY - (s.hd() + A_FT / 2);
    return n > 0;
}

void MapArt::picks () {
    const size_t n = (size_t)m_w * m_h;
    m_pm.assign(n, (uint16_t)P_NONE);
    m_ph.assign(n, (uint16_t)P_NONE);
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            m_pm[(size_t)r * m_w + c] = pick(0, r, c);
            m_ph[(size_t)r * m_w + c] = pick(1, r, c);
        }
}

void MapArt::rc (bool on) {
    m_rc = on;
    m_pn.clear();
    picks();
    m_art.drop();
}

//================================================================================================================================
//=> - MapArt: draw -
//================================================================================================================================

bool MapArt::at (int u, int v, int &r, int &c) const {
    if ((u + v) & 1) return false;
    r = (v - u) / 2;
    c = (v + u) / 2;
    return r >= 0 && c >= 0 && r < m_h && c < m_w;
}

bool MapArt::hit (int wx, int wy, int &r, int &c) const {
    int br = -1, bc = -1, bv = -1;
    const int u0 = fdiv(wx - A_CW, U_DX) - 1, u1 = fdiv(wx + A_CW, U_DX) + 1;
    const int v0 = fdiv(wy - A_FT, U_DY) - 1, v1 = fdiv(wy + m_top + A_FT, U_DY) + 1;
    for (int v = v0; v <= v1; v++)
        for (int u = u0; u <= u1; u++) {
            int rr = 0, cc = 0;
            if (!at(u, v, rr, cc) || !m_kd[(size_t)rr * m_w + cc]) continue;
            const int cx = (cc - rr) * U_DX, cy = (cc + rr) * U_DY, px = wx - (cx - A_CW / 2);
            if (px < 0 || px >= A_CW) continue;
            for (int py = 0; py < A_FT; py++) {
                const float h = th(rr, cc, px, py);
                if (h < 0.0f) continue;
                const int sy = cy - A_FT / 2 + py - (int)std::lround(h);
                if (sy < wy - 1 || sy > wy + 1) continue;
                if (v > bv) br = rr, bc = cc, bv = v;
                break;
            }
        }
    if (br >= 0) {
        r = br;
        c = bc;
        return true;
    }
    double bd = 1e9;
    const double fu = wx / (double)U_DX, fv = wy / (double)U_DY;
    const int gr = (int)std::floor((fv - fu) * 0.5 + 0.5), gc = (int)std::floor((fv + fu) * 0.5 + 0.5);
    for (int rr = gr - 2; rr <= gr + 2; rr++)
        for (int cc = gc - 2; cc <= gc + 2; cc++) {
            if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w) continue;
            const double dx = wx + 0.5 - (cc - rr) * U_DX, dy = wy + 0.5 - (cc + rr) * U_DY;
            if (std::fabs(dx) / 50.0 + std::fabs(dy) / 25.0 > 1.0) continue;
            const double d = dx * dx + dy * dy;
            if (d < bd) bd = d, br = rr, bc = cc;
        }
    if (br < 0) return false;
    r = br;
    c = bc;
    return true;
}

void MapArt::flat (uint8_t *fr, int fw, int fh, int x, int y, int r, int c) const {
    const Bank &b = m_bk[G_TB[m_ti[(size_t)r * m_w + c]]];
    const int sr = r - c, it = modp((r + c - (sr & 1)) / 2, b.m_rows) * b.m_cols + modp(sr, b.m_cols);
    tile(fr, fw, fh, x, y, b.m_px.data() + (size_t)it * T_W * T_H * 3, b.m_rn.data() + (size_t)it * T_H * 2);
}

void MapArt::tile (uint8_t *fr, int fw, int fh, int x, int y, const uint8_t *px, const uint8_t *rn) const {
    for (int ty = 0; ty < T_H; ty++) {
        const int fy = y + ty;
        if (fy < 0 || fy >= fh) continue;
        const int xa = std::max((int)rn[ty * 2], -x), xb = std::min((int)rn[ty * 2 + 1], fw - x);
        uint8_t *o = fr + ((size_t)fy * fw + x + xa) * 4;
        const uint8_t *s = px + (ty * T_W + xa) * 3;
        for (int tx = xa; tx < xb; tx++, o += 4, s += 3) {
            o[0] = s[0];
            o[1] = s[1];
            o[2] = s[2];
        }
    }
}

int MapArt::draw (uint8_t *fr, int fw, int fh, int x, int y) const {
    m_fr++;
    m_nm = 0;
    int n = 0;
    for (int py = fdiv(y, C_H); py <= fdiv(y + fh - 1, C_H); py++)
        for (int px = fdiv(x, C_W); px <= fdiv(x + fw - 1, C_W); px++) {
            Pane &p = m_pn[(uint64_t)(uint32_t)px << 32 | (uint32_t)py];
            if (p.m_px.empty()) {
                p.m_px.resize((size_t)C_W * C_H * 4);
                n += rnd(p.m_px.data(), C_W, C_H, px * C_W, py * C_H);
                m_nm++;
            }
            p.m_fr = m_fr;
            const int xa = std::max(x, px * C_W), xb = std::min(x + fw, px * C_W + C_W);
            const int ya = std::max(y, py * C_H), yb = std::min(y + fh, py * C_H + C_H);
            for (int wy = ya; wy < yb; wy++)
                memcpy(fr + ((size_t)(wy - y) * fw + xa - x) * 4, &p.m_px[((size_t)(wy - py * C_H) * C_W + xa - px * C_W) * 4],
                    (size_t)(xb - xa) * 4);
        }
    for (auto it = m_pn.begin(); it != m_pn.end();)
        it = it->second.m_fr != m_fr ? m_pn.erase(it) : std::next(it);
    return n;
}

void MapArt::dirty (int r, int c) {
    const int cx = (c - r) * U_DX, cy = (c + r) * U_DY, hw = T_W + A_CW / 2;
    const int x0 = cx - hw, x1 = cx + hw, y0 = cy - T_H - m_top - A_FT, y1 = cy + T_H + A_FT;
    for (int py = fdiv(y0, C_H); py <= fdiv(y1, C_H); py++)
        for (int px = fdiv(x0, C_W); px <= fdiv(x1, C_W); px++) m_pn.erase((uint64_t)(uint32_t)px << 32 | (uint32_t)py);
}

void MapArt::bl (bool on) {
    m_bl = on;
    m_pn.clear();
}

void MapArt::os (bool on) {
    m_os = on;
    m_pn.clear();
}

void MapArt::crops (const uint8_t *on, const uint8_t *rgba, int cw, int ch, const int16_t *dx, const int16_t *dy) {
    const size_t n = (size_t)m_w * m_h;
    m_fon.assign(n, 0);
    m_fpx.clear();
    m_fdx.assign(n, 0);
    m_fdy.assign(n, 0);
    m_fcw = 0;
    m_fch = 0;
    m_pn.clear();
    if (!on || !rgba || !dx || !dy || cw < 1 || ch < 1 || !n) return;
    m_fcw = cw;
    m_fch = ch;
    m_fpx.assign(n * (size_t)cw * ch * 4, 0);
    for (size_t i = 0; i < n; i++) {
        m_fon[i] = on[i] ? 1 : 0;
        m_fdx[i] = dx[i];
        m_fdy[i] = dy[i];
        if (!m_fon[i]) continue;
        memcpy(m_fpx.data() + i * (size_t)cw * ch * 4, rgba + i * (size_t)cw * ch * 4, (size_t)cw * ch * 4);
    }
}

int MapArt::cput (uint8_t *fr, int fw, int fh, int x, int y) const {
    if (m_fon.empty() || m_fcw < 1 || m_fch < 1) return 0;
    int n = 0;
    for (int s = 0; s <= (m_h - 1) + (m_w - 1); s++)
        for (int r = 0; r < m_h; r++) {
            const int c = s - r;
            if (c < 0 || c >= m_w) continue;
            const size_t i = (size_t)r * m_w + c;
            if (!m_fon[i]) continue;
            const int cx = (c - r) * U_DX - x, cy = (c + r) * U_DY - y;
            const uint8_t *src = m_fpx.data() + i * (size_t)m_fcw * m_fch * 4;
            for (int fy = 0; fy < m_fch; fy++)
                for (int fx = 0; fx < m_fcw; fx++) {
                    const uint8_t *p = src + ((size_t)fy * m_fcw + fx) * 4;
                    if (p[3] <= 0) continue;
                    const int px = cx + m_fdx[i] + fx, py = cy + m_fdy[i] + fy;
                    if (px < 0 || py < 0 || px >= fw || py >= fh) continue;
                    uint8_t *o = fr + ((size_t)py * fw + px) * 4;
                    if (p[3] >= 255) {
                        o[0] = p[0];
                        o[1] = p[1];
                        o[2] = p[2];
                    } else {
                        const int a = p[3];
                        o[0] = (uint8_t) ((o[0] * (255 - a) + p[0] * a) / 255);
                        o[1] = (uint8_t) ((o[1] * (255 - a) + p[1] * a) / 255);
                        o[2] = (uint8_t) ((o[2] * (255 - a) + p[2] * a) / 255);
                    }
                    n++;
                }
        }
    return n;
}

int MapArt::rnd (uint8_t *fr, int fw, int fh, int x, int y) const {
    const auto g0 = m_bt ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point();
    if (m_art.pairs() > (size_t)A_CAP) m_art.drop();
    const int gh = fh + m_top + A_FT;
    m_gb.resize((size_t)fw * gh * 4);
    uint8_t *gb = m_gb.data();
    const int u0 = fdiv(x - T_W, U_DX), u1 = fdiv(x + fw + T_W, U_DX);
    int r, c, n = 0;
    if (m_bl && m_bm == B_JW) m_jw.draw(gb, fw, gh, x, y);
    else if (m_bl) m_tw.drawf(gb, fw, gh, x, y);
    else {
        std::fill((uint32_t *)gb, (uint32_t *)gb + (size_t)fw * gh, G_BG);
        for (int v = fdiv(y - T_H, U_DY); v <= fdiv(y + gh + T_H, U_DY); v++)
            for (int u = u0; u <= u1; u++)
                if (at(u, v, r, c)) flat(gb, fw, gh, u * U_DX - U_DX - x, v * U_DY - U_DY - y, r, c);
    }
    n += fmput(gb, fw, gh, x, y);
    n += oput(gb, fw, gh, x, y);
    n += bdput(gb, fw, gh, x, y);
    memcpy(fr, gb, (size_t)fw * fh * 4);
    m_art.gnd(gb, fw, gh);
    if (m_bt) m_bms[0] += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - g0).count();
    n += cput(fr, fw, fh, x, y);
    std::vector<uint8_t> mk((size_t)fw * fh, 0);
    const int mg = std::max(m_top + m_fh + A_FT, m_rok ? m_rw + m_rh : 0);
    const int ou0 = fdiv(x - mg, U_DX), ou1 = fdiv(x + fw + mg, U_DX);
    const int v0 = fdiv(y - mg, U_DY), v1 = fdiv(y + fh + mg, U_DY);
    if (m_rok) m_rhv.clear();
    for (int v = v0; v <= v1; v++) {
        if (m_rok)
            for (int u = ou0; u <= ou1; u++) {
                if (!at(u, v, r, c)) continue;
                n += rput(fr, fw, fh, r, c, u * U_DX - x, v * U_DY - y);
            }
        for (int u = ou0; u <= ou1; u++) {
            if (!at(u, v, r, c)) continue;
            const size_t i = (size_t)r * m_w + c;
            const int cx = u * U_DX - x, cy = v * U_DY - y;
            const auto t0 = m_bt ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point();
            if (!m_kd[i]) n += fput(fr, fw, fh, x, y, r, c, cx, cy, mk);
            else if (m_kd[i] == 1 && m_ph[i] != P_NONE) {
                const uint16_t ph = m_ph[i];
                const ArtSheet &s = m_art.sheet(m_sh[ph >> 13], 1);
                n += m_art.put(s, ph & 255, (ph >> 8) & 31, fr, fw, fh, cx - s.cw() / 2, cy - (s.hd() + A_FT / 2), r, c);
                if (m_tok) n += tput(fr, fw, fh, x, y, r, c, mk);
            }
            else if (m_kd[i] == 2 && m_ph[i] != P_NONE) {
                const uint16_t ph = m_ph[i], pm = m_pm[i];
                if (pm != P_NONE && m_art.feet())
                    n += m_art.fuse(m_sh[pm >> 13], pm & 255, (pm >> 8) & 31, m_sh[ph >> 13], ph & 255, (ph >> 8) & 31,
                        fr, fw, fh, cx - A_CW / 2, cy - A_FT / 2, r, c);
                else {
                    const uint16_t q = pm != P_NONE ? pm : ph;
                    const ArtSheet &s = m_art.sheet(m_sh[q >> 13], pm != P_NONE ? 0 : 1);
                    n += m_art.put(s, q & 255, (q >> 8) & 31, fr, fw, fh, cx - s.cw() / 2, cy - (s.hd() + A_FT / 2), r, c);
                }
                if (m_tok) n += tput(fr, fw, fh, x, y, r, c, mk);
            }
            if (m_bt) {
                int k = 1;
                if (!m_kd[i]) k = !m_fk.empty() && m_fk[i] == 1 ? 2 : (!m_fk.empty() && m_fk[i] == 2 ? 3 : 1);
                else if (m_kd[i] == 1) {
                    const int cut = !m_fk.empty() && m_fk[i] == 1 && (m_fa[i] & 0x8f);
                    k = (!m_fk.empty() && m_fk[i] == 2) || cut ? 6 : (m_fo[i] ? 5 : 4);
                }
                else k = (m_ti[i] == TER_DESERT) ? 7 : 8;
                m_bms[k] += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
                m_bn[k]++;
            }
        }
    }
    for (int i : m_rhv) m_rb[(size_t)i] = 0;
    n += ctput(fr, fw, fh, x, y);
    m_art.gnd(nullptr, 0, 0);
    return n;
}

static unsigned rd16 (const uint8_t *p) {
    return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static uint32_t rd32 (const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return v;
}

static bool rd_cfg (const std::string &path, int &cw, int &ch) {
    std::ifstream f(path);
    std::string ln;
    cw = ch = 0;
    while (std::getline(f, ln)) {
        if (ln.compare(0, 8, "cell_w==") == 0) cw = std::atoi(ln.c_str() + 8);
        if (ln.compare(0, 8, "cell_h==") == 0) ch = std::atoi(ln.c_str() + 8);
    }
    return cw > 0 && ch > 0;
}

static bool rd_png (const std::string &path, int &w, int &h, std::vector<uint8_t> &px) {
    SDL_Surface *s = IMG_Load(path.c_str());
    SDL_Surface *t = s ? SDL_ConvertSurfaceFormat(s, SDL_PIXELFORMAT_RGBA32, 0) : nullptr;
    if (s) SDL_FreeSurface(s);
    if (!t) return false;
    w = t->w;
    h = t->h;
    px.resize((size_t)w * h * 4);
    for (int y = 0; y < h; y++) memcpy(&px[(size_t)y * w * 4], (const uint8_t *)t->pixels + (size_t)y * t->pitch, (size_t)w * 4);
    SDL_FreeSurface(t);
    return true;
}

bool MapArt::tload (const std::string &dir) {
    static const char *KND[2] = {"hill", "both"};
    m_tok = false;
    for (int k = 0; k < 2; k++)
        for (int g = 0; g < N_SH; g++) {
            const std::string d = dir + "/" + KND[k] + "/" + G_SHEET[g];
            if (!rd_cfg(d + "/sheet.cfg", m_tcw[k][g], m_tch[k][g])) return false;
            std::ifstream f(d + "/roots.bin", std::ios::binary);
            char mg[4];
            uint16_t nr = 0, nc = 0;
            if (!f.read(mg, 4) || std::memcmp(mg, "TRRT", 4) || !f.read((char *)&nr, 2) || !f.read((char *)&nc, 2)) return false;
            if (!nr || !nc) return false;
            m_tnr[k][g] = nr;
            m_tnc[k][g] = nc;
            m_tn[k][g].assign((size_t)nr * nc, 0);
            m_tr[k][g].clear();
            for (int i = 0; i < (int)nr * nc; i++) {
                uint16_t n = 0;
                if (!f.read((char *)&n, 2)) return false;
                m_tn[k][g][i] = n;
                for (int j = 0; j < n; j++) {
                    uint16_t x = 0, y = 0;
                    uint8_t v = 0;
                    if (!f.read((char *)&x, 2) || !f.read((char *)&y, 2) || !f.read((char *)&v, 1)) return false;
                    m_tr[k][g].push_back(x);
                    m_tr[k][g].push_back(y);
                    m_tr[k][g].push_back(v);
                }
            }
        }
    for (int v = 0; v < 16; v++) {
        int w = 0, h = 0;
        std::vector<uint8_t> px;
        const std::string nm = dir + "/pine/" + (v < 10 ? "0" : "") + std::to_string(v) + ".png";
        if (!rd_png(nm, w, h, px)) return false;
        m_sx[v].clear();
        m_sc[v].clear();
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++) {
                const uint8_t *p = &px[((size_t)y * w + x) * 4];
                if (!p[3]) continue;
                m_sx[v].push_back((int16_t)(x - w / 2));
                m_sx[v].push_back((int16_t)(y - h + 1));
                m_sc[v].insert(m_sc[v].end(), p, p + 4);
            }
        const std::string ns = dir + "/pine/" + (v < 10 ? "0" : "") + std::to_string(v) + "s.png";
        m_hx[v].clear();
        m_ha[v].clear();
        if (!rd_png(ns, w, h, px)) return false;
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++) {
                const uint8_t *p = &px[((size_t)y * w + x) * 4];
                if (!p[3]) continue;
                m_hx[v].push_back((int16_t)(x + 1 - w / 2));
                m_hx[v].push_back((int16_t)(y - h / 2));
                m_ha[v].push_back(p[3]);
            }
    }
    m_tok = true;
    return true;
}

static uint32_t srnd (uint32_t &s) {
    s = s * 1664525u + 1013904223u;
    return s;
}

static int sclamp (int v) {
    return v < 0 ? 0 : (v > 255 ? 255 : v);
}

static void spack (std::vector<int16_t> &xy, std::vector<uint8_t> &px, const uint8_t *src, int w, int h, int ox, int oy) {
    xy.clear();
    px.clear();
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            const uint8_t *p = src + ((size_t)y * w + x) * 4;
            if (!p[3]) continue;
            xy.push_back((int16_t)(x - ox));
            xy.push_back((int16_t)(y - oy));
            px.insert(px.end(), p, p + 4);
        }
}

bool MapArt::sload () {
    for (int k = 0; k < 2; k++)
        for (int v = 0; v < F_V; v++) {
            uint32_t sd = 1009u * (uint32_t)(v + 1) + 9176u * (uint32_t)(k + 1);
            const double t = (srnd(sd) >> 8) / 16777215.0;
            int w = k ? 12 + (int)(srnd(sd) % 3) - 1 : 5 + (int)(srnd(sd) % 3) - 1;
            int h = k ? 12 + (int)(srnd(sd) % 3) - 1 : 10 + (int)(srnd(sd) % 3) - 1;
            if (w < 1) w = 1;
            if (h < 1) h = 1;
            std::vector<uint8_t> raw((size_t)w * h * 4, 0);
            int r0, g0, b0;
            if (k) {
                r0 = (int)(33 + (39 - 33) * t);
                g0 = (int)(74 + (128 - 74) * t);
                b0 = 27;
            } else {
                r0 = (int)(3 + (9 - 3) * t);
                g0 = (int)(31 + (61 - 31) * t);
                b0 = (int)(22 + (45 - 22) * t);
            }
            for (int y = 0; y < h; y++) {
                const double yf = h > 1 ? y / (double)(h - 1) : 0.0;
                for (int x = 0; x < w; x++) {
                    uint8_t *p = &raw[((size_t)(h - 1 - y) * w + (w - 1 - x)) * 4];
                    int a, r, g, b;
                    if (k) {
                        const double cx = (w - 1) / 2.0, cy = (h - 1) / 2.0, rad = (w < h ? w : h) / 2.0;
                        const double dx = x - cx, dy = y - cy;
                        if (std::sqrt(dx * dx + dy * dy) > rad) continue;
                        a = sclamp(255 + (int)(srnd(sd) % 17) - 8);
                        double mid = cx;
                        if (std::fabs(y - cy) <= h / 2.0 && h > 0)
                            mid = cx + ((h / 2.0) * std::cos(std::asin((y - cy) / (h / 2.0)))) * 0.5 - 1.0;
                        double fac = x <= (int)(cx - rad) ? 1.0 : (x >= (int)(cx + rad) ? 0.1 : (x < mid ? 1.1 : 0.4));
                        const double xs = w > 1 ? x / (double)(w - 1) : 0.0;
                        const int n0 = (int)(-12 - xs * 80.0), n1 = (int)(12 - xs * 40.0);
                        const int noise = n0 + (int)(srnd(sd) % (unsigned)(n1 - n0 + 1));
                        r = sclamp((int)(r0 * fac) + noise);
                        g = sclamp((int)(g0 * fac) + noise);
                        b = sclamp((int)(b0 * fac) + noise);
                    } else {
                        double top = 255.0;
                        if (x != 0 && x != w - 1) {
                            const double cx = (w - 1) / 2.0, wt = std::fabs(x - cx) / (cx > 0.0 ? cx : 1.0);
                            top = 255.0 * wt + 127.0 * (1.0 - wt);
                        }
                        a = 255 - sclamp((int)(top * yf) + (int)(srnd(sd) % 17) - 8);
                        double fac = 0.3;
                        if (w == 1) fac = 1.3;
                        else if (x == 0) fac = 1.3;
                        else if (x == 1) fac = 2.0;
                        else if (x == w - 2) fac = 0.7;
                        else if (x < w - 1) {
                            const double u = w > 3 ? (x - 1) / (double)(w - 3) : 0.0;
                            fac = 2.0 + (0.7 - 2.0) * u;
                        }
                        r = sclamp((int)(r0 * fac));
                        g = sclamp((int)(g0 * fac));
                        b = sclamp((int)(b0 * fac));
                    }
                    p[0] = (uint8_t)r;
                    p[1] = (uint8_t)g;
                    p[2] = (uint8_t)b;
                    p[3] = (uint8_t)a;
                }
            }
            spack(m_ux[k][v], m_uc[k][v], raw.data(), w, h, w / 2, h - 1);
            const double sl = h * 1.2, swid = std::max(1.0, h * 0.6 - 2.0);
            const int bw = std::max(1, (int)(sl + swid * 2.0) + 8), bh = bw;
            std::vector<uint8_t> sh((size_t)bw * bh, 0);
            const double ang = 30.0 * 3.141592653589793 / 180.0, ca = std::cos(ang), sa = std::sin(ang);
            for (int y = 0; y < bh; y++)
                for (int x = 0; x < bw; x++) {
                    const double dx = x + 0.5 - bw / 2.0, dy = y + 0.5 - bh / 2.0;
                    const double u = dx * ca + dy * sa, vv = -dx * sa + dy * ca;
                    if ((u * u) / ((sl / 2.0) * (sl / 2.0)) + (vv * vv) / ((swid / 2.0) * (swid / 2.0)) <= 1.0)
                        sh[(size_t)y * bw + x] = 120;
                }
            m_vx[k][v].clear();
            m_va[k][v].clear();
            for (int y = 0; y < bh; y++)
                for (int x = 0; x < bw; x++) {
                    const uint8_t a = sh[(size_t)y * bw + x];
                    if (!a) continue;
                    m_vx[k][v].push_back((int16_t)(x - bw / 2 - 4));
                    m_vx[k][v].push_back((int16_t)(y - bh / 2));
                    m_va[k][v].push_back(a);
                }
        }
    return true;
}

static std::string newest_cfg (const std::string &dir) {
    DIR *d = opendir(dir.c_str());
    if (!d) return "";
    std::string best;
    time_t bt = 0;
    while (dirent *e = readdir(d)) {
        const std::string nm = e->d_name;
        if (nm.size() < 10 || nm.compare(nm.size() - 10, 10, ".fplacecfg")) continue;
        struct stat st;
        if (stat((dir + "/" + nm).c_str(), &st)) continue;
        if (best.empty() || st.st_mtime >= bt) best = nm.substr(0, nm.size() - 10), bt = st.st_mtime;
    }
    closedir(d);
    return best;
}

static bool rd_kv (const std::string &path, std::string &sheet, std::string &seed, std::string &rank, int &n, int &cw,
    int &ch) {
    std::ifstream f(path);
    std::string ln;
    sheet.clear();
    seed.clear();
    rank.clear();
    n = cw = ch = 0;
    if (!f) return false;
    while (std::getline(f, ln)) {
        if (ln.compare(0, 7, "sheet==") == 0) sheet = ln.substr(7), n = std::atoi(ln.c_str() + 7);
        else if (ln.compare(0, 6, "seed==") == 0) seed = ln.substr(6);
        else if (ln.compare(0, 6, "rank==") == 0) rank = ln.substr(6);
        else if (ln.compare(0, 8, "cell_w==") == 0) cw = std::atoi(ln.c_str() + 8);
        else if (ln.compare(0, 8, "cell_h==") == 0) ch = std::atoi(ln.c_str() + 8);
    }
    return true;
}

bool MapArt::marks (const std::string &ov, int mtn) {
    int w = 0, h = 0;
    std::vector<uint8_t> rgb;
    if (!rd_ppm(ov, w, h, rgb) || w != m_w || h != m_h) return fail("overlay " + ov);
    m_fo.assign((size_t)m_w * m_h, 0);
    m_rv.assign((size_t)m_w * m_h, 0);
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            const uint8_t *p = &rgb[i * 3];
            if (m_ti[i] == TER_DESERT) m_fo[i] = 0;
            else if (mtn && m_kd[i] == 2) m_fo[i] = 1;
            else if (p[0] == OV_FOREST[1] && p[1] == OV_FOREST[2] && p[2] == OV_FOREST[3]) m_fo[i] = 1;
        }
    const size_t sl = ov.rfind('/');
    const std::string rp = sl == std::string::npos ? "rivers.ppm" : ov.substr(0, sl + 1) + "rivers.ppm";
    if (rd_ppm(rp, w, h, rgb) && w == m_w && h == m_h)
        for (size_t i = 0; i < m_rv.size(); i++)
            if (rgb[i * 3] | rgb[i * 3 + 1] | rgb[i * 3 + 2]) m_rv[i] = 1;
    m_fm.assign((size_t)m_w * m_h, 0);
    m_ct.assign((size_t)m_w * m_h, 0);
    return true;
}

bool MapArt::marks (const GameArraySimple &map, int mtn) {
    if (map.width() != m_w || map.height() != m_h) return fail("overlay size");
    m_fo.assign((size_t)m_w * m_h, 0);
    m_rv.assign((size_t)m_w * m_h, 0);
    m_fm.assign((size_t)m_w * m_h, 0);
    m_ct.assign((size_t)m_w * m_h, 0);
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            const u16 ov = map.get_overlay((u16)c, (u16)r);
            if (ov == (u16)MapOverlay::City) m_ct[i] = 1;
            if (m_ti[i] == TER_DESERT) m_fo[i] = 0;
            else if (mtn && m_kd[i] == 2) m_fo[i] = 1;
            else if (ov == (u16)MapOverlay::Forest || ov == (u16)MapOverlay::Jungle) m_fo[i] = 1;
            if (map.get_river((u16)c, (u16)r)) m_rv[i] = 1;
            if (ov != (u16)MapOverlay::Farm || m_kd[i]) continue;
            if (m_ti[i] == TER_PLAINS) m_fm[i] = 1;
            else if (m_ti[i] == TER_GRASSLANDS) m_fm[i] = 2;
            else if (m_ti[i] == TER_BLACKSOIL) m_fm[i] = 3;
        }
    return true;
}

bool MapArt::fload (const std::string &ov) {
    if (!marks(ov, 1)) return false;
    return fpack();
}

bool MapArt::fpack () {
    const std::string cfg = newest_cfg(G_FDIR);
    if (cfg.empty()) return fail("forest cfg");
    std::string sh, sd, rk;
    int n = 0, cw = 0, ch = 0, sn = 0, scw = 0, sch = 0;
    std::string ign;
    if (!rd_kv(std::string(G_FDIR) + "/" + cfg + ".fplacecfg", sh, sd, rk, n, cw, ch)) return fail("forest cfg " + cfg);
    if (!rd_kv(std::string(G_FSH) + "/" + cfg + "/sheets.cfg", ign, ign, ign, sn, scw, sch) || sn < 1 || scw < 1
        || sch < 1)
        return fail("forest sheets " + cfg);
    m_fn = sn;
    m_fw = scw;
    m_fh = sch;
    m_sd = sd.empty() ? 1 : std::max(1, std::atoi(sd.c_str()));
    std::vector<int> ord;
    for (size_t p = 0; p <= rk.size();) {
        const size_t q = rk.find(',', p);
        const std::string part = rk.substr(p, q == std::string::npos ? std::string::npos : q - p);
        if (!part.empty()) {
            const int sid = std::atoi(part.c_str());
            if (sid >= 0 && sid < 16 && std::find(ord.begin(), ord.end(), sid) == ord.end()) ord.push_back(sid);
        }
        if (q == std::string::npos) break;
        p = q + 1;
    }
    if (ord.empty()) return fail("forest rank " + cfg);
    static const char *TAG[F_N] = {"main", "add00", "add01", "add02", "add03", "add04", "add05", "add06", "add07", "add08",
        "add09", "add10", "add11", "add12", "add13", "add14", "add15", "cut00", "cut01", "cut02", "cut03", "cut04", "cut05",
        "cut06", "cut07", "cut08", "cut09", "cut10", "cut11", "cut12", "cut13", "cut14", "cut15", "dent0", "dent1", "dent2",
        "dent3", "bump0", "bump1", "bump2", "bump3"};
    m_nr = (int)ord.size();
    const size_t nc = (size_t)m_nr * F_N * m_fn * m_fn;
    m_fc.assign(nc, 0);
    m_fi.assign(nc, 0);
    m_fp.clear();
    m_st.assign(nc, Stamp());
    for (int s = 0; s < m_nr; s++) {
        const int den = ord[s] / 4, mix = ord[s] % 4;
        for (int t = 0; t < F_N; t++) {
            char nm[512];
            std::snprintf(nm, sizeof(nm), "%s/%s/d%d_%s_%s_place.png", G_FSH, cfg.c_str(), den, G_FMIX[mix], TAG[t]);
            int sw = 0, shh = 0;
            std::vector<uint8_t> px;
            if (!rd_png(nm, sw, shh, px)) return fail(std::string("forest ") + nm);
            if (sw != m_fw * m_fn || shh != m_fh * m_fn) return fail(std::string("forest size ") + nm);
            for (int rr = 0; rr < m_fn; rr++)
                for (int cc = 0; cc < m_fn; cc++) {
                    const size_t ci = (((size_t)s * F_N + t) * m_fn + rr) * m_fn + cc;
                    m_fi[ci] = (uint32_t)(m_fp.size() / 2);
                    int nt = 0;
                    for (int y = 0; y < m_fh; y++)
                        for (int x = 0; x < m_fw; x++) {
                            const uint8_t *p = &px[((size_t)(rr * m_fh + y) * sw + cc * m_fw + x) * 4];
                            if (p[0] != p[1] || p[1] != p[2] || p[0] > 1 || x > 255 || y > 127) continue;
                            m_fp.push_back((uint8_t)x);
                            m_fp.push_back((uint8_t)(y | (p[0] ? 0x80 : 0)));
                            nt++;
                        }
                    if (nt > 255) return fail("forest roots");
                    m_fc[ci] = (uint8_t)nt;
                }
            std::snprintf(nm, sizeof(nm), "%s/%s/d%d_%s_%s.png", G_FSH, cfg.c_str(), den, G_FMIX[mix], TAG[t]);
            if (!rd_png(nm, sw, shh, px)) return fail(std::string("forest ") + nm);
            if (sw != m_fw * m_fn || shh != m_fh * m_fn) return fail(std::string("forest size ") + nm);
            for (int rr = 0; rr < m_fn; rr++)
                for (int cc = 0; cc < m_fn; cc++) {
                    Stamp &st = m_st[(((size_t)s * F_N + t) * m_fn + rr) * m_fn + cc];
                    for (int y = 0; y < m_fh; y++)
                        for (int x = 0; x < m_fw; x++) {
                            const uint8_t *p = &px[((size_t)(rr * m_fh + y) * sw + cc * m_fw + x) * 4];
                            if (!p[3]) continue;
                            st.m_xy.push_back((int16_t)x);
                            st.m_xy.push_back((int16_t)y);
                            st.m_px.insert(st.m_px.end(), p, p + 4);
                        }
                }
        }
    }
    if (m_fh <= F_OY) return fail("forest stamp");
    hmask();
    fprep();
    return true;
}

static void rpack (std::vector<int16_t> &xy, std::vector<uint8_t> &out, const std::vector<uint8_t> &px, int sw, int x0,
    int y0, int cw, int ch, int ox, int oy) {
    xy.clear();
    out.clear();
    for (int y = 0; y < ch; y++)
        for (int x = 0; x < cw; x++) {
            const uint8_t *p = &px[((size_t)(y0 + y) * sw + x0 + x) * 4];
            if (p[0] == 255 && p[1] == 0 && p[2] == 255) continue;
            if (!p[3]) continue;
            xy.push_back((int16_t)(x - ox));
            xy.push_back((int16_t)(y - oy));
            out.insert(out.end(), p, p + 4);
        }
}

bool MapArt::rload () {
    static const char *DIR = "/home/w/Projects/img-content/river/river1";
    m_rok = 0;
    m_rs.clear();
    m_ms.clear();
    m_rq = Stamp();
    std::ifstream cf(std::string(DIR) + "/sheets.cfg");
    if (!cf) return fail("river sheets");
    std::string ln;
    m_rw = m_rh = m_rn = m_rrad = 0;
    while (std::getline(cf, ln)) {
        if (ln.compare(0, 8, "cell_w==") == 0) m_rw = std::atoi(ln.c_str() + 8);
        if (ln.compare(0, 8, "cell_h==") == 0) m_rh = std::atoi(ln.c_str() + 8);
        if (ln.compare(0, 9, "river_n==") == 0) m_rn = std::atoi(ln.c_str() + 9);
        if (ln.compare(0, 11, "river_rad==") == 0) m_rrad = std::atoi(ln.c_str() + 11);
    }
    if (m_rw < 1 || m_rh < 1 || m_rn < 1 || m_rrad < 1) return fail("river cfg");
    std::ifstream vf(std::string(DIR) + "/river.inv");
    if (!vf) return fail("river inv");
    int got = 0;
    while (std::getline(vf, ln)) {
        int row = 0, col = 0, line = 0, flip = 0;
        float sx = 0, sy = 0, ex = 0, ey = 0;
        if (std::sscanf(ln.c_str(), "cell==%d %d %d %d %f %f %f %f", &row, &col, &line, &flip, &sx, &sy, &ex, &ey) != 8)
            continue;
        if (flip >= 0 && flip < 4) {
            m_rax[flip] = (int)std::lround(sx);
            m_ray[flip] = (int)std::lround(sy);
            got |= 1 << flip;
        }
    }
    if (got != 15) return fail("river inv");
    int sw = 0, sh = 0;
    std::vector<uint8_t> px;
    if (!rd_png(std::string(DIR) + "/river.png", sw, sh, px) || sw != m_rw * 4 || sh != m_rh * m_rn)
        return fail("river sheet");
    m_rs.assign((size_t)m_rn * 4, Stamp());
    for (int line = 0; line < m_rn; line++)
        for (int flip = 0; flip < 4; flip++)
            rpack(m_rs[(size_t)line * 4 + flip].m_xy, m_rs[(size_t)line * 4 + flip].m_px, px, sw, flip * m_rw, line * m_rh,
                m_rw, m_rh, m_rax[flip], m_ray[flip]);
    m_rbw = (m_rw * m_rh + 7) / 8;
    m_rm.assign((size_t)m_rn * 4 * m_rbw, 0);
    for (int line = 0; line < m_rn; line++)
        for (int flip = 0; flip < 4; flip++) {
            uint8_t *bits = &m_rm[((size_t)line * 4 + flip) * m_rbw];
            for (int y = 0; y < m_rh; y++)
                for (int x = 0; x < m_rw; x++) {
                    const uint8_t *p = &px[((size_t)(line * m_rh + y) * sw + flip * m_rw + x) * 4];
                    if (p[0] != 255 || p[1] || p[2] != 255) continue;
                    bits[(y * m_rw + x) >> 3] |= (uint8_t)(1 << ((y * m_rw + x) & 7));
                }
        }
    if (!rd_png(std::string(DIR) + "/river_mouth.png", sw, sh, px) || sw != m_rw * 4 || sh != m_rh)
        return fail("river mouth");
    m_ms.assign(4, Stamp());
    m_mm.assign((size_t)4 * m_rbw, 0);
    for (int flip = 0; flip < 4; flip++) {
        rpack(m_ms[flip].m_xy, m_ms[flip].m_px, px, sw, flip * m_rw, 0, m_rw, m_rh, m_rax[flip], m_ray[flip]);
        uint8_t *bits = &m_mm[(size_t)flip * m_rbw];
        for (int y = 0; y < m_rh; y++)
            for (int x = 0; x < m_rw; x++) {
                const uint8_t *p = &px[((size_t)y * sw + flip * m_rw + x) * 4];
                if (p[0] != 255 || p[1] || p[2] != 255) continue;
                bits[(y * m_rw + x) >> 3] |= (uint8_t)(1 << ((y * m_rw + x) & 7));
            }
    }
    if (!rd_png(std::string(DIR) + "/river_recv.png", sw, sh, px)) return fail("river receiver");
    m_qw = sw;
    m_qh = sh;
    m_qm.assign((size_t)((m_qw * m_qh + 7) / 8), 0);
    for (int y = 0; y < m_qh; y++)
        for (int x = 0; x < m_qw; x++) {
            const uint8_t *p = &px[((size_t)y * m_qw + x) * 4];
            if (p[0] == 255 && p[1] == 0 && p[2] == 255) m_qm[(y * m_qw + x) >> 3] |= (uint8_t)(1 << ((y * m_qw + x) & 7));
        }
    rpack(m_rq.m_xy, m_rq.m_px, px, sw, 0, 0, sw, sh, sw / 2, sh / 2);
    m_rb.assign((size_t)m_w * m_h, 0);
    m_rok = 1;
    return true;
}

static void fmover (std::vector<uint8_t> &dst, const std::vector<uint8_t> &src) {
    for (size_t i = 0; i < dst.size(); i += 4) {
        const uint8_t a = src[i + 3];
        if (!a) continue;
        if (a >= 255 || !dst[i + 3]) {
            dst[i] = src[i];
            dst[i + 1] = src[i + 1];
            dst[i + 2] = src[i + 2];
            dst[i + 3] = a;
            continue;
        }
        const int ia = 255 - a;
        dst[i] = (uint8_t)((dst[i] * ia + src[i] * a + 127) / 255);
        dst[i + 1] = (uint8_t)((dst[i + 1] * ia + src[i + 1] * a + 127) / 255);
        dst[i + 2] = (uint8_t)((dst[i + 2] * ia + src[i + 2] * a + 127) / 255);
        dst[i + 3] = 255;
    }
}

static bool fmdir (const std::string &path) {
    struct stat st;
    return stat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

bool MapArt::fmload () {
    static const char *P2 = "/home/w/Projects/img-content/farm/farm-p2-r";
    static const char *P3 = "/home/w/Projects/img-content/farm/farm-p3-r";
    const char *dir[FM_K] = {P2, P2, fmdir(P3) ? P3 : P2};
    const char *hdg[FM_K] = {"hedge_hedges1-bush-sparse", "hedge_hedges1-bush-dense", "hedge_hedges1-bush-dense"};
    m_fok = 0;
    int fcw = 0, fch = 0;
    std::vector<uint8_t> fcell;
    for (int k = 0; k < FM_K; k++) {
        int cw = 0, ch = 0, sw = 0, sh = 0, hw = 0, hh = 0, fw = 0, fh = 0, rw = 0, rh = 0;
        if (!rd_cfg(std::string(dir[k]) + "/sheets.cfg", cw, ch)) return fail(std::string("farm cfg ") + dir[k]);
        std::vector<uint8_t> farm, hdgpx, fl, fr;
        if (!rd_png(std::string(dir[k]) + "/farm.png", sw, sh, farm)) return fail(std::string("farm ") + dir[k]);
        if (!rd_png(std::string(dir[k]) + "/" + hdg[k] + ".png", hw, hh, hdgpx) || hw != sw || hh != sh)
            return fail(std::string("farm hedge ") + dir[k]);
        if (!rd_png(std::string(dir[k]) + "/" + hdg[k] + "_fl.png", fw, fh, fl) || fw != cw || fh != ch)
            return fail(std::string("farm hedge fl ") + dir[k]);
        if (!rd_png(std::string(dir[k]) + "/" + hdg[k] + "_fr.png", rw, rh, fr) || rw != cw || rh != ch)
            return fail(std::string("farm hedge fr ") + dir[k]);
        if (sw < cw * 4 || sh < ch * 2) return fail(std::string("farm size ") + dir[k]);
        if (!k) {
            fcw = cw;
            fch = ch;
            fcell.assign((size_t)FM_K * FM_N * cw * ch * 4, 0);
        } else if (cw != fcw || ch != fch) return fail(std::string("farm size ") + dir[k]);
        for (int v = 0; v < FM_N; v++) {
            const int x0 = (v % 4) * cw, y0 = (v / 4) * ch;
            std::vector<uint8_t> cell((size_t)cw * ch * 4, 0), over((size_t)cw * ch * 4, 0);
            for (int y = 0; y < ch; y++) {
                memcpy(&cell[(size_t)y * cw * 4], &farm[((size_t)(y0 + y) * sw + x0) * 4], (size_t)cw * 4);
                memcpy(&over[(size_t)y * cw * 4], &hdgpx[((size_t)(y0 + y) * sw + x0) * 4], (size_t)cw * 4);
            }
            fmover(cell, over);
            fmover(cell, fl);
            fmover(cell, fr);
            memcpy(&fcell[(((size_t)k * FM_N + v) * fch * fcw) * 4], cell.data(), cell.size());
            Stamp &st = m_ft[k][v];
            st.m_xy.clear();
            st.m_px.clear();
            for (int y = 0; y < ch; y++)
                for (int x = 0; x < cw; x++) {
                    const uint8_t *p = &cell[((size_t)y * cw + x) * 4];
                    if (!p[3]) continue;
                    st.m_xy.push_back((int16_t)(x - cw / 2));
                    st.m_xy.push_back((int16_t)(y - 40));
                    st.m_px.insert(st.m_px.end(), p, p + 4);
                }
        }
    }
    if (m_bm != B_JW && !m_tw.ld_fc(fcell.data(), FM_K, FM_N, fcw, fch, fcw / 2, 40)) return fail(m_tw.err());
    m_fok = 1;
    return true;
}

bool MapArt::bdload () {
    static const char *DIR = "/home/w/Projects/img-content/border/border1-std";
    int cw = 0, ch = 0, sw = 0, sh = 0;
    if (!rd_cfg(std::string(DIR) + "/sheets.cfg", cw, ch)) return fail("border cfg");
    std::vector<uint8_t> px;
    if (!rd_png(std::string(DIR) + "/border_gray.png", sw, sh, px) || sw < cw * 4 || sh < ch) return fail("border sheet");
    m_bok = 0;
    for (int k = 0; k < 4; k++) {
        Stamp &st = m_bs[k];
        st.m_xy.clear();
        st.m_px.clear();
        const int x0 = k * cw;
        for (int y = 0; y < ch; y++)
            for (int x = 0; x < cw; x++) {
                const uint8_t *p = &px[((size_t)y * sw + x0 + x) * 4];
                if (!p[3]) continue;
                st.m_xy.push_back((int16_t)(x - 60));
                st.m_xy.push_back((int16_t)(y - 35));
                st.m_px.insert(st.m_px.end(), p, p + 4);
            }
    }
    m_bok = 1;
    return true;
}

bool MapArt::ctload () {
    static const char *PATH = "/home/w/Projects/img-content/cities/city-stone-age.png";
    int sw = 0, sh = 0;
    std::vector<uint8_t> px;
    m_cok = 0;
    m_cs.m_xy.clear();
    m_cs.m_px.clear();
    if (!rd_png(PATH, sw, sh, px) || sw < 2 || sh < 2) return fail("city sprite");
    const int ox = sw / 2, oy = sh / 2;
    for (int y = 0; y < sh; y++)
        for (int x = 0; x < sw; x++) {
            const uint8_t *p = &px[((size_t)y * sw + x) * 4];
            if (!p[3]) continue;
            m_cs.m_xy.push_back((int16_t)(x - ox));
            m_cs.m_xy.push_back((int16_t)(y - oy));
            m_cs.m_px.insert(m_cs.m_px.end(), p, p + 4);
        }
    m_cok = 1;
    return true;
}

void MapArt::city (const uint16_t *x, const uint16_t *y, int n) {
    if (m_ct.size() != (size_t)m_w * m_h) m_ct.assign((size_t)m_w * m_h, 0);
    for (int i = 0; i < n; i++) {
        if (!x || !y) break;
        const int c = (int)x[i], r = (int)y[i];
        if (c < 0 || r < 0 || c >= m_w || r >= m_h) continue;
        m_ct[(size_t)r * m_w + c] = 1;
    }
    m_pn.clear();
}

int MapArt::ctput (uint8_t *fr, int fw, int fh, int x, int y) const {
    if (!m_cok || m_ct.empty()) return 0;
    const int mg = 160;
    const int u0 = fdiv(x - mg, U_DX), u1 = fdiv(x + fw + mg, U_DX);
    int r = 0, c = 0, n = 0;
    for (int v = fdiv(y - mg, U_DY); v <= fdiv(y + fh + mg, U_DY); v++)
        for (int u = u0; u <= u1; u++) {
            if (!at(u, v, r, c)) continue;
            const size_t i = (size_t)r * m_w + c;
            if (!m_ct[i]) continue;
            int cy = v * U_DY - y;
            if (m_kd[i] == 1 && m_ph[i] != P_NONE) {
                const ArtSheet &s = m_art.sheet(m_sh[m_ph[i] >> 13], 1);
                cy -= s.hd();
            }
            n += rblit(fr, fw, fh, m_cs, u * U_DX - x, cy);
        }
    return n;
}

static const uint8_t *own_col (uint8_t o) {
    static const uint8_t PL[7][3] = {
        {200, 48, 48}, {48, 88, 200}, {48, 160, 72}, {220, 190, 48},
        {160, 64, 180}, {220, 120, 40}, {40, 180, 190}};
    return PL[o % 7];
}

void MapArt::cfgw () {
    m_owt = 40;
    std::ifstream cf(G_CFG);
    std::string ln;
    while (std::getline(cf, ln))
        if (ln.compare(0, 19, "owner_shade_weight=") == 0) m_owt = std::atoi(ln.c_str() + 19);
    if (m_owt < 0) m_owt = 0;
    if (m_owt > 100) m_owt = 100;
}

void MapArt::tmsk () {
    m_tm.assign((size_t)T_W * T_H, 0);
    for (int ty = 0; ty < T_H; ty++)
        for (int tx = 0; tx < T_W; tx++) {
            const int dx = tx - U_DX, dy = ty - U_DY;
            if (std::abs(dx) * U_DY + std::abs(dy) * U_DX <= U_DX * U_DY) m_tm[(size_t)ty * T_W + tx] = 1;
        }
}

int MapArt::oput (uint8_t *fr, int fw, int fh, int x, int y) const {
    if (!m_os || m_ow.empty() || m_tm.empty() || m_owt <= 0) return 0;
    const int u0 = fdiv(x - T_W, U_DX), u1 = fdiv(x + fw + T_W, U_DX);
    int r = 0, c = 0, n = 0;
    const int wt = m_owt, iw = 100 - wt;
    for (int v = fdiv(y - T_H, U_DY); v <= fdiv(y + fh + T_H, U_DY); v++)
        for (int u = u0; u <= u1; u++) {
            if (!at(u, v, r, c)) continue;
            const uint8_t o = m_ow[(size_t)r * m_w + c];
            if (o == 255) continue;
            const uint8_t *col = own_col(o);
            const int x0 = u * U_DX - U_DX - x, y0 = v * U_DY - U_DY - y;
            for (int ty = 0; ty < T_H; ty++) {
                const int fy = y0 + ty;
                if (fy < 0 || fy >= fh) continue;
                for (int tx = 0; tx < T_W; tx++) {
                    if (!m_tm[(size_t)ty * T_W + tx]) continue;
                    const int fx = x0 + tx;
                    if (fx < 0 || fx >= fw) continue;
                    uint8_t *d = fr + ((size_t)fy * fw + fx) * 4;
                    d[0] = (uint8_t)((d[0] * iw + col[0] * wt + 50) / 100);
                    d[1] = (uint8_t)((d[1] * iw + col[1] * wt + 50) / 100);
                    d[2] = (uint8_t)((d[2] * iw + col[2] * wt + 50) / 100);
                    n++;
                }
            }
        }
    return n;
}

int MapArt::bdput (uint8_t *fr, int fw, int fh, int x, int y) const {
    if (!m_bok || m_ow.empty()) return 0;
    static const int BR[4] = {-1, 0, 1, 0}, BC[4] = {0, 1, 0, -1};
    const int u0 = fdiv(x - 70, U_DX), u1 = fdiv(x + fw + 70, U_DX);
    int r = 0, c = 0, n = 0;
    for (int v = fdiv(y - 50, U_DY); v <= fdiv(y + fh + 50, U_DY); v++)
        for (int u = u0; u <= u1; u++) {
            if (!at(u, v, r, c)) continue;
            const size_t i = (size_t)r * m_w + c;
            const uint8_t o = m_ow[i];
            if (o == 255) continue;
            const uint8_t *col = own_col(o);
            const int cx = u * U_DX - x, cy = v * U_DY - y;
            for (int k = 0; k < 4; k++) {
                const int rr = r + BR[k], cc = c + BC[k];
                uint8_t no = 255;
                if (rr >= 0 && cc >= 0 && rr < m_h && cc < m_w) no = m_ow[(size_t)rr * m_w + cc];
                if (no == o) continue;
                const Stamp &st = m_bs[k];
                const int np = (int)(st.m_px.size() / 4);
                for (int q = 0; q < np; q++) {
                    const int px = cx + st.m_xy[q * 2], py = cy + st.m_xy[q * 2 + 1];
                    if (px < 0 || py < 0 || px >= fw || py >= fh) continue;
                    const uint8_t *p = &st.m_px[q * 4];
                    uint8_t *d = fr + ((size_t)py * fw + px) * 4;
                    const int a = p[3], ia = 255 - a, g = p[0];
                    d[0] = (uint8_t)((d[0] * ia + col[0] * g * a / 255 + 127) / 255);
                    d[1] = (uint8_t)((d[1] * ia + col[1] * g * a / 255 + 127) / 255);
                    d[2] = (uint8_t)((d[2] * ia + col[2] * g * a / 255 + 127) / 255);
                    n++;
                }
            }
        }
    return n;
}

int MapArt::bdon (int r, int c) const {
    if (!m_bok || m_ow.empty() || r < 0 || c < 0 || r >= m_h || c >= m_w) return 0;
    const uint8_t o = m_ow[(size_t)r * m_w + c];
    if (o == 255) return 0;
    static const int BR[4] = {-1, 0, 1, 0}, BC[4] = {0, 1, 0, -1};
    for (int k = 0; k < 4; k++) {
        const int rr = r + BR[k], cc = c + BC[k];
        uint8_t no = 255;
        if (rr >= 0 && cc >= 0 && rr < m_h && cc < m_w) no = m_ow[(size_t)rr * m_w + cc];
        if (no != o) return 1;
    }
    return 0;
}

void MapArt::bdmsk (int r, int c, uint8_t *msk) const {
    std::fill(msk, msk + B_MW * B_MH, (uint8_t)0);
    if (!bdon(r, c)) return;
    static const int BR[4] = {-1, 0, 1, 0}, BC[4] = {0, 1, 0, -1};
    const uint8_t o = m_ow[(size_t)r * m_w + c];
    for (int k = 0; k < 4; k++) {
        const int rr = r + BR[k], cc = c + BC[k];
        uint8_t no = 255;
        if (rr >= 0 && cc >= 0 && rr < m_h && cc < m_w) no = m_ow[(size_t)rr * m_w + cc];
        if (no == o) continue;
        const Stamp &st = m_bs[k];
        const int np = (int)(st.m_px.size() / 4);
        for (int q = 0; q < np; q++) {
            const int mx = st.m_xy[q * 2] + 60, my = st.m_xy[q * 2 + 1] + 35;
            if (mx < 0 || my < 0 || mx >= B_MW || my >= B_MH || !st.m_px[q * 4 + 3]) continue;
            msk[my * B_MW + mx] = 1;
        }
    }
}

int MapArt::bdhit (const uint8_t *msk, int dx, int dy) const {
    const int mx = dx + 60, my = dy + 35;
    if (!msk || mx < 0 || my < 0 || mx >= B_MW || my >= B_MH) return 0;
    return msk[my * B_MW + mx];
}

int MapArt::fmput (uint8_t *fr, int fw, int fh, int x, int y) const {
    if (!m_fok || m_fm.empty()) return 0;
    const int u0 = fdiv(x - 70, U_DX), u1 = fdiv(x + fw + 70, U_DX);
    int r = 0, c = 0, n = 0;
    for (int v = fdiv(y - 50, U_DY); v <= fdiv(y + fh + 50, U_DY); v++)
        for (int u = u0; u <= u1; u++) {
            if (!at(u, v, r, c)) continue;
            const size_t i = (size_t)r * m_w + c;
            const int k = m_fm[i];
            if (k < 1 || k > FM_K) continue;
            if (m_bl && m_bm != B_JW) {
                int wet = 0;
                static const int DR[8] = {-1, -1, -1, 0, 0, 1, 1, 1}, DC[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
                for (int q = 0; q < 8 && !wet; q++) {
                    const int rr = r + DR[q], cc = c + DC[q];
                    if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w || ter_any_water(m_ti[(size_t)rr * m_w + cc])) wet = 1;
                }
                if (wet) continue;
            }
            const int vr = (r * 17 + c * 3) % FM_N;
            n += rblit(fr, fw, fh, m_ft[k - 1][vr], u * U_DX - x, v * U_DY - y);
        }
    return n;
}

int MapArt::rblit (uint8_t *fr, int fw, int fh, const Stamp &st, int cx, int cy) const {
    const int np = (int)(st.m_px.size() / 4);
    int n = 0;
    for (int i = 0; i < np; i++) {
        const int px = cx + st.m_xy[i * 2], py = cy + st.m_xy[i * 2 + 1];
        if (px < 0 || py < 0 || px >= fw || py >= fh) continue;
        const uint8_t *p = &st.m_px[i * 4];
        uint8_t *o = fr + ((size_t)py * fw + px) * 4;
        const int a = p[3], ia = 255 - a;
        for (int k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * ia + p[k] * a + 127) / 255);
        n++;
    }
    return n;
}

int MapArt::rput (uint8_t *fr, int fw, int fh, int r, int c, int cx, int cy) const {
    if (!m_rok || m_rv.empty() || r < 0 || c < 0 || r >= m_h || c >= m_w) return 0;
    const size_t i = (size_t)r * m_w + c;
    if (!m_rv[i]) return 0;
    static const int UR[2] = {-1, 0}, UC[2] = {0, -1}, UF[2] = {0, 1};
    const int wet = m_ti[i] >= TER_OCEAN;
    int n = 0, link = 0;
    for (int k = 0; k < 2; k++) {
        const int rr = r + UR[k], cc = c + UC[k];
        if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w) continue;
        const size_t j = (size_t)rr * m_w + cc;
        if (m_rv[j] && !(wet && m_ti[j] >= TER_OCEAN)) link = 1;
    }
    if (!link) return 0;
    if (!m_rb[i]) {
        if (!wet) n += rblit(fr, fw, fh, m_rq, cx, cy);
        m_rb[i] = 1;
        m_rhv.push_back((int)i);
    }
    for (int k = 0; k < 2; k++) {
        const int rr = r + UR[k], cc = c + UC[k];
        if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w) continue;
        const size_t j = (size_t)rr * m_w + cc;
        if (!m_rv[j] || (wet && m_ti[j] >= TER_OCEAN)) continue;
        const int nx = cx + (cc - c) * U_DX - (rr - r) * U_DX, ny = cy + (cc - c) * U_DY + (rr - r) * U_DY;
        if (!m_rb[j]) {
            if (m_ti[j] < TER_OCEAN) n += rblit(fr, fw, fh, m_rq, nx, ny);
            m_rb[j] = 1;
            m_rhv.push_back((int)j);
        }
        if (wet != (m_ti[j] >= TER_OCEAN)) {
            if (!wet) n += rblit(fr, fw, fh, m_ms[UF[k]], cx, cy);
            else n += rblit(fr, fw, fh, m_ms[UF[k] ? 2 : 3], nx, ny);
        } else {
            const int pick = (r * 17 + c * 3 + cc) % m_rn;
            n += rblit(fr, fw, fh, m_rs[(size_t)pick * 4 + UF[k]], cx, cy);
        }
    }
    return n;
}

int MapArt::fo (int r, int c) const {
    if (r < 0 || c < 0 || r >= m_h || c >= m_w) return 0;
    const size_t i = (size_t)r * m_w + c;
    if (m_ti[i] == TER_DESERT) return 0;
    return m_fo[i] ? 1 : 0;
}

int MapArt::fslot (int r, int c) const {
    if (r < 0 || c < 0 || r >= m_h || c >= m_w || m_nr < 1) return -1;
    const size_t i = (size_t)r * m_w + c;
    if (m_kd[i]) return -1;
    int k = -1;
    if (m_ti[i] == TER_BLACKSOIL) k = 0;
    else if (m_ti[i] == TER_GRASSLANDS) k = 2;
    else if (m_ti[i] == TER_PLAINS) k = 4;
    if (k < 0) return -1;
    if (m_rv[i] && k > 0) k--;
    if (k >= m_nr) k = m_nr - 1;
    return k;
}

int MapArt::fcut (int r, int c) const {
    if (!fo(r, c)) return 0;
    int b = 0;
    if (!fo(r + G_DR[3], c + G_DC[3]) && !fo(r + G_DR[0], c + G_DC[0]) && !fo(r + G_FQR[0], c + G_FQC[0])) b |= 1;
    if (!fo(r + G_DR[0], c + G_DC[0]) && !fo(r + G_DR[1], c + G_DC[1]) && !fo(r + G_FQR[1], c + G_FQC[1])) b |= 2;
    if (!fo(r + G_DR[1], c + G_DC[1]) && !fo(r + G_DR[2], c + G_DC[2]) && !fo(r + G_FQR[2], c + G_FQC[2])) b |= 4;
    if (!fo(r + G_DR[2], c + G_DC[2]) && !fo(r + G_DR[3], c + G_DC[3]) && !fo(r + G_FQR[3], c + G_FQC[3])) b |= 8;
    return b;
}

int MapArt::fadd (int r, int c) const {
    if (fo(r, c)) return 0;
    int b = 0;
    if (fo(r + G_DR[3], c + G_DC[3]) && fo(r + G_DR[0], c + G_DC[0])) b |= 1;
    if (fo(r + G_DR[0], c + G_DC[0]) && fo(r + G_DR[1], c + G_DC[1])) b |= 2;
    if (fo(r + G_DR[1], c + G_DC[1]) && fo(r + G_DR[2], c + G_DC[2])) b |= 4;
    if (fo(r + G_DR[2], c + G_DC[2]) && fo(r + G_DR[3], c + G_DC[3])) b |= 8;
    return b;
}

bool MapArt::fline (int r, int c, int side) const {
    if (!fo(r, c)) return false;
    const int d1 = (side + 1) & 3, d3 = (side + 3) & 3;
    if (!fo(r + G_DR[d1], c + G_DC[d1]) || !fo(r + G_DR[d3], c + G_DC[d3])) return false;
    if (fo(r + G_DR[side], c + G_DC[side])) return false;
    if (fo(r + G_FQR[side], c + G_FQC[side]) || fo(r + G_FQR[d1], c + G_FQC[d1])) return false;
    return true;
}

static void hill_pt (int px, int py, double &tx, double &ty) {
    tx = px - MapArt::A_CW / 2 + 50.5;
    ty = py - MapArt::A_FT / 2 + 25.5;
}

static int hill_diam (double tx, double ty) {
    return std::fabs(tx - 50.0) / 50.0 + std::fabs(ty - 25.0) / 25.0 <= 1.0;
}

static int hill_corn (double tx, double ty) {
    if (!hill_diam(tx, ty)) return 0;
    const double nx = (tx - 50.0) / 50.0, ny = (ty - 25.0) / 25.0;
    if (nx * nx + ny * ny <= 0.5) return 0;
    if (std::fabs(ny) >= std::fabs(nx)) return ny < 0.0 ? 1 : 4;
    return nx > 0.0 ? 2 : 8;
}

static void hill_rot (double nx, double ny, int bit, double &rx, double &ry) {
    if (bit == 1) rx = nx, ry = ny;
    else if (bit == 2) rx = ny, ry = -nx;
    else if (bit == 4) rx = -nx, ry = -ny;
    else rx = -ny, ry = nx;
}

static int hill_wide (double tx, double ty, int bit) {
    if (!hill_diam(tx, ty)) return 0;
    double rx = 0.0, ry = 0.0, yb;
    hill_rot((tx - 50.0) / 50.0, (ty - 25.0) / 25.0, bit, rx, ry);
    const double vc = 40.0 - 0.5, aa = 1.0 / std::sqrt(1.0 - (vc / 40.0) * (vc / 40.0));
    if (std::fabs(rx) > aa) return 0;
    yb = vc - 40.0 * std::sqrt(1.0 - (rx / aa) * (rx / aa));
    return ry <= yb;
}

static int hill_dent (double tx, double ty, int side) {
    static const double CX[4] = {0.0, 50.0, 0.0, -50.0};
    static const double CY[4] = {-25.0, 0.0, 25.0, 0.0};
    if (!hill_diam(tx, ty)) return 0;
    const int nx = (side + 1) & 3;
    const double ax = CX[side], ay = CY[side], bx = CX[nx], by = CY[nx];
    const double mx = (ax + bx) * 0.5, my = (ay + by) * 0.5;
    const double px = mx * 0.65, py = my * 0.65;
    const double d = 2.0 * (ax * (by - py) + bx * (py - ay) + px * (ay - by));
    const double ux = ((ax * ax + ay * ay) * (by - py) + (bx * bx + by * by) * (py - ay) + (px * px + py * py) * (ay - by)) / d;
    const double uy = ((ax * ax + ay * ay) * (px - bx) + (bx * bx + by * by) * (ax - px) + (px * px + py * py) * (bx - ax)) / d;
    const double r2 = (ax - ux) * (ax - ux) + (ay - uy) * (ay - uy);
    const double md = (mx - ux) * (mx - ux) + (my - uy) * (my - uy);
    const double pd = (tx - 50.0 - ux) * (tx - 50.0 - ux) + (ty - 25.0 - uy) * (ty - 25.0 - uy);
    return md >= r2 ? pd >= r2 : pd <= r2;
}

void MapArt::hmask () {
    const int n = A_CW * A_FT;
    m_hc.assign(n, 0);
    for (int s = 0; s < 4; s++) {
        m_hw[s].assign(n, 0);
        m_hd[s].assign(n, 0);
    }
    for (int py = 0; py < A_FT; py++)
        for (int px = 0; px < A_CW; px++) {
            double tx = 0.0, ty = 0.0;
            hill_pt(px, py, tx, ty);
            const int i = py * A_CW + px;
            m_hc[i] = (uint8_t)hill_corn(tx, ty);
            for (int s = 0; s < 4; s++) {
                const int bit = 1 << s;
                m_hw[s][i] = (uint8_t)hill_wide(tx, ty, bit);
                m_hd[s][i] = (uint8_t)hill_dent(tx, ty, s);
            }
        }
}

int MapArt::hkeep (int px, int py, int forest, int add, int bump, int cut, int dent) const {
    if (px < 0 || py < 0 || px >= A_CW || py >= A_FT || m_hc.empty()) return 1;
    const int i = py * A_CW + px;
    if (forest) {
        if (dent >= 0) return !m_hd[dent][i];
        if (!cut) return 1;
        if (cut == 1 || cut == 2 || cut == 4 || cut == 8) {
            const int s = cut == 1 ? 0 : (cut == 2 ? 1 : (cut == 4 ? 2 : 3));
            return !m_hw[s][i];
        }
        return !(m_hc[i] & cut);
    }
    if (add) {
        if (add == 1 || add == 2 || add == 4 || add == 8) {
            const int s = add == 1 ? 0 : (add == 2 ? 1 : (add == 4 ? 2 : 3));
            if (m_hw[s][i]) return 1;
        }
        else if (m_hc[i] & add) return 1;
    }
    for (int s = 0; s < 4; s++)
        if ((bump & (1 << s)) && m_hd[s][i]) return 1;
    return 0;
}

void MapArt::fprep () {
    const size_t n = (size_t)m_w * m_h;
    m_fk.assign(n, 0);
    m_fs.assign(n, 0);
    m_fa.assign(n, 0);
    m_fb.assign(n, 0);
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            const int slot = fslot(r, c);
            if (slot < 0) continue;
            m_fs[i] = (uint8_t)slot;
            if (!m_kd[i] && fo(r, c)) {
                int ok[4], no = 0;
                for (int d = 0; d < 4; d++)
                    if (fline(r, c, d)) ok[no++] = d;
                int dent = -1, bump = -1;
                if (no) {
                    const int hsh = 10007 + 1009 * r + 9176 * c + 131 * m_sd;
                    if (no == 2) dent = ok[hsh & 1], bump = ok[1 - (hsh & 1)];
                    else if (hsh & 1) dent = ok[0];
                    else bump = ok[0];
                }
                m_fk[i] = 1;
                m_fa[i] = dent >= 0 ? (uint8_t)(0x80 | dent) : (uint8_t)fcut(r, c);
                if (bump >= 0) {
                    const int nr = r + G_DR[bump], nc = c + G_DC[bump];
                    if (nr >= 0 && nc >= 0 && nr < m_h && nc < m_w && !fo(nr, nc))
                        m_fb[(size_t)nr * m_w + nc] |= (uint8_t)(1 << ((bump + 2) & 3));
                }
            }
        }
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            if (m_kd[i] != 1 || !fo(r, c)) continue;
            int ok[4], no = 0;
            for (int d = 0; d < 4; d++)
                if (fline(r, c, d)) ok[no++] = d;
            int dent = -1, bump = -1;
            if (no) {
                const int hsh = 10007 + 1009 * r + 9176 * c + 131 * m_sd;
                if (no == 2) dent = ok[hsh & 1], bump = ok[1 - (hsh & 1)];
                else if (hsh & 1) dent = ok[0];
                else bump = ok[0];
            }
            m_fk[i] = 1;
            m_fa[i] = dent >= 0 ? (uint8_t)(0x80 | dent) : (uint8_t)fcut(r, c);
            if (bump >= 0) {
                const int nr = r + G_DR[bump], nc = c + G_DC[bump];
                if (nr >= 0 && nc >= 0 && nr < m_h && nc < m_w && !fo(nr, nc))
                    m_fb[(size_t)nr * m_w + nc] |= (uint8_t)(1 << ((bump + 2) & 3));
            }
        }
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            if (fo(r, c) || fslot(r, c) < 0) continue;
            const int add = fadd(r, c);
            if (!add && !m_fb[i]) continue;
            m_fk[i] = 2;
            m_fa[i] = (uint8_t)add;
            m_fs[i] = (uint8_t)fslot(r, c);
        }
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            const size_t i = (size_t)r * m_w + c;
            if (m_kd[i] != 1 || fo(r, c) || m_ti[i] == TER_DESERT) continue;
            const int add = fadd(r, c);
            if (!add && !m_fb[i]) continue;
            m_fk[i] = 2;
            m_fa[i] = (uint8_t)add;
        }
}

int MapArt::rkeep (int r, int c, int wx, int wy) const {
    if (!m_rok || m_rv.empty() || m_rm.empty()) return 1;
    const size_t i = (size_t)r * m_w + c;
    if (!m_rv[i]) return 1;
    static const int DR[4] = {-1, 0, 1, 0}, DC[4] = {0, -1, 0, 1};
    int link = 0;
    for (int k = 0; k < 4; k++) {
        const int rr = r + DR[k], cc = c + DC[k];
        if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w || !m_rv[(size_t)rr * m_w + cc]) continue;
        if (m_ti[i] >= TER_OCEAN && m_ti[(size_t)rr * m_w + cc] >= TER_OCEAN) continue;
        link = 1;
        const int sr = k < 2 ? r : rr, sc = k < 2 ? c : cc, flip = k & 1;
        const int er = k < 2 ? rr : r, ec = k < 2 ? cc : c;
        const int swet = m_ti[(size_t)sr * m_w + sc] >= TER_OCEAN, ewet = m_ti[(size_t)er * m_w + ec] >= TER_OCEAN;
        if (swet != ewet) {
            const int mf = swet ? (flip ? 2 : 3) : flip, orr = swet ? er : sr, oc = swet ? ec : sc;
            const int lx = wx - ((oc - orr) * U_DX) + m_rax[mf], ly = wy - ((oc + orr) * U_DY) + m_ray[mf];
            if (lx < 0 || ly < 0 || lx >= m_rw || ly >= m_rh) continue;
            const int bi = ly * m_rw + lx;
            if (m_mm.empty() || !((m_mm[(size_t)mf * m_rbw + (bi >> 3)] >> (bi & 7)) & 1)) return 0;
            continue;
        }
        const int pick = (sr * 17 + sc * 3 + (k < 2 ? cc : c)) % m_rn;
        const int lx = wx - ((sc - sr) * U_DX) + m_rax[flip], ly = wy - ((sc + sr) * U_DY) + m_ray[flip];
        if (lx < 0 || ly < 0 || lx >= m_rw || ly >= m_rh) continue;
        const int bi = ly * m_rw + lx;
        if (!((m_rm[((size_t)pick * 4 + flip) * m_rbw + (bi >> 3)] >> (bi & 7)) & 1)) return 0;
    }
    if (!link || m_ti[i] >= TER_OCEAN) return 1;
    const int lx = wx - (c - r) * U_DX + m_qw / 2, ly = wy - (c + r) * U_DY + m_qh / 2;
    if (lx < 0 || ly < 0 || lx >= m_qw || ly >= m_qh) return 1;
    const int bi = ly * m_qw + lx;
    return (m_qm[bi >> 3] >> (bi & 7)) & 1;
}

int MapArt::fblit (uint8_t *fr, int fw, int fh, int slot, int tag, int r, int c, int cx, int cy) const {
    if (slot < 0 || slot >= m_nr || tag < 0 || tag >= F_N || m_fn < 1 || m_st.empty()) return 0;
    const Stamp &st = m_st[(((size_t)slot * F_N + tag) * m_fn + (r % m_fn)) * m_fn + (c % m_fn)];
    const int x0 = cx - m_fw / 2, y0 = cy - F_OY, np = (int)(st.m_px.size() / 4);
    int n = 0;
    for (int i = 0; i < np; i++) {
        const int px = x0 + st.m_xy[i * 2], py = y0 + st.m_xy[i * 2 + 1];
        if (px < 0 || py < 0 || px >= fw || py >= fh) continue;
        const uint8_t *p = &st.m_px[i * 4];
        uint8_t *o = fr + ((size_t)py * fw + px) * 4;
        const int a = p[3], ia = 255 - a;
        for (int k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * ia + p[k] * a + 127) / 255);
        n++;
    }
    return n;
}

int MapArt::fput (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, int cx, int cy, std::vector<uint8_t> &mk) const {
    if (m_fk.empty() || m_fc.empty() || m_fn < 1) return 0;
    const size_t i = (size_t)r * m_w + c;
    if (!m_fk[i]) return 0;
    const int slot = m_fs[i];
    if (slot < 0 || slot >= m_nr) return 0;
    const int bord = bdon(r, c);
    if ((m_rv.empty() || !m_rv[i]) && !bord) {
        int n = 0;
        if (m_fk[i] == 1) {
            const int tag = (m_fa[i] & 0x80) ? 33 + (m_fa[i] & 3) : ((m_fa[i] & 15) ? 17 + (m_fa[i] & 15) : 0);
            return fblit(fr, fw, fh, slot, tag, r, c, cx, cy);
        }
        for (int side = 0; side < 4; side++)
            if (m_fb[i] & (1 << side)) n += fblit(fr, fw, fh, slot, 37 + side, r, c, cx, cy);
        if (m_fa[i]) n += fblit(fr, fw, fh, slot, 1 + m_fa[i], r, c, cx, cy);
        return n;
    }
    int tags[6], nt = 0;
    if (m_fk[i] == 1) tags[nt++] = (m_fa[i] & 0x80) ? 33 + (m_fa[i] & 3) : ((m_fa[i] & 15) ? 17 + (m_fa[i] & 15) : 0);
    else {
        for (int side = 0; side < 4; side++)
            if (m_fb[i] & (1 << side)) tags[nt++] = 37 + side;
        if (m_fa[i]) tags[nt++] = 1 + m_fa[i];
    }
    struct Tr {
        int gx, gy, k, v;
    };
    Tr ts[192];
    int ns = 0;
    const int x0 = cx - m_fw / 2, y0 = cy - F_OY, cell = (r % m_fn) * m_fn + (c % m_fn);
    const int wr = (c - r) * U_DX, wc = (c + r) * U_DY;
    uint8_t msk[B_MW * B_MH];
    if (bord) bdmsk(r, c, msk);
    for (int t = 0; t < nt; t++) {
        const size_t ci = ((size_t)slot * F_N + tags[t]) * m_fn * m_fn + cell;
        const int nrt = m_fc[ci];
        uint32_t off = m_fi[ci];
        for (int q = 0; q < nrt && ns < 192; q++, off++) {
            const int sx = m_fp[off * 2], sy = m_fp[off * 2 + 1] & 127, kind = m_fp[off * 2 + 1] >> 7;
            if (!m_rv.empty() && m_rv[i] && !rkeep(r, c, wr - m_fw / 2 + sx, wc - F_OY + sy)) continue;
            if (bord && bdhit(msk, sx - m_fw / 2, sy - F_OY)) continue;
            const int hsh = r * 17 + c * 3 + sx * 5 + sy;
            ts[ns++] = Tr{x0 + sx, y0 + sy, kind, (hsh < 0 ? -hsh : hsh) % F_V};
        }
    }
    for (int t = 1; t < ns; t++) {
        const Tr v = ts[t];
        int u = t;
        while (u > 0 && (ts[u - 1].gy > v.gy || (ts[u - 1].gy == v.gy && ts[u - 1].gx < v.gx))) {
            ts[u] = ts[u - 1];
            u--;
        }
        ts[u] = v;
    }
    int n = 0;
    uint8_t *mkp = mk.data();
    for (int t = 0; t < ns; t++) {
        const Tr &tr = ts[t];
        const int16_t *vp = m_vx[tr.k][tr.v].data();
        const uint8_t *ap = m_va[tr.k][tr.v].data();
        const int nv = (int)m_va[tr.k][tr.v].size();
        for (int qn = 0; qn < nv; qn++) {
            const int px = tr.gx + vp[qn * 2], py = tr.gy + vp[qn * 2 + 1];
            if (px < 0 || py < 0 || px >= fw || py >= fh) continue;
            const size_t di = (size_t)py * fw + px;
            if (mkp[di]) continue;
            mkp[di] = 1;
            uint8_t *o = fr + di * 4;
            const int a = ap[qn], ia = 255 - a;
            o[0] = (uint8_t)((o[0] * ia + 127) / 255);
            o[1] = (uint8_t)((o[1] * ia + 127) / 255);
            o[2] = (uint8_t)((o[2] * ia + 127) / 255);
            n++;
        }
    }
    for (int t = 0; t < ns; t++) {
        const Tr &tr = ts[t];
        const uint8_t *sc = m_uc[tr.k][tr.v].data();
        const int16_t *sp = m_ux[tr.k][tr.v].data();
        const int nv = (int)(m_uc[tr.k][tr.v].size() / 4);
        for (int qn = 0; qn < nv; qn++) {
            const int px = tr.gx + sp[qn * 2], py = tr.gy + sp[qn * 2 + 1];
            const uint8_t *p = sc + qn * 4;
            if (!p[3] || px < 0 || py < 0 || px >= fw || py >= fh) continue;
            uint8_t *o = fr + ((size_t)py * fw + px) * 4;
            const int a = p[3], ia = 255 - a;
            o[0] = (uint8_t)((o[0] * ia + p[0] * a + 127) / 255);
            o[1] = (uint8_t)((o[1] * ia + p[1] * a + 127) / 255);
            o[2] = (uint8_t)((o[2] * ia + p[2] * a + 127) / 255);
            n++;
        }
    }
    (void)x;
    (void)y;
    return n;
}

float MapArt::th (int r, int c, int x, int y) const {
    if (r < 0 || c < 0 || r >= m_h || c >= m_w || !m_art.feet()) return -1.0f;
    const size_t i = (size_t)r * m_w + c;
    const uint16_t ph = m_ph[i], pm = m_pm[i];
    if (ph == P_NONE) return -1.0f;
    auto one = [&](uint16_t q, int lay) -> float {
        const int si = m_sh[q >> 13];
        if (si < 0) return -1.0f;
        const uint8_t *b = m_art.foot(si, lay).cell(q & 255, (q >> 8) & 31);
        if (!b) return -1.0f;
        const int cw = (int)rd16(b), ch = (int)rd16(b + 2);
        if (x < 0 || y < 0 || x >= cw || y >= ch) return -1.0f;
        const uint8_t *st = b + 8, *y0s = st + (cw + 1) * 2;
        const int y0 = y0s[x], a = (int)rd16(st + x * 2), e = (int)rd16(st + x * 2 + 2);
        if (y < y0 || y >= y0 + (e - a)) return -1.0f;
        const uint32_t p = rd32(y0s + cw + (size_t)(a + (y - y0)) * 4);
        return p == ArtSet::A_HOLE ? -1.0f : (float)(p & 0xfff) / 32.0f;
    };
    float h = one(ph, 1), m = pm != P_NONE ? one(pm, 0) : -1.0f;
    if (h < 0.0f) return m;
    return m < 0.0f ? h : h + m;
}

int MapArt::tput (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, std::vector<uint8_t> &mk) const {
    const size_t i = (size_t)r * m_w + c;
    if (!m_kd[i] || m_ti[i] == TER_DESERT || m_ph[i] == P_NONE) return 0;
    const int forest = m_kd[i] == 1 && !m_fo.empty() && m_fo[i];
    const int edge = m_kd[i] == 1 && !m_fk.empty() && m_fk[i] == 2;
    if (m_kd[i] == 1 && !forest && !edge) return 0;
    if (m_kd[i] == 2 && (m_fo.empty() || !m_fo[i])) return 0;
    const int dent = forest && (m_fa[i] & 0x80) ? (m_fa[i] & 3) : -1;
    const int cut = forest && dent < 0 ? (m_fa[i] & 15) : 0;
    const int add = edge ? m_fa[i] : 0, bump = edge ? m_fb[i] : 0;
    const int both = m_kd[i] == 2;
    const uint16_t q = both && m_pm[i] != P_NONE ? m_pm[i] : m_ph[i];
    const int sh = (int)(q >> 13), row = (int)(q & 255), col = (int)((q >> 8) & 31);
    if (sh < 0 || sh >= N_SH || row >= m_tnr[both][sh] || col >= m_tnc[both][sh]) return 0;
    const int cell = row * m_tnc[both][sh] + col, nt = m_tn[both][sh][cell];
    if (nt <= 0) return 0;
    const int cx = (c - r) * U_DX, cy = (c + r) * U_DY, x0 = cx - A_CW / 2, y0 = cy - A_FT / 2;
    size_t off = 0;
    for (int t = 0; t < cell; t++) off += m_tn[both][sh][t];
    const int bord = bdon(r, c);
    uint8_t msk[B_MW * B_MH];
    if (bord) bdmsk(r, c, msk);
    struct Tr {
        int gx, gy, by, v;
    };
    std::vector<Tr> ts;
    for (int t = 0; t < nt; t++) {
        const int px = m_tr[both][sh][(off + t) * 3], py = m_tr[both][sh][(off + t) * 3 + 1];
        if (m_kd[i] == 1 && !hkeep(px, py, forest, add, bump, cut, dent)) continue;
        if (bord && bdhit(msk, px - A_CW / 2, py - A_FT / 2)) continue;
        const int gx = x0 + px, gy = y0 + py;
        const float h = th(r, c, gx - x0, gy - y0);
        if (h < 0.0f) continue;
        ts.push_back(Tr{gx, gy, gy - (int)std::lround(h), (int)m_tr[both][sh][(off + t) * 3 + 2]});
    }
    std::sort(ts.begin(), ts.end(), [](const Tr &a, const Tr &b) { return a.gy < b.gy || (a.gy == b.gy && a.gx > b.gx); });
    int n = 0;
    for (const Tr &t : ts) {
        if (t.v < 0 || t.v > 15) continue;
        for (size_t qn = 0; qn < m_ha[t.v].size(); qn++) {
            const int wx = t.gx + m_hx[t.v][qn * 2], wy = t.by + m_hx[t.v][qn * 2 + 1], px = wx - x, py = wy - y;
            if (px < 0 || py < 0 || px >= fw || py >= fh) continue;
            const size_t di = (size_t)py * fw + px;
            if (mk[di]) continue;
            mk[di] = 1;
            uint8_t *o = fr + di * 4;
            const int a = m_ha[t.v][qn];
            for (int k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - a) + 127) / 255);
            n++;
        }
    }
    for (const Tr &t : ts) {
        if (t.v < 0 || t.v > 15) continue;
        for (size_t qn = 0; qn < m_sc[t.v].size() / 4; qn++) {
            const int wx = t.gx + m_sx[t.v][qn * 2], wy = t.by + m_sx[t.v][qn * 2 + 1], px = wx - x, py = wy - y;
            if (!m_sc[t.v][qn * 4 + 3] || px < 0 || py < 0 || px >= fw || py >= fh) continue;
            uint8_t *o = fr + ((size_t)py * fw + px) * 4;
            const uint8_t *p = &m_sc[t.v][qn * 4];
            const int a = p[3];
            for (int k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - a) + p[k] * a + 127) / 255);
            n++;
        }
    }
    return n;
}

void MapArt::tell (int r, int c) const {
    static const char *KN[3] = {"flat", "hill", "mountain"};
    static const char *TN[TERRAIN_N] = {"desert", "plains", "grass", "black", "ocean", "sea", "coast", "insea", "lake"};
    static const char *CN[4] = {"back", "right", "front", "left"};
    static const int NB[8][2] = {{-1, 0}, {0, 1}, {1, 0}, {0, -1}, {-1, 1}, {1, 1}, {1, -1}, {-1, -1}};
    static const char *NN[8] = {"back", "right", "front", "left", "back-right", "front-right", "front-left", "back-left"};
    auto one = [&](int rr, int cc, const char *tag) {
        std::printf("-- %s --\n", tag);
        if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w) {
            std::printf("tile %d,%d  off map\n", rr, cc);
            return;
        }
        const size_t i = (size_t)rr * m_w + cc;
        const int kd = m_kd[i], ti = m_ti[i];
        const int slot = fslot(rr, cc), cut = fcut(rr, cc), add = fadd(rr, cc);
        const int fk = m_fk.empty() ? 0 : m_fk[i], fs = m_fs.empty() ? 0 : m_fs[i];
        const int fa = m_fa.empty() ? 0 : m_fa[i], fb = m_fb.empty() ? 0 : m_fb[i];
        const int dent = (fk == 1 && (fa & 0x80)) ? (fa & 3) : -1;
        std::printf("tile %d,%d  world %d,%d  %s  %s  river %d  desert %d  water %d\n", rr, cc, (cc - rr) * U_DX,
            (cc + rr) * U_DY, KN[kd], ti < TERRAIN_N ? TN[ti] : "?", m_rv.empty() ? 0 : m_rv[i], ti == TER_DESERT,
            ti >= TER_OCEAN);
        std::printf("overlay %d  edge-forest %d  slot %d  rank-slot %d\n", m_fo.empty() ? 0 : m_fo[i], fo(rr, cc), slot, fs);
        const uint16_t ph = m_ph.empty() ? P_NONE : m_ph[i], pm = m_pm.empty() ? P_NONE : m_pm[i];
        if (ph == P_NONE) std::printf("pick hill none");
        else std::printf("pick hill %s row %d col %d", G_SHEET[ph >> 13], ph & 255, (ph >> 8) & 31);
        if (pm == P_NONE) std::printf("  mountain none\n");
        else std::printf("  mountain %s row %d col %d\n", G_SHEET[pm >> 13], pm & 255, (pm >> 8) & 31);
        std::printf("stamp %s  fk %d  fa %d  fb %d  cut %d  add %d  dent %d\n", fk == 1 ? "forest" : (fk == 2 ? "edge" : "none"),
            fk, fa, fb, fk == 1 && dent < 0 ? (fa & 15) : 0, fk == 2 ? fa : 0, dent);
        std::printf("fline");
        for (int s = 0; s < 4; s++) std::printf("  %s %d", CN[s], fline(rr, cc, s) ? 1 : 0);
        std::printf("\n");
        for (int s = 0; s < 4; s++) {
            const int a = s == 0 ? 3 : s - 1, b = s;
            const int ar = rr + G_DR[a], ac = cc + G_DC[a], br = rr + G_DR[b], bc = cc + G_DC[b];
            const int dr = rr + G_FQR[s], dc = cc + G_FQC[s];
            std::printf("corner %s  adj %d,%d fo %d  adj %d,%d fo %d  diag %d,%d fo %d  add %d  cut %d\n", CN[s], ar, ac,
                fo(ar, ac), br, bc, fo(br, bc), dr, dc, fo(dr, dc), (add >> s) & 1, (cut >> s) & 1);
        }
        if (!kd || m_ph.empty() || m_ph[i] == P_NONE || !m_tok) return;
        const int both = kd == 2;
        const uint16_t q = both && pm != P_NONE ? pm : ph;
        const int sh = (int)(q >> 13), row = (int)(q & 255), col = (int)((q >> 8) & 31);
        if (sh < 0 || sh >= N_SH || row >= m_tnr[both][sh] || col >= m_tnc[both][sh]) return;
        const int cell = row * m_tnc[both][sh] + col, nt = m_tn[both][sh][cell];
        size_t off = 0;
        for (int t = 0; t < cell; t++) off += m_tn[both][sh][t];
        const int forest = kd == 1 && !m_fo.empty() && m_fo[i];
        const int edge = kd == 1 && fk == 2;
        const int hdent = forest && dent >= 0 ? dent : -1;
        const int hcut = forest && hdent < 0 ? (fa & 15) : 0;
        const int hadd = edge ? fa : 0, hbump = edge ? fb : 0;
        int nk = 0, np = 0;
        for (int t = 0; t < nt; t++) {
            const int px = m_tr[both][sh][(off + t) * 3], py = m_tr[both][sh][(off + t) * 3 + 1];
            if (kd == 1 && !hkeep(px, py, forest, hadd, hbump, hcut, hdent)) continue;
            nk++;
            if (th(rr, cc, px, py) >= 0.0f) np++;
        }
        std::printf("roots %d  mask %d  height %d\n", nt, nk, np);
    };
    std::printf("=== report %d,%d ===\n", r, c);
    one(r, c, "tile");
    for (int k = 0; k < 8; k++) {
        char tag[32];
        std::snprintf(tag, sizeof(tag), "neighbour %s", NN[k]);
        one(r + NB[k][0], c + NB[k][1], tag);
    }
    std::fflush(stdout);
}

int MapArt::wood (int r, int c) {
    if (r < 0 || c < 0 || r >= m_h || c >= m_w || m_fo.empty()) return -1;
    const size_t i = (size_t)r * m_w + c;
    if (m_ti[i] == TER_DESERT || m_ti[i] >= TER_OCEAN) return -1;
    m_fo[i] = m_fo[i] ? 0 : 1;
    fprep();
    m_pn.clear();
    std::printf("forest %d,%d %s\n", r, c, m_fo[i] ? "on" : "off");
    std::fflush(stdout);
    return m_fo[i];
}

void MapArt::bench () const {
    static const char *NM[9] = {"ground", "flat bare", "flat forest", "flat edge", "hill bare", "hill forest", "hill edge",
        "mountain bare", "mountain trees"};
    std::vector<uint8_t> fr((size_t)C_W * C_H * 4);
    for (int k = 0; k < 9; k++) m_bms[k] = 0.0, m_bn[k] = 0;
    m_bt = 1;
    int np = 0;
    const auto t0 = std::chrono::steady_clock::now();
    for (int y = m_y0; y < m_y1; y += C_H)
        for (int x = m_x0; x < m_x1; x += C_W) {
            rnd(fr.data(), C_W, C_H, x, y);
            np++;
        }
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    m_bt = 0;
    std::printf("bench %dx%d panes %d  %.1f ms  %.2f ms/pane\n", m_w, m_h, np, ms, np ? ms / np : 0.0);
    std::printf("%-16s %10s %10s %10s\n", "category", "visits", "ms", "us/visit");
    for (int k = 0; k < 9; k++)
        std::printf("%-16s %10d %10.1f %10.2f\n", NM[k], m_bn[k], m_bms[k], m_bn[k] ? m_bms[k] * 1000.0 / m_bn[k] : 0.0);
}

//================================================================================================================================
//=> - MapArt: minimap and home -
//================================================================================================================================

void MapArt::mini (uint8_t *px, int mw, int mh) const {
    const double sx = (double)(m_x1 - m_x0) / mw, sy = (double)(m_y1 - m_y0) / mh;
    for (int my = 0; my < mh; my++)
        for (int mx = 0; mx < mw; mx++) {
            const double fu = (m_x0 + (mx + 0.5) * sx) / U_DX, fv = (m_y0 + (my + 0.5) * sy) / U_DY;
            const int r = (int)std::floor((fv - fu) * 0.5 + 0.5), c = (int)std::floor((fv + fu) * 0.5 + 0.5);
            uint8_t *o = px + ((size_t)my * mw + mx) * 4;
            const uint8_t *col = G_OUT;
            float f = 1.0f;
            if (r >= 0 && c >= 0 && r < m_h && c < m_w) {
                const size_t i = (size_t)r * m_w + c;
                col = m_kd[i] == 2 ? G_MTN : m_bk[G_TB[m_ti[i]]].m_mc;
                f = m_kd[i] == 1 ? 0.75f : 1.0f;
            }
            for (int j = 0; j < 3; j++) o[j] = (uint8_t)(col[j] * f);
            o[3] = 255;
        }
}

void MapArt::home (int &x, int &y) const {
    int br = m_h / 2, bc = m_w / 2;
    long bd = -1;
    for (int r = 0; r < m_h; r++)
        for (int c = 0; c < m_w; c++) {
            if (m_kd[(size_t)r * m_w + c] != 2) continue;
            const long d = (long)(r - m_h / 2) * (r - m_h / 2) + (long)(c - m_w / 2) * (c - m_w / 2);
            if (bd >= 0 && d >= bd) continue;
            bd = d;
            br = r;
            bc = c;
        }
    x = (bc - br) * U_DX;
    y = (bc + br) * U_DY;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
