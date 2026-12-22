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

from header import OUT_ROOT, MATE_BITS, NOISE_CFG_S1, NOISE_CFG_S2, NOISE_CFG_S4
import rect_noise_cfg as rcfg
import mate_board as mb

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

SIZES = (1, 2, 4)
CFGS = {1: NOISE_CFG_S1, 2: NOISE_CFG_S2, 4: NOISE_CFG_S4}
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
MODE_OFF = 0
MODE_S2 = 1
MODE_S1 = 2
EXT = ((0, 3), (0, 1), (2, 3), (2, 1))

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

def s2_modes (r, c, hills, board):
    dr, dc = r % 2, c % 2
    d0, d1 = EXT[dr * 2 + dc]
    sr, sc = r // 2, c // 2
    super_m = int(board[sr][sc]) & 15
    unit_m = int(board[r % N_SUPER][c % N_SUPER]) & 15

    def one (d):
        nsr = (sr + DR[d]) % N_SUPER
        nsc = (sc + DC[d]) % N_SUPER
        if not hills[nsr][nsc]:
            return MODE_OFF
        if super_m & MATE_BITS[d]:
            return MODE_S2
        if unit_m & MATE_BITS[d]:
            return MODE_S1
        return MODE_OFF

    return one(d0), one(d1)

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

def diam_of ():
    y, x = np.mgrid[0:CH, 0:CW]
    lx = x + 0.5 - PAD - UW / 2.0
    ly = y + 0.5 - PAD - UH / 2.0
    ax = np.abs(lx) / (UW / 2.0)
    ay = np.abs(ly) / (UH / 2.0)
    return ax + ay <= 1.0

DIAM = diam_of()

def face_of ():
    y, x = np.mgrid[0:CH, 0:CW]
    dx = x + 0.5 - PAD - UW / 2.0
    dy = y + 0.5 - PAD - UH / 2.0
    lim = UW / 2.0
    reach = 12.0
    planes = (
        dx - 2.0 * dy - lim,
        dx + 2.0 * dy - lim,
        -dx + 2.0 * dy - lim,
        -dx - 2.0 * dy - lim,
    )
    pos = [p > 0.0 for p in planes]
    npos = pos[0].astype(np.int8) + pos[1] + pos[2] + pos[3]
    face = np.full((CH, CW), -1, np.int8)
    for i in range(4):
        face[(npos == 1) & pos[i] & (planes[i] <= reach)] = i
    return face

FACE = face_of()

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

def spr_of (sheet, cw, ch, row, col, z, cache, lips):
    key = (row, col, z, 1 if lips else 0)
    spr = cache.get(key)
    if spr is not None:
        return spr
    spr = cell_rgba(sheet, cw, ch, row, col)
    if not lips:
        spr[~DIAM, 3] = 0
    if z != 1:
        spr = np.array(Image.fromarray(spr, "RGBA").resize((cw * z, ch * z), Image.NEAREST))
    cache[key] = spr
    return spr

def slot_of (g, r, c, n, hills, board, sheet, cache, fall, fcache, recur):
    sr, sc = r // g, c // g
    if not hills[sr][sc]:
        return None
    dr, dc = r % g, c % g
    allow = int(board[sr][sc]) & 15
    row = r * n + c
    src, store, col, fn = sheet, cache, None, 0
    if g == 2 and recur and fall is not None:
        m0, m1 = s2_modes(r, c, hills, board)
        if m0 == MODE_S1 or m1 == MODE_S1:
            src, store, col, fn = fall, fcache, m0 + 3 * m1, 1
    if col is None:
        col = mask_of(g, dr, dc, allow, nbr_bits(hills, sr, sc))
    return src, store, row, col, fn

def nb_cols (r, c, n, cols):
    t = []
    for f in range(4):
        r2 = (r + DR[f]) % n
        c2 = (c + DC[f]) % n
        t.append(cols.get((r2, c2), (-1, 0)))
    return tuple(t)

