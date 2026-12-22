#================================================================================================================================#
#=> - Mountain grad combiner: max a half-size nsew into a clicked quadrant -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os
import tkinter as tk
import numpy as np
from PIL import Image, ImageTk

from header import OUT_ROOT, UNIT_W, UNIT_H, MAGENTA
from common import ensure_dir, make_mask
import grad_lib as gl

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

SIZES = (1, 2, 4)
HALF = {1: 0, 2: 1, 4: 2}
QUADS = ("N", "E", "S", "W")
PAIRS = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
ZOOM_MAX = 8
PAD = 16
MTN_DIR = os.path.join(OUT_ROOT, "mate_grads", "mtn")
MINOR_DIR = os.path.join(MTN_DIR, "minor-lvl1")

#================================================================================================================================#
#=> - nsew files -
#================================================================================================================================#

def nsew_dir (g):
    return os.path.join(OUT_ROOT, "mate_grads", "s%d" % int(g))

def nsew_path (g):
    return os.path.join(nsew_dir(g), "00_nsew.png")

def nsew_size (g):
    if int(g) == 0:
        return UNIT_W // 2, UNIT_H // 2
    return UNIT_W * int(g), UNIT_H * int(g)

def _png (arr):
    h, w = arr.shape
    mask = make_mask(w, h) > 0
    g = np.clip(np.rint(np.clip(arr, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
    rgba = np.empty((h, w, 4), np.uint8)
    rgba[:, :] = MAGENTA
    rgba[mask, 0] = g[mask]
    rgba[mask, 1] = g[mask]
    rgba[mask, 2] = g[mask]
    rgba[mask, 3] = 255
    return Image.fromarray(rgba, "RGBA")

def _write_nsew (g):
    w, h = nsew_size(g)
    ensure_dir(os.path.dirname(nsew_path(g)))
    arr = gl.build_named(gl.GRAD_OUTER, w, h)
    if int(g) == 0:
        arr = arr * 0.5
    _png(arr).save(nsew_path(g))

def ensure_nsew (g):
    ensure_dir(MTN_DIR)
    path = nsew_path(g)
    if os.path.isfile(path):
        if int(g) != 0 or float(load_gray(path).max()) <= 0.75:
            return path
    _write_nsew(g)
    return path

def load_gray (path):
    a = np.asarray(Image.open(path).convert("RGBA"))
    g = a[:, :, 0].astype(np.float64) / 255.0
    h, w = g.shape
    return np.where(make_mask(w, h) > 0, g, 0.0)

def load_half (g):
    src = HALF[g]
    arr = load_gray(nsew_path(src))
    if int(src) == 0:
        return arr
    return arr * 0.5

def quad_origin (q, w, h):
    if q == 0:
        return w // 4, 0
    if q == 1:
        return w // 2, h // 4
    if q == 2:
        return w // 4, h // 2
    return 0, h // 4

def compose (base, half, on):
    out = np.array(base, copy=True)
    hh, hw = half.shape
    mask = make_mask(hw, hh) > 0
    bh, bw = out.shape
    for q in range(4):
        if not on[q]:
            continue
        x0, y0 = quad_origin(q, bw, bh)
        sub = out[y0:y0 + hh, x0:x0 + hw]
        sub[mask] = np.maximum(sub[mask], half[mask])
    return out

def bake_minor ():
    n = 0
    for g in SIZES:
        half = load_half(g)
        src = nsew_dir(g)
        names = sorted(f for f in os.listdir(src) if f.endswith(".png"))
        for a, b in PAIRS:
            on = [False, False, False, False]
            on[a] = True
            on[b] = True
            tag = QUADS[a] + QUADS[b]
            dest = os.path.join(MINOR_DIR, "s%d" % int(g), tag)
            ensure_dir(dest)
            for name in names:
                base = load_gray(os.path.join(src, name))
                _png(compose(base, half, on)).save(os.path.join(dest, name))
                n += 1
    return n

def to_rgba (arr):
    h, w = arr.shape
    mask = make_mask(w, h) > 0
    g = np.clip(np.rint(np.clip(arr, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
    rgba = np.empty((h, w, 4), np.uint8)
    rgba[:, :] = MAGENTA
    rgba[mask, 0] = g[mask]
    rgba[mask, 1] = g[mask]
    rgba[mask, 2] = g[mask]
    rgba[mask, 3] = 255
    return Image.fromarray(rgba, "RGBA")

def quad_at (x, y, w, h):
    nx = ((x + 0.5) - w * 0.5) / max(w * 0.5, 1e-6)
    ny = ((y + 0.5) - h * 0.5) / max(h * 0.5, 1e-6)
    if abs(nx) + abs(ny) > 1.0:
        return None
    return gl.diam_quad(nx, ny)

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class GradView:
    def __init__ (self):
        ensure_dir(MTN_DIR)
        for g in (0, 1, 2, 4):
            ensure_nsew(g)
        self.m_gi = 0
        self.m_zoom = 4
        self.m_on = [False, False, False, False]
        self.m_photo = None
        self.m_root = tk.Tk()
        self.m_root.title("Mountain grads")
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_bsize = tk.Button(bar, text="s1", width=6, command=self.on_size)
        self.m_bsize.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear", width=8, command=self.on_clear).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_lab = tk.Label(bar, text="", anchor=tk.W)
        self.m_lab.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        self.m_can = tk.Canvas(self.m_root, bg="#202020", highlightthickness=1)
        self.m_can.pack(side=tk.TOP, padx=4, pady=4)
        self.m_can.bind("<Button-1>", self.on_click)
        self._load()
        self.redraw()

    def _load (self):
        g = SIZES[self.m_gi]
        self.m_base = load_gray(nsew_path(g))
        self.m_half = load_half(g)
        self.m_on = [False, False, False, False]
        self.m_bsize.config(text="s%d" % g)

    def _arr (self):
        return compose(self.m_base, self.m_half, self.m_on)

    def redraw (self):
        g = SIZES[self.m_gi]
        arr = self._arr()
        h, w = arr.shape
        z = int(self.m_zoom)
        img = to_rgba(arr).resize((w * z, h * z), Image.NEAREST)
        self.m_photo = ImageTk.PhotoImage(img)
        can = self.m_can
        can.delete("all")
        can.config(width=w * z + PAD * 2, height=h * z + PAD * 2)
        can.create_image(PAD, PAD, image=self.m_photo, anchor=tk.NW)
        self._outline(w, h, z)
        marks = " ".join(QUADS[i] if self.m_on[i] else "." for i in range(4))
        half = HALF[g]
        hname = "s0" if half == 0 else "s%d" % half
        self.m_lab.config(text="s%d   half %s   %s" % (g, hname, marks))

    def _outline (self, w, h, z):
        cx, cy = PAD + w * z * 0.5, PAD + h * z * 0.5
        hw, hh = w * z * 0.5, h * z * 0.5
        pts = [cx, cy - hh, cx + hw, cy, cx, cy + hh, cx - hw, cy]
        self.m_can.create_polygon(pts, outline="#dddddd", fill="", width=1)
        self.m_can.create_line(cx - hw, cy - hh, cx + hw, cy + hh, fill="#6688aa")
        self.m_can.create_line(cx + hw, cy - hh, cx - hw, cy + hh, fill="#6688aa")

    def on_click (self, ev):
        h, w = self.m_base.shape
        x = (ev.x - PAD) / float(self.m_zoom)
        y = (ev.y - PAD) / float(self.m_zoom)
        if x < 0 or y < 0 or x >= w or y >= h:
            return
        q = quad_at(x, y, w, h)
        if q is None:
            return
        self.m_on[q] = not self.m_on[q]
        self.redraw()

    def on_size (self):
        self.m_gi = (self.m_gi + 1) % len(SIZES)
        if SIZES[self.m_gi] == 4 and self.m_zoom > 3:
            self.m_zoom = 2
        self._load()
        self.redraw()

    def on_clear (self):
        self.m_on = [False, False, False, False]
        self.redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > 1:
            self.m_zoom -= 1
            self.redraw()

#================================================================================================================================#

if __name__ == "__main__":
    GradView().m_root.mainloop()

#================================================================================================================================#
