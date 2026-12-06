#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

from PIL import Image
import numpy as np

from header import SET_DIR, SET_MAX, MATE_PREVIEW_N
from common import (
    peak_overlay, combine, norm_peak, border_stripes, bake_dual_z, smooth_height,
    to_png, ensure_dir, mate_mask_name, make_mask)
import curve as curve_lib
import border_curve as border_lib
from lift.render import lift_render

#================================================================================================================================#
#=> - Paths -
#================================================================================================================================#

def set_root (name):
    return os.path.join(SET_DIR, name)

def sprite_dir (name, idx):
    return os.path.join(set_root(name), "%02d" % int(idx))

def mate_dir (name, idx, mate_mask):
    return os.path.join(sprite_dir(name, idx), mate_mask_name(mate_mask))

def summary_dir (name):
    return os.path.join(set_root(name), "summary")

def manifest_path (name):
    return os.path.join(set_root(name), "manifest.txt")

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

def bake_variant (app, tile, mate_mask, mate_mode=0):
    om = app.m_modes["overlay"]
    tw, th = app.spr_wh()
    line = curve_lib.load_line(om.m_st.m_curve)
    ov, mask = peak_overlay(
        om.m_st.m_px, om.m_st.m_py, tw, th, om.m_st.m_anchor, line)
    if tile is None:
        body = norm_peak(ov, mask)
    else:
        body = combine(tile, ov, mask)
    bname = app.m_modes["border"].m_st.m_curve
    bpts = border_lib.load_line(bname)
    bord, _ = border_stripes(
        bpts, tw, th, reps=app.m_ssize, mate_mask=mate_mask, mate_mode=mate_mode)
    bz, rz = om._z_scales()
    height = smooth_height(bake_dual_z(body, bord, mask, bz, rz), mask)
    return height, mask, ov

def bake_lift (app, tile, mate_mask, mate_mode=0):
    height, mask, _ov = bake_variant(app, tile, mate_mask, mate_mode)
    lst = app.m_modes["lift"].m_st
    beauty, _z, _sh = lift_render(
        height, mask, lst.m_bscale, light_dir=(lst.m_lx, lst.m_ly, lst.m_lz))
    return beauty

def bake_sprite_all_mates (app, name, idx, tile):
    ensure_dir(sprite_dir(name, idx))
    ensure_dir(summary_dir(name))
    tw, th = app.spr_wh()
    nmask = make_mask(tw, th)
    to_png(tile, nmask).save(os.path.join(sprite_dir(name, idx), "noise.png"))
    lst = app.m_modes["lift"].m_st
    for mate in range(16):
        height, mask, ov = bake_variant(app, tile, mate)
        d = mate_dir(name, idx, mate)
        ensure_dir(d)
        to_png(height, mask).save(os.path.join(d, "height.png"))
        to_png(ov, mask).save(os.path.join(d, "overlay.png"))
        beauty, _z, _sh = lift_render(
            height, mask, lst.m_bscale, light_dir=(lst.m_lx, lst.m_ly, lst.m_lz))
        beauty.save(os.path.join(d, "lift.png"))
        tag = mate_mask_name(mate)
        beauty.save(os.path.join(summary_dir(name), "%02d_%s.png" % (idx, tag)))

