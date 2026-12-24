//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <algorithm> 
#include <cmath>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>

#include "art_noise.h"

static const char G_TEX_MAGIC[4] = {'A', 'R', 'T', 'T'};
static const int G_ENT = 4;
static const float G_HQ = 1.0f / 32.0f;
static const unsigned G_HM = 0xfff;
static const int G_GX = 12, G_GY = 18, G_FL = 24, G_W = 29;
static const float G_GMAX = 40.0f;
static const int G_GK = 31;
struct Col {
    const uint8_t *e;
    int y0, y1, sd;
};

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

static inline unsigned rd16 (const uint8_t *p) {
    return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static inline uint32_t rd32 (const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return v;
}

static inline int d255 (int v) {
    return (v + 1 + (v >> 8)) >> 8;
}

static inline uint32_t mix4 (const uint32_t *q, bool face) {
    const uint32_t m = ~((1u << 0) | (1u << G_GX) | (1u << G_GY) | (1u << G_FL) | (1u << G_W));
    const uint32_t a = (q[0] & q[1]) + (((q[0] ^ q[1]) & m) >> 1), b = (q[2] & q[3]) + (((q[2] ^ q[3]) & m) >> 1);
    const uint32_t v = (a | b) - (((a ^ b) & m) >> 1);
    return face ? v : (v & ~(~0u << G_FL)) | (q[0] & (~0u << G_FL));
}

static inline int modp (int v, int n) {
    v %= n;
    return v < 0 ? v + n : v;
}

static inline int wrap (int v, int n) {
    while (v >= n) v -= n;
    while (v < 0) v += n;
    return v;
}

static bool slurp (const std::string &path, std::vector<uint8_t> &out) {
    std::ifstream f (path, std::ios::binary);
    if (!f) return false;
    f.seekg(0, std::ios::end);
    std::streamoff n = f.tellg();
    if (n < 0) return false;
    f.seekg(0, std::ios::beg);
    out.resize((size_t)n);
    return n == 0 || (bool)f.read((char *)out.data(), n);
}

static std::map<std::string, std::string> read_cfg (const std::string &path) {
    std::map<std::string, std::string> d;
    std::ifstream f (path);
    std::string line;
    while (std::getline(f, line)) {
        size_t k = line.find("==");
        if (k != std::string::npos) d[line.substr(0, k)] = line.substr(k + 2);
    }
    return d;
}

static std::vector<std::string> split (const std::string &s, char sep) {
    std::vector<std::string> out;
    std::stringstream ss (s);
    std::string t;
    while (std::getline(ss, t, sep))
        if (!t.empty()) out.push_back(t);
    return out;
}

static double ramp (double d, double lo, double hi) {
    if (hi <= lo) return d > lo ? 1.0 : 0.0;
    double t = (d - lo) / (hi - lo);
    return t < 0.0 ? 0.0 : (t > 1.0 ? 1.0 : t);
}

static inline void col_of (const uint8_t *b, const uint32_t *g, int x, Col &c) {
    if (!b) {
        c.e = nullptr;
        c.y0 = c.y1 = 0;
        c.sd = G_ENT;
        return;
    }
    const int cw = (int)rd16(b);
    const uint8_t *st = b + 8;
    const uint8_t *y0s = st + (cw + 1) * 2;
    c.y0 = y0s[x];
    if (g) {
        c.y1 = c.y0 + y0s[cw + x];
        c.e = (const uint8_t *)(g + (size_t)c.y0 * cw + x);
        c.sd = cw * 4;
        return;
    }
    const unsigned a = rd16(st + x * 2), e = rd16(st + x * 2 + 2);
    c.e = y0s + cw + (size_t)a * G_ENT;
    c.y1 = c.y0 + (int)(e - a);
    c.sd = G_ENT;
}

static inline uint32_t ent_at (const Col &c, int y) {
    if (y < c.y0 || y >= c.y1) return ArtSet::A_HOLE;
    return rd32(c.e + (size_t)(y - c.y0) * c.sd);
}

//================================================================================================================================
//=> - ArtTex -
//================================================================================================================================

bool ArtTex::load (const std::string &path) {
    std::vector<uint8_t> raw;
    m_w = m_h = 0;
    m_px.clear();
    if (!slurp(path, raw) || raw.size() < (size_t)N_HDR || memcmp(raw.data(), G_TEX_MAGIC, 4) != 0) return false;
    int w = (int)rd16(raw.data() + 4), h = (int)rd16(raw.data() + 6);
    if (w < 1 || h < 1 || raw.size() != (size_t)N_HDR + (size_t)w * (size_t)h * 3) return false;
    m_px.assign(raw.begin() + N_HDR, raw.end());
    m_w = w;
    m_h = h;
    return true;
}

void ArtTex::set (int w, int h, const uint8_t *rgb) {
    m_w = w > 0 && h > 0 && rgb ? w : 0;
    m_h = m_w ? h : 0;
    m_px.assign(rgb, rgb + (size_t)m_w * (size_t)m_h * 3);
}

bool ArtTex::fit (int w, int h) {
    if (!ok() || (w == m_w && h == m_h)) return true;
    std::vector<uint8_t> out ((size_t)w * (size_t)h * 3);
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++)
            memcpy(&out[((size_t)y * w + x) * 3], &m_px[((size_t)(y % m_h) * m_w + x % m_w) * 3], 3);
    bool exact = w % m_w == 0 && h % m_h == 0;
    m_px.swap(out);
    m_w = w;
    m_h = h;
    return exact;
}

