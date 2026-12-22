#================================================================================================================================#
#=> - Mountain tuner: lifted sprite, noise times outer mask, hill noise beside it -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os
import colorsys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
import numpy as np
from PIL import Image, ImageTk

import curve as curve_lib
import rect_noise as rn
import rect_noise_cfg as rcfg
from curve_win import CurveWin
from rect_noise_view import WeightBar, MODE_OFF, MODE_NORM, MODE_EQ, MODE_OPTS
from header import (UNIT_W, UNIT_H, TILE_DX, TILE_DY, MATE_N, OUT_ROOT, NOISE_CFG_S1, NOISE_CFG_S2, NOISE_CFG_S4, MAGENTA)
from common import make_mask

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

HILL_CFG = {1: NOISE_CFG_S1, 2: NOISE_CFG_S2, 4: NOISE_CFG_S4}
MTN_CFG = {1: "mtn-s1", 2: "mtn-s2", 4: "mtn-s4"}
SIZES = (1, 2, 4)
TEX_BASE = rn.FABRIC
TEX_FACE = os.path.join(
    "/home/w/Projects/img-content/mtn-bottom-dark1",
    "colors-mtn-bottom-dark1_palette_texture_blurred.png")
TEX_PEAK = os.path.join(
    "/home/w/Projects/img-content/mtn-top-light1",
    "colors-mtn-top-light1_palette_texture_blurred.png")
AMBIENT = 0.22
ZOOM_MAX = 6
CAN_W = 800
CAN_H = 800
JOIN = ("Mtn", "Max", "Add")
VIEWS = ("Win", "Slope")
GRAD_SETS = ("nsew", "minor-lvl1")
GRAD_PAIRS = ("NE", "NS", "NW", "ES", "EW", "SW")
FACE0 = (124, 58, 22)
BROWN_H0 = 8.0
BROWN_H1 = 46.0
WHEEL_N = 240

#================================================================================================================================#
#=> - Height, texture, lift -
#================================================================================================================================#

def modes_of (d):
    out = []
    for s in rn.SCALES:
        tag = rcfg._scale_tag(s)
        m = d.get("scale_mode_%s" % tag, MODE_OFF)
        out.append(m if m in MODE_OPTS else MODE_OFF)
    return out

def weights_of (d):
    out = []
    for s in rn.SCALES:
        tag = rcfg._scale_tag(s)
        out.append(rcfg._f(d, "weight_%s" % tag, 0.0))
    return out

def pick (layers, layers_eq, modes, weights):
    arrs, wts = [], []
    for i, mode in enumerate(modes):
        if mode == MODE_OFF:
            continue
        w = float(weights[i]) if i < len(weights) else 0.0
        if w <= 0.0:
            continue
        src = layers_eq if mode == MODE_EQ else layers
        if i >= len(src):
            continue
        arrs.append(src[i][1])
        wts.append(w)
    sm = sum(wts)
    if sm <= 1e-12:
        return [], []
    return arrs, [w / sm for w in wts]

def mtn_dir (g):
    g = int(g)
    if g == 1:
        return rn.NOISE_DIR
    return os.path.join(os.path.dirname(rn.NOISE_DIR), "rect_noise_scales-mtn-s%d" % g)

def mtn_layers (g, seed):
    g = int(g)
    size = rn.TILE * g
    freq = rn.FREQ * g
    d = mtn_dir(g)
    if g != 1:
        rn.ensure_maps_dir(d, seed, size, freq, rn.SCALES)
    lin = rn.cached_layers(seed, size, freq, rn.SCALES, False, d)
    eq = rn.cached_layers(seed, size, freq, rn.SCALES, True, d)
    return lin, eq

def noise_cell (arrs, wts, g, r, c, fixed=False):
    p = rn.gsize_params(g)
    if fixed:
        return rn.blend_noise01(
            arrs, r * g, c * g, p["w"], p["h"], MATE_N * g, wts, TILE_DX, TILE_DY)
    return rn.blend_noise01(arrs, r, c, p["w"], p["h"], rn.PERIOD, wts, p["dx"], p["dy"])

def mate_dir (g):
    return os.path.join(OUT_ROOT, "mate_grads", "s%d" % int(g))

def minor_dir (g):
    return os.path.join(OUT_ROOT, "mate_grads", "mtn", "minor-lvl1", "s%d" % int(g))

def grad_list (kind, g):
    if kind != "minor-lvl1":
        d = mate_dir(g)
        if not os.path.isdir(d):
            return []
        return sorted(f[:-4] for f in os.listdir(d) if f.endswith(".png"))
    d = minor_dir(g)
    out = []
    for pair in GRAD_PAIRS:
        pd = os.path.join(d, pair)
        if not os.path.isdir(pd):
            continue
        for f in sorted(os.listdir(pd)):
            if f.endswith(".png"):
                out.append("%s/%s" % (pair, f[:-4]))
    return out

def grad_path (kind, g, name):
    if kind != "minor-lvl1":
        return os.path.join(mate_dir(g), "%s.png" % name)
    pair, stem = name.split("/", 1)
    return os.path.join(minor_dir(g), pair, "%s.png" % stem)

def load_outer (path, w, h):
    img = Image.open(path).convert("RGBA")
    if img.size != (w, h):
        img = img.resize((w, h), Image.NEAREST)
    a = np.asarray(img)
    g = a[:, :, 0].astype(np.float64) / 255.0
    return np.where(make_mask(w, h) > 0, g, 0.0)

