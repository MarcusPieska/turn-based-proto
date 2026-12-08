#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

import numpy as np
from PIL import Image

from header import UNIT_W, UNIT_H, TILE_DX, TILE_DY, MATE_N, OUT_ROOT, MAGENTA
from common import in_diam, ensure_dir

#================================================================================================================================#
#=> - Periodic Perlin (modulo grid) -
#================================================================================================================================#

PERIOD = MATE_N
FREQ = 8
NOISE_MAP = os.path.join(OUT_ROOT, "noise_map4.png")

def _fade (t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)

def build_grads (period=PERIOD, freq=FREQ, seed=0):
    n = int(period) * int(freq)
    rng = np.random.RandomState(int(seed))
    ang = rng.rand(n, n) * (2.0 * np.pi)
    return np.stack((np.cos(ang), np.sin(ang)), axis=-1).astype(np.float64)

def _grad_dot (grads, ix, iy, fx, fy):
    n = grads.shape[0]
    g = grads[iy % n, ix % n]
    return g[0] * fx + g[1] * fy

def sample_perlin (grads, x, y):
    x0 = int(np.floor(x))
    y0 = int(np.floor(y))
    fx = x - np.floor(x)
    fy = y - np.floor(y)
    u = _fade(fx)
    v = _fade(fy)
    n00 = _grad_dot(grads, x0, y0, fx, fy)
    n10 = _grad_dot(grads, x0 + 1, y0, fx - 1.0, fy)
    n01 = _grad_dot(grads, x0, y0 + 1, fx, fy - 1.0)
    n11 = _grad_dot(grads, x0 + 1, y0 + 1, fx - 1.0, fy - 1.0)
    a = n00 * (1.0 - u) + n10 * u
    b = n01 * (1.0 - u) + n11 * u
    return a * (1.0 - v) + b * v

def sample_uv (grads, bx, by, period=PERIOD, freq=FREQ):
    x = (bx % period) * freq
    y = (by % period) * freq
    return sample_perlin(grads, x, y)

def sample_tile (grads, r, c, w=UNIT_W, h=UNIT_H, period=PERIOD, freq=FREQ):
    out = np.zeros((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                continue
            bx = c + (x + 0.5) / w
            by = r + (y + 0.5) / h
            out[y, x] = sample_uv(grads, bx, by, period, freq)
    return out

def _to01 (v):
    return max(0.0, min(1.0, v * 0.5 + 0.5))

def tile_rgba (arr, w=UNIT_W, h=UNIT_H):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                continue
            g = int(_to01(float(arr[y, x])) * 255.0 + 0.5)
            px[x, y] = (g, g, g, 255)
    return img

#================================================================================================================================#
#=> - Diamond sheet -
#================================================================================================================================#

def _iso_xy (col, row):
    return (col - row) * TILE_DX, (col + row) * TILE_DY

def _cells (n):
    out = []
    for row in range(n):
        for col in range(n):
            out.append((col, row, _iso_xy(col, row)))
    out.sort(key=lambda t: (t[0] + t[1], -t[0]))
    return out

def _sheet_size (n, iw=UNIT_W, ih=UNIT_H):
    cells = _cells(n)
    xs = [x for _, _, (x, _) in cells]
    ys = [y for _, _, (_, y) in cells]
    pad = 0
    min_x = min(xs) - iw // 2
    min_y = min(ys) - ih // 2
    max_x = max(xs) + (iw - iw // 2)
    max_y = max(ys) + (ih - ih // 2)
    cw = max(1, max_x - min_x + pad * 2)
    ch = max(1, max_y - min_y + pad * 2)
    return cw, ch, min_x, min_y, pad, cells

def build_sheet (grads, n=PERIOD, period=PERIOD, freq=FREQ, w=UNIT_W, h=UNIT_H):
    cw, ch, min_x, min_y, pad, cells = _sheet_size(n, w, h)
    base = Image.new("RGBA", (cw, ch), (MAGENTA[0], MAGENTA[1], MAGENTA[2], 255))
    for col, row, (x, y) in cells:
        arr = sample_tile(grads, row, col, w, h, period, freq)
        src = tile_rgba(arr, w, h)
        ox = int((x - min_x) + pad - w // 2)
        oy = int((y - min_y) + pad - h // 2)
        base.alpha_composite(src, (ox, oy))
    return base

def save_sheet (path=None, seed=0, n=PERIOD, period=PERIOD, freq=FREQ):
    if path is None:
        path = NOISE_MAP
    ensure_dir(os.path.dirname(path))
    grads = build_grads(period, freq, seed)
    img = build_sheet(grads, n, period, freq)
    img.save(path)
    return path, img, grads

#================================================================================================================================#
