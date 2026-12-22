#================================================================================================================================#
#=> - Mixed s4 unit bake: external edges off / s4-mate / s2-in-s4 / s1-in-s4 -
#================================================================================================================================#
# New sheet only (*-s4-mixed). Carved/pure s4 and s1/s2 sheets untouched.
# Per unit, up to two external dirs each in {0=off, 1=s4, 2=s2, 3=s1}; col = e0 + 4*e1 (16 cols).
# Missing ext slots pad as off. s2/s1: C∅ max partner then borrow from adjacent height (not extend).
#================================================================================================================================#

import math
import os
import sys
sys.dont_write_bytecode = True

import numpy as np

from header import (OUT_ROOT, MATE_N, MATE_BITS, UNIT_W, UNIT_H, TILE_DX, TILE_DY, GRAD_SCALE_DIRS)
from common import ensure_dir, make_mask
import mate_board as mb
import grad_lib as gl
import rect_noise as rn
import rect_noise_cfg as rcfg
import sprite_sheet.sprite_c as sc
from sprite_sheet.layout import SheetLayout
from sprite_sheet.sheet_bake import (
    SpriteSheetBaker, _pix_pad, _dilate_mask, _sample_bilerp, BORROW_OUT, BORROW_KEEP, SHEET_GAP_X)
from sprite_sheet.large_bake import LargeSheetBaker

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

DIR_OFF = ((-1, 0), (0, 1), (1, 0), (0, -1))
EXT_OFF = 0
EXT_S4 = 1
EXT_S2 = 2
EXT_S1 = 3
N_EXT_MODES = 4
N_EXT_COLS = N_EXT_MODES * N_EXT_MODES

#================================================================================================================================#
#=> - Baker -
#================================================================================================================================#

