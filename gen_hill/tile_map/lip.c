/*==============================================================================================================================*/
/*=> - lip masks: unit 100x50, 16 mates, plus2 / plus4 / plus6 -                                                                */
/*==============================================================================================================================*/

#include <stddef.h>
#include <stdint.h>

#define UNIT_W 100
#define UNIT_H 50
#define LIP_MAX 6

static const int FACE_BIT[4] = { 1, 2, 4, 8 };

/*==============================================================================================================================*/
/*=> - Diamond and face -                                                                                                       */
/*==============================================================================================================================*/

static int lip_pad (void)
{
	return LIP_MAX * 2;
}

static void lip_wh (int *w, int *h)
{
	int p = lip_pad();
	*w = UNIT_W + 2 * p;
	*h = UNIT_H + 2 * p;
}

/*==============================================================================================================================*/
/*=> - Edge lip: bands of 4 along the face, plus2 / plus4 / plus6 -                                                             */
/*==============================================================================================================================*/

static int on_px (int lx, int ly, int steps, int mate)
{
	double cx = 0.5 * (double)UNIT_W;
	double cy = 0.5 * (double)UNIT_H;
	double dx = (double)lx + 0.5 - cx;
	double dy = (double)ly + 0.5 - cy;
	double lim = cx;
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
	if ((mate & FACE_BIT[i]) == 0) return 0;
	return d[i] <= reach;
}

/*==============================================================================================================================*/
/*=> - Exports -                                                                                                                */
/*==============================================================================================================================*/

int lm_wh (int *w, int *h)
{
	if (!w || !h) return -1;
	lip_wh(w, h);
	return 0;
}

int lm_build (int mate, int steps, uint8_t *out)
{
	int W, H, pad, y, x;
	if (!out || (steps != 2 && steps != 4 && steps != 6)) return -1;
	mate &= 15;
	pad = lip_pad();
	lip_wh(&W, &H);
	for (y = 0; y < H; y++) {
		for (x = 0; x < W; x++) {
			size_t i = (size_t)y * (size_t)W + (size_t)x;
			out[i] = on_px(x - pad, y - pad, steps, mate) ? 255 : 0;
		}
	}
	return 0;
}

/*==============================================================================================================================*/
