//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MK8_JW_BLEND_H
#define MK8_JW_BLEND_H

#include <cstdint>
#include <string>
#include <vector>

#include "dia_cfg.h"

//================================================================================================================================
//=> - Mk8Jw -
//================================================================================================================================

// Mk8Jw: ground blending by predefined pixel programs. The plane is cut into junction diamonds, one per tile corner, each
// the size of a tile and holding a quarter of its four tiles (nw ne sw se in the dia axes; left top bottom right on screen).
// A junction is keyed by which of its four tiles share a terrain and which of those are water; for every key and every
// pattern pick, bake() runs the mk7 dia code (pattern, corner splats, stamps, rims) once on a 2 x 2 map and keeps, per
// pixel of the diamond, its label (tile slot 0-3, or 4 = beach sand), and for rim pixels a partner label, offset and own
// weight. So that junctions meet without seams, the outer ring of each pattern, and the ring across it, is set to the own
// terrain of its tile, with sand on the water cell next to where a coast crosses; inner land cells touching water turn to
// sand. Blending is then a gather: label to terrain, terrain to a continuous texture rebuilt from its dat15 bank items
// (16 columns of 32 staggered half rows, column-major) and sampled at the world pixel modulo X_W x X_H. draw() fills an
// RGBA frame whose top-left is world (x, y), tile (r, c) with its center at ((c - r) * 50, (c + r) * 25), with no cache;
// put() draws one junction, md 0 textured, 1 in flat label colours with the rims mixed, 2 with the rim weights in gray.

class Mk8Jw {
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
    int draw (uint8_t *fr, int fw, int fh, int x, int y, int md = 0);
    void put (uint8_t *fr, int fw, int fh, int x, int y, int bx, int by, const int *t, const Px *pg, int md) const;
    void home (int &x, int &y) const;
    int key (const int *t) const;
    const std::vector<int> &keys () const { return m_ks; }
    int picks (int k) const { return m_kn[k]; }
    const Px *prog (int k, int i) const { return m_pg[m_ka[k] + i].data(); }
    int progs () const { return (int)m_pg.size(); }
    size_t bytes () const;
    double bake_ms () const { return m_bm; }
    int juncs () const { return m_nj; }
    int progd () const { return m_nk; }
    int rows () const { return m_h; }
    int cols () const { return m_w; }
    int wx0 () const { return m_x0; }
    int wy0 () const { return m_y0; }
    int wx1 () const { return m_x1; }
    int wy1 () const { return m_y1; }
    const std::string &err () const { return m_err; }

private:
    int m_w = 0;                                                                    // map cols
    int m_h = 0;                                                                    // map rows
    int m_x0 = 0;                                                                   // world left
    int m_y0 = 0;                                                                   // world top
    int m_x1 = 0;                                                                   // world right
    int m_y1 = 0;                                                                   // world bottom
    std::vector<uint8_t> m_ti;                                                      // dia terrain id per tile
    std::vector<uint8_t> m_tx[N_TX];                                                // continuous textures, padded, rgb
    const uint8_t *m_tb[TERRAIN_N] = {};                                            // texture origin per dia terrain id
    std::vector<uint8_t> m_rn;                                                      // first and end x per diamond row
    std::vector<int> m_ro;                                                          // program index of each row start
    std::vector<std::vector<Px>> m_pg;                                              // programs, by key then pick
    int m_ka[N_KY] = {};                                                            // first program of a key
    int m_kn[N_KY] = {};                                                            // programs of a key, 0 = none
    std::vector<int> m_ks;                                                          // keys baked
    double m_bm = 0.0;                                                              // bake ms
    int m_nj = 0;                                                                   // junctions in last draw
    int m_nk = 0;                                                                   // of those, with a program
    std::string m_err;                                                              // last error

    bool fail (const std::string &e);
    int tid (int u, int v) const;
};

#endif // MK8_JW_BLEND_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
