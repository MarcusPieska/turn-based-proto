/*==============================================================================================================================*/
/*=> - facing shade and z-lift for one container cell -                                                                         */
/*==============================================================================================================================*/

#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define UW 100
#define UH 50
#define DX 50
#define DY 25
#define PAD 12

/*==============================================================================================================================*/
/*=> - Height, normals, grassland sample -                                                                                      */
/*==============================================================================================================================*/

static double clip01 (double v)
{
	if (v < 0.0) return 0.0;
	if (v > 1.0) return 1.0;
	return v;
}

static int FACE_H = 8;
static int SNOW_H = 20;
static const double BAND_BIT = 0.08;
static int FACE_R = 154;
static int FACE_G = 98;
static int FACE_B = 56;
static double FACE_M = 0.0;

static int mag (const uint8_t *p)
{
	return p[0] == 255 && p[1] == 0 && p[2] == 255;
}

static int any_land (const uint8_t *cell, int n)
{
	int i;
	for (i = 0; i < n; i++) if (!mag(cell + (size_t)i * 4)) return 1;
	return 0;
}

static void put_mag (uint8_t *p)
{
	p[0] = 255;
	p[1] = 0;
	p[2] = 255;
	p[3] = 255;
}

static void fill_mag (uint8_t *rgba, int n)
{
	int i;
	for (i = 0; i < n; i++) put_mag(rgba + (size_t)i * 4);
}

static void fill_edge (
	const double *height, const uint8_t *mask, int th, int tw, int passes, double *out)
{
	size_t n = (size_t)th * (size_t)tw;
	uint8_t *ok = (uint8_t *)malloc(n);
	int p, y, x, k;
	const int dy[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
	const int dx[8] = {0, 0, -1, 1, -1, 1, -1, 1};
	if (!ok) {
		memcpy(out, height, n * sizeof(double));
		return;
	}
	for (k = 0; k < (int)n; k++) {
		out[k] = height[k];
		ok[k] = mask[k] ? 1 : 0;
	}
	for (p = 0; p < passes; p++) {
		double *acc = (double *)calloc(n, sizeof(double));
		double *cnt = (double *)calloc(n, sizeof(double));
		uint8_t *nxt = (uint8_t *)malloc(n);
		if (!acc || !cnt || !nxt) {
			free(acc);
			free(cnt);
			free(nxt);
			free(ok);
			return;
		}
		memcpy(nxt, ok, n);
		for (k = 0; k < 8; k++) {
			int dyy = dy[k], dxx = dx[k];
			int y0 = dyy > 0 ? dyy : 0;
			int y1 = dyy < 0 ? th + dyy : th;
			int x0 = dxx > 0 ? dxx : 0;
			int x1 = dxx < 0 ? tw + dxx : tw;
			for (y = y0; y < y1; y++) {
				for (x = x0; x < x1; x++) {
					int sy = y - dyy, sx = x - dxx;
					size_t di = (size_t)y * (size_t)tw + (size_t)x;
					size_t si = (size_t)sy * (size_t)tw + (size_t)sx;
					if (!ok[si]) continue;
					acc[di] += out[si];
					cnt[di] += 1.0;
				}
			}
		}
		for (k = 0; k < (int)n; k++) {
			if (!ok[k] && cnt[k] > 0.0) {
				out[k] = acc[k] / cnt[k];
				nxt[k] = 1;
			}
		}
		memcpy(ok, nxt, n);
		free(acc);
		free(cnt);
		free(nxt);
	}
	free(ok);
}

static void face_lit (
	const double *height, const uint8_t *mask, int th, int tw, double lift,
	double lx, double ly, double lz, double intensity, double ambient, double *out)
{
	double *filled = (double *)malloc((size_t)th * (size_t)tw * sizeof(double));
	double y_scale, flat, ln;
	int y, x;
	if (!filled) {
		memset(out, 0, (size_t)th * (size_t)tw * sizeof(double));
		return;
	}
	fill_edge(height, mask, th, tw, 2, filled);
	y_scale = th > 0 ? (double)tw / (double)th : 1.0;
	ln = sqrt(lx * lx + ly * ly + lz * lz);
	if (ln < 1e-12) {
		lx = 1.0;
		ly = 0.5;
		lz = 2.0;
		ln = sqrt(1.0 + 0.25 + 4.0);
	}
	lx /= ln;
	ly /= ln;
	lz /= ln;
	flat = intensity * (lz > 1e-6 ? lz : 1e-6);
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			double zx = 0.0, zy = 0.0, nx, ny, nz, nn, ndotl, raw, rel, lit;
			if (!mask[i]) {
				out[i] = 0.0;
				continue;
			}
			if (x > 0 && x < tw - 1)
				zx = (filled[i + 1] - filled[i - 1]) * 0.5 * lift;
			if (y > 0 && y < th - 1)
				zy = (filled[i + (size_t)tw] - filled[i - (size_t)tw]) * 0.5 * lift;
			nx = -zx * y_scale;
			ny = -zy;
			nz = y_scale;
			nn = sqrt(nx * nx + ny * ny + nz * nz);
			if (nn < 1e-12) nn = 1e-12;
			nx /= nn;
			ny /= nn;
			nz /= nn;
			ndotl = nx * lx + ny * ly + nz * lz;
			if (ndotl < 0.0) ndotl = 0.0;
			raw = intensity * ndotl;
			rel = raw / flat;
			lit = ambient + (1.0 - ambient) * rel;
			out[i] = clip01(lit);
		}
	}
	free(filled);
}

