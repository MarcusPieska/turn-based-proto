/*==============================================================================================================================*/
/*=> - sprite_sheet C kernels (lift, shadow, face lit, tex foot) -                                                               */
/*==============================================================================================================================*/

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static double clip01 (double v)
{
	if (v < 0.0) return 0.0;
	if (v > 1.0) return 1.0;
	return v;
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
			free(acc); free(cnt); free(nxt); free(ok);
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
		free(acc); free(cnt); free(nxt);
	}
	free(ok);
}

void sp_foot_shadow (
	const double *height, const uint8_t *mask, int th, int tw,
	double dx, double dy, double dz, int steps, double *out)
{
	int y0, x0, s;
	size_t n = (size_t)th * (size_t)tw;
	memset(out, 0, n * sizeof(double));
	for (y0 = 0; y0 < th; y0++) {
		for (x0 = 0; x0 < tw; x0++) {
			size_t i0 = (size_t)y0 * (size_t)tw + (size_t)x0;
			double h0;
			if (!mask[i0]) continue;
			h0 = clip01(height[i0]);
			for (s = 1; s <= steps; s++) {
				double t = (double)s;
				int x = (int)lround((double)x0 + dx * t);
				int y = (int)lround((double)y0 + dy * t);
				size_t j;
				if (x < 0 || y < 0 || x >= tw || y >= th) break;
				j = (size_t)y * (size_t)tw + (size_t)x;
				if (!mask[j]) continue;
				if (clip01(height[j]) >= h0 + dz * t + 1e-4) {
					out[i0] = 1.0;
					break;
				}
			}
		}
	}
}

void sp_face_lit (
	const double *height, const uint8_t *mask, int th, int tw,
	double lift_px, double lx, double ly, double lz,
	double intensity, double ambient, double *out)
{
	double *filled = (double *)malloc((size_t)th * (size_t)tw * sizeof(double));
	double y_scale, flat, ln;
	int y, x;
	if (!filled) return;
	fill_edge(height, mask, th, tw, 2, filled);
	y_scale = th > 0 ? (double)tw / (double)th : 1.0;
	ln = sqrt(lx * lx + ly * ly + lz * lz);
	if (ln < 1e-12) { lx = 1.0; ly = 0.5; lz = 2.0; ln = sqrt(1.0 + 0.25 + 4.0); }
	lx /= ln; ly /= ln; lz /= ln;
	flat = intensity * (lz > 1e-6 ? lz : 1e-6);
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			double zx = 0.0, zy = 0.0, nx, ny, nz, nn, ndotl, raw, rel, lit;
			if (!mask[i]) { out[i] = 0.0; continue; }
			if (x > 0 && x < tw - 1)
				zx = (filled[i + 1] - filled[i - 1]) * 0.5 * lift_px;
			if (y > 0 && y < th - 1)
				zy = (filled[i + (size_t)tw] - filled[i - (size_t)tw]) * 0.5 * lift_px;
			nx = -zx * y_scale;
			ny = -zy;
			nz = y_scale;
			nn = sqrt(nx * nx + ny * ny + nz * nz);
			if (nn < 1e-12) nn = 1e-12;
			nx /= nn; ny /= nn; nz /= nn;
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

void sp_tex_foot (
	int th, int tw, const uint8_t *tex, int tex_h, int tex_w,
	const double *foot_shade, int tile_uv,
	int cell_r, int cell_c, int dx, int dy,
	int uv_pad, int uv_w, int uv_h, uint8_t *out_rgba)
{
	int y, x;
	int uw = uv_w > 0 ? uv_w : tw;
	int uh = uv_h > 0 ? uv_h : th;
	double tcx = (double)uw * 0.5;
	double tcy = (double)uh * 0.5;
	double ddx = dx > 0 ? (double)dx : 1.0;
	double ddy = dy > 0 ? (double)dy : 1.0;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t o = ((size_t)y * (size_t)tw + (size_t)x) * 4;
			int sx, sy;
			double s, r, g, b;
			if (tile_uv) {
				double u = ((double)x + 0.5) / (double)tw;
				double v = ((double)y + 0.5) / (double)th;
				sx = (int)(u * (double)tex_w) % tex_w;
				sy = (int)(v * (double)tex_h) % tex_h;
			} else {
				double lx = (double)x - (double)uv_pad;
				double ly = (double)y - (double)uv_pad;
				double ix = (double)(cell_c - cell_r) * ddx + (lx + 0.5 - tcx);
				double iy = (double)(cell_c + cell_r) * ddy + (ly + 0.5 - tcy);
				double bx = 0.5 * (ix / ddx + iy / ddy);
				double by = 0.5 * (iy / ddy - ix / ddx);
				sx = (int)floor(bx * (double)uw);
				sy = (int)floor(by * (double)uh);
				sx %= tex_w;
				sy %= tex_h;
			}
			if (sx < 0) sx += tex_w;
			if (sy < 0) sy += tex_h;
			{
				size_t ti = ((size_t)sy * (size_t)tex_w + (size_t)sx) * 3;
				r = (double)tex[ti];
				g = (double)tex[ti + 1];
				b = (double)tex[ti + 2];
			}
			s = foot_shade ? foot_shade[(size_t)y * (size_t)tw + (size_t)x] : 1.0;
			r *= s; g *= s; b *= s;
			if (r < 0.0) r = 0.0; if (r > 255.0) r = 255.0;
			if (g < 0.0) g = 0.0; if (g > 255.0) g = 255.0;
			if (b < 0.0) b = 0.0; if (b > 255.0) b = 255.0;
			out_rgba[o] = (uint8_t)(r + 0.5);
			out_rgba[o + 1] = (uint8_t)(g + 0.5);
			out_rgba[o + 2] = (uint8_t)(b + 0.5);
			out_rgba[o + 3] = 255;
		}
	}
}