def write_manifest (name, samples, ssize):
    ensure_dir(set_root(name))
    lines = ["# hillset", "name %s" % name, "size %d" % int(ssize), "n %d" % len(samples)]
    for i, s in enumerate(samples):
        lines.append("s%d %.6f %.6f %.6f" % (i, float(s["cx"]), float(s["cy"]), float(s["rad"])))
    with open(manifest_path(name), "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines) + "\n")

def load_manifest (name):
    path = manifest_path(name)
    if not os.path.isfile(path):
        return None, 1, []
    ssize = 1
    samples = []
    with open(path, "r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts[0] == "size" and len(parts) >= 2:
                ssize = max(1, int(parts[1]))
            elif parts[0].startswith("s") and len(parts) >= 4:
                samples.append({
                    "cx": float(parts[1]), "cy": float(parts[2]), "rad": float(parts[3])})
    return name, ssize, samples

def summary_path (name, idx, mate_mask):
    return os.path.join(summary_dir(name), "%02d_%s.png" % (idx, mate_mask_name(mate_mask)))

def has_complete_set (name):
    _n, _s, samples = load_manifest(name)
    return len(samples) >= SET_MAX

def list_sets ():
    ensure_dir(SET_DIR)
    names = []
    for fn in sorted(os.listdir(SET_DIR)):
        path = os.path.join(SET_DIR, fn)
        if os.path.isdir(path) and os.path.isfile(manifest_path(fn)):
            names.append(fn)
    return names

def load_noise_tile (name, idx):
    path = os.path.join(sprite_dir(name, idx), "noise.png")
    if not os.path.isfile(path):
        return None
    arr = np.array(Image.open(path).convert("RGBA"))
    return np.where(arr[:, :, 3] > 0, arr[:, :, 0], 0).astype(np.uint8)

def rebake_set (app, name, samples, noise_src=None):
    if noise_src is None:
        noise_src = name
    ensure_dir(set_root(name))
    ensure_dir(summary_dir(name))
    app.m_modes["noise"]._load()
    for i, s in enumerate(samples):
        nst = app.m_modes["noise"].m_st
        nst.m_cx = float(s["cx"])
        nst.m_cy = float(s["cy"])
        nst.m_rad = float(s["rad"])
        nst.m_cache = None
        app.m_modes["noise"].on_samp(force=True)
        tile = nst.m_tile
        if tile is None:
            tile = load_noise_tile(noise_src, i)
        if tile is None:
            continue
        app.m_modes["overlay"].mark_dirty()
        app.m_modes["overlay"].rebuild()
        bake_sprite_all_mates(app, name, i, tile)
    write_manifest(name, samples, app.m_ssize)

def bake_from_set (app, src, dst):
    _n, ssize, samples = load_manifest(src)
    if not samples:
        return 0
    if int(ssize) != int(app.m_ssize):
        app.set_sprite_size(ssize)
    rebake_set(app, dst, samples, noise_src=src)
    return len(samples)

def load_lift (name, idx, mate_mask):
    path = os.path.join(mate_dir(name, idx, mate_mask), "lift.png")
    if not os.path.isfile(path):
        path = summary_path(name, idx, mate_mask)
    if not os.path.isfile(path):
        return None
    return Image.open(path).convert("RGBA")

def load_height (name, idx, mate_mask):
    path = os.path.join(mate_dir(name, idx, mate_mask), "height.png")
    if not os.path.isfile(path):
        return None
    return Image.open(path).convert("RGBA")

def _cell_shaded (app, tile, mate_mask, mate_mode=0):
    if tile is None:
        return None
    height, mask, _ov = bake_variant(app, tile, mate_mask, mate_mode)
    lst = app.m_modes["lift"].m_st
    _beauty, zimg, shadow = lift_render(
        height, mask, lst.m_bscale, light_dir=(lst.m_lx, lst.m_ly, lst.m_lz))
    rm = app.m_modes["regions"]
    colored = rm._colorize(zimg)
    if shadow is not None:
        colored = rm._shade(colored, shadow)
    return colored

def board_views (app, name, board, out_n=None, mate_mode=0):
    if out_n is None:
        out_n = MATE_PREVIEW_N
    bn = len(board)
    out = [[None for _ in range(out_n)] for _ in range(out_n)]
    tiles = {}
    cache = {}
    for r in range(out_n):
        for c in range(out_n):
            br, bc = r % bn, c % bn
            idx = br * bn + bc
            mate = int(board[br][bc]) & 15
            key = (idx, mate, int(mate_mode))
            if key in cache:
                out[r][c] = cache[key]
                continue
            if idx not in tiles:
                tiles[idx] = load_noise_tile(name, idx)
            img = _cell_shaded(app, tiles[idx], mate, mate_mode)
            cache[key] = img
            out[r][c] = img
    return out

def load_board_lifts (app, name, board, out_n=None, mate_mode=0):
    return board_views(app, name, board, out_n=out_n, mate_mode=mate_mode)

def live_board_lifts (app, name, board, mate_mode=0, out_n=None):
    return board_views(app, name, board, out_n=out_n, mate_mode=mate_mode)

#================================================================================================================================#