static void sample_tex (
	const uint8_t *tex, int tw, int th, int r, int c, int x, int y, double *rgb)
{
	double ox = (double)x - (double)PAD + 0.5 - (double)(UW / 2);
	double oy = (double)y - (double)PAD + 0.5 - (double)(UH / 2);
	double ix = (double)(c - r) * (double)DX + ox;
	double iy = (double)(c + r) * (double)DY + oy;
	double bx = 0.5 * (ix / (double)DX + iy / (double)DY);
	double by = 0.5 * (iy / (double)DY - ix / (double)DX);
	int sx = (int)floor(bx * (double)UW);
	int sy = (int)floor(by * (double)UH);
	const uint8_t *p;
	sx %= tw;
	sy %= th;
	if (sx < 0) sx += tw;
	if (sy < 0) sy += th;
	p = tex + ((size_t)sy * (size_t)tw + (size_t)sx) * 3;
	rgb[0] = (double)p[0];
	rgb[1] = (double)p[1];
	rgb[2] = (double)p[2];
}

/*==============================================================================================================================*/
/*=> - Z-lift -                                                                                                                 */
/*==============================================================================================================================*/

static int in_keep (int x, int y, int steps)
{
	double dx = (double)(x - PAD) + 0.5 - (double)(UW / 2);
	double dy = (double)(y - PAD) + 0.5 - (double)(UH / 2);
	double lim = (double)(UW / 2);
	double reach = 2.0 * (double)steps;
	double d[4];
	int i, k;
	d[0] = dx - 2.0 * dy - lim;
	d[1] = dx + 2.0 * dy - lim;
	d[2] = -dx + 2.0 * dy - lim;
	d[3] = -dx - 2.0 * dy - lim;
	for (i = 0; i < 4; i++) if (d[i] > 0.0) break;
	if (i == 4) return 1;
	for (k = 0; k < 4; k++) if (k != i && d[k] > 0.0) return 0;
	return d[i] <= reach;
}

