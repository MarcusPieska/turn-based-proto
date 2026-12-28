#================================================================================================================================#
#=> - River centre lines: generate, review, texture, bake mouth sprites, and toggle a 16x16 river board -
#================================================================================================================================#

import math
import os
import random
import sys
import tkinter as tk
from tkinter import ttk, simpledialog

import numpy as np
from PIL import Image, ImageTk

sys.dont_write_bytecode = True

RUN = 50
RISE = -25
DIST = math.hypot(RUN, RISE)
ZOOM = 6
PAD = 40
CAN_W = 780
CAN_H = 520
VX0, VY0, VX1, VY1 = -70, -70, 120, 45
TPAD = 16
TCAN_W = 900
TCAN_H = 560
N_TILE = 16
BX0, BY0 = -820, -45
BX1, BY1 = 820, 795
CFG_PRE = "raw-river-"
RAW_EXT = ".cfg"
CFG_EXT = ".rivercfg"
TEX_ROOT = "/home/w/Projects/img-content"
LINE = "#7fb8ff"
LINE_OFF = "#666666"
DIAM = "#888888"
DIAM_T = "#f0f0f0"
CENT = "#ffcc66"
RAD_MIN = 3
RAD_MAX = 16
N_BAND = 4
PAD_S = RAD_MAX + 2
CELL_W = RUN + 2 * PAD_S
CELL_H = 2 * abs(RISE) + 2 * PAD_S
OX, OY = PAD_S, PAD_S + abs(RISE)
MAG = (255, 0, 255, 255)
ZOOM_PCT = (100, 200, 300, 400, 500, 600, 800, 1000)
KIND_TXT = ("River", "Stream")
KIND_KEY = ("river", "stream")
KIND_DEF = (
    {"comp": 5, "rough": 0.5, "drama": 0.04, "width": 8, "rad": 8, "skip": [0, 0, 0, 0], "marg": 0},
    {"comp": 6, "rough": 0.9, "drama": 0.18, "width": 2, "rad": 4, "skip": [0, 0, 0, 0], "marg": 0})

def here ():
    return os.path.dirname(os.path.abspath(__file__))

def cfg_dir ():
    return os.path.join(here(), "cfgs")

def raw_name (n):
    return "%s%03d%s" % (CFG_PRE, n, RAW_EXT)

def raw_path (n):
    return os.path.join(here(), raw_name(n))

def list_raw ():
    out = []
    for fn in sorted(os.listdir(here())):
        if fn.startswith(CFG_PRE) and fn.endswith(RAW_EXT):
            mid = fn[len(CFG_PRE):-len(RAW_EXT)]
            if mid.isdigit():
                out.append(int(mid))
    return out

def next_id ():
    ids = list_raw()
    return (ids[-1] + 1) if ids else 1

def cfg_path (name):
    return os.path.join(cfg_dir(), name + CFG_EXT)

def list_cfgs ():
    os.makedirs(cfg_dir(), exist_ok=True)
    return [fn[:-len(CFG_EXT)] for fn in sorted(os.listdir(cfg_dir())) if fn.endswith(CFG_EXT)]

def latest_cfg ():
    names = list_cfgs()
    if not names:
        return ""
    return max(names, key=lambda n: os.path.getmtime(cfg_path(n)))

def sheet_root (name):
    return os.path.join(TEX_ROOT, "river", name)

def active_ids (kind):
    out = []
    for n in list_raw():
        rec = load_line(n)
        if rec["active"] and rec["kind"] == kind and len(rec["pts"]) >= 2:
            out.append(n)
    return out

def flip_pts (pts, fx, fy):
    out = []
    for x, y in pts:
        if fx:
            x = float(RUN) - x
        if fy:
            y = -y
        out.append((x, y))
    return out

def save_name (raw):
    name = (raw or "").strip().replace("/", "").replace("\\", "").strip()
    if name.endswith(CFG_EXT):
        name = name[:-len(CFG_EXT)]
    return "" if name in ("", ".", "..") else name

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
            "kind", "water", "beach", "back", "grid", "anchor", "zoom", "board_zoom", "line",
            "river_width", "river_rad", "river_skip", "river_mouth", "river_comp", "river_rough", "river_drama",
            "river_margin", "stream_width", "stream_rad", "stream_skip", "stream_mouth", "stream_comp", "stream_rough",
            "stream_drama", "stream_margin"):
            f.write("%s==%s\n" % (k, d[k]))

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

def tex_arr (im):
    if im is None:
        return np.full((1, 1, 3), 80, np.uint8)
    return np.asarray(im)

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

def make_line (comp, rough, drama, margin=0):
    p0, p1 = (0.0, 0.0), (float(RUN), float(RISE))
    pts = chaikin(midpoint(p0, p1, max(1, int(comp)), rough, drama), 2)
    pts[0], pts[-1] = p0, p1
    return quiet_ends(pts, margin)

def line_dist (pts):
    if len(pts) < 2:
        return 0.0
    return math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1])

def ends_ok (pts):
    if len(pts) < 2:
        return False
    return pts[0] == (0.0, 0.0) and pts[-1] == (float(RUN), float(RISE)) and abs(line_dist(pts) - DIST) < 1e-9

def kind_ix (key):
    key = (key or "river").lower()
    if key in KIND_KEY:
        return KIND_KEY.index(key)
    if key in ("river", "rivers"):
        return 0
    return 1 if key in ("stream", "streams") else 0

def save_line (n, pts, active=True, kind="river", width=8, comp=5, rough=0.5, drama=0.04):
    pts = list(pts)
    pts[0], pts[-1] = (0.0, 0.0), (float(RUN), float(RISE))
    with open(raw_path(n), "w", encoding="utf-8") as f:
        f.write("active==%s\n" % ("true" if active else "false"))
        f.write("kind==%s\n" % kind)
        f.write("width==%d\n" % int(width))
        f.write("run==%d\n" % RUN)
        f.write("rise==%d\n" % RISE)
        f.write("dist==%.6f\n" % DIST)
        f.write("comp==%d\n" % int(comp))
        f.write("rough==%.6f\n" % float(rough))
        f.write("drama==%.6f\n" % float(drama))
        f.write("n==%d\n" % len(pts))
        for x, y in pts:
            f.write("pt==%.6f %.6f\n" % (x, y))

def load_line (n):
    rec = {
        "active": True, "kind": "river", "width": 8, "comp": 5, "rough": 0.5, "drama": 0.04, "pts": []}
    with open(raw_path(n), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("active=="):
                rec["active"] = line.split("==", 1)[1] == "true"
            elif line.startswith("kind=="):
                rec["kind"] = KIND_KEY[kind_ix(line.split("==", 1)[1])]
            elif line.startswith("width=="):
                rec["width"] = int(float(line.split("==", 1)[1]))
            elif line.startswith("comp=="):
                rec["comp"] = int(float(line.split("==", 1)[1]))
            elif line.startswith("rough=="):
                rec["rough"] = float(line.split("==", 1)[1])
            elif line.startswith("drama=="):
                rec["drama"] = float(line.split("==", 1)[1])
            elif line.startswith("pt=="):
                x, y = line.split("==", 1)[1].split()
                rec["pts"].append((float(x), float(y)))
    if rec["pts"]:
        rec["pts"][0], rec["pts"][-1] = (0.0, 0.0), (float(RUN), float(RISE))
    if rec["width"] <= 0:
        rec["width"] = KIND_DEF[kind_ix(rec["kind"])]["width"]
    return rec

def set_active (n, active):
    rec = load_line(n)
    save_line(n, rec["pts"], active, rec["kind"], rec["width"], rec["comp"], rec["rough"], rec["drama"])

def active_pts (kind, fallback):
    out = []
    for n in list_raw():
        rec = load_line(n)
        if rec["active"] and rec["kind"] == kind and len(rec["pts"]) >= 2:
            out.append(rec["pts"])
    if out:
        return out
    for n in list_raw():
        rec = load_line(n)
        if rec["active"] and len(rec["pts"]) >= 2:
            out.append(rec["pts"])
    return out if out else ([fallback] if fallback else [])

def seg_dist (px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    span = dx * dx + dy * dy
    if span <= 0.0:
        return math.hypot(px - x0, py - y0)
    t = ((px - x0) * dx + (py - y0) * dy) / span
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))