void ArtTex::lift () {
    for (uint8_t &v : m_px)
        if (!v) v = 1;
}

//================================================================================================================================
//=> - ArtSheet -
//================================================================================================================================

bool ArtSheet::load (const std::string &path, const char *mg) {
    std::vector<uint8_t> raw;
    if (!slurp(path, raw) || raw.size() < (size_t)N_HDR || memcmp(raw.data(), mg, 4) != 0) return false;
    const uint8_t *h = raw.data() + 4;
    if ((int)rd16(h) != VERSION) return false;
    m_rows = (int)rd16(h + 2);
    m_cols = (int)rd16(h + 4);
    m_cw = (int)rd16(h + 6);
    m_oh = (int)rd16(h + 8);
    m_hd = (int)rd16(h + 10);
    size_t k = (size_t)m_rows * (size_t)m_cols + 1, base = (size_t)N_HDR + k * 4;
    if (raw.size() < base) return false;
    m_off.resize(k);
    for (size_t i = 0; i < k; i++) m_off[i] = rd32(raw.data() + N_HDR + i * 4);
    m_data.assign(raw.begin() + base, raw.end());
    return m_off.back() <= m_data.size();
}

const uint8_t *ArtSheet::cell (int row, int col) const {
    if (row < 0 || col < 0 || row >= m_rows || col >= m_cols) return nullptr;
    size_t i = (size_t)row * (size_t)m_cols + (size_t)col;
    return m_off[i + 1] > m_off[i] ? m_data.data() + m_off[i] : nullptr;
}

int ArtSheet::npx (int row, int col) const {
    const uint8_t *b = cell(row, col);
    return b ? (int)rd32(b + 4) : 0;
}

//================================================================================================================================
//=> - ArtSet -
//================================================================================================================================

bool ArtSet::fail (const std::string &e) {
    m_err = e;
    return false;
}

