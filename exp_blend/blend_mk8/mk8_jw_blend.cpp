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
#include "dia_dat15.h"
#include "dia_grid.h"
#include "dia_pat.h"
#include "dia_rim.h"
#include "dia_sisj.h"
#include "mk8_jw_blend.h"

static const char *G_TX[Mk8Jw::N_TX] = {"desert1", "plains2", "grassland3", "grassland4", "ocean1", "sea1", "coast1"};
static const int G_TB[TERRAIN_N] = {0, 1, 2, 3, 4, 5, 6, 5, 6};
static const uint8_t G_LC[Mk8Jw::N_LB][3] = {{200, 60, 60}, {60, 170, 60}, {60, 90, 210}, {210, 190, 60}, {245, 230, 175}};
static const uint32_t G_BG = 0xff2a2a2au;

typedef std::chrono::steady_clock Clk;

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static inline int fdiv (int a, int b) {
    return a >= 0 ? a / b : -((-a + b - 1) / b);
}

static inline int fmd (int a, int b) {
    const int m = a % b;
    return m < 0 ? m + b : m;
}

static inline uint32_t hsh (int u, int v) {
    uint32_t h = (uint32_t)u * 374761393u + (uint32_t)v * 668265263u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return h ^ (h >> 16);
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
//=> - Mk8Jw: load -
//================================================================================================================================

bool Mk8Jw::fail (const std::string &e) {
    m_err = e;
    return false;
}

bool Mk8Jw::load (const std::string &terr, const std::string &clim, const std::string &tex, const std::string &bld) {
    return ld_tex(tex) && bake(bld) && ld_map(terr, clim);
}

bool Mk8Jw::ld_tex (const std::string &root) {
    std::vector<uint8_t> pl((size_t)X_W * X_H * 3), hit((size_t)X_W * X_H);
    for (int k = 0; k < N_TX; k++) {
        const std::string pa = root + "/texture-" + G_TX[k] + "/colors-" + G_TX[k] + "_palette_texture_blurred.dat15";
        DiaDat15 d;
        if (!d.ld(pa, T_W, T_H)) return fail("texture " + pa);
        const int nc = d.n_rows(), nr = d.n_cols();
        if (nc * 2 * U_DX != X_W || nr * U_DY != X_H) return fail("texture size " + pa);
        std::fill(hit.begin(), hit.end(), 0);
        for (int tx = 0; tx < nc; tx++)
            for (int ty = 0; ty < nr; ty++) {
                const uint8_t *px = d.item(tx, ty);
                const int x0 = 2 * U_DX * tx + U_DX * (ty & 1), y0 = U_DY * ty;
                for (int ly = 0; ly < T_H; ly++)
                    for (int lx = 0; lx < T_W; lx++) {
                        const uint8_t *q = px + (ly * T_W + lx) * 3;
                        if (q[0] == 255 && q[1] == 0 && q[2] == 255) continue;
                        const size_t i = (size_t)fmd(y0 + ly, X_H) * X_W + fmd(x0 + lx, X_W);
                        memcpy(&pl[i * 3], q, 3);
                        hit[i] = 1;
                    }
            }
        if (std::find(hit.begin(), hit.end(), 0) != hit.end()) return fail("texture gaps " + pa);
        std::vector<uint8_t> &t = m_tx[k];
        t.resize((size_t)X_SW * X_SH * 3);
        for (int y = 0; y < X_SH; y++)
            for (int x = 0; x < X_SW; x++)
                memcpy(&t[((size_t)y * X_SW + x) * 3], &pl[((size_t)fmd(y - X_PD, X_H) * X_W + fmd(x - X_PD, X_W)) * 3], 3);
        if (k) continue;
        m_rn.assign(T_H * 2, 0);
        m_ro.assign(T_H + 1, 0);
        for (int y = 0; y < T_H; y++) {
            int a = T_W, e = 0;
            for (int x = 0; x < T_W; x++) {
                const uint8_t *q = d.item(0, 0) + (y * T_W + x) * 3;
                if (q[0] == 255 && q[1] == 0 && q[2] == 255) continue;
                a = std::min(a, x);
                e = x + 1;
            }
            m_rn[y * 2] = (uint8_t)(a < e ? a : 0);
            m_rn[y * 2 + 1] = (uint8_t)(a < e ? e : 0);
            m_ro[y + 1] = m_ro[y] + m_rn[y * 2 + 1] - m_rn[y * 2];
        }
    }
    for (int t = 0; t < TERRAIN_N; t++) m_tb[t] = m_tx[G_TB[t]].data() + ((size_t)X_PD * X_SW + X_PD) * 3;
    return true;
}

bool Mk8Jw::ld_map (const std::string &terr, const std::string &clim) {
    MapTerrainData td;
    if (!MapLoader::load_terrain_ppm(terr.c_str(), td)) return fail("terrain " + terr);
    m_w = td.width();
    m_h = td.height();
    int cw = 0, ch = 0;
    std::vector<uint8_t> rgb;
    if (!rd_ppm(clim, cw, ch, rgb) || cw != m_w || ch != m_h) return fail("climate " + clim);
    std::vector<uint8_t> cl((size_t)m_w * m_h);
    for (size_t i = 0; i < cl.size(); i++) cl[i] = climate_from_rgb(rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2], nullptr);
    return ld_map(m_w, m_h, td.data(), cl.data());
}

