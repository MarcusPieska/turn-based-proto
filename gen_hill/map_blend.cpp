//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <algorithm>
#include <chrono>
#include <cstring>
#include <fstream>

#include "game_map_defs.h"
#include "map_loader.h"
#include "map_terrain_data.h"
#include "map_blend.h"

static const char *G_BANK[MapBlend::N_BANK] = {"desert", "plains", "grassland", "blacksoil", "ocean", "sea", "coast"};
static const int G_TB[TERRAIN_N] = {0, 1, 2, 3, 4, 5, 6, 5, 6};
static const uint32_t G_BG = 0xff2a2a2au;

typedef std::chrono::steady_clock Clk;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static inline int fdiv (int a, int b) {
    return a >= 0 ? a / b : -((-a + b - 1) / b);
}

static inline double ms (Clk::time_point a, Clk::time_point b) {
    return std::chrono::duration<double, std::milli>(b - a).count();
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

//================================================================================================================================
//=> - MapBlend: load -
//================================================================================================================================

bool MapBlend::fail (const std::string &e) {
    m_err = e;
    return false;
}

bool MapBlend::load (const std::string &terr, const std::string &clim, const std::string &dat, const std::string &bld) {
    MapTerrainData td;
    if (!MapLoader::load_terrain_ppm(terr.c_str(), td)) return fail("terrain " + terr);
    m_w = td.width();
    m_h = td.height();
    int cw = 0, ch = 0;
    std::vector<uint8_t> rgb;
    if (!rd_ppm(clim, cw, ch, rgb) || cw != m_w || ch != m_h) return fail("climate " + clim);
    const size_t n = (size_t)m_w * m_h;
    m_ti.assign(n, 0);
    for (size_t i = 0; i < n; i++)
        m_ti[i] = (uint8_t)ter_of(td.data()[i], climate_from_rgb(rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2], nullptr));
    for (int k = 0; k < N_BANK; k++)
        if (!m_dd[k].ld(dat + "/tile_" + G_BANK[k] + ".dat15", T_W, T_H)) return fail(dat + "/tile_" + G_BANK[k]);
    for (int t = 0; t < TERRAIN_N; t++) m_db[t] = &m_dd[G_TB[t]];
    const std::string sb = bld + "/dia_submask/super_submask.bin";
    if (!m_pt.ld(bld) || !m_sj.ld(sb) || !m_sj.ld_splat(bld) || !m_ed.ld(sb) || !m_ed.ld_splat(bld)) return fail("blend " + bld);
    const uint8_t tp = CORN_N | CORN_E | CORN_S | CORN_W;
    m_sj.set_splat(SPLAT_OTHER);
    m_sj.set_tips(tp);
    m_ed.set_tips(tp);
    m_ed.prep();
    std::ifstream f(dat + "/tile_" + G_BANK[0] + ".dat15", std::ios::binary);
    std::vector<uint8_t> it((size_t)T_W * T_H * 3);
    if (!f.seekg(8) || !f.read((char *)it.data(), (std::streamsize)it.size())) return fail("runs " + dat);
    const uint8_t *p = it.data();
    m_rn.assign(T_H * 2, 0);
    for (int y = 0; y < T_H; y++) {
        int a = T_W, e = 0;
        for (int x = 0; x < T_W; x++) {
            const uint8_t *q = p + (y * T_W + x) * 3;
            if (q[0] == 255 && q[1] == 0 && q[2] == 255) continue;
            a = std::min(a, x);
            e = x + 1;
        }
        m_rn[y * 2] = (uint8_t)(a < e ? a : 0);
        m_rn[y * 2 + 1] = (uint8_t)(a < e ? e : 0);
    }
    m_x0 = -m_h * U_DX;
    m_x1 = m_w * U_DX;
    m_y0 = -U_DY;
    m_y1 = (m_w + m_h) * U_DY;
    m_ck.clear();
    zero();
    m_err.clear();
    return true;
}

void MapBlend::zero () {
    std::fill(m_st, m_st + N_ST, 0.0);
    m_nb = 0;
    m_nu = 0;
}

