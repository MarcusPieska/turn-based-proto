#================================================================================================================================#
#=> - Z-lift painter / shadow / face lit (C when available) -
#================================================================================================================================#

import math

import numpy as np

from header import MAGENTA, DEF_LIGHT_DIR, LIGHT_INTENSITY
import rect_noise as rn
import sprite_sheet.sprite_c as sc

RIM_OUT = 2 
RIM_KEEP = 1

#================================================================================================================================#
#=> - Diamond rim support (expand before lift; paint only keep ring) -
#================================================================================================================================#

_DIAM_NBR = (
    (-1, -1), (-1, 1), (1, -1), (1, 1),
    (-2, -1), (-2, 1), (2, -1), (2, 1))

def _dilate1_py (height, mask):
    th, tw = height.shape
    nxt_h = height.copy()
    nxt_m = mask.copy()
    for y in range(th):
        for x in range(tw):
            if mask[y, x] != 0:
                continue
            s, n = 0.0, 0
            for dy, dx in _DIAM_NBR:
                yy, xx = y + dy, x + dx
                if yy < 0 or xx < 0 or yy >= th or xx >= tw:
                    continue
                if mask[yy, xx] == 0:
                    continue
                s += float(height[yy, xx])
                n += 1
            if n > 0:
                nxt_m[y, x] = 255
                nxt_h[y, x] = s / float(n)
    return nxt_h, nxt_m

def rim_support (height, mask, steps_out=RIM_OUT, keep_steps=RIM_KEEP):
    out = sc.rim_support(height, mask, steps_out, keep_steps)
    if out is not None:
        return out
    hh = np.clip(np.asarray(height, dtype=np.float64), 0.0, 1.0).copy()
    mm = np.where(np.asarray(mask) > 0, 255, 0).astype(np.uint8)
    rings = [mm.copy()]
    for _ in range(max(0, int(steps_out))):
        hh, mm = _dilate1_py(hh, mm)
        rings.append(mm.copy())
    ks = max(0, min(int(keep_steps), len(rings) - 1))
    return hh, mm, rings[ks]

def extend_rgba (shade_foot, src_mask, dst_mask):
    out = sc.extend_rgba(shade_foot, src_mask, dst_mask, 4)
    if out is not None:
        return out
    out = np.array(shade_foot, copy=True)
    cur = np.asarray(src_mask) > 0
    dm = np.asarray(dst_mask) > 0
    th, tw = dm.shape
    for _ in range(4):
        miss = dm & ~cur
        if not np.any(miss):
            break
        nxt = cur.copy()
        for y in range(th):
            for x in range(tw):
                if not miss[y, x]:
                    continue
                for dy, dx in _DIAM_NBR:
                    yy, xx = y + dy, x + dx
                    if yy < 0 or xx < 0 or yy >= th or xx >= tw:
                        continue
                    if not cur[yy, xx]:
                        continue
                    out[y, x] = out[yy, xx]
                    nxt[y, x] = True
                    break
        cur = nxt
    return out

#================================================================================================================================#
#=> - Painter -
#================================================================================================================================#

