/*==============================================================================================================================*/
/*=> - face detail lift: lift.c steps plus slope modes, grain, steps, smoothing, facing gain, face texture, debug colors -      */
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

enum {
	O_FX, O_SLOPE, O_AMB, O_GRAIN, O_STEPS, O_SMOOTH, O_RAD, O_CUT, O_FADE, O_BROWN, O_B0, O_B1, O_S0, O_S1,
	O_FR, O_FG, O_FB, O_DBG, O_DGAIN, O_AX, O_AY, O_KEEP, O_N
};

static const int NY[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
static const int NX[8] = {0, 0, -1, 1, -1, 1, -1, 1};

/*==============================================================================================================================*/
/*=> - Helpers -                                                                                                                */
/*==============================================================================================================================*/

static double clip01 (double v)
{
	if (v < 0.0) return 0.0;
	if (v > 1.0) return 1.0;
	return v;
}

static double ramp (double d, double lo, double hi)
{
	return hi > lo ? clip01((d - lo) / (hi - lo)) : (d > lo ? 1.0 : 0.0);
}

static int mag (const uint8_t *p)
{
	return p[0] == 255 && p[1] == 0 && p[2] == 255;
}

static void put_mag (uint8_t *p)
{
	p[0] = 255;
	p[1] = 0;
	p[2] = 255;
	p[3] = 255;
}

static void fill_edge (const double *h, const uint8_t *mask, int th, int tw, int passes, double *out)
{
	size_t n = (size_t)th * (size_t)tw;
	uint8_t *ok = (uint8_t *)malloc(n);
	uint8_t *nxt = (uint8_t *)malloc(n);
	double *acc = (double *)malloc(n * sizeof(double));
	double *cnt = (double *)malloc(n * sizeof(double));
	size_t k;
	int p, y, x, d;
	memcpy(out, h, n * sizeof(double));
	if (!ok || !nxt || !acc || !cnt) {
		free(ok);
		free(nxt);
		free(acc);
		free(cnt);
		return;
	}
	for (k = 0; k < n; k++) ok[k] = mask[k] ? 1 : 0;
	for (p = 0; p < passes; p++) {
		memset(acc, 0, n * sizeof(double));
		memset(cnt, 0, n * sizeof(double));
		memcpy(nxt, ok, n);
		for (d = 0; d < 8; d++) {
			for (y = 0; y < th; y++) {
				int sy = y - NY[d];
				if (sy < 0 || sy >= th) continue;
				for (x = 0; x < tw; x++) {
					int sx = x - NX[d];
					size_t si;
					if (sx < 0 || sx >= tw) continue;
					si = (size_t)sy * (size_t)tw + (size_t)sx;
					if (!ok[si]) continue;
					acc[(size_t)y * (size_t)tw + (size_t)x] += out[si];
					cnt[(size_t)y * (size_t)tw + (size_t)x] += 1.0;
				}
			}
		}
		for (k = 0; k < n; k++) {
			if (!ok[k] && cnt[k] > 0.0) {
				out[k] = acc[k] / cnt[k];
				nxt[k] = 1;
			}
		}
		memcpy(ok, nxt, n);
	}
	free(ok);
	free(nxt);
	free(acc);
	free(cnt);
}

static double line_at (const double *pts, int npts, double u)
{
	int j = 0, i;
	double s, v;
	if (u < pts[0]) return pts[1];
	if (u >= pts[(npts - 1) * 2]) return pts[(npts - 1) * 2 + 1];
	for (i = 0; i < npts - 1; i++) if (pts[i * 2] <= u) j = i;
	s = (pts[j * 2 + 3] - pts[j * 2 + 1]) / (pts[j * 2 + 2] - pts[j * 2]);
	v = s * (u - pts[j * 2]) + pts[j * 2 + 1];
	if (isnan(v)) {
		v = s * (u - pts[j * 2 + 2]) + pts[j * 2 + 3];
		if (isnan(v) && pts[j * 2 + 1] == pts[j * 2 + 3]) v = pts[j * 2 + 1];
	}
	return v;
}

/*==============================================================================================================================*/
/*=> - Shading -                                                                                                                */
/*==============================================================================================================================*/

static void shade (
	const double *f, const uint8_t *mask, int th, int tw, double lift, const double *lt, double inten, double amb,
	int slope, const double *pts, int npts, double ax, double ay, double *lit, double *hx, double *hy)
{
	double ys = (double)tw / (double)th;
	double flat = inten * (lt[2] > 1e-6 ? lt[2] : 1e-6);
	int y, x;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			double zx = 0.0, zy = 0.0, nx, ny, nn, ndl;
			if (slope == 0) {
				if (x > 0 && x < tw - 1) zx = (f[i + 1] - f[i - 1]) * 0.5 * lift;
				if (y > 0 && y < th - 1) zy = (f[i + (size_t)tw] - f[i - (size_t)tw]) * 0.5 * lift;
			} else if (slope == 1) {
				if (x < tw - 1) zx = (f[i + 1] - f[i]) * lift;
				if (y < th - 1) zy = (f[i + (size_t)tw] - f[i]) * lift;
			} else if (x < tw - 1 && y < th - 1) {
				size_t j = i + (size_t)tw;
				zx = 0.5 * ((f[i + 1] - f[i]) + (f[j + 1] - f[j])) * lift;
				zy = 0.5 * ((f[j] - f[i]) + (f[j + 1] - f[i + 1])) * lift;
			}
			if (npts > 1) {
				double px = -zx * (double)tw / (double)th, py = -zy;
				double u = (atan2(ax * py - ay * px, px * ax + py * ay) + M_PI) / (2.0 * M_PI);
				double g = pow(4.0, (line_at(pts, npts, u) - 0.5) * 2.0);
				zx *= g;
				zy *= g;
			}
			nx = -zx * ys;
			ny = -zy;
			nn = sqrt(nx * nx + ny * ny + ys * ys);
			if (nn < 1e-12) nn = 1e-12;
			ndl = (nx * lt[0] + ny * lt[1] + ys * lt[2]) / nn;
			if (ndl < 0.0) ndl = 0.0;
			lit[i] = mask[i] ? clip01(amb + (1.0 - amb) * (inten * ndl) / flat) : 0.0;
			hx[i] = nx / nn;
			hy[i] = ny / nn;
		}
	}
}

