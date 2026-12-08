/*==============================================================================================================================*/
/*=> - rect_noise_c: whole-map pixel ops -                                                                                       */
/*==============================================================================================================================*/

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static double fade (double t)
{
	return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

static double grad_dot (const double *grads, int freq, int ix, int iy, double fx, double fy)
{
	int n = freq;
	int x = ((ix % n) + n) % n;
	int y = ((iy % n) + n) % n;
	const double *g = grads + (size_t)(y * n + x) * 2;
	return g[0] * fx + g[1] * fy;
}

static double sample_perlin (const double *grads, int freq, double x, double y)
{
	double x0f = floor(x);
	double y0f = floor(y);
	int x0 = (int)x0f;
	int y0 = (int)y0f;
	double fx = x - x0f;
	double fy = y - y0f;
	double u = fade(fx);
	double v = fade(fy);
	double n00 = grad_dot(grads, freq, x0, y0, fx, fy);
	double n10 = grad_dot(grads, freq, x0 + 1, y0, fx - 1.0, fy);
	double n01 = grad_dot(grads, freq, x0, y0 + 1, fx, fy - 1.0);
	double n11 = grad_dot(grads, freq, x0 + 1, y0 + 1, fx - 1.0, fy - 1.0);
	double a = n00 * (1.0 - u) + n10 * u;
	double b = n01 * (1.0 - u) + n11 * u;
	return a * (1.0 - v) + b * v;
}

static double blit (const double *arr, int aw, int ah, double sx, double sy)
{
	if (sx < 0.0 || sy < 0.0 || sx >= (double)(aw - 1) || sy >= (double)(ah - 1)) {
		int x = (int)lround(sx);
		int y = (int)lround(sy);
		if (x < 0) x = 0;
		if (y < 0) y = 0;
		if (x >= aw) x = aw - 1;
		if (y >= ah) y = ah - 1;
		return arr[(size_t)y * (size_t)aw + (size_t)x];
	}
	{
		int x0 = (int)floor(sx);
		int y0 = (int)floor(sy);
		double fx = sx - (double)x0;
		double fy = sy - (double)y0;
		int x1 = x0 + 1;
		int y1 = y0 + 1;
		double v00, v10, v01, v11, a, b;
		if (x1 >= aw) x1 = aw - 1;
		if (y1 >= ah) y1 = ah - 1;
		v00 = arr[(size_t)y0 * (size_t)aw + (size_t)x0];
		v10 = arr[(size_t)y0 * (size_t)aw + (size_t)x1];
		v01 = arr[(size_t)y1 * (size_t)aw + (size_t)x0];
		v11 = arr[(size_t)y1 * (size_t)aw + (size_t)x1];
		a = v00 * (1.0 - fx) + v10 * fx;
		b = v01 * (1.0 - fx) + v11 * fx;
		return a * (1.0 - fy) + b * fy;
	}
}

static double sample_arr_uv (const double *arr, int aw, int ah, double bx, double by, int period)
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

static int in_diam (double x, double y, int w, int h)
{
	double cx = 0.5 * (double)w;
	double cy = 0.5 * (double)h;
	double hw = 0.5 * (double)w;
	double hh = 0.5 * (double)h;
	if (hw <= 0.0 || hh <= 0.0) return 0;
	return (fabs(x - cx) / hw) + (fabs(y - cy) / hh) <= 1.0;
}

static double lut_eval (const double *lut, int nlut, double v)
{
	double x;
	int i0, i1;
	if (nlut <= 1) return v;
	if (v <= 0.0) return lut[0];
	if (v >= 1.0) return lut[nlut - 1];
	x = v * (double)(nlut - 1);
	i0 = (int)floor(x);
	i1 = i0 + 1;
	if (i1 >= nlut) i1 = nlut - 1;
	return lut[i0] * (1.0 - (x - (double)i0)) + lut[i1] * (x - (double)i0);
}

static int diam_quad (double nx, double ny)
{
	if (fabs(nx) >= fabs(ny))
		return nx >= 0.0 ? 1 : 3;
	return ny >= 0.0 ? 2 : 0;
}

static void board_uv (int r, int c, int x, int y, int tw, int th, int dx, int dy,
	double *bx, double *by)
{
	double tcx = 0.5 * (double)tw;
	double tcy = 0.5 * (double)th;
	double ix = (double)(c - r) * (double)dx + ((double)x + 0.5 - tcx);
	double iy = (double)(c + r) * (double)dy + ((double)y + 0.5 - tcy);
	*bx = 0.5 * (ix / (double)dx + iy / (double)dy);
	*by = 0.5 * (iy / (double)dy - ix / (double)dx);
}

static double clamp01 (double v)
{
	if (v < 0.0) return 0.0;
	if (v > 1.0) return 1.0;
	return v;
}

/*==============================================================================================================================*/
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

void rn_build_tile (const double *grads, int freq, int size, double *out)
{
	int y, x;
	for (y = 0; y < size; y++) {
		for (x = 0; x < size; x++) {
			double px = ((double)x + 0.5) / (double)size * (double)freq;
			double py = ((double)y + 0.5) / (double)size * (double)freq;
			out[(size_t)y * (size_t)size + (size_t)x] = sample_perlin(grads, freq, px, py);
		}
	}
}

void rn_extract_quad (const double *src, int w, int h, int q, double *out)
{
	int y, x;
	for (y = 0; y < h; y++) {
		for (x = 0; x < w; x++) {
			size_t i = (size_t)y * (size_t)w + (size_t)x;
			double nx, ny;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, w, h)) {
				out[i] = 0.0;
				continue;
			}
			nx = ((double)x + 0.5 - 0.5 * (double)w) / (0.5 * (double)w);
			ny = ((double)y + 0.5 - 0.5 * (double)h) / (0.5 * (double)h);
			out[i] = (diam_quad(nx, ny) == q) ? src[i] : 1.0;
		}
	}
}

