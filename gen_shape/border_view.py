#================================================================================================================================#
#=> - Border atoms: claimed side areas, filled segment sheets, and an 8x8 ownership board -
#================================================================================================================================#

import colorsys
import os
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import numpy as np
from PIL import Image, ImageTk

sys.dont_write_bytecode = True

TILE_W = 100
TILE_H = 50
HW = TILE_W // 2
HH = TILE_H // 2
MAG = (255, 0, 255)
INN_RGB = (48, 52, 58)
AREA_RGB = ((210, 92, 72), (72, 138, 204), (78, 168, 92), (206, 172, 64))
AREA_TXT = ("NE", "SE", "SW", "NW")
PLAY_RGB = (
    (200, 48, 48), (48, 88, 200), (48, 160, 72), (220, 190, 48),
    (160, 64, 180), (220, 120, 40), (40, 180, 190), (220, 220, 220))
CAN_W = 1400
CAN_H = 760
WIN_W = 1480
WIN_H = 960
ZOOM_PCT = (100, 200, 300, 400, 500, 600, 800)
INN_DEF = 70
ZOOM_DEF = 500
SCL_DEF = 100
FD_DEF = 0
BB_DEF = 0
BR_DEF = 1
SF_DEF = 2
SM_DEF = 40
PAD = 16
TILE_M = 10
WHEEL_N = 148
CFG_EXT = ".bordcfg"
TEX_ROOT = "/home/w/Projects/img-content"
RGB_DEF = PLAY_RGB[0]
BLU_RGB = PLAY_RGB[1]
BOARD_N = 8
BOARD_PAD = 16
CIR_R = 4
BG_RGB = (26, 26, 26)
CIR_OFF = (220, 220, 220)
ZOOM_BRD = (100, 200, 300, 400)
ZOOM_BRD_DEF = 200
NB_DR = (-1, 0, 1, 0)
NB_DC = (0, 1, 0, -1)

def here ():
    return os.path.dirname(os.path.abspath(__file__))

def cfg_dir ():
    return os.path.join(here(), "brds")

def out_dir ():
    return os.path.join(TEX_ROOT, "border")

def cfg_path (name):
    return os.path.join(cfg_dir(), name + CFG_EXT)

def clampi (v, a, b):
    return max(a, min(b, int(v)))

def hex_of (rgb):
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb)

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
        for k in ("inn", "tex", "gtex", "scl", "fd", "bb", "br", "sf", "sm", "rgb", "aa"):
            if k in d:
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

def load_rgb (path):
    if not path or not os.path.isfile(path):
        return np.full((8, 8, 3), 70, np.uint8)
    return np.asarray(Image.open(path).convert("RGB"))

def to_gray (tex):
    a = tex.astype(np.float32)
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]

def parse_rgb (raw, fallback):
    parts = [int(x) for x in (raw or "").split(",") if x != ""]
    if len(parts) != 3:
        return fallback
    return tuple(clampi(v, 0, 255) for v in parts)

def corners (cx, cy, hw, hh):
    return ((cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy))

def area_poly (out, inn, k):
    a, b = k, (k + 1) % 4
    return (out[a], out[b], inn[b], inn[a])

def poly_ctr (pts):
    return sum(p[0] for p in pts) / float(len(pts)), sum(p[1] for p in pts) / float(len(pts))

def in_poly (x, y, pts):
    n = len(pts)
    sign = 0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        c = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if abs(c) <= 1.0e-7:
            continue
        s = 1 if c > 0.0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
    return True

def in_diam (x, y, cx, cy, hw, hh):
    if hw <= 0.0 or hh <= 0.0:
        return False
    return (abs(x - cx) / float(hw)) + (abs(y - cy) / float(hh)) <= 1.0 + 1.0e-7

def cell_wh ():
    return TILE_W + TILE_M * 2, TILE_H + TILE_M * 2

def tile_org ():
    return TILE_M, TILE_M

def geom (inn):
    ox, oy = tile_org()
    cx, cy = ox + HW + 0.5, oy + HH + 0.5
    sc = clampi(inn, 8, 96) / 100.0
    out_c = corners(cx, cy, HW, HH)
    inn_c = corners(cx, cy, HW * sc, HH * sc)
    polys = [area_poly(out_c, inn_c, k) for k in range(4)]
    ctrs = [poly_ctr(p) for p in polys]
    return cx, cy, HW * sc, HH * sc, polys, ctrs

def se_has (x, y, inn):
    cx, cy, _hw, _hh, polys, _ctrs = geom(inn)
    return in_diam(x, y, cx, cy, HW, HH) and in_poly(x, y, polys[1])

def seg_has (x, y, inn, k):
    cx, cy, _hw, _hh, _polys, _ctrs = geom(inn)
    if k == 1:
        return se_has(x, y, inn)
    if k == 2:
        return se_has(2.0 * cx - x, y, inn)
    if k == 0:
        return se_has(x, 2.0 * cy - y, inn)
    return se_has(2.0 * cx - x, 2.0 * cy - y, inn)

