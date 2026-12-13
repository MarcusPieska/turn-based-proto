#================================================================================================================================#
#=> - Sprite container board: 4x4 supers, click to toggle a hill -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
import numpy as np
from PIL import Image, ImageDraw, ImageTk

from header import OUT_ROOT, MATE_BITS
import rect_noise_cfg as rcfg
import mate_board as mb

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

SIZES = (1, 2, 4)
CFGS = {1: "s1-tuned-v1", 2: "s2-tuned-v1", 4: "s3-tuned-v1"}
N_SUPER = 4
DX = 50
DY = 25
PAD = 12
UW = 100
UH = 50
CW = UW + 2 * PAD
CH = UH + 2 * PAD
DR = (-1, 0, 1, 0)
DC = (0, 1, 0, -1)
ZOOM_MIN = 1
ZOOM_MAX = 4
DRAG_MIN = 4
CAN_W = 960
CAN_H = 640
BG = (42, 42, 42, 255)
COL_UNIT = (88, 88, 88, 255)
COL_ON = (255, 154, 60, 255)
COL_OFF = (110, 84, 58, 255)

#================================================================================================================================#
#=> - Sheet, mask, paint -
#================================================================================================================================#

def sheet_dir (g):
    return os.path.join(OUT_ROOT, "sprite_containers", "s%d" % int(g))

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

def load_sheet (g):
    d = sheet_dir(g)
    cfg = read_cfg(os.path.join(d, "sheet.cfg"))
    img = np.array(Image.open(os.path.join(d, "sheet.png")).convert("RGBA"))
    return img, int(cfg["cell_w"]), int(cfg["cell_h"]), int(cfg["n"])

def load_board (g):
    d, _path = rcfg.load_named(CFGS[int(g)])
    name = d.get("mate", "").strip()
    if not name:
        raise RuntimeError("%s has no mate" % CFGS[int(g)])
    return mb.load_board(name)

def unit_xy (r, c):
    return (c - r) * DX, (c + r) * DY

def super_xy (sr, sc, g):
    return (sc - sr) * g * DX, ((sc + sr) * g + (g - 1)) * DY

def forced (g, dr, dc):
    m = 0
    if dr > 0:
        m |= 1
    if dc < g - 1:
        m |= 2
    if dr < g - 1:
        m |= 4
    if dc > 0:
        m |= 8
    return m

def mask_of (g, dr, dc, allow, nbr):
    if g == 4:
        m = 0
        h = g // 2
        if dr < h and (allow & 1) and (nbr & 1):
            m |= 1
        if dr >= h and (allow & 4) and (nbr & 4):
            m |= 4
        if dc < h and (allow & 8) and (nbr & 8):
            m |= 8
        if dc >= h and (allow & 2) and (nbr & 2):
            m |= 2
        return m
    m = forced(g, dr, dc)
    if dr == 0 and (allow & 1) and (nbr & 1):
        m |= 1
    if dc == g - 1 and (allow & 2) and (nbr & 2):
        m |= 2
    if dr == g - 1 and (allow & 4) and (nbr & 4):
        m |= 4
    if dc == 0 and (allow & 8) and (nbr & 8):
        m |= 8
    return m

def nbr_bits (hills, sr, sc):
    m = 0
    for d in range(4):
        rr = (sr + DR[d]) % N_SUPER
        cc = (sc + DC[d]) % N_SUPER
        if hills[rr][cc]:
            m |= MATE_BITS[d]
    return m

def bounds (n):
    minx = miny = maxx = maxy = None
    for r in range(n):
        for c in range(n):
            cx, cy = unit_xy(r, c)
            L, T = cx - CW // 2, cy - CH // 2
            R, B = L + CW, T + CH
            minx = L if minx is None else min(minx, L)
            miny = T if miny is None else min(miny, T)
            maxx = R if maxx is None else max(maxx, R)
            maxy = B if maxy is None else max(maxy, B)
    return minx, miny, maxx - minx, maxy - miny

def cell_rgba (sheet, cw, ch, row, col):
    y, x = row * ch, col * cw
    p = sheet[y:y + ch, x:x + cw].copy()
    mag = (p[:, :, 0] == 255) & (p[:, :, 1] == 0) & (p[:, :, 2] == 255)
    p[mag, 3] = 0
    return p