static void lift_paint (
	const double *height, const uint8_t *mask, int th, int tw,
	const uint8_t *foot, int pad, int oh, double lift, uint8_t *out, uint8_t *dz)
{
	size_t cn = (size_t)oh * (size_t)tw;
	size_t tn = (size_t)th * (size_t)tw;
	double *zbuf = (double *)malloc(cn * sizeof(double));
	int *top_y = (int *)malloc(tn * sizeof(int));
	double *top_z = (double *)malloc(tn * sizeof(double));
	uint8_t *top_c = (uint8_t *)malloc(tn * 4);
	int *order = (int *)malloc(tn * sizeof(int));
	int npts = 0, i, x, yf;
	size_t k;
	if (!zbuf || !top_y || !top_z || !top_c || !order) {
		free(zbuf);
		free(top_y);
		free(top_z);
		free(top_c);
		free(order);
		return;
	}
	for (k = 0; k < cn; k++) {
		put_mag(out + k * 4);
		zbuf[k] = -1.0;
	}
	if (dz) memset(dz, 0, cn);
	for (k = 0; k < tn; k++) {
		top_y[k] = -1;
		top_z[k] = -1.0;
	}
	for (yf = 0; yf < th; yf++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)yf * (size_t)tw + (size_t)x;
			double hv;
			int lift_i, sy;
			size_t so;
			if (!mask[i]) continue;
			hv = clip01(height[i]);
			lift_i = (int)(hv * lift + 0.5);
			if (lift_i < 0) lift_i = 0;
			sy = pad + yf - lift_i;
			order[npts++] = (int)i;
			top_y[i] = sy;
			top_z[i] = hv;
			so = i * 4;
			top_c[so] = foot[so];
			top_c[so + 1] = foot[so + 1];
			top_c[so + 2] = foot[so + 2];
			top_c[so + 3] = foot[so + 3];
		}
	}
	if (npts > 1) {
		int cnt[256];
		int cursor[256];
		int *sorted;
		int b, acc;
		memset(cnt, 0, sizeof(cnt));
		for (i = 0; i < npts; i++) {
			int binv = (int)(top_z[order[i]] * 255.0 + 0.5);
			if (binv < 0) binv = 0;
			if (binv > 255) binv = 255;
			cnt[binv]++;
		}
		acc = 0;
		for (b = 0; b < 256; b++) {
			cursor[b] = acc;
			acc += cnt[b];
		}
		sorted = (int *)malloc((size_t)npts * sizeof(int));
		if (!sorted) {
			free(zbuf);
			free(top_y);
			free(top_z);
			free(top_c);
			free(order);
			return;
		}
		for (i = 0; i < npts; i++) {
			int idx = order[i];
			int binv = (int)(top_z[idx] * 255.0 + 0.5);
			if (binv < 0) binv = 0;
			if (binv > 255) binv = 255;
			sorted[cursor[binv]++] = idx;
		}
		memcpy(order, sorted, (size_t)npts * sizeof(int));
		free(sorted);
	}
	for (i = 0; i < npts; i++) {
		size_t idx = (size_t)order[i];
		int sy;
		size_t so, di;
		double h;
		x = (int)(idx % (size_t)tw);
		yf = (int)(idx / (size_t)tw);
		h = top_z[idx];
		sy = top_y[idx];
		so = idx * 4;
		if (sy < 0 || sy >= oh) continue;
		di = (size_t)sy * (size_t)tw + (size_t)x;
		if (h < zbuf[di]) continue;
		zbuf[di] = h;
		out[di * 4] = top_c[so];
		out[di * 4 + 1] = top_c[so + 1];
		out[di * 4 + 2] = top_c[so + 2];
		out[di * 4 + 3] = 255;
		if (dz) {
			int dlt = pad + yf - sy;
			if (dlt < 0) dlt = 0;
			if (dlt > 255) dlt = 255;
			dz[di] = (uint8_t)dlt;
		}
	}
	for (x = 0; x < tw; x++) {
		int prev = -1;
		for (yf = 0; yf < th; yf++) {
			size_t i = (size_t)yf * (size_t)tw + (size_t)x;
			int y0, y1, a, b, y;
			double za, zb;
			if (!mask[i] || top_y[i] < 0) continue;
			if (prev < 0) {
				prev = yf;
				continue;
			}
			if (yf != prev + 1) {
				prev = yf;
				continue;
			}
			y0 = top_y[(size_t)prev * (size_t)tw + (size_t)x];
			y1 = top_y[i];
			if (y1 < y0) {
				int t = y0;
				y0 = y1;
				y1 = t;
				a = yf;
				b = prev;
			} else {
				a = prev;
				b = yf;
			}
			if (y1 - y0 <= 1) {
				prev = yf;
				continue;
			}
			za = top_z[(size_t)a * (size_t)tw + (size_t)x];
			zb = top_z[(size_t)b * (size_t)tw + (size_t)x];
			for (y = y0 + 1; y < y1; y++) {
				double t = (double)(y - y0) / (double)(y1 - y0);
				double h = za + (zb - za) * t;
				size_t di, ca, cb;
				int c0, c1, c2;
				if (y < 0 || y >= oh) continue;
				di = (size_t)y * (size_t)tw + (size_t)x;
				if (h < zbuf[di]) continue;
				zbuf[di] = h;
				ca = ((size_t)a * (size_t)tw + (size_t)x) * 4;
				cb = ((size_t)b * (size_t)tw + (size_t)x) * 4;
				c0 = (int)((double)top_c[ca] + ((double)top_c[cb] - (double)top_c[ca]) * t + 0.5);
				c1 = (int)((double)top_c[ca + 1] + ((double)top_c[cb + 1] - (double)top_c[ca + 1]) * t + 0.5);
				c2 = (int)((double)top_c[ca + 2] + ((double)top_c[cb + 2] - (double)top_c[ca + 2]) * t + 0.5);
				if (c0 < 0) c0 = 0;
				if (c0 > 255) c0 = 255;
				if (c1 < 0) c1 = 0;
				if (c1 > 255) c1 = 255;
				if (c2 < 0) c2 = 0;
				if (c2 > 255) c2 = 255;
				out[di * 4] = (uint8_t)c0;
				out[di * 4 + 1] = (uint8_t)c1;
				out[di * 4 + 2] = (uint8_t)c2;
				out[di * 4 + 3] = 255;
				if (dz) {
					int ys = (int)((double)a + ((double)b - (double)a) * t + 0.5);
					int dlt = ys + pad - y;
					if (dlt < 0) dlt = 0;
					if (dlt > 255) dlt = 255;
					dz[di] = (uint8_t)dlt;
				}
			}
			prev = yf;
		}
	}
	free(zbuf);
	free(top_y);
	free(top_z);
	free(top_c);
	free(order);
}