bool ArtSet::load (const std::string &dir) {
    std::map<std::string, std::string> d = read_cfg(dir + "/art.cfg");
    if (d.find("sheets") == d.end()) return fail(dir + "/art.cfg: no sheets");
    if (!m_land.load(dir + "/tex_land.rgb")) return fail(dir + "/tex_land.rgb");
    if (!d["face_tex"].empty()) {
        if (!m_face.load(dir + "/tex_face.rgb")) return fail(dir + "/tex_face.rgb");
        m_face.fit(m_land.w(), m_land.h());
        m_face.lift();
    }
    if (m_snow.load(dir + "/tex_snow.rgb")) m_snow.fit(m_land.w(), m_land.h());
    std::vector<std::string> fc = split(d["fcol"], ',');
    for (int k = 0; k < 3 && k < (int)fc.size(); k++) m_fcol[k] = (uint8_t)std::stoi(fc[k]);
    blend(std::stoi(d["b0"]), std::stoi(d["b1"]), std::stoi(d["s0"]), std::stoi(d["s1"]));
    std::vector<std::string> lt = split(d["light"], ',');
    if (lt.size() == 3) {
        float v[3] = {std::stof(lt[0]), std::stof(lt[1]), std::stof(lt[2])};
        float n = std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
        for (int k = 0; k < 3 && n > 1e-12f; k++) m_lt[k] = v[k] / n;
    }
    m_amb = d["amb"].empty() ? 0.0f : std::stof(d["amb"]);
    const float ga = std::atan(G_GMAX);
    for (int k = 0; k < A_NG; k++) m_gt[k] = std::tan((float)std::max(k - G_GK - 1, -G_GK) * ga / G_GK);
    m_mode = d["mode"] == "max" ? 1 : 0;
    m_names = split(d["sheets"], ',');
    m_sh.assign(m_names.size() * N_LAY, ArtSheet());
    m_ft.assign(m_names.size() * N_LAY, ArtSheet());
    m_fc.assign(m_names.size() * N_LAY, ArtSheet());
    bool ft = true, fk = true;
    for (size_t i = 0; i < m_names.size(); i++) {
        std::string p = dir + "/" + m_names[i];
        if (!m_sh[i * N_LAY].load(p + "/mtn.span")) return fail(p + "/mtn.span");
        if (!m_sh[i * N_LAY + 1].load(p + "/hill.span")) return fail(p + "/hill.span");
        ft = ft && m_ft[i * N_LAY].load(p + "/mtn.foot", "ARTQ") && m_ft[i * N_LAY + 1].load(p + "/hill.foot", "ARTQ");
        fk = fk && m_fc[i * N_LAY].load(p + "/mtn.fck", "ARTC") && m_fc[i * N_LAY + 1].load(p + "/hill.fck", "ARTC");
    }
    if (!ft) m_ft.clear();
    if (!ft || !fk) m_fc.clear();
    m_ck = false;
    m_err.clear();
    return true;
}

void ArtSet::ink (uint8_t *o, const uint8_t *g, size_t i, unsigned bl, int s) const {
    int R = g[0], G = g[1], B = g[2];
    if (bl) {
        const int wf = m_lf[bl];
        if (wf) {
            const uint8_t *q = m_face.ok() ? m_face.px() + i : m_fcol;
            R += ((q[0] - R) * wf) >> 8;
            G += ((q[1] - G) * wf) >> 8;
            B += ((q[2] - B) * wf) >> 8;
        }
        const int ws = m_snow.ok() ? m_ls[bl] : 0;
        if (ws) {
            const uint8_t *q = m_snow.px() + i;
            R += ((q[0] - R) * ws) >> 8;
            G += ((q[1] - G) * ws) >> 8;
            B += ((q[2] - B) * ws) >> 8;
        }
    }
    o[0] = (uint8_t)d255(R * s + 127);
    o[1] = (uint8_t)d255(G * s + 127);
    o[2] = (uint8_t)d255(B * s + 127);
    o[3] = 255;
}

void ArtSet::blend (int b0, int b1, int s0, int s1) {
    for (int i = 0; i < N_LUT; i++) {
        m_lf[i] = (uint16_t)std::lrint(ramp(i - 1.0, b0, b1) * 256.0);
        m_ls[i] = (uint16_t)std::lrint(ramp(i - 1.0, s0, s1) * 256.0);
    }
    m_lf[0] = m_ls[0] = 0;
}

int ArtSet::find (const std::string &name) const {
    for (size_t i = 0; i < m_names.size(); i++)
        if (m_names[i] == name) return (int)i;
    return -1;
}

void ArtSet::ck (bool on) {
    m_ck = on && cks();
    m_pc.clear();
}

const uint8_t *ArtSet::fcell (int si, int lay, int row, int col, const uint32_t *&g) const {
    g = nullptr;
    if (si < 0 || si >= count()) return nullptr;
    if (!m_ck) return foot(si, lay).cell(row, col);
    const uint8_t *b = m_fc[si * N_LAY + lay].cell(row, col);
    if (b) g = unck(b, lay);
    return b;
}

