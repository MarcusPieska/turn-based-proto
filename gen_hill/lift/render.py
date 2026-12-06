#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import numpy as np
import pyvista as pv
from PIL import Image

from header import (
    LIGHT_DISTANCE_MULT, LIGHT_INTENSITY, DEF_LIGHT_DIR, LIFT_SCALE, LIFT_PAD, UNIT_W)

#================================================================================================================================#
#=> - Mesh / Camera -
#================================================================================================================================#

def _xy (h, w):
    y_scale = float(w) / float(h) if h > 0 else 1.0
    x = np.arange(w, dtype=np.float32) - w * 0.5
    y = (np.arange(h, dtype=np.float32) - h * 0.5) * y_scale
    return np.meshgrid(x, y)

def _pad_rim (height, mask, pad=None):
    if pad is None:
        pad = LIFT_PAD
    pad = max(0, int(pad))
    if pad <= 0:
        return height.copy(), mask.copy()
    h, w = height.shape
    H, W = h + 2 * pad, w + 2 * pad
    mh = np.zeros((H, W), dtype=np.float64)
    mm = np.zeros((H, W), dtype=np.uint8)
    mh[pad:pad + h, pad:pad + w] = height.astype(np.float64)
    mm[pad:pad + h, pad:pad + w] = np.where(mask > 0, 255, 0).astype(np.uint8)
    for _ in range(pad):
        nxt = mm.copy()
        nh = mh.copy()
        for y in range(H):
            for x in range(W):
                if mm[y, x] != 0:
                    continue
                s, n = 0.0, 0
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    yy, xx = y + dy, x + dx
                    if yy < 0 or xx < 0 or yy >= H or xx >= W:
                        continue
                    if mm[yy, xx] == 0:
                        continue
                    s += mh[yy, xx]
                    n += 1
                if n > 0:
                    nxt[y, x] = 255
                    nh[y, x] = s / float(n)
        mm, mh = nxt, nh
    out = np.clip(mh + 0.5, 0, 255).astype(np.uint8)
    return out, mm

def _mesh (height, mask, height_scale):
    h, w = height.shape
    X, Y = _xy(h, w)
    Z = height.astype(np.float32) * float(height_scale) * 0.45
    grid = pv.StructuredGrid(X, Y, Z)
    grid["height"] = height.flatten(order="F").astype(np.float32)
    grid["alpha"] = mask.astype(np.float32).flatten(order="F")
    grid = grid.threshold(0.5, scalars="alpha")
    hv = grid["height"]
    g = np.clip(hv, 0.0, 255.0) / 255.0
    gray = np.column_stack([g, g, g])
    grid["colors"] = gray
    grid["zrgb"] = gray.copy()
    n = grid.n_points
    grid["white"] = np.ones((n, 3), dtype=np.float64)
    return grid

def _foot_mesh (mask):
    h, w = mask.shape
    X, Y = _xy(h, w)
    Z = np.zeros_like(X)
    grid = pv.StructuredGrid(X, Y, Z)
    grid["alpha"] = mask.astype(np.float32).flatten(order="F")
    grid = grid.threshold(0.5, scalars="alpha")
    n = grid.n_points
    ones = np.ones((n, 3), dtype=np.float64)
    grid["colors"] = ones
    grid["white"] = ones.copy()
    return grid

def _cam (plt, span, cx, cy):
    plt.camera.azimuth = 45
    plt.camera.elevation = -4
    plt.camera.parallel_scale = span * 0.5
    plt.camera.focal_point = (cx, cy, 0.0)

def _shift (a, dx, dy):
    if dx == 0 and dy == 0:
        return a
    out = np.zeros_like(a)
    h, w = a.shape[0], a.shape[1]
    sy0 = max(0, -dy)
    sy1 = min(h, h - dy)
    sx0 = max(0, -dx)
    sx1 = min(w, w - dx)
    dy0 = max(0, dy)
    dy1 = min(h, h + dy)
    dx0 = max(0, dx)
    dx1 = min(w, w + dx)
    if sy1 > sy0 and sx1 > sx0 and dy1 > dy0 and dx1 > dx0:
        out[dy0:dy1, dx0:dx1] = a[sy0:sy1, sx0:sx1]
    return out

def _foot_delta (arr):
    op = arr[:, :, 3] > 0
    if not np.any(op):
        return 0, 0
    ys, xs = np.where(op)
    cy = 0.5 * (float(ys.min()) + float(ys.max()))
    cx = 0.5 * (float(xs.min()) + float(xs.max()))
    h, w = arr.shape[0], arr.shape[1]
    return int(round(w * 0.5 - cx)), int(round(h * 0.5 - cy))

def _add_light (plt, mesh, span, light_dir, cast_shadow=False):
    b = mesh.bounds
    lx = (b[0] + b[1]) * 0.5
    ly = (b[2] + b[3]) * 0.5
    lz = (b[4] + b[5]) * 0.5
    dist = span * LIGHT_DISTANCE_MULT
    ldx, ldy, ldz = light_dir
    light = pv.Light(
        position=(lx + ldx * dist, ly + ldy * dist, lz + ldz * dist),
        focal_point=(lx, ly, lz), color="white", intensity=LIGHT_INTENSITY, light_type="scenelight")
    if cast_shadow and hasattr(light, "positional"):
        light.positional = True
    plt.renderer.RemoveAllLights()
    plt.add_light(light)
    return light