void MapBlend::home (int &x, int &y) const {
    x = (m_w / 2 - m_h / 2) * U_DX;
    y = (m_w / 2 + m_h / 2) * U_DY;
}

//================================================================================================================================
//=> - MapBlend: blend -
//================================================================================================================================

void MapBlend::build (int kr, int kc, Chunk &k) {
    const Clk::time_point t0 = Clk::now();
    const int n = B_CH + 2 * B_HL, m = B_CH + 2, r0 = kr * B_CH - B_HL, c0 = kc * B_CH - B_HL, o = B_HL - 1;
    std::vector<int> id((size_t)n * n), ib((size_t)m * m);
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            const int r = m_h - (c0 + j), c = r0 + i;
            id[(size_t)i * n + j] = r >= 0 && c >= 0 && r < m_h && c < m_w ? m_ti[(size_t)r * m_w + c] : (int)TER_OCEAN;
        }
    const int sz = T_W * T_H * 3;
    k.m_px.resize((size_t)B_CH * B_CH * sz);
    if (std::all_of(id.begin(), id.end(), [&](int v) { return v == id[0]; })) {
        for (int i = 0; i < B_CH; i++)
            for (int j = 0; j < B_CH; j++) {
                const int gr = kr * B_CH + i, gc = kc * B_CH + j, sr = gr - gc;
                const uint8_t *px = m_db[id[0]]->item((gr + gc - (sr & 1)) / 2, sr);
                if (px) memcpy(k.m_px.data() + (size_t)(i * B_CH + j) * sz, px, sz);
            }
        m_st[5] += ms(t0, Clk::now());
        m_nb++;
        m_nu++;
        return;
    }
    std::vector<uint8_t> sk((size_t)m * m, 1);
    for (int i = 0; i < m; i++)
        for (int j = 0; j < m; j++) {
            const int a = id[(size_t)(i + o) * n + j + o];
            ib[(size_t)i * m + j] = a;
            for (int di = 0; di < 3; di++)
                for (int dj = 0; dj < 3; dj++) sk[(size_t)i * m + j] &= id[(size_t)(i + o - 1 + di) * n + j + o - 1 + dj] == a;
        }
    BlendMap em, bm;
    em.ld_ids(n, n, id.data());
    bm.ld_ids(m, m, ib.data());
    SubGrid es, sg;
    es.build(em);
    es.org(r0, c0);
    const Clk::time_point t1 = Clk::now();
    JuncRun jr;
    jr.bind(&m_pt);
    jr.run(em, es);
    const Clk::time_point t2 = Clk::now();
    m_sj.fill_corn(es);
    sg.copy_tiles(es, o, o, m, m);
    DiaGrid g;
    g.build(m, m, 0);
    const int iw = g.img_w(), ih = g.img_h();
    std::vector<uint8_t> &im = m_im;
    std::vector<int> &pi = m_pi;
    im.resize((size_t)iw * ih * 3);
    pi.resize((size_t)iw * ih);
    std::vector<int> sp((size_t)ih * 2);
    for (int y = 0; y < ih; y++) {
        sp[y * 2] = iw;
        sp[y * 2 + 1] = 0;
    }
    for (int i = 0; i < B_CH; i++)
        for (int j = 0; j < B_CH; j++) {
            const Vx ct = g.center(i + 1, j + 1);
            for (int ty = 0; ty < T_H; ty++) {
                const int y = ct.y - TILE_HALF_H + ty, x = ct.x - TILE_HALF_W;
                if (y < 0 || y >= ih || m_rn[ty * 2] >= m_rn[ty * 2 + 1]) continue;
                sp[y * 2] = std::min(sp[y * 2], x + m_rn[ty * 2]);
                sp[y * 2 + 1] = std::max(sp[y * 2 + 1], x + m_rn[ty * 2 + 1]);
            }
        }
    std::vector<int> rg((size_t)ih * 2);
    for (int y = 0; y < ih; y++) {
        rg[y * 2] = iw;
        rg[y * 2 + 1] = 0;
        for (int d = -B_PAD; d <= B_PAD; d++) {
            const int yy = y + d;
            if (yy < 0 || yy >= ih || sp[yy * 2] >= sp[yy * 2 + 1]) continue;
            rg[y * 2] = std::min(rg[y * 2], sp[yy * 2] - B_PAD);
            rg[y * 2 + 1] = std::max(rg[y * 2 + 1], sp[yy * 2 + 1] + B_PAD);
        }
    }
    const Clk::time_point t3 = Clk::now();
    m_sj.tex(im.data(), iw, ih, bm, sg, g, m_db, TERRAIN_N, sk.data(), pi.data(), rg.data());
    const Clk::time_point t4 = Clk::now();
    m_ed.apply(im.data(), iw, ih, bm, sg, g, sk.data(), sp.data(), pi.data());
    const Clk::time_point t5 = Clk::now();
    for (int i = 0; i < B_CH; i++)
        for (int j = 0; j < B_CH; j++) {
            const Vx ct = g.center(i + 1, j + 1);
            uint8_t *d = k.m_px.data() + (size_t)(i * B_CH + j) * sz;
            for (int y = 0; y < T_H; y++)
                memcpy(d + y * T_W * 3, &im[((size_t)(ct.y - TILE_HALF_H + y) * iw + ct.x - TILE_HALF_W) * 3], T_W * 3);
        }
    const Clk::time_point t6 = Clk::now();
    m_st[0] += ms(t0, t1);
    m_st[1] += ms(t1, t2);
    m_st[2] += ms(t2, t3);
    m_st[3] += ms(t3, t4);
    m_st[4] += ms(t4, t5);
    m_st[5] += ms(t5, t6);
    m_nb++;
}

