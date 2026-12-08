#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
import numpy as np

from header import UNIT_W, UNIT_H, TILE_DX, TILE_DY, GRAD_N, MAGENTA, GRAD_DIR
from common import make_mask, diam_pts, in_diam
import grad_lib as gl

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

MARGIN = 24
ZOOM_MIN = 1
ZOOM_MAX = 6
COL_HILL = "#cc3333"
COL_FLAT = "#3366cc"
COL_GRID = "#dddddd"

def _empty_board (n=GRAD_N):
    return [[0 for _ in range(n)] for _ in range(n)]

def _iso_xy (col, row, z=1):
    return (col - row) * TILE_DX * z, (col + row) * TILE_DY * z

def _board_size (n=GRAD_N, z=1):
    xs, ys = [], []
    tw, th = UNIT_W * z, UNIT_H * z
    for r in range(n):
        for c in range(n):
            x, y = _iso_xy(c, r, z)
            xs.extend([x - tw * 0.5, x + tw * 0.5])
            ys.extend([y - th * 0.5, y + th * 0.5])
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    cw = int(max_x - min_x + MARGIN * 2)
    ch = int(max_y - min_y + MARGIN * 2)
    return cw, ch, min_x, min_y

def _origin (min_x, min_y):
    return MARGIN - min_x, MARGIN - min_y

def _arr_to_photo (arr, zw, zh):
    h, w = arr.shape
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    mask = make_mask(w, h)
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            g = int(max(0.0, min(255.0, float(arr[y, x]) * 255.0 + 0.5)))
            px[x, y] = (g, g, g, 255)
    big = img.resize((zw, zh), Image.NEAREST)
    return ImageTk.PhotoImage(big)

def _hit_tile (mx, my, n, z, ox, oy):
    tw, th = UNIT_W * z, UNIT_H * z
    best = None
    best_d = None
    for r in range(n):
        for c in range(n):
            x, y = _iso_xy(c, r, z)
            cx, cy = ox + x, oy + y
            lx = (mx - cx) + tw * 0.5
            ly = (my - cy) + th * 0.5
            if not in_diam(lx, ly, tw, th):
                continue
            d = ((mx - cx) ** 2 + (my - cy) ** 2) ** 0.5
            if best_d is None or d < best_d:
                best_d = d
                best = (r, c)
    return best

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class GradView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Hill Suppression Gradients")
        self.m_n = GRAD_N
        self.m_board = _empty_board(self.m_n)
        for r in range(1, self.m_n - 1):
            for c in range(1, self.m_n - 1):
                self.m_board[r][c] = 1
        self.m_zoom = 2
        self.m_grads = None
        self.m_photos = []
        self.m_ox = 0
        self.m_oy = 0
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x2", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Reload Grads", command=self.on_reload).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Gen Grads", command=self.on_gen).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Fill", command=self.on_fill).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        body = tk.Frame(self.m_root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(left, text="Occupancy (click)  red=hill  blue=flat").pack(side=tk.TOP, anchor=tk.W)
        self.m_left = tk.Canvas(left, bg="#1a1a1a", highlightthickness=1)
        self.m_left.pack(side=tk.TOP)
        self.m_left.bind("<ButtonPress-1>", self.on_click)
        right = tk.Frame(body)
        right.pack(side=tk.LEFT)
        tk.Label(right, text="Suppression  white=hill  black=flat").pack(side=tk.TOP, anchor=tk.W)
        self.m_right = tk.Canvas(right, bg="#1a1a1a", highlightthickness=1)
        self.m_right.pack(side=tk.TOP)
        self.on_reload()
        self.redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self.redraw()

    def on_clear (self):
        self.m_board = _empty_board(self.m_n)
        self.redraw()

    def on_fill (self):
        self.m_board = [[1 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.redraw()

    def on_gen (self):
        gl.save_all()
        self.on_reload()
        messagebox.showinfo("Grads", "Wrote gradients to\n%s" % GRAD_DIR, parent=self.m_root)

    def on_reload (self):
        try:
            self.m_grads = gl.load_all()
        except Exception as ex:
            messagebox.showwarning("Grads", "Load failed: %s\nClick Gen Grads." % ex, parent=self.m_root)
            self.m_grads = {name: gl.build_named(name) for name in gl.GRAD_ALL}

    def on_click (self, ev):
        hit = _hit_tile(ev.x, ev.y, self.m_n, self.m_zoom, self.m_ox, self.m_oy)
        if hit is None:
            return
        r, c = hit
        self.m_board[r][c] = 0 if self.m_board[r][c] else 1
        self.redraw()

    def redraw (self):
        z = int(self.m_zoom)
        self.m_l_zoom.config(text="x%d" % z)
        cw, ch, min_x, min_y = _board_size(self.m_n, z)
        self.m_ox, self.m_oy = _origin(min_x, min_y)
        self.m_left.config(width=cw, height=ch)
        self.m_right.config(width=cw, height=ch)
        self._draw_left()
        self._draw_right()

    def _draw_left (self):
        c = self.m_left
        c.delete("all")
        z = self.m_zoom
        tw, th = UNIT_W * z, UNIT_H * z
        ox, oy = self.m_ox, self.m_oy
        order = []
        for r in range(self.m_n):
            for col in range(self.m_n):
                order.append((col, r))
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        for col, r in order:
            x, y = _iso_xy(col, r, z)
            cx, cy = ox + x, oy + y
            fill = COL_HILL if self.m_board[r][col] else COL_FLAT
            pts = diam_pts(cx, cy, tw, th)
            c.create_polygon(*pts, fill=fill, outline=COL_GRID, width=1)
            c.create_text(cx, cy, text="%d,%d" % (r, col), fill="#ffffff")

    def _draw_right (self):
        c = self.m_right
        c.delete("all")
        self.m_photos = []
        z = self.m_zoom
        tw, th = UNIT_W * z, UNIT_H * z
        ox, oy = self.m_ox, self.m_oy
        fields = gl.assemble_board(self.m_board, self.m_grads)
        order = []
        for r in range(self.m_n):
            for col in range(self.m_n):
                order.append((col, r))
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        for col, r in order:
            x, y = _iso_xy(col, r, z)
            cx, cy = ox + x, oy + y
            pts = diam_pts(cx, cy, tw, th)
            c.create_polygon(*pts, fill="#000000", outline="#333333", width=1)
            photo = _arr_to_photo(fields[r][col], tw, th)
            self.m_photos.append(photo)
            c.create_image(cx, cy, image=photo)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    GradView().run()

#================================================================================================================================#
