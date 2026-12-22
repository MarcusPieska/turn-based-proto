#================================================================================================================================#
#=> - Flat, hills, or mountains on hills. Left click cycles forward, right click back -
#================================================================================================================================#

import json
import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import numpy as np
from PIL import Image, ImageDraw, ImageTk

from header import OUT_ROOT, SAVE_DIR, UNIT_W, UNIT_H, LIGHT_INTENSITY, DEF_LIGHT_DIR
import rect_noise as rn
import rect_noise_cfg as rcfg
from mtn_view import HILL_CFG, MTN_CFG, WHEEL_N, wheel_rgba, wheel_pick, wheel_xy
from tile_map.lift import head, cell, tone, tune, bands, scale, pair, face, margin
from lift_view import read_cfg, cell_origin
from container_view import (
    BG, COL_UNIT, COL_ON, ZOOM_MIN, ZOOM_MAX, DRAG_MIN, CW, DX, DY, N_SUPER,
    unit_xy, super_xy, load_board, blit, px_ring)
from mix_view_hill import (
    N_UNIT, CAN_W, CAN_H, SKIP_NAME, D_N,
    kind_of, slot, s2_fall, s4_fall, s4_s1d, hit_unit, bounds_of, flat_spr)
import mtn_bake
import s2s1_bake
import s4s2_bake
import s4s1d_bake

#================================================================================================================================#
#=> - Sheets -
#================================================================================================================================#

AMBIENT = 0.22
LIP_KEEP = 2
BORD = (28, 22, 16)
SIZES = (1, 2, 4)
ST_FLAT = 0
ST_HILL = 1
ST_MTN = 2
N_ST = 3
BRUSH = (1, 2, 4)
COL_FLAT = (68, 72, 58)
COL_HILL = (92, 138, 48)
TILE_TXT = ("No grid", "Raw grid", "Geo grid")
MIX_DIR = os.path.join(SAVE_DIR, "mix_mtn")
MIX_EXT = ".mtnmix"

def list_saves ():
    os.makedirs(MIX_DIR, exist_ok=True)
    names = []
    for fn in sorted(os.listdir(MIX_DIR)):
        if fn.endswith(MIX_EXT):
            names.append(fn[:-len(MIX_EXT)])
    return names

def mtn_dir (name):
    return os.path.join(OUT_ROOT, "sprite_sheets_mtn", name)

def hill_dir (name):
    return os.path.join(OUT_ROOT, "sprite_containers", name)

def lift_of (g):
    d, _p = rcfg.load_named(MTN_CFG[g])
    z = rcfg._f(d, "z_scale", 0.14)
    ref = rcfg._f(d, "z_ref_w", rn.Z_REF_W)
    mult = rcfg._f(d, "z_mesh_z_mult", rn.Z_MESH_Z_MULT)
    parts = [p.strip() for p in str(d.get("light_dir", "")).split(",") if p.strip()]
    light = tuple(float(p) for p in parts[:3]) if len(parts) >= 3 else DEF_LIGHT_DIR
    inten = rcfg._f(d, "light_intensity", LIGHT_INTENSITY)
    fab = str(d.get("fabric", "")).strip()
    return z * float(g) * ref * mult, light, inten, fab

