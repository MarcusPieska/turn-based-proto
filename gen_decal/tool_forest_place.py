#================================================================================================================================#
#=> - Forest tile placements: square sheets of tree feet, four densities, tiling, corner adds, line dents and 8x8 forest toggle -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import math
import random
import tkinter as tk
from tkinter import ttk, simpledialog
from PIL import Image, ImageDraw, ImageTk

os.chdir (os.path.dirname (os.path.abspath (__file__)))
sys.path.insert (0, os.getcwd ())

import forest_bake
import forest_tile
from tool_forrest_pattern_gen import PineTreeMaker, BroadleafTreeMaker
from tool_forest_tile_gen import (
    DIA_W, DIA_H, PAD_TOP, PAD_SIDE, PAD_BOT, canv_size, dia_ctr, paste_rgba, paste_shadow)

#================================================================================================================================#
#=> - Settings -
#================================================================================================================================#

N_DEN = 4
DEN_TXT = ("D1", "D2", "D3", "D4")
DEN_COL = ("#7ec8ff", "#7dffa0", "#ffd27e", "#ff8f8f")
T_MAX = 120
T_DEF = (24, 40, 58, 82)
N_DEF = 4
N_MIN = 1
N_MAX = 8
M_MIN = -10
M_MAX = 10
MB_DEF = 2
MF_DEF = -1
MX_LO = 25
MX_HI = 60
MIX_SL_TXT = ("Low", "High")
MIX_SL_COL = ("#9fd4ff", "#ffd27e")
MIN_D2 = 4
CFG_DIR = os.path.join (os.path.dirname (os.path.abspath (__file__)), "forest_place")
CFG_EXT = ".fplacecfg"
SHEET_DIR = "/home/w/Projects/img-content/forest_place"
MIX_TAG = ("pine", "broad", "mixlo", "mixhi")
CAN_W = 1400
CAN_H = 860
BG = (34, 34, 34, 255)
GND = (46, 92, 40, 255)
MODE_TXT = ("Distribution", "Tiling", "Single", "Corner adds", "Corner cuts", "Line dent", "Corner tile")
MIX_TXT = ("Pine", "Broadleaf", "Mix low", "Mix high")
KIND_TXT = ("Pine", "Broadleaf")
KIND_KEY = ("pine", "broadleaf")
N_KIND = 2
KIND_CFG = ("d1", "d2", "d3", "d4", "back_l", "back_r", "front_l", "front_r")
N_CORN = 8
N_MASK = 16
ELIM = 0.5
WIDE_A = 0.5
WIDE_B = 40.0
DENT_K = 0.35
CORN_BIT = (1, 2, 4, 8)
LINE_DR = (-1, 0, 1, 0)
LINE_DC = (0, 1, 0, -1)
LINE_QR = (-1, -1, 1, 1)
LINE_QC = (-1, 1, 1, -1)
LINE_TXT = ("BR", "FR", "FL", "BL")
CORN_CHR = "BRFL"
TEX_PATH = "/home/w/Projects/img-content/texture-grassland3/colors-grassland3_palette_texture_blurred.png"
HW0 = DIA_W // 2
HH0 = DIA_H // 2
TCX = DIA_W * 0.5
TCY = DIA_H * 0.5

#================================================================================================================================#
#=> - Diamond and placement -
#================================================================================================================================#

def tile_pt (sx, sy):
    return sx - PAD_SIDE + 0.5, sy - PAD_TOP + 0.5

def in_diam (x, y, w=DIA_W, h=DIA_H):
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    return (abs (x - cx) / hw) + (abs (y - cy) / hh) <= 1.0

def marg_hw (m):
    return HW0 + m

def marg_hh (m):
    return HH0 + m * 0.5

def past_front_l (sx, sy, fl):
    x, y = tile_pt (sx, sy)
    dx, dy = x - TCX, y - TCY
    hw, hh = marg_hw (fl), marg_hh (fl)
    return -dx / hw + dy / hh > 1.0

def past_front_r (sx, sy, fr):
    x, y = tile_pt (sx, sy)
    dx, dy = x - TCX, y - TCY
    hw, hh = marg_hw (fr), marg_hh (fr)
    return dx / hw + dy / hh > 1.0

def past_back_l (sx, sy, ml):
    x, y = tile_pt (sx, sy)
    dx, dy = x - TCX, y - TCY
    hw, hh = marg_hw (ml), marg_hh (ml)
    return -dx / hw - dy / hh > 1.0

def past_back_r (sx, sy, mr):
    x, y = tile_pt (sx, sy)
    dx, dy = x - TCX, y - TCY
    hw, hh = marg_hw (mr), marg_hh (mr)
    return dx / hw - dy / hh > 1.0

def in_place (sx, sy, ml, mr, fl, fr):
    return (not past_front_l (sx, sy, fl) and not past_front_r (sx, sy, fr)
        and not past_back_l (sx, sy, ml) and not past_back_r (sx, sy, mr))

def sample_foot (cx, cy, rng, ml, mr, fl, fr):
    mb, mf = max (ml, mr), max (fl, fr)
    hw = marg_hw (max (mb, mf, 0))
    y0 = int (TCY + PAD_TOP - marg_hh (max (mb, 0)) - 1)
    y1 = int (TCY + PAD_TOP + marg_hh (max (mf, 0)) + 1)
    for _ in range (8000):
        x = rng.randint (int (cx - hw - 1), int (cx + hw + 1))
        y = rng.randint (y0, y1)
        if in_place (x, y, ml, mr, fl, fr):
            return x, y
    return cx, cy

def place_feet (n, seed, ml, mr, fl, fr):
    rng = random.Random (seed)
    cx, cy = dia_ctr ()
    feet = []
    tries = 0
    while len (feet) < n and tries < n * 240:
        tries += 1
        x, y = sample_foot (cx, cy, rng, ml, mr, fl, fr)
        if any ((x - a) * (x - a) + (y - b) * (y - b) < MIN_D2 for a, b in feet):
            continue
        feet.append ((x, y))
    return feet

def cell_seed (den, r, c, sd):
    return 10007 * (den + 1) + 1009 * r + 9176 * c + 131 * sd