def remap_mask (mask, lut):
    u = np.clip(mask, 0.0, 1.0)
    n = max(1, len(lut) - 1)
    x = u * float(n)
    i0 = np.floor(x).astype(np.int32)
    i1 = np.minimum(n, i0 + 1)
    t = x - i0
    return lut[i0] * (1.0 - t) + lut[i1] * t

def band_w (g, bf, fp, t1, t2, sn=None, scut=1.0, smix=0.5):
    g = np.maximum(g, 0.0)
    bf = float(max(0.0, bf))
    fp = float(max(0.0, fp))
    if bf > fp:
        bf = fp
    t1 = max(0.0, float(t1))
    t2 = max(0.0, float(t2))
    if t1 <= 0.0:
        wb = np.where(g < bf, 1.0, 0.0)
    else:
        wb = np.clip(1.0 - (g - (bf - t1 * 0.5)) / t1, 0.0, 1.0)
    if t2 <= 0.0:
        wp = np.where(g > fp, 1.0, 0.0)
    else:
        wp = np.clip((g - (fp - t2 * 0.5)) / t2, 0.0, 1.0)
    wf = 1.0 - wb - wp
    neg = wf < 0.0
    s = wb + wp
    safe = np.where(s > 1e-8, s, 1.0)
    ok = neg & (s > 1e-8)
    wb = np.where(ok, wb / safe, wb)
    wp = np.where(ok, wp / safe, wp)
    wf = np.where(neg, 0.0, wf)
    if sn is not None:
        steep = np.asarray(sn) >= float(scut)
        take = min(1.0, max(0.0, float(smix)))
        moved = np.where(steep, wb * take, 0.0)
        wf = wf + moved
        wb = wb - moved
    return wb, wf, wp

def shade_of (h01, mask, lift, light, intensity, ambient):
    filled = rn._fill_edge_height(h01, mask, 2)
    th, tw = h01.shape
    y_scale = float(tw) / float(th) if th else 1.0
    lx, ly, lz = float(light[0]), float(light[1]), float(light[2])
    ln = (lx * lx + ly * ly + lz * lz) ** 0.5
    if ln < 1e-12:
        lx, ly, lz, ln = 1.0, 0.5, 2.0, (1.0 + 0.25 + 4.0) ** 0.5
    lx, ly, lz = lx / ln, ly / ln, lz / ln
    zx = np.zeros_like(filled)
    zy = np.zeros_like(filled)
    if tw > 2:
        zx[:, 1:-1] = (filled[:, 2:] - filled[:, :-2]) * 0.5 * float(lift)
    if th > 2:
        zy[1:-1, :] = (filled[2:, :] - filled[:-2, :]) * 0.5 * float(lift)
    nx = -zx * y_scale
    ny = -zy
    nz = np.full_like(filled, y_scale)
    nn = np.maximum(np.sqrt(nx * nx + ny * ny + nz * nz), 1e-12)
    nd = np.maximum(0.0, (nx * lx + ny * ly + nz * lz) / nn)
    flat = float(intensity) * (lz if lz > 1e-6 else 1e-6)
    lit = float(ambient) + (1.0 - float(ambient)) * ((float(intensity) * nd) / flat)
    lit = np.clip(lit, 0.0, 1.0)
    lit[np.asarray(mask) == 0] = 0.0
    return lit

def sample_tex (tex, r, c, w, h):
    th, tw = tex.shape[0], tex.shape[1]
    yy, xx = np.mgrid[0:h, 0:w]
    g = w / float(UNIT_W)
    ox = xx + 0.5 - w * 0.5
    oy = yy + 0.5 - h * 0.5
    ix = (c - r) * (TILE_DX * g) + ox
    iy = (c + r) * (TILE_DY * g) + oy
    bx = 0.5 * (ix / float(TILE_DX) + iy / float(TILE_DY))
    by = 0.5 * (iy / float(TILE_DY) - ix / float(TILE_DX))
    sx = np.floor(bx * UNIT_W).astype(np.int32) % tw
    sy = np.floor(by * UNIT_H).astype(np.int32) % th
    return tex[sy, sx]

def _span (out, zbuf, rgb, top_z, x, y0, y1, a, b, oh):
    ys = np.arange(y0 + 1, y1, dtype=np.int32)
    ys = ys[(ys >= 0) & (ys < oh)]
    if ys.size == 0:
        return
    t = (ys.astype(np.float64) - float(y0)) / float(y1 - y0)
    za, zb = float(top_z[a, x]), float(top_z[b, x])
    h = za + (zb - za) * t
    take = h >= zbuf[ys, x]
    if not np.any(take):
        return
    ys, t, h = ys[take], t[take], h[take]
    zbuf[ys, x] = h
    ca = rgb[a, x].astype(np.float64)
    cb = rgb[b, x].astype(np.float64)
    c = ca + (cb - ca) * t[:, None]
    out[ys, x, :3] = np.clip(np.rint(c), 0, 255).astype(np.uint8)
    out[ys, x, 3] = 255

