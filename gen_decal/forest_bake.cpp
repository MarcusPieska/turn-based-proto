//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <algorithm>
#include <cmath>
#include <cstring>
#include <vector>

#include "forest_bake.h"

//================================================================================================================================
//=> - Random -
//================================================================================================================================

void ForestBake::init_gen (uint32_t s) {
    m_mt[0] = s;
    for (int i = 1; i < N_MT; i++)
        m_mt[i] = 1812433253u * (m_mt[i - 1] ^ (m_mt[i - 1] >> 30)) + (uint32_t) i;
    m_ix = N_MT;
}

void ForestBake::init_arr (const uint32_t *key, int n) {
    init_gen (19650218u);
    int i = 1, j = 0, k = N_MT > n ? N_MT : n;
    for (; k; k--) {
        m_mt[i] = (m_mt[i] ^ ((m_mt[i - 1] ^ (m_mt[i - 1] >> 30)) * 1664525u)) + key[j] + (uint32_t) j;
        i++;
        j++;
        if (i >= N_MT) {
            m_mt[0] = m_mt[N_MT - 1];
            i = 1;
        }
        if (j >= n) j = 0;
    }
    for (k = N_MT - 1; k; k--) {
        m_mt[i] = (m_mt[i] ^ ((m_mt[i - 1] ^ (m_mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t) i;
        i++;
        if (i >= N_MT) {
            m_mt[0] = m_mt[N_MT - 1];
            i = 1;
        }
    }
    m_mt[0] = 0x80000000u;
    m_ix = N_MT;
}

void ForestBake::seed_int (uint64_t s) {
    uint32_t key[4];
    int n = 0;
    if (!s) {
        key[n++] = 0;
    } else {
        while (s) {
            key[n++] = (uint32_t) (s & 0xffffffffu);
            s >>= 32;
        }
    }
    init_arr (key, n);
}

uint32_t ForestBake::gen () {
    static const uint32_t mag[2] = {0u, 0x9908b0dfu};
    if (m_ix >= N_MT) {
        for (int i = 0; i < N_MT; i++) {
            uint32_t y = (m_mt[i] & 0x80000000u) | (m_mt[(i + 1) % N_MT] & 0x7fffffffu);
            m_mt[i] = m_mt[(i + M_MT) % N_MT] ^ (y >> 1) ^ mag[y & 1u];
        }
        m_ix = 0;
    }
    uint32_t y = m_mt[m_ix++];
    y ^= y >> 11;
    y ^= (y << 7) & 0x9d2c5680u;
    y ^= (y << 15) & 0xefc60000u;
    y ^= y >> 18;
    return y;
}

uint32_t ForestBake::bits (int k) {
    return gen () >> (32 - k);
}

int ForestBake::below (int n) {
    int k = 0, v = n;
    while (v) {
        k++;
        v >>= 1;
    }
    uint32_t r = bits (k);
    while ((int) r >= n) r = bits (k);
    return (int) r;
}

int ForestBake::randint (int a, int b) {
    return a + below (b - a + 1);
}

double ForestBake::rnd () {
    uint32_t a = gen () >> 5, b = gen () >> 6;
    return (a * 67108864.0 + b) / 9007199254740992.0;
}

int ForestBake::clamp (int v) const {
    if (v < 0) return 0;
    if (v > 255) return 255;
    return v;
}

//================================================================================================================================
//=> - Trees -
//================================================================================================================================

void ForestBake::flip_x (uint8_t *pix, int w, int h) const {
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w / 2; x++) {
            uint8_t *a = pix + (y * w + x) * 4;
            uint8_t *b = pix + (y * w + (w - 1 - x)) * 4;
            for (int k = 0; k < 4; k++) std::swap (a[k], b[k]);
        }
    }
}

void ForestBake::pine (uint8_t *out, int *w, int *h) {
    double t = rnd ();
    int width = 5 + randint (-1, 1);
    int height = 10 + randint (-1, 1);
    int r0 = (int) (3 + (9 - 3) * t);
    int g0 = (int) (31 + (61 - 31) * t);
    int b0 = (int) (22 + (45 - 22) * t);
    double ratio = 31.0 / 22.0 + (61.0 / 45.0 - 31.0 / 22.0) * t;
    if (b0 > 0 && g0 <= b0) g0 = (int) (b0 * ratio);
    std::vector<uint8_t> raw ((size_t) width * (size_t) height * 4, 0);
    for (int y = 0; y < height; y++) {
        double yf = height > 1 ? y / (double) (height - 1) : 0.0;
        for (int x = 0; x < width; x++) {
            double top;
            if (x == 0 || x == width - 1) top = 255.0;
            else {
                double cx = (width - 1) / 2.0;
                double dist = std::fabs (x - cx);
                double mx = cx > 0.0 ? cx : 1.0;
                double wt = dist / mx;
                top = 255.0 * wt + 127.0 * (1.0 - wt);
            }
            int alpha = clamp ((int) (top * yf) + randint (-8, 8));
            alpha = 255 - alpha;
            double factor;
            if (width == 1) factor = 1.3;
            else if (width == 2) factor = x == 0 ? 1.3 : 0.3;
            else if (width == 3) {
                if (x == 0) factor = 1.3;
                else if (x == 1) factor = (2.0 + 0.7) / 2.0;
                else factor = 0.3;
            } else if (width == 4) {
                if (x == 0) factor = 1.3;
                else if (x == 1) factor = 2.0;
                else if (x == 2) factor = 0.7;
                else factor = 0.3;
            } else if (x == 0) factor = 1.3;
            else if (x == 1) factor = 2.0;
            else if (x == width - 2) factor = 0.7;
            else if (x == width - 1) factor = 0.3;
            else {
                double u = width > 3 ? (double) (x - 1) / (double) (width - 3) : 0.0;
                factor = 2.0 + (0.7 - 2.0) * u;
            }
            int yy = height - 1 - y;
            uint8_t *p = raw.data () + (yy * width + x) * 4;
            p[0] = (uint8_t) clamp ((int) (r0 * factor));
            p[1] = (uint8_t) clamp ((int) (g0 * factor));
            p[2] = (uint8_t) clamp ((int) (b0 * factor));
            p[3] = (uint8_t) alpha;
        }
    }
    flip_x (raw.data (), width, height);
    std::memcpy (out, raw.data (), raw.size ());
    *w = width;
    *h = height;
}

void ForestBake::broad (uint8_t *out, int *w, int *h) {
    double t = rnd ();
    int width = 12 + randint (-1, 1);
    int height = 12 + randint (-1, 1);
    int r0 = (int) (33 + (39 - 33) * t);
    int g0 = (int) (74 + (128 - 74) * t);
    int b0 = (int) (27 + (27 - 27) * t);
    double ratio = 74.0 / 27.0 + (128.0 / 27.0 - 74.0 / 27.0) * t;
    if (b0 > 0 && g0 <= b0) g0 = (int) (b0 * ratio);
    double cx = (width - 1) / 2.0, cy = (height - 1) / 2.0;
    double radius = (width < height ? width : height) / 2.0;
    for (int y = 0; y < height; y++) {
        double yo = y - cy;
        double ar = height / 2.0;
        double mid = cx;
        if (std::fabs (yo) <= ar && ar > 0.0) {
            double ang = std::asin (yo / ar);
            mid = cx + (ar * std::cos (ang)) * 0.5 - 1.0;
        }
        for (int x = 0; x < width; x++) {
            uint8_t *p = out + (y * width + x) * 4;
            double dx = x - cx, dy = y - cy;
            if (std::sqrt (dx * dx + dy * dy) > radius) {
                p[0] = p[1] = p[2] = p[3] = 0;
                continue;
            }
            int alpha = clamp (255 + randint (-8, 8));
            int left = (int) (cx - radius), right = (int) (cx + radius);
            double factor;
            if (x <= left) factor = 1.0;
            else if (x >= right) factor = 0.1;
            else if (x < mid) factor = 1.1;
            else factor = 0.4;
            int r = (int) (r0 * factor), g = (int) (g0 * factor), b = (int) (b0 * factor);
            double xs = width > 1 ? (double) x / (double) (width - 1) : 0.0;
            int n0 = (int) (-12 - xs * 80.0);
            int n1 = (int) (12 - xs * 40.0);
            int noise = randint (n0, n1);
            p[0] = (uint8_t) clamp (r + noise);
            p[1] = (uint8_t) clamp (g + noise);
            p[2] = (uint8_t) clamp (b + noise);
            p[3] = (uint8_t) alpha;
        }
    }
    flip_x (out, width, height);
    *w = width;
    *h = height;
}

const uint8_t *ForestBake::shadow (int kind, int ht, const uint8_t *psh, const int32_t *pmeta, int pn, const uint8_t *bsh,
    const int32_t *bmeta, int bn, int *sw, int *sh) const {
    const int32_t *meta = kind ? bmeta : pmeta;
    const uint8_t *pix = kind ? bsh : psh;
    int n = kind ? bn : pn;
    for (int i = 0; i < n; i++) {
        const int32_t *m = meta + i * 4;
        if (m[0] != ht) continue;
        *sw = m[1];
        *sh = m[2];
        return pix + m[3];
    }
    return 0;
}

//================================================================================================================================
//=> - Stamp -
//================================================================================================================================

void ForestBake::blend (uint8_t *d, int r, int g, int b, int a) const {
    int ea = d[3];
    if (a <= 0) return;
    if (a >= 255 || ea <= 0) {
        d[0] = (uint8_t) r;
        d[1] = (uint8_t) g;
        d[2] = (uint8_t) b;
        d[3] = (uint8_t) a;
        return;
    }
    double sa = a / 255.0, da = ea / 255.0;
    double oa = sa + da * (1.0 - sa);
    if (oa <= 0.0) return;
    d[0] = (uint8_t) ((r * sa + d[0] * da * (1.0 - sa)) / oa);
    d[1] = (uint8_t) ((g * sa + d[1] * da * (1.0 - sa)) / oa);
    d[2] = (uint8_t) ((b * sa + d[2] * da * (1.0 - sa)) / oa);
    d[3] = (uint8_t) (oa * 255.0);
}

void ForestBake::paste (uint8_t *dst, int cw, int ch, const uint8_t *src, int sw, int sh, int x0, int y0) const {
    for (int y = 0; y < sh; y++) {
        int py = y0 + y;
        if (py < 0 || py >= ch) continue;
        for (int x = 0; x < sw; x++) {
            int px = x0 + x;
            if (px < 0 || px >= cw) continue;
            const uint8_t *s = src + (y * sw + x) * 4;
            blend (dst + (py * cw + px) * 4, s[0], s[1], s[2], s[3]);
        }
    }
}

void ForestBake::shade (uint8_t *dst, int cw, int ch, const uint8_t *src, int sw, int sh, int x0, int y0, int *mask) const {
    for (int y = 0; y < sh; y++) {
        int py = y0 + y;
        if (py < 0 || py >= ch) continue;
        for (int x = 0; x < sw; x++) {
            int px = x0 + x;
            if (px < 0 || px >= cw) continue;
            const uint8_t *s = src + (y * sw + x) * 4;
            int a = s[3];
            if (a <= 0) continue;
            int key = py * cw + px;
            if (a <= mask[key]) continue;
            blend (dst + key * 4, s[0], s[1], s[2], a);
            mask[key] = a;
        }
    }
}

int ForestBake::bake (uint8_t *dst, int cw, int ch, const int32_t *feet, int nf, int seed, const uint8_t *psh,
    const int32_t *pmeta, int pn, const uint8_t *bsh, const int32_t *bmeta, int bn) {
    if (!dst || cw < 1 || ch < 1 || nf < 0 || (nf && !feet)) return -1;
    std::memset (dst, 0, (size_t) cw * (size_t) ch * 4);
    seed_int ((uint64_t) (seed < 0 ? -seed : seed));
    std::vector<int> ord ((size_t) nf);
    for (int i = 0; i < nf; i++) ord[(size_t) i] = i;
    std::stable_sort (ord.begin (), ord.end (), [&] (int a, int b) { return feet[a * 3 + 1] < feet[b * 3 + 1]; });
    std::vector<int> mask ((size_t) cw * (size_t) ch, 0);
    std::vector<uint8_t> tree (16 * 16 * 4);
    std::vector<int> tw ((size_t) nf), th ((size_t) nf), tx ((size_t) nf), ty ((size_t) nf), tk ((size_t) nf);
    std::vector<std::vector<uint8_t>> pics ((size_t) nf);
    for (int n = 0; n < nf; n++) {
        int i = ord[(size_t) n];
        int kind = feet[i * 3 + 2];
        int w = 0, h = 0;
        if (kind) broad (tree.data (), &w, &h);
        else pine (tree.data (), &w, &h);
        pics[(size_t) n].assign (tree.begin (), tree.begin () + w * h * 4);
        tw[(size_t) n] = w;
        th[(size_t) n] = h;
        tx[(size_t) n] = feet[i * 3];
        ty[(size_t) n] = feet[i * 3 + 1];
        tk[(size_t) n] = kind;
    }
    for (int n = 0; n < nf; n++) {
        int sw = 0, sh = 0;
        const uint8_t *sp = shadow (tk[(size_t) n], th[(size_t) n], psh, pmeta, pn, bsh, bmeta, bn, &sw, &sh);
        if (!sp) continue;
        int x = tx[(size_t) n] - 4, y = ty[(size_t) n];
        shade (dst, cw, ch, sp, sw, sh, x - sw / 2, y - sh / 2, mask.data ());
    }
    for (int n = 0; n < nf; n++) {
        int w = tw[(size_t) n], h = th[(size_t) n];
        paste (dst, cw, ch, pics[(size_t) n].data (), w, h, tx[(size_t) n] - w / 2, ty[(size_t) n] - h + 1);
    }
    return 0;
}

int ForestBake::place (uint8_t *dst, int cw, int ch, int ps, int pt, int dw, int dh, const int32_t *feet, int nf) {
    if (!dst || cw < 1 || ch < 1 || dw < 1 || dh < 1 || nf < 0 || (nf && !feet)) return -1;
    const double cx = dw * 0.5, cy = dh * 0.5, hw = dw * 0.5, hh = dh * 0.5;
    for (int y = 0; y < ch; y++) {
        for (int x = 0; x < cw; x++) {
            uint8_t *o = dst + ((size_t) y * (size_t) cw + (size_t) x) * 4;
            const double tx = (double) (x - ps) + 0.5, ty = (double) (y - pt) + 0.5;
            const int on = std::fabs (tx - cx) / hw + std::fabs (ty - cy) / hh <= 1.0;
            o[0] = 255;
            o[1] = on ? 255 : 0;
            o[2] = 255;
            o[3] = 255;
        }
    }
    for (int i = 0; i < nf; i++) {
        const int x = feet[i * 3], y = feet[i * 3 + 1];
        if (x < 0 || y < 0 || x >= cw || y >= ch) continue;
        uint8_t *o = dst + ((size_t) y * (size_t) cw + (size_t) x) * 4;
        const uint8_t v = feet[i * 3 + 2] ? 1 : 0;
        o[0] = o[1] = o[2] = v;
        o[3] = 255;
    }
    return 0;
}

//================================================================================================================================
//=> - C ABI -
//================================================================================================================================

extern "C" int fb_bake (uint8_t *dst, int cw, int ch, const int32_t *feet, int nf, int seed, const uint8_t *psh,
    const int32_t *pmeta, int pn, const uint8_t *bsh, const int32_t *bmeta, int bn) {
    ForestBake b;
    return b.bake (dst, cw, ch, feet, nf, seed, psh, pmeta, pn, bsh, bmeta, bn);
}

extern "C" int fb_place (uint8_t *dst, int cw, int ch, int ps, int pt, int dw, int dh, const int32_t *feet, int nf) {
    ForestBake b;
    return b.place (dst, cw, ch, ps, pt, dw, dh, feet, nf);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
