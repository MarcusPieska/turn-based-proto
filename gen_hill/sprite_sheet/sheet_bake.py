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
    LIGHT_INTENSITY)
from common import ensure_dir, mate_mask_name, make_mask
import mate_board as mb
import grad_lib as gl
import curve as curve_lib
import rect_noise as rn
import rect_noise_cfg as rcfg
from sprite_sheet.layout import SheetLayout
from sprite_sheet.bake_gray import HeightGrayBake
from sprite_sheet.bake_shadow import ShadowBake
from sprite_sheet.bake_shade import ShadeBake
from sprite_sheet.lift_paint import FaceLit
from sprite_sheet.tex_project import TexProjectBake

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
        pad = max(2, int(math.ceil(self.m_lift)) + 2)
        p = rn.gsize_params(self.m_gsize)
        self.m_layout = SheetLayout(
            cell_w=p["w"], tile_h=p["h"], pad_top=pad,
            n_rows=MATE_N * MATE_N, n_cols=16)
        self.m_out = out_dir if out_dir else os.path.join(
            OUT_ROOT, "sprite_sheets", "%s-s%d" % (self.m_cfg_name, self.m_gsize))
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

    def _load_noise (self):
        seed = rcfg._i(self.m_cfg, "seed", 0)
        modes = []
        wts = []
        for s in rn.SCALES:
            tag = rcfg._scale_tag(s)
            mode = self.m_cfg.get("scale_mode_%s" % tag, "Off")
            w = rcfg._f(self.m_cfg, "weight_%s" % tag, 0.0)
            modes.append(mode)
            wts.append(w)
        layers = rn.cached_layers(seed, rn.TILE, rn.FREQ, rn.SCALES, False)
        layers_eq = rn.cached_layers(seed, rn.TILE, rn.FREQ, rn.SCALES, True)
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
        d = self.m_cfg.get("grad_dir_s%d" % self.m_gsize, dirs.get(self.m_gsize))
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

    def height_for (self, r, c, mate_mask):
        board = self.board_for_mate(r, c, mate_mask)
        p = rn.gsize_params(self.m_gsize)
        return rn.combine_tile(
            self.m_arrs, board, self.m_grads, self.m_quads, r, c, self.m_lut,
            p["w"], p["h"], rn.PERIOD, self.m_wts, p["dx"], p["dy"])

    def prepare (self):
        self._load_noise()
        self._load_grads()
        self._load_curve()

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
        p = rn.gsize_params(self.m_gsize)
        dm = make_mask(p["w"], p["h"])
        total = MATE_N * MATE_N * 16
        left = total
        for r in range(MATE_N):
            for c in range(MATE_N):
                row = lay.row_for_cell(r, c, MATE_N)
                for mate in range(16):
                    col = lay.col_for_mate(mate)
                    vals = self.height_for(r, c, mate)
                    rgba, foot_h, foot_m = self.m_plugin.bake(vals, dm, lay)
                    sh_rgba, _sh_h, _sh_m = self.m_shadow.bake(vals, dm, lay)
                    fc_rgba, _fc_h, _fc_m = self.m_shade.bake(vals, dm, lay)
                    self.m_tex.set_cell(r, c, p["dx"], p["dy"])
                    tx_rgba, _tx_h, _tx_m = self.m_tex.bake(vals, dm, lay)
                    ox, oy = lay.cell_origin(row, col)
                    self._blit_rgba(gray, rgba, ox, oy)
                    self._blit_height(heights, foot_h, foot_m, ox, oy)
                    self._blit_mask(masks, foot_m, ox, oy)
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
        d["row_order"] = "r*mate_n+c"
        d["fabric"] = self.m_cfg.get("fabric", rn.FABRIC)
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
