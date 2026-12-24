//================================================================================================================================
//=> - Include guards -
//================================================================================================================================

#ifndef ART_NOISE_H
#define ART_NOISE_H

#include <algorithm>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

//================================================================================================================================
//=> - ArtTex -
//================================================================================================================================

// ArtTex: one raw RGB texture from the art-noise bake (tex_*.rgb: "ARTT", u16 w, u16 h, then w * h rgb bytes).
// Textures wrap; the span draw indexes them by board tile so neighbouring tiles stay continuous.
// fit() re-tiles a texture to the land size so one texel index serves land, face and snow.

class ArtTex {
public:
    static const int N_HDR = 8;                                                     // magic plus two u16

    bool load (const std::string &path);
    void set (int w, int h, const uint8_t *rgb);
    bool fit (int w, int h);
    void lift ();
    bool ok () const { return m_w > 0; } 
    int w () const { return m_w; }
    int h () const { return m_h; }
    const uint8_t *px () const { return m_px.data(); }

private:
    int m_w = 0;                                                                    // width in px
    int m_h = 0;                                                                    // height in px
    std::vector<uint8_t> m_px;                                                      // rgb, row major
};

//================================================================================================================================
//=> - ArtSheet -
//================================================================================================================================

// ArtSheet: one baked container of rows x cols cells; each cell is a blob in one shared byte store.
// Span blob ("ARTS"): u16 oh, u16 cw, u32 n, (oh + 1) u16 row starts, then n entries of (dx, dz, shade, blend) bytes.
// Foot blob ("ARTQ"): u16 cw, u16 ch, u32 n, (cw + 1) u16 column starts, cw u8 first rows, then n u32 entries:
// bits 0-11 height * 32, 12-17 and 18-23 grad x and y as atan codes + 32, 24-31 mountain face shade (5) and weight (3)
// or hill flags (8, spare); an all-ones entry is a hole.
// Checker blob ("ARTC"): as a foot blob plus cw u8 run lengths after the first rows; per column the entries of the
// even cells ((x + y) even) come first, then the odd cells that lack one of their four neighbours; the rest are derived.
// Container: magic, u16 version, rows, cols, cw, oh (ch for feet), hd, pad, then rows * cols + 1 u32 starts, blobs.

class ArtSheet {
public:
    static const int N_HDR = 18;                                                    // magic plus seven u16
    static const int VERSION = 1;                                                   // container version

    bool load (const std::string &path, const char *mg = "ARTS");
    const uint8_t *cell (int row, int col) const;
    int npx (int row, int col) const;
    int rows () const { return m_rows; }
    int cols () const { return m_cols; }
    int cw () const { return m_cw; }
    int oh () const { return m_oh; }
    int hd () const { return m_hd; }
    size_t bytes () const { return m_data.size(); }

private:
    int m_rows = 0;                                                                 // cell rows
    int m_cols = 0;                                                                 // cell cols
    int m_cw = 0;                                                                   // cell width
    int m_oh = 0;                                                                   // cell height
    int m_hd = 0;                                                                   // head above the foot
    std::vector<uint32_t> m_off;                                                    // rows * cols + 1 blob starts
    std::vector<uint8_t> m_data;                                                    // all blobs
};

//================================================================================================================================
//=> - ArtPair -
//================================================================================================================================

// ArtPair: one runtime-added mountain over a land hill, kept as a span blob so later frames draw it at span speed.

struct ArtPair {
    std::vector<uint8_t> m_blob;                                                    // span blob, as in ArtSheet
    int m_hd = 0;                                                                   // head above the foot
};

//================================================================================================================================
//=> - ArtSet -
//================================================================================================================================

// ArtSet: a whole art-noise bake (art.cfg, textures, each sheet as a mountain and a hill layer) plus the blend tables.
// Blend byte b: 0 is no mountain, else d = b - 1 px; m_lf and m_ls map it to face and snow weights on a 0..256 scale.
// put() draws one baked span cell with its top-left at (x, y) of an RGBA frame, clipped; (r, c) is the board tile.
// add() is the runtime height add: a mountain foot cell over any hill foot cell, summed per foot pixel, shaded from
// the summed gradient blended toward the baked face shade, then z-lifted per column (front wins, gaps lerped);
// (x, y) is the top-left of the foot area in the frame. fuse() does the same once per slot pair into m_pc, a span
// cache, and then draws the cached span; drop() empties it. ck() switches the feet to the checker sheets, each cell
// unpacked to a full grid that the lift reads. lands() adds a land texture variant re-tiled to the baked land size,
// and land(k) picks the one later draws use (0 is the baked land); the fused cache holds no texels, so it is shared.
// gnd() replaces the land texture with an RGBA ground image aligned with the frame (same width, at least as tall): a
// pixel lifted dz rows takes its colour from the ground dz rows below it, clamped to the last row; nullptr turns it off.
// Not thread safe while the cache fills, a checker cell unpacks, or the land or ground pick changes.

