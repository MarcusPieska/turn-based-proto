#================================================================================================================================#
#=> - Sprite sheet baker (rows=4x4 cells, cols=16 mates) -
#================================================================================================================================#

import math
import os
import sys

import numpy as np
from PIL import Image

from header import (
    OUT_ROOT, MATE_N, MATE_BITS, GRAD_SCALE_DIRS, LIFT_SCALE, MAGENTA, DEF_LIGHT_DIR,
    LIGHT_INTENSITY, UNIT_W, UNIT_H, TILE_DX, TILE_DY)
from common import ensure_dir, mate_mask_name, make_mask
import mate_board as mb
import grad_lib as gl
import curve as curve_lib
import rect_noise as rn
import rect_noise_cfg as rcfg
from sprite_sheet.layout import SheetLayout, QUAD_OFF
from sprite_sheet.bake_gray import HeightGrayBake
from sprite_sheet.bake_shadow import ShadowBake
from sprite_sheet.bake_shade import ShadeBake
from sprite_sheet.lift_paint import FaceLit, _DIAM_NBR
from sprite_sheet.tex_project import TexProjectBake
import sprite_sheet.sprite_c as sc

#================================================================================================================================#
#=> - Neighbor borrow (+4 shade/shadow; keep = out-3 for paint/lift after shade) -
#================================================================================================================================#

BORROW_OUT = 4
BORROW_KEEP = 2
SHEET_GAP_X = 10

def _pix_pad (steps):
    return max(0, int(steps)) * 2 + 2

def _dilate_mask (mask):
    th, tw = mask.shape
    nxt = mask.copy()
    ys, xs = np.nonzero(mask == 0)
    for i in range(ys.size):
        y, x = int(ys[i]), int(xs[i])
        for dy, dx in _DIAM_NBR:
            yy, xx = y + dy, x + dx
            if yy < 0 or xx < 0 or yy >= th or xx >= tw:
                continue
            if mask[yy, xx] != 0:
                nxt[y, x] = 255
                break
    return nxt

def _sample_bilerp (tile, x, y):
    th, tw = tile.shape
    if tw < 1 or th < 1:
        return 0.0
    x = max(0.0, min(float(tw - 1), float(x)))
    y = max(0.0, min(float(th - 1), float(y)))
    x0 = int(math.floor(x))
    y0 = int(math.floor(y))
    x1 = min(x0 + 1, tw - 1)
    y1 = min(y0 + 1, th - 1)
    fx, fy = x - x0, y - y0
    v00 = float(tile[y0, x0])
    v10 = float(tile[y0, x1])
    v01 = float(tile[y1, x0])
    v11 = float(tile[y1, x1])
    a = v00 * (1.0 - fx) + v10 * fx
    b = v01 * (1.0 - fx) + v11 * fx
    return a * (1.0 - fy) + b * fy

#================================================================================================================================#
#=> - Baker -
#================================================================================================================================#