void rn_assemble_supp (const double *q0, const double *q1, const double *q2, const double *q3,
	int w, int h, double *out)
{
	int y, x;
	size_t i, n = (size_t)w * (size_t)h;
	const double *quads[4];
	quads[0] = q0;
	quads[1] = q1;
	quads[2] = q2;
	quads[3] = q3;
	for (y = 0; y < h; y++) {
		for (x = 0; x < w; x++) {
			i = (size_t)y * (size_t)w + (size_t)x;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, w, h)) {
				out[i] = 0.0;
				continue;
			}
			out[i] = 1.0;
		}
	}
	for (y = 0; y < 4; y++) {
		const double *qd = quads[y];
		if (!qd) continue;
		for (i = 0; i < n; i++) {
			if (out[i] <= 0.0) continue;
			if (qd[i] < out[i]) out[i] = qd[i];
		}
	}
}

void rn_noise_tile (
	const double *arr, int aw, int ah,
	int tw, int th,
	int r, int c, int period,
	int tile_dx, int tile_dy,
	double *out)
{
	int y, x;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			double bx, by, noise, n01;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, tw, th)) {
				out[i] = 0.0;
				continue;
			}
			board_uv(r, c, x, y, tw, th, tile_dx, tile_dy, &bx, &by);
			noise = sample_arr_uv(arr, aw, ah, bx, by, period);
			n01 = clamp01(noise * 0.5 + 0.5);
			out[i] = n01;
		}
	}
}

void rn_blend_noise (
	const double *arrs, int aw, int ah, int nlay, const double *wts,
	int tw, int th, int r, int c, int period, int dx, int dy,
	double *out)
{
	int y, x, li;
	double wsum = 0.0;
	for (li = 0; li < nlay; li++) wsum += wts[li] > 0.0 ? wts[li] : 0.0;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			double bx, by, acc;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, tw, th)) {
				out[i] = 0.0;
				continue;
			}
			if (wsum <= 1e-12) {
				out[i] = 0.0;
				continue;
			}
			board_uv(r, c, x, y, tw, th, dx, dy, &bx, &by);
			acc = 0.0;
			for (li = 0; li < nlay; li++) {
				double wt = wts[li];
				const double *arr;
				double noise, n01;
				if (wt <= 0.0) continue;
				arr = arrs + (size_t)li * (size_t)ah * (size_t)aw;
				noise = sample_arr_uv(arr, aw, ah, bx, by, period);
				n01 = clamp01(noise * 0.5 + 0.5);
				acc += n01 * wt;
			}
			out[i] = acc / wsum;
		}
	}
}

void rn_combine_tile (
	const double *arrs, int aw, int ah, int nlay, const double *wts,
	const double *supp,
	int tw, int th, int r, int c, int period, int dx, int dy,
	const double *lut, int nlut,
	double *out)
{
	int y, x, li;
	double wsum = 0.0;
	for (li = 0; li < nlay; li++) wsum += wts[li] > 0.0 ? wts[li] : 0.0;
	for (y = 0; y < th; y++) {
		for (x = 0; x < tw; x++) {
			size_t i = (size_t)y * (size_t)tw + (size_t)x;
			double bx, by, acc, s, v;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, tw, th)) {
				out[i] = 0.0;
				continue;
			}
			if (wsum <= 1e-12) {
				out[i] = 0.0;
				continue;
			}
			board_uv(r, c, x, y, tw, th, dx, dy, &bx, &by);
			acc = 0.0;
			for (li = 0; li < nlay; li++) {
				double wt = wts[li];
				const double *arr;
				double noise, n01;
				if (wt <= 0.0) continue;
				arr = arrs + (size_t)li * (size_t)ah * (size_t)aw;
				noise = sample_arr_uv(arr, aw, ah, bx, by, period);
				n01 = clamp01(noise * 0.5 + 0.5);
				acc += n01 * wt;
			}
			v = acc / wsum;
			s = supp ? clamp01(supp[i]) : 1.0;
			v *= s;
			if (lut && nlut > 0) v = lut_eval(lut, nlut, v);
			out[i] = v;
		}
	}
}

