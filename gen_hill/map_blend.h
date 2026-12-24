//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MAP_BLEND_H
#define MAP_BLEND_H

#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "dia_dat15.h"
#include "dia_edge.h"
#include "dia_pat.h"
#include "dia_sisj.h"

//================================================================================================================================
//=> - MapBlend -
//================================================================================================================================

// MapBlend: the blended ground of a full game map (terrain and climate PPMs), alone, to time and tune the blending. Each
// tile is a dia terrain id; the mk7 dia code (junction patterns, sub-tile stamps, corner splats, edge rims) runs on the
// map turned to its own axes, (c, m_h - r), per B_CH square chunk with B_HL tiles of halo, seeded and textured from map
// coordinates so chunks meet without seams. draw() fills an RGBA frame whose top-left is world (x, y), tile (r, c) with
// its center at ((c - r) * 50, (c + r) * 25); a chunk is blended when one of its tiles reaches the frame and dropped
// once a draw does not use it. A chunk of one terrain, halo included, copies its bank tiles as they are; in the others,
// tiles whose 3 x 3 neighbourhood is one terrain skip the stamps, splats and rims and are painted from their bank tile
// first; stamps are painted only within B_PAD px of the kept tiles, and rims only on their pixels. m_st sums the ms of
// each blend stage, over m_nb chunks (m_nu of them copied), until zero().

class MapBlend {
public:
    static const int N_BANK = 7;                                                    // desert plains grass black ocean sea coast
    static const int T_W = 101;                                                     // bank tile width
    static const int T_H = 51;                                                      // bank tile height
    static const int U_DX = 50;                                                     // half tile width
    static const int U_DY = 25;                                                     // half tile height
    static const int B_CH = 8;                                                      // chunk side, tiles
    static const int B_HL = 2;                                                      // chunk halo, tiles
    static const int B_PAD = 6;                                                     // px painted around kept tiles, for rims
    static const int N_ST = 6;                                                      // stages: ids junc corn tex rim out

    bool load (const std::string &terr, const std::string &clim, const std::string &dat, const std::string &bld);
    int draw (uint8_t *fr, int fw, int fh, int x, int y);
    void home (int &x, int &y) const;
    void clear () { m_ck.clear(); }
    void zero ();
    const double *st () const { return m_st; }
    int built () const { return m_nb; }
    int uni () const { return m_nu; }
    size_t chunks () const { return m_ck.size(); }
    int rows () const { return m_h; }
    int cols () const { return m_w; }
    int wx0 () const { return m_x0; }
    int wy0 () const { return m_y0; }
    int wx1 () const { return m_x1; }
    int wy1 () const { return m_y1; }
    const std::string &err () const { return m_err; }

private:
    struct Chunk {
        std::vector<uint8_t> m_px;                                                  // B_CH * B_CH blended tiles, rgb
        int m_fr = 0;                                                               // last frame drawn
    };

    int m_w = 0;                                                                    // map cols
    int m_h = 0;                                                                    // map rows
    int m_x0 = 0;                                                                   // world left
    int m_y0 = 0;                                                                   // world top
    int m_x1 = 0;                                                                   // world right
    int m_y1 = 0;                                                                   // world bottom
    std::vector<uint8_t> m_ti;                                                      // dia terrain id per tile
    std::vector<uint8_t> m_rn;                                                      // first and end x per tile row
    DiaDat15 m_dd[N_BANK];                                                          // tile banks
    const DiaDat15 *m_db[TERRAIN_N] = {};                                           // bank per dia terrain id
    PatSet m_pt;                                                                    // junction pattern banks
    DiaSiSj m_sj;                                                                   // sub-tile stamp and corner splats
    DiaEdge m_ed;                                                                   // edge rims
    std::unordered_map<int, Chunk> m_ck;                                            // blended chunks on screen
    std::vector<uint8_t> m_im;                                                      // chunk image, rgb, reused
    std::vector<int> m_pi;                                                          // texture id per chunk image pixel
    int m_fr = 0;                                                                   // frame count
    double m_st[N_ST] = {};                                                         // ms per stage, summed
    int m_nb = 0;                                                                   // chunks blended, summed
    int m_nu = 0;                                                                   // of those, one terrain copied as is
    std::string m_err;                                                              // last load error

    bool fail (const std::string &e);
    void build (int kr, int kc, Chunk &k);
    const uint8_t *cell (int r, int c);
    bool at (int u, int v, int &r, int &c) const;
    void tile (uint8_t *fr, int fw, int fh, int x, int y, const uint8_t *px) const;
};

#endif // MAP_BLEND_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