def lift_rgba (rgb, h01, mask, lift):
    th, tw = h01.shape
    hd = int(np.ceil(float(lift))) + 2
    if hd < 2:
        hd = 2
    oh = th + hd
    on = np.asarray(mask) > 0
    out = np.zeros((oh, tw, 4), np.uint8)
    if not np.any(on):
        return out
    top_y = np.full((th, tw), -1, np.int32)
    li = np.rint(np.clip(h01, 0.0, 1.0) * float(lift)).astype(np.int32)
    yy, xx = np.nonzero(on)
    top_y[yy, xx] = hd + yy - li[yy, xx]
    top_z = np.where(on, h01, 0.0)
    zbuf = np.full((oh, tw), -1.0)
    sy = top_y[yy, xx]
    order = np.argsort(h01[yy, xx], kind="mergesort")
    sy, xs, ys = sy[order], xx[order], yy[order]
    ok = (sy >= 0) & (sy < oh)
    out[sy[ok], xs[ok], :3] = rgb[ys[ok], xs[ok]]
    out[sy[ok], xs[ok], 3] = 255
    zbuf[sy[ok], xs[ok]] = h01[ys[ok], xs[ok]]
    for x in range(tw):
        prev = -1
        for yf in range(th):
            if not on[yf, x]:
                continue
            if prev < 0 or yf != prev + 1:
                prev = yf
                continue
            y0, y1 = int(top_y[prev, x]), int(top_y[yf, x])
            a, b = prev, yf
            if y1 < y0:
                y0, y1 = y1, y0
                a, b = yf, prev
            if y1 - y0 > 1:
                _span(out, zbuf, rgb, top_z, x, y0, y1, a, b, oh)
            prev = yf
    return out

def slope_of (h01, lift, mask):
    on = np.asarray(mask) > 0
    filled = rn._fill_edge_height(np.clip(h01, 0.0, 1.0), mask, 2)
    gy, gx = np.gradient(filled * float(lift))
    s = np.hypot(gx, gy)
    hi = float(np.percentile(s[on], 98)) if np.any(on) else 1.0
    if hi < 1e-6:
        hi = 1.0
    return np.clip(s / hi, 0.0, 1.0)

def face_rgb (tex, brown):
    a = tex.astype(np.float64)
    y = a.mean(axis=2, keepdims=True)
    mid = float(np.mean(y))
    if mid < 1.0:
        mid = 1.0
    return np.clip(np.array(brown, np.float64) * (y / mid), 0.0, 255.0)

def face_of (text):
    try:
        p = [int(float(x)) for x in str(text).replace(" ", "").split(",") if x != ""]
    except ValueError:
        return FACE0
    if len(p) != 3:
        return FACE0
    return tuple(max(0, min(255, v)) for v in p)

def _hsv_rgb (h, s, v):
    h6 = np.mod(h, 360.0) / 60.0
    i = np.floor(h6).astype(np.int32) % 6
    f = h6 - np.floor(h6)
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return r, g, b

