/*==============================================================================================================================*/
/*=> - gen_noise_maps: large-span Perlin -> 0-255 + percentile-eq maps -                                                        */
/*==============================================================================================================================*/

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define SPAN 1000000.0
#define N_SCALES 6

static const double SCALES[N_SCALES] = { 0.6, 1.0, 1.6, 2.4, 3.3, 4.4 };

static uint64_t g_rng;

/*==============================================================================================================================*/
/*=> - RNG / Perlin -                                                                                                           */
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

static int freq_for_scale (double scale, int base)
{
	int f = (int)lround((double)base / scale);
	return f < 1 ? 1 : f;
}

/*==============================================================================================================================*/
/*=> - Normalize / equalize / IO -                                                                                              */
/*==============================================================================================================================*/

static void build_raw (const double *grads, int freq, int size, double *out)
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

static void span_to_u8 (const double *buf, int n, uint8_t *out)
{
	int i;
	for (i = 0; i < n; i++) {
		double t = buf[i] / SPAN;
		if (t < 0.0) t = 0.0;
		if (t > 1.0) t = 1.0;
		out[i] = (uint8_t)(t * 255.0 + 0.5);
	}
}

static const double *g_sort_buf;

static int cmp_idx (const void *a, const void *b)
{
	int ia = *(const int *)a;
	int ib = *(const int *)b;
	if (g_sort_buf[ia] < g_sort_buf[ib]) return -1;
	if (g_sort_buf[ia] > g_sort_buf[ib]) return 1;
	return ia - ib;
}

static void eq_to_u8 (const double *buf, int n, uint8_t *out)
{
	int *idx = (int *)malloc((size_t)n * sizeof(int));
	int i;
	if (!idx) return;
	for (i = 0; i < n; i++) idx[i] = i;
	g_sort_buf = buf;
	qsort(idx, (size_t)n, sizeof(int), cmp_idx);
	if (n <= 1) {
		out[0] = 0;
		free(idx);
		return;
	}
	for (i = 0; i < n; i++) {
		double t = (double)i / (double)(n - 1);
		out[idx[i]] = (uint8_t)(t * 255.0 + 0.5);
	}
	free(idx);
}

static int write_pgm (const char *path, int w, int h, const uint8_t *pix)
{
	FILE *f = fopen(path, "wb");
	size_t n;
	if (!f) return -1;
	fprintf(f, "P5\n%d %d\n255\n", w, h);
	n = fwrite(pix, 1, (size_t)w * (size_t)h, f);
	fclose(f);
	return n == (size_t)w * (size_t)h ? 0 : -1;
}

static void scale_tag (double scale, char *out, size_t n)
{
	int whole = (int)scale;
	int frac = (int)lround((scale - (double)whole) * 10.0);
	if (frac < 0) frac = 0;
	if (frac > 9) frac = 9;
	snprintf(out, n, "%dp%d", whole, frac);
}

/*==============================================================================================================================*/
/*=> - Main -                                                                                                                   */
/*==============================================================================================================================*/

int main (int argc, char **argv)
{
	const char *outdir;
	int seed, size, base_freq, si;
	double *grads = NULL;
	double *raw = NULL;
	uint8_t *lin = NULL;
	uint8_t *eq = NULL;
	int max_freq = 1;
	int n;

	if (argc < 3) {
		fprintf(stderr, "usage: %s <outdir> <seed> [size] [base_freq]\n", argv[0]);
		return 1;
	}
	outdir = argv[1];
	seed = atoi(argv[2]);
	size = argc > 3 ? atoi(argv[3]) : 400;
	base_freq = argc > 4 ? atoi(argv[4]) : 16;
	if (size < 2 || base_freq < 1) {
		fprintf(stderr, "bad size/freq\n");
		return 1;
	}

	for (si = 0; si < N_SCALES; si++) {
		int f = freq_for_scale(SCALES[si], base_freq);
		if (f > max_freq) max_freq = f;
	}

	n = size * size;
	grads = (double *)malloc((size_t)max_freq * (size_t)max_freq * 2 * sizeof(double));
	raw = (double *)malloc((size_t)n * sizeof(double));
	lin = (uint8_t *)malloc((size_t)n);
	eq = (uint8_t *)malloc((size_t)n);
	if (!grads || !raw || !lin || !eq) {
		fprintf(stderr, "oom\n");
		return 1;
	}

	for (si = 0; si < N_SCALES; si++) {
		char tag[32];
		char path[1024];
		int freq = freq_for_scale(SCALES[si], base_freq);
		scale_tag(SCALES[si], tag, sizeof(tag));
		build_grads(freq, seed, grads);
		build_raw(grads, freq, size, raw);
		to_span(raw, n);
		span_to_u8(raw, n, lin);
		eq_to_u8(raw, n, eq);
		snprintf(path, sizeof(path), "%s/noise_s%s_seed%d.pgm", outdir, tag, seed);
		if (write_pgm(path, size, size, lin) != 0) {
			fprintf(stderr, "write failed: %s\n", path);
			return 1;
		}
		snprintf(path, sizeof(path), "%s/noise_s%s_seed%d_eq.pgm", outdir, tag, seed);
		if (write_pgm(path, size, size, eq) != 0) {
			fprintf(stderr, "write failed: %s\n", path);
			return 1;
		}
		printf("wrote scale %s freq %d\n", tag, freq);
	}

	free(grads);
	free(raw);
	free(lin);
	free(eq);
	return 0;
}