/*==============================================================================================================================*/
/*=> - Contour border, 1 px on the two top edges, 80% clear -                                                                   */
/*==============================================================================================================================*/

static int outside (const uint8_t *src, int th, int tw, int x, int y)
{
	if (x < 0 || y < 0 || x >= tw || y >= th) return 1;
	return mag(src + ((size_t)y * (size_t)tw + (size_t)x) * 4);
}

static void lift_border (
	const uint8_t *src, int th, int tw, int br, int bg, int bb, uint8_t *out)
{
	int y, x, av;
	if (br < 0) br = 0;
	if (bg < 0) bg = 0;
	if (bb < 0) bb = 0;
	if (br > 255) br = 255;
	if (bg > 255) bg = 255;
	if (bb > 255) bb = 255;
	av = (int)(255.0 * 0.1 + 0.5);
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i4 = ((size_t)y * (size_t)tw + (size_t)x) * 4;
			int top;
			if (outside(src, th, tw, x, y)) {
				put_mag(out + i4);
				continue;
			}
			top = outside(src, th, tw, x - 1, y - 1)
				|| outside(src, th, tw, x, y - 1)
				|| outside(src, th, tw, x + 1, y - 1);
			if (!top) {
				put_mag(out + i4);
				continue;
			}
			out[i4] = (uint8_t)br;
			out[i4 + 1] = (uint8_t)bg;
			out[i4 + 2] = (uint8_t)bb;
			out[i4 + 3] = (uint8_t)av;
		}
	}
}

/*==============================================================================================================================*/
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

int lf_head (int ch, double lift, int *oh, int *head)
{
	int h;
	if (!oh || !head || ch < 1) return -1;
	h = (int)ceil(lift) + 2;
	if (h < 2) h = 2;
	*head = h;
	*oh = ch + h;
	return 0;
}

int lf_span (
	const uint8_t *hill, const uint8_t *mtn, int n, double h_lift, double m_lift,
	double *hill_peak, double *add_peak, double *max_peak)
{
	int i;
	double hp, ap, mp;
	if (!hill || !mtn || !hill_peak || !add_peak || !max_peak || n < 1) return -1;
	hp = 0.0;
	ap = 0.0;
	mp = 0.0;
	for (i = 0; i < n; i++) {
		const uint8_t *h = hill + (size_t)i * 4;
		const uint8_t *t = mtn + (size_t)i * 4;
		double a = 0.0;
		double b = 0.0;
		double s, m;
		if (!mag(h)) a = (double)h[0] / 255.0 * h_lift;
		if (!mag(t)) b = (double)t[0] / 255.0 * m_lift;
		s = a + b;
		m = a > b ? a : b;
		if (a > hp) hp = a;
		if (s > ap) ap = s;
		if (m > mp) mp = m;
	}
	*hill_peak = hp;
	*add_peak = ap;
	*max_peak = mp;
	return 0;
}

