//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <algorithm>
#include <chrono>
#include <cstdlib>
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
#include "mk8_tw_blend.h" 

static const char *G_TX[Mk8Tw::N_TX] = {"desert1", "plains2", "grassland3", "grassland4", "ocean1", "sea1", "coast1"};
static const int G_TB[TERRAIN_N] = {0, 1, 2, 3, 4, 5, 6, 5, 6};
static const uint8_t G_LC[Mk8Tw::N_LB][3] = {{200, 60, 60}, {60, 170, 60}, {60, 90, 210}, {210, 190, 60}, {245, 230, 175}};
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
//=> - Mk8Tw: load -
//================================================================================================================================

bool Mk8Tw::fail (const std::string &e) {
    m_err = e;
    return false;
}

bool Mk8Tw::load (const std::string &terr, const std::string &clim, const std::string &tex, const std::string &bld) {
    return ld_tex(tex) && bake(bld) && ld_map(terr, clim);
}

bool Mk8Tw::ld_tex (const std::string &root) {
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
    spans();
    return true;
}

void Mk8Tw::spans () {
    static const int dx[4] = {0, -U_DX, U_DX, 0}, dy[4] = {-U_DY, 0, 0, U_DY};
    m_sg.clear();
    m_so.assign(T_H + 1, 0);
    for (int ty = 0; ty < T_H; ty++) {
        for (int tx = m_rn[ty * 2]; tx < m_rn[ty * 2 + 1]; tx++) {
            int q = -1, i = 0;
            for (int k = 3; k >= 0 && q < 0; k--) {
                const int jx = tx - dx[k], jy = ty - dy[k];
                if (jy < 0 || jy >= T_H || jx < m_rn[jy * 2] || jx >= m_rn[jy * 2 + 1]) continue;
                q = k;
                i = m_ro[jy] + jx - m_rn[jy * 2];
            }
            if (q < 0) continue;
            if (!m_sg.empty() && (int)m_sg.size() > m_so[ty]) {
                Sg &s = m_sg.back();
                if (s.m_q == q && s.m_x + s.m_n == tx && s.m_i + s.m_n == i) {
                    s.m_n++;
                    continue;
                }
            }
            m_sg.push_back({(int16_t)tx, 1, q, i});
        }
        m_so[ty + 1] = (int)m_sg.size();
    }
}

bool Mk8Tw::ld_map (const std::string &terr, const std::string &clim) {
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

bool Mk8Tw::ld_map (int w, int h, const uint8_t *terr, const uint8_t *clim) {
    if (w < 1 || h < 1 || !terr || !clim) return fail("map");
    m_w = w;
    m_h = h;
    const size_t n = (size_t)m_w * m_h;
    m_ti.assign(n, 0);
    for (size_t i = 0; i < n; i++) m_ti[i] = (uint8_t)ter_of(terr[i], clim[i]);
    m_ff.clear();
    m_x0 = -m_h * U_DX;
    m_x1 = m_w * U_DX;
    m_y0 = -U_DY;
    m_y1 = (m_w + m_h) * U_DY;
    m_ox = U_DX * (m_h + 1);
    m_oy = U_DY * (1 - m_h);
    jtab();
    ld_fm(nullptr);
    m_err.clear();
    return true;
}

bool Mk8Tw::ld_fc (const uint8_t *px, int nk, int nv, int cw, int ch, int ox, int oy) {
    if (!px || nk < 1 || nv < 1 || cw < 1 || ch < 1) return fail("farm cells");
    m_fnk = nk;
    m_fnv = nv;
    m_fcw = cw;
    m_fch = ch;
    m_fox = ox;
    m_foy = oy;
    m_fc.assign(px, px + (size_t)nk * nv * cw * ch * 4);
    return true;
}

void Mk8Tw::ld_fm (const uint8_t *fm) {
    if (m_w < 1 || m_h < 1) return;
    m_pw = m_w + 2;
    m_ff.assign((size_t)m_pw * (m_h + 2), 0);
    if (!fm) return;
    for (int r = 0; r < m_h; r++) memcpy(&m_ff[(size_t)(r + 1) * m_pw + 1], fm + (size_t)r * m_w, (size_t)m_w);
}

void Mk8Tw::fnb (int on, int lm) {
    m_fnb = on ? 1 : 0;
    m_flm = lm < 0 ? 0 : lm > 100 ? 100 : lm;
}

void Mk8Tw::home (int &x, int &y) const {
    x = (m_w / 2 - m_h / 2) * U_DX;
    y = (m_w / 2 + m_h / 2) * U_DY;
}

size_t Mk8Tw::bytes () const {
    size_t n = 0;
    for (const std::vector<Px> &p : m_pg) n += p.size() * sizeof(Px);
    return n;
}

//================================================================================================================================
//=> - Mk8Tw: bake -
//================================================================================================================================

int Mk8Tw::key (const int *t) const {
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

bool Mk8Tw::bake (const std::string &bld) {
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
                }
            }
    m_bm = std::chrono::duration<double, std::milli>(Clk::now() - t0).count();
    return true;
}