const uint32_t *ArtSet::unck (const uint8_t *b, int lay) const {
    const int cw = (int)rd16(b), ch = (int)rd16(b + 2);
    const uint8_t *st = b + 8, *y0s = st + (cw + 1) * 2, *ls = y0s + cw, *ent = ls + cw;
    std::vector<uint32_t> &u = m_ug[lay];
    if (u.size() < (size_t)cw * (size_t)ch) u.resize((size_t)cw * (size_t)ch);
    uint32_t *g = u.data();
    for (int x = 0; x < cw; x++) {
        const int a = y0s[x], e = a + ls[x];
        const uint8_t *p = ent + (size_t)rd16(st + x * 2) * G_ENT;
        for (int y = a + ((x + a) & 1); y < e; y += 2, p += G_ENT) g[y * cw + x] = rd32(p);
    }
    for (int x = 0; x < cw; x++) {
        const int a = y0s[x], e = a + ls[x], y1 = a + ((x + a) & 1);
        const uint8_t *p = ent + ((size_t)rd16(st + x * 2) + (size_t)std::max(0, (e - y1 + 1) >> 1)) * G_ENT;
        const bool in = x > 0 && x < cw - 1;
        const int ia = in ? std::max({a + 1, (int)y0s[x - 1], (int)y0s[x + 1]}) : ch;
        const int ib = in ? std::min({e - 1, y0s[x - 1] + ls[x - 1], y0s[x + 1] + ls[x + 1]}) : 0;
        for (int y = a + ((x + a + 1) & 1); y < e; y += 2) {
            const uint32_t *c = g + y * cw + x;
            if (y >= ia && y < ib && c[-cw] != A_HOLE && c[cw] != A_HOLE && c[-1] != A_HOLE && c[1] != A_HOLE) {
                const uint32_t q[4] = {c[-cw], c[cw], c[-1], c[1]};
                g[y * cw + x] = mix4(q, lay == 0);
            } else {
                g[y * cw + x] = rd32(p);
                p += G_ENT;
            }
        }
    }
    return g;
}

int ArtSet::put (const ArtSheet &s, int row, int col, uint8_t *fr, int fw, int fh, int x, int y, int r, int c) const {
    const uint8_t *b = s.cell(row, col);
    if (!b || !fr || !m_land.ok()) return 0;
    const int oh = (int)rd16(b), cw = (int)rd16(b + 2);
    if (x >= 0 && y >= 0 && x + cw <= fw && y + oh <= fh) return run<false>(b, s.hd(), fr, fw, fh, x, y, r, c);
    if (x >= fw || y >= fh || x + cw <= 0 || y + oh <= 0) return 0;
    return run<true>(b, s.hd(), fr, fw, fh, x, y, r, c);
}

template <bool CLIP>
int ArtSet::run (const uint8_t *b, int hd, uint8_t *fr, int fw, int fh, int x0, int y0, int r, int c) const {
    const int oh = (int)rd16(b);
    const uint8_t *off = b + 8;
    const uint8_t *ent = off + (oh + 1) * 2;
    const int tw = m_land.w(), th = m_land.h();
    const int sx0 = 100 * c - 135, sy0 = 50 * r - 6;
    const uint8_t *ld = lt();
    int n = 0;
    for (int y = 0; y < oh; y++) {
        const unsigned a = rd16(off + y * 2), e1 = rd16(off + y * 2 + 2);
        const int fy = y0 + y;
        if (a == e1 || (CLIP && (fy < 0 || fy >= fh))) continue;
        uint8_t *row = fr + (size_t)fy * (size_t)fw * 4;
        const int bx = modp(sx0 + 2 * (y - hd), tw);
        const int by = modp(sy0 + y - hd, th);
        int x = -1;
        for (unsigned e = a; e < e1; e++) {
            const uint8_t *p = ent + (size_t)e * 4;
            x += p[0];
            const int fx = x0 + x;
            if (CLIP && (fx < 0 || fx >= fw)) continue;
            const int tx = wrap(bx + x + 2 * p[1], tw);
            const int ty = wrap(by + p[1] - ((x + 1) >> 1), th);
            const size_t i = ((size_t)ty * (size_t)tw + (size_t)tx) * 3;
            ink(row + (size_t)fx * 4, m_gp ? gpx(fx, fy + p[1]) : ld + i, i, p[3], p[2]);
            n++;
        }
    }
    return n;
}

