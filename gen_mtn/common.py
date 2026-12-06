#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import math
import os

import numpy as np
from PIL import Image

from header import (
    TILE_W, TILE_H, MAGENTA, NOISE_PATH, ROUND_CORNER_F,
    ANCHOR_DIAMOND, ANCHOR_ROUND_DIAMOND, ANCHOR_MIN_ELLIPS, ANCHOR_MAX_ELLIPS,
    ANCHOR_NS_ELLIPS)
import curve as curve_lib
import border_curve as border_lib

#================================================================================================================================#
#=> - Diamond -
#================================================================================================================================#

def in_diam (x, y, w=TILE_W, h=TILE_H):
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    if hw <= 0.0 or hh <= 0.0:
        return False
    return (abs(x - cx) / hw) + (abs(y - cy) / hh) <= 1.0

def make_mask (w=TILE_W, h=TILE_H):
    m = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if in_diam(x + 0.5, y + 0.5, w, h):
                m[y, x] = 255
    return m

def diam_pts (cx, cy, w, h):
    return [cx, cy - h * 0.5, cx + w * 0.5, cy, cx, cy + h * 0.5, cx - w * 0.5, cy]

def in_ellip (x, y, w=TILE_W, h=TILE_H, lim=1.0):
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    if hw <= 0.0 or hh <= 0.0:
        return False
    nx = (x - cx) / hw
    ny = (y - cy) / hh
    return (nx * nx + ny * ny) <= float(lim)

def in_ellip_min (x, y, w=TILE_W, h=TILE_H):
    return in_ellip(x, y, w, h, 0.5)

def in_ellip_max (x, y, w=TILE_W, h=TILE_H):
    return in_ellip(x, y, w, h, 1.0)

def make_ellip_mask (w=TILE_W, h=TILE_H, lim=1.0):
    m = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if in_ellip(x + 0.5, y + 0.5, w, h, lim):
                m[y, x] = 255
    return m

def in_ns_ellip (x, y, w=TILE_W, h=TILE_H):
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    if hw <= 0.0 or hh <= 0.0:
        return False
    nx = (x - cx) / hw
    ny = (y - cy) / hh
    if abs(nx) >= abs(ny):
        return (abs(nx) + abs(ny)) <= 1.0
    return (nx * nx + ny * ny) <= 0.5

def make_ns_mask (w=TILE_W, h=TILE_H):
    m = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if in_ns_ellip(x + 0.5, y + 0.5, w, h):
                m[y, x] = 255
    return m

def ns_ellip_pts (cx, cy, tw, th, n=72):
    hw, hh = tw * 0.5, th * 0.5
    out = []
    for i in range(n):
        ang = 2.0 * math.pi * float(i) / float(n)
        ux, uy = math.cos(ang), math.sin(ang)
        if abs(ux) >= abs(uy):
            s = 1.0 / (abs(ux) + abs(uy))
        else:
            s = math.sqrt(0.5 / (ux * ux + uy * uy))
        out.extend([cx + s * ux * hw, cy + s * uy * hh])
    return out

def in_round_diam (x, y, w=TILE_W, h=TILE_H, f=None):
    if f is None:
        f = ROUND_CORNER_F
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    if hw <= 0.0 or hh <= 0.0:
        return False
    nx = (x - cx) / hw
    ny = (y - cy) / hh
    if abs(nx) + abs(ny) > 1.0:
        return False
    lim = 1.0 - f
    r = f * math.sqrt(2.0)
    rr = r * r
    if ny < -lim:
        dy = ny - (-(1.0 - 2.0 * f))
        return (nx * nx + dy * dy) <= rr
    if ny > lim:
        dy = ny - (1.0 - 2.0 * f)
        return (nx * nx + dy * dy) <= rr
    if nx > lim:
        dx = nx - (1.0 - 2.0 * f)
        return (dx * dx + ny * ny) <= rr
    if nx < -lim:
        dx = nx - (-(1.0 - 2.0 * f))
        return (dx * dx + ny * ny) <= rr
    return True

def make_round_mask (w=TILE_W, h=TILE_H, f=None):
    m = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if in_round_diam(x + 0.5, y + 0.5, w, h, f):
                m[y, x] = 255
    return m