void sp_gray_foot (const double *height, const uint8_t *mask, int th, int tw, uint8_t *out_rgba)
{
	int y, x;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			size_t o = i * 4;
			int g = (int)(clip01(height[i]) * 255.0 + 0.5);
			out_rgba[o] = (uint8_t)g;
			out_rgba[o + 1] = (uint8_t)g;
			out_rgba[o + 2] = (uint8_t)g;
			out_rgba[o + 3] = mask[i] ? 255 : 0;
		}
	}
}

void sp_scalar_foot (const double *val, const uint8_t *mask, int th, int tw, int invert, uint8_t *out_rgba)
{
	int y, x;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			size_t o = i * 4;
			double v = clip01(val[i]);
			int g;
			if (invert) v = 1.0 - v;
			g = (int)(v * 255.0 + 0.5);
			out_rgba[o] = (uint8_t)g;
			out_rgba[o + 1] = (uint8_t)g;
			out_rgba[o + 2] = (uint8_t)g;
			out_rgba[o + 3] = mask[i] ? 255 : 0;
		}
	}
}

void sp_lift_paint (
	const double *height, const uint8_t *mask, int th, int tw,
	const uint8_t *shade_foot, int cw, int ch, int pad, double lift_px,
	uint8_t mr, uint8_t mg, uint8_t mb,
	uint8_t *out_rgba, double *out_foot_h, uint8_t *out_foot_m)
{
	size_t cn = (size_t)ch * (size_t)cw;
	size_t tn = (size_t)th * (size_t)tw;
	double *zbuf = (double *)malloc(cn * sizeof(double));
	int *top_y = (int *)malloc(tn * sizeof(int));
	double *top_z = (double *)malloc(tn * sizeof(double));
	uint8_t *top_c = (uint8_t *)malloc(tn * 4);
	int *order = (int *)malloc(tn * sizeof(int));
	int npts = 0, i, x, yf;
	size_t k;
	if (!zbuf || !top_y || !top_z || !top_c || !order) {
		free(zbuf); free(top_y); free(top_z); free(top_c); free(order);
		return;
	}
	for (k = 0; k < cn; k++) {
		size_t o = k * 4;
		out_rgba[o] = mr; out_rgba[o + 1] = mg; out_rgba[o + 2] = mb; out_rgba[o + 3] = 255;
		zbuf[k] = -1.0;
		out_foot_h[k] = 0.0;
		out_foot_m[k] = 0;
	}
	for (k = 0; k < tn; k++) {
		top_y[k] = -1;
		top_z[k] = -1.0;
	}
	for (yf = 0; yf < th; yf++) {
		for (x = 0; x < tw && x < cw; x++) {
			size_t i = (size_t)yf * (size_t)tw + (size_t)x;
			double hv;
			int fy, lift, sy;
			if (!mask[i]) continue;
			hv = clip01(height[i]);
			fy = pad + yf;
			if (fy >= 0 && fy < ch) {
				size_t fi = (size_t)fy * (size_t)cw + (size_t)x;
				out_foot_h[fi] = hv;
				out_foot_m[fi] = 255;
			}
			lift = (int)(hv * lift_px + 0.5);
			if (lift < 0) lift = 0;
			sy = pad + yf - lift;
			order[npts++] = (int)i;
			top_y[i] = sy;
			top_z[i] = hv;
			{
				size_t so = i * 4;
				top_c[so] = shade_foot[so];
				top_c[so + 1] = shade_foot[so + 1];
				top_c[so + 2] = shade_foot[so + 2];
				top_c[so + 3] = shade_foot[so + 3];
			}
			(void)sy;
		}
	}
	/* insertion sort by height (npts is diamond-sized, fine) */
	for (i = 1; i < npts; i++) {
		int key = order[i];
		double kh = top_z[key];
		int j = i - 1;
		while (j >= 0 && top_z[order[j]] > kh) {
			order[j + 1] = order[j];
			j--;
		}
		order[j + 1] = key;
	}
	for (i = 0; i < npts; i++) {
		size_t idx = (size_t)order[i];
		x = (int)(idx % (size_t)tw);
		yf = (int)(idx / (size_t)tw);
		{
			double h = top_z[idx];
			int sy = top_y[idx];
			size_t so = idx * 4;
			size_t di;
			if (sy < 0 || sy >= ch || x >= cw) continue;
			di = (size_t)sy * (size_t)cw + (size_t)x;
			if (h < zbuf[di]) continue;
			zbuf[di] = h;
			out_rgba[di * 4] = top_c[so];
			out_rgba[di * 4 + 1] = top_c[so + 1];
			out_rgba[di * 4 + 2] = top_c[so + 2];
			out_rgba[di * 4 + 3] = 255;
		}
	}
	/* adjacent-row gap fill */
	for (x = 0; x < tw && x < cw; x++) {
		int prev = -1;
		for (yf = 0; yf < th; yf++) {
			size_t i = (size_t)yf * (size_t)tw + (size_t)x;
			int y0, y1, a, b, y;
			double za, zb;
			if (!mask[i] || top_y[i] < 0) continue;
			if (prev < 0) { prev = yf; continue; }
			if (yf != prev + 1) { prev = yf; continue; }
			y0 = top_y[(size_t)prev * (size_t)tw + (size_t)x];
			y1 = top_y[i];
			if (y1 < y0) { int t = y0; y0 = y1; y1 = t; a = yf; b = prev; }
			else { a = prev; b = yf; }
			if (y1 - y0 <= 1) { prev = yf; continue; }
			za = top_z[(size_t)a * (size_t)tw + (size_t)x];
			zb = top_z[(size_t)b * (size_t)tw + (size_t)x];
			for (y = y0 + 1; y < y1; y++) {
				double t = (double)(y - y0) / (double)(y1 - y0);
				double h = za + (zb - za) * t;
				size_t di = (size_t)y * (size_t)cw + (size_t)x;
				size_t ca = ((size_t)a * (size_t)tw + (size_t)x) * 4;
				size_t cb = ((size_t)b * (size_t)tw + (size_t)x) * 4;
				int c0, c1, c2;
				if (h < zbuf[di]) continue;
				zbuf[di] = h;
				c0 = (int)((double)top_c[ca] + ((double)top_c[cb] - (double)top_c[ca]) * t + 0.5);
				c1 = (int)((double)top_c[ca + 1] + ((double)top_c[cb + 1] - (double)top_c[ca + 1]) * t + 0.5);
				c2 = (int)((double)top_c[ca + 2] + ((double)top_c[cb + 2] - (double)top_c[ca + 2]) * t + 0.5);
				if (c0 < 0) c0 = 0; if (c0 > 255) c0 = 255;
				if (c1 < 0) c1 = 0; if (c1 > 255) c1 = 255;
				if (c2 < 0) c2 = 0; if (c2 > 255) c2 = 255;
				out_rgba[di * 4] = (uint8_t)c0;
				out_rgba[di * 4 + 1] = (uint8_t)c1;
				out_rgba[di * 4 + 2] = (uint8_t)c2;
				out_rgba[di * 4 + 3] = 255;
			}
			prev = yf;
		}
	}
	free(zbuf); free(top_y); free(top_z); free(top_c); free(order);
}