template <class F>
bool ArtSet::lift (const uint8_t *mb, const uint8_t *hb, const uint32_t *mg, const uint32_t *hg, int xa, int xb,
    F &out) const {
    if (!mb) return false;
    const int cw = (int)rd16(mb), ch = (int)rd16(mb + 2);
    if (ch + A_HOFF >= A_ROWS || ch > 255 || (hb && ((int)rd16(hb) != cw || (int)rd16(hb + 2) != ch))) return false;
    const float ys = (float)cw / (float)ch, l2 = m_lt[2] > 1e-6f ? m_lt[2] : 1e-6f;
    int zb[A_ROWS], tt[A_ROWS];
    uint8_t ra[A_ROWS], rb[A_ROWS];
    int sy[256], s8[256], b8[256];
    uint32_t mp[256], hp[256];
    auto gq = [&](uint32_t p, int k) { return p == A_HOLE ? 0.0f : m_gt[(p >> k) & (A_NG - 1)]; };
    auto hq = [](uint32_t p) { return p == A_HOLE ? 0 : (int)(p & G_HM); };
    for (int k = 0; k < A_ROWS; k++) zb[k] = -1;
    for (int x = std::max(xa, 0); x < std::min(xb, cw); x++) {
        Col mc, hc;
        col_of(mb, mg, x, mc);
        col_of(hb, hg, x, hc);
        int ya = mc.y1 > mc.y0 ? mc.y0 : ch, yb = mc.y1 > mc.y0 ? mc.y1 : 0;
        if (hc.y1 > hc.y0) {
            ya = std::min(ya, hc.y0);
            yb = std::max(yb, hc.y1);
        }
        if (ya >= yb) continue;
        int lo = A_ROWS, hi = -1;
        for (int y = ya; y < yb; y++) {
            mp[y] = ent_at(mc, y);
            hp[y] = ent_at(hc, y);
            s8[y] = b8[y] = -1;
            if (mp[y] == A_HOLE && hp[y] == A_HOLE) {
                sy[y] = -1;
                continue;
            }
            const int ly = y - ((hq(mp[y]) + hq(hp[y]) + 16) >> 5) + A_HOFF;
            sy[y] = ly;
            if (ly < 0) continue;
            lo = std::min(lo, ly);
            hi = std::max(hi, ly);
            if (y * 256 >= zb[ly]) {
                zb[ly] = y * 256;
                ra[ly] = rb[ly] = (uint8_t)y;
                tt[ly] = 0;
            }
        }
        for (int y = ya + 1; y < yb; y++) {
            if (sy[y - 1] < 0 || sy[y] < 0) continue;
            int ly0 = sy[y - 1], ly1 = sy[y], a = y - 1, b = y;
            if (ly1 < ly0) {
                std::swap(ly0, ly1);
                std::swap(a, b);
            }
            if (ly1 - ly0 < 2) continue;
            const int inv = (65536 + (ly1 - ly0) / 2) / (ly1 - ly0);
            for (int ly = ly0 + 1; ly < ly1; ly++) {
                const int t = ((ly - ly0) * inv + 128) >> 8;
                const int f = a * 256 + (b - a) * t;
                if (f < zb[ly]) continue;
                zb[ly] = f;
                ra[ly] = (uint8_t)a;
                rb[ly] = (uint8_t)b;
                tt[ly] = t;
            }
        }
        for (int ly = lo; ly <= hi; ly++) {
            if (zb[ly] < 0) continue;
            zb[ly] = -1;
            int s = 0, bl = 0, row = ra[ly];
            for (int k = 0; k < 2; k++) {
                const int y = k ? rb[ly] : ra[ly];
                if (s8[y] < 0) {
                    const uint32_t m = mp[y], h = hp[y];
                    const float gx = gq(m, G_GX) + gq(h, G_GX), gy = gq(m, G_GY) + gq(h, G_GY);
                    const float nx = -gx * ys, ny = -gy;
                    float ndl = (nx * m_lt[0] + ny * m_lt[1] + ys * m_lt[2]) / std::sqrt(nx * nx + ny * ny + ys * ys);
                    float lit = m_amb + (1.0f - m_amb) * (ndl > 0.0f ? ndl : 0.0f) / l2;
                    if (m != A_HOLE) {
                        const float w = (float)(m >> G_W) * (1.0f / 7.0f);
                        lit += w * ((float)((m >> G_FL) & 31) * (1.0f / 31.0f) - lit);
                    }
                    s8[y] = (int)((lit < 0.0f ? 0.0f : (lit > 1.0f ? 1.0f : lit)) * 255.0f + 0.5f);
                    float d = -1.0f;
                    if (hq(m) > 0) {
                        d = (float)hq(m) * G_HQ - (m_mode == 1 ? (float)hq(h) * G_HQ : 0.0f);
                        if (d < 0.0f) d = 0.0f;
                    }
                    b8[y] = d < 0.0f ? 0 : (d > 253.5f ? 255 : 1 + (int)(d + 0.5f));
                }
            }
            const int t = tt[ly];
            if (t > 0) {
                const int a = ra[ly], b = rb[ly];
                s = s8[a] + (((s8[b] - s8[a]) * t + 128) >> 8);
                bl = b8[a] + (((b8[b] - b8[a]) * t + 128) >> 8);
                row = a + (((b - a) * t + 128) >> 8);
            } else {
                s = s8[row];
                bl = b8[row];
            }
            out(x, ly, s, bl, row);
        }
    }
    return true;
}

