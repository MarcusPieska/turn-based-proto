#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { T_NONE = 0, T_SEMI = 1, T_OPAQUE = 2, T_ROOT = 3 };

static unsigned rd16 (const uint8_t *p)
{
	return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static double now_sec (const struct timespec *a, const struct timespec *b)
{
	return (double)(b->tv_sec - a->tv_sec) + (double)(b->tv_nsec - a->tv_nsec) * 1e-9;
}

static void tex_at (const uint8_t *t, int tw, int th, int sx, int sy, int *rgb)
{
	int tx = sx % tw, ty = sy % th, k;
	const uint8_t *p;
	if (tx < 0) tx += tw;
	if (ty < 0) ty += th;
	p = t + ((size_t)ty * (size_t)tw + (size_t)tx) * 3;
	for (k = 0; k < 3; k++) rgb[k] = p[k];
}

int tl_ground2 (
	const uint8_t *blob, uint8_t *dst, const uint8_t *tex, int tw, int th, const uint8_t *ftex, int fw, int fh,
	const uint8_t *fcol, const uint8_t *stex, int sw, int sh, const uint16_t *lf, const uint16_t *ls,
	int cell_r, int cell_c, int head, const uint8_t *mask, const uint8_t *lay, const uint8_t *shd, int dw, int dh,
	int ox, int oy, int mode, double *sec)
{
	unsigned oh, cw, y, a, b, e;
	const uint8_t *off, *ent;
	int sx0, sy0;
	struct timespec t0, t1;
	if (!blob || !dst || !tex || !lf || !ls || tw < 1 || th < 1) return -1;
	if (mode && (!mask || !lay || !shd)) return -1;
	oh = rd16(blob);
	cw = rd16(blob + 2);
	off = blob + 8;
	ent = off + (oh + 1) * 2;
	sx0 = 100 * cell_c - 135;
	sy0 = 50 * cell_r - 6;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (y = 0; y < oh; y++) {
		int x = -1;
		a = rd16(off + y * 2);
		b = rd16(off + (y + 1) * 2);
		for (e = a; e < b; e++) {
			const uint8_t *p = ent + e * 4;
			int yf, sx, sy, k, rgb[3], fc[3], tx, ty, dx = 0, dy = 0;
			unsigned wf, ws;
			uint8_t *o;
			size_t di = 0;
			x += p[0];
			if (mode) {
				dx = ox + x;
				dy = oy + (int)y;
				if (dx >= 0 && dy >= 0 && dx < dw && dy < dh) {
					di = (size_t)dy * (size_t)dw + (size_t)dx;
					if (mode == 1 && lay[di * 4 + 3] == 255) continue;
				} else di = (size_t)-1;
			}
			yf = (int)y - head + (int)p[1];
			sx = sx0 + x + (yf << 1);
			sy = sy0 + yf - (x >> 1) - (x & 1);
			tex_at(tex, tw, th, sx, sy, rgb);
			wf = lf[p[3]];
			ws = stex ? ls[p[3]] : 0u;
			if (wf) {
				if (ftex) {
					tex_at(ftex, fw, fh, sx, sy, fc);
					for (k = 0; k < 3; k++) fc[k] = fc[k] ? fc[k] : 1;
				} else
					for (k = 0; k < 3; k++) fc[k] = fcol[k];
				for (k = 0; k < 3; k++) rgb[k] += ((fc[k] - rgb[k]) * (int)wf) >> 8;
			}
			if (ws) {
				tx = sx % sw;
				ty = sy % sh;
				if (tx < 0) tx += sw;
				if (ty < 0) ty += sh;
				{
					const uint8_t *tp = stex + ((size_t)ty * (size_t)sw + (size_t)tx) * 3;
					for (k = 0; k < 3; k++) rgb[k] += (((int)tp[k] - rgb[k]) * (int)ws) >> 8;
				}
			}
			o = dst + ((size_t)y * (size_t)cw + (size_t)x) * 4;
			for (k = 0; k < 3; k++) o[k] = (uint8_t)((rgb[k] * p[2] + 127) / 255);
			o[3] = 255;
			if (mode == 2 && di != (size_t)-1) {
				const uint8_t *lp = lay + di * 4;
				if (lp[3]) {
					for (k = 0; k < 3; k++) o[k] = lp[k];
				} else if (shd[di])
					for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - shd[di]) + 127) / 255);
			}
		}
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (sec) *sec = now_sec(&t0, &t1);
	return 0;
}

int tl_ground (
	const uint8_t *blob, uint8_t *dst, const uint8_t *tex, int tw, int th, const uint8_t *ftex, int fw, int fh,
	const uint8_t *fcol, const uint8_t *stex, int sw, int sh, const uint16_t *lf, const uint16_t *ls,
	int cell_r, int cell_c, int head, double *sec)
{
	return tl_ground2(blob, dst, tex, tw, th, ftex, fw, fh, fcol, stex, sw, sh, lf, ls, cell_r, cell_c, head,
		NULL, NULL, NULL, 0, 0, 0, 0, 0, sec);
}

