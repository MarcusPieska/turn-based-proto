//================================================================================================================================
//=> - Fast field and layout preview tiles for the farm tool popups -
//================================================================================================================================

#include <algorithm>
#include <cmath>
#include <cstdint>

static const int TILE_W = 100;
static const int TILE_H = 50;
static const int HW = 50;
static const int HH = 25;
static const int TILE_M = 10;
static const int TOP_PAD = 5;
static const int N_SUB = 20;
static const uint8_t MAG_R = 255;
static const uint8_t MAG_G = 0;
static const uint8_t MAG_B = 255;

static int tile_cw () {
    return TILE_W + TILE_M * 2;
}

static int tile_ch () {
    return TILE_H + TILE_M * 2 + TOP_PAD;
}

static void tile_org (int zl, int *ox, int *oy) {
    *ox = TILE_M;
    *oy = TILE_M + TOP_PAD - zl;
}

static int in_diam (double x, double y) {
    return (std::fabs(x) / double(HW) + std::fabs(y) / double(HH)) <= 1.0;
}

static int sub_hit (double x, double y, int *si, int *sj) {
    const double px = x - HW, py = y - HH;
    const double a = px / (HW / double(N_SUB));
    const double b = (py + HH) / (HH / double(N_SUB));
    *si = int(std::floor(0.5 * (a + b)));
    *sj = int(std::floor(0.5 * (b - a)));
    return *si >= 0 && *sj >= 0 && *si < N_SUB && *sj < N_SUB;
}

static void tex_xy (int h, int w, int x, int y, int scl, int *sy, int *sx) {
    if (scl < 1) scl = 1;
    *sx = int(std::floor(x * 100.0 / double(scl))) % w;
    *sy = int(std::floor(y * 100.0 / double(scl))) % h;
    if (*sx < 0) *sx += w;
    if (*sy < 0) *sy += h;
}

static uint8_t clip8 (double v) {
    if (v < 0.0) return 0;
    if (v > 255.0) return 255;
    return uint8_t(v + 0.5);
}

extern "C" {

void ff_field (
    uint8_t *out, const uint8_t *tex, int th, int tw, const uint8_t *mix, int mh, int mw, int has_mix, int r, int g, int b,
    int con, int scl, int zl, int dk, int mixp) {
    const int ow = tile_cw(), oh = tile_ch();
    int ox = 0, oy = 0;
    if (zl < 0) zl = 0;
    if (zl > 5) zl = 5;
    tile_org(zl, &ox, &oy);
    for (int i = 0; i < oh * ow; ++i) {
        out[i * 3] = MAG_R;
        out[i * 3 + 1] = MAG_G;
        out[i * 3 + 2] = MAG_B;
    }
    if (!tex || th < 1 || tw < 1) return;
    for (int y = 0; y < TILE_H; ++y) {
        for (int x = 0; x < TILE_W; ++x) {
            if (!in_diam(x - HW + 0.5, y - HH + 0.5)) continue;
            int sy = 0, sx = 0;
            tex_xy(th, tw, x, y, scl, &sy, &sx);
            const uint8_t *p = tex + (sy * tw + sx) * 3;
            const double gray = 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2];
            double t = 0.5 + (gray / 255.0 - 0.5) * (con / 25.0);
            t = std::max(0.0, std::min(1.0, t));
            double cr = r * (t / 0.5), cg = g * (t / 0.5), cb = b * (t / 0.5);
            if (has_mix && mix && mh > 0 && mw > 0 && mixp > 0) {
                int my = 0, mx = 0;
                tex_xy(mh, mw, x, y, scl, &my, &mx);
                const uint8_t *q = mix + (my * mw + mx) * 3;
                const double n = std::max(0.0, std::min(100.0, double(mixp))) / 100.0;
                cr = q[0] * n + cr * (1.0 - n);
                cg = q[1] * n + cg * (1.0 - n);
                cb = q[2] * n + cb * (1.0 - n);
            }
            uint8_t *d = out + ((y + oy) * ow + (x + ox)) * 3;
            d[0] = clip8(cr);
            d[1] = clip8(cg);
            d[2] = clip8(cb);
        }
    }
    if (zl <= 0) return;
    const double fade = std::max(0.0, 1.0 - dk / 100.0);
    for (int x = 0; x < TILE_W; ++x) {
        int yb = -1;
        for (int y = oh - 1; y >= 0; --y) {
            const uint8_t *d = out + (y * ow + (x + ox)) * 3;
            if (d[0] != MAG_R || d[1] != MAG_G || d[2] != MAG_B) {
                yb = y;
                break;
            }
        }
        if (yb < 0) continue;
        const uint8_t *s = out + (yb * ow + (x + ox)) * 3;
        for (int k = 1; k <= zl; ++k) {
            if (yb + k >= oh) break;
            uint8_t *d = out + ((yb + k) * ow + (x + ox)) * 3;
            d[0] = clip8(s[0] * fade);
            d[1] = clip8(s[1] * fade);
            d[2] = clip8(s[2] * fade);
        }
    }
}

void ff_lay (uint8_t *out, const int16_t *ov, const uint8_t *pal, int npal) {
    const int ow = tile_cw(), oh = tile_ch();
    int ox = 0, oy = 0;
    tile_org(0, &ox, &oy);
    for (int i = 0; i < oh * ow; ++i) {
        out[i * 3] = MAG_R;
        out[i * 3 + 1] = MAG_G;
        out[i * 3 + 2] = MAG_B;
    }
    if (!ov || !pal || npal < 1) return;
    for (int y = 0; y < TILE_H; ++y) {
        for (int x = 0; x < TILE_W; ++x) {
            if (!in_diam(x - HW + 0.5, y - HH + 0.5)) continue;
            int si = 0, sj = 0;
            uint8_t rgb[3] = { pal[0], pal[1], pal[2] };
            if (sub_hit(x + 0.5, y + 0.5, &si, &sj)) {
                const int k = ov[si * N_SUB + sj];
                const int ix = k < 0 ? 0 : std::min(npal - 1, k + 1);
                rgb[0] = pal[ix * 3];
                rgb[1] = pal[ix * 3 + 1];
                rgb[2] = pal[ix * 3 + 2];
            }
            uint8_t *d = out + ((y + oy) * ow + (x + ox)) * 3;
            d[0] = rgb[0];
            d[1] = rgb[1];
            d[2] = rgb[2];
        }
    }
}

}

//================================================================================================================================
//=> - End -
//================================================================================================================================
