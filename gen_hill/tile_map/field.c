/*==============================================================================================================================*/
/*=> - tile_map field: s1 / s2 / s4 maps -                                                                                      */
/*==============================================================================================================================*/

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define UNIT_W 100
#define UNIT_H 50
#define SPAN 1000000.0
#define MAX_LAY 8
#define MODE_OFF 0
#define MODE_EQ 2

static uint64_t g_rng;
static const double *g_sort;

/*==============================================================================================================================*/
/*=> - Noise -                                                                                                                  */
/*==============================================================================================================================*/

static void seed_rng (uint32_t seed)
{
	g_rng = (uint64_t)seed;
	if (g_rng == 0) g_rng = 0x9e3779b97f4a7c15ULL;
}

static double rnd (void)
{
	g_rng ^= g_rng >> 12;
	g_rng ^= g_rng << 25;
	g_rng ^= g_rng >> 27;
	g_rng *= 0x2545F4914F6CDD1DULL;
	return (double)(g_rng >> 11) * (1.0 / 9007199254740992.0);
}

static double fade (double t)
{
	return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

static double pdot (const double *grads, int freq, int ix, int iy, double fx, double fy)
{
	int n = freq;
	int x = ((ix % n) + n) % n;
	int y = ((iy % n) + n) % n;
	const double *g = grads + (size_t)(y * n + x) * 2;
	return g[0] * fx + g[1] * fy;
}

static double perlin (const double *grads, int freq, double x, double y)
{
	double x0f = floor(x);
	double y0f = floor(y);
	int x0 = (int)x0f;
	int y0 = (int)y0f;
	double fx = x - x0f;
	double fy = y - y0f;
	double u = fade(fx);
	double v = fade(fy);
	double n00 = pdot(grads, freq, x0, y0, fx, fy);
	double n10 = pdot(grads, freq, x0 + 1, y0, fx - 1.0, fy);
	double n01 = pdot(grads, freq, x0, y0 + 1, fx, fy - 1.0);
	double n11 = pdot(grads, freq, x0 + 1, y0 + 1, fx - 1.0, fy - 1.0);
	double a = n00 * (1.0 - u) + n10 * u;
	double b = n01 * (1.0 - u) + n11 * u;
	return a * (1.0 - v) + b * v;
}

static int freq_of (double scale, int base)
{
	int f = (int)lround((double)base / scale);
	return f < 1 ? 1 : f;
}

static void build_raw (const double *grads, int freq, int size, double *out)
{
	int y, x;
	for (y = 0; y < size; y++) {
		for (x = 0; x < size; x++) {
			double px = ((double)x + 0.5) / (double)size * (double)freq;
			double py = ((double)y + 0.5) / (double)size * (double)freq;
			out[(size_t)y * (size_t)size + (size_t)x] = perlin(grads, freq, px, py);
		}
	}
}

static void to_span (double *buf, int n)
{
	int i;
	double lo = buf[0], hi = buf[0];
	for (i = 1; i < n; i++) {
		if (buf[i] < lo) lo = buf[i];
		if (buf[i] > hi) hi = buf[i];
	}
	if (hi - lo < 1e-15) {
		for (i = 0; i < n; i++) buf[i] = 0.0;
		return;
	}
	for (i = 0; i < n; i++)
		buf[i] = (buf[i] - lo) / (hi - lo) * SPAN;
}

static void span_u8 (const double *buf, int n, uint8_t *out)
{
	int i;
	for (i = 0; i < n; i++) {
		double t = buf[i] / SPAN;
		if (t < 0.0) t = 0.0;
		if (t > 1.0) t = 1.0;
		out[i] = (uint8_t)(t * 255.0 + 0.5);
	}
}

static int cmp_idx (const void *a, const void *b)
{
	int ia = *(const int *)a;
	int ib = *(const int *)b;
	if (g_sort[ia] < g_sort[ib]) return -1;
	if (g_sort[ia] > g_sort[ib]) return 1;
	return ia - ib;
}

static int eq_u8 (const double *buf, int n, uint8_t *out)
{
	int *idx = (int *)malloc((size_t)n * sizeof(int));
	int i;
	if (!idx) return -1;
	for (i = 0; i < n; i++) idx[i] = i;
	g_sort = buf;
	qsort(idx, (size_t)n, sizeof(int), cmp_idx);
	if (n <= 1) {
		out[0] = 0;
		free(idx);
		return 0;
	}
	for (i = 0; i < n; i++) {
		double t = (double)i / (double)(n - 1);
		out[idx[i]] = (uint8_t)(t * 255.0 + 0.5);
	}
	free(idx);
	return 0;
}

static void build_grads (int freq, int seed, double *grads)
{
	int y, x;
	seed_rng((uint32_t)seed);
	for (y = 0; y < freq; y++) {
		for (x = 0; x < freq; x++) {
			double ang = rnd() * (2.0 * M_PI);
			size_t i = (size_t)(y * freq + x) * 2;
			grads[i] = cos(ang);
			grads[i + 1] = sin(ang);
		}
	}
}

/*==============================================================================================================================*/
/*=> - Diamonds -                                                                                                               */
/*==============================================================================================================================*/

static int ok_g (int g)
{
	return g == 1 || g == 2 || g == 4;
}

static void geom (int g, int *tw, int *th, int *dx, int *dy)
{
	*tw = UNIT_W * g;
	*th = UNIT_H * g;
	*dx = *tw / 2;
	*dy = *th / 2;
}

static void bounds (int n, int tw, int th, int dx, int dy,
	int *w, int *h, int *minx, int *miny)
{
	int r, c, first = 1;
	int x0 = 0, x1 = 0, y0 = 0, y1 = 0;
	for (r = 0; r < n; r++) {
		for (c = 0; c < n; c++) {
			int cx = (c - r) * dx;
			int cy = (c + r) * dy;
			int L = cx - tw / 2;
			int R = cx + tw / 2;
			int T = cy - th / 2;
			int B = cy + th / 2;
			if (first || L < x0) x0 = L;
			if (first || R > x1) x1 = R;
			if (first || T < y0) y0 = T;
			if (first || B > y1) y1 = B;
			first = 0;
		}
	}
	*minx = x0;
	*miny = y0;
	*w = x1 - x0;
	*h = y1 - y0;
}

static int in_diam (double x, double y, int w, int h)
{
	double hw = 0.5 * (double)w;
	double hh = 0.5 * (double)h;
	double nx, ny;
	if (hw <= 0.0 || hh <= 0.0) return 0;
	nx = (x - hw) / hw;
	ny = (y - hh) / hh;
	return fabs(nx) + fabs(ny) <= 1.0;
}

static void buv (int r, int c, int x, int y, int tw, int th, int dx, int dy,
	double *bx, double *by)
{
	double ix = (double)(c - r) * (double)dx + ((double)x + 0.5 - 0.5 * (double)tw);
	double iy = (double)(c + r) * (double)dy + ((double)y + 0.5 - 0.5 * (double)th);
	*bx = 0.5 * (ix / (double)dx + iy / (double)dy);
	*by = 0.5 * (iy / (double)dy - ix / (double)dx);
}

static void fill_mag (uint8_t *rgba, int w, int h)
{
	int y, x;
	for (y = 0; y < h; y++) {
		for (x = 0; x < w; x++) {
			uint8_t *p = rgba + ((size_t)y * (size_t)w + (size_t)x) * 4;
			p[0] = 255;
			p[1] = 0;
			p[2] = 255;
			p[3] = 255;
		}
	}
}

static double blit (const uint8_t *arr, int aw, int ah, double sx, double sy)
{
	int x0, y0, x1, y1;
	double fx, fy, v00, v10, v01, v11, a, b;
	x0 = (int)floor(sx);
	y0 = (int)floor(sy);
	fx = sx - (double)x0;
	fy = sy - (double)y0;
	x1 = x0 + 1;
	y1 = y0 + 1;
	if (x0 < 0) x0 = 0;
	if (y0 < 0) y0 = 0;
	if (x0 >= aw) x0 = aw - 1;
	if (y0 >= ah) y0 = ah - 1;
	if (x1 >= aw) x1 = aw - 1;
	if (y1 >= ah) y1 = ah - 1;
	v00 = (double)arr[(size_t)y0 * (size_t)aw + (size_t)x0];
	v10 = (double)arr[(size_t)y0 * (size_t)aw + (size_t)x1];
	v01 = (double)arr[(size_t)y1 * (size_t)aw + (size_t)x0];
	v11 = (double)arr[(size_t)y1 * (size_t)aw + (size_t)x1];
	a = v00 * (1.0 - fx) + v10 * fx;
	b = v01 * (1.0 - fx) + v11 * fx;
	return (a * (1.0 - fy) + b * fy) / 255.0;
}

static double sample_uv (const uint8_t *arr, int aw, int ah, double bx, double by, int period)
{
	double p = (double)period;
	double mx = fmod(bx, p);
	double my = fmod(by, p);
	double sx, sy;
	if (mx < 0.0) mx += p;
	if (my < 0.0) my += p;
	sx = (mx / p) * (double)aw;
	sy = (my / p) * (double)ah;
	if (sx >= (double)aw) sx -= (double)aw;
	if (sy >= (double)ah) sy -= (double)ah;
	return blit(arr, aw, ah, sx, sy);
}

static double blend_at (const uint8_t *planes, int tile, int nlay, const double *wts, const int *modes,
	double bx, double by, int period)
{
	double acc = 0.0;
	double wsum = 0.0;
	int i;
	int area = tile * tile;
	for (i = 0; i < nlay; i++) {
		double wt = wts[i];
		double v;
		if (modes[i] == MODE_OFF || wt <= 0.0) continue;
		v = sample_uv(planes + (size_t)i * (size_t)area, tile, tile, bx, by, period);
		acc += v * wt;
		wsum += wt;
	}
	if (wsum <= 1e-12) return 0.0;
	return acc / wsum;
}

static int make_plane (double scale, int seed, int base, int tile, int mode, uint8_t *dst)
{
	int f, n;
	double *grads, *raw;
	size_t ng, area;
	area = (size_t)tile * (size_t)tile;
	if (mode == MODE_OFF) {
		memset(dst, 0, area);
		return 0;
	}
	f = freq_of(scale, base);
	n = tile * tile;
	ng = (size_t)f * (size_t)f * 2;
	grads = (double *)malloc(ng * sizeof(double));
	raw = (double *)malloc((size_t)n * sizeof(double));
	if (!grads || !raw) {
		free(grads);
		free(raw);
		return -1;
	}
	build_grads(f, seed, grads);
	build_raw(grads, f, tile, raw);
	to_span(raw, n);
	if (mode == MODE_EQ) {
		if (eq_u8(raw, n, dst) != 0) {
			free(grads);
			free(raw);
			return -1;
		}
	} else span_u8(raw, n, dst);
	free(grads);
	free(raw);
	return 0;
}

static void put_px (uint8_t *rgba, int w, int x, int y, uint8_t g)
{
	uint8_t *p = rgba + ((size_t)y * (size_t)w + (size_t)x) * 4;
	p[0] = g;
	p[1] = g;
	p[2] = g;
	p[3] = 255;
}

/*==============================================================================================================================*/
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

int tm_wh (int g, int n, int *w, int *h)
{
	int tw, th, dx, dy, minx, miny;
	if (!ok_g(g) || n < 1 || !w || !h) return -1;
	geom(g, &tw, &th, &dx, &dy);
	bounds(n, tw, th, dx, dy, w, h, &minx, &miny);
	return 0;
}

int tm_build (int g, int n, int seed, int freq, int tile, int nlay,
	const double *scales, const double *weights, const int *modes, uint8_t *rgba)
{
	int tw, th, dx, dy, w, h, minx, miny;
	uint8_t *planes = NULL;
	size_t area;
	int i, r, c, y, x;
	if (!ok_g(g) || n < 1 || freq < 1 || tile < 2 || !rgba) return -1;
	if (nlay < 1 || nlay > MAX_LAY || !scales || !weights || !modes) return -1;
	area = (size_t)tile * (size_t)tile;
	planes = (uint8_t *)malloc((size_t)nlay * area);
	if (!planes) return -1;
	for (i = 0; i < nlay; i++) {
		if (make_plane(scales[i], seed, freq, tile, modes[i], planes + (size_t)i * area) != 0) {
			free(planes);
			return -1;
		}
	}
	geom(g, &tw, &th, &dx, &dy);
	bounds(n, tw, th, dx, dy, &w, &h, &minx, &miny);
	fill_mag(rgba, w, h);
	for (r = 0; r < n; r++) {
		for (c = 0; c < n; c++) {
			int cx = (c - r) * dx;
			int cy = (c + r) * dy;
			int ox = cx - tw / 2 - minx;
			int oy = cy - th / 2 - miny;
			for (y = 0; y < th; y++) {
				for (x = 0; x < tw; x++) {
					double bx, by, v;
					int sx, sy;
					uint8_t g8;
					if (!in_diam((double)x + 0.5, (double)y + 0.5, tw, th)) continue;
					sx = ox + x;
					sy = oy + y;
					if (sx < 0 || sy < 0 || sx >= w || sy >= h) continue;
					buv(r, c, x, y, tw, th, dx, dy, &bx, &by);
					v = blend_at(planes, tile, nlay, weights, modes, bx, by, n);
					if (v < 0.0) v = 0.0;
					if (v > 1.0) v = 1.0;
					g8 = (uint8_t)(v * 255.0 + 0.5);
					put_px(rgba, w, sx, sy, g8);
				}
			}
		}
	}
	free(planes);
	return 0;
}

int tm_tile2 (const uint8_t *src, int sw, int sh, int g, int n, uint8_t *dst)
{
	int tw, th, dx, dy;
	int sminx, sminy, sw0, sh0;
	int dminx, dminy, dw, dh;
	int r, c, y, x;
	int n2;
	if (!ok_g(g) || n < 1 || !src || !dst) return -1;
	geom(g, &tw, &th, &dx, &dy);
	bounds(n, tw, th, dx, dy, &sw0, &sh0, &sminx, &sminy);
	if (sw0 != sw || sh0 != sh) return -1;
	n2 = n * 2;
	bounds(n2, tw, th, dx, dy, &dw, &dh, &dminx, &dminy);
	fill_mag(dst, dw, dh);
	for (r = 0; r < n2; r++) {
		for (c = 0; c < n2; c++) {
			int sr = r % n;
			int sc = c % n;
			int scx = (sc - sr) * dx;
			int scy = (sc + sr) * dy;
			int sox = scx - tw / 2 - sminx;
			int soy = scy - th / 2 - sminy;
			int dcx = (c - r) * dx;
			int dcy = (c + r) * dy;
			int dox = dcx - tw / 2 - dminx;
			int doy = dcy - th / 2 - dminy;
			for (y = 0; y < th; y++) {
				for (x = 0; x < tw; x++) {
					int ssx, ssy, dsx, dsy;
					const uint8_t *sp;
					if (!in_diam((double)x + 0.5, (double)y + 0.5, tw, th)) continue;
					ssx = sox + x;
					ssy = soy + y;
					dsx = dox + x;
					dsy = doy + y;
					if (ssx < 0 || ssy < 0 || ssx >= sw || ssy >= sh) continue;
					if (dsx < 0 || dsy < 0 || dsx >= dw || dsy >= dh) continue;
					sp = src + ((size_t)ssy * (size_t)sw + (size_t)ssx) * 4;
					memcpy(dst + ((size_t)dsy * (size_t)dw + (size_t)dsx) * 4, sp, 4);
				}
			}
		}
	}
	return 0;
}

/*==============================================================================================================================*/
