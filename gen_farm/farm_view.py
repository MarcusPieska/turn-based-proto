#================================================================================================================================#
#=> - Farm sprites: field colour, layout, tile combos, a 12x12 terrain board, and layout hedges -
#================================================================================================================================#

import colorsys
import math
import os
import random
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import ctypes
import subprocess

import numpy as np
from PIL import Image, ImageTk

import farm_board

sys.dont_write_bytecode = True

TILE_W = 100
TILE_H = 50
HW = TILE_W // 2
HH = TILE_H // 2
MAG = (255, 0, 255)
PATH = (92, 74, 42)
CAN_W = 1600
CAN_H = 820
WIN_W = 1600
WIN_H = 1060
ZOOM_PCT = (100, 200, 300, 400, 500, 600, 800)
CFG_EXT = ".farmcfg"
LAY_EXT = ".farmlay"
FLD_EXT = ".farmfld"
CMB_EXT = ".farmcmb"
BRD_EXT = ".farmbrd"
SHT_EXT = ".farmsht"
MODE_TXT = ("Random pick", "Random sort")
SHEET_N = 8
TEX_ROOT = "/home/w/Projects/img-content"
KIND_TXT = ("Single", "2x2")
DIR_TXT = ("NE", "SE")
COL_TXT = ("Green", "Wheat")
WHEEL_N = 148
TOP_PAD = 5
TILE_M = 10
ZL_MAX = 5
GREEN_H = (78.0, 148.0)
WHEAT_H = (36.0, 56.0)
GREEN_RGB = (34, 139, 34)
WHEAT_RGB = (189, 183, 107)
GREEN_SET = (
    ("darkgreen", (0, 100, 0)), ("green", (0, 128, 0)), ("forestgreen", (34, 139, 34)),
    ("seagreen", (46, 139, 87)), ("limegreen", (50, 205, 50)), ("yellowgreen", (154, 205, 50)),
    ("olivedrab", (107, 142, 35)), ("darkolivegreen", (85, 107, 47)), ("darkseagreen", (143, 188, 143)))
WHEAT_SET = (
    ("wheat", (245, 222, 179)), ("khaki", (240, 230, 140)), ("darkkhaki", (189, 183, 107)),
    ("palegoldenrod", (238, 232, 170)), ("goldenrod", (218, 165, 32)), ("darkgoldenrod", (184, 134, 11)),
    ("burlywood", (222, 184, 135)), ("tan", (210, 180, 140)))
BOARD_N = 12
N_SUB = 20
LAY_ZOOM = 5
LAY_PAD = 36
BASE_RGB = (58, 96, 52)
BUSH_R = 4
BUSH_GAP = 2
BUSH_PCT = 100
SM_BRUSH = 1
ROW_PER = 6
ROW_SHD = 20
ROW_RPER = 3
ROW_RSHD = 10
TILL_TXT = ("off", "hor", "ver")
BUSH_C1 = (33, 74, 27)
BUSH_C2 = (39, 128, 27)
FARM_RGB = (
    (52, 118, 46), (74, 142, 50), (98, 160, 56), (40, 96, 42), (120, 168, 62),
    (186, 158, 64), (208, 180, 78), (168, 140, 52), (222, 196, 96), (148, 122, 46))

def here ():
    return os.path.dirname(os.path.abspath(__file__))

def cfg_dir ():
    return os.path.join(here(), "cfgs")

def lay_dir ():
    return os.path.join(here(), "lays")

def fld_dir ():
    return os.path.join(here(), "flds")

def cmb_dir ():
    return os.path.join(here(), "cmbs")

def sht_dir ():
    return os.path.join(here(), "shts")

def farm_dir ():
    return os.path.join(TEX_ROOT, "farm")

def sheet_root (name):
    return os.path.join(farm_dir(), name)

def tile_cw ():
    return TILE_W + TILE_M * 2

def tile_ch (lift=True):
    return TILE_H + TILE_M * 2 + (TOP_PAD if lift else 0)

def tile_org (zl, lift=True):
    pad = TOP_PAD if lift else 0
    return TILE_M, TILE_M + pad - int(zl)

def blank_tile (lift=True):
    img = np.zeros((tile_ch(lift), tile_cw(), 3), np.uint8)
    img[:, :] = MAG
    return img

def cfg_path (name):
    return os.path.join(cfg_dir(), name + CFG_EXT)

def use_path ():
    return os.path.join(cfg_dir(), "fields.cfg")

def lay_path (name):
    return os.path.join(lay_dir(), name + LAY_EXT)

def fld_path (name):
    return os.path.join(fld_dir(), name + FLD_EXT)

def cmb_path (name):
    return os.path.join(cmb_dir(), name + CMB_EXT)

def sht_path (name):
    return os.path.join(sht_dir(), name + SHT_EXT)

def brd_dir ():
    return os.path.join(here(), "brds")

def brd_path (name):
    return os.path.join(brd_dir(), name + BRD_EXT)

def list_cfgs ():
    os.makedirs(cfg_dir(), exist_ok=True)
    return [fn[:-len(CFG_EXT)] for fn in sorted(os.listdir(cfg_dir())) if fn.endswith(CFG_EXT)]

def list_lays ():
    os.makedirs(lay_dir(), exist_ok=True)
    return [fn[:-len(LAY_EXT)] for fn in sorted(os.listdir(lay_dir())) if fn.endswith(LAY_EXT)]

def list_flds ():
    os.makedirs(fld_dir(), exist_ok=True)
    return [fn[:-len(FLD_EXT)] for fn in sorted(os.listdir(fld_dir())) if fn.endswith(FLD_EXT)]

def list_cmbs ():
    os.makedirs(cmb_dir(), exist_ok=True)
    return [fn[:-len(CMB_EXT)] for fn in sorted(os.listdir(cmb_dir())) if fn.endswith(CMB_EXT)]

def list_shts ():
    os.makedirs(sht_dir(), exist_ok=True)
    return [fn[:-len(SHT_EXT)] for fn in sorted(os.listdir(sht_dir())) if fn.endswith(SHT_EXT)]

def list_brds ():
    os.makedirs(brd_dir(), exist_ok=True)
    return [fn[:-len(BRD_EXT)] for fn in sorted(os.listdir(brd_dir())) if fn.endswith(BRD_EXT)]

def row_sht (name):
    return bool(name) and (name.endswith("-r") or name.endswith("_r"))

def list_sheets ():
    root = farm_dir()
    if not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root)):
        if os.path.isfile(os.path.join(root, name, "farm.png")):
            out.append(name)
    return out

def list_hshts (sheet):
    root = sheet_root(sheet)
    if not sheet or not os.path.isdir(root):
        return []
    out = []
    for fn in sorted(os.listdir(root)):
        if fn.startswith("hedge_") and fn.endswith(".png"):
            name = fn[6:-4]
            if name.endswith("_fl") or name.endswith("_fr") or name.endswith("_one"):
                continue
            out.append(name)
    return out

def latest_sheet ():
    best, bt = "", -1.0
    for name in list_sheets():
        mt = os.path.getmtime(os.path.join(sheet_root(name), "farm.png"))
        if mt >= bt:
            best, bt = name, mt
    return best

def latest_brd ():
    best, bt = "", -1.0
    for name in list_brds():
        path = brd_path(name)
        mt = os.path.getmtime(path)
        if mt >= bt:
            best, bt = name, mt
    return best

def save_name (raw):
    name = (raw or "").strip().replace("/", "").replace("\\", "").strip()
    if name.endswith(CFG_EXT):
        name = name[:-len(CFG_EXT)]
    if name.endswith(LAY_EXT):
        name = name[:-len(LAY_EXT)]
    if name.endswith(FLD_EXT):
        name = name[:-len(FLD_EXT)]
    if name.endswith(CMB_EXT):
        name = name[:-len(CMB_EXT)]
    if name.endswith(BRD_EXT):
        name = name[:-len(BRD_EXT)]
    if name.endswith(SHT_EXT):
        name = name[:-len(SHT_EXT)]
    return "" if name in ("", ".", "..") else name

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
        return np.full((8, 8, 3), 70, np.uint8)
    return np.asarray(Image.open(path).convert("RGB"))

_FAST = None
_TEXC = {}

def tex_rgb (path):
    if path not in _TEXC:
        _TEXC[path] = load_rgb(path)
    return _TEXC[path]

def fast_so ():
    return os.path.join(here(), "farm_fast_c.so")

def fast_src ():
    return os.path.join(here(), "farm_fast.cpp")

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
        i16 = ctypes.POINTER(ctypes.c_int16)
        ci = ctypes.c_int
        lib.ff_field.argtypes = [u8, u8, ci, ci, u8, ci, ci, ci, ci, ci, ci, ci, ci, ci, ci, ci]
        lib.ff_field.restype = None
        lib.ff_lay.argtypes = [u8, i16, u8, ci]
        lib.ff_lay.restype = None
        _FAST = lib
    except Exception:
        _FAST = False
    return _FAST

def as_u8 (img):
    return np.ascontiguousarray(img, np.uint8)

def paint_field_fast (prm, tex, mix=None):
    lib = fast_lib()
    if not lib:
        return paint_single(prm, tex, True, mix)
    out = np.zeros((tile_ch(True), tile_cw(), 3), np.uint8)
    tex = as_u8(tex)
    has = 1 if mix is not None else 0
    mix_a = as_u8(mix) if mix is not None else np.zeros((1, 1, 3), np.uint8)
    rgb = prm["rgb"]
    lib.ff_field(
        out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), tex.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        tex.shape[0], tex.shape[1], mix_a.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), mix_a.shape[0], mix_a.shape[1],
        has, int(rgb[0]), int(rgb[1]), int(rgb[2]), int(prm["con"]), int(prm["scl"]), int(prm["zl"]), int(prm["dk"]),
        int(prm.get("mixp", 0)))
    return out

def lay_pal (farms):
    pal = np.zeros((max(1, len(farms) + 1), 3), np.uint8)
    pal[0] = BASE_RGB
    for k, farm in enumerate(farms):
        pal[k + 1] = FARM_RGB[farm["col"] % len(FARM_RGB)]
    return pal

def paint_lay_py (ov, farms):
    img = blank_tile(True)
    ox, oy = tile_org(0, True)
    for y in range(TILE_H):
        for x in range(TILE_W):
            if not in_diam(x - HW + 0.5, y - HH + 0.5, 0.0, 0.0):
                continue
            hit = sub_hit(x + 0.5, y + 0.5)
            rgb = BASE_RGB
            if hit is not None:
                k = int(ov[hit[0], hit[1]])
                if 0 <= k < len(farms):
                    rgb = FARM_RGB[farms[k]["col"] % len(FARM_RGB)]
            img[y + oy, x + ox] = rgb
    return img

def paint_lay_fast (ov, farms):
    lib = fast_lib()
    if not lib:
        return paint_lay_py(ov, farms)
    out = np.zeros((tile_ch(True), tile_cw(), 3), np.uint8)
    ov_a = np.ascontiguousarray(ov, np.int16)
    pal = as_u8(lay_pal(farms))
    lib.ff_lay(
        out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), ov_a.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
        pal.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), pal.shape[0])
    return out

def tile_xy (r, c):
    return (c - r) * HW, (c + r) * HH

def in_diam (x, y, cx, cy):
    return (abs(x - cx) / float(HW)) + (abs(y - cy) / float(HH)) <= 1.0

def to_gray (tex):
    a = tex.astype(np.float32)
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]

def hue_rng (kind):
    return GREEN_H if kind == 0 else WHEAT_H

def col_set (kind):
    return GREEN_SET if kind == 0 else WHEAT_SET

def hex_of (rgb):
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb)