def lip_fix (full, bodies, r, c, n, g):
    spr = full.copy()
    lip = (spr[:, :, 3] > 0) & (~DIAM)
    if not lip.any():
        return spr
    for f in range(4):
        sel = lip & (FACE == f)
        if not sel.any():
            continue
        ru = r + DR[f]
        cu = c + DC[f]
        r2, c2 = ru % n, cu % n
        if (r2 // g, c2 // g) != (r // g, c // g):
            continue
        body = bodies.get((r2, c2))
        if body is None:
            continue
        ys, xs = np.nonzero(sel)
        lx2 = (c - r - (cu - ru)) * DX + xs - PAD
        ly2 = (c + r - (cu + ru)) * DY + ys - PAD
        px = lx2 + PAD
        py = ly2 + PAD
        good = (px >= 0) & (py >= 0) & (px < CW) & (py < CH)
        if not np.any(good):
            continue
        ys = ys[good]
        xs = xs[good]
        bb = body[py[good], px[good]]
        m = bb[:, 3] > 0
        spr[ys[m], xs[m]] = bb[m]
    return spr

def px_ring (cx, cy, dx, dy, minx, miny, z):
    raw = ((cx, cy - dy), (cx + dx, cy), (cx, cy + dy), (cx - dx, cy), (cx, cy - dy))
    return [((x - minx) * z, (y - miny) * z) for x, y in raw]

def paint (sheet, cw, ch, g, hills, board, z, cache, fall=None, fcache=None, recur=False, lips=True, grid=True):
    n = N_SUPER * g
    minx, miny, bw, bh = bounds(n)
    dst = np.empty((bh * z, bw * z, 4), dtype=np.uint8)
    dst[:, :] = BG
    if grid:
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
    nfall = 0
    slots = []
    cols = {}
    for r, c in order:
        got = slot_of(g, r, c, n, hills, board, sheet, cache, fall, fcache, recur)
        if got is None:
            continue
        src, store, row, col, fn = got
        slots.append((r, c, src, store, row, col))
        cols[(r, c)] = (col, 1 if src is fall else 0)
        nspr += 1
        nfall += fn
    bodies = {}
    if lips:
        for r, c, src, store, row, col in slots:
            bodies[(r, c)] = spr_of(src, cw, ch, row, col, 1, store, False)
    for r, c, src, store, row, col in slots:
        if lips:
            key = (row, col, z, 2, nb_cols(r, c, n, cols))
            spr = store.get(key)
            if spr is None:
                full = spr_of(src, cw, ch, row, col, 1, store, True)
                spr = lip_fix(full, bodies, r, c, n, g)
                if z != 1:
                    spr = np.array(Image.fromarray(spr, "RGBA").resize((cw * z, ch * z), Image.NEAREST))
                store[key] = spr
        else:
            spr = spr_of(src, cw, ch, row, col, z, store, False)
        cx, cy = unit_xy(r, c)
        ox = int((cx - cw // 2 - minx) * z)
        oy = int((cy - ch // 2 - miny) * z)
        blit(dst, spr, ox, oy)
    if grid:
        im = Image.fromarray(dst, "RGBA")
        pen = ImageDraw.Draw(im)
        sdx, sdy = DX * g, DY * g
        for sr in range(N_SUPER):
            for sc in range(N_SUPER):
                cx, cy = super_xy(sr, sc, g)
                col = COL_ON if hills[sr][sc] else COL_OFF
                pen.line(px_ring(cx, cy, sdx, sdy, minx, miny, z), fill=col, width=2)
        dst = np.array(im)
    return dst, minx, miny, nspr, nfall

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
        self.m_fall = None
        self.m_cache = {}
        self.m_fcache = {}
        self.m_recur = tk.IntVar(value=0)
        self.m_lips = 1
        self.m_grid = 1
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
        self.m_blips = tk.Button(bar, text="Lips on", width=10, command=self.on_lips)
        self.m_blips.pack(side=tk.LEFT, padx=2)
        self.m_bgrid = tk.Button(bar, text="Grid on", width=10, command=self.on_grid)
        self.m_bgrid.pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(
            bar, text="s2 to s1", variable=self.m_recur, command=self.on_recur).pack(side=tk.LEFT, padx=4)
        self.m_l = tk.Label(bar, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        tk.Label(
            self.m_root,
            text="Click a super to toggle the hill. Edges wrap. Lips drops the band. s2 to s1 uses the fallback sheet.").pack(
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

    def on_lips (self):
        self.m_lips = 0 if self.m_lips else 1
        self.m_blips.config(text="Lips on" if self.m_lips else "Lips off")
        self.redraw(False)

    def on_grid (self):
        self.m_grid = 0 if self.m_grid else 1
        self.m_bgrid.config(text="Grid on" if self.m_grid else "Grid off")
        self.redraw(False)

    def on_recur (self):
        self.m_cache = {}
        self.m_fcache = {}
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
        self.m_fall = self._load_fall()
        self.m_cache = {}
        self.m_fcache = {}
        self.redraw(True)

    def _load_fall (self):
        d = os.path.join(OUT_ROOT, "sprite_containers", "s2s1", "sheet.png")
        if not os.path.isfile(d):
            return None
        img = np.array(Image.open(d).convert("RGBA"))
        if img.shape[0] < CH or img.shape[1] < CW:
            return None
        return img

    def redraw (self, recenter):
        if self.m_sheet is None or self.m_board is None:
            return
        g = self.g()
        recur = g == 2 and bool(self.m_recur.get())
        img, minx, miny, nspr, nfall = paint(
            self.m_sheet, self.m_cw, self.m_ch, g, self.m_hills, self.m_board, self.m_z, self.m_cache,
            self.m_fall, self.m_fcache, recur, bool(self.m_lips), bool(self.m_grid))
        self.m_view = img
        self.m_minx = minx
        self.m_miny = miny
        nh = sum(sum(row) for row in self.m_hills)
        text = "s%d  %dx%d  hills %d/%d  sprites %d" % (
            g, N_SUPER * g, N_SUPER * g, nh, N_SUPER * N_SUPER, nspr)
        if recur:
            text += "  s2>s1 %d" % nfall
        if not self.m_lips:
            text += "  lips off"
        if not self.m_grid:
            text += "  grid off"
        self.m_l.config(text=text)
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