static void soften (double *a, const uint8_t *mask, int th, int tw, double s, int rad, double *tmp)
{
	size_t n = (size_t)th * (size_t)tw, k;
	double *cur = (double *)malloc(n * sizeof(double));
	int p, y, x, d;
	if (!cur) return;
	memcpy(cur, a, n * sizeof(double));
	for (p = 0; p < rad; p++) {
		for (y = 0; y < th; y++) {
			for (x = 0; x < tw; x++) {
				size_t i = (size_t)y * (size_t)tw + (size_t)x;
				double num = 0.0, den = 0.0;
				for (d = 0; d < 8; d++) {
					int sy = y - NY[d], sx = x - NX[d];
					size_t si;
					if (sy < 0 || sy >= th || sx < 0 || sx >= tw) continue;
					si = (size_t)sy * (size_t)tw + (size_t)sx;
					if (!mask[si]) continue;
					num += cur[si];
					den += 1.0;
				}
				num = (mask[i] ? cur[i] : 0.0) + num;
				den = (mask[i] ? 1.0 : 0.0) + den;
				tmp[i] = den > 0.0 ? num / den : cur[i];
			}
		}
		memcpy(cur, tmp, n * sizeof(double));
	}
	for (k = 0; k < n; k++) a[k] = a[k] * (1.0 - s) + cur[k] * s;
	free(cur);
}

/*==============================================================================================================================*/
/*=> - Texture, keep, z-lift paint -                                                                                            */
/*==============================================================================================================================*/