def tile_xy (r, c):
    return (c - r) * (DIA_W // 2), (c + r) * (DIA_H // 2)

def in_ellip (x, y):
    nx = (x - TCX) / HW0
    ny = (y - TCY) / HH0
    return nx * nx + ny * ny <= ELIM

def corn_of (sx, sy):
    x, y = tile_pt (sx, sy)
    if not in_diam (x, y) or in_ellip (x, y):
        return 0
    nx, ny = (x - TCX) / HW0, (y - TCY) / HH0
    if abs (ny) >= abs (nx):
        return 1 if ny < 0.0 else 4
    return 2 if nx > 0.0 else 8

def marg_ln (m, back, left):
    hw, hh = marg_hw (m), marg_hh (m)
    return ((-1.0 if left else 1.0) / hw, (-1.0 if back else 1.0) / hh)

def line_hit (l1, l2):
    a1, b1 = l1
    a2, b2 = l2
    det = a1 * b2 - a2 * b1
    return (b2 - b1) / det, (a1 - a2) / det

def mid_pt (a, b):
    return (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5

def marg_corn (ml, mr, fl, fr):
    bl, br = marg_ln (ml, True, True), marg_ln (mr, True, False)
    fln, frn = marg_ln (fl, False, True), marg_ln (fr, False, False)
    return line_hit (bl, br), line_hit (br, frn), line_hit (fln, frn), line_hit (bl, fln)

def aff_map (src, dst):
    (x0, y0), (x1, y1), (x2, y2) = src
    (u0, v0), (u1, v1), (u2, v2) = dst
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    a = ((u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)) / det
    b = ((x1 - x0) * (u2 - u0) - (x2 - x0) * (u1 - u0)) / det
    c = u0 - a * x0 - b * y0
    d = ((v1 - v0) * (y2 - y0) - (v2 - v0) * (y1 - y0)) / det
    e = ((x1 - x0) * (v2 - v0) - (x2 - x0) * (v1 - v0)) / det
    f = v0 - d * x0 - e * y0
    return a, b, c, d, e, f

def aff_pt (m, x, y):
    a, b, c, d, e, f = m
    return a * x + b * y + c, d * x + e * y + f

def aff_inv (m):
    a, b, c, d, e, f = m
    det = a * e - b * d
    ia, ib, idn, ie = e / det, -b / det, -d / det, a / det
    return ia, ib, -(ia * c + ib * f), idn, ie, -(idn * c + ie * f)

def corn_fit (ml, mr, fl, fr):
    bp, rp, fp, lp = marg_corn (ml, mr, fl, fr)
    hb, hh = HW0 * 0.5, HH0 * 0.5
    return (
        (1, aff_map ((mid_pt (lp, bp), bp, mid_pt (bp, rp)), ((-hb, -hh), (0.0, -HH0), (hb, -hh)))),
        (2, aff_map ((mid_pt (bp, rp), rp, mid_pt (rp, fp)), ((hb, -hh), (HW0, 0.0), (hb, hh)))),
        (4, aff_map ((mid_pt (rp, fp), fp, mid_pt (fp, lp)), ((hb, hh), (0.0, HH0), (-hb, hh)))),
        (8, aff_map ((mid_pt (fp, lp), lp, mid_pt (lp, bp)), ((-hb, hh), (-HW0, 0.0), (-hb, -hh)))))

def corn_tile (u, v):
    if (abs (u) / HW0) + (abs (v) / HH0) > 1.0:
        return 0
    nx, ny = u / HW0, v / HH0
    if nx * nx + ny * ny <= ELIM:
        return 0
    if abs (ny) >= abs (nx):
        return 1 if ny < 0.0 else 4
    return 2 if nx > 0.0 else 8

def corn_seg (sx, sy, ml, mr, fl, fr):
    if not in_place (sx, sy, ml, mr, fl, fr):
        return 0
    x, y = tile_pt (sx, sy)
    dx, dy = x - TCX, y - TCY
    for bit, fit in corn_fit (ml, mr, fl, fr):
        if corn_tile (*aff_pt (fit, dx, dy)) == bit:
            return bit
    return 0

def cull_feet (feet, mask, seg=False, ml=0, mr=0, fl=0, fr=0):
    if seg:
        return [(x, y) for x, y in feet if corn_seg (x, y, ml, mr, fl, fr) & mask]
    return [(x, y) for x, y in feet if corn_of (x, y) & mask]

def one_bit (mask):
    return mask in CORN_BIT

def wide_fit (ml, mr, fl, fr):
    bp, rp, fp, lp = marg_corn (ml, mr, fl, fr)
    return (
        (1, aff_map ((lp, bp, rp), ((-HW0, 0.0), (0.0, -HH0), (HW0, 0.0)))),
        (2, aff_map ((bp, rp, fp), ((0.0, -HH0), (HW0, 0.0), (0.0, HH0)))),
        (4, aff_map ((rp, fp, lp), ((HW0, 0.0), (0.0, HH0), (-HW0, 0.0)))),
        (8, aff_map ((fp, lp, bp), ((0.0, HH0), (-HW0, 0.0), (0.0, -HH0)))))

def wide_rot (nx, ny, bit):
    if bit == 1:
        return nx, ny
    if bit == 2:
        return ny, -nx
    if bit == 4:
        return -nx, -ny
    return -ny, nx

def wide_unrot (nx, ny, bit):
    if bit == 1:
        return nx, ny
    if bit == 2:
        return -ny, nx
    if bit == 4:
        return -nx, -ny
    return ny, -nx

def wide_yb (nx):
    vc = WIDE_B - WIDE_A
    aa = 1.0 / math.sqrt (1.0 - (vc / WIDE_B) ** 2)
    if abs (nx) > aa:
        return None
    return vc - WIDE_B * math.sqrt (1.0 - (nx / aa) ** 2)

def wide_hit (nx, ny, bit):
    rx, ry = wide_rot (nx, ny, bit)
    yb = wide_yb (rx)
    return yb is not None and ry <= yb

def wide_of (sx, sy, bit, seg=False, ml=0, mr=0, fl=0, fr=0):
    x, y = tile_pt (sx, sy)
    dx, dy = x - TCX, y - TCY
    if seg:
        if not in_place (sx, sy, ml, mr, fl, fr):
            return False
        dx, dy = aff_pt (dict (wide_fit (ml, mr, fl, fr))[bit], dx, dy)
    elif not in_diam (x, y):
        return False
    return wide_hit (dx / HW0, dy / HH0, bit)

def cull_wide (feet, bit, seg=False, ml=0, mr=0, fl=0, fr=0):
    return [(x, y) for x, y in feet if wide_of (x, y, bit, seg, ml, mr, fl, fr)]

def keep_wide (feet, bit, seg=False, ml=0, mr=0, fl=0, fr=0):
    return [(x, y) for x, y in feet if not wide_of (x, y, bit, seg, ml, mr, fl, fr)]

def diam_corn ():
    return ((0.0, -HH0), (HW0, 0.0), (0.0, HH0), (-HW0, 0.0))

def side_corn (side, seg=False, ml=0, mr=0, fl=0, fr=0):
    cs = marg_corn (ml, mr, fl, fr) if seg else diam_corn ()
    return cs[side], cs[(side + 1) % 4]

def circ3 (a, b, c):
    ax, ay = a
    bx, by = b
    cx, cy = c
    d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return ux, uy, (ax - ux) * (ax - ux) + (ay - uy) * (ay - uy)

def dent_arc (side, seg=False, ml=0, mr=0, fl=0, fr=0):
    a, b = side_corn (side, seg, ml, mr, fl, fr)
    mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
    apex = (mx * (1.0 - DENT_K), my * (1.0 - DENT_K))
    return a, b, apex, circ3 (a, b, apex)

def dent_side (dx, dy, side, seg=False, ml=0, mr=0, fl=0, fr=0):
    a, b, _apex, (ux, uy, r2) = dent_arc (side, seg, ml, mr, fl, fr)
    mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
    md = (mx - ux) * (mx - ux) + (my - uy) * (my - uy)
    pd = (dx - ux) * (dx - ux) + (dy - uy) * (dy - uy)
    if md >= r2:
        return pd >= r2
    return pd <= r2

def dent_of (sx, sy, side, seg=False, ml=0, mr=0, fl=0, fr=0):
    x, y = tile_pt (sx, sy)
    if seg:
        if not in_place (sx, sy, ml, mr, fl, fr):
            return False
    elif not in_diam (x, y):
        return False
    return dent_side (x - TCX, y - TCY, side, seg, ml, mr, fl, fr)

def keep_dent (feet, side, seg=False, ml=0, mr=0, fl=0, fr=0):
    return [(x, y) for x, y in feet if not dent_of (x, y, side, seg, ml, mr, fl, fr)]

def cull_bump (feet, side, seg=False, ml=0, mr=0, fl=0, fr=0):
    return [(x, y) for x, y in feet if dent_of (x, y, side, seg, ml, mr, fl, fr)]

def arc_pts (a, b, apex, circ, n=20):
    ux, uy, r2 = circ
    rad = math.sqrt (r2)
    def ang (p):
        return math.atan2 (p[1] - uy, p[0] - ux)
    def delta (src, dst):
        d = dst - src
        while d <= -math.pi:
            d += 2.0 * math.pi
        while d > math.pi:
            d -= 2.0 * math.pi
        return d
    a0, a1, aa = ang (a), ang (b), ang (apex)
    d1 = delta (a0, a1)
    da = delta (a0, aa)
    if d1 == 0.0 or da / d1 < 0.0 or abs (da) > abs (d1):
        d1 = d1 - 2.0 * math.pi if d1 > 0.0 else d1 + 2.0 * math.pi
    pts = []
    for i in range (n + 1):
        t = a0 + d1 * i / n
        pts.append ((ux + math.cos (t) * rad, uy + math.sin (t) * rad))
    return pts

def dent_pts (side, seg=False, ml=0, mr=0, fl=0, fr=0, n=20):
    a, b, apex, circ = dent_arc (side, seg, ml, mr, fl, fr)
    return arc_pts (a, b, apex, circ, n)

def fo_at (fo, r, c):
    if r < 0 or c < 0 or r >= N_CORN or c >= N_CORN:
        return 0
    return fo[r][c]

def line_ok (fo, r, c, side):
    if not fo_at (fo, r, c):
        return False
    d1, d3 = (side + 1) % 4, (side + 3) % 4
    if not fo_at (fo, r + LINE_DR[d1], c + LINE_DC[d1]):
        return False
    if not fo_at (fo, r + LINE_DR[d3], c + LINE_DC[d3]):
        return False
    if fo_at (fo, r + LINE_DR[side], c + LINE_DC[side]):
        return False
    q1, q2 = side, (side + 1) % 4
    if fo_at (fo, r + LINE_QR[q1], c + LINE_QC[q1]) or fo_at (fo, r + LINE_QR[q2], c + LINE_QC[q2]):
        return False
    return True

def line_pick (fo, r, c, sd):
    ok = [d for d in range (4) if line_ok (fo, r, c, d)]
    if not ok:
        return -1, -1
    h = cell_seed (0, r, c, sd)
    if len (ok) == 2:
        dent = ok[h & 1]
        return dent, ok[1 - (h & 1)]
    if h & 1:
        return ok[0], -1
    return -1, ok[0]

def mask_txt (mask):
    return "".join (CORN_CHR[i] for i in range (4) if mask & CORN_BIT[i]) or "-"

#================================================================================================================================#
#=> - Sprite bake -
#================================================================================================================================#

def maker_of (k):
    return BroadleafTreeMaker () if k else PineTreeMaker ()

def bake_stamp (feet, seed):
    rng = random.Random (seed)
    random.seed (seed)
    cw, ch = canv_size ()
    out = Image.new ("RGBA", (cw, ch), (0, 0, 0, 0))
    trees, shadows = [], []
    feet = sorted (feet, key=lambda p: p[1])
    for x, y, k in feet:
        maker = maker_of (k)
        color = maker.getRandomTreeColor ()
        decal = maker.generateTreeDecal (color).transpose (Image.FLIP_LEFT_RIGHT)
        shadow = maker.generateTreeShadow (decal.height)
        trees.append ((decal, x, y))
        if shadow is not None:
            shadows.append ((shadow.transpose (Image.FLIP_LEFT_RIGHT), x - 4, y))
    mask = {}
    for shadow, x, y in shadows:
        paste_shadow (out, shadow, x - shadow.width // 2, y - shadow.height // 2, mask)
    for decal, x, y in trees:
        paste_rgba (out, decal, x - decal.width // 2, y - decal.height + 1)
    return out

def load_tex ():
    if os.path.isfile (TEX_PATH):
        return Image.open (TEX_PATH).convert ("RGBA")
    return Image.new ("RGBA", (64, 64), GND)

def grass_diamond (tex):
    out = Image.new ("RGBA", (DIA_W, DIA_H), (0, 0, 0, 0))
    px, tp = out.load (), tex.load ()
    tw, th = tex.size
    for y in range (DIA_H):
        for x in range (DIA_W):
            if in_diam (x + 0.5, y + 0.5):
                px[x, y] = tp[x % tw, y % th]
    return out

def diam_ring (cx, cy, hw=HW0, hh=HH0):
    return [
        (cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy), (cx, cy - hh)]

def ellip_ring (cx, cy, n=48):
    s = math.sqrt (ELIM)
    pts = []
    for i in range (n + 1):
        a = 2.0 * math.pi * i / n
        pts.append ((cx + math.cos (a) * HW0 * s, cy + math.sin (a) * HH0 * s))
    return pts

def seg_arcs (ml, mr, fl, fr, n=16):
    s = math.sqrt (ELIM)
    spans = ((-0.75 * math.pi, -0.25 * math.pi), (-0.25 * math.pi, 0.25 * math.pi),
        (0.25 * math.pi, 0.75 * math.pi), (0.75 * math.pi, 1.25 * math.pi))
    arcs = []
    for (_bit, fit), (a0, a1) in zip (corn_fit (ml, mr, fl, fr), spans):
        inv = aff_inv (fit)
        pts = []
        for i in range (n + 1):
            a = a0 + (a1 - a0) * i / n
            pts.append (aff_pt (inv, math.cos (a) * HW0 * s, math.sin (a) * HH0 * s))
        arcs.append (pts)
    return arcs

def wide_arcs (ml, mr, fl, fr, n=32):
    arcs = []
    for bit, fit in wide_fit (ml, mr, fl, fr):
        inv = aff_inv (fit)
        pts = []
        for i in range (n + 1):
            nx = -1.0 + 2.0 * i / n
            rx, ry = wide_unrot (nx, wide_yb (nx), bit)
            pts.append (aff_pt (inv, rx * HW0, ry * HH0))
        arcs.append (pts)
    return arcs

def back_apex (ml, mr):
    hl, hhl = marg_hw (ml), marg_hh (ml)
    hr, hhr = marg_hw (mr), marg_hh (mr)
    dy = (-1.0 - hr / hl) / (hr / (hl * hhr) + 1.0 / hhl)
    dx = hr * (1.0 + dy / hhr)
    return dx, dy

def back_edges (cx, cy, ml, mr):
    dx, dy = back_apex (ml, mr)
    return [(cx - marg_hw (ml), cy), (cx + dx, cy + dy), (cx + marg_hw (mr), cy)]

def front_apex (fl, fr):
    hl, hhl = marg_hw (fl), marg_hh (fl)
    hr, hhr = marg_hw (fr), marg_hh (fr)
    dy = (1.0 + hr / hl) / (hr / (hl * hhr) + 1.0 / hhl)
    dx = hr * (1.0 - dy / hhr)
    return dx, dy

def front_edges (cx, cy, fl, fr):
    dx, dy = front_apex (fl, fr)
    return [(cx - marg_hw (fl), cy), (cx + dx, cy + dy), (cx + marg_hw (fr), cy)]

def clamp_m (v):
    return max (M_MIN, min (M_MAX, int (v)))

def cfg_path (name):
    return os.path.join (CFG_DIR, name + CFG_EXT)

def list_cfgs ():
    os.makedirs (CFG_DIR, exist_ok=True)
    return [fn[:-len (CFG_EXT)] for fn in sorted (os.listdir (CFG_DIR)) if fn.endswith (CFG_EXT)]

def sheet_root (name):
    return os.path.join (SHEET_DIR, name or "forest")

def sheet_file (name, den, mix, tag):
    return os.path.join (sheet_root (name), "d%d_%s_%s.png" % (den, MIX_TAG[mix], tag))

def place_file (name, den, mix, tag):
    return os.path.join (sheet_root (name), "d%d_%s_%s_place.png" % (den, MIX_TAG[mix], tag))

def pack_cells (cells, n):
    cw, ch = canv_size ()
    img = Image.new ("RGBA", (n * cw, n * ch), (0, 0, 0, 0))
    for r in range (n):
        for c in range (n):
            img.alpha_composite (cells[r * n + c], (c * cw, r * ch))
    return img

def cut_cell (img, n, r, c):
    cw, ch = canv_size ()
    return img.crop ((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))

def latest_cfg ():
    names = list_cfgs ()
    if not names:
        return ""
    return max (names, key=lambda n: os.path.getmtime (cfg_path (n)))

def save_name (raw):
    name = (raw or "").strip ().replace ("/", "").replace ("\\", "").strip ()
    if name.endswith (CFG_EXT):
        name = name[:-len (CFG_EXT)]
    return "" if name in ("", ".", "..") else name

def write_cfg (path, d):
    os.makedirs (CFG_DIR, exist_ok=True)
    with open (path, "w", encoding="utf-8") as f:
        f.write ("sheet==%s\n" % d["sheet"])
        f.write ("seed==%s\n" % d["seed"])
        f.write ("mix_lo==%s\n" % d["mix_lo"])
        f.write ("mix_hi==%s\n" % d["mix_hi"])
        f.write ("rank==%s\n" % d.get ("rank", ""))
        for pre in KIND_KEY:
            for k in KIND_CFG:
                f.write ("%s_%s==%s\n" % (pre, k, d["%s_%s" % (pre, k)]))

def kind_def ():
    return {
        "d": list (T_DEF), "ml": MB_DEF, "mr": MB_DEF, "fl": MF_DEF, "fr": MF_DEF}

def read_kind (d, pre, legacy):
    src = d
    if legacy and ("%s_d1" % pre) not in d and "d1" in d:
        src = d
        key = lambda k: k
    else:
        key = lambda k: "%s_%s" % (pre, k)
    out = kind_def ()
    out["d"] = [int (src.get (key ("d%d" % (i + 1)), T_DEF[i])) for i in range (N_DEN)]
    back = src.get (key ("back"), src.get ("back", MB_DEF) if legacy else MB_DEF)
    out["ml"] = clamp_m (src.get (key ("back_l"), back))
    out["mr"] = clamp_m (src.get (key ("back_r"), back))
    front = src.get (key ("front"), src.get ("front", MF_DEF) if legacy else MF_DEF)
    out["fl"] = clamp_m (src.get (key ("front_l"), front))
    out["fr"] = clamp_m (src.get (key ("front_r"), front))
    return out

N_MAIN = N_DEN * len (MIX_TXT)

def sheet_id (den, mix):
    return den * len (MIX_TXT) + mix

def sheet_dm (sid):
    return sid // len (MIX_TXT), sid % len (MIX_TXT)

def sheet_lab (sid):
    den, mix = sheet_dm (sid)
    return "%s  %s" % (DEN_TXT[den], MIX_TXT[mix])

def parse_rank (raw):
    out, seen = [], set ()
    for part in (raw or "").split (","):
        part = part.strip ()
        if not part:
            continue
        try:
            sid = int (part)
        except ValueError:
            continue
        if sid < 0 or sid >= N_MAIN or sid in seen:
            continue
        seen.add (sid)
        out.append (sid)
    return out

def read_cfg (path):
    d = {}
    with open (path, encoding="utf-8") as f:
        for line in f:
            line = line.strip ()
            if "==" in line:
                k, v = line.split ("==", 1)
                d[k] = v
    return d

#================================================================================================================================#
#=> - Four-handle count slider -
#================================================================================================================================#

class MultiSlider (tk.Canvas):

    def __init__ (self, master, vals, vmax, command, labels, cols):
        tk.Canvas.__init__ (self, master, height=58, bg="#2a2a2a", highlightthickness=0)
        self.m_v = list (vals)
        self.m_max = vmax
        self.m_cmd = command
        self.m_lb = labels
        self.m_col = cols
        self.m_n = len (vals)
        self.m_hi = -1
        self.bind ("<Configure>", lambda _e: self.paint ())
        self.bind ("<ButtonPress-1>", self.on_press)
        self.bind ("<B1-Motion>", self.on_drag)
        self.bind ("<ButtonRelease-1>", self.on_release)

    def vals (self):
        return list (self.m_v)

    def set_vals (self, vals):
        self.m_v = [max (0, min (self.m_max, int (v))) for v in vals]
        self.order ()
        self.paint ()

    def order (self):
        for i in range (1, self.m_n):
            if self.m_v[i] < self.m_v[i - 1]:
                self.m_v[i] = self.m_v[i - 1]
        for i in range (self.m_n - 2, -1, -1):
            if self.m_v[i] > self.m_v[i + 1]:
                self.m_v[i] = self.m_v[i + 1]

    def track (self):
        w = max (self.winfo_width (), 40)
        return 24, w - 24, 34

    def x_of (self, v):
        x0, x1, _y = self.track ()
        return x0 + (x1 - x0) * v / float (self.m_max)

    def v_of (self, x):
        x0, x1, _y = self.track ()
        t = 0.0 if x1 <= x0 else (x - x0) / float (x1 - x0)
        return int (round (max (0.0, min (1.0, t)) * self.m_max))

    def paint (self):
        self.delete ("all")
        x0, x1, y = self.track ()
        self.create_line (x0, y, x1, y, fill="#666666", width=4)
        for i, v in enumerate (self.m_v):
            x = self.x_of (v)
            self.create_oval (x - 8, y - 8, x + 8, y + 8, fill=self.m_col[i], outline="#111111")
            self.create_text (x, 14, text="%s %d" % (self.m_lb[i], v), fill=self.m_col[i], font=("TkDefaultFont", 9))

    def hit (self, x):
        best, bd = 0, 1e9
        for i, v in enumerate (self.m_v):
            d = abs (self.x_of (v) - x)
            if d < bd:
                best, bd = i, d
        return best

    def on_press (self, ev):
        self.m_hi = self.hit (ev.x)
        self.on_drag (ev)

    def on_drag (self, ev):
        if self.m_hi < 0:
            return
        self.m_v[self.m_hi] = self.v_of (ev.x)
        self.order ()
        self.paint ()

    def on_release (self, _ev):
        self.m_hi = -1
        if self.m_cmd:
            self.m_cmd ()

#================================================================================================================================#
#=> - Sheet rank popup -
#================================================================================================================================#

class SheetRank (tk.Toplevel):

    def __init__ (self, master, order, command):
        tk.Toplevel.__init__ (self, master)
        self.title ("Sheet order")
        self.configure (bg="#2a2a2a")
        self.m_ord = list (order)
        self.m_cmd = command
        self.m_src = None
        self.m_sid = -1
        body = tk.Frame (self, bg="#2a2a2a")
        body.pack (fill=tk.BOTH, expand=True, padx=8, pady=8)
        left = tk.Frame (body, bg="#2a2a2a")
        left.pack (side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        right = tk.Frame (body, bg="#2a2a2a")
        right.pack (side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Label (left, text="Ordering", bg="#2a2a2a", fg="#eeeeee").pack (anchor=tk.W)
        tk.Label (right, text="Not used", bg="#2a2a2a", fg="#eeeeee").pack (anchor=tk.W)
        self.m_use = tk.Listbox (left, height=16, width=22, bg="#1e1e1e", fg="#eeeeee",
            selectbackground="#446688", exportselection=False, activestyle="none")
        self.m_off = tk.Listbox (right, height=16, width=22, bg="#1e1e1e", fg="#eeeeee",
            selectbackground="#446688", exportselection=False, activestyle="none")
        self.m_use.pack (fill=tk.BOTH, expand=True)
        self.m_off.pack (fill=tk.BOTH, expand=True)
        for box in (self.m_use, self.m_off):
            box.bind ("<ButtonPress-1>", self.on_press)
            box.bind ("<ButtonRelease-1>", self.on_release)
        tk.Button (self, text="Close", command=self.destroy).pack (pady=(0, 8))
        self.fill ()
        self.transient (master)
        self.grab_set ()

    def unused (self):
        used = set (self.m_ord)
        return [sid for sid in range (N_MAIN) if sid not in used]

    def fill (self):
        self.m_use.delete (0, tk.END)
        self.m_off.delete (0, tk.END)
        for i, sid in enumerate (self.m_ord):
            self.m_use.insert (tk.END, "%d  %s" % (i + 1, sheet_lab (sid)))
        for sid in self.unused ():
            self.m_off.insert (tk.END, sheet_lab (sid))

    def sid_at (self, box, idx):
        if box is self.m_use:
            if 0 <= idx < len (self.m_ord):
                return self.m_ord[idx]
            return -1
        off = self.unused ()
        if 0 <= idx < len (off):
            return off[idx]
        return -1

    def on_press (self, ev):
        box = ev.widget
        idx = box.nearest (ev.y)
        self.m_src = box
        self.m_sid = self.sid_at (box, idx)
        if self.m_sid >= 0:
            box.selection_clear (0, tk.END)
            box.selection_set (idx)

    def drop_at (self, box, y):
        if box.size () == 0:
            return 0
        idx = box.nearest (y)
        bb = box.bbox (idx)
        if bb and y > bb[1] + bb[3] // 2:
            idx += 1
        return idx

    def on_release (self, ev):
        sid, src = self.m_sid, self.m_src
        self.m_src, self.m_sid = None, -1
        if sid < 0 or src is None:
            return
        dest = self.winfo_containing (ev.x_root, ev.y_root)
        if dest not in (self.m_use, self.m_off):
            return
        if dest is self.m_off:
            if sid in self.m_ord:
                self.m_ord.remove (sid)
        else:
            y = dest.winfo_pointery () - dest.winfo_rooty ()
            at = self.drop_at (dest, y)
            if sid in self.m_ord:
                old = self.m_ord.index (sid)
                self.m_ord.pop (old)
                if at > old:
                    at -= 1
            at = max (0, min (at, len (self.m_ord)))
            self.m_ord.insert (at, sid)
        self.fill ()
        if self.m_cmd:
            self.m_cmd (list (self.m_ord))

#================================================================================================================================#
#=> - ForestPlace -
#================================================================================================================================#

class ForestPlace:

    def __init__ (self):
        self.m_n = N_DEF
        self.m_den = 0
        self.m_sd = 1
        self.m_mix = 0
        self.m_mxlo = MX_LO
        self.m_mxhi = MX_HI
        self.m_tk = 0
        self.m_mode = 0
        self.m_cr = 0
        self.m_cc = 0
        self.m_kd = [kind_def (), kind_def ()]
        self.m_ml = MB_DEF
        self.m_mr = MB_DEF
        self.m_fl = MF_DEF
        self.m_fr = MF_DEF
        self.m_cfg = ""
        self.m_ord = []
        self.m_feet = {}
        self.m_spr = {}
        self.m_ph = None
        self.m_hit = None
        self.m_fo = [[1 for c in range (N_CORN)] for r in range (N_CORN)]
        for r, c in ((3, 3), (1, 5), (5, 1), (6, 6)):
            self.m_fo[r][c] = 0
        self.m_tex = load_tex ()
        self.m_gnd = grass_diamond (self.m_tex)
        self.m_root = tk.Tk ()
        self.m_root.title ("Forest place")
        self.m_root.geometry ("%dx%d" % (CAN_W, CAN_H + 180))
        self.build ()
        self.load_latest ()
        self.rebuild ()

    def build (self):
        top = tk.Frame (self.m_root)
        top.pack (side=tk.TOP, fill=tk.X, padx=4, pady=(4, 1))
        self.m_bd = tk.Button (top, text=self.den_txt (), width=12, command=self.on_den)
        self.m_bd.pack (side=tk.LEFT, padx=2)
        tk.Label (top, text="Sheet").pack (side=tk.LEFT, padx=(10, 2))
        self.m_nv = tk.StringVar (value=str (self.m_n))
        self.m_ne = tk.Entry (top, textvariable=self.m_nv, width=4)
        self.m_ne.pack (side=tk.LEFT, padx=2)
        self.m_ne.bind ("<Return>", self.on_sheet)
        self.m_ne.bind ("<FocusOut>", self.on_sheet)
        tk.Label (top, text="Show").pack (side=tk.LEFT, padx=(10, 2))
        self.m_mv = tk.StringVar (value=MODE_TXT[0])
        self.m_md = ttk.Combobox (top, textvariable=self.m_mv, values=MODE_TXT, width=14, state="readonly")
        self.m_md.pack (side=tk.LEFT, padx=2)
        self.m_md.bind ("<<ComboboxSelected>>", self.on_mode)
        tk.Label (top, text="Tree").pack (side=tk.LEFT, padx=(10, 2))
        self.m_kv = tk.StringVar (value=KIND_TXT[0])
        self.m_kdbox = tk.OptionMenu (top, self.m_kv, *KIND_TXT, command=lambda _v: self.on_kind ())
        self.m_kdbox.config (bg="#9fd4ff", activebackground="#bfe4ff", highlightthickness=0, width=10)
        self.m_kdbox["menu"].config (bg="#9fd4ff", activebackground="#bfe4ff")
        self.m_kdbox.pack (side=tk.LEFT, padx=2)
        self.m_lb = tk.Label (top, text="", anchor=tk.W)
        self.m_lb.pack (side=tk.LEFT, padx=10)
        tk.Button (top, text="Exit", command=self.m_root.destroy).pack (side=tk.RIGHT, padx=2)
        self.m_cv = tk.StringVar (value="")
        self.m_cd = ttk.Combobox (top, textvariable=self.m_cv, values=list_cfgs (), width=14, state="readonly")
        self.m_cd.pack (side=tk.RIGHT, padx=2)
        self.m_cd.bind ("<Button-1>", lambda _e: self.m_cd.config (values=list_cfgs ()))
        self.m_cd.bind ("<<ComboboxSelected>>", self.on_load)
        tk.Button (top, text="Save as", width=8, command=self.on_save).pack (side=tk.RIGHT, padx=2)
        tk.Button (top, text="Generate", width=9, bg="#ffb3b3", activebackground="#ffd0d0",
            command=self.on_gen).pack (side=tk.RIGHT, padx=2)
        tk.Button (top, text="Order", width=7, command=self.on_rank).pack (side=tk.RIGHT, padx=2)
        row = tk.Frame (self.m_root)
        row.pack (side=tk.TOP, fill=tk.X, padx=4, pady=(2, 1))
        self.m_tl = tk.Label (row, text="Pine trees")
        self.m_tl.pack (side=tk.LEFT, padx=(2, 6))
        self.m_sl = MultiSlider (row, T_DEF, T_MAX, self.on_counts, DEN_TXT, DEN_COL)
        self.m_sl.pack (side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        mrow = tk.Frame (self.m_root)
        mrow.pack (side=tk.TOP, fill=tk.X, padx=4, pady=(1, 1))
        self.m_lv = tk.IntVar (value=self.m_ml)
        tk.Scale (
            mrow, from_=M_MIN, to=M_MAX, orient=tk.HORIZONTAL, length=180, variable=self.m_lv,
            label="Back L", command=lambda _v: self.on_back_l ()).pack (side=tk.LEFT, padx=(2, 6))
        self.m_rv = tk.IntVar (value=self.m_mr)
        tk.Scale (
            mrow, from_=M_MIN, to=M_MAX, orient=tk.HORIZONTAL, length=180, variable=self.m_rv,
            label="Back R", command=lambda _v: self.on_back_r ()).pack (side=tk.LEFT, padx=6)
        self.m_flv = tk.IntVar (value=self.m_fl)
        tk.Scale (
            mrow, from_=M_MIN, to=M_MAX, orient=tk.HORIZONTAL, length=180, variable=self.m_flv,
            label="Front L", command=lambda _v: self.on_front_l ()).pack (side=tk.LEFT, padx=6)
        self.m_frv = tk.IntVar (value=self.m_fr)
        tk.Scale (
            mrow, from_=M_MIN, to=M_MAX, orient=tk.HORIZONTAL, length=180, variable=self.m_frv,
            label="Front R", command=lambda _v: self.on_front_r ()).pack (side=tk.LEFT, padx=6)
        mixrow = tk.Frame (self.m_root)
        mixrow.pack (side=tk.TOP, fill=tk.X, padx=4, pady=(1, 1))
        tk.Label (mixrow, text="Broadleaf %").pack (side=tk.LEFT, padx=(2, 6))
        self.m_ms = MultiSlider (mixrow, (MX_LO, MX_HI), 100, self.on_mix_pct, MIX_SL_TXT, MIX_SL_COL)
        self.m_ms.pack (side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        self.m_row3 = tk.Frame (self.m_root)
        self.m_row3.pack (side=tk.TOP, fill=tk.X, padx=4, pady=(1, 4))
        self.m_gd = tk.IntVar (value=1)
        self.m_ft = tk.IntVar (value=1)
        self.m_sg = tk.IntVar (value=0)
        self.m_fs = tk.IntVar (value=0)
        self.m_sh = {}
        self.m_shk = None
        self.build_row3 ()
        self.m_can = tk.Canvas (self.m_root, width=CAN_W, height=CAN_H, bg="#222222", highlightthickness=0)
        self.m_can.pack (side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind ("<Configure>", lambda _e: self.redraw ())
        self.m_can.bind ("<Button-1>", self.on_click)

    def den_txt (self):
        return "Density %s" % DEN_TXT[self.m_den]

    def cell_txt (self):
        return "Cell %d,%d" % (self.m_cr, self.m_cc)

    def build_row3 (self):
        for w in self.m_row3.winfo_children ():
            w.destroy ()
        if self.m_mode == 0:
            tk.Button (self.m_row3, text="Reroll", width=8, command=self.on_roll).pack (side=tk.LEFT, padx=2)
            tk.Checkbutton (self.m_row3, text="Guides", variable=self.m_gd, command=self.redraw).pack (side=tk.LEFT, padx=6)
        elif self.m_mode == 1:
            self.mix_menu ()
            tk.Button (self.m_row3, text="Reroll", width=8, command=self.on_roll).pack (side=tk.LEFT, padx=2)
            tk.Checkbutton (self.m_row3, text="From sheets", variable=self.m_fs, command=self.redraw).pack (
                side=tk.LEFT, padx=6)
        elif self.m_mode == 2:
            self.m_bc = tk.Button (self.m_row3, text=self.cell_txt (), width=12, command=self.on_cell)
            self.m_bc.pack (side=tk.LEFT, padx=2)
            self.m_bm = tk.Button (self.m_row3, text="Mix %s" % MIX_TXT[self.m_mix], width=14, command=self.on_mix)
            self.m_bm.pack (side=tk.LEFT, padx=2)
            tk.Button (self.m_row3, text="Reroll", width=8, command=self.on_roll).pack (side=tk.LEFT, padx=2)
            tk.Checkbutton (self.m_row3, text="Guides", variable=self.m_gd, command=self.redraw).pack (side=tk.LEFT, padx=6)
            tk.Checkbutton (self.m_row3, text="Feet", variable=self.m_ft, command=self.redraw).pack (side=tk.LEFT, padx=6)
        elif self.m_mode in (3, 4, 5):
            self.m_bm = tk.Button (self.m_row3, text="Mix %s" % MIX_TXT[self.m_mix], width=14, command=self.on_mix)
            self.m_bm.pack (side=tk.LEFT, padx=2)
            tk.Button (self.m_row3, text="Reroll", width=8, command=self.on_roll).pack (side=tk.LEFT, padx=2)
            tk.Checkbutton (self.m_row3, text="Guides", variable=self.m_gd, command=self.redraw).pack (side=tk.LEFT, padx=6)
            tk.Checkbutton (self.m_row3, text="Feet", variable=self.m_ft, command=self.redraw).pack (side=tk.LEFT, padx=6)
            tk.Checkbutton (self.m_row3, text="Margin seg", variable=self.m_sg, command=self.on_seg).pack (side=tk.LEFT, padx=6)
        else:
            self.mix_menu ()
            tk.Button (self.m_row3, text="Reroll", width=8, command=self.on_roll).pack (side=tk.LEFT, padx=2)
            tk.Checkbutton (self.m_row3, text="Margin seg", variable=self.m_sg, command=self.on_seg).pack (side=tk.LEFT, padx=6)
            tk.Checkbutton (self.m_row3, text="From sheets", variable=self.m_fs, command=self.redraw).pack (
                side=tk.LEFT, padx=6)

    def mix_menu (self):
        tk.Label (self.m_row3, text="Mix").pack (side=tk.LEFT, padx=(2, 2))
        self.m_xv = tk.StringVar (value=MIX_TXT[self.m_mix])
        self.m_xd = ttk.Combobox (self.m_row3, textvariable=self.m_xv, values=MIX_TXT, width=12, state="readonly")
        self.m_xd.pack (side=tk.LEFT, padx=2)
        self.m_xd.bind ("<<ComboboxSelected>>", self.on_mix_pick)

    def counts (self, k=None):
        if k is None or k == self.m_tk:
            return self.m_sl.vals ()
        return list (self.m_kd[k]["d"])

    def marg (self, k=None):
        if k is None or k == self.m_tk:
            return self.m_ml, self.m_mr, self.m_fl, self.m_fr
        d = self.m_kd[k]
        return d["ml"], d["mr"], d["fl"], d["fr"]

    def mix_kinds (self):
        if self.m_mix >= 2:
            return (0, 1)
        return (self.m_mix,)

    def mix_pct (self):
        return self.m_mxhi if self.m_mix == 3 else self.m_mxlo

    def mix_n (self, den):
        bp = self.mix_pct ()
        np, nb = self.counts (0)[den], self.counts (1)[den]
        if bp <= 0:
            return np, 0
        if bp >= 100:
            return 0, nb
        f = bp / 100.0
        n_p = min (np, int (round (nb * (1.0 - f) / f)))
        n_b = min (nb, int (round (n_p * f / (1.0 - f))))
        return n_p, n_b

    def feet_of (self, den, r, c, k=None):
        if k is None:
            k = self.m_tk
        ml, mr, fl, fr = self.marg (k)
        key = (k, den, r, c, self.m_sd, ml, mr, fl, fr)
        if key not in self.m_feet:
            self.m_feet[key] = place_feet (
                T_MAX, cell_seed (den, r, c, self.m_sd) + 7919 * k, ml, mr, fl, fr)
        n = self.counts (k)[den]
        return self.m_feet[key][:n]

    def stamp_feet (self, den, r, c, mask=None, cut=False):
        out = []
        lim = self.mix_n (den) if self.m_mix >= 2 else None
        for k in self.mix_kinds ():
            feet = self.feet_of (den, r, c, k)
            if lim is not None:
                feet = feet[:lim[k]]
            if mask is not None:
                ml, mr, fl, fr = self.marg (k)
                if cut and one_bit (mask):
                    feet = keep_wide (feet, mask, bool (self.m_sg.get ()), ml, mr, fl, fr)
                elif cut:
                    feet = self.keep_cut (feet, mask, k)
                elif one_bit (mask):
                    feet = cull_wide (feet, mask, bool (self.m_sg.get ()), ml, mr, fl, fr)
                else:
                    feet = cull_feet (feet, mask, bool (self.m_sg.get ()), ml, mr, fl, fr)
            out.extend ((x, y, k) for x, y in feet)
        return out

    def stamp_of (self, den, r, c):
        key = ("s", den, self.m_mix, self.m_mxlo, self.m_mxhi, r, c, self.m_sd,
            tuple (self.counts (k)[den] for k in range (N_KIND)),
            tuple (self.marg (k) for k in range (N_KIND)))
        if key not in self.m_spr:
            self.m_spr[key] = bake_stamp (
                self.stamp_feet (den, r, c), cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix)
        return self.m_spr[key]

    def corn_feet (self, den, r, c, mask):
        ml, mr, fl, fr = self.marg ()
        return cull_feet (
            self.feet_of (den, r, c), mask, bool (self.m_sg.get ()), ml, mr, fl, fr)

    def wide_feet (self, den, r, c, bit):
        ml, mr, fl, fr = self.marg ()
        return cull_wide (self.feet_of (den, r, c), bit, bool (self.m_sg.get ()), ml, mr, fl, fr)

    def keep_cut (self, feet, mask, k=None):
        ml, mr, fl, fr = self.marg (k)
        seg = bool (self.m_sg.get ())
        out = []
        for x, y in feet:
            bit = corn_seg (x, y, ml, mr, fl, fr) if seg else corn_of (x, y)
            if not (bit & mask):
                out.append ((x, y))
        return out

    def cut_feet (self, den, r, c, mask):
        return self.keep_cut (self.feet_of (den, r, c), mask)

    def wide_cut (self, den, r, c, bit):
        ml, mr, fl, fr = self.marg ()
        return keep_wide (self.feet_of (den, r, c), bit, bool (self.m_sg.get ()), ml, mr, fl, fr)

    def corn_stamp (self, den, r, c, mask):
        key = ("c", den, self.m_mix, self.m_mxlo, self.m_mxhi, r, c, mask, self.m_sd,
            tuple (self.counts (k)[den] for k in range (N_KIND)),
            tuple (self.marg (k) for k in range (N_KIND)), int (self.m_sg.get ()))
        if key not in self.m_spr:
            self.m_spr[key] = bake_stamp (
                self.stamp_feet (den, r, c, mask), cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix)
        return self.m_spr[key]

    def edit_corn_stamp (self, den, r, c, mask):
        key = ("e", den, self.m_tk, r, c, mask, self.m_sd, self.counts ()[den],
            self.marg (), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = [(x, y, self.m_tk) for x, y in self.corn_feet (den, r, c, mask)]
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_tk)
        return self.m_spr[key]

    def edit_wide_stamp (self, den, r, c, bit):
        key = ("w", den, self.m_tk, r, c, bit, self.m_sd, self.counts ()[den],
            self.marg (), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = [(x, y, self.m_tk) for x, y in self.wide_feet (den, r, c, bit)]
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_tk)
        return self.m_spr[key]

    def cut_stamp (self, den, r, c, mask):
        key = ("u", den, self.m_mix, self.m_mxlo, self.m_mxhi, r, c, mask, self.m_sd,
            tuple (self.counts (k)[den] for k in range (N_KIND)),
            tuple (self.marg (k) for k in range (N_KIND)), int (self.m_sg.get ()))
        if key not in self.m_spr:
            self.m_spr[key] = bake_stamp (
                self.stamp_feet (den, r, c, mask, True), cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix)
        return self.m_spr[key]

    def edit_cut_stamp (self, den, r, c, mask):
        key = ("k", den, self.m_tk, r, c, mask, self.m_sd, self.counts ()[den],
            self.marg (), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = [(x, y, self.m_tk) for x, y in self.cut_feet (den, r, c, mask)]
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_tk)
        return self.m_spr[key]

    def side_feet (self, den, r, c, side, bump=False):
        out = []
        lim = self.mix_n (den) if self.m_mix >= 2 else None
        for k in self.mix_kinds ():
            feet = self.feet_of (den, r, c, k)
            if lim is not None:
                feet = feet[:lim[k]]
            ml, mr, fl, fr = self.marg (k)
            seg = bool (self.m_sg.get ())
            if bump:
                feet = cull_bump (feet, side, seg, ml, mr, fl, fr)
            else:
                feet = keep_dent (feet, side, seg, ml, mr, fl, fr)
            out.extend ((x, y, k) for x, y in feet)
        return out

    def edit_side_feet (self, den, r, c, side, bump=False):
        ml, mr, fl, fr = self.marg ()
        feet = self.feet_of (den, r, c)
        if bump:
            return cull_bump (feet, side, bool (self.m_sg.get ()), ml, mr, fl, fr)
        return keep_dent (feet, side, bool (self.m_sg.get ()), ml, mr, fl, fr)

    def dent_stamp (self, den, r, c, side):
        key = ("d", den, self.m_mix, self.m_mxlo, self.m_mxhi, r, c, side, self.m_sd,
            tuple (self.counts (k)[den] for k in range (N_KIND)),
            tuple (self.marg (k) for k in range (N_KIND)), int (self.m_sg.get ()))
        if key not in self.m_spr:
            self.m_spr[key] = bake_stamp (
                self.side_feet (den, r, c, side), cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix)
        return self.m_spr[key]

    def bump_stamp (self, den, r, c, mask):
        key = ("p", den, self.m_mix, self.m_mxlo, self.m_mxhi, r, c, mask, self.m_sd,
            tuple (self.counts (k)[den] for k in range (N_KIND)),
            tuple (self.marg (k) for k in range (N_KIND)), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = []
            seen = set ()
            for side in range (4):
                if mask & (1 << side):
                    for ft in self.side_feet (den, r, c, side, True):
                        if ft[:2] not in seen:
                            seen.add (ft[:2])
                            feet.append (ft)
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix)
        return self.m_spr[key]

    def edit_dent_stamp (self, den, r, c, side):
        key = ("D", den, self.m_tk, r, c, side, self.m_sd, self.counts ()[den],
            self.marg (), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = [(x, y, self.m_tk) for x, y in self.edit_side_feet (den, r, c, side)]
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_tk)
        return self.m_spr[key]

    def edit_bump_stamp (self, den, r, c, side):
        key = ("P", den, self.m_tk, r, c, side, self.m_sd, self.counts ()[den],
            self.marg (), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = [(x, y, self.m_tk) for x, y in self.edit_side_feet (den, r, c, side, True)]
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_tk)
        return self.m_spr[key]

    def edit_wide_cut (self, den, r, c, bit):
        key = ("q", den, self.m_tk, r, c, bit, self.m_sd, self.counts ()[den],
            self.marg (), int (self.m_sg.get ()))
        if key not in self.m_spr:
            feet = [(x, y, self.m_tk) for x, y in self.wide_cut (den, r, c, bit)]
            self.m_spr[key] = bake_stamp (feet, cell_seed (den, r, c, self.m_sd) + 17 * self.m_tk)
        return self.m_spr[key]

    def cfg_dict (self):
        self.m_kd[self.m_tk]["d"] = self.m_sl.vals ()
        self.m_kd[self.m_tk]["ml"] = self.m_ml
        self.m_kd[self.m_tk]["mr"] = self.m_mr
        self.m_kd[self.m_tk]["fl"] = self.m_fl
        self.m_kd[self.m_tk]["fr"] = self.m_fr
        self.m_mxlo, self.m_mxhi = self.m_ms.vals ()
        d = {"sheet": self.m_n, "seed": self.m_sd, "mix_lo": self.m_mxlo, "mix_hi": self.m_mxhi,
            "rank": ",".join (str (sid) for sid in self.m_ord)}
        for i, pre in enumerate (KIND_KEY):
            k = self.m_kd[i]
            d["%s_d1" % pre] = k["d"][0]
            d["%s_d2" % pre] = k["d"][1]
            d["%s_d3" % pre] = k["d"][2]
            d["%s_d4" % pre] = k["d"][3]
            d["%s_back_l" % pre] = k["ml"]
            d["%s_back_r" % pre] = k["mr"]
            d["%s_front_l" % pre] = k["fl"]
            d["%s_front_r" % pre] = k["fr"]
        return d

    def show_kind (self):
        d = self.m_kd[self.m_tk]
        self.m_ml, self.m_mr, self.m_fl, self.m_fr = d["ml"], d["mr"], d["fl"], d["fr"]
        self.m_sl.set_vals (d["d"])
        self.m_lv.set (self.m_ml)
        self.m_rv.set (self.m_mr)
        self.m_flv.set (self.m_fl)
        self.m_frv.set (self.m_fr)
        self.m_kv.set (KIND_TXT[self.m_tk])
        self.m_tl.config (text="%s trees" % KIND_TXT[self.m_tk])
        self.m_root.title ("Forest place  %s" % KIND_TXT[self.m_tk])

    def apply_cfg (self, d):
        self.m_n = max (N_MIN, min (N_MAX, int (d.get ("sheet", N_DEF))))
        self.m_nv.set (str (self.m_n))
        self.m_kd[0] = read_kind (d, "pine", True)
        self.m_kd[1] = read_kind (d, "broadleaf", False)
        self.show_kind ()
        self.m_sd = max (1, int (d.get ("seed", 1)))
        old = d.get ("mix", MX_HI)
        self.m_mxlo = max (0, min (100, int (d.get ("mix_lo", MX_LO))))
        self.m_mxhi = max (0, min (100, int (d.get ("mix_hi", old))))
        if self.m_mxlo > self.m_mxhi:
            self.m_mxlo, self.m_mxhi = self.m_mxhi, self.m_mxlo
        self.m_ms.set_vals ((self.m_mxlo, self.m_mxhi))
        self.m_cr = min (self.m_cr, self.m_n - 1)
        self.m_cc = min (self.m_cc, self.m_n - 1)
        self.m_ord = parse_rank (d.get ("rank", ""))

    def load_latest (self):
        name = latest_cfg ()
        if name:
            self.load_cfg (name)

    def load_cfg (self, name):
        path = cfg_path (name)
        if not os.path.isfile (path):
            return
        self.apply_cfg (read_cfg (path))
        self.m_cfg = name
        self.m_cv.set (name)
        self.rebuild ()

    def on_load (self, _ev=None):
        name = self.m_cv.get ()
        if name:
            self.load_cfg (name)

    def on_save (self):
        name = save_name (simpledialog.askstring (
            "Save as", "Config name:", initialvalue=self.m_cfg or "forest", parent=self.m_root))
        if not name:
            return
        write_cfg (cfg_path (name), self.cfg_dict ())
        self.m_cfg = name
        self.m_cv.set (name)
        self.m_cd.config (values=list_cfgs ())
        self.m_sh = {}
        self.m_shk = None

    def on_rank (self):
        SheetRank (self.m_root, self.m_ord, self.on_rank_set)

    def on_rank_set (self, order):
        self.m_ord = list (order)

    def on_gen (self):
        self.cfg_dict ()
        name = self.m_cfg or "forest"
        root = sheet_root (name)
        os.makedirs (root, exist_ok=True)
        mix0, den0 = self.m_mix, self.m_den
        n = self.m_n
        done = 0
        total = N_DEN * len (MIX_TXT)
        try:
            for den in range (N_DEN):
                for mix in range (len (MIX_TXT)):
                    self.m_mix = mix
                    self.write_pack (name, den, mix, n)
                    done += 1
                    self.m_lb.config (text="Generate %d / %d" % (done, total))
                    self.m_root.update_idletasks ()
            with open (os.path.join (root, "sheets.cfg"), "w", encoding="utf-8") as f:
                cw, ch = canv_size ()
                f.write ("sheet==%d\ncell_w==%d\ncell_h==%d\nseg==%d\n" % (n, cw, ch, int (self.m_sg.get ())))
                f.write ("place==kind\n")
        finally:
            self.m_mix, self.m_den = mix0, den0
            self.m_spr.clear ()
            self.m_sh = {}
            self.m_shk = None
        self.redraw ()
        self.m_lb.config (text="Generated %d sheets for %s" % (total * 41, name))

    def write_pack (self, name, den, mix, n):
        jobs = [("main", None)]
        jobs += [("add%02d" % mask, mask) for mask in range (N_MASK)]
        jobs += [("cut%02d" % mask, mask) for mask in range (N_MASK)]
        jobs += [("dent%d" % side, side) for side in range (4)]
        jobs += [("bump%d" % side, side) for side in range (4)]
        for tag, arg in jobs:
            cells, places = [], []
            for r in range (n):
                for c in range (n):
                    feet = self.cell_feet (den, r, c, tag, arg)
                    seed = cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix
                    cells.append (forest_bake.bake (feet, seed, canv_size ()))
                    places.append (forest_bake.place (feet, canv_size ()))
            pack_cells (cells, n).save (sheet_file (name, den, mix, tag))
            pack_cells (places, n).save (place_file (name, den, mix, tag))
        self.m_spr.clear ()

    def cell_feet (self, den, r, c, tag, arg):
        if tag == "main":
            return self.stamp_feet (den, r, c)
        if tag.startswith ("add"):
            return self.stamp_feet (den, r, c, arg)
        if tag.startswith ("cut"):
            return self.stamp_feet (den, r, c, arg, True)
        if tag.startswith ("dent"):
            return self.side_feet (den, r, c, arg)
        feet, seen = [], set ()
        for ft in self.side_feet (den, r, c, arg, True):
            if ft[:2] not in seen:
                seen.add (ft[:2])
                feet.append (ft)
        return feet

    def gen_cell (self, den, r, c, tag, arg):
        seed = cell_seed (den, r, c, self.m_sd) + 17 * self.m_mix
        return forest_bake.bake (self.cell_feet (den, r, c, tag, arg), seed, canv_size ())

    def sheet_ok (self):
        path = os.path.join (sheet_root (self.m_cfg), "sheets.cfg")
        if not os.path.isfile (path):
            return False
        d = read_cfg (path)
        cw, ch = canv_size ()
        return int (d.get ("sheet", 0)) == self.m_n and int (d.get ("cell_w", 0)) == cw and int (d.get ("cell_h", 0)) == ch

    def sheet_cell (self, tag, r, c):
        key = (self.m_cfg, self.m_den, self.m_mix, self.m_n)
        if self.m_shk != key:
            self.m_sh = {}
            self.m_shk = key
        ck = (tag, r, c)
        if ck not in self.m_sh:
            path = sheet_file (self.m_cfg, self.m_den, self.m_mix, tag)
            img = Image.open (path).convert ("RGBA")
            self.m_sh[ck] = cut_cell (img, self.m_n, r, c)
        return self.m_sh[ck]

    def use_sheets (self):
        return bool (self.m_fs.get ()) and self.sheet_ok ()

    def join_cells (self, cells):
        cw, ch = canv_size ()
        out = Image.new ("RGBA", (cw, ch), (0, 0, 0, 0))
        for cell in cells:
            out.alpha_composite (cell)
        return out

    def on_back_l (self):
        ml = clamp_m (self.m_lv.get ())
        if ml == self.m_ml:
            return
        self.m_ml = ml
        self.m_kd[self.m_tk]["ml"] = ml
        self.rebuild ()

    def on_back_r (self):
        mr = clamp_m (self.m_rv.get ())
        if mr == self.m_mr:
            return
        self.m_mr = mr
        self.m_kd[self.m_tk]["mr"] = mr
        self.rebuild ()

    def on_front_l (self):
        fl = clamp_m (self.m_flv.get ())
        if fl == self.m_fl:
            return
        self.m_fl = fl
        self.m_kd[self.m_tk]["fl"] = fl
        self.rebuild ()

    def on_front_r (self):
        fr = clamp_m (self.m_frv.get ())
        if fr == self.m_fr:
            return
        self.m_fr = fr
        self.m_kd[self.m_tk]["fr"] = fr
        self.rebuild ()

    def on_kind (self, _ev=None):
        self.m_kd[self.m_tk]["d"] = self.m_sl.vals ()
        self.m_kd[self.m_tk]["ml"] = self.m_ml
        self.m_kd[self.m_tk]["mr"] = self.m_mr
        self.m_kd[self.m_tk]["fl"] = self.m_fl
        self.m_kd[self.m_tk]["fr"] = self.m_fr
        self.m_tk = KIND_TXT.index (self.m_kv.get ())
        if self.m_mix < 2:
            self.m_mix = self.m_tk
            if self.m_mode in (1, 6) and hasattr (self, "m_xv"):
                self.m_xv.set (MIX_TXT[self.m_mix])
            elif hasattr (self, "m_bm") and self.m_bm.winfo_exists ():
                self.m_bm.config (text="Mix %s" % MIX_TXT[self.m_mix])
        self.show_kind ()
        self.rebuild ()

    def rebuild (self):
        self.m_feet.clear ()
        self.m_spr.clear ()
        self.redraw ()

    def on_den (self):
        self.m_den = (self.m_den + 1) % N_DEN
        self.m_bd.config (text=self.den_txt ())
        self.redraw ()

    def on_sheet (self, _ev=None):
        try:
            n = int (self.m_nv.get ())
        except ValueError:
            n = self.m_n
        n = max (N_MIN, min (N_MAX, n))
        self.m_nv.set (str (n))
        if n == self.m_n:
            return
        self.m_n = n
        self.m_cr = min (self.m_cr, n - 1)
        self.m_cc = min (self.m_cc, n - 1)
        self.rebuild ()

    def on_mode (self, _ev=None):
        self.m_mode = MODE_TXT.index (self.m_mv.get ())
        self.build_row3 ()
        self.redraw ()

    def on_counts (self):
        self.m_kd[self.m_tk]["d"] = self.m_sl.vals ()
        self.m_spr.clear ()
        self.redraw ()

    def on_mix (self):
        self.m_mix = (self.m_mix + 1) % len (MIX_TXT)
        self.m_bm.config (text="Mix %s" % MIX_TXT[self.m_mix])
        self.redraw ()

    def on_mix_pick (self, _ev=None):
        self.m_mix = MIX_TXT.index (self.m_xv.get ())
        self.redraw ()

    def on_mix_pct (self):
        lo, hi = self.m_ms.vals ()
        if lo == self.m_mxlo and hi == self.m_mxhi:
            return
        self.m_mxlo, self.m_mxhi = lo, hi
        self.m_spr.clear ()
        self.redraw ()

    def on_roll (self):
        self.m_sd += 1
        self.rebuild ()

    def on_seg (self):
        self.rebuild ()

    def on_cell (self):
        self.m_cc += 1
        if self.m_cc >= self.m_n:
            self.m_cc = 0
            self.m_cr = (self.m_cr + 1) % self.m_n
        self.m_bc.config (text=self.cell_txt ())
        self.redraw ()

    def board_n (self):
        if self.m_mode == 2:
            return 1
        if self.m_mode == 6:
            return N_CORN
        return self.m_n if self.m_mode == 0 else self.m_n * 2

    def fo_bytes (self):
        return bytes (self.m_fo[r][c] for r in range (N_CORN) for c in range (N_CORN))

    def on_click (self, ev):
        if self.m_mode != 6 or not self.m_hit:
            return
        ox, oy, z, minx, miny = self.m_hit
        if z < 1:
            return
        ix, iy = (ev.x - ox) // z, (ev.y - oy) // z
        cells = [(r + c, c - r, r, c) for r in range (N_CORN) for c in range (N_CORN)]
        cells.sort (reverse=True)
        for _v, _u, r, c in cells:
            tx, ty = tile_xy (r, c)
            gx, gy = tx - HW0 - minx + 4, ty - HH0 - miny + 4
            lx, ly = ix - gx, iy - gy
            if 0 <= lx < DIA_W and 0 <= ly < DIA_H and in_diam (lx + 0.5, ly + 0.5):
                self.m_fo[r][c] = 0 if self.m_fo[r][c] else 1
                self.redraw ()
                return

    def redraw (self):
        if not hasattr (self, "m_can"):
            return
        cw, ch = canv_size ()
        dcx, dcy = dia_ctr ()
        if self.m_mode in (3, 4):
            bw, bh = 8 + 5 * (cw + 8) + 16, 8 + 4 * (ch + 18)
            minx = miny = 0
            bn = 4
        elif self.m_mode == 5:
            bw, bh = 8 + 4 * (cw + 8), 8 + 2 * (ch + 18)
            minx = miny = 0
            bn = 4
        else:
            bn = self.board_n ()
            xs, ys = [], []
            for r in range (bn):
                for c in range (bn):
                    tx, ty = tile_xy (r, c)
                    xs += [tx - dcx, tx - dcx + cw]
                    ys += [ty - dcy, ty - dcy + ch]
            minx, maxx = min (xs), max (xs)
            miny, maxy = min (ys), max (ys)
            bw, bh = maxx - minx + 8, maxy - miny + 8
        img = Image.new ("RGBA", (bw, bh), BG)
        if self.m_mode == 0:
            self.paint_dist (img, minx, miny)
        elif self.m_mode == 1:
            self.paint_tile (img, minx, miny)
        elif self.m_mode == 2:
            self.paint_one (img, minx, miny)
        elif self.m_mode == 3:
            self.paint_corn (img)
        elif self.m_mode == 4:
            self.paint_corn (img, True)
        elif self.m_mode == 5:
            self.paint_line (img)
        else:
            self.paint_cmap (img, minx, miny)
        can_w = max (self.m_can.winfo_width (), 40)
        can_h = max (self.m_can.winfo_height (), 40)
        zmax = 8.0 if self.m_mode in (2, 3, 4, 5) else 4.0
        z = int (min (can_w / float (bw), can_h / float (bh), zmax))
        z = max (z, 1)
        img = img.resize ((bw * z, bh * z), Image.NEAREST)
        self.m_ph = ImageTk.PhotoImage (img)
        self.m_can.delete ("all")
        self.m_can.create_image (can_w // 2, can_h // 2, image=self.m_ph)
        self.m_hit = (can_w // 2 - (bw * z) // 2, can_h // 2 - (bh * z) // 2, z, minx, miny)
        ntree = self.counts ()[self.m_den]
        kind = KIND_TXT[self.m_tk]
        if self.m_mode == 0:
            self.m_lb.config (text="%s  %s  sheet %dx%d  trees %d" % (
                kind, DEN_TXT[self.m_den], self.m_n, self.m_n, ntree))
        elif self.m_mode == 1:
            src = "sheets" if self.use_sheets () else "live"
            self.m_lb.config (text="%s  %s  tile %dx%d  mix %s  broadleaf %d%%  trees %d  %s" % (
                kind, DEN_TXT[self.m_den], bn, bn, MIX_TXT[self.m_mix], self.mix_pct (), ntree, src))
        elif self.m_mode == 2:
            self.m_lb.config (text="%s  %s  cell %d,%d  mix %s  broadleaf %d%%  trees %d" % (
                kind, DEN_TXT[self.m_den], self.m_cr, self.m_cc, MIX_TXT[self.m_mix], self.mix_pct (), ntree))
        elif self.m_mode == 3:
            nkeep = len (self.corn_feet (self.m_den, 0, 0, 15))
            fit = "margin seg" if self.m_sg.get () else "diamond"
            self.m_lb.config (text="%s  %s  masks 16  %s  corner feet %d / %d" % (
                kind, DEN_TXT[self.m_den], fit, nkeep, ntree))
        elif self.m_mode == 4:
            nkeep = len (self.cut_feet (self.m_den, 0, 0, 15))
            fit = "margin seg" if self.m_sg.get () else "diamond"
            self.m_lb.config (text="%s  %s  masks 16  %s  cut feet %d / %d" % (
                kind, DEN_TXT[self.m_den], fit, nkeep, ntree))
        elif self.m_mode == 5:
            fit = "margin seg" if self.m_sg.get () else "diamond"
            self.m_lb.config (text="%s  %s  line dent  %s  trees %d" % (
                kind, DEN_TXT[self.m_den], fit, ntree))
        else:
            nfo = sum (self.m_fo[r][c] for r in range (N_CORN) for c in range (N_CORN))
            src = "sheets" if self.use_sheets () else "live"
            self.m_lb.config (text="%s  %s  tile %dx%d  mix %s  broadleaf %d%%  forest %d  trees %d  %s" % (
                kind, DEN_TXT[self.m_den], N_CORN, N_CORN, MIX_TXT[self.m_mix], self.mix_pct (), nfo, ntree, src))

    def paint_dist (self, img, minx, miny):
        dr = ImageDraw.Draw (img)
        dcx, dcy = dia_ctr ()
        col = DEN_COL[self.m_den]
        rgb = tuple (int (col[i:i + 2], 16) for i in (1, 3, 5))
        for r in range (self.m_n):
            for c in range (self.m_n):
                tx, ty = tile_xy (r, c)
                ox, oy = tx - dcx - minx + 4, ty - dcy - miny + 4
                if self.m_gd.get ():
                    ring = [(x - minx + 4, y - miny + 4) for x, y in diam_ring (tx, ty)]
                    dr.line (ring, fill=(180, 180, 180, 255), width=1)
                    dr.line ([(x - minx + 4, y - miny + 4) for x, y in back_edges (tx, ty, self.m_ml, self.m_mr)],
                        fill=(0, 220, 220, 255), width=1)
                    dr.line ([(x - minx + 4, y - miny + 4) for x, y in front_edges (tx, ty, self.m_fl, self.m_fr)],
                        fill=(220, 160, 60, 255), width=1)
                for x, y in self.feet_of (self.m_den, r, c):
                    px, py = ox + x, oy + y
                    dr.ellipse ((px - 1, py - 1, px + 1, py + 1), fill=rgb + (255,))

    def paint_tile (self, img, minx, miny):
        dcx, dcy = dia_ctr ()
        n = self.m_n
        bn = n * 2
        if self.use_sheets ():
            stamps = [self.sheet_cell ("main", r, c) for r in range (n) for c in range (n)]
        else:
            stamps = [self.stamp_of (self.m_den, r, c) for r in range (n) for c in range (n)]
        cells = []
        jobs = []
        for r in range (bn):
            for c in range (bn):
                cells.append ((r + c, c - r, r, c))
        cells.sort ()
        for _v, _u, r, c in cells:
            tx, ty = tile_xy (r, c)
            jobs.append ((
                tx - HW0 - minx + 4, ty - HH0 - miny + 4, (r % n) * n + (c % n),
                tx - dcx - minx + 4, ty - dcy - miny + 4))
        forest_tile.paint_onto (img, self.m_gnd, stamps, jobs)

    def paint_corn (self, img, cut=False):
        dr = ImageDraw.Draw (img)
        dcx, dcy = dia_ctr ()
        cw, ch = canv_size ()
        col = DEN_COL[self.m_den]
        rgb = tuple (int (col[i:i + 2], 16) for i in (1, 3, 5))
        for mask in range (N_MASK):
            row, coln = mask // 4, mask % 4
            ox, oy = 8 + coln * (cw + 8), 8 + row * (ch + 18)
            img.alpha_composite (self.m_gnd, (ox + PAD_SIDE, oy + PAD_TOP))
            spr = self.edit_cut_stamp (self.m_den, 0, 0, mask) if cut else self.edit_corn_stamp (self.m_den, 0, 0, mask)
            img.alpha_composite (spr, (ox, oy))
            if self.m_gd.get () and not self.m_sg.get ():
                dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in (
                    (0, -HH0), (HW0, 0), (0, HH0), (-HW0, 0), (0, -HH0))], fill=(220, 220, 220, 255), width=1)
                dr.line ([(ox + dcx + x - TCX, oy + dcy + y - TCY) for x, y in ellip_ring (TCX, TCY)],
                    fill=(180, 120, 255, 255), width=1)
            elif self.m_gd.get ():
                bp, rp, fp, lp = marg_corn (self.m_ml, self.m_mr, self.m_fl, self.m_fr)
                dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in (bp, rp, fp, lp, bp)], fill=(0, 220, 220, 255), width=1)
                for arc in seg_arcs (self.m_ml, self.m_mr, self.m_fl, self.m_fr):
                    dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in arc], fill=(180, 120, 255, 255), width=1)
            if self.m_ft.get ():
                feet = self.cut_feet (self.m_den, 0, 0, mask) if cut else self.corn_feet (self.m_den, 0, 0, mask)
                for x, y in feet:
                    dr.ellipse ((ox + x - 1, oy + y - 1, ox + x + 1, oy + y + 1), fill=rgb + (255,))
            dr.text ((ox + 4, oy + ch + 2), "%d %s" % (mask, mask_txt (mask)), fill=(210, 210, 210, 255))
        colx = 8 + 4 * (cw + 8) + 16
        dr.rectangle ((colx - 6, 2, colx + cw + 6, 6 + 4 * (ch + 18)), fill=(58, 52, 36, 255), outline=(220, 180, 80, 255))
        for i, bit in enumerate (CORN_BIT):
            ox, oy = colx, 8 + i * (ch + 18)
            img.alpha_composite (self.m_gnd, (ox + PAD_SIDE, oy + PAD_TOP))
            spr = self.edit_wide_cut (self.m_den, 0, 0, bit) if cut else self.edit_wide_stamp (self.m_den, 0, 0, bit)
            img.alpha_composite (spr, (ox, oy))
            if self.m_gd.get ():
                self.paint_wide_guide (dr, ox, oy, bit)
            if self.m_ft.get ():
                feet = self.wide_cut (self.m_den, 0, 0, bit) if cut else self.wide_feet (self.m_den, 0, 0, bit)
                for x, y in feet:
                    dr.ellipse ((ox + x - 1, oy + y - 1, ox + x + 1, oy + y + 1), fill=rgb + (255,))
            dr.text ((ox + 4, oy + ch + 2), "1 %s wide" % mask_txt (bit), fill=(240, 210, 120, 255))

    def paint_wide_guide (self, dr, ox, oy, bit):
        dcx, dcy = dia_ctr ()
        if self.m_sg.get ():
            bp, rp, fp, lp = marg_corn (self.m_ml, self.m_mr, self.m_fl, self.m_fr)
            dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in (bp, rp, fp, lp, bp)], fill=(0, 220, 220, 255), width=1)
            arc = wide_arcs (self.m_ml, self.m_mr, self.m_fl, self.m_fr)[CORN_BIT.index (bit)]
            dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in arc], fill=(255, 170, 70, 255), width=1)
        else:
            dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in (
                (0, -HH0), (HW0, 0), (0, HH0), (-HW0, 0), (0, -HH0))], fill=(220, 220, 220, 255), width=1)
            arc = wide_arcs (0, 0, 0, 0)[CORN_BIT.index (bit)]
            dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in arc], fill=(255, 170, 70, 255), width=1)

    def paint_line (self, img):
        dr = ImageDraw.Draw (img)
        dcx, dcy = dia_ctr ()
        cw, ch = canv_size ()
        col = DEN_COL[self.m_den]
        rgb = tuple (int (col[i:i + 2], 16) for i in (1, 3, 5))
        seg = bool (self.m_sg.get ())
        ml, mr, fl, fr = self.marg ()
        for row, bump in enumerate ((False, True)):
            for side in range (4):
                ox, oy = 8 + side * (cw + 8), 8 + row * (ch + 18)
                img.alpha_composite (self.m_gnd, (ox + PAD_SIDE, oy + PAD_TOP))
                spr = self.edit_bump_stamp (self.m_den, 0, 0, side) if bump else self.edit_dent_stamp (
                    self.m_den, 0, 0, side)
                img.alpha_composite (spr, (ox, oy))
                if self.m_gd.get ():
                    if seg:
                        bp, rp, fp, lp = marg_corn (ml, mr, fl, fr)
                        dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in (bp, rp, fp, lp, bp)],
                            fill=(0, 220, 220, 255), width=1)
                    else:
                        dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in (
                            (0, -HH0), (HW0, 0), (0, HH0), (-HW0, 0), (0, -HH0))], fill=(220, 220, 220, 255), width=1)
                    arc = dent_pts (side, seg, ml, mr, fl, fr)
                    dr.line ([(ox + dcx + x, oy + dcy + y) for x, y in arc], fill=(255, 170, 70, 255), width=1)
                if self.m_ft.get ():
                    for x, y in self.edit_side_feet (self.m_den, 0, 0, side, bump):
                        dr.ellipse ((ox + x - 1, oy + y - 1, ox + x + 1, oy + y + 1), fill=rgb + (255,))
                tag = "bump" if bump else "dent"
                dr.text ((ox + 4, oy + ch + 2), "%s %s" % (tag, LINE_TXT[side]), fill=(240, 210, 120, 255))

    def paint_cmap (self, img, minx, miny):
        dcx, dcy = dia_ctr ()
        n = self.m_n
        mk = forest_tile.grid (self.fo_bytes (), N_CORN, N_CORN)
        ck = forest_tile.cuts (self.fo_bytes (), N_CORN, N_CORN)
        dent = [[-1] * N_CORN for _r in range (N_CORN)]
        bump = [[0] * N_CORN for _r in range (N_CORN)]
        for r in range (N_CORN):
            for c in range (N_CORN):
                ds, bs = line_pick (self.m_fo, r, c, self.m_sd)
                dent[r][c] = ds
                if bs >= 0:
                    nr, nc = r + LINE_DR[bs], c + LINE_DC[bs]
                    if 0 <= nr < N_CORN and 0 <= nc < N_CORN and not self.m_fo[nr][nc]:
                        bump[nr][nc] |= 1 << ((bs + 2) % 4)
        stamps, jobs, cells = [], [], []
        for r in range (N_CORN):
            for c in range (N_CORN):
                cells.append ((r + c, c - r, r, c))
        cells.sort ()
        for _v, _u, r, c in cells:
            tx, ty = tile_xy (r, c)
            si = -1
            rr, cc = r % n, c % n
            if self.m_fo[r][c]:
                if self.use_sheets ():
                    if dent[r][c] >= 0:
                        stamps.append (self.sheet_cell ("dent%d" % dent[r][c], rr, cc))
                    else:
                        stamps.append (self.sheet_cell ("cut%02d" % ck[r * N_CORN + c], rr, cc))
                elif dent[r][c] >= 0:
                    stamps.append (self.dent_stamp (self.m_den, rr, cc, dent[r][c]))
                else:
                    stamps.append (self.cut_stamp (self.m_den, rr, cc, ck[r * N_CORN + c]))
                si = len (stamps) - 1
            elif bump[r][c] or mk[r * N_CORN + c]:
                if self.use_sheets ():
                    parts = []
                    for side in range (4):
                        if bump[r][c] & (1 << side):
                            parts.append (self.sheet_cell ("bump%d" % side, rr, cc))
                    if mk[r * N_CORN + c]:
                        parts.append (self.sheet_cell ("add%02d" % mk[r * N_CORN + c], rr, cc))
                    stamps.append (parts[0] if len (parts) == 1 else self.join_cells (parts))
                else:
                    feet = []
                    seen = set ()
                    if bump[r][c]:
                        for side in range (4):
                            if bump[r][c] & (1 << side):
                                for ft in self.side_feet (self.m_den, rr, cc, side, True):
                                    if ft[:2] not in seen:
                                        seen.add (ft[:2])
                                        feet.append (ft)
                    if mk[r * N_CORN + c]:
                        for ft in self.stamp_feet (self.m_den, rr, cc, mk[r * N_CORN + c]):
                            if ft[:2] not in seen:
                                seen.add (ft[:2])
                                feet.append (ft)
                    stamps.append (bake_stamp (feet, cell_seed (self.m_den, rr, cc, self.m_sd) + 17 * self.m_mix))
                si = len (stamps) - 1
            jobs.append ((
                tx - HW0 - minx + 4, ty - HH0 - miny + 4, si,
                tx - dcx - minx + 4, ty - dcy - miny + 4))
        forest_tile.paint_onto (img, self.m_gnd, stamps, jobs)

    def paint_one (self, img, minx, miny):
        dcx, dcy = dia_ctr ()
        tx, ty = tile_xy (0, 0)
        ox, oy = tx - dcx - minx + 4, ty - dcy - miny + 4
        img.alpha_composite (self.m_gnd, (tx - HW0 - minx + 4, ty - HH0 - miny + 4))
        img.alpha_composite (self.stamp_of (self.m_den, self.m_cr, self.m_cc), (ox, oy))
        dr = ImageDraw.Draw (img)
        if self.m_gd.get ():
            dr.line ([(x - minx + 4, y - miny + 4) for x, y in diam_ring (tx, ty)], fill=(220, 220, 220, 255), width=1)
            dr.line ([(x - minx + 4, y - miny + 4) for x, y in back_edges (tx, ty, self.m_ml, self.m_mr)],
                fill=(0, 220, 220, 255), width=1)
            dr.line ([(x - minx + 4, y - miny + 4) for x, y in front_edges (tx, ty, self.m_fl, self.m_fr)],
                fill=(220, 160, 60, 255), width=1)
        if self.m_ft.get ():
            col = DEN_COL[self.m_den]
            rgb = tuple (int (col[i:i + 2], 16) for i in (1, 3, 5))
            for x, y in self.feet_of (self.m_den, self.m_cr, self.m_cc):
                px, py = ox + x, oy + y
                dr.ellipse ((px - 1, py - 1, px + 1, py + 1), fill=rgb + (255,))

    def run (self):
        self.m_root.mainloop ()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    ForestPlace ().run ()

#================================================================================================================================#
#=> - End of file -
#================================================================================================================================#