//================================================================================================================================
//=> - Mk8Tw: draw -
//================================================================================================================================

int Mk8Tw::tid (int u, int v) const {
    const int r = (v - u) / 2, c = (v + u) / 2;
    return r >= 0 && c >= 0 && r < m_h && c < m_w ? m_ti[(size_t)r * m_w + c] : -1;
}

const Mk8Tw::Px *Mk8Tw::jun (int u, int v, int *t) const {
    t[0] = tid(u - 1, v);
    t[1] = tid(u, v - 1);
    t[2] = tid(u, v + 1);
    t[3] = tid(u + 1, v);
    for (int q = 0; q < 4; q++)
        if (t[q] < 0) t[q] = TER_OCEAN;
    const int k = key(t);
    return m_kn[k] ? m_pg[m_ka[k] + hsh(u, v) % m_kn[k]].data() : nullptr;
}

void Mk8Tw::jtab () {
    m_pw = m_w + 2;
    m_tp.assign((size_t)m_pw * (m_h + 2), (uint8_t)TER_OCEAN);
    m_jt.assign(m_tp.size(), 0);
    for (int r = 0; r < m_h; r++) memcpy(&m_tp[(size_t)(r + 1) * m_pw + 1], &m_ti[(size_t)r * m_w], m_w);
    for (int r = 0; r <= m_h; r++)
        for (int c = -1; c < m_w; c++) {
            const size_t j = (size_t)(r + 1) * m_pw + c + 1;
            const int t[4] = {m_tp[j], m_tp[j - m_pw], m_tp[j + 1], m_tp[j - m_pw + 1]}, k = key(t);
            if (m_kn[k]) m_jt[j] = (uint16_t)(m_ka[k] + hsh(c - r + 1, c + r) % m_kn[k] + 1);
        }
}