int lf_scale (double h_lift, double m_lift, int mode, double *out)
{
	if (!out || h_lift < 0.0 || m_lift < 0.0 || (mode != 0 && mode != 1)) return -1;
	*out = mode == 1 ? (h_lift > m_lift ? h_lift : m_lift) : h_lift + m_lift;
	return 0;
}

int lf_bands (double hill_peak, double surf_peak)
{
	double bit, face, snow;
	if (hill_peak < 0.0 || surf_peak < hill_peak) return -1;
	bit = hill_peak * BAND_BIT;
	if (bit < 1.0) bit = 1.0;
	face = hill_peak + bit;
	snow = surf_peak - bit;
	if (snow <= face) snow = face + bit;
	FACE_H = (int)ceil(face);
	SNOW_H = (int)ceil(snow);
	if (SNOW_H <= FACE_H) SNOW_H = FACE_H + 1;
	return 0;
}

int lf_margin (double px)
{
	if (px < 0.0) return -1;
	FACE_M = px;
	return 0;
}

int lf_face (int r, int g, int b)
{
	if (r < 0 || r > 255 || g < 0 || g > 255 || b < 0 || b > 255) return -1;
	FACE_R = r;
	FACE_G = g;
	FACE_B = b;
	return 0;
}

int lf_tone (int *face_h, int *snow_h, int *r, int *g, int *b)
{
	if (!face_h || !snow_h || !r || !g || !b) return -1;
	*face_h = FACE_H;
	*snow_h = SNOW_H;
	*r = FACE_R;
	*g = FACE_G;
	*b = FACE_B;
	return 0;
}

static int any_on (const uint8_t *mask, int n)
{
	int i;
	for (i = 0; i < n; i++) if (mask[i]) return 1;
	return 0;
}

static int lift_draw (
	const double *height, const uint8_t *mask, const uint8_t *tint, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th,
	double lift, double lx, double ly, double lz, double intensity, double ambient, int keep_steps,
	uint8_t *shade, uint8_t *proj, uint8_t *border, int br, int bg, int bb,
	int oh, int head, double *sec)
{
	size_t n = (size_t)ch * (size_t)cw;
	double *lit = (double *)malloc(n * sizeof(double));
	uint8_t *keep = (uint8_t *)malloc(n);
	uint8_t *sh_foot = (uint8_t *)malloc(n * 4);
	uint8_t *tx_foot = (uint8_t *)malloc(n * 4);
	int y, x;
	struct timespec t0, t1;
	if (!lit || !keep || !sh_foot || !tx_foot) {
		free(lit);
		free(keep);
		free(sh_foot);
		free(tx_foot);
		return -1;
	}
	face_lit(height, mask, ch, cw, lift, lx, ly, lz, intensity, ambient, lit);
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			size_t i4 = k * 4;
			double s, rgb[3];
			int g;
			if (!mask[k]) continue;
			s = lit[k];
			g = (int)(s * 255.0 + 0.5);
			if (g < 0) g = 0;
			if (g > 255) g = 255;
			sh_foot[i4] = (uint8_t)g;
			sh_foot[i4 + 1] = (uint8_t)g;
			sh_foot[i4 + 2] = (uint8_t)g;
			sh_foot[i4 + 3] = 255;
			if (tint && tint[k]) {
				rgb[0] = (double)FACE_R;
				rgb[1] = (double)FACE_G;
				rgb[2] = (double)FACE_B;
			} else
				sample_tex(tex, tw, th, r, c, x, y, rgb);
			rgb[0] *= s;
			rgb[1] *= s;
			rgb[2] *= s;
			if (rgb[0] > 255.0) rgb[0] = 255.0;
			if (rgb[1] > 255.0) rgb[1] = 255.0;
			if (rgb[2] > 255.0) rgb[2] = 255.0;
			tx_foot[i4] = (uint8_t)(rgb[0] + 0.5);
			tx_foot[i4 + 1] = (uint8_t)(rgb[1] + 0.5);
			tx_foot[i4 + 2] = (uint8_t)(rgb[2] + 0.5);
			tx_foot[i4 + 3] = 255;
		}
	}
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			keep[k] = (mask[k] && in_keep(x, y, keep_steps)) ? 255 : 0;
		}
	}
	lift_paint(height, keep, ch, cw, sh_foot, head, oh, lift, shade, NULL);
	clock_gettime(CLOCK_MONOTONIC, &t0);
	lift_paint(height, keep, ch, cw, tx_foot, head, oh, lift, proj, NULL);
	clock_gettime(CLOCK_MONOTONIC, &t1);
	*sec = (double)(t1.tv_sec - t0.tv_sec) + (double)(t1.tv_nsec - t0.tv_nsec) * 1e-9;
	lift_border(shade, oh, cw, br, bg, bb, border);
	free(lit);
	free(keep);
	free(sh_foot);
	free(tx_foot);
	return 0;
}

