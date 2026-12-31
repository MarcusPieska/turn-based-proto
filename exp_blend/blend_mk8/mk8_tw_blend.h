//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MK8_TW_BLEND_H
#define MK8_TW_BLEND_H

#include <cstdint>
#include <string>
#include <vector>

#include "dia_cfg.h"

//================================================================================================================================
//=> - Mk8Tw -
//================================================================================================================================

// Mk8Tw: the mk8 pixel-program blending (see Mk8Jw) done per tile, so it can share a pass with the Z-lift. The programs are
// baked per junction as in Mk8Jw: one per tile corner, keyed by which of its four tiles share a terrain and which are water,
// with per pixel a label (tile slot 0-3, or 4 = sand), and for rim pixels a partner label, offset and own weight. A tile
// holds a quarter of each of its four corner junctions (left top bottom right on screen); m_sg lists, per tile row, the
// spans that fall in each junction and where they start in its program. At map load, jtab() picks the program of every
// junction, kept by its nw tile in m_jt beside the ocean-padded ids m_tp, so tile() only reads its four junctions there and
// walks its pixels in rows, gathering label to terrain to continuous texture (rebuilt from the dat15 bank items, sampled
// at the world pixel modulo X_W x X_H). px() gives the colour of any world pixel, for the lifted reads of the Z-lift,
// ground (x, y + z). draw() fills an RGBA frame whose top-left is world (x, y), tile (r, c) with its center at
// ((c - r) * 50, (c + r) * 25); md 0 textured, 1 in flat label colours with the rims mixed, 2 with the rim weights in gray.
// draw(), tile() and px() stay as the climate-only blender. drawf(), tilef() and pxf() are the farm blender: ld_fc() takes
// the packed farm cells and ld_fm() the per-tile farm kind. A farm tile that touches water samples that tile's farm cell
// in place of the climate texture, so the same rims mix farm with sand and water. Blend labels collapse tiles that share a
// terrain, which is fine for climate textures and wrong for per-tile farms, so a land pixel takes the farm of the tile that
// owns it. A farm tile that does not touch water keeps the climate texture here; MapArt stamps the farm sheet on those
// tiles after the ground, as before. fnb() selects the native-blend farm path: the climate and beach mix stays as draw(),
// and the farm cell is tuned in only where the native land weight is at least the given limit, 0-100.

class Mk8Tw {
public:
    static const int T_W = 101;                                                     // tile and junction width
    static const int T_H = 51;                                                      // tile and junction height
    static const int U_DX = 50;                                                     // half tile width
    static const int U_DY = 25;                                                     // half tile height
    static const int X_W = 1600;                                                    // texture period x
    static const int X_H = 800;                                                     // texture period y
    static const int X_PD = 8;                                                      // texture pad left and top
    static const int X_SW = X_W + 128;                                              // padded texture stride, px
    static const int X_SH = X_H + 72;                                               // padded texture rows
    static const int N_TX = 7;                                                      // desert plains grass black ocean sea coast
    static const int N_LB = 5;                                                      // labels: four tile slots and sand
    static const int L_SD = 4;                                                      // sand label
    static const int N_KY = 1024;                                                   // junction keys: classes 3 x 2 bits, water 4
    static const int N_TRY = 200;                                                   // seeds tried per key for the picks
    static const int R_TK = 3;                                                      // rim thickness, px
    static const int R_WD = 15;                                                     // rim weight step per px
    static const int R_AA = 5;                                                      // rim weight cut per extra other neighbour

    struct Px {
        int16_t m_d;                                                                // partner offset in padded texture px
        uint8_t m_o;                                                                // own label
        uint8_t m_p;                                                                // partner label
        uint8_t m_w;                                                                // own weight, 100 = no rim
    };

