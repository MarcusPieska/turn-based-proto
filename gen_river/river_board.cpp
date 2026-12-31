//================================================================================================================================
//=> - Fast river stamp, band paint, board fill, and sheet bake for the 8x8 river board -
//================================================================================================================================

#include <cmath>
#include <cstdint>
#include <cstdlib>

static const int RAD_MIN = 3;
static const int N_BAND = 4;

static int imod (int v, int n) {
    if (n < 1) return 0;
    v %= n;
    return v < 0 ? v + n : v;
}

static void tex_rgb (const uint8_t *arr, int h, int w, int x, int y, uint8_t *out) {
    const int iy = imod(y, h), ix = imod(x, w);
    const uint8_t *p = arr + (iy * w + ix) * 3;
    out[0] = p[0];
    out[1] = p[1];
    out[2] = p[2];
}

static void mix_rgb (const uint8_t *a, const uint8_t *b, uint8_t *out) {
    out[0] = uint8_t((int(a[0]) + int(b[0])) / 2);
    out[1] = uint8_t((int(a[1]) + int(b[1])) / 2);
    out[2] = uint8_t((int(a[2]) + int(b[2])) / 2);
}

static void blend_rgb (const uint8_t *src, const uint8_t *dst, int alpha, uint8_t *out) {
    out[0] = uint8_t((int(src[0]) * alpha + int(dst[0]) * (255 - alpha) + 127) / 255);
    out[1] = uint8_t((int(src[1]) * alpha + int(dst[1]) * (255 - alpha) + 127) / 255);
    out[2] = uint8_t((int(src[2]) * alpha + int(dst[2]) * (255 - alpha) + 127) / 255);
}

static int band_skip (const int *skips, int draw_r, int rad) {
    const int band = rad - draw_r;
    if (!skips || band < 0 || band >= N_BAND) return 0;
    return skips[band] < 0 ? 0 : skips[band];
}

static void sheet_put (uint8_t *cell, int h, int w, int ix, int iy, const uint8_t *col, uint8_t alpha) {
    if (iy < 0 || ix < 0 || iy >= h || ix >= w) return;
    uint8_t *p = cell + (iy * w + ix) * 4;
    p[0] = col[0];
    p[1] = col[1];
    p[2] = col[2];
    p[3] = alpha;
}

static void sheet_stamp (
    uint8_t *cell, int h, int w, uint8_t *cover, double x, double y, int draw_r, int band, const uint8_t *water, int wh,
    int ww, const uint8_t *beach, int bh, int bw, int x0, int y0, int x1, int y1) {
    int cx0 = int(std::floor(x - draw_r - 1));
    int cy0 = int(std::floor(y - draw_r - 1));
    int cx1 = int(std::ceil(x + draw_r + 1));
    int cy1 = int(std::ceil(y + draw_r + 1));
    if (cx0 < x0) cx0 = x0;
    if (cy0 < y0) cy0 = y0;
    if (cx1 > x1 - 1) cx1 = x1 - 1;
    if (cy1 > y1 - 1) cy1 = y1 - 1;
    const int cw = x1 - x0, ch = y1 - y0;
    for (int my = cy0; my <= cy1; ++my) {
        for (int mx = cx0; mx <= cx1; ++mx) {
            const int ci = (my - y0) * cw + (mx - x0);
            if (cover && ci >= 0 && ci < cw * ch && cover[ci]) continue;
            const double dx = mx + 0.5 - x, dy = my + 0.5 - y;
            if (std::sqrt(dx * dx + dy * dy) > draw_r) continue;
            if (cover && ci >= 0 && ci < cw * ch) cover[ci] = 1;
            uint8_t beach_c[3], water_c[3], mix[3];
            tex_rgb(beach, bh, bw, mx, my, beach_c);
            tex_rgb(water, wh, ww, mx, my, water_c);
            if (band == 0) sheet_put(cell, h, w, mx - x0, my - y0, beach_c, 128);
            else if (band == 1) sheet_put(cell, h, w, mx - x0, my - y0, beach_c, 255);
            else if (band == 2) {
                mix_rgb(beach_c, water_c, mix);
                sheet_put(cell, h, w, mx - x0, my - y0, mix, 255);
            } else sheet_put(cell, h, w, mx - x0, my - y0, water_c, 255);
        }
    }
}

