#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os
import subprocess
import ctypes

import numpy as np
from PIL import Image

from header import (
    ROOT, OUT_ROOT, UNIT_W, UNIT_H, TILE_DX, TILE_DY, MATE_N, MAGENTA,
    LIFT_SCALE, DEF_LIGHT_DIR, LIGHT_DISTANCE_MULT, LIGHT_INTENSITY)
from common import ensure_dir, in_diam, make_mask
import mate_grad as mg
import grad_lib as gl
import curve as curve_lib

FABRIC = os.path.join(
    "/home/w/Projects/img-content/texture-grassland3",
    "colors-grassland3_palette_texture_blurred.png")

#================================================================================================================================#
#=> - Periodic Perlin -
#================================================================================================================================#

TILE = 400
VIEW = 800
FREQ = 16
SCALES = (0.6, 1.0, 1.6, 2.4, 3.3, 4.4)
PERIOD = MATE_N
DIAM_N = 16
LUT_N = 1024
GSIZES = (1, 2, 4)
Z_REF_W = 800
Z_CAM_AZIMUTH = 45.0
Z_CAM_ELEVATION = -8.0
Z_CAM_PARALLEL_SCALE = 0.55
Z_MESH_Z_MULT = 0.45
Z_PLOT_W = 1100
Z_PLOT_H = 800
Z_BG = "dimgray"
NOISE_PATH = os.path.join(OUT_ROOT, "rect_noise400.png")
DIAM_PATH = os.path.join(OUT_ROOT, "rect_noise_diam8.png")
NOISE_DIR = os.path.join(OUT_ROOT, "rect_noise_scales-s1")
NOISE_DIR_S2 = os.path.join(OUT_ROOT, "rect_noise_scales-s2")
NOISE_DIR_S4 = os.path.join(OUT_ROOT, "rect_noise_scales-s4")
NOISE_SETS = ((1, 0, NOISE_DIR), (2, 1, NOISE_DIR_S2), (4, 2, NOISE_DIR_S4))
_LIB = None
_TILE_CACHE = {}

def freq_for_scale (scale, base=FREQ):
    return max(1, int(round(float(base) / float(scale))))

def _fade (t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)

def build_grads (freq=FREQ, seed=0):
    n = int(freq)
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

def _to01 (v):
    return max(0.0, min(1.0, v * 0.5 + 0.5))

#================================================================================================================================#
#=> - C lib -
#================================================================================================================================#

def _so_path ():
    return os.path.join(ROOT, "rect_noise_c.so")

def _compile_lib ():
    src = os.path.join(ROOT, "rect_noise_c.c")
    so = _so_path()
    subprocess.check_call([
        "gcc", "-shared", "-fPIC", "-O2", "-o", so, src, "-lm"])
    return so

def _ensure_lib_bin ():
    so = _so_path()
    src = os.path.join(ROOT, "rect_noise_c.c")
    if os.path.isfile(so) and os.path.getmtime(so) >= os.path.getmtime(src):
        return so
    return _compile_lib()

def get_lib ():
    global _LIB
    if _LIB is not None:
        return _LIB
    try:
        so = _ensure_lib_bin()
    except Exception:
        return None
    try:
        lib = ctypes.CDLL(so)
        c_d = ctypes.POINTER(ctypes.c_double)
        c_u8 = ctypes.POINTER(ctypes.c_uint8)
        lib.rn_build_tile.argtypes = [c_d, ctypes.c_int, ctypes.c_int, c_d]
        lib.rn_build_tile.restype = None
        lib.rn_extract_quad.argtypes = [c_d, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_d]
        lib.rn_extract_quad.restype = None
        lib.rn_assemble_supp.argtypes = [c_d, c_d, c_d, c_d, ctypes.c_int, ctypes.c_int, c_d]
        lib.rn_assemble_supp.restype = None
        lib.rn_noise_tile.argtypes = [
            c_d, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, c_d]
        lib.rn_noise_tile.restype = None
        lib.rn_blend_noise.argtypes = [
            c_d, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_d,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, c_d]
        lib.rn_blend_noise.restype = None
        lib.rn_combine_tile.argtypes = [
            c_d, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_d, c_d,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, c_d, ctypes.c_int, c_d]
        lib.rn_combine_tile.restype = None
        lib.rn_diam_rgba.argtypes = [
            c_d, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_u8]
        lib.rn_diam_rgba.restype = None
        lib.rn_stamp_rgba.argtypes = [
            c_u8, ctypes.c_int, ctypes.c_int, c_u8, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int]
        lib.rn_stamp_rgba.restype = None
        lib.rn_stamp_height.argtypes = [
            c_d, ctypes.c_int, ctypes.c_int, c_d, c_u8, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int]
        lib.rn_stamp_height.restype = None
        lib.rn_max_heights.argtypes = [
            c_d, c_u8, c_d, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_double, c_d, c_u8]
        lib.rn_max_heights.restype = None
        lib.rn_sheet_rgba.argtypes = [
            c_d, c_u8, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, c_u8]
        lib.rn_sheet_rgba.restype = None
        _LIB = lib
        return _LIB
    except Exception:
        return None