    bool load (const std::string &terr, const std::string &clim, const std::string &tex, const std::string &bld);
    bool ld_tex (const std::string &root);
    bool bake (const std::string &bld);
    bool ld_map (const std::string &terr, const std::string &clim);
    bool ld_map (int w, int h, const uint8_t *terr, const uint8_t *clim);
    bool ld_fc (const uint8_t *px, int nk, int nv, int cw, int ch, int ox, int oy);
    void ld_fm (const uint8_t *fm);
    void fnb (int on, int lm);
    int draw (uint8_t *fr, int fw, int fh, int x, int y, int md = 0);
    bool tile (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, int md = 0) const;
    void px (int x, int y, uint8_t *o) const;
    int drawf (uint8_t *fr, int fw, int fh, int x, int y, int md = 0);
    bool tilef (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, int md = 0) const;
    void pxf (int x, int y, uint8_t *o) const;
    void home (int &x, int &y) const;
    int key (const int *t) const;
    int progs () const { return (int)m_pg.size(); }
    size_t bytes () const;
    double bake_ms () const { return m_bm; }
    int tiles () const { return m_nt; }
    int progd () const { return m_nk; }
    int rows () const { return m_h; }
    int cols () const { return m_w; }
    int wx0 () const { return m_x0; }
    int wy0 () const { return m_y0; }
    int wx1 () const { return m_x1; }
    int wy1 () const { return m_y1; }
    const std::string &err () const { return m_err; }

private:
    struct Sg {
        int16_t m_x;                                                                // first tile x
        int16_t m_n;                                                                // length, px
        int m_q;                                                                    // junction: 0 top, 1 left, 2 right, 3 bottom
        int m_i;                                                                    // program index of the first px
    };

    int m_w = 0;                                                                    // map cols
    int m_h = 0;                                                                    // map rows
    int m_x0 = 0;                                                                   // world left
    int m_y0 = 0;                                                                   // world top
    int m_x1 = 0;                                                                   // world right
    int m_y1 = 0;                                                                   // world bottom
    int m_ox = 0;                                                                   // world to texture x
    int m_oy = 0;                                                                   // world to texture y
    std::vector<uint8_t> m_ti;                                                      // dia terrain id per tile
    int m_pw = 0;                                                                   // padded map width, m_w + 2
    std::vector<uint8_t> m_tp;                                                      // terrain ids, one tile of ocean around
    std::vector<uint8_t> m_ff;                                                      // farm kind, one tile of none around
    std::vector<uint16_t> m_jt;                                                     // program + 1 per junction, by its nw tile
    std::vector<uint8_t> m_fc;                                                      // farm cells, kind x variant x rgba
    int m_fnk = 0;                                                                  // farm kinds in m_fc
    int m_fnv = 0;                                                                  // farm variants per kind
    int m_fcw = 0;                                                                  // farm cell width
    int m_fch = 0;                                                                  // farm cell height
    int m_fox = 0;                                                                  // farm cell origin x, from tile centre
    int m_foy = 0;                                                                  // farm cell origin y, from tile centre
    int m_fnb = 0;                                                                  // 1 = farm only where native land is pure
    int m_flm = 100;                                                                // native weight 0-100, farm cut below this
    std::vector<uint8_t> m_tx[N_TX];                                                // continuous textures, padded, rgb
    const uint8_t *m_tb[TERRAIN_N] = {};                                            // texture origin per dia terrain id
    std::vector<uint8_t> m_rn;                                                      // first and end x per diamond row
    std::vector<int> m_ro;                                                          // program index of each row start
    std::vector<Sg> m_sg;                                                           // tile row spans per junction
    std::vector<int> m_so;                                                          // first span of each tile row
    std::vector<std::vector<Px>> m_pg;                                              // programs, by key then pick
    int m_ka[N_KY] = {};                                                            // first program of a key
    int m_kn[N_KY] = {};                                                            // programs of a key, 0 = none
    double m_bm = 0.0;                                                              // bake ms
    int m_nt = 0;                                                                   // tiles in last draw
    int m_nk = 0;                                                                   // of those, blended
    std::string m_err;                                                              // last error

    bool fail (const std::string &e);
    int tid (int u, int v) const;
    const Px *jun (int u, int v, int *t) const;
    void spans ();
    void jtab ();
    void fcol (int pr, int pc, int wx, int wy, int ter, uint8_t *o) const;
    void fovr (int r, int c, int wx, int wy, uint8_t *o) const;
    bool fwet (int r, int c) const;
    void twho (int wx, int wy, int &r, int &c) const;
};

#endif // MK8_TW_BLEND_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