bool Mk8Jw::ld_map (int w, int h, const uint8_t *terr, const uint8_t *clim) {
    if (w < 1 || h < 1 || !terr || !clim) return fail("map");
    m_w = w;
    m_h = h;
    const size_t n = (size_t)m_w * m_h;
    m_ti.assign(n, 0);
    for (size_t i = 0; i < n; i++) m_ti[i] = (uint8_t)ter_of(terr[i], clim[i]);
    m_x0 = -m_h * U_DX;
    m_x1 = m_w * U_DX;
    m_y0 = -U_DY;
    m_y1 = (m_w + m_h) * U_DY;
    m_err.clear();
    return true;
}

void Mk8Jw::home (int &x, int &y) const {
    x = (m_w / 2 - m_h / 2) * U_DX;
    y = (m_w / 2 + m_h / 2) * U_DY;
}

size_t Mk8Jw::bytes () const {
    size_t n = 0;
    for (const std::vector<Px> &p : m_pg) n += p.size() * sizeof(Px);
    return n;
}

//================================================================================================================================
//=> - Mk8Jw: bake -
//================================================================================================================================

int Mk8Jw::key (const int *t) const {
    int cl[4], rp[4], nc = 0, wb = 0;
    for (int q = 0; q < 4; q++) {
        int f = -1;
        for (int j = 0; j < nc && f < 0; j++)
            if (rp[j] == t[q]) f = j;
        if (f < 0) {
            rp[nc] = t[q];
            if (ter_any_water(t[q])) wb |= 1 << nc;
            f = nc++;
        }
        cl[q] = f;
    }
    return ((cl[1] * 4 + cl[2]) * 4 + cl[3]) * 16 + wb;
}