def _as_f64 (a):
    return np.ascontiguousarray(a, dtype=np.float64)

def _as_u8 (a):
    return np.ascontiguousarray(a, dtype=np.uint8)

def _ptr (a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))

def _uptr (a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8))

def _pack_layers (arrs):
    layers = [_as_f64(a) for a in arrs]
    ah, aw = layers[0].shape
    stacked = np.stack(layers, axis=0)
    return _as_f64(stacked), aw, ah, len(layers)

#================================================================================================================================#
#=> - Tile cache -
#================================================================================================================================#

def build_tile_py (grads, size=TILE, freq=FREQ):
    out = np.zeros((size, size), dtype=np.float64)
    for y in range(size):
        for x in range(size):
            px = (x + 0.5) / size * freq
            py = (y + 0.5) / size * freq
            out[y, x] = sample_perlin(grads, px, py)
    return out

def build_tile (grads, size=TILE, freq=FREQ):
    lib = get_lib()
    out = np.zeros((size, size), dtype=np.float64)
    if lib is None:
        return build_tile_py(grads, size, freq)
    g = _as_f64(grads.reshape(-1))
    lib.rn_build_tile(_ptr(g), int(freq), int(size), _ptr(out))
    return out

def cached_tile (seed, size=TILE, freq=FREQ):
    key = (int(seed), int(size), int(freq))
    hit = _TILE_CACHE.get(key)
    if hit is not None:
        return hit
    grads = build_grads(freq, seed)
    arr = build_tile(grads, size, freq)
    _TILE_CACHE[key] = (arr, grads)
    return _TILE_CACHE[key]

def scale_tag (scale):
    return ("%.1f" % float(scale)).replace(".", "p")

def scale_path (scale, seed=0, out_dir=None):
    d = NOISE_DIR if out_dir is None else out_dir
    return os.path.join(d, "noise_s%s_seed%d.png" % (scale_tag(scale), int(seed)))

def scale_path_eq (scale, seed=0, out_dir=None):
    d = NOISE_DIR if out_dir is None else out_dir
    return os.path.join(d, "noise_s%s_seed%d_eq.png" % (scale_tag(scale), int(seed)))

def _tool_src ():
    return os.path.join(ROOT, "gen_noise_maps.c")

def _tool_bin ():
    return os.path.join(ROOT, "gen_noise_maps")

def _compile_tool ():
    subprocess.check_call([
        "gcc", "-O2", "-o", _tool_bin(), _tool_src(), "-lm"])
    return _tool_bin()

def _ensure_tool ():
    bin_path = _tool_bin()
    src = _tool_src()
    if os.path.isfile(bin_path):
        if os.path.getmtime(bin_path) >= os.path.getmtime(src):
            return bin_path
    return _compile_tool()

def maps_ready (seed, scales=SCALES, out_dir=None):
    d = NOISE_DIR if out_dir is None else out_dir
    for s in scales:
        if not os.path.isfile(scale_path(s, seed, d)):
            return False
        if not os.path.isfile(scale_path_eq(s, seed, d)):
            return False
    return True

def _pgm_to_png (pgm, png):
    img = Image.open(pgm).convert("L")
    img.save(png)
    try:
        os.remove(pgm)
    except OSError:
        pass

def run_gen_maps (seed=0, size=TILE, base_freq=FREQ, out_dir=None):
    d = NOISE_DIR if out_dir is None else out_dir
    ensure_dir(d)
    bin_path = _ensure_tool()
    subprocess.check_call([
        bin_path, d, str(int(seed)), str(int(size)), str(int(base_freq))])
    for s in SCALES:
        tag = scale_tag(s)
        base = os.path.join(d, "noise_s%s_seed%d" % (tag, int(seed)))
        _pgm_to_png(base + ".pgm", base + ".png")
        _pgm_to_png(base + "_eq.pgm", base + "_eq.png")