static void dilate1 (
	const double *src_h, const uint8_t *src_m, int th, int tw,
	double *dst_h, uint8_t *dst_m)
{
	int y, x;
	const int dy[8] = {-1, -1, 1, 1, -1, -1, 1, 1};
	const int dx[8] = {-1, 1, -1, 1, -2, 2, -2, 2};
	memcpy(dst_h, src_h, (size_t)th * (size_t)tw * sizeof(double));
	memcpy(dst_m, src_m, (size_t)th * (size_t)tw);
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			int k, n = 0;
			double s = 0.0;
			if (src_m[i]) continue;
			for (k = 0; k < 8; k++) {
				int yy = y + dy[k], xx = x + dx[k];
				size_t j;
				if (yy < 0 || xx < 0 || yy >= th || xx >= tw) continue;
				j = (size_t)yy * (size_t)tw + (size_t)xx;
				if (!src_m[j]) continue;
				s += src_h[j];
				n++;
			}
			if (n > 0) {
				dst_m[i] = 255;
				dst_h[i] = s / (double)n;
			}
		}
	}
}

void sp_rim_support (
	const double *height, const uint8_t *mask, int th, int tw,
	int steps_out, int keep_steps,
	double *out_h, uint8_t *out_m2, uint8_t *out_keep)
{
	size_t n = (size_t)th * (size_t)tw;
	double *a = (double *)malloc(n * sizeof(double));
	double *b = (double *)malloc(n * sizeof(double));
	uint8_t *ma = (uint8_t *)malloc(n);
	uint8_t *mb = (uint8_t *)malloc(n);
	uint8_t *keep = (uint8_t *)malloc(n);
	int i, s, ks;
	if (!a || !b || !ma || !mb || !keep) {
		free(a); free(b); free(ma); free(mb); free(keep);
		memcpy(out_h, height, n * sizeof(double));
		memcpy(out_m2, mask, n);
		memcpy(out_keep, mask, n);
		return;
	}
	for (i = 0; i < (int)n; i++) {
		a[i] = clip01(height[i]);
		ma[i] = mask[i] ? 255 : 0;
	}
	memcpy(keep, ma, n);
	ks = keep_steps;
	if (ks < 0) ks = 0;
	if (ks > steps_out) ks = steps_out;
	for (s = 0; s < steps_out; s++) {
		dilate1(a, ma, th, tw, b, mb);
		{
			double *tmp = a; a = b; b = tmp;
			uint8_t *tm = ma; ma = mb; mb = tm;
		}
		if (s + 1 == ks) memcpy(keep, ma, n);
	}
	if (ks == 0) {
		for (i = 0; i < (int)n; i++) keep[i] = mask[i] ? 255 : 0;
	}
	memcpy(out_h, a, n * sizeof(double));
	memcpy(out_m2, ma, n);
	memcpy(out_keep, keep, n);
	free(a); free(b); free(ma); free(mb); free(keep);
}