int ArtSet::add (int ms, int mrow, int mcol, int hs, int hrow, int hcol, uint8_t *fr, int fw, int fh, int x0, int y0,
    int r, int c) const {
    if (!feet() || !fr || !m_land.ok() || ms < 0 || ms >= count()) return 0;
    const uint32_t *mg, *hg;
    const uint8_t *mb = fcell(ms, 0, mrow, mcol, mg);
    const uint8_t *hb = fcell(hs, 1, hrow, hcol, hg);
    if (!mb) return 0;
    const int cw = (int)rd16(mb), ch = (int)rd16(mb + 2);
    if (x0 >= fw || x0 + cw <= 0 || y0 - A_HOFF >= fh || y0 + ch <= 0) return 0;
    const int tw = m_land.w(), th = m_land.h();
    const int sx0 = 100 * c - 135, sy0 = 50 * r - 6;
    const uint8_t *ld = lt();
    int n = 0, cx = -1, bx = 0, by = 0;
    auto out = [&](int x, int ly, int s, int bl, int row) {
        const int fy = y0 + ly - A_HOFF;
        if (fy < 0 || fy >= fh) return;
        if (x != cx) {
            cx = x;
            bx = modp(sx0 + x, tw);
            by = modp(sy0 - ((x + 1) >> 1), th);
        }
        const int tx = wrap(bx + 2 * row, tw);
        const int ty = wrap(by + row, th);
        const size_t i = ((size_t)ty * (size_t)tw + (size_t)tx) * 3;
        const uint8_t *g = m_gp ? gpx(x0 + x, y0 + row) : ld + i;
        ink(fr + ((size_t)fy * (size_t)fw + (size_t)(x0 + x)) * 4, g, i, (unsigned)bl, s);
        n++;
    };
    lift(mb, hb, mg, hg, -x0, fw - x0, out);
    return n;
}