def ensure_maps_dir (out_dir, seed=0, size=TILE, base_freq=FREQ, scales=SCALES):
    ensure_dir(out_dir)
    if maps_ready(seed, scales, out_dir):
        return False
    run_gen_maps(seed, size, base_freq, out_dir)
    return True

def ensure_maps (seed=0, size=TILE, base_freq=FREQ, scales=SCALES):
    ran = ensure_maps_dir(NOISE_DIR, seed, size, base_freq, scales)
    for _tag, set_seed, out_dir in NOISE_SETS:
        if out_dir == NOISE_DIR and int(set_seed) == int(seed):
            continue
        if ensure_maps_dir(out_dir, set_seed, size, base_freq, scales):
            ran = True
    return ran

def load_noise_png (path):
    img = Image.open(path).convert("L")
    a = np.asarray(img, dtype=np.float64) / 255.0
    return a * 2.0 - 1.0

def cached_layers (seed, size=TILE, base_freq=FREQ, scales=SCALES, equalized=False, out_dir=None):
    d = NOISE_DIR if out_dir is None else out_dir
    ensure_maps(seed, size, base_freq, scales)
    out = []
    for s in scales:
        freq = freq_for_scale(s, base_freq)
        kind = "eq" if equalized else "lin"
        key = (int(seed), int(size), int(freq), kind, d)
        hit = _TILE_CACHE.get(key)
        if hit is not None:
            arr, grads = hit
        else:
            path = scale_path_eq(s, seed, d) if equalized else scale_path(s, seed, d)
            arr = load_noise_png(path)
            grads = build_grads(freq, seed)
            _TILE_CACHE[key] = (arr, grads)
        out.append((float(s), arr, grads, freq))
    return out

def clear_tile_cache ():
    _TILE_CACHE.clear()