bool Mk8Tw::tile (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, int md) const {
    const int u = c - r, v = c + r, wx = u * U_DX - U_DX, wy = v * U_DY - U_DY, fx = wx - x, fy = wy - y;
    if (fx >= fw || fy >= fh || fx + T_W <= 0 || fy + T_H <= 0) return false;
    const size_t b = ((size_t)fmd(wy + m_oy, X_H) * X_SW + fmd(wx + m_ox, X_W)) * 3, p = (size_t)(r + 1) * m_pw + c + 1;
    const size_t jn[4] = {p - 1, p + m_pw - 1, p, p + m_pw};
    const uint8_t *tp = m_tp.data(), *ds = m_tb[TER_DESERT] + b;
    const uint8_t *lb[4][N_LB];
    const Px *pg[4];
    bool bl = false;
    for (int k = 0; k < 4; k++) {
        const size_t j = jn[k];
        const int g = m_jt[j];
        pg[k] = g ? m_pg[g - 1].data() : nullptr;
        bl = bl || g;
        lb[k][0] = m_tb[tp[j]] + b;
        lb[k][1] = m_tb[tp[j - m_pw]] + b;
        lb[k][2] = m_tb[tp[j + 1]] + b;
        lb[k][3] = m_tb[tp[j - m_pw + 1]] + b;
        lb[k][L_SD] = ds;
    }
    for (int ty = 0; ty < T_H; ty++) {
        const int py = fy + ty;
        if (py < 0 || py >= fh) continue;
        uint8_t *row = fr + (size_t)py * fw * 4;
        for (int si = m_so[ty]; si < m_so[ty + 1]; si++) {
            const Sg &sg = m_sg[si];
            const int xa = std::max((int)sg.m_x, -fx), xb = std::min(sg.m_x + sg.m_n, fw - fx);
            if (xa >= xb) continue;
            const uint8_t *const *l = lb[sg.m_q];
            uint8_t *o = row + (size_t)(fx + xa) * 4;
            size_t s = ((size_t)ty * X_SW + xa) * 3;
            const Px *e = pg[sg.m_q];
            if (!e) {
                const uint8_t *a = l[0] + s;
                for (int tx = xa; tx < xb; tx++, o += 4, a += 3) {
                    o[0] = a[0];
                    o[1] = a[1];
                    o[2] = a[2];
                }
                continue;
            }
            e += sg.m_i + xa - sg.m_x;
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
                const uint8_t *a = l[e->m_o] + s;
                if (e->m_w >= 100) {
                    o[0] = a[0];
                    o[1] = a[1];
                    o[2] = a[2];
                    continue;
                }
                const uint8_t *p = l[e->m_p] + s + e->m_d * 3;
                const int w = e->m_w, wo = 100 - w;
                o[0] = (uint8_t)((a[0] * w + p[0] * wo) / 100);
                o[1] = (uint8_t)((a[1] * w + p[1] * wo) / 100);
                o[2] = (uint8_t)((a[2] * w + p[2] * wo) / 100);
            }
        }
    }
    return bl;
}

void Mk8Tw::px (int x, int y, uint8_t *o) const {
    const int a = 2 * fdiv(x + 2 * y, 2 * U_DX) + 1, d = 2 * fdiv(x - 2 * y, 2 * U_DX) + 1, u = (a + d) / 2, v = (a - d) / 2;
    const int r = (v - u + 1) / 2, c = (v + u - 1) / 2;
    int t[4];
    const Px *pg = nullptr;
    if (r >= 0 && c >= -1 && r <= m_h && c < m_w) {
        const size_t j = (size_t)(r + 1) * m_pw + c + 1;
        t[0] = m_tp[j];
        t[1] = m_tp[j - m_pw];
        t[2] = m_tp[j + 1];
        t[3] = m_tp[j - m_pw + 1];
        if (m_jt[j]) pg = m_pg[m_jt[j] - 1].data();
    } else
        pg = jun(u, v, t);
    const size_t b = ((size_t)fmd(y + m_oy, X_H) * X_SW + fmd(x + m_ox, X_W)) * 3;
    if (!pg) {
        memcpy(o, m_tb[t[0]] + b, 3);
        return;
    }
    const int jy = std::max(0, std::min(T_H - 1, y - v * U_DY + U_DY));
    const int jx = std::max((int)m_rn[jy * 2], std::min(m_rn[jy * 2 + 1] - 1, x - u * U_DX + U_DX));
    const Px &e = pg[m_ro[jy] + jx - m_rn[jy * 2]];
    const uint8_t *p = m_tb[e.m_o == L_SD ? (int)TER_DESERT : t[e.m_o]] + b;
    if (e.m_w >= 100) {
        memcpy(o, p, 3);
        return;
    }
    const uint8_t *q = m_tb[e.m_p == L_SD ? (int)TER_DESERT : t[e.m_p]] + b + e.m_d * 3;
    const int w = e.m_w, wo = 100 - w;
    o[0] = (uint8_t)((p[0] * w + q[0] * wo) / 100);
    o[1] = (uint8_t)((p[1] * w + q[1] * wo) / 100);
    o[2] = (uint8_t)((p[2] * w + q[2] * wo) / 100);
}

