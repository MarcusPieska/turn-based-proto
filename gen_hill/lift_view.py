#================================================================================================================================#
#=> - Projected sheet board: one size, click a super to toggle -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
import numpy as np
from PIL import Image, ImageDraw, ImageTk

from header import OUT_ROOT
from container_view import (
    BG, COL_UNIT, COL_ON, COL_OFF, CAN_W, CAN_H, ZOOM_MIN, ZOOM_MAX, DRAG_MIN,
    N_SUPER, SIZES, DX, DY, CW,
    unit_xy, super_xy, mask_of, nbr_bits, hit_super, load_board, blit, spr_of, px_ring)

#================================================================================================================================#
#=> - Sheet and paint -
#================================================================================================================================#

def lift_dir (g):
    return os.path.join(OUT_ROOT, "sprite_lift", "s%d" % int(g))

def read_cfg (path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" not in line:
                continue
            k, v = line.split("==", 1)
            d[k] = v
    return d

def load_project (g):
    d = lift_dir(g)
    cfg = read_cfg(os.path.join(d, "sheet.cfg"))
    img = np.array(Image.open(os.path.join(d, "sheet_project.png")).convert("RGBA"))
    bord = np.array(Image.open(os.path.join(d, "sheet_border.png")).convert("RGBA"))
    return img, bord, cfg

def over (dst, src, ox, oy):
    ch, cw = src.shape[0], src.shape[1]
    dh, dw = dst.shape[0], dst.shape[1]
    y0, y1 = max(0, oy), min(dh, oy + ch)
    x0, x1 = max(0, ox), min(dw, ox + cw)
    if y0 >= y1 or x0 >= x1:
        return
    sy0, sx0 = y0 - oy, x0 - ox
    patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    a = patch[:, :, 3].astype(np.float32) * (1.0 / 255.0)
    m = a > 0.0
    if not np.any(m):
        return
    sub = dst[y0:y1, x0:x1]
    rgb = patch[:, :, :3].astype(np.float32)
    base = sub[:, :, :3].astype(np.float32)
    mix = rgb * a[:, :, None] + base * (1.0 - a[:, :, None])
    out = sub.copy()
    out[:, :, :3] = np.clip(np.rint(mix), 0, 255).astype(np.uint8)
    out[:, :, 3] = 255
    sub[m] = out[m]

def cell_origin (cx, cy, cw, foot_h, head):
    return cx - cw // 2, cy - (head + foot_h // 2)

def bounds (n, cw, foot_h, head, oh):
    minx = miny = maxx = maxy = None
    for r in range(n):
        for c in range(n):
            cx, cy = unit_xy(r, c)
            L, T = cell_origin(cx, cy, cw, foot_h, head)
            R, B = L + cw, T + oh
            minx = L if minx is None else min(minx, L)
            miny = T if miny is None else min(miny, T)
            maxx = R if maxx is None else max(maxx, R)
            maxy = B if maxy is None else max(maxy, B)
    return minx, miny, maxx - minx, maxy - miny

def paint (sheet, cw, oh, foot_h, head, g, hills, board, z, cache, tiles, supers, border, bcache, borders):
    n = N_SUPER * g
    minx, miny, bw, bh = bounds(n, cw, foot_h, head, oh)
    dst = np.empty((bh * z, bw * z, 4), dtype=np.uint8)
    dst[:, :] = BG
    if tiles:
        im = Image.fromarray(dst, "RGBA")
        pen = ImageDraw.Draw(im)
        for r in range(n):
            for c in range(n):
                cx, cy = unit_xy(r, c)
                pen.line(px_ring(cx, cy, DX, DY, minx, miny, z), fill=COL_UNIT, width=1)
        dst = np.array(im)
    order = [(r, c) for r in range(n) for c in range(n)]
    order.sort(key=lambda t: (t[0] + t[1], -t[1]))
    nspr = 0
    for r, c in order:
        sr, sc = r // g, c // g
        if not hills[sr][sc]:
            continue
        dr, dc = r % g, c % g
        allow = int(board[sr][sc]) & 15
        row = r * n + c
        col = mask_of(g, dr, dc, allow, nbr_bits(hills, sr, sc))
        spr = spr_of(sheet, cw, oh, row, col, z, cache, True)
        cx, cy = unit_xy(r, c)
        ox, oy = cell_origin(cx, cy, cw, foot_h, head)
        blit(dst, spr, int((ox - minx) * z), int((oy - miny) * z))
        if borders and border is not None:
            bspr = spr_of(border, cw, oh, row, col, z, bcache, True)
            over(dst, bspr, int((ox - minx) * z), int((oy - miny) * z))
        nspr += 1
    if supers:
        im = Image.fromarray(dst, "RGBA")
        pen = ImageDraw.Draw(im)
        sdx, sdy = DX * g, DY * g
        for sr in range(N_SUPER):
            for sc in range(N_SUPER):
                cx, cy = super_xy(sr, sc, g)
                col = COL_ON if hills[sr][sc] else COL_OFF
                pen.line(px_ring(cx, cy, sdx, sdy, minx, miny, z), fill=col, width=2)
        dst = np.array(im)
    return dst, minx, miny, nspr

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class LiftView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Projected sheets")
        self.m_gi = 0
        self.m_z = 2
        self.m_tiles = 1
        self.m_supers = 1
        self.m_borders = 1
        self.m_hills = [[0 for _ in range(N_SUPER)] for _ in range(N_SUPER)]
        self.m_sheet = None
        self.m_cw = CW
        self.m_oh = 0
        self.m_foot = 0
        self.m_head = 0
        self.m_board = None
        self.m_border = None
        self.m_cache = {}
        self.m_bcache = {}
        self.m_view = None
        self.m_photo = None
        self.m_minx = 0
        self.m_miny = 0
        self.m_panx = 0
        self.m_pany = 0
        self.m_drag = False
        self.m_moved = False
        self.m_x0 = 0
        self.m_y0 = 0
        self.m_px = 0
        self.m_py = 0
        self._build()
        self.reload()

    def _build (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_bsize = tk.Button(bar, text="Size s1", width=10, command=self.on_size)
        self.m_bsize.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_btiles = tk.Button(bar, text="Tiles on", width=10, command=self.on_tiles)
        self.m_btiles.pack(side=tk.LEFT, padx=(8, 2))
        self.m_bsup = tk.Button(bar, text="Supers on", width=10, command=self.on_supers)
        self.m_bsup.pack(side=tk.LEFT, padx=2)
        self.m_bbord = tk.Button(bar, text="Borders on", width=12, command=self.on_borders)
        self.m_bbord.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        self.m_l = tk.Label(bar, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        tk.Label(
            self.m_root,
            text="Click a super to toggle the whole hill. One size on the board.").pack(
            side=tk.TOP, anchor=tk.W, padx=6)
        self.m_can = tk.Canvas(
            self.m_root, width=CAN_W, height=CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)

    def g (self):
        return SIZES[self.m_gi]

    def on_size (self):
        self.m_gi = (self.m_gi + 1) % len(SIZES)
        self.m_bsize.config(text="Size s%d" % self.g())
        self.m_cache = {}
        self.m_bcache = {}
        self.reload()

    def on_zoom_in (self):
        if self.m_z < ZOOM_MAX:
            self.m_z += 1
            self.redraw(True)

    def on_zoom_out (self):
        if self.m_z > ZOOM_MIN:
            self.m_z -= 1
            self.redraw(True)

    def on_tiles (self):
        self.m_tiles = 0 if self.m_tiles else 1
        self.m_btiles.config(text="Tiles on" if self.m_tiles else "Tiles off")
        self.redraw(False)

    def on_supers (self):
        self.m_supers = 0 if self.m_supers else 1
        self.m_bsup.config(text="Supers on" if self.m_supers else "Supers off")
        self.redraw(False)

    def on_borders (self):
        self.m_borders = 0 if self.m_borders else 1
        self.m_bbord.config(text="Borders on" if self.m_borders else "Borders off")
        self.redraw(False)

    def on_clear (self):
        self.m_hills = [[0 for _ in range(N_SUPER)] for _ in range(N_SUPER)]
        self.redraw(False)

    def on_press (self, ev):
        self.m_drag = True
        self.m_moved = False
        self.m_x0 = ev.x
        self.m_y0 = ev.y
        self.m_px = self.m_panx
        self.m_py = self.m_pany

    def on_drag (self, ev):
        if not self.m_drag:
            return
        dx, dy = ev.x - self.m_x0, ev.y - self.m_y0
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            self.m_moved = True
        if self.m_moved:
            self.m_panx = self.m_px + dx
            self.m_pany = self.m_py + dy
            self._show()

    def on_release (self, ev):
        if not self.m_drag:
            return
        self.m_drag = False
        if self.m_moved:
            return
        self._toggle(ev.x, ev.y)

    def _toggle (self, x, y):
        if self.m_view is None:
            return
        wx = self.m_minx + (x - self.m_panx) / float(self.m_z)
        wy = self.m_miny + (y - self.m_pany) / float(self.m_z)
        hit = hit_super(wx, wy, self.g())
        if hit is None:
            return
        sr, sc = hit
        self.m_hills[sr][sc] = 0 if self.m_hills[sr][sc] else 1
        self.redraw(False)

    def reload (self):
        g = self.g()
        try:
            sheet, bord, cfg = load_project(g)
            board = load_board(g)
        except Exception as ex:
            messagebox.showerror("Projected sheets", str(ex), parent=self.m_root)
            self.m_l.config(text=str(ex))
            return
        n = int(cfg["n"])
        cw, oh = int(cfg["cell_w"]), int(cfg["cell_h"])
        foot, head = int(cfg["foot_h"]), int(cfg["head"])
        rows, cols = int(cfg["n_rows"]), int(cfg["n_cols"])
        if n != N_SUPER * g or cw != CW or rows != n * n or cols != 16:
            messagebox.showerror(
                "Projected sheets", "s%d sheet is n=%s cell=%sx%s" % (g, n, cw, oh), parent=self.m_root)
            return
        if sheet.shape[0] != rows * oh or sheet.shape[1] != cols * cw:
            messagebox.showerror("Projected sheets", "s%d image does not match the cfg" % g, parent=self.m_root)
            return
        if bord.shape[0] != sheet.shape[0] or bord.shape[1] != sheet.shape[1]:
            messagebox.showerror("Projected sheets", "s%d border does not match the sheet" % g, parent=self.m_root)
            return
        self.m_sheet = sheet
        self.m_border = bord
        self.m_cw = cw
        self.m_oh = oh
        self.m_foot = foot
        self.m_head = head
        self.m_board = board
        self.m_cache = {}
        self.m_bcache = {}
        self.redraw(True)

    def redraw (self, recenter):
        if self.m_sheet is None or self.m_board is None:
            return
        g = self.g()
        img, minx, miny, nspr = paint(
            self.m_sheet, self.m_cw, self.m_oh, self.m_foot, self.m_head, g, self.m_hills, self.m_board,
            self.m_z, self.m_cache, self.m_tiles, self.m_supers, self.m_border, self.m_bcache, self.m_borders)
        self.m_view = img
        self.m_minx = minx
        self.m_miny = miny
        nh = sum(sum(row) for row in self.m_hills)
        self.m_l.config(text="s%d  %dx%d  hills %d/%d  sprites %d" % (
            g, N_SUPER * g, N_SUPER * g, nh, N_SUPER * N_SUPER, nspr))
        if recenter:
            self.m_panx = (CAN_W - img.shape[1]) // 2
            self.m_pany = (CAN_H - img.shape[0]) // 2
        self._show()

    def _show (self):
        if self.m_view is None:
            return
        shown = np.empty((CAN_H, CAN_W, 4), dtype=np.uint8)
        shown[:, :] = BG
        blit(shown, self.m_view, int(self.m_panx), int(self.m_pany))
        self.m_photo = ImageTk.PhotoImage(Image.fromarray(shown, "RGBA"))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    LiftView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
