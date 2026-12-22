#================================================================================================================================#
#=> - Mixed board: click a unit, 2x2 draws s2, 4x4 draws s4 -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
import numpy as np
from PIL import Image, ImageDraw, ImageTk

from header import OUT_ROOT, MATE_BITS, UNIT_W, UNIT_H
from common import make_mask
from container_view import (
    BG, COL_UNIT, ZOOM_MIN, ZOOM_MAX, DRAG_MIN,
    N_SUPER, SIZES, DX, DY, CW, DR, DC, EXT,
    MODE_OFF, MODE_S2, MODE_S1,
    unit_xy, mask_of, load_board, blit, spr_of, px_ring)
from lift_view import lift_dir, read_cfg, cell_origin
from s4s2_bake import quad_dirs, face_s2, face_s4, MODE_OFF as F_OFF, MODE_S4 as F_S4, MODE_S2 as F_S2
from s4s1d_bake import (
    MODE_OFF as D_OFF, MODE_S4 as D_S4, MODE_S2 as D_S2, MODE_S1 as D_S1, MODE_BODY as D_BODY,
    N_MODE as D_N)

'''
4444
4444
44221
4422
5555
5555
5555

4444
4444
44441
4444
  22
  22


The mating our map allows:
4444
4444
44441
4444

We need a non-mating s2 for this:
4444
4444
44221
4422

The non-mating s2 needs to weld an s1 onto it.
4444
4444
44231
4422

So, we weld non-mating s2 onto s4, then mating-s1 onto s2

'''


#================================================================================================================================#
#=> - Board -
#================================================================================================================================#

N_UNIT = N_SUPER * 4
CAN_W = 1600
CAN_H = 1000
FLAT_MASK = make_mask(UNIT_W, UNIT_H)
SKIP_S1 = 0
SKIP_S4 = 1
SKIP_ALL = 2
SKIP_NAME = ("Skip s1", "Skip s4", "All sizes")
WELD_MAX = 0
WELD_ADD = 1
WELD_NAME = ("Max-pass", "Additive")
F_S1 = 3