def wheel_rgba (n):
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (n - 1) * 0.5
    dx, dy = xx - cx, yy - cx
    rad = np.sqrt(dx * dx + dy * dy) / max(cx, 1.0)
    ang = np.arctan2(dy, dx)
    ang = np.where(ang < 0.0, ang + 2.0 * np.pi, ang)
    h = BROWN_H0 + ang / (2.0 * np.pi) * (BROWN_H1 - BROWN_H0)
    v = 0.16 + 0.68 * np.clip(rad, 0.0, 1.0)
    r, g, b = _hsv_rgb(h, np.full(rad.shape, 0.82), v)
    rgba = np.zeros((n, n, 4), np.uint8)
    on = rad <= 1.0
    rgba[on, 0] = np.rint(np.clip(r[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 1] = np.rint(np.clip(g[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 2] = np.rint(np.clip(b[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 3] = 255
    return rgba

def wheel_pick (x, y, n):
    cx = (n - 1) * 0.5
    dx, dy = float(x) - cx, float(y) - cx
    rad = (dx * dx + dy * dy) ** 0.5 / max(cx, 1.0)
    if rad > 1.0:
        rad = 1.0
    ang = float(np.arctan2(dy, dx))
    if ang < 0.0:
        ang += 2.0 * np.pi
    h = BROWN_H0 + ang / (2.0 * np.pi) * (BROWN_H1 - BROWN_H0)
    v = 0.16 + 0.68 * rad
    r, g, b = colorsys.hsv_to_rgb(h / 360.0, 0.82, v)
    return (int(round(r * 255.0)), int(round(g * 255.0)), int(round(b * 255.0)))

def wheel_xy (rgb, n):
    h, _s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    hd = h * 360.0
    if hd < BROWN_H0:
        hd = BROWN_H0
    if hd > BROWN_H1:
        hd = BROWN_H1
    ang = (hd - BROWN_H0) / (BROWN_H1 - BROWN_H0) * 2.0 * np.pi
    rad = (v - 0.16) / 0.68
    if rad < 0.0:
        rad = 0.0
    if rad > 1.0:
        rad = 1.0
    cx = (n - 1) * 0.5
    return cx + np.cos(ang) * rad * cx, cx + np.sin(ang) * rad * cx

def hex_of (rgb):
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb)

def sprite_of (h01, mask, lift, light, intensity, texs, r, c, bf, fp, t1, t2, scut, href=0.0, brown=FACE0, smix=0.5):
    lifted = np.clip(h01, 0.0, 1.0) * float(lift)
    g = np.where(mask > 0, lifted - float(href), 0.0)
    sn = slope_of(h01, lift, mask)
    wb, wf, wp = band_w(g, bf, fp, t1, t2, sn, scut, smix)
    lit = shade_of(h01, mask, lift, light, intensity, AMBIENT)
    tb = sample_tex(texs[0], r, c, mask.shape[1], mask.shape[0])
    tf = face_rgb(sample_tex(texs[2], r, c, mask.shape[1], mask.shape[0]), brown)
    tp = np.empty_like(tb)
    tp[:] = 255
    acc = tb * wb[:, :, None] + tf * wf[:, :, None] + tp * wp[:, :, None]
    rgb = np.clip(np.rint(acc * lit[:, :, None]), 0, 255).astype(np.uint8)
    return Image.fromarray(lift_rgba(rgb, h01, mask, lift), "RGBA")

def joined (hh, mh, hlift, mlift):
    top = np.maximum(
        np.asarray(hh, np.float64) * float(hlift), np.asarray(mh, np.float64) * float(mlift))
    lift = float(hlift) if float(hlift) > float(mlift) else float(mlift)
    if lift < 1e-8:
        return top * 0.0, 0.0
    return top / lift, lift

def added (hh, mh, hlift, mlift):
    top = np.asarray(hh, np.float64) * float(hlift) + np.asarray(mh, np.float64) * float(mlift)
    lift = float(hlift) + float(mlift)
    if lift < 1e-8:
        return top * 0.0, 0.0
    return top / lift, lift

def binary (hh, mh, hz, mz, mask):
    hw = np.asarray(hh, np.float64) * float(hz)
    mw = np.asarray(mh, np.float64) * float(mz)
    on = np.asarray(mask) > 0
    hill = on & (hw >= mw)
    mtn = on & ~hill
    rgba = np.empty(hh.shape + (4,), np.uint8)
    rgba[:, :] = MAGENTA
    rgba[hill, 0] = 255
    rgba[hill, 1] = 0
    rgba[hill, 2] = 0
    rgba[hill, 3] = 255
    rgba[mtn, 0] = 0
    rgba[mtn, 1] = 0
    rgba[mtn, 2] = 255
    rgba[mtn, 3] = 255
    return Image.fromarray(rgba, "RGBA")

def slope_map (h01, lift, mask):
    on = np.asarray(mask) > 0
    t = slope_of(h01, lift, mask)
    rgba = np.empty(h01.shape + (4,), np.uint8)
    rgba[:, :] = MAGENTA
    rgba[on, 0] = np.rint(t[on] * 255.0).astype(np.uint8)
    rgba[on, 1] = 0
    rgba[on, 2] = np.rint((1.0 - t[on]) * 255.0).astype(np.uint8)
    rgba[on, 3] = 255
    return Image.fromarray(rgba, "RGBA")

def win_frac (hh, mh, hz, mz, mask):
    on = np.asarray(mask) > 0
    n = int(np.count_nonzero(on))
    if n <= 0:
        return 0.0
    wins = on & (np.asarray(hh, np.float64) * float(hz) >= np.asarray(mh, np.float64) * float(mz))
    return float(np.count_nonzero(wins)) / float(n)

def load_rgb (path, fallback):
    use = path if path and os.path.isfile(path) else fallback
    if not use or not os.path.isfile(use):
        return np.zeros((8, 8, 3), np.uint8)
    return np.asarray(Image.open(use).convert("RGB"))

def divs_of (weights, modes):
    ws = [float(weights[i]) for i, m in enumerate(modes) if m != MODE_OFF and float(weights[i]) > 0.0]
    if len(ws) <= 1:
        return []
    sm = sum(ws)
    acc = 0.0
    divs = []
    for w in ws[:-1]:
        acc += w / sm
        divs.append(acc)
    return divs

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class MtnView:
    def __init__ (self):
        self.m_g = 1
        self.m_zoom = 1
        self.m_cr = 0
        self.m_cc = 0
        self.m_root = tk.Tk()
        self.m_root.title("Mountain")
        self.m_photo_m = None
        self.m_photo_b = None
        self.m_curve_win = None
        self.m_curve = ""
        self.m_join = 0
        self.m_face = FACE0
        self.m_face_win = None
        self.m_lock = False
        self.m_view = 0
        self.m_pan = [0, 0]
        self.m_drag = None
        self.m_gready = False
        self._ui()
        self._load_size()

    def _ui (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_bsize = tk.Button(bar, text="s1", width=6, command=self.on_size)
        self.m_bsize.pack(side=tk.LEFT, padx=2)
        tk.Label(bar, text="Grad").pack(side=tk.LEFT, padx=(8, 2))
        self.m_gset = tk.StringVar(value="nsew")
        self.m_gset_dd = ttk.Combobox(
            bar, textvariable=self.m_gset, values=GRAD_SETS, width=12, state="readonly")
        self.m_gset_dd.pack(side=tk.LEFT, padx=2)
        self.m_gset_dd.bind("<<ComboboxSelected>>", self.on_gset)
        self.m_gname = tk.StringVar(value="00_nsew")
        self.m_gname_dd = ttk.Combobox(bar, textvariable=self.m_gname, width=14, state="readonly")
        self.m_gname_dd.pack(side=tk.LEFT, padx=2)
        self.m_gname_dd.bind("<<ComboboxSelected>>", self.on_gname)
        tk.Button(bar, text="Cell -", width=8, command=lambda: self.on_cell(-1)).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Cell +", width=8, command=lambda: self.on_cell(1)).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Line", width=8, command=self.on_curve).pack(side=tk.LEFT, padx=(8, 2))
        self.m_lcurve = tk.Label(bar, text="", width=14)
        self.m_lcurve.pack(side=tk.LEFT, padx=2)
        tk.Label(bar, text="Z").pack(side=tk.LEFT, padx=(8, 2))
        self.m_z = tk.DoubleVar(value=0.06)
        self.m_zs = tk.Scale(
            bar, from_=0.02, to=0.5, resolution=0.01, orient=tk.HORIZONTAL, length=120,
            showvalue=0, variable=self.m_z, command=self.on_z_slide)
        self.m_zs.pack(side=tk.LEFT)
        self.m_zs.bind("<ButtonRelease-1>", self.on_slide_done)
        self.m_lz = tk.Label(bar, text="0.06", width=5)
        self.m_lz.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Save Cfg", command=self.on_save).pack(side=tk.LEFT, padx=8)
        self.m_lcfg = tk.Label(bar, text="", width=12)
        self.m_lcfg.pack(side=tk.LEFT, padx=2)
        self.m_bjoin = tk.Button(bar, text=JOIN[0], width=6, command=self.on_join)
        self.m_bjoin.pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_lzoom = tk.Label(bar, text="x1", width=4)
        self.m_lzoom.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        cuts = tk.Frame(self.m_root)
        cuts.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(0, 2))
        self.m_bf, self.m_lbf, self.m_sbf = self._cut(cuts, "Base", 90, 720)
        self.m_tbf, self.m_ltbf, _sb = self._cut(cuts, "Blend", 28, 200)
        self.m_fp, self.m_lfp, self.m_sfp = self._cut(cuts, "Peak", 180, 720)
        self.m_tfp, self.m_ltfp, _sp = self._cut(cuts, "Blend", 28, 200)
        self.m_sl, self.m_lsl, _ss = self._cut(cuts, "Slope", 50, 100)
        self.m_mx, self.m_lmx, _sm = self._cut(cuts, "Mix", 50, 100)
        self.m_bface = tk.Button(cuts, text="Face", width=6, command=self.on_face)
        self.m_bface.pack(side=tk.LEFT, padx=(6, 2))
        self._face_swatch()
        sbar = tk.Frame(self.m_root)
        sbar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(0, 2))
        tk.Label(sbar, text="Scales").pack(side=tk.LEFT, padx=(2, 6))
        self.m_mode = []
        self.m_mbtn = []
        for i, s in enumerate(rn.SCALES):
            var = tk.StringVar(value=MODE_NORM)
            self.m_mode.append(var)
            cell = tk.Frame(sbar)
            cell.pack(side=tk.LEFT, padx=3)
            tk.Label(cell, text="%.1f" % s).pack(side=tk.LEFT)
            btn = tk.Button(cell, text=MODE_NORM, width=7, command=lambda k=i: self.on_mode(k))
            btn.pack(side=tk.LEFT)
            self.m_mbtn.append(btn)
        tk.Button(sbar, text="Update Weights", command=self.on_weights).pack(side=tk.LEFT, padx=8)
        wrow = tk.Frame(self.m_root)
        wrow.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(0, 4))
        self.m_wbar = WeightBar(wrow)
        self.m_wbar.pack(side=tk.TOP, fill=tk.X, expand=True)
        body = tk.Frame(self.m_root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_lm, self.m_cm = self._pane(body, True)
        self.m_lb, self.m_cb = self._pane(body, False)
        for can in (self.m_cm, self.m_cb):
            can.bind("<MouseWheel>", self.on_wheel)
            can.bind("<Button-4>", self.on_wheel)
            can.bind("<Button-5>", self.on_wheel)

    def _pane (self, parent, drag):
        wrap = tk.Frame(parent)
        wrap.pack(side=tk.LEFT, padx=(0, 8), anchor=tk.N)
        lab = tk.Label(wrap, text="", anchor=tk.W)
        lab.pack(side=tk.TOP, anchor=tk.W)
        can = tk.Canvas(
            wrap, bg="#202020", highlightthickness=1, width=CAN_W, height=CAN_H)
        can.pack(side=tk.TOP)
        can.m_item = None
        if drag:
            can.bind("<ButtonPress-1>", self.on_press)
            can.bind("<B1-Motion>", self.on_drag)
            can.bind("<ButtonRelease-1>", self.on_release)
        else:
            can.bind("<Button-1>", self.on_view)
        return lab, can

    def _cut (self, parent, lab, val, top=255):
        fr = tk.Frame(parent)
        fr.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(fr, text=lab).pack(side=tk.LEFT, padx=(6, 2))
        var = tk.DoubleVar(value=val)
        sc = tk.Scale(
            fr, from_=0, to=top, resolution=1, orient=tk.HORIZONTAL,
            showvalue=0, variable=var, command=lambda _v: self._on_cut())
        sc.pack(side=tk.LEFT, fill=tk.X, expand=True)
        sc.bind("<ButtonRelease-1>", self.on_slide_done)
        lb = tk.Label(fr, text=str(val), width=4)
        lb.pack(side=tk.LEFT, padx=2)
        return var, lb, sc

    def _on_cut (self):
        if self.m_lock or not hasattr(self, "m_sl"):
            return
        self._order()
        self._cut_lab()

    def _order (self):
        self.m_lock = True
        bf = float(self.m_bf.get())
        fp = float(self.m_fp.get())
        if bf > fp:
            self.m_bf.set(fp)
            bf = fp
        self.m_sbf.config(to=max(fp, 1.0))
        self.m_sfp.config(from_=min(bf, 719.0))
        self.m_lock = False

    def _cut_lab (self):
        self.m_lbf.config(text="%d" % int(self.m_bf.get()))
        self.m_ltbf.config(text="%d" % int(self.m_tbf.get()))
        self.m_lfp.config(text="%d" % int(self.m_fp.get()))
        self.m_ltfp.config(text="%d" % int(self.m_tfp.get()))
        self.m_lsl.config(text="%d" % int(self.m_sl.get()))
        if hasattr(self, "m_lmx"):
            self.m_lmx.config(text="%d" % int(self.m_mx.get()))

    def _hill (self):
        d, _p = rcfg.load_named(HILL_CFG[self.m_g])
        rcfg.apply_module(d)
        return d

    def _noise_dir (self, d):
        if self.m_g == 2:
            return d.get("noise_dir_s2", rn.NOISE_DIR_S2), rcfg._i(d, "noise_set_2_seed", 1)
        if self.m_g == 4:
            return d.get("noise_dir_s4", rn.NOISE_DIR_S4), rcfg._i(d, "noise_set_4_seed", 2)
        return d.get("noise_dir", rn.NOISE_DIR), rcfg._i(d, "noise_set_1_seed", 0)

    def _load_size (self):
        hill = self._hill()
        self.m_hz = rcfg._f(hill, "z_scale", 0.06)
        self.m_hmode = modes_of(hill)
        self.m_hwt = weights_of(hill)
        self.m_light = rn.DEF_LIGHT_DIR
        self.m_inten = float(rn.LIGHT_INTENSITY)
        p = rn.gsize_params(self.m_g)
        self.m_curve = hill.get("curve") or curve_lib.get_active()
        self.m_mask = make_mask(p["w"], p["h"])
        nd, seed = self._noise_dir(hill)
        self.m_layers = rn.cached_layers(seed, rn.TILE, rn.FREQ, rn.SCALES, False, nd)
        self.m_layers_eq = rn.cached_layers(seed, rn.TILE, rn.FREQ, rn.SCALES, True, nd)
        self.m_mlayers, self.m_mlayers_eq = mtn_layers(self.m_g, seed)
        name = MTN_CFG[self.m_g]
        path = rcfg.cfg_path(name)
        if os.path.isfile(path):
            mtn, _p = rcfg.load_named(name)
        else:
            mtn = dict(hill)
            mtn["z_bf"] = "90"
            mtn["z_fp"] = "180"
            mtn["z_tbf"] = "28"
            mtn["z_tfp"] = "28"
            mtn["z_sl"] = "50"
            mtn["z_mx"] = "50"
            mtn["tex_base"] = TEX_BASE
            mtn["tex_face"] = TEX_FACE
            mtn["tex_peak"] = TEX_PEAK
        self.m_cfg = mtn
        self.m_name = name
        if not self.m_gready:
            if mtn.get("grad_set") in GRAD_SETS:
                self.m_gset.set(mtn.get("grad_set"))
            if mtn.get("grad"):
                self.m_gname.set(mtn.get("grad"))
            self.m_gready = True
        self.m_curve = mtn.get("curve") or self.m_curve
        self._glist()
        self._gapply()
        self.m_lcurve.config(text=self.m_curve)
        self.m_weights = weights_of(mtn)
        modes = modes_of(mtn)
        if not any(m != MODE_OFF for m in modes):
            modes = list(self.m_hmode)
            self.m_weights = list(self.m_hwt)
        for i, m in enumerate(modes):
            self.m_mode[i].set(m)
            self.m_mbtn[i].config(text=m)
        self.m_z.set(rcfg._f(mtn, "z_scale", self.m_hz))
        self.m_lz.config(text="%.2f" % float(self.m_z.get()))
        self.m_bf.set(rcfg._f(mtn, "z_bf", 90))
        self.m_fp.set(rcfg._f(mtn, "z_fp", 180))
        self.m_tbf.set(rcfg._f(mtn, "z_tbf", 28))
        self.m_tfp.set(rcfg._f(mtn, "z_tfp", 28))
        self.m_sl.set(rcfg._f(mtn, "z_sl", 50))
        self.m_mx.set(rcfg._f(mtn, "z_mx", 50))
        self.m_face = wheel_pick(*wheel_xy(face_of(mtn.get("face_rgb", "")), WHEEL_N), WHEEL_N)
        self._face_swatch()
        self._order()
        self._cut_lab()
        self.m_paths = (
            mtn.get("tex_base", TEX_BASE),
            mtn.get("tex_face", TEX_FACE),
            mtn.get("tex_peak", TEX_PEAK))
        self.m_rgb = (
            load_rgb(self.m_paths[0], TEX_BASE),
            load_rgb(self.m_paths[1], TEX_FACE),
            load_rgb(self.m_paths[2], TEX_PEAK))
        self.m_lcfg.config(text=name)
        self.m_bsize.config(text="s%d" % self.m_g)
        self.m_root.title("Mountain  [%s]" % name)
        self.m_cr, self.m_cc = 0, 0
        self._sync_bar(True)
        self.redraw()

    def _enabled (self):
        out = []
        for i, var in enumerate(self.m_mode):
            if var.get() != MODE_OFF:
                out.append((i, rn.SCALES[i], var.get()))
        return out

    def _sync_bar (self, init):
        en = self._enabled()
        if not en:
            en = [(0, 1.0, MODE_NORM)]
        labs = []
        for _i, s, mode in en:
            mark = "e" if mode == MODE_EQ else ("n" if mode == MODE_NORM else "")
            labs.append("%.1f%s" % (s, mark))
        self.m_wbar.set_segments(len(labs), labs)
        if init:
            divs = rcfg._csv_f(self.m_cfg.get("weight_divs", ""))
            if len(divs) != max(0, len(labs) - 1):
                divs = divs_of(self.m_weights, [v.get() for v in self.m_mode])
            if len(divs) == max(0, self.m_wbar.m_n - 1):
                self.m_wbar.m_divs = divs
                self.m_wbar.redraw()

    def _pair (self):
        ha, hw = pick(self.m_layers, self.m_layers_eq, self.m_hmode, self.m_hwt)
        ma, mw = pick(self.m_mlayers, self.m_mlayers_eq, [v.get() for v in self.m_mode], self.m_weights)
        diam = self.m_mask > 0
        hh = np.where(diam, noise_cell(ha, hw, self.m_g, self.m_cr, self.m_cc), 0.0)
        raw = noise_cell(ma, mw, self.m_g, self.m_cr, self.m_cc, True)
        mh = np.where(diam, raw * self.m_outer, 0.0)
        return hh, mh

    def _lift_px (self, z):
        return float(z) * float(self.m_g) * float(rn.Z_REF_W) * float(rn.Z_MESH_Z_MULT)

    def _show (self, can, attr, img):
        z = int(self.m_zoom)
        w, h = img.size
        view = img if z <= 1 else img.resize((w * z, h * z), Image.NEAREST)
        can.delete("all")
        photo = ImageTk.PhotoImage(view)
        setattr(self, attr, photo)
        px, py = self.m_pan
        can.m_item = can.create_image(px, py, image=photo, anchor=tk.NW)
        can.config(width=CAN_W, height=CAN_H)

    def on_press (self, ev):
        self.m_drag = (ev.x, ev.y, self.m_pan[0], self.m_pan[1])

    def on_drag (self, ev):
        if self.m_drag is None:
            return
        x0, y0, px, py = self.m_drag
        nx, ny = px + ev.x - x0, py + ev.y - y0
        self.m_pan[0] = nx
        self.m_pan[1] = ny
        for can in (self.m_cm, self.m_cb):
            if can.m_item is not None:
                can.coords(can.m_item, nx, ny)

    def on_release (self, _ev):
        self.m_drag = None

    def on_view (self, _ev):
        self.m_view = (self.m_view + 1) % len(VIEWS)
        self.redraw()

    def redraw (self):
        hh, mh = self._pair()
        if hh is None:
            return
        lift = self._lift_px(self.m_z.get())
        h = mh
        hl = self._lift_px(self.m_hz)
        if self.m_join == 1:
            h, lift = joined(hh, mh, hl, lift)
        elif self.m_join == 2:
            h, lift = added(hh, mh, hl, lift)
        href = 0.0 if self.m_join == 0 else float(np.max(np.asarray(hh, np.float64) * hl))
        spr = sprite_of(
            h, self.m_mask, lift, self.m_light, self.m_inten, self.m_rgb,
            self.m_cr, self.m_cc, self.m_bf.get(), self.m_fp.get(),
            self.m_tbf.get(), self.m_tfp.get(), float(self.m_sl.get()) / 100.0,
            href, self.m_face, float(self.m_mx.get()) / 100.0)
        if self.m_view == 0:
            right = binary(hh, mh, self.m_hz, float(self.m_z.get()), self.m_mask)
            frac = win_frac(hh, mh, self.m_hz, float(self.m_z.get()), self.m_mask)
            rtxt = "red hill   blue mountain   hill wins %.0f%%" % (100.0 * frac)
        else:
            right = slope_map(h, lift, self.m_mask)
            rtxt = "blue flat   red steep"
        self.m_lzoom.config(text="x%d" % int(self.m_zoom))
        kind = JOIN[self.m_join].lower()
        self.m_lm.config(
            text="s%d  cell %d,%d  z-lift %.0f px  %s" % (self.m_g, self.m_cr, self.m_cc, lift, kind))
        self.m_lb.config(text=rtxt)
        self._show(self.m_cm, "m_photo_m", spr)
        self._show(self.m_cb, "m_photo_b", right)

    def _face_swatch (self):
        hx = hex_of(self.m_face)
        fg = "#111111" if sum(self.m_face) > 420 else "#f2f2f2"
        self.m_bface.config(bg=hx, activebackground=hx, fg=fg)

    def _face_mark (self):
        x, y = wheel_xy(self.m_face, WHEEL_N)
        self.m_face_can.coords(self.m_face_dot, x - 6, y - 6, x + 6, y + 6)

    def on_face (self):
        if self.m_face_win is not None:
            try:
                if self.m_face_win.winfo_exists():
                    self.m_face_win.lift()
                    return
            except Exception:
                pass
        win = tk.Toplevel(self.m_root)
        win.title("Face")
        win.resizable(False, False)
        self.m_face_win = win
        rgba = wheel_rgba(WHEEL_N)
        self.m_face_photo = ImageTk.PhotoImage(Image.fromarray(rgba, "RGBA"))
        can = tk.Canvas(win, width=WHEEL_N, height=WHEEL_N, highlightthickness=0, bg="#202020")
        can.pack()
        can.create_image(0, 0, image=self.m_face_photo, anchor=tk.NW)
        self.m_face_can = can
        self.m_face_dot = can.create_oval(0, 0, 0, 0, outline="white", width=2)
        self._face_mark()
        can.bind("<Button-1>", self.on_face_at)
        can.bind("<B1-Motion>", self.on_face_at)
        can.bind("<ButtonRelease-1>", self.on_face_done)
        win.protocol("WM_DELETE_WINDOW", self.on_face_close)

    def on_face_at (self, ev):
        self.m_face = wheel_pick(ev.x, ev.y, WHEEL_N)
        self._face_mark()
        self._face_swatch()

    def on_face_done (self, _ev):
        self.redraw()

    def on_face_close (self):
        if self.m_face_win is not None:
            self.m_face_win.destroy()
        self.m_face_win = None
        self.redraw()

    def on_join (self):
        self.m_join = (self.m_join + 1) % len(JOIN)
        self.m_bjoin.config(text=JOIN[self.m_join])
        self.redraw()

    def _glist (self):
        names = grad_list(self.m_gset.get(), self.m_g)
        self.m_gname_dd["values"] = names
        cur = self.m_gname.get()
        if cur in names:
            return
        stem = cur.split("/")[-1]
        for n in names:
            if n == stem or n.endswith("/" + stem):
                self.m_gname.set(n)
                return
        if names:
            self.m_gname.set(names[0])

    def _gapply (self):
        p = rn.gsize_params(self.m_g)
        path = grad_path(self.m_gset.get(), self.m_g, self.m_gname.get())
        if not os.path.isfile(path):
            path = grad_path("nsew", self.m_g, "00_nsew")
        self.m_raw = load_outer(path, p["w"], p["h"])
        lut = rn.bake_curve_lut(curve_lib.load_line(self.m_curve))
        self.m_outer = remap_mask(self.m_raw, lut)

    def on_gset (self, _ev=None):
        self._glist()
        self._gapply()
        self.redraw()

    def on_gname (self, _ev=None):
        self._gapply()
        self.redraw()

    def on_curve (self):
        if self.m_curve_win is not None:
            try:
                if self.m_curve_win.m_win.winfo_exists():
                    self.m_curve_win.m_win.lift()
                    return
            except Exception:
                pass
        self.m_curve_win = CurveWin(self, self.m_curve, self.on_curve_done, title="Mating Mask Line")

    def on_curve_done (self, name):
        self.m_curve = name
        self.m_lcurve.config(text=name)
        self.m_outer = remap_mask(self.m_raw, rn.bake_curve_lut(curve_lib.load_line(name)))
        self.redraw()

    def on_size (self):
        self.m_g = SIZES[(SIZES.index(self.m_g) + 1) % len(SIZES)]
        self._load_size()

    def on_cell (self, step):
        n = rn.gsize_params(self.m_g)["n"]
        i = (self.m_cr * n + self.m_cc + int(step)) % (n * n)
        self.m_cr = i // n
        self.m_cc = i % n
        self.redraw()

    def on_z_slide (self, _v=None):
        self.m_lz.config(text="%.2f" % float(self.m_z.get()))

    def on_slide_done (self, _ev=None):
        self._cut_lab()
        self.m_lz.config(text="%.2f" % float(self.m_z.get()))
        self.redraw()

    def on_mode (self, i):
        cur = self.m_mode[i].get()
        nxt = MODE_OPTS[(MODE_OPTS.index(cur) + 1) % len(MODE_OPTS)]
        if nxt == MODE_OFF:
            others = [self.m_mode[j].get() != MODE_OFF for j in range(len(self.m_mode)) if j != i]
            if not any(others):
                messagebox.showwarning("Scales", "Keep at least one scale on.", parent=self.m_root)
                return
        self.m_mode[i].set(nxt)
        self.m_mbtn[i].config(text=nxt)
        self._sync_bar(False)

    def on_weights (self):
        en = self._enabled()
        if not en:
            return
        local = rn.weights_from_dividers(self.m_wbar.get_divs(), len(en))
        full = [0.0] * len(rn.SCALES)
        for (i, _s, _m), w in zip(en, local):
            full[i] = w
        self.m_weights = full
        self.redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > 1:
            self.m_zoom -= 1
            self.redraw()

    def on_wheel (self, ev):
        if getattr(ev, "num", None) == 4 or getattr(ev, "delta", 0) > 0:
            self.on_zoom_in()
        elif getattr(ev, "num", None) == 5 or getattr(ev, "delta", 0) < 0:
            self.on_zoom_out()

    def collect (self):
        d = rcfg.default_cfg()
        d.update(self.m_cfg)
        d["kind"] = "mtn"
        d["gsize"] = str(self.m_g)
        d["hill_cfg"] = HILL_CFG[self.m_g]
        d["curve"] = self.m_curve
        d["grad_set"] = self.m_gset.get()
        d["grad"] = self.m_gname.get()
        d["z_scale"] = "%.10g" % float(self.m_z.get())
        d["z_bf"] = "%d" % int(self.m_bf.get())
        d["z_fp"] = "%d" % int(self.m_fp.get())
        d["z_tbf"] = "%d" % int(self.m_tbf.get())
        d["z_tfp"] = "%d" % int(self.m_tfp.get())
        d["z_sl"] = "%d" % int(self.m_sl.get())
        d["z_mx"] = "%d" % int(self.m_mx.get())
        d["face_rgb"] = "%d,%d,%d" % self.m_face
        d["tex_base"] = self.m_paths[0]
        d["tex_face"] = self.m_paths[1]
        d["tex_peak"] = self.m_paths[2]
        d["zoom"] = str(int(self.m_zoom))
        for i, s in enumerate(rn.SCALES):
            tag = rcfg._scale_tag(s)
            d["scale_mode_%s" % tag] = self.m_mode[i].get()
            w = self.m_weights[i] if i < len(self.m_weights) else 0.0
            d["weight_%s" % tag] = "%.10g" % float(w)
        d["weight_divs"] = ",".join("%.10g" % u for u in self.m_wbar.get_divs())
        return d

    def on_save (self):
        name = simpledialog.askstring(
            "Save Cfg", "Config name:", initialvalue=self.m_name, parent=self.m_root)
        if not name:
            return
        path = rcfg.save_named(name, self.collect())
        self.m_name = os.path.splitext(os.path.basename(path))[0]
        self.m_cfg = rcfg.read_cfg(path)
        self.m_lcfg.config(text=self.m_name)
        self.m_root.title("Mountain  [%s]" % self.m_name)
        messagebox.showinfo("Save Cfg", "Wrote\n%s" % path, parent=self.m_root)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    MtnView().run()