static void fill_empty (uint8_t *shade, uint8_t *proj, uint8_t *border, int n, double *sec)
{
	fill_mag(shade, n);
	fill_mag(proj, n);
	fill_mag(border, n);
	*sec = -1.0;
}

int lf_cell (
	const uint8_t *cell, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th,
	double lift, double lx, double ly, double lz, double intensity, double ambient, int keep_steps,
	uint8_t *shade, uint8_t *proj, uint8_t *border, int br, int bg, int bb,
	int oh, int head, double *sec)
{
	size_t n;
	double *height;
	uint8_t *mask;
	int y, x, rc;
	if (!cell || !tex || !shade || !proj || !border || !sec || cw < 1 || ch < 1 || tw < 1 || th < 1) return -1;
	if (oh < ch || head < 0) return -1;
	n = (size_t)ch * (size_t)cw;
	if (!any_land(cell, (int)n)) {
		fill_empty(shade, proj, border, oh * cw, sec);
		return 0;
	}
	height = (double *)malloc(n * sizeof(double));
	mask = (uint8_t *)malloc(n);
	if (!height || !mask) {
		free(height);
		free(mask);
		return -1;
	}
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			const uint8_t *p = cell + k * 4;
			if (mag(p)) {
				height[k] = 0.0;
				mask[k] = 0;
				continue;
			}
			height[k] = (double)p[0] / 255.0;
			mask[k] = 255;
		}
	}
	rc = lift_draw(
		height, mask, NULL, cw, ch, r, c, tex, tw, th, lift, lx, ly, lz, intensity, ambient, keep_steps,
		shade, proj, border, br, bg, bb, oh, head, sec);
	free(height);
	free(mask);
	return rc;
}

static int pair_go (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th, double h_lift, double m_lift, int mode, double lo, double hi,
	double lx, double ly, double lz, double intensity, double ambient, int keep_steps,
	uint8_t *shade, uint8_t *proj, uint8_t *border, int br, int bg, int bb,
	int oh, int head, double *sec)
{
	size_t n;
	double *height, scale;
	uint8_t *mask, *tint;
	int y, x, rc;
	if (!hill || !mtn || !tex || !shade || !proj || !border || !sec) return -1;
	if (cw < 1 || ch < 1 || tw < 1 || th < 1 || oh < ch || head < 0) return -1;
	if (h_lift < 0.0 || m_lift < 0.0 || (mode != 0 && mode != 1)) return -1;
	n = (size_t)ch * (size_t)cw;
	scale = mode == 1 ? (h_lift > m_lift ? h_lift : m_lift) : h_lift + m_lift;
	if (scale < 1e-12) scale = 1e-12;
	height = (double *)malloc(n * sizeof(double));
	mask = (uint8_t *)malloc(n);
	tint = (uint8_t *)malloc(n);
	if (!height || !mask || !tint) {
		free(height);
		free(mask);
		free(tint);
		return -1;
	}
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			const uint8_t *h = hill + k * 4;
			const uint8_t *t = mtn + k * 4;
			int hm = mag(h);
			int tm = mag(t);
			double a = hm ? 0.0 : (double)h[0] / 255.0 * h_lift;
			double b = tm ? 0.0 : (double)t[0] / 255.0 * m_lift;
			double px = mode == 1 ? (a > b ? a : b) : a + b;
			int drop = hm && tm;
			if (!drop && lo >= 0.0 && (tm || px < lo || px >= hi)) drop = 1;
			if (drop) {
				height[k] = 0.0;
				mask[k] = 0;
				tint[k] = 0;
				continue;
			}
			height[k] = px / scale;
			mask[k] = 255;
			tint[k] = (lo < 0.0 && b > (mode == 1 ? a : 0.0) + FACE_M) ? 255 : 0;
		}
	}
	if (!any_on(mask, (int)n)) {
		free(height);
		free(mask);
		free(tint);
		fill_empty(shade, proj, border, oh * cw, sec);
		return 0;
	}
	rc = lift_draw(
		height, mask, tint, cw, ch, r, c, tex, tw, th, scale, lx, ly, lz, intensity, ambient,
		keep_steps, shade, proj, border, br, bg, bb, oh, head, sec);
	free(height);
	free(mask);
	free(tint);
	return rc;
}

