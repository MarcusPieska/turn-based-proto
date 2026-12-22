#================================================================================================================================#
#=> - Parallel large-tile sheet bake (true gsize diamonds, e.g. 200x100) -
#================================================================================================================================#
# Separate from the unit-carve s2 path in sheet_bake.py. Matches rect_noise_view by max-combining
# smaller gsize (s1) detail into the large tile with cfg add_back.
#================================================================================================================================#

import math
import os
import sys
import tempfile

sys.dont_write_bytecode = True

import numpy as np

import mate_board as mb
import mate_grad as mg
import grad_lib as gl
import rect_noise as rn
import rect_noise_cfg as rcfg
from header import (
    OUT_ROOT, MAGENTA, MATE_N, MATE_BITS, MATE_N_BIT, MATE_E_BIT, MATE_S_BIT, MATE_W_BIT,
    GRAD_SCALE_DIRS, UNIT_W, UNIT_H, TILE_DX, TILE_DY)
from common import make_mask, ensure_dir
from sprite_sheet.layout import SheetLayout, QUAD_OFF
from sprite_sheet.sheet_bake import (
    SpriteSheetBaker, _pix_pad, _sample_bilerp, _dilate_mask,
    BORROW_OUT, BORROW_KEEP, SHEET_GAP_X)
import sprite_sheet.sprite_c as sc
from PIL import Image

# Quad → internal dirs (always) and external dirs (if mate bit on).
_QUAD_INTERNAL = ((1, 2), (3, 2), (1, 0), (3, 0))
_QUAD_EXTERNAL = ((0, 3), (0, 1), (2, 3), (2, 1))

#================================================================================================================================#
#=> - Baker -
#================================================================================================================================#