class ArtSet {
public:
    static const int N_LAY = 2;                                                     // 0 mountain (over hill), 1 hill
    static const int N_LUT = 256;                                                   // blend table size
    static const int A_HOFF = 320;                                                  // column rows kept above a foot
    static const int A_ROWS = 640;                                                  // column buffer rows
    static const uint32_t A_HOLE = 0xffffffffu;                                     // foot entry of a hole
    static const int A_NG = 64;                                                     // grad codes
    bool load (const std::string &dir);
    void blend (int b0, int b1, int s0, int s1);
    int find (const std::string &name) const;
    int count () const { return (int)m_names.size(); }
    bool feet () const { return !m_ft.empty(); }
    bool cks () const { return !m_fc.empty(); }
    bool ck () const { return m_ck; }
    void ck (bool on);
    const std::string &name (int i) const { return m_names[i]; }
    const ArtSheet &sheet (int i, int lay) const { return m_sh[i * N_LAY + lay]; }
    const ArtSheet &foot (int i, int lay) const { return m_ft[i * N_LAY + lay]; }
    const std::string &err () const { return m_err; }
    int put (const ArtSheet &s, int row, int col, uint8_t *fr, int fw, int fh, int x, int y, int r, int c) const;
    int add (int ms, int mrow, int mcol, int hs, int hrow, int hcol, uint8_t *fr, int fw, int fh, int x, int y,
        int r, int c) const;
    const ArtPair *pair (int ms, int mrow, int mcol, int hs, int hrow, int hcol) const;
    int fuse (int ms, int mrow, int mcol, int hs, int hrow, int hcol, uint8_t *fr, int fw, int fh, int x, int y,
        int r, int c) const;
    void drop () const { m_pc.clear(); }
    size_t pairs () const { return m_pc.size(); }
    size_t pair_bytes () const;
    int lands (int w, int h, const uint8_t *rgb);
    void land (int k) const { m_lk = k > 0 && k <= (int)m_lv.size() ? k : 0; }
    void gnd (const uint8_t *px, int w, int h) const;

private:
    std::vector<std::string> m_names;                                               // sheet names, bake order
    std::vector<ArtSheet> m_sh;                                                     // N_LAY span sheets per name
    std::vector<ArtSheet> m_ft;                                                     // N_LAY foot sheets per name
    std::vector<ArtSheet> m_fc;                                                     // N_LAY checker sheets per name
    bool m_ck = false;                                                              // feet from m_fc
    mutable std::vector<uint32_t> m_ug[N_LAY];                                      // checker cells unpacked, per layer
    ArtTex m_land;                                                                  // land, sets the wrap size
    std::vector<ArtTex> m_lv;                                                       // land variants, land size
    mutable int m_lk = 0;                                                           // land in use, 0 m_land, k m_lv[k - 1]
    mutable const uint8_t *m_gp = nullptr;                                          // ground in use, rgba, else land
    mutable int m_gw = 0;                                                           // ground width, the frame width
    mutable int m_gh = 0;                                                           // ground height
    ArtTex m_face;                                                                  // face, empty means m_fcol
    ArtTex m_snow;                                                                  // snow
    uint8_t m_fcol[3] = {0, 0, 0};                                                  // flat face colour
    uint16_t m_lf[N_LUT] = {};                                                      // face weight per blend byte
    uint16_t m_ls[N_LUT] = {};                                                      // snow weight per blend byte
    float m_lt[3] = {0.0f, 0.0f, 1.0f};                                             // unit light direction
    float m_amb = 0.0f;                                                             // ambient floor of the shade
    float m_gt[A_NG] = {};                                                          // gradient per grad code
    int m_mode = 0;                                                                 // 0 add, 1 max (blend depth)
    std::string m_err;                                                              // last load error
    mutable std::unordered_map<uint64_t, ArtPair> m_pc;                             // fused pairs by slot key

    bool fail (const std::string &e);
    const uint8_t *lt () const { return m_lk ? m_lv[m_lk - 1].px() : m_land.px(); }
    const uint8_t *gpx (int x, int y) const { return m_gp + ((size_t)std::min(y, m_gh - 1) * m_gw + x) * 4; }
    void ink (uint8_t *o, const uint8_t *g, size_t i, unsigned bl, int s) const;
    const uint8_t *fcell (int si, int lay, int row, int col, const uint32_t *&g) const;
    const uint32_t *unck (const uint8_t *b, int lay) const;
    template <class F>
    bool lift (const uint8_t *mb, const uint8_t *hb, const uint32_t *mg, const uint32_t *hg, int xa, int xb, F &out) const;
    template <bool CLIP>
    int run (const uint8_t *b, int hd, uint8_t *fr, int fw, int fh, int x0, int y0, int r, int c) const;
};

#endif // ART_NOISE_H

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