static void sample (const uint8_t *tex, int tw, int th, int r, int c, int x, int y, double *rgb)
{
	double ox = (double)x - (double)PAD + 0.5 - (double)(UW / 2);
	double oy = (double)y - (double)PAD + 0.5 - (double)(UH / 2);
	double ix = (double)(c - r) * (double)DX + ox;
	double iy = (double)(c + r) * (double)DY + oy;
	double bx = 0.5 * (ix / (double)DX + iy / (double)DY);
	double by = 0.5 * (iy / (double)DY - ix / (double)DX);
	int sx = (int)floor(bx * (double)UW) % tw;
	int sy = (int)floor(by * (double)UH) % th;
	const uint8_t *p;
	if (sx < 0) sx += tw;
	if (sy < 0) sy += th;
	p = tex + ((size_t)sy * (size_t)tw + (size_t)sx) * 3;
	rgb[0] = (double)p[0];
	rgb[1] = (double)p[1];
	rgb[2] = (double)p[2];
}

static int in_keep (int x, int y, int steps)
{
	double dx = (double)(x - PAD) + 0.5 - (double)(UW / 2);
	double dy = (double)(y - PAD) + 0.5 - (double)(UH / 2);
	double lim = (double)(UW / 2);
	double d[4];
	int i, k;
	d[0] = dx - 2.0 * dy - lim;
	d[1] = dx + 2.0 * dy - lim;
	d[2] = -dx + 2.0 * dy - lim;
	d[3] = -dx - 2.0 * dy - lim;
	for (i = 0; i < 4; i++) if (d[i] > 0.0) break;
	if (i == 4) return 1;
	for (k = 0; k < 4; k++) if (k != i && d[k] > 0.0) return 0;
	return d[i] <= 2.0 * (double)steps;
}

static void paint (const double *height, const uint8_t *keep, int th, int tw, const uint8_t *foot, int pad, int oh,
	double lift, uint8_t *out, uint8_t *dz)
{
	size_t cn = (size_t)oh * (size_t)tw, tn = (size_t)th * (size_t)tw, k;
	double *zbuf = (double *)malloc(cn * sizeof(double));
	int *top_y = (int *)malloc(tn * sizeof(int));
	double *top_z = (double *)malloc(tn * sizeof(double));
	int *order = (int *)malloc(tn * sizeof(int));
	int *sorted = (int *)malloc(tn * sizeof(int));
	int cnt[256], cur[256];
	int npts = 0, i, x, yf, b, acc;
	for (k = 0; k < cn; k++) put_mag(out + k * 4);
	if (!zbuf || !top_y || !top_z || !order || !sorted) goto done;
	for (k = 0; k < cn; k++) zbuf[k] = -1.0;
	for (k = 0; k < tn; k++) {
		top_y[k] = -1;
		top_z[k] = -1.0;
	}
	memset(cnt, 0, sizeof(cnt));
	for (yf = 0; yf < th; yf++) {
		for (x = 0; x < tw; x++) {
			size_t j = (size_t)yf * (size_t)tw + (size_t)x;
			double hv;
			int li;
			if (!keep[j]) continue;
			hv = clip01(height[j]);
			li = (int)(hv * lift + 0.5);
			if (li < 0) li = 0;
			top_y[j] = pad + yf - li;
			top_z[j] = hv;
			order[npts++] = (int)j;
			b = (int)(hv * 255.0 + 0.5);
			cnt[b < 0 ? 0 : (b > 255 ? 255 : b)]++;
		}
	}
	acc = 0;
	for (b = 0; b < 256; b++) {
		cur[b] = acc;
		acc += cnt[b];
	}
	for (i = 0; i < npts; i++) {
		b = (int)(top_z[order[i]] * 255.0 + 0.5);
		sorted[cur[b < 0 ? 0 : (b > 255 ? 255 : b)]++] = order[i];
	}
	for (i = 0; i < npts; i++) {
		size_t j = (size_t)sorted[i], di;
		int sy = top_y[j];
		x = (int)(j % (size_t)tw);
		if (sy < 0 || sy >= oh) continue;
		di = (size_t)sy * (size_t)tw + (size_t)x;
		if (top_z[j] < zbuf[di]) continue;
		zbuf[di] = top_z[j];
		memcpy(out + di * 4, foot + j * 4, 3);
		out[di * 4 + 3] = 255;
		if (dz) dz[di] = (uint8_t)(pad + (int)(j / (size_t)tw) - sy > 255 ? 255 : pad + (int)(j / (size_t)tw) - sy);
	}
	for (x = 0; x < tw; x++) {
		int prev = -1;
		for (yf = 0; yf < th; yf++) {
			size_t j = (size_t)yf * (size_t)tw + (size_t)x;
			int y0, y1, a, bb, y;
			if (!keep[j] || top_y[j] < 0) continue;
			if (prev < 0 || yf != prev + 1) {
				prev = yf;
				continue;
			}
			y0 = top_y[(size_t)prev * (size_t)tw + (size_t)x];
			y1 = top_y[j];
			a = prev;
			bb = yf;
			if (y1 < y0) {
				int t = y0;
				y0 = y1;
				y1 = t;
				a = yf;
				bb = prev;
			}
			if (y1 - y0 > 1) {
				size_t ja = (size_t)a * (size_t)tw + (size_t)x, jb = (size_t)bb * (size_t)tw + (size_t)x;
				for (y = y0 + 1; y < y1; y++) {
					double t = (double)(y - y0) / (double)(y1 - y0);
					double h = top_z[ja] + (top_z[jb] - top_z[ja]) * t;
					size_t di;
					int ch;
					if (y < 0 || y >= oh) continue;
					di = (size_t)y * (size_t)tw + (size_t)x;
					if (h < zbuf[di]) continue;
					zbuf[di] = h;
					for (ch = 0; ch < 3; ch++) {
						double ca = (double)foot[ja * 4 + (size_t)ch], cb = (double)foot[jb * 4 + (size_t)ch];
						int v = (int)(ca + (cb - ca) * t + 0.5);
						out[di * 4 + (size_t)ch] = (uint8_t)(v < 0 ? 0 : (v > 255 ? 255 : v));
					}
					out[di * 4 + 3] = 255;
					if (dz) {
						int dl = (int)((double)a + ((double)bb - (double)a) * t + 0.5) + pad - y;
						dz[di] = (uint8_t)(dl < 0 ? 0 : (dl > 255 ? 255 : dl));
					}
				}
			}
			prev = yf;
		}
	}
done:
	free(zbuf);
	free(top_y);
	free(top_z);
	free(order);
	free(sorted);
}

