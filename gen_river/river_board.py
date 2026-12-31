#================================================================================================================================#
#=> - Exact 8x8 river board: 64 central points, 128 place-only segments, tree masks, lock canvas, save and sheet export -
#================================================================================================================================#

import ctypes
import math
import os
import random
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, simpledialog

import numpy as np
from PIL import Image, ImageTk

sys.dont_write_bytecode = True

N_TILE = 8
TILE_W = 100
TILE_H = 50
HW = 50
HH = 25
RUN = 50
RISE = -25
N_SITE = N_TILE * N_TILE
N_CENT = N_SITE * 2
N_BSEG = N_SITE * 2
N_SEG = N_BSEG + N_SITE
B_N, B_E, B_S, B_W = 0, 1, 2, 3
BDIR = ((50, -25), (50, 25), (-50, 25), (-50, -25))
PART = (((B_N, B_E), (B_S, B_W)), ((B_N, B_W), (B_E, B_S)))
RAD_MIN = 3
RAD_MAX = 16
N_BAND = 4
N_MARG = 6
F_SH = 4
F_OY = 53
F_V = 16
FM_OY = 40
JIT_MAX = 18
PAD = 16
CAN_W = 920
CAN_H = 560
LCK_W = 420
LCK_H = 560
ZOOM_PCT = (100, 200, 300, 400)
ZOOM_DEF = 200
GAP_DEF = 8
GAP_MAX = 24
COMP_DEF = 2
ROUGH_DEF = 0.6
DRAMA_DEF = 0.04
MARG_DEF = 12
RAD_DEF = 5
JIT_DEF = 8
SKIP_DEF = (6, 5, 4, 0)
CFG_EXT = ".riv8cfg"
TEX_ROOT = "/home/w/Projects/img-content"
MAG = (255, 0, 255, 255)
BG = "#1a1a1a"
DIAM = "#d0d0d0"
UNLK = "#3dcc5a"
LOCK = "#d43a3a"
SEL = "#ffe066"
CENT = "#ffcc66"

def here ():
    return os.path.dirname(os.path.abspath(__file__))

def cfg_dir ():
    return os.path.join(here(), "boards")

def cfg_path (name):
    return os.path.join(cfg_dir(), name + CFG_EXT)

def sheet_root (name):
    return os.path.join(TEX_ROOT, "river", name)

def farm_root (name):
    return os.path.join(TEX_ROOT, "farm", name)

def farm_ready (name):
    if not name:
        return False
    root = farm_root(name)
    need = ("farm.png", "sheets.cfg", "farm_one.png", "farm_one.cfg")
    return all(os.path.isfile(os.path.join(root, fn)) for fn in need)

def list_farms ():
    root = os.path.join(TEX_ROOT, "farm")
    if not os.path.isdir(root):
        return []
    return [name for name in sorted(os.listdir(root)) if farm_ready(name)]

def list_hdgs (sheet):
    root = farm_root(sheet)
    if not sheet or not os.path.isdir(root):
        return []
    out = []
    for fn in sorted(os.listdir(root)):
        if not fn.startswith("hedge_") or not fn.endswith(".png"):
            continue
        name = fn[6:-4]
        if name.endswith("_fl") or name.endswith("_fr") or name.endswith("_one"):
            continue
        need = (
            "hedge_%s.png" % name, "hedge_%s.cfg" % name, "hedge_%s_one.png" % name,
            "hedge_%s_fl.png" % name, "hedge_%s_fr.png" % name)
        if all(os.path.isfile(os.path.join(root, n)) for n in need):
            out.append(name)
    return out

def sheet_cfg (name):
    return os.path.join(sheet_root(name), "sheets.cfg")

def sheet_riv (name):
    return os.path.join(sheet_root(name), "river.png")

def sheet_rinv (name):
    return os.path.join(sheet_root(name), "river.inv")

def sheet_recv (name):
    return os.path.join(sheet_root(name), "river_recv.png")

def sheet_cinv (name):
    return os.path.join(sheet_root(name), "river_recv.inv")

def sheet_ready (name):
    if not name:
        return False
    need = (
        sheet_cfg(name), sheet_riv(name), sheet_rinv(name), sheet_recv(name), os.path.join(sheet_root(name), "river_own.inv"),
        os.path.join(sheet_root(name), "river_sm0.png"))
    if not all(os.path.isfile(p) for p in need):
        return False
    kind = ""
    for line in read_cfg_lines(sheet_cfg(name)):
        if line.startswith("kind=="):
            kind = line.split("==", 1)[1]
    return kind == "exact8"

def mag_on (pix):
    return ~((pix[:, :, 0] == 255) & (pix[:, :, 1] == 0) & (pix[:, :, 2] == 255))

def read_sheet (name, bd=None):
    cfg = {}
    for line in read_cfg_lines(sheet_cfg(name)):
        if "==" in line:
            k, v = line.split("==", 1)
            cfg[k] = v
    cw, ch = int(cfg.get("cell_w", 1)), int(cfg.get("cell_h", 1))
    dual = 1 if cfg.get("dual", "false") == "true" else 0
    sheet = np.asarray(Image.open(sheet_riv(name)).convert("RGBA"))
    segs = []
    for line in read_cfg_lines(sheet_rinv(name)):
        if not line.startswith("cell=="):
            continue
        i, rr, cc, x0, y0, _ax, _ay, _bx, _by, sw, sh = line.split("==", 1)[1].split()
        i, rr, cc, x0, y0, sw, sh = int(i), int(rr), int(cc), int(x0), int(y0), int(sw), int(sh)
        segs.append((i, sheet[rr * ch:rr * ch + sh, cc * cw:cc * cw + sw].copy(), x0, y0))
    recv = np.asarray(Image.open(sheet_recv(name)).convert("RGBA"))
    recs = []
    if os.path.isfile(sheet_cinv(name)):
        for line in read_cfg_lines(sheet_cinv(name)):
            if not line.startswith("recv=="):
                continue
            parts = line.split("==", 1)[1].split()
            if len(parts) == 6:
                i, r, c, k, x, y = parts
                recs.append((int(i), int(r), int(c), int(k), float(x), float(y)))
            else:
                i, x, y = parts
                t = hit_tile(float(x), float(y))
                r, c = divmod(0 if t is None else t, N_TILE)
                recs.append((int(i), r, c, 0, float(x), float(y)))
    elif bd is not None:
        for i in range(bd.n_cent()):
            r, c, k = cent_rc(i, bd.m_dual)
            recs.append((i, r, c, k, bd.m_cx[i], bd.m_cy[i]))
    own = [[0, 0, 0, 0] for _ in range(N_SITE)]
    own_path = os.path.join(sheet_root(name), "river_own.inv")
    if os.path.isfile(own_path):
        for line in read_cfg_lines(own_path):
            if line.startswith("own=="):
                t, row = own_parse(line.split("==", 1)[1])
                own[t] = row
    elif bd is not None:
        own = [list(row) for row in bd.m_own]
    msk = read_seg_masks(name)
    return {
        "seg": segs, "recv": recv, "recs": recs, "dual": dual, "own": own, "rad": int(cfg.get("river_rad", RAD_DEF)),
        "msk": msk}

def hit_tile (x, y):
    best, bd = None, 1.0e18
    for r in range(N_TILE):
        for c in range(N_TILE):
            cx, cy = tile_xy(r, c)
            if not in_diam(x - cx, y - cy):
                continue
            d = (x - cx) * (x - cx) + (y - cy) * (y - cy)
            if d < bd:
                best, bd = site_id(r, c), d
    return best

def save_name (raw):
    name = (raw or "").strip().replace("/", "").replace("\\", "").strip()
    if name.endswith(CFG_EXT):
        name = name[:-len(CFG_EXT)]
    if name.lower().endswith(".png"):
        name = name[:-4]
    return "" if name in ("", ".", "..") else name

def list_cfgs ():
    os.makedirs(cfg_dir(), exist_ok=True)
    return [fn[:-len(CFG_EXT)] for fn in sorted(os.listdir(cfg_dir())) if fn.endswith(CFG_EXT)]

def latest_cfg ():
    names = list_cfgs()
    if not names:
        return ""
    return max(names, key=lambda n: os.path.getmtime(cfg_path(n)))

