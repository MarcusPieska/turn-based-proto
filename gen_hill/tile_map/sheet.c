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

static int lip_gray (const uint8_t *map, const uint8_t *mate, int mw, int mh, int minx, int miny,
	int g, int n, int r, int c, int lx, int ly, int face, int mv2, int *gray)
{
	int ru = r + FACE_DR[face];
	int cu = c + FACE_DC[face];
	int cx = (c - r) * DX;
	int cy = (c + r) * DY - (g - 1) * DY;
	int wx = cx - UW / 2 + lx;
	int wy = cy - UH / 2 + ly;
	int cxu = (cu - ru) * DX;
	int cyu = (cu + ru) * DY - (g - 1) * DY;
	int lx2 = wx - (cxu - UW / 2);
	int ly2 = wy - (cyu - UH / 2);
	int r2, c2, cx2, cy2, mx, my, nv, mv;
	*gray = 0;
	if (lx2 < 0 || ly2 < 0 || lx2 >= UW || ly2 >= UH) return 1;
	if (!in_unit(lx2, ly2)) return 1;
	r2 = wrap(ru, n);
	c2 = wrap(cu, n);
	cx2 = (c2 - r2) * DX;
	cy2 = (c2 + r2) * DY - (g - 1) * DY;
	mx = cx2 - UW / 2 + lx2 - minx;
	my = cy2 - UH / 2 + ly2 - miny;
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
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

int sc_wh (int g, int *w, int *h, int *cw, int *ch, int *rows, int *cols)
{
	if (!ok_g(g) || !w || !h || !cw || !ch || !rows || !cols) return -1;
	sheet_wh(g, w, h, cw, ch, rows, cols);
	return 0;
}

int sc_build (int g, const uint8_t *map, int mw, int mh, const uint8_t *allow,
	const uint8_t *mate, const uint8_t *grad, const uint8_t *g2, uint8_t *dst)
{
	int minx, miny, bw, bh, sw, sh, cw, ch, rows, cols, n;
	int r, c, mask, y, x;
	if (!ok_g(g) || !map || !allow || !mate || !grad || !dst || mw < 1 || mh < 1) return -1;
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
							put_gray(p, (nv * gv + 127) / 255);
						} else if (kind == 2) {
							int fix = -1;
							if ((g == 2 || g == 4) && (FACE_BIT[face] & sg_forced(g, r % g, c % g))) {
								int sm = sg_super_mask(g, r % g, c % g, mask);
								fix = sg_gv(g2, g, r / g, c / g, r, c, lx, ly, sm);
							}
							lip_gray(map, mate, mw, mh, minx, miny, g, n, r, c, lx, ly, face, fix, &nv);
							put_gray(p, nv);
						}
					}
				}
			}
		}
	}
	return 0;
}

/*==============================================================================================================================*/