bool Mk8Jw::bake (const std::string &bld) {
    const Clk::time_point t0 = Clk::now();
    if (m_rn.empty()) return fail("bake: textures first");
    PatSet ps;
    DiaRim rm;
    DiaSiSj sj;
    JuncRun jr;
    const std::string sb = bld + "/dia_submask/super_submask.bin";
    if (!ps.ld(bld) || !rm.ld(sb) || !rm.ld_splat(bld)) return fail("blend " + bld);
    rm.set_tips(CORN_N | CORN_E | CORN_S | CORN_W);
    jr.bind(&ps);
    DiaGrid g;
    g.build(2, 2, 2 * R_TK);
    const int iw = g.img_w(), ih = g.img_h(), x0 = g.center(0, 0).x, y0 = g.center(0, 0).y - U_DY;
    static const int dx8[8] = {0, 1, 1, 1, 0, -1, -1, -1};
    static const int dy8[8] = {-1, -1, 0, 1, 1, 1, 0, -1};
    std::vector<int> ids;
    const int N = SUBTILE_DIV, H = SUBTILE_DIV / 2;
    auto qs = [&](int qc) { return qc < H ? H - 1 - qc : 2 * N + H - 1 - qc; };
    auto edg = [&](SubGrid &sg, const int *t) {
        for (int sd = 0; sd < 4; sd++)
            for (int i = 0; i < N; i++) {
                const int qr = sd == 0 ? 0 : sd == 1 ? N - 1 : i, qc = sd < 2 ? i : sd == 2 ? 0 : N - 1;
                const int qa = sd == 1 ? 2 : sd == 3 ? 1 : 0, qb = sd == 0 ? 1 : sd == 2 ? 2 : 3;
                const int q = i < H ? qa : qb, o = i < H ? qb : qa, sr = qr + H, sc = qs(qc);
                const bool sn = (i == H - 1 || i == H) && ter_any_water(t[q]) && !ter_any_water(t[o]);
                const int v = sn ? (int)TER_DESERT : t[q];
                sg.set(sr, sc, v);
                sg.set(sr + (sd == 0 ? -1 : sd == 1 ? 1 : 0), sc + (sd == 2 ? 1 : sd == 3 ? -1 : 0), v);
            }
        bool hw = false, hl = false;
        for (int q = 0; q < 4; q++) (ter_any_water(t[q]) ? hw : hl) = true;
        if (!hw || !hl) return;
        auto lnd = [&](int v) { return v != TER_DESERT && !ter_any_water(v); };
        std::vector<int> sd;
        for (int qr = 1; qr < N - 1; qr++)
            for (int qc = 1; qc < N - 1; qc++) {
                if (!lnd(sg.get(qr + H, qs(qc)))) continue;
                bool wt = false;
                for (int k = 0; k < 4; k++) {
                    const int nr = qr + (k == 0) - (k == 1), nc = qc + (k == 2) - (k == 3);
                    wt = wt || ter_any_water(sg.get(nr + H, qs(nc)));
                }
                if (wt) sd.push_back(qr * N + qc);
            }
        for (int i : sd) sg.set(i / N + H, qs(i % N), (int)TER_DESERT);
    };
    auto at = [&](int x, int y) { return x < 0 || y < 0 || x >= iw || y >= ih ? -1 : ids[(size_t)y * iw + x]; };
    m_pg.clear();
    m_ks.clear();
    std::fill(m_ka, m_ka + N_KY, 0);
    std::fill(m_kn, m_kn + N_KY, 0);
    for (int c1 = 0; c1 <= 1; c1++)
        for (int c2 = 0; c2 <= c1 + 1; c2++)
            for (int c3 = 0; c3 <= std::max(c1, c2) + 1; c3++) {
                const int cl[4] = {0, c1, c2, c3}, nc = std::max(c1, std::max(c2, c3)) + 1;
                if (nc < 2) continue;
                for (int wb = 0; wb < 1 << nc; wb++) {
                    int rp[4], nw = 0, nl = wb ? 1 : 0;
                    for (int j = 0; j < nc; j++) rp[j] = (wb >> j & 1) ? TER_OCEAN + nw++ : nl++;
                    const int t[4] = {rp[cl[0]], rp[cl[1]], rp[cl[2]], rp[cl[3]]}, k = key(t);
                    uint8_t lb[TERRAIN_ID_MAX];
                    memset(lb, 0xff, sizeof(lb));
                    for (int q = 0; q < 4; q++)
                        if (lb[t[q]] == 0xff) lb[t[q]] = (uint8_t)q;
                    if (wb && wb != (1 << nc) - 1) lb[TER_DESERT] = L_SD;
                    auto lab = [&](int id) { return (uint8_t)(id >= 0 && lb[id] != 0xff ? lb[id] : 0); };
                    BlendMap bm;
                    bm.ld_ids(2, 2, t);
                    m_ka[k] = (int)m_pg.size();
                    std::vector<std::vector<int>> sn;
                    for (int s = 0; s < N_TRY; s++) {
                        SubGrid sg;
                        sg.build(bm);
                        sg.org(s, 0);
                        jr.run(bm, sg);
                        edg(sg, t);
                        std::vector<int> cs((size_t)sg.srows() * sg.scols());
                        for (size_t i = 0; i < cs.size(); i++) cs[i] = sg.get((int)i / sg.scols(), (int)i % sg.scols());
                        if (std::find(sn.begin(), sn.end(), cs) != sn.end()) continue;
                        sn.push_back(cs);
                        sg.org(0, 0);
                        sj.fill_corn(sg);
                        rm.paint_ids(ids, iw, ih, bm, sg, g);
                        std::vector<Px> pg((size_t)m_ro[T_H]);
                        for (int ty = 0; ty < T_H; ty++)
                            for (int tx = m_rn[ty * 2]; tx < m_rn[ty * 2 + 1]; tx++) {
                                const int x = x0 + tx, y = y0 + ty, id = at(x, y);
                                Px &e = pg[m_ro[ty] + tx - m_rn[ty * 2]];
                                e.m_o = e.m_p = lab(id);
                                e.m_w = 100;
                                e.m_d = 0;
                                if (id < 0) continue;
                                int ox = 0, oy = 0, oid = -1, bs = R_TK + 1;
                                for (int r = 1; r <= R_TK && oid < 0; r++)
                                    for (int dy = -r; dy <= r && oid < 0; dy++) {
                                        const int st = (dy == -r || dy == r) ? 1 : 2 * r;
                                        for (int dx = -r; dx <= r; dx += st) {
                                            const int nid = at(x + dx, y + dy);
                                            if (nid < 0 || nid == id) continue;
                                            bs = r;
                                            ox = dx;
                                            oy = dy;
                                            oid = nid;
                                            break;
                                        }
                                    }
                                if (oid < 0) continue;
                                int cn = 0;
                                for (int j = 0; j < 8; j++) {
                                    const int nid = at(x + dx8[j], y + dy8[j]);
                                    cn += nid >= 0 && nid != id;
                                }
                                const int wt = 100 - (R_TK - bs + 1) * R_WD - R_AA * std::max(0, cn - 3);
                                e.m_p = lab(oid);
                                e.m_w = (uint8_t)std::max(0, std::min(100, wt));
                                e.m_d = (int16_t)(oy * X_SW + ox);
                            }
                        m_pg.push_back(std::move(pg));
                    }
                    m_kn[k] = (int)m_pg.size() - m_ka[k];
                    m_ks.push_back(k);
                }
            }
    m_bm = std::chrono::duration<double, std::milli>(Clk::now() - t0).count();
    return true;
}