def claim_at (x, y, inn):
    cx, cy, hw, hh, _polys, ctrs = geom(inn)
    if not in_diam(x, y, cx, cy, HW, HH):
        return -2
    hits = [k for k in range(4) if seg_has(x, y, inn, k)]
    if hits:
        if len(hits) == 1:
            return hits[0]
        best, bd = hits[0], 1.0e18
        for k in hits:
            dx, dy = x - ctrs[k][0], y - ctrs[k][1]
            d = dx * dx + dy * dy
            if d < bd - 1.0e-9 or (abs(d - bd) <= 1.0e-9 and k < best):
                best, bd = k, d
        return best
    if in_diam(x, y, cx, cy, hw, hh):
        return -1
    return -2

def seg_masks (inn):
    w, h = cell_wh()
    se = np.zeros((h, w), np.uint8)
    for y in range(h):
        for x in range(w):
            if se_has(x + 0.5, y + 0.5, inn):
                se[y, x] = 1
    sw = np.zeros((h, w), np.uint8)
    ne = np.zeros((h, w), np.uint8)
    nw = np.zeros((h, w), np.uint8)
    for y in range(h):
        for x in range(w):
            if not se[y, x]:
                continue
            if 0 <= w - x < w:
                sw[y, w - x] = 1
            if 0 <= h - y < h:
                ne[h - y, x] = 1
            if 0 <= w - x < w and 0 <= h - y < h:
                nw[h - y, w - x] = 1
    return (ne, se, sw, nw)

def claim_map (inn):
    masks = seg_masks(inn)
    w, h = cell_wh()
    own = np.full((h, w), -2, np.int16)
    _cx, _cy, _hw, _hh, _polys, ctrs = geom(inn)
    for y in range(h):
        for x in range(w):
            hits = [k for k in range(4) if masks[k][y, x]]
            if hits:
                if len(hits) == 1:
                    own[y, x] = hits[0]
                else:
                    best, bd = hits[0], 1.0e18
                    px, py = x + 0.5, y + 0.5
                    for k in hits:
                        dx, dy = px - ctrs[k][0], py - ctrs[k][1]
                        d = dx * dx + dy * dy
                        if d < bd - 1.0e-9 or (abs(d - bd) <= 1.0e-9 and k < best):
                            best, bd = k, d
                    own[y, x] = best
            else:
                own[y, x] = claim_at(x + 0.5, y + 0.5, inn)
    return own

def tex_xy (img, x, y, scl):
    h, w = img.shape[:2]
    sx = int(np.floor(x * 100.0 / float(max(1, scl)))) % w
    sy = int(np.floor(y * 100.0 / float(max(1, scl)))) % h
    return sy, sx

def gray_span (gray):
    gmin = float(np.min(gray))
    gmax = float(np.max(gray))
    return gmin, gmax, max(0.0, gmax - gmin)

def tone_room (gray):
    _gmin, _gmax, span = gray_span(gray)
    return max(0, int(np.floor(255.0 - span + 1.0e-6)))

def tone_maps (gray, fd, bb):
    gmin, gmax, span = gray_span(gray)
    room = max(0.0, 255.0 - span)
    fill = gray + (255.0 - gmax) - min(float(clampi(fd, 0, int(np.floor(room + 1.0e-6)))), room)
    bord = gray - gmin + min(float(clampi(bb, 0, int(np.floor(room + 1.0e-6)))), room)
    return fill, bord

def fill_rgb (tone, x, y, rgb, scl):
    sy, sx = tex_xy(tone, x, y, scl)
    g = float(tone[sy, sx]) / 255.0
    col = [int(round(c * g)) for c in rgb]
    return tuple(clampi(v, 0, 255) for v in col)

def fill_gry (tone, x, y, scl):
    sy, sx = tex_xy(tone, x, y, scl)
    return clampi(int(round(float(tone[sy, sx]))), 0, 255)

def dist_seg (x, y, a, b):
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    den = vx * vx + vy * vy
    if den <= 1.0e-12:
        dx, dy = x - ax, y - ay
        return (dx * dx + dy * dy) ** 0.5
    t = ((x - ax) * vx + (y - ay) * vy) / den
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    dx, dy = x - (ax + t * vx), y - (ay + t * vy)
    return (dx * dx + dy * dy) ** 0.5

def seg_corners (inn, k):
    cx, cy, _hw, _hh, polys, _ctrs = geom(inn)
    pts = []
    for x, y in polys[1]:
        if k in (2, 3):
            x = 2.0 * cx - x
        if k in (0, 3):
            y = 2.0 * cy - y
        pts.append((x, y))
    return tuple(pts)

def dist_loop (x, y, pts):
    d = 1.0e18
    for i in range(len(pts)):
        d = min(d, dist_seg(x, y, pts[i], pts[(i + 1) % len(pts)]))
    return d

def brush_rad (br):
    return 0.5 * float(max(1, int(br)))

def blank_rgb ():
    w, h = cell_wh()
    img = np.zeros((h, w, 3), np.uint8)
    img[:, :] = MAG
    return img

def blank_rgba ():
    w, h = cell_wh()
    return np.zeros((h, w, 4), np.uint8)