static void stamp_one (
    uint8_t *rgb, int rh, int rw, uint8_t *mask, uint8_t *cover, double x, double y, int draw_r, int band,
    const uint8_t *water, int wh, int ww, const uint8_t *beach, int bh, int bw, int x0, int y0, int x1, int y1,
    int do_rgb) {
    int cx0 = int(std::floor(x - draw_r - 1));
    int cy0 = int(std::floor(y - draw_r - 1));
    int cx1 = int(std::ceil(x + draw_r + 1));
    int cy1 = int(std::ceil(y + draw_r + 1));
    if (cx0 < x0) cx0 = x0;
    if (cy0 < y0) cy0 = y0;
    if (cx1 > x1 - 1) cx1 = x1 - 1;
    if (cy1 > y1 - 1) cy1 = y1 - 1;
    const int cw = x1 - x0, ch = y1 - y0;
    for (int my = cy0; my <= cy1; ++my) {
        for (int mx = cx0; mx <= cx1; ++mx) {
            const int ci = (my - y0) * cw + (mx - x0);
            if (cover && ci >= 0 && ci < cw * ch && cover[ci]) continue;
            const double dx = mx + 0.5 - x, dy = my + 0.5 - y;
            if (std::sqrt(dx * dx + dy * dy) > draw_r) continue;
            if (cover && ci >= 0 && ci < cw * ch) cover[ci] = 1;
            const int ix = mx - x0, iy = my - y0;
            if (mask && iy >= 0 && ix >= 0 && iy < rh && ix < rw) mask[iy * rw + ix] = 1;
            if (!do_rgb || !rgb || iy < 0 || ix < 0 || iy >= rh || ix >= rw) continue;
            uint8_t beach_c[3], water_c[3], dst[3], out[3];
            tex_rgb(beach, bh, bw, mx, my, beach_c);
            tex_rgb(water, wh, ww, mx, my, water_c);
            uint8_t *p = rgb + (iy * rw + ix) * 3;
            dst[0] = p[0];
            dst[1] = p[1];
            dst[2] = p[2];
            if (band == 0) blend_rgb(beach_c, dst, 128, out);
            else if (band == 1) {
                out[0] = beach_c[0];
                out[1] = beach_c[1];
                out[2] = beach_c[2];
            } else if (band == 2) mix_rgb(beach_c, water_c, out);
            else {
                out[0] = water_c[0];
                out[1] = water_c[1];
                out[2] = water_c[2];
            }
            p[0] = out[0];
            p[1] = out[1];
            p[2] = out[2];
        }
    }
}

extern "C" {

void rb_fill (
    uint8_t *rgb, int rh, int rw, const uint8_t *back, int bh, int bw, int x0, int y0) {
    if (!rgb || !back || rh < 1 || rw < 1 || bh < 1 || bw < 1) return;
    for (int y = 0; y < rh; ++y) {
        const int sy = imod(y0 + y, bh);
        for (int x = 0; x < rw; ++x) {
            const int sx = imod(x0 + x, bw);
            const uint8_t *s = back + (sy * bw + sx) * 3;
            uint8_t *d = rgb + (y * rw + x) * 3;
            d[0] = s[0];
            d[1] = s[1];
            d[2] = s[2];
        }
    }
}

void rb_recv (
    uint8_t *rgb, int rh, int rw, uint8_t *mask, double x, double y, int rad, const uint8_t *water, int wh, int ww,
    const uint8_t *beach, int bh, int bw, int x0, int y0, int x1, int y1, int do_rgb) {
    if (rad < RAD_MIN) rad = RAD_MIN;
    const int cw = x1 - x0, ch = y1 - y0;
    uint8_t *cover = (cw > 0 && ch > 0) ? (uint8_t *)std::calloc(size_t(cw * ch), 1) : 0;
    for (int band = 0; band < N_BAND; ++band) {
        const int draw_r = rad - band;
        if (draw_r < 0) break;
        if (cover) {
            for (int i = 0; i < cw * ch; ++i) cover[i] = 0;
        }
        stamp_one(rgb, rh, rw, mask, cover, x, y, draw_r, band, water, wh, ww, beach, bh, bw, x0, y0, x1, y1, do_rgb);
    }
    std::free(cover);
}

void rb_bands (
    uint8_t *rgb, int rh, int rw, uint8_t *mask, const double *sx, const double *sy, int ns, int rad, const int *skips,
    const uint8_t *water, int wh, int ww, const uint8_t *beach, int bh, int bw, int x0, int y0, int x1, int y1,
    int do_rgb) {
    if (!sx || !sy || ns < 1) return;
    if (rad < RAD_MIN) rad = RAD_MIN;
    const int cw = x1 - x0, ch = y1 - y0;
    uint8_t *cover = (cw > 0 && ch > 0) ? (uint8_t *)std::calloc(size_t(cw * ch), 1) : 0;
    for (int band = 0; band < N_BAND; ++band) {
        const int draw_r = rad - band;
        if (draw_r < 0) break;
        const int skip = band_skip(skips, draw_r, rad);
        if (cover) {
            for (int i = 0; i < cw * ch; ++i) cover[i] = 0;
        }
        for (int i = 0; i < ns; ++i) {
            if (i < skip || i >= ns - skip) continue;
            stamp_one(
                rgb, rh, rw, mask, cover, sx[i], sy[i], draw_r, band, water, wh, ww, beach, bh, bw, x0, y0, x1, y1,
                do_rgb);
        }
    }
    std::free(cover);
}

void rb_cell (uint8_t *cell, const uint8_t *mask, const uint8_t *rgb, int h, int w, int black) {
    if (!cell || !mask || h < 1 || w < 1) return;
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            uint8_t *p = cell + (y * w + x) * 4;
            if (!mask[y * w + x]) {
                p[0] = 255;
                p[1] = 0;
                p[2] = 255;
                p[3] = 255;
                continue;
            }
            if (black || !rgb) {
                p[0] = 0;
                p[1] = 0;
                p[2] = 0;
            } else {
                const uint8_t *s = rgb + (y * w + x) * 3;
                p[0] = s[0];
                p[1] = s[1];
                p[2] = s[2];
            }
            p[3] = 255;
        }
    }
}