int tl_sky (const float *zz, int h, int w, int y0, float *sky)
{
	int r, c;
	if (!zz || !sky || h < 1 || w < 1) return -1;
	for (c = 0; c < w; c++) sky[(size_t)h * (size_t)w + (size_t)c] = INFINITY;
	for (r = h - 1; r >= 0; r--)
		for (c = 0; c < w; c++) {
			float z = zz[(size_t)r * (size_t)w + (size_t)c];
			float v = z >= 0.0f ? (float)(y0 + r) - rintf(z) : INFINITY;
			float below = sky[(size_t)(r + 1) * (size_t)w + (size_t)c];
			sky[(size_t)r * (size_t)w + (size_t)c] = v < below ? v : below;
		}
	return 0;
}

static int visible (
	const float *sky, int gh, int gw, int x0, int y0, int gx, int gy, int wx, int wy)
{
	int c = wx - x0, r = gy - y0, cc, row;
	float lim;
	if (c < 0 || c >= gw) return 1;
	if (r < 0) return 1;
	cc = c;
	row = c < gx - x0 ? r : r + 1;
	if (row > gh) row = gh;
	lim = sky[(size_t)row * (size_t)gw + (size_t)cc];
	return (float)wy < lim;
}

int tl_over (
	uint8_t *dst, int dw, int dh, int minx, int miny, const int32_t *trees, int nt, const uint8_t *spr, const int32_t *soff,
	const int32_t *sdim, int ns, const float *sky, int gh, int gw, int x0, int y0, uint8_t *mask, int mw, int mh, int mx0,
	int my0, double *sec)
{
	int t, i, seen = 0;
	uint8_t *shd;
	struct timespec t0, t1;
	if (!dst || !trees || !spr || !soff || !sdim || !sky || nt < 0) return -1;
	shd = (uint8_t *)calloc((size_t)dw * (size_t)dh, 1);
	if (!shd) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (t = 0; t < nt; t++) {
		int gx = trees[t * 4], gy = trees[t * 4 + 1], v = trees[t * 4 + 3];
		int by = gy - trees[t * 4 + 2], w, h, ox, oy, q;
		const uint8_t *s;
		if (v < 0 || v >= ns) continue;
		w = sdim[v * 4 + 2];
		h = sdim[v * 4 + 3];
		if (w < 1 || h < 1) continue;
		s = spr + soff[v * 2 + 1];
		ox = gx + 1 - w / 2;
		oy = by - h / 2;
		for (q = 0; q < w * h; q++) {
			int a = s[q * 4 + 3], wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			if (a > shd[(size_t)py * (size_t)dw + (size_t)px]) shd[(size_t)py * (size_t)dw + (size_t)px] = (uint8_t)a;
		}
	}
	for (i = 0; i < dw * dh; i++) {
		uint8_t *o = dst + (size_t)i * 4;
		int k;
		if (!shd[i] || (o[0] == 42 && o[1] == 42 && o[2] == 42)) continue;
		for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - shd[i]) + 127) / 255);
	}
	for (t = 0; t < nt; t++) {
		int gx = trees[t * 4], gy = trees[t * 4 + 1], v = trees[t * 4 + 3];
		int by = gy - trees[t * 4 + 2], w, h, ox, oy, q, any = 0;
		const uint8_t *d;
		if (v < 0 || v >= ns) continue;
		w = sdim[v * 4];
		h = sdim[v * 4 + 1];
		d = spr + soff[v * 2];
		ox = gx - w / 2;
		oy = by - h + 1;
		for (q = 0; q < w * h; q++) {
			int a = d[q * 4 + 3], wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny, k;
			uint8_t *o;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			o = dst + ((size_t)py * (size_t)dw + (size_t)px) * 4;
			for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - a) + d[q * 4 + k] * a + 127) / 255);
			any = 1;
			if (mask) {
				int cx = wx - mx0, cy = wy - my0;
				if (cx >= 0 && cy >= 0 && cx < mw && cy < mh) {
					uint8_t *m = mask + (size_t)cy * (size_t)mw + (size_t)cx;
					*m = (uint8_t)((*m & ~3) | (a == 255 ? T_OPAQUE : T_SEMI));
				}
			}
		}
		if (mask) {
			int cx = gx - mx0, cy = gy - my0;
			if (cx >= 0 && cy >= 0 && cx < mw && cy < mh) mask[(size_t)cy * (size_t)mw + (size_t)cx] = T_ROOT;
		}
		seen += any;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	free(shd);
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

