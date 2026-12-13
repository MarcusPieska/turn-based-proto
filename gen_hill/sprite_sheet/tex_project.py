#================================================================================================================================#
#=> - Texture project + shaded sprite sheet -
#================================================================================================================================#

import math
import os

import numpy as np
from PIL import Image

from header import MAGENTA, TILE_DX, TILE_DY, MATE_N
from sprite_sheet.bake_base import BakePlugin
from sprite_sheet.lift_paint import LiftPainter, FaceLit
from sprite_sheet.layout import SheetLayout
import sprite_sheet.sprite_c as sc

#================================================================================================================================#
#=> - Bake plugin (live height -> textured / shaded sprite) -
#================================================================================================================================#

class TexProjectBake (BakePlugin):
    def __init__ (self, tex_rgb, lift_px=1.0, tile_uv=False, foot_shade=None, lit=None):
        self.m_paint = LiftPainter(lift_px)
        self.m_tex = np.asarray(tex_rgb)
        if self.m_tex.ndim == 2:
            self.m_tex = np.stack([self.m_tex] * 3, axis=-1)
        self.m_tex = self.m_tex[:, :, :3].astype(np.uint8)
        self.m_tile_uv = bool(tile_uv)
        self.m_foot_sh = None if foot_shade is None else np.asarray(foot_shade, dtype=np.float64)
        self.m_lit = lit
        self.m_cr = 0
        self.m_cc = 0
        self.m_dx = TILE_DX
        self.m_dy = TILE_DY
        self.m_uv_pad = 0
        self.m_uv_w = 0
        self.m_uv_h = 0

    def name (self):
        return "tex_project"

    def set_shade (self, foot_shade):
        self.m_foot_sh = None if foot_shade is None else np.asarray(foot_shade, dtype=np.float64)

    def set_cell (self, r, c, dx=None, dy=None, uv_pad=0, uv_w=0, uv_h=0):
        self.m_cr = int(r)
        self.m_cc = int(c)
        if dx is not None:
            self.m_dx = int(dx)
        if dy is not None:
            self.m_dy = int(dy)
        self.m_uv_pad = int(uv_pad)
        self.m_uv_w = int(uv_w)
        self.m_uv_h = int(uv_h)

    def bake (self, height, mask, layout, keep=None):
        m2 = mask
        keep_m = mask if keep is None else keep
        th, tw = height.shape[0], height.shape[1]
        uv_w = self.m_uv_w if self.m_uv_w > 0 else tw
        uv_h = self.m_uv_h if self.m_uv_h > 0 else th
        uv_pad = self.m_uv_pad
        if self.m_lit is not None:
            sh = self.m_lit.foot_shade(height, m2)
        else:
            sh = self.m_foot_sh
        shade = sc.tex_foot(
            th, tw, self.m_tex, sh, self.m_tile_uv,
            self.m_cr, self.m_cc, self.m_dx, self.m_dy, uv_pad, uv_w, uv_h)
        if shade is None:
            tex = self.m_tex
            tht, twt = tex.shape[0], tex.shape[1]
            shade = np.zeros((th, tw, 4), dtype=np.uint8)
            ys, xs = np.nonzero(m2)
            tcx, tcy = uv_w * 0.5, uv_h * 0.5
            ddx = float(self.m_dx) if self.m_dx > 0 else 1.0
            ddy = float(self.m_dy) if self.m_dy > 0 else 1.0
            for i in range(ys.size):
                x, y = int(xs[i]), int(ys[i])
                if self.m_tile_uv:
                    u = (float(x) + 0.5) / float(tw)
                    v = (float(y) + 0.5) / float(th)
                    sx = int(u * twt) % twt
                    sy = int(v * tht) % tht
                else:
                    lx = float(x) - float(uv_pad)
                    ly = float(y) - float(uv_pad)
                    ix = (self.m_cc - self.m_cr) * ddx + (lx + 0.5 - tcx)
                    iy = (self.m_cc + self.m_cr) * ddy + (ly + 0.5 - tcy)
                    bx = 0.5 * (ix / ddx + iy / ddy)
                    by = 0.5 * (iy / ddy - ix / ddx)
                    sx = int(math.floor(bx * uv_w)) % twt
                    sy = int(math.floor(by * uv_h)) % tht
                if sx < 0:
                    sx += twt
                if sy < 0:
                    sy += tht
                r, g, b = [float(v) for v in tex[sy, sx]]
                if sh is not None:
                    s = float(sh[y, x])
                    r, g, b = r * s, g * s, b * s
                shade[y, x] = (int(r + 0.5), int(g + 0.5), int(b + 0.5), 255)
        return self.m_paint.paint_map(height, keep_m, layout, shade, rim=False)

#================================================================================================================================#
#=> - Decode magenta-keyed atlases -
#================================================================================================================================#

def is_magenta (rgb):
    return (
        (rgb[:, :, 0] == MAGENTA[0]) &
        (rgb[:, :, 1] == MAGENTA[1]) &
        (rgb[:, :, 2] == MAGENTA[2]))

def decode_height_rgba (rgba):
    a = np.asarray(rgba)
    mag = is_magenta(a)
    foot = a[:, :, 0].astype(np.float64) / 255.0
    foot = np.where(mag, 0.0, foot)
    mask = np.where(mag, 0, 255).astype(np.uint8)
    return foot, mask