def blit (dst, src, ox, oy):
    ch, cw = src.shape[0], src.shape[1]
    dh, dw = dst.shape[0], dst.shape[1]
    y0, y1 = max(0, oy), min(dh, oy + ch)
    x0, x1 = max(0, ox), min(dw, ox + cw)
    if y0 >= y1 or x0 >= x1:
        return
    sy0, sx0 = y0 - oy, x0 - ox
    patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    a = patch[:, :, 3] > 0
    dst[y0:y1, x0:x1][a] = patch[a]

def spr_of (sheet, cw, ch, row, col, z, cache):
    key = (row, col, z)
    spr = cache.get(key)
    if spr is not None:
        return spr
    spr = cell_rgba(sheet, cw, ch, row, col)
    if z != 1:
        spr = np.array(Image.fromarray(spr, "RGBA").resize((cw * z, ch * z), Image.NEAREST))
    cache[key] = spr
    return spr

def px_ring (cx, cy, dx, dy, minx, miny, z):
    raw = ((cx, cy - dy), (cx + dx, cy), (cx, cy + dy), (cx - dx, cy), (cx, cy - dy))
    return [((x - minx) * z, (y - miny) * z) for x, y in raw]

def paint (sheet, cw, ch, g, hills, board, z, cache):
    n = N_SUPER * g
    minx, miny, bw, bh = bounds(n)
    dst = np.empty((bh * z, bw * z, 4), dtype=np.uint8)
    dst[:, :] = BG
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
        mask = mask_of(g, dr, dc, allow, nbr_bits(hills, sr, sc))
        row = r * n + c
        spr = spr_of(sheet, cw, ch, row, mask, z, cache)
        cx, cy = unit_xy(r, c)
        ox = int((cx - cw // 2 - minx) * z)
        oy = int((cy - ch // 2 - miny) * z)
        blit(dst, spr, ox, oy)
        nspr += 1
    im = Image.fromarray(dst, "RGBA")
    pen = ImageDraw.Draw(im)
    sdx, sdy = DX * g, DY * g
    for sr in range(N_SUPER):
        for sc in range(N_SUPER):
            cx, cy = super_xy(sr, sc, g)
            col = COL_ON if hills[sr][sc] else COL_OFF
            pen.line(px_ring(cx, cy, sdx, sdy, minx, miny, z), fill=col, width=2)
    return np.array(im), minx, miny, nspr

def hit_super (wx, wy, g):
    dx, dy = DX * g, DY * g
    best = None
    best_d = None
    for sr in range(N_SUPER):
        for sc in range(N_SUPER):
            cx, cy = super_xy(sr, sc, g)
            if abs(wx - cx) / dx + abs(wy - cy) / dy > 1.02:
                continue
            d = (wx - cx) * (wx - cx) + (wy - cy) * (wy - cy)
            if best_d is None or d < best_d:
                best_d = d
                best = (sr, sc)
    return best

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class ContainerView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Sprite containers")
        self.m_gi = 0
        self.m_z = 2
        self.m_hills = [[0 for _ in range(N_SUPER)] for _ in range(N_SUPER)]
        self.m_sheet = None
        self.m_cw = CW
        self.m_ch = CH
        self.m_board = None
        self.m_cache = {}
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
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        self.m_l = tk.Label(bar, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        tk.Label(
            self.m_root,
            text="Click a super to toggle the hill. Edges wrap around the 4x4. Drag to pan.").pack(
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
        self.reload()

    def on_zoom_in (self):
        if self.m_z < ZOOM_MAX:
            self.m_z += 1
            self.redraw(True)

    def on_zoom_out (self):
        if self.m_z > ZOOM_MIN:
            self.m_z -= 1
            self.redraw(True)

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
            sheet, cw, ch, n = load_sheet(g)
            board = load_board(g)
        except Exception as ex:
            messagebox.showerror("Sprite containers", str(ex), parent=self.m_root)
            self.m_l.config(text=str(ex))
            return
        if n != N_SUPER * g or cw != CW or ch != CH:
            messagebox.showerror(
                "Sprite containers", "s%d sheet is n=%s cell=%sx%s" % (g, n, cw, ch), parent=self.m_root)
            return
        self.m_sheet = sheet
        self.m_cw = cw
        self.m_ch = ch
        self.m_board = board
        self.m_cache = {}
        self.redraw(True)

    def redraw (self, recenter):
        if self.m_sheet is None or self.m_board is None:
            return
        g = self.g()
        img, minx, miny, nspr = paint(
            self.m_sheet, self.m_cw, self.m_ch, g, self.m_hills, self.m_board, self.m_z, self.m_cache)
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
    ContainerView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