/*==============================================================================================================================*/
/*=> - Export -                                                                                                                 */
/*==============================================================================================================================*/

static int run (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th, const uint8_t *ftex, int fw, int fh, const uint8_t *stex, int sw, int sh,
	double lift, double h_lift, double m_lift, int mode, double lo, double hi, const double *light, double inten,
	const double *opt, const double *pts, int npts, uint8_t *proj, int oh, int head, uint8_t *dz, double *fo)
{
	size_t n, k;
	double *height, *f, *g, *lit, *hx, *hy, *fl, *fx, *fy, *w, *tmp, *tint, *snw, *dd;
	uint8_t *mask, *keep, *foot;
	double lt[3], ln;
	int y, x, use_fx, rc = -1;
	if (!hill || !opt || cw < 1 || ch < 1) return -1;
	if (!fo && (!proj || oh < 1 || head < 0)) return -1;
	if (!dz && !fo && (!tex || tw < 1 || th < 1)) return -1;
	n = (size_t)ch * (size_t)cw;
	height = (double *)calloc(n, sizeof(double));
	f = (double *)malloc(n * sizeof(double));
	g = (double *)malloc(n * sizeof(double));
	lit = (double *)malloc(n * sizeof(double));
	hx = (double *)malloc(n * sizeof(double));
	hy = (double *)malloc(n * sizeof(double));
	fl = (double *)malloc(n * sizeof(double));
	fx = (double *)malloc(n * sizeof(double));
	fy = (double *)malloc(n * sizeof(double));
	w = (double *)malloc(n * sizeof(double));
	tmp = (double *)malloc(n * sizeof(double));
	mask = (uint8_t *)calloc(n, 1);
	tint = (double *)calloc(n, sizeof(double));
	snw = (double *)calloc(n, sizeof(double));
	dd = (double *)malloc(n * sizeof(double));
	keep = (uint8_t *)calloc(n, 1);
	foot = (uint8_t *)calloc(n * 4, 1);
	if (!height || !f || !g || !lit || !hx || !hy || !fl || !fx || !fy || !w || !tmp) goto done;
	if (!mask || !tint || !snw || !dd || !keep || !foot) goto done;
	for (k = 0; k < n; k++) {
		const uint8_t *hp = hill + k * 4;
		dd[k] = -1.0;
		if (!mtn) {
			mask[k] = !mag(hp);
			height[k] = mask[k] ? (double)hp[0] / 255.0 : 0.0;
		} else {
			const uint8_t *tp = mtn + k * 4;
			int hm = mag(hp), tm = mag(tp), drop = hm && tm;
			double a = hm ? 0.0 : (double)hp[0] / 255.0 * h_lift;
			double b = tm ? 0.0 : (double)tp[0] / 255.0 * m_lift;
			double px = mode == 1 ? (a > b ? a : b) : a + b;
			if (lo >= 0.0 && (tm || px < lo || px >= hi)) drop = 1;
			mask[k] = !drop;
			height[k] = mask[k] ? px / lift : 0.0;
			double d = b - (mode == 1 ? a : 0.0);
			if (lo < 0.0 && mask[k] && b > 0.0) {
				dd[k] = d < 0.0 ? 0.0 : d;
				tint[k] = ramp(d, opt[O_B0], opt[O_B1]);
				if (stex) snw[k] = ramp(d, opt[O_S0], opt[O_S1]);
			}
		}
	}
	ln = sqrt(light[0] * light[0] + light[1] * light[1] + light[2] * light[2]);
	if (ln < 1e-12) {
		lt[0] = 1.0 / sqrt(5.25);
		lt[1] = 0.5 / sqrt(5.25);
		lt[2] = 2.0 / sqrt(5.25);
	} else {
		lt[0] = light[0] / ln;
		lt[1] = light[1] / ln;
		lt[2] = light[2] / ln;
	}
	use_fx = opt[O_FX] != 0.0 && !(opt[O_BROWN] != 0.0 && !(mtn && lo < 0.0));
	for (k = 0; k < n && use_fx; k++) {
		double ph = height[k] * lift;
		w[k] = opt[O_FADE] > 0.0 ? clip01((ph - opt[O_CUT]) / opt[O_FADE]) : (ph >= opt[O_CUT] ? 1.0 : 0.0);
		if (opt[O_BROWN] != 0.0) w[k] *= tint[k];
	}
	if (use_fx) {
		for (k = 0; k < n && w[k] == 0.0; k++);
		use_fx = k < n;
	}
	fill_edge(height, mask, ch, cw, 2, f);
	shade(f, mask, ch, cw, lift, lt, inten, opt[O_AMB], 0, NULL, 0, 0.0, 0.0, lit, hx, hy);
	for (k = 0; k < n && fo; k++) {
		fo[4 * n + k] = lit[k];
		fo[5 * n + k] = 0.0;
	}
	if (use_fx) {
		for (y = 0; y < ch; y++) {
			for (x = 0; x < cw; x++) {
				size_t i = (size_t)y * (size_t)cw + (size_t)x;
				double box = 0.0;
				int d;
				if (opt[O_GRAIN] > 0.0) {
					for (d = 0; d < 9; d++) {
						int dy = d < 8 ? NY[d] : 0, dx = d < 8 ? NX[d] : 0;
						int sy = y + dy < 0 ? 0 : (y + dy >= ch ? ch - 1 : y + dy);
						int sx = x + dx < 0 ? 0 : (x + dx >= cw ? cw - 1 : x + dx);
						box += f[(size_t)sy * (size_t)cw + (size_t)sx];
					}
					g[i] = f[i] + opt[O_GRAIN] * (f[i] - box / 9.0);
				} else
					g[i] = f[i];
				if (opt[O_STEPS] > 0.0) g[i] = rint(g[i] * opt[O_STEPS]) / opt[O_STEPS];
			}
		}
		shade(g, mask, ch, cw, lift, lt, inten, opt[O_AMB], (int)opt[O_SLOPE], pts, pts ? npts : 0,
			opt[O_AX], opt[O_AY], fl, fx, fy);
		if (opt[O_SMOOTH] > 0.0) {
			soften(fl, mask, ch, cw, opt[O_SMOOTH], (int)opt[O_RAD], tmp);
			soften(fx, mask, ch, cw, opt[O_SMOOTH], (int)opt[O_RAD], tmp);
			soften(fy, mask, ch, cw, opt[O_SMOOTH], (int)opt[O_RAD], tmp);
		}
		for (k = 0; k < n && fo; k++) {
			fo[4 * n + k] = fl[k];
			fo[5 * n + k] = w[k];
		}
		for (k = 0; k < n; k++) {
			lit[k] += w[k] * (fl[k] - lit[k]);
			hx[k] += w[k] * (fx[k] - hx[k]);
			hy[k] += w[k] * (fy[k] - hy[k]);
		}
	}
	if (fo) {
		for (y = 0; y < ch; y++) {
			for (x = 0; x < cw; x++) {
				size_t i = (size_t)y * (size_t)cw + (size_t)x;
				fo[i] = mask[i] ? height[i] * lift : 0.0;
				fo[n + i] = mask[i] && in_keep(x, y, (int)opt[O_KEEP]) ? 1.0 : 0.0;
				fo[2 * n + i] = x > 0 && x < cw - 1 ? (f[i + 1] - f[i - 1]) * 0.5 * lift : 0.0;
				fo[3 * n + i] = y > 0 && y < ch - 1 ? (f[i + (size_t)cw] - f[i - (size_t)cw]) * 0.5 * lift : 0.0;
				fo[6 * n + i] = lit[i];
			}
		}
		rc = 0;
		goto done;
	}
	for (y = 0; y < ch; y++) {
		for (x = 0; x < cw; x++) {
			size_t i = (size_t)y * (size_t)cw + (size_t)x;
			double rgb[3], s = lit[i];
			int q;
			keep[i] = mask[i] && in_keep(x, y, (int)opt[O_KEEP]);
			if (dz) {
				foot[i * 4] = (uint8_t)(clip01(s) * 255.0 + 0.5);
				foot[i * 4 + 1] = dd[i] < 0.0 ? 0 : (uint8_t)(dd[i] > 253.5 ? 255 : 1 + (int)(dd[i] + 0.5));
				foot[i * 4 + 2] = 0;
				foot[i * 4 + 3] = 255;
				continue;
			}
			sample(tex, tw, th, r, c, x, y, rgb);
			if (tint[i] > 0.0) {
				double fc[3];
				if (ftex) {
					sample(ftex, fw, fh, r, c, x, y, fc);
					for (q = 0; q < 3; q++) if (fc[q] < 1.0) fc[q] = 1.0;
				} else {
					fc[0] = opt[O_FR];
					fc[1] = opt[O_FG];
					fc[2] = opt[O_FB];
				}
				for (q = 0; q < 3; q++) rgb[q] = tint[i] >= 1.0 ? fc[q] : rgb[q] + (fc[q] - rgb[q]) * tint[i];
			}
			if (snw[i] > 0.0) {
				double sc[3];
				sample(stex, sw, sh, r, c, x, y, sc);
				for (q = 0; q < 3; q++) rgb[q] = snw[i] >= 1.0 ? sc[q] : rgb[q] + (sc[q] - rgb[q]) * snw[i];
			}
			if (tint[i] > 0.0 && opt[O_DBG] != 0.0) {
				double t = opt[O_DGAIN] * (hx[i] * opt[O_AX] + hy[i] * opt[O_AY]);
				double up = t > 0.0 ? (t > 1.0 ? 1.0 : t) : 0.0, dn = t < 0.0 ? (t < -1.0 ? 1.0 : -t) : 0.0;
				rgb[0] = 128.0 + 127.0 * up - 88.0 * dn;
				rgb[1] = 128.0 - 88.0 * up - 88.0 * dn;
				rgb[2] = 128.0 - 88.0 * up + 127.0 * dn;
				s = 1.0;
			}
			for (q = 0; q < 3; q++) {
				double v = rgb[q] * s;
				foot[i * 4 + (size_t)q] = (uint8_t)((v > 255.0 ? 255.0 : v) + 0.5);
			}
			foot[i * 4 + 3] = 255;
		}
	}
	if (dz) memset(dz, 0, (size_t)oh * (size_t)cw);
	paint(height, keep, ch, cw, foot, head, oh, lift, proj, dz);
	rc = 0;
done:
	free(height);
	free(f);
	free(g);
	free(lit);
	free(hx);
	free(hy);
	free(fl);
	free(fx);
	free(fy);
	free(w);
	free(tmp);
	free(mask);
	free(tint);
	free(snw);
	free(dd);
	free(keep);
	free(foot);
	return rc;
}

