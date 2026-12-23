//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MAP_ART_H
#define MAP_ART_H

#include <cstdint>
#include <string>
#include <vector>

#include "art_noise.h"

//================================================================================================================================
//=> - MapArt -
//================================================================================================================================

// MapArt: a full game map (terrain and climate PPMs) drawn as flat climate and water tiles from the dat15 banks, with hills
// and mountains z-lifted on top by an ArtSet. No blending. Tile (r, c) has its center at ((c - r) * 50, (c + r) * 25) in
// world px. Sprite sizes pick s4 or s2 on aligned all-hill (or all-mountain) blocks, else s1; the sheet row is the tile
// mod 4, 8 or 16 and the column the mate mask, as in art_board.py, with its fallbacks (s4s1d, s4s2, s2s1) and the
// recursive mating rc() switches. Map edges do not wrap. Mountains use the fused cache over the hill picked from the land
// grid (hills plus mountains); the cache is dropped once it holds A_CAP pairs. Sprites take the land texture of their
// tile's climate, the same blurred texture its flat bank was cut from, loaded from the texture root as ArtSet lands.
// draw() fills an RGBA frame whose top-left is world (x, y), drawing only tiles that reach into it.

class MapArt {
public:
    static const int N_BANK = 7;                                                    // desert plains grass black ocean sea coast
    static const int N_SH = 6;                                                      // s1 s2 s4 s2s1 s4s2 s4s1d
    static const int N_CL = 4;                                                      // land banks, one per climate
    static const int T_W = 101;                                                     // bank tile width
    static const int T_H = 51;                                                      // bank tile height
    static const int U_DX = 50;                                                     // half tile width
    static const int U_DY = 25;                                                     // half tile height
    static const int A_CW = 124;                                                    // foot cell width of the add
    static const int A_FT = 74;                                                     // foot cell height of the add
    static const int A_CAP = 4096;                                                  // fused pairs kept before a drop
    static const uint16_t P_NONE = 0xffff;                                          // no sprite on the tile

    bool load (const std::string &terr, const std::string &clim, const std::string &dat, const std::string &art,
        const std::string &mate, const std::string &tex);
    int draw (uint8_t *fr, int fw, int fh, int x, int y) const;
    void mini (uint8_t *px, int mw, int mh) const;
    void home (int &x, int &y) const;
    void rc (bool on);
    bool rc () const { return m_rc; }
    int rows () const { return m_h; }
    int cols () const { return m_w; }
    int wx0 () const { return m_x0; }
    int wy0 () const { return m_y0; }
    int wx1 () const { return m_x1; }
    int wy1 () const { return m_y1; }
    const ArtSet &art () const { return m_art; }
    const std::string &err () const { return m_err; }

private:
    struct Bank {
        int m_rows = 0;                                                             // bank rows
        int m_cols = 0;                                                             // bank cols
        std::vector<uint8_t> m_px;                                                  // rgb per item, T_W * T_H * 3
        std::vector<uint8_t> m_rn;                                                  // first and end x per item row
        uint8_t m_mc[3] = {0, 0, 0};                                                // mean colour, for the minimap
    };

    int m_w = 0;                                                                    // map cols
    int m_h = 0;                                                                    // map rows
    int m_x0 = 0;                                                                   // world left
    int m_y0 = 0;                                                                   // world top
    int m_x1 = 0;                                                                   // world right
    int m_y1 = 0;                                                                   // world bottom
    int m_top = 0;                                                                  // px a sprite reaches above its center
    std::vector<uint8_t> m_kd;                                                      // 0 flat, 1 hill, 2 mountain
    std::vector<uint8_t> m_tb;                                                      // bank per tile
    std::vector<uint16_t> m_pm;                                                     // mountain pick: sheet << 13, col << 8, row
    std::vector<uint16_t> m_ph;                                                     // land (hill) pick, same packing
    Bank m_bk[N_BANK];                                                              // flat tile banks
    int m_mb[4][4] = {};                                                            // mate board, N E S W bits
    int m_sh[N_SH] = {-1, -1, -1, -1, -1, -1};                                      // ArtSet sheet per pick sheet
    bool m_rc = true;                                                               // recursive mating
    int m_lx[N_CL] = {0, 0, 0, 0};                                                  // ArtSet land per climate bank
    ArtSet m_art;                                                                   // sheets, feet and the fused cache
    std::string m_err;                                                              // last load error

    bool fail (const std::string &e);
    bool bank (const std::string &path, Bank &b);
    bool mate (const std::string &path);
    bool tex (const std::string &path, int k);
    bool on (int k, int r, int c) const;
    bool blk (int k, int r, int c, int s) const;
    bool mt (int r, int c, int d) const;
    int e2 (int k, int r, int c, int d) const;
    int e4 (int k, int r, int c, int d) const;
    int ef (int k, int r, int c, int d) const;
    uint16_t pick (int k, int r, int c) const;
    void picks ();
    bool at (int u, int v, int &r, int &c) const;
    void flat (uint8_t *fr, int fw, int fh, int x, int y, int r, int c) const;
};

#endif // MAP_ART_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