def read_cfg_lines (path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(line)
    return rows

def list_tex ():
    out = []
    if not os.path.isdir(TEX_ROOT):
        return out
    for name in sorted(os.listdir(TEX_ROOT)):
        if not name.startswith("texture-"):
            continue
        full = os.path.join(TEX_ROOT, name)
        if os.path.isdir(full):
            out += [os.path.join(full, fn) for fn in sorted(os.listdir(full)) if fn.lower().endswith("_blurred.png")]
        elif name.lower().endswith("_blurred.png"):
            out.append(full)
    return out

def tex_lab (path):
    d = os.path.dirname(path)
    return os.path.basename(d) if d != TEX_ROOT else os.path.basename(path)

def pick_tex (paths, keys):
    for key in keys:
        for path in paths:
            if key in tex_lab(path):
                return path
    return paths[0] if paths else ""

def load_rgb (path):
    if not path or not os.path.isfile(path):
        return None
    return Image.open(path).convert("RGB")

def load_rgba (path):
    if not path or not os.path.isfile(path):
        return None
    return np.asarray(Image.open(path).convert("RGBA"))

def read_tile_masks (name):
    invp = os.path.join(sheet_root(name), "river_mask.inv")
    boxes = []
    if os.path.isfile(invp):
        for line in read_cfg_lines(invp):
            if not line.startswith("mask=="):
                continue
            r, c, x0, y0, sw, sh = line.split("==", 1)[1].split()
            boxes.append((int(r), int(c), int(x0), int(y0), int(sw), int(sh)))
    out = {"m": [], "mb": []}
    for extra in range(N_MARG):
        for kind, key in (("m", "river_m%d" % extra), ("mb", "river_mb%d" % extra)):
            path = os.path.join(sheet_root(name), key + ".png")
            cells = []
            pix = load_rgba(path)
            if pix is None or not boxes:
                out[kind].append(cells)
                continue
            mh, mw = pix.shape[0] // N_TILE, pix.shape[1] // N_TILE
            for r, c, x0, y0, sw, sh in boxes:
                cell = pix[r * mh:r * mh + sh, c * mw:c * mw + sw].copy()
                cells.append((r, c, cell, x0, y0))
            out[kind].append(cells)
    return out

def read_seg_sheet (name, tag):
    invp = os.path.join(sheet_root(name), tag + ".inv")
    path = os.path.join(sheet_root(name), tag + ".png")
    pix = load_rgba(path)
    cells = []
    if pix is None or not os.path.isfile(invp):
        return cells
    rows = []
    for line in read_cfg_lines(invp):
        if line.startswith("cell=="):
            rows.append([int(v) for v in line.split("==", 1)[1].split()])
    if not rows:
        return cells
    cw = max(row[5] for row in rows)
    ch = max(row[6] for row in rows)
    for i, rr, cc, x0, y0, sw, sh in rows:
        cells.append((i, pix[rr * ch:rr * ch + sh, cc * cw:cc * cw + sw].copy(), x0, y0))
    return cells

def read_seg_masks (name):
    out = {"m": [], "mb": [], "rm": [], "rmb": []}
    for extra in range(N_MARG):
        out["m"].append(read_seg_sheet(name, "river_sm%d" % extra))
        out["mb"].append(read_seg_sheet(name, "river_smb%d" % extra))
        out["rm"].append(load_rgba(os.path.join(sheet_root(name), "river_rm%d.png" % extra)))
        out["rmb"].append(load_rgba(os.path.join(sheet_root(name), "river_rmb%d.png" % extra)))
    return out

def forest_rank ():
    path = os.path.join(here(), "..", "gen_decal", "forest_place", "forest1.fplacecfg")
    rank = [13]
    if os.path.isfile(path):
        for line in read_cfg_lines(path):
            if line.startswith("rank=="):
                rank = [int(v) for v in line.split("==", 1)[1].split(",") if v]
    sid = rank[2] if len(rank) > 2 else rank[0]
    mix = ("pine", "broad", "mixlo", "mixhi")[sid % 4]
    return sid // 4, mix

def cut_farm (root, png, cfg):
    cfgp = os.path.join(root, cfg)
    path = os.path.join(root, png)
    if not os.path.isfile(cfgp) or not os.path.isfile(path):
        return None
    d = {}
    for line in read_cfg_lines(cfgp):
        if "==" in line:
            k, v = line.split("==", 1)
            d[k] = v
    cw, ch, n = int(d.get("cell_w", "0")), int(d.get("cell_h", "0")), int(d.get("sheet", "0"))
    if cw < 1 or ch < 1 or n < 1:
        return None
    im = load_rgba(path)
    if im is None:
        return None
    cells = []
    cols = 4
    for i in range(n):
        rr, cc = divmod(i, cols)
        cell = im[rr * ch:rr * ch + ch, cc * cw:cc * cw + cw]
        if cell.shape[0] != ch or cell.shape[1] != cw:
            return None
        cells.append(cell.copy())
    return cells, cw, ch

def read_farm (name, hdg=""):
    if not farm_ready(name):
        return None
    root = farm_root(name)
    mul = cut_farm(root, "farm.png", "sheets.cfg")
    one = cut_farm(root, "farm_one.png", "farm_one.cfg")
    if mul is None or one is None or mul[1] != one[1] or mul[2] != one[2]:
        return None
    hdgs = list_hdgs(name)
    if hdg not in hdgs:
        hdg = hdgs[0] if hdgs else ""
    hmul = hone = fl = fr = None
    if hdg:
        hmul = cut_farm(root, "hedge_%s.png" % hdg, "hedge_%s.cfg" % hdg)
        hone = cut_farm(root, "hedge_%s_one.png" % hdg, "hedge_%s_one.cfg" % hdg)
        fl = load_rgba(os.path.join(root, "hedge_%s_fl.png" % hdg))
        fr = load_rgba(os.path.join(root, "hedge_%s_fr.png" % hdg))
        if hmul is None or hone is None or fl is None or fr is None:
            hmul = hone = fl = fr = None
            hdg = ""
        elif len(hmul[0]) != len(mul[0]) or len(hone[0]) != len(one[0]):
            hmul = hone = fl = fr = None
            hdg = ""
        elif hmul[1] != mul[1] or hmul[2] != mul[2] or hone[1] != one[1] or hone[2] != one[2]:
            hmul = hone = fl = fr = None
            hdg = ""
    return {
        "mul": mul[0], "one": one[0], "cw": mul[1], "ch": mul[2], "name": name, "hdg": hdg, "hdgs": hdgs,
        "hmul": None if hmul is None else hmul[0], "hone": None if hone is None else hone[0], "fl": fl, "fr": fr}

def load_forest ():
    den, mix = forest_rank()
    root = os.path.join(TEX_ROOT, "forest_place", "forest1")
    cfgp = os.path.join(root, "sheets.cfg")
    cw, ch, sn = 148, 88, F_SH
    if os.path.isfile(cfgp):
        cfg = {}
        for line in read_cfg_lines(cfgp):
            if "==" in line:
                k, v = line.split("==", 1)
                cfg[k] = v
        cw, ch, sn = int(cfg.get("cell_w", cw)), int(cfg.get("cell_h", ch)), int(cfg.get("sheet", sn))
    main = load_rgba(os.path.join(root, "d%d_%s_main.png" % (den, mix)))
    place = load_rgba(os.path.join(root, "d%d_%s_main_place.png" % (den, mix)))
    stamps, roots = [], []
    if main is None or place is None:
        return {"st": stamps, "rt": roots, "w": cw, "h": ch, "n": sn}
    for r in range(sn):
        for c in range(sn):
            stamps.append(main[r * ch:r * ch + ch, c * cw:c * cw + cw].copy())
            cell = place[r * ch:r * ch + ch, c * cw:c * cw + cw]
            pts = []
            ys, xs = np.nonzero((cell[:, :, 0] == cell[:, :, 1]) & (cell[:, :, 1] == cell[:, :, 2]) & (cell[:, :, 0] <= 1))
            for y, x in zip(ys, xs):
                pts.append((int(x), int(y), int(cell[y, x, 0])))
            roots.append(pts)
    return {"st": stamps, "rt": roots, "w": cw, "h": ch, "n": sn}

def load_trees ():
    root = os.path.join(TEX_ROOT, "hill", "sprite_trees", "dense1", "pine")
    out = []
    for v in range(F_V):
        pix = load_rgba(os.path.join(root, "%02d.png" % v))
        if pix is None:
            pix = np.zeros((8, 6, 4), np.uint8)
        out.append(pix)
    return out

def bush_img (v, rad):
    rad = max(1, min(10, int(rad)))
    w = h = max(3, rad * 2)
    img = np.zeros((h, w, 4), np.uint8)
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    t = (v % 8) / 7.0
    r0 = int(28 + 30 * t)
    g0 = int(70 + 50 * t)
    b0 = int(22 + 10 * t)
    for y in range(h):
        for x in range(w):
            if math.hypot(x - cx, y - cy) > rad:
                continue
            fac = 1.15 if x < cx else 0.7
            img[y, x] = (min(255, int(r0 * fac)), min(255, int(g0 * fac)), min(255, int(b0 * fac)), 255)
    return img

def load_bush (rad=3):
    return [bush_img(v, rad) for v in range(8)]

def tex_arr (im):
    if im is None:
        return np.full((1, 1, 3), 80, np.uint8)
    return np.ascontiguousarray(np.asarray(im), np.uint8)

_FAST = None

def fast_so ():
    return os.path.join(here(), "river_board_c.so")

def fast_src ():
    return os.path.join(here(), "river_board.cpp")

def fast_need ():
    so, src = fast_so(), fast_src()
    return (not os.path.isfile(so)) or (os.path.isfile(src) and os.path.getmtime(src) > os.path.getmtime(so))

def fast_lib ():
    global _FAST
    if _FAST is not None:
        return _FAST
    try:
        if fast_need():
            cmd = ["g++", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-std=c++17", "-o", fast_so(), fast_src()]
            subprocess.check_call(cmd)
        lib = ctypes.CDLL(fast_so())
        u8 = ctypes.POINTER(ctypes.c_uint8)
        db = ctypes.POINTER(ctypes.c_double)
        ip = ctypes.POINTER(ctypes.c_int)
        ci = ctypes.c_int
        cd = ctypes.c_double
        lib.rb_fill.argtypes = [u8, ci, ci, u8, ci, ci, ci, ci]
        lib.rb_fill.restype = None
        lib.rb_recv.argtypes = [u8, ci, ci, u8, cd, cd, ci, u8, ci, ci, u8, ci, ci, ci, ci, ci, ci, ci]
        lib.rb_recv.restype = None
        lib.rb_bands.argtypes = [
            u8, ci, ci, u8, db, db, ci, ci, ip, u8, ci, ci, u8, ci, ci, ci, ci, ci, ci, ci]
        lib.rb_bands.restype = None
        lib.rb_cell.argtypes = [u8, u8, u8, ci, ci, ci]
        lib.rb_cell.restype = None
        lib.rb_sheet_recv.argtypes = [u8, ci, ci, cd, cd, ci, u8, ci, ci, u8, ci, ci, ci, ci, ci, ci]
        lib.rb_sheet_recv.restype = None
        lib.rb_sheet_bands.argtypes = [u8, ci, ci, db, db, ci, ci, ip, u8, ci, ci, u8, ci, ci, ci, ci, ci, ci]
        lib.rb_sheet_bands.restype = None
        lib.rb_path_dist.argtypes = [cd, cd, db, db, ci]
        lib.rb_path_dist.restype = ctypes.c_double
        _FAST = lib
    except Exception:
        _FAST = False
    return _FAST

def as_u8 (arr):
    return np.ascontiguousarray(arr, np.uint8)

def ptr_u8 (arr):
    return None if arr is None else arr.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8))

def samp_xy (pts):
    samples, _total = densify_path(pts, 1.0)
    xs = np.ascontiguousarray([p[0] for p in samples], np.float64)
    ys = np.ascontiguousarray([p[1] for p in samples], np.float64)
    return xs, ys

def tile_xy (r, c):
    return (c - r) * HW, (c + r) * HH

def in_diam (dx, dy, hw=HW, hh=HH):
    return abs(dx) / float(hw) + abs(dy) / float(hh) <= 1.0

def site_id (r, c):
    return r * N_TILE + c

def cent_id (r, c, k=0, dual=0):
    t = site_id(r, c)
    return t * 2 + k if dual else t

def cent_rc (i, dual=0):
    if dual:
        t, k = divmod(i, 2)
        r, c = divmod(t, N_TILE)
        return r, c, k
    r, c = divmod(i, N_TILE)
    return r, c, 0

def seg_id (r, c, k):
    return (r * N_TILE + c) * 2 + k

def seg_own (i):
    t, k = divmod(i, 2)
    r, c = divmod(t, N_TILE)
    return r, c, k

def wrap_i (v):
    return v % N_TILE

def wrap_shift (r, c):
    tx, ty = tile_xy(r, c)
    wx, wy = tile_xy(wrap_i(r), wrap_i(c))
    return tx - wx, ty - wy

def seg_ends (i):
    if i >= N_BSEG:
        r, c = divmod(i - N_BSEG, N_TILE)
        return (r, c), (r, c)
    r, c, k = seg_own(i)
    if k == 0:
        return (r, c), (r - 1, c)
    return (r, c), (r, c - 1)

def border_seg (r, c, b):
    if b == B_N:
        return seg_id(r, c, 0)
    if b == B_W:
        return seg_id(r, c, 1)
    if b == B_S:
        return seg_id(wrap_i(r + 1), c, 0)
    return seg_id(r, wrap_i(c + 1), 1)

def pair_own ():
    part = PART[random.randint(0, 1)]
    flip = random.randint(0, 1)
    own = [0, 0, 0, 0]
    for b in part[flip]:
        own[b] = 0
    for b in part[1 - flip]:
        own[b] = 1
    return own

def own_txt (own):
    nam = "nesw"
    a = "".join(nam[b] for b in range(4) if own[b] == 0)
    b = "".join(nam[b] for b in range(4) if own[b] == 1)
    return a, b

def own_line (t, own):
    p0, p1 = own_txt(own)
    return "own==%d %d %d %d %d %s %s" % (t, own[0], own[1], own[2], own[3], p0, p1)

def own_parse (s):
    p = s.split()
    return int(p[0]), [int(p[1]), int(p[2]), int(p[3]), int(p[4])]

def bord_rc (r, c, b):
    if b == B_N:
        return r - 1, c
    if b == B_E:
        return r, c + 1
    if b == B_S:
        return r + 1, c
    return r, c - 1

def cent_out (ton, own, r, c, k):
    for b in range(4):
        if own[b] != k:
            continue
        nr, nc = bord_rc(r, c, b)
        if ton[site_id(wrap_i(nr), wrap_i(nc))]:
            return 1
    return 0

def pair_home (r, c, own, k):
    ox, oy = tile_xy(r, c)
    sx = sy = 0.0
    n = 0
    for b in range(4):
        if own[b] == k:
            sx += BDIR[b][0]
            sy += BDIR[b][1]
            n += 1
    if n:
        sx /= float(n)
        sy /= float(n)
    return ox + sx * 0.32, oy + sy * 0.32

def wrap_copy (i):
    a, b = seg_ends(i)
    if 0 <= b[0] < N_TILE and 0 <= b[1] < N_TILE:
        return None
    dx, dy = wrap_shift(b[0], b[1])
    return -dx, -dy

def shift_pts (pts, dx, dy):
    return [(x + dx, y + dy) for x, y in pts]

def seg_draws (i, pts):
    out = [pts]
    sh = wrap_copy(i)
    if sh is not None:
        out.append(shift_pts(pts, sh[0], sh[1]))
    return out

def incident (r, c):
    return [
        seg_id(r, c, 0), seg_id(r, c, 1),
        seg_id(wrap_i(r + 1), c, 0), seg_id(r, wrap_i(c + 1), 1)]

def board_box ():
    xs, ys = [], []
    for r in range(N_TILE):
        for c in range(N_TILE):
            x, y = tile_xy(r, c)
            xs += [x - HW, x + HW]
            ys += [y - HH, y + HH]
    pad = RAD_MAX + JIT_MAX + HW + 8
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad

def midpoint (p0, p1, depth, rough, drama):
    if depth == 0:
        return [p0, p1]
    x0, y0 = p0
    x1, y1 = p1
    mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    nx, ny = (0.0, 0.0) if length == 0.0 else (-dy / length, dx / length)
    disp = (random.random() - 0.5) * 2.0 * ((length * rough) / (2.0 ** depth))
    if random.random() < drama:
        disp *= random.uniform(3.0, 4.0)
    mid = (mx + nx * disp, my + ny * disp)
    left = midpoint(p0, mid, depth - 1, rough, drama)
    right = midpoint(mid, p1, depth - 1, rough, drama)
    return left[:-1] + right

def chaikin (pts, n=2):
    for _ in range(n):
        if len(pts) < 3:
            break
        nxt = [pts[0]]
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            nxt.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            nxt.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        nxt.append(pts[-1])
        pts = nxt
    return pts

