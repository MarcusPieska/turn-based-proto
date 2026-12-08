#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from header import UNIT_W, UNIT_H, TILE_DX, TILE_DY, GRAD_DIR, MATE_N
from common import make_mask, diam_pts, in_diam
import mate_board as mb
import grad_lib as gl
import mate_grad as mg

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

MARGIN = 24
ZOOM_MIN = 1
ZOOM_MAX = 6
HIT_EDGE = 16.0
COL_TILE = "#445566"
COL_GRID = "#dddddd"
COL_MATE = "#66ff88"
COL_OPEN = "#444444"

def _iso_xy (col, row, z=1):
    return (col - row) * TILE_DX * z, (col + row) * TILE_DY * z

def _board_size (n=MATE_N, z=1):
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

def _verts (cx, cy, tw, th):
    return (
        (cx, cy - th * 0.5),
        (cx + tw * 0.5, cy),
        (cx, cy + th * 0.5),
        (cx - tw * 0.5, cy),
    )

def _edge_mid (r, c, d, z, ox, oy):
    tw, th = UNIT_W * z, UNIT_H * z
    x, y = _iso_xy(c, r, z)
    cx, cy = ox + x, oy + y
    N, E, S, W = _verts(cx, cy, tw, th)
    if d == 0:
        a, b = N, E
    elif d == 1:
        a, b = E, S
    elif d == 2:
        a, b = S, W
    else:
        a, b = W, N
    return (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5

def _hit_edge (mx, my, n, z, ox, oy):
    best = None
    best_d = HIT_EDGE * z
    for r in range(n):
        for c in range(n):
            for d in (1, 2):
                ex, ey = _edge_mid(r, c, d, z, ox, oy)
                dist = ((mx - ex) ** 2 + (my - ey) ** 2) ** 0.5
                if dist < best_d:
                    best_d = dist
                    best = (r, c, d)
    return best

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class MateGradView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Mate Map Gradients")
        self.m_name = mb.get_active()
        self.m_board = mb.load_board(self.m_name)
        self.m_n = len(self.m_board)
        self.m_zoom = 2
        self.m_grads = None
        self.m_photos = []
        self.m_ox = 0
        self.m_oy = 0
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Board").pack(side=tk.LEFT, padx=(2, 2))
        self.m_name_v = tk.StringVar(value=self.m_name)
        self.m_dd = ttk.Combobox(
            bar, textvariable=self.m_name_v, values=mb.list_boards(), width=14, state="readonly")
        self.m_dd.pack(side=tk.LEFT, padx=2)
        self.m_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Button(bar, text="Reload Board", command=self.on_reload_board).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x2", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Reload Grads", command=self.on_reload).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Gen Grads", command=self.on_gen).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear Mates", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        body = tk.Frame(self.m_root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(left, text="Mates (click edge)  green=mate  gray=open").pack(side=tk.TOP, anchor=tk.W)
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

    def on_pick (self, _ev=None):
        name = self.m_name_v.get()
        if not name:
            return
        self.m_name = name
        self.m_board = mb.load_board(name)
        self.m_n = len(self.m_board)
        self.redraw()

    def on_reload_board (self):
        self.m_dd["values"] = mb.list_boards()
        self.m_board = mb.load_board(self.m_name)
        self.m_n = len(self.m_board)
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
        self.m_board = mb.empty_board(self.m_n)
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
            self.m_grads[gl.GRAD_WHITE] = gl.build_named(gl.GRAD_WHITE)

    def on_click (self, ev):
        hit = _hit_edge(ev.x, ev.y, self.m_n, self.m_zoom, self.m_ox, self.m_oy)
        if hit is None:
            return
        r, c, d = hit
        mb.toggle_edge(self.m_board, r, c, d, self.m_n)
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
        n = self.m_n
        order = [(col, r) for r in range(n) for col in range(n)]
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        for col, r in order:
            x, y = _iso_xy(col, r, z)
            cx, cy = ox + x, oy + y
            pts = diam_pts(cx, cy, tw, th)
            c.create_polygon(*pts, fill=COL_TILE, outline=COL_GRID, width=1)
            lab = mb.mask_lab(self.m_board[r][col])
            c.create_text(cx, cy - 6, text="%d,%d" % (r, col), fill="#ffffff")
            c.create_text(cx, cy + 10, text=lab, fill="#aaddff")
        for r in range(n):
            for col in range(n):
                for d in (1, 2):
                    ex, ey = _edge_mid(r, col, d, z, ox, oy)
                    on = mb.edge_on(self.m_board, r, col, d, n)
                    colr = COL_MATE if on else COL_OPEN
                    rad = 5 if on else 3
                    c.create_oval(ex - rad, ey - rad, ex + rad, ey + rad, fill=colr, outline="")

    def _draw_right (self):
        c = self.m_right
        c.delete("all")
        self.m_photos = []
        z = self.m_zoom
        tw, th = UNIT_W * z, UNIT_H * z
        ox, oy = self.m_ox, self.m_oy
        fields = mg.assemble_board(self.m_board, self.m_grads)
        n = self.m_n
        order = [(col, r) for r in range(n) for col in range(n)]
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
    MateGradView().run()

#================================================================================================================================#