def wheel_rgba (n, kind):
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (n - 1) * 0.5
    dx, dy = xx - cx, yy - cx
    rad = np.sqrt(dx * dx + dy * dy) / max(cx, 1.0)
    ang = np.arctan2(dy, dx)
    ang = np.where(ang < 0.0, ang + 2.0 * np.pi, ang)
    h0, h1 = hue_rng(kind)
    h = h0 + ang / (2.0 * np.pi) * (h1 - h0)
    v = 0.18 + 0.74 * np.clip(rad, 0.0, 1.0)
    r, g, b = _hsv_rgb(h, np.full(rad.shape, 0.72), v)
    rgba = np.zeros((n, n, 4), np.uint8)
    on = rad <= 1.0
    rgba[on, 0] = np.rint(np.clip(r[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 1] = np.rint(np.clip(g[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 2] = np.rint(np.clip(b[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 3] = 255
    return rgba

def _hsv_rgb (h, s, v):
    h6 = np.mod(h, 360.0) / 60.0
    i = np.floor(h6).astype(np.int32) % 6
    f = h6 - np.floor(h6)
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return r, g, b

def wheel_pick (x, y, n, kind):
    cx = (n - 1) * 0.5
    dx, dy = float(x) - cx, float(y) - cx
    rad = (dx * dx + dy * dy) ** 0.5 / max(cx, 1.0)
    if rad > 1.0:
        rad = 1.0
    ang = float(np.arctan2(dy, dx))
    if ang < 0.0:
        ang += 2.0 * np.pi
    h0, h1 = hue_rng(kind)
    h = h0 + ang / (2.0 * np.pi) * (h1 - h0)
    v = 0.18 + 0.74 * rad
    r, g, b = colorsys.hsv_to_rgb(h / 360.0, 0.72, v)
    return (int(round(r * 255.0)), int(round(g * 255.0)), int(round(b * 255.0)))

def wheel_xy (rgb, n, kind):
    h, _s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    hd = h * 360.0
    h0, h1 = hue_rng(kind)
    if hd < h0:
        hd = h0
    if hd > h1:
        hd = h1
    ang = (hd - h0) / (h1 - h0) * 2.0 * np.pi
    rad = (v - 0.18) / 0.74
    if rad < 0.0:
        rad = 0.0
    if rad > 1.0:
        rad = 1.0
    cx = (n - 1) * 0.5
    return cx + np.cos(ang) * rad * cx, cx + np.sin(ang) * rad * cx

def tex_xy (img, x, y, scl):
    h, w = img.shape[:2]
    sx = int(np.floor(x * 100.0 / float(max(1, scl)))) % w
    sy = int(np.floor(y * 100.0 / float(max(1, scl)))) % h
    return sy, sx

def field_pix (gray, x, y, rgb, con, scl, mix=None, mixp=0):
    sy, sx = tex_xy(gray, x, y, scl)
    g = float(gray[sy, sx]) / 255.0
    t = 0.5 + (g - 0.5) * (con / 25.0)
    t = max(0.0, min(1.0, t))
    out = np.array(rgb, np.float32) * (t / 0.5)
    if mix is not None and int(mixp) > 0:
        my, mx = tex_xy(mix, x, y, scl)
        n = max(0.0, min(100.0, float(mixp))) / 100.0
        out = mix[my, mx].astype(np.float32) * n + out * (1.0 - n)
    return np.clip(out, 0, 255).astype(np.uint8)

def paint_single (prm, tex, lift, mix=None):
    zl = min(ZL_MAX, max(0, int(prm["zl"]))) if lift else 0
    img = blank_tile(lift)
    gray = to_gray(tex)
    ox, oy = tile_org(zl, lift)
    for y in range(TILE_H):
        for x in range(TILE_W):
            wx, wy = x - HW + 0.5, y - HH + 0.5
            if not in_diam(wx, wy, 0.0, 0.0):
                continue
            img[y + oy, x + ox] = field_pix(gray, x, y, prm["rgb"], prm["con"], prm["scl"], mix, prm.get("mixp", 0))
    if zl > 0:
        fade = max(0.0, 1.0 - prm["dk"] / 100.0)
        for x in range(TILE_W):
            ys = np.where(np.any(img[:, x + ox] != np.array(MAG), axis=1))[0]
            if ys.size == 0:
                continue
            yb = int(ys[-1])
            src = img[yb, x + ox].astype(np.float32) * fade
            img[yb + 1:yb + 1 + zl, x + ox] = np.clip(src, 0, 255).astype(np.uint8)
    return img

def fld_prm (d):
    rgb = GREEN_RGB
    if "rgb" in d:
        parts = [int(x) for x in d["rgb"].split(",") if x != ""]
        if len(parts) == 3:
            rgb = tuple(max(0, min(255, v)) for v in parts)
    return {
        "tex": d.get("tex", ""), "rgb": rgb, "con": int(d.get("con", 40)),
        "scl": max(10, int(d.get("scl", 100))), "zl": min(ZL_MAX, max(0, int(d.get("zl", 0)))),
        "dk": int(d.get("dk", 12)), "kindc": d.get("kindc", "Green"),
        "mix": d.get("mix", "None"), "mixp": max(0, min(100, int(d.get("mixp", 50))))}

def slot_n (ov, farms):
    return len(farms) + (1 if np.any(ov < 0) else 0)

def slot_fld (k, assigns, nfarm):
    if k < 0:
        return assigns[nfarm] if len(assigns) > nfarm else assigns[-1]
    if 0 <= k < len(assigns):
        return assigns[k]
    return assigns[0]

def pix_fld (ov, sx, sy, ox, oy):
    tx, ty = sx - ox + 0.5, sy - oy + 0.5
    if not in_diam(tx - HW, ty - HH, 0.0, 0.0):
        return None
    hit = sub_hit(tx, ty)
    if hit is None:
        return None
    return int(ov[hit[0], hit[1]])

def smooth_inner (img, ov, brush, ox, oy):
    brush = max(1, int(brush))
    h, w = img.shape[:2]
    edge = np.zeros((h, w), np.uint8)
    for y in range(h):
        for x in range(w):
            fld = pix_fld(ov, x, y, ox, oy)
            if fld is None:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = pix_fld(ov, x + dx, y + dy, ox, oy)
                if nxt is not None and nxt != fld:
                    edge[y, x] = 1
                    break
    band = edge.copy()
    for y in range(h):
        for x in range(w):
            if not edge[y, x]:
                continue
            band[max(0, y - brush):y + brush + 1, max(0, x - brush):x + brush + 1] = 1
    src = img.copy()
    mag = np.array(MAG)
    for y in range(h):
        for x in range(w):
            if not band[y, x] or pix_fld(ov, x, y, ox, oy) is None:
                continue
            acc = np.zeros(3, np.int32)
            n = 0
            for yy in range(max(0, y - brush), min(h, y + brush + 1)):
                for xx in range(max(0, x - brush), min(w, x + brush + 1)):
                    if pix_fld(ov, xx, yy, ox, oy) is None:
                        continue
                    if np.array_equal(src[yy, xx], mag):
                        continue
                    acc += src[yy, xx]
                    n += 1
            if n:
                img[y, x] = (acc // n).astype(np.uint8)

def diam_bots ():
    bots = np.full(TILE_W, -1, np.int16)
    for x in range(TILE_W):
        hit = [y for y in range(TILE_H) if in_diam(x - HW + 0.5, y - HH + 0.5, 0.0, 0.0)]
        if hit:
            bots[x] = max(hit)
    return bots

def sample_occ (tx, ty, zl, bots):
    if 0.0 <= tx < TILE_W and 0.0 <= ty < TILE_H and in_diam(tx - HW, ty - HH, 0.0, 0.0):
        return 1
    if zl > 0 and 0.0 <= tx < TILE_W:
        ix = int(np.floor(tx))
        if 0 <= ix < TILE_W and bots[ix] >= 0 and bots[ix] < ty <= bots[ix] + zl:
            return 1
    return 0

def pix_cov (sx, sy, ox, oy, zl, bots):
    hit = 0
    for j in range(4):
        for i in range(4):
            tx = sx - ox + (i + 0.5) / 4.0
            ty = sy - oy + (j + 0.5) / 4.0
            hit += sample_occ(tx, ty, zl, bots)
    return hit / 16.0

def near_rgb (rgba, x, y):
    h, w = rgba.shape[:2]
    for rad in range(1, 4):
        for yy in range(max(0, y - rad), min(h, y + rad + 1)):
            for xx in range(max(0, x - rad), min(w, x + rad + 1)):
                if int(rgba[yy, xx, 3]) >= 255:
                    return rgba[yy, xx, :3]
    return rgba[y, x, :3]

def aa_edge (rgba, ox, oy, zl):
    bots = diam_bots()
    h, w = rgba.shape[:2]
    src = rgba.copy()
    for y in range(h):
        for x in range(w):
            if int(src[y, x, 3]) >= 255:
                continue
            cov = pix_cov(x, y, ox, oy, zl, bots)
            if cov <= 0.0:
                rgba[y, x] = 0
                continue
            rgba[y, x, :3] = near_rgb(src, x, y)
            rgba[y, x, 3] = max(1, min(255, int(round(cov * 255.0))))

def rgba_show (rgba):
    img = np.zeros((rgba.shape[0], rgba.shape[1], 3), np.uint8)
    img[:, :] = MAG
    a = rgba[:, :, 3].astype(np.int16)
    on = a > 0
    if np.any(on):
        src = rgba[:, :, :3].astype(np.int16)
        dst = img.astype(np.int16)
        out = (dst * (255 - a)[:, :, None] + src * a[:, :, None]) // 255
        img[on] = out[on].astype(np.uint8)
    img[a <= 0] = MAG
    return img

def slot_box (ov, k):
    cells = np.argwhere(ov < 0) if k < 0 else np.argwhere(ov == k)
    if cells.size == 0:
        return None
    si0, sj0 = cells.min(axis=0)
    si1, sj1 = cells.max(axis=0)
    return int(si0), int(si1), int(sj0), int(sj1)

def pix_sub (x, y):
    px, py = x - HW, y - HH
    a = px / (HW / float(N_SUB))
    b = (py + HH) / (HH / float(N_SUB))
    return 0.5 * (a + b), 0.5 * (b - a)

def row_dark (img, ov, period, shade, ox, oy):
    period = max(1, int(period))
    shade = max(0, min(100, int(shade)))
    if shade <= 0:
        return
    step = math.hypot(HW / float(N_SUB), HH / float(N_SUB))
    boxes = {}
    for k in set(int(v) for v in ov.flatten()):
        boxes[k] = slot_box(ov, k)
    fade = shade / 100.0
    mag = np.array(MAG)
    for y in range(TILE_H):
        for x in range(TILE_W):
            if not in_diam(x - HW + 0.5, y - HH + 0.5, 0.0, 0.0):
                continue
            hit = sub_hit(x + 0.5, y + 0.5)
            if hit is None:
                continue
            box = boxes.get(int(ov[hit[0], hit[1]]))
            if box is None or np.array_equal(img[y + oy, x + ox], mag):
                continue
            si0, si1, sj0, sj1 = box
            si, sj = pix_sub(x + 0.5, y + 0.5)
            dist = ((si - si0) if (sj1 - sj0) >= (si1 - si0) else (sj - sj0)) * step
            wave = 0.5 + 0.5 * math.sin(2.0 * math.pi * dist / float(period))
            fac = 1.0 - fade * wave
            src = img[y + oy, x + ox].astype(np.float32) * fac
            img[y + oy, x + ox] = np.clip(src, 0, 255).astype(np.uint8)

def combo_rgba (ov, farms, assigns, cache, lift, aa=0, smooth=0, brush=1, rows=0, rper=ROW_PER, rshd=ROW_SHD):
    nfarm = len(farms)
    zls = []
    for name in assigns:
        zls.append(cache[name][0]["zl"])
    zl = min(ZL_MAX, max(zls) if zls else 0) if lift else 0
    img = blank_tile(lift)
    ox, oy = tile_org(zl, lift)
    dks = {}
    for y in range(TILE_H):
        for x in range(TILE_W):
            wx, wy = x - HW + 0.5, y - HH + 0.5
            if not in_diam(wx, wy, 0.0, 0.0):
                continue
            hit = sub_hit(x + 0.5, y + 0.5)
            if hit is None:
                continue
            name = slot_fld(int(ov[hit[0], hit[1]]), assigns, nfarm)
            prm, gray, mix = cache[name]
            img[y + oy, x + ox] = field_pix(gray, x, y, prm["rgb"], prm["con"], prm["scl"], mix, prm.get("mixp", 0))
            dks[(y + oy, x + ox)] = prm["dk"]
    if smooth:
        smooth_inner(img, ov, brush, ox, oy)
    if rows:
        row_dark(img, ov, rper, rshd, ox, oy)
    if zl > 0:
        for x in range(TILE_W):
            ys = np.where(np.any(img[:, x + ox] != np.array(MAG), axis=1))[0]
            if ys.size == 0:
                continue
            yb = int(ys[-1])
            fade = max(0.0, 1.0 - dks.get((yb, x + ox), 12) / 100.0)
            src = img[yb, x + ox].astype(np.float32) * fade
            img[yb + 1:yb + 1 + zl, x + ox] = np.clip(src, 0, 255).astype(np.uint8)
    rgba = rgb_rgba(img)
    if aa:
        aa_edge(rgba, ox, oy, zl)
    return rgba

def paint_combo (ov, farms, assigns, cache, lift, aa=0, smooth=0, brush=1, rows=0, rper=ROW_PER, rshd=ROW_SHD):
    return rgba_show(combo_rgba(ov, farms, assigns, cache, lift, aa, smooth, brush, rows, rper, rshd))

def one_lay ():
    ov = np.zeros((N_SUB, N_SUB), np.int16)
    farms = [{"si": 0, "sj": 0, "w": N_SUB, "h": N_SUB, "col": 0}]
    return ov, farms

def row_till (img, ov, period, shade, ox, oy, till):
    period = max(1, int(period))
    shade = max(0, min(100, int(shade)))
    if shade <= 0 or int(till) <= 0:
        return
    step = math.hypot(HW / float(N_SUB), HH / float(N_SUB))
    boxes = {}
    for k in set(int(v) for v in ov.flatten()):
        boxes[k] = slot_box(ov, k)
    fade = shade / 100.0
    mag = np.array(MAG)
    for y in range(TILE_H):
        for x in range(TILE_W):
            if not in_diam(x - HW + 0.5, y - HH + 0.5, 0.0, 0.0):
                continue
            hit = sub_hit(x + 0.5, y + 0.5)
            if hit is None:
                continue
            box = boxes.get(int(ov[hit[0], hit[1]]))
            if box is None or np.array_equal(img[y + oy, x + ox], mag):
                continue
            si0, _si1, sj0, _sj1 = box
            si, sj = pix_sub(x + 0.5, y + 0.5)
            dist = ((si - si0) if int(till) == 1 else (sj - sj0)) * step
            wave = 0.5 + 0.5 * math.sin(2.0 * math.pi * dist / float(period))
            fac = 1.0 - fade * wave
            src = img[y + oy, x + ox].astype(np.float32) * fac
            img[y + oy, x + ox] = np.clip(src, 0, 255).astype(np.uint8)

def one_rgba (ov, name, cache, lift, till, aa=0, smooth=0, brush=1, rper=ROW_PER, rshd=ROW_SHD):
    prm, gray, mix = cache[name]
    zl = min(ZL_MAX, max(0, int(prm["zl"]))) if lift else 0
    img = blank_tile(lift)
    ox, oy = tile_org(zl, lift)
    dks = {}
    for y in range(TILE_H):
        for x in range(TILE_W):
            wx, wy = x - HW + 0.5, y - HH + 0.5
            if not in_diam(wx, wy, 0.0, 0.0):
                continue
            hit = sub_hit(x + 0.5, y + 0.5)
            if hit is None:
                continue
            img[y + oy, x + ox] = field_pix(gray, x, y, prm["rgb"], prm["con"], prm["scl"], mix, prm.get("mixp", 0))
            dks[(y + oy, x + ox)] = prm["dk"]
    if smooth:
        smooth_inner(img, ov, brush, ox, oy)
    row_till(img, ov, rper, rshd, ox, oy, till)
    if zl > 0:
        for x in range(TILE_W):
            ys = np.where(np.any(img[:, x + ox] != np.array(MAG), axis=1))[0]
            if ys.size == 0:
                continue
            yb = int(ys[-1])
            fade = max(0.0, 1.0 - dks.get((yb, x + ox), 12) / 100.0)
            src = img[yb, x + ox].astype(np.float32) * fade
            img[yb + 1:yb + 1 + zl, x + ox] = np.clip(src, 0, 255).astype(np.uint8)
    rgba = rgb_rgba(img)
    if aa:
        aa_edge(rgba, ox, oy, zl)
    return rgba

def pack_sheet (cells):
    cols = 4
    rows = (len(cells) + cols - 1) // cols
    ch, cw = cells[0].shape[0], cells[0].shape[1]
    nc = cells[0].shape[2]
    sheet = np.zeros((rows * ch, cols * cw, nc), np.uint8)
    if nc == 3:
        sheet[:, :] = MAG
    for i, cell in enumerate(cells):
        r, c = divmod(i, cols)
        sheet[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] = cell
    return sheet

def sub_xy (si, sj):
    x = HW + (si - sj) * HW / float(N_SUB)
    y = (si + sj) * HH / float(N_SUB)
    return x, y

def sub_poly (si, sj):
    return (sub_xy(si, sj), sub_xy(si + 1, sj), sub_xy(si + 1, sj + 1), sub_xy(si, sj + 1))

def sub_hit (x, y):
    px, py = x - HW, y - HH
    a = px / (HW / float(N_SUB))
    b = (py + HH) / (HH / float(N_SUB))
    si = int(np.floor(0.5 * (a + b)))
    sj = int(np.floor(0.5 * (b - a)))
    if si < 0 or sj < 0 or si >= N_SUB or sj >= N_SUB:
        return None
    return si, sj

def bush_col ():
    t = random.uniform(0.0, 1.0)
    r1, g1, b1 = BUSH_C1
    r2, g2, b2 = BUSH_C2
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    ratio = float(g1) / float(b1) + (float(g2) / float(b2) - float(g1) / float(b1)) * t
    if b > 0 and g <= b:
        g = int(b * ratio)
    return r, g, b

def bush_img (rad):
    rad = max(1, int(rad))
    width = height = max(3, rad * 2)
    img = np.zeros((height, width, 4), np.uint8)
    cx = (width - 1) * 0.5
    cy = (height - 1) * 0.5
    radius = min(width, height) * 0.5
    col = bush_col()
    for y in range(height):
        yo = y - cy
        ar = height * 0.5
        mid = cx
        if abs(yo) <= ar and ar > 0.0:
            mid = cx + (ar * math.cos(math.asin(yo / ar))) * 0.5 - 1.0
        for x in range(width):
            dx, dy = x - cx, y - cy
            if math.sqrt(dx * dx + dy * dy) > radius:
                continue
            alpha = max(0, min(255, 255 + random.randint(-8, 8)))
            left, right = int(cx - radius), int(cx + radius)
            if x <= left:
                fac = 1.0
            elif x >= right:
                fac = 0.1
            elif x < mid:
                fac = 1.1
            else:
                fac = 0.4
            xs = float(x) / float(width - 1) if width > 1 else 0.0
            noise = random.randint(int(-12 - xs * 80), int(12 - xs * 40))
            img[y, x, 0] = max(0, min(255, int(col[0] * fac) + noise))
            img[y, x, 1] = max(0, min(255, int(col[1] * fac) + noise))
            img[y, x, 2] = max(0, min(255, int(col[2] * fac) + noise))
            img[y, x, 3] = alpha
    return img[:, ::-1]

def bush_shadow (ht):
    ang = 30.0 * math.pi / 180.0
    sl = ht * 1.2
    swid = max(2.0, float(ht))
    bw = int(sl + swid * 2.0) + 8
    bh = bw
    img = np.zeros((bh, bw), np.uint8)
    ca, sa = math.cos(ang), math.sin(ang)
    for y in range(bh):
        for x in range(bw):
            dx, dy = x + 0.5 - bw * 0.5, y + 0.5 - bh * 0.5
            u, v = dx * ca + dy * sa, -dx * sa + dy * ca
            if (u * u) / ((sl * 0.5) ** 2) + (v * v) / ((swid * 0.5) ** 2) <= 1.0:
                img[y, x] = 120
    return img

def ov_at (ov, si, sj):
    if si < 0 or sj < 0 or si >= N_SUB or sj >= N_SUB:
        return None
    return int(ov[si, sj])

def hedge_edges (ov):
    edges = []
    for i in range(N_SUB + 1):
        for j in range(N_SUB + 1):
            if i < N_SUB and j != N_SUB and ov_at(ov, i, j - 1) != ov_at(ov, i, j):
                edges.append(((i, j), (i + 1, j)))
            if j < N_SUB and i != N_SUB and ov_at(ov, i - 1, j) != ov_at(ov, i, j):
                edges.append(((i, j), (i, j + 1)))
    return edges

def hedge_chains (edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    used = set()
    chains = []
    for a, b in edges:
        key = (a, b) if a < b else (b, a)
        if key in used:
            continue
        used.add(key)
        left, right = [a], [b]
        while True:
            cur = left[0]
            nxt = [p for p in adj[cur] if ((cur, p) if cur < p else (p, cur)) not in used]
            if len(adj[cur]) != 2 or not nxt or nxt[0] == right[-1]:
                break
            used.add((cur, nxt[0]) if cur < nxt[0] else (nxt[0], cur))
            left.insert(0, nxt[0])
        while True:
            cur = right[-1]
            nxt = [p for p in adj[cur] if ((cur, p) if cur < p else (p, cur)) not in used]
            if len(adj[cur]) != 2 or not nxt or nxt[0] == left[0]:
                break
            used.add((cur, nxt[0]) if cur < nxt[0] else (nxt[0], cur))
            right.append(nxt[0])
        chains.append(left + right)
    return chains

def poly_len (xy):
    n = 0.0
    for k in range(1, len(xy)):
        n += math.hypot(xy[k][0] - xy[k - 1][0], xy[k][1] - xy[k - 1][1])
    return n

def clip_poly (xy, keep):
    if keep <= 0.0 or len(xy) < 2:
        return []
    out = [xy[0]]
    left = float(keep)
    for k in range(1, len(xy)):
        x0, y0 = xy[k - 1]
        x1, y1 = xy[k]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg <= left + 1e-6:
            out.append(xy[k])
            left -= seg
        else:
            t = 0.0 if seg <= 0.0 else left / seg
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            break
    return out if len(out) >= 2 else []

def hedge_part (chains, pct, seed):
    items = []
    total = 0.0
    for chain in chains:
        xy = [sub_xy(i, j) for i, j in chain]
        ln = poly_len(xy)
        if ln <= 0.0:
            continue
        items.append((xy, ln))
        total += ln
    target = total * max(0.0, min(100.0, float(pct))) / 100.0
    rng = random.Random(int(seed))
    order = list(range(len(items)))
    rng.shuffle(order)
    kept, got = [], 0.0
    for i in order:
        if got >= target - 1e-6:
            break
        xy, ln = items[i]
        need = target - got
        if ln <= need + 1e-6:
            kept.append(xy)
            got += ln
        else:
            part = clip_poly(xy, need)
            if part:
                kept.append(part)
            got = target
    return kept

def poly_pts (xy, gap):
    gap = max(1.0, float(gap))
    pts = []
    if len(xy) < 2:
        return pts
    pts.append(xy[0])
    remain = gap
    for k in range(1, len(xy)):
        x0, y0 = xy[k - 1]
        x1, y1 = xy[k]
        seg = math.hypot(x1 - x0, y1 - y0)
        pos = 0.0
        while pos + remain <= seg + 1e-6:
            pos += remain
            t = 0.0 if seg <= 0.0 else pos / seg
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            remain = gap
        remain -= (seg - pos)
        if remain <= 1e-6:
            remain = gap
    return pts

def hedge_pts (ov, gap, pct=100, seed=0):
    pts = []
    chains = hedge_chains(hedge_edges(ov))
    polys = [[sub_xy(i, j) for i, j in chain] for chain in chains]
    if int(pct) < 100:
        polys = hedge_part(chains, pct, seed)
    for xy in polys:
        pts.extend(poly_pts(xy, gap))
    return pts

def front_xy (side):
    if int(side) == 0:
        return [sub_xy(i, N_SUB) for i in range(N_SUB + 1)]
    return [sub_xy(N_SUB, j) for j in range(N_SUB + 1)]

def front_pts (side, gap, keep_end=True):
    pts = poly_pts(front_xy(side), gap)
    if pts:
        pts = pts[1:]
    if pts and not keep_end:
        bx, by = sub_xy(N_SUB, N_SUB)
        pts = [p for p in pts if math.hypot(p[0] - bx, p[1] - by) > 0.6]
    return pts

def blit_rgba (dst, src, x0, y0):
    h, w = src.shape[:2]
    ih, iw = dst.shape[:2]
    for y in range(h):
        iy = y0 + y
        if iy < 0 or iy >= ih:
            continue
        for x in range(w):
            ix = x0 + x
            if ix < 0 or ix >= iw:
                continue
            a = int(src[y, x, 3])
            if a <= 0:
                continue
            if a >= 255:
                dst[iy, ix] = src[y, x, :3]
            else:
                s = src[y, x, :3].astype(np.int16)
                d = dst[iy, ix].astype(np.int16)
                dst[iy, ix] = ((d * (255 - a) + s * a) // 255).astype(np.uint8)

def blit_shadow (dst, sh, x0, y0):
    h, w = sh.shape
    ih, iw = dst.shape[:2]
    for y in range(h):
        iy = y0 + y
        if iy < 0 or iy >= ih:
            continue
        for x in range(w):
            ix = x0 + x
            a = int(sh[y, x])
            if ix < 0 or ix >= iw or a <= 0:
                continue
            dst[iy, ix] = (dst[iy, ix].astype(np.int16) * (255 - a) // 255).astype(np.uint8)

def blit_smax (mask, sh, x0, y0):
    h, w = sh.shape
    ih, iw = mask.shape
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(iw, x0 + w), min(ih, y0 + h)
    if x1 >= x2 or y1 >= y2:
        return
    sx, sy = x1 - x0, y1 - y0
    sl = sh[sy:sy + (y2 - y1), sx:sx + (x2 - x1)]
    mask[y1:y2, x1:x2] = np.maximum(mask[y1:y2, x1:x2], sl)

def hedge_jobs (ov, rad, gap, seed, pct=100):
    old = random.getstate()
    random.seed(seed)
    pts = hedge_pts(ov, gap, pct, seed)
    jobs = []
    for x, y in pts:
        jobs.append((y, x, bush_img(rad), bush_shadow(rad * 2)))
    random.setstate(old)
    jobs.sort(key=lambda t: (t[0], t[1]))
    return jobs

def hedge_mask (jobs, shape, ox, oy):
    mask = np.zeros(shape, np.uint8)
    for y, x, bush, sh in jobs:
        blit_smax(mask, sh, int(round(ox + x - sh.shape[1] * 0.5)) - 4, int(round(oy + y - sh.shape[0] * 0.5)))
    return mask

def hedge_base (farm, lift):
    if farm is not None:
        if farm.ndim == 3 and farm.shape[2] == 4:
            return rgba_show(farm)
        return farm.copy()
    img = blank_tile(True)
    ox, oy = tile_org(lift, True)
    img[oy:oy + TILE_H, ox:ox + TILE_W] = 255
    for y in range(TILE_H):
        for x in range(TILE_W):
            if not in_diam(x - HW + 0.5, y - HH + 0.5, 0.0, 0.0):
                img[oy + y, ox + x] = MAG
    return img

def paint_hedge (ov, farm, rad, gap, seed, lift=0, pct=100):
    rad = max(1, int(rad))
    img = hedge_base(farm, lift)
    ox, oy = tile_org(lift, True)
    jobs = hedge_jobs(ov, rad, gap, seed, pct)
    mask = hedge_mask(jobs, img.shape[:2], ox, oy)
    mag = (img[:, :, 0] == MAG[0]) & (img[:, :, 1] == MAG[1]) & (img[:, :, 2] == MAG[2])
    sel = (mask > 0) & ~mag
    if np.any(sel):
        a = mask[sel].astype(np.int16)
        img[sel] = (img[sel].astype(np.int16) * (255 - a)[:, None] // 255).astype(np.uint8)
    for y, x, bush, sh in jobs:
        blit_rgba(img, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return img

def stamp_hedge (ov, farm, rad, gap, seed, lift=0, pct=100):
    rad = max(1, int(rad))
    if farm is not None and farm.ndim == 3 and farm.shape[2] == 4:
        rgba = farm.copy()
    else:
        base = hedge_base(farm, lift)
        mag = (base[:, :, 0] == MAG[0]) & (base[:, :, 1] == MAG[1]) & (base[:, :, 2] == MAG[2])
        rgba = np.zeros((base.shape[0], base.shape[1], 4), np.uint8)
        rgba[:, :, :3] = base
        rgba[:, :, 3] = np.where(mag, 0, 255)
    ox, oy = tile_org(lift, True)
    jobs = hedge_jobs(ov, rad, gap, seed, pct)
    mask = hedge_mask(jobs, rgba.shape[:2], ox, oy)
    on = (mask > 0) & (rgba[:, :, 3] > 0)
    if np.any(on):
        a = mask[on].astype(np.int16)
        rgba[on, :3] = (rgba[on, :3].astype(np.int16) * (255 - a)[:, None] // 255).astype(np.uint8)
    off = (mask > 0) & (rgba[:, :, 3] == 0)
    rgba[off, 0] = 0
    rgba[off, 1] = 0
    rgba[off, 2] = 0
    rgba[off, 3] = mask[off]
    for y, x, bush, sh in jobs:
        blit_stamp(rgba, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return rgba

def hedge_rgba (ov, rad, gap, seed, lift=0, pct=100):
    rad = max(1, int(rad))
    rgba = np.zeros((tile_ch(True), tile_cw(), 4), np.uint8)
    ox, oy = tile_org(lift, True)
    jobs = hedge_jobs(ov, rad, gap, seed, pct)
    mask = hedge_mask(jobs, rgba.shape[:2], ox, oy)
    off = mask > 0
    rgba[off, 3] = mask[off]
    for y, x, bush, sh in jobs:
        blit_stamp(rgba, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return rgba

def one_hdg_pts (gap, pct=100, seed=0):
    chains = [[(0, j) for j in range(N_SUB + 1)], [(i, 0) for i in range(N_SUB + 1)]]
    polys = [[sub_xy(i, j) for i, j in chain] for chain in chains]
    if int(pct) < 100:
        polys = []
        for k, chain in enumerate(chains):
            polys.extend(hedge_part([chain], pct, int(seed) + k))
    pts = []
    for xy in polys:
        pts.extend(poly_pts(xy, gap))
    return pts

def one_hdg_jobs (rad, gap, seed, pct=100):
    old = random.getstate()
    random.seed(seed)
    pts = one_hdg_pts(gap, pct, seed)
    jobs = []
    for x, y in pts:
        jobs.append((y, x, bush_img(rad), bush_shadow(rad * 2)))
    random.setstate(old)
    jobs.sort(key=lambda t: (t[0], t[1]))
    return jobs

def one_hdg_rgba (rad, gap, seed, lift=0, pct=100):
    rad = max(1, int(rad))
    rgba = np.zeros((tile_ch(True), tile_cw(), 4), np.uint8)
    ox, oy = tile_org(lift, True)
    jobs = one_hdg_jobs(rad, gap, seed, pct)
    mask = hedge_mask(jobs, rgba.shape[:2], ox, oy)
    off = mask > 0
    rgba[off, 3] = mask[off]
    for y, x, bush, sh in jobs:
        blit_stamp(rgba, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return rgba

def hedge_seed (sheet, cfg, ix, lay, rad, gap, pct):
    n = 0
    for ch in "%s|%s|%d|%s|%d|%d|%d" % (sheet, cfg, ix, lay, rad, gap, pct):
        n = (n * 131 + ord(ch)) % 2147483647
    return n

def front_jobs (side, rad, gap, seed, keep_end=True):
    old = random.getstate()
    random.seed(seed)
    jobs = []
    for x, y in front_pts(side, gap, keep_end):
        jobs.append((y, x, bush_img(rad), bush_shadow(rad * 2)))
    random.setstate(old)
    jobs.sort(key=lambda t: (t[0], t[1]))
    return jobs

def front_rgba (side, rad, gap, seed, lift=0, keep_end=True):
    rad = max(1, int(rad))
    rgba = np.zeros((tile_ch(True), tile_cw(), 4), np.uint8)
    ox, oy = tile_org(lift, True)
    jobs = front_jobs(side, rad, gap, seed, keep_end)
    mask = hedge_mask(jobs, rgba.shape[:2], ox, oy)
    off = mask > 0
    rgba[off, 3] = mask[off]
    for y, x, bush, sh in jobs:
        blit_stamp(rgba, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return rgba

def paint_front (img, rad, gap, seed, lift, fl=True, fr=True):
    ox, oy = tile_org(lift, True)
    jobs = []
    if fl:
        jobs.extend(front_jobs(0, rad, gap, seed, True))
    if fr:
        jobs.extend(front_jobs(1, rad, gap, seed + 1, not fl))
    jobs.sort(key=lambda t: (t[0], t[1]))
    mask = hedge_mask(jobs, img.shape[:2], ox, oy)
    mag = (img[:, :, 0] == MAG[0]) & (img[:, :, 1] == MAG[1]) & (img[:, :, 2] == MAG[2])
    sel = (mask > 0) & ~mag
    if np.any(sel):
        a = mask[sel].astype(np.int16)
        img[sel] = (img[sel].astype(np.int16) * (255 - a)[:, None] // 255).astype(np.uint8)
    for y, x, bush, sh in jobs:
        blit_rgba(img, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return img

def stamp_front (rgba, rad, gap, seed, lift, fl=True, fr=True):
    if not fl and not fr:
        return rgba
    ox, oy = tile_org(lift, True)
    jobs = []
    if fl:
        jobs.extend(front_jobs(0, rad, gap, seed, True))
    if fr:
        jobs.extend(front_jobs(1, rad, gap, seed + 1, not fl))
    jobs.sort(key=lambda t: (t[0], t[1]))
    mask = hedge_mask(jobs, rgba.shape[:2], ox, oy)
    on = (mask > 0) & (rgba[:, :, 3] > 0)
    if np.any(on):
        a = mask[on].astype(np.int16)
        rgba[on, :3] = (rgba[on, :3].astype(np.int16) * (255 - a)[:, None] // 255).astype(np.uint8)
    off = (mask > 0) & (rgba[:, :, 3] == 0)
    rgba[off, 0] = 0
    rgba[off, 1] = 0
    rgba[off, 2] = 0
    rgba[off, 3] = np.maximum(rgba[off, 3], mask[off])
    for y, x, bush, sh in jobs:
        blit_stamp(rgba, bush, int(round(ox + x - bush.shape[1] * 0.5)), int(round(oy + y - bush.shape[0] * 0.5)))
    return rgba

def over_rgba (dst, src):
    if dst.ndim != 3 or src.ndim != 3:
        return dst
    if dst.shape[2] == 3:
        dst = rgb_rgba(dst)
    else:
        dst = dst.copy()
    if src.shape[0] != dst.shape[0] or src.shape[1] != dst.shape[1]:
        return dst
    if src.shape[2] == 3:
        src = rgb_rgba(src)
    a = src[:, :, 3].astype(np.int16)
    on = a > 0
    if not np.any(on):
        return dst
    s = src[:, :, :3].astype(np.int16)
    d = dst[:, :, :3].astype(np.int16)
    da = dst[:, :, 3].astype(np.int16)
    full = on & ((a >= 255) | (da <= 0))
    part = on & (a < 255) & (da > 0)
    dst[full, :3] = src[full, :3]
    dst[full, 3] = np.maximum(da[full], a[full]).astype(np.uint8)
    if np.any(part):
        mix = (d[part] * (255 - a[part])[:, None] + s[part] * a[part][:, None]) // 255
        dst[part, :3] = mix.astype(np.uint8)
        dst[part, 3] = np.maximum(da[part], a[part]).astype(np.uint8)
    return dst

def blit_stamp (dst, src, x0, y0):
    h, w = src.shape[:2]
    ih, iw = dst.shape[:2]
    for y in range(h):
        iy = y0 + y
        if iy < 0 or iy >= ih:
            continue
        for x in range(w):
            ix = x0 + x
            if ix < 0 or ix >= iw:
                continue
            a = int(src[y, x, 3])
            if a <= 0:
                continue
            if a >= 255 or int(dst[iy, ix, 3]) <= 0:
                dst[iy, ix, :3] = src[y, x, :3]
                dst[iy, ix, 3] = a
            else:
                s = src[y, x, :3].astype(np.int16)
                d = dst[iy, ix, :3].astype(np.int16)
                dst[iy, ix, :3] = ((d * (255 - a) + s * a) // 255).astype(np.uint8)
                dst[iy, ix, 3] = max(int(dst[iy, ix, 3]), a)

def rgb_rgba (img):
    mag = (img[:, :, 0] == MAG[0]) & (img[:, :, 1] == MAG[1]) & (img[:, :, 2] == MAG[2])
    rgba = np.zeros((img.shape[0], img.shape[1], 4), np.uint8)
    rgba[:, :, :3] = img
    rgba[:, :, 3] = np.where(mag, 0, 255)
    return rgba

def farm_own (farms):
    own = np.full((N_SUB, N_SUB), -1, np.int16)
    for k, farm in enumerate(farms):
        own[farm["si"]:farm["si"] + farm["h"], farm["sj"]:farm["sj"] + farm["w"]] = k
    return own

def farm_rect_ok (ov, sel, si, sj, w, h):
    if w < 1 or h < 1 or si < 0 or sj < 0 or si + h > N_SUB or sj + w > N_SUB:
        return False
    block = ov[si:si + h, sj:sj + w]
    return bool(np.all((block < 0) | (block == sel)))

def farm_max_w (ov, sel, si, sj, h):
    w = 1
    while farm_rect_ok(ov, sel, si, sj, w + 1, h):
        w += 1
    return w

def farm_max_h (ov, sel, si, sj, w):
    h = 1
    while farm_rect_ok(ov, sel, si, sj, w, h + 1):
        h += 1
    return h

def farm_resize (ov, farm, sel, w, h):
    si, sj = farm["si"], farm["sj"]
    old = ov[si:si + farm["h"], sj:sj + farm["w"]]
    old[old == sel] = -1
    ov[si:si + h, sj:sj + w] = sel
    farm["w"] = w
    farm["h"] = h

def farm_drop (ov, farms, k):
    ov[ov == k] = -1
    ov[ov > k] -= 1
    del farms[k]

def farm_merge (ov, farms, keep, take):
    ov[ov == take] = keep
    farm_drop(ov, farms, take)
    if take < keep:
        keep -= 1
    return keep

def zoom_im (arr, pct):
    im = Image.fromarray(arr, "RGB")
    scale = max(1, int(pct) // 100)
    if scale == 1:
        return im
    return im.resize((im.size[0] * scale, im.size[1] * scale), Image.NEAREST)

def read_cfg (path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" in line:
                k, v = line.split("==", 1)
                d[k] = v
    return d

def write_cfg (path, d):
    os.makedirs(cfg_dir(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for k in (
            "tex", "mix", "mixp", "back", "kindc", "rgb", "con", "scl", "zl", "dk", "kind", "zoom", "off",
            "aa", "smooth", "brush", "rows", "rper", "rshd", "hlay", "hrad", "hgap", "hpct", "hfarm"):
            if k in d:
                f.write("%s==%s\n" % (k, d[k]))

def write_fld (path, d):
    os.makedirs(fld_dir(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for k in ("tex", "mix", "mixp", "kindc", "rgb", "con", "scl", "zl", "dk"):
            f.write("%s==%s\n" % (k, d[k]))

def write_cmb (path, d):
    os.makedirs(cmb_dir(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("lay==%s\n" % d["lay"])
        f.write("mode==%s\n" % d["mode"])
        f.write("n==%d\n" % len(d["asg"]))
        for i, name in enumerate(d["asg"]):
            f.write("%d==%s\n" % (i, name))

def grid_txt (a):
    return ",".join(str(int(v)) for v in a.reshape(-1))

def grid_of (txt, n, fill):
    vals = [int(x) for x in (txt or "").split(",") if x != ""]
    out = np.full((n, n), fill, np.uint8)
    for i, v in enumerate(vals[:n * n]):
        out[i // n, i % n] = v
    return out

def write_brd (path, d):
    os.makedirs(brd_dir(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("n==%d\n" % int(d["n"]))
        f.write("clim==%s\n" % d["clim"])
        f.write("land==%s\n" % d["land"])
        f.write("tree==%s\n" % d["tree"])
        f.write("farm==%s\n" % d["farm"])
        f.write("riv==%s\n" % d["riv"])
        f.write("zoom==%s\n" % d["zoom"])
        for key in sorted(d):
            if key.startswith("c") and "_" in key:
                f.write("%s==%s\n" % (key, d[key]))

def write_lay (path, ov, farms, ncol):
    os.makedirs(lay_dir(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("ncol==%d\n" % int(ncol))
        f.write("n==%d\n" % len(farms))
        f.write("col==%s\n" % ",".join(str(farm["col"]) for farm in farms))
        f.write("org==%s\n" % ",".join("%d,%d" % (farm["si"], farm["sj"]) for farm in farms))
        f.write("siz==%s\n" % ",".join("%d,%d" % (farm["w"], farm["h"]) for farm in farms))
        for si in range(N_SUB):
            f.write("ov%d==%s\n" % (si, ",".join(str(int(v)) for v in ov[si])))

def farms_from_ov (ov, cols, orgs, sizs):
    farms = []
    n = int(ov.max()) + 1 if ov.size and ov.max() >= 0 else 0
    for k in range(n):
        cells = np.argwhere(ov == k)
        if cells.size == 0:
            continue
        if k < len(orgs):
            si, sj = orgs[k]
        else:
            top = cells[np.argmin(cells[:, 0] + cells[:, 1])]
            si, sj = int(top[0]), int(top[1])
        if k < len(sizs):
            w, h = sizs[k]
        else:
            w = int(cells[:, 1].max() - sj + 1)
            h = int(cells[:, 0].max() - si + 1)
        col = cols[k] if k < len(cols) else k % len(FARM_RGB)
        farms.append({"si": si, "sj": sj, "w": max(1, w), "h": max(1, h), "col": col % len(FARM_RGB)})
    return farms

def read_lay (path):
    d = read_cfg(path)
    ncol = int(d.get("ncol", "0"))
    if "ov0" in d:
        ov = np.full((N_SUB, N_SUB), -1, np.int16)
        for si in range(N_SUB):
            raw = d.get("ov%d" % si, "")
            vals = [int(x) for x in raw.split(",") if x != ""]
            for sj, v in enumerate(vals[:N_SUB]):
                ov[si, sj] = v
        cols = [int(x) for x in d.get("col", "").split(",") if x != ""]
        orgv = [int(x) for x in d.get("org", "").split(",") if x != ""]
        sizv = [int(x) for x in d.get("siz", "").split(",") if x != ""]
        orgs = [(orgv[i], orgv[i + 1]) for i in range(0, len(orgv) - 1, 2)]
        sizs = [(sizv[i], sizv[i + 1]) for i in range(0, len(sizv) - 1, 2)]
        farms = farms_from_ov(ov, cols, orgs, sizs)
        return ov, farms, max(ncol, len(farms))
    farms = []
    n = int(d.get("n", "0"))
    for i in range(n):
        raw = d.get(str(i), "")
        parts = [int(x) for x in raw.split(",")]
        if len(parts) != 5:
            continue
        si, sj, w, h, col = parts
        farms.append({"si": si, "sj": sj, "w": w, "h": h, "col": col % len(FARM_RGB)})
    return farm_own(farms), farms, max(ncol, len(farms))

def read_sheet (name):
    try:
        root = sheet_root(name)
        png = os.path.join(root, "farm.png")
        cfgp = os.path.join(root, "sheets.cfg")
        if not name or not os.path.isfile(png) or not os.path.isfile(cfgp):
            return None
        d = read_cfg(cfgp)
        cw, ch = int(d.get("cell_w", "0")), int(d.get("cell_h", "0"))
        n = int(d.get("sheet", "0"))
        if cw < 1 or ch < 1 or n < 1:
            return None
        raw_im = Image.open(png)
        im = np.asarray(raw_im.convert("RGBA") if "A" in raw_im.getbands() else raw_im.convert("RGB"))
        cells, recs = [], []
        cols = 4
        for i in range(n):
            r, c = divmod(i, cols)
            cell = im[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            if cell.shape[0] != ch or cell.shape[1] != cw:
                return None
            cells.append(cell.copy())
            raw = d.get(str(i), "")
            lay, asg = "", []
            if ":" in raw:
                lay, rest = raw.split(":", 1)
                asg = [x for x in rest.split(",") if x]
            recs.append((lay, asg))
        return cells, recs, cw, ch
    except Exception:
        return None

def read_hsht (sheet, name):
    try:
        root = sheet_root(sheet)
        png = os.path.join(root, "hedge_%s.png" % name)
        cfgp = os.path.join(root, "hedge_%s.cfg" % name)
        farm = read_sheet(sheet)
        if farm is None or not name or not os.path.isfile(png):
            return None
        _fcells, frecs, fcw, fch = farm
        cw, ch, n = fcw, fch, len(frecs)
        recs = list(frecs)
        if os.path.isfile(cfgp):
            d = read_cfg(cfgp)
            cw, ch = int(d.get("cell_w", str(cw))), int(d.get("cell_h", str(ch)))
            n = int(d.get("sheet", str(n)))
            recs = []
            for i in range(n):
                raw = d.get(str(i), "")
                lay, asg = "", []
                if ":" in raw:
                    lay, rest = raw.split(":", 1)
                    asg = [x for x in rest.split(",") if x]
                recs.append((lay, asg))
        if cw != fcw or ch != fch or n != len(frecs) or n < 1:
            return None
        raw_im = Image.open(png)
        im = np.asarray(raw_im.convert("RGBA") if "A" in raw_im.getbands() else raw_im.convert("RGB"))
        cells = []
        cols = 4
        for i in range(n):
            r, c = divmod(i, cols)
            cell = im[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            if cell.shape[0] != ch or cell.shape[1] != cw:
                return None
            cells.append(cell.copy())
            if recs[i][0] and frecs[i][0] and recs[i][0] != frecs[i][0]:
                return None
        return cells, recs, cw, ch
    except Exception:
        return None

class FarmView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Farms")
        self.m_root.geometry("%dx%d" % (WIN_W, WIN_H))
        self.m_tex = {tex_lab(p): p for p in list_tex()}
        self.m_tl = sorted(self.m_tex)
        tex = pick_tex(list(self.m_tex.values()), ("grassland-lush1", "grassland3", "plains"))
        back = pick_tex(list(self.m_tex.values()), ("grassland3", "plains", "grassland4"))
        self.m_tv = tk.StringVar(value=tex_lab(tex) if tex else "")
        self.m_mxv = tk.StringVar(value="None")
        self.m_bv = tk.StringVar(value=tex_lab(back) if back else "")
        self.m_kindc = tk.IntVar(value=0)
        self.m_rgb = GREEN_RGB
        self.m_con = tk.IntVar(value=40)
        self.m_scl = tk.IntVar(value=100)
        self.m_zl = tk.IntVar(value=4)
        self.m_dk = tk.IntVar(value=12)
        self.m_mxp = tk.IntVar(value=50)
        self.m_kind = tk.IntVar(value=0)
        self.m_zp = 400
        self.m_cfg = ""
        self.m_fldn = ""
        self.m_ph = {}
        self.m_wph = None
        self.m_ov = np.full((N_SUB, N_SUB), -1, np.int16)
        self.m_farms = []
        self.m_sel = -1
        self.m_ncol = 0
        self.m_layn = ""
        self.m_hold = False
        self.m_wv = tk.IntVar(value=1)
        self.m_hv = tk.IntVar(value=1)
        self.m_mode = 0
        self.m_deck = []
        self.m_di = 0
        self.m_clay = ""
        self.m_casg = []
        self.m_cov = None
        self.m_cfrm = []
        self.m_fch = {}
        self.m_off = set()
        self.m_fwin = None
        self.m_loff = set()
        self.m_lwin = None
        self.m_hoff = set()
        self.m_hwin = None
        self.m_bz = 100
        self.m_keys = set()
        self.m_clim = np.ones((BOARD_N, BOARD_N), np.uint8)
        self.m_land = np.zeros((BOARD_N, BOARD_N), np.uint8)
        self.m_tree = np.zeros((BOARD_N, BOARD_N), np.uint8)
        self.m_farmb = np.zeros((BOARD_N, BOARD_N), np.uint8)
        self.m_riv = np.zeros((BOARD_N, BOARD_N), np.uint8)
        self.m_frec = {}
        self.m_bok = False
        self.m_bdirty = True
        self.m_brdn = ""
        self.m_hlay = ""
        self.m_hov = None
        self.m_hfrm = []
        self.m_hasg = []
        self.m_hrad = tk.IntVar(value=BUSH_R)
        self.m_hgap = tk.IntVar(value=BUSH_GAP)
        self.m_hfarm = tk.IntVar(value=0)
        self.m_hpct = tk.IntVar(value=BUSH_PCT)
        self.m_taa = tk.IntVar(value=1)
        self.m_tsm = tk.IntVar(value=1)
        self.m_tbr = tk.IntVar(value=SM_BRUSH)
        self.m_trw = tk.IntVar(value=0)
        self.m_rper = tk.IntVar(value=ROW_PER)
        self.m_rshd = tk.IntVar(value=ROW_SHD)
        self.m_bhdg = tk.IntVar(value=0)
        self.m_bsht = tk.IntVar(value=0)
        self.m_shtn = ""
        self.m_hshtn = ""
        self.m_sht = None
        self.m_hsht = None
        self.m_hsrad = BUSH_R
        self.m_hsgap = BUSH_GAP
        self.m_bsv = 0
        self.m_bhv = 0
        self.load_off()
        self.build_top()
        self.m_nb = ttk.Notebook(self.m_root)
        self.m_nb.pack(fill=tk.BOTH, expand=True)
        self.m_fld = tk.Frame(self.m_nb)
        self.m_lay = tk.Frame(self.m_nb)
        self.m_one = tk.Frame(self.m_nb)
        self.m_brd = tk.Frame(self.m_nb)
        self.m_nb.add(self.m_fld, text="Field")
        self.m_nb.add(self.m_lay, text="Layout")
        self.m_nb.add(self.m_one, text="Tile")
        self.m_nb.add(self.m_brd, text="Tiles")
        self.m_hdg = tk.Frame(self.m_nb)
        self.m_nb.add(self.m_hdg, text="Hedges")
        self.build_field()
        self.build_layout()
        self.build_tile()
        self.build_board()
        self.build_hedge()
        self.m_nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.m_root.bind_all("<KeyPress>", self.on_key_dn)
        self.m_root.bind_all("<KeyRelease>", self.on_key_up)
        self.load_latest_brd()
        self.redraw()

    def prm (self):
        return {
            "rgb": self.m_rgb, "con": int(self.m_con.get()), "scl": int(self.m_scl.get()),
            "zl": int(self.m_zl.get()), "dk": int(self.m_dk.get()), "kindc": int(self.m_kindc.get()),
            "mix": self.m_mxv.get(), "mixp": int(self.m_mxp.get())}

    def tex_of (self, lab):
        return load_rgb(self.m_tex.get(lab, ""))

    def build_top (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Kind").pack(side=tk.LEFT, padx=(2, 2))
        self.m_kv = tk.StringVar(value=KIND_TXT[0])
        self.m_kd = tk.OptionMenu(bar, self.m_kv, *KIND_TXT, command=self.on_kind)
        self.m_kd.config(bg="#9fd4ff", activebackground="#bfe4ff", highlightthickness=0, width=8)
        self.m_kd["menu"].config(bg="#9fd4ff", activebackground="#bfe4ff")
        self.m_kd.pack(side=tk.LEFT, padx=2)

    def add_tex (self, bar, lab, var):
        tk.Label(bar, text=lab).pack(side=tk.LEFT, padx=(8, 2))
        dd = ttk.Combobox(bar, textvariable=var, values=self.m_tl, width=18, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", lambda _e: self.redraw())

    def add_fsc (self, col, lab, var, a, b):
        row = tk.Frame(col)
        row.pack(side=tk.TOP, fill=tk.X, pady=1)
        tk.Label(row, text=lab, width=8, anchor=tk.W).pack(side=tk.LEFT)
        sc = tk.Scale(
            row, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=560, variable=var, showvalue=1,
            command=lambda _v: self.redraw())
        sc.pack(side=tk.LEFT, fill=tk.X, expand=True)
        return sc

    def add_scale (self, bar, lab, var, a, b):
        sc = tk.Scale(
            bar, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=110, variable=var, label=lab,
            command=lambda _v: self.redraw())
        sc.pack(side=tk.LEFT, padx=4)
        return sc

    def build_field (self):
        bar = tk.Frame(self.m_fld)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.add_tex(bar, "Texture", self.m_tv)
        tk.Label(bar, text="Color").pack(side=tk.LEFT, padx=(8, 2))
        self.m_ccv = tk.StringVar(value=COL_TXT[0])
        dd = ttk.Combobox(bar, textvariable=self.m_ccv, values=COL_TXT, width=8, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", self.on_col)
        tk.Label(bar, text="Mix").pack(side=tk.LEFT, padx=(8, 2))
        self.m_mxd = ttk.Combobox(bar, textvariable=self.m_mxv, values=["None"] + self.m_tl, width=18, state="readonly")
        self.m_mxd.pack(side=tk.LEFT, padx=2)
        self.m_mxd.bind("<<ComboboxSelected>>", self.on_mix_pick)
        bar2 = tk.Frame(self.m_fld)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.m_sw = tk.Frame(bar2)
        self.m_sw.pack(side=tk.LEFT, padx=2)
        self.m_wc = tk.Canvas(bar2, width=WHEEL_N, height=WHEEL_N, bg="#202020", highlightthickness=0)
        self.m_wc.pack(side=tk.LEFT, padx=8)
        self.m_wc.bind("<Button-1>", self.on_wheel)
        self.m_wc.bind("<B1-Motion>", self.on_wheel)
        self.m_dot = None
        self.m_chip = tk.Label(bar2, text="      ", width=8, relief=tk.SUNKEN)
        self.m_chip.pack(side=tk.LEFT, padx=8)
        col = tk.Frame(bar2)
        col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8)
        self.add_fsc(col, "Contrast", self.m_con, 0, 100)
        self.add_fsc(col, "Scale", self.m_scl, 10, 200)
        self.add_fsc(col, "Z", self.m_zl, 0, ZL_MAX)
        self.add_fsc(col, "Dark", self.m_dk, 0, 40)
        self.m_mxps = self.add_fsc(col, "Blend", self.m_mxp, 0, 100)
        bar3 = tk.Frame(self.m_fld)
        bar3.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        tk.Label(bar3, text="Field").pack(side=tk.LEFT, padx=(2, 2))
        self.m_ffv = tk.StringVar(value="")
        self.m_ffd = ttk.Combobox(bar3, textvariable=self.m_ffv, values=list_flds(), width=16, state="readonly")
        self.m_ffd.pack(side=tk.LEFT, padx=2)
        self.m_ffd.bind("<Button-1>", lambda _e: self.m_ffd.config(values=list_flds()))
        self.m_ffd.bind("<<ComboboxSelected>>", self.on_fld_load)
        tk.Button(bar3, text="Save as", width=8, command=self.on_fld_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar3, text="Delete", width=8, command=self.on_fld_del).pack(side=tk.LEFT, padx=2)
        self.m_fc = tk.Canvas(self.m_fld, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_fc.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.draw_wheel()
        self.draw_swatches()
        self.on_mix()

    def on_rows (self):
        on = int(self.m_trw.get())
        self.m_rpsc.config(state=tk.NORMAL if on else tk.DISABLED)
        self.m_rshs.config(state=tk.NORMAL if on else tk.DISABLED)
        self.redraw()

    def build_layout (self):
        bar = tk.Frame(self.m_lay)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_ws = tk.Scale(
            bar, from_=1, to=N_SUB, resolution=1, orient=tk.HORIZONTAL, length=140, variable=self.m_wv,
            label="Width", command=self.on_size)
        self.m_ws.pack(side=tk.LEFT, padx=4)
        self.m_hs = tk.Scale(
            bar, from_=1, to=N_SUB, resolution=1, orient=tk.HORIZONTAL, length=140, variable=self.m_hv,
            label="Height", command=self.on_size)
        self.m_hs.pack(side=tk.LEFT, padx=4)
        self.m_ls = tk.Label(bar, text="Zoom 500%", font=("TkDefaultFont", 14, "bold"), anchor=tk.W)
        self.m_ls.pack(side=tk.LEFT, padx=10)
        bar2 = tk.Frame(self.m_lay)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        tk.Label(bar2, text="Layout").pack(side=tk.LEFT, padx=(2, 2))
        self.m_lfv = tk.StringVar(value="")
        self.m_lfd = ttk.Combobox(bar2, textvariable=self.m_lfv, values=list_lays(), width=16, state="readonly")
        self.m_lfd.pack(side=tk.LEFT, padx=2)
        self.m_lfd.bind("<Button-1>", lambda _e: self.m_lfd.config(values=list_lays()))
        self.m_lfd.bind("<<ComboboxSelected>>", self.on_lay_load)
        tk.Button(bar2, text="Save as", width=8, command=self.on_lay_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar2, text="Delete", width=8, command=self.on_lay_del).pack(side=tk.LEFT, padx=2)
        self.m_lc = tk.Canvas(self.m_lay, width=CAN_W, height=CAN_H, bg="#f2f2f2", highlightthickness=0)
        self.m_lc.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_lc.bind("<Button-1>", self.on_lay_left)
        self.m_lc.bind("<Button-3>", self.on_lay_right)

    def build_tile (self):
        bar = tk.Frame(self.m_one)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Random", width=8, command=self.on_rand).pack(side=tk.LEFT, padx=2)
        self.m_mdb = tk.Button(bar, text=MODE_TXT[0], width=12, command=self.on_mode)
        self.m_mdb.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_zl_one = tk.Label(bar, text=self.zoom_txt(self.m_zp), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_zl_one.pack(side=tk.LEFT, padx=10)
        self.m_sbtn = tk.Button(bar, text="Sheet", width=8, command=self.on_sheet, bg="#ffb0b0", activebackground="#ffc8c8")
        self.m_sbtn.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Fields", width=8, command=self.on_fields).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Layouts", width=8, command=self.on_lays).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Hedges", width=8, command=self.on_hdgs).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar, text="AA", variable=self.m_taa, command=self.redraw).pack(side=tk.LEFT, padx=8)
        tk.Checkbutton(bar, text="Smooth", variable=self.m_tsm, command=self.redraw).pack(side=tk.LEFT, padx=4)
        self.add_scale(bar, "Brush", self.m_tbr, 1, 4)
        bar2 = tk.Frame(self.m_one)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        tk.Checkbutton(bar2, text="Rows", variable=self.m_trw, command=self.on_rows).pack(side=tk.LEFT, padx=8)
        self.m_rpsc = self.add_scale(bar2, "Period", self.m_rper, 3, 16)
        self.m_rshs = self.add_scale(bar2, "Shade", self.m_rshd, 0, 40)
        tk.Label(bar2, text="Sheet").pack(side=tk.LEFT, padx=(12, 2))
        self.m_shv = tk.StringVar(value="")
        self.m_shd = ttk.Combobox(bar2, textvariable=self.m_shv, values=list_sheets(), width=16, state="readonly")
        self.m_shd.pack(side=tk.LEFT, padx=2)
        self.m_shd.bind("<Button-1>", lambda _e: self.m_shd.config(values=list_sheets()))
        self.m_shd.bind("<<ComboboxSelected>>", self.on_sht_load)
        self.m_tlb = tk.Label(bar2, text="", anchor=tk.W)
        self.m_tlb.pack(side=tk.LEFT, padx=10)
        body = tk.Frame(self.m_one)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        can = tk.Canvas(body, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        sx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=can.xview)
        sy = tk.Scrollbar(body, orient=tk.VERTICAL, command=can.yview)
        can.config(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can_one = can
        self.m_rpsc.config(state=tk.DISABLED)
        self.m_rshs.config(state=tk.DISABLED)

    def build_board (self):
        bar = tk.Frame(self.m_brd)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_bz_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_bz_in).pack(side=tk.LEFT, padx=2)
        self.m_zl_brd = tk.Label(bar, text=self.zoom_txt(self.m_bz), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_zl_brd.pack(side=tk.LEFT, padx=10)
        self.m_blb = tk.Label(bar, text="T trees   F farms   H/M land   R river   C climate", anchor=tk.W)
        self.m_blb.pack(side=tk.LEFT, padx=8)
        bar2 = tk.Frame(self.m_brd)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        tk.Label(bar2, text="Board").pack(side=tk.LEFT, padx=(2, 2))
        self.m_brv = tk.StringVar(value="")
        self.m_brdcb = ttk.Combobox(bar2, textvariable=self.m_brv, values=list_brds(), width=16, state="readonly")
        self.m_brdcb.pack(side=tk.LEFT, padx=2)
        self.m_brdcb.bind("<Button-1>", lambda _e: self.m_brdcb.config(values=list_brds()))
        self.m_brdcb.bind("<<ComboboxSelected>>", self.on_brd_load)
        tk.Button(bar2, text="Save as", width=8, command=self.on_brd_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar2, text="Delete", width=8, command=self.on_brd_del).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar2, text="Hedges", variable=self.m_bhdg, command=self.on_bhdg).pack(side=tk.LEFT, padx=8)
        tk.Checkbutton(bar2, text="Render from sheets", variable=self.m_bsht, command=self.on_bsht).pack(side=tk.LEFT, padx=8)
        tk.Label(bar2, text="Farm sheet").pack(side=tk.LEFT, padx=(8, 2))
        self.m_sfv = tk.StringVar(value="")
        self.m_sfd = ttk.Combobox(bar2, textvariable=self.m_sfv, values=list_sheets(), width=14, state="readonly")
        self.m_sfd.pack(side=tk.LEFT, padx=2)
        self.m_sfd.bind("<Button-1>", lambda _e: self.fill_shts())
        self.m_sfd.bind("<<ComboboxSelected>>", self.on_sht_pick)
        tk.Label(bar2, text="Hedge sheet").pack(side=tk.LEFT, padx=(8, 2))
        self.m_hsv = tk.StringVar(value="")
        self.m_hsd = ttk.Combobox(bar2, textvariable=self.m_hsv, values=[], width=20, state="readonly")
        self.m_hsd.pack(side=tk.LEFT, padx=2)
        self.m_hsd.bind("<Button-1>", lambda _e: self.fill_hsht())
        self.m_hsd.bind("<<ComboboxSelected>>", self.on_hsht_pick)
        self.m_bsht.set(self.m_bsv)
        self.m_bhdg.set(self.m_bhv)
        self.fill_shts()
        body = tk.Frame(self.m_brd)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        can = tk.Canvas(body, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        sx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=can.xview)
        sy = tk.Scrollbar(body, orient=tk.VERTICAL, command=can.yview)
        can.config(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        can.bind("<Button-1>", self.on_brd_click)
        can.bind("<Button-3>", self.on_brd_click)
        self.m_can_brd = can

    def build_hedge (self):
        bar = tk.Frame(self.m_hdg)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Layout").pack(side=tk.LEFT, padx=(2, 2))
        self.m_hlv = tk.StringVar(value="")
        self.m_hld = ttk.Combobox(bar, textvariable=self.m_hlv, values=list_lays(), width=16, state="readonly")
        self.m_hld.pack(side=tk.LEFT, padx=2)
        self.m_hld.bind("<Button-1>", lambda _e: self.m_hld.config(values=list_lays()))
        self.m_hld.bind("<<ComboboxSelected>>", self.on_hedge_lay)
        self.add_scale(bar, "Radius", self.m_hrad, 1, 16)
        self.add_scale(bar, "Gap", self.m_hgap, 1, 24)
        self.add_scale(bar, "%", self.m_hpct, 0, 100)
        tk.Checkbutton(bar, text="Farm", variable=self.m_hfarm, command=self.redraw).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_zl_hdg = tk.Label(bar, text=self.zoom_txt(self.m_zp), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_zl_hdg.pack(side=tk.LEFT, padx=10)
        bar2 = tk.Frame(self.m_hdg)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        tk.Label(bar2, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        self.m_cfv = tk.StringVar(value="")
        self.m_cfd = ttk.Combobox(bar2, textvariable=self.m_cfv, values=list_cfgs(), width=20, state="readonly")
        self.m_cfd.pack(side=tk.LEFT, padx=2)
        self.m_cfd.bind("<Button-1>", lambda _e: self.m_cfd.config(values=list_cfgs()))
        self.m_cfd.bind("<<ComboboxSelected>>", self.on_load)
        tk.Button(bar2, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        body = tk.Frame(self.m_hdg)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        can = tk.Canvas(body, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        sx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=can.xview)
        sy = tk.Scrollbar(body, orient=tk.VERTICAL, command=can.yview)
        can.config(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can_hdg = can

    def zoom_txt (self, pct):
        return "Zoom %d%%" % int(pct)

    def on_kind (self, _v=None):
        self.m_kind.set(KIND_TXT.index(self.m_kv.get()))
        self.redraw()

    def mix_tex (self):
        lab = self.m_mxv.get()
        if not lab or lab == "None" or lab not in self.m_tex:
            return None
        return self.tex_of(lab)

    def on_mix (self, _e=None):
        on = self.m_mxv.get() not in ("", "None")
        self.m_mxps.config(state=tk.NORMAL if on else tk.DISABLED)

    def on_mix_pick (self, _e=None):
        self.on_mix()
        self.redraw()

    def on_col (self, _e=None):
        self.m_kindc.set(COL_TXT.index(self.m_ccv.get()))
        self.m_rgb = GREEN_RGB if self.m_kindc.get() == 0 else WHEAT_RGB
        self.draw_wheel()
        self.draw_swatches()
        self.redraw()

    def on_tab (self, _e=None):
        tab = self.m_nb.index(self.m_nb.select())
        if tab == 2 or tab == 3 or tab == 4:
            self.reload_flds()
            self.reload_lays()
            self.reload_hdgs()
        if tab == 3:
            self.reload_farms()
            self.fill_shts()
        if tab == 4:
            self.m_hld.config(values=list_lays())
            self.m_cfd.config(values=list_cfgs())
            if not self.m_hlay:
                self.pick_hedge()
        self.redraw()

    def on_zoom_in (self):
        i = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[min(len(ZOOM_PCT) - 1, i + 1)]
        self.redraw()

    def on_zoom_out (self):
        i = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[max(0, i - 1)]
        self.redraw()

    def on_bz_in (self):
        i = ZOOM_PCT.index(self.m_bz) if self.m_bz in ZOOM_PCT else 0
        self.m_bz = ZOOM_PCT[min(len(ZOOM_PCT) - 1, i + 1)]
        self.draw_board()

    def on_bz_out (self):
        i = ZOOM_PCT.index(self.m_bz) if self.m_bz in ZOOM_PCT else 0
        self.m_bz = ZOOM_PCT[max(0, i - 1)]
        self.draw_board()

    def on_key_dn (self, ev):
        key = (ev.keysym or "").lower()
        if len(key) == 1:
            self.m_keys.add(key)

    def on_key_up (self, ev):
        key = (ev.keysym or "").lower()
        self.m_keys.discard(key)

    def reload_farms (self):
        keep = {}
        for key, rec in self.m_frec.items():
            got = self.farm_rec(rec["lay"], rec["asg"])
            if got is not None:
                keep[key] = got
        self.m_frec = keep

    def tile_fx (self):
        return (
            int(self.m_taa.get()), int(self.m_tsm.get()), int(self.m_tbr.get()),
            int(self.m_trw.get()), int(self.m_rper.get()), int(self.m_rshd.get()))

    def farm_rec (self, lay=None, assigns=None):
        lays = self.live_lays()
        flds = self.live_flds()
        if lay is None or assigns is None:
            if not lays or not flds:
                return None
            lay = random.choice(lays)
            ov, farms, _ncol = read_lay(lay_path(lay))
            assigns = self.next_asg(slot_n(ov, farms))
        elif lay not in list_lays():
            return None
        else:
            ov, farms, _ncol = read_lay(lay_path(lay))
        cache = self.combo_cache(assigns) if assigns else None
        if cache is None:
            return None
        zls = [cache[name][0]["zl"] for name in assigns]
        zl = min(ZL_MAX, max(zls) if zls else 0)
        img = combo_rgba(ov, farms, assigns, cache, True, *self.tile_fx())
        return {"lay": lay, "asg": list(assigns), "img": img, "zl": zl, "ov": ov}

    def load_sht (self):
        try:
            name = save_name(self.m_shtn or self.m_sfv.get())
            got = read_sheet(name) if name else None
            self.m_sht = got
            if got is None:
                return False
            self.m_shtn = name
            return True
        except Exception:
            self.m_sht = None
            return False

    def load_hsht (self):
        try:
            sheet = save_name(self.m_shtn or self.m_sfv.get())
            name = save_name(self.m_hshtn or self.m_hsv.get())
            got = read_hsht(sheet, name) if sheet and name else None
            self.m_hsht = got
            if got is None:
                return False
            self.m_shtn = sheet
            self.m_hshtn = name
            cfgp = os.path.join(sheet_root(sheet), "hedge_%s.cfg" % name)
            d = read_cfg(cfgp) if os.path.isfile(cfgp) else {}
            self.m_hsrad = max(1, min(16, int(d.get("hrad", BUSH_R))))
            self.m_hsgap = max(1, min(24, int(d.get("hgap", BUSH_GAP))))
            return True
        except Exception:
            self.m_hsht = None
            return False

    def fill_shts (self):
        try:
            names = list_sheets()
            self.m_sfd.config(values=names)
            if self.m_shtn not in names:
                self.m_shtn = ""
                self.m_sht = None
            self.m_sfv.set(self.m_shtn)
            self.fill_hsht()
        except Exception:
            self.m_shtn = ""
            self.m_hshtn = ""
            self.m_sht = None
            self.m_hsht = None

    def fill_hsht (self):
        try:
            names = list_hshts(self.m_shtn)
            self.m_hsd.config(values=names)
            if self.m_hshtn not in names:
                self.m_hshtn = names[0] if names else ""
                self.m_hsht = None
            self.m_hsv.set(self.m_hshtn)
        except Exception:
            self.m_hshtn = ""
            self.m_hsht = None
            self.m_hsv.set("")

    def on_sht_pick (self, _e=None):
        try:
            self.m_shtn = save_name(self.m_sfv.get())
            self.m_sht = None
            self.m_hsht = None
            self.fill_hsht()
            self.save_off()
            if int(self.m_bsht.get()):
                self.draw_board()
        except Exception as err:
            self.m_blb.config(text=str(err))

    def on_hsht_pick (self, _e=None):
        try:
            self.m_hshtn = save_name(self.m_hsv.get())
            self.m_hsht = None
            self.save_off()
            if int(self.m_bsht.get()) and int(self.m_bhdg.get()):
                self.draw_board()
        except Exception as err:
            self.m_blb.config(text=str(err))

    def on_bhdg (self):
        try:
            self.save_off()
            self.draw_board()
        except Exception as err:
            self.m_blb.config(text=str(err))

    def sheet_rec (self, ix):
        if self.m_sht is None and not self.load_sht():
            return None
        cells, recs, _cw, _ch = self.m_sht
        if not cells:
            return None
        ix = int(ix) % len(cells)
        lay, asg = recs[ix]
        img = cells[ix]
        ov = None
        zl = 0
        if lay and os.path.isfile(lay_path(lay)):
            ov, _farms, _ncol = read_lay(lay_path(lay))
        if asg:
            cache = self.combo_cache(asg)
            if cache is not None:
                zl = min(ZL_MAX, max(cache[name][0]["zl"] for name in asg))
        return {"lay": lay, "asg": list(asg), "img": img, "zl": zl, "ov": ov, "ix": ix}

    def farm_nb (self, r, c):
        return 0 <= r < BOARD_N and 0 <= c < BOARD_N and int(self.m_farmb[r, c])

    def hedge_rg (self):
        if int(self.m_bsht.get()):
            return int(self.m_hsrad), int(self.m_hsgap)
        return int(self.m_hrad.get()), int(self.m_hgap.get())

    def front_seed (self):
        rad, gap = self.hedge_rg()
        cfg = self.m_hshtn if int(self.m_bsht.get()) else "live"
        return hedge_seed(self.m_shtn or "live", cfg, 0, "front", rad, gap, 100)

    def add_front (self, rec, img, r, c):
        rad, gap = self.hedge_rg()
        fl = not self.farm_nb(r + 1, c)
        fr = not self.farm_nb(r, c + 1)
        return stamp_front(img, rad, gap, self.front_seed(), int(rec.get("zl", 0)), fl, fr)

    def farm_stamp (self, rec, r=0, c=0):
        img = rec["img"]
        if img.ndim == 3 and img.shape[2] == 3:
            img = rgb_rgba(img)
        if int(self.m_bhdg.get()) and int(self.m_bsht.get()):
            img = self.stamp_hsht(rec, img)
            return self.add_front(rec, img, r, c) if self.m_hsht is not None else img
        if int(self.m_bhdg.get()) and rec.get("ov") is not None:
            rad, gap, pct = int(self.m_hrad.get()), int(self.m_hgap.get()), int(self.m_hpct.get())
            seed = abs(hash((rec.get("lay", ""), rad, gap, pct))) % (2 ** 31)
            img = stamp_hedge(rec["ov"], img, rad, gap, seed, int(rec["zl"]), pct)
            return self.add_front(rec, img, r, c)
        return img

    def stamp_hsht (self, rec, img):
        try:
            if self.m_hsht is None and not self.load_hsht():
                return img
            cells, _recs, _cw, _ch = self.m_hsht
            if not cells:
                return img
            ix = int(rec.get("ix", 0)) % len(cells)
            return over_rgba(img, cells[ix])
        except Exception:
            return img

    def farm_pack (self):
        n = BOARD_N * BOARD_N
        sheets = int(self.m_bsht.get())
        if sheets and self.m_sht is None and not self.load_sht():
            sheets = 0
        if sheets and int(self.m_bhdg.get()) and self.m_hsht is None:
            self.load_hsht()
        jobs = []
        ch, cw = tile_ch(True), tile_cw()
        for r in range(BOARD_N):
            for c in range(BOARD_N):
                if not int(self.m_farmb[r, c]):
                    continue
                rec = self.sheet_rec(r * BOARD_N + c) if sheets else self.m_frec.get((r, c))
                if not sheets and (rec is None or "img" not in rec):
                    rec = self.farm_rec(rec["lay"], rec["asg"]) if rec is not None else self.farm_rec()
                    if rec is not None:
                        self.m_frec[(r, c)] = rec
                if rec is None:
                    continue
                img = self.farm_stamp(rec, r, c)
                jobs.append((r * BOARD_N + c, rec, img))
                ch, cw = max(ch, img.shape[0]), max(cw, img.shape[1])
        on = np.zeros(n, np.uint8)
        rgba = np.zeros((n, ch, cw, 4), np.uint8)
        dx = np.zeros(n, np.int16)
        dy = np.zeros(n, np.int16)
        for i, rec, img in jobs:
            on[i] = 1
            rgba[i, :img.shape[0], :img.shape[1]] = img
            dx[i] = -(HW + TILE_M)
            dy[i] = -(HH + TOP_PAD + TILE_M - int(rec["zl"]))
        return on, rgba, dx, dy

    def on_bsht (self):
        try:
            if int(self.m_bsht.get()) and not self.load_sht():
                self.m_bsht.set(0)
                self.m_blb.config(text="Need a farm sheet")
                self.save_off()
                return
            if int(self.m_bsht.get()) and int(self.m_bhdg.get()) and not self.load_hsht():
                self.m_blb.config(text="Need a hedge sheet")
            self.save_off()
            self.draw_board()
        except Exception as err:
            self.m_bsht.set(0)
            self.m_blb.config(text=str(err))

    def draw_board (self):
        try:
            if not self.m_bok:
                farm_board.open_maps(self.m_clim, self.m_land, self.m_tree, self.m_riv)
                self.m_bok = True
                self.m_bdirty = False
            elif self.m_bdirty:
                farm_board.set_maps(self.m_clim, self.m_land, self.m_tree, self.m_riv)
                self.m_bdirty = False
            farm_board.farms(*self.farm_pack())
            img = farm_board.draw()
        except Exception as err:
            blank = np.zeros((80, 240, 3), np.uint8)
            blank[:, :] = (26, 26, 26)
            self.show(self.m_can_brd, blank, "brd")
            self.m_blb.config(text=str(err))
            return
        self.show(self.m_can_brd, img, "brd")
        self.m_zl_brd.config(text=self.zoom_txt(self.m_bz))

    def on_brd_click (self, ev):
        x = int((self.m_can_brd.canvasx(ev.x) - 12) * 100.0 / float(self.m_bz))
        y = int((self.m_can_brd.canvasy(ev.y) - 12) * 100.0 / float(self.m_bz))
        if not self.m_bok:
            return
        ix = farm_board.hit(x, y)
        if ix < 0:
            return
        r, c = divmod(ix, BOARD_N)
        keys = self.m_keys
        if "t" in keys:
            self.m_tree[r, c] ^= 1
        elif "f" in keys:
            self.m_farmb[r, c] ^= 1
            if int(self.m_farmb[r, c]):
                rec = self.farm_rec()
                if rec is not None:
                    self.m_frec[(r, c)] = rec
            else:
                self.m_frec.pop((r, c), None)
        elif "h" in keys or "m" in keys:
            self.m_land[r, c] = (int(self.m_land[r, c]) + 1) % 3
        elif "r" in keys:
            self.m_riv[r, c] ^= 1
        elif "c" in keys:
            self.m_clim[r, c] = (int(self.m_clim[r, c]) + 1) % 4
        else:
            return
        self.m_bdirty = True
        land = ("flat", "hill", "mountain")[int(self.m_land[r, c])]
        clim = ("black soil", "grassland", "plains", "desert")[int(self.m_clim[r, c])]
        self.m_blb.config(text="%d,%d  %s  %s  trees %d  farms %d  river %d" % (
            r, c, clim, land, int(self.m_tree[r, c]), int(self.m_farmb[r, c]), int(self.m_riv[r, c])))
        self.draw_board()

    def brd_now (self):
        d = {
            "n": BOARD_N, "clim": grid_txt(self.m_clim), "land": grid_txt(self.m_land),
            "tree": grid_txt(self.m_tree), "farm": grid_txt(self.m_farmb), "riv": grid_txt(self.m_riv),
            "zoom": self.m_bz}
        for (r, c), rec in self.m_frec.items():
            d["c%d_%d" % (r, c)] = "%s:%s" % (rec["lay"], ",".join(rec["asg"]))
        return d

    def on_brd_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Board name", initialvalue=self.m_brdn or "board1", parent=self.m_root))
        if not name:
            return
        write_brd(brd_path(name), self.brd_now())
        self.m_brdn = name
        self.m_brv.set(name)
        self.m_brdcb.config(values=list_brds())

    def apply_brd (self, name, draw):
        path = brd_path(name)
        if not name or not os.path.isfile(path):
            return False
        d = read_cfg(path)
        n = int(d.get("n", str(BOARD_N)))
        if n != BOARD_N:
            return False
        self.m_clim = grid_of(d.get("clim", ""), BOARD_N, 1)
        self.m_land = grid_of(d.get("land", ""), BOARD_N, 0)
        self.m_tree = grid_of(d.get("tree", ""), BOARD_N, 0)
        self.m_farmb = grid_of(d.get("farm", ""), BOARD_N, 0)
        self.m_riv = grid_of(d.get("riv", ""), BOARD_N, 0)
        self.m_frec = {}
        for r in range(BOARD_N):
            for c in range(BOARD_N):
                if not int(self.m_farmb[r, c]):
                    continue
                raw = d.get("c%d_%d" % (r, c), "")
                if ":" not in raw:
                    continue
                lay, asg = raw.split(":", 1)
                self.m_frec[(r, c)] = {"lay": lay, "asg": [x for x in asg.split(",") if x]}
        if "zoom" in d and int(d["zoom"]) in ZOOM_PCT:
            self.m_bz = int(d["zoom"])
        self.m_brdn = name
        self.m_brv.set(name)
        self.m_bdirty = True
        if draw:
            self.draw_board()
        return True

    def load_latest_brd (self):
        name = latest_brd()
        if name:
            self.apply_brd(name, False)

    def on_brd_load (self, _e=None):
        self.apply_brd(save_name(self.m_brv.get()), True)

    def pick_hedge (self, lay=None):
        lays = list_lays()
        if lay is None:
            lay = self.m_clay if self.m_clay in lays else (lays[0] if lays else "")
        if not lay or lay not in lays:
            self.m_hlay = ""
            self.m_hov = None
            self.m_hfrm = []
            self.m_hasg = []
            return False
        ov, farms, _ncol = read_lay(lay_path(lay))
        if self.m_clay == lay and self.m_casg and self.combo_cache(self.m_casg) is not None:
            assigns = list(self.m_casg)
        else:
            assigns = self.next_asg(slot_n(ov, farms))
        if not assigns or self.combo_cache(assigns) is None:
            assigns = []
        self.m_hlay = lay
        self.m_hov = ov
        self.m_hfrm = farms
        self.m_hasg = assigns
        self.m_hlv.set(lay)
        return True

    def on_hedge_lay (self, _e=None):
        self.pick_hedge(save_name(self.m_hlv.get()))
        self.redraw()

    def draw_hedge (self):
        if self.m_hov is None and not self.pick_hedge():
            img = blank_tile(True)
            self.show(self.m_can_hdg, img, "hdg")
            self.m_zl_hdg.config(text="Need a layout")
            return
        farm = None
        lift = 0
        if int(self.m_hfarm.get()) and self.m_hasg:
            cache = self.combo_cache(self.m_hasg)
            if cache is not None:
                farm = paint_combo(self.m_hov, self.m_hfrm, self.m_hasg, cache, True, *self.tile_fx())
                lift = min(ZL_MAX, max(cache[name][0]["zl"] for name in self.m_hasg))
        rad, gap, pct = int(self.m_hrad.get()), int(self.m_hgap.get()), int(self.m_hpct.get())
        seed = abs(hash((self.m_hlay, rad, gap, pct))) % (2 ** 31)
        img = paint_hedge(self.m_hov, farm, rad, gap, seed, lift, pct)
        img = paint_front(img, rad, gap, hedge_seed("preview", "front", 0, "front", rad, gap, 100), lift)
        self.show(self.m_can_hdg, img, "hdg")
        self.m_zl_hdg.config(text=self.zoom_txt(self.m_zp))

    def on_brd_del (self):
        name = save_name(self.m_brv.get() or self.m_brdn)
        path = brd_path(name)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete board %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_brdn == name:
            self.m_brdn = ""
        self.m_brv.set("")
        self.m_brdcb.config(values=list_brds())

    def show (self, can, arr, key):
        pct = 400 if key == "fld" else (self.m_bz if key == "brd" else self.m_zp)
        im = zoom_im(arr, pct)
        self.m_ph[key] = ImageTk.PhotoImage(im)
        can.delete("all")
        can.create_image(12, 12, image=self.m_ph[key], anchor=tk.NW)
        can.config(scrollregion=(0, 0, im.size[0] + 24, im.size[1] + 24))

    def redraw (self):
        tab = self.m_nb.index(self.m_nb.select())
        if tab == 0:
            prm = self.prm()
            tex = self.tex_of(self.m_tv.get())
            self.show(self.m_fc, paint_single(prm, tex, True, self.mix_tex()), "fld")
            self.draw_chip()
        elif tab == 1:
            self.draw_layout()
        elif tab == 2:
            self.draw_tile()
            self.m_zl_one.config(text=self.zoom_txt(self.m_zp))
        elif tab == 3:
            self.draw_board()
        else:
            self.draw_hedge()
        self.sync_size()

    def lay_xy (self, x, y):
        return LAY_PAD + x * LAY_ZOOM, LAY_PAD + y * LAY_ZOOM

    def lay_hit (self, ev):
        x = (self.m_lc.canvasx(ev.x) - LAY_PAD) / float(LAY_ZOOM)
        y = (self.m_lc.canvasy(ev.y) - LAY_PAD) / float(LAY_ZOOM)
        return sub_hit(x, y)

    def hold_off (self):
        self.m_hold = False

    def sync_size (self):
        self.m_hold = True
        if 0 <= self.m_sel < len(self.m_farms):
            farm = self.m_farms[self.m_sel]
            mw = farm_max_w(self.m_ov, self.m_sel, farm["si"], farm["sj"], farm["h"])
            mh = farm_max_h(self.m_ov, self.m_sel, farm["si"], farm["sj"], farm["w"])
            self.m_ws.config(to=max(1, mw))
            self.m_hs.config(to=max(1, mh))
            self.m_wv.set(min(farm["w"], mw))
            self.m_hv.set(min(farm["h"], mh))
        else:
            self.m_ws.config(to=N_SUB)
            self.m_hs.config(to=N_SUB)
            self.m_wv.set(1)
            self.m_hv.set(1)
        self.m_root.after_idle(self.hold_off)

    def draw_layout (self):
        can = self.m_lc
        can.delete("all")
        for si in range(N_SUB):
            for sj in range(N_SUB):
                pts = []
                for x, y in sub_poly(si, sj):
                    pts += list(self.lay_xy(x, y))
                k = int(self.m_ov[si, sj])
                rgb = BASE_RGB if k < 0 else FARM_RGB[self.m_farms[k]["col"]]
                fill = "#%02x%02x%02x" % rgb
                edge = "#ffffff" if k == self.m_sel and k >= 0 else "#2a2a2a"
                can.create_polygon(pts, fill=fill, outline=edge, width=1)
        top = self.lay_xy(*sub_xy(0, 0))
        right = self.lay_xy(*sub_xy(N_SUB, 0))
        bot = self.lay_xy(*sub_xy(N_SUB, N_SUB))
        left = self.lay_xy(*sub_xy(0, N_SUB))
        can.create_polygon(top + right + bot + left, fill="", outline="#000000", width=2)
        can.config(scrollregion=(0, 0, TILE_W * LAY_ZOOM + LAY_PAD * 2, TILE_H * LAY_ZOOM + LAY_PAD * 2))

    def on_lay_left (self, ev):
        hit = self.lay_hit(ev)
        if hit is None:
            return
        si, sj = hit
        k = int(self.m_ov[si, sj])
        if k >= 0:
            self.m_sel = k
            self.sync_size()
            self.draw_layout()
            return
        self.m_farms.append({"si": si, "sj": sj, "w": 1, "h": 1, "col": self.m_ncol % len(FARM_RGB)})
        self.m_ov[si, sj] = len(self.m_farms) - 1
        self.m_ncol += 1
        self.m_sel = len(self.m_farms) - 1
        self.sync_size()
        self.draw_layout()

    def on_lay_right (self, ev):
        hit = self.lay_hit(ev)
        if hit is None:
            return
        k = int(self.m_ov[hit[0], hit[1]])
        if k < 0:
            return
        if 0 <= self.m_sel < len(self.m_farms) and k != self.m_sel:
            if not messagebox.askyesno("Merge", "Merge this field into the selected field?", parent=self.m_root):
                return
            self.m_sel = farm_merge(self.m_ov, self.m_farms, self.m_sel, k)
            self.sync_size()
            self.draw_layout()
            return
        farm_drop(self.m_ov, self.m_farms, k)
        if self.m_sel == k:
            self.m_sel = -1
        elif self.m_sel > k:
            self.m_sel -= 1
        self.sync_size()
        self.draw_layout()

    def on_size (self, _e=None):
        if self.m_hold:
            return
        if not (0 <= self.m_sel < len(self.m_farms)):
            self.sync_size()
            return
        farm = self.m_farms[self.m_sel]
        w = int(self.m_wv.get())
        h = int(self.m_hv.get())
        mw = farm_max_w(self.m_ov, self.m_sel, farm["si"], farm["sj"], farm["h"])
        mh = farm_max_h(self.m_ov, self.m_sel, farm["si"], farm["sj"], farm["w"])
        if w != farm["w"]:
            w = max(1, min(w, mw))
            h = farm["h"]
        elif h != farm["h"]:
            h = max(1, min(h, mh))
            w = farm["w"]
        if farm_rect_ok(self.m_ov, self.m_sel, farm["si"], farm["sj"], w, h):
            farm_resize(self.m_ov, farm, self.m_sel, w, h)
        self.sync_size()
        self.draw_layout()

    def on_lay_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Layout name", initialvalue=self.m_layn or "layout1", parent=self.m_root))
        if not name:
            return
        write_lay(lay_path(name), self.m_ov, self.m_farms, self.m_ncol)
        self.m_layn = name
        self.m_lfv.set(name)
        self.m_lfd.config(values=list_lays())

    def on_lay_load (self, _e=None):
        name = save_name(self.m_lfv.get())
        path = lay_path(name)
        if not name or not os.path.isfile(path):
            return
        ov, farms, ncol = read_lay(path)
        self.m_ov = ov
        self.m_farms = farms
        self.m_ncol = ncol
        self.m_sel = 0 if farms else -1
        self.m_layn = name
        self.sync_size()
        self.draw_layout()

    def on_lay_del (self):
        name = save_name(self.m_lfv.get() or self.m_layn)
        path = lay_path(name)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete layout %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_layn == name:
            self.m_layn = ""
        self.m_lfv.set("")
        self.m_lfd.config(values=list_lays())

    def draw_swatches (self):
        for child in self.m_sw.winfo_children():
            child.destroy()
        for name, rgb in col_set(self.m_kindc.get()):
            btn = tk.Button(self.m_sw, text="", width=2, bg=hex_of(rgb), activebackground=hex_of(rgb),
                            command=lambda c=rgb: self.on_swatch(c))
            btn.pack(side=tk.LEFT, padx=1)

    def draw_chip (self):
        self.m_chip.config(bg=hex_of(self.m_rgb))

    def draw_wheel (self):
        rgba = wheel_rgba(WHEEL_N, self.m_kindc.get())
        self.m_wph = ImageTk.PhotoImage(Image.fromarray(rgba, "RGBA"))
        self.m_wc.delete("all")
        self.m_wc.create_image(0, 0, image=self.m_wph, anchor=tk.NW)
        x, y = wheel_xy(self.m_rgb, WHEEL_N, self.m_kindc.get())
        self.m_dot = self.m_wc.create_oval(x - 6, y - 6, x + 6, y + 6, outline="white", width=2)
        self.draw_chip()

    def on_wheel (self, ev):
        self.m_rgb = wheel_pick(ev.x, ev.y, WHEEL_N, self.m_kindc.get())
        self.draw_wheel()
        self.redraw()

    def on_swatch (self, rgb):
        self.m_rgb = tuple(int(c) for c in rgb)
        self.draw_wheel()
        self.redraw()

    def fld_now (self):
        p = self.prm()
        return {
            "tex": self.m_tv.get(), "mix": self.m_mxv.get(), "mixp": p["mixp"], "kindc": COL_TXT[p["kindc"]],
            "rgb": "%d,%d,%d" % p["rgb"], "con": p["con"], "scl": p["scl"], "zl": p["zl"], "dk": p["dk"]}

    def apply_fld (self, d):
        if d.get("tex") in self.m_tex:
            self.m_tv.set(d["tex"])
        if d.get("mix") in self.m_tex or d.get("mix") == "None":
            self.m_mxv.set(d["mix"])
        elif "mix" not in d:
            self.m_mxv.set("None")
        if d.get("kindc") in COL_TXT:
            self.m_kindc.set(COL_TXT.index(d["kindc"]))
            self.m_ccv.set(d["kindc"])
        if "rgb" in d:
            parts = [int(x) for x in d["rgb"].split(",") if x != ""]
            if len(parts) == 3:
                self.m_rgb = tuple(max(0, min(255, v)) for v in parts)
        for key, var in (("con", self.m_con), ("scl", self.m_scl), ("zl", self.m_zl), ("dk", self.m_dk), ("mixp", self.m_mxp)):
            if key in d:
                var.set(int(d[key]))
        self.m_scl.set(max(10, int(self.m_scl.get())))
        self.m_zl.set(min(ZL_MAX, max(0, int(self.m_zl.get()))))
        self.m_mxp.set(max(0, min(100, int(self.m_mxp.get()))))
        self.draw_wheel()
        self.draw_swatches()
        self.on_mix()
        self.redraw()

    def on_fld_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Field name", initialvalue=self.m_fldn or "field1", parent=self.m_root))
        if not name:
            return
        write_fld(fld_path(name), self.fld_now())
        self.m_fldn = name
        self.m_ffv.set(name)
        self.m_ffd.config(values=list_flds())

    def on_fld_load (self, _e=None):
        name = save_name(self.m_ffv.get())
        path = fld_path(name)
        if not name or not os.path.isfile(path):
            return
        self.m_fldn = name
        self.apply_fld(read_cfg(path))

    def on_fld_del (self):
        name = save_name(self.m_ffv.get() or self.m_fldn)
        path = fld_path(name)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete field %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_fldn == name:
            self.m_fldn = ""
        self.m_ffv.set("")
        self.m_ffd.config(values=list_flds())

    def load_off (self):
        path = use_path()
        if not os.path.isfile(path):
            self.m_off = set()
            return
        try:
            d = read_cfg(path)
        except Exception:
            self.m_off = set()
            return
        self.m_off = set(x for x in d.get("off", "").split(",") if x)
        self.m_loff = set(x for x in d.get("loff", "").split(",") if x)
        self.m_hoff = set(x for x in d.get("hoff", "").split(",") if x)
        self.m_shtn = save_name(d.get("sht", ""))
        self.m_hshtn = save_name(d.get("hsht", ""))
        try:
            self.m_bsv = 1 if int(d.get("bsht", "0")) else 0
        except Exception:
            self.m_bsv = 0
        try:
            self.m_bhv = 1 if int(d.get("bhdg", "0")) else 0
        except Exception:
            self.m_bhv = 0

    def save_off (self):
        os.makedirs(cfg_dir(), exist_ok=True)
        with open(use_path(), "w", encoding="utf-8") as f:
            f.write("off==%s\n" % ",".join(sorted(self.m_off)))
            f.write("loff==%s\n" % ",".join(sorted(self.m_loff)))
            f.write("hoff==%s\n" % ",".join(sorted(self.m_hoff)))
            f.write("sht==%s\n" % self.m_shtn)
            f.write("hsht==%s\n" % self.m_hshtn)
            f.write("bsht==%d\n" % int(self.m_bsht.get()))
            f.write("bhdg==%d\n" % int(self.m_bhdg.get()))

    def live_flds (self):
        return [n for n in list_flds() if n not in self.m_off]

    def live_lays (self):
        return [n for n in list_lays() if n not in self.m_loff]

    def live_hdgs (self):
        return [n for n in list_cfgs() if n not in self.m_hoff]

    def reload_flds (self):
        self.m_fch = {}
        names = set(list_flds())
        self.m_off = set(n for n in self.m_off if n in names)
        live = self.live_flds()
        if self.m_casg and any(n not in live for n in self.m_casg):
            self.m_cov = None
            self.m_casg = []
        if self.m_fwin is not None:
            try:
                if self.m_fwin.winfo_exists():
                    self.fill_fields()
            except tk.TclError:
                self.m_fwin = None

    def reload_lays (self):
        names = set(list_lays())
        self.m_loff = set(n for n in self.m_loff if n in names)
        if self.m_clay and self.m_clay not in self.live_lays():
            self.m_cov = None
            self.m_casg = []
        if self.m_lwin is not None:
            try:
                if self.m_lwin.winfo_exists():
                    self.fill_lays()
            except tk.TclError:
                self.m_lwin = None

    def reload_hdgs (self):
        names = set(list_cfgs())
        self.m_hoff = set(n for n in self.m_hoff if n in names)
        if self.m_hwin is not None:
            try:
                if self.m_hwin.winfo_exists():
                    self.fill_hdgs()
            except tk.TclError:
                self.m_hwin = None

    def fld_cache (self, name):
        if name in self.m_fch:
            return self.m_fch[name]
        path = fld_path(name)
        if not os.path.isfile(path):
            return None
        prm = fld_prm(read_cfg(path))
        tex = self.tex_of(prm["tex"]) if prm["tex"] in self.m_tex else load_rgb("")
        mix = self.tex_of(prm["mix"]) if prm.get("mix") in self.m_tex else None
        self.m_fch[name] = (prm, to_gray(tex), mix)
        return self.m_fch[name]

    def combo_cache (self, assigns):
        cache = {}
        for name in assigns:
            got = self.fld_cache(name)
            if got is None:
                return None
            cache[name] = got
        return cache

    def next_asg (self, nslot):
        names = self.live_flds()
        if not names or nslot < 1:
            return []
        if self.m_mode == 0:
            return [random.choice(names) for _ in range(nslot)]
        out = []
        for _ in range(nslot):
            if self.m_di >= len(self.m_deck) or any(n not in names for n in self.m_deck):
                self.m_deck = names[:]
                random.shuffle(self.m_deck)
                self.m_di = 0
            out.append(self.m_deck[self.m_di])
            self.m_di += 1
        return out

    def make_combo (self):
        lays = self.live_lays()
        flds = self.live_flds()
        if not lays or not flds:
            return False
        lay = random.choice(lays)
        ov, farms, _ncol = read_lay(lay_path(lay))
        assigns = self.next_asg(slot_n(ov, farms))
        if not assigns or self.combo_cache(assigns) is None:
            return False
        self.m_clay = lay
        self.m_casg = assigns
        self.m_cov = ov
        self.m_cfrm = farms
        return True

    def draw_tile (self):
        if self.m_cov is None or not self.m_casg:
            if not self.make_combo():
                blank = blank_tile(True)
                self.show(self.m_can_one, blank, "one")
                self.m_tlb.config(text="Need a layout and a field")
                return
        cache = self.combo_cache(self.m_casg)
        if cache is None:
            self.m_tlb.config(text="Missing field")
            return
        img = paint_combo(self.m_cov, self.m_cfrm, self.m_casg, cache, True, *self.tile_fx())
        self.show(self.m_can_one, img, "one")
        self.m_tlb.config(text="%s  %s" % (self.m_clay, " ".join(self.m_casg)))

    def on_rand (self):
        self.make_combo()
        self.draw_tile()

    def on_mode (self):
        self.m_mode = 1 - self.m_mode
        self.m_mdb.config(text=MODE_TXT[self.m_mode])
        self.m_deck = []
        self.m_di = 0

    def gen_now (self):
        return {
            "off": ",".join(sorted(self.m_off)), "loff": ",".join(sorted(self.m_loff)),
            "hoff": ",".join(sorted(self.m_hoff)), "mode": MODE_TXT[self.m_mode],
            "aa": str(int(self.m_taa.get())), "smooth": str(int(self.m_tsm.get())),
            "brush": str(int(self.m_tbr.get())), "rows": str(int(self.m_trw.get())),
            "rper": str(int(self.m_rper.get())), "rshd": str(int(self.m_rshd.get()))}

    def write_gen (self, root, name=""):
        d = self.gen_now()
        keys = ["off", "loff", "hoff", "mode", "aa", "smooth", "brush", "rows", "rper", "rshd"]
        if row_sht(name):
            d["rows"] = "1"
            d["period"] = str(ROW_RPER)
            d["shade"] = str(ROW_RSHD)
            d["rper"] = d["period"]
            d["rshd"] = d["shade"]
            keys.extend(["period", "shade"])
        os.makedirs(sht_dir(), exist_ok=True)
        with open(sht_path(name), "w", encoding="utf-8") as f:
            for k in keys:
                f.write("%s==%s\n" % (k, d[k]))

    def gen_from_sheet (self, name):
        root = sheet_root(name)
        path = sht_path(name)
        if not os.path.isfile(path):
            path = os.path.join(root, "gen.cfg")
        if os.path.isfile(path):
            d = read_cfg(path)
            if row_sht(name):
                d["rows"] = d.get("rows", "1")
                d["period"] = d.get("period", str(ROW_RPER))
                d["shade"] = d.get("shade", str(ROW_RSHD))
            return d
        flds, lays = set(), set()
        cfgp = os.path.join(root, "sheets.cfg")
        if os.path.isfile(cfgp):
            d = read_cfg(cfgp)
            n = int(d.get("sheet", "0"))
            for i in range(n):
                raw = d.get(str(i), "")
                if ":" not in raw:
                    continue
                lay, rest = raw.split(":", 1)
                if lay:
                    lays.add(lay)
                flds.update(x for x in rest.split(",") if x)
        onep = os.path.join(root, "farm_one.cfg")
        if os.path.isfile(onep):
            d = read_cfg(onep)
            n = int(d.get("sheet", "0"))
            for i in range(n):
                raw = d.get(str(i), "")
                fld = raw.split(":", 1)[0]
                if fld:
                    flds.add(fld)
        hdgs = set(list_hshts(name))
        d = {
            "off": ",".join(n for n in list_flds() if n not in flds),
            "loff": ",".join(n for n in list_lays() if n not in lays),
            "hoff": ",".join(n for n in list_cfgs() if n not in hdgs)}
        if row_sht(name):
            d["rows"] = "1"
            d["period"] = str(ROW_RPER)
            d["shade"] = str(ROW_RSHD)
            scfg = os.path.join(root, "sheets.cfg")
            if os.path.isfile(scfg):
                sd = read_cfg(scfg)
                if "period" in sd:
                    d["period"] = sd["period"]
                if "shade" in sd:
                    d["shade"] = sd["shade"]
        return d

    def apply_gen (self, d):
        if "off" in d:
            self.m_off = set(x for x in d["off"].split(",") if x)
        if "loff" in d:
            self.m_loff = set(x for x in d["loff"].split(",") if x)
        if "hoff" in d:
            self.m_hoff = set(x for x in d["hoff"].split(",") if x)
        if d.get("mode") in MODE_TXT:
            self.m_mode = MODE_TXT.index(d["mode"])
            self.m_mdb.config(text=MODE_TXT[self.m_mode])
        if "aa" in d:
            self.m_taa.set(1 if int(d["aa"]) else 0)
        if "smooth" in d:
            self.m_tsm.set(1 if int(d["smooth"]) else 0)
        if "brush" in d:
            self.m_tbr.set(max(1, min(4, int(d["brush"]))))
        if "rows" in d:
            self.m_trw.set(1 if int(d["rows"]) else 0)
        if "period" in d:
            self.m_rper.set(max(3, min(16, int(d["period"]))))
        elif "rper" in d:
            self.m_rper.set(max(3, min(16, int(d["rper"]))))
        if "shade" in d:
            self.m_rshd.set(max(0, min(40, int(d["shade"]))))
        elif "rshd" in d:
            self.m_rshd.set(max(0, min(40, int(d["rshd"]))))
        self.m_deck = []
        self.m_di = 0
        self.save_off()
        self.reload_flds()
        self.reload_lays()
        self.reload_hdgs()
        self.on_rows()

    def on_sht_load (self, _e=None):
        name = save_name(self.m_shv.get())
        if not name or name not in list_sheets():
            return
        self.apply_gen(self.gen_from_sheet(name))
        got = read_sheet(name)
        if got is not None:
            _cells, recs, _cw, _ch = got
            if recs and recs[0][0] in list_lays() and recs[0][1] and self.combo_cache(recs[0][1]) is not None:
                ov, farms, _ncol = read_lay(lay_path(recs[0][0]))
                self.m_clay = recs[0][0]
                self.m_casg = list(recs[0][1])
                self.m_cov = ov
                self.m_cfrm = farms
        self.m_shtn = name
        self.draw_tile()
        self.m_tlb.config(text="Loaded %s" % name)

    def on_sheet (self):
        name = save_name(simpledialog.askstring("Sheet", "Sheet name", initialvalue="farm1", parent=self.m_root))
        if not name:
            return
        win, txt = self.prog_open("Sheet")
        fx = list(self.tile_fx())
        if row_sht(name):
            fx[3], fx[4], fx[5] = 1, ROW_RPER, ROW_RSHD
        cells, recs, ovs, zls = [], [], [], []
        for i in range(SHEET_N):
            self.prog_add(win, txt, "Farm %d/%d" % (i + 1, SHEET_N))
            if not self.make_combo():
                self.prog_add(win, txt, "Need a layout and a field")
                messagebox.showerror("Sheet", "Need a layout and a field", parent=self.m_root)
                return
            cache = self.combo_cache(self.m_casg)
            cells.append(combo_rgba(self.m_cov, self.m_cfrm, self.m_casg, cache, True, *fx))
            recs.append((self.m_clay, list(self.m_casg)))
            ovs.append(self.m_cov.copy())
            zls.append(min(ZL_MAX, max(cache[n][0]["zl"] for n in self.m_casg)))
            self.prog_add(win, txt, "  %s" % self.m_clay)
        root = sheet_root(name)
        os.makedirs(root, exist_ok=True)
        sheet = pack_sheet(cells)
        Image.fromarray(sheet, "RGBA" if sheet.shape[2] == 4 else "RGB").save(os.path.join(root, "farm.png"))
        ch, cw = cells[0].shape[0], cells[0].shape[1]
        with open(os.path.join(root, "sheets.cfg"), "w", encoding="utf-8") as f:
            f.write("sheet==%d\ncell_w==%d\ncell_h==%d\nmargin==%d\n" % (SHEET_N, cw, ch, TILE_M))
            if row_sht(name):
                f.write("period==%d\nshade==%d\n" % (ROW_RPER, ROW_RSHD))
            for i, (lay, asg) in enumerate(recs):
                f.write("%d==%s:%s\n" % (i, lay, ",".join(asg)))
        self.prog_add(win, txt, "Wrote farm.png")
        for cfg in self.live_hdgs():
            if not self.write_hdg(win, txt, name, root, cfg, recs, ovs, zls, cw, ch):
                return
        if not self.write_one(win, txt, name, root):
            return
        self.write_gen(root, name)
        self.m_shd.config(values=list_sheets())
        self.m_shv.set(name)
        self.draw_tile()
        self.m_tlb.config(text="Wrote %s" % root)
        self.prog_add(win, txt, "Done")

    def write_hdg (self, win, txt, name, root, cfg, recs, ovs, zls, cw, ch):
        d = read_cfg(cfg_path(cfg))
        rad = max(1, min(16, int(d.get("hrad", BUSH_R))))
        gap = max(1, min(24, int(d.get("hgap", BUSH_GAP))))
        pct = max(0, min(100, int(d.get("hpct", BUSH_PCT))))
        self.prog_add(win, txt, "Hedge %s  r%d  g%d  %d%%" % (cfg, rad, gap, pct))
        cells = []
        for i, (lay, asg) in enumerate(recs):
            self.prog_add(win, txt, "  %d/%d  %s" % (i + 1, len(recs), lay or "?"))
            if ovs[i] is None or not lay:
                self.prog_add(win, txt, "Missing layout")
                messagebox.showerror("Sheet", "Need a layout", parent=self.m_root)
                return False
            seed = hedge_seed(name, cfg, i, lay, rad, gap, pct)
            img = hedge_rgba(ovs[i], rad, gap, seed, zls[i], pct)
            if img.shape[0] != ch or img.shape[1] != cw:
                self.prog_add(win, txt, "Size mismatch")
                messagebox.showerror("Sheet", "Hedge cell size does not match the farm sheet", parent=self.m_root)
                return False
            cells.append(img)
        sheet_im = pack_sheet(cells)
        Image.fromarray(sheet_im, "RGBA").save(os.path.join(root, "hedge_%s.png" % cfg))
        with open(os.path.join(root, "hedge_%s.cfg" % cfg), "w", encoding="utf-8") as f:
            f.write("sheet==%d\ncell_w==%d\ncell_h==%d\nmargin==%d\n" % (len(recs), cw, ch, TILE_M))
            f.write("cfg==%s\nhrad==%d\nhgap==%d\nhpct==%d\n" % (cfg, rad, gap, pct))
            for i, (lay, asg) in enumerate(recs):
                f.write("%d==%s:%s\n" % (i, lay, ",".join(asg)))
        self.prog_add(win, txt, "Wrote hedge_%s.png" % cfg)
        seed = hedge_seed(name, cfg, 0, "front", rad, gap, 100)
        Image.fromarray(front_rgba(0, rad, gap, seed, 0, True), "RGBA").save(os.path.join(root, "hedge_%s_fl.png" % cfg))
        Image.fromarray(front_rgba(1, rad, gap, seed + 1, 0, True), "RGBA").save(os.path.join(root, "hedge_%s_fr.png" % cfg))
        self.prog_add(win, txt, "Wrote hedge_%s_fl.png and hedge_%s_fr.png" % (cfg, cfg))
        return True

    def write_one (self, win, txt, name, root):
        flds = self.live_flds()
        hdgs = self.live_hdgs()
        if not flds:
            self.prog_add(win, txt, "Need a field")
            messagebox.showerror("Sheet", "Need a field", parent=self.m_root)
            return False
        ov, _farms = one_lay()
        aa, smooth, brush, _rows, rper, rshd = self.tile_fx()
        if row_sht(name):
            rper, rshd = ROW_RPER, ROW_RSHD
        cells, recs, zls = [], [], []
        n = len(flds) * len(TILL_TXT)
        ix = 0
        for fld in flds:
            cache = self.combo_cache([fld])
            if cache is None:
                self.prog_add(win, txt, "Missing field")
                messagebox.showerror("Sheet", "Missing field", parent=self.m_root)
                return False
            zl = min(ZL_MAX, max(0, int(cache[fld][0]["zl"])))
            for till, lab in enumerate(TILL_TXT):
                ix += 1
                self.prog_add(win, txt, "One %d/%d  %s  %s" % (ix, n, fld, lab))
                cells.append(one_rgba(ov, fld, cache, True, till, aa, smooth, brush, rper, rshd))
                recs.append((fld, lab))
                zls.append(zl)
        sheet = pack_sheet(cells)
        Image.fromarray(sheet, "RGBA").save(os.path.join(root, "farm_one.png"))
        ch, cw = cells[0].shape[0], cells[0].shape[1]
        with open(os.path.join(root, "farm_one.cfg"), "w", encoding="utf-8") as f:
            f.write("sheet==%d\ncell_w==%d\ncell_h==%d\nmargin==%d\n" % (len(cells), cw, ch, TILE_M))
            if row_sht(name):
                f.write("period==%d\nshade==%d\n" % (ROW_RPER, ROW_RSHD))
            for i, (fld, lab) in enumerate(recs):
                f.write("%d==%s:%s\n" % (i, fld, lab))
        self.prog_add(win, txt, "Wrote farm_one.png")
        for cfg in hdgs:
            d = read_cfg(cfg_path(cfg))
            rad = max(1, min(16, int(d.get("hrad", BUSH_R))))
            gap = max(1, min(24, int(d.get("hgap", BUSH_GAP))))
            pct = max(0, min(100, int(d.get("hpct", BUSH_PCT))))
            self.prog_add(win, txt, "One hedge %s  r%d  g%d  %d%%" % (cfg, rad, gap, pct))
            hcells = []
            for i, (fld, lab) in enumerate(recs):
                seed = hedge_seed(name, cfg, i, "one", rad, gap, pct)
                img = one_hdg_rgba(rad, gap, seed, zls[i], pct)
                if img.shape[0] != ch or img.shape[1] != cw:
                    self.prog_add(win, txt, "Size mismatch")
                    messagebox.showerror("Sheet", "Hedge cell size does not match the farm sheet", parent=self.m_root)
                    return False
                hcells.append(img)
            him = pack_sheet(hcells)
            Image.fromarray(him, "RGBA").save(os.path.join(root, "hedge_%s_one.png" % cfg))
            with open(os.path.join(root, "hedge_%s_one.cfg" % cfg), "w", encoding="utf-8") as f:
                f.write("sheet==%d\ncell_w==%d\ncell_h==%d\nmargin==%d\n" % (len(recs), cw, ch, TILE_M))
                f.write("cfg==%s\nhrad==%d\nhgap==%d\nhpct==%d\n" % (cfg, rad, gap, pct))
                for i, (fld, lab) in enumerate(recs):
                    f.write("%d==%s:%s\n" % (i, fld, lab))
            self.prog_add(win, txt, "Wrote hedge_%s_one.png" % cfg)
        return True

    def prog_open (self, title):
        win = tk.Toplevel(self.m_root)
        win.title(title)
        win.resizable(False, False)
        txt = tk.Text(win, width=56, height=16, bg="#1a1a1a", fg="#eeeeee")
        txt.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        win.update()
        return win, txt

    def prog_add (self, win, txt, line):
        txt.insert(tk.END, line + "\n")
        txt.see(tk.END)
        win.update()

    def on_fields (self):
        if self.m_fwin is not None:
            try:
                if self.m_fwin.winfo_exists():
                    self.m_fwin.lift()
                    self.fill_fields()
                    return
            except tk.TclError:
                self.m_fwin = None
        win = tk.Toplevel(self.m_root)
        win.title("Fields")
        win.resizable(False, False)
        self.m_fwin = win
        self.m_fbox = tk.Frame(win)
        self.m_fbox.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.m_fch = {}
        self.fill_fields()
        win.protocol("WM_DELETE_WINDOW", self.on_fields_close)

    def on_fields_close (self):
        if self.m_fwin is not None:
            self.m_fwin.destroy()
        self.m_fwin = None

    def fill_fields (self):
        for child in self.m_fbox.winfo_children():
            child.destroy()
        self.m_fvar = {}
        self.m_fph = []
        for i, name in enumerate(list_flds()):
            var = tk.IntVar(value=0 if name in self.m_off else 1)
            row = tk.Frame(self.m_fbox)
            row.grid(row=i % 8, column=i // 8, sticky=tk.W, padx=6, pady=2)
            tk.Checkbutton(row, variable=var, command=lambda n=name: self.on_fuse(n)).pack(side=tk.LEFT)
            tk.Label(row, text=name, anchor=tk.W, width=16).pack(side=tk.LEFT, padx=4)
            img = self.field_sample(name)
            ph = ImageTk.PhotoImage(Image.fromarray(img, "RGB"))
            self.m_fph.append(ph)
            tk.Label(row, image=ph, bg="#1a1a1a").pack(side=tk.LEFT, padx=4)
            self.m_fvar[name] = var

    def field_sample (self, name):
        path = fld_path(name)
        if not os.path.isfile(path):
            return blank_tile(True)
        prm = fld_prm(read_cfg(path))
        tex = tex_rgb(self.m_tex[prm["tex"]]) if prm["tex"] in self.m_tex else load_rgb("")
        mix = tex_rgb(self.m_tex[prm["mix"]]) if prm.get("mix") in self.m_tex else None
        return paint_field_fast(prm, tex, mix)

    def on_lays (self):
        if self.m_lwin is not None:
            try:
                if self.m_lwin.winfo_exists():
                    self.m_lwin.lift()
                    self.fill_lays()
                    return
            except tk.TclError:
                self.m_lwin = None
        win = tk.Toplevel(self.m_root)
        win.title("Layouts")
        win.resizable(False, False)
        self.m_lwin = win
        self.m_lbox = tk.Frame(win)
        self.m_lbox.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.fill_lays()
        win.protocol("WM_DELETE_WINDOW", self.on_lays_close)

    def on_lays_close (self):
        if self.m_lwin is not None:
            self.m_lwin.destroy()
        self.m_lwin = None

    def fill_lays (self):
        for child in self.m_lbox.winfo_children():
            child.destroy()
        self.m_lvar = {}
        self.m_lph = []
        for i, name in enumerate(list_lays()):
            var = tk.IntVar(value=0 if name in self.m_loff else 1)
            row = tk.Frame(self.m_lbox)
            row.grid(row=i % 8, column=i // 8, sticky=tk.W, padx=6, pady=2)
            tk.Checkbutton(row, variable=var, command=lambda n=name: self.on_luse(n)).pack(side=tk.LEFT)
            tk.Label(row, text=name, anchor=tk.W, width=16).pack(side=tk.LEFT, padx=4)
            img = self.lay_sample(name)
            ph = ImageTk.PhotoImage(Image.fromarray(img, "RGB"))
            self.m_lph.append(ph)
            tk.Label(row, image=ph, bg="#1a1a1a").pack(side=tk.LEFT, padx=4)
            self.m_lvar[name] = var

    def lay_sample (self, name):
        path = lay_path(name)
        if not os.path.isfile(path):
            return blank_tile(True)
        ov, farms, _ncol = read_lay(path)
        return paint_lay_fast(ov, farms)

    def on_luse (self, name):
        if self.m_lvar[name].get():
            self.m_loff.discard(name)
        else:
            self.m_loff.add(name)
        self.save_off()
        if self.m_clay and self.m_clay not in self.live_lays():
            self.m_cov = None
            self.m_casg = []
            if self.m_nb.index(self.m_nb.select()) == 2:
                self.draw_tile()

    def on_hdgs (self):
        if self.m_hwin is not None:
            try:
                if self.m_hwin.winfo_exists():
                    self.m_hwin.lift()
                    self.fill_hdgs()
                    return
            except tk.TclError:
                self.m_hwin = None
        win = tk.Toplevel(self.m_root)
        win.title("Hedges")
        win.resizable(False, False)
        self.m_hwin = win
        self.m_hbox = tk.Frame(win)
        self.m_hbox.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.fill_hdgs()
        win.protocol("WM_DELETE_WINDOW", self.on_hdgs_close)

    def on_hdgs_close (self):
        if self.m_hwin is not None:
            self.m_hwin.destroy()
        self.m_hwin = None

    def fill_hdgs (self):
        for child in self.m_hbox.winfo_children():
            child.destroy()
        self.m_hvar = {}
        names = list_cfgs()
        if not names:
            tk.Label(self.m_hbox, text="No hedge configs", anchor=tk.W).pack(fill=tk.X, pady=2)
            return
        for name in names:
            var = tk.IntVar(value=0 if name in self.m_hoff else 1)
            row = tk.Frame(self.m_hbox)
            row.pack(fill=tk.X, pady=2)
            tk.Checkbutton(row, variable=var, command=lambda n=name: self.on_huse(n)).pack(side=tk.LEFT)
            tk.Label(row, text=name, anchor=tk.W, width=22).pack(side=tk.LEFT, padx=4)
            d = read_cfg(cfg_path(name))
            info = "r%s  g%s  %s%%" % (d.get("hrad", BUSH_R), d.get("hgap", BUSH_GAP), d.get("hpct", BUSH_PCT))
            tk.Label(row, text=info, anchor=tk.W).pack(side=tk.LEFT, padx=4)
            self.m_hvar[name] = var

    def on_huse (self, name):
        if self.m_hvar[name].get():
            self.m_hoff.discard(name)
        else:
            self.m_hoff.add(name)
        self.save_off()

    def on_fuse (self, name):
        if self.m_fvar[name].get():
            self.m_off.discard(name)
        else:
            self.m_off.add(name)
        self.save_off()
        self.m_deck = []
        self.m_di = 0
        if self.m_casg and any(n not in self.live_flds() for n in self.m_casg):
            self.m_cov = None
            self.m_casg = []
            if self.m_nb.index(self.m_nb.select()) == 2:
                self.draw_tile()

    def cfg_now (self):
        p = self.prm()
        d = self.fld_now()
        d["back"] = self.m_bv.get()
        d["kind"] = self.m_kind.get()
        d["zoom"] = self.m_zp
        d["con"] = p["con"]
        d["off"] = ",".join(sorted(self.m_off))
        d["aa"] = int(self.m_taa.get())
        d["smooth"] = int(self.m_tsm.get())
        d["brush"] = int(self.m_tbr.get())
        d["rows"] = int(self.m_trw.get())
        d["rper"] = int(self.m_rper.get())
        d["rshd"] = int(self.m_rshd.get())
        d["hlay"] = self.m_hlay
        d["hrad"] = int(self.m_hrad.get())
        d["hgap"] = int(self.m_hgap.get())
        d["hpct"] = int(self.m_hpct.get())
        d["hfarm"] = int(self.m_hfarm.get())
        return d

    def on_save (self):
        name = save_name(simpledialog.askstring("Save as", "Config name", initialvalue=self.m_cfg or "farm1"))
        if not name:
            return
        write_cfg(cfg_path(name), self.cfg_now())
        self.m_cfg = name
        self.m_cfv.set(name)
        self.m_cfd.config(values=list_cfgs())

    def on_load (self, _e=None):
        try:
            name = save_name(self.m_cfv.get())
            path = cfg_path(name)
            if not name or not os.path.isfile(path):
                return
            d = read_cfg(path)
            self.m_cfg = name
            if d.get("back") in self.m_tex:
                self.m_bv.set(d["back"])
            if "kind" in d:
                self.m_kind.set(int(d["kind"]))
            self.m_kv.set(KIND_TXT[self.m_kind.get()])
            if "zoom" in d and int(d["zoom"]) in ZOOM_PCT:
                self.m_zp = int(d["zoom"])
            if "off" in d:
                self.m_off = set(x for x in d["off"].split(",") if x)
                self.save_off()
            if "aa" in d:
                self.m_taa.set(1 if int(d["aa"]) else 0)
            if "smooth" in d:
                self.m_tsm.set(1 if int(d["smooth"]) else 0)
            if "brush" in d:
                self.m_tbr.set(max(1, min(4, int(d["brush"]))))
            if "rows" in d:
                self.m_trw.set(1 if int(d["rows"]) else 0)
            if "rper" in d:
                self.m_rper.set(max(3, min(16, int(d["rper"]))))
            if "rshd" in d:
                self.m_rshd.set(max(0, min(40, int(d["rshd"]))))
            self.on_rows()
            if "hrad" in d:
                self.m_hrad.set(max(1, min(16, int(d["hrad"]))))
            if "hgap" in d:
                self.m_hgap.set(max(1, min(24, int(d["hgap"]))))
            if "hpct" in d:
                self.m_hpct.set(max(0, min(100, int(d["hpct"]))))
            if "hfarm" in d:
                self.m_hfarm.set(1 if int(d["hfarm"]) else 0)
            if d.get("hlay") in list_lays():
                self.pick_hedge(d["hlay"])
            self.apply_fld(d)
        except Exception:
            return

    def run (self):
        self.m_root.mainloop()

def main ():
    FarmView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