void rb_sheet_recv (
    uint8_t *cell, int h, int w, double x, double y, int rad, const uint8_t *water, int wh, int ww, const uint8_t *beach,
    int bh, int bw, int x0, int y0, int x1, int y1) {
    if (!cell || h < 1 || w < 1) return;
    if (rad < RAD_MIN) rad = RAD_MIN;
    const int cw = x1 - x0, ch = y1 - y0;
    uint8_t *cover = (cw > 0 && ch > 0) ? (uint8_t *)std::calloc(size_t(cw * ch), 1) : 0;
    for (int band = 0; band < N_BAND; ++band) {
        const int draw_r = rad - band;
        if (draw_r < 0) break;
        if (cover) {
            for (int i = 0; i < cw * ch; ++i) cover[i] = 0;
        }
        sheet_stamp(cell, h, w, cover, x, y, draw_r, band, water, wh, ww, beach, bh, bw, x0, y0, x1, y1);
    }
    std::free(cover);
}

void rb_sheet_bands (
    uint8_t *cell, int h, int w, const double *sx, const double *sy, int ns, int rad, const int *skips,
    const uint8_t *water, int wh, int ww, const uint8_t *beach, int bh, int bw, int x0, int y0, int x1, int y1) {
    if (!cell || !sx || !sy || ns < 1 || h < 1 || w < 1) return;
    if (rad < RAD_MIN) rad = RAD_MIN;
    const int cw = x1 - x0, ch = y1 - y0;
    uint8_t *cover = (cw > 0 && ch > 0) ? (uint8_t *)std::calloc(size_t(cw * ch), 1) : 0;
    for (int band = 0; band < N_BAND; ++band) {
        const int draw_r = rad - band;
        if (draw_r < 0) break;
        const int skip = band_skip(skips, draw_r, rad);
        if (cover) {
            for (int i = 0; i < cw * ch; ++i) cover[i] = 0;
        }
        for (int i = 0; i < ns; ++i) {
            if (i < skip || i >= ns - skip) continue;
            sheet_stamp(cell, h, w, cover, sx[i], sy[i], draw_r, band, water, wh, ww, beach, bh, bw, x0, y0, x1, y1);
        }
    }
    std::free(cover);
}

double rb_path_dist (double px, double py, const double *xs, const double *ys, int n) {
    double best = 1e9;
    if (!xs || !ys || n < 2) return best;
    for (int i = 0; i < n - 1; ++i) {
        const double x0 = xs[i], y0 = ys[i], x1 = xs[i + 1], y1 = ys[i + 1];
        const double dx = x1 - x0, dy = y1 - y0;
        const double span = dx * dx + dy * dy;
        double d = 0.0;
        if (span <= 0.0) {
            const double ex = px - x0, ey = py - y0;
            d = std::sqrt(ex * ex + ey * ey);
        } else {
            double t = ((px - x0) * dx + (py - y0) * dy) / span;
            if (t < 0.0) t = 0.0;
            if (t > 1.0) t = 1.0;
            const double ex = px - (x0 + t * dx), ey = py - (y0 + t * dy);
            d = std::sqrt(ex * ex + ey * ey);
        }
        if (d < best) best = d;
    }
    return best;
}

}