class LiftPainter:
    def __init__ (self, lift_px=1.0):
        self.m_lift = float(lift_px)

    def lift_px (self, h):
        return int(max(0.0, float(h)) * self.m_lift + 0.5)

    def paint_map (self, height, mask, layout, shade_foot, rim=False):
        if rim:
            _h2, m2, keep = rim_support(height, mask, RIM_OUT, RIM_KEEP)
            shade_foot = extend_rgba(shade_foot, mask, m2)
            height, mask = _h2, keep
        out = sc.lift_paint(height, mask, shade_foot, layout, self.m_lift, MAGENTA)
        if out is not None:
            return out
        return self._paint_py_map(height, mask, layout, shade_foot)

    def paint (self, height, mask, layout, shade_fn):
        th, tw = height.shape
        shade = np.zeros((th, tw, 4), dtype=np.uint8)
        ys, xs = np.nonzero(mask)
        for i in range(ys.size):
            x, y = int(xs[i]), int(ys[i])
            hv = float(np.clip(height[y, x], 0.0, 1.0))
            shade[y, x] = shade_fn(x, y, hv)
        return self.paint_map(height, mask, layout, shade)

    def _paint_py_map (self, height, mask, layout, shade_foot):
        cw, ch, pad = layout.m_cw, layout.m_ch, layout.m_pad
        th, tw = int(height.shape[0]), int(height.shape[1])
        rgba = np.empty((ch, cw, 4), dtype=np.uint8)
        rgba[:, :, 0] = MAGENTA[0]
        rgba[:, :, 1] = MAGENTA[1]
        rgba[:, :, 2] = MAGENTA[2]
        rgba[:, :, 3] = 255
        zbuf = np.full((ch, cw), -1.0, dtype=np.float64)
        foot_h = np.zeros((ch, cw), dtype=np.float64)
        foot_m = np.zeros((ch, cw), dtype=np.uint8)
        top_y = np.full((th, tw), -1, dtype=np.int32)
        top_c = np.zeros((th, tw, 4), dtype=np.uint8)
        top_z = np.full((th, tw), -1.0, dtype=np.float64)
        ys, xs = np.nonzero(mask)
        if ys.size == 0:
            return rgba, foot_h, foot_m
        keep = xs < cw
        ys, xs = ys[keep], xs[keep]
        hv = np.clip(height[ys, xs].astype(np.float64), 0.0, 1.0)
        fy = pad + ys
        okf = (fy >= 0) & (fy < ch)
        foot_h[fy[okf], xs[okf]] = hv[okf]
        foot_m[fy[okf], xs[okf]] = 255
        lifts = np.maximum(np.rint(hv * self.m_lift).astype(np.int32), 0)
        sy = pad + ys - lifts
        order = np.argsort(hv)
        for i in order:
            x = int(xs[i])
            yf = int(ys[i])
            h = float(hv[i])
            y = int(sy[i])
            if y < 0 or y >= ch or x >= cw:
                continue
            col = shade_foot[yf, x]
            top_y[yf, x] = y
            top_c[yf, x] = col
            top_z[yf, x] = h
            if h < zbuf[y, x]:
                continue
            zbuf[y, x] = h
            rgba[y, x] = col
        self._gap_fill(rgba, zbuf, mask, top_y, top_c, top_z, ch, cw)
        return rgba, foot_h, foot_m

    def _gap_fill (self, rgba, zbuf, mask, top_y, top_c, top_z, ch, cw):
        th, tw = top_y.shape
        for x in range(min(tw, cw)):
            prev = -1
            for yf in range(th):
                if mask[yf, x] == 0 or top_y[yf, x] < 0:
                    continue
                if prev < 0:
                    prev = yf
                    continue
                if yf != prev + 1:
                    prev = yf
                    continue
                y0 = int(top_y[prev, x])
                y1 = int(top_y[yf, x])
                if y1 < y0:
                    y0, y1 = y1, y0
                    a, b = yf, prev
                else:
                    a, b = prev, yf
                if y1 - y0 <= 1:
                    prev = yf
                    continue
                za, zb = float(top_z[a, x]), float(top_z[b, x])
                ca, cb = top_c[a, x].astype(np.float64), top_c[b, x].astype(np.float64)
                for y in range(y0 + 1, y1):
                    t = float(y - y0) / float(y1 - y0)
                    h = za + (zb - za) * t
                    if h < zbuf[y, x]:
                        continue
                    zbuf[y, x] = h
                    col = ca + (cb - ca) * t
                    rgba[y, x, 0] = int(col[0] + 0.5)
                    rgba[y, x, 1] = int(col[1] + 0.5)
                    rgba[y, x, 2] = int(col[2] + 0.5)
                    rgba[y, x, 3] = 255
                prev = yf

#================================================================================================================================#
#=> - Footprint cast shadow -
#================================================================================================================================#

