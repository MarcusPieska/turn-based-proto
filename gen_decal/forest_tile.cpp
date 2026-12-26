//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include <cstddef>

#include "forest_tile.h"

static const int G_DR[4] = {-1, 0, 1, 0};
static const int G_DC[4] = {0, 1, 0, -1};
static const int G_QR[4] = {-1, -1, 1, 1};
static const int G_QC[4] = {-1, 1, 1, -1};

//================================================================================================================================
//=> - Helpers -
//================================================================================================================================

int ForestTile::fo (const uint8_t *fo, int rows, int cols, int r, int c) const {
    if (!fo || r < 0 || c < 0 || r >= rows || c >= cols) return 0;
    return fo[r * cols + c] ? 1 : 0;
}

void ForestTile::blend (uint8_t *d, const uint8_t *s) const {
    int sa = s[3], da = d[3], inv, oa, k;
    if (sa <= 0) return;
    if (sa >= 255 || da <= 0) {
        d[0] = s[0];
        d[1] = s[1];
        d[2] = s[2];
        d[3] = s[3];
        return;
    }
    inv = 255 - sa;
    oa = sa + (da * inv + 127) / 255;
    if (oa <= 0) {
        d[0] = d[1] = d[2] = d[3] = 0;
        return;
    }
    for (k = 0; k < 3; k++) {
        int v = (s[k] * sa * 255 + d[k] * da * inv + oa * 127) / (oa * 255);
        d[k] = (uint8_t) (v < 0 ? 0 : (v > 255 ? 255 : v));
    }
    d[3] = (uint8_t) oa;
}

//================================================================================================================================
//=> - Corners and board -
//================================================================================================================================

int ForestTile::msk (const uint8_t *fo, int rows, int cols, int r, int c) const {
    int b = 0;
    if (this->fo (fo, rows, cols, r, c)) return 0;
    if (this->fo (fo, rows, cols, r + G_DR[3], c + G_DC[3]) && this->fo (fo, rows, cols, r + G_DR[0], c + G_DC[0]))
        b |= C_BACK;
    if (this->fo (fo, rows, cols, r + G_DR[0], c + G_DC[0]) && this->fo (fo, rows, cols, r + G_DR[1], c + G_DC[1]))
        b |= C_RIGHT;
    if (this->fo (fo, rows, cols, r + G_DR[1], c + G_DC[1]) && this->fo (fo, rows, cols, r + G_DR[2], c + G_DC[2]))
        b |= C_FRONT;
    if (this->fo (fo, rows, cols, r + G_DR[2], c + G_DC[2]) && this->fo (fo, rows, cols, r + G_DR[3], c + G_DC[3]))
        b |= C_LEFT;
    return b;
}

int ForestTile::cut (const uint8_t *fo, int rows, int cols, int r, int c) const {
    int b = 0;
    if (!this->fo (fo, rows, cols, r, c)) return 0;
    if (!this->fo (fo, rows, cols, r + G_DR[3], c + G_DC[3]) && !this->fo (fo, rows, cols, r + G_DR[0], c + G_DC[0])
        && !this->fo (fo, rows, cols, r + G_QR[0], c + G_QC[0]))
        b |= C_BACK;
    if (!this->fo (fo, rows, cols, r + G_DR[0], c + G_DC[0]) && !this->fo (fo, rows, cols, r + G_DR[1], c + G_DC[1])
        && !this->fo (fo, rows, cols, r + G_QR[1], c + G_QC[1]))
        b |= C_RIGHT;
    if (!this->fo (fo, rows, cols, r + G_DR[1], c + G_DC[1]) && !this->fo (fo, rows, cols, r + G_DR[2], c + G_DC[2])
        && !this->fo (fo, rows, cols, r + G_QR[2], c + G_QC[2]))
        b |= C_FRONT;
    if (!this->fo (fo, rows, cols, r + G_DR[2], c + G_DC[2]) && !this->fo (fo, rows, cols, r + G_DR[3], c + G_DC[3])
        && !this->fo (fo, rows, cols, r + G_QR[3], c + G_QC[3]))
        b |= C_LEFT;
    return b;
}

void ForestTile::grid (const uint8_t *fo, int rows, int cols, uint8_t *out) const {
    int r, c;
    if (!out) return;
    for (r = 0; r < rows; r++)
        for (c = 0; c < cols; c++)
            out[r * cols + c] = (uint8_t) msk (fo, rows, cols, r, c);
}

void ForestTile::cuts (const uint8_t *fo, int rows, int cols, uint8_t *out) const {
    int r, c;
    if (!out) return;
    for (r = 0; r < rows; r++)
        for (c = 0; c < cols; c++)
            out[r * cols + c] = (uint8_t) cut (fo, rows, cols, r, c);
}

int ForestTile::over (uint8_t *dst, int dw, int dh, const uint8_t *src, int sw, int sh, int x, int y) const {
    int sy, sx;
    if (!dst || !src || dw < 1 || dh < 1 || sw < 1 || sh < 1) return -1;
    for (sy = 0; sy < sh; sy++) {
        int dy = y + sy;
        if (dy < 0 || dy >= dh) continue;
        for (sx = 0; sx < sw; sx++) {
            int dx = x + sx;
            if (dx < 0 || dx >= dw) continue;
            blend (dst + ((size_t) dy * (size_t) dw + (size_t) dx) * 4, src + ((size_t) sy * (size_t) sw + (size_t) sx) * 4);
        }
    }
    return 0;
}

int ForestTile::board (uint8_t *dst, int dw, int dh, const uint8_t *gnd, int gw, int gh, const uint8_t *spr, int sw,
    int sh, int ns, const int32_t *job, int nj) const {
    int j;
    size_t ss;
    if (!dst || !gnd || dw < 1 || dh < 1 || gw < 1 || gh < 1 || nj < 0) return -1;
    if (nj > 0 && !job) return -1;
    if (ns > 0 && (!spr || sw < 1 || sh < 1)) return -1;
    ss = (size_t) sw * (size_t) sh * 4;
    for (j = 0; j < nj; j++) {
        const int32_t *p = job + j * N_JOB;
        int si = p[2];
        if (over (dst, dw, dh, gnd, gw, gh, p[0], p[1]) < 0) return -1;
        if (si < 0) continue;
        if (si >= ns) return -1;
        if (over (dst, dw, dh, spr + (size_t) si * ss, sw, sh, p[3], p[4]) < 0) return -1;
    }
    return 0;
}

//================================================================================================================================
//=> - C ABI -
//================================================================================================================================

extern "C" int ft_mask (const uint8_t *fo, int rows, int cols, int r, int c) {
    ForestTile t;
    return t.msk (fo, rows, cols, r, c);
}

extern "C" int ft_cut (const uint8_t *fo, int rows, int cols, int r, int c) {
    ForestTile t;
    return t.cut (fo, rows, cols, r, c);
}

extern "C" void ft_grid (const uint8_t *fo, int rows, int cols, uint8_t *out) {
    ForestTile t;
    t.grid (fo, rows, cols, out);
}

extern "C" void ft_cuts (const uint8_t *fo, int rows, int cols, uint8_t *out) {
    ForestTile t;
    t.cuts (fo, rows, cols, out);
}

extern "C" int ft_board (uint8_t *dst, int dw, int dh, const uint8_t *gnd, int gw, int gh, const uint8_t *spr, int sw,
    int sh, int ns, const int32_t *job, int nj) {
    ForestTile t;
    return t.board (dst, dw, dh, gnd, gw, gh, spr, sw, sh, ns, job, nj);
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