void sp_extend_rgba (
	const uint8_t *shade, const uint8_t *src_mask, const uint8_t *dst_mask,
	int th, int tw, int passes, uint8_t *out_rgba)
{
	size_t n = (size_t)th * (size_t)tw;
	uint8_t *cur = (uint8_t *)malloc(n);
	uint8_t *nxt = (uint8_t *)malloc(n);
	int p, y, x, k;
	const int dy[8] = {-1, -1, 1, 1, -1, -1, 1, 1};
	const int dx[8] = {-1, 1, -1, 1, -2, 2, -2, 2};
	memcpy(out_rgba, shade, n * 4);
	if (!cur || !nxt) {
		free(cur); free(nxt);
		return;
	}
	for (k = 0; k < (int)n; k++) cur[k] = src_mask[k] ? 1 : 0;
	for (p = 0; p < passes; p++) {
		int any = 0;
		memcpy(nxt, cur, n);
		for (y = 0; y < th; y++) {
			for (x = 0; x < tw; x++) {
				size_t i = (size_t)y * (size_t)tw + (size_t)x;
				int d;
				if (!dst_mask[i] || cur[i]) continue;
				for (d = 0; d < 8; d++) {
					int yy = y + dy[d], xx = x + dx[d];
					size_t j, o, oj;
					if (yy < 0 || xx < 0 || yy >= th || xx >= tw) continue;
					j = (size_t)yy * (size_t)tw + (size_t)xx;
					if (!cur[j]) continue;
					o = i * 4;
					oj = j * 4;
					out_rgba[o] = out_rgba[oj];
					out_rgba[o + 1] = out_rgba[oj + 1];
					out_rgba[o + 2] = out_rgba[oj + 2];
					out_rgba[o + 3] = out_rgba[oj + 3];
					nxt[i] = 1;
					any = 1;
					break;
				}
			}
		}
		memcpy(cur, nxt, n);
		if (!any) break;
	}
	free(cur); free(nxt);
}