def _crop_foot (img, foot_a):
    arr = np.array(img)
    if foot_a is None or arr.ndim < 3 or arr.shape[2] < 4:
        return img
    if foot_a.shape[0] != arr.shape[0] or foot_a.shape[1] != arr.shape[1]:
        return img
    keep = foot_a > 0
    arr[~keep, 0] = 0
    arr[~keep, 1] = 0
    arr[~keep, 2] = 0
    arr[~keep, 3] = 0
    return Image.fromarray(arr)

def _shot (plt, mesh, scalar, lit, bg, span, cx, cy, dx, dy, light_dir, foot_a=None):
    plt.clear()
    kwargs = dict(scalars=scalar, rgb=True, show_edges=False, opacity=1.0, show_scalar_bar=False)
    if not lit:
        kwargs["lighting"] = False
    actor = plt.add_mesh(mesh, **kwargs)
    plt.set_background(bg)
    if lit:
        _add_light(plt, mesh, span, light_dir, False)
    else:
        plt.renderer.RemoveAllLights()
    _cam(plt, span, cx, cy)
    plt.render()
    arr = plt.screenshot(transparent_background=True, return_img=True)
    plt.remove_actor(actor)
    img = Image.fromarray(_shift(arr, dx, dy))
    if foot_a is not None:
        img = _crop_foot(img, foot_a)
    return img

def _shot_shadow (plt, mesh, span, cx, cy, dx, dy, light_dir, foot_a=None):
    return _shot(plt, mesh, "white", True, "black", span, cx, cy, dx, dy, light_dir, foot_a)

def _foot_cam (mask, win):
    h, w = mask.shape
    if win is None:
        win = (w * 2, h * 2)
    span = float(w)
    foot = _foot_mesh(mask)
    fb = foot.bounds
    fcx = (fb[0] + fb[1]) * 0.5
    fcy = (fb[2] + fb[3]) * 0.5
    plt = pv.Plotter(window_size=win, off_screen=True)
    plt.disable_anti_aliasing()
    plt.enable_parallel_projection()
    plt.clear()
    act = plt.add_mesh(foot, scalars="colors", rgb=True, show_edges=False, opacity=1.0, show_scalar_bar=False)
    plt.set_background("black")
    plt.renderer.RemoveAllLights()
    _cam(plt, span, fcx, fcy)
    plt.render()
    farr = plt.screenshot(transparent_background=True, return_img=True)
    plt.remove_actor(act)
    dx, dy = _foot_delta(farr)
    foot_a = _shift(farr, dx, dy)[:, :, 3]
    return plt, span, fcx, fcy, dx, dy, foot_a

def _mesh_tex (height, mask, height_scale, tex_g, tile):
    h, w = height.shape
    y_scale = float(w) / float(h) if h > 0 else 1.0
    X, Y = _xy(h, w)
    Z = height.astype(np.float32) * float(height_scale) * 0.45
    grid = pv.StructuredGrid(X, Y, Z)
    grid["alpha"] = mask.astype(np.float32).flatten(order="F")
    grid = grid.threshold(0.5, scalars="alpha")
    pts = grid.points
    th, tw = tex_g.shape
    px = pts[:, 0] + w * 0.5
    py = pts[:, 1] / y_scale + h * 0.5
    u = np.mod(np.floor(px * float(tile) + 0.5).astype(np.int32), tw)
    v = np.mod(np.floor(py * float(tile) + 0.5).astype(np.int32), th)
    g = tex_g[v, u].astype(np.float64) / 255.0
    grid["colors"] = np.column_stack([g, g, g])
    return grid

def lift_render (height, mask, height_scale=None, win=None, light_dir=None):
    if height_scale is None:
        height_scale = LIFT_SCALE
    h, w = height.shape
    if light_dir is None:
        light_dir = DEF_LIGHT_DIR
    plt, span, fcx, fcy, dx, dy, _fa = _foot_cam(mask, win)
    hs = height_scale * max(1, UNIT_W // 100)
    mesh_z = _mesh(height, mask, hs)
    zimg = _shot(plt, mesh_z, "zrgb", False, "black", span, fcx, fcy, dx, dy, light_dir)
    sil = _shot(plt, mesh_z, "white", False, "black", span, fcx, fcy, dx, dy, light_dir)
    sil_a = np.array(sil)[:, :, 3]
    ph, pm = _pad_rim(height, mask, LIFT_PAD)
    mesh = _mesh(ph, pm, hs)
    beauty = _shot(plt, mesh, "colors", True, "darkgray", span, fcx, fcy, dx, dy, light_dir, sil_a)
    shadow = _shot_shadow(plt, mesh, span, fcx, fcy, dx, dy, light_dir, sil_a)
    plt.close()
    return beauty, zimg, shadow

def detail_render (height, mask, tex_g, height_scale=None, tile=1.0, win=None):
    if height_scale is None:
        height_scale = LIFT_SCALE
    h, w = height.shape
    plt, span, fcx, fcy, dx, dy, foot_a = _foot_cam(mask, win)
    mesh = _mesh_tex(height, mask, height_scale * max(1, UNIT_W // 100), tex_g, tile)
    img = _shot(plt, mesh, "colors", False, "black", span, fcx, fcy, dx, dy, DEF_LIGHT_DIR)
    plt.close()
    return img

#================================================================================================================================#