def block_on (hills, r, c, step):
    sr = (r // step) * step
    sc = (c // step) * step
    if sr + step > N_UNIT or sc + step > N_UNIT:
        return False
    for dr in range(step):
        for dc in range(step):
            if not hills[sr + dr][sc + dc]:
                return False
    return True

def nbr_of (hills, sr, sc, step):
    nsup = N_UNIT // step
    m = 0
    for d in range(4):
        rr = (sr + DR[d]) % nsup
        cc = (sc + DC[d]) % nsup
        if not block_on(hills, rr * step, cc * step, step):
            continue
        m |= MATE_BITS[d]
    return m

def kind_of (hills, r, c, skip):
    if not hills[r][c]:
        return None
    if skip != SKIP_S4 and block_on(hills, r, c, 4):
        return 4
    if block_on(hills, r, c, 2):
        return 2
    if skip == SKIP_S1:
        return None
    return 1

def slot (g, r, c, hills, board):
    sr, sc = r // g, c // g
    dr, dc = r % g, c % g
    allow = int(board[sr % N_SUPER][sc % N_SUPER]) & 15
    col = mask_of(g, dr, dc, allow, nbr_of(hills, sr, sc, g))
    n = N_SUPER * g
    rr, cc = r % n, c % n
    return rr * n + cc, col

def mate_on (board, r, c, d):
    return (int(board[r % N_SUPER][c % N_SUPER]) & MATE_BITS[d]) != 0

def edge_mode (hills, board, r, c, d, recur, skip):
    nr = (r + DR[d]) % N_UNIT
    nc = (c + DC[d]) % N_UNIT
    if not hills[nr][nc]:
        return MODE_OFF
    sr, sc = (r // 2) * 2, (c // 2) * 2
    nsr, nsc = (nr // 2) * 2, (nc // 2) * 2
    if (nsr, nsc) != (sr, sc) and block_on(hills, nr, nc, 2):
        if mate_on(board, sr // 2, sc // 2, d):
            return MODE_S2
        if recur and mate_on(board, r, c, d):
            return MODE_S1
        return MODE_OFF
    if skip == SKIP_S1:
        return MODE_OFF
    if mate_on(board, r, c, d):
        return MODE_S1
    return MODE_OFF

def s2_fall (hills, board, r, c, recur, skip):
    dr, dc = r % 2, c % 2
    d0, d1 = EXT[dr * 2 + dc]
    m0 = edge_mode(hills, board, r, c, d0, recur, skip)
    m1 = edge_mode(hills, board, r, c, d1, recur, skip)
    if m0 != MODE_S1 and m1 != MODE_S1:
        return None
    n = N_SUPER * 2
    rr, cc = r % n, c % n
    return rr * n + cc, m0 + 3 * m1

def s4_mode (hills, board, r, c, d, recur, skip):
    sr, sc = (r // 4) * 4, (c // 4) * 4
    if d == 0:
        nr, nc = (sr - 1) % N_UNIT, c
    elif d == 1:
        nr, nc = r, (sc + 4) % N_UNIT
    elif d == 2:
        nr, nc = (sr + 4) % N_UNIT, c
    else:
        nr, nc = r, (sc - 1) % N_UNIT
    if not hills[nr][nc]:
        return F_OFF
    nsr, nsc = (nr // 4) * 4, (nc // 4) * 4
    if (nsr, nsc) != (sr, sc) and block_on(hills, nr, nc, 4):
        if mate_on(board, sr // 4, sc // 4, d):
            return F_S4
        if recur and mate_on(board, r // 2, c // 2, d):
            return F_S2
        return F_OFF
    sr2, sc2 = (r // 2) * 2, (c // 2) * 2
    nsr2, nsc2 = (nr // 2) * 2, (nc // 2) * 2
    if (nsr2, nsc2) != (sr2, sc2) and block_on(hills, nr, nc, 2):
        if mate_on(board, r // 2, c // 2, d):
            return F_S2
        if recur and skip != SKIP_S1 and mate_on(board, r, c, d):
            return F_S1
        return F_OFF
    if skip == SKIP_S1:
        return F_OFF
    if mate_on(board, r, c, d):
        return F_S1
    return F_OFF

def s4_fall (hills, board, r, c, recur, skip):
    d0, d1 = quad_dirs(r % 4, c % 4)
    m0 = s4_mode(hills, board, r, c, d0, recur, skip)
    m1 = s4_mode(hills, board, r, c, d1, recur, skip)
    if m0 != F_S2 and m0 != F_S4:
        m0 = F_OFF
    if m1 != F_S2 and m1 != F_S4:
        m1 = F_OFF
    if m0 != F_S2 and m1 != F_S2:
        return None
    n = N_SUPER * 4
    return (r % n) * n + (c % n), m0 + 3 * m1

def face_mode (hills, board, r, c, d, recur, skip):
    dr, dc = r % 4, c % 4
    m = s4_mode(hills, board, r, c, d, recur, skip)
    if m == F_S1 and face_s2(dr, dc, d):
        return D_S1
    if m == F_S2 and face_s2(dr, dc, d):
        return D_S2
    if m == F_S2:
        return D_BODY
    if m == F_S4 and face_s4(dr, dc, d):
        return D_S4
    return D_OFF

def s4_s1d (hills, board, r, c, recur, skip):
    d0, d1 = quad_dirs(r % 4, c % 4)
    m0 = face_mode(hills, board, r, c, d0, recur, skip)
    m1 = face_mode(hills, board, r, c, d1, recur, skip)
    if m0 != D_S1 and m1 != D_S1:
        return None
    n = N_SUPER * 4
    return (r % n) * n + (c % n), m0 + D_N * m1

def flip (hills, r, c, skip):
    if skip == SKIP_S1:
        sr, sc = (r // 2) * 2, (c // 2) * 2
        val = 0 if block_on(hills, r, c, 2) else 1
        for dr in range(2):
            for dc in range(2):
                hills[sr + dr][sc + dc] = val
        return
    hills[r][c] = 0 if hills[r][c] else 1

def counts (hills, skip):
    nh = n2 = n4 = 0
    for r in range(N_UNIT):
        for c in range(N_UNIT):
            if not hills[r][c]:
                continue
            nh += 1
            g = kind_of(hills, r, c, skip)
            if g == 4:
                n4 += 1
            elif g == 2:
                n2 += 1
    return nh, n2 // 4, n4 // 16

def hit_unit (wx, wy):
    best = None
    best_d = None
    for r in range(N_UNIT):
        for c in range(N_UNIT):
            cx, cy = unit_xy(r, c)
            if abs(wx - cx) / float(DX) + abs(wy - cy) / float(DY) > 1.02:
                continue
            d = (wx - cx) * (wx - cx) + (wy - cy) * (wy - cy)
            if best_d is None or d < best_d:
                best_d = d
                best = (r, c)
    return best

#================================================================================================================================#
#=> - Sheet and paint -
#================================================================================================================================#

def load_size (g):
    d = lift_dir(g)
    cfg = read_cfg(os.path.join(d, "sheet.cfg"))
    n = int(cfg["n"])
    cw, oh = int(cfg["cell_w"]), int(cfg["cell_h"])
    foot, head = int(cfg["foot_h"]), int(cfg["head"])
    rows, cols = int(cfg["n_rows"]), int(cfg["n_cols"])
    if n != N_SUPER * g or cw != CW or rows != n * n or cols != 16 or foot + head != oh:
        raise RuntimeError("s%d sheet is n=%s cell=%sx%s" % (g, n, cw, oh))
    name = cfg.get("project", "sheet_project.png")
    img = np.array(Image.open(os.path.join(d, name)).convert("RGBA"))
    if img.shape[0] != rows * oh or img.shape[1] != cols * cw:
        raise RuntimeError("s%d image does not match the cfg" % g)
    return img, oh, foot, head, load_board(g)

def load_mate (name, n, cols, proj=None):
    d = os.path.join(OUT_ROOT, "sprite_lift", name)
    cfg = read_cfg(os.path.join(d, "sheet.cfg"))
    got_n = int(cfg["n"])
    cw, oh = int(cfg["cell_w"]), int(cfg["cell_h"])
    foot, head = int(cfg["foot_h"]), int(cfg["head"])
    rows, got_cols = int(cfg["n_rows"]), int(cfg["n_cols"])
    if got_n != n or cw != CW or rows != n * n or got_cols != cols or foot + head != oh:
        raise RuntimeError("%s sheet is n=%s cols=%s cell=%sx%s" % (name, got_n, got_cols, cw, oh))
    img_name = proj or cfg.get("project", "sheet_project.png")
    img = np.array(Image.open(os.path.join(d, img_name)).convert("RGBA"))
    if img.shape[0] != rows * oh or img.shape[1] != cols * cw:
        raise RuntimeError("%s image does not match the cfg" % name)
    return img, oh, foot, head

def pre_sheet (name, sheet, oh, foot, head, add=False):
    fn = "sheet_add.png" if add else "sheet.png"
    src = np.array(Image.open(os.path.join(OUT_ROOT, "sprite_containers", name, fn)).convert("RGBA"))
    rows, w = sheet.shape[0] // oh, sheet.shape[1]
    if src.shape[0] != rows * foot or src.shape[1] != w:
        raise RuntimeError("%s container does not match its lift sheet" % name)
    out = np.empty((rows, oh, w, 4), dtype=np.uint8)
    out[:, :] = (255, 0, 255, 255)
    out[:, head:head + foot] = src.reshape(rows, foot, w, 4)
    return out.reshape(rows * oh, w, 4)

def pre_set (pack, fall, wide, fadd, wadd, slip, sadd):
    pp = {}
    for g in SIZES:
        img, oh, foot, head, board = pack[g]
        pp[g] = (pre_sheet("s%d" % g, img, oh, foot, head), oh, foot, head, board)
    out = [pp]
    for name, m, add in (("s2s1", fall, 0), ("s4s2", wide, 0), ("s2s1", fadd, 1), ("s4s2", wadd, 1),
                         ("s4s1d", slip, 0), ("s4s1d", sadd, 1)):
        img, oh, foot, head = m
        out.append((pre_sheet(name, img, oh, foot, head, add), oh, foot, head))
    return tuple(out)

def bounds_of (cw, foot, head):
    minx = miny = maxx = maxy = None
    oh = foot + head
    for r in range(N_UNIT):
        for c in range(N_UNIT):
            cx, cy = unit_xy(r, c)
            L, T = cell_origin(cx, cy, cw, foot, head)
            R, B = L + cw, T + oh
            minx = L if minx is None else min(minx, L)
            miny = T if miny is None else min(miny, T)
            maxx = R if maxx is None else max(maxx, R)
            maxy = B if maxy is None else max(maxy, B)
    return minx, miny, maxx - minx, maxy - miny

def flat_spr (tex, r, c, z, cache):
    key = (r, c, z)
    spr = cache.get(key)
    if spr is not None:
        return spr
    w, h = UNIT_W, UNIT_H
    rgba = np.zeros((h, w, 4), np.uint8)
    ys, xs = np.nonzero(FLAT_MASK)
    tcx, tcy = w * 0.5, h * 0.5
    ddx, ddy = float(DX), float(DY)
    ix = (c - r) * ddx + (xs + 0.5 - tcx)
    iy = (c + r) * ddy + (ys + 0.5 - tcy)
    bx = 0.5 * (ix / ddx + iy / ddy)
    by = 0.5 * (iy / ddy - ix / ddx)
    tht, twt = tex.shape[0], tex.shape[1]
    sx = np.floor(bx * w).astype(np.int32) % twt
    sy = np.floor(by * h).astype(np.int32) % tht
    rgba[ys, xs, :3] = tex[sy, sx]
    rgba[ys, xs, 3] = 255
    if z != 1:
        rgba = np.array(Image.fromarray(rgba, "RGBA").resize((w * z, h * z), Image.NEAREST))
    cache[key] = rgba
    return rgba

def paint (pack, fall, wide, slip, hills, z, caches, fcache, wcache, scache, tiles, recur, skip, tex, flats):
    foot = max(pack[g][2] for g in SIZES)
    head = max(pack[g][3] for g in SIZES)
    minx, miny, bw, bh = bounds_of(CW, foot, head)
    dst = np.empty((bh * z, bw * z, 4), dtype=np.uint8)
    dst[:, :] = BG
    if tiles:
        im = Image.fromarray(dst, "RGBA")
        pen = ImageDraw.Draw(im)
        for r in range(N_UNIT):
            for c in range(N_UNIT):
                cx, cy = unit_xy(r, c)
                pen.line(px_ring(cx, cy, DX, DY, minx, miny, z), fill=COL_UNIT, width=1)
        dst = np.array(im)
    order = [(r, c) for r in range(N_UNIT) for c in range(N_UNIT)]
    order.sort(key=lambda t: (t[0] + t[1], -t[1]))
    nspr = 0
    nfall = 0
    nwide = 0
    nslip = 0
    for r, c in order:
        if not hills[r][c]:
            if tex is not None:
                spr = flat_spr(tex, r, c, z, flats)
                cx, cy = unit_xy(r, c)
                blit(dst, spr, int((cx - UNIT_W // 2 - minx) * z), int((cy - UNIT_H // 2 - miny) * z))
            continue
        g = kind_of(hills, r, c, skip)
        if g is None:
            continue
        got = None
        use = 0
        if g == 2:
            got = s2_fall(hills, pack[2][4], r, c, recur, skip)
            use = 2 if got is not None else 0
        elif g == 4:
            got = s4_s1d(hills, pack[4][4], r, c, recur, skip)
            use = 1 if got is not None else 0
            if got is None:
                got = s4_fall(hills, pack[4][4], r, c, recur, skip)
                use = 4 if got is not None else 0
        if use == 2:
            row, col = got
            sheet, oh, foot_g, head_g = fall
            store = fcache
            nfall += 1
        elif use == 4:
            row, col = got
            sheet, oh, foot_g, head_g = wide
            store = wcache
            nwide += 1
        elif use == 1:
            row, col = got
            sheet, oh, foot_g, head_g = slip
            store = scache
            nslip += 1
        else:
            sheet, oh, foot_g, head_g, board = pack[g]
            row, col = slot(g, r, c, hills, board)
            store = caches[g]
        spr = spr_of(sheet, CW, oh, row, col, z, store, True)
        cx, cy = unit_xy(r, c)
        ox, oy = cell_origin(cx, cy, CW, foot_g, head_g)
        blit(dst, spr, int((ox - minx) * z), int((oy - miny) * z))
        nspr += 1
    return dst, minx, miny, nspr, nfall, nwide, nslip

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class MixView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Mixed sheets")
        self.m_z = 1
        self.m_tiles = 1
        self.m_tex = None
        self.m_flats = {}
        self.m_skip = SKIP_ALL
        self.m_weld = WELD_MAX
        self.m_recur = tk.IntVar(value=0)
        self.m_pre = 0
        self.m_sets = None
        self.m_hills = [[0 for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.m_pack = None
        self.m_fall = None
        self.m_wide = None
        self.m_fadd = None
        self.m_wadd = None
        self.m_slip = None
        self.m_sadd = None
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_facache = {}
        self.m_wacache = {}
        self.m_scache = {}
        self.m_sacache = {}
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
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_lz = tk.Label(bar, text="x1", width=4)
        self.m_lz.pack(side=tk.LEFT, padx=4)
        self.m_btiles = tk.Button(bar, text="Tiles on", width=10, command=self.on_tiles)
        self.m_btiles.pack(side=tk.LEFT, padx=(8, 2))
        self.m_btile = tk.Button(bar, text="Tile all", width=10, command=self.on_tile)
        self.m_btile.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Fill", command=self.on_fill).pack(side=tk.LEFT, padx=2)
        self.m_bskip = tk.Button(bar, text=SKIP_NAME[self.m_skip], width=12, command=self.on_skip)
        self.m_bskip.pack(side=tk.LEFT, padx=2)
        self.m_bweld = tk.Button(bar, text=WELD_NAME[self.m_weld], width=12, command=self.on_weld)
        self.m_bweld.pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(
            bar, text="Recursive mating", variable=self.m_recur, command=self.on_recur).pack(
            side=tk.LEFT, padx=4)
        self.m_bpre = tk.Button(bar, text="Lifted", width=10, command=self.on_pre)
        self.m_bpre.pack(side=tk.LEFT, padx=2)
        self.m_l = tk.Label(bar, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        tk.Label(
            self.m_root,
            text="Click a tile. 2x2 draws s2, 4x4 draws s4. Skip hides one size. Recursive mating steps s2 down to s1.").pack(
            side=tk.TOP, anchor=tk.W, padx=6)
        self.m_can = tk.Canvas(
            self.m_root, width=CAN_W, height=CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)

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

    def tile_full (self):
        return all(self.m_hills[r][c] for r in range(N_UNIT) for c in range(N_UNIT))

    def tile_label (self):
        self.m_btile.config(text="Untile" if self.tile_full() else "Tile all")

    def on_tile (self):
        v = 0 if self.tile_full() else 1
        self.m_hills = [[v for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.tile_label()
        self.redraw(False)

    def on_clear (self):
        self.m_hills = [[0 for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.tile_label()
        self.redraw(False)

    def on_fill (self):
        self.m_hills = [[1 for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.tile_label()
        self.redraw(False)

    def on_skip (self):
        self.m_skip = (self.m_skip + 1) % 3
        self.m_bskip.config(text=SKIP_NAME[self.m_skip])
        self.redraw(False)

    def on_weld (self):
        self.m_weld = WELD_ADD if self.m_weld == WELD_MAX else WELD_MAX
        self.m_bweld.config(text=WELD_NAME[self.m_weld])
        self.redraw(False)

    def on_recur (self):
        self.redraw(False)

    def on_pre (self):
        if self.m_sets is None:
            return
        self.m_pre = 0 if self.m_pre else 1
        self.m_bpre.config(text="Pre-lift" if self.m_pre else "Lifted")
        self._use()
        self.redraw(False)

    def _use (self):
        pack, fall, wide, fadd, wadd, slip, sadd = self.m_sets[self.m_pre]
        self.m_pack = pack
        self.m_fall = fall
        self.m_wide = wide
        self.m_fadd = fadd
        self.m_wadd = wadd
        self.m_slip = slip
        self.m_sadd = sadd
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_facache = {}
        self.m_wacache = {}
        self.m_scache = {}
        self.m_sacache = {}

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
        hit = hit_unit(wx, wy)
        if hit is None:
            return
        r, c = hit
        flip(self.m_hills, r, c, self.m_skip)
        self.tile_label()
        self.redraw(False)

    def reload (self):
        try:
            pack = {g: load_size(g) for g in SIZES}
            fall = load_mate("s2s1", N_SUPER * 2, 9)
            wide = load_mate("s4s2", N_SUPER * 4, 9)
            fadd = load_mate("s2s1", N_SUPER * 2, 9, "sheet_project_add.png")
            wadd = load_mate("s4s2", N_SUPER * 4, 9, "sheet_project_add.png")
            slip = load_mate("s4s1d", N_SUPER * 4, D_N * D_N)
            sadd = load_mate("s4s1d", N_SUPER * 4, D_N * D_N, "sheet_project_add.png")
            if fall[1:] != pack[2][1:4]:
                raise RuntimeError("s2s1 cell does not match s2")
            if wide[1:] != pack[4][1:4]:
                raise RuntimeError("s4s2 cell does not match s4")
            if slip[1:] != pack[4][1:4]:
                raise RuntimeError("s4s1d cell does not match s4")
            if fadd[1:] != fall[1:] or wadd[1:] != wide[1:] or sadd[1:] != slip[1:]:
                raise RuntimeError("additive sheet does not match the max-pass sheet")
            lifted = (pack, fall, wide, fadd, wadd, slip, sadd)
            self.m_sets = (lifted, pre_set(*lifted))
        except Exception as ex:
            messagebox.showerror("Mixed sheets", str(ex), parent=self.m_root)
            self.m_l.config(text=str(ex))
            return
        self._use()
        self.m_flats = {}
        fab = read_cfg(os.path.join(lift_dir(1), "sheet.cfg")).get("fabric", "")
        self.m_tex = np.asarray(Image.open(fab).convert("RGB")) if fab and os.path.isfile(fab) else None
        self.redraw(True)

    def redraw (self, recenter):
        if self.m_pack is None or self.m_fall is None or self.m_wide is None:
            return
        if self.m_fadd is None or self.m_wadd is None or self.m_slip is None or self.m_sadd is None:
            return
        if self.m_weld == WELD_ADD:
            fall, wide, slip = self.m_fadd, self.m_wadd, self.m_sadd
            fcache, wcache, scache = self.m_facache, self.m_wacache, self.m_sacache
        else:
            fall, wide, slip = self.m_fall, self.m_wide, self.m_slip
            fcache, wcache, scache = self.m_fcache, self.m_wcache, self.m_scache
        img, minx, miny, nspr, nfall, nwide, nslip = paint(
            self.m_pack, fall, wide, slip, self.m_hills, self.m_z, self.m_cache, fcache,
            wcache, scache, self.m_tiles, bool(self.m_recur.get()), self.m_skip,
            self.m_tex, self.m_flats)
        self.m_view = img
        self.m_minx = minx
        self.m_miny = miny
        nh, n2, n4 = counts(self.m_hills, self.m_skip)
        self.m_lz.config(text="x%d" % self.m_z)
        text = "16x16  hills %d  s2 %d  s4 %d  sprites %d" % (nh, n2, n4, nspr)
        if nfall:
            text += "  s2s1 %d" % nfall
        if nwide:
            text += "  s4s2 %d" % nwide
        if nslip:
            text += "  s4s1d %d" % nslip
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
    MixView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