int Mk8Tw::draw (uint8_t *fr, int fw, int fh, int x, int y, int md) {
    std::fill((uint32_t *)fr, (uint32_t *)fr + (size_t)fw * fh, G_BG);
    m_nt = 0;
    m_nk = 0;
    const int u0 = fdiv(x - T_W, U_DX), u1 = fdiv(x + fw + T_W, U_DX);
    for (int v = fdiv(y - T_H, U_DY); v <= fdiv(y + fh + T_H, U_DY); v++)
        for (int u = u0 + ((u0 + v) & 1); u <= u1; u += 2) {
            const int r = (v - u) / 2, c = (v + u) / 2;
            if (r < 0 || c < 0 || r >= m_h || c >= m_w) continue;
            m_nk += tile(fr, fw, fh, x, y, r, c, md);
            m_nt++;
        }
    return m_nt;
}

//================================================================================================================================
//=> - Mk8Tw: farm -
//================================================================================================================================

void Mk8Tw::fcol (int pr, int pc, int wx, int wy, int ter, uint8_t *o) const {
    const size_t b = ((size_t)fmd(wy + m_oy, X_H) * X_SW + fmd(wx + m_ox, X_W)) * 3;
    const uint8_t *nat = m_tb[ter] + b;
    o[0] = nat[0];
    o[1] = nat[1];
    o[2] = nat[2];
    if (m_fnb || m_fc.empty() || m_ff.empty() || pr < 1 || pc < 1 || pr > m_h || pc > m_w) return;
    const uint8_t k = m_ff[(size_t)pr * m_pw + pc];
    if (k < 1 || k > m_fnk) return;
    const int r = pr - 1, c = pc - 1, vr = (r * 17 + c * 3) % m_fnv;
    if (!fwet(r, c)) return;
    const int fx = wx - (c - r) * U_DX + m_fox, fy = wy - (c + r) * U_DY + m_foy;
    if (fx < 0 || fy < 0 || fx >= m_fcw || fy >= m_fch) return;
    const uint8_t *p = &m_fc[(((size_t)(k - 1) * m_fnv + vr) * m_fch + fy) * m_fcw * 4 + (size_t)fx * 4];
    const int a = p[3];
    if (!a) return;
    if (a >= 255) {
        o[0] = p[0];
        o[1] = p[1];
        o[2] = p[2];
        return;
    }
    const int ia = 255 - a;
    o[0] = (uint8_t)((o[0] * ia + p[0] * a + 127) / 255);
    o[1] = (uint8_t)((o[1] * ia + p[1] * a + 127) / 255);
    o[2] = (uint8_t)((o[2] * ia + p[2] * a + 127) / 255);
}

void Mk8Tw::fovr (int r, int c, int wx, int wy, uint8_t *o) const {
    if (m_fc.empty() || m_ff.empty() || r < 0 || c < 0 || r >= m_h || c >= m_w) return;
    const uint8_t k = m_ff[(size_t)(r + 1) * m_pw + c + 1];
    if (k < 1 || k > m_fnk || !fwet(r, c)) return;
    const int vr = (r * 17 + c * 3) % m_fnv;
    const int fx = wx - (c - r) * U_DX + m_fox, fy = wy - (c + r) * U_DY + m_foy;
    if (fx < 0 || fy < 0 || fx >= m_fcw || fy >= m_fch) return;
    const uint8_t *p = &m_fc[(((size_t)(k - 1) * m_fnv + vr) * m_fch + fy) * m_fcw * 4 + (size_t)fx * 4];
    const int a = p[3];
    if (!a) return;
    if (a >= 255) {
        o[0] = p[0];
        o[1] = p[1];
        o[2] = p[2];
        return;
    }
    const int ia = 255 - a;
    o[0] = (uint8_t)((o[0] * ia + p[0] * a + 127) / 255);
    o[1] = (uint8_t)((o[1] * ia + p[1] * a + 127) / 255);
    o[2] = (uint8_t)((o[2] * ia + p[2] * a + 127) / 255);
}

