#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import tkinter as tk
from PIL import Image, ImageTk, ImageDraw
import numpy as np

from header import TILE_W, TILE_H, TILE_DX, TILE_DY, MAGENTA

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

TILE_N = 3
ZOOM_MIN = 1
ZOOM_MAX = 12

def _clear_key (img):
    a = np.array(img.convert("RGBA"))
    mag = ((a[:, :, 0] == MAGENTA[0]) & (a[:, :, 1] == MAGENTA[1]) &
           (a[:, :, 2] == MAGENTA[2]))
    a[mag, 3] = 0
    return Image.fromarray(a, "RGBA")

def _iso_xy (col, row):
    return (col - row) * TILE_DX, (col + row) * TILE_DY

def _cells ():
    out = []
    for row in range(TILE_N):
        for col in range(TILE_N):
            out.append((col, row, _iso_xy(col, row)))
    out.sort(key=lambda t: (t[0] + t[1], -t[0]))
    return out

def _sheet_size (iw, ih):
    cells = _cells()
    xs = [x for _, _, (x, _) in cells]
    ys = [y for _, _, (_, y) in cells]
    pad = 8
    min_x = min(xs) - iw // 2
    min_y = min(ys) - ih // 2
    max_x = max(xs) + (iw - iw // 2)
    max_y = max(ys) + (ih - ih // 2)
    cw = max(1, max_x - min_x + pad * 2)
    ch = max(1, max_y - min_y + pad * 2)
    return cw, ch, min_x, min_y, pad, cells

def _checker (w, h, s=8):
    out = Image.new("RGB", (w, h), (48, 48, 48))
    px = out.load()
    for y in range(h):
        for x in range(w):
            if ((x // s) + (y // s)) & 1:
                px[x, y] = (64, 64, 64)
    return out

def build_tile_sheet (img, grid=False):
    src = _clear_key(img)
    iw, ih = src.size
    cw, ch, min_x, min_y, pad, cells = _sheet_size(iw, ih)
    base = _checker(cw, ch).convert("RGBA")
    for col, row, (x, y) in cells:
        ox = int((x - min_x) + pad - iw // 2)
        oy = int((y - min_y) + pad - ih // 2)
        base.alpha_composite(src, (ox, oy))
    if grid:
        draw = ImageDraw.Draw(base)
        for col, row, (x, y) in cells:
            cx = int((x - min_x) + pad)
            cy = int((y - min_y) + pad)
            pts = [
                (cx, cy - TILE_H // 2),
                (cx + TILE_W // 2, cy),
                (cx, cy + TILE_H // 2),
                (cx - TILE_W // 2, cy),
            ]
            draw.polygon(pts, outline=(200, 200, 80))
    return base.convert("RGB")

#================================================================================================================================#
#=> - Popup -
#================================================================================================================================#

class TileWin:
    def __init__ (self, app, img, title="Tile Preview"):
        self.m_app = app
        self.m_img = img
        self.m_grid = False
        self.m_zoom = 1
        self.m_sheet = None
        self.m_photo = None
        self.m_win = tk.Toplevel(app.m_root)
        self.m_win.title(title)
        self.m_win.transient(app.m_root)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_b_grid = tk.Button(bar, text="Grid On", width=10, command=self.on_grid)
        self.m_b_grid.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="1:1", width=6, command=self.on_zoom_reset).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x1", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Close", command=self.m_win.destroy).pack(side=tk.RIGHT, padx=2)
        if img is None:
            tk.Label(self.m_win, text="No Tile Image").pack(padx=8, pady=8)
            return
        wrap = tk.Frame(self.m_win)
        wrap.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_can = tk.Canvas(wrap, bg="#202020", highlightthickness=1)
        self.m_sx = tk.Scrollbar(wrap, orient=tk.HORIZONTAL, command=self.m_can.xview)
        self.m_sy = tk.Scrollbar(wrap, orient=tk.VERTICAL, command=self.m_can.yview)
        self.m_can.config(xscrollcommand=self.m_sx.set, yscrollcommand=self.m_sy.set)
        self.m_sy.pack(side=tk.RIGHT, fill=tk.Y)
        self.m_sx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can.bind("<MouseWheel>", self.on_wheel)
        self.m_can.bind("<Button-4>", self.on_wheel)
        self.m_can.bind("<Button-5>", self.on_wheel)
        self.m_can.bind("<ButtonPress-1>", self.on_pan_down)
        self.m_can.bind("<B1-Motion>", self.on_pan_move)
        self.m_pan = None
        self._rebuild_sheet()
        self._redraw()

    def on_grid (self):
        self.m_grid = not self.m_grid
        self.m_b_grid.config(text="Grid Off" if self.m_grid else "Grid On")
        self._rebuild_sheet()
        self._redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self._redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self._redraw()

    def on_zoom_reset (self):
        self.m_zoom = 1
        self._redraw()

    def on_wheel (self, ev):
        if getattr(ev, "num", None) == 4 or getattr(ev, "delta", 0) > 0:
            self.on_zoom_in()
        elif getattr(ev, "num", None) == 5 or getattr(ev, "delta", 0) < 0:
            self.on_zoom_out()

    def on_pan_down (self, ev):
        self.m_can.scan_mark(ev.x, ev.y)
        self.m_pan = (ev.x, ev.y)

    def on_pan_move (self, ev):
        self.m_can.scan_dragto(ev.x, ev.y, gain=1)

    def _rebuild_sheet (self):
        if self.m_img is None:
            self.m_sheet = None
            return
        self.m_sheet = build_tile_sheet(self.m_img, self.m_grid)

    def _redraw (self):
        if self.m_sheet is None:
            return
        z = int(self.m_zoom)
        self.m_l_zoom.config(text="x%d" % z)
        w, h = self.m_sheet.size
        view = self.m_sheet if z <= 1 else self.m_sheet.resize((w * z, h * z), Image.NEAREST)
        vw, vh = view.size
        self.m_can.config(width=min(vw, 1000), height=min(vh, 700))
        self.m_can.delete("all")
        self.m_photo = ImageTk.PhotoImage(view)
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)
        self.m_can.config(scrollregion=(0, 0, vw, vh))

#================================================================================================================================#
