#================================================================================================================================#
#=> - Mixed s2 unit bake: external edges off / s2-mate / s1-mate (max with partner B) -
#================================================================================================================================#
# New sheet only (*-s2-mixed). Existing s1 / carved s2 / large sheets are untouched.
# Per quad, two external dirs each in {0=off, 1=s2, 2=s1}; col = e0 + 3*e1 (9 cols).
# s1-mate: non-mating s2 C max-combined with s1 B that would mate s1 A on that edge.
# After max-B, borrow OUT/KEEP on EXT_S1 dirs from adjacent s1 height (not self-extend).
#================================================================================================================================#

import math
import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import (OUT_ROOT, MATE_N, MATE_BITS, UNIT_W, UNIT_H, TILE_DX, TILE_DY, GRAD_SCALE_DIRS)
from common import ensure_dir
import mate_board as mb
import grad_lib as gl
import rect_noise as rn
import rect_noise_cfg as rcfg
import sprite_sheet.sprite_c as sc
from sprite_sheet.layout import SheetLayout, QUAD_OFF
from sprite_sheet.sheet_bake import (
    SpriteSheetBaker, _pix_pad, _dilate_mask, _sample_bilerp, BORROW_OUT, BORROW_KEEP, SHEET_GAP_X)
from sprite_sheet.large_bake import LargeSheetBaker, _QUAD_EXTERNAL

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

DIR_OFF = ((-1, 0), (0, 1), (1, 0), (0, -1))
EXT_OFF = 0
EXT_S2 = 1
EXT_S1 = 2
N_EXT_COLS = 9

#================================================================================================================================#
#=> - Baker -
#================================================================================================================================#

