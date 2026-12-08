#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
import numpy as np

from header import (
    UNIT_W, UNIT_H, MAGENTA, GRAD_DIR, GRAD_EXT, GRAD_ALL,
    GRAD_OUTER, GRAD_INNER, GRAD_NWSE, GRAD_NESW)
from common import in_diam, make_mask, ensure_dir

#================================================================================================================================#
#=> - Gradient -
#================================================================================================================================#

ZOOM_MIN = 1
ZOOM_MAX = 8
R_MAX = 0.5 ** 0.5

def _smooth (t):
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)

def _nxny (x, y, w, h):
    return ((x + 0.5) - w * 0.5) / max(w * 0.5, 1e-6), ((y + 0.5) - h * 0.5) / max(h * 0.5, 1e-6)

def build_ellip (w=UNIT_W, h=UNIT_H):
    out = np.zeros((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                continue
            nx, ny = _nxny(x, y, w, h)
            r = (nx * nx + ny * ny) ** 0.5
            if r >= R_MAX:
                out[y, x] = 0.0
            else:
                out[y, x] = 1.0 - _smooth(r / R_MAX)
    return out

_VERTS = ((0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0))

def build_inner_corners (w=UNIT_W, h=UNIT_H):
    out = np.ones((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                out[y, x] = 0.0
                continue
            nx, ny = _nxny(x, y, w, h)
            best = 1.0
            for vx, vy in _VERTS:
                d = ((nx - vx) ** 2 + (ny - vy) ** 2) ** 0.5
                if d >= R_MAX:
                    continue
                best = min(best, _smooth(d / R_MAX))
            out[y, x] = best
    return out

def _ridge (u):
    t = max(0.0, min(1.0, 0.5 * (1.0 + float(u))))
    return _smooth(1.0 - abs(2.0 * t - 1.0))

def build_linear_nwse (w=UNIT_W, h=UNIT_H):
    out = np.zeros((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                continue
            nx, ny = _nxny(x, y, w, h)
            out[y, x] = _ridge(nx + ny)
    return out

def build_linear_nesw (w=UNIT_W, h=UNIT_H):
    out = np.zeros((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                continue
            nx, ny = _nxny(x, y, w, h)
            out[y, x] = _ridge(nx - ny)
    return out

def to_img (arr, w=UNIT_W, h=UNIT_H):
    mask = make_mask(w, h)
    img = Image.new("RGBA", (w, h), MAGENTA)
    px = img.load()
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            g = int(max(0.0, min(255.0, arr[y, x] * 255.0 + 0.5)))
            px[x, y] = (g, g, g, 255)
    return img

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class EllipView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Gradient Sources")
        self.m_zoom = 3
        ellip = build_ellip()
        self.m_arrs = {
            GRAD_OUTER: ellip,
            GRAD_INNER: build_inner_corners(),
            GRAD_NWSE: build_linear_nwse(),
            GRAD_NESW: build_linear_nesw(),
        }
        self.m_imgs = [
            ("Outer (center ellipse)", to_img(self.m_arrs[GRAD_OUTER])),
            ("Inner (corner quarters)", to_img(self.m_arrs[GRAD_INNER])),
            ("Linear NW→SE", to_img(self.m_arrs[GRAD_NWSE])),
            ("Linear NE→SW", to_img(self.m_arrs[GRAD_NESW])),
        ]
        self.m_photos = [None] * 4
        self.m_cans = []
        self.m_labs = []
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="", width=16, anchor=tk.W)
        self.m_l_zoom.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Save", width=8, command=self.on_save).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        grid = tk.Frame(self.m_root)
        grid.pack(side=tk.TOP, padx=8, pady=8)
        for i in range(4):
            fr = tk.Frame(grid)
            fr.grid(row=i // 2, column=i % 2, padx=8, pady=8, sticky=tk.N)
            lab = tk.Label(fr, text=self.m_imgs[i][0])
            lab.pack(side=tk.TOP, anchor=tk.W)
            can = tk.Canvas(fr, bg="#303030", highlightthickness=1)
            can.pack(side=tk.TOP)
            self.m_labs.append(lab)
            self.m_cans.append(can)
        self.redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self.redraw()

    def on_save (self):
        import grad_lib as gl
        paths = gl.save_all()
        messagebox.showinfo(
            "Save", "Wrote %d gradients\n(s1 / s2 / s4)" % len(paths), parent=self.m_root)

    def _guides (self, can, pad, dw, dh):
        cx, cy = pad + dw * 0.5, pad + dh * 0.5
        rw, rh = dw * 0.5 / (2.0 ** 0.5), dh * 0.5 / (2.0 ** 0.5)
        can.create_rectangle(pad, pad, pad + dw, pad + dh, outline="#666666")
        can.create_oval(cx - rw, cy - rh, cx + rw, cy + rh, outline="#88ccee")
        can.create_line(cx, pad, cx + dw * 0.5, cy, cx, pad + dh, cx - dw * 0.5, cy, cx, pad,
                        fill="#ffcc00", width=1)

    def redraw (self):
        z = int(self.m_zoom)
        dw, dh = UNIT_W * z, UNIT_H * z
        self.m_l_zoom.config(text="x%d  (%dx%d)" % (z, dw, dh))
        pad = 12
        for i, (title, img) in enumerate(self.m_imgs):
            can = self.m_cans[i]
            view = img.resize((dw, dh), Image.NEAREST)
            self.m_photos[i] = ImageTk.PhotoImage(view)
            can.config(width=dw + pad * 2, height=dh + pad * 2)
            can.delete("all")
            can.create_image(pad, pad, image=self.m_photos[i], anchor=tk.NW)
            self._guides(can, pad, dw, dh)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    EllipView().run()

#================================================================================================================================#
