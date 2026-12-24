//================================================================================================================================
//=> - Includes and globals -
//================================================================================================================================

#include "dia_edge.h"

#include <algorithm>
#include <cstring>
#include <memory>
#include <vector>

#ifndef EDGE_RIM_THICK
#define EDGE_RIM_THICK 3
#endif
#ifndef EDGE_WT_DELTA
#define EDGE_WT_DELTA 15
#endif
#ifndef EDGE_AA_FACT
#define EDGE_AA_FACT 5
#endif

//================================================================================================================================
//=> - Class: DiaEdge -
//================================================================================================================================

DiaEdge::DiaEdge () {}
DiaEdge::~DiaEdge () {}

bool DiaEdge::ld (const std::string &bin_path) { return m_rim.ld (bin_path); }
bool DiaEdge::ld_splat (const std::string &root) { return m_rim.ld_splat (root); }
void DiaEdge::set_tips (uint8_t allow) { m_rim.set_tips (allow); }
void DiaEdge::prep () { m_rim.prep (); }

void DiaEdge::apply (uint8_t *dst, int dw, int dh, const BlendMap &map, const SubGrid &sg,
                     const DiaGrid &grid, const uint8_t *skip, const int *span, const int *pid) const {
    std::vector<int> own;
    if (!pid) m_rim.paint_ids (own, dw, dh, map, sg, grid, skip);
    const int *ids = pid ? pid : own.data ();

    static const int dx8[8] = { 0, 1, 1, 1, 0, -1, -1, -1 };
    static const int dy8[8] = { -1, -1, 0, 1, 1, 1, 0, -1 };
    const int thick = EDGE_RIM_THICK > 0 ? EDGE_RIM_THICK : 1;

    std::vector<int> sa ((size_t)dh, 0), sb ((size_t)dh, dw), ea ((size_t)dh, dw), eb ((size_t)dh, 0);
    std::vector<int> ha ((size_t)dh, dw), hb ((size_t)dh, 0);
    for (int y = 0; y < dh && span; y++) {
        sa[y] = std::max (0, span[y * 2]);
        sb[y] = std::min (dw, span[y * 2 + 1]);
    }
    for (int y = 0; y < dh; y++) {
        if (sa[y] >= sb[y]) continue;
        for (int dy = -thick - 1; dy <= thick + 1; dy++) {
            int ny = y + dy;
            if (ny < 0 || ny >= dh) continue;
            ea[ny] = std::min (ea[ny], std::max (0, sa[y] - thick - 2));
            eb[ny] = std::max (eb[ny], std::min (dw, sb[y] + thick + 2));
            if (dy < -thick || dy > thick) continue;
            ha[ny] = std::min (ha[ny], sa[y]);
            hb[ny] = std::max (hb[ny], sb[y]);
        }
    }

    std::unique_ptr<uint8_t[]> src (new uint8_t[(size_t)dw * dh * 3]);
    for (int y = 0; y < dh; y++)
        if (ea[y] < eb[y])
            std::memcpy (&src[((size_t)y * dw + ea[y]) * 3], &dst[((size_t)y * dw + ea[y]) * 3], (size_t)(eb[y] - ea[y]) * 3);

    auto id_at = [&](int x, int y) -> int {
        if (x < 0 || y < 0 || x >= dw || y >= dh) return -1;
        return ids[(size_t)y * dw + x];
    };

    std::vector<uint8_t> bd ((size_t)dw * dh, 0), hz ((size_t)dw * dh, 0);
    auto pair = [&](size_t a, size_t b) {
        const int ia = ids[a], ib = ids[b];
        if (ia == ib) return;
        if (ia >= 0) bd[a] = 1;
        if (ib >= 0) bd[b] = 1;
    };
    for (int y = 0; y < dh; y++) {
        const size_t r = (size_t)y * dw;
        const int xa = ea[y], xb = eb[y];
        for (int x = xa; x + 1 < xb; x++) pair (r + x, r + x + 1);
        if (y + 1 >= dh) continue;
        for (int x = xa; x < xb; x++) {
            pair (r + x, r + dw + x);
            if (x > 0) pair (r + x, r + dw + x - 1);
            if (x + 1 < dw) pair (r + x, r + dw + x + 1);
        }
    }
    for (int y = 0; y < dh; y++) {
        const uint8_t *b = &bd[(size_t)y * dw];
        uint8_t *h = &hz[(size_t)y * dw];
        int n = 0;
        for (int x = std::max (0, ha[y] - thick - 1); x < std::min (dw, ha[y] + thick); x++) n += b[x];
        for (int x = ha[y]; x < hb[y]; x++) {
            if (x + thick < dw) n += b[x + thick];
            if (x - thick - 1 >= 0) n -= b[x - thick - 1];
            h[x] = n > 0;
        }
    }

    for (int y = 0; y < dh; y++) {
        const int y0 = std::max (0, y - thick), y1 = std::min (dh - 1, y + thick);
        for (int x = sa[y]; x < sb[y]; x++) {
            bool cd = false;
            for (int yy = y0; yy <= y1 && !cd; yy++) cd = hz[(size_t)yy * dw + x] != 0;
            if (!cd) continue;
            int id = id_at (x, y);
            if (id < 0) continue;
            int ox = -1, oy = -1, oid = -1, best = thick + 1;
            for (int r = 1; r <= thick && oid < 0; r++) {
                for (int dy = -r; dy <= r && oid < 0; dy++) {
                    const int st = (dy == -r || dy == r) ? 1 : 2 * r;
                    for (int dx = -r; dx <= r; dx += st) {
                        int nx = x + dx, ny = y + dy;
                        int nid = id_at (nx, ny);
                        if (nid < 0 || nid == id) continue;
                        best = r; ox = nx; oy = ny; oid = nid;
                        break;
                    }
                }
            }
            if (oid < 0) continue;
            int C = 0;
            for (int k = 0; k < 8; k++) {
                int nid = id_at (x + dx8[k], y + dy8[k]);
                if (nid >= 0 && nid != id) C++;
            }
            int d = EDGE_AA_FACT * (C - 3);
            if (d < 0) d = 0;
            int wt = 100 - (thick - best + 1) * EDGE_WT_DELTA - d;
            if (wt < 0) wt = 0;
            if (wt > 100) wt = 100;
            int wo = 100 - wt;
            const uint8_t *t = &src[((size_t)y * dw + x) * 3], *o = &src[((size_t)oy * dw + ox) * 3];
            size_t i = ((size_t)y * dw + x) * 3;
            dst[i] = (uint8_t)((t[0] * wt + o[0] * wo) / 100);
            dst[i + 1] = (uint8_t)((t[1] * wt + o[1] * wo) / 100);
            dst[i + 2] = (uint8_t)((t[2] * wt + o[2] * wo) / 100);
        }
    }
}

//================================================================================================================================
//=> - End of file -
//================================================================================================================================