int lf_add (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th, double h_lift, double m_lift, double lo, double hi,
	double lx, double ly, double lz, double intensity, double ambient, int keep_steps,
	uint8_t *shade, uint8_t *proj, uint8_t *border, int br, int bg, int bb,
	int oh, int head, double *sec)
{
	return pair_go(
		hill, mtn, cw, ch, r, c, tex, tw, th, h_lift, m_lift, 0, lo, hi,
		lx, ly, lz, intensity, ambient, keep_steps,
		shade, proj, border, br, bg, bb, oh, head, sec);
}

int lf_max (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th, double h_lift, double m_lift, double lo, double hi,
	double lx, double ly, double lz, double intensity, double ambient, int keep_steps,
	uint8_t *shade, uint8_t *proj, uint8_t *border, int br, int bg, int bb,
	int oh, int head, double *sec)
{
	return pair_go(
		hill, mtn, cw, ch, r, c, tex, tw, th, h_lift, m_lift, 1, lo, hi,
		lx, ly, lz, intensity, ambient, keep_steps,
		shade, proj, border, br, bg, bb, oh, head, sec);
}

/*==============================================================================================================================*/
/*=> - Span sprite: one entry per lifted pixel, dx / dz / shade -                                                               */
/*==============================================================================================================================*/

static void wr16 (uint8_t *p, unsigned v)
{
	p[0] = (uint8_t)v;
	p[1] = (uint8_t)(v >> 8);
}

static void wr32 (uint8_t *p, unsigned v)
{
	p[0] = (uint8_t)v;
	p[1] = (uint8_t)(v >> 8);
	p[2] = (uint8_t)(v >> 16);
	p[3] = (uint8_t)(v >> 24);
}

static unsigned rd16 (const uint8_t *p)
{
	return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static unsigned rd32 (const uint8_t *p)
{
	return (unsigned)p[0] | ((unsigned)p[1] << 8) | ((unsigned)p[2] << 16) | ((unsigned)p[3] << 24);
}

static int span_pack (
	const uint8_t *shade, const uint8_t *dz, int tw, int oh, uint8_t *blob, int cap)
{
	int y, x, n, e, prev, need;
	uint8_t *off, *ent;
	n = 0;
	for (y = 0; y < oh; y++) {
		for (x = 0; x < tw; x++) {
			if (!mag(shade + ((size_t)y * (size_t)tw + (size_t)x) * 4)) n++;
		}
	}
	need = 8 + (oh + 1) * 2 + n * 3;
	if (!blob || cap < need || n > 65535) return -1;
	wr16(blob, (unsigned)oh);
	wr16(blob + 2, (unsigned)tw);
	wr32(blob + 4, (unsigned)n);
	off = blob + 8;
	ent = off + (oh + 1) * 2;
	e = 0;
	for (y = 0; y < oh; y++) {
		wr16(off + y * 2, (unsigned)e);
		prev = -1;
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			int dx;
			if (mag(shade + i * 4)) continue;
			dx = x - prev;
			if (dx < 1 || dx > 255) return -1;
			prev = x;
			ent[e * 3] = (uint8_t)dx;
			ent[e * 3 + 1] = dz ? dz[i] : 0;
			ent[e * 3 + 2] = shade[i * 4];
			e++;
		}
	}
	wr16(off + oh * 2, (unsigned)e);
	return need;
}

int lf_span_bound (int oh, int tw)
{
	if (oh < 1 || tw < 1) return -1;
	return 8 + (oh + 1) * 2 + oh * tw * 3;
}

int lf_span_bytes (const uint8_t *blob)
{
	unsigned oh, n;
	if (!blob) return -1;
	oh = rd16(blob);
	n = rd32(blob + 4);
	return (int)(8 + (oh + 1) * 2 + n * 3);
}