static void dilate1_mask (const uint8_t *src_m, int th, int tw, uint8_t *dst_m)
{
	int y, x;
	const int dy[8] = {-1, -1, 1, 1, -2, -2, 2, 2};
	const int dx[8] = {-1, 1, -1, 1, -1, 1, -1, 1};
	memcpy(dst_m, src_m, (size_t)th * (size_t)tw);
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			int k;
			if (src_m[i]) continue;
			for (k = 0; k < 8; k++) {
				int yy = y + dy[k], xx = x + dx[k];
				size_t j;
				if (yy < 0 || xx < 0 || yy >= th || xx >= tw) continue;
				j = (size_t)yy * (size_t)tw + (size_t)xx;
				if (!src_m[j]) continue;
				dst_m[i] = 255;
				break;
			}
		}
	}
}

static double sample_bilerp (const double *tile, int th, int tw, double x, double y)
{
	int x0, y0, x1, y1;
	double fx, fy, v00, v10, v01, v11, a, b;
	if (tw < 1 || th < 1) return 0.0;
	if (x < 0.0) x = 0.0;
	if (y < 0.0) y = 0.0;
	if (x > (double)(tw - 1)) x = (double)(tw - 1);
	if (y > (double)(th - 1)) y = (double)(th - 1);
	x0 = (int)floor(x);
	y0 = (int)floor(y);
	x1 = x0 + 1; if (x1 >= tw) x1 = tw - 1;
	y1 = y0 + 1; if (y1 >= th) y1 = th - 1;
	fx = x - (double)x0;
	fy = y - (double)y0;
	v00 = tile[(size_t)y0 * (size_t)tw + (size_t)x0];
	v10 = tile[(size_t)y0 * (size_t)tw + (size_t)x1];
	v01 = tile[(size_t)y1 * (size_t)tw + (size_t)x0];
	v11 = tile[(size_t)y1 * (size_t)tw + (size_t)x1];
	a = v00 * (1.0 - fx) + v10 * fx;
	b = v01 * (1.0 - fx) + v11 * fx;
	return a * (1.0 - fy) + b * fy;
}