class ShadowMap:
    def __init__ (self, light_dir=None, lift_px=14.4, steps=64, sun_elev_deg=28.0):
        ld = DEF_LIGHT_DIR if light_dir is None else light_dir
        lx, ly = float(ld[0]), float(ld[1])
        self.m_steps = max(8, int(steps))
        len_xy = math.hypot(lx, ly)
        if len_xy < 1e-9:
            len_xy = 1.0
            lx, ly = 1.0, 0.0
        self.m_dx = lx / len_xy
        self.m_dy = ly / len_xy
        elev = math.radians(float(sun_elev_deg))
        self.m_dz = math.tan(elev) / max(float(lift_px), 1.0)

    def foot_shadow (self, height, mask):
        out = sc.foot_shadow(height, mask, self.m_dx, self.m_dy, self.m_dz, self.m_steps)
        if out is not None:
            return out
        return self._foot_shadow_py(height, mask)

    def _foot_shadow_py (self, height, mask):
        th, tw = height.shape
        out = np.zeros((th, tw), dtype=np.float64)
        ys, xs = np.nonzero(mask)
        hv = np.clip(height.astype(np.float64), 0.0, 1.0)
        for i in range(ys.size):
            x0, y0 = int(xs[i]), int(ys[i])
            h0 = float(hv[y0, x0])
            shadowed = 0.0
            for s in range(1, self.m_steps + 1):
                t = float(s)
                x = int(round(x0 + self.m_dx * t))
                y = int(round(y0 + self.m_dy * t))
                if x < 0 or y < 0 or x >= tw or y >= th:
                    break
                if mask[y, x] == 0:
                    continue
                if hv[y, x] >= h0 + self.m_dz * t + 1e-4:
                    shadowed = 1.0
                    break
            out[y0, x0] = shadowed
        return out

#================================================================================================================================#
#=> - Face lighting -
#================================================================================================================================#

class FaceLit:
    def __init__ (self, light_dir=None, lift_px=14.4, intensity=None, ambient=0.22):
        ld = DEF_LIGHT_DIR if light_dir is None else light_dir
        lx, ly, lz = float(ld[0]), float(ld[1]), float(ld[2])
        ln = math.sqrt(lx * lx + ly * ly + lz * lz)
        if ln < 1e-12:
            lx, ly, lz, ln = 1.0, 0.5, 2.0, math.sqrt(1.0 + 0.25 + 4.0)
        self.m_lx = lx / ln
        self.m_ly = ly / ln
        self.m_lz = lz / ln
        self.m_lift = max(float(lift_px), 1e-6)
        self.m_int = float(LIGHT_INTENSITY if intensity is None else intensity)
        self.m_amb = float(ambient)
        self.m_flat = max(1e-6, self.m_lz)

    def foot_shade (self, height, mask):
        out = sc.face_lit(
            height, mask, self.m_lift, self.m_lx, self.m_ly, self.m_lz,
            self.m_int, self.m_amb)
        if out is not None:
            return out
        return self._foot_shade_py(height, mask)

    def _foot_shade_py (self, height, mask):
        th, tw = height.shape
        y_scale = float(tw) / float(th) if th > 0 else 1.0
        filled = rn._fill_edge_height(height, mask, 2)
        zx = np.zeros((th, tw), dtype=np.float64)
        zy = np.zeros((th, tw), dtype=np.float64)
        zx[:, 1:-1] = (filled[:, 2:] - filled[:, :-2]) * 0.5 * self.m_lift
        zy[1:-1, :] = (filled[2:, :] - filled[:-2, :]) * 0.5 * self.m_lift
        nx = -zx * y_scale
        ny = -zy
        nz = y_scale
        nn = np.sqrt(nx * nx + ny * ny + nz * nz)
        nn = np.maximum(nn, 1e-12)
        nx, ny, nz = nx / nn, ny / nn, nz / nn
        ndotl = np.maximum(nx * self.m_lx + ny * self.m_ly + nz * self.m_lz, 0.0)
        raw = self.m_int * ndotl
        flat = self.m_int * self.m_flat
        rel = raw / flat
        lit = self.m_amb + (1.0 - self.m_amb) * rel
        return np.clip(lit, 0.0, 1.0)

#================================================================================================================================#