void rn_diam_rgba (const double *vals, int w, int h, int unit01, int cmap_br, uint8_t *rgba)
{
	int y, x;
	memset(rgba, 0, (size_t)w * (size_t)h * 4);
	for (y = 0; y < h; y++) {
		for (x = 0; x < w; x++) {
			size_t i = (size_t)y * (size_t)w + (size_t)x;
			size_t o = i * 4;
			double v;
			int r, g, b;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, w, h)) continue;
			v = vals[i];
			if (!unit01) v = clamp01(v * 0.5 + 0.5);
			else v = clamp01(v);
			if (cmap_br) {
				r = (int)(v * 255.0 + 0.5);
				b = (int)((1.0 - v) * 255.0 + 0.5);
				g = (int)((v < 1.0 - v ? v : 1.0 - v) * 80.0 + 0.5);
			} else {
				r = g = b = (int)(v * 255.0 + 0.5);
			}
			rgba[o] = (uint8_t)r;
			rgba[o + 1] = (uint8_t)g;
			rgba[o + 2] = (uint8_t)b;
			rgba[o + 3] = 255;
		}
	}
}

void rn_stamp_rgba (
	const uint8_t *src, int tw, int th,
	uint8_t *dst, int cw, int ch,
	int ox, int oy)
{
	int y, x;
	for (y = 0; y < th; y++) {
		int dy = oy + y;
		if (dy < 0 || dy >= ch) continue;
		for (x = 0; x < tw; x++) {
			int dx = ox + x;
			size_t si, di;
			if (dx < 0 || dx >= cw) continue;
			si = ((size_t)y * (size_t)tw + (size_t)x) * 4;
			if (src[si + 3] == 0) continue;
			di = ((size_t)dy * (size_t)cw + (size_t)dx) * 4;
			dst[di] = src[si];
			dst[di + 1] = src[si + 1];
			dst[di + 2] = src[si + 2];
			dst[di + 3] = src[si + 3];
		}
	}
}

void rn_stamp_height (
	const double *vals, int tw, int th,
	double *height, uint8_t *mask, int cw, int ch,
	int ox, int oy)
{
	int y, x;
	for (y = 0; y < th; y++) {
		int dy = oy + y;
		if (dy < 0 || dy >= ch) continue;
		for (x = 0; x < tw; x++) {
			int dx = ox + x;
			size_t si, di;
			if (dx < 0 || dx >= cw) continue;
			si = (size_t)y * (size_t)tw + (size_t)x;
			if (!in_diam((double)x + 0.5, (double)y + 0.5, tw, th)) continue;
			di = (size_t)dy * (size_t)cw + (size_t)dx;
			height[di] = vals[si];
			mask[di] = 255;
		}
	}
}

void rn_max_heights (
	const double *heights, const uint8_t *masks, const double *scales, int nmaps,
	int cw, int ch, double add_back, double *out_h, uint8_t *out_m)
{
	size_t n = (size_t)cw * (size_t)ch;
	size_t i;
	int m;
	double t = add_back;
	if (t < 0.0) t = 0.0;
	if (t > 1.0) t = 1.0;
	for (i = 0; i < n; i++) {
		double best = 0.0;
		double sum = 0.0;
		int any = 0;
		for (m = 0; m < nmaps; m++) {
			size_t off = (size_t)m * n + i;
			double v;
			if (masks[off] == 0) continue;
			v = heights[off] * scales[m];
			sum += v;
			if (!any || v > best) {
				best = v;
				any = 1;
			}
		}
		if (!any) {
			out_h[i] = 0.0;
			out_m[i] = 0;
			continue;
		}
		out_h[i] = best + t * (sum - best);
		out_m[i] = 255;
	}
}

void rn_sheet_rgba (
	const double *height, const uint8_t *mask, int cw, int ch, int cmap_br,
	uint8_t br, uint8_t bg, uint8_t bb, uint8_t *rgba)
{
	size_t n = (size_t)cw * (size_t)ch;
	size_t i;
	for (i = 0; i < n; i++) {
		size_t o = i * 4;
		double v;
		int r, g, b;
		if (mask[i] == 0) {
			rgba[o] = br;
			rgba[o + 1] = bg;
			rgba[o + 2] = bb;
			rgba[o + 3] = 255;
			continue;
		}
		v = clamp01(height[i]);
		if (cmap_br) {
			r = (int)(v * 255.0 + 0.5);
			b = (int)((1.0 - v) * 255.0 + 0.5);
			g = (int)((v < 1.0 - v ? v : 1.0 - v) * 80.0 + 0.5);
		} else {
			r = g = b = (int)(v * 255.0 + 0.5);
		}
		rgba[o] = (uint8_t)r;
		rgba[o + 1] = (uint8_t)g;
		rgba[o + 2] = (uint8_t)b;
		rgba[o + 3] = 255;
	}
}