bool Mk8Tw::fwet (int r, int c) const {
    static const int DR[8] = {-1, -1, -1, 0, 0, 1, 1, 1}, DC[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
    for (int k = 0; k < 8; k++) {
        const int rr = r + DR[k], cc = c + DC[k];
        if (rr < 0 || cc < 0 || rr >= m_h || cc >= m_w) return true;
        if (ter_any_water(m_ti[(size_t)rr * m_w + cc])) return true;
    }
    return false;
}

void Mk8Tw::twho (int wx, int wy, int &r, int &c) const {
    const int a = fdiv(wx + U_DX, U_DX), b = fdiv(wy + U_DY, U_DY);
    int br = 0, bc = 0, bd = 0x7fffffff;
    for (int v = b - 2; v <= b + 2; v++)
        for (int u = a - 2; u <= a + 2; u++) {
            if ((u + v) & 1) continue;
            const int rr = (v - u) / 2, cc = (v + u) / 2;
            const int dx = wx - (cc - rr) * U_DX, dy = wy - (cc + rr) * U_DY;
            const int d = std::abs(dx) * U_DY + std::abs(dy) * U_DX;
            if (d < bd) {
                bd = d;
                br = rr;
                bc = cc;
            }
        }
    r = br;
    c = bc;
}

bool Mk8Tw::tilef (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, int md) const {
    const int u = c - r, v = c + r, wx = u * U_DX - U_DX, wy = v * U_DY - U_DY, fx = wx - x, fy = wy - y;
    if (fx >= fw || fy >= fh || fx + T_W <= 0 || fy + T_H <= 0) return false;
    const size_t p = (size_t)(r + 1) * m_pw + c + 1;
    const size_t jn[4] = {p - 1, p + m_pw - 1, p, p + m_pw};
    static const int DR[4] = {0, -1, 0, -1}, DC[4] = {0, 0, 1, 1};
    const uint8_t *tp = m_tp.data();
    const Px *pg[4];
    int pr[4][4], pc[4][4], td[4][4];
    bool bl = false;
    for (int k = 0; k < 4; k++) {
        const size_t j = jn[k];
        const int g = m_jt[j], jr = (int)(j / m_pw), jc = (int)(j % m_pw);
        pg[k] = g ? m_pg[g - 1].data() : nullptr;
        bl = bl || g;
        for (int q = 0; q < 4; q++) {
            pr[k][q] = jr + DR[q];
            pc[k][q] = jc + DC[q];
            td[k][q] = tp[j + (q == 1 ? -m_pw : q == 2 ? 1 : q == 3 ? -m_pw + 1 : 0)];
        }
    }
    const int ter0 = m_ti[(size_t)r * m_w + c];
    for (int ty = 0; ty < T_H; ty++) {
        const int py = fy + ty;
        if (py < 0 || py >= fh) continue;
        uint8_t *row = fr + (size_t)py * fw * 4;
        for (int si = m_so[ty]; si < m_so[ty + 1]; si++) {
            const Sg &sg = m_sg[si];
            const int xa = std::max((int)sg.m_x, -fx), xb = std::min(sg.m_x + sg.m_n, fw - fx);
            if (xa >= xb) continue;
            uint8_t *o = row + (size_t)(fx + xa) * 4;
            const Px *e = pg[sg.m_q];
            if (!e) {
                for (int tx = xa; tx < xb; tx++, o += 4) {
                    uint8_t a[3];
                    fcol(r + 1, c + 1, wx + tx, wy + ty, ter0, a);
                    o[0] = a[0];
                    o[1] = a[1];
                    o[2] = a[2];
                    if (m_fnb) fovr(r, c, wx + tx, wy + ty, o);
                }
                continue;
            }
            e += sg.m_i + xa - sg.m_x;
            if (md) {
                for (int tx = xa; tx < xb; tx++, o += 4, e++) {
                    const uint8_t *a = G_LC[e->m_o], *q = G_LC[e->m_p];
                    const int w = e->m_w, wo = 100 - w, g = e->m_w < 100 ? 255 * (w - 30) / 70 : -1;
                    for (int i = 0; i < 3; i++)
                        o[i] = (uint8_t)(md == 1 ? (a[i] * w + q[i] * wo) / 100 : g >= 0 ? std::max(0, g) : a[i] / 3);
                }
                continue;
            }
            for (int tx = xa; tx < xb; tx++, o += 4, e++) {
                uint8_t a[3], b[3];
                const int qo = e->m_o, qp = e->m_p;
                if (qo == L_SD) fcol(0, 0, wx + tx, wy + ty, TER_DESERT, a);
                else if (ter_any_water(td[sg.m_q][qo]))
                    fcol(pr[sg.m_q][qo], pc[sg.m_q][qo], wx + tx, wy + ty, td[sg.m_q][qo], a);
                else fcol(r + 1, c + 1, wx + tx, wy + ty, td[sg.m_q][qo], a);
                if (e->m_w >= 100) {
                    o[0] = a[0];
                    o[1] = a[1];
                    o[2] = a[2];
                    if (m_fnb && e->m_w >= m_flm && qo != L_SD && !ter_any_water(td[sg.m_q][qo]))
                        fovr(r, c, wx + tx, wy + ty, o);
                    continue;
                }
                const int d = e->m_d;
                const int oy = d >= 0 ? (d + X_SW / 2) / X_SW : -((-d + X_SW / 2) / X_SW), ox = d - oy * X_SW;
                if (qp == L_SD) fcol(0, 0, wx + tx + ox, wy + ty + oy, TER_DESERT, b);
                else if (ter_any_water(td[sg.m_q][qp]))
                    fcol(pr[sg.m_q][qp], pc[sg.m_q][qp], wx + tx + ox, wy + ty + oy, td[sg.m_q][qp], b);
                else {
                    int rr = r, cc = c;
                    twho(wx + tx + ox, wy + ty + oy, rr, cc);
                    fcol(rr + 1, cc + 1, wx + tx + ox, wy + ty + oy, td[sg.m_q][qp], b);
                }
                const int w = e->m_w, wo = 100 - w;
                o[0] = (uint8_t)((a[0] * w + b[0] * wo) / 100);
                o[1] = (uint8_t)((a[1] * w + b[1] * wo) / 100);
                o[2] = (uint8_t)((a[2] * w + b[2] * wo) / 100);
                if (m_fnb && w >= m_flm && qo != L_SD && !ter_any_water(td[sg.m_q][qo])) fovr(r, c, wx + tx, wy + ty, o);
            }
        }
    }
    return bl;
}

void Mk8Tw::pxf (int x, int y, uint8_t *o) const {
    const int a = 2 * fdiv(x + 2 * y, 2 * U_DX) + 1, d = 2 * fdiv(x - 2 * y, 2 * U_DX) + 1, u = (a + d) / 2, v = (a - d) / 2;
    const int r = (v - u + 1) / 2, c = (v + u - 1) / 2;
    int t[4];
    const Px *pg = nullptr;
    size_t j = 0;
    if (r >= 0 && c >= -1 && r <= m_h && c < m_w) {
        j = (size_t)(r + 1) * m_pw + c + 1;
        t[0] = m_tp[j];
        t[1] = m_tp[j - m_pw];
        t[2] = m_tp[j + 1];
        t[3] = m_tp[j - m_pw + 1];
        if (m_jt[j]) pg = m_pg[m_jt[j] - 1].data();
    } else
        pg = jun(u, v, t);
    uint8_t col[3];
    auto take = [&](int q, int wx, int wy, uint8_t *dst) {
        if (q == L_SD) fcol(0, 0, wx, wy, TER_DESERT, dst);
        else if (q < 4 && ter_any_water(t[q])) {
            if (j) {
                static const int DR[4] = {0, -1, 0, -1}, DC[4] = {0, 0, 1, 1};
                fcol((int)(j / m_pw) + DR[q], (int)(j % m_pw) + DC[q], wx, wy, t[q], dst);
            } else {
                const int uu[4] = {u - 1, u, u, u + 1}, vv[4] = {v, v - 1, v + 1, v};
                const int rr = (vv[q] - uu[q]) / 2, cc = (vv[q] + uu[q]) / 2;
                fcol(rr + 1, cc + 1, wx, wy, t[q], dst);
            }
        } else {
            int rr = 0, cc = 0;
            twho(wx, wy, rr, cc);
            fcol(rr + 1, cc + 1, wx, wy, q < 4 ? t[q] : TER_DESERT, dst);
        }
    };
    if (!pg) {
        take(0, x, y, col);
        memcpy(o, col, 3);
        if (m_fnb) {
            int rr = 0, cc = 0;
            twho(x, y, rr, cc);
            fovr(rr, cc, x, y, o);
        }
        return;
    }
    const int jy = std::max(0, std::min(T_H - 1, y - v * U_DY + U_DY));
    const int jx = std::max((int)m_rn[jy * 2], std::min(m_rn[jy * 2 + 1] - 1, x - u * U_DX + U_DX));
    const Px &e = pg[m_ro[jy] + jx - m_rn[jy * 2]];
    take(e.m_o, x, y, col);
    if (e.m_w >= 100) {
        memcpy(o, col, 3);
        if (m_fnb && e.m_w >= m_flm && e.m_o != L_SD && !ter_any_water(t[e.m_o])) {
            int rr = 0, cc = 0;
            twho(x, y, rr, cc);
            fovr(rr, cc, x, y, o);
        }
        return;
    }
    uint8_t oth[3];
    const int dd = e.m_d;
    const int oy = dd >= 0 ? (dd + X_SW / 2) / X_SW : -((-dd + X_SW / 2) / X_SW), ox = dd - oy * X_SW;
    take(e.m_p, x + ox, y + oy, oth);
    const int w = e.m_w, wo = 100 - w;
    o[0] = (uint8_t)((col[0] * w + oth[0] * wo) / 100);
    o[1] = (uint8_t)((col[1] * w + oth[1] * wo) / 100);
    o[2] = (uint8_t)((col[2] * w + oth[2] * wo) / 100);
    if (m_fnb && w >= m_flm && e.m_o != L_SD && !ter_any_water(t[e.m_o])) {
        int rr = 0, cc = 0;
        twho(x, y, rr, cc);
        fovr(rr, cc, x, y, o);
    }
}

int Mk8Tw::drawf (uint8_t *fr, int fw, int fh, int x, int y, int md) {
    std::fill((uint32_t *)fr, (uint32_t *)fr + (size_t)fw * fh, G_BG);
    m_nt = 0;
    m_nk = 0;
    const int u0 = fdiv(x - T_W, U_DX), u1 = fdiv(x + fw + T_W, U_DX);
    for (int v = fdiv(y - T_H, U_DY); v <= fdiv(y + fh + T_H, U_DY); v++)
        for (int u = u0 + ((u0 + v) & 1); u <= u1; u += 2) {
            const int r = (v - u) / 2, c = (v + u) / 2;
            if (r < 0 || c < 0 || r >= m_h || c >= m_w) continue;
            m_nk += tilef(fr, fw, fh, x, y, r, c, md);
            m_nt++;
        }
    return m_nt;
}
//================================================================================================================================
//=> - End of file -
//================================================================================================================================