def tile_to_img (arr):
    h, w = arr.shape
    img = Image.new("L", (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = int(_to01(float(arr[y, x])) * 255.0 + 0.5)
    return img

def build_view (arr, view=VIEW, tile=TILE):
    img = tile_to_img(arr)
    out = Image.new("L", (view, view))
    reps = view // tile
    for ry in range(reps):
        for rx in range(reps):
            out.paste(img, (rx * tile, ry * tile))
    return out

def save_tile (path=None, seed=0, size=TILE, freq=FREQ):
    if path is None:
        path = NOISE_PATH
    ensure_dir(os.path.dirname(path))
    ensure_maps(seed, size, freq, SCALES)
    layers = cached_layers(seed, size, freq, SCALES)
    paths = []
    arr1, grads1 = None, None
    for scale, arr, grads, f in layers:
        p = scale_path(scale, seed)
        paths.append(p)
        paths.append(scale_path_eq(scale, seed))
        if abs(scale - 1.0) < 1e-9:
            arr1, grads1 = arr, grads
            Image.open(p).convert("L").save(path)
    if arr1 is None:
        arr1, grads1 = layers[0][1], layers[0][2]
        Image.open(scale_path(layers[0][0], seed)).convert("L").save(path)
    return path, paths, arr1, grads1

#================================================================================================================================#
#=> - Curve LUT -
#================================================================================================================================#

def bake_curve_lut (pts=None, n=LUT_N):
    if pts is None:
        pts = curve_lib.default_pts()
    pts = curve_lib.clamp_pts(pts)
    out = np.zeros(n, dtype=np.float64)
    for i in range(n):
        u = 0.0 if n <= 1 else float(i) / float(n - 1)
        out[i] = float(curve_lib.eval_line(pts, u))
    return out

def apply_lut (v, lut):
    n = len(lut)
    if n <= 1:
        return float(v)
    v = max(0.0, min(1.0, float(v)))
    x = v * (n - 1)
    i0 = int(np.floor(x))
    i1 = min(n - 1, i0 + 1)
    t = x - i0
    return float(lut[i0] * (1.0 - t) + lut[i1] * t)

#================================================================================================================================#
#=> - Diamond projection -
#================================================================================================================================#

def _blit (arr, sx, sy):
    h, w = arr.shape
    if sx < 0.0 or sy < 0.0 or sx >= w - 1 or sy >= h - 1:
        x = int(max(0, min(w - 1, int(round(sx)))))
        y = int(max(0, min(h - 1, int(round(sy)))))
        return float(arr[y, x])
    x0 = int(np.floor(sx))
    y0 = int(np.floor(sy))
    fx = sx - x0
    fy = sy - y0
    v00 = arr[y0, x0]
    v10 = arr[y0, min(x0 + 1, w - 1)]
    v01 = arr[min(y0 + 1, h - 1), x0]
    v11 = arr[min(y0 + 1, h - 1), min(x0 + 1, w - 1)]
    a = v00 * (1.0 - fx) + v10 * fx
    b = v01 * (1.0 - fx) + v11 * fx
    return a * (1.0 - fy) + b * fy

def sample_arr_uv (arr, bx, by, period=PERIOD):
    h, w = arr.shape
    sx = ((bx % period) / period) * w
    sy = ((by % period) / period) * h
    if sx >= w:
        sx -= w
    if sy >= h:
        sy -= h
    return _blit(arr, sx, sy)

def _board_uv (r, c, x, y, w=UNIT_W, h=UNIT_H, dx=TILE_DX, dy=TILE_DY):
    tcx, tcy = w * 0.5, h * 0.5
    ix = (c - r) * dx + (x + 0.5 - tcx)
    iy = (c + r) * dy + (y + 0.5 - tcy)
    bx = 0.5 * (ix / dx + iy / dy)
    by = 0.5 * (iy / dy - ix / dx)
    return bx, by

def sample_diam_tile (arr, r, c, w=UNIT_W, h=UNIT_H, period=PERIOD, dx=TILE_DX, dy=TILE_DY):
    out = np.zeros((h, w), dtype=np.float64)
    for y in range(h):
        for x in range(w):
            if not in_diam(x + 0.5, y + 0.5, w, h):
                continue
            bx, by = _board_uv(r, c, x, y, w, h, dx, dy)
            out[y, x] = sample_arr_uv(arr, bx, by, period)
    return out

def extract_quad (src, q):
    h, w = src.shape
    out = np.zeros((h, w), dtype=np.float64)
    lib = get_lib()
    a = _as_f64(src)
    if lib is None:
        for y in range(h):
            for x in range(w):
                if not in_diam(x + 0.5, y + 0.5, w, h):
                    continue
                nx = ((x + 0.5) - w * 0.5) / max(w * 0.5, 1e-6)
                ny = ((y + 0.5) - h * 0.5) / max(h * 0.5, 1e-6)
                if abs(nx) >= abs(ny):
                    qq = 1 if nx >= 0.0 else 3
                else:
                    qq = 2 if ny >= 0.0 else 0
                out[y, x] = float(a[y, x]) if qq == q else 1.0
        return out
    lib.rn_extract_quad(_ptr(a), int(w), int(h), int(q), _ptr(out))
    return out

def assemble_supp (quads4, w, h):
    out = np.zeros((h, w), dtype=np.float64)
    lib = get_lib()
    ptrs = []
    keep = []
    for q in quads4:
        if q is None:
            ptrs.append(ctypes.POINTER(ctypes.c_double)())
        else:
            a = _as_f64(q)
            keep.append(a)
            ptrs.append(_ptr(a))
    if lib is None:
        mask = make_mask(w, h) > 0
        out = np.where(mask, 1.0, 0.0)
        for q in quads4:
            if q is None:
                continue
            out = np.where(mask, np.minimum(out, q), 0.0)
        return out
    lib.rn_assemble_supp(ptrs[0], ptrs[1], ptrs[2], ptrs[3], int(w), int(h), _ptr(out))
    return out

def _diam_rgba (val_arr, w=UNIT_W, h=UNIT_H, unit01=False, cmap=None):
    lib = get_lib()
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    a = _as_f64(val_arr)
    if lib is None:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        px = img.load()
        for y in range(h):
            for x in range(w):
                if not in_diam(x + 0.5, y + 0.5, w, h):
                    continue
                v = float(a[y, x])
                if not unit01:
                    v = _to01(v)
                v = max(0.0, min(1.0, v))
                if cmap == "br":
                    r = int(v * 255.0 + 0.5)
                    b = int((1.0 - v) * 255.0 + 0.5)
                    g = int(min(v, 1.0 - v) * 80.0 + 0.5)
                    px[x, y] = (r, g, b, 255)
                else:
                    g = int(v * 255.0 + 0.5)
                    px[x, y] = (g, g, g, 255)
        return img
    lib.rn_diam_rgba(
        _ptr(a), int(w), int(h), 1 if unit01 else 0, 1 if cmap == "br" else 0, _uptr(rgba))
    return Image.fromarray(rgba, "RGBA")

def noise01_tile_py (arr, r, c, w=UNIT_W, h=UNIT_H, period=PERIOD, dx=TILE_DX, dy=TILE_DY):
    noise = sample_diam_tile(arr, r, c, w, h, period, dx, dy)
    mask = make_mask(w, h) > 0
    return np.where(mask, np.clip(noise * 0.5 + 0.5, 0.0, 1.0), 0.0)

def noise01_tile (arr, r, c, w=UNIT_W, h=UNIT_H, period=PERIOD, dx=TILE_DX, dy=TILE_DY):
    lib = get_lib()
    if lib is None:
        return noise01_tile_py(arr, r, c, w, h, period, dx, dy)
    out = np.zeros((h, w), dtype=np.float64)
    a = _as_f64(arr)
    lib.rn_noise_tile(
        _ptr(a), int(a.shape[1]), int(a.shape[0]),
        int(w), int(h),
        int(r), int(c), int(period),
        int(dx), int(dy),
        _ptr(out))
    return out

def dividers_equal (n):
    if n <= 1:
        return []
    return [float(i) / float(n) for i in range(1, n)]

def weights_from_dividers (divs, n=None):
    if n is None:
        n = len(divs) + 1
    if n <= 0:
        return []
    if n == 1:
        return [1.0]
    pts = [0.0] + [max(0.0, min(1.0, float(d))) for d in divs] + [1.0]
    for i in range(1, len(pts)):
        if pts[i] < pts[i - 1]:
            pts[i] = pts[i - 1]
    return [pts[i + 1] - pts[i] for i in range(n)]

def blend_noise01 (arrs, r, c, w=UNIT_W, h=UNIT_H, period=PERIOD, weights=None,
                   dx=TILE_DX, dy=TILE_DY):
    if not arrs:
        return np.zeros((h, w), dtype=np.float64)
    if weights is None:
        weights = [1.0 / float(len(arrs))] * len(arrs)
    lib = get_lib()
    packed, aw, ah, nlay = _pack_layers(arrs)
    wts = _as_f64(np.asarray(weights, dtype=np.float64))
    out = np.zeros((h, w), dtype=np.float64)
    if lib is None:
        acc = np.zeros((h, w), dtype=np.float64)
        wsum = 0.0
        for arr, wt in zip(arrs, weights):
            wt = float(wt)
            if wt <= 0.0:
                continue
            acc += noise01_tile(arr, r, c, w, h, period, dx, dy) * wt
            wsum += wt
        if wsum <= 1e-12:
            return out
        return acc / wsum if abs(wsum - 1.0) > 1e-9 else acc
    lib.rn_blend_noise(
        _ptr(packed), int(aw), int(ah), int(nlay), _ptr(wts),
        int(w), int(h), int(r), int(c), int(period), int(dx), int(dy), _ptr(out))
    return out

def combine_tile (arrs, board, grads, quads, r, c, lut=None, w=UNIT_W, h=UNIT_H, period=PERIOD,
                  weights=None, dx=TILE_DX, dy=TILE_DY):
    if not isinstance(arrs, (list, tuple)):
        arrs = [arrs]
    if weights is None:
        weights = [1.0 / float(len(arrs))] * len(arrs)
    bn = len(board)
    supp = mg.assemble_cell(board, r % bn, c % bn, grads, quads)
    lib = get_lib()
    packed, aw, ah, nlay = _pack_layers(arrs)
    wts = _as_f64(np.asarray(weights, dtype=np.float64))
    out = np.zeros((h, w), dtype=np.float64)
    s = _as_f64(supp)
    if lut is None:
        lut_arr = None
        nlut = 0
        lut_ptr = ctypes.POINTER(ctypes.c_double)()
    else:
        lut_arr = _as_f64(lut)
        nlut = int(lut_arr.shape[0])
        lut_ptr = _ptr(lut_arr)
    if lib is None:
        n01 = blend_noise01(arrs, r, c, w, h, period, weights, dx, dy)
        mask = make_mask(w, h) > 0
        out = np.where(mask, n01 * np.clip(s, 0.0, 1.0), 0.0)
        if lut is None:
            return out
        for y in range(h):
            for x in range(w):
                if mask[y, x]:
                    out[y, x] = apply_lut(out[y, x], lut)
        return out
    lib.rn_combine_tile(
        _ptr(packed), int(aw), int(ah), int(nlay), _ptr(wts), _ptr(s),
        int(w), int(h), int(r), int(c), int(period), int(dx), int(dy),
        lut_ptr, int(nlut), _ptr(out))
    return out

def gsize_params (gsize=1):
    g = int(gsize)
    if g not in GSIZES:
        g = 1
    return {
        "gsize": g,
        "n": DIAM_N // g,
        "w": UNIT_W * g,
        "h": UNIT_H * g,
        "dx": TILE_DX * g,
        "dy": TILE_DY * g,
    }

def _iso_xy (col, row, dx=TILE_DX, dy=TILE_DY):
    return (col - row) * dx, (col + row) * dy

def _cells (n, dx=TILE_DX, dy=TILE_DY):
    out = []
    for row in range(n):
        for col in range(n):
            out.append((col, row, _iso_xy(col, row, dx, dy)))
    out.sort(key=lambda t: (t[0] + t[1], -t[0]))
    return out

def _sheet_size (n, iw=UNIT_W, ih=UNIT_H, dx=None, dy=None):
    if dx is None:
        dx = iw // 2
    if dy is None:
        dy = ih // 2
    cells = _cells(n, dx, dy)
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

def build_diam_sheet (arrs, n=DIAM_N, period=PERIOD, w=UNIT_W, h=UNIT_H,
                      board=None, grads=None, quads=None, lut=None, cmap=None, weights=None,
                      dx=None, dy=None):
    if not isinstance(arrs, (list, tuple)):
        arrs = [arrs]
    if dx is None:
        dx = w // 2
    if dy is None:
        dy = h // 2
    cw, ch, min_x, min_y, pad, cells = _sheet_size(n, w, h, dx, dy)
    use_mate = board is not None and grads is not None
    if use_mate and quads is None:
        quads = gl._cache_quads(grads)
    if cmap is None and use_mate:
        cmap = "br"
    lib = get_lib()
    if lib is not None:
        sheet = np.empty((ch, cw, 4), dtype=np.uint8)
        sheet[:, :, 0] = MAGENTA[0]
        sheet[:, :, 1] = MAGENTA[1]
        sheet[:, :, 2] = MAGENTA[2]
        sheet[:, :, 3] = 255
        sheet = _as_u8(sheet)
        for col, row, (x, y) in cells:
            if use_mate:
                vals = combine_tile(
                    arrs, board, grads, quads, row, col, lut, w, h, period, weights, dx, dy)
            else:
                vals = blend_noise01(arrs, row, col, w, h, period, weights, dx, dy)
            rgba = np.zeros((h, w, 4), dtype=np.uint8)
            lib.rn_diam_rgba(
                _ptr(_as_f64(vals)), int(w), int(h), 1, 1 if cmap == "br" else 0, _uptr(rgba))
            ox = int((x - min_x) + pad - w // 2)
            oy = int((y - min_y) + pad - h // 2)
            lib.rn_stamp_rgba(_uptr(rgba), int(w), int(h), _uptr(sheet), int(cw), int(ch), ox, oy)
        return Image.fromarray(sheet, "RGBA")
    base = Image.new("RGBA", (cw, ch), (MAGENTA[0], MAGENTA[1], MAGENTA[2], 255))
    for col, row, (x, y) in cells:
        if use_mate:
            vals = combine_tile(
                arrs, board, grads, quads, row, col, lut, w, h, period, weights, dx, dy)
        else:
            vals = blend_noise01(arrs, row, col, w, h, period, weights, dx, dy)
        src = _diam_rgba(vals, w, h, unit01=True, cmap=cmap)
        ox = int((x - min_x) + pad - w // 2)
        oy = int((y - min_y) + pad - h // 2)
        base.alpha_composite(src, (ox, oy))
    return base

def save_diam (arrs, path=None, n=DIAM_N, period=PERIOD, board=None, grads=None, lut=None,
               weights=None, w=UNIT_W, h=UNIT_H, dx=None, dy=None):
    if path is None:
        path = DIAM_PATH
    ensure_dir(os.path.dirname(path))
    img = build_diam_sheet(
        arrs, n, period, w, h, board=board, grads=grads, lut=lut, weights=weights, dx=dx, dy=dy)
    img.save(path)
    return path, img

def build_diam_height (arrs, n=DIAM_N, period=PERIOD, w=UNIT_W, h=UNIT_H,
                       board=None, grads=None, quads=None, lut=None, weights=None,
                       dx=None, dy=None):
    if not isinstance(arrs, (list, tuple)):
        arrs = [arrs]
    if dx is None:
        dx = w // 2
    if dy is None:
        dy = h // 2
    cw, ch, min_x, min_y, pad, cells = _sheet_size(n, w, h, dx, dy)
    height = np.zeros((ch, cw), dtype=np.float64)
    mask = np.zeros((ch, cw), dtype=np.uint8)
    use_mate = board is not None and grads is not None
    if use_mate and quads is None:
        quads = gl._cache_quads(grads)
    lib = get_lib()
    for col, row, (x, y) in cells:
        if use_mate:
            vals = combine_tile(
                arrs, board, grads, quads, row, col, lut, w, h, period, weights, dx, dy)
        else:
            vals = blend_noise01(arrs, row, col, w, h, period, weights, dx, dy)
        ox = int((x - min_x) + pad - w // 2)
        oy = int((y - min_y) + pad - h // 2)
        if lib is not None:
            lib.rn_stamp_height(
                _ptr(_as_f64(vals)), int(w), int(h),
                _ptr(height), _uptr(mask), int(cw), int(ch), ox, oy)
            continue
        dm = make_mask(w, h) > 0
        for py in range(h):
            for px in range(w):
                if not dm[py, px]:
                    continue
                xx, yy = ox + px, oy + py
                if 0 <= xx < cw and 0 <= yy < ch:
                    height[yy, xx] = float(vals[py, px])
                    mask[yy, xx] = 255
    return height, mask

def max_combine_heights (heights, masks, scales, add_back=0.0):
    nmaps = len(heights)
    if nmaps == 0:
        return None, None
    t = max(0.0, min(1.0, float(add_back)))
    if nmaps == 1:
        sc = float(scales[0]) if scales else 1.0
        h = _as_f64(heights[0]) * sc
        m = _as_u8(masks[0])
        return h, m
    ch, cw = heights[0].shape
    stacked_h = _as_f64(np.stack([_as_f64(h) for h in heights], axis=0))
    stacked_m = _as_u8(np.stack([_as_u8(m) for m in masks], axis=0))
    sc = _as_f64(np.asarray(scales, dtype=np.float64))
    out_h = np.zeros((ch, cw), dtype=np.float64)
    out_m = np.zeros((ch, cw), dtype=np.uint8)
    lib = get_lib()
    if lib is None:
        best = np.zeros((ch, cw), dtype=np.float64)
        total = np.zeros((ch, cw), dtype=np.float64)
        any_on = np.zeros((ch, cw), dtype=np.bool_)
        for i in range(nmaps):
            v = stacked_h[i] * float(sc[i])
            on = stacked_m[i] > 0
            total = np.where(on, total + v, total)
            take = on & ((~any_on) | (v > best))
            best = np.where(take, v, best)
            any_on = any_on | on
        out_h = np.where(any_on, best + t * (total - best), 0.0)
        out_m = np.where(any_on, 255, 0).astype(np.uint8)
        return out_h, out_m
    lib.rn_max_heights(
        _ptr(stacked_h), _uptr(stacked_m), _ptr(sc), int(nmaps),
        int(cw), int(ch), float(t), _ptr(out_h), _uptr(out_m))
    return out_h, out_m

def sheet_from_height (height, mask, cmap="br"):
    ch, cw = height.shape
    rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    lib = get_lib()
    h = _as_f64(height)
    m = _as_u8(mask)
    if lib is None:
        img = Image.new("RGBA", (cw, ch), MAGENTA)
        px = img.load()
        for y in range(ch):
            for x in range(cw):
                if m[y, x] == 0:
                    continue
                v = max(0.0, min(1.0, float(h[y, x])))
                if cmap == "br":
                    r = int(v * 255.0 + 0.5)
                    b = int((1.0 - v) * 255.0 + 0.5)
                    g = int(min(v, 1.0 - v) * 80.0 + 0.5)
                    px[x, y] = (r, g, b, 255)
                else:
                    g = int(v * 255.0 + 0.5)
                    px[x, y] = (g, g, g, 255)
        return img
    lib.rn_sheet_rgba(
        _ptr(h), _uptr(m), int(cw), int(ch), 1 if cmap == "br" else 0,
        ctypes.c_uint8(MAGENTA[0]), ctypes.c_uint8(MAGENTA[1]), ctypes.c_uint8(MAGENTA[2]),
        _uptr(rgba))
    return Image.fromarray(rgba, "RGBA")

def z_height_scale (slider, gsize=1):
    return float(slider) * float(gsize) * float(Z_REF_W)

def _fill_edge_height (height, mask, passes=2):
    h = np.asarray(height, dtype=np.float64).copy()
    src_ok = np.asarray(mask) > 0
    sh = h.shape
    shifts = (
        (-1, 0), (1, 0), (0, -1), (0, 1),
        (-1, -1), (-1, 1), (1, -1), (1, 1))
    for _ in range(max(1, int(passes))):
        acc = np.zeros(sh, dtype=np.float64)
        cnt = np.zeros(sh, dtype=np.float64)
        for dy, dx in shifts:
            y0, y1 = max(0, dy), min(sh[0], sh[0] + dy)
            x0, x1 = max(0, dx), min(sh[1], sh[1] + dx)
            sy0, sy1 = max(0, -dy), min(sh[0], sh[0] - dy)
            sx0, sx1 = max(0, -dx), min(sh[1], sh[1] - dx)
            if y0 >= y1 or x0 >= x1:
                continue
            sm = src_ok[sy0:sy1, sx0:sx1]
            acc[y0:y1, x0:x1] += np.where(sm, h[sy0:sy1, sx0:sx1], 0.0)
            cnt[y0:y1, x0:x1] += sm.astype(np.float64)
        fill = (~src_ok) & (cnt > 0.0)
        if not np.any(fill):
            break
        h = np.where(fill, acc / np.maximum(cnt, 1.0), h)
        src_ok = src_ok | fill
    return h

def _z_mesh (height, mask, tex_rgb, height_scale):
    import pyvista as pv
    hh, ww = height.shape
    y_scale = float(ww) / float(hh) if hh > 0 else 1.0
    x = np.arange(ww, dtype=np.float32) - ww * 0.5
    y = (np.arange(hh, dtype=np.float32) - hh * 0.5) * y_scale
    X, Y = np.meshgrid(x, y)
    filled = _fill_edge_height(height, mask, 2)
    Z = filled.astype(np.float32) * float(height_scale) * float(Z_MESH_Z_MULT)
    grid = pv.StructuredGrid(X, Y, Z)
    grid["alpha"] = np.asarray(mask, dtype=np.float32).flatten(order="F")
    grid = grid.threshold(0.5, scalars="alpha")
    pts = grid.points
    th, tw = tex_rgb.shape[0], tex_rgb.shape[1]
    px = pts[:, 0] + ww * 0.5
    py = pts[:, 1] / y_scale + hh * 0.5
    u = np.mod(np.floor(px + 0.5).astype(np.int32), tw)
    v = np.mod(np.floor(py + 0.5).astype(np.int32), th)
    rgb = tex_rgb[v, u].astype(np.float64) / 255.0
    grid["colors"] = rgb
    return grid

def show_z_preview (height, mask, tex_path=None, height_scale=None, gsize=1):
    import pyvista as pv
    if tex_path is None:
        tex_path = FABRIC
    if height_scale is None:
        height_scale = z_height_scale(LIFT_SCALE, gsize)
    tex = np.array(Image.open(tex_path).convert("RGB"))
    mesh = _z_mesh(height, mask, tex, height_scale)
    b = mesh.bounds
    span = max(b[1] - b[0], b[3] - b[2], 1.0)
    cx = (b[0] + b[1]) * 0.5
    cy = (b[2] + b[3]) * 0.5
    cz = (b[4] + b[5]) * 0.5
    pl = pv.Plotter(window_size=(int(Z_PLOT_W), int(Z_PLOT_H)), title="Z Preview")
    pl.set_background(Z_BG)
    pl.add_mesh(mesh, scalars="colors", rgb=True, show_edges=False, show_scalar_bar=False)
    pl.enable_parallel_projection()
    pl.camera.azimuth = float(Z_CAM_AZIMUTH)
    pl.camera.elevation = float(Z_CAM_ELEVATION)
    pl.camera.parallel_scale = span * float(Z_CAM_PARALLEL_SCALE)
    pl.camera.focal_point = (cx, cy, 0.0)
    ldx, ldy, ldz = DEF_LIGHT_DIR
    dist = span * float(LIGHT_DISTANCE_MULT)
    light = pv.Light(
        position=(cx + ldx * dist, cy + ldy * dist, cz + ldz * dist),
        focal_point=(cx, cy, cz), color="white",
        intensity=float(LIGHT_INTENSITY), light_type="scenelight")
    pl.renderer.RemoveAllLights()
    pl.add_light(light)
    pl.show()

#================================================================================================================================#