class MixedS4Baker (LargeSheetBaker):
    def __init__ (self, cfg_name=rcfg.DEFAULT_NAME, gsize=4, out_dir=None):
        LargeSheetBaker.__init__(self, cfg_name=cfg_name, gsize=gsize, out_dir=out_dir)
        if out_dir is None:
            self.m_out = os.path.join(
                OUT_ROOT, "sprite_sheets_hill", "%s-s%d-mixed" % (self.m_cfg_name, self.m_gsize))
        self.m_s2_unit_cache = {}

    def _ensure_g (self, g):
        g = int(g)
        if g in self.m_grads_by:
            return
        dirs = dict(GRAD_SCALE_DIRS)
        d = self.m_cfg.get("grad_dir_s%d" % g, dirs.get(g))
        self.m_grads_by[g] = gl.load_all(d)
        self.m_quads_by[g] = gl._cache_quads(self.m_grads_by[g])

    def _mate_board_edge (self, ur, uc, d):
        ar = int(ur) + DIR_OFF[d][0]
        ac = int(uc) + DIR_OFF[d][1]
        opp = (int(d) + 2) % 4
        n = self._unit_n()
        board = mb.empty_board(n)
        br, bc = int(ur) % n, int(uc) % n
        arn, acn = ar % n, ac % n
        mb.set_edge(board, br, bc, d, True, n)
        mb.set_edge(board, arn, acn, opp, True, n)
        return board, ar, ac

    def _s1_tile_at (self, board, r, c):
        self._ensure_g(1)
        return rn.combine_tile(
            self.m_arrs, board, self.m_grads_by[1], self.m_quads_by[1],
            int(r), int(c), self.m_lut, UNIT_W, UNIT_H, self._period_g(1), self.m_wts,
            TILE_DX, TILE_DY)

    def _s2_unit_at (self, ur, uc, mate_mask):
        # Carve one unit from an s2 large combine (not s4 _combined_tile).
        self._ensure_g(2)
        sr, sc = (int(ur) // 2) * 2, (int(uc) // 2) * 2
        lr, lc = sr // 2, sc // 2
        mm = int(mate_mask) & 15
        key = (lr, lc, mm, int(ur), int(uc))
        hit = self.m_s2_unit_cache.get(key)
        if hit is not None:
            return hit
        # s2 large atlas along a 16-unit period is 8 large cells; local board uses atlas_n for g=4.
        n2 = max(1, self._unit_n() // 2)
        lboard = mb.empty_board(n2)
        for d, bit in enumerate(MATE_BITS):
            if mm & bit:
                mb.set_edge(lboard, lr % n2, lc % n2, d, True, n2)
        h = self._combine_g(2, lr, lc, lboard)
        p = rn.gsize_params(2)
        m = make_mask(int(p["w"]), int(p["h"]))
        old = (self.m_super, self.m_lw, self.m_lh, self.m_ldx, self.m_ldy)
        self.m_super = 2
        self.m_lw, self.m_lh = int(p["w"]), int(p["h"])
        self.m_ldx, self.m_ldy = int(p["dx"]), int(p["dy"])
        try:
            out_h, _om = self._carve_large_base(h, m, sr, sc, 0)
            ui = (int(ur) - sr) * 2 + (int(uc) - sc)
            tile = np.array(out_h[ui], dtype=np.float64, copy=True)
        finally:
            self.m_super, self.m_lw, self.m_lh, self.m_ldx, self.m_ldy = old
        self.m_s2_unit_cache[key] = tile
        return tile

    def _s2_partner_b (self, ur, uc, d):
        sr, sc = (int(ur) // 2) * 2, (int(uc) // 2) * 2
        mm = 0
        if ((d == 0 and ur == sr) or (d == 1 and uc == sc + 1) or (d == 2 and ur == sr + 1) or (d == 3 and uc == sc)):
            mm |= MATE_BITS[d]
        return self._s2_unit_at(ur, uc, mm)

    def _s2_nbr_tile (self, ur, uc, d):
        ar = int(ur) + DIR_OFF[d][0]
        ac = int(uc) + DIR_OFF[d][1]
        sr, sc = (ar // 2) * 2, (ac // 2) * 2
        opp = (int(d) + 2) % 4
        mm = 0
        if ((opp == 0 and ar == sr) or (opp == 1 and ac == sc + 1) or (opp == 2 and ar == sr + 1) or (opp == 3 and ac == sc)):
            mm |= MATE_BITS[opp]
        return self._s2_unit_at(ar, ac, mm)

    def _max_partner (self, vals, m_full, keep, b, pad, scale):
        uh, uw = UNIT_H, UNIT_W
        bp = np.zeros_like(vals)
        bm = np.zeros_like(m_full)
        bp[pad:pad + uh, pad:pad + uw] = b
        bm[pad:pad + uh, pad:pad + uw] = self.m_unit_mask
        out_h, out_m = rn.max_combine_heights([vals, bp], [m_full, bm], [1.0, float(scale)], self.m_add_back)
        keep2 = np.where((keep > 0) | (bm > 0), np.uint8(255), np.uint8(0))
        return out_h, out_m, keep2

    def _borrow_nbr_dirs (self, vals, m_full, keep, ur, uc, dirs, pad, nbr_tiles):
        if not dirs:
            return vals, m_full, keep
        uw, uh = UNIT_W, UNIT_H
        side = set(int(d) for d in dirs)
        center = np.array(vals[pad:pad + uh, pad:pad + uw], dtype=np.float64, copy=True)
        tiles = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    tiles.append(center)
                    continue
                hit = None
                for d in side:
                    if DIR_OFF[d][0] == dr and DIR_OFF[d][1] == dc:
                        hit = d
                        break
                if hit is not None:
                    tiles.append(nbr_tiles[hit])
                else:
                    tiles.append(np.zeros((uh, uw), dtype=np.float64))
        packed = np.ascontiguousarray(np.stack(tiles, axis=0), dtype=np.float64)
        base = np.zeros_like(m_full)
        base[pad:pad + uh, pad:pad + uw] = self.m_unit_mask
        out = sc.borrow_support(
            packed, uh, uw, base, pad, int(ur), int(uc), TILE_DX, TILE_DY,
            BORROW_OUT, BORROW_KEEP)
        if out is not None:
            bv, bm, bk = out
        else:
            cache = {(dr, dc): tiles[(dr + 1) * 3 + (dc + 1)] for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
            rings = [base.copy()]
            mm = base
            for _ in range(BORROW_OUT):
                mm = _dilate_mask(mm)
                rings.append(mm)
            bm = rings[BORROW_OUT]
            bk = rings[min(BORROW_KEEP, BORROW_OUT)]
            bv = np.zeros_like(vals)
            ys, xs = np.nonzero(bm)
            tcx, tcy = uw * 0.5, uh * 0.5
            ri, ci = int(ur), int(uc)
            for i in range(ys.size):
                x, y = int(xs[i]), int(ys[i])
                lx, ly = x - pad, y - pad
                if 0 <= lx < uw and 0 <= ly < uh and base[y, x] != 0:
                    bv[y, x] = float(cache[(0, 0)][ly, lx])
                    continue
                bx, by = rn._board_uv(ri, ci, lx, ly, uw, uh, TILE_DX, TILE_DY)
                oc = int(math.floor(bx + 0.5))
                or_ = int(math.floor(by + 0.5))
                adr = max(-1, min(1, or_ - ri))
                adc = max(-1, min(1, oc - ci))
                oc, or_ = ci + adc, ri + adr
                xo = (bx - by - (oc - or_)) * TILE_DX + tcx - 0.5
                yo = (bx + by - (oc + or_)) * TILE_DY + tcy - 0.5
                bv[y, x] = _sample_bilerp(cache[(adr, adc)], xo, yo)
        self._clip_borrow_sides(bv, bm, bk, base, uw, uh, pad, side)
        ys, xs = np.nonzero(bm)
        for i in range(ys.size):
            y, x = int(ys[i]), int(xs[i])
            if base[y, x] != 0:
                continue
            vals[y, x] = bv[y, x]
            m_full[y, x] = 255
            if bk[y, x] != 0:
                keep[y, x] = 255
        return vals, m_full, keep

    def bake_mixed_sheet (self, height_only=False):
        self.prepare()
        self._ensure_g(1)
        self._ensure_g(2)
        self.m_tile_cache = {}
        self.m_s1_cache = {}
        self.m_carve_cache = {}
        self.m_s2_unit_cache = {}
        self.m_own = None
        step = max(4, int(self.m_gsize))
        uw, uh = UNIT_W, UNIT_H
        upp = _pix_pad(BORROW_OUT)
        pad_top = max(2, int(math.ceil(self.m_lift)) + 2)
        un = self._unit_n()
        an = self._atlas_n()
        lay = SheetLayout(
            cell_w=uw + 2 * upp, tile_h=uh + 2 * upp, pad_top=pad_top,
            n_rows=un * un, n_cols=N_EXT_COLS, gap_x=SHEET_GAP_X,
            diam_w=uw, diam_h=uh, pix_pad=upp, super_n=step, mate_n=un)
        self.m_out = os.path.join(OUT_ROOT, "sprite_sheets_hill", "%s-s%d-mixed" % (self.m_cfg_name, self.m_gsize))
        self.m_super = step
        self.m_layout = lay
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
        n_super = an * an
        n_u = step * step
        total = n_super * n_u * N_EXT_COLS
        left = total
        s2_sc = 2.0 / float(step)
        s1_sc = 1.0 / float(step)
        for sr in range(0, un, step):
            for sc in range(0, un, step):
                lr, lc = sr // step, sc // step
                for dr in range(step):
                    for dc in range(step):
                        qi = dr * step + dc
                        ur, uc = sr + dr, sc + dc
                        ext = self._unit_ext_dirs(qi, step)
                        while len(ext) < 2:
                            ext.append(None)
                        for col in range(N_EXT_COLS):
                            e0, e1 = col % N_EXT_MODES, col // N_EXT_MODES
                            modes = (e0, e1)
                            s4_mask = 0
                            s2_dirs = []
                            s1_dirs = []
                            for i, d in enumerate(ext):
                                if d is None:
                                    continue
                                if modes[i] == EXT_S4:
                                    s4_mask |= MATE_BITS[d]
                                elif modes[i] == EXT_S2:
                                    s2_dirs.append(d)
                                elif modes[i] == EXT_S1:
                                    s1_dirs.append(d)
                            board = self.board_for_mate(lr % an, lc % an, s4_mask)
                            vals, m_full, keep = self._borrow_unit_sides(
                                ur, uc, qi, s4_mask, board, lr, lc)
                            for d in s2_dirs:
                                b = self._s2_partner_b(ur, uc, d)
                                vals, m_full, keep = self._max_partner(
                                    vals, m_full, keep, b, upp, s2_sc)
                            if s2_dirs:
                                nbr = {}
                                for d in s2_dirs:
                                    nbr[d] = self._s2_nbr_tile(ur, uc, d) * s2_sc
                                vals, m_full, keep = self._borrow_nbr_dirs(
                                    vals, m_full, keep, ur, uc, s2_dirs, upp, nbr)
                            for d in s1_dirs:
                                board_e, _ar, _ac = self._mate_board_edge(ur, uc, d)
                                b = self._s1_tile_at(board_e, ur, uc)
                                vals, m_full, keep = self._max_partner(
                                    vals, m_full, keep, b, upp, s1_sc)
                            if s1_dirs:
                                nbr = {}
                                for d in s1_dirs:
                                    board_e, ar, ac = self._mate_board_edge(ur, uc, d)
                                    nbr[d] = self._s1_tile_at(board_e, ar, ac) * s1_sc
                                vals, m_full, keep = self._borrow_nbr_dirs(
                                    vals, m_full, keep, ur, uc, s1_dirs, upp, nbr)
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
                f.write("sheet_kind==mixed_s4_unit_height_only\n")
                f.write("ext_modes==off_s4_s2_s1_per_unit_ext_pair\n")
                f.write("n_ext_cols==%d\n" % N_EXT_COLS)
                f.write("note==C_nonmate_max_s2_or_s1_then_borrow_nbr\n")
            return hpath, mpath
        gpath = os.path.join(self.m_out, "sheet_gray.png")
        spath = os.path.join(self.m_out, "sheet_shadow.png")
        fpath = os.path.join(self.m_out, "sheet_shade.png")
        tpath = os.path.join(self.m_out, "sheet_tex.png")
        self._save_rgba(gray, gpath)
        self._save_rgba(shadows, spath)
        self._save_rgba(shades, fpath)
        self._save_rgba(texts, tpath)
        SpriteSheetBaker._write_manifest(self, gpath, hpath, mpath, spath, fpath, tpath)
        path = os.path.join(self.m_out, "manifest.cfg")
        with open(path, "a", encoding="utf-8") as f:
            f.write("sheet_kind==mixed_s4_unit\n")
            f.write("add_back==%.10g\n" % self.m_add_back)
            f.write("detail_gsizes==%s\n" % ",".join(str(g) for g in self.m_detail))
            f.write("borrow_out==%d\n" % BORROW_OUT)
            f.write("borrow_keep==%d\n" % BORROW_KEEP)
            f.write("ext_modes==off_s4_s2_s1_per_unit_ext_pair\n")
            f.write("n_ext_cols==%d\n" % N_EXT_COLS)
            f.write("col_order==e0_plus_4_e1_for_unit_external_dirs\n")
            f.write("note==C_nonmate_max_s2_or_s1_then_borrow_nbr\n")
        return gpath, hpath, mpath, spath, fpath, tpath

#================================================================================================================================#

def main (argv):
    cfg = "s3-tuned-v1"
    gsize = 4
    height_only = False
    args = [a.strip() for a in argv[1:] if a.strip()]
    pos = []
    for a in args:
        if a == "--height-only":
            height_only = True
        else:
            pos.append(a)
    if len(pos) > 0:
        cfg = pos[0]
    if len(pos) > 1:
        gsize = int(pos[1])
    if gsize < 4:
        gsize = 4
    baker = MixedS4Baker(cfg_name=cfg, gsize=gsize)
    paths = baker.bake_mixed_sheet(height_only=height_only)
    for p in paths:
        print("wrote %s" % p)
    print("out %s" % baker.m_out)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
