/*==============================================================================================================================*/
/*=> - mating maps: 4x4 board stamped on the tile-map canvas -                                                                  */
/*==============================================================================================================================*/

#include <stddef.h>
#include <stdint.h>

#define UNIT_W 100
#define UNIT_H 50

/*==============================================================================================================================*/
/*=> - Geometry -                                                                                                               */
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

static void bounds (int n, int tw, int th, int dx, int dy, int *w, int *h, int *minx, int *miny)
{
	int r, c, first = 1;
	int x0 = 0, y0 = 0, x1 = 0, y1 = 0;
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

static int in_diam (int x, int y, int w, int h)
{
	double hw = 0.5 * (double)w;
	double hh = 0.5 * (double)h;
	double nx, ny, ax, ay;
	if (hw <= 0.0 || hh <= 0.0) return 0;
	nx = ((double)x + 0.5 - hw) / hw;
	ny = ((double)y + 0.5 - hh) / hh;
	ax = nx < 0.0 ? -nx : nx;
	ay = ny < 0.0 ? -ny : ny;
	return ax + ay <= 1.0;
}

static void put_mag (uint8_t *p)
{
	p[0] = 255;
	p[1] = 0;
	p[2] = 255;
	p[3] = 255;
}

static void put_gray (uint8_t *p, uint8_t g)
{
	p[0] = g;
	p[1] = g;
	p[2] = g;
	p[3] = 255;
}

/*==============================================================================================================================*/
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

int mm_wh (int g, int n, int *w, int *h)
{
	int tw, th, dx, dy, minx, miny;
	if (!ok_g(g) || n < 1 || !w || !h) return -1;
	geom(g, &tw, &th, &dx, &dy);
	bounds(n, tw, th, dx, dy, w, h, &minx, &miny);
	return 0;
}

int mm_stamp (int g, int n, const uint8_t *cells, int tw, int th, uint8_t *dst)
{
	int dx, dy, w, h, minx, miny, etw, eth;
	int r, c, y, x;
	size_t area;
	if (!ok_g(g) || n < 1 || !cells || !dst || tw < 1 || th < 1) return -1;
	geom(g, &etw, &eth, &dx, &dy);
	if (tw != etw || th != eth) return -1;
	bounds(n, tw, th, dx, dy, &w, &h, &minx, &miny);
	area = (size_t)tw * (size_t)th;
	for (y = 0; y < h; y++) {
		for (x = 0; x < w; x++) put_mag(dst + ((size_t)y * (size_t)w + (size_t)x) * 4);
	}
	for (r = 0; r < n; r++) {
		for (c = 0; c < n; c++) {
			int cx = (c - r) * dx;
			int cy = (c + r) * dy;
			int ox = cx - tw / 2 - minx;
			int oy = cy - th / 2 - miny;
			const uint8_t *cell = cells + ((size_t)r * (size_t)n + (size_t)c) * area;
			for (y = 0; y < th; y++) {
				for (x = 0; x < tw; x++) {
					int sx, sy;
					if (!in_diam(x, y, tw, th)) continue;
					sx = ox + x;
					sy = oy + y;
					if (sx < 0 || sy < 0 || sx >= w || sy >= h) continue;
					put_gray(dst + ((size_t)sy * (size_t)w + (size_t)sx) * 4, cell[(size_t)y * (size_t)tw + (size_t)x]);
				}
			}
		}
	}
	return 0;
}

/*==============================================================================================================================*/
