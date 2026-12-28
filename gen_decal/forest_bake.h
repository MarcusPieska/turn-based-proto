//================================================================================================================================
// ForestBake: builds one forest stamp from tree feet, and paints the matching placement map of those feet.
//================================================================================================================================

#ifndef FOREST_BAKE_H
#define FOREST_BAKE_H

#include <cstdint>

//================================================================================================================================
//=> - ForestBake -
//================================================================================================================================

// ForestBake seeds the CPython random generator from the stamp seed, draws pine or broadleaf trees at the given feet, and
// alpha-blends shadows and trees onto an RGBA canvas. Feet are packed as x, y, kind. Shadow tables are packed as height,
// width, height, byte offset, with one table per tree kind. The canvas size is the placement stamp canvas. place() paints
// magenta outside the diamond, white on empty diamond pixels, 0 at a pine foot and 1 at a broadleaf foot.

class ForestBake {
public:
    int bake (uint8_t *dst, int cw, int ch, const int32_t *feet, int nf, int seed, const uint8_t *psh,
        const int32_t *pmeta, int pn, const uint8_t *bsh, const int32_t *bmeta, int bn);
    int place (uint8_t *dst, int cw, int ch, int ps, int pt, int dw, int dh, const int32_t *feet, int nf);

private:
    static const int N_MT = 624;                                                    // MT19937 state length
    static const int M_MT = 397;                                                    // MT19937 twist offset

    uint32_t m_mt[N_MT];                                                            // generator state
    int m_ix;                                                                       // next state index

    void seed_int (uint64_t s);
    void init_gen (uint32_t s);
    void init_arr (const uint32_t *key, int n);
    uint32_t gen ();
    uint32_t bits (int k);
    int below (int n);
    int randint (int a, int b);
    double rnd ();
    int clamp (int v) const;
    void blend (uint8_t *d, int r, int g, int b, int a) const;
    void paste (uint8_t *dst, int cw, int ch, const uint8_t *src, int sw, int sh, int x0, int y0) const;
    void shade (uint8_t *dst, int cw, int ch, const uint8_t *src, int sw, int sh, int x0, int y0, int *mask) const;
    void pine (uint8_t *out, int *w, int *h);
    void broad (uint8_t *out, int *w, int *h);
    void flip_x (uint8_t *pix, int w, int h) const;
    const uint8_t *shadow (int kind, int ht, const uint8_t *psh, const int32_t *pmeta, int pn, const uint8_t *bsh,
        const int32_t *bmeta, int bn, int *sw, int *sh) const;
};

//================================================================================================================================
//=> - C ABI -
//================================================================================================================================

extern "C" {
    int fb_bake (uint8_t *dst, int cw, int ch, const int32_t *feet, int nf, int seed, const uint8_t *psh,
        const int32_t *pmeta, int pn, const uint8_t *bsh, const int32_t *bmeta, int bn);
    int fb_place (uint8_t *dst, int cw, int ch, int ps, int pt, int dw, int dh, const int32_t *feet, int nf);
}

#endif // FOREST_BAKE_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