int lf_span_draw (
	const uint8_t *blob, uint8_t *dst, const uint8_t *tex, int tex_w, int tex_h,
	int cell_r, int cell_c, int head, double *sec)
{
	unsigned oh, tw, y, a, b, e;
	const uint8_t *off, *ent;
	int sx0, sy0;
	struct timespec t0, t1;
	if (!blob || !dst || !tex || !sec || tex_w < 1 || tex_h < 1) return -1;
	oh = rd16(blob);
	tw = rd16(blob + 2);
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
			const uint8_t *p = ent + e * 3;
			const uint8_t *tp;
			int yf, sx, sy, sh, k;
			size_t di;
			x += p[0];
			yf = (int)y - head + (int)p[1];
			sx = sx0 + x + (yf << 1);
			sy = sy0 + yf - (x >> 1) - (x & 1);
			while (sx < 0) sx += tex_w;
			while (sx >= tex_w) sx -= tex_w;
			while (sy < 0) sy += tex_h;
			while (sy >= tex_h) sy -= tex_h;
			sh = p[2];
			tp = tex + ((size_t)sy * (size_t)tex_w + (size_t)sx) * 3;
			di = ((size_t)y * (size_t)tw + (size_t)x) * 4;
			for (k = 0; k < 3; k++) dst[di + k] = (uint8_t)((tp[k] * sh + 127) / 255);
			dst[di + 3] = 255;
		}
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	*sec = (double)(t1.tv_sec - t0.tv_sec) + (double)(t1.tv_nsec - t0.tv_nsec) * 1e-9;
	return 0;
}

int lf_span_cell (
	const uint8_t *cell, int cw, int ch,
	double lift, double lx, double ly, double lz, double intensity, double ambient, int keep_steps,
	int oh, int head, uint8_t *shade, uint8_t *blob, int cap, int *bytes)
{
	size_t n;
	double *height, *lit;
	uint8_t *mask, *keep, *sh_foot, *dz;
	int y, x, hole, nb;
	if (!cell || !shade || !blob || !bytes || cw < 1 || ch < 1) return -1;
	if (oh < ch || head < 0) return -1;
	n = (size_t)ch * (size_t)cw;
	hole = mag(cell + ((size_t)(ch / 2) * (size_t)cw + (size_t)(cw / 2)) * 4);
	if (hole) {
		fill_mag(shade, oh * cw);
		nb = span_pack(shade, NULL, cw, oh, blob, cap);
		if (nb < 0) return -1;
		*bytes = nb;
		return 0;
	}
	height = (double *)malloc(n * sizeof(double));
	lit = (double *)malloc(n * sizeof(double));
	mask = (uint8_t *)malloc(n);
	keep = (uint8_t *)malloc(n);
	sh_foot = (uint8_t *)malloc(n * 4);
	dz = (uint8_t *)malloc((size_t)oh * (size_t)cw);
	if (!height || !lit || !mask || !keep || !sh_foot || !dz) {
		free(height);
		free(lit);
		free(mask);
		free(keep);
		free(sh_foot);
		free(dz);
		return -1;
	}
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t i4 = ((size_t)y * (size_t)cw + (size_t)x) * 4;
			const uint8_t *p = cell + i4;
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			if (mag(p)) {
				height[k] = 0.0;
				mask[k] = 0;
				put_mag(sh_foot + i4);
				continue;
			}
			height[k] = (double)p[0] / 255.0;
			mask[k] = 255;
		}
	}
	face_lit(height, mask, ch, cw, lift, lx, ly, lz, intensity, ambient, lit);
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			size_t i4 = k * 4;
			int g;
			if (!mask[k]) continue;
			g = (int)(lit[k] * 255.0 + 0.5);
			if (g < 0) g = 0;
			if (g > 255) g = 255;
			sh_foot[i4] = (uint8_t)g;
			sh_foot[i4 + 1] = (uint8_t)g;
			sh_foot[i4 + 2] = (uint8_t)g;
			sh_foot[i4 + 3] = 255;
		}
	}
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t k = (size_t)y * (size_t)cw + (size_t)x;
			keep[k] = (mask[k] && in_keep(x, y, keep_steps)) ? 255 : 0;
		}
	}
	lift_paint(height, keep, ch, cw, sh_foot, head, oh, lift, shade, dz);
	nb = span_pack(shade, dz, cw, oh, blob, cap);
	free(height);
	free(lit);
	free(mask);
	free(keep);
	free(sh_foot);
	free(dz);
	if (nb < 0) return -1;
	*bytes = nb;
	return 0;
}

/*==============================================================================================================================*/