class SpriteSheetBaker:
    def __init__ (self, cfg_name=rcfg.DEFAULT_NAME, plugin=None, gsize=1, out_dir=None):
        self.m_cfg, self.m_cfg_path = rcfg.load_named(cfg_name)
        rcfg.apply_module(self.m_cfg)
        self.m_cfg_name = os.path.splitext(os.path.basename(self.m_cfg_path))[0]
        self.m_gsize = int(gsize) if int(gsize) in rn.GSIZES else 1
        self.m_lift = self._lift_px()
        self.m_plugin = plugin if plugin is not None else HeightGrayBake(self.m_lift)
        self.m_shadow = ShadowBake(self.m_lift, self._light_dir())
        self.m_shade = ShadeBake(self.m_lift, self._light_dir(), self._light_int())
        self.m_face = FaceLit(self._light_dir(), self.m_lift, self._light_int())
        self.m_tex_rgb = self._load_fabric()
        self.m_tex = TexProjectBake(self.m_tex_rgb, self.m_lift, False, lit=self.m_face)
        self.m_super = 2 if self.m_gsize >= 2 else 1
        pad = max(2, int(math.ceil(self.m_lift)) + 2)
        self.m_fw, self.m_fh = UNIT_W, UNIT_H
        self.m_dx, self.m_dy = TILE_DX, TILE_DY
        self.m_pp = _pix_pad(BORROW_OUT)
        if self.m_super > 1:
            p = rn.gsize_params(self.m_gsize)
            self.m_lw, self.m_lh = int(p["w"]), int(p["h"])
            self.m_ldx, self.m_ldy = int(p["dx"]), int(p["dy"])
            self.m_lpp = _pix_pad(BORROW_OUT)
        else:
            self.m_lw = self.m_fw
            self.m_lh = self.m_fh
            self.m_ldx = self.m_dx
            self.m_ldy = self.m_dy
            self.m_lpp = self.m_pp
        self.m_layout = SheetLayout(
            cell_w=self.m_fw + 2 * self.m_pp, tile_h=self.m_fh + 2 * self.m_pp, pad_top=pad,
            n_rows=MATE_N * MATE_N, n_cols=16, gap_x=SHEET_GAP_X,
            diam_w=self.m_fw, diam_h=self.m_fh, pix_pad=self.m_pp, super_n=self.m_super)
        self.m_out = out_dir if out_dir else os.path.join(
            OUT_ROOT, "sprite_sheets_hill", "%s-s%d" % (self.m_cfg_name, self.m_gsize))
        self.m_arrs = []
        self.m_wts = []
        self.m_lut = None
        self.m_grads = None
        self.m_quads = None

    def _lift_px (self):
        z = rcfg._f(self.m_cfg, "z_scale", LIFT_SCALE)
        return float(rn.z_height_scale(z, self.m_gsize)) * float(rn.Z_MESH_Z_MULT)

    def _light_dir (self):
        s = self.m_cfg.get("light_dir", "")
        parts = rcfg._csv_f(s)
        if len(parts) >= 3:
            return (parts[0], parts[1], parts[2])
        return DEF_LIGHT_DIR

    def _light_int (self):
        return rcfg._f(self.m_cfg, "light_intensity", LIGHT_INTENSITY)

    def _load_fabric (self):
        path = self.m_cfg.get("fabric", rn.FABRIC)
        if not path or not os.path.isfile(path):
            path = rn.FABRIC
        return np.array(Image.open(path).convert("RGB"))

    def _noise_dir_seed (self):
        # Match rect_noise_view: same seed/dir for all gsize toggles (not noise_set_sN).
        seed = rcfg._i(self.m_cfg, "seed", 0)
        out_dir = self.m_cfg.get("noise_dir", rn.NOISE_DIR) or rn.NOISE_DIR
        return out_dir, seed

    def _load_noise (self):
        out_dir, seed = self._noise_dir_seed()
        modes = []
        wts = []
        for s in rn.SCALES:
            tag = rcfg._scale_tag(s)
            mode = self.m_cfg.get("scale_mode_%s" % tag, "Off")
            w = rcfg._f(self.m_cfg, "weight_%s" % tag, 0.0)
            modes.append(mode)
            wts.append(w)
        layers = rn.cached_layers(seed, rn.TILE, rn.FREQ, rn.SCALES, False, out_dir)
        layers_eq = rn.cached_layers(seed, rn.TILE, rn.FREQ, rn.SCALES, True, out_dir)
        arrs, use_w = [], []
        for i, s in enumerate(rn.SCALES):
            mode = (modes[i] if i < len(modes) else "Off").strip()
            if mode.lower() == "off" or wts[i] <= 0.0:
                continue
            src = layers_eq if mode.lower() == "equal" else layers
            arrs.append(src[i][1])
            use_w.append(wts[i])
        if not arrs:
            arrs = [layers[0][1]]
            use_w = [1.0]
        wsum = sum(use_w)
        self.m_arrs = arrs
        self.m_wts = [w / wsum for w in use_w]

    def _load_grads (self):
        dirs = dict(GRAD_SCALE_DIRS)
        # Super rebuild uses large grads (s2/s4); s1 uses unit grads.
        gkey = self.m_gsize
        d = self.m_cfg.get("grad_dir_s%d" % gkey, dirs.get(gkey))
        self.m_grads = gl.load_all(d)
        self.m_quads = gl._cache_quads(self.m_grads)

    def _load_curve (self):
        name = self.m_cfg.get("curve") or curve_lib.get_active()
        self.m_lut = rn.bake_curve_lut(curve_lib.load_line(name))

    def board_for_mate (self, r, c, mate_mask):
        board = mb.empty_board(MATE_N)
        mate_mask = int(mate_mask) & 15
        for d, bit in enumerate(MATE_BITS):
            if mate_mask & bit:
                mb.set_edge(board, r, c, d, True, MATE_N)
        return board

    def height_for (self, r, c, mate_mask, board=None, w=None, h=None, dx=None, dy=None):
        if board is None:
            board = self.board_for_mate(r % MATE_N, c % MATE_N, mate_mask)
        w = self.m_fw if w is None else int(w)
        h = self.m_fh if h is None else int(h)
        dx = self.m_dx if dx is None else int(dx)
        dy = self.m_dy if dy is None else int(dy)
        return rn.combine_tile(
            self.m_arrs, board, self.m_grads, self.m_quads, r, c, self.m_lut,
            w, h, rn.PERIOD, self.m_wts, dx, dy)

    def borrow_support (self, r, c, mate_mask=None, board=None, w=None, h=None, dx=None, dy=None,
                        pad=None):
        w = self.m_fw if w is None else int(w)
        h = self.m_fh if h is None else int(h)
        dx = self.m_dx if dx is None else int(dx)
        dy = self.m_dy if dy is None else int(dy)
        pad = self.m_pp if pad is None else int(pad)
        tw, th = w + 2 * pad, h + 2 * pad
        if board is None:
            board = self.board_for_mate(r % MATE_N, c % MATE_N, mate_mask)
        tiles = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                tiles.append(rn.combine_tile(
                    self.m_arrs, board, self.m_grads, self.m_quads,
                    r + dr, c + dc, self.m_lut, w, h, rn.PERIOD, self.m_wts, dx, dy))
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

    def _super_centroid (self, sr, sc):
        sx = sy = 0.0
        for dr, dc in QUAD_OFF:
            rr, cc = int(sr) + dr, int(sc) + dc
            sx += (cc - rr) * TILE_DX
            sy += (cc + rr) * TILE_DY
        return sx * 0.25, sy * 0.25

    def _carve_super_units (self, large_h, large_m, large_keep, large_sh, sr, sc):
        # Slice one large (padded) field into 4 unit-sized padded tiles by closest center.
        w, h, pad = self.m_fw, self.m_fh, self.m_pp
        tw, th = w + 2 * pad, h + 2 * pad
        lpad = self.m_lpp
        lw, lh = self.m_lw, self.m_lh
        lcx, lcy = self._super_centroid(sr, sc)
        centers = []
        for dr, dc in QUAD_OFF:
            rr, cc = int(sr) + dr, int(sc) + dc
            centers.append(((cc - rr) * TILE_DX, (cc + rr) * TILE_DY, rr, cc))
        out = []
        for _qi in range(4):
            out.append((
                np.zeros((th, tw), dtype=np.float64),
                np.zeros((th, tw), dtype=np.uint8),
                np.zeros((th, tw), dtype=np.uint8),
                np.zeros((th, tw), dtype=np.float64)))
        ys, xs = np.nonzero(large_m)
        lth, ltw = large_m.shape
        for i in range(ys.size):
            ly = int(ys[i])
            lx = int(xs[i])
            wx = lcx + ((lx - lpad) + 0.5 - lw * 0.5)
            wy = lcy + ((ly - lpad) + 0.5 - lh * 0.5)
            best = 0
            best_d = 1e30
            for qi, (ucx, ucy, _rr, _cc) in enumerate(centers):
                d = (wx - ucx) * (wx - ucx) + (wy - ucy) * (wy - ucy)
                if d < best_d:
                    best_d = d
                    best = qi
            ucx, ucy, _rr, _cc = centers[best]
            x = wx - ucx + w * 0.5
            y = wy - ucy + h * 0.5
            xi = int(math.floor(x)) + pad
            yi = int(math.floor(y)) + pad
            if yi < 0 or xi < 0 or yi >= th or xi >= tw:
                continue
            oh, om, ok, osh = out[best]
            om[yi, xi] = 255
            oh[yi, xi] = float(large_h[ly, lx])
            osh[yi, xi] = float(large_sh[ly, lx])
            if large_keep[ly, lx]:
                ok[yi, xi] = 255
        return out

    def prepare (self):
        self._load_noise()
        self._load_grads()
        self._load_curve()

    def _bake_fields (self, vals, m_full, keep, r, c, lay, foot_sh=None):
        rgba, foot_h, foot_m = self.m_plugin.bake(vals, keep, lay)
        sh_rgba, _sh_h, _sh_m = self.m_shadow.bake(vals, m_full, lay, keep)
        if foot_sh is None:
            fc_rgba, _fc_h, _fc_m = self.m_shade.bake(vals, m_full, lay, keep)
            self.m_tex.set_cell(
                r, c, self.m_dx, self.m_dy, self.m_pp, self.m_fw, self.m_fh)
            tx_rgba, _tx_h, _tx_m = self.m_tex.bake(vals, m_full, lay, keep)
        else:
            sh = np.asarray(foot_sh, dtype=np.float64)
            shade = sc.scalar_foot(sh, m_full, invert=False)
            if shade is None:
                th, tw = vals.shape
                shade = np.zeros((th, tw, 4), dtype=np.uint8)
                g = np.clip(np.rint(sh * 255.0), 0, 255).astype(np.uint8)
                on = m_full > 0
                shade[on, 0] = g[on]
                shade[on, 1] = g[on]
                shade[on, 2] = g[on]
                shade[on, 3] = 255
            fc_rgba, _fc_h, _fc_m = self.m_shade.m_paint.paint_map(
                vals, keep, lay, shade, rim=False)
            self.m_tex.set_shade(sh)
            self.m_tex.set_cell(
                r, c, self.m_dx, self.m_dy, self.m_pp, self.m_fw, self.m_fh)
            lit = self.m_tex.m_lit
            self.m_tex.m_lit = None
            tx_rgba, _tx_h, _tx_m = self.m_tex.bake(vals, m_full, lay, keep)
            self.m_tex.m_lit = lit
        return rgba, foot_h, foot_m, sh_rgba, fc_rgba, tx_rgba

    def _bake_one (self, r, c, board, lay):
        vals, m_full, keep = self.borrow_support(r, c, board=board)
        return self._bake_fields(vals, m_full, keep, r, c, lay)

    def bake_sheet (self):
        self.prepare()
        lay = self.m_layout
        sw, sh = lay.sheet_wh()
        gray = self._mag_sheet(sh, sw)
        heights = self._mag_sheet(sh, sw)
        masks = self._mag_sheet(sh, sw)
        shadows = self._mag_sheet(sh, sw)
        shades = self._mag_sheet(sh, sw)
        texts = self._mag_sheet(sh, sw)
        step = self.m_super
        total = MATE_N * MATE_N * 16
        left = total
        if step <= 1:
            for r in range(MATE_N):
                for c in range(MATE_N):
                    row_base = lay.row_for_cell(r, c, MATE_N)
                    for mate in range(16):
                        col = lay.col_for_mate(mate)
                        board = self.board_for_mate(r % MATE_N, c % MATE_N, mate)
                        rgba, fh, fm, sh_rgba, fc_rgba, tx_rgba = self._bake_one(
                            r, c, board, lay)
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
        else:
            for sr in range(0, MATE_N, step):
                for sc in range(0, MATE_N, step):
                    lr, lc = sr // step, sc // step
                    for mate in range(16):
                        col = lay.col_for_mate(mate)
                        board = self.board_for_mate(lr % MATE_N, lc % MATE_N, mate)
                        hL, mL, kL = self.borrow_support(
                            lr, lc, board=board,
                            w=self.m_lw, h=self.m_lh, dx=self.m_ldx, dy=self.m_ldy,
                            pad=self.m_lpp)
                        shL = self.m_face.foot_shade(hL, mL)
                        units = self._carve_super_units(hL, mL, kL, shL, sr, sc)
                        for qi, (dr, dc) in enumerate(QUAD_OFF):
                            r, c = sr + dr, sc + dc
                            row = lay.row_for_super(sr, sc, qi, MATE_N)
                            vals, m_full, keep, foot_sh = units[qi]
                            rgba, fh, fm, sh_rgba, fc_rgba, tx_rgba = self._bake_fields(
                                vals, m_full, keep, r, c, lay, foot_sh=foot_sh)
                            ox, oy = lay.cell_origin(row, col)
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
        Image.fromarray(gray, "RGBA").save(gpath)
        Image.fromarray(heights, "RGBA").save(hpath)
        Image.fromarray(masks, "RGBA").save(mpath)
        Image.fromarray(shadows, "RGBA").save(spath)
        Image.fromarray(shades, "RGBA").save(fpath)
        Image.fromarray(texts, "RGBA").save(tpath)
        self._write_manifest(gpath, hpath, mpath, spath, fpath, tpath)
        return gpath, hpath, mpath, spath, fpath, tpath

    def _mag_sheet (self, sh, sw):
        out = np.empty((sh, sw, 4), dtype=np.uint8)
        out[:, :, 0] = MAGENTA[0]
        out[:, :, 1] = MAGENTA[1]
        out[:, :, 2] = MAGENTA[2]
        out[:, :, 3] = 255
        return out

    def _blit_rgba (self, dst, src, ox, oy):
        ch, cw = src.shape[0], src.shape[1]
        dh, dw = dst.shape[0], dst.shape[1]
        y0, y1 = max(0, oy), min(dh, oy + ch)
        x0, x1 = max(0, ox), min(dw, ox + cw)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        mag = (
            (patch[:, :, 0] == MAGENTA[0]) &
            (patch[:, :, 1] == MAGENTA[1]) &
            (patch[:, :, 2] == MAGENTA[2]))
        a = ~mag
        d = dst[y0:y1, x0:x1]
        d[a] = patch[a]

    def _blit_height (self, dst, foot_h, foot_m, ox, oy):
        ch, cw = foot_h.shape
        dh, dw = dst.shape[0], dst.shape[1]
        y0, y1 = max(0, oy), min(dh, oy + ch)
        x0, x1 = max(0, ox), min(dw, ox + cw)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        fh = foot_h[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        fm = foot_m[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        g = np.clip(np.rint(fh * 255.0), 0, 255).astype(np.uint8)
        d = dst[y0:y1, x0:x1]
        on = fm > 0
        d[on, 0] = g[on]
        d[on, 1] = g[on]
        d[on, 2] = g[on]
        d[on, 3] = 255

    def _blit_mask (self, dst, foot_m, ox, oy):
        ch, cw = foot_m.shape
        dh, dw = dst.shape[0], dst.shape[1]
        y0, y1 = max(0, oy), min(dh, oy + ch)
        x0, x1 = max(0, ox), min(dw, ox + cw)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        fm = foot_m[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        d = dst[y0:y1, x0:x1]
        on = fm > 0
        d[on, 0] = 255
        d[on, 1] = 255
        d[on, 2] = 255
        d[on, 3] = 255

    def _write_manifest (self, gpath, hpath, mpath, spath, fpath, tpath):
        d = self.m_layout.to_dict()
        d["cfg"] = self.m_cfg_name
        d["plugin"] = self.m_plugin.name()
        d["gsize"] = str(self.m_gsize)
        d["lift_px"] = "%.10g" % self.m_lift
        d["z_scale"] = "%.10g" % rcfg._f(self.m_cfg, "z_scale", LIFT_SCALE)
        d["sheet_gray"] = os.path.basename(gpath)
        d["sheet_height"] = os.path.basename(hpath)
        d["sheet_mask"] = os.path.basename(mpath)
        d["sheet_shadow"] = os.path.basename(spath)
        d["sheet_shade"] = os.path.basename(fpath)
        d["sheet_tex"] = os.path.basename(tpath)
        d["height_format"] = "png_rgba_gray_u8_footprint_magenta"
        d["mask_format"] = "png_rgba_white_magenta"
        d["gray_format"] = "png_rgba_lifted_gapfill_magenta"
        d["shadow_format"] = "png_rgba_lifted_cast_magenta"
        d["shade_format"] = "png_rgba_lifted_ndotl_magenta"
        d["tex_format"] = "png_rgba_lifted_fabric_x_shade_magenta"
        d["col_order"] = "mate_mask_0_to_15"
        if self.m_super > 1:
            d["row_order"] = "super_si*%d+quad_nw_ne_sw_se" % (self.m_super * self.m_super)
            d["super_mode"] = "large_combine_carve_unit"
        else:
            d["row_order"] = "r*mate_n+c"
        d["super_n"] = str(self.m_super)
        d["fabric"] = self.m_cfg.get("fabric", rn.FABRIC)
        nd, ns = self._noise_dir_seed()
        d["noise_dir"] = nd
        d["noise_seed"] = str(ns)
        ld = self._light_dir()
        d["light_dir"] = "%g,%g,%g" % (float(ld[0]), float(ld[1]), float(ld[2]))
        d["light_intensity"] = "%.10g" % self._light_int()
        for mate in range(16):
            d["col_%02d" % mate] = mate_mask_name(mate)
        path = os.path.join(self.m_out, "manifest.cfg")
        with open(path, "w", encoding="utf-8") as f:
            for k in sorted(d.keys()):
                f.write("%s==%s\n" % (k, d[k]))

#================================================================================================================================#