def round_diam_pts (cx, cy, tw, th, f=None, n=64):
    if f is None:
        f = ROUND_CORNER_F
    hw, hh = tw * 0.5, th * 0.5
    lim = 1.0 - f
    r = f * math.sqrt(2.0)
    c_off = 1.0 - 2.0 * f
    out = []

    def emit (nx, ny):
        out.extend([cx + nx * hw, cy + ny * hh])

    def arc (ocx, ocy, a0, a1, steps):
        for i in range(steps + 1):
            t = float(i) / float(steps)
            a = a0 + (a1 - a0) * t
            emit(ocx + r * math.cos(a), ocy + r * math.sin(a))

    n_edge = max(2, n // 8)
    n_arc = max(4, n // 4)
    for i in range(n_edge + 1):
        t = f + (lim - f) * float(i) / float(n_edge)
        emit(t, t - 1.0)
    arc(c_off, 0.0, -0.25 * math.pi, 0.25 * math.pi, n_arc)
    for i in range(1, n_edge + 1):
        t = f + (lim - f) * float(i) / float(n_edge)
        emit(1.0 - t, t)
    arc(0.0, c_off, 0.25 * math.pi, 0.75 * math.pi, n_arc)
    for i in range(1, n_edge + 1):
        t = f + (lim - f) * float(i) / float(n_edge)
        emit(-t, 1.0 - t)
    arc(-c_off, 0.0, 0.75 * math.pi, 1.25 * math.pi, n_arc)
    for i in range(1, n_edge + 1):
        t = f + (lim - f) * float(i) / float(n_edge)
        emit(t - 1.0, -t)
    arc(0.0, -c_off, 1.25 * math.pi, 1.75 * math.pi, n_arc)
    return out

#================================================================================================================================#
#=> - Noise sample -
#================================================================================================================================#

def sample_noise (noise, cx, cy, radius, w=TILE_W, h=TILE_H):
    nh, nw = noise.shape
    out = np.zeros((h, w), dtype=np.uint8)
    mask = make_mask(w, h)
    tcx, tcy = w * 0.5, h * 0.5
    outer = max(tcx, tcy)
    for y in range(h):
        for x in range(w):
            dx = (x + 0.5 - tcx) / outer
            dy = (y + 0.5 - tcy) / outer
            sx = int(round(cx + dx * radius))
            sy = int(round(cy + dy * radius))
            if 0 <= sx < nw and 0 <= sy < nh:
                out[y, x] = int(noise[sy, sx])
    return out, mask

#================================================================================================================================#
#=> - Peak overlay -
#================================================================================================================================#

def _edge_t (px, py, ux, uy, w, h, inside):
    lo, hi = 0.0, 1.0
    while inside(px + hi * ux, py + hi * uy, w, h) and hi < 10000.0:
        hi *= 2.0
    for _ in range(48):
        mid = (lo + hi) * 0.5
        if inside(px + mid * ux, py + mid * uy, w, h):
            lo = mid
        else:
            hi = mid
    return lo

def peak_overlay (px, py, w=TILE_W, h=TILE_H, anchor=ANCHOR_DIAMOND, line=None):
    ov = np.zeros((h, w), dtype=np.uint8)
    if line is None:
        line = curve_lib.default_pts()
    if anchor == ANCHOR_MAX_ELLIPS:
        mask = make_ellip_mask(w, h, 1.0)
        inside = in_ellip_max
    elif anchor == ANCHOR_MIN_ELLIPS:
        mask = make_mask(w, h)
        inside = in_ellip_min
    elif anchor == ANCHOR_NS_ELLIPS:
        mask = make_mask(w, h)
        inside = in_ns_ellip
    elif anchor == ANCHOR_ROUND_DIAMOND:
        mask = make_round_mask(w, h)
        inside = in_round_diam
    else:
        mask = make_mask(w, h)
        inside = in_diam
    if not inside(px, py, w, h):
        return ov, mask
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            if anchor == ANCHOR_NS_ELLIPS and not in_ns_ellip(x + 0.5, y + 0.5, w, h):
                ov[y, x] = 0
                continue
            dx = (x + 0.5) - px
            dy = (y + 0.5) - py
            dist = math.hypot(dx, dy)
            if dist < 1e-6:
                ov[y, x] = 255
                continue
            ux, uy = dx / dist, dy / dist
            te = _edge_t(px, py, ux, uy, w, h, inside)
            if te <= 1e-6:
                ov[y, x] = 0
            else:
                t = min(1.0, dist / te)
                fall = curve_lib.eval_line(line, 1.0 - t)
                ov[y, x] = int(max(0.0, min(255.0, 255.0 * fall + 0.5)))
    ix = int(max(0, min(w - 1, int(px))))
    iy = int(max(0, min(h - 1, int(py))))
    if mask[iy, ix]:
        ov[iy, ix] = 255
    return ov, mask

def combine (noise, overlay, mask):
    h, w = noise.shape
    out = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            out[y, x] = int((int(noise[y, x]) * int(overlay[y, x])) / 255.0 + 0.5)
    return norm_peak(out, mask)

#================================================================================================================================#
#=> - Border stripes -
#================================================================================================================================#

def diam_edge_u (x, y, w=TILE_W, h=TILE_H):
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    if hw <= 0.0 or hh <= 0.0:
        return 0.0
    nx = (x - cx) / hw
    ny = (y - cy) / hh
    s = abs(nx) + abs(ny)
    if s <= 1e-8:
        return 0.0
    nx, ny = nx / s, ny / s
    if nx >= 0.0 and ny <= 0.0:
        return max(0.0, min(1.0, nx))
    if nx >= 0.0 and ny >= 0.0:
        return max(0.0, min(1.0, ny))
    if nx <= 0.0 and ny >= 0.0:
        return max(0.0, min(1.0, -nx))
    return max(0.0, min(1.0, -ny))

def _diam_side (x, y, w=TILE_W, h=TILE_H):
    if not in_diam(x + 0.5, y + 0.5, w, h):
        return None
    edge = False
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        if not in_diam(x + dx + 0.5, y + dy + 0.5, w, h):
            edge = True
            break
    if not edge:
        return None
    cx, cy = w * 0.5, h * 0.5
    hw, hh = w * 0.5, h * 0.5
    nx = (x + 0.5 - cx) / hw
    ny = (y + 0.5 - cy) / hh
    s = abs(nx) + abs(ny)
    if s <= 1e-8:
        return None
    nx, ny = nx / s, ny / s
    if nx >= 0.0 and ny <= 0.0:
        return "ne"
    if nx >= 0.0 and ny >= 0.0:
        return "se"
    if nx <= 0.0 and ny >= 0.0:
        return "sw"
    return "nw"

def _prof_lookup (prof, key):
    if not prof:
        return 0.0
    if key in prof:
        return prof[key]
    keys = sorted(prof.keys())
    if key <= keys[0]:
        return prof[keys[0]]
    if key >= keys[-1]:
        return prof[keys[-1]]
    for i in range(len(keys) - 1):
        k0, k1 = keys[i], keys[i + 1]
        if key < k0 or key > k1:
            continue
        if k1 == k0:
            return prof[k0]
        t = float(key - k0) / float(k1 - k0)
        return prof[k0] + (prof[k1] - prof[k0]) * t
    return 0.0

def border_stripes (border_pts, w=TILE_W, h=TILE_H):
    mask = make_mask(w, h)
    acc = np.zeros((h, w), dtype=np.float64)
    prof_bl = {}
    for y in range(h):
        for x in range(w):
            if _diam_side(x, y, w, h) != "sw":
                continue
            b = border_lib.eval_line(border_pts, diam_edge_u(x + 0.5, y + 0.5, w, h))
            k = h * x + w * y
            if k not in prof_bl or b > prof_bl[k]:
                prof_bl[k] = b
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            acc[y, x] = _prof_lookup(prof_bl, h * x + w * y)
    prof_br = {}
    for y in range(h):
        for x in range(w):
            if _diam_side(x, y, w, h) != "se":
                continue
            b = border_lib.eval_line(border_pts, diam_edge_u(x + 0.5, y + 0.5, w, h))
            k = h * x - w * y
            if k not in prof_br or b > prof_br[k]:
                prof_br[k] = b
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            v = _prof_lookup(prof_br, h * x - w * y)
            if v > acc[y, x]:
                acc[y, x] = v
    out = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            out[y, x] = int(max(0.0, min(255.0, 255.0 * acc[y, x] + 0.5)))
    return out, mask

def norm_peak (height, mask, peak=255):
    out = height.copy()
    sel = mask > 0
    if not np.any(sel):
        return out
    mx = int(out[sel].max())
    if mx <= 0:
        return out
    scaled = out[sel].astype(np.float32) * (float(peak) / float(mx))
    out[sel] = np.clip(scaled + 0.5, 0, 255).astype(np.uint8)
    return out

def to_png (height, mask):
    h, w = height.shape
    img = Image.new("RGBA", (w, h), MAGENTA)
    px = img.load()
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            g = int(height[y, x])
            px[x, y] = (g, g, g, 255)
    return img

def ensure_dir (path):
    os.makedirs(path, exist_ok=True)

#================================================================================================================================#