def quiet_ends (pts, margin):
    margin = max(0.0, float(margin))
    if margin <= 0.0 or len(pts) < 2:
        return pts
    p0, p1 = pts[0], pts[-1]
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    span = dx * dx + dy * dy
    arcs = [0.0]
    for i in range(len(pts) - 1):
        arcs.append(arcs[-1] + math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
    total = arcs[-1]
    out = []
    for i, (x, y) in enumerate(pts):
        a = min(arcs[i], total - arcs[i])
        if a >= margin or span <= 0.0:
            out.append((x, y))
            continue
        t = a / margin
        w = t * t * (3.0 - 2.0 * t)
        u = ((x - p0[0]) * dx + (y - p0[1]) * dy) / span
        u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
        sx, sy = p0[0] + u * dx, p0[1] + u * dy
        out.append((sx + (x - sx) * w, sy + (y - sy) * w))
    out[0], out[-1] = p0, p1
    return out

def make_path (p0, p1, comp, rough, drama, margin):
    pts = chaikin(midpoint(p0, p1, max(1, int(comp)), rough, drama), 2)
    pts[0], pts[-1] = p0, p1
    return quiet_ends(pts, margin)

def point_at (pts, dist):
    left = dist
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        seg = math.hypot(x1 - x0, y1 - y0)
        if left <= seg or i == len(pts) - 2:
            t = 0.0 if seg <= 0.0 else min(1.0, left / seg)
            return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
        left -= seg
    return pts[-1]

def densify_path (pts, step=1.0):
    out = []
    if len(pts) < 2:
        return out, 0.0
    total = 0.0
    for i in range(len(pts) - 1):
        total += math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
    arc = 0.0
    while arc < total:
        x, y = point_at(pts, arc)
        out.append((x, y, arc))
        arc += step
    out.append((pts[-1][0], pts[-1][1], total))
    return out, total

def band_skip (skips, draw_r, rad):
    band = int(rad) - int(draw_r)
    if band < 0 or band >= N_BAND:
        return 0
    return max(0, int(skips[band]))

def tex_at (arr, x, y):
    h, w = arr.shape[:2]
    return tuple(int(v) for v in arr[y % h, x % w])

def mix_rgb (a, b):
    return ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2, (a[2] + b[2]) // 2)

def blend_rgb (src, dst, alpha):
    return (
        (src[0] * alpha + dst[0] * (255 - alpha) + 127) // 255,
        (src[1] * alpha + dst[1] * (255 - alpha) + 127) // 255,
        (src[2] * alpha + dst[2] * (255 - alpha) + 127) // 255)

def prm_new (comp=COMP_DEF, rough=ROUGH_DEF, drama=DRAMA_DEF, marg=MARG_DEF, rad=RAD_DEF, jit=JIT_DEF):
    return {
        "comp": int(comp), "rough": float(rough), "drama": float(drama), "marg": int(marg), "rad": int(rad),
        "jit": int(jit)}

def prm_copy (p):
    return prm_new(p["comp"], p["rough"], p["drama"], p["marg"], p["rad"], p["jit"])

def prm_txt (p):
    return "%d %.6f %.6f %d %d %d" % (p["comp"], p["rough"], p["drama"], p["marg"], p["rad"], p["jit"])

def prm_parse (txt):
    comp, rough, drama, marg, rad, jit = txt.split()
    return prm_new(comp, rough, drama, marg, rad, jit)

def rand_cent (r, c, jit, rad, hx=None, hy=None):
    ox, oy = tile_xy(r, c)
    if hx is None:
        hx, hy = ox, oy
    jit = max(0, int(jit))
    keep = max(4, HW - max(rad, 4) - 2)
    for _ in range(40):
        dx = 0 if jit == 0 else random.randint(-jit, jit)
        dy = 0 if jit == 0 else random.randint(-jit, jit)
        x, y = hx + dx, hy + dy
        if in_diam(x - ox, y - oy, keep, max(2, keep // 2)):
            return x, y
    return hx, hy

def path_dist (px, py, pts):
    lib = fast_lib()
    if lib and len(pts) >= 2:
        xs = np.ascontiguousarray([p[0] for p in pts], np.float64)
        ys = np.ascontiguousarray([p[1] for p in pts], np.float64)
        return float(lib.rb_path_dist(
            float(px), float(py), xs.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ys.ctypes.data_as(ctypes.POINTER(ctypes.c_double)), len(pts)))
    best = 1e9
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        span = dx * dx + dy * dy
        if span <= 0.0:
            d = math.hypot(px - x0, py - y0)
        else:
            t = ((px - x0) * dx + (py - y0) * dy) / span
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            d = math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
        if d < best:
            best = d
    return best

class Board:
    def __init__ (self):
        self.m_cx = [0.0] * N_CENT
        self.m_cy = [0.0] * N_CENT
        self.m_clk = [0] * N_CENT
        self.m_pts = [[] for _ in range(N_SEG)]
        self.m_slk = [0] * N_SEG
        self.m_cp = [prm_new() for _ in range(N_CENT)]
        self.m_sp = [prm_new() for _ in range(N_SEG)]
        self.m_dual = 0
        self.m_own = [pair_own() for _ in range(N_SITE)]
        self.m_ton = [0] * N_SITE
        self.reset_cent(0, RAD_DEF)
        self.regen_all_seg()

    def n_cent (self):
        return N_CENT if self.m_dual else N_SITE

    def n_seg (self):
        return N_SEG if self.m_dual else N_BSEG

    def cent_ix (self, r, c, k=0):
        return cent_id(wrap_i(r), wrap_i(c), k, self.m_dual)

    def reset_cent (self, jit, rad):
        for r in range(N_TILE):
            for c in range(N_TILE):
                t = site_id(r, c)
                if self.m_dual:
                    for k in (0, 1):
                        i = cent_id(r, c, k, 1)
                        hx, hy = pair_home(r, c, self.m_own[t], k)
                        self.m_cx[i], self.m_cy[i] = rand_cent(r, c, jit, rad, hx, hy)
                        self.m_clk[i] = 0
                else:
                    i = cent_id(r, c)
                    self.m_cx[i], self.m_cy[i] = rand_cent(r, c, jit, rad)
                    self.m_clk[i] = 0

    def set_dual (self, on):
        self.m_dual = 1 if on else 0
        self.reset_cent(JIT_DEF, RAD_DEF)
        for i in range(N_SEG):
            self.m_slk[i] = 0
            self.m_pts[i] = []
        self.regen_all_seg()

    def border_xy (self, r, c, b):
        wr, wc = wrap_i(r), wrap_i(c)
        t = site_id(wr, wc)
        k = self.m_own[t][b] if self.m_dual else 0
        i = self.cent_ix(r, c, k)
        dx, dy = wrap_shift(r, c)
        return self.m_cx[i] + dx, self.m_cy[i] + dy

    def cent_xy (self, r, c, k):
        wr, wc = wrap_i(r), wrap_i(c)
        i = self.cent_ix(r, c, k)
        dx, dy = wrap_shift(r, c)
        return self.m_cx[i] + dx, self.m_cy[i] + dy

    def end_xy (self, rc):
        r, c = rc[:2]
        wr, wc = wrap_i(r), wrap_i(c)
        i = self.cent_ix(wr, wc, 0)
        dx, dy = wrap_shift(r, c)
        return self.m_cx[i] + dx, self.m_cy[i] + dy

    def seg_xy (self, i):
        if i >= N_BSEG:
            r, c = divmod(i - N_BSEG, N_TILE)
            return self.cent_xy(r, c, 0), self.cent_xy(r, c, 1)
        r, c, k = seg_own(i)
        if k == 0:
            return self.border_xy(r, c, B_N), self.border_xy(r - 1, c, B_S)
        return self.border_xy(r, c, B_W), self.border_xy(r, c - 1, B_E)

    def cent_segs (self, i):
        r, c, k = cent_rc(i, self.m_dual)
        if not self.m_dual:
            return incident(r, c)
        out = []
        for b in range(4):
            if self.m_own[site_id(r, c)][b] == k:
                out.append(border_seg(r, c, b))
        out.append(N_BSEG + site_id(r, c))
        return out

    def reset_prm (self, p):
        for i in range(N_CENT):
            self.m_cp[i] = prm_copy(p)
        for i in range(N_SEG):
            self.m_sp[i] = prm_copy(p)

    def regen_seg (self, i):
        a, b = self.seg_xy(i)
        p = self.m_sp[i]
        self.m_pts[i] = make_path(a, b, p["comp"], p["rough"], p["drama"], p["marg"])

    def regen_all_seg (self, unlocked=False):
        for i in range(self.n_seg()):
            if unlocked and self.m_slk[i]:
                continue
            self.regen_seg(i)
            if not unlocked:
                self.m_slk[i] = 0

    def regen_cent (self, i):
        r, c, k = cent_rc(i, self.m_dual)
        p = self.m_cp[i]
        if self.m_dual:
            hx, hy = pair_home(r, c, self.m_own[site_id(r, c)], k)
            self.m_cx[i], self.m_cy[i] = rand_cent(r, c, p["jit"], p["rad"], hx, hy)
        else:
            self.m_cx[i], self.m_cy[i] = rand_cent(r, c, p["jit"], p["rad"])
        for s in self.cent_segs(i):
            if self.m_slk[s]:
                continue
            self.regen_seg(s)

    def rand_cent (self):
        for i in range(self.n_cent()):
            if self.m_clk[i]:
                continue
            self.regen_cent(i)

    def rand_seg (self):
        self.regen_all_seg(True)

def stamp_one_py (rgb, x, y, draw_r, band, water, beach, x0, y0, x1, y1, cover, mask=None):
    cx0 = max(x0, int(math.floor(x - draw_r - 1)))
    cy0 = max(y0, int(math.floor(y - draw_r - 1)))
    cx1 = min(x1 - 1, int(math.ceil(x + draw_r + 1)))
    cy1 = min(y1 - 1, int(math.ceil(y + draw_r + 1)))
    for my in range(cy0, cy1 + 1):
        for mx in range(cx0, cx1 + 1):
            if (mx, my) in cover or math.hypot(mx + 0.5 - x, my + 0.5 - y) > draw_r:
                continue
            cover.add((mx, my))
            if mask is not None:
                ix, iy = mx - x0, my - y0
                if 0 <= iy < mask.shape[0] and 0 <= ix < mask.shape[1]:
                    mask[iy, ix] = 1
            if rgb is None:
                continue
            beach_c = tex_at(beach, mx, my)
            water_c = tex_at(water, mx, my)
            ix, iy = mx - x0, my - y0
            dst = tuple(int(v) for v in rgb[iy, ix])
            if band == 0:
                rgb[iy, ix] = blend_rgb(beach_c, dst, 128)
            elif band == 1:
                rgb[iy, ix] = beach_c
            elif band == 2:
                rgb[iy, ix] = mix_rgb(beach_c, water_c)
            else:
                rgb[iy, ix] = water_c

def draw_recv_py (rgb, x, y, rad, water, beach, x0, y0, x1, y1, mask=None):
    rad = max(RAD_MIN, int(rad))
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        stamp_one_py(rgb, x, y, draw_r, band, water, beach, x0, y0, x1, y1, set(), mask)

def draw_bands_py (rgb, pts, rad, skips, water, beach, x0, y0, x1, y1, mask=None):
    if len(pts) < 2:
        return
    rad = max(RAD_MIN, int(rad))
    samples, _total = densify_path(pts, 1.0)
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        skip = band_skip(skips, draw_r, rad)
        n = len(samples)
        cover = set()
        for i, (x, y, _arc) in enumerate(samples):
            if i < skip or i >= n - skip:
                continue
            stamp_one_py(rgb, x, y, draw_r, band, water, beach, x0, y0, x1, y1, cover, mask)

def draw_recv (rgb, x, y, rad, water, beach, x0, y0, x1, y1, mask=None):
    lib = fast_lib()
    if not lib:
        draw_recv_py(rgb, x, y, rad, water, beach, x0, y0, x1, y1, mask)
        return
    water, beach = as_u8(water), as_u8(beach)
    rh = rw = 0
    rgb_a = None
    if rgb is not None:
        rgb_a = as_u8(rgb)
        rh, rw = rgb_a.shape[:2]
    mask_a = None if mask is None else as_u8(mask)
    if mask_a is not None:
        rh, rw = mask_a.shape[:2]
    lib.rb_recv(
        ptr_u8(rgb_a), rh, rw, ptr_u8(mask_a), float(x), float(y), int(rad), ptr_u8(water), water.shape[0],
        water.shape[1], ptr_u8(beach), beach.shape[0], beach.shape[1], int(x0), int(y0), int(x1), int(y1),
        0 if rgb is None else 1)
    if rgb is not None and rgb_a is not rgb:
        rgb[...] = rgb_a
    if mask is not None and mask_a is not mask:
        mask[...] = mask_a

def draw_bands (rgb, pts, rad, skips, water, beach, x0, y0, x1, y1, mask=None):
    if len(pts) < 2:
        return
    lib = fast_lib()
    if not lib:
        draw_bands_py(rgb, pts, rad, skips, water, beach, x0, y0, x1, y1, mask)
        return
    xs, ys = samp_xy(pts)
    water, beach = as_u8(water), as_u8(beach)
    sk = np.ascontiguousarray([int(v) for v in skips], np.int32)
    rh = rw = 0
    rgb_a = None
    if rgb is not None:
        rgb_a = as_u8(rgb)
        rh, rw = rgb_a.shape[:2]
    mask_a = None if mask is None else as_u8(mask)
    if mask_a is not None:
        rh, rw = mask_a.shape[:2]
    lib.rb_bands(
        ptr_u8(rgb_a), rh, rw, ptr_u8(mask_a), xs.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        ys.ctypes.data_as(ctypes.POINTER(ctypes.c_double)), len(xs), int(rad),
        sk.ctypes.data_as(ctypes.POINTER(ctypes.c_int)), ptr_u8(water), water.shape[0], water.shape[1],
        ptr_u8(beach), beach.shape[0], beach.shape[1], int(x0), int(y0), int(x1), int(y1), 0 if rgb is None else 1)
    if rgb is not None and rgb_a is not rgb:
        rgb[...] = rgb_a
    if mask is not None and mask_a is not mask:
        mask[...] = mask_a

def paint_board (bd, skips, water, beach, back, pct):
    x0, y0, x1, y1 = board_box()
    mw, mh = x1 - x0, y1 - y0
    back = as_u8(back)
    rgb = np.empty((mh, mw, 3), np.uint8)
    lib = fast_lib()
    if lib:
        lib.rb_fill(
            ptr_u8(rgb), mh, mw, ptr_u8(back), back.shape[0], back.shape[1], int(x0), int(y0))
    else:
        gy = np.arange(y0, y1)
        gx = np.arange(x0, x1)
        rgb = back[gy[:, None] % back.shape[0], gx[None, :] % back.shape[1]].copy()
    for i in range(bd.n_cent()):
        draw_recv(rgb, bd.m_cx[i], bd.m_cy[i], bd.m_cp[i]["rad"], water, beach, x0, y0, x1, y1)
    for i in range(bd.n_seg()):
        for pts in seg_draws(i, bd.m_pts[i]):
            draw_bands(rgb, pts, bd.m_sp[i]["rad"], skips, water, beach, x0, y0, x1, y1)
    im = Image.fromarray(rgb, "RGB")
    scale = max(1, int(pct) // 100)
    if scale != 1:
        im = im.resize((mw * scale, mh * scale), Image.NEAREST)
    return im, x0, y0, scale

def cell_box (pts, rad):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = max(RAD_MIN, int(rad)) + 3
    return int(math.floor(min(xs))) - pad, int(math.floor(min(ys))) - pad, int(math.ceil(max(xs))) + pad, int(
        math.ceil(max(ys))) + pad

def cell_box_m (pts, rad):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = max(RAD_MIN, int(rad)) + 3 + N_MARG
    return int(math.floor(min(xs))) - pad, int(math.floor(min(ys))) - pad, int(math.ceil(max(xs))) + pad, int(
        math.ceil(max(ys))) + pad

def sheet_stamp_py (cell, x, y, draw_r, band, water, beach, x0, y0, x1, y1, cover):
    cx0 = max(x0, int(math.floor(x - draw_r - 1)))
    cy0 = max(y0, int(math.floor(y - draw_r - 1)))
    cx1 = min(x1 - 1, int(math.ceil(x + draw_r + 1)))
    cy1 = min(y1 - 1, int(math.ceil(y + draw_r + 1)))
    for my in range(cy0, cy1 + 1):
        for mx in range(cx0, cx1 + 1):
            if (mx, my) in cover or math.hypot(mx + 0.5 - x, my + 0.5 - y) > draw_r:
                continue
            cover.add((mx, my))
            beach_c = tex_at(beach, mx, my)
            water_c = tex_at(water, mx, my)
            ix, iy = mx - x0, my - y0
            if not (0 <= iy < cell.shape[0] and 0 <= ix < cell.shape[1]):
                continue
            if band == 0:
                cell[iy, ix] = (beach_c[0], beach_c[1], beach_c[2], 128)
            elif band == 1:
                cell[iy, ix] = (beach_c[0], beach_c[1], beach_c[2], 255)
            elif band == 2:
                mix = mix_rgb(beach_c, water_c)
                cell[iy, ix] = (mix[0], mix[1], mix[2], 255)
            else:
                cell[iy, ix] = (water_c[0], water_c[1], water_c[2], 255)

def bake_seg (pts, rad, skips, water, beach):
    x0, y0, x1, y1 = cell_box(pts, rad)
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    cell = np.empty((h, w, 4), np.uint8)
    cell[:, :] = MAG
    lib = fast_lib()
    water, beach = as_u8(water), as_u8(beach)
    if lib and len(pts) >= 2:
        xs, ys = samp_xy(pts)
        sk = np.ascontiguousarray([int(v) for v in skips], np.int32)
        cell = as_u8(cell)
        lib.rb_sheet_bands(
            ptr_u8(cell), h, w, xs.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ys.ctypes.data_as(ctypes.POINTER(ctypes.c_double)), len(xs), int(rad),
            sk.ctypes.data_as(ctypes.POINTER(ctypes.c_int)), ptr_u8(water), water.shape[0], water.shape[1],
            ptr_u8(beach), beach.shape[0], beach.shape[1], int(x0), int(y0), int(x1), int(y1))
        return cell, x0, y0
    rad = max(RAD_MIN, int(rad))
    samples, _total = densify_path(pts, 1.0)
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        skip = band_skip(skips, draw_r, rad)
        n = len(samples)
        cover = set()
        for i, (x, y, _arc) in enumerate(samples):
            if i < skip or i >= n - skip:
                continue
            sheet_stamp_py(cell, x, y, draw_r, band, water, beach, x0, y0, x1, y1, cover)
    return cell, x0, y0

def bake_recv (rad, water, beach):
    rad = max(RAD_MIN, int(rad))
    side = 2 * rad + 5
    cell = np.empty((side, side, 4), np.uint8)
    cell[:, :] = MAG
    cx = cy = rad + 2
    lib = fast_lib()
    water, beach = as_u8(water), as_u8(beach)
    if lib:
        cell = as_u8(cell)
        lib.rb_sheet_recv(
            ptr_u8(cell), side, side, float(cx), float(cy), int(rad), ptr_u8(water), water.shape[0], water.shape[1],
            ptr_u8(beach), beach.shape[0], beach.shape[1], 0, 0, side, side)
        return cell
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        sheet_stamp_py(cell, cx, cy, draw_r, band, water, beach, 0, 0, side, side, set())
    return cell

def tile_mask_box (r, c):
    ox, oy = tile_xy(r, c)
    pad = RAD_MAX + JIT_MAX + 4 + N_MARG
    return ox - HW - pad, oy - HH - pad, ox + HW + pad, oy + HH + pad

def bake_masks (bd, skips):
    cells = []
    water = np.full((1, 1, 3), 40, np.uint8)
    beach = np.full((1, 1, 3), 180, np.uint8)
    for r in range(N_TILE):
        for c in range(N_TILE):
            x0, y0, x1, y1 = tile_mask_box(r, c)
            w, h = x1 - x0, y1 - y0
            mask = np.zeros((h, w), np.uint8)
            rgb = np.zeros((h, w, 3), np.uint8)
            ks = (0, 1) if bd.m_dual else (0,)
            for k in ks:
                i = cent_id(r, c, k, bd.m_dual)
                draw_recv(rgb, bd.m_cx[i], bd.m_cy[i], bd.m_cp[i]["rad"], water, beach, x0, y0, x1, y1, mask)
            segs = list(incident(r, c))
            if bd.m_dual:
                segs.append(N_BSEG + site_id(r, c))
            for s in segs:
                for pts in seg_draws(s, bd.m_pts[s]):
                    draw_bands(rgb, pts, bd.m_sp[s]["rad"], skips, water, beach, x0, y0, x1, y1, mask)
            cell = np.empty((h, w, 4), np.uint8)
            cell[:, :] = MAG
            lib = fast_lib()
            if lib:
                cell = as_u8(cell)
                lib.rb_cell(ptr_u8(cell), ptr_u8(as_u8(mask)), None, h, w, 1)
            else:
                for y in range(h):
                    for x in range(w):
                        if mask[y, x]:
                            cell[y, x] = (0, 0, 0, 255)
            cells.append((cell, x0, y0))
    return cells

def fill_skip (skips, extra):
    band = 1 if extra >= 0 else 2
    return max(0, int(skips[band]))

def stamp_mask (mask, x, y, draw_r, x0, y0, x1, y1, cover):
    if draw_r < 0:
        return
    stamp_one_py(None, x, y, draw_r, 0, None, None, x0, y0, x1, y1, cover, mask)

def fill_recv (mask, x, y, rad, extra, x0, y0, x1, y1):
    stamp_mask(mask, x, y, max(RAD_MIN, int(rad)) - 1 + extra, x0, y0, x1, y1, set())

def fill_seg (mask, pts, rad, extra, skips, x0, y0, x1, y1):
    if len(pts) < 2:
        return
    draw_r = max(RAD_MIN, int(rad)) - 1 + extra
    if draw_r < 0:
        return
    samples, _total = densify_path(pts, 1.0)
    skip = fill_skip(skips, extra)
    n = len(samples)
    cover = set()
    for i, (x, y, _arc) in enumerate(samples):
        if i < skip or i >= n - skip:
            continue
        stamp_mask(mask, x, y, draw_r, x0, y0, x1, y1, cover)

def tile_fill (bd, skips, r, c, extra):
    x0, y0, x1, y1 = tile_mask_box(r, c)
    mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    ks = (0, 1) if bd.m_dual else (0,)
    for k in ks:
        i = cent_id(r, c, k, bd.m_dual)
        fill_recv(mask, bd.m_cx[i], bd.m_cy[i], bd.m_cp[i]["rad"], extra, x0, y0, x1, y1)
    segs = list(incident(r, c))
    if bd.m_dual:
        segs.append(N_BSEG + site_id(r, c))
    for s in segs:
        for pts in seg_draws(s, bd.m_pts[s]):
            fill_seg(mask, pts, bd.m_sp[s]["rad"], extra, skips, x0, y0, x1, y1)
    return mask, x0, y0

def pack_mask (mask):
    h, w = mask.shape
    cell = np.empty((h, w, 4), np.uint8)
    cell[:, :] = MAG
    lib = fast_lib()
    if lib:
        cell = as_u8(cell)
        lib.rb_cell(ptr_u8(cell), ptr_u8(as_u8(mask)), None, h, w, 1)
    else:
        for y in range(h):
            for x in range(w):
                if mask[y, x]:
                    cell[y, x] = (0, 0, 0, 255)
    return cell

def seg_fill (pts, rad, extra, skips):
    x0, y0, x1, y1 = cell_box_m(pts, rad)
    mask = np.zeros((max(1, y1 - y0), max(1, x1 - x0)), np.uint8)
    fill_seg(mask, pts, rad, extra, skips, x0, y0, x1, y1)
    return mask, x0, y0

def recv_fill (rad, extra):
    rad = max(RAD_MIN, int(rad))
    draw_r = rad - 1 + extra
    side = 2 * (rad - 1 + N_MARG) + 5
    mask = np.zeros((side, side), np.uint8)
    cx = cy = side // 2
    stamp_mask(mask, float(cx), float(cy), draw_r, 0, 0, side, side, set())
    return mask, -cx, -cy

def write_seg_masks (root, bd, skips):
    fills = []
    inns = []
    for i in range(bd.n_seg()):
        inn, x0, y0 = seg_fill(bd.m_pts[i], bd.m_sp[i]["rad"], -1, skips)
        inns.append((inn, x0, y0))
    for extra in range(N_MARG):
        raw, cells = [], []
        for i in range(bd.n_seg()):
            mask, x0, y0 = seg_fill(bd.m_pts[i], bd.m_sp[i]["rad"], extra, skips)
            raw.append((mask, x0, y0))
            cells.append((pack_mask(mask), x0, y0))
        fills.append(raw)
        write_seg_sheet(root, "river_sm%d" % extra, cells)
        rraw, rcells = [], []
        rmask, rx, ry = recv_fill(max(bd.m_cp[i]["rad"] for i in range(bd.n_cent())), extra)
        rraw.append((rmask, rx, ry))
        rcells.append((pack_mask(rmask), rx, ry))
        write_recv_mask(root, "river_rm%d" % extra, rcells[0])
    for extra in range(N_MARG):
        cells = []
        for i, (cur, x0, y0) in enumerate(fills[extra]):
            prev = inns[i][0] if extra == 0 else fills[extra - 1][i][0]
            band = ((cur > 0) & (prev == 0)).astype(np.uint8)
            cells.append((pack_mask(band), x0, y0))
        write_seg_sheet(root, "river_smb%d" % extra, cells)
        rad = max(bd.m_cp[i]["rad"] for i in range(bd.n_cent()))
        cur, rx, ry = recv_fill(rad, extra)
        prev, _a, _b = recv_fill(rad, extra - 1)
        band = ((cur > 0) & (prev == 0)).astype(np.uint8)
        write_recv_mask(root, "river_rmb%d" % extra, (pack_mask(band), rx, ry))
    return None

def write_seg_sheet (root, name, cells):
    cw = max(cell.shape[1] for cell, _x, _y in cells)
    ch = max(cell.shape[0] for cell, _x, _y in cells)
    cols, rows = 8, (len(cells) + 7) // 8
    sheet = np.empty((rows * ch, cols * cw, 4), np.uint8)
    sheet[:, :] = MAG
    inv = []
    for i, (cell, x0, y0) in enumerate(cells):
        rr, cc = divmod(i, cols)
        sheet[rr * ch:rr * ch + cell.shape[0], cc * cw:cc * cw + cell.shape[1]] = cell
        inv.append((i, rr, cc, x0, y0, cell.shape[1], cell.shape[0]))
    Image.fromarray(sheet, "RGBA").save(os.path.join(root, name + ".png"))
    with open(os.path.join(root, name + ".inv"), "w", encoding="utf-8") as f:
        f.write("# id row col origin_x origin_y cell_w cell_h\n")
        for row in inv:
            f.write("cell==%d %d %d %d %d %d %d\n" % row)
    return cw, ch

def write_recv_mask (root, name, cell):
    pix, _x, _y = cell
    Image.fromarray(pix, "RGBA").save(os.path.join(root, name + ".png"))

def write_mask_sheet (root, name, cells):
    mh = max(cell.shape[0] for cell, _x, _y in cells)
    mw = max(cell.shape[1] for cell, _x, _y in cells)
    sheet = np.empty((N_TILE * mh, N_TILE * mw, 4), np.uint8)
    sheet[:, :] = MAG
    inv = []
    for i, (cell, x0, y0) in enumerate(cells):
        r, c, _k = cent_rc(i)
        sheet[r * mh:r * mh + cell.shape[0], c * mw:c * mw + cell.shape[1]] = cell
        inv.append((r, c, x0, y0, cell.shape[1], cell.shape[0]))
    Image.fromarray(sheet, "RGBA").save(os.path.join(root, name + ".png"))
    return inv, mw, mh

def bake_sheets (name, bd, skips, water, beach, tex_w, tex_b):
    root = sheet_root(name)
    os.makedirs(root, exist_ok=True)
    segs = [bake_seg(bd.m_pts[i], bd.m_sp[i]["rad"], skips, water, beach) for i in range(bd.n_seg())]
    cw = max(cell.shape[1] for cell, _x, _y in segs)
    ch = max(cell.shape[0] for cell, _x, _y in segs)
    cols, rows = 8, (bd.n_seg() + 7) // 8
    sheet = np.empty((rows * ch, cols * cw, 4), np.uint8)
    sheet[:, :] = MAG
    inv = []
    for i, (cell, x0, y0) in enumerate(segs):
        rr, cc = divmod(i, cols)
        sheet[rr * ch:rr * ch + cell.shape[0], cc * cw:cc * cw + cell.shape[1]] = cell
        (ax, ay), (bx, by) = bd.seg_xy(i)
        inv.append((i, rr, cc, x0, y0, ax, ay, bx, by, cell.shape[1], cell.shape[0]))
    Image.fromarray(sheet, "RGBA").save(os.path.join(root, "river.png"))
    recv = bake_recv(max(bd.m_cp[i]["rad"] for i in range(bd.n_cent())), water, beach)
    Image.fromarray(recv, "RGBA").save(os.path.join(root, "river_recv.png"))
    with open(os.path.join(root, "river_recv.inv"), "w", encoding="utf-8") as f:
        f.write("# id r c k x y\n")
        for i in range(bd.n_cent()):
            r, c, k = cent_rc(i, bd.m_dual)
            f.write("recv==%d %d %d %d %.3f %.3f\n" % (i, r, c, k, bd.m_cx[i], bd.m_cy[i]))
    with open(os.path.join(root, "river_own.inv"), "w", encoding="utf-8") as f:
        f.write("# t n e s w c0 c1\n")
        f.write("# n e s w: centre that owns that border\n")
        f.write("# c0 c1: borders owned by centre 0 and centre 1\n")
        f.write("# connector is needed when both centres are reached from a neighbour tile\n")
        for t in range(N_SITE):
            f.write("%s\n" % own_line(t, bd.m_own[t]))
    write_seg_masks(root, bd, skips)
    with open(os.path.join(root, "river.inv"), "w", encoding="utf-8") as f:
        f.write("# id row col origin_x origin_y start_x start_y end_x end_y cell_w cell_h\n")
        for row in inv:
            f.write("cell==%d %d %d %d %d %.3f %.3f %.3f %.3f %d %d\n" % row)
    with open(os.path.join(root, "sheets.cfg"), "w", encoding="utf-8") as f:
        f.write("kind==exact8\n")
        f.write("n==%d\n" % N_TILE)
        f.write("seg_n==%d\ncent_n==%d\n" % (bd.n_seg(), bd.n_cent()))
        f.write("dual==%s\n" % ("true" if bd.m_dual else "false"))
        f.write("cell_w==%d\ncell_h==%d\n" % (cw, ch))
        f.write("mask_n==%d\n" % N_MARG)
        f.write("seg_mask==1\n")
        f.write("water==%s\nbeach==%s\n" % (tex_w, tex_b))
        f.write("magenta==255,0,255\n")
        f.write("river_rad==%d\n" % max(bd.m_cp[i]["rad"] for i in range(bd.n_cent())))
        f.write("river_skip==%s\n" % ",".join(str(int(v)) for v in skips))
    return root

def write_board (path, bd, meta):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for k in (
            "water", "beach", "back", "grid", "dots", "dual", "zoom", "comp", "rough", "drama", "margin", "rad", "jit",
            "skip"):
            f.write("%s==%s\n" % (k, meta[k]))
        for t in range(N_SITE):
            f.write("%s\n" % own_line(t, bd.m_own[t]))
        for i in range(bd.n_cent()):
            r, c, k = cent_rc(i, bd.m_dual)
            f.write("cent==%d %d %d %.6f %.6f %d\n" % (r, c, k, bd.m_cx[i], bd.m_cy[i], bd.m_clk[i]))
            f.write("cprm==%d %s\n" % (i, prm_txt(bd.m_cp[i])))
        for i in range(bd.n_seg()):
            f.write("seg==%d %d %d\n" % (i, bd.m_slk[i], len(bd.m_pts[i])))
            f.write("sprm==%d %s\n" % (i, prm_txt(bd.m_sp[i])))
            for x, y in bd.m_pts[i]:
                f.write("pt==%.6f %.6f\n" % (x, y))
        for r in range(N_TILE):
            for c in range(N_TILE):
                f.write("tile==%d %d %d\n" % (r, c, bd.m_ton[site_id(r, c)]))

def read_board (path, bd):
    meta = {}
    cur = -1
    pts = []
    bd.m_dual = 0
    bd.m_ton = [0] * N_SITE
    for line in read_cfg_lines(path):
        if line.startswith("dual=="):
            bd.m_dual = 1 if line.split("==", 1)[1] == "true" else 0
            meta["dual"] = line.split("==", 1)[1]
        elif line.startswith("own=="):
            t, row = own_parse(line.split("==", 1)[1])
            bd.m_own[t] = row
        elif line.startswith("tile=="):
            r, c, on = line.split("==", 1)[1].split()
            bd.m_ton[site_id(int(r), int(c))] = 1 if int(on) else 0
        elif line.startswith("cent=="):
            parts = line.split("==", 1)[1].split()
            if len(parts) == 6:
                r, c, k, x, y, lk = parts
            else:
                r, c, x, y, lk = parts
                k = 0
            i = cent_id(int(r), int(c), int(k), bd.m_dual)
            bd.m_cx[i], bd.m_cy[i], bd.m_clk[i] = float(x), float(y), int(lk)
        elif line.startswith("cprm=="):
            i, rest = line.split("==", 1)[1].split(" ", 1)
            bd.m_cp[int(i)] = prm_parse(rest)
        elif line.startswith("sprm=="):
            i, rest = line.split("==", 1)[1].split(" ", 1)
            bd.m_sp[int(i)] = prm_parse(rest)
        elif line.startswith("seg=="):
            if cur >= 0:
                bd.m_pts[cur] = pts
            i, lk, _n = line.split("==", 1)[1].split()
            cur = int(i)
            bd.m_slk[cur] = int(lk)
            pts = []
        elif line.startswith("pt=="):
            x, y = line.split("==", 1)[1].split()
            pts.append((float(x), float(y)))
        elif "==" in line:
            k, v = line.split("==", 1)
            meta[k] = v
    if cur >= 0:
        bd.m_pts[cur] = pts
    return meta

class RiverBoard:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("River board")
        self.m_bd = Board()
        self.m_tex = {tex_lab(p): p for p in list_tex()}
        self.m_tl = sorted(self.m_tex)
        self.m_tim = {}
        self.m_cfg = ""
        self.m_sht = ""
        self.m_cell = None
        self.m_tph = None
        self.m_timg = None
        self.m_zp = ZOOM_DEF
        self.m_ph = None
        self.m_lph = None
        self.m_x0 = 0
        self.m_y0 = 0
        self.m_sc = 1
        self.m_sel = None
        self.m_dirty = 1
        self.m_im = None
        self.m_hold = 0
        self.m_gp = prm_new()
        self.m_comp = tk.IntVar(value=COMP_DEF)
        self.m_rough = tk.DoubleVar(value=ROUGH_DEF)
        self.m_drama = tk.DoubleVar(value=DRAMA_DEF)
        self.m_marg = tk.IntVar(value=MARG_DEF)
        self.m_rad = tk.IntVar(value=RAD_DEF)
        self.m_jit = tk.IntVar(value=JIT_DEF)
        self.m_grid = tk.IntVar(value=1)
        self.m_dot = tk.IntVar(value=1)
        self.m_dual = tk.IntVar(value=0)
        self.m_fm = tk.IntVar(value=0)
        self.m_frn = tk.IntVar(value=0)
        self.m_fmg = None
        self.m_bm = tk.IntVar(value=0)
        self.m_bgp = tk.IntVar(value=GAP_DEF)
        self.m_br = tk.IntVar(value=3)
        self.m_hgp = tk.IntVar(value=100)
        self.m_rtp = tk.IntVar(value=100)
        self.m_for = load_forest()
        self.m_tre = load_trees()
        self.m_bshs = load_bush(3)
        self.m_farm = None
        self.m_fph = None
        self.m_bph = None
        water = tex_lab(pick_tex(list(self.m_tex.values()), ("ocean", "sea", "coast1"))) if self.m_tex else ""
        beach = tex_lab(pick_tex(list(self.m_tex.values()), ("coast", "desert"))) if self.m_tex else ""
        back = tex_lab(pick_tex(list(self.m_tex.values()), ("grassland3", "grassland", "plains"))) if self.m_tex else ""
        self.m_wv = tk.StringVar(value=water)
        self.m_bv = tk.StringVar(value=beach)
        self.m_kv = tk.StringVar(value=back)
        self.build()
        self.load_latest()
        self.sync_tab()
        self.redraw()

    def tex_im (self, lab):
        path = self.m_tex.get(lab, "")
        if path not in self.m_tim:
            self.m_tim[path] = load_rgb(path)
        return self.m_tim[path]

    def skips (self):
        return list(SKIP_DEF)

    def slide_prm (self):
        return prm_new(
            self.m_comp.get(), self.m_rough.get(), self.m_drama.get(), self.m_marg.get(), self.m_rad.get(),
            self.m_jit.get())

    def show_prm (self, p):
        self.m_hold = 1
        self.m_comp.set(int(p["comp"]))
        self.m_rough.set(float(p["rough"]))
        self.m_drama.set(float(p["drama"]))
        self.m_marg.set(int(p["marg"]))
        self.m_rad.set(max(RAD_MIN, min(RAD_MAX, int(p["rad"]))))
        self.m_jit.set(max(0, min(JIT_MAX, int(p["jit"]))))
        self.m_hold = 0

    def cur_prm (self):
        if self.m_sel is None:
            return self.m_gp
        kind, i = self.m_sel
        return self.m_bd.m_cp[i] if kind == "c" else self.m_bd.m_sp[i]

    def sync_btn (self):
        self.m_bc.config(state=tk.DISABLED if self.m_sel and self.m_sel[0] == "s" else tk.NORMAL)
        self.m_bs.config(state=tk.DISABLED if self.m_sel and self.m_sel[0] == "c" else tk.NORMAL)

    def set_sel (self, hit):
        self.m_sel = hit
        self.show_prm(self.cur_prm())
        self.sync_btn()
        self.redraw()

    def on_slide (self, _v=None):
        if self.m_hold:
            return
        p = self.slide_prm()
        old = self.cur_prm()["rad"]
        if self.m_sel is None:
            self.m_gp = p
            for i in range(self.m_bd.n_cent()):
                if not self.m_bd.m_clk[i]:
                    self.m_bd.m_cp[i]["rad"] = p["rad"]
            for i in range(self.m_bd.n_seg()):
                if not self.m_bd.m_slk[i]:
                    self.m_bd.m_sp[i]["rad"] = p["rad"]
        elif self.m_sel[0] == "c":
            self.m_bd.m_cp[self.m_sel[1]] = p
        else:
            self.m_bd.m_sp[self.m_sel[1]] = p
        if p["rad"] != old:
            self.m_dirty = 1
            self.redraw()

    def build (self):
        top = tk.Frame(self.m_root)
        top.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(
            top, text="Sheet", width=8, bg="#ffb3b3", activebackground="#ffd0d0", command=self.on_sheet).pack(
            side=tk.LEFT, padx=2)
        tk.Button(top, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Label(top, text="Config").pack(side=tk.LEFT, padx=(10, 2))
        self.m_cv = tk.StringVar(value="")
        self.m_cd = ttk.Combobox(top, textvariable=self.m_cv, values=list_cfgs(), width=16, state="readonly")
        self.m_cd.pack(side=tk.LEFT, padx=2)
        self.m_cd.bind("<Button-1>", lambda _e: self.m_cd.config(values=list_cfgs()))
        self.m_cd.bind("<<ComboboxSelected>>", self.on_load)
        self.m_st = tk.Label(top, text="", anchor=tk.W)
        self.m_st.pack(side=tk.LEFT, padx=10)
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.m_bc = tk.Button(bar, text="Regen centres", width=14, command=self.on_rcent)
        self.m_bc.pack(side=tk.LEFT, padx=2)
        self.m_bs = tk.Button(bar, text="Regen segments", width=15, command=self.on_rseg)
        self.m_bs.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zout).pack(side=tk.LEFT, padx=(12, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zin).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar, text="Grid", variable=self.m_grid, command=self.redraw).pack(side=tk.LEFT, padx=6)
        tk.Checkbutton(bar, text="Centres", variable=self.m_dot, command=self.redraw).pack(side=tk.LEFT, padx=6)
        tk.Checkbutton(bar, text="Dual", variable=self.m_dual, command=self.on_dual).pack(side=tk.LEFT, padx=6)
        sl = tk.Frame(self.m_root)
        sl.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        for lab, var, a, b, step in (
            ("Complexity", self.m_comp, 2, 10, 1),
            ("Roughness", self.m_rough, 0.1, 2.0, 0.1),
            ("Drama", self.m_drama, 0.0, 0.4, 0.01),
            ("Margin", self.m_marg, 0, 24, 1),
            ("Radius", self.m_rad, RAD_MIN, RAD_MAX, 1),
            ("Jitter", self.m_jit, 0, JIT_MAX, 1)):
            tk.Scale(
                sl, from_=a, to=b, resolution=step, orient=tk.HORIZONTAL, length=100, variable=var, label=lab,
                command=self.on_slide).pack(side=tk.LEFT, padx=3)
        tx = tk.Frame(self.m_root)
        tx.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        for lab, var in (("Water", self.m_wv), ("Beach", self.m_bv), ("Back", self.m_kv)):
            tk.Label(tx, text=lab).pack(side=tk.LEFT, padx=(8, 2))
            dd = ttk.Combobox(tx, textvariable=var, values=self.m_tl, width=18, state="readonly")
            dd.pack(side=tk.LEFT, padx=2)
            dd.bind("<<ComboboxSelected>>", self.on_tex)
        self.m_nb = ttk.Notebook(self.m_root)
        self.m_nb.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        left = tk.Frame(self.m_nb)
        right = tk.Frame(self.m_nb)
        tile = tk.Frame(self.m_nb)
        forest = tk.Frame(self.m_nb)
        bush = tk.Frame(self.m_nb)
        self.m_nb.add(left, text="Board")
        self.m_nb.add(right, text="Lock")
        self.m_nb.add(tile, text="Tiles")
        self.m_nb.add(forest, text="Forest")
        self.m_nb.add(bush, text="Bush")
        self.m_nb.tab(2, state="disabled")
        self.m_nb.tab(3, state="disabled")
        self.m_nb.tab(4, state="disabled")
        self.m_nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.m_can = tk.Canvas(left, width=CAN_W, height=CAN_H, bg=BG, highlightthickness=0)
        sx = tk.Scrollbar(left, orient=tk.HORIZONTAL, command=self.m_can.xview)
        sy = tk.Scrollbar(left, orient=tk.VERTICAL, command=self.m_can.yview)
        self.m_can.config(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can.bind("<Button-1>", self.on_can)
        self.m_can.bind("<Button-3>", self.on_can_lock)
        tk.Label(right, text="Click to cycle  green unlocked  yellow selected  red locked").pack(side=tk.TOP, anchor=tk.W)
        body = tk.Frame(right)
        body.pack(fill=tk.BOTH, expand=True)
        self.m_lck = tk.Canvas(body, width=CAN_W, height=CAN_H, bg=BG, highlightthickness=0)
        lx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=self.m_lck.xview)
        ly = tk.Scrollbar(body, orient=tk.VERTICAL, command=self.m_lck.yview)
        self.m_lck.config(xscrollcommand=lx.set, yscrollcommand=ly.set)
        ly.pack(side=tk.RIGHT, fill=tk.Y)
        lx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_lck.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_lck.bind("<Button-1>", self.on_lck)
        self.m_lck.bind("<Button-3>", self.on_lck_lock)
        tk.Label(tile, text="Click a tile to toggle its river from the sheet").pack(side=tk.TOP, anchor=tk.W)
        tbody = tk.Frame(tile)
        tbody.pack(fill=tk.BOTH, expand=True)
        self.m_til = tk.Canvas(tbody, width=CAN_W, height=CAN_H, bg=BG, highlightthickness=0)
        txb = tk.Scrollbar(tbody, orient=tk.HORIZONTAL, command=self.m_til.xview)
        tyb = tk.Scrollbar(tbody, orient=tk.VERTICAL, command=self.m_til.yview)
        self.m_til.config(xscrollcommand=txb.set, yscrollcommand=tyb.set)
        tyb.pack(side=tk.RIGHT, fill=tk.Y)
        txb.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_til.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_til.bind("<Button-1>", self.on_tile)
        fbar = tk.Frame(forest)
        fbar.pack(side=tk.TOP, fill=tk.X)
        tk.Label(fbar, text="Click a tile to toggle its river from the sheet").pack(side=tk.LEFT, padx=4)
        tk.Scale(
            fbar, from_=0, to=N_MARG - 1, resolution=1, orient=tk.HORIZONTAL, length=120, variable=self.m_fm,
            label="Margin", command=self.on_fm).pack(side=tk.LEFT, padx=8)
        tk.Checkbutton(fbar, text="Random margin", variable=self.m_frn, command=self.on_frn).pack(side=tk.LEFT, padx=8)
        tk.Button(fbar, text="Random", width=8, command=self.on_frr).pack(side=tk.LEFT, padx=2)
        fbody = tk.Frame(forest)
        fbody.pack(fill=tk.BOTH, expand=True)
        self.m_forc = tk.Canvas(fbody, width=CAN_W, height=CAN_H, bg=BG, highlightthickness=0)
        fx = tk.Scrollbar(fbody, orient=tk.HORIZONTAL, command=self.m_forc.xview)
        fy = tk.Scrollbar(fbody, orient=tk.VERTICAL, command=self.m_forc.yview)
        self.m_forc.config(xscrollcommand=fx.set, yscrollcommand=fy.set)
        fy.pack(side=tk.RIGHT, fill=tk.Y)
        fx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_forc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_forc.bind("<Button-1>", self.on_for)
        bbar = tk.Frame(bush)
        bbar.pack(side=tk.TOP, fill=tk.X)
        tk.Label(bbar, text="Click a tile to toggle its river from the sheet").pack(side=tk.LEFT, padx=4)
        tk.Scale(
            bbar, from_=0, to=N_MARG - 1, resolution=1, orient=tk.HORIZONTAL, length=120, variable=self.m_bm,
            label="Band", command=self.on_bm).pack(side=tk.LEFT, padx=8)
        tk.Scale(
            bbar, from_=1, to=GAP_MAX, resolution=1, orient=tk.HORIZONTAL, length=120, variable=self.m_bgp,
            label="Interval", command=self.on_bm).pack(side=tk.LEFT, padx=8)
        tk.Scale(
            bbar, from_=1, to=10, resolution=1, orient=tk.HORIZONTAL, length=120, variable=self.m_br,
            label="Radius", command=self.on_br).pack(side=tk.LEFT, padx=8)
        tk.Label(bbar, text="Farm").pack(side=tk.LEFT, padx=(8, 2))
        farms = list_farms()
        self.m_fmv = tk.StringVar(value=farms[0] if farms else "")
        self.m_fmd = ttk.Combobox(bbar, textvariable=self.m_fmv, values=farms, width=14, state="readonly")
        self.m_fmd.pack(side=tk.LEFT, padx=2)
        self.m_fmd.bind("<Button-1>", lambda _e: self.m_fmd.config(values=list_farms()))
        self.m_fmd.bind("<<ComboboxSelected>>", self.on_farm)
        tk.Label(bbar, text="Hedge").pack(side=tk.LEFT, padx=(8, 2))
        hdgs = list_hdgs(self.m_fmv.get())
        pref = "hedges1-bush-sparse" if "hedges1-bush-sparse" in hdgs else (hdgs[0] if hdgs else "")
        self.m_hdv = tk.StringVar(value=pref)
        self.m_hdd = ttk.Combobox(bbar, textvariable=self.m_hdv, values=hdgs, width=22, state="readonly")
        self.m_hdd.pack(side=tk.LEFT, padx=2)
        self.m_hdd.bind("<Button-1>", lambda _e: self.m_hdd.config(values=list_hdgs(self.m_fmv.get())))
        self.m_hdd.bind("<<ComboboxSelected>>", self.on_farm)
        bbar2 = tk.Frame(bush)
        bbar2.pack(side=tk.TOP, fill=tk.X)
        tk.Scale(
            bbar2, from_=0, to=100, resolution=1, orient=tk.HORIZONTAL, length=140, variable=self.m_hgp,
            label="Hedges", command=self.on_bm).pack(side=tk.LEFT, padx=8)
        tk.Scale(
            bbar2, from_=0, to=100, resolution=1, orient=tk.HORIZONTAL, length=140, variable=self.m_rtp,
            label="River trees", command=self.on_bm).pack(side=tk.LEFT, padx=8)
        self.load_farm()
        bbody = tk.Frame(bush)
        bbody.pack(fill=tk.BOTH, expand=True)
        self.m_bcan = tk.Canvas(bbody, width=CAN_W, height=CAN_H, bg=BG, highlightthickness=0)
        bx = tk.Scrollbar(bbody, orient=tk.HORIZONTAL, command=self.m_bcan.xview)
        by = tk.Scrollbar(bbody, orient=tk.VERTICAL, command=self.m_bcan.yview)
        self.m_bcan.config(xscrollcommand=bx.set, yscrollcommand=by.set)
        by.pack(side=tk.RIGHT, fill=tk.Y)
        bx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_bcan.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_bcan.bind("<Button-1>", self.on_bsh)

    def meta (self):
        return {
            "water": self.m_wv.get(), "beach": self.m_bv.get(), "back": self.m_kv.get(),
            "grid": "true" if self.m_grid.get() else "false",
            "dots": "true" if self.m_dot.get() else "false",
            "dual": "true" if self.m_dual.get() else "false", "zoom": str(self.m_zp),
            "comp": str(int(self.m_gp["comp"])), "rough": "%.6f" % float(self.m_gp["rough"]),
            "drama": "%.6f" % float(self.m_gp["drama"]), "margin": str(int(self.m_gp["marg"])),
            "rad": str(int(self.m_gp["rad"])), "jit": str(int(self.m_gp["jit"])),
            "skip": ",".join(str(v) for v in SKIP_DEF)}

    def apply_meta (self, d):
        if d.get("water") in self.m_tex:
            self.m_wv.set(d["water"])
        if d.get("beach") in self.m_tex:
            self.m_bv.set(d["beach"])
        if d.get("back") in self.m_tex:
            self.m_kv.set(d["back"])
        self.m_grid.set(1 if d.get("grid", "true") == "true" else 0)
        self.m_dot.set(1 if d.get("dots", "true") == "true" else 0)
        self.m_dual.set(1 if d.get("dual", "false") == "true" else 0)
        self.m_zp = int(float(d.get("zoom", self.m_zp)))
        if self.m_zp not in ZOOM_PCT:
            self.m_zp = ZOOM_DEF
        self.m_gp = prm_new(
            d.get("comp", self.m_gp["comp"]), d.get("rough", self.m_gp["rough"]), d.get("drama", self.m_gp["drama"]),
            d.get("margin", self.m_gp["marg"]), d.get("rad", self.m_gp["rad"]), d.get("jit", self.m_gp["jit"]))
        self.show_prm(self.m_gp if self.m_sel is None else self.cur_prm())

    def load_latest (self):
        name = latest_cfg()
        if name:
            self.load_name(name)

    def load_name (self, name):
        path = cfg_path(name)
        if not os.path.isfile(path):
            return
        meta = read_board(path, self.m_bd)
        self.m_sel = None
        self.m_bd.reset_prm(prm_new(
            meta.get("comp", COMP_DEF), meta.get("rough", ROUGH_DEF), meta.get("drama", DRAMA_DEF),
            meta.get("margin", MARG_DEF), meta.get("rad", RAD_DEF), meta.get("jit", JIT_DEF)))
        read_board(path, self.m_bd)
        self.apply_meta(meta)
        self.m_dual.set(1 if self.m_bd.m_dual else 0)
        self.sync_btn()
        self.m_cfg = name
        self.m_cv.set(name)
        self.sync_tab()

    def on_load (self, _ev=None):
        name = save_name(self.m_cv.get())
        if name:
            self.load_name(name)
            self.m_dirty = 1
            self.redraw()

    def on_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_cfg or "river8", parent=self.m_root))
        if not name:
            return
        write_board(cfg_path(name), self.m_bd, self.meta())
        self.m_cfg = name
        self.m_cv.set(name)
        self.m_cd.config(values=list_cfgs())
        self.m_st.config(text="saved %s" % name)

    def on_sheet (self):
        name = save_name(self.m_cfg or simpledialog.askstring(
            "Sheet", "Export name", initialvalue="river8", parent=self.m_root))
        if not name:
            return
        water = tex_arr(self.tex_im(self.m_wv.get()))
        beach = tex_arr(self.tex_im(self.m_bv.get()))
        root = bake_sheets(name, self.m_bd, self.skips(), water, beach, self.m_wv.get(), self.m_bv.get())
        self.m_sht = name
        if not self.m_cfg:
            self.m_cfg = name
            self.m_cv.set(name)
        self.sync_tab()
        self.m_st.config(text="exported %s" % root)

    def on_rseg (self):
        if self.m_sel and self.m_sel[0] == "c":
            return
        p = self.slide_prm()
        if self.m_sel and self.m_sel[0] == "s":
            self.m_bd.m_sp[self.m_sel[1]] = p
            self.m_bd.regen_seg(self.m_sel[1])
        else:
            self.m_gp = p
            for i in range(self.m_bd.n_seg()):
                if self.m_bd.m_slk[i]:
                    continue
                self.m_bd.m_sp[i] = prm_copy(p)
            self.m_bd.rand_seg()
        self.m_dirty = 1
        self.redraw()

    def on_rcent (self):
        if self.m_sel and self.m_sel[0] == "s":
            return
        p = self.slide_prm()
        if self.m_sel and self.m_sel[0] == "c":
            self.m_bd.m_cp[self.m_sel[1]] = p
            self.m_bd.regen_cent(self.m_sel[1])
        else:
            self.m_gp = p
            for i in range(self.m_bd.n_cent()):
                if self.m_bd.m_clk[i]:
                    continue
                self.m_bd.m_cp[i] = prm_copy(p)
            self.m_bd.rand_cent()
        self.m_dirty = 1
        self.redraw()

    def on_zout (self):
        ix = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[max(0, ix - 1)]
        self.m_dirty = 1
        self.redraw()

    def on_tex (self, _ev=None):
        self.m_dirty = 1
        self.redraw()

    def on_dual (self):
        self.m_bd.set_dual(self.m_dual.get())
        self.m_sel = None
        self.show_prm(self.m_gp)
        self.sync_btn()
        self.m_dirty = 1
        self.redraw()

    def on_zin (self):
        ix = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[min(len(ZOOM_PCT) - 1, ix + 1)]
        self.m_dirty = 1
        self.redraw()

    def to_can (self, x, y):
        return PAD + (x - self.m_x0) * self.m_sc, PAD + (y - self.m_y0) * self.m_sc

    def from_can (self, ev):
        x = self.m_can.canvasx(ev.x)
        y = self.m_can.canvasy(ev.y)
        return self.m_x0 + (x - PAD) / float(self.m_sc), self.m_y0 + (y - PAD) / float(self.m_sc)

    def to_lck (self, x, y):
        return PAD + (x - self.m_x0) * self.m_sc, PAD + (y - self.m_y0) * self.m_sc

    def from_lck (self, ev):
        x = self.m_lck.canvasx(ev.x)
        y = self.m_lck.canvasy(ev.y)
        return self.m_x0 + (x - PAD) / float(self.m_sc), self.m_y0 + (y - PAD) / float(self.m_sc)

    def hit (self, x, y):
        best_c, best_cd = None, 10.0
        for i in range(self.m_bd.n_cent()):
            d = math.hypot(x - self.m_bd.m_cx[i], y - self.m_bd.m_cy[i])
            if d < best_cd:
                best_c, best_cd = i, d
        if best_c is not None and best_cd <= 8.0:
            return ("c", best_c)
        best_s, best_sd = None, 8.0
        for i in range(self.m_bd.n_seg()):
            for pts in seg_draws(i, self.m_bd.m_pts[i]):
                d = path_dist(x, y, pts)
                if d < best_sd:
                    best_s, best_sd = i, d
        if best_s is not None:
            return ("s", best_s)
        return None

    def on_can (self, ev):
        self.set_sel(self.hit(*self.from_can(ev)))

    def on_lck (self, ev):
        self.cycle_hit(self.hit(*self.from_lck(ev)))

    def toggle_sel (self):
        if self.m_sel is None:
            return
        kind, i = self.m_sel
        if kind == "c":
            self.m_bd.m_clk[i] = 0 if self.m_bd.m_clk[i] else 1
        else:
            self.m_bd.m_slk[i] = 0 if self.m_bd.m_slk[i] else 1
        self.redraw()

    def on_can_lock (self, ev):
        self.set_sel(self.hit(*self.from_can(ev)))
        self.toggle_sel()

    def cycle_hit (self, hit):
        if hit is None:
            self.set_sel(None)
            return
        kind, i = hit
        locked = self.m_bd.m_clk[i] if kind == "c" else self.m_bd.m_slk[i]
        if self.m_sel == hit:
            if kind == "c":
                self.m_bd.m_clk[i] = 1
            else:
                self.m_bd.m_slk[i] = 1
            self.set_sel(None)
        elif locked:
            if kind == "c":
                self.m_bd.m_clk[i] = 0
            else:
                self.m_bd.m_slk[i] = 0
            self.set_sel(None)
        else:
            self.set_sel(hit)

    def on_lck_lock (self, ev):
        self.cycle_hit(self.hit(*self.from_lck(ev)))

    def diamond (self, can, tx, ty, mapper):
        pts = []
        for dx, dy in ((0, -HH), (HW, 0), (0, HH), (-HW, 0), (0, -HH)):
            pts += list(mapper(tx + dx, ty + dy))
        can.create_line(*pts, fill=DIAM)

    def draw_lock (self):
        self.m_lck.delete("all")
        sc = max(1, int(self.m_zp) // 100)
        bw = (board_box()[2] - board_box()[0]) * sc
        bh = (board_box()[3] - board_box()[1]) * sc
        for i in range(self.m_bd.n_seg()):
            col = LOCK if self.m_bd.m_slk[i] else UNLK
            w = 4 if self.m_sel == ("s", i) else 1
            if self.m_sel == ("s", i):
                col = SEL
            for pts in seg_draws(i, self.m_bd.m_pts[i]):
                line = []
                for x, y in pts:
                    line += list(self.to_lck(x, y))
                if len(line) >= 4:
                    self.m_lck.create_line(*line, fill=col, width=w)
        self.m_lck.config(scrollregion=(0, 0, bw + PAD * 2, bh + PAD * 2))
        for i in range(self.m_bd.n_cent()):
            x, y = self.to_lck(self.m_bd.m_cx[i], self.m_bd.m_cy[i])
            col = LOCK if self.m_bd.m_clk[i] else UNLK
            r = 7 if self.m_sel == ("c", i) else 4
            outline = SEL if self.m_sel == ("c", i) else col
            self.m_lck.create_oval(
                x - r, y - r, x + r, y + r, fill=SEL if self.m_sel == ("c", i) else col, outline=outline,
                width=3 if self.m_sel == ("c", i) else 2)

    def redraw (self):
        if self.m_dirty or self.m_im is None:
            water = tex_arr(self.tex_im(self.m_wv.get()))
            beach = tex_arr(self.tex_im(self.m_bv.get()))
            back = tex_arr(self.tex_im(self.m_kv.get()))
            self.m_im, self.m_x0, self.m_y0, self.m_sc = paint_board(
                self.m_bd, self.skips(), water, beach, back, self.m_zp)
            self.m_ph = ImageTk.PhotoImage(self.m_im)
            self.m_dirty = 0
        im = self.m_im
        self.m_can.delete("all")
        self.m_can.create_image(PAD, PAD, image=self.m_ph, anchor=tk.NW)
        if self.m_grid.get():
            for r in range(N_TILE):
                for c in range(N_TILE):
                    self.diamond(self.m_can, *tile_xy(r, c), self.to_can)
        if self.m_dot.get():
            for i in range(self.m_bd.n_cent()):
                x, y = self.to_can(self.m_bd.m_cx[i], self.m_bd.m_cy[i])
                col = LOCK if self.m_bd.m_clk[i] else CENT
                r = 5 if self.m_sel == ("c", i) else 3
                self.m_can.create_oval(
                    x - r, y - r, x + r, y + r, fill=col, outline=SEL if self.m_sel == ("c", i) else col)
        if self.m_sel and self.m_sel[0] == "s":
            for src in seg_draws(self.m_sel[1], self.m_bd.m_pts[self.m_sel[1]]):
                pts = []
                for x, y in src:
                    pts += list(self.to_can(x, y))
                if len(pts) >= 4:
                    self.m_can.create_line(*pts, fill=SEL, width=2)
        self.m_can.config(scrollregion=(0, 0, im.size[0] + PAD * 2, im.size[1] + PAD * 2))
        self.draw_lock()
        self.draw_tile()
        self.draw_for()
        self.draw_bsh()
        sel = "none"
        if self.m_sel:
            sel = "%s %d" % ("centre" if self.m_sel[0] == "c" else "segment", self.m_sel[1])
        nclk = sum(self.m_bd.m_clk[:self.m_bd.n_cent()])
        nslk = sum(self.m_bd.m_slk[:self.m_bd.n_seg()])
        self.m_st.config(text="8x8  centres %d  segments %d  locked %d/%d  selected %s  zoom %d%%" % (
            self.m_bd.n_cent(), self.m_bd.n_seg(), nclk, nslk, sel, self.m_zp))

    def sheet_name (self):
        if sheet_ready(self.m_cfg):
            return self.m_cfg
        if sheet_ready(self.m_sht):
            return self.m_sht
        return ""

    def sync_tab (self):
        name = self.sheet_name()
        ok = bool(name)
        for i in (2, 3, 4):
            self.m_nb.tab(i, state="normal" if ok else "disabled")
        if ok:
            self.m_cell = read_sheet(name, self.m_bd)
        else:
            self.m_cell = None
            if self.m_nb.index(self.m_nb.select()) >= 2:
                self.m_nb.select(0)

    def on_tab (self, _ev=None):
        ix = self.m_nb.index(self.m_nb.select())
        if ix < 2:
            return
        if not self.sheet_name():
            self.m_nb.select(0)
            self.m_st.config(text="This tab needs a generated sheet")
            return
        if ix == 2:
            self.draw_tile()
        elif ix == 3:
            self.draw_for()
        else:
            self.draw_bsh()

    def from_tile (self, ev):
        x = self.m_til.canvasx(ev.x)
        y = self.m_til.canvasy(ev.y)
        return self.m_x0 + (x - PAD) / float(self.m_sc), self.m_y0 + (y - PAD) / float(self.m_sc)

    def on_tile (self, ev):
        hit = hit_tile(*self.from_tile(ev))
        if hit is None:
            return
        self.m_bd.m_ton[hit] = 0 if self.m_bd.m_ton[hit] else 1
        self.draw_tile()

    def from_for (self, ev):
        x = self.m_forc.canvasx(ev.x)
        y = self.m_forc.canvasy(ev.y)
        return self.m_x0 + (x - PAD) / float(self.m_sc), self.m_y0 + (y - PAD) / float(self.m_sc)

    def from_bsh (self, ev):
        x = self.m_bcan.canvasx(ev.x)
        y = self.m_bcan.canvasy(ev.y)
        return self.m_x0 + (x - PAD) / float(self.m_sc), self.m_y0 + (y - PAD) / float(self.m_sc)

    def on_for (self, ev):
        hit = hit_tile(*self.from_for(ev))
        if hit is None:
            return
        self.m_bd.m_ton[hit] = 0 if self.m_bd.m_ton[hit] else 1
        self.draw_for()

    def on_bsh (self, ev):
        hit = hit_tile(*self.from_bsh(ev))
        if hit is None:
            return
        self.m_bd.m_ton[hit] = 0 if self.m_bd.m_ton[hit] else 1
        self.draw_bsh()

    def on_fm (self, _v=None):
        self.draw_for()

    def roll_fm (self):
        self.m_fmg = [random.randrange(N_MARG) for _t in range(N_SITE)]

    def on_frn (self):
        if int(self.m_frn.get()) and not self.m_fmg:
            self.roll_fm()
        self.draw_for()

    def on_frr (self):
        self.roll_fm()
        self.m_frn.set(1)
        self.draw_for()

    def on_bm (self, _v=None):
        self.draw_bsh()

    def on_br (self, _v=None):
        self.m_bshs = load_bush(self.m_br.get())
        self.draw_bsh()

    def load_farm (self):
        name = save_name(self.m_fmv.get()) if hasattr(self, "m_fmv") else ""
        hdg = save_name(self.m_hdv.get()) if hasattr(self, "m_hdv") else ""
        if name and self.m_farm and self.m_farm.get("name") == name and self.m_farm.get("hdg") == hdg:
            return True
        self.m_farm = read_farm(name, hdg) if name else None
        if hasattr(self, "m_hdd"):
            hdgs = [] if not self.m_farm else list(self.m_farm.get("hdgs") or [])
            self.m_hdd.config(values=hdgs)
            cur = "" if not self.m_farm else self.m_farm.get("hdg", "")
            if cur not in hdgs:
                cur = hdgs[0] if hdgs else ""
            self.m_hdv.set(cur)
        return self.m_farm is not None

    def on_farm (self, _e=None):
        self.m_farm = None
        self.load_farm()
        self.draw_bsh()

    def blit_spr (self, rgb, pix, ox, oy, x0, y0):
        mh, mw = rgb.shape[:2]
        on = mag_on(pix) & (pix[:, :, 3] > 0)
        ys, xs = np.nonzero(on)
        ix, iy = ox + xs - x0, oy + ys - y0
        vis = (ix >= 0) & (iy >= 0) & (ix < mw) & (iy < mh)
        ix, iy, xs, ys = ix[vis], iy[vis], xs[vis], ys[vis]
        src = pix[ys, xs]
        dst = rgb[iy, ix].astype(np.int32)
        a = src[:, 3].astype(np.int32)[:, None]
        rgb[iy, ix] = ((src[:, :3].astype(np.int32) * a + dst * (255 - a) + 127) // 255).astype(np.uint8)

    def fill_back (self):
        back = tex_arr(self.tex_im(self.m_kv.get()))
        x0, y0, x1, y1 = board_box()
        mw, mh = x1 - x0, y1 - y0
        rgb = np.empty((mh, mw, 3), np.uint8)
        lib = fast_lib()
        if lib:
            lib.rb_fill(ptr_u8(rgb), mh, mw, ptr_u8(back), back.shape[0], back.shape[1], int(x0), int(y0))
        else:
            gy = np.arange(y0, y1)
            gx = np.arange(x0, x1)
            rgb = back[gy[:, None] % back.shape[0], gx[None, :] % back.shape[1]].copy()
        return rgb, x0, y0, mw, mh

    def riv_hit (self, spr):
        hit = [0] * (N_CENT if spr["dual"] else N_SITE)
        if spr["dual"]:
            for r in range(N_TILE):
                for c in range(N_TILE):
                    t = site_id(r, c)
                    if not self.m_bd.m_ton[t]:
                        continue
                    for k in (0, 1):
                        if cent_out(self.m_bd.m_ton, spr["own"][t], r, c, k):
                            hit[cent_id(r, c, k, 1)] = 1
        else:
            for t in range(N_SITE):
                hit[t] = 1 if self.m_bd.m_ton[t] else 0
        return hit

    def paint_riv (self, rgb, spr, x0, y0):
        rh, rw = spr["recv"].shape[:2]
        rcx, rcy = rw // 2, rh // 2
        hit = self.riv_hit(spr)
        for i, r, c, k, x, y in spr["recs"]:
            t = site_id(r, c)
            if spr["dual"]:
                if not hit[i]:
                    continue
            elif not self.m_bd.m_ton[t]:
                continue
            self.blit_spr(rgb, spr["recv"], int(round(x)) - rcx, int(round(y)) - rcy, x0, y0)
        for i, pix, ox, oy in spr["seg"]:
            a, b = seg_ends(i)
            ta, tb = site_id(wrap_i(a[0]), wrap_i(a[1])), site_id(wrap_i(b[0]), wrap_i(b[1]))
            if i >= N_BSEG:
                if not spr["dual"]:
                    continue
                k0 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 0, 1)
                k1 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 1, 1)
                if not (hit[k0] and hit[k1]):
                    continue
            elif not (self.m_bd.m_ton[ta] and self.m_bd.m_ton[tb]):
                continue
            self.blit_spr(rgb, pix, ox, oy, x0, y0)
            sh = wrap_copy(i)
            if sh is not None:
                self.blit_spr(rgb, pix, ox + sh[0], oy + sh[1], x0, y0)
        return hit

    def show_can (self, can, rgb, x0, y0, mw, mh, attr_im, attr_ph):
        im = Image.fromarray(rgb, "RGB")
        scale = max(1, int(self.m_zp) // 100)
        if scale != 1:
            im = im.resize((mw * scale, mh * scale), Image.NEAREST)
        setattr(self, attr_im, im)
        ph = ImageTk.PhotoImage(im)
        setattr(self, attr_ph, ph)
        can.delete("all")
        can.create_image(PAD, PAD, image=ph, anchor=tk.NW)
        if self.m_grid.get():
            for r in range(N_TILE):
                for c in range(N_TILE):
                    self.diamond(can, *tile_xy(r, c), self.to_can)
        can.config(scrollregion=(0, 0, im.size[0] + PAD * 2, im.size[1] + PAD * 2))

    def stamp_mask (self, m, pix, ox, oy, x0, y0, mw, mh):
        if pix is None:
            return
        on = mag_on(pix)
        ys, xs = np.nonzero(on)
        ix, iy = ox + xs - x0, oy + ys - y0
        vis = (ix >= 0) & (iy >= 0) & (ix < mw) & (iy < mh)
        m[iy[vis], ix[vis]] = 1

    def stamp_on (self, m, on, ox, oy, x0, y0, mw, mh):
        ys, xs = np.nonzero(on)
        ix, iy = ox + xs - x0, oy + ys - y0
        vis = (ix >= 0) & (iy >= 0) & (ix < mw) & (iy < mh)
        m[iy[vis], ix[vis]] = 1

    def inn_mask (self, spr, extra, x0, y0, mw, mh):
        if extra > 0:
            return self.seg_mask(spr, "m", extra - 1, x0, y0, mw, mh)
        m = np.zeros((mh, mw), np.uint8)
        if not spr.get("msk") or not spr["msk"]["m"] or not spr["msk"]["mb"]:
            return m
        hit = self.riv_hit(spr)
        rfull, rband = spr["msk"]["rm"][0], spr["msk"]["rmb"][0]
        if rfull is not None and rband is not None and rfull.shape[:2] == rband.shape[:2]:
            rcx, rcy = rfull.shape[1] // 2, rfull.shape[0] // 2
            inn = mag_on(rfull) & ~mag_on(rband)
            for i, r, c, k, x, y in spr["recs"]:
                t = site_id(r, c)
                if spr["dual"]:
                    if not hit[i]:
                        continue
                elif not self.m_bd.m_ton[t]:
                    continue
                self.stamp_on(m, inn, int(round(x)) - rcx, int(round(y)) - rcy, x0, y0, mw, mh)
        fulls = {i: (pix, ox, oy) for i, pix, ox, oy in spr["msk"]["m"][0]}
        bands = {i: pix for i, pix, _ox, _oy in spr["msk"]["mb"][0]}
        for i, pix, ox, oy in spr["seg"]:
            if i not in fulls or i not in bands:
                continue
            a, b = seg_ends(i)
            ta, tb = site_id(wrap_i(a[0]), wrap_i(a[1])), site_id(wrap_i(b[0]), wrap_i(b[1]))
            if i >= N_BSEG:
                if not spr["dual"]:
                    continue
                k0 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 0, 1)
                k1 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 1, 1)
                if not (hit[k0] and hit[k1]):
                    continue
            elif not (self.m_bd.m_ton[ta] and self.m_bd.m_ton[tb]):
                continue
            fpix, mx, my = fulls[i]
            bpix = bands[i]
            if fpix.shape[:2] != bpix.shape[:2]:
                continue
            inn = mag_on(fpix) & ~mag_on(bpix)
            self.stamp_on(m, inn, mx, my, x0, y0, mw, mh)
            sh = wrap_copy(i)
            if sh is not None:
                self.stamp_on(m, inn, mx + sh[0], my + sh[1], x0, y0, mw, mh)
        return m

    def seg_mask (self, spr, kind, extra, x0, y0, mw, mh, recv=1, extras=None):
        m = np.zeros((mh, mw), np.uint8)
        if not spr.get("msk") or extra >= len(spr["msk"][kind]):
            return m
        hit = self.riv_hit(spr)
        rkey = "rm" if kind == "m" else "rmb"
        cells_of = []
        for e in range(len(spr["msk"][kind])):
            cells_of.append({i: (pix, ox, oy) for i, pix, ox, oy in spr["msk"][kind][e]})
        if recv:
            for i, r, c, k, x, y in spr["recs"]:
                t = site_id(r, c)
                if spr["dual"]:
                    if not hit[i]:
                        continue
                elif not self.m_bd.m_ton[t]:
                    continue
                ex = extra if extras is None else max(0, min(N_MARG - 1, int(extras[t])))
                rpix = spr["msk"][rkey][ex]
                if rpix is None:
                    continue
                rcx, rcy = rpix.shape[1] // 2, rpix.shape[0] // 2
                self.stamp_mask(m, rpix, int(round(x)) - rcx, int(round(y)) - rcy, x0, y0, mw, mh)
        for i, pix, ox, oy in spr["seg"]:
            a, b = seg_ends(i)
            ta, tb = site_id(wrap_i(a[0]), wrap_i(a[1])), site_id(wrap_i(b[0]), wrap_i(b[1]))
            if i >= N_BSEG:
                if not spr["dual"]:
                    continue
                k0 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 0, 1)
                k1 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 1, 1)
                if not (hit[k0] and hit[k1]):
                    continue
            elif not (self.m_bd.m_ton[ta] and self.m_bd.m_ton[tb]):
                continue
            if extras is None:
                ex = extra
            else:
                ex = max(int(extras[ta]), int(extras[tb]))
                ex = max(0, min(N_MARG - 1, ex))
            cells = cells_of[ex]
            if i not in cells:
                continue
            mpix, mx, my = cells[i]
            self.stamp_mask(m, mpix, mx, my, x0, y0, mw, mh)
            sh = wrap_copy(i)
            if sh is not None:
                self.stamp_mask(m, mpix, mx + sh[0], my + sh[1], x0, y0, mw, mh)
        return m

    def paint_for (self, rgb, spr, x0, y0, mw, mh):
        extra = max(0, min(N_MARG - 1, int(self.m_fm.get())))
        extras = None
        if int(self.m_frn.get()):
            if not self.m_fmg:
                self.roll_fm()
            extras = self.m_fmg
        mask = self.seg_mask(spr, "m", extra, x0, y0, mw, mh, extras=extras)
        fo = self.m_for
        if not fo["st"]:
            return
        jobs = []
        for r in range(N_TILE):
            for c in range(N_TILE):
                t = site_id(r, c)
                cell = (r % fo["n"]) * fo["n"] + (c % fo["n"])
                cx, cy = tile_xy(r, c)
                x1, y1 = int(round(cx)) - fo["w"] // 2, int(round(cy)) - F_OY
                if not self.m_bd.m_ton[t]:
                    self.blit_spr(rgb, fo["st"][cell], x1, y1, x0, y0)
                    continue
                for sx, sy, kind in fo["rt"][cell]:
                    wx, wy = x1 + sx, y1 + sy
                    ix, iy = wx - x0, wy - y0
                    if 0 <= iy < mh and 0 <= ix < mw and mask[iy, ix]:
                        continue
                    jobs.append((wy, wx, kind, r, c, sx, sy))
        jobs.sort()
        for wy, wx, kind, r, c, sx, sy in jobs:
            v = abs(r * 17 + c * 3 + sx * 5 + sy) % F_V
            pix = self.m_tre[v]
            self.blit_spr(rgb, pix, wx - pix.shape[1] // 2, wy - pix.shape[0] + 1, x0, y0)

    def farm_ix (self, r, c, n):
        return abs(r * 17 + c * 13) % n

    def tile_keep (self, r, c, pct, salt):
        pct = max(0, min(100, int(pct)))
        if pct >= 100:
            return True
        if pct <= 0:
            return False
        return abs(r * 37 + c * 53 + salt * 17) % 100 < pct

    def stamp_farm (self, rgb, pix, r, c, cw, x0, y0):
        cx, cy = tile_xy(r, c)
        self.blit_spr(rgb, pix, int(round(cx)) - cw // 2, int(round(cy)) - FM_OY, x0, y0)

    def paint_farm (self, rgb, x0, y0):
        if not self.load_farm() or not self.m_farm:
            return
        farm = self.m_farm
        cw = farm["cw"]
        hgp = int(self.m_hgp.get())
        for r in range(N_TILE):
            for c in range(N_TILE):
                one = bool(self.m_bd.m_ton[site_id(r, c)])
                cells = farm["one"] if one else farm["mul"]
                if not cells:
                    continue
                ix = self.farm_ix(r, c, len(cells))
                self.stamp_farm(rgb, cells[ix], r, c, cw, x0, y0)
                hcells = farm["hone"] if one else farm["hmul"]
                if hcells and (not one or self.tile_keep(r, c, hgp, 1)):
                    self.stamp_farm(rgb, hcells[ix % len(hcells)], r, c, cw, x0, y0)
                if not one and farm["fl"] is not None and r + 1 >= N_TILE:
                    self.stamp_farm(rgb, farm["fl"], r, c, cw, x0, y0)
                if not one and farm["fr"] is not None and c + 1 >= N_TILE:
                    self.stamp_farm(rgb, farm["fr"], r, c, cw, x0, y0)

    def paint_bsh (self, rgb, spr, x0, y0, mw, mh):
        extra = max(0, min(N_MARG - 1, int(self.m_bm.get())))
        gap = max(1, min(GAP_MAX, int(self.m_bgp.get())))
        mask = self.seg_mask(spr, "mb", extra, x0, y0, mw, mh)
        keep = self.inn_mask(spr, extra, x0, y0, mw, mh)
        ys, xs = np.nonzero(mask)
        seen = {}
        g2 = gap * gap
        rtp = int(self.m_rtp.get())
        for y, x in zip(ys, xs):
            hit = hit_tile(x0 + int(x) + 0.5, y0 + int(y) + 0.5)
            if keep[y, x] or hit is None:
                continue
            rr, cc = divmod(hit, N_TILE)
            if not self.tile_keep(rr, cc, rtp, 2):
                continue
            gx, gy = int(x) // gap, int(y) // gap
            ok = 1
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    prev = seen.get((gx + ox, gy + oy))
                    if prev is None:
                        continue
                    dx, dy = int(x) - prev[0], int(y) - prev[1]
                    if dx * dx + dy * dy < g2:
                        ok = 0
                        break
                if not ok:
                    break
            if not ok:
                continue
            seen[(gx, gy)] = (int(x), int(y))
            pix = self.m_bshs[(int(x) * 3 + int(y) * 5) % len(self.m_bshs)]
            self.blit_spr(rgb, pix, x0 + int(x) - pix.shape[1] // 2, y0 + int(y) - pix.shape[0] + 1, x0, y0)

    def draw_for (self):
        if not hasattr(self, "m_forc") or not self.m_cell:
            return
        rgb, x0, y0, mw, mh = self.fill_back()
        self.paint_riv(rgb, self.m_cell, x0, y0)
        self.paint_for(rgb, self.m_cell, x0, y0, mw, mh)
        self.show_can(self.m_forc, rgb, x0, y0, mw, mh, "m_fimg", "m_fph")

    def draw_bsh (self):
        if not hasattr(self, "m_bcan") or not self.m_cell:
            return
        rgb, x0, y0, mw, mh = self.fill_back()
        self.paint_farm(rgb, x0, y0)
        self.paint_riv(rgb, self.m_cell, x0, y0)
        self.paint_bsh(rgb, self.m_cell, x0, y0, mw, mh)
        self.show_can(self.m_bcan, rgb, x0, y0, mw, mh, "m_bimg", "m_bph")

    def draw_tile (self):
        if not hasattr(self, "m_til"):
            return
        self.m_til.delete("all")
        if not self.m_cell:
            return
        back = tex_arr(self.tex_im(self.m_kv.get()))
        x0, y0, x1, y1 = board_box()
        mw, mh = x1 - x0, y1 - y0
        rgb = np.empty((mh, mw, 3), np.uint8)
        lib = fast_lib()
        if lib:
            lib.rb_fill(ptr_u8(rgb), mh, mw, ptr_u8(back), back.shape[0], back.shape[1], int(x0), int(y0))
        else:
            gy = np.arange(y0, y1)
            gx = np.arange(x0, x1)
            rgb = back[gy[:, None] % back.shape[0], gx[None, :] % back.shape[1]].copy()
        spr = self.m_cell
        rh, rw = spr["recv"].shape[:2]
        rcx, rcy = rw // 2, rh // 2
        hit = [0] * (N_CENT if spr["dual"] else N_SITE)
        if spr["dual"]:
            for r in range(N_TILE):
                for c in range(N_TILE):
                    t = site_id(r, c)
                    if not self.m_bd.m_ton[t]:
                        continue
                    for k in (0, 1):
                        if cent_out(self.m_bd.m_ton, spr["own"][t], r, c, k):
                            hit[cent_id(r, c, k, 1)] = 1
        for i, r, c, k, x, y in spr["recs"]:
            t = site_id(r, c)
            if spr["dual"]:
                if not hit[i]:
                    continue
            elif not self.m_bd.m_ton[t]:
                continue
            else:
                hit[i] = 1
            self.blit_spr(rgb, spr["recv"], int(round(x)) - rcx, int(round(y)) - rcy, x0, y0)
        for i, pix, ox, oy in spr["seg"]:
            a, b = seg_ends(i)
            ta, tb = site_id(wrap_i(a[0]), wrap_i(a[1])), site_id(wrap_i(b[0]), wrap_i(b[1]))
            if i >= N_BSEG:
                if not spr["dual"]:
                    continue
                k0 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 0, 1)
                k1 = cent_id(wrap_i(a[0]), wrap_i(a[1]), 1, 1)
                if not (hit[k0] and hit[k1]):
                    continue
            elif not (self.m_bd.m_ton[ta] and self.m_bd.m_ton[tb]):
                continue
            self.blit_spr(rgb, pix, ox, oy, x0, y0)
            sh = wrap_copy(i)
            if sh is not None:
                self.blit_spr(rgb, pix, ox + sh[0], oy + sh[1], x0, y0)
        im = Image.fromarray(rgb, "RGB")
        scale = max(1, int(self.m_zp) // 100)
        if scale != 1:
            im = im.resize((mw * scale, mh * scale), Image.NEAREST)
        self.m_timg = im
        self.m_tph = ImageTk.PhotoImage(im)
        self.m_til.create_image(PAD, PAD, image=self.m_tph, anchor=tk.NW)
        if self.m_grid.get():
            for r in range(N_TILE):
                for c in range(N_TILE):
                    self.diamond(self.m_til, *tile_xy(r, c), self.to_can)
        self.m_til.config(scrollregion=(0, 0, im.size[0] + PAD * 2, im.size[1] + PAD * 2))

    def run (self):
        self.m_root.mainloop()

def main ():
    RiverBoard().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