class MixedS2Baker (LargeSheetBaker):
    def __init__ (self, cfg_name=rcfg.DEFAULT_NAME, gsize=2, out_dir=None):
        LargeSheetBaker.__init__(self, cfg_name=cfg_name, gsize=gsize, out_dir=out_dir)
        if out_dir is None:
            self.m_out = os.path.join(
                OUT_ROOT, "sprite_sheets_hill", "%s-s%d-mixed" % (self.m_cfg_name, self.m_gsize))

    def _ensure_s1_grads (self):
        if 1 in self.m_grads_by:
            return
        dirs = dict(GRAD_SCALE_DIRS)
        d = self.m_cfg.get("grad_dir_s1", dirs.get(1))
        self.m_grads_by[1] = gl.load_all(d)
        self.m_quads_by[1] = gl._cache_quads(self.m_grads_by[1])

    def _s1_mate_board (self, ur, uc, d):
        ar = int(ur) + DIR_OFF[d][0]
        ac = int(uc) + DIR_OFF[d][1]
        opp = (int(d) + 2) % 4
        board = mb.empty_board(MATE_N)
        br, bc = int(ur) % MATE_N, int(uc) % MATE_N
        arn, acn = ar % MATE_N, ac % MATE_N
        mb.set_edge(board, br, bc, d, True, MATE_N)
        mb.set_edge(board, arn, acn, opp, True, MATE_N)
        return board, ar, ac

    def _s1_tile_at (self, board, r, c):
        self._ensure_s1_grads()
        return rn.combine_tile(
            self.m_arrs, board, self.m_grads_by[1], self.m_quads_by[1],
            int(r), int(c), self.m_lut, UNIT_W, UNIT_H, rn.PERIOD, self.m_wts,
            TILE_DX, TILE_DY)

    def _s1_partner_b (self, ur, uc, d):
        board, _ar, _ac = self._s1_mate_board(ur, uc, d)
        return self._s1_tile_at(board, ur, uc)

    def _max_s1_edge (self, vals, m_full, keep, ur, uc, d, pad):
        # Match large_bake s1-detail scale: s2 at 1, s1 at 1/gsize (not full s2 lift).
        b = self._s1_partner_b(ur, uc, d)
        uh, uw = UNIT_H, UNIT_W
        bp = np.zeros_like(vals)
        bm = np.zeros_like(m_full)
        bp[pad:pad + uh, pad:pad + uw] = b
        bm[pad:pad + uh, pad:pad + uw] = self.m_unit_mask
        s1_sc = 1.0 / float(max(1, self.m_gsize))
        out_h, out_m = rn.max_combine_heights(
            [vals, bp], [m_full, bm], [1.0, s1_sc], self.m_add_back)
        keep2 = np.where((keep > 0) | (bm > 0), np.uint8(255), np.uint8(0))
        return out_h, out_m, keep2

    def _borrow_s1_dirs (self, vals, m_full, keep, ur, uc, s1_dirs, pad):
        # Mate-side borrow from adjacent s1 height maps (not self-extend); carve stays non-mate.
        if not s1_dirs:
            return vals, m_full, keep
        uw, uh = UNIT_W, UNIT_H
        s1_sc = 1.0 / float(max(1, self.m_gsize))
        side = set(int(d) for d in s1_dirs)
        nbr = {}
        for d in side:
            board, ar, ac = self._s1_mate_board(ur, uc, d)
            nbr[d] = self._s1_tile_at(board, ar, ac) * s1_sc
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
                    tiles.append(nbr[hit])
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
            cache = {(dr, dc): tiles[(dr + 1) * 3 + (dc + 1)]
                     for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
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
        self._ensure_s1_grads()
        self.m_tile_cache = {}
        self.m_s1_cache = {}
        self.m_carve_cache = {}
        step = 2
        uw, uh = UNIT_W, UNIT_H
        upp = _pix_pad(BORROW_OUT)
        pad_top = max(2, int(math.ceil(self.m_lift)) + 2)
        lay = SheetLayout(
            cell_w=uw + 2 * upp, tile_h=uh + 2 * upp, pad_top=pad_top,
            n_rows=MATE_N * MATE_N, n_cols=N_EXT_COLS, gap_x=SHEET_GAP_X,
            diam_w=uw, diam_h=uh, pix_pad=upp, super_n=step)
        self.m_out = os.path.join(
            OUT_ROOT, "sprite_sheets_hill", "%s-s%d-mixed" % (self.m_cfg_name, self.m_gsize))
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
        n_super = (MATE_N // step) * (MATE_N // step)
        total = n_super * 4 * N_EXT_COLS
        left = total
        for sr in range(0, MATE_N, step):
            for sc in range(0, MATE_N, step):
                lr, lc = sr // step, sc // step
                for qi, (dr, dc) in enumerate(QUAD_OFF):
                    ur, uc = sr + dr, sc + dc
                    ext = _QUAD_EXTERNAL[qi]
                    for col in range(N_EXT_COLS):
                        e0, e1 = col % 3, col // 3
                        modes = (e0, e1)
                        s2_mask = 0
                        s1_dirs = []
                        for i, d in enumerate(ext):
                            if modes[i] == EXT_S2:
                                s2_mask |= MATE_BITS[d]
                            elif modes[i] == EXT_S1:
                                s1_dirs.append(d)
                        board = self.board_for_mate(lr % MATE_N, lc % MATE_N, s2_mask)
                        vals, m_full, keep = self._borrow_unit_sides(
                            ur, uc, qi, s2_mask, board, lr, lc)
                        for d in s1_dirs:
                            vals, m_full, keep = self._max_s1_edge(
                                vals, m_full, keep, ur, uc, d, upp)
                        if s1_dirs:
                            vals, m_full, keep = self._borrow_s1_dirs(
                                vals, m_full, keep, ur, uc, s1_dirs, upp)
                        row = lay.row_for_super(sr, sc, qi, MATE_N)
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
        Image.fromarray(heights, "RGBA").save(hpath)
        Image.fromarray(masks, "RGBA").save(mpath)
        if height_only:
            path = os.path.join(self.m_out, "manifest.cfg")
            with open(path, "w", encoding="utf-8") as f:
                for k, v in sorted(lay.to_dict().items()):
                    f.write("%s==%s\n" % (k, v))
                f.write("cfg==%s\n" % self.m_cfg_name)
                f.write("gsize==%d\n" % self.m_gsize)
                f.write("sheet_height==sheet_height.png\n")
                f.write("sheet_mask==sheet_mask.png\n")
                f.write("sheet_kind==mixed_s2_unit_height_only\n")
                f.write("ext_modes==off_s2_s1_per_quad_ext_pair\n")
                f.write("n_ext_cols==%d\n" % N_EXT_COLS)
                f.write("note==C_nonmate_max_s1_B_then_borrow_s1_nbr_on_ext_s1\n")
            return hpath, mpath
        gpath = os.path.join(self.m_out, "sheet_gray.png")
        spath = os.path.join(self.m_out, "sheet_shadow.png")
        fpath = os.path.join(self.m_out, "sheet_shade.png")
        tpath = os.path.join(self.m_out, "sheet_tex.png")
        Image.fromarray(gray, "RGBA").save(gpath)
        Image.fromarray(shadows, "RGBA").save(spath)
        Image.fromarray(shades, "RGBA").save(fpath)
        Image.fromarray(texts, "RGBA").save(tpath)
        SpriteSheetBaker._write_manifest(
            self, gpath, hpath, mpath, spath, fpath, tpath)
        path = os.path.join(self.m_out, "manifest.cfg")
        with open(path, "a", encoding="utf-8") as f:
            f.write("sheet_kind==mixed_s2_unit\n")
            f.write("add_back==%.10g\n" % self.m_add_back)
            f.write("detail_gsizes==%s\n" % ",".join(str(g) for g in self.m_detail))
            f.write("borrow_out==%d\n" % BORROW_OUT)
            f.write("borrow_keep==%d\n" % BORROW_KEEP)
            f.write("ext_modes==off_s2_s1_per_quad_ext_pair\n")
            f.write("n_ext_cols==%d\n" % N_EXT_COLS)
            f.write("col_order==e0_plus_3_e1_for_quad_external_dirs\n")
            f.write("note==C_nonmate_s2_max_s1_B_then_borrow_s1_nbr_on_ext_s1\n")
        return gpath, hpath, mpath, spath, fpath, tpath

#================================================================================================================================#

def main (argv):
    cfg = "s2-tuned-v1"
    gsize = 2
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
    if gsize < 2:
        gsize = 2
    baker = MixedS2Baker(cfg_name=cfg, gsize=gsize)
    paths = baker.bake_mixed_sheet(height_only=height_only)
    for p in paths:
        print("wrote %s" % p)
    print("out %s" % baker.m_out)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