int tl_prep (
	uint8_t *dst, int dw, int dh, int minx, int miny, const int32_t *trees, int nt, const uint8_t *spr, const int32_t *soff,
	const int32_t *sdim, int ns, const float *sky, int gh, int gw, int x0, int y0, uint8_t *mask, uint8_t *lay,
	uint8_t *shd, int32_t *lp, uint8_t *lc, int lcap, int32_t *sp, uint8_t *sc, int scap, int *nl, int *nsx, double *sec)
{
	int t, i, seen = 0, n = 0, m = 0, k;
	struct timespec t0, t1;
	if (!dst || !trees || !spr || !sky || !mask || !lay || !shd || !lp || !lc || !sp || !sc) return -1;
	memset(mask, 0, (size_t)dw * (size_t)dh);
	memset(lay, 0, (size_t)dw * (size_t)dh * 4);
	memset(shd, 0, (size_t)dw * (size_t)dh);
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (t = 0; t < nt; t++) {
		int gx = trees[t * 4], gy = trees[t * 4 + 1], v = trees[t * 4 + 3];
		int by = gy - trees[t * 4 + 2], w, h, ox, oy, q;
		const uint8_t *s;
		if (v < 0 || v >= ns) continue;
		w = sdim[v * 4 + 2];
		h = sdim[v * 4 + 3];
		if (w < 1 || h < 1) continue;
		s = spr + soff[v * 2 + 1];
		ox = gx + 1 - w / 2;
		oy = by - h / 2;
		for (q = 0; q < w * h; q++) {
			int a = s[q * 4 + 3], wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
			size_t di;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			di = (size_t)py * (size_t)dw + (size_t)px;
			if (a > shd[di]) shd[di] = (uint8_t)a;
		}
	}
	for (i = 0; i < dw * dh; i++) {
		uint8_t *o = dst + (size_t)i * 4;
		if (!shd[i] || (o[0] == 42 && o[1] == 42 && o[2] == 42)) {
			shd[i] = 0;
			continue;
		}
		for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - shd[i]) + 127) / 255);
	}
	for (t = 0; t < nt; t++) {
		int gx = trees[t * 4], gy = trees[t * 4 + 1], v = trees[t * 4 + 3];
		int by = gy - trees[t * 4 + 2], w, h, ox, oy, q, any = 0;
		const uint8_t *d;
		if (v < 0 || v >= ns) continue;
		w = sdim[v * 4];
		h = sdim[v * 4 + 1];
		d = spr + soff[v * 2];
		ox = gx - w / 2;
		oy = by - h + 1;
		for (q = 0; q < w * h; q++) {
			int a = d[q * 4 + 3], wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
			uint8_t *o, *l;
			size_t di;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			di = (size_t)py * (size_t)dw + (size_t)px;
			o = dst + di * 4;
			l = lay + di * 4;
			for (k = 0; k < 3; k++) {
				int c = l[3] ? l[k] : o[k];
				l[k] = a == 255 ? d[q * 4 + k] : (uint8_t)((c * (255 - a) + d[q * 4 + k] * a + 127) / 255);
				o[k] = a == 255 ? d[q * 4 + k] : (uint8_t)((o[k] * (255 - a) + d[q * 4 + k] * a + 127) / 255);
			}
			l[3] = (uint8_t)(a == 255 ? 255 : (l[3] ? 255 - ((255 - l[3]) * (255 - a) + 127) / 255 : a));
			mask[di] = (uint8_t)(a == 255 ? T_OPAQUE : T_SEMI);
			if (n < lcap) {
				lp[n * 2] = px;
				lp[n * 2 + 1] = py;
				for (k = 0; k < 3; k++) lc[n * 4 + k] = d[q * 4 + k];
				lc[n * 4 + 3] = (uint8_t)a;
				n++;
			}
			any = 1;
		}
		if (gx - minx >= 0 && gy - miny >= 0 && gx - minx < dw && gy - miny < dh)
			mask[(size_t)(gy - miny) * (size_t)dw + (size_t)(gx - minx)] |= 4;
		seen += any;
	}
	for (i = 0; i < dw * dh; i++) {
		if (!(mask[i] & 3)) continue;
		for (k = 0; k < 3; k++) lay[i * 4 + k] = dst[i * 4 + k];
		if (lay[i * 4 + 3] != 255) lay[i * 4 + 3] = 254;
	}
	for (i = 0; i < dw * dh; i++) {
		if (!shd[i] || m >= scap) continue;
		sp[m * 2] = i % dw;
		sp[m * 2 + 1] = i / dw;
		sc[m] = shd[i];
		m++;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (nl) *nl = n;
	if (nsx) *nsx = m;
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

int tl_list (
	uint8_t *dst, int dw, int dh, const int32_t *lp, const uint8_t *lc, int nl, const int32_t *sp, const uint8_t *sc,
	int nsx, double *sec)
{
	int i, k, seen = 0;
	struct timespec t0, t1;
	if (!dst || !lp || !lc || !sp || !sc) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (i = 0; i < nsx; i++) {
		uint8_t *o = dst + ((size_t)sp[i * 2 + 1] * (size_t)dw + (size_t)sp[i * 2]) * 4;
		for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - sc[i]) + 127) / 255);
	}
	for (i = 0; i < nl; i++) {
		uint8_t *o = dst + ((size_t)lp[i * 2 + 1] * (size_t)dw + (size_t)lp[i * 2]) * 4;
		int a = lc[i * 4 + 3];
		for (k = 0; k < 3; k++)
			o[k] = a == 255 ? lc[i * 4 + k] : (uint8_t)((o[k] * (255 - a) + lc[i * 4 + k] * a + 127) / 255);
		seen = 1;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

int tl_rest (uint8_t *dst, int dw, int dh, const uint8_t *lay, const uint8_t *shd, double *sec)
{
	int i, k;
	struct timespec t0, t1;
	if (!dst || !lay || !shd) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (i = 0; i < dw * dh; i++) {
		uint8_t *o = dst + (size_t)i * 4;
		const uint8_t *l = lay + (size_t)i * 4;
		if (o[3]) continue;
		o[0] = 42;
		o[1] = 42;
		o[2] = 42;
		o[3] = 255;
		if (!l[3]) continue;
		for (k = 0; k < 3; k++)
			o[k] = l[3] == 255 ? l[k] : (uint8_t)((o[k] * (255 - l[3]) + l[k] * l[3] + 127) / 255);
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (sec) *sec = now_sec(&t0, &t1);
	return 0;
}

enum { R_TREE = 12, R_SHD = 12, R_LEN = 32 };

static void wr16s (uint8_t *p, int v)
{
	p[0] = (uint8_t)(v & 255);
	p[1] = (uint8_t)((v >> 8) & 255);
}

static int rd16s (const uint8_t *p)
{
	int v = (int)p[0] | ((int)p[1] << 8);
	return v >= 32768 ? v - 65536 : v;
}

static void set_bit (uint8_t *b, int i)
{
	b[i >> 3] |= (uint8_t)(1u << (i & 7));
}

static int get_bit (const uint8_t *b, int i)
{
	return (b[i >> 3] >> (i & 7)) & 1;
}

int tl_bake (
	int dw, int dh, int minx, int miny, const int32_t *trees, int nt, const uint8_t *spr, const int32_t *soff,
	const int32_t *sdim, int ns, const float *sky, int gh, int gw, int x0, int y0, uint8_t *rec, double *sec)
{
	int t, n = 0;
	struct timespec t0, t1;
	if (!trees || !spr || !sdim || !sky || !rec) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (t = 0; t < nt; t++) {
		int gx = trees[t * 4], gy = trees[t * 4 + 1], v = trees[t * 4 + 3];
		int by = gy - trees[t * 4 + 2], w, h, ox, oy, q, any = 0, nb = 0;
		uint8_t *r = rec + (size_t)n * R_LEN;
		const uint8_t *d, *s;
		if (v < 0 || v >= ns) continue;
		memset(r, 0, R_LEN);
		w = sdim[v * 4];
		h = sdim[v * 4 + 1];
		d = spr + soff[v * 2];
		ox = gx - w / 2;
		oy = by - h + 1;
		for (q = 0; q < w * h; q++) {
			int wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
			if (!(d[q * 4 + 3])) continue;
			if (px >= 0 && py >= 0 && px < dw && py < dh && visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) {
				set_bit(r + 8, nb);
				any = 1;
			}
			nb++;
		}
		if (!any) continue;
		w = sdim[v * 4 + 2];
		h = sdim[v * 4 + 3];
		nb = 0;
		if (w > 0 && h > 0) {
			s = spr + soff[v * 2 + 1];
			ox = gx + 1 - w / 2;
			oy = by - h / 2;
			for (q = 0; q < w * h; q++) {
				int wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
				if (!(s[q * 4 + 3])) continue;
				if (px >= 0 && py >= 0 && px < dw && py < dh && visible(sky, gh, gw, x0, y0, gx, gy, wx, wy))
					set_bit(r + 8 + R_TREE, nb);
				nb++;
			}
		}
		wr16s(r, gx - minx);
		wr16s(r + 2, gy - miny);
		wr16s(r + 4, by - miny);
		r[6] = (uint8_t)v;
		n++;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (sec) *sec = now_sec(&t0, &t1);
	return n;
}

int tl_bake_draw (
	uint8_t *dst, int dw, int dh, const uint8_t *rec, int nr, const uint8_t *spr, const int32_t *soff,
	const int32_t *sdim, int ns, double *sec)
{
	int t, i, k, seen = 0;
	uint8_t *shd;
	struct timespec t0, t1;
	if (!dst || !rec || !spr || !sdim) return -1;
	shd = (uint8_t *)calloc((size_t)dw * (size_t)dh, 1);
	if (!shd) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (t = 0; t < nr; t++) {
		const uint8_t *r = rec + (size_t)t * R_LEN;
		int gx = rd16s(r), by = rd16s(r + 4), v = r[6];
		int w, h, ox, oy, q, nb = 0;
		const uint8_t *s;
		if (v >= ns) continue;
		w = sdim[v * 4 + 2];
		h = sdim[v * 4 + 3];
		if (w < 1 || h < 1) continue;
		s = spr + soff[v * 2 + 1];
		ox = gx + 1 - w / 2;
		oy = by - h / 2;
		for (q = 0; q < w * h; q++) {
			int px, py;
			if (!(s[q * 4 + 3])) continue;
			if (!get_bit(r + 8 + R_TREE, nb++)) continue;
			px = ox + q % w;
			py = oy + q / w;
			if (px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (s[q * 4 + 3] > shd[(size_t)py * (size_t)dw + (size_t)px])
				shd[(size_t)py * (size_t)dw + (size_t)px] = s[q * 4 + 3];
		}
	}
	for (i = 0; i < dw * dh; i++) {
		uint8_t *o = dst + (size_t)i * 4;
		if (!shd[i] || (o[0] == 42 && o[1] == 42 && o[2] == 42)) continue;
		for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - shd[i]) + 127) / 255);
	}
	for (t = 0; t < nr; t++) {
		const uint8_t *r = rec + (size_t)t * R_LEN;
		int gx = rd16s(r), by = rd16s(r + 4), v = r[6];
		int w, h, ox, oy, q, nb = 0, any = 0;
		const uint8_t *d;
		if (v >= ns) continue;
		w = sdim[v * 4];
		h = sdim[v * 4 + 1];
		d = spr + soff[v * 2];
		ox = gx - w / 2;
		oy = by - h + 1;
		for (q = 0; q < w * h; q++) {
			int a = d[q * 4 + 3], px, py;
			uint8_t *o;
			if (!a) continue;
			if (!get_bit(r + 8, nb++)) continue;
			px = ox + q % w;
			py = oy + q / w;
			if (px < 0 || py < 0 || px >= dw || py >= dh) continue;
			o = dst + ((size_t)py * (size_t)dw + (size_t)px) * 4;
			for (k = 0; k < 3; k++)
				o[k] = a == 255 ? d[q * 4 + k] : (uint8_t)((o[k] * (255 - a) + d[q * 4 + k] * a + 127) / 255);
			any = 1;
		}
		seen += any;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	free(shd);
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

static void put_pk (uint8_t *p, int px, int py, int code)
{
	wr16s(p, px);
	wr16s(p + 2, py);
	wr16s(p + 4, code);
}

int tl_pack (
	int dw, int dh, int minx, int miny, const int32_t *trees, int nt, const uint8_t *spr, const int32_t *soff,
	const int32_t *sdim, int ns, const float *sky, int gh, int gw, int x0, int y0, uint8_t *tp, int tcap,
	uint8_t *sp, int scap, int *ntx, int *nsx, double *sec)
{
	int t, n = 0, m = 0, seen = 0;
	struct timespec t0, t1;
	if (!trees || !spr || !sdim || !sky || !tp || !sp) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (t = 0; t < nt; t++) {
		int gx = trees[t * 4], gy = trees[t * 4 + 1], v = trees[t * 4 + 3];
		int by = gy - trees[t * 4 + 2], w, h, ox, oy, q, any = 0;
		const uint8_t *d, *s;
		if (v < 0 || v >= ns) continue;
		w = sdim[v * 4 + 2];
		h = sdim[v * 4 + 3];
		if (w > 0 && h > 0) {
			s = spr + soff[v * 2 + 1];
			ox = gx + 1 - w / 2;
			oy = by - h / 2;
			for (q = 0; q < w * h; q++) {
				int wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
				if (!(s[q * 4 + 3])) continue;
				if (px < 0 || py < 0 || px >= dw || py >= dh) continue;
				if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
				if (m < scap) put_pk(sp + m * 6, px, py, v | (q << 4));
				m++;
			}
		}
		w = sdim[v * 4];
		h = sdim[v * 4 + 1];
		d = spr + soff[v * 2];
		ox = gx - w / 2;
		oy = by - h + 1;
		for (q = 0; q < w * h; q++) {
			int wx = ox + q % w, wy = oy + q / w, px = wx - minx, py = wy - miny;
			if (!(d[q * 4 + 3])) continue;
			if (px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			if (n < tcap) put_pk(tp + n * 6, px, py, v | (q << 4));
			n++;
			any = 1;
		}
		seen += any;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (ntx) *ntx = n;
	if (nsx) *nsx = m;
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

int tl_pack_draw (
	uint8_t *dst, int dw, int dh, const uint8_t *tp, int nt, const uint8_t *sp, int nsx, const uint8_t *spr,
	const int32_t *soff, const int32_t *sdim, int ns, double *sec)
{
	int i, k, seen = 0;
	uint8_t *shd;
	struct timespec t0, t1;
	if (!dst || !tp || !sp || !spr || !sdim) return -1;
	shd = (uint8_t *)calloc((size_t)dw * (size_t)dh, 1);
	if (!shd) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (i = 0; i < nsx; i++) {
		int px = rd16s(sp + i * 6), py = rd16s(sp + i * 6 + 2);
		int code = (int)sp[i * 6 + 4] | ((int)sp[i * 6 + 5] << 8), v = code & 15, q = code >> 4, a;
		size_t di;
		if (v >= ns || px < 0 || py < 0 || px >= dw || py >= dh) continue;
		a = spr[soff[v * 2 + 1] + q * 4 + 3];
		di = (size_t)py * (size_t)dw + (size_t)px;
		if (a > shd[di]) shd[di] = (uint8_t)a;
	}
	for (i = 0; i < dw * dh; i++) {
		uint8_t *o = dst + (size_t)i * 4;
		if (!shd[i] || (o[0] == 42 && o[1] == 42 && o[2] == 42)) continue;
		for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - shd[i]) + 127) / 255);
	}
	for (i = 0; i < nt; i++) {
		int px = rd16s(tp + i * 6), py = rd16s(tp + i * 6 + 2);
		int code = (int)tp[i * 6 + 4] | ((int)tp[i * 6 + 5] << 8), v = code & 15, q = code >> 4, a;
		const uint8_t *d;
		uint8_t *o;
		if (v >= ns || px < 0 || py < 0 || px >= dw || py >= dh) continue;
		d = spr + soff[v * 2] + q * 4;
		a = d[3];
		o = dst + ((size_t)py * (size_t)dw + (size_t)px) * 4;
		for (k = 0; k < 3; k++)
			o[k] = a == 255 ? d[k] : (uint8_t)((o[k] * (255 - a) + d[k] * a + 127) / 255);
		seen = 1;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	free(shd);
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

int tl_xy (
	uint8_t *dst, int dw, int dh, int minx, int miny, const uint8_t *xy, int n, const int32_t *org, int nt,
	const float *zz, int gh, int gw, int x0, int y0, int ns,
	const int16_t *spx, const uint8_t *spc, const int32_t *spo, const int32_t *spn,
	const int16_t *shx, const uint8_t *shc, const int32_t *sho, const int32_t *shn, const float *sky, uint8_t *shd,
	double *sec)
{
	int t, seen = 0, own = 0;
	struct timespec t0, t1;
	if (!dst || !xy || !org || !zz || !spx || !spc || !spo || !spn || !shx || !shc || !sho || !shn || !sky || n < 0
		|| nt < 1)
		return -1;
	if (!shd) {
		shd = (uint8_t *)calloc((size_t)dw * (size_t)dh, 1);
		if (!shd) return -1;
		own = 1;
	} else
		memset(shd, 0, (size_t)dw * (size_t)dh);
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (t = 0; t < n; t++) {
		int ti = xy[t * 3 + 2] >> 4, v = xy[t * 3 + 2] & 15;
		int gx, gy, by, q, rr, cc;
		if (ti >= nt || v >= ns) continue;
		gx = org[ti * 2] + xy[t * 3];
		gy = org[ti * 2 + 1] + xy[t * 3 + 1];
		rr = gy - y0;
		cc = gx - x0;
		if (rr < 0 || cc < 0 || rr >= gh || cc >= gw || zz[(size_t)rr * (size_t)gw + (size_t)cc] < 0.0f) continue;
		by = gy - (int)rintf(zz[(size_t)rr * (size_t)gw + (size_t)cc]);
		for (q = 0; q < shn[v]; q++) {
			int i0 = sho[v] + q, a = shc[i0 * 4 + 3];
			int wx = gx + shx[i0 * 2], wy = by + shx[i0 * 2 + 1], px = wx - minx, py = wy - miny, k;
			size_t di;
			uint8_t *o;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			di = (size_t)py * (size_t)dw + (size_t)px;
			if (shd[di]) continue;
			shd[di] = 1;
			o = dst + di * 4;
			if (o[0] == 42 && o[1] == 42 && o[2] == 42) continue;
			for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - a) + 127) / 255);
		}
	}
	for (t = 0; t < n; t++) {
		int ti = xy[t * 3 + 2] >> 4, v = xy[t * 3 + 2] & 15;
		int gx, gy, by, q, rr, cc, any = 0;
		if (ti >= nt || v >= ns) continue;
		gx = org[ti * 2] + xy[t * 3];
		gy = org[ti * 2 + 1] + xy[t * 3 + 1];
		rr = gy - y0;
		cc = gx - x0;
		if (rr < 0 || cc < 0 || rr >= gh || cc >= gw || zz[(size_t)rr * (size_t)gw + (size_t)cc] < 0.0f) continue;
		by = gy - (int)rintf(zz[(size_t)rr * (size_t)gw + (size_t)cc]);
		for (q = 0; q < spn[v]; q++) {
			int i0 = spo[v] + q, a = spc[i0 * 4 + 3];
			int wx = gx + spx[i0 * 2], wy = by + spx[i0 * 2 + 1], px = wx - minx, py = wy - miny, k;
			uint8_t *o;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			o = dst + ((size_t)py * (size_t)dw + (size_t)px) * 4;
			for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - a) + spc[i0 * 4 + k] * a + 127) / 255);
			any = 1;
		}
		seen += any;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (own) free(shd);
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

static int xy_keep (
	int gx, int gy, int by, int v, const int16_t *spx, const int32_t *spo, const int32_t *spn,
	const int16_t *shx, const int32_t *sho, const int32_t *shn, const float *sky, int gh, int gw, int x0, int y0)
{
	int q;
	for (q = 0; q < spn[v]; q++) {
		int i0 = spo[v] + q, wx = gx + spx[i0 * 2], wy = by + spx[i0 * 2 + 1];
		if (visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) return 1;
	}
	for (q = 0; q < shn[v]; q++) {
		int i0 = sho[v] + q, wx = gx + shx[i0 * 2], wy = by + shx[i0 * 2 + 1];
		if (visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) return 1;
	}
	return 0;
}

int tl_xcull (
	const uint8_t *xy, int n, const int32_t *org, int nt, const float *zz, int gh, int gw, int x0, int y0, int ns,
	const int16_t *spx, const int32_t *spo, const int32_t *spn, const int16_t *shx, const int32_t *sho,
	const int32_t *shn, const float *sky, uint8_t *out)
{
	int t, m = 0;
	if (!xy || !org || !zz || !spx || !spo || !spn || !shx || !sho || !shn || !sky || !out || n < 0 || nt < 1)
		return -1;
	for (t = 0; t < n; t++) {
		int ti = xy[t * 3 + 2] >> 4, v = xy[t * 3 + 2] & 15;
		int gx, gy, by, rr, cc;
		if (ti >= nt || v >= ns) continue;
		gx = org[ti * 2] + xy[t * 3];
		gy = org[ti * 2 + 1] + xy[t * 3 + 1];
		rr = gy - y0;
		cc = gx - x0;
		if (rr < 0 || cc < 0 || rr >= gh || cc >= gw || zz[(size_t)rr * (size_t)gw + (size_t)cc] < 0.0f) continue;
		by = gy - (int)rintf(zz[(size_t)rr * (size_t)gw + (size_t)cc]);
		if (!xy_keep(gx, gy, by, v, spx, spo, spn, shx, sho, shn, sky, gh, gw, x0, y0)) continue;
		out[m * 3] = xy[t * 3];
		out[m * 3 + 1] = xy[t * 3 + 1];
		out[m * 3 + 2] = xy[t * 3 + 2];
		m++;
	}
	return m;
}

int tl_xvis (
	int dw, int dh, int minx, int miny, const uint8_t *xy, int n, const int32_t *org, int nt,
	const float *zz, int gh, int gw, int x0, int y0, int ns,
	const int16_t *spx, const uint8_t *spc, const int32_t *spo, const int32_t *spn,
	const int16_t *shx, const uint8_t *shc, const int32_t *sho, const int32_t *shn, const float *sky,
	uint8_t *tp, int tcap, uint8_t *sp, int scap, int *ntx, int *nsx)
{
	int t, nt_ = 0, ns_ = 0, seen = 0;
	uint8_t *shd;
	if (!xy || !org || !zz || !spx || !spc || !spo || !spn || !shx || !shc || !sho || !shn || !sky || !tp || !sp)
		return -1;
	shd = (uint8_t *)calloc((size_t)dw * (size_t)dh, 1);
	if (!shd) return -1;
	for (t = 0; t < n; t++) {
		int ti = xy[t * 3 + 2] >> 4, v = xy[t * 3 + 2] & 15;
		int gx, gy, by, q, rr, cc;
		if (ti >= nt || v >= ns) continue;
		gx = org[ti * 2] + xy[t * 3];
		gy = org[ti * 2 + 1] + xy[t * 3 + 1];
		rr = gy - y0;
		cc = gx - x0;
		if (rr < 0 || cc < 0 || rr >= gh || cc >= gw || zz[(size_t)rr * (size_t)gw + (size_t)cc] < 0.0f) continue;
		by = gy - (int)rintf(zz[(size_t)rr * (size_t)gw + (size_t)cc]);
		for (q = 0; q < shn[v]; q++) {
			int i0 = sho[v] + q, a = shc[i0 * 4 + 3];
			int wx = gx + shx[i0 * 2], wy = by + shx[i0 * 2 + 1], px = wx - minx, py = wy - miny;
			size_t di;
			uint8_t *e;
			if (!a || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			di = (size_t)py * (size_t)dw + (size_t)px;
			if (shd[di]) continue;
			shd[di] = 1;
			if (ns_ < scap) {
				e = sp + ns_ * 5;
				e[0] = (uint8_t)(px & 255);
				e[1] = (uint8_t)((px >> 8) & 255);
				e[2] = (uint8_t)(py & 255);
				e[3] = (uint8_t)((py >> 8) & 255);
				e[4] = (uint8_t)a;
			}
			ns_++;
		}
	}
	for (t = 0; t < n; t++) {
		int ti = xy[t * 3 + 2] >> 4, v = xy[t * 3 + 2] & 15;
		int gx, gy, by, q, rr, cc, any = 0;
		if (ti >= nt || v >= ns) continue;
		gx = org[ti * 2] + xy[t * 3];
		gy = org[ti * 2 + 1] + xy[t * 3 + 1];
		rr = gy - y0;
		cc = gx - x0;
		if (rr < 0 || cc < 0 || rr >= gh || cc >= gw || zz[(size_t)rr * (size_t)gw + (size_t)cc] < 0.0f) continue;
		by = gy - (int)rintf(zz[(size_t)rr * (size_t)gw + (size_t)cc]);
		for (q = 0; q < spn[v]; q++) {
			int i0 = spo[v] + q;
			int wx = gx + spx[i0 * 2], wy = by + spx[i0 * 2 + 1], px = wx - minx, py = wy - miny, k;
			uint8_t *e;
			if (!spc[i0 * 4 + 3] || px < 0 || py < 0 || px >= dw || py >= dh) continue;
			if (!visible(sky, gh, gw, x0, y0, gx, gy, wx, wy)) continue;
			if (nt_ < tcap) {
				e = tp + nt_ * 8;
				e[0] = (uint8_t)(px & 255);
				e[1] = (uint8_t)((px >> 8) & 255);
				e[2] = (uint8_t)(py & 255);
				e[3] = (uint8_t)((py >> 8) & 255);
				for (k = 0; k < 4; k++) e[4 + k] = spc[i0 * 4 + k];
			}
			nt_++;
			any = 1;
		}
		seen += any;
	}
	free(shd);
	if (ntx) *ntx = nt_;
	if (nsx) *nsx = ns_;
	return seen;
}

int tl_xdraw (
	uint8_t *dst, int dw, int dh, const uint8_t *tp, int nt, const uint8_t *sp, int nsx, double *sec)
{
	int i, k, seen = 0;
	struct timespec t0, t1;
	if (!dst || !tp || !sp || nt < 0 || nsx < 0) return -1;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (i = 0; i < nsx; i++) {
		int px = (int)sp[i * 5] | ((int)sp[i * 5 + 1] << 8), py = (int)sp[i * 5 + 2] | ((int)sp[i * 5 + 3] << 8);
		int a = sp[i * 5 + 4];
		uint8_t *o;
		if (px < 0 || py < 0 || px >= dw || py >= dh) continue;
		o = dst + ((size_t)py * (size_t)dw + (size_t)px) * 4;
		if (o[0] == 42 && o[1] == 42 && o[2] == 42) continue;
		for (k = 0; k < 3; k++) o[k] = (uint8_t)((o[k] * (255 - a) + 127) / 255);
	}
	for (i = 0; i < nt; i++) {
		int px = (int)tp[i * 8] | ((int)tp[i * 8 + 1] << 8), py = (int)tp[i * 8 + 2] | ((int)tp[i * 8 + 3] << 8);
		int a = tp[i * 8 + 7];
		uint8_t *o;
		if (px < 0 || py < 0 || px >= dw || py >= dh) continue;
		o = dst + ((size_t)py * (size_t)dw + (size_t)px) * 4;
		for (k = 0; k < 3; k++)
			o[k] = (uint8_t)((o[k] * (255 - a) + tp[i * 8 + 4 + k] * a + 127) / 255);
		seen = 1;
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (sec) *sec = now_sec(&t0, &t1);
	return seen;
}

int tl_sheet (
	uint8_t *dst, int dw, int dh, const float *zz, int gh, int gw, int x0, int y0, const int32_t *tr, int nt, int ns,
	const int16_t *spx, const int32_t *spo, const int32_t *spn, const int16_t *shx, const int32_t *sho, const int32_t *shn,
	const float *sky, int cull)
{
	int r, c, t, keep = 0;
	if (!dst || !zz || dw < 1 || dh < 1 || gh < 1 || gw < 1 || nt < 0) return -1;
	if (cull && (!spx || !spo || !spn || !shx || !sho || !shn || !sky || ns < 1)) return -1;
	if (nt > 0 && !tr) return -1;
	for (r = 0; r < dh; r++) {
		for (c = 0; c < dw; c++) {
			uint8_t *o = dst + ((size_t)r * (size_t)dw + (size_t)c) * 4;
			int on = r < gh && c < gw && zz[(size_t)r * (size_t)gw + (size_t)c] >= 0.0f;
			o[0] = 255;
			o[1] = on ? 255 : 0;
			o[2] = 255;
			o[3] = 255;
		}
	}
	for (t = 0; t < nt; t++) {
		int gx = tr[t * 4], gy = tr[t * 4 + 1], v = tr[t * 4 + 3];
		int rr = gy - y0, cc = gx - x0, by;
		uint8_t *o;
		if (v < 0 || v >= ns) continue;
		if (rr < 0 || cc < 0 || rr >= gh || cc >= gw || zz[(size_t)rr * (size_t)gw + (size_t)cc] < 0.0f) continue;
		if (cull) {
			by = gy - (int)rintf(zz[(size_t)rr * (size_t)gw + (size_t)cc]);
			if (!xy_keep(gx, gy, by, v, spx, spo, spn, shx, sho, shn, sky, gh, gw, x0, y0)) continue;
		}
		if (cc >= dw || rr >= dh) continue;
		o = dst + ((size_t)rr * (size_t)dw + (size_t)cc) * 4;
		o[0] = o[1] = o[2] = 0;
		o[3] = 255;
		keep++;
	}
	return keep;
}