const ArtPair *ArtSet::pair (int ms, int mrow, int mcol, int hs, int hrow, int hcol) const {
    if (!feet() || ms < 0 || ms >= count()) return nullptr;
    const uint64_t key = ((uint64_t)ms << 56) | ((uint64_t)(mrow & 0xfff) << 44) | ((uint64_t)(mcol & 0xff) << 36) |
        ((uint64_t)((hs + 1) & 0xff) << 28) | ((uint64_t)(hrow & 0xfff) << 16) | (uint64_t)(hcol & 0xffff);
    auto it = m_pc.find(key);
    if (it != m_pc.end()) return &it->second;
    const uint32_t *mg, *hg;
    const uint8_t *mb = fcell(ms, 0, mrow, mcol, mg);
    const uint8_t *hb = fcell(hs, 1, hrow, hcol, hg);
    if (!mb) return nullptr;
    const int cw = (int)rd16(mb);
    struct Px {
        uint16_t ly;
        uint8_t x, s, bl, dz;
    };
    std::vector<Px> px;
    px.reserve(8192);
    int lo = A_ROWS, hi = -1;
    auto out = [&](int x, int ly, int s, int bl, int row) {
        const int dz = row - ly + A_HOFF;
        px.push_back(Px{(uint16_t)ly, (uint8_t)x, (uint8_t)s, (uint8_t)bl, (uint8_t)(dz < 0 ? 0 : (dz > 255 ? 255 : dz))});
        lo = std::min(lo, ly);
        hi = std::max(hi, ly);
    };
    if (!lift(mb, hb, mg, hg, 0, cw, out)) return nullptr;
    ArtPair &p = m_pc[key];
    if (px.empty() || px.size() > 65535) return &p;
    const int oh = hi - lo + 1;
    p.m_hd = A_HOFF - lo;
    p.m_blob.assign(8 + (size_t)(oh + 1) * 2 + px.size() * 4, 0);
    uint8_t *b = p.m_blob.data();
    auto w16 = [](uint8_t *q, unsigned v) {
        q[0] = (uint8_t)(v & 255u);
        q[1] = (uint8_t)(v >> 8);
    };
    w16(b, (unsigned)oh);
    w16(b + 2, (unsigned)cw);
    w16(b + 4, (unsigned)(px.size() & 0xffff));
    w16(b + 6, (unsigned)(px.size() >> 16));
    uint8_t *off = b + 8, *ent = off + (oh + 1) * 2;
    std::vector<int> at (oh + 1, 0), prev (oh, -1);
    for (const Px &v : px) at[v.ly - lo + 1]++;
    for (int y = 0; y < oh; y++) at[y + 1] += at[y];
    for (int y = 0; y <= oh; y++) w16(off + y * 2, (unsigned)at[y]);
    for (const Px &v : px) {
        const int y = v.ly - lo;
        uint8_t *q = ent + (size_t)at[y]++ * 4;
        q[0] = (uint8_t)(v.x - prev[y]);
        q[1] = v.dz;
        q[2] = v.s;
        q[3] = v.bl;
        prev[y] = v.x;
    }
    return &p;
}

int ArtSet::fuse (int ms, int mrow, int mcol, int hs, int hrow, int hcol, uint8_t *fr, int fw, int fh, int x, int y,
    int r, int c) const {
    const ArtPair *p = pair(ms, mrow, mcol, hs, hrow, hcol);
    if (!p || p->m_blob.empty() || !fr || !m_land.ok()) return 0;
    const uint8_t *b = p->m_blob.data();
    const int oh = (int)rd16(b), cw = (int)rd16(b + 2), y0 = y - p->m_hd;
    if (x >= 0 && y0 >= 0 && x + cw <= fw && y0 + oh <= fh) return run<false>(b, p->m_hd, fr, fw, fh, x, y0, r, c);
    if (x >= fw || y0 >= fh || x + cw <= 0 || y0 + oh <= 0) return 0;
    return run<true>(b, p->m_hd, fr, fw, fh, x, y0, r, c);
}

void ArtSet::gnd (const uint8_t *px, int w, int h) const {
    m_gp = w > 0 && h > 0 ? px : nullptr;
    m_gw = w;
    m_gh = h;
}

int ArtSet::lands (int w, int h, const uint8_t *rgb) {
    if (!m_land.ok()) return -1;
    ArtTex t;
    t.set(w, h, rgb);
    if (!t.ok()) return -1;
    t.fit(m_land.w(), m_land.h());
    m_lv.push_back(std::move(t));
    return (int)m_lv.size();
}

size_t ArtSet::pair_bytes () const {
    size_t n = 0;
    for (const auto &kv : m_pc) n += kv.second.m_blob.size();
    return n;
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