//================================================================================================================================
//=> - Mk8Jw: draw -
//================================================================================================================================

int Mk8Jw::tid (int u, int v) const {
    const int r = (v - u) / 2, c = (v + u) / 2;
    return r >= 0 && c >= 0 && r < m_h && c < m_w ? m_ti[(size_t)r * m_w + c] : -1;
}

void Mk8Jw::put (uint8_t *fr, int fw, int fh, int x, int y, int bx, int by, const int *t, const Px *pg, int md) const {
    const uint8_t *lb[N_LB];
    const size_t b = ((size_t)by * X_SW + bx) * 3;
    for (int q = 0; q < 4; q++) lb[q] = m_tb[t[q]] + b;
    lb[L_SD] = m_tb[TER_DESERT] + b;
    for (int ty = 0; ty < T_H; ty++) {
        const int fy = y + ty, ra = m_rn[ty * 2];
        if (fy < 0 || fy >= fh) continue;
        const int xa = std::max(ra, -x), xb = std::min((int)m_rn[ty * 2 + 1], fw - x);
        if (xa >= xb) continue;
        uint8_t *o = fr + ((size_t)fy * fw + x + xa) * 4;
        size_t s = ((size_t)ty * X_SW + xa) * 3;
        if (!pg) {
            const uint8_t *a = lb[0] + s;
            for (int tx = xa; tx < xb; tx++, o += 4, a += 3) {
                o[0] = a[0];
                o[1] = a[1];
                o[2] = a[2];
            }
            continue;
        }
        const Px *e = pg + m_ro[ty] + xa - ra;
        if (md) {
            for (int tx = xa; tx < xb; tx++, o += 4, e++) {
                const uint8_t *a = G_LC[e->m_o], *p = G_LC[e->m_p];
                const int w = e->m_w, wo = 100 - w, g = e->m_w < 100 ? 255 * (w - 30) / 70 : -1;
                for (int i = 0; i < 3; i++)
                    o[i] = (uint8_t)(md == 1 ? (a[i] * w + p[i] * wo) / 100 : g >= 0 ? std::max(0, g) : a[i] / 3);
            }
            continue;
        }
        for (int tx = xa; tx < xb; tx++, o += 4, s += 3, e++) {
            const uint8_t *a = lb[e->m_o] + s;
            if (e->m_w >= 100) {
                o[0] = a[0];
                o[1] = a[1];
                o[2] = a[2];
                continue;
            }
            const uint8_t *p = lb[e->m_p] + s + e->m_d * 3;
            const int w = e->m_w, wo = 100 - w;
            o[0] = (uint8_t)((a[0] * w + p[0] * wo) / 100);
            o[1] = (uint8_t)((a[1] * w + p[1] * wo) / 100);
            o[2] = (uint8_t)((a[2] * w + p[2] * wo) / 100);
        }
    }
}

int Mk8Jw::draw (uint8_t *fr, int fw, int fh, int x, int y, int md) {
    std::fill((uint32_t *)fr, (uint32_t *)fr + (size_t)fw * fh, G_BG);
    m_nj = 0;
    m_nk = 0;
    const int u0 = fdiv(x - T_W, U_DX), u1 = fdiv(x + fw + T_W, U_DX), ox = U_DX * (m_h + 1), oy = U_DY * (1 - m_h);
    for (int v = fdiv(y - T_H, U_DY); v <= fdiv(y + fh + T_H, U_DY); v++)
        for (int u = u0 + ((u0 + v + 1) & 1); u <= u1; u += 2) {
            int t[4] = {tid(u - 1, v), tid(u, v - 1), tid(u, v + 1), tid(u + 1, v)};
            if (t[0] < 0 && t[1] < 0 && t[2] < 0 && t[3] < 0) continue;
            for (int q = 0; q < 4; q++)
                if (t[q] < 0) t[q] = TER_OCEAN;
            const int k = key(t), wx = u * U_DX - U_DX, wy = v * U_DY - U_DY;
            const Px *pg = m_kn[k] ? m_pg[m_ka[k] + hsh(u, v) % m_kn[k]].data() : nullptr;
            put(fr, fw, fh, wx - x, wy - y, fmd(wx + ox, X_W), fmd(wy + oy, X_H), t, pg, md);
            m_nj++;
            m_nk += pg != nullptr;
        }
    return m_nj;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