def paint_areas (inn):
    masks = seg_masks(inn)
    own = claim_map(inn)
    img = blank_rgb()
    h, w = own.shape
    for y in range(h):
        for x in range(w):
            hits = [k for k in range(4) if masks[k][y, x]]
            if len(hits) == 1:
                img[y, x] = AREA_RGB[hits[0]]
            elif len(hits) > 1:
                acc = [0, 0, 0]
                for k in hits:
                    acc[0] += AREA_RGB[k][0]
                    acc[1] += AREA_RGB[k][1]
                    acc[2] += AREA_RGB[k][2]
                n = len(hits)
                img[y, x] = (acc[0] // n, acc[1] // n, acc[2] // n)
            elif int(own[y, x]) == -1:
                img[y, x] = INN_RGB
    return img

def put_tone (cell, x, y, tone, rgb, scl, ox, oy, gray_out, a):
    if gray_out:
        g = fill_gry(tone, x - ox, y - oy, scl)
        cell[y, x] = (g, g, g, a)
    else:
        col = fill_rgb(tone, x - ox, y - oy, rgb, scl)
        cell[y, x] = (col[0], col[1], col[2], a)

def smooth_in (cell, pts, rad, soft, sm):
    if sm <= 0 or soft <= 0:
        return
    h, w = cell.shape[0], cell.shape[1]
    src = cell.copy()
    reach = rad + float(soft)
    for y in range(h):
        for x in range(w):
            if int(src[y, x, 3]) == 0:
                continue
            px, py = x + 0.5, y + 0.5
            if not in_poly(px, py, pts):
                continue
            d = dist_loop(px, py, pts)
            if d <= rad or d > reach:
                continue
            acc = np.zeros(3, np.int32)
            n = 0
            for yy in range(max(0, y - soft), min(h, y + soft + 1)):
                for xx in range(max(0, x - soft), min(w, x + soft + 1)):
                    if int(src[yy, xx, 3]) == 0:
                        continue
                    acc += src[yy, xx, :3]
                    n += 1
            if n <= 0:
                continue
            t = (float(sm) / 100.0) * (1.0 - (d - rad) / float(soft))
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            mix = src[y, x, :3].astype(np.float32) * (1.0 - t) + (acc.astype(np.float32) / float(n)) * t
            cell[y, x, 0] = clampi(int(round(mix[0])), 0, 255)
            cell[y, x, 1] = clampi(int(round(mix[1])), 0, 255)
            cell[y, x, 2] = clampi(int(round(mix[2])), 0, 255)

def paint_segs (inn, tex, rgb, scl, fd, bb, aa, gray_out=False, br=BR_DEF, sf=SF_DEF, sm=SM_DEF):
    masks = seg_masks(inn)
    fill, bord = tone_maps(to_gray(tex), fd, bb)
    cells = [blank_rgba() for _k in range(4)]
    h, w = masks[0].shape
    ox, oy = tile_org()
    rad = brush_rad(br)
    soft = max(1, int(sf))
    sm = clampi(sm, 0, 100)
    for k in range(4):
        pts = seg_corners(inn, k)
        for y in range(h):
            for x in range(w):
                px, py = x + 0.5, y + 0.5
                d = dist_loop(px, py, pts)
                inside = in_poly(px, py, pts)
                if d <= rad:
                    put_tone(cells[k], x, y, bord, rgb, scl, ox, oy, gray_out, 255)
                elif inside and int(masks[k][y, x]):
                    put_tone(cells[k], x, y, fill, rgb, scl, ox, oy, gray_out, 255)
                elif aa and (not inside) and d <= rad + 1.0:
                    cov = 1.0 - (d - rad)
                    if cov > 0.0:
                        put_tone(cells[k], x, y, bord, rgb, scl, ox, oy, gray_out, clampi(int(round(cov * 255.0)), 1, 255))
        smooth_in(cells[k], pts, rad, soft, sm)
    return cells

def paint_fill (inn, tex, rgb, scl, fd, bb, aa, gray_out=False, only=-1, br=BR_DEF, sf=SF_DEF, sm=SM_DEF):
    cells = paint_segs(inn, tex, rgb, scl, fd, bb, aa, gray_out, br, sf, sm)
    if only >= 0:
        return cells[only]
    rgba = blank_rgba()
    for k in range(4):
        on = cells[k][:, :, 3] > 0
        rgba[on] = cells[k][on]
    return rgba

def board_org ():
    min_cx = (0 - (BOARD_N - 1)) * HW
    return BOARD_PAD + HW - min_cx, BOARD_PAD + HH

def board_wh ():
    min_cx = (0 - (BOARD_N - 1)) * HW
    max_cx = (BOARD_N - 1) * HW
    max_cy = ((BOARD_N - 1) + (BOARD_N - 1)) * HH
    w = (max_cx - min_cx) + TILE_W + BOARD_PAD * 2
    h = max_cy + TILE_H + BOARD_PAD * 2
    return w, h

def tile_xy (r, c):
    ox, oy = board_org()
    return ox + (c - r) * HW, oy + (c + r) * HH

def hit_tile (x, y):
    best, bd = -1, 1.0e18
    for r in range(BOARD_N):
        for c in range(BOARD_N):
            cx, cy = tile_xy(r, c)
            if not in_diam(x + 0.5, y + 0.5, cx + 0.5, cy + 0.5, HW, HH):
                continue
            dx, dy = (x + 0.5) - (cx + 0.5), (y + 0.5) - (cy + 0.5)
            d = dx * dx + dy * dy
            if d < bd:
                best, bd = r * BOARD_N + c, d
    return best

def own_def ():
    own = np.zeros((BOARD_N, BOARD_N), np.uint8)
    pat = ((0, 1, 1, 0), (1, 1, 1, 1), (1, 1, 1, 1), (0, 1, 1, 0))
    for r in range(4):
        for c in range(4):
            own[r + 2, c + 2] = pat[r][c]
    return own

def blit_rgba (dst, src, ox, oy):
    h, w = src.shape[0], src.shape[1]
    H, W = dst.shape[0], dst.shape[1]
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(W, ox + w), min(H, oy + h)
    if x0 >= x1 or y0 >= y1:
        return
    sx0, sy0 = x0 - ox, y0 - oy
    patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    a = patch[:, :, 3].astype(np.int16)
    on = a > 0
    if not np.any(on):
        return
    dst_p = dst[y0:y1, x0:x1]
    src_c = patch[:, :, :3].astype(np.int16)
    out = (dst_p.astype(np.int16) * (255 - a)[:, :, None] + src_c * a[:, :, None]) // 255
    dst_p[on] = out[on].astype(np.uint8)

def put_cir (img, cx, cy, rad, rgb, fill):
    h, w = img.shape[0], img.shape[1]
    r2 = rad * rad
    i2 = max(0, rad - 1) * max(0, rad - 1)
    for y in range(cy - rad, cy + rad + 1):
        if y < 0 or y >= h:
            continue
        for x in range(cx - rad, cx + rad + 1):
            if x < 0 or x >= w:
                continue
            d = (x - cx) * (x - cx) + (y - cy) * (y - cy)
            if fill and d <= r2:
                img[y, x] = rgb
            elif (not fill) and i2 <= d <= r2:
                img[y, x] = rgb

def stamp_gnd (img, tex, r, c):
    cx, cy = tile_xy(r, c)
    x0, y0 = cx - HW, cy - HH
    th, tw = tex.shape[0], tex.shape[1]
    H, W = img.shape[0], img.shape[1]
    ys, xs = np.mgrid[0:TILE_H, 0:TILE_W]
    px, py = x0 + xs, y0 + ys
    on = (np.abs((px + 0.5) - (cx + 0.5)) / float(HW)) + (np.abs((py + 0.5) - (cy + 0.5)) / float(HH)) <= 1.0 + 1.0e-7
    vis = on & (px >= 0) & (py >= 0) & (px < W) & (py < H)
    if not np.any(vis):
        return
    sx = np.floor(px).astype(np.int32) % tw
    sy = np.floor(py).astype(np.int32) % th
    img[py[vis], px[vis]] = tex[sy[vis], sx[vis]]

def side_on (own, r, c, k):
    rr, cc = r + NB_DR[k], c + NB_DC[k]
    if rr < 0 or cc < 0 or rr >= BOARD_N or cc >= BOARD_N:
        return True
    return int(own[rr, cc]) != int(own[r, c])

def own_rgb (own, rgb):
    return BLU_RGB if int(own) == 2 else rgb

def paint_board (own, gtex, segs, segs_b, rgb, dots=True):
    w, h = board_wh()
    img = np.zeros((h, w, 3), np.uint8)
    img[:, :] = BG_RGB
    for r in range(BOARD_N):
        for c in range(BOARD_N):
            stamp_gnd(img, gtex, r, c)
    for r in range(BOARD_N):
        for c in range(BOARD_N):
            oid = int(own[r, c])
            if oid <= 0:
                continue
            cx, cy = tile_xy(r, c)
            ox, oy = cx - (TILE_M + HW), cy - (TILE_M + HH)
            pack = segs_b if oid == 2 else segs
            for k in range(4):
                if side_on(own, r, c, k):
                    blit_rgba(img, pack[k], ox, oy)
    if dots:
        for r in range(BOARD_N):
            for c in range(BOARD_N):
                cx, cy = tile_xy(r, c)
                oid = int(own[r, c])
                if oid:
                    put_cir(img, cx, cy, CIR_R, own_rgb(oid, rgb), True)
                else:
                    put_cir(img, cx, cy, CIR_R, CIR_OFF, False)
    return img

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

def pack_sheet (cells):
    cols = 4
    ch, cw = cells[0].shape[0], cells[0].shape[1]
    nc = cells[0].shape[2]
    sheet = np.zeros((ch, cols * cw, nc), np.uint8)
    if nc == 3:
        sheet[:, :] = MAG
    for i, cell in enumerate(cells):
        sheet[:, i * cw:(i + 1) * cw] = cell
    return sheet

def zoom_im (arr, pct):
    im = Image.fromarray(arr, "RGB")
    scale = max(1, int(pct) // 100)
    if scale == 1:
        return im
    return im.resize((im.size[0] * scale, im.size[1] * scale), Image.NEAREST)

def wheel_rgba (n):
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (n - 1) * 0.5
    dx, dy = xx - cx, yy - cx
    rad = np.sqrt(dx * dx + dy * dy) / max(cx, 1.0)
    ang = np.arctan2(dy, dx)
    ang = np.where(ang < 0.0, ang + 2.0 * np.pi, ang)
    h = ang / (2.0 * np.pi) * 360.0
    s = np.clip(rad, 0.0, 1.0)
    r, g, b = _hsv_rgb(h, s, np.full(rad.shape, 0.92))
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

def wheel_pick (x, y, n):
    cx = (n - 1) * 0.5
    dx, dy = float(x) - cx, float(y) - cx
    rad = (dx * dx + dy * dy) ** 0.5 / max(cx, 1.0)
    if rad > 1.0:
        rad = 1.0
    ang = float(np.arctan2(dy, dx))
    if ang < 0.0:
        ang += 2.0 * np.pi
    h = ang / (2.0 * np.pi)
    r, g, b = colorsys.hsv_to_rgb(h, rad, 0.92)
    return (int(round(r * 255.0)), int(round(g * 255.0)), int(round(b * 255.0)))

def wheel_xy (rgb, n):
    h, s, _v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    ang = h * 2.0 * np.pi
    rad = max(0.0, min(1.0, s))
    cx = (n - 1) * 0.5
    return cx + np.cos(ang) * rad * cx, cx + np.sin(ang) * rad * cx

#================================================================================================================================#
#=> - Class: BorderView
#================================================================================================================================#

class BorderView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Borders")
        self.m_root.geometry("%dx%d" % (WIN_W, WIN_H))
        self.m_inn = tk.IntVar(value=INN_DEF)
        self.m_scl = tk.IntVar(value=SCL_DEF)
        self.m_fd = tk.IntVar(value=FD_DEF)
        self.m_bb = tk.IntVar(value=BB_DEF)
        self.m_br = tk.IntVar(value=BR_DEF)
        self.m_sf = tk.IntVar(value=SF_DEF)
        self.m_sm = tk.IntVar(value=SM_DEF)
        self.m_aa = tk.IntVar(value=1)
        self.m_dot = tk.IntVar(value=1)
        self.m_rgb = RGB_DEF
        self.m_zp = ZOOM_DEF
        self.m_bz = ZOOM_BRD_DEF
        self.m_cfg = ""
        self.m_ph = []
        self.m_own = own_def()
        self.m_segk = None
        self.m_segs = None
        self.m_segb = None
        self.m_txp = list_tex()
        self.m_tl = [tex_lab(p) for p in self.m_txp]
        self.m_tex = {tex_lab(p): p for p in self.m_txp}
        self.m_tv = tk.StringVar(value=self.m_tl[0] if self.m_tl else "")
        self.m_gv = tk.StringVar(value=self.m_tl[0] if self.m_tl else "")
        self.m_nb = ttk.Notebook(self.m_root)
        self.m_nb.pack(fill=tk.BOTH, expand=True)
        self.m_are = tk.Frame(self.m_nb)
        self.m_fil = tk.Frame(self.m_nb)
        self.m_map = tk.Frame(self.m_nb)
        self.m_nb.add(self.m_are, text="Areas")
        self.m_nb.add(self.m_fil, text="Fill")
        self.m_nb.add(self.m_map, text="Board")
        self.build_are()
        self.build_fil()
        self.build_map()
        self.m_nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.redraw()

    def add_scale (self, bar, lab, var, a, b, length=160):
        sc = tk.Scale(
            bar, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=length, variable=var, label=lab,
            command=lambda _v: self.redraw())
        sc.pack(side=tk.LEFT, padx=4)
        return sc

    def add_zoom (self, bar):
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        lab = tk.Label(bar, text=self.zoom_txt(), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        lab.pack(side=tk.LEFT, padx=10)
        return lab

    def add_cfg (self, bar, pick, drop):
        tk.Label(bar, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        drop.pack(side=tk.LEFT, padx=2)
        drop.bind("<Button-1>", lambda _e: drop.config(values=list_cfgs()))
        drop.bind("<<ComboboxSelected>>", self.on_load)
        tk.Button(bar, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Delete", width=8, command=self.on_del).pack(side=tk.LEFT, padx=2)

    def zoom_txt (self):
        return "Zoom %d%%" % int(self.m_zp)

    def zoom_brd_txt (self):
        return "Zoom %d%%" % int(self.m_bz)

    def build_are (self):
        bar = tk.Frame(self.m_are)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.add_scale(bar, "Inner", self.m_inn, 8, 96, 220)
        self.m_zl_are = self.add_zoom(bar)
        self.m_alb = tk.Label(bar, text="", anchor=tk.W)
        self.m_alb.pack(side=tk.LEFT, padx=10)
        bar2 = tk.Frame(self.m_are)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.m_acv = tk.StringVar(value="")
        self.m_acd = ttk.Combobox(bar2, textvariable=self.m_acv, values=list_cfgs(), width=16, state="readonly")
        self.add_cfg(bar2, self.m_acv, self.m_acd)
        self.m_can_are = tk.Canvas(self.m_are, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_can_are.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)

    def build_fil (self):
        bar = tk.Frame(self.m_fil)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Texture").pack(side=tk.LEFT, padx=(2, 2))
        dd = ttk.Combobox(bar, textvariable=self.m_tv, values=self.m_tl, width=22, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", self.on_tex)
        self.add_scale(bar, "Inner", self.m_inn, 8, 96, 140)
        self.add_scale(bar, "Scale", self.m_scl, 10, 200, 140)
        self.m_sfd = self.add_scale(bar, "Fill", self.m_fd, 0, 255, 120)
        self.m_sbb = self.add_scale(bar, "Edge", self.m_bb, 0, 255, 120)
        tk.Checkbutton(bar, text="AA", variable=self.m_aa, command=self.redraw).pack(side=tk.LEFT, padx=8)
        self.m_zl_fil = self.add_zoom(bar)
        bar3 = tk.Frame(self.m_fil)
        bar3.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.add_scale(bar3, "Brush", self.m_br, 1, 4, 140)
        self.add_scale(bar3, "Soft", self.m_sf, 1, 4, 140)
        self.add_scale(bar3, "Smooth", self.m_sm, 0, 100, 180)
        bar2 = tk.Frame(self.m_fil)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.m_sw = tk.Frame(bar2)
        self.m_sw.pack(side=tk.LEFT, padx=2)
        self.m_wc = tk.Canvas(bar2, width=WHEEL_N, height=WHEEL_N, bg="#202020", highlightthickness=0)
        self.m_wc.pack(side=tk.LEFT, padx=8)
        self.m_wc.bind("<Button-1>", self.on_wheel)
        self.m_wc.bind("<B1-Motion>", self.on_wheel)
        self.m_chip = tk.Label(bar2, text="      ", width=8, relief=tk.SUNKEN)
        self.m_chip.pack(side=tk.LEFT, padx=8)
        self.m_fcv = tk.StringVar(value="")
        self.m_fcd = ttk.Combobox(bar2, textvariable=self.m_fcv, values=list_cfgs(), width=16, state="readonly")
        self.add_cfg(bar2, self.m_fcv, self.m_fcd)
        tk.Button(
            bar2, text="Sheet", width=8, command=self.on_sheet, bg="#ffb0b0",
            activebackground="#ffc8c8").pack(side=tk.LEFT, padx=8)
        self.m_elb = tk.Label(bar2, text="", anchor=tk.W)
        self.m_elb.pack(side=tk.LEFT, padx=10)
        self.m_can_fil = tk.Canvas(self.m_fil, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_can_fil.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.draw_swatches()
        self.draw_wheel()
        self.tune_tone()

    def build_map (self):
        bar = tk.Frame(self.m_map)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Texture").pack(side=tk.LEFT, padx=(2, 2))
        dd = ttk.Combobox(bar, textvariable=self.m_gv, values=self.m_tl, width=22, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
        tk.Checkbutton(bar, text="Dots", variable=self.m_dot, command=self.redraw).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_bz_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_bz_in).pack(side=tk.LEFT, padx=2)
        self.m_zl_map = tk.Label(bar, text=self.zoom_brd_txt(), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        self.m_zl_map.pack(side=tk.LEFT, padx=10)
        self.m_mlb = tk.Label(bar, text="", anchor=tk.W)
        self.m_mlb.pack(side=tk.LEFT, padx=10)
        bar2 = tk.Frame(self.m_map)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.m_mcv = tk.StringVar(value="")
        self.m_mcd = ttk.Combobox(bar2, textvariable=self.m_mcv, values=list_cfgs(), width=16, state="readonly")
        self.add_cfg(bar2, self.m_mcv, self.m_mcd)
        body = tk.Frame(self.m_map)
        body.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        can = tk.Canvas(body, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        sx = tk.Scrollbar(body, orient=tk.HORIZONTAL, command=can.xview)
        sy = tk.Scrollbar(body, orient=tk.VERTICAL, command=can.yview)
        can.config(xscrollcommand=sx.set, yscrollcommand=sy.set)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        can.bind("<Button-1>", self.on_map_click)
        self.m_can_map = can

    def draw_swatches (self):
        for rgb in PLAY_RGB:
            btn = tk.Button(
                self.m_sw, text="", width=2, bg=hex_of(rgb), activebackground=hex_of(rgb),
                command=lambda c=rgb: self.on_swatch(c))
            btn.pack(side=tk.LEFT, padx=1)

    def draw_wheel (self):
        rgba = wheel_rgba(WHEEL_N)
        self.m_wph = ImageTk.PhotoImage(Image.fromarray(rgba, "RGBA"))
        self.m_wc.delete("all")
        self.m_wc.create_image(0, 0, image=self.m_wph, anchor=tk.NW)
        x, y = wheel_xy(self.m_rgb, WHEEL_N)
        self.m_wc.create_oval(x - 6, y - 6, x + 6, y + 6, outline="white", width=2)
        self.m_chip.config(bg=hex_of(self.m_rgb))

    def on_wheel (self, ev):
        self.m_rgb = wheel_pick(ev.x, ev.y, WHEEL_N)
        self.draw_wheel()
        self.redraw()

    def on_swatch (self, rgb):
        self.m_rgb = tuple(int(c) for c in rgb)
        self.draw_wheel()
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
        i = ZOOM_BRD.index(self.m_bz) if self.m_bz in ZOOM_BRD else 0
        self.m_bz = ZOOM_BRD[min(len(ZOOM_BRD) - 1, i + 1)]
        self.redraw()

    def on_bz_out (self):
        i = ZOOM_BRD.index(self.m_bz) if self.m_bz in ZOOM_BRD else 0
        self.m_bz = ZOOM_BRD[max(0, i - 1)]
        self.redraw()

    def on_tab (self, _e=None):
        self.redraw()

    def on_tex (self, _e=None):
        self.tune_tone()
        self.redraw()

    def tune_tone (self):
        room = tone_room(to_gray(self.tex_now()))
        self.m_sfd.config(to=room)
        self.m_sbb.config(to=room)
        self.m_fd.set(clampi(self.m_fd.get(), 0, room))
        self.m_bb.set(clampi(self.m_bb.get(), 0, room))

    def cfg_now (self):
        return {
            "inn": clampi(self.m_inn.get(), 8, 96), "tex": self.m_tv.get(), "gtex": self.m_gv.get(),
            "scl": clampi(self.m_scl.get(), 10, 200), "fd": clampi(self.m_fd.get(), 0, 255),
            "bb": clampi(self.m_bb.get(), 0, 255), "br": clampi(self.m_br.get(), 1, 4),
            "sf": clampi(self.m_sf.get(), 1, 4), "sm": clampi(self.m_sm.get(), 0, 100),
            "rgb": "%d,%d,%d" % tuple(int(c) for c in self.m_rgb), "aa": 1 if int(self.m_aa.get()) else 0}

    def apply_cfg (self, d):
        self.m_inn.set(clampi(d.get("inn", INN_DEF), 8, 96))
        if d.get("tex") in self.m_tex:
            self.m_tv.set(d["tex"])
        if d.get("gtex") in self.m_tex:
            self.m_gv.set(d["gtex"])
        self.m_scl.set(clampi(d.get("scl", SCL_DEF), 10, 200))
        self.m_fd.set(clampi(d.get("fd", FD_DEF), 0, 255))
        self.m_bb.set(clampi(d.get("bb", BB_DEF), 0, 255))
        self.m_br.set(clampi(d.get("br", BR_DEF), 1, 4))
        self.m_sf.set(clampi(d.get("sf", SF_DEF), 1, 4))
        self.m_sm.set(clampi(d.get("sm", SM_DEF), 0, 100))
        self.m_rgb = parse_rgb(d.get("rgb", ""), RGB_DEF)
        self.m_aa.set(1 if int(d.get("aa", 1)) else 0)
        self.tune_tone()
        self.draw_wheel()
        self.redraw()

    def on_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_cfg or "border1", parent=self.m_root))
        if not name:
            return
        write_cfg(cfg_path(name), self.cfg_now())
        self.m_cfg = name
        self.m_acv.set(name)
        self.m_fcv.set(name)
        self.m_mcv.set(name)
        self.m_acd.config(values=list_cfgs())
        self.m_fcd.config(values=list_cfgs())
        self.m_mcd.config(values=list_cfgs())

    def on_load (self, _e=None):
        tab = self.m_nb.index(self.m_nb.select())
        name = save_name(self.m_acv.get() if tab == 0 else (self.m_fcv.get() if tab == 1 else self.m_mcv.get()))
        path = cfg_path(name)
        if not name or not os.path.isfile(path):
            return
        self.m_cfg = name
        self.m_acv.set(name)
        self.m_fcv.set(name)
        self.m_mcv.set(name)
        self.apply_cfg(read_cfg(path))

    def on_del (self):
        name = save_name(self.m_cfg or self.m_acv.get() or self.m_fcv.get() or self.m_mcv.get())
        path = cfg_path(name)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete config %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_cfg == name:
            self.m_cfg = ""
        self.m_acv.set("")
        self.m_fcv.set("")
        self.m_mcv.set("")
        self.m_acd.config(values=list_cfgs())
        self.m_fcd.config(values=list_cfgs())
        self.m_mcd.config(values=list_cfgs())

    def tex_now (self):
        return load_rgb(self.m_tex.get(self.m_tv.get(), ""))

    def gtex_now (self):
        return load_rgb(self.m_tex.get(self.m_gv.get(), ""))

    def segs_now (self):
        key = (
            clampi(self.m_inn.get(), 8, 96), self.m_tv.get(), tuple(int(c) for c in self.m_rgb),
            clampi(self.m_scl.get(), 10, 200), clampi(self.m_fd.get(), 0, 255), clampi(self.m_bb.get(), 0, 255),
            1 if int(self.m_aa.get()) else 0, clampi(self.m_br.get(), 1, 4), clampi(self.m_sf.get(), 1, 4),
            clampi(self.m_sm.get(), 0, 100))
        if self.m_segk != key or self.m_segs is None:
            tex = self.tex_now()
            self.m_segs = paint_segs(key[0], tex, self.m_rgb, key[3], key[4], key[5], key[6], False, key[7], key[8], key[9])
            self.m_segb = paint_segs(key[0], tex, BLU_RGB, key[3], key[4], key[5], key[6], False, key[7], key[8], key[9])
            self.m_segk = key
        return self.m_segs

    def on_sheet (self):
        name = save_name(simpledialog.askstring(
            "Sheet", "Sheet name", initialvalue=self.m_cfg or "border1", parent=self.m_root))
        if not name:
            return
        inn, tex = self.m_inn.get(), self.tex_now()
        rgb, scl, fd, bb, aa = self.m_rgb, self.m_scl.get(), self.m_fd.get(), self.m_bb.get(), int(self.m_aa.get())
        br, sf, sm = self.m_br.get(), self.m_sf.get(), self.m_sm.get()
        cols = [paint_fill(inn, tex, rgb, scl, fd, bb, aa, False, k, br, sf, sm) for k in range(4)]
        grys = [paint_fill(inn, tex, rgb, scl, fd, bb, aa, True, k, br, sf, sm) for k in range(4)]
        root = os.path.join(out_dir(), name)
        os.makedirs(root, exist_ok=True)
        Image.fromarray(pack_sheet(cols), "RGBA").save(os.path.join(root, "border.png"))
        Image.fromarray(pack_sheet(grys), "RGBA").save(os.path.join(root, "border_gray.png"))
        w, h = cell_wh()
        with open(os.path.join(root, "sheets.cfg"), "w", encoding="utf-8") as f:
            f.write("sheet==4\ncell_w==%d\ncell_h==%d\nmargin==%d\ninn==%d\n" % (w, h, TILE_M, clampi(inn, 8, 96)))
            for i, lab in enumerate(AREA_TXT):
                f.write("%d==%s\n" % (i, lab))
        write_cfg(cfg_path(name), self.cfg_now())
        self.m_cfg = name
        self.m_acv.set(name)
        self.m_fcv.set(name)
        self.m_mcv.set(name)
        self.m_acd.config(values=list_cfgs())
        self.m_fcd.config(values=list_cfgs())
        self.m_mcd.config(values=list_cfgs())
        self.m_elb.config(text=root)

    def show (self, can, arr, pct=None):
        im = zoom_im(arr, self.m_zp if pct is None else pct)
        photo = ImageTk.PhotoImage(im)
        self.m_ph.append(photo)
        can.delete("all")
        can.create_image(8, 8, anchor=tk.NW, image=photo)
        can.config(scrollregion=(0, 0, im.size[0] + 16, im.size[1] + 16))

    def on_map_click (self, ev):
        z = max(1, int(self.m_bz) // 100)
        x = int((self.m_can_map.canvasx(ev.x) - 8) / float(z))
        y = int((self.m_can_map.canvasy(ev.y) - 8) / float(z))
        ix = hit_tile(x, y)
        if ix < 0:
            return
        r, c = divmod(ix, BOARD_N)
        self.m_own[r, c] = (int(self.m_own[r, c]) + 1) % 3
        self.redraw()

    def area_txt (self):
        inn = clampi(self.m_inn.get(), 8, 96)
        masks = seg_masks(inn)
        ns = [int(np.sum(masks[k])) for k in range(4)]
        return "Inner %d%%   %s" % (inn, "  ".join("%s %d" % (AREA_TXT[k], ns[k]) for k in range(4)))

    def redraw (self):
        self.m_ph = []
        txt = self.zoom_txt()
        self.m_zl_are.config(text=txt)
        self.m_zl_fil.config(text=txt)
        self.m_zl_map.config(text=self.zoom_brd_txt())
        self.m_alb.config(text=self.area_txt())
        n1 = int(np.sum(self.m_own == 1))
        n2 = int(np.sum(self.m_own == 2))
        self.m_mlb.config(text="P1 %d  P2 %d" % (n1, n2))
        tab = self.m_nb.index(self.m_nb.select())
        if tab == 0:
            self.show(self.m_can_are, paint_areas(self.m_inn.get()))
        elif tab == 1:
            rgba = paint_fill(
                self.m_inn.get(), self.tex_now(), self.m_rgb, self.m_scl.get(), self.m_fd.get(), self.m_bb.get(),
                int(self.m_aa.get()), False, -1, self.m_br.get(), self.m_sf.get(), self.m_sm.get())
            self.show(self.m_can_fil, rgba_show(rgba))
        else:
            segs = self.segs_now()
            img = paint_board(self.m_own, self.gtex_now(), segs, self.m_segb, self.m_rgb, int(self.m_dot.get()))
            self.show(self.m_can_map, img, self.m_bz)

    def run (self):
        self.m_root.mainloop()

def main ():
    BorderView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
