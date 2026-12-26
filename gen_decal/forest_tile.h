//================================================================================================================================
// ForestTile: corner masks for non-forest tiles, and RGBA compositing of grass diamonds and forest stamps onto a board.
//================================================================================================================================

#ifndef FOREST_TILE_H
#define FOREST_TILE_H

#include <cstdint>

//================================================================================================================================
//=> - ForestTile -
//================================================================================================================================

// ForestTile reads a forest flag grid and paints iso boards. A tile corner is active on a non-forest tile when both
// edge-neighbours that meet at that diamond vertex are forest. A forest tile cuts a corner when the other three tiles
// that share that vertex are non-forest. Mask bits are back, right, front, left. Board jobs are packed as gx, gy, si,
// sx, sy: ground at gx, gy, then stamp si at sx, sy, or no stamp when si is negative. Paint order is the job order.
// Map edges count as non-forest.

class ForestTile {
public:
    static const int N_DIR = 4;                                                     // edge neighbours
    static const int N_JOB = 5;                                                     // ints per board job
    static const int C_BACK = 1;                                                    // top vertex
    static const int C_RIGHT = 2;                                                   // right vertex
    static const int C_FRONT = 4;                                                   // bottom vertex
    static const int C_LEFT = 8;                                                    // left vertex

    int msk (const uint8_t *fo, int rows, int cols, int r, int c) const;
    int cut (const uint8_t *fo, int rows, int cols, int r, int c) const;
    void grid (const uint8_t *fo, int rows, int cols, uint8_t *out) const;
    void cuts (const uint8_t *fo, int rows, int cols, uint8_t *out) const;
    int over (uint8_t *dst, int dw, int dh, const uint8_t *src, int sw, int sh, int x, int y) const;
    int board (uint8_t *dst, int dw, int dh, const uint8_t *gnd, int gw, int gh, const uint8_t *spr, int sw, int sh,
        int ns, const int32_t *job, int nj) const;

private:
    int fo (const uint8_t *fo, int rows, int cols, int r, int c) const;
    void blend (uint8_t *d, const uint8_t *s) const;
};

//================================================================================================================================
//=> - C ABI -
//================================================================================================================================

extern "C" {
    int ft_mask (const uint8_t *fo, int rows, int cols, int r, int c);
    int ft_cut (const uint8_t *fo, int rows, int cols, int r, int c);
    void ft_grid (const uint8_t *fo, int rows, int cols, uint8_t *out);
    void ft_cuts (const uint8_t *fo, int rows, int cols, uint8_t *out);
    int ft_board (uint8_t *dst, int dw, int dh, const uint8_t *gnd, int gw, int gh, const uint8_t *spr, int sw, int sh,
        int ns, const int32_t *job, int nj);
}

#endif // FOREST_TILE_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