#================================================================================================================================#
#=> - Sheet / cell projector -
#================================================================================================================================#

class TextureProjector:
    def __init__ (self, lift_px=1.0, tile_uv=True, light_dir=None, intensity=None):
        self.m_lift = float(lift_px)
        self.m_tile_uv = bool(tile_uv)
        self.m_lit = FaceLit(light_dir, lift_px, intensity)

    def cell (self, height, mask, tex_rgb, layout, use_face=True):
        sh = self.m_lit.foot_shade(height, mask) if use_face else None
        plug = TexProjectBake(tex_rgb, self.m_lift, self.m_tile_uv, sh)
        rgba, _fh, _fm = plug.bake(height, mask, layout)
        return rgba

    def from_foot_cell (self, foot_h, foot_m, tex_rgb, layout, foot_shade=None):
        pad = layout.m_pad
        th, tw = layout.m_th, layout.m_cw
        h = np.zeros((th, tw), dtype=np.float64)
        m = np.zeros((th, tw), dtype=np.uint8)
        y1 = min(foot_h.shape[0], pad + th)
        x1 = min(foot_h.shape[1], tw)
        sh = None
        if y1 > pad and x1 > 0:
            sub_h = foot_h[pad:y1, :x1]
            sub_m = foot_m[pad:y1, :x1]
            on = sub_m > 0
            h[:y1 - pad, :x1][on] = sub_h[on]
            m[:y1 - pad, :x1][on] = 255
            if foot_shade is not None:
                sh = np.ones((th, tw), dtype=np.float64)
                sh[:y1 - pad, :x1][on] = foot_shade[:y1 - pad, :x1][on]
        plug = TexProjectBake(tex_rgb, self.m_lift, self.m_tile_uv, sh)
        rgba, _fh, _fm = plug.bake(h, m, layout)
        return rgba

    def project_sheet (self, height_path, tex_path, layout, out_path, lift_px=None, use_face=True):
        rgba_h = np.array(Image.open(height_path).convert("RGBA"))
        foot, mask = decode_height_rgba(rgba_h)
        tex = np.array(Image.open(tex_path).convert("RGB"))
        if lift_px is not None:
            self.m_lift = float(lift_px)
            self.m_lit.m_lift = self.m_lift
        sw, sh = layout.sheet_wh()
        out = np.empty((sh, sw, 4), dtype=np.uint8)
        out[:, :, 0] = MAGENTA[0]
        out[:, :, 1] = MAGENTA[1]
        out[:, :, 2] = MAGENTA[2]
        out[:, :, 3] = 255
        for row in range(layout.m_rows):
            for col in range(layout.m_cols):
                ox, oy = layout.cell_origin(row, col)
                ch, cw = layout.m_ch, layout.m_cw
                fh = foot[oy:oy + ch, ox:ox + cw]
                fm = mask[oy:oy + ch, ox:ox + cw]
                if fh.shape[0] < ch or fh.shape[1] < cw:
                    continue
                fsh = None
                if use_face:
                    pad = layout.m_pad
                    th, tw = layout.m_th, layout.m_cw
                    h = np.zeros((th, tw), dtype=np.float64)
                    m = np.zeros((th, tw), dtype=np.uint8)
                    y1 = min(fh.shape[0], pad + th)
                    x1 = min(fh.shape[1], tw)
                    if y1 > pad and x1 > 0:
                        on = fm[pad:y1, :x1] > 0
                        h[:y1 - pad, :x1][on] = fh[pad:y1, :x1][on]
                        m[:y1 - pad, :x1][on] = 255
                    fsh = self.m_lit.foot_shade(h, m)
                cell = self.from_foot_cell(fh, fm, tex, layout, fsh)
                self._blit(out, cell, ox, oy)
        ensure = os.path.dirname(out_path)
        if ensure and not os.path.isdir(ensure):
            os.makedirs(ensure)
        Image.fromarray(out, "RGBA").save(out_path)
        return out_path

    def _blit (self, dst, src, ox, oy):
        ch, cw = src.shape[0], src.shape[1]
        dh, dw = dst.shape[0], dst.shape[1]
        y0, y1 = max(0, oy), min(dh, oy + ch)
        x0, x1 = max(0, ox), min(dw, ox + cw)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        mag = is_magenta(patch)
        d = dst[y0:y1, x0:x1]
        d[~mag] = patch[~mag]

def layout_from_manifest (path):
    d = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if "==" not in line:
                continue
            k, v = line.strip().split("==", 1)
            d[k.strip()] = v.strip()
    return SheetLayout(
        cell_w=int(d.get("cell_w", 100)),
        tile_h=int(d.get("tile_h", 50)),
        pad_top=int(d.get("pad_top", 16)),
        n_rows=int(d.get("n_rows", 16)),
        n_cols=int(d.get("n_cols", 16)),
        gap_x=int(d.get("gap_x", 0)),
        diam_w=int(d.get("diam_w", d.get("cell_w", 100))),
        diam_h=int(d.get("diam_h", d.get("tile_h", 50))),
        pix_pad=int(d.get("pix_pad", 0)),
        super_n=int(d.get("super_n", 1)),
        mate_n=int(d.get("mate_n", MATE_N))), d

#================================================================================================================================#
