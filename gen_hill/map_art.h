//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef MAP_ART_H
#define MAP_ART_H

#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "art_noise.h"
#include "mk8_jw_blend.h"
#include "mk8_tw_blend.h"

//================================================================================================================================
//=> - MapArt -
//================================================================================================================================

// MapArt: a full game map (terrain and climate PPMs) drawn as climate and water tiles, blended by the mk8 pixel programs,
// per tile (Mk8Tw, the default) or per junction (Mk8Jw) as picked at load, with hills and mountains z-lifted on top by an
// ArtSet. Tile (r, c) has its center at ((c - r) * 50, (c + r) * 25) in world px. bl() switches to flat tiles from the
// dat15 banks, which also give the minimap colours. Sprite sizes pick s4 or s2 on aligned all-hill (or all-mountain)
// blocks, else s1; the sheet row is the tile mod 4, 8 or 16 and the column the mate mask, as in art_board.py, with its
// fallbacks (s4s1d, s4s2, s2s1) and the recursive mating rc() switches. Map edges do not wrap. Mountains use the fused
// cache over the hill picked from the land grid (hills plus mountains); the cache is dropped once it holds A_CAP pairs.
// rnd() lays the (blended or flat) ground into m_gb, the frame plus the rows a sprite can lift from, copies it to the
// frame, and the sprites take their colour from it, each pixel from the ground it was lifted off. The frame is RGBA, its
// top-left at world (x, y), and only tiles that reach into it are drawn. draw() fills the frame from m_pn, fully rendered
// C_W x C_H panes on a world-aligned grid, each made by rnd() the first time it reaches into the window and dropped once
// it leaves; dirty(r, c) drops the panes that tile's ground, sprite or blend can touch, for later map changes. Trees
// come from the pre-culled hill and hill+mountain root sheets, packed on the same cells as the height sheets; each pane
// looks a tile up with the same pick key as its height sprite, builds vis lists of the still visible sprite and shadow
// pixels, then draws those lists. Desert tiles take no trees; every other hill and mountain does.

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
    static const int B_TW = 0;                                                      // blender: mk8 per tile
    static const int B_JW = 1;                                                      // blender: mk8 per junction
    static const int C_W = 800;                                                     // cache pane width, px
    static const int C_H = 400;                                                     // cache pane height, px

    bool load (const std::string &terr, const std::string &clim, const std::string &dat, const std::string &art,
        const std::string &mate, const std::string &tex, const std::string &bld, int bm = B_TW);
    int draw (uint8_t *fr, int fw, int fh, int x, int y) const;
    void mini (uint8_t *px, int mw, int mh) const;
    void home (int &x, int &y) const;
    void dirty (int r, int c);
    void rc (bool on);
    bool rc () const { return m_rc; }
    void bl (bool on);
    bool bl () const { return m_bl; }
    int bm () const { return m_bm; }
    size_t panes () const { return m_pn.size(); }
    int made () const { return m_nm; }
    int rows () const { return m_h; }
    int cols () const { return m_w; }
    int wx0 () const { return m_x0; }
    int wy0 () const { return m_y0; }
    int wx1 () const { return m_x1; }
    int wy1 () const { return m_y1; }
    const ArtSet &art () const { return m_art; }
    const std::string &err () const { return m_err; }
    bool trees () const { return m_tok; }

private:
    struct Bank {
        int m_rows = 0;                                                             // bank rows
        int m_cols = 0;                                                             // bank cols
        std::vector<uint8_t> m_px;                                                  // rgb per item, T_W * T_H * 3
        std::vector<uint8_t> m_rn;                                                  // first and end x per item row
        uint8_t m_mc[3] = {0, 0, 0};                                                // mean colour, for the minimap
    };

    struct Pane {
        std::vector<uint8_t> m_px;                                                  // rendered rgba, C_W * C_H
        int m_fr = 0;                                                               // last frame drawn
    };

    int m_w = 0;                                                                    // map cols
    int m_h = 0;                                                                    // map rows
    int m_x0 = 0;                                                                   // world left
    int m_y0 = 0;                                                                   // world top
    int m_x1 = 0;                                                                   // world right
    int m_y1 = 0;                                                                   // world bottom
    int m_top = 0;                                                                  // px a sprite reaches above its center
    std::vector<uint8_t> m_kd;                                                      // 0 flat, 1 hill, 2 mountain
    std::vector<uint8_t> m_ti;                                                      // dia terrain id per tile
    std::vector<uint16_t> m_pm;                                                     // mountain pick: sheet << 13, col << 8, row
    std::vector<uint16_t> m_ph;                                                     // land (hill) pick, same packing
    Bank m_bk[N_BANK];                                                              // flat tile banks
    int m_mb[4][4] = {};                                                            // mate board, N E S W bits
    int m_sh[N_SH] = {-1, -1, -1, -1, -1, -1};                                      // ArtSet sheet per pick sheet
    bool m_rc = true;                                                               // recursive mating
    int m_lx[N_CL] = {0, 0, 0, 0};                                                  // ArtSet land per climate bank
    bool m_bl = true;                                                               // blend, else flat tiles
    int m_bm = B_TW;                                                                // blender in use
    mutable Mk8Tw m_tw;                                                             // mk8 per tile, loaded if m_bm is B_TW
    mutable Mk8Jw m_jw;                                                             // mk8 per junction, loaded if m_bm is B_JW
    mutable std::vector<uint8_t> m_gb;                                              // ground, rgba, frame plus sprite reach
    mutable std::unordered_map<uint64_t, Pane> m_pn;                                // panes in the window, by grid key
    mutable int m_fr = 0;                                                           // frame count
    mutable int m_nm = 0;                                                           // panes made in the last draw
    ArtSet m_art;                                                                   // sheets, feet and the fused cache
    std::string m_err;                                                              // last load error
    bool m_tok = false;                                                             // tree sheets and sprites loaded
    int m_tcw[2][N_SH] = {};                                                        // tree sheet cell width, hill/both x sheet
    int m_tch[2][N_SH] = {};                                                        // tree sheet cell height
    int m_tnr[2][N_SH] = {};                                                        // tree sheet rows
    int m_tnc[2][N_SH] = {};                                                        // tree sheet cols
    std::vector<uint16_t> m_tr[2][N_SH];                                            // roots: x, y, variant per cell
    std::vector<uint16_t> m_tn[2][N_SH];                                            // root count per cell
    std::vector<int16_t> m_sx[16];                                                  // tree sprite dx, dy
    std::vector<uint8_t> m_sc[16];                                                  // tree sprite rgba
    std::vector<int16_t> m_hx[16];                                                  // shadow dx, dy
    std::vector<uint8_t> m_ha[16];                                                  // shadow alpha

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
    void tile (uint8_t *fr, int fw, int fh, int x, int y, const uint8_t *px, const uint8_t *rn) const;
    int rnd (uint8_t *fr, int fw, int fh, int x, int y) const;
    bool tload (const std::string &dir);
    float th (int r, int c, int x, int y) const;
    int tput (uint8_t *fr, int fw, int fh, int x, int y, int gh) const;
};

#endif // MAP_ART_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