void sp_stamp_height (
	const double *src_h, const uint8_t *src_m, int sh, int sw,
	double *dst_h, uint8_t *dst_m, int dh, int dw, int ox, int oy)
{
	int y, x;
	for (y = 0; y < sh; y++) {
		int yy = oy + y;
		if (yy < 0 || yy >= dh) continue;
		for (x = 0; x < sw; x++) {
			size_t si;
			int xx;
			if (!src_m[(size_t)y * (size_t)sw + (size_t)x]) continue;
			xx = ox + x;
			if (xx < 0 || xx >= dw) continue;
			si = (size_t)y * (size_t)sw + (size_t)x;
			dst_h[(size_t)yy * (size_t)dw + (size_t)xx] = src_h[si];
			dst_m[(size_t)yy * (size_t)dw + (size_t)xx] = 255;
		}
	}
}

void sp_borrow_support (
	const double *tiles9, int tile_h, int tile_w,
	const uint8_t *base_mask, int th, int tw, int pad,
	int cell_r, int cell_c, int dx, int dy,
	int steps_out, int keep_steps,
	double *out_h, uint8_t *out_m2, uint8_t *out_keep)
{
	size_t n = (size_t)th * (size_t)tw;
	size_t tn = (size_t)tile_h * (size_t)tile_w;
	uint8_t *ma = (uint8_t *)malloc(n);
	uint8_t *mb = (uint8_t *)malloc(n);
	uint8_t *keep = (uint8_t *)malloc(n);
	int s, ks, y, x;
	double tcx, tcy, ddx, ddy;
	if (!ma || !mb || !keep) {
		free(ma); free(mb); free(keep);
		memset(out_h, 0, n * sizeof(double));
		memcpy(out_m2, base_mask, n);
		memcpy(out_keep, base_mask, n);
		return;
	}
	memcpy(ma, base_mask, n);
	memcpy(keep, ma, n);
	ks = keep_steps;
	if (ks < 0) ks = 0;
	if (ks > steps_out) ks = steps_out;
	for (s = 0; s < steps_out; s++) {
		dilate1_mask(ma, th, tw, mb);
		{ uint8_t *tm = ma; ma = mb; mb = tm; }
		if (s + 1 == ks) memcpy(keep, ma, n);
	}
	if (ks == 0) memcpy(keep, base_mask, n);
	memset(out_h, 0, n * sizeof(double));
	tcx = (double)tile_w * 0.5;
	tcy = (double)tile_h * 0.5;
	ddx = dx > 0 ? (double)dx : 1.0;
	ddy = dy > 0 ? (double)dy : 1.0;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			int lx, ly, oc, or_, dr, dc, tix;
			double bx, by, ix, iy, xo, yo;
			const double *tile;
			if (!ma[i]) continue;
			lx = x - pad;
			ly = y - pad;
			if (lx >= 0 && ly >= 0 && lx < tile_w && ly < tile_h && base_mask[i]) {
				out_h[i] = tiles9[4 * tn + (size_t)ly * (size_t)tile_w + (size_t)lx];
				continue;
			}
			ix = (double)(cell_c - cell_r) * ddx + ((double)lx + 0.5 - tcx);
			iy = (double)(cell_c + cell_r) * ddy + ((double)ly + 0.5 - tcy);
			bx = 0.5 * (ix / ddx + iy / ddy);
			by = 0.5 * (iy / ddy - ix / ddx);
			oc = (int)floor(bx + 0.5);
			or_ = (int)floor(by + 0.5);
			dr = or_ - cell_r;
			dc = oc - cell_c;
			if (dr < -1) dr = -1; if (dr > 1) dr = 1;
			if (dc < -1) dc = -1; if (dc > 1) dc = 1;
			oc = cell_c + dc;
			or_ = cell_r + dr;
			xo = (bx - by - (double)(oc - or_)) * ddx + tcx - 0.5;
			yo = (bx + by - (double)(oc + or_)) * ddy + tcy - 0.5;
			tix = (dr + 1) * 3 + (dc + 1);
			tile = tiles9 + (size_t)tix * tn;
			out_h[i] = sample_bilerp(tile, tile_h, tile_w, xo, yo);
		}
	}
	memcpy(out_m2, ma, n);
	memcpy(out_keep, keep, n);
	free(ma); free(mb); free(keep);
}