def gray_rgba (n):
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (n - 1) * 0.5
    rad = np.sqrt((xx - cx) ** 2 + (yy - cx) ** 2) / max(cx, 1.0)
    v = 0.16 + 0.68 * np.clip(rad, 0.0, 1.0)
    g = np.rint(np.clip(v, 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba = np.zeros((n, n, 4), np.uint8)
    on = rad <= 1.0
    rgba[on, 0] = g[on]
    rgba[on, 1] = g[on]
    rgba[on, 2] = g[on]
    rgba[on, 3] = 255
    return rgba

def gray_pick (x, y, n):
    cx = (n - 1) * 0.5
    dx, dy = float(x) - cx, float(y) - cx
    rad = (dx * dx + dy * dy) ** 0.5 / max(cx, 1.0)
    if rad > 1.0:
        rad = 1.0
    c = int(round((0.16 + 0.68 * rad) * 255.0))
    return (c, c, c)

def gray_xy (rgb, n):
    v = max(int(rgb[0]), int(rgb[1]), int(rgb[2])) / 255.0
    rad = (v - 0.16) / 0.68
    if rad < 0.0:
        rad = 0.0
    if rad > 1.0:
        rad = 1.0
    cx = (n - 1) * 0.5
    return cx + rad * cx, cx

def solid (rgb):
    tex = np.zeros((2, 2, 3), np.uint8)
    tex[:, :] = rgb
    return tex

def brush_at (st, r, c, g, step):
    sr, sc = (r // g) * g, (c // g) * g
    nxt = (st[r][c] + step) % N_ST
    for dr in range(g):
        for dc in range(g):
            st[sr + dr][sc + dc] = nxt

def grid_of (st, val):
    return [[1 if st[r][c] == val else 0 for c in range(N_UNIT)] for r in range(N_UNIT)]

def fuse_at (big, small, scale, add):
    am = (big[:, :, 0] == 255) & (big[:, :, 1] == 0) & (big[:, :, 2] == 255)
    bm = (small[:, :, 0] == 255) & (small[:, :, 1] == 0) & (small[:, :, 2] == 255)
    ag = big[:, :, 0].astype(np.float32)
    bg = small[:, :, 0].astype(np.float32) * float(scale)
    ag[am] = 0.0
    bg[bm] = 0.0
    g = ag + bg if add else np.maximum(ag, bg)
    gg = np.clip(np.rint(g), 0, 255).astype(np.uint8)
    out = np.empty_like(big)
    out[:, :, 0] = gg
    out[:, :, 1] = gg
    out[:, :, 2] = gg
    out[:, :, 3] = 255
    both = am & bm
    out[both, 0] = 255
    out[both, 1] = 0
    out[both, 2] = 255
    return out

def blank_of (rows, cols, ch, cw):
    dst = np.zeros((rows * ch, cols * cw, 4), np.uint8)
    dst[:, :, 0] = 255
    dst[:, :, 2] = 255
    dst[:, :, 3] = 255
    return dst

def hill_s2s1 (s2, s1, scale):
    b = s2s1_bake
    _name, board = b.load_board()
    n = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank_of(rows, cols, b.CH, b.CW)
    for r in range(n):
        for c in range(n):
            dr, dc = r % 2, c % 2
            row = r * n + c
            s1_row = (r % b.N_SUPER) * b.N_SUPER + (c % b.N_SUPER)
            for col in range(cols):
                m0, m1 = col % b.N_MODE, col // b.N_MODE
                if not b.keep_col(r, c, m0, m1, board):
                    continue
                sm2, sm1 = b.masks_of(dr, dc, m0, m1)
                y, x = row * b.CH, col * b.CW
                dst[y:y + b.CH, x:x + b.CW] = fuse_at(
                    b.cell(s2, row, sm2), b.cell(s1, s1_row, sm1), scale, True)
    return dst

def hill_s4s2 (s4, s2, scale):
    b = s4s2_bake
    _name, board = b.load_board()
    n = b.N_SUPER * b.G
    n2 = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank_of(rows, cols, b.CH, b.CW)
    for r in range(n):
        for c in range(n):
            row = r * n + c
            s2_row = (r % n2) * n2 + (c % n2)
            for col in range(cols):
                m0, m1 = col % b.N_MODE, col // b.N_MODE
                if not b.keep_col(r, c, m0, m1, board):
                    continue
                sm4, sm2 = b.masks_of(r, c, m0, m1)
                y, x = row * b.CH, col * b.CW
                dst[y:y + b.CH, x:x + b.CW] = fuse_at(
                    b.cell(s4, row, sm4), b.cell(s2, s2_row, sm2), scale, True)
    return dst

def hill_s4s1d (s4, s2, s1, scale2, scale1):
    b = s4s1d_bake
    _name, board = b.load_board()
    n = b.N_SUPER * b.G
    n2 = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank_of(rows, cols, b.CH, b.CW)
    for r in range(n):
        for c in range(n):
            row = r * n + c
            s2_row = (r % n2) * n2 + (c % n2)
            s1_row = (r % b.N_SUPER) * b.N_SUPER + (c % b.N_SUPER)
            for col in range(cols):
                m0, m1 = col % b.N_MODE, col // b.N_MODE
                if not b.keep_col(r, c, m0, m1, board):
                    continue
                sm4, sm2, sm1 = b.masks_of(r, c, m0, m1)
                cur = b.cell(s4, row, sm4)
                if sm2:
                    cur = fuse_at(cur, b.cell(s2, s2_row, sm2), scale2, True)
                if sm1:
                    cur = fuse_at(cur, b.cell(s1, s1_row, sm1), scale1, True)
                y, x = row * b.CH, col * b.CW
                dst[y:y + b.CH, x:x + b.CW] = cur
    return dst

def z_part (cfg, g, default):
    d, _p = rcfg.load_named(cfg)
    z = rcfg._f(d, "z_scale", default)
    ref = rcfg._f(d, "z_ref_w", rn.Z_REF_W)
    mult = rcfg._f(d, "z_mesh_z_mult", rn.Z_MESH_Z_MULT)
    return z, float(g) * ref * mult

def hill_lift (g):
    d, _p = rcfg.load_named(HILL_CFG[g])
    z = rcfg._f(d, "z_scale", 0.06)
    ref = rcfg._f(d, "z_ref_w", rn.Z_REF_W)
    mult = rcfg._f(d, "z_mesh_z_mult", rn.Z_MESH_Z_MULT)
    return z * float(g) * ref * mult

def load_sheet (name, n, cols, root=None, leaf="sheet.png"):
    d = mtn_dir(name) if root is None else root
    cfg = read_cfg(os.path.join(d, "sheet.cfg"))
    got_n = int(cfg["n"])
    cw, ch = int(cfg["cell_w"]), int(cfg["cell_h"])
    rows, got_cols = int(cfg["n_rows"]), int(cfg["n_cols"])
    g = int(cfg["gsize"])
    if got_n != n or cw != CW or ch != UNIT_H + 24 or rows != n * n or got_cols != cols:
        raise RuntimeError("%s sheet is n=%s cols=%s cell=%sx%s" % (name, got_n, got_cols, cw, ch))
    img = np.array(Image.open(os.path.join(d, leaf)).convert("RGBA"))
    if img.shape[0] != rows * ch or img.shape[1] != cols * cw:
        raise RuntimeError("%s image does not match the cfg" % name)
    return img, ch, g

def lift_cell (tile, r, c, tex, lift_px, light, inten):
    ch, cw = tile.shape[0], tile.shape[1]
    oh, hd = head(ch, lift_px)
    shade = np.empty((oh, cw, 4), np.uint8)
    proj = np.empty((oh, cw, 4), np.uint8)
    bord = np.empty((oh, cw, 4), np.uint8)
    cell(tile, r, c, tex, lift_px, light, inten, AMBIENT, LIP_KEEP, shade, proj, bord, BORD, hd)
    mag = (proj[:, :, 0] == 255) & (proj[:, :, 1] == 0) & (proj[:, :, 2] == 255)
    proj[mag, 3] = 0
    return proj

def lift_pair (hill, mtn, r, c, tex, h_lift, m_lift, mode, lo, hi, light, inten):
    ch, cw = hill.shape[0], hill.shape[1]
    use = scale(h_lift, m_lift, mode)
    oh, hd = head(ch, use)
    shade = np.empty((oh, cw, 4), np.uint8)
    proj = np.empty((oh, cw, 4), np.uint8)
    bord = np.empty((oh, cw, 4), np.uint8)
    pair(
        hill, mtn, r, c, tex, h_lift, m_lift, mode, lo, hi, light, inten,
        AMBIENT, LIP_KEEP, shade, proj, bord, BORD, hd)
    mag = (proj[:, :, 0] == 255) & (proj[:, :, 1] == 0) & (proj[:, :, 2] == 255)
    proj[mag, 3] = 0
    return proj

def spr_at (sheet, ch, cw, row, col, r, c, z, cache, tex, lift_px, light, inten,
        hill, hrow, hcol, h_lift, stack, face, snow, face_h, snow_h, mode):
    key = (row, col, hrow, hcol, z, 1 if stack else 0, face_h, snow_h, mode)
    spr = cache.get(key)
    if spr is not None:
        return spr
    y, x = row * ch, col * cw
    base = np.ascontiguousarray(sheet[y:y + ch, x:x + cw])
    if stack:
        hy, hx = hrow * ch, hcol * cw
        ht = np.ascontiguousarray(hill[hy:hy + ch, hx:hx + cw])
        spr = lift_pair(ht, base, r, c, tex, h_lift, lift_px, mode, -1.0, 0.0, light, inten)
        if snow is not None:
            snow_spr = lift_pair(
                ht, base, r, c, snow, h_lift, lift_px, mode, snow_h, 1.0e9, light, inten)
            blit(spr, snow_spr, 0, 0)
    else:
        spr = lift_cell(base, r, c, tex, lift_px, light, inten)
    if z != 1:
        spr = np.array(Image.fromarray(spr, "RGBA").resize((cw * z, spr.shape[0] * z), Image.NEAREST))
    cache[key] = spr
    return spr

def split_at (spr, sheet, ch, cw, row, col, r, c, z, cache, lift_px, light, inten,
        hill, hrow, hcol, h_lift, snow, snow_h, mode):
    key = ("s", row, col, hrow, hcol, z, snow_h, mode)
    got = cache.get(key)
    if got is not None:
        return got
    y, x = row * ch, col * cw
    base = np.ascontiguousarray(sheet[y:y + ch, x:x + cw])
    hy, hx = hrow * ch, hcol * cw
    ht = np.ascontiguousarray(hill[hy:hy + ch, hx:hx + cw])
    dark = np.zeros((4, 4, 3), np.uint8)
    top = lift_pair(ht, base, r, c, dark, h_lift, lift_px, mode, -1.0, 0.0, light, inten)
    on = (top[:, :, 3] > 0) & (top[:, :, :3].max(2) > 0)
    if snow is not None:
        on |= lift_pair(ht, base, r, c, dark, h_lift, lift_px, mode, snow_h, 1.0e9, light, inten)[:, :, 3] > 0
    if z != 1:
        on = on.repeat(z, 0).repeat(z, 1)
    low = spr.copy()
    low[on, 3] = 0
    high = spr.copy()
    high[~on, 3] = 0
    got = (low, high)
    cache[key] = got
    return got

def geo_at (sheet, ch, cw, row, col, r, c, z, cache, tex, lift_px, light, inten):
    key = ("g", row, col, z)
    spr = cache.get(key)
    if spr is not None:
        return spr
    y, x = row * ch, col * cw
    base = np.ascontiguousarray(sheet[y:y + ch, x:x + cw])
    oh, hd = head(ch, lift_px)
    shade = np.empty((oh, cw, 4), np.uint8)
    proj = np.empty((oh, cw, 4), np.uint8)
    bord = np.empty((oh, cw, 4), np.uint8)
    cell(base, r, c, tex, lift_px, light, inten, AMBIENT, LIP_KEEP, shade, proj, bord, BORD, hd)
    on = ~((bord[:, :, 0] == 255) & (bord[:, :, 1] == 0) & (bord[:, :, 2] == 255))
    spr = np.zeros_like(bord)
    spr[on] = COL_UNIT
    if z != 1:
        spr = np.array(Image.fromarray(spr, "RGBA").resize((cw * z, oh * z), Image.NEAREST))
    cache[key] = spr
    return spr

def ring_spr (z, cache):
    key = ("ring", z)
    spr = cache.get(key)
    if spr is not None:
        return spr
    dx, dy = UNIT_W // 2, UNIT_H // 2
    im = Image.new("RGBA", (UNIT_W * z + 1, UNIT_H * z + 1), (0, 0, 0, 0))
    ImageDraw.Draw(im).line(px_ring(dx, dy, dx, dy, 0, 0, z), fill=COL_UNIT, width=1)
    spr = np.array(im)
    cache[key] = spr
    return spr

#================================================================================================================================#
#=> - Paint -
#================================================================================================================================#

def choose (pack, fall, wide, slip, caches, fcache, wcache, scache, grid, r, c, recur, skip):
    g = kind_of(grid, r, c, skip)
    if g is None:
        return None
    got = None
    use = 0
    if g == 2:
        got = s2_fall(grid, pack[2][7], r, c, recur, skip)
        use = 2 if got is not None else 0
    elif g == 4:
        got = s4_s1d(grid, pack[4][7], r, c, recur, skip)
        use = 1 if got is not None else 0
        if got is None:
            got = s4_fall(grid, pack[4][7], r, c, recur, skip)
            use = 4 if got is not None else 0
    if use == 2:
        row, col = got
        sheet, ch, lift_px, light, inten, foot_g, head_g = fall
        return row, col, sheet, ch, lift_px, light, inten, foot_g, head_g, fcache, "s2s1"
    if use == 4:
        row, col = got
        sheet, ch, lift_px, light, inten, foot_g, head_g = wide
        return row, col, sheet, ch, lift_px, light, inten, foot_g, head_g, wcache, "s4s2"
    if use == 1:
        row, col = got
        sheet, ch, lift_px, light, inten, foot_g, head_g = slip
        return row, col, sheet, ch, lift_px, light, inten, foot_g, head_g, scache, "s4s1d"
    sheet, ch, lift_px, light, inten, foot_g, head_g, board = pack[g]
    row, col = slot(g, r, c, grid, board)
    return row, col, sheet, ch, lift_px, light, inten, foot_g, head_g, caches[g], "s%d" % g

def over_lines (dst, minx, miny, z):
    im = Image.fromarray(dst, "RGBA")
    pen = ImageDraw.Draw(im)
    for r in range(N_UNIT):
        for c in range(N_UNIT):
            cx, cy = unit_xy(r, c)
            pen.line(px_ring(cx, cy, UNIT_W // 2, UNIT_H // 2, minx, miny, z), fill=COL_UNIT, width=1)
    g = N_SUPER
    for sr in range(N_UNIT // g):
        for sc in range(N_UNIT // g):
            cx, cy = super_xy(sr, sc, g)
            pen.line(px_ring(cx, cy, DX * g, DY * g, minx, miny, z), fill=COL_ON, width=2)
    return np.array(im)

def paint (pack, fall, wide, slip, st, z, caches, fcache, wcache, scache, tiles, recur, skip,
        tex, flats, sheets, face, snow, face_h, snow_h, mode, show):
    foot = pack[1][5]
    top = 0
    for g in SIZES:
        lift = pack[g][2] + sheets["s%d" % g][1]
        _oh, hd = head(pack[g][1], lift)
        if hd > top:
            top = hd
    mtn = grid_of(st, ST_MTN)
    hill = grid_of(st, ST_HILL)
    land = [[1 if st[r][c] != ST_FLAT else 0 for c in range(N_UNIT)] for r in range(N_UNIT)]
    minx, miny, bw, bh = bounds_of(CW, foot, top)
    dst = np.empty((bh * z, bw * z, 4), dtype=np.uint8)
    dst[:, :] = BG
    if show:
        im = Image.fromarray(dst, "RGBA")
        pen = ImageDraw.Draw(im)
        tone = tuple(int(c) for c in face[0, 0])
        for r in range(N_UNIT):
            for c in range(N_UNIT):
                s = st[r][c]
                if s == ST_MTN:
                    col = tone
                elif s == ST_HILL:
                    col = COL_HILL
                else:
                    col = COL_FLAT
                cx, cy = unit_xy(r, c)
                pen.polygon(px_ring(cx, cy, UNIT_W // 2, UNIT_H // 2, minx, miny, z), fill=col)
        dst = np.array(im)
        if tiles:
            dst = over_lines(dst, minx, miny, z)
        return dst, minx, miny, 0, 0, 0, 0
    order = [(r, c) for r in range(N_UNIT) for c in range(N_UNIT)]
    order.sort(key=lambda t: (t[0] + t[1], -t[1]))
    nspr = nfall = nwide = nslip = 0
    for r, c in order:
        s = st[r][c]
        if s == ST_FLAT:
            cx, cy = unit_xy(r, c)
            fx, fy = int((cx - UNIT_W // 2 - minx) * z), int((cy - UNIT_H // 2 - miny) * z)
            if tex is not None:
                blit(dst, flat_spr(tex, r, c, z, flats), fx, fy)
            if tiles == 2:
                blit(dst, ring_spr(z, flats), fx, fy)
            continue
        own = mtn if s == ST_MTN else hill
        got = choose(
            pack, fall, wide, slip, caches, fcache, wcache, scache, own, r, c, recur, skip)
        if got is None:
            continue
        row, col, sheet, ch, lift_px, light, inten, foot_g, head_g, store, hname = got
        hgot = choose(
            pack, fall, wide, slip, caches, fcache, wcache, scache, land, r, c, recur, skip)
        if hgot is None:
            hgot = got
        hrow, hcol = hgot[0], hgot[1]
        hname_h = hgot[10]
        himg, hlift = sheets[hname_h]
        if s == ST_HILL:
            store = hgot[9]
            tag = hname_h
            _oh, head_g = head(ch, hlift)
            spr = spr_at(
                himg, ch, CW, hrow, hcol, r, c, z, store, tex, hlift, light, inten,
                himg, 0, 0, hlift, False, None, None, 0, 0, 0)
        else:
            tag = hname
            _oh, head_g = head(ch, scale(hlift, lift_px, mode))
            spr = spr_at(
                sheet, ch, CW, row, col, r, c, z, store, tex, lift_px, light, inten,
                himg, hrow, hcol, hlift, True, face, snow, face_h, snow_h, mode)
        if tag == "s2s1":
            nfall += 1
        elif tag == "s4s2":
            nwide += 1
        elif tag == "s4s1d":
            nslip += 1
        cx, cy = unit_xy(r, c)
        ox, oy = cell_origin(cx, cy, CW, foot_g, head_g)
        sx, sy = int((ox - minx) * z), int((oy - miny) * z)
        high = None
        if tiles == 2 and s == ST_MTN:
            spr, high = split_at(
                spr, sheet, ch, CW, row, col, r, c, z, store, lift_px, light, inten,
                himg, hrow, hcol, hlift, snow, snow_h, mode)
        blit(dst, spr, sx, sy)
        if tiles == 2:
            gspr = geo_at(himg, ch, CW, hrow, hcol, r, c, z, hgot[9], tex, hlift, light, inten)
            _oh, hd = head(ch, hlift)
            gx, gy = cell_origin(cx, cy, CW, hgot[7], hd)
            blit(dst, gspr, int((gx - minx) * z), int((gy - miny) * z))
        if high is not None:
            blit(dst, high, sx, sy)
        nspr += 1
    if tiles == 1:
        dst = over_lines(dst, minx, miny, z)
    return dst, minx, miny, nspr, nfall, nwide, nslip

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class MtnMix:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Mountains")
        self.m_z = 1
        self.m_tiles = 1
        self.m_brush = 1
        self.m_show = 0
        self.m_base = "brown"
        self.m_face = (154, 98, 56)
        self.m_face_win = None
        self.m_zwin = None
        self.m_mwin = None
        self.m_margin = 0.0
        self.m_zh = {}
        self.m_zm = {}
        self.m_hs = {}
        self.m_ms = {}
        self.m_tex = None
        self.m_flats = {}
        self.m_skip = 2
        self.m_recur = tk.IntVar(value=0)
        self.m_add = tk.IntVar(value=1)
        self.m_peaks = None
        self.m_st = [[ST_FLAT for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.m_tone = None
        self.m_pack = None
        self.m_sheets = None
        self.m_fall = None
        self.m_wide = None
        self.m_slip = None
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_scache = {}
        self.m_view = None
        self.m_photo = None
        self.m_minx = 0
        self.m_miny = 0
        self.m_panx = 0
        self.m_pany = 0
        self.m_drag = False
        self.m_moved = False
        self.m_x0 = 0
        self.m_y0 = 0
        self.m_px = 0
        self.m_py = 0
        self._build()
        self.reload()

    def _build (self):
        top = tk.Frame(self.m_root)
        top.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(4, 1))
        bot = tk.Frame(self.m_root)
        bot.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(1, 4))
        tk.Button(top, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(top, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_lz = tk.Label(top, text="x1", width=4)
        self.m_lz.pack(side=tk.LEFT, padx=4)
        self.m_btiles = tk.Button(top, text=TILE_TXT[self.m_tiles], width=10, command=self.on_tiles)
        self.m_btiles.pack(side=tk.LEFT, padx=(8, 2))
        self.m_bshow = tk.Button(top, text="Sprites", width=8, command=self.on_show)
        self.m_bshow.pack(side=tk.LEFT, padx=2)
        self.m_bbrush = tk.Button(top, text="s1", width=6, command=self.on_brush)
        self.m_bbrush.pack(side=tk.LEFT, padx=2)
        self.m_btile = tk.Button(top, text="Tile all", width=10, command=self.on_tile)
        self.m_btile.pack(side=tk.LEFT, padx=2)
        tk.Button(top, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        tk.Button(top, text="Fill", command=self.on_fill).pack(side=tk.LEFT, padx=2)
        self.m_bskip = tk.Button(top, text=SKIP_NAME[self.m_skip], width=12, command=self.on_skip)
        self.m_bskip.pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(
            bot, text="Recursive mating", variable=self.m_recur, command=self.on_recur).pack(
            side=tk.LEFT, padx=4)
        self.m_badd = tk.Checkbutton(bot, text="Add", variable=self.m_add, command=self.on_add)
        self.m_badd.pack(side=tk.LEFT, padx=4)
        self.m_bface = tk.Button(bot, text="Face", width=6, command=self.on_face)
        self.m_bface.pack(side=tk.LEFT, padx=4)
        tk.Button(bot, text="Z", width=4, command=self.on_z).pack(side=tk.LEFT, padx=2)
        tk.Button(bot, text="Margin", width=8, command=self.on_margin).pack(side=tk.LEFT, padx=2)
        self.m_l = tk.Label(bot, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bot, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        tk.Button(bot, text="Save", width=6, command=self.on_save).pack(side=tk.RIGHT, padx=2)
        self.m_save_v = tk.StringVar(value="")
        self.m_save_dd = ttk.Combobox(
            bot, textvariable=self.m_save_v, values=list_saves(), width=16, state="readonly")
        self.m_save_dd.pack(side=tk.RIGHT, padx=2)
        self.m_save_dd.bind("<Button-1>", lambda _e: self._fill_saves())
        self.m_save_dd.bind("<<ComboboxSelected>>", self.on_load)
        tk.Label(
            self.m_root,
            text="Left click cycles the brush. Right click cycles back. s1, s2, s4 set the block.").pack(
            side=tk.TOP, anchor=tk.W, padx=6)
        self.m_can = tk.Canvas(
            self.m_root, width=CAN_W, height=CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<ButtonPress-3>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<B3-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)
        self.m_can.bind("<ButtonRelease-3>", self.on_release)

    def on_zoom_in (self):
        if self.m_z < ZOOM_MAX:
            self.m_z += 1
            self.redraw(True)

    def on_zoom_out (self):
        if self.m_z > ZOOM_MIN:
            self.m_z -= 1
            self.redraw(True)

    def on_tiles (self):
        self.m_tiles = (self.m_tiles + 1) % len(TILE_TXT)
        self.m_btiles.config(text=TILE_TXT[self.m_tiles])
        self.redraw(False)

    def on_show (self):
        self.m_show = 0 if self.m_show else 1
        self.m_bshow.config(text="Grid" if self.m_show else "Sprites")
        self.redraw(False)

    def on_brush (self):
        i = BRUSH.index(self.m_brush)
        self.m_brush = BRUSH[(i + 1) % len(BRUSH)]
        self.m_bbrush.config(text="s%d" % self.m_brush)

    def tile_full (self):
        return all(self.m_st[r][c] == ST_MTN for r in range(N_UNIT) for c in range(N_UNIT))

    def tile_label (self):
        self.m_btile.config(text="Untile" if self.tile_full() else "Tile all")

    def _fill (self, val):
        self.m_st = [[val for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.tile_label()
        self.redraw(False)

    def on_tile (self):
        self._fill(ST_FLAT if self.tile_full() else ST_MTN)

    def on_clear (self):
        self._fill(ST_FLAT)

    def on_fill (self):
        self._fill(ST_MTN)

    def on_skip (self):
        self.m_skip = (self.m_skip + 1) % 3
        self.m_bskip.config(text=SKIP_NAME[self.m_skip])
        self.redraw(False)

    def on_recur (self):
        self.redraw(False)

    def on_add (self):
        self.m_badd.config(text="Add" if self.m_add.get() else "Max")
        if self.m_peaks is None or self.m_tone is None:
            return
        hill, add, mx = self.m_peaks
        bands(hill, add if self.m_add.get() else mx)
        face, snow, _fh, _sh = self.m_tone
        fh, sh, _rgb = tone()
        self.m_tone = (face, snow, fh, sh)
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_scache = {}
        self.redraw(False)

    def _face_swatch (self):
        hx = "#%02x%02x%02x" % self.m_face
        fg = "#111111" if sum(self.m_face) > 420 else "#f2f2f2"
        self.m_bface.config(bg=hx, activebackground=hx, fg=fg)

    def _face_mark (self):
        x, y = self._face_xy(self.m_face)
        self.m_face_can.coords(self.m_face_dot, x - 6, y - 6, x + 6, y + 6)

    def _face_pick (self, x, y):
        if self.m_base == "gray":
            return gray_pick(x, y, WHEEL_N)
        return wheel_pick(x, y, WHEEL_N)

    def _face_xy (self, rgb):
        if self.m_base == "gray":
            return gray_xy(rgb, WHEEL_N)
        return wheel_xy(rgb, WHEEL_N)

    def _wheel_image (self):
        rgba = gray_rgba(WHEEL_N) if self.m_base == "gray" else wheel_rgba(WHEEL_N)
        self.m_face_photo = ImageTk.PhotoImage(Image.fromarray(rgba, "RGBA"))
        if getattr(self, "m_face_img", None) is not None:
            self.m_face_can.itemconfig(self.m_face_img, image=self.m_face_photo)

    def _apply_face (self):
        face(*self.m_face)
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_scache = {}
        self.redraw(False)

    def on_face (self):
        if self.m_face_win is not None:
            try:
                if self.m_face_win.winfo_exists():
                    self.m_face_win.lift()
                    return
            except Exception:
                pass
        win = tk.Toplevel(self.m_root)
        win.title("Face")
        win.resizable(False, False)
        self.m_face_win = win
        self.m_bbase = tk.Button(
            win, text="Brown" if self.m_base == "brown" else "Gray", width=8, command=self.on_base)
        self.m_bbase.pack(side=tk.TOP, pady=4)
        self.m_face_img = None
        self._wheel_image()
        can = tk.Canvas(win, width=WHEEL_N, height=WHEEL_N, highlightthickness=0, bg="#202020")
        can.pack()
        self.m_face_can = can
        self.m_face_img = can.create_image(0, 0, image=self.m_face_photo, anchor=tk.NW)
        self.m_face_dot = can.create_oval(0, 0, 0, 0, outline="white", width=2)
        self._face_mark()
        can.bind("<Button-1>", self.on_face_at)
        can.bind("<B1-Motion>", self.on_face_at)
        can.bind("<ButtonRelease-1>", self.on_face_done)
        win.protocol("WM_DELETE_WINDOW", self.on_face_close)

    def on_face_at (self, ev):
        self.m_face = self._face_pick(ev.x, ev.y)
        self._face_mark()
        self._face_swatch()

    def on_base (self):
        self.m_base = "gray" if self.m_base == "brown" else "brown"
        self.m_bbase.config(text="Brown" if self.m_base == "brown" else "Gray")
        x, y = self._face_xy(self.m_face)
        self.m_face = self._face_pick(x, y)
        self._wheel_image()
        self._face_mark()
        self._face_swatch()
        self._apply_face()

    def on_face_done (self, _ev):
        self._apply_face()

    def on_face_close (self):
        if self.m_face_win is not None:
            self.m_face_win.destroy()
        self.m_face_win = None
        self.m_face_img = None
        self._apply_face()

    def on_margin (self):
        if self.m_mwin is not None:
            try:
                if self.m_mwin.winfo_exists():
                    self.m_mwin.lift()
                    return
            except Exception:
                pass
        win = tk.Toplevel(self.m_root)
        win.title("Margin")
        win.geometry("800x120")
        win.resizable(False, False)
        self.m_mwin = win
        val = float(self.m_margin)
        var = tk.DoubleVar(value=val)
        lab = tk.Label(win, text="%.1f px" % val, width=8, anchor=tk.W)
        tk.Label(win, text="Margin", width=10, anchor=tk.W).grid(row=0, column=0, padx=(12, 4), pady=12)
        tk.Scale(
            win, from_=0.0, to=40.0, resolution=0.1, orient=tk.HORIZONTAL, length=620,
            showvalue=0, variable=var,
            command=lambda _v, lab=lab, var=var: lab.config(text="%.1f px" % float(var.get()))).grid(
            row=0, column=1, padx=4, pady=8)
        lab.grid(row=0, column=2, padx=(4, 12))
        self.m_mv = var
        tk.Button(win, text="Apply", width=8, command=self.on_margin_apply).grid(
            row=1, column=0, columnspan=3, pady=6)
        win.protocol("WM_DELETE_WINDOW", self.on_margin_close)

    def on_margin_close (self):
        if self.m_mwin is not None:
            self.m_mwin.destroy()
        self.m_mwin = None

    def on_margin_apply (self):
        val = float(self.m_mv.get())
        if val < 0.0:
            val = 0.0
        self.m_margin = val
        margin(val)
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_scache = {}
        self.redraw(False)

    def on_z (self):
        if self.m_zwin is not None:
            try:
                if self.m_zwin.winfo_exists():
                    self.m_zwin.lift()
                    return
            except Exception:
                pass
        win = tk.Toplevel(self.m_root)
        win.title("Z scale")
        win.geometry("800x300")
        win.resizable(False, False)
        self.m_zwin = win
        self.m_ze = {}
        row = 0
        for kind, store, key in (("Hill", self.m_zh, "h"), ("Mtn", self.m_zm, "m")):
            for g in SIZES:
                tk.Label(win, text="%s s%d" % (kind, g), width=10, anchor=tk.W).grid(
                    row=row, column=0, padx=(12, 4), pady=4, sticky=tk.W)
                val = float(store[g])
                if val < 0.0:
                    val = 0.0
                if val > 0.50:
                    val = 0.50
                var = tk.DoubleVar(value=val)
                lab = tk.Label(win, text="%.3f" % val, width=6, anchor=tk.W)
                sc = tk.Scale(
                    win, from_=0.0, to=0.50, resolution=0.001, orient=tk.HORIZONTAL, length=640,
                    showvalue=0, variable=var,
                    command=lambda _v, lab=lab, var=var: lab.config(text="%.3f" % float(var.get())))
                sc.grid(row=row, column=1, padx=4, pady=2, sticky=tk.EW)
                lab.grid(row=row, column=2, padx=(4, 12), pady=4, sticky=tk.W)
                self.m_ze[(key, g)] = var
                row += 1
        tk.Button(win, text="Apply", width=8, command=self.on_z_apply).grid(
            row=row, column=0, columnspan=3, pady=8)
        win.protocol("WM_DELETE_WINDOW", self.on_z_close)

    def on_z_close (self):
        if self.m_zwin is not None:
            self.m_zwin.destroy()
        self.m_zwin = None

    def on_z_apply (self):
        try:
            got = {}
            for key, var in self.m_ze.items():
                val = float(var.get())
                if val < 0.0:
                    raise ValueError
                got[key] = val
        except ValueError:
            messagebox.showerror("Z scale", "Each value has to be a number, zero or more.", parent=self.m_zwin)
            return
        for g in SIZES:
            self.m_zh[g] = got[("h", g)]
            self.m_zm[g] = got[("m", g)]
        self._push_z()

    def _ratio (self, small, big, hill):
        zs = self.m_zh if hill else self.m_zm
        hs = self.m_hs if hill else self.m_ms
        den = zs[big] * hs[big]
        if den <= 1e-12:
            return 0.0
        return (zs[small] * hs[small]) / den

    def _put (self, gear, img):
        if img.shape != gear[0].shape:
            raise RuntimeError("cross-size sheet changed shape")
        return (img,) + tuple(gear[1:])

    def _sheet (self, name, img):
        old, lift = self.m_sheets[name]
        if img.shape != old.shape:
            raise RuntimeError("%s weld shape" % name)
        self.m_sheets[name] = (img, lift)

    def _weld (self):
        s1, s2, s4 = self.m_pack[1][0], self.m_pack[2][0], self.m_pack[4][0]
        h1, h2, h4 = self.m_sheets["s1"][0], self.m_sheets["s2"][0], self.m_sheets["s4"][0]
        r12, r24, r14 = self._ratio(1, 2, False), self._ratio(2, 4, False), self._ratio(1, 4, False)
        self.m_fall = self._put(self.m_fall, mtn_bake.weld_s2s1(s1, s2, r12)[0])
        self.m_wide = self._put(self.m_wide, mtn_bake.weld_s4s2(s2, s4, r24)[0])
        self.m_slip = self._put(self.m_slip, mtn_bake.weld_s4s1d(s1, s2, s4, r24, r14)[0])
        h12, h24, h14 = self._ratio(1, 2, True), self._ratio(2, 4, True), self._ratio(1, 4, True)
        self._sheet("s2s1", hill_s2s1(h2, h1, h12))
        self._sheet("s4s2", hill_s4s2(h4, h2, h24))
        self._sheet("s4s1d", hill_s4s1d(h4, h2, h1, h24, h14))

    def _lifted (self, gear, lift_px):
        img, ch, _old, light, inten, foot, _hd = gear[:7]
        _oh, hd = head(ch, lift_px)
        out = (img, ch, lift_px, light, inten, foot, hd)
        if len(gear) > 7:
            return out + tuple(gear[7:])
        return out

    def _state (self):
        return {
            "tiles": self.m_st,
            "zh": {str(g): self.m_zh[g] for g in SIZES},
            "zm": {str(g): self.m_zm[g] for g in SIZES},
            "margin": self.m_margin,
            "face": list(self.m_face),
            "base": self.m_base,
            "add": int(self.m_add.get()),
            "recur": int(self.m_recur.get()),
            "zoom": self.m_z,
            "tiles_on": self.m_tiles,
            "brush": self.m_brush,
            "skip": self.m_skip,
            "view": self.m_show,
            "panx": self.m_panx,
            "pany": self.m_pany,
        }

    def _fill_saves (self):
        names = list_saves()
        self.m_save_dd["values"] = names
        if self.m_save_v.get() not in names:
            self.m_save_v.set("")

    def _save_name (self, raw):
        name = (raw or "").strip()
        if name.endswith(MIX_EXT):
            name = name[:-len(MIX_EXT)]
        name = name.replace("/", "").replace("\\", "").strip()
        if name in ("", ".", ".."):
            return ""
        return name

    def on_save (self):
        name = simpledialog.askstring(
            "Save", "Name:", initialvalue=self.m_save_v.get(), parent=self.m_root)
        name = self._save_name(name)
        if not name:
            return
        path = os.path.join(MIX_DIR, name + MIX_EXT)
        try:
            os.makedirs(MIX_DIR, exist_ok=True)
            with open(path, "w") as f:
                json.dump(self._state(), f, indent=1)
            self.m_save_v.set(name)
            self._fill_saves()
        except Exception as ex:
            messagebox.showerror("Save", str(ex), parent=self.m_root)

    def on_load (self, _ev=None):
        name = self._save_name(self.m_save_v.get())
        if not name:
            return
        path = os.path.join(MIX_DIR, name + MIX_EXT)
        try:
            with open(path) as f:
                d = json.load(f)
            self._apply_state(d)
        except Exception as ex:
            messagebox.showerror("Load", str(ex), parent=self.m_root)

    def _apply_state (self, d):
        tiles = d.get("tiles")
        if tiles is not None:
            if len(tiles) != N_UNIT or any(len(row) != N_UNIT for row in tiles):
                raise ValueError("tile grid is not 16x16")
            self.m_st = [[int(v) % N_ST for v in row] for row in tiles]
        for g in SIZES:
            if "zh" in d and str(g) in d["zh"]:
                self.m_zh[g] = float(d["zh"][str(g)])
            if "zm" in d and str(g) in d["zm"]:
                self.m_zm[g] = float(d["zm"][str(g)])
        if "margin" in d:
            self.m_margin = float(d["margin"])
            if self.m_margin < 0.0:
                self.m_margin = 0.0
            margin(self.m_margin)
        if "face" in d and len(d["face"]) == 3:
            self.m_face = tuple(int(c) for c in d["face"])
            face(*self.m_face)
            self._face_swatch()
        if d.get("base") in ("brown", "gray"):
            self.m_base = d["base"]
        if "add" in d:
            self.m_add.set(1 if int(d["add"]) else 0)
            self.m_badd.config(text="Add" if self.m_add.get() else "Max")
        if "recur" in d:
            self.m_recur.set(1 if int(d["recur"]) else 0)
        if "zoom" in d:
            self.m_z = int(d["zoom"])
            if self.m_z < ZOOM_MIN:
                self.m_z = ZOOM_MIN
            if self.m_z > ZOOM_MAX:
                self.m_z = ZOOM_MAX
        if "tiles_on" in d:
            self.m_tiles = int(d["tiles_on"]) % len(TILE_TXT)
            self.m_btiles.config(text=TILE_TXT[self.m_tiles])
        if "brush" in d and int(d["brush"]) in BRUSH:
            self.m_brush = int(d["brush"])
            self.m_bbrush.config(text="s%d" % self.m_brush)
        if "skip" in d:
            self.m_skip = int(d["skip"]) % 3
            self.m_bskip.config(text=SKIP_NAME[self.m_skip])
        if "view" in d:
            self.m_show = 1 if int(d["view"]) else 0
            self.m_bshow.config(text="Grid" if self.m_show else "Sprites")
        if "panx" in d:
            self.m_panx = int(d["panx"])
        if "pany" in d:
            self.m_pany = int(d["pany"])
        if self.m_face_win is not None:
            try:
                if self.m_face_win.winfo_exists():
                    self.m_bbase.config(text="Brown" if self.m_base == "brown" else "Gray")
                    self._wheel_image()
                    self._face_mark()
            except Exception:
                pass
        self.tile_label()
        self._push_z(False)

    def _push_z (self, recenter=True):
        if self.m_pack is None or self.m_sheets is None:
            return
        for g in SIZES:
            self.m_pack[g] = self._lifted(self.m_pack[g], self.m_zm[g] * self.m_ms[g])
        self.m_fall = self._lifted(self.m_fall, self.m_zm[2] * self.m_ms[2])
        self.m_wide = self._lifted(self.m_wide, self.m_zm[4] * self.m_ms[4])
        self.m_slip = self._lifted(self.m_slip, self.m_zm[4] * self.m_ms[4])
        for name, g in (("s1", 1), ("s2", 2), ("s4", 4), ("s2s1", 2), ("s4s2", 4), ("s4s1d", 4)):
            img, _hl = self.m_sheets[name]
            self.m_sheets[name] = (img, self.m_zh[g] * self.m_hs[g])
        self._weld()
        peaks = tune((
            (self.m_sheets["s1"][0], self.m_sheets["s1"][1], self.m_pack[1][0], self.m_pack[1][2]),
            (self.m_sheets["s2"][0], self.m_sheets["s2"][1], self.m_pack[2][0], self.m_pack[2][2]),
            (self.m_sheets["s4"][0], self.m_sheets["s4"][1], self.m_pack[4][0], self.m_pack[4][2]),
            (self.m_sheets["s2s1"][0], self.m_sheets["s2s1"][1], self.m_fall[0], self.m_fall[2]),
            (self.m_sheets["s4s2"][0], self.m_sheets["s4s2"][1], self.m_wide[0], self.m_wide[2]),
            (self.m_sheets["s4s1d"][0], self.m_sheets["s4s1d"][1], self.m_slip[0], self.m_slip[2])))
        if not self.m_add.get():
            bands(peaks[0], peaks[2])
        self.m_peaks = peaks
        fh, sh, _rgb = tone()
        tex, snow, _a, _b = self.m_tone
        self.m_tone = (tex, snow, fh, sh)
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_scache = {}
        self.redraw(recenter)

    def on_press (self, ev):
        self.m_drag = True
        self.m_moved = False
        self.m_x0 = ev.x
        self.m_y0 = ev.y
        self.m_px = self.m_panx
        self.m_py = self.m_pany

    def on_drag (self, ev):
        if not self.m_drag:
            return
        dx, dy = ev.x - self.m_x0, ev.y - self.m_y0
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            self.m_moved = True
        if self.m_moved:
            self.m_panx = self.m_px + dx
            self.m_pany = self.m_py + dy
            self._show()

    def on_release (self, ev):
        if not self.m_drag:
            return
        self.m_drag = False
        if self.m_moved:
            return
        step = 1 if ev.num == 1 else -1
        self._cycle(ev.x, ev.y, step)

    def _cycle (self, x, y, step):
        if self.m_view is None:
            return
        wx = self.m_minx + (x - self.m_panx) / float(self.m_z)
        wy = self.m_miny + (y - self.m_pany) / float(self.m_z)
        hit = hit_unit(wx, wy)
        if hit is None:
            return
        r, c = hit
        brush_at(self.m_st, r, c, self.m_brush, step)
        self.tile_label()
        self.redraw(False)

    def _gear (self, name, n, cols):
        img, ch, g = load_sheet(name, n, cols)
        lift_px, light, inten, fab = lift_of(g)
        _oh, hd = head(ch, lift_px)
        return (img, ch, lift_px, light, inten, ch, hd), fab

    def reload (self):
        try:
            fab = ""
            pack = {}
            for g, name, n, cols in ((1, "s1", 4, 16), (2, "s2", 8, 16), (4, "s4", 16, 16)):
                gear, fab_g = self._gear(name, n, cols)
                if not fab:
                    fab = fab_g
                pack[g] = gear + (load_board(g),)
            fall, _fa = self._gear("s2s1", 8, 9)
            wide, _fb = self._gear("s4s2", 16, 9)
            slip, _fc = self._gear("s4s1d", 16, D_N * D_N)
            if fall[1] != pack[2][1] or wide[1] != pack[4][1] or slip[1] != pack[4][1]:
                raise RuntimeError("exotic cell does not match its size")
            sheets = {}
            for g, name, n, cols in (
                    (1, "s1", 4, 16), (2, "s2", 8, 16), (4, "s4", 16, 16),
                    (2, "s2s1", 8, 9), (4, "s4s2", 16, 9), (4, "s4s1d", 16, D_N * D_N)):
                leaf = "sheet_add.png" if name in ("s2s1", "s4s2", "s4s1d") else "sheet.png"
                img, _ch, _gs = load_sheet(name, n, cols, hill_dir(name), leaf)
                sheets[name] = (img, hill_lift(g))
            for g in SIZES:
                self.m_zh[g], self.m_hs[g] = z_part(HILL_CFG[g], g, 0.06)
                self.m_zm[g], self.m_ms[g] = z_part(MTN_CFG[g], g, 0.14)
        except Exception as ex:
            messagebox.showerror("Mountains", str(ex), parent=self.m_root)
            self.m_l.config(text=str(ex))
            return
        self.m_pack = pack
        self.m_fall = fall
        self.m_wide = wide
        self.m_slip = slip
        self.m_sheets = sheets
        self._weld()
        peaks = tune((
            (self.m_sheets["s1"][0], self.m_sheets["s1"][1], self.m_pack[1][0], self.m_pack[1][2]),
            (self.m_sheets["s2"][0], self.m_sheets["s2"][1], self.m_pack[2][0], self.m_pack[2][2]),
            (self.m_sheets["s4"][0], self.m_sheets["s4"][1], self.m_pack[4][0], self.m_pack[4][2]),
            (self.m_sheets["s2s1"][0], self.m_sheets["s2s1"][1], self.m_fall[0], self.m_fall[2]),
            (self.m_sheets["s4s2"][0], self.m_sheets["s4s2"][1], self.m_wide[0], self.m_wide[2]),
            (self.m_sheets["s4s1d"][0], self.m_sheets["s4s1d"][1], self.m_slip[0], self.m_slip[2])))
        if not self.m_add.get():
            bands(peaks[0], peaks[2])
        self.m_peaks = peaks
        face_h, snow_h, rgb = tone()
        self.m_face = rgb
        self._face_swatch()
        self.m_tone = (solid(rgb), solid((255, 255, 255)), face_h, snow_h)
        self.m_cache = {1: {}, 2: {}, 4: {}}
        self.m_fcache = {}
        self.m_wcache = {}
        self.m_scache = {}
        self.m_flats = {}
        self.m_tex = np.asarray(Image.open(fab).convert("RGB")) if fab and os.path.isfile(fab) else None
        self.redraw(True)

    def redraw (self, recenter):
        if self.m_pack is None or self.m_fall is None or self.m_wide is None or self.m_slip is None:
            return
        if self.m_sheets is None or self.m_tone is None:
            return
        face, snow, face_h, snow_h = self.m_tone
        img, minx, miny, nspr, nfall, nwide, nslip = paint(
            self.m_pack, self.m_fall, self.m_wide, self.m_slip, self.m_st, self.m_z,
            self.m_cache, self.m_fcache, self.m_wcache, self.m_scache, self.m_tiles,
            bool(self.m_recur.get()), self.m_skip, self.m_tex, self.m_flats,
            self.m_sheets, face, snow, face_h, snow_h, 0 if self.m_add.get() else 1, self.m_show)
        self.m_view = img
        self.m_minx = minx
        self.m_miny = miny
        nh = sum(self.m_st[r][c] == ST_HILL for r in range(N_UNIT) for c in range(N_UNIT))
        nm = sum(self.m_st[r][c] == ST_MTN for r in range(N_UNIT) for c in range(N_UNIT))
        self.m_lz.config(text="x%d" % self.m_z)
        if self.m_show:
            text = "16x16  hills %d  mountains %d  grid" % (nh, nm)
        else:
            text = "16x16  hills %d  mountains %d  sprites %d" % (nh, nm, nspr)
        if nfall:
            text += "  s2s1 %d" % nfall
        if nwide:
            text += "  s4s2 %d" % nwide
        if nslip:
            text += "  s4s1d %d" % nslip
        self.m_l.config(text=text)
        if recenter:
            self.m_panx = (CAN_W - img.shape[1]) // 2
            self.m_pany = (CAN_H - img.shape[0]) // 2
        self._show()

    def _show (self):
        if self.m_view is None:
            return
        shown = np.empty((CAN_H, CAN_W, 4), dtype=np.uint8)
        shown[:, :] = BG
        blit(shown, self.m_view, int(self.m_panx), int(self.m_pany))
        self.m_photo = ImageTk.PhotoImage(Image.fromarray(shown, "RGBA"))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    MtnMix().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