const uint8_t *MapBlend::cell (int r, int c) {
    const int rr = c, cc = m_h - r, kr = rr / B_CH, kc = cc / B_CH;
    Chunk &k = m_ck[kr * (m_h / B_CH + 2) + kc];
    if (k.m_px.empty()) build(kr, kc, k);
    k.m_fr = m_fr;
    return k.m_px.data() + ((size_t)(rr % B_CH) * B_CH + cc % B_CH) * T_W * T_H * 3;
}

//================================================================================================================================
//=> - MapBlend: draw -
//================================================================================================================================

bool MapBlend::at (int u, int v, int &r, int &c) const {
    if ((u + v) & 1) return false;
    r = (v - u) / 2;
    c = (v + u) / 2;
    return r >= 0 && c >= 0 && r < m_h && c < m_w;
}

void MapBlend::tile (uint8_t *fr, int fw, int fh, int x, int y, const uint8_t *px) const {
    for (int ty = 0; ty < T_H; ty++) {
        const int fy = y + ty;
        if (fy < 0 || fy >= fh) continue;
        const int xa = std::max((int)m_rn[ty * 2], -x), xb = std::min((int)m_rn[ty * 2 + 1], fw - x);
        uint8_t *o = fr + ((size_t)fy * fw + x + xa) * 4;
        const uint8_t *s = px + (ty * T_W + xa) * 3;
        for (int tx = xa; tx < xb; tx++, o += 4, s += 3) {
            o[0] = s[0];
            o[1] = s[1];
            o[2] = s[2];
        }
    }
}

int MapBlend::draw (uint8_t *fr, int fw, int fh, int x, int y) {
    m_fr++;
    const int nb = m_nb;
    std::fill((uint32_t *)fr, (uint32_t *)fr + (size_t)fw * fh, G_BG);
    const int u0 = fdiv(x - T_W, U_DX), u1 = fdiv(x + fw + T_W, U_DX);
    int r, c;
    for (int v = fdiv(y - T_H, U_DY); v <= fdiv(y + fh + T_H, U_DY); v++)
        for (int u = u0; u <= u1; u++)
            if (at(u, v, r, c)) tile(fr, fw, fh, u * U_DX - U_DX - x, v * U_DY - U_DY - y, cell(r, c));
    for (auto it = m_ck.begin(); it != m_ck.end();)
        it = it->second.m_fr != m_fr ? m_ck.erase(it) : std::next(it);
    return m_nb - nb;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