/*==============================================================================================================================*/

int dt_draw (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch, int r, int c,
	const uint8_t *tex, int tw, int th, const uint8_t *ftex, int fw, int fh, const uint8_t *stex, int sw, int sh,
	double lift, double h_lift, double m_lift, int mode, double lo, double hi, const double *light, double inten,
	const double *opt, const double *pts, int npts, uint8_t *proj, int oh, int head)
{
	return run(hill, mtn, cw, ch, r, c, tex, tw, th, ftex, fw, fh, stex, sw, sh, lift, h_lift, m_lift, mode, lo, hi,
		light, inten, opt, pts, npts, proj, oh, head, NULL, NULL);
}

int dt_foot (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch, double lift, double h_lift, double m_lift, int mode,
	const double *light, double inten, const double *opt, const double *pts, int npts, double *fo)
{
	if (!fo) return -1;
	return run(hill, mtn, cw, ch, 0, 0, NULL, 0, 0, NULL, 0, 0, NULL, 0, 0, lift, h_lift, m_lift, mode, -1.0, 0.0,
		light, inten, opt, pts, npts, NULL, 0, 0, NULL, fo);
}

/*==============================================================================================================================*/
/*=> - Span: bake dx, dz, shade, blend per drawn pixel; draw with land, face, snow and two blend tables -                       */
/*==============================================================================================================================*/