class LargeSheetBaker (SpriteSheetBaker):
    def __init__ (self, cfg_name=rcfg.DEFAULT_NAME, plugin=None, gsize=2, out_dir=None):
        SpriteSheetBaker.__init__(self, cfg_name, plugin, gsize, out_dir)
        self.m_super = 1
        self.m_mate_n = max(1, rcfg._i(self.m_cfg, "mate_n", MATE_N))
        p = rn.gsize_params(self.m_gsize)
        self.m_fw = int(p["w"])
        self.m_fh = int(p["h"])
        self.m_dx = int(p["dx"])
        self.m_dy = int(p["dy"])
        self.m_pp = _pix_pad(BORROW_OUT)
        self.m_lw, self.m_lh = self.m_fw, self.m_fh
        self.m_ldx, self.m_ldy = self.m_dx, self.m_dy
        self.m_lpp = self.m_pp
        self.m_add_back = rcfg._f(self.m_cfg, "add_back", 0.0)
        self.m_detail = self._detail_gsizes()
        self.m_tile_cache = {}
        self.m_s1_cache = {}
        self.m_carve_cache = {}
        self.m_own = None
        self.m_sheet_ready = False
        self.m_base_mask = make_mask(self.m_fw, self.m_fh)
        self.m_unit_mask = make_mask(UNIT_W, UNIT_H)
        pad = max(2, int(math.ceil(self.m_lift)) + 2)
        an = self._atlas_n()
        self.m_layout = SheetLayout(
            cell_w=self.m_fw + 2 * self.m_pp, tile_h=self.m_fh + 2 * self.m_pp, pad_top=pad,
            n_rows=an * an, n_cols=16, gap_x=SHEET_GAP_X,
            diam_w=self.m_fw, diam_h=self.m_fh, pix_pad=self.m_pp, super_n=1, mate_n=self.m_mate_n)
        if out_dir is None:
            self.m_out = os.path.join(OUT_ROOT, "sprite_sheets_hill", "%s-s%d-large" % (self.m_cfg_name, self.m_gsize))
        self.m_grads_by = {}
        self.m_quads_by = {}

    def _unit_n (self):
        return int(self.m_mate_n)

    def _atlas_n (self):
        # Large-cell count along one period edge (unit mate_n / gsize).
        g = max(1, int(self.m_gsize))
        return max(1, self._unit_n() // g) if g > 1 else self._unit_n()

    def _period_g (self, g):
        # Unit noise period = mate_n; large UV period = mate_n / g so one atlas spans the wrap.
        g = max(1, int(g))
        mn = self._unit_n()
        return max(1, mn // g) if g > 1 else mn

    def board_for_mate (self, r, c, mate_mask):
        n = self._atlas_n()
        board = mb.empty_board(n)
        mate_mask = int(mate_mask) & 15
        for d, bit in enumerate(MATE_BITS):
            if mate_mask & bit:
                mb.set_edge(board, int(r) % n, int(c) % n, d, True, n)
        return board

    def _detail_gsizes (self):
        out = []
        if rcfg._i(self.m_cfg, "grad_s1", 0) != 0:
            out.append(1)
        g = self.m_gsize
        if rcfg._i(self.m_cfg, "grad_s%d" % g, 1) != 0:
            out.append(g)
        if not out:
            out = [g]
        if g not in out:
            out.append(g)
        return sorted(set(out))

    def _load_grads (self):
        dirs = dict(GRAD_SCALE_DIRS)
        self.m_grads_by = {}
        self.m_quads_by = {}
        for g in self.m_detail:
            d = self.m_cfg.get("grad_dir_s%d" % g, dirs.get(g))
            grads = gl.load_all(d)
            self.m_grads_by[g] = grads
            self.m_quads_by[g] = gl._cache_quads(grads)
        self.m_grads = self.m_grads_by[self.m_gsize]
        self.m_quads = self.m_quads_by[self.m_gsize]

    def board_for_unit_cluster (self, ur0, uc0, mate_mask, rad=1):
        # Contiguous unit cluster centered on (ur0,uc0); internals on; rim from mate_mask.
        n = self._unit_n()
        board = mb.empty_board(n)
        mate_mask = int(mate_mask) & 15
        cells = []
        for dr in range(-rad, rad + 1):
            for dc in range(-rad, rad + 1):
                cells.append(((int(ur0) + dr) % n, (int(uc0) + dc) % n, dr, dc))
        cell_set = set((r, c) for r, c, _dr, _dc in cells)
        for r, c, dr, dc in cells:
            if (r, (c + 1) % n) in cell_set and dc < rad:
                mb.set_edge(board, r, c, 1, True, n)
            if ((r + 1) % n, c) in cell_set and dr < rad:
                mb.set_edge(board, r, c, 2, True, n)
            if mate_mask & MATE_N_BIT and dr == -rad:
                mb.set_edge(board, r, c, 0, True, n)
            if mate_mask & MATE_E_BIT and dc == rad:
                mb.set_edge(board, r, c, 1, True, n)
            if mate_mask & MATE_S_BIT and dr == rad:
                mb.set_edge(board, r, c, 2, True, n)
            if mate_mask & MATE_W_BIT and dc == -rad:
                mb.set_edge(board, r, c, 3, True, n)
        return board

    def _unit_block_centroid (self, lr, lc, g=None):
        # World center of the gxg unit block with NW at (g*lr, g*lc).
        g = int(self.m_gsize if g is None else g)
        sr, sc = int(lr) * g, int(lc) * g
        sx = sy = 0.0
        n = g * g
        for dr in range(g):
            for dc in range(g):
                rr, cc = sr + dr, sc + dc
                sx += (cc - rr) * TILE_DX
                sy += (cc + rr) * TILE_DY
        return sx / float(n), sy / float(n)

    def _noise01_at (self, rf, cf, w, h, dx, dy, period=None):
        # Float-cell noise (C is int-only). Vectorized board_uv + bilerp.
        xs = np.arange(w, dtype=np.float64)[None, :]
        ys = np.arange(h, dtype=np.float64)[:, None]
        tcx, tcy = w * 0.5, h * 0.5
        ix = (cf - rf) * float(dx) + (xs + 0.5 - tcx)
        iy = (cf + rf) * float(dy) + (ys + 0.5 - tcy)
        bx = 0.5 * (ix / float(dx) + iy / float(dy))
        by = 0.5 * (iy / float(dy) - ix / float(dx))
        period = float(rn.PERIOD if period is None else period)
        acc = np.zeros((h, w), dtype=np.float64)
        wsum = 0.0
        for arr, wt in zip(self.m_arrs, self.m_wts):
            wt = float(wt)
            if wt <= 0.0:
                continue
            a = np.asarray(arr, dtype=np.float64)
            ah, aw = a.shape
            sx = np.mod(bx, period) / period * aw
            sy = np.mod(by, period) / period * ah
            sx = np.where(sx >= aw, sx - aw, sx)
            sy = np.where(sy >= ah, sy - ah, sy)
            x0 = np.floor(sx).astype(np.int32)
            y0 = np.floor(sy).astype(np.int32)
            fx = sx - x0
            fy = sy - y0
            x0 = np.clip(x0, 0, aw - 1)
            y0 = np.clip(y0, 0, ah - 1)
            x1 = np.minimum(x0 + 1, aw - 1)
            y1 = np.minimum(y0 + 1, ah - 1)
            v00 = a[y0, x0]
            v10 = a[y0, x1]
            v01 = a[y1, x0]
            v11 = a[y1, x1]
            tile = (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy
            acc += tile * wt
            wsum += wt
        if wsum <= 1e-12:
            return acc
        return acc / wsum if abs(wsum - 1.0) > 1e-9 else acc

    def _combine_g (self, g, r, c, board):
        p = rn.gsize_params(g)
        g = int(g)
        w, h = int(p["w"]), int(p["h"])
        dx, dy = int(p["dx"]), int(p["dy"])
        per = self._period_g(g)
        na = len(board)
        if g <= 1:
            return rn.combine_tile(
                self.m_arrs, board, self.m_grads_by[g], self.m_quads_by[g], r, c, self.m_lut,
                w, h, per, self.m_wts, dx, dy)
        # Large diamond noise at unit-block centroid so g=4 carve hits all 16 units (not NW-biased tracks).
        Cwx, Cwy = self._unit_block_centroid(r, c, g)
        rf = 0.5 * (Cwy / float(dy) - Cwx / float(dx))
        cf = 0.5 * (Cwy / float(dy) + Cwx / float(dx))
        n01 = self._noise01_at(rf, cf, w, h, dx, dy, per)
        supp = mg.assemble_cell(
            board, int(r) % na, int(c) % na,
            self.m_grads_by[g], self.m_quads_by[g])
        mask = supp > 0
        out = n01 * np.clip(supp, 0.0, 1.0)
        if self.m_lut is not None and np.any(mask):
            lut = np.asarray(self.m_lut, dtype=np.float64)
            nlut = int(lut.shape[0])
            t = np.clip(out, 0.0, 1.0)
            u = t * (nlut - 1)
            j = np.floor(u).astype(np.int32)
            f = u - j
            j1 = np.minimum(j + 1, nlut - 1)
            mapped = lut[j] * (1.0 - f) + lut[j1] * f
            out = np.where(mask, mapped, 0.0)
        return out

    def _stamp_unit (self, dst_h, dst_m, src_h, src_m, ox, oy):
        x0 = int(math.floor(ox))
        y0 = int(math.floor(oy))
        if sc.stamp_height(src_h, src_m, dst_h, dst_m, x0, y0):
            return
        sh, sw = src_h.shape
        dh, dw = dst_h.shape
        for y in range(sh):
            yy = y0 + y
            if yy < 0 or yy >= dh:
                continue
            for x in range(sw):
                if src_m[y, x] == 0:
                    continue
                xx = x0 + x
                if xx < 0 or xx >= dw:
                    continue
                dst_h[yy, xx] = float(src_h[y, x])
                dst_m[yy, xx] = 255

    def _s1_detail_layer (self, lr, lc, mate_mask):
        lw, lh = self.m_lw, self.m_lh
        if 1 not in self.m_detail:
            return (np.zeros((lh, lw), dtype=np.float64),
                    np.zeros((lh, lw), dtype=np.uint8))
        mm = int(mate_mask) & 15
        g = max(2, int(self.m_gsize))
        key = (int(lr), int(lc), mm, g)
        hit = self.m_s1_cache.get(key)
        if hit is not None:
            return hit
        # Stamp unit s1 in the unit-block centroid frame (same as carve), gxg + 1-cell border.
        out_h = np.zeros((lh, lw), dtype=np.float64)
        out_m = np.zeros((lh, lw), dtype=np.uint8)
        ur0, uc0 = int(lr) * g, int(lc) * g
        rad = (g + 1) // 2
        board = self.board_for_unit_cluster(ur0 + (g - 1) // 2, uc0 + (g - 1) // 2, mm, rad)
        lcx, lcy = self._unit_block_centroid(lr, lc, g)
        sm = self.m_unit_mask
        for dr in range(-1, g + 1):
            for dc in range(-1, g + 1):
                r, c = ur0 + dr, uc0 + dc
                src = self._combine_g(1, r, c, board)
                ucx = (c - r) * TILE_DX
                ucy = (c + r) * TILE_DY
                ox = (ucx - lcx) + lw * 0.5 - UNIT_W * 0.5
                oy = (ucy - lcy) + lh * 0.5 - UNIT_H * 0.5
                self._stamp_unit(out_h, out_m, src, sm, ox, oy)
        self.m_s1_cache[key] = (out_h, out_m)
        return out_h, out_m

    def _cell_mate_mask (self, board, r, c):
        m = 0
        na = len(board)
        cell = board[int(r) % na][int(c) % na]
        for d, bit in enumerate(MATE_BITS):
            if mb.has_mate(cell, d):
                m |= bit
        return m

    def _own_cache (self, orow, ocol):
        key = (int(orow), int(ocol))
        if self.m_own == key:
            return
        self.m_own = key
        self.m_tile_cache.clear()
        self.m_s1_cache.clear()
        self.m_carve_cache.clear()

    def _combined_tile (self, r, c, board, mate_mask, owner_r, owner_c):
        # Shared atlas board (mates on owner only + mutual). Per-cell board_for_mate was
        # painting the owner's extension onto every neighbor, so borrow keep-ring lit the
        # opposite edge (TL↔BR, TR↔BL).
        self._own_cache(owner_r, owner_c)
        mm = int(mate_mask) & 15
        key = (int(r), int(c), mm, int(owner_r), int(owner_c))
        hit = self.m_tile_cache.get(key)
        if hit is not None:
            return hit
        g = self.m_gsize
        h_hi = self._combine_g(g, r, c, board)
        m_hi = self.m_base_mask
        if 1 not in self.m_detail or g <= 1:
            self.m_tile_cache[key] = (h_hi, m_hi)
            return h_hi, m_hi
        cell_mm = self._cell_mate_mask(board, r, c)
        h_lo, m_lo = self._s1_detail_layer(r, c, cell_mm)
        # Unit stamps carry unit support; gate by this cell's large support on the shared board.
        na = len(board)
        supp = mg.assemble_cell(
            board, int(r) % na, int(c) % na,
            self.m_grads_by[g], self.m_quads_by[g])
        h_lo = h_lo * np.clip(supp, 0.0, 1.0)
        gmax = float(g)
        scales = [float(g) / gmax, 1.0 / gmax]
        out_h, out_m = rn.max_combine_heights(
            [h_hi, h_lo], [m_hi, m_lo], scales, self.m_add_back)
        on = m_hi > 0
        out_h = np.where(on, out_h, 0.0)
        out_m = m_hi
        self.m_tile_cache[key] = (out_h, out_m)
        return out_h, out_m

    def borrow_support (self, r, c, mate_mask=None, board=None, w=None, h=None, dx=None, dy=None,
                        pad=None):
        w = self.m_fw if w is None else int(w)
        h = self.m_fh if h is None else int(h)
        dx = self.m_dx if dx is None else int(dx)
        dy = self.m_dy if dy is None else int(dy)
        pad = self.m_pp if pad is None else int(pad)
        tw, th = w + 2 * pad, h + 2 * pad
        if board is None:
            board = self.board_for_mate(r % self._atlas_n(), c % self._atlas_n(), mate_mask)
        mate_mask = 0 if mate_mask is None else int(mate_mask) & 15
        if mate_mask == 0:
            mate_mask = self._cell_mate_mask(board, r, c)
        owner_r, owner_c = int(r), int(c)
        tiles = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                ht, _mt = self._combined_tile(
                    r + dr, c + dc, board, mate_mask, owner_r, owner_c)
                tiles.append(ht)
        packed = np.ascontiguousarray(np.stack(tiles, axis=0), dtype=np.float64)
        base = np.zeros((th, tw), dtype=np.uint8)
        base[pad:pad + h, pad:pad + w] = make_mask(w, h)
        out = sc.borrow_support(
            packed, h, w, base, pad, int(r), int(c), dx, dy, BORROW_OUT, BORROW_KEEP)
        if out is not None:
            return out
        cache = {(dr, dc): tiles[(dr + 1) * 3 + (dc + 1)]
                 for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
        rings = [base.copy()]
        mm = base
        for _ in range(BORROW_OUT):
            mm = _dilate_mask(mm)
            rings.append(mm)
        m_full = rings[BORROW_OUT]
        keep = rings[min(BORROW_KEEP, BORROW_OUT)]
        h2 = np.zeros((th, tw), dtype=np.float64)
        ys, xs = np.nonzero(m_full)
        tcx, tcy = w * 0.5, h * 0.5
        ri, ci = int(r), int(c)
        for i in range(ys.size):
            x, y = int(xs[i]), int(ys[i])
            lx, ly = x - pad, y - pad
            if 0 <= lx < w and 0 <= ly < h and base[y, x] != 0:
                h2[y, x] = float(cache[(0, 0)][ly, lx])
                continue
            bx, by = rn._board_uv(ri, ci, lx, ly, w, h, dx, dy)
            oc = int(math.floor(bx + 0.5))
            or_ = int(math.floor(by + 0.5))
            dr = max(-1, min(1, or_ - ri))
            dc = max(-1, min(1, oc - ci))
            oc, or_ = ci + dc, ri + dr
            xo = (bx - by - (oc - or_)) * dx + tcx - 0.5
            yo = (bx + by - (oc + or_)) * dy + tcy - 0.5
            h2[y, x] = _sample_bilerp(cache[(dr, dc)], xo, yo)
        return h2, m_full, keep

#================================================================================================================================#
#=> - Sheet pixels live in files so a 16-period atlas is not six full RAM images -
#================================================================================================================================#

    def _sheet_dir (self):
        d = os.path.join(OUT_ROOT, "sprite_sheets_hill", "_sheet_tmp")
        if self.m_sheet_ready:
            return d
        ensure_dir(d)
        for name in os.listdir(d):
            p = os.path.join(d, name)
            try:
                os.remove(p)
            except OSError:
                pass
        self.m_sheet_ready = True
        return d

    def _mag_sheet (self, sh, sw):
        sh, sw = int(sh), int(sw)
        fd, path = tempfile.mkstemp(prefix="sh_", suffix=".dat", dir=self._sheet_dir())
        os.close(fd)
        with open(path, "r+b") as f:
            f.truncate(sh * sw * 4)
        out = np.memmap(path, dtype=np.uint8, mode="r+", shape=(sh, sw, 4))
        out[:, :, 0] = MAGENTA[0]
        out[:, :, 1] = MAGENTA[1]
        out[:, :, 2] = MAGENTA[2]
        out[:, :, 3] = 255
        out.flush()
        return out

    def _save_rgba (self, arr, path):
        if arr is None:
            return
        h, w = int(arr.shape[0]), int(arr.shape[1])
        img = Image.frombuffer("RGBA", (w, h), arr, "raw", "RGBA", 0, 1)
        img.save(path)
        del img
        fn = getattr(arr, "filename", None)
        if fn is None:
            return
        arr.flush()
        mm = getattr(arr, "_mmap", None)
        if mm is not None:
            mm.close()
        try:
            os.remove(fn)
        except OSError:
            pass

    def bake_sheet (self):
        self.prepare()
        self.m_tile_cache = {}
        self.m_s1_cache = {}
        self.m_own = None
        lay = self.m_layout
        sw, sh = lay.sheet_wh()
        gray = self._mag_sheet(sh, sw)
        heights = self._mag_sheet(sh, sw)
        masks = self._mag_sheet(sh, sw)
        shadows = self._mag_sheet(sh, sw)
        shades = self._mag_sheet(sh, sw)
        texts = self._mag_sheet(sh, sw)
        an = self._atlas_n()
        total = an * an * 16
        left = total
        for r in range(an):
            for c in range(an):
                row_base = lay.row_for_cell(r, c, an)
                for mate in range(16):
                    col = lay.col_for_mate(mate)
                    board = self.board_for_mate(r % an, c % an, mate)
                    vals, m_full, keep = self.borrow_support(
                        r, c, mate_mask=mate, board=board)
                    rgba, fh, fm, sh_rgba, fc_rgba, tx_rgba = self._bake_fields(
                        vals, m_full, keep, r, c, lay)
                    ox, oy = lay.cell_origin(row_base, col)
                    self._blit_rgba(gray, rgba, ox, oy)
                    self._blit_height(heights, fh, fm, ox, oy)
                    self._blit_mask(masks, fm, ox, oy)
                    self._blit_rgba(shadows, sh_rgba, ox, oy)
                    self._blit_rgba(shades, fc_rgba, ox, oy)
                    self._blit_rgba(texts, tx_rgba, ox, oy)
                    left -= 1
                    sys.stdout.write("\rbake cells left %d / %d" % (left, total))
                    sys.stdout.flush()
        sys.stdout.write("\n")
        ensure_dir(self.m_out)
        gpath = os.path.join(self.m_out, "sheet_gray.png")
        hpath = os.path.join(self.m_out, "sheet_height.png")
        mpath = os.path.join(self.m_out, "sheet_mask.png")
        spath = os.path.join(self.m_out, "sheet_shadow.png")
        fpath = os.path.join(self.m_out, "sheet_shade.png")
        tpath = os.path.join(self.m_out, "sheet_tex.png")
        self._save_rgba(gray, gpath)
        self._save_rgba(heights, hpath)
        self._save_rgba(masks, mpath)
        self._save_rgba(shadows, spath)
        self._save_rgba(shades, fpath)
        self._save_rgba(texts, tpath)
        self._write_manifest(gpath, hpath, mpath, spath, fpath, tpath)
        return gpath, hpath, mpath, spath, fpath, tpath

    def _write_manifest (self, gpath, hpath, mpath, spath, fpath, tpath):
        SpriteSheetBaker._write_manifest(
            self, gpath, hpath, mpath, spath, fpath, tpath)
        path = os.path.join(self.m_out, "manifest.cfg")
        with open(path, "a", encoding="utf-8") as f:
            f.write("sheet_kind==large_single\n")
            f.write("tile_dx==%d\n" % self.m_dx)
            f.write("tile_dy==%d\n" % self.m_dy)
            f.write("add_back==%.10g\n" % self.m_add_back)
            f.write("detail_gsizes==%s\n" % ",".join(str(g) for g in self.m_detail))
            f.write("note==parallel_large_max_combine_s1_detail\n")

    def _dir_for_px (self, x, y, w, h):
        cx, cy = w * 0.5, h * 0.5
        nx = (x + 0.5 - cx) / max(w * 0.5, 1e-6)
        ny = (y + 0.5 - cy) / max(h * 0.5, 1e-6)
        s = abs(nx) + abs(ny)
        if s <= 1e-8:
            return None
        nx, ny = nx / s, ny / s
        if nx >= 0.0 and ny <= 0.0:
            return 0
        if nx >= 0.0 and ny >= 0.0:
            return 1
        if nx <= 0.0 and ny >= 0.0:
            return 2
        return 3

    def _carve_step (self):
        return max(2, int(self.m_super if self.m_super > 1 else self.m_gsize))

    def _super_centroid (self, sr, sc):
        step = self._carve_step()
        sx = sy = 0.0
        n = 0
        for dr in range(step):
            for dc in range(step):
                rr, cc = int(sr) + dr, int(sc) + dc
                sx += (cc - rr) * TILE_DX
                sy += (cc + rr) * TILE_DY
                n += 1
        return sx / float(n), sy / float(n)

    def _unit_mate_dirs (self, ui, step, mate_mask):
        step = int(step)
        dr, dc = int(ui) // step, int(ui) % step
        dirs = set()
        if dr > 0:
            dirs.add(0)
        if dc < step - 1:
            dirs.add(1)
        if dr < step - 1:
            dirs.add(2)
        if dc > 0:
            dirs.add(3)
        mm = int(mate_mask) & 15
        if dr == 0 and (mm & MATE_N_BIT):
            dirs.add(0)
        if dc == step - 1 and (mm & MATE_E_BIT):
            dirs.add(1)
        if dr == step - 1 and (mm & MATE_S_BIT):
            dirs.add(2)
        if dc == 0 and (mm & MATE_W_BIT):
            dirs.add(3)
        return dirs

    def _unit_ext_dirs (self, ui, step):
        step = int(step)
        dr, dc = int(ui) // step, int(ui) % step
        ext = []
        if dr == 0:
            ext.append(0)
        if dc == step - 1:
            ext.append(1)
        if dr == step - 1:
            ext.append(2)
        if dc == 0:
            ext.append(3)
        return ext

    def _quad_mate_dirs (self, qi, mate_mask):
        return self._unit_mate_dirs(qi, 2, mate_mask)

    def _carve_large_base (self, large_h, large_m, sr, sc, lpad=0):
        # Full unit diamonds: sample large (optionally padded) height into each unit footprint.
        step = self._carve_step()
        lw, lh = self.m_lw, self.m_lh
        uw, uh = UNIT_W, UNIT_H
        lcx, lcy = self._super_centroid(sr, sc)
        um = self.m_unit_mask
        lpad = int(lpad)
        n_u = step * step
        out_h = [np.zeros((uh, uw), dtype=np.float64) for _ in range(n_u)]
        out_m = [np.zeros((uh, uw), dtype=np.uint8) for _ in range(n_u)]
        th, tw = large_h.shape
        for dr in range(step):
            for dc in range(step):
                qi = dr * step + dc
                rr, cc = int(sr) + dr, int(sc) + dc
                ucx = (cc - rr) * TILE_DX
                ucy = (cc + rr) * TILE_DY
                ys, xs = np.nonzero(um)
                for i in range(ys.size):
                    y, x = int(ys[i]), int(xs[i])
                    wx = ucx + ((x + 0.5) - uw * 0.5)
                    wy = ucy + ((y + 0.5) - uh * 0.5)
                    lx = (wx - lcx) + lw * 0.5 - 0.5 + lpad
                    ly = (wy - lcy) + lh * 0.5 - 0.5 + lpad
                    xi = int(math.floor(lx))
                    yi = int(math.floor(ly))
                    if yi < 0 or xi < 0 or yi >= th or xi >= tw:
                        continue
                    if large_m[yi, xi] == 0:
                        continue
                    out_h[qi][y, x] = float(large_h[yi, xi])
                    out_m[qi][y, x] = 255
        return out_h, out_m

    def _borrow_large_sides (self, lr, lc, board, mate_mask, owner_r, owner_c):
        # +4 large borrow on mated sides only, then keep (+1) — fills super joins before carve.
        lw, lh = self.m_lw, self.m_lh
        pad = self.m_lpp
        ldx, ldy = self.m_ldx, self.m_ldy
        mm = int(mate_mask) & 15
        tiles = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                ht, _mt = self._combined_tile(
                    lr + dr, lc + dc, board, mm, owner_r, owner_c)
                tiles.append(ht)
        packed = np.ascontiguousarray(np.stack(tiles, axis=0), dtype=np.float64)
        tw, th = lw + 2 * pad, lh + 2 * pad
        base = np.zeros((th, tw), dtype=np.uint8)
        base[pad:pad + lh, pad:pad + lw] = self.m_base_mask
        out = sc.borrow_support(
            packed, lh, lw, base, pad, int(lr), int(lc), ldx, ldy,
            BORROW_OUT, BORROW_KEEP)
        if out is not None:
            vals, m_full, keep = out
        else:
            cache = {(dr, dc): tiles[(dr + 1) * 3 + (dc + 1)]
                     for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
            rings = [base.copy()]
            cur = base
            for _ in range(BORROW_OUT):
                cur = _dilate_mask(cur)
                rings.append(cur)
            m_full = rings[BORROW_OUT]
            keep = rings[min(BORROW_KEEP, BORROW_OUT)]
            vals = np.zeros((th, tw), dtype=np.float64)
            ys, xs = np.nonzero(m_full)
            tcx, tcy = lw * 0.5, lh * 0.5
            ri, ci = int(lr), int(lc)
            for i in range(ys.size):
                x, y = int(xs[i]), int(ys[i])
                lx, ly = x - pad, y - pad
                if 0 <= lx < lw and 0 <= ly < lh and base[y, x] != 0:
                    vals[y, x] = float(cache[(0, 0)][ly, lx])
                    continue
                bx, by = rn._board_uv(ri, ci, lx, ly, lw, lh, ldx, ldy)
                oc = int(math.floor(bx + 0.5))
                or_ = int(math.floor(by + 0.5))
                adr = max(-1, min(1, or_ - ri))
                adc = max(-1, min(1, oc - ci))
                oc, or_ = ci + adc, ri + adr
                xo = (bx - by - (oc - or_)) * ldx + tcx - 0.5
                yo = (bx + by - (oc + or_)) * ldy + tcy - 0.5
                vals[y, x] = _sample_bilerp(cache[(adr, adc)], xo, yo)
        side_dirs = set()
        for d, bit in enumerate(MATE_BITS):
            if mm & bit:
                side_dirs.add(d)
        self._clip_borrow_sides(vals, m_full, keep, base, lw, lh, pad, side_dirs)
        return vals, m_full, keep, pad

    def _carved_quads (self, lr, lc, board, mate_mask, owner_r, owner_c):
        self._own_cache(owner_r, owner_c)
        step = self._carve_step()
        key = (int(lr), int(lc), int(mate_mask) & 15, int(owner_r), int(owner_c), step)
        hit = self.m_carve_cache.get(key)
        if hit is not None:
            return hit
        # Large mated-side borrow first so carved units already carry join height.
        vals, m_full, _keep, lpad = self._borrow_large_sides(
            lr, lc, board, mate_mask, owner_r, owner_c)
        sr, sc = int(lr) * step, int(lc) * step
        out_h, out_m = self._carve_large_base(vals, m_full, sr, sc, lpad)
        self.m_carve_cache[key] = (out_h, out_m)
        return out_h, out_m

    def _clip_borrow_sides (self, vals, m_full, keep, base, w, h, pad, side_dirs):
        th, tw = m_full.shape
        ys, xs = np.nonzero(m_full)
        for i in range(ys.size):
            y, x = int(ys[i]), int(xs[i])
            if base[y, x] != 0:
                continue
            lx, ly = x - pad, y - pad
            d = self._dir_for_px(lx, ly, w, h)
            if d is None or d not in side_dirs:
                m_full[y, x] = 0
                keep[y, x] = 0
                vals[y, x] = 0.0

    def _borrow_unit_sides (self, ur, uc, qi, mate_mask, board, owner_lr, owner_lc):
        # Unit +4 borrow on mating sides (internal always + external mates). Large join
        # height already filled pre-carve; this adds unit-scale shade/paint margins.
        step = self._carve_step()
        uw, uh = UNIT_W, UNIT_H
        pad = _pix_pad(BORROW_OUT)
        tiles = []
        masks = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = int(ur) + dr, int(uc) + dc
                sr0, sc0 = rr - (rr % step), cc - (cc % step)
                lr, lc = sr0 // step, sc0 // step
                uj = (rr - sr0) * step + (cc - sc0)
                quads_h, quads_m = self._carved_quads(
                    lr, lc, board, mate_mask, owner_lr, owner_lc)
                tiles.append(quads_h[uj])
                masks.append(quads_m[uj])
        packed = np.ascontiguousarray(np.stack(tiles, axis=0), dtype=np.float64)
        tw, th = uw + 2 * pad, uh + 2 * pad
        base = np.zeros((th, tw), dtype=np.uint8)
        base[pad:pad + uh, pad:pad + uw] = masks[4]
        out = sc.borrow_support(
            packed, uh, uw, base, pad, int(ur), int(uc), TILE_DX, TILE_DY,
            BORROW_OUT, BORROW_KEEP)
        if out is not None:
            vals, m_full, keep = out
        else:
            cache = {(dr, dc): tiles[(dr + 1) * 3 + (dc + 1)]
                     for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
            rings = [base.copy()]
            mm = base
            for _ in range(BORROW_OUT):
                mm = _dilate_mask(mm)
                rings.append(mm)
            m_full = rings[BORROW_OUT]
            keep = rings[min(BORROW_KEEP, BORROW_OUT)]
            vals = np.zeros((th, tw), dtype=np.float64)
            ys, xs = np.nonzero(m_full)
            tcx, tcy = uw * 0.5, uh * 0.5
            ri, ci = int(ur), int(uc)
            for i in range(ys.size):
                x, y = int(xs[i]), int(ys[i])
                lx, ly = x - pad, y - pad
                if 0 <= lx < uw and 0 <= ly < uh and base[y, x] != 0:
                    vals[y, x] = float(cache[(0, 0)][ly, lx])
                    continue
                bx, by = rn._board_uv(ri, ci, lx, ly, uw, uh, TILE_DX, TILE_DY)
                oc = int(math.floor(bx + 0.5))
                or_ = int(math.floor(by + 0.5))
                adr = max(-1, min(1, or_ - ri))
                adc = max(-1, min(1, oc - ci))
                oc, or_ = ci + adc, ri + adr
                xo = (bx - by - (oc - or_)) * TILE_DX + tcx - 0.5
                yo = (bx + by - (oc + or_)) * TILE_DY + tcy - 0.5
                vals[y, x] = _sample_bilerp(cache[(adr, adc)], xo, yo)
        side_dirs = self._unit_mate_dirs(qi, step, mate_mask)
        self._clip_borrow_sides(vals, m_full, keep, base, uw, uh, pad, side_dirs)
        return vals, m_full, keep

    def _blit_raw_height (self, dst, vals, keep, ox, oy):
        # Flat (no Z-lift) height into sheet; (ox,oy) = top-left of padded tile buffer.
        th, tw = vals.shape
        dh, dw = dst.shape[0], dst.shape[1]
        y0, y1 = max(0, oy), min(dh, oy + th)
        x0, x1 = max(0, ox), min(dw, ox + tw)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        fh = vals[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        fm = keep[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        g = np.clip(np.rint(np.clip(fh, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
        d = dst[y0:y1, x0:x1]
        on = fm > 0
        d[on, 0] = g[on]
        d[on, 1] = g[on]
        d[on, 2] = g[on]
        d[on, 3] = 255

    def bake_carved_sheet (self, height_only=False):
        # Large float tiles → split to units → +4 mating-side borrow → shade on full → paint keep.
        self.prepare()
        self.m_tile_cache = {}
        self.m_s1_cache = {}
        self.m_carve_cache = {}
        self.m_own = None
        step = max(2, int(self.m_gsize))
        uw, uh = UNIT_W, UNIT_H
        upp = _pix_pad(BORROW_OUT)
        pad_top = max(2, int(math.ceil(self.m_lift)) + 2)
        un = self._unit_n()
        an = self._atlas_n()
        lay = SheetLayout(
            cell_w=uw + 2 * upp, tile_h=uh + 2 * upp, pad_top=pad_top,
            n_rows=un * un, n_cols=16, gap_x=SHEET_GAP_X,
            diam_w=uw, diam_h=uh, pix_pad=upp, super_n=step, mate_n=un)
        out_dir = os.path.join(
            OUT_ROOT, "sprite_sheets_hill", "%s-s%d" % (self.m_cfg_name, self.m_gsize))
        self.m_out = out_dir
        self.m_super = step
        self.m_layout = lay
        # Unit footprint for paint plugins; keep m_lw/m_lh/m_base_mask as large.
        self.m_fw, self.m_fh = uw, uh
        self.m_dx, self.m_dy = TILE_DX, TILE_DY
        self.m_pp = upp
        sw, sh = lay.sheet_wh()
        heights = self._mag_sheet(sh, sw)
        masks = self._mag_sheet(sh, sw)
        gray = None if height_only else self._mag_sheet(sh, sw)
        shadows = None if height_only else self._mag_sheet(sh, sw)
        shades = None if height_only else self._mag_sheet(sh, sw)
        texts = None if height_only else self._mag_sheet(sh, sw)
        n_u = step * step
        n_super = an * an
        total = n_super * n_u * 16
        left = total
        for sr in range(0, un, step):
            for sc in range(0, un, step):
                lr, lc = sr // step, sc // step
                for mate in range(16):
                    col = lay.col_for_mate(mate)
                    board = self.board_for_mate(lr % an, lc % an, mate)
                    for dr in range(step):
                        for dc in range(step):
                            qi = dr * step + dc
                            ur, uc = sr + dr, sc + dc
                            vals, m_full, keep = self._borrow_unit_sides(
                                ur, uc, qi, mate, board, lr, lc)
                            row = lay.row_for_super(sr, sc, qi, un)
                            ox, oy = lay.cell_origin(row, col)
                            if height_only:
                                self._blit_raw_height(heights, vals, keep, ox, oy + lay.m_pad)
                                self._blit_mask(masks, keep, ox, oy + lay.m_pad)
                            else:
                                rgba, fh, fm, sh_rgba, fc_rgba, tx_rgba = self._bake_fields(
                                    vals, m_full, keep, ur, uc, lay)
                                self._blit_rgba(gray, rgba, ox, oy)
                                self._blit_height(heights, fh, fm, ox, oy)
                                self._blit_mask(masks, fm, ox, oy)
                                self._blit_rgba(shadows, sh_rgba, ox, oy)
                                self._blit_rgba(shades, fc_rgba, ox, oy)
                                self._blit_rgba(texts, tx_rgba, ox, oy)
                            left -= 1
                            sys.stdout.write("\rbake cells left %d / %d" % (left, total))
                            sys.stdout.flush()
        sys.stdout.write("\n")
        ensure_dir(self.m_out)
        hpath = os.path.join(self.m_out, "sheet_height.png")
        mpath = os.path.join(self.m_out, "sheet_mask.png")
        self._save_rgba(heights, hpath)
        self._save_rgba(masks, mpath)
        if height_only:
            path = os.path.join(self.m_out, "manifest.cfg")
            with open(path, "w", encoding="utf-8") as f:
                for k, v in sorted(lay.to_dict().items()):
                    f.write("%s==%s\n" % (k, v))
                f.write("cfg==%s\n" % self.m_cfg_name)
                f.write("gsize==%d\n" % self.m_gsize)
                f.write("sheet_height==sheet_height.png\n")
                f.write("sheet_mask==sheet_mask.png\n")
                f.write("sheet_kind==large_carve_unit_height_only\n")
                f.write("height_format==png_rgba_gray_u8_raw_no_lift_magenta\n")
                f.write("borrow_out==%d\n" % BORROW_OUT)
                f.write("borrow_keep==%d\n" % BORROW_KEEP)
                f.write("note==height_only_short_circuit\n")
            return hpath, mpath
        gpath = os.path.join(self.m_out, "sheet_gray.png")
        spath = os.path.join(self.m_out, "sheet_shadow.png")
        fpath = os.path.join(self.m_out, "sheet_shade.png")
        tpath = os.path.join(self.m_out, "sheet_tex.png")
        self._save_rgba(gray, gpath)
        self._save_rgba(shadows, spath)
        self._save_rgba(shades, fpath)
        self._save_rgba(texts, tpath)
        SpriteSheetBaker._write_manifest(
            self, gpath, hpath, mpath, spath, fpath, tpath)
        path = os.path.join(self.m_out, "manifest.cfg")
        with open(path, "a", encoding="utf-8") as f:
            f.write("sheet_kind==large_carve_unit\n")
            f.write("add_back==%.10g\n" % self.m_add_back)
            f.write("detail_gsizes==%s\n" % ",".join(str(g) for g in self.m_detail))
            f.write("borrow_out==%d\n" % BORROW_OUT)
            f.write("borrow_keep==%d\n" % BORROW_KEEP)
            f.write("note==large_mate_borrow_then_carve_unit_mate_borrow\n")
        return gpath, hpath, mpath, spath, fpath, tpath

#================================================================================================================================#
#=> - CLI: python -m sprite_sheet.large_bake [cfg] [gsize] [--no-s1] [--carve] [--height-only] -
#================================================================================================================================#

def main (argv):
    cfg = "s2-tuned-v1"
    gsize = 2
    no_s1 = False
    carve = False
    height_only = False
    args = [a.strip() for a in argv[1:] if a.strip()]
    pos = []
    for a in args:
        if a == "--no-s1":
            no_s1 = True
        elif a == "--carve":
            carve = True
        elif a == "--height-only":
            height_only = True
            carve = True
        else:
            pos.append(a)
    if len(pos) > 0:
        cfg = pos[0]
    if len(pos) > 1:
        gsize = int(pos[1])
    if gsize < 2:
        gsize = 2
    baker = LargeSheetBaker(cfg_name=cfg, gsize=gsize)
    if no_s1:
        baker.m_detail = [baker.m_gsize]
    if carve:
        paths = baker.bake_carved_sheet(height_only=height_only)
    else:
        paths = baker.bake_sheet()
    for p in paths:
        print("wrote %s" % p)
    print("out %s" % baker.m_out)
    print("detail %s add_back %g" % (baker.m_detail, baker.m_add_back))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