def path_dist (px, py, pts):
    best = 1e9
    for i in range(len(pts) - 1):
        d = seg_dist(px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
        if d < best:
            best = d
    return best

def path_hit (px, py, pts):
    best, best_arc, arc = 1e9, 0.0, 0.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg = math.hypot(dx, dy)
        span = dx * dx + dy * dy
        if span <= 0.0:
            t, d = 0.0, math.hypot(px - x0, py - y0)
        else:
            t = ((px - x0) * dx + (py - y0) * dy) / span
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            d = math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
        if d < best:
            best, best_arc = d, arc + t * seg
        arc += seg
    return best, best_arc, arc

def parse_skip (text):
    out = [0, 0, 0, 0]
    if not text:
        return out
    parts = str(text).split(",")
    for i in range(min(N_BAND, len(parts))):
        try:
            out[i] = max(0, int(float(parts[i].strip())))
        except ValueError:
            out[i] = 0
    return out

def skip_txt (skips):
    return ",".join(str(max(0, int(v))) for v in skips)

def band_skip (skips, draw_r, rad):
    band = int(rad) - int(draw_r)
    if band < 0 or band >= N_BAND:
        return 0
    return max(0, int(skips[band]))

def seg_dist_np (px, py, a, b):
    x0, y0 = a
    x1, y1 = b
    dx, dy = x1 - x0, y1 - y0
    span = dx * dx + dy * dy
    if span <= 0.0:
        return np.hypot(px - x0, py - y0)
    t = np.clip(((px - x0) * dx + (py - y0) * dy) / span, 0.0, 1.0)
    return np.hypot(px - (x0 + t * dx), py - (y0 + t * dy))

def path_dist_np (px, py, pts):
    best = np.full(px.shape, 1e9)
    for i in range(len(pts) - 1):
        best = np.minimum(best, seg_dist_np(px, py, pts[i], pts[i + 1]))
    return best

def path_hit_np (px, py, pts):
    best = np.full(px.shape, 1e9)
    best_arc = np.zeros(px.shape)
    arc = 0.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg = math.hypot(dx, dy)
        span = dx * dx + dy * dy
        if span <= 0.0:
            t = np.zeros(px.shape)
            dist = np.hypot(px - x0, py - y0)
        else:
            t = np.clip(((px - x0) * dx + (py - y0) * dy) / span, 0.0, 1.0)
            dist = np.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
        closer = dist < best
        best = np.where(closer, dist, best)
        best_arc = np.where(closer, arc + t * seg, best_arc)
        arc += seg
    return best, best_arc, arc

def tex_at (im, x, y):
    if im is None:
        return (80, 80, 80)
    return im.getpixel((x % im.size[0], y % im.size[1]))

def mix_rgb (a, b):
    return ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2, (a[2] + b[2]) // 2)

def blend_rgb (src, dst, alpha):
    return (
        (src[0] * alpha + dst[0] * (255 - alpha) + 127) // 255,
        (src[1] * alpha + dst[1] * (255 - alpha) + 127) // 255,
        (src[2] * alpha + dst[2] * (255 - alpha) + 127) // 255)

def paint_view (pts, rad, water, beach, back, pct, skips=None, mouth=None):
    mw, mh = VX1 - VX0, VY1 - VY0
    rgb = [[tex_at(back, mx, my) for mx in range(VX0, VX1)] for my in range(VY0, VY1)]
    recs = (pts[0],) if mouth is not None else (pts[0], pts[-1])
    draw_recv(rgb, recs, rad, water, beach, VX0, VY0, VX1, VY1, False)
    draw_bands(rgb, pts, rad, skips or [0, 0, 0, 0], water, beach, VX0, VY0, VX1, VY1, False, mouth)
    im = Image.new("RGB", (mw, mh))
    im.putdata([rgb[y][x] for y in range(mh) for x in range(mw)])
    scale = max(1, int(pct) // 100)
    return im.resize((mw * scale, mh * scale), Image.NEAREST)

def tile_xy (r, c):
    return (c - r) * 50, (c + r) * 25

def aim_pts (pts, dx, dy, ox, oy):
    out = []
    for x, y in pts:
        if dx < 0:
            x = -x
        if dy > 0:
            y = -y
        out.append((x + ox, y + oy))
    return out

def hit_tile (px, py):
    best = None
    for r in range(N_TILE):
        for c in range(N_TILE):
            tx, ty = tile_xy(r, c)
            if abs(px - tx) / 50.0 + abs(py - ty) / 25.0 <= 1.0:
                if best is None or r + c > best[0] + best[1]:
                    best = (r, c)
    return best

def stamp_line (rgb, pts, rad, water, beach, skips=None):
    draw_bands(rgb, pts, rad, skips or [0, 0, 0, 0], water, beach, BX0, BY0, BX1, BY1, True)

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

def debug_circles (pts, rad, skips, mouth=None):
    rad = max(RAD_MIN, int(rad))
    samples, _total = densify_path(pts, 1.0)
    out = []
    recs = ((pts[0],) if mouth is not None else (pts[0], pts[-1])) if len(pts) >= 2 else ()
    for ri, (x, y) in enumerate(recs):
        for band in range(N_BAND):
            draw_r = rad - band
            if draw_r < 0:
                break
            out.append((x, y, draw_r, ri, len(recs), 1))
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        skip_a = band_skip(skips, draw_r, rad)
        skip_b = band_skip(mouth if mouth is not None else skips, draw_r, rad)
        n = len(samples)
        for i, (x, y, _arc) in enumerate(samples):
            if i < skip_a or i >= n - skip_b:
                continue
            out.append((x, y, draw_r, i, n, 0))
    return out

def tex_sample (src, x, y, arr):
    if arr:
        return tuple(int(v) for v in src[y % src.shape[0], x % src.shape[1]])
    return tex_at(src, x, y)

def put_pix (rgb, x, y, col, arr):
    if arr:
        rgb[y, x] = col
    else:
        rgb[y][x] = col

def get_pix (rgb, x, y, arr):
    if arr:
        return tuple(int(v) for v in rgb[y, x])
    return rgb[y][x]

def stamp_one (rgb, x, y, draw_r, band, water, beach, x0, y0, x1, y1, arr, cover):
    cx0 = max(x0, int(math.floor(x - draw_r - 1)))
    cy0 = max(y0, int(math.floor(y - draw_r - 1)))
    cx1 = min(x1 - 1, int(math.ceil(x + draw_r + 1)))
    cy1 = min(y1 - 1, int(math.ceil(y + draw_r + 1)))
    for my in range(cy0, cy1 + 1):
        for mx in range(cx0, cx1 + 1):
            if (mx, my) in cover or math.hypot(mx + 0.5 - x, my + 0.5 - y) > draw_r:
                continue
            cover.add((mx, my))
            beach_c = tex_sample(beach, mx, my, arr)
            water_c = tex_sample(water, mx, my, arr)
            ix, iy = mx - x0, my - y0
            dst = get_pix(rgb, ix, iy, arr)
            if band == 0:
                put_pix(rgb, ix, iy, blend_rgb(beach_c, dst, 128), arr)
            elif band == 1:
                put_pix(rgb, ix, iy, beach_c, arr)
            elif band == 2:
                put_pix(rgb, ix, iy, mix_rgb(beach_c, water_c), arr)
            else:
                put_pix(rgb, ix, iy, water_c, arr)

def draw_recv (rgb, recs, rad, water, beach, x0, y0, x1, y1, arr):
    rad = max(RAD_MIN, int(rad))
    for x, y in recs:
        for band in range(N_BAND):
            draw_r = rad - band
            if draw_r < 0:
                break
            stamp_one(rgb, x, y, draw_r, band, water, beach, x0, y0, x1, y1, arr, set())

def draw_bands (rgb, pts, rad, skips, water, beach, x0, y0, x1, y1, arr, mouth=None):
    if len(pts) < 2:
        return
    rad = max(RAD_MIN, int(rad))
    samples, _total = densify_path(pts, 1.0)
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        skip_a = band_skip(skips, draw_r, rad)
        skip_b = band_skip(mouth if mouth is not None else skips, draw_r, rad)
        n = len(samples)
        cover = set()
        for i, (x, y, _arc) in enumerate(samples):
            if i < skip_a or i >= n - skip_b:
                continue
            stamp_one(rgb, x, y, draw_r, band, water, beach, x0, y0, x1, y1, arr, cover)

def stamp_circle (rgb, x, y, draw_r, rad, water, beach, cover):
    band = max(0, min(N_BAND - 1, int(rad) - int(draw_r)))
    stamp_one(rgb, x, y, draw_r, band, water, beach, VX0, VY0, VX1, VY1, False, cover)

def paint_debug (pts, rad, skips, water, beach, back, pct, upto, mouth=None):
    mw, mh = VX1 - VX0, VY1 - VY0
    rgb = [[tex_at(back, mx, my) for mx in range(VX0, VX1)] for my in range(VY0, VY1)]
    rad = max(RAD_MIN, int(rad))
    circles = debug_circles(pts, rad, skips, mouth)
    drawn = max(0, min(int(upto), len(circles)))
    cover, cur_r, cur_k = set(), None, None
    for i in range(drawn):
        x, y, draw_r, _n, _c, kind = circles[i]
        if draw_r != cur_r or kind != cur_k:
            cover, cur_r, cur_k = set(), draw_r, kind
        stamp_circle(rgb, x, y, draw_r, rad, water, beach, cover)
    im = Image.new("RGB", (mw, mh))
    im.putdata([rgb[y][x] for y in range(mh) for x in range(mw)])
    scale = max(1, int(pct) // 100)
    return im.resize((mw * scale, mh * scale), Image.NEAREST), circles

def sheet_put (cell, mx, my, col, alpha):
    cx, cy = mx + OX, my + OY
    if 0 <= cx < cell.shape[1] and 0 <= cy < cell.shape[0]:
        cell[cy, cx] = (col[0], col[1], col[2], alpha)

def sheet_stamp (cell, x, y, draw_r, band, water, beach, cover):
    cx0 = int(math.floor(x - draw_r - 1))
    cy0 = int(math.floor(y - draw_r - 1))
    cx1 = int(math.ceil(x + draw_r + 1))
    cy1 = int(math.ceil(y + draw_r + 1))
    for my in range(cy0, cy1 + 1):
        for mx in range(cx0, cx1 + 1):
            if (mx, my) in cover or math.hypot(mx + 0.5 - x, my + 0.5 - y) > draw_r:
                continue
            cover.add((mx, my))
            beach_c = tex_at(beach, mx, my)
            water_c = tex_at(water, mx, my)
            if band == 0:
                sheet_put(cell, mx, my, beach_c, 128)
            elif band == 1:
                sheet_put(cell, mx, my, beach_c, 255)
            elif band == 2:
                sheet_put(cell, mx, my, mix_rgb(beach_c, water_c), 255)
            else:
                sheet_put(cell, mx, my, water_c, 255)

def sheet_recv (cell, recs, rad, water, beach):
    rad = max(RAD_MIN, int(rad))
    for x, y in recs:
        for band in range(N_BAND):
            draw_r = rad - band
            if draw_r < 0:
                break
            sheet_stamp(cell, x, y, draw_r, band, water, beach, set())

def sheet_bands (cell, pts, rad, skips, water, beach, mouth=None):
    if len(pts) < 2:
        return
    rad = max(RAD_MIN, int(rad))
    samples, _total = densify_path(pts, 1.0)
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        skip_a = band_skip(skips, draw_r, rad)
        skip_b = band_skip(mouth if mouth is not None else skips, draw_r, rad)
        n = len(samples)
        cover = set()
        for i, (x, y, _arc) in enumerate(samples):
            if i < skip_a or i >= n - skip_b:
                continue
            sheet_stamp(cell, x, y, draw_r, band, water, beach, cover)

def blank_cell (w, h):
    cell = np.empty((h, w, 4), np.uint8)
    cell[:, :] = MAG
    return cell

def make_seg (pts, rad, skips, water, beach, mouth=None):
    cell = blank_cell(CELL_W, CELL_H)
    sheet_bands(cell, pts, rad, skips, water, beach, mouth)
    return cell

def pick_mouth (ids):
    pool = list(ids)
    random.shuffle(pool)
    if not pool:
        return []
    while len(pool) < 4:
        pool.append(ids[len(pool) % len(ids)])
    return [(pool[0], 0), (pool[1], 1), (pool[2], 2), (pool[3], 3)]

def make_recv (rad, water, beach):
    rad = max(RAD_MIN, int(rad))
    side = 2 * rad + 5
    cell = blank_cell(side, side)
    cx = cy = rad + 2
    for band in range(N_BAND):
        draw_r = rad - band
        if draw_r < 0:
            break
        cover = set()
        for my in range(side):
            for mx in range(side):
                if math.hypot(mx + 0.5 - cx, my + 0.5 - cy) > draw_r:
                    continue
                beach_c = tex_at(beach, mx, my)
                water_c = tex_at(water, mx, my)
                if band == 0:
                    cell[my, mx] = (beach_c[0], beach_c[1], beach_c[2], 128)
                elif band == 1:
                    cell[my, mx] = (beach_c[0], beach_c[1], beach_c[2], 255)
                elif band == 2:
                    mix = mix_rgb(beach_c, water_c)
                    cell[my, mx] = (mix[0], mix[1], mix[2], 255)
                else:
                    cell[my, mx] = (water_c[0], water_c[1], water_c[2], 255)
    return cell

def bake_kind (root, kind, ids, rad, skips, water, beach, tex_w, tex_b):
    rows, cols = len(ids), 4
    sheet = blank_cell(cols * CELL_W, rows * CELL_H)
    inv = []
    for r, n in enumerate(ids):
        pts = load_line(n)["pts"]
        for flip in range(4):
            fx, fy = flip & 1, flip >> 1
            cell = make_seg(flip_pts(pts, fx, fy), rad, skips, water, beach)
            sheet[r * CELL_H:(r + 1) * CELL_H, flip * CELL_W:(flip + 1) * CELL_W] = cell
            a0, a1 = flip_pts(pts, fx, fy)[0], flip_pts(pts, fx, fy)[-1]
            inv.append((r, flip, n, flip, a0[0] + OX, a0[1] + OY, a1[0] + OX, a1[1] + OY))
    Image.fromarray(sheet, "RGBA").save(os.path.join(root, kind + ".png"))
    recv = make_recv(rad, water, beach)
    Image.fromarray(recv, "RGBA").save(os.path.join(root, kind + "_recv.png"))
    with open(os.path.join(root, kind + ".inv"), "w", encoding="utf-8") as f:
        f.write("# row col line flip start_x start_y end_x end_y\n")
        for row in inv:
            f.write("cell==%d %d %d %d %.3f %.3f %.3f %.3f\n" % row)
    return rows * cols

def bake_mouth (root, kind, picks, rad, skips, mouth, water, beach):
    sheet = blank_cell(4 * CELL_W, CELL_H)
    inv = []
    for col, (n, flip) in enumerate(picks):
        pts = flip_pts(load_line(n)["pts"], flip & 1, flip >> 1)
        cell = make_seg(pts, rad, skips, water, beach, mouth)
        sheet[0:CELL_H, col * CELL_W:(col + 1) * CELL_W] = cell
        inv.append((0, col, n, flip, pts[0][0] + OX, pts[0][1] + OY, pts[-1][0] + OX, pts[-1][1] + OY))
    Image.fromarray(sheet, "RGBA").save(os.path.join(root, kind + "_mouth.png"))
    with open(os.path.join(root, kind + "_mouth.inv"), "w", encoding="utf-8") as f:
        f.write("# row col line flip start_x start_y end_x end_y\n")
        for row in inv:
            f.write("cell==%d %d %d %d %.3f %.3f %.3f %.3f\n" % row)
    return len(picks)

def bake_sheets (name, kinds, water, beach, tex_w, tex_b):
    root = sheet_root(name)
    os.makedirs(root, exist_ok=True)
    done = []
    with open(os.path.join(root, "sheets.cfg"), "w", encoding="utf-8") as f:
        f.write("cell_w==%d\ncell_h==%d\n" % (CELL_W, CELL_H))
        f.write("water==%s\nbeach==%s\n" % (tex_w, tex_b))
        f.write("magenta==255,0,255\n")
        for kind, rad, skips, mouth, picks in kinds:
            ids = active_ids(kind)
            if not ids:
                continue
            n = bake_kind(root, kind, ids, rad, skips, water, beach, tex_w, tex_b)
            f.write("%s_rad==%d\n%s_skip==%s\n%s_n==%d\n%s_cells==%d\n" % (
                kind, rad, kind, skip_txt(skips), kind, len(ids), kind, n))
            done.append("%s %d" % (kind, n))
            if picks:
                m = bake_mouth(root, kind, picks, rad, skips, mouth, water, beach)
                f.write("%s_mouth==%s\n%s_mouth_n==%d\n%s_mouth_pick==%s\n" % (
                    kind, skip_txt(mouth), kind, m, kind,
                    ",".join("%d:%d" % (n, flip) for n, flip in picks)))
                done.append("%s mouth %d" % (kind, m))
    return root, done

def paint_board (fo, lines, rad, water, beach, back, pct, skips=None):
    mw, mh = BX1 - BX0, BY1 - BY0
    gy = np.arange(BY0, BY1)
    gx = np.arange(BX0, BX1)
    rgb = back[gy[:, None] % back.shape[0], gx[None, :] % back.shape[1]].copy()
    n = max(1, len(lines))
    jobs, recs, seen = [], [], set()
    for r in range(N_TILE):
        for c in range(N_TILE):
            if not fo[r][c]:
                continue
            ox, oy = tile_xy(r, c)
            for nr, nc, dx, dy in ((r - 1, c, 50, -25), (r, c + 1, 50, 25)):
                if nr < 0 or nc >= N_TILE or not fo[nr][nc]:
                    continue
                pts = aim_pts(lines[(r * 17 + c * 3 + nc) % n], dx, dy, ox, oy)
                jobs.append(pts)
                for p in (pts[0], pts[-1]):
                    key = (round(p[0], 6), round(p[1], 6))
                    if key not in seen:
                        seen.add(key)
                        recs.append(p)
    draw_recv(rgb, recs, rad, water, beach, BX0, BY0, BX1, BY1, True)
    for pts in jobs:
        stamp_line(rgb, pts, rad, water, beach, skips)
    im = Image.fromarray(rgb, "RGB")
    scale = max(1, int(pct) // 100)
    return im.resize((mw * scale, mh * scale), Image.NEAREST)

class RiverView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Rivers")
        self.m_pts = []
        self.m_kind = 0
        self.m_kp = []
        for src in KIND_DEF:
            item = dict(src)
            item["skip"] = list(src["skip"])
            item["mouth"] = list(src["skip"])
            self.m_kp.append(item)
        self.m_mouth = [[], []]
        self.m_used = dict(KIND_DEF[0])
        self.m_rev = None
        self.m_cfg = ""
        self.m_zp = 400
        self.m_bz = 100
        self.m_tph = None
        self.m_bph = None
        self.m_dph = None
        self.m_ds = 0
        self.m_dz = 400
        self.m_fo = [[0] * N_TILE for _ in range(N_TILE)]
        self.m_tex = {tex_lab(p): p for p in list_tex()}
        self.m_tl = sorted(self.m_tex)
        self.m_tim = {}
        self.m_comp = tk.IntVar(value=KIND_DEF[0]["comp"])
        self.m_rough = tk.DoubleVar(value=KIND_DEF[0]["rough"])
        self.m_drama = tk.DoubleVar(value=KIND_DEF[0]["drama"])
        self.m_marg = tk.IntVar(value=KIND_DEF[0]["marg"])
        self.m_rad = tk.IntVar(value=KIND_DEF[0]["rad"])
        self.m_skipw = None
        self.m_mouthw = None
        self.m_grid = tk.IntVar(value=1)
        self.m_anch = tk.IntVar(value=1)
        self.build_top()
        self.m_nb = ttk.Notebook(self.m_root)
        self.m_nb.pack(fill=tk.BOTH, expand=True)
        self.m_gen = tk.Frame(self.m_nb)
        self.m_rvw = tk.Frame(self.m_nb)
        self.m_texf = tk.Frame(self.m_nb)
        self.m_brd = tk.Frame(self.m_nb)
        self.m_dbg = tk.Frame(self.m_nb)
        self.m_nb.add(self.m_gen, text="Generate")
        self.m_nb.add(self.m_rvw, text="Review")
        self.m_nb.add(self.m_texf, text="Texture")
        self.m_nb.add(self.m_brd, text="Tiles")
        self.m_nb.add(self.m_dbg, text="Debug")
        self.build_gen()
        self.build_rev()
        self.build_tex()
        self.build_board()
        self.build_debug()
        self.m_nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.load_latest()
        self.on_gen()

    def build_top (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Kind").pack(side=tk.LEFT, padx=(2, 2))
        self.m_kv = tk.StringVar(value=KIND_TXT[0])
        self.m_kd = tk.OptionMenu(bar, self.m_kv, *KIND_TXT, command=self.on_kind)
        self.m_kd.config(bg="#9fd4ff", activebackground="#bfe4ff", highlightthickness=0, width=8)
        self.m_kd["menu"].config(bg="#9fd4ff", activebackground="#bfe4ff")
        self.m_kd.pack(side=tk.LEFT, padx=2)
        self.m_kl = tk.Label(bar, text="", anchor=tk.W)
        self.m_kl.pack(side=tk.LEFT, padx=8)
        tk.Button(
            bar, text="Sheet", width=8, bg="#ffb3b3", activebackground="#ffd0d0", command=self.on_sheet).pack(
            side=tk.LEFT, padx=6)
        tk.Button(bar, text="Save as", width=8, command=self.on_save).pack(side=tk.RIGHT, padx=2)
        self.m_cv = tk.StringVar(value="")
        self.m_cd = ttk.Combobox(bar, textvariable=self.m_cv, values=list_cfgs(), width=16, state="readonly")
        self.m_cd.pack(side=tk.RIGHT, padx=2)
        self.m_cd.bind("<Button-1>", lambda _e: self.m_cd.config(values=list_cfgs()))
        self.m_cd.bind("<<ComboboxSelected>>", self.on_load)
        tk.Label(bar, text="Config").pack(side=tk.RIGHT, padx=(8, 2))
        self.note_kind()

    def build_gen (self):
        bar = tk.Frame(self.m_gen)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Generate", width=10, command=self.on_gen).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Accept", width=10, command=self.on_acc).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Reject", width=10, command=self.on_gen).pack(side=tk.LEFT, padx=2)
        for lab, var, a, b, step in (
            ("Complexity", self.m_comp, 2, 10, 1),
            ("Roughness", self.m_rough, 0.1, 2.0, 0.1),
            ("Drama", self.m_drama, 0.0, 0.4, 0.01),
            ("Margin", self.m_marg, 0, 24, 1)):
            tk.Scale(
                bar, from_=a, to=b, resolution=step, orient=tk.HORIZONTAL, length=110, variable=var, label=lab,
                command=lambda _v: None).pack(side=tk.LEFT, padx=4)
        self.m_gs = tk.Label(self.m_gen, text="", anchor=tk.W)
        self.m_gs.pack(side=tk.TOP, fill=tk.X, padx=8)
        self.m_gc = tk.Canvas(self.m_gen, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_gc.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)

    def build_rev (self):
        body = tk.Frame(self.m_rvw)
        body.pack(fill=tk.BOTH, expand=True)
        side = tk.Frame(body)
        side.pack(side=tk.LEFT, fill=tk.Y, padx=4, pady=4)
        self.m_lst = tk.Listbox(side, width=36, height=24, exportselection=False)
        self.m_lst.pack(side=tk.TOP, fill=tk.Y)
        self.m_lst.bind("<<ListboxSelect>>", self.on_pick)
        tk.Button(side, text="Remove", width=12, command=self.on_off).pack(side=tk.TOP, pady=(8, 2))
        tk.Button(side, text="Restore", width=12, command=self.on_on).pack(side=tk.TOP, pady=2)
        self.m_rs = tk.Label(side, text="", anchor=tk.W, justify=tk.LEFT)
        self.m_rs.pack(side=tk.TOP, pady=8)
        self.m_rc = tk.Canvas(body, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_rc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)

    def build_tex (self):
        bar = tk.Frame(self.m_texf)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        water = tex_lab(pick_tex(list(self.m_tex.values()), ("ocean", "sea"))) if self.m_tex else ""
        beach = tex_lab(pick_tex(list(self.m_tex.values()), ("coast",))) if self.m_tex else ""
        back = tex_lab(pick_tex(list(self.m_tex.values()), ("grassland3", "grassland", "plains"))) if self.m_tex else ""
        self.m_lv = tk.StringVar(value="Generate")
        self.m_wv = tk.StringVar(value=water)
        self.m_bv = tk.StringVar(value=beach)
        self.m_kvb = tk.StringVar(value=back)
        tk.Label(bar, text="Line").pack(side=tk.LEFT, padx=(4, 2))
        self.m_ld = ttk.Combobox(bar, textvariable=self.m_lv, values=self.line_labs(), width=16, state="readonly")
        self.m_ld.pack(side=tk.LEFT, padx=2)
        self.m_ld.bind("<<ComboboxSelected>>", self.on_tex)
        self.m_ld.bind("<Button-1>", lambda _e: self.m_ld.config(values=self.line_labs()))
        for lab, var in (("Water", self.m_wv), ("Beach", self.m_bv), ("Back", self.m_kvb)):
            tk.Label(bar, text=lab).pack(side=tk.LEFT, padx=(8, 2))
            dd = ttk.Combobox(bar, textvariable=var, values=self.m_tl, width=18, state="readonly")
            dd.pack(side=tk.LEFT, padx=2)
            dd.bind("<<ComboboxSelected>>", self.on_tex)
        tk.Scale(
            bar, from_=RAD_MIN, to=RAD_MAX, resolution=1, orient=tk.HORIZONTAL, length=120, variable=self.m_rad,
            label="Radius", command=self.on_tex).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Ends", width=8, command=self.on_skip).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Mouth", width=8, command=self.on_mouth).pack(side=tk.LEFT, padx=6)
        tk.Checkbutton(bar, text="Grid", variable=self.m_grid, command=self.on_tex).pack(side=tk.LEFT, padx=4)
        tk.Checkbutton(bar, text="Anchors", variable=self.m_anch, command=self.on_tex).pack(side=tk.LEFT, padx=4)
        zbar = tk.Frame(self.m_texf)
        zbar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(0, 4))
        tk.Button(zbar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(zbar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_zl = tk.Label(zbar, text=self.zoom_txt(self.m_zp), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_zl.pack(side=tk.LEFT, padx=10)
        self.m_ts = tk.Label(zbar, text="", anchor=tk.W)
        self.m_ts.pack(side=tk.LEFT, padx=8)
        body = tk.Frame(self.m_texf)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_tc = tk.Canvas(body, width=TCAN_W, height=TCAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_tx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=self.m_tc.xview)
        self.m_ty = tk.Scrollbar(body, orient=tk.VERTICAL, command=self.m_tc.yview)
        self.m_tc.config(xscrollcommand=self.m_tx.set, yscrollcommand=self.m_ty.set)
        self.m_ty.pack(side=tk.RIGHT, fill=tk.Y)
        self.m_tx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_tc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_tc.bind("<MouseWheel>", self.on_wheel)
        self.m_tc.bind("<Button-4>", self.on_wheel)
        self.m_tc.bind("<Button-5>", self.on_wheel)

    def build_board (self):
        bar = tk.Frame(self.m_brd)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_bzoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_bzoom_in).pack(side=tk.LEFT, padx=2)
        self.m_bzl = tk.Label(
            bar, text=self.zoom_txt(self.m_bz), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_bzl.pack(side=tk.LEFT, padx=10)
        tk.Button(bar, text="Ends", width=8, command=self.on_skip).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Mouth", width=8, command=self.on_mouth).pack(side=tk.LEFT, padx=6)
        tk.Checkbutton(bar, text="Grid", variable=self.m_grid, command=self.on_tex).pack(side=tk.LEFT, padx=4)
        tk.Checkbutton(bar, text="Anchors", variable=self.m_anch, command=self.on_tex).pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Clear", width=8, command=self.on_clear).pack(side=tk.LEFT, padx=8)
        self.m_bs = tk.Label(bar, text="", anchor=tk.W)
        self.m_bs.pack(side=tk.LEFT, padx=8)
        body = tk.Frame(self.m_brd)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_bc = tk.Canvas(body, width=TCAN_W, height=TCAN_H, bg="#1a1a1a", highlightthickness=0)
        bx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=self.m_bc.xview)
        by = tk.Scrollbar(body, orient=tk.VERTICAL, command=self.m_bc.yview)
        self.m_bc.config(xscrollcommand=bx.set, yscrollcommand=by.set)
        by.pack(side=tk.RIGHT, fill=tk.Y)
        bx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_bc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_bc.bind("<Button-1>", self.on_board)
        self.m_bc.bind("<MouseWheel>", self.on_bwheel)
        self.m_bc.bind("<Button-4>", self.on_bwheel)
        self.m_bc.bind("<Button-5>", self.on_bwheel)

    def build_debug (self):
        bar = tk.Frame(self.m_dbg)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Line").pack(side=tk.LEFT, padx=(4, 2))
        self.m_dlv = tk.StringVar(value="Generate")
        self.m_dld = ttk.Combobox(bar, textvariable=self.m_dlv, values=self.line_labs(), width=16, state="readonly")
        self.m_dld.pack(side=tk.LEFT, padx=2)
        self.m_dld.bind("<<ComboboxSelected>>", self.on_debug_reset)
        self.m_dld.bind("<Button-1>", lambda _e: self.m_dld.config(values=self.line_labs()))
        tk.Button(bar, text="Step", width=8, command=self.on_debug_step).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Reset", width=8, command=self.on_debug_reset).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Ends", width=8, command=self.on_skip).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Mouth", width=8, command=self.on_mouth).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_dzoom_out).pack(side=tk.LEFT, padx=(12, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_dzoom_in).pack(side=tk.LEFT, padx=2)
        self.m_dzl = tk.Label(
            bar, text=self.zoom_txt(self.m_dz), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_dzl.pack(side=tk.LEFT, padx=10)
        self.m_dsl = tk.Label(bar, text="", font=("TkDefaultFont", 14, "bold"), anchor=tk.W)
        self.m_dsl.pack(side=tk.LEFT, padx=8)
        body = tk.Frame(self.m_dbg)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_dc = tk.Canvas(body, width=TCAN_W, height=TCAN_H, bg="#1a1a1a", highlightthickness=0)
        dx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=self.m_dc.xview)
        dy = tk.Scrollbar(body, orient=tk.VERTICAL, command=self.m_dc.yview)
        self.m_dc.config(xscrollcommand=dx.set, yscrollcommand=dy.set)
        dy.pack(side=tk.RIGHT, fill=tk.Y)
        dx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_dc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def line_labs (self):
        labs = ["Generate"] + [raw_name(n) for n in list_raw()]
        if self.m_mouth[self.m_kind]:
            labs += ["mouth-%d" % i for i in range(len(self.m_mouth[self.m_kind]))]
        return labs

    def zoom_txt (self, pct):
        return "Zoom %d%%" % pct

    def note_kind (self):
        d = self.m_kp[self.m_kind]
        self.m_kl.config(text="%s  width %d  radius %d" % (
            KIND_TXT[self.m_kind], d["width"], int(self.m_rad.get())))

    def pull_kind (self):
        d = self.m_kp[self.m_kind]
        d["comp"] = int(self.m_comp.get())
        d["rough"] = float(self.m_rough.get())
        d["drama"] = float(self.m_drama.get())
        d["marg"] = int(self.m_marg.get())
        d["rad"] = int(self.m_rad.get())

    def push_kind (self):
        d = self.m_kp[self.m_kind]
        self.m_comp.set(d["comp"])
        self.m_rough.set(d["rough"])
        self.m_drama.set(d["drama"])
        self.m_marg.set(d["marg"])
        self.m_rad.set(d["rad"])
        self.m_kv.set(KIND_TXT[self.m_kind])
        self.note_kind()

    def tex_im (self, lab):
        path = self.m_tex.get(lab, "")
        if path not in self.m_tim:
            self.m_tim[path] = load_rgb(path)
        return self.m_tim[path]

    def tex_line (self):
        lab = self.m_lv.get()
        mouth = self.tex_mouth()
        if mouth is not None:
            return mouth, True, self.m_kp[self.m_kind]["width"]
        if lab == "Generate" or not lab:
            return self.m_pts, True, self.m_kp[self.m_kind]["width"]
        mid = lab[len(CFG_PRE):-len(RAW_EXT)]
        if not mid.isdigit() or not os.path.isfile(raw_path(int(mid))):
            return self.m_pts, True, self.m_kp[self.m_kind]["width"]
        rec = load_line(int(mid))
        return rec["pts"], rec["active"], rec["width"]

    def cfg_dict (self):
        self.pull_kind()
        r, s = self.m_kp[0], self.m_kp[1]
        return {
            "kind": KIND_KEY[self.m_kind], "water": self.m_wv.get(), "beach": self.m_bv.get(), "back": self.m_kvb.get(),
            "grid": "true" if self.m_grid.get() else "false", "anchor": "true" if self.m_anch.get() else "false",
            "zoom": str(self.m_zp), "board_zoom": str(self.m_bz), "line": self.m_lv.get(),
            "river_width": str(r["width"]), "river_rad": str(r["rad"]), "river_skip": skip_txt(r["skip"]),
            "river_mouth": skip_txt(r["mouth"]),
            "river_comp": str(r["comp"]), "river_rough": "%.6f" % r["rough"], "river_drama": "%.6f" % r["drama"],
            "river_margin": str(r["marg"]),
            "stream_width": str(s["width"]), "stream_rad": str(s["rad"]), "stream_skip": skip_txt(s["skip"]),
            "stream_mouth": skip_txt(s["mouth"]),
            "stream_comp": str(s["comp"]), "stream_rough": "%.6f" % s["rough"], "stream_drama": "%.6f" % s["drama"],
            "stream_margin": str(s["marg"])}

    def apply_cfg (self, d):
        for i, key in enumerate(KIND_KEY):
            src = self.m_kp[i]
            src["width"] = int(float(d.get(key + "_width", src["width"])))
            src["rad"] = max(RAD_MIN, min(RAD_MAX, int(float(d.get(key + "_rad", src["rad"])))))
            src["skip"] = parse_skip(d.get(key + "_skip", "0,0,0,0"))
            src["mouth"] = parse_skip(d.get(key + "_mouth", skip_txt(src["skip"])))
            src["comp"] = int(float(d.get(key + "_comp", src["comp"])))
            src["rough"] = float(d.get(key + "_rough", src["rough"]))
            src["drama"] = float(d.get(key + "_drama", src["drama"]))
            src["marg"] = max(0, min(24, int(float(d.get(key + "_margin", src["marg"])))))
        self.m_kind = kind_ix(d.get("kind", "river"))
        if d.get("water") in self.m_tex:
            self.m_wv.set(d["water"])
        if d.get("beach") in self.m_tex:
            self.m_bv.set(d["beach"])
        if d.get("back") in self.m_tex:
            self.m_kvb.set(d["back"])
        self.m_grid.set(0 if d.get("grid", "true") == "false" else 1)
        self.m_anch.set(0 if d.get("anchor", "true") == "false" else 1)
        zp = int(float(d.get("zoom", self.m_zp)))
        bz = int(float(d.get("board_zoom", self.m_bz)))
        self.m_zp = zp if zp in ZOOM_PCT else self.m_zp
        self.m_bz = bz if bz in ZOOM_PCT else self.m_bz
        if d.get("line"):
            self.m_lv.set(d["line"])
        self.pick_mouths()
        self.push_kind()
        self.m_zl.config(text=self.zoom_txt(self.m_zp))
        self.m_bzl.config(text=self.zoom_txt(self.m_bz))

    def load_latest (self):
        name = latest_cfg()
        if name:
            self.load_cfg(name)
        else:
            self.pick_mouths()

    def load_cfg (self, name):
        path = cfg_path(name)
        if not os.path.isfile(path):
            return
        self.apply_cfg(read_cfg(path))
        self.m_cfg = name
        self.m_cv.set(name)
        self.m_cd.config(values=list_cfgs())
        if hasattr(self, "m_ld"):
            self.m_ld.config(values=self.line_labs())
        if hasattr(self, "m_dld"):
            self.m_dld.config(values=self.line_labs())
        self.on_gen()
        self.on_tex()

    def on_load (self, _ev=None):
        name = self.m_cv.get()
        if name:
            self.load_cfg(name)

    def on_sheet (self):
        self.pull_kind()
        name = self.m_cfg or "river"
        kinds = []
        self.pick_mouths()
        for i, key in enumerate(KIND_KEY):
            src = self.m_kp[i]
            kinds.append((key, int(src["rad"]), list(src["skip"]), list(src["mouth"]), list(self.m_mouth[i])))
        self.m_kl.config(text="sheet %s" % name)
        self.m_root.update_idletasks()
        root, done = bake_sheets(
            name, kinds, self.tex_im(self.m_wv.get()), self.tex_im(self.m_bv.get()),
            self.m_wv.get(), self.m_bv.get())
        if done:
            self.m_kl.config(text="sheet %s  %s" % (name, "  ".join(done)))
        else:
            self.m_kl.config(text="sheet %s  no active lines" % name)
        if hasattr(self, "m_ld"):
            self.m_ld.config(values=self.line_labs())
        if hasattr(self, "m_dld"):
            self.m_dld.config(values=self.line_labs())
        return root

    def on_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Config name:", initialvalue=self.m_cfg or "river", parent=self.m_root))
        if not name:
            return
        write_cfg(cfg_path(name), self.cfg_dict())
        self.m_cfg = name
        self.m_cv.set(name)
        self.m_cd.config(values=list_cfgs())

    def pick_mouths (self):
        for i, key in enumerate(KIND_KEY):
            ids = active_ids(key)
            cur = self.m_mouth[i]
            ok = cur and all(n in ids and 0 <= flip < 4 for n, flip in cur)
            if not ok:
                self.m_mouth[i] = pick_mouth(ids)

    def tex_mouth (self):
        lab = self.m_lv.get()
        if not lab.startswith("mouth-"):
            return None
        mid = lab[6:]
        if not mid.isdigit():
            return None
        ix = int(mid)
        picks = self.m_mouth[self.m_kind]
        if ix < 0 or ix >= len(picks):
            return None
        n, flip = picks[ix]
        return flip_pts(load_line(n)["pts"], flip & 1, flip >> 1)

    def on_skip (self):
        self.band_win("skip", "End skip")

    def on_mouth (self):
        self.band_win("mouth", "Mouth skip")

    def band_win (self, key, title):
        slot = "m_skipw" if key == "skip" else "m_mouthw"
        cur = getattr(self, slot)
        if cur is not None and cur.winfo_exists():
            cur.lift()
            return
        rad = max(RAD_MIN, int(self.m_rad.get()))
        win = tk.Toplevel(self.m_root)
        win.title(title)
        setattr(self, slot, win)
        skips = self.m_kp[self.m_kind][key]
        ents = []
        for i in range(N_BAND):
            draw_r = rad - i
            if draw_r < 0:
                break
            tk.Label(win, text="R%d" % draw_r).grid(row=i, column=0, padx=10, pady=4, sticky=tk.W)
            var = tk.StringVar(value=str(max(0, int(skips[i]))))
            tk.Entry(win, textvariable=var, width=6).grid(row=i, column=1, padx=10, pady=4)
            ents.append(var)
        def apply ():
            out = []
            for i, var in enumerate(ents):
                try:
                    out.append(max(0, int(float(var.get().strip()))))
                except ValueError:
                    out.append(max(0, int(skips[i])))
            while len(out) < N_BAND:
                out.append(0)
            self.m_kp[self.m_kind][key] = out
            setattr(self, slot, None)
            win.destroy()
            self.on_tex()
        tk.Button(win, text="Apply", width=8, command=apply).grid(row=N_BAND, column=0, columnspan=2, pady=8)
        win.transient(self.m_root)
        win.grab_set()

    def on_tex (self, _v=None):
        self.pull_kind()
        self.note_kind()
        if hasattr(self, "m_tc"):
            self.show_tex()
        if hasattr(self, "m_bc"):
            self.show_board()
        if hasattr(self, "m_dc"):
            self.m_ds = 0
            self.show_debug()

    def on_zoom_in (self):
        i = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[min(i + 1, len(ZOOM_PCT) - 1)]
        self.m_zl.config(text=self.zoom_txt(self.m_zp))
        self.show_tex()

    def on_zoom_out (self):
        i = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[max(i - 1, 0)]
        self.m_zl.config(text=self.zoom_txt(self.m_zp))
        self.show_tex()

    def on_wheel (self, ev):
        up = getattr(ev, "delta", 0) > 0 or getattr(ev, "num", 0) == 4
        if up:
            self.on_zoom_in()
        else:
            self.on_zoom_out()

    def on_bzoom_in (self):
        i = ZOOM_PCT.index(self.m_bz) if self.m_bz in ZOOM_PCT else 0
        self.m_bz = ZOOM_PCT[min(i + 1, len(ZOOM_PCT) - 1)]
        self.m_bzl.config(text=self.zoom_txt(self.m_bz))
        self.show_board()

    def on_bzoom_out (self):
        i = ZOOM_PCT.index(self.m_bz) if self.m_bz in ZOOM_PCT else 0
        self.m_bz = ZOOM_PCT[max(i - 1, 0)]
        self.m_bzl.config(text=self.zoom_txt(self.m_bz))
        self.show_board()

    def on_bwheel (self, ev):
        up = getattr(ev, "delta", 0) > 0 or getattr(ev, "num", 0) == 4
        if up:
            self.on_bzoom_in()
        else:
            self.on_bzoom_out()

    def on_tab (self, _ev=None):
        ix = self.m_nb.index(self.m_nb.select())
        if ix == 1:
            self.fill_rev()
        elif ix == 2:
            self.m_ld.config(values=self.line_labs())
            if self.m_lv.get() not in self.line_labs():
                self.m_lv.set("Generate")
            self.show_tex()
        elif ix == 3:
            self.show_board()
        elif ix == 4:
            self.m_dld.config(values=self.line_labs())
            if self.m_dlv.get() not in self.line_labs():
                self.m_dlv.set("Generate")
            self.show_debug()

    def on_kind (self, _v=None):
        self.pull_kind()
        self.m_kind = KIND_TXT.index(self.m_kv.get()) if self.m_kv.get() in KIND_TXT else 0
        self.push_kind()
        self.on_gen()
        self.on_tex()

    def on_gen (self):
        self.pull_kind()
        d = self.m_kp[self.m_kind]
        self.m_used = {
            "comp": d["comp"], "rough": d["rough"], "drama": d["drama"], "width": d["width"], "marg": d["marg"]}
        self.m_pts = make_line(self.m_used["comp"], self.m_used["rough"], self.m_used["drama"], self.m_used["marg"])
        self.draw_line(self.m_gc, self.m_pts, True, self.m_used["width"])
        self.note_kind()
        self.m_gs.config(text="%s  width %d  run %d  rise %d  dist %.3f  pts %d  ends %s" % (
            KIND_TXT[self.m_kind], self.m_used["width"], RUN, RISE, line_dist(self.m_pts), len(self.m_pts),
            "ok" if ends_ok(self.m_pts) else "bad"))
        if hasattr(self, "m_nb") and self.m_nb.index(self.m_nb.select()) == 2 and self.m_lv.get() == "Generate":
            self.show_tex()

    def on_acc (self):
        if not ends_ok(self.m_pts):
            self.m_gs.config(text="reject: ends or distance are wrong")
            return
        n = next_id()
        save_line(
            n, self.m_pts, True, KIND_KEY[self.m_kind], self.m_used["width"], self.m_used["comp"],
            self.m_used["rough"], self.m_used["drama"])
        self.on_gen()
        self.m_gs.config(text="saved %s  %s  run %d  rise %d  dist %.3f" % (
            raw_name(n), KIND_KEY[self.m_kind], RUN, RISE, DIST))

    def fill_rev (self):
        self.m_lst.delete(0, tk.END)
        ids = list_raw()
        for n in ids:
            rec = load_line(n)
            self.m_lst.insert(tk.END, "%s  %s  %s" % (
                raw_name(n), rec["kind"], "active" if rec["active"] else "off"))
        if not ids:
            self.m_rev = None
            self.m_rc.delete("all")
            self.m_rs.config(text="no lines")
            return
        pick = 0
        if self.m_rev in ids:
            pick = ids.index(self.m_rev)
        self.m_lst.selection_set(pick)
        self.show_rev(ids[pick])

    def on_pick (self, _ev=None):
        sel = self.m_lst.curselection()
        if not sel:
            return
        ids = list_raw()
        i = int(sel[0])
        if 0 <= i < len(ids):
            self.show_rev(ids[i])

    def show_rev (self, n):
        self.m_rev = n
        rec = load_line(n)
        self.draw_line(self.m_rc, rec["pts"], rec["active"], rec["width"])
        self.m_rs.config(text="%s\nkind %s\nwidth %d\nactive %s\nrun %d\nrise %d\ndist %.3f\npts %d" % (
            raw_name(n), rec["kind"], rec["width"], "true" if rec["active"] else "false", RUN, RISE,
            line_dist(rec["pts"]), len(rec["pts"])))

    def on_off (self):
        if self.m_rev is None:
            return
        set_active(self.m_rev, False)
        self.fill_rev()

    def on_on (self):
        if self.m_rev is None:
            return
        set_active(self.m_rev, True)
        self.fill_rev()

    def on_clear (self):
        self.m_fo = [[0] * N_TILE for _ in range(N_TILE)]
        self.show_board()

    def on_board (self, ev):
        scale = max(1, self.m_bz // 100)
        mx = BX0 + (self.m_bc.canvasx(ev.x) - TPAD) / float(scale)
        my = BY0 + (self.m_bc.canvasy(ev.y) - TPAD) / float(scale)
        hit = hit_tile(math.floor(mx) + 0.5, math.floor(my) + 0.5)
        if hit is None:
            return
        r, c = hit
        self.m_fo[r][c] = 0 if self.m_fo[r][c] else 1
        self.show_board()

    def to_xy (self, x, y):
        return PAD + (x + 50) * ZOOM, PAD + (y + 50) * ZOOM

    def to_tx (self, x, y):
        scale = max(1, self.m_zp // 100)
        return TPAD + (x - VX0) * scale, TPAD + (y - VY0) * scale

    def to_bx (self, x, y):
        scale = max(1, self.m_bz // 100)
        return TPAD + (x - BX0) * scale, TPAD + (y - BY0) * scale

    def to_dx (self, x, y):
        scale = max(1, self.m_dz // 100)
        return TPAD + (x - VX0) * scale, TPAD + (y - VY0) * scale

    def debug_line (self):
        lab = self.m_dlv.get()
        if lab.startswith("mouth-") and lab[6:].isdigit():
            ix = int(lab[6:])
            picks = self.m_mouth[self.m_kind]
            if 0 <= ix < len(picks):
                n, flip = picks[ix]
                return flip_pts(load_line(n)["pts"], flip & 1, flip >> 1)
        if lab == "Generate" or not lab:
            return self.m_pts
        mid = lab[len(CFG_PRE):-len(RAW_EXT)]
        if not mid.isdigit() or not os.path.isfile(raw_path(int(mid))):
            return self.m_pts
        return load_line(int(mid))["pts"]

    def debug_mouth (self):
        lab = self.m_dlv.get()
        return self.m_kp[self.m_kind]["mouth"] if lab.startswith("mouth-") else None

    def on_debug_reset (self, _v=None):
        self.m_ds = 0
        self.show_debug()

    def on_debug_step (self):
        circles = debug_circles(
            self.debug_line(), int(self.m_rad.get()), self.m_kp[self.m_kind]["skip"], self.debug_mouth())
        if self.m_ds < len(circles):
            self.m_ds += 1
        self.show_debug()

    def on_dzoom_in (self):
        i = ZOOM_PCT.index(self.m_dz) if self.m_dz in ZOOM_PCT else 0
        self.m_dz = ZOOM_PCT[min(i + 1, len(ZOOM_PCT) - 1)]
        self.m_dzl.config(text=self.zoom_txt(self.m_dz))
        self.show_debug()

    def on_dzoom_out (self):
        i = ZOOM_PCT.index(self.m_dz) if self.m_dz in ZOOM_PCT else 0
        self.m_dz = ZOOM_PCT[max(i - 1, 0)]
        self.m_dzl.config(text=self.zoom_txt(self.m_dz))
        self.show_debug()

    def show_debug (self):
        pts = self.debug_line()
        rad = max(RAD_MIN, int(self.m_rad.get()))
        self.m_dc.delete("all")
        self.m_dzl.config(text=self.zoom_txt(self.m_dz))
        if len(pts) < 2:
            self.m_dsl.config(text="no line")
            return
        im, circles = paint_debug(
            pts, rad, self.m_kp[self.m_kind]["skip"], self.tex_im(self.m_wv.get()), self.tex_im(self.m_bv.get()),
            self.tex_im(self.m_kvb.get()), self.m_dz, self.m_ds, self.debug_mouth())
        self.m_dph = ImageTk.PhotoImage(im)
        self.m_dc.create_image(TPAD, TPAD, image=self.m_dph, anchor=tk.NW)
        if self.m_grid.get():
            self.diamond(self.m_dc, pts[0][0], pts[0][1], self.to_dx, DIAM_T)
            self.diamond(self.m_dc, pts[-1][0], pts[-1][1], self.to_dx, DIAM_T)
        if self.m_anch.get():
            for cx, cy in (pts[0], pts[-1]):
                x, y = self.to_dx(cx, cy)
                self.m_dc.create_oval(x - 3, y - 3, x + 3, y + 3, fill=CENT, outline=CENT)
        self.m_dc.config(scrollregion=(0, 0, im.size[0] + TPAD * 2, im.size[1] + TPAD * 2))
        if self.m_ds <= 0 or not circles:
            step = "background"
        else:
            _x, _y, draw_r, n, count, kind = circles[min(self.m_ds, len(circles)) - 1]
            if kind:
                step = "receiver %d  radius %d" % (n + 1, draw_r)
            else:
                step = "radius %d  circle %d/%d" % (draw_r, n + 1, count)
        self.m_dsl.config(text="Step %d  %s" % (self.m_ds, step))

    def diamond (self, can, cx, cy, to_xy, col):
        pts = []
        for x, y in ((cx, cy - 25), (cx + 50, cy), (cx, cy + 25), (cx - 50, cy)):
            pts.extend(to_xy(x, y))
        can.create_polygon(*pts, outline=col, fill="", width=1)

    def draw_line (self, can, pts, active, width=2):
        can.delete("all")
        self.diamond(can, 0, 0, self.to_xy, DIAM)
        self.diamond(can, RUN, RISE, self.to_xy, DIAM)
        for cx, cy in ((0, 0), (RUN, RISE)):
            x, y = self.to_xy(cx, cy)
            can.create_oval(x - 3, y - 3, x + 3, y + 3, fill=CENT, outline=CENT)
        if len(pts) < 2:
            return
        flat = []
        for x, y in pts:
            flat.extend(self.to_xy(x, y))
        can.create_line(
            *flat, fill=LINE if active else LINE_OFF, width=max(2, int(round(width * ZOOM * 0.4))), capstyle=tk.ROUND)

    def show_tex (self):
        pts, active, _width = self.tex_line()
        self.m_tc.delete("all")
        self.m_zl.config(text=self.zoom_txt(self.m_zp))
        if len(pts) < 2:
            self.m_ts.config(text="no line")
            return
        mouth = self.m_kp[self.m_kind]["mouth"] if self.tex_mouth() is not None else None
        im = paint_view(
            pts, int(self.m_rad.get()), self.tex_im(self.m_wv.get()), self.tex_im(self.m_bv.get()),
            self.tex_im(self.m_kvb.get()), self.m_zp, self.m_kp[self.m_kind]["skip"], mouth)
        self.m_tph = ImageTk.PhotoImage(im)
        self.m_tc.create_image(TPAD, TPAD, image=self.m_tph, anchor=tk.NW)
        if self.m_grid.get():
            self.diamond(self.m_tc, pts[0][0], pts[0][1], self.to_tx, DIAM_T)
            self.diamond(self.m_tc, pts[-1][0], pts[-1][1], self.to_tx, DIAM_T)
        if self.m_anch.get():
            for cx, cy in (pts[0], pts[-1]):
                x, y = self.to_tx(cx, cy)
                self.m_tc.create_oval(x - 3, y - 3, x + 3, y + 3, fill=CENT, outline=CENT)
        if not active:
            self.m_tc.create_text(TPAD + 8, TPAD + 8, text="off", fill="#dddddd", anchor=tk.NW)
        self.m_tc.config(scrollregion=(0, 0, im.size[0] + TPAD * 2, im.size[1] + TPAD * 2))
        self.m_ts.config(text="%s  %s  radius %d  %s" % (
            KIND_TXT[self.m_kind], self.m_lv.get(), int(self.m_rad.get()), self.zoom_txt(self.m_zp)))

    def show_board (self):
        self.m_bc.delete("all")
        self.m_bzl.config(text=self.zoom_txt(self.m_bz))
        lines = active_pts(KIND_KEY[self.m_kind], self.m_pts)
        water = tex_arr(self.tex_im(self.m_wv.get()))
        beach = tex_arr(self.tex_im(self.m_bv.get()))
        back = tex_arr(self.tex_im(self.m_kvb.get()))
        im = paint_board(
            self.m_fo, lines, int(self.m_rad.get()), water, beach, back, self.m_bz, self.m_kp[self.m_kind]["skip"])
        self.m_bph = ImageTk.PhotoImage(im)
        self.m_bc.create_image(TPAD, TPAD, image=self.m_bph, anchor=tk.NW)
        if self.m_grid.get():
            for r in range(N_TILE):
                for c in range(N_TILE):
                    tx, ty = tile_xy(r, c)
                    self.diamond(self.m_bc, tx, ty, self.to_bx, DIAM_T)
        if self.m_anch.get():
            for r in range(N_TILE):
                for c in range(N_TILE):
                    if not self.m_fo[r][c]:
                        continue
                    x, y = self.to_bx(*tile_xy(r, c))
                    self.m_bc.create_oval(x - 3, y - 3, x + 3, y + 3, fill=CENT, outline=CENT)
        n = sum(self.m_fo[r][c] for r in range(N_TILE) for c in range(N_TILE))
        self.m_bc.config(scrollregion=(0, 0, im.size[0] + TPAD * 2, im.size[1] + TPAD * 2))
        self.m_bs.config(text="%s  tiles %d  radius %d  %s" % (
            KIND_TXT[self.m_kind], n, int(self.m_rad.get()), self.zoom_txt(self.m_bz)))

    def run (self):
        self.m_root.mainloop()

def main ():
    RiverView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
