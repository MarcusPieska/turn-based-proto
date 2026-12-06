#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import math
import os

import numpy as np
from PIL import Image

from header import (
    TILE_W, TILE_H, MAGENTA, NOISE_PATH, ROUND_CORNER_F,
    HEIGHT_SMOOTH_R, HEIGHT_SMOOTH_N, LIFT_SCALE, BORDER_LIFT,
    MATE_N_BIT, MATE_E_BIT, MATE_S_BIT, MATE_W_BIT,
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

def edge_border_u (x, y, w=TILE_W, h=TILE_H, reps=1):
    u = diam_edge_u(x, y, w, h)
    reps = max(1, int(reps))
    if reps <= 1:
        return u
    t = u * float(reps)
    frag = t - math.floor(t)
    if frag <= 1e-9 and t > 0.0:
        return 1.0
    return max(0.0, min(1.0, frag))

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

def mate_mask_name (mask):
    mask = int(mask) & 15
    n = "N" if (mask & MATE_N_BIT) else "n"
    s = "S" if (mask & MATE_S_BIT) else "s"
    e = "E" if (mask & MATE_E_BIT) else "e"
    wch = "W" if (mask & MATE_W_BIT) else "w"
    return n + s + e + wch

def mate_mask_names ():
    return [mate_mask_name(m) for m in range(16)]

def mate_mask_from_name (name):
    name = str(name)
    if len(name) != 4:
        return 15
    m = 0
    if name[0] == "N":
        m |= MATE_N_BIT
    if name[1] == "S":
        m |= MATE_S_BIT
    if name[2] == "E":
        m |= MATE_E_BIT
    if name[3] == "W":
        m |= MATE_W_BIT
    return m

def _edge_prof (border_pts, w, h, side, reps):
    prof = {}
    for y in range(h):
        for x in range(w):
            if _diam_side(x, y, w, h) != side:
                continue
            b = border_lib.eval_line(border_pts, edge_border_u(x + 0.5, y + 0.5, w, h, reps))
            if side in ("sw", "ne"):
                k = h * x + w * y
            else:
                k = h * x - w * y
            if k not in prof or b > prof[k]:
                prof[k] = b
    return prof

def mate_bit_sides (mode=0):
    mode = int(mode) % 3
    if mode == 1:
        return (
            (MATE_N_BIT, "se"), (MATE_E_BIT, "ne"),
            (MATE_S_BIT, "nw"), (MATE_W_BIT, "sw"))
    if mode == 2:
        return (
            (MATE_N_BIT, "ne"), (MATE_E_BIT, "se"),
            (MATE_S_BIT, "sw"), (MATE_W_BIT, "nw"))
    return (
        (MATE_N_BIT, "nw"), (MATE_E_BIT, "sw"),
        (MATE_S_BIT, "se"), (MATE_W_BIT, "ne"))

def mate_mode_lab (mode=0):
    return ("fix", "nswp", "iso")[int(mode) % 3]

def border_stripes (border_pts, w=TILE_W, h=TILE_H, reps=1, mate_mask=15, mate_mode=0):
    mask = make_mask(w, h)
    acc = np.zeros((h, w), dtype=np.float64)
    reps = max(1, int(reps))
    mate_mask = int(mate_mask) & 15
    sides = []
    for bit, side in mate_bit_sides(mate_mode):
        if mate_mask & bit:
            fam = "bl" if side in ("sw", "ne") else "br"
            sides.append((side, fam))
    profs = {}
    for side, _fam in sides:
        profs[side] = _edge_prof(border_pts, w, h, side, reps)
    cx, cy = w * 0.5, h * 0.5
    hw, hh = max(w * 0.5, 1e-6), max(h * 0.5, 1e-6)
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            nx = ((x + 0.5) - cx) / hw
            ny = ((y + 0.5) - cy) / hh
            best = 0.0
            if "sw" in profs:
                t = 0.5 * (1.0 + nx - ny)
                if 0.0 <= t <= 0.5:
                    v = _prof_lookup(profs["sw"], h * x + w * y)
                    if v > best:
                        best = v
            if "ne" in profs:
                t = 0.5 * (1.0 - nx + ny)
                if 0.0 <= t <= 0.5:
                    v = _prof_lookup(profs["ne"], h * x + w * y)
                    if v > best:
                        best = v
            if "se" in profs:
                t = 0.5 * (1.0 - nx - ny)
                if 0.0 <= t <= 0.5:
                    v = _prof_lookup(profs["se"], h * x - w * y)
                    if v > best:
                        best = v
            if "nw" in profs:
                t = 0.5 * (1.0 + nx + ny)
                if 0.0 <= t <= 0.5:
                    v = _prof_lookup(profs["nw"], h * x - w * y)
                    if v > best:
                        best = v
            r = math.hypot(nx, ny)
            if r <= 0.5:
                u = 0.5 * (1.0 - r / 0.5)
                mv = border_lib.eval_line(border_pts, u)
                if mv > best:
                    best = mv
            acc[y, x] = best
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

def bake_dual_z (body, bord, mask, body_z=None, border_z=None):
    if body_z is None:
        body_z = LIFT_SCALE
    if border_z is None:
        border_z = BORDER_LIFT
    ref = max(float(border_z), 1e-6)
    k = float(body_z) / ref
    h, w = mask.shape
    out = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            rv = float(bord[y, x]) / 255.0
            bv = float(body[y, x]) / 255.0 * k
            v = min(1.0, rv + bv)
            out[y, x] = int(max(0.0, min(255.0, 255.0 * v + 0.5)))
    return out

def smooth_height (height, mask, rad=None, passes=None):
    if rad is None:
        rad = HEIGHT_SMOOTH_R
    if passes is None:
        passes = HEIGHT_SMOOTH_N
    rad = max(0, int(rad))
    passes = max(0, int(passes))
    if rad <= 0 or passes <= 0:
        return height.copy()
    out = height.astype(np.float64)
    h, w = out.shape
    for _ in range(passes):
        nxt = out.copy()
        for y in range(h):
            for x in range(w):
                if mask[y, x] == 0:
                    continue
                s, n = 0.0, 0
                for dy in range(-rad, rad + 1):
                    for dx in range(-rad, rad + 1):
                        yy, xx = y + dy, x + dx
                        if yy < 0 or xx < 0 or yy >= h or xx >= w:
                            continue
                        if mask[yy, xx] == 0:
                            continue
                        s += out[yy, xx]
                        n += 1
                if n > 0:
                    nxt[y, x] = s / float(n)
        out = nxt
    dst = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            if mask[y, x] == 0:
                continue
            dst[y, x] = int(max(0.0, min(255.0, out[y, x] + 0.5)))
    return dst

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
