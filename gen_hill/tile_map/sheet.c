/*==============================================================================================================================*/
/*=> - sprite containers: unit rows, 16 mating columns -                                                                        */
/*==============================================================================================================================*/

#include <stddef.h>
#include <stdint.h>

#define UW 100
#define UH 50
#define DX 50
#define DY 25
#define PAD 12
#define COLS 16
#define MAP_N 4
#define LIP 6

static const int FACE_BIT[4] = { 1, 2, 4, 8 };
static const int FACE_DR[4] = { -1, 0, 1, 0 };
static const int FACE_DC[4] = { 0, 1, 0, -1 };

/*==============================================================================================================================*/
/*=> - Geometry -                                                                                                               */
/*==============================================================================================================================*/

static int ok_g (int g)
{
	return g == 1 || g == 2 || g == 4;
}

static int wrap (int v, int n)
{
	int m = v % n;
	if (m < 0) m += n;
	return m;
}

static void bounds (int g, int *minx, int *miny, int *w, int *h)
{
	int tw = UW * g;
	int th = UH * g;
	int dx = tw / 2;
	int dy = th / 2;
	int r, c, first = 1;
	int x0 = 0, y0 = 0, x1 = 0, y1 = 0;
	for (r = 0; r < MAP_N; r++) {
		for (c = 0; c < MAP_N; c++) {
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

static void cell_wh (int *cw, int *ch)
{
	*cw = UW + 2 * PAD;
	*ch = UH + 2 * PAD;
}

static void sheet_wh (int g, int *w, int *h, int *cw, int *ch, int *rows, int *cols)
{
	int n = MAP_N * g;
	cell_wh(cw, ch);
	*rows = n * n;
	*cols = COLS;
	*w = (*cw) * COLS;
	*h = (*ch) * (*rows);
}

static int in_unit (int lx, int ly)
{
	double nx = ((double)lx + 0.5 - (double)(UW / 2)) / (double)(UW / 2);
	double ny = ((double)ly + 0.5 - (double)(UH / 2)) / (double)(UH / 2);
	double ax = nx < 0.0 ? -nx : nx;
	double ay = ny < 0.0 ? -ny : ny;
	return ax + ay <= 1.0;
}

/*==============================================================================================================================*/
/*=> - Diamond, lip, and map sample -                                                                                           */
/*==============================================================================================================================*/

static int region (int lx, int ly, int mate, int *face)
{
	double dx = (double)lx + 0.5 - (double)(UW / 2);
	double dy = (double)ly + 0.5 - (double)(UH / 2);
	double lim = (double)(UW / 2);
	double reach = 2.0 * (double)LIP;
	double d[4];
	int i, k;
	d[0] = dx - 2.0 * dy - lim;
	d[1] = dx + 2.0 * dy - lim;
	d[2] = -dx + 2.0 * dy - lim;
	d[3] = -dx - 2.0 * dy - lim;
	for (i = 0; i < 4; i++) if (d[i] > 0.0) break;
	if (i == 4) return 1;
	for (k = 0; k < 4; k++) if (k != i && d[k] > 0.0) return 0;
	if ((mate & FACE_BIT[i]) == 0) return 0;
	if (d[i] > reach) return 0;
	*face = i;
	return 2;
}

static int take (const uint8_t *map, int mw, int mh, int mx, int my, int *gray)
{
	const uint8_t *p;
	if (mx < 0 || my < 0 || mx >= mw || my >= mh) return 0;
	p = map + ((size_t)my * (size_t)mw + (size_t)mx) * 4;
	if (p[0] == 255 && p[1] == 0 && p[2] == 255) return 0;
	*gray = p[0];
	return 1;
}

static int own_gray (const uint8_t *map, int mw, int mh, int minx, int miny,
	int g, int r, int c, int lx, int ly, int *gray)
{
	int cx = (c - r) * DX;
	int cy = (c + r) * DY - (g - 1) * DY;
	int mx = cx - UW / 2 + lx - minx;
	int my = cy - UH / 2 + ly - miny;
	*gray = 0;
	take(map, mw, mh, mx, my, gray);
	return 1;
}

static int lip_unit (int g, int n, int r, int c, int lx, int ly, int face,
	int *ru, int *cu, int *lx2, int *ly2)
{
	int cx = (c - r) * DX;
	int cy = (c + r) * DY - (g - 1) * DY;
	int wx = cx - UW / 2 + lx;
	int wy = cy - UH / 2 + ly;
	int ru0 = r + FACE_DR[face];
	int cu0 = c + FACE_DC[face];
	int cxu = (cu0 - ru0) * DX;
	int cyu = (cu0 + ru0) * DY - (g - 1) * DY;
	int x2 = wx - (cxu - UW / 2);
	int y2 = wy - (cyu - UH / 2);
	if (x2 < 0 || y2 < 0 || x2 >= UW || y2 >= UH) return 0;
	if (!in_unit(x2, y2)) return 0;
	*ru = wrap(ru0, n);
	*cu = wrap(cu0, n);
	*lx2 = x2;
	*ly2 = y2;
	return 1;
}

static int lip_pos (int g, int n, int r, int c, int lx, int ly, int face, int minx, int miny,
	int *mx, int *my)
{
	int ru, cu, lx2, ly2, cx2, cy2;
	if (!lip_unit(g, n, r, c, lx, ly, face, &ru, &cu, &lx2, &ly2)) return 0;
	cx2 = (cu - ru) * DX;
	cy2 = (cu + ru) * DY - (g - 1) * DY;
	*mx = cx2 - UW / 2 + lx2 - minx;
	*my = cy2 - UH / 2 + ly2 - miny;
	return 1;
}

static int lip_gray (const uint8_t *map, const uint8_t *mate, int mw, int mh, int minx, int miny,
	int g, int n, int r, int c, int lx, int ly, int face, int mv2, int *gray)
{
	int mx, my, nv, mv;
	*gray = 0;
	if (!lip_pos(g, n, r, c, lx, ly, face, minx, miny, &mx, &my)) return 1;
	nv = 0;
	mv = 0;
	take(map, mw, mh, mx, my, &nv);
	if (mv2 >= 0) mv = mv2;
	else take(mate, mw, mh, mx, my, &mv);
	*gray = (nv * mv + 127) / 255;
	return 1;
}

static void put_mag (uint8_t *p)
{
	p[0] = 255;
	p[1] = 0;
	p[2] = 255;
	p[3] = 255;
}

static void put_gray (uint8_t *p, int gray)
{
	uint8_t g = (uint8_t)gray;
	p[0] = g;
	p[1] = g;
	p[2] = g;
	p[3] = 255;
}

static void fill_mag (uint8_t *rgba, int w, int h)
{
	size_t i, n = (size_t)w * (size_t)h;
	for (i = 0; i < n; i++) put_mag(rgba + i * 4);
}

/*==============================================================================================================================*/
/*=> - s2/s4: internal faces always mate, external faces follow the super -                                                     */
/*==============================================================================================================================*/

static int sg_forced (int g, int dr, int dc)
{
	int m = 0;
	if (dr > 0) m |= 1;
	if (dc < g - 1) m |= 2;
	if (dr < g - 1) m |= 4;
	if (dc > 0) m |= 8;
	return m;
}

static int sg_optional (int g, int dr, int dc, int super_allow)
{
	int m = 0;
	if (dr == 0 && (super_allow & 1)) m |= 1;
	if (dc == g - 1 && (super_allow & 2)) m |= 2;
	if (dr == g - 1 && (super_allow & 4)) m |= 4;
	if (dc == 0 && (super_allow & 8)) m |= 8;
	return m;
}

static int sg_half (int g, int dr, int dc)
{
	int h = g / 2;
	int m = 0;
	if (dr < h) m |= 1;
	else m |= 4;
	if (dc < h) m |= 8;
	else m |= 2;
	return m;
}

static int sg_rim (int g, int dr, int dc)
{
	int m = 0;
	if (dr == 0) m |= 1;
	if (dc == g - 1) m |= 2;
	if (dr == g - 1) m |= 4;
	if (dc == 0) m |= 8;
	return m;
}

static int sg_faces (int g, int dr, int dc, int mask)
{
	return sg_forced(g, dr, dc) | (mask & sg_rim(g, dr, dc));
}

static int sg_keep (int g, int r, int c, int mask, int super_allow)
{
	int dr = r % g;
	int dc = c % g;
	int forced, optional, allow;
	if (g == 4) {
		allow = sg_half(g, dr, dc) & super_allow;
		return (mask & ~allow) == 0;
	}
	forced = sg_forced(g, dr, dc);
	optional = sg_optional(g, dr, dc, super_allow);
	if ((mask & forced) != forced) return 0;
	if ((mask & ~(forced | optional)) != 0) return 0;
	return 1;
}

static int sg_super_mask (int g, int dr, int dc, int mask)
{
	return mask & sg_half(g, dr, dc);
}

static int sg_canon (int g, int dr, int dc, int allow)
{
	if (g == 4) return sg_half(g, dr, dc) & allow;
	if (g == 1) return allow & 15;
	return sg_forced(g, dr, dc) | sg_optional(g, dr, dc, allow);
}

static void nbr_sm (int g, int r, int c, int ru, int cu, int allow_m, int mask,
	const uint8_t *allow, int n, int *sm_out, int *csm)
{
	int dr = ru % g;
	int dc = cu % g;
	int drop = sg_canon(g, r % g, c % g, allow_m) & ~mask & 15;
	int canon = sg_canon(g, dr, dc, allow[ru * n + cu] & 15);
	int sm = canon;
	int i, k, noff = 0;
	int osr[4], osc[4];
	int nsr = ru / g;
	int nsc = cu / g;
	*csm = (g == 1) ? canon : (canon & sg_half(g, dr, dc));
	for (i = 0; i < 4; i++) {
		if ((drop & FACE_BIT[i]) == 0) continue;
		osr[noff] = wrap(r / g + FACE_DR[i], MAP_N);
		osc[noff] = wrap(c / g + FACE_DC[i], MAP_N);
		noff++;
	}
	for (i = 0; i < 4; i++) {
		int dsr = wrap(nsr + FACE_DR[i], MAP_N);
		int dsc = wrap(nsc + FACE_DC[i], MAP_N);
		if ((sm & FACE_BIT[i]) == 0) continue;
		for (k = 0; k < noff; k++) if (osr[k] == dsr && osc[k] == dsc) sm &= ~FACE_BIT[i];
	}
	*sm_out = (g == 1) ? sm : (sm & sg_half(g, dr, dc));
}

static int sg_gv (const uint8_t *gs, int g, int sr, int sc, int r, int c, int lx, int ly, int sm)
{
	int stw = UW * g;
	int sth = UH * g;
	int sdx = DX * g;
	int sdy = DY * g;
	int cx = (c - r) * DX;
	int cy = (c + r) * DY - (g - 1) * DY;
	int wx = cx - UW / 2 + lx;
	int wy = cy - UH / 2 + ly;
	int scx = (sc - sr) * sdx;
	int scy = (sc + sr) * sdy;
	int sx = wx - (scx - stw / 2);
	int sy = wy - (scy - sth / 2);
	const uint8_t *img;
	if (sx < 0 || sy < 0 || sx >= stw || sy >= sth) return 0;
	img = gs + (size_t)sm * (size_t)stw * (size_t)sth;
	return img[(size_t)sy * (size_t)stw + (size_t)sx];
}

/*==============================================================================================================================*/
/*=> - Layer mix: own size plus s1 (and s2 for s4), tone curve, weighted max plus add-back -                                    */
/*==============================================================================================================================*/

typedef struct {
	const uint8_t *m1;
	const uint8_t *m2;
	const uint8_t *g1;
	const uint8_t *gs2;
	int w1, h1, x1, y1;
	int w2, h2, x2, y2;
	const double *lut;
	int nlut;
	double wt[3];
	double add;
} Mix;

static double lut_at (const Mix *mx, double v)
{
	double x;
	int i0, i1;
	if (v < 0.0) v = 0.0;
	if (v > 1.0) v = 1.0;
	if (!mx->lut || mx->nlut <= 1) return v;
	x = v * (double)(mx->nlut - 1);
	i0 = (int)x;
	i1 = i0 + 1 < mx->nlut ? i0 + 1 : mx->nlut - 1;
	return mx->lut[i0] + (mx->lut[i1] - mx->lut[i0]) * (x - (double)i0);
}

static double lay1 (const Mix *mx, int r, int c, int lx, int ly, int m1)
{
	int nv = 0;
	int gv = mx->g1[((size_t)(m1 & 15) * (size_t)UH + (size_t)ly) * (size_t)UW + (size_t)lx];
	own_gray(mx->m1, mx->w1, mx->h1, mx->x1, mx->y1, 1, r % MAP_N, c % MAP_N, lx, ly, &nv);
	return lut_at(mx, (double)nv * (double)gv / 65025.0);
}

static double lay2 (const Mix *mx, int r, int c, int lx, int ly, int m1)
{
	int n2 = MAP_N * 2;
	int r2 = r % n2;
	int c2 = c % n2;
	int nv = 0;
	int gv = sg_gv(mx->gs2, 2, r2 / 2, c2 / 2, r2, c2, lx, ly, m1 & sg_half(2, r2 % 2, c2 % 2));
	own_gray(mx->m2, mx->w2, mx->h2, mx->x2, mx->y2, 2, r2, c2, lx, ly, &nv);
	return lut_at(mx, (double)nv * (double)gv / 65025.0);
}

static void put_mix (uint8_t *p, const Mix *mx, int g, int gray, int ok, int r, int c, int lx, int ly, int m1)
{
	double v[3], best, sum, out;
	int k, n = 0;
	if (!mx) {
		put_gray(p, gray);
		return;
	}
	v[n++] = mx->wt[g == 1 ? 0 : (g == 2 ? 1 : 2)] * lut_at(mx, (double)gray / 255.0);
	if (ok && g >= 2 && mx->wt[0] > 0.0) v[n++] = mx->wt[0] * lay1(mx, r, c, lx, ly, m1);
	if (ok && g == 4 && mx->wt[1] > 0.0) v[n++] = mx->wt[1] * lay2(mx, r, c, lx, ly, m1);
	best = v[0];
	sum = 0.0;
	for (k = 0; k < n; k++) {
		if (v[k] > best) best = v[k];
		sum += v[k];
	}
	out = best + mx->add * (sum - best);
	if (out < 0.0) out = 0.0;
	if (out > 1.0) out = 1.0;
	put_gray(p, (int)(out * 255.0 + 0.5));
}

static int lip_m1 (int g, int r, int c, int ru, int cu, int face, int mask)
{
	int m = sg_forced(g, ru % g, cu % g) | FACE_BIT[(face + 2) % 4];
	if (ru / g == r / g && cu / g == c / g) m |= mask & sg_rim(g, ru % g, cu % g);
	return m;
}

/*==============================================================================================================================*/
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

int sc_wh (int g, int *w, int *h, int *cw, int *ch, int *rows, int *cols)
{
	if (!ok_g(g) || !w || !h || !cw || !ch || !rows || !cols) return -1;
	sheet_wh(g, w, h, cw, ch, rows, cols);
	return 0;
}

static int build_at (int g, const uint8_t *map, int mw, int mh, const uint8_t *allow,
	const uint8_t *mate, const uint8_t *grad, const uint8_t *g2, uint8_t *dst,
	int lip_mode, const uint8_t *lipw, const Mix *mix)
{
	int minx, miny, bw, bh, sw, sh, cw, ch, rows, cols, n;
	int r, c, mask, y, x;
	if (!ok_g(g) || !map || !allow || !mate || !grad || !dst || mw < 1 || mh < 1) return -1;
	if (lip_mode && !lipw) return -1;
	if ((g == 2 || g == 4) && !g2) return -1;
	bounds(g, &minx, &miny, &bw, &bh);
	if (mw != bw || mh != bh) return -1;
	sheet_wh(g, &sw, &sh, &cw, &ch, &rows, &cols);
	n = MAP_N * g;
	fill_mag(dst, sw, sh);
	for (r = 0; r < n; r++) {
		for (c = 0; c < n; c++) {
			int row = r * n + c;
			int allow_m = allow[row] & 15;
			for (mask = 0; mask < COLS; mask++) {
				int ox, oy;
				if (g == 2 || g == 4) {
					if (!sg_keep(g, r, c, mask, allow_m)) continue;
				} else if ((mask & ~allow_m) != 0) continue;
				ox = mask * cw;
				oy = row * ch;
				const uint8_t *gm = grad + (size_t)mask * (size_t)UH * (size_t)UW;
				for (y = 0; y < ch; y++) {
					for (x = 0; x < cw; x++) {
						int lx = x - PAD;
						int ly = y - PAD;
						int face = 0;
						int matef = mask;
						int kind;
						if (g == 4) matef = sg_faces(g, r % g, c % g, mask);
						kind = region(lx, ly, matef, &face);
						int nv = 0;
						uint8_t *p = dst + ((size_t)(oy + y) * (size_t)sw + (size_t)(ox + x)) * 4;
						if (kind == 1) {
							int gv;
							if (g == 2 || g == 4) {
								int dr = r % g;
								int dc = c % g;
								int sm = sg_super_mask(g, dr, dc, mask);
								gv = sg_gv(g2, g, r / g, c / g, r, c, lx, ly, sm);
							} else gv = gm[(size_t)ly * (size_t)UW + (size_t)lx];
							own_gray(map, mw, mh, minx, miny, g, r, c, lx, ly, &nv);
							put_mix(p, mix, g, (nv * gv + 127) / 255, 1, r, c, lx, ly, sg_faces(g, r % g, c % g, mask));
						} else if (kind == 2) {
							if (lip_mode == 2) {
								int ru, cu, lx2, ly2, mx, my, hv, sm, csm;
								hv = 0;
								if (!lip_unit(g, n, r, c, lx, ly, face, &ru, &cu, &lx2, &ly2))
									put_mag(p);
								else {
									int cx2 = (cu - ru) * DX;
									int cy2 = (cu + ru) * DY - (g - 1) * DY;
									mx = cx2 - UW / 2 + lx2 - minx;
									my = cy2 - UH / 2 + ly2 - miny;
									nbr_sm(g, r, c, ru, cu, allow_m, mask, allow, n, &sm, &csm);
									if (sm != csm && take(map, mw, mh, mx, my, &hv)) {
										int gv;
										if (g == 1)
											gv = grad[((size_t)sm * (size_t)UH + (size_t)ly2) * (size_t)UW
												+ (size_t)lx2];
										else
											gv = sg_gv(g2, g, ru / g, cu / g, ru, cu, lx2, ly2, sm);
										int m1 = lip_m1(g, r, c, ru, cu, face, mask);
										put_mix(p, mix, g, (hv * gv + 127) / 255, 1, ru, cu, lx2, ly2, m1);
									} else if (take(lipw, mw, mh, mx, my, &hv))
										put_mix(p, mix, g, hv, 1, ru, cu, lx2, ly2, lip_m1(g, r, c, ru, cu, face, mask));
									else
										put_mag(p);
								}
							} else {
								int fix = -1;
								if ((g == 2 || g == 4) && (FACE_BIT[face] & sg_forced(g, r % g, c % g))) {
									int sm = sg_super_mask(g, r % g, c % g, mask);
									fix = sg_gv(g2, g, r / g, c / g, r, c, lx, ly, sm);
								} else if (lip_mode) {
									int mx, my;
									if (lip_pos(g, n, r, c, lx, ly, face, minx, miny, &mx, &my)
										&& mx >= 0 && my >= 0 && mx < mw && my < mh) {
										fix = lipw[((size_t)mask * (size_t)mh + (size_t)my) * (size_t)mw
											+ (size_t)mx];
									}
								}
								lip_gray(map, mate, mw, mh, minx, miny, g, n, r, c, lx, ly, face, fix, &nv);
								int ru = 0, cu = 0, lx2 = 0, ly2 = 0;
								int ok = lip_unit(g, n, r, c, lx, ly, face, &ru, &cu, &lx2, &ly2);
								int m1 = ok ? lip_m1(g, r, c, ru, cu, face, mask) : 0;
								put_mix(p, mix, g, nv, ok, ru, cu, lx2, ly2, m1);
							}
						}
					}
				}
			}
		}
	}
	return 0;
}

int sc_build (int g, const uint8_t *map, int mw, int mh, const uint8_t *allow,
	const uint8_t *mate, const uint8_t *grad, const uint8_t *g2, uint8_t *dst,
	int lip_mode, const uint8_t *lipw)
{
	return build_at(g, map, mw, mh, allow, mate, grad, g2, dst, lip_mode, lipw, NULL);
}

int sc_mix (int g, const uint8_t *map, int mw, int mh, const uint8_t *allow,
	const uint8_t *mate, const uint8_t *grad, const uint8_t *g2, uint8_t *dst,
	int lip_mode, const uint8_t *lipw,
	const uint8_t *m1, int w1, int h1, const uint8_t *m2, int w2, int h2, const uint8_t *gs2,
	const double *lut, int nlut, const double *wt, double add)
{
	Mix mix;
	int bw, bh;
	if (!wt) return -1;
	mix.m1 = m1;
	mix.m2 = m2;
	mix.g1 = grad;
	mix.gs2 = gs2;
	mix.w1 = w1;
	mix.h1 = h1;
	mix.w2 = w2;
	mix.h2 = h2;
	mix.x1 = mix.y1 = mix.x2 = mix.y2 = 0;
	mix.lut = lut;
	mix.nlut = nlut;
	mix.wt[0] = wt[0];
	mix.wt[1] = wt[1];
	mix.wt[2] = wt[2];
	mix.add = add < 0.0 ? 0.0 : (add > 1.0 ? 1.0 : add);
	if (g >= 2 && mix.wt[0] > 0.0) {
		if (!m1) return -1;
		bounds(1, &mix.x1, &mix.y1, &bw, &bh);
		if (w1 != bw || h1 != bh) return -1;
	} else mix.wt[0] = g == 1 ? mix.wt[0] : 0.0;
	if (g == 4 && mix.wt[1] > 0.0) {
		if (!m2 || !gs2) return -1;
		bounds(2, &mix.x2, &mix.y2, &bw, &bh);
		if (w2 != bw || h2 != bh) return -1;
	} else if (g == 4) mix.wt[1] = 0.0;
	return build_at(g, map, mw, mh, allow, mate, grad, g2, dst, lip_mode, lipw, &mix);
}

/*==============================================================================================================================*/