static void wr16 (uint8_t *p, unsigned v)
{
	p[0] = (uint8_t)(v & 255u);
	p[1] = (uint8_t)((v >> 8) & 255u);
}

static void wr32 (uint8_t *p, unsigned v)
{
	wr16(p, v & 65535u);
	wr16(p + 2, (v >> 16) & 65535u);
}

static unsigned rd16 (const uint8_t *p)
{
	return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

int dt_span_bound (int oh, int tw)
{
	if (oh < 1 || tw < 1) return -1;
	return 8 + (oh + 1) * 2 + oh * tw * 4;
}

int dt_span (
	const uint8_t *hill, const uint8_t *mtn, int cw, int ch,
	double lift, double h_lift, double m_lift, int mode, const double *light, double inten,
	const double *opt, const double *pts, int npts, int oh, int head, uint8_t *blob, int cap)
{
	size_t on = (size_t)oh * (size_t)cw;
	uint8_t *img = (uint8_t *)malloc(on * 4);
	uint8_t *dz = (uint8_t *)malloc(on);
	uint8_t *off, *ent;
	int y, x, n = 0, e = 0, need = -1;
	if (!img || !dz || !blob) goto done;
	if (run(hill, mtn, cw, ch, 0, 0, NULL, 0, 0, NULL, 0, 0, NULL, 0, 0, lift, h_lift, m_lift, mode, -1.0, 0.0,
		light, inten, opt, pts, npts, img, oh, head, dz, NULL) != 0) goto done;
	for (y = 0; y < oh; y++)
		for (x = 0; x < cw; x++)
			if (!mag(img + ((size_t)y * (size_t)cw + (size_t)x) * 4)) n++;
	if (n > 65535 || cap < 8 + (oh + 1) * 2 + n * 4) goto done;
	wr16(blob, (unsigned)oh);
	wr16(blob + 2, (unsigned)cw);
	wr32(blob + 4, (unsigned)n);
	off = blob + 8;
	ent = off + (oh + 1) * 2;
	for (y = 0; y < oh; y++) {
		int prev = -1;
		wr16(off + y * 2, (unsigned)e);
		for (x = 0; x < cw; x++) {
			size_t i = (size_t)y * (size_t)cw + (size_t)x;
			if (mag(img + i * 4)) continue;
			ent[e * 4] = (uint8_t)(x - prev);
			ent[e * 4 + 1] = dz[i];
			ent[e * 4 + 2] = img[i * 4];
			ent[e * 4 + 3] = img[i * 4 + 1];
			prev = x;
			e++;
		}
	}
	wr16(off + oh * 2, (unsigned)e);
	need = 8 + (oh + 1) * 2 + n * 4;
done:
	free(img);
	free(dz);
	return need;
}

int dt_span_draw (
	const uint8_t *blob, uint8_t *dst, const uint8_t *tex, int tw, int th, const uint8_t *ftex, int fw, int fh,
	const uint8_t *fcol, const uint8_t *stex, int sw, int sh, const uint16_t *lf, const uint16_t *ls,
	int cell_r, int cell_c, int head, double *sec)
{
	unsigned oh, cw, y, a, b, e;
	const uint8_t *off, *ent;
	int sx0, sy0;
	struct timespec t0, t1;
	if (!blob || !dst || !tex || !lf || !ls || tw < 1 || th < 1) return -1;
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
			int yf, sx, sy, k, rgb[3];
			unsigned bl, wf, ws;
			uint8_t *o;
			x += p[0];
			yf = (int)y - head + (int)p[1];
			sx = sx0 + x + (yf << 1);
			sy = sy0 + yf - (x >> 1) - (x & 1);
			{
				int tx = sx % tw, ty = sy % th;
				const uint8_t *tp;
				if (tx < 0) tx += tw;
				if (ty < 0) ty += th;
				tp = tex + ((size_t)ty * (size_t)tw + (size_t)tx) * 3;
				rgb[0] = tp[0];
				rgb[1] = tp[1];
				rgb[2] = tp[2];
			}
			bl = p[3];
			wf = lf[bl];
			ws = stex ? ls[bl] : 0u;
			if (wf) {
				int fc[3];
				if (ftex) {
					int tx = sx % fw, ty = sy % fh;
					const uint8_t *tp;
					if (tx < 0) tx += fw;
					if (ty < 0) ty += fh;
					tp = ftex + ((size_t)ty * (size_t)fw + (size_t)tx) * 3;
					for (k = 0; k < 3; k++) fc[k] = tp[k] ? tp[k] : 1;
				} else
					for (k = 0; k < 3; k++) fc[k] = fcol[k];
				for (k = 0; k < 3; k++) rgb[k] += ((fc[k] - rgb[k]) * (int)wf) >> 8;
			}
			if (ws) {
				int tx = sx % sw, ty = sy % sh;
				const uint8_t *tp;
				if (tx < 0) tx += sw;
				if (ty < 0) ty += sh;
				tp = stex + ((size_t)ty * (size_t)sw + (size_t)tx) * 3;
				for (k = 0; k < 3; k++) rgb[k] += (((int)tp[k] - rgb[k]) * (int)ws) >> 8;
			}
			o = dst + ((size_t)y * (size_t)cw + (size_t)x) * 4;
			for (k = 0; k < 3; k++) o[k] = (uint8_t)((rgb[k] * p[2] + 127) / 255);
			o[3] = 255;
		}
	}
	clock_gettime(CLOCK_MONOTONIC, &t1);
	if (sec) *sec = (double)(t1.tv_sec - t0.tv_sec) + (double)(t1.tv_nsec - t0.tv_nsec) * 1e-9;
	return 0;
}

/*==============================================================================================================================*/
