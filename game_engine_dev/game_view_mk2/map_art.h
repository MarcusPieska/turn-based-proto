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

class GameArraySimple;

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
// it leaves; dirty(r, c) drops the panes that tile's ground, sprite or blend can touch, for later map changes. The climate
// blender draw() stays in the code; rnd() uses drawf(), which treats a farm tile as a texture only when that tile touches
// water: farm-p2-r with sparse hedges on plains, farm-p2-r with dense hedges on grassland, and farm-p3-r with dense hedges
// on black soil. Those cells sit in the ground pass, mixed by the same rims as the climate textures. A farm tile that does
// not touch water keeps the old stamp of the farm sheet after the ground. Flat tiles and the junction blender still stamp
// every farm sheet. Owner borders from border1-std are then painted into that same ground. An owned tile draws a
// segment when the neighbour across it has a different owner, including none. Unowned tiles draw nothing, so the hill
// sprites lift the player's border with the land. A forest tile with a border asks for a tile mask and places trees
// one by one, skipping a root that sits on a border pixel. Forest tiles with no border and no river keep the full-tile
// tree sprites. os() shades the ground by owner colour, using one tile mask reused for every player on the pane.
// rnd() then stamps any farm tiles from crops(), then walks tiles back
// to front in screen order. City tiles then take the city sprite from img-content/cities, stamped on the frame after the
// ground, with the sprite centre on the tile and alpha kept for the shadow. Before each row's
// tiles, rnd() draws that row's rivers from
// the river1 sheets: each linked river tile gets one receiver, then the tile stamps only its two upward river links.
// A river link whose two tiles are both water is skipped. A link between land and water uses a mouth sprite, packed
// with the land end as the stamp origin. Receivers are not placed on water tiles.
// m_rb is a scratch bit per tile for the pane being built. A flat forest tile without a river takes a stamp from the
// newest forest sheets, picked by the config rank: black soil, grassland and plains start at order 1, 3 and 5, and a
// river moves one step toward the top, clamped to the ordered sheets. A flat river tile draws trees from packed
// placement roots. Each root is two bytes, x and y, and the last bit of y is pine or broadleaf. A root is kept only
// where that tile's receiver and its four river segments are magenta. For edge forming, overlay forest on a flat or
// hill tile counts as forest, and so does a non-desert mountain. Flat forest edges cut corners, dent open line sides
// and bump or add onto the touching flat non-forest tile. A hill uses the same corner, dent and bump rules by masking
// its root placements. A hill or mountain tile draws its height sprite, then its trees from the pre-culled root sheets
// packed on the same cells as the height sheets, using the same pick key as that sprite. Hill trees follow the overlay
// forest marks, plus corner adds and bumps on a non-forest hill; mountains keep trees on every non-desert tile. Desert
// tiles take no trees. hit() picks the tile under a world pixel, including a lifted hill or mountain. tell() prints
// that tile and its eight neighbours. wood() flips the forest mark on a land tile and rebuilds the forest edges.
// bench() paints the map in cache panes with no window and prints average times by tile category. gbld() stores the two
// upper borders of each hill span cell as x,y byte pairs; hbd() returns those pairs and the sprite origin for a hill tile.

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
    static const int F_N = 41;                                                      // forest sheets loaded for one rank slot
    static const int F_OY = 53;                                                     // forest stamp diamond centre y
    static const int F_V = 16;                                                      // flat tree variants per kind
    static const int FM_N = 8;                                                      // farm sheet cells
    static const int FM_K = 3;                                                      // plains, grassland, black soil
    static const int B_MW = 120;                                                    // border tile mask width
    static const int B_MH = 70;                                                     // border tile mask height

    bool load (const std::string &terr, const std::string &clim, const std::string &dat, const std::string &art,
        const std::string &mate, const std::string &tex, const std::string &bld, int bm = B_TW);
    bool load (const GameArraySimple &map, const std::string &dat, const std::string &art, const std::string &mate,
        const std::string &tex, const std::string &bld, int bm = B_TW);
    bool maps (const std::string &terr, const std::string &clim);
    bool maps (const GameArraySimple &map);
    void crops (const uint8_t *on, const uint8_t *rgba, int cw, int ch, const int16_t *dx, const int16_t *dy);
    void city (const uint16_t *x, const uint16_t *y, int n);
    int draw (uint8_t *fr, int fw, int fh, int x, int y) const;
    void mini (uint8_t *px, int mw, int mh) const;
    void home (int &x, int &y) const;
    void dirty (int r, int c);
    void rc (bool on);
    bool rc () const { return m_rc; }
    void bl (bool on);
    bool bl () const { return m_bl; }
    void os (bool on);
    bool os () const { return m_os; }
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
    int kd (int r, int c) const;
    bool hbd (int r, int c, int &ox, int &oy, const uint8_t *&xy, int &n) const;
    size_t bpn () const { return m_bxy.size() / 2; }
    bool hit (int wx, int wy, int &r, int &c) const;
    void tell (int r, int c) const;
    int wood (int r, int c);
    void bench () const;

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

    struct Stamp {
        std::vector<int16_t> m_xy;                                                  // opaque pixel dx, dy from stamp origin
        std::vector<uint8_t> m_px;                                                  // opaque pixel rgba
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
    mutable int m_bt = 0;                                                           // 1 while bench accumulates tile times
    mutable double m_bms[9] = {};                                                   // bench ms by tile category
    mutable int m_bn[9] = {};                                                       // bench tile counts by category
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
    std::vector<uint8_t> m_fo;                                                      // 1 if overlay forest on flat or hill
    std::vector<uint8_t> m_rv;                                                      // 1 if the tile has a river
    int m_fw = 0;                                                                   // forest stamp width
    int m_fh = 0;                                                                   // forest stamp height
    int m_fn = 0;                                                                   // forest sheet cells on a side
    int m_nr = 0;                                                                   // ordered forest sheets loaded
    int m_sd = 1;                                                                   // forest placement seed
    std::vector<uint8_t> m_fc;                                                      // root count per packed forest cell
    std::vector<uint32_t> m_fi;                                                     // first packed root of each forest cell
    std::vector<uint8_t> m_fp;                                                      // packed roots: x, y with kind in bit 7
    std::vector<Stamp> m_st;                                                        // packed forest cells, rank x sheet x cell
    std::vector<int16_t> m_ux[2][F_V];                                              // flat tree dx, dy, pine then broadleaf
    std::vector<uint8_t> m_uc[2][F_V];                                              // flat tree rgba
    std::vector<int16_t> m_vx[2][F_V];                                              // flat shadow dx, dy
    std::vector<uint8_t> m_va[2][F_V];                                              // flat shadow alpha
    std::vector<uint8_t> m_fk;                                                      // 0 none, 1 forest stamp, 2 edge stamp
    std::vector<uint8_t> m_fs;                                                      // ordered rank slot per tile
    std::vector<uint8_t> m_fa;                                                      // forest cut or dent, or edge add mask
    std::vector<uint8_t> m_fb;                                                      // edge bump mask
    std::vector<uint8_t> m_hc;                                                      // small corner bit per hill foot pixel
    std::vector<uint8_t> m_hw[4];                                                   // wide corner mask per hill foot pixel
    std::vector<uint8_t> m_hd[4];                                                   // dent mask per hill foot pixel
    std::vector<Stamp> m_rs;                                                        // river segment stamps, line x 4 flips
    std::vector<Stamp> m_ms;                                                        // river mouth stamps, one per flip
    Stamp m_rq;                                                                     // river receiver stamp
    mutable std::vector<uint8_t> m_rb;                                              // receiver stamped, scratch for one pane
    mutable std::vector<int> m_rhv;                                                 // tiles whose receiver bit was set this pane
    int m_rw = 0;                                                                   // river cell width
    int m_rh = 0;                                                                   // river cell height
    int m_rn = 0;                                                                   // river lines in the sheet
    int m_rrad = 0;                                                                 // river receiver radius
    int m_rax[4] = {};                                                              // segment start anchor x per flip
    int m_ray[4] = {};                                                              // segment start anchor y per flip
    int m_rok = 0;                                                                  // 1 if river sheets loaded
    std::vector<uint8_t> m_rm;                                                      // river allow bits, 1 where magenta
    std::vector<uint8_t> m_mm;                                                      // mouth allow bits, 1 where magenta
    std::vector<uint8_t> m_qm;                                                      // receiver allow bits, 1 where magenta
    int m_qw = 0;                                                                   // receiver width
    int m_qh = 0;                                                                   // receiver height
    int m_rbw = 0;                                                                  // allow-bit bytes per river cell
    std::vector<uint8_t> m_fon;                                                     // 1 if the tile has a farm stamp
    std::vector<uint8_t> m_fpx;                                                     // farm stamp rgba, one cell per tile
    std::vector<int16_t> m_fdx;                                                     // farm stamp left from tile centre
    std::vector<int16_t> m_fdy;                                                     // farm stamp top from tile centre
    int m_fcw = 0;                                                                  // farm stamp width
    int m_fch = 0;                                                                  // farm stamp height
    std::vector<uint8_t> m_fm;                                                      // 0 none, 1 plains, 2 grass, 3 black farm
    Stamp m_ft[FM_K][FM_N];                                                         // packed farm cells, kind x variant
    int m_fok = 0;                                                                  // 1 if farm sheets loaded
    std::vector<uint8_t> m_ow;                                                      // civ owner per tile, 255 if none
    Stamp m_bs[4];                                                                  // gray border segments, NE SE SW NW
    int m_bok = 0;                                                                  // 1 if border sheets loaded
    bool m_os = false;                                                              // shade ground by owner colour
    int m_owt = 40;                                                                 // owner shade weight, 0-100
    std::vector<uint8_t> m_tm;                                                      // reusable tile shade mask, T_W * T_H
    std::vector<uint8_t> m_ct;                                                      // 1 if the tile has a city
    Stamp m_cs;                                                                     // city sprite, origin at tile centre
    int m_cok = 0;                                                                  // 1 if the city sprite loaded
    std::vector<uint8_t> m_bxy;                                                     // hill border x,y pairs
    std::vector<uint32_t> m_bo[N_SH];                                               // first pair index per hill cell
    std::vector<uint16_t> m_bc[N_SH];                                               // pair count per hill cell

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
    bool sload ();
    bool marks (const std::string &ov, int mtn);
    bool marks (const GameArraySimple &map, int mtn);
    bool take (const GameArraySimple &map, std::vector<uint8_t> &terr, std::vector<uint8_t> &clim);
    bool arts (const std::string &dat, const std::string &art, const std::string &mate, const std::string &tex,
        const std::string &bld, int bm);
    bool fload (const std::string &ov);
    bool fpack ();
    bool rload ();
    bool fmload ();
    bool bdload ();
    bool ctload ();
    int fmput (uint8_t *fr, int fw, int fh, int x, int y) const;
    int ctput (uint8_t *fr, int fw, int fh, int x, int y) const;
    int bdput (uint8_t *fr, int fw, int fh, int x, int y) const;
    int oput (uint8_t *fr, int fw, int fh, int x, int y) const;
    void tmsk ();
    void cfgw ();
    int bdon (int r, int c) const;
    void bdmsk (int r, int c, uint8_t *msk) const;
    int bdhit (const uint8_t *msk, int dx, int dy) const;
    int rblit (uint8_t *fr, int fw, int fh, const Stamp &st, int cx, int cy) const;
    int rput (uint8_t *fr, int fw, int fh, int r, int c, int cx, int cy) const;
    int fo (int r, int c) const;
    int fslot (int r, int c) const;
    int fcut (int r, int c) const;
    int fadd (int r, int c) const;
    bool fline (int r, int c, int side) const;
    void fprep ();
    void hmask ();
    int hkeep (int px, int py, int forest, int add, int bump, int cut, int dent) const;
    int rkeep (int r, int c, int wx, int wy) const;
    int fput (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, int cx, int cy, std::vector<uint8_t> &mk) const;
    int fblit (uint8_t *fr, int fw, int fh, int slot, int tag, int r, int c, int cx, int cy) const;
    float th (int r, int c, int x, int y) const;
    int tput (uint8_t *fr, int fw, int fh, int x, int y, int r, int c, std::vector<uint8_t> &mk) const;
    int cput (uint8_t *fr, int fw, int fh, int x, int y) const;
    bool gbld ();
};

#endif // MAP_ART_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
