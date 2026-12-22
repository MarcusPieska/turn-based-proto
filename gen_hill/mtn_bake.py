#================================================================================================================================#
#=> - Mountain height sheets, one per hill container, lip cut from the wrapped board -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, UNIT_W, UNIT_H
from common import ensure_dir, make_mask, mate_mask_name
import rect_noise as rn
import rect_noise_cfg as rcfg
import curve as curve_lib
from rect_noise_view import MODE_OFF
from mtn_view import (
    HILL_CFG, MTN_CFG, noise_cell, mtn_layers, grad_path, load_outer, remap_mask,
    modes_of, weights_of, pick)
from container_bake import load_board, allow_of, mate_path
from tile_map.field import sheet_wh
from tile_map.sheet import build, wh
import s2s1_bake
import s4s2_bake
import s4s1_bake
import s4s1d_bake

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

PAD = 12
N_SIDE = 4
CW = s2s1_bake.CW
CH = s2s1_bake.CH
PLAIN = ((1, "s1"), (2, "s2"), (4, "s4"))

#================================================================================================================================#
#=> - Noise board and grads -
#================================================================================================================================#

def zlift (g):
    d, _p = rcfg.load_named(MTN_CFG[g])
    z = rcfg._f(d, "z_scale", 0.14)
    ref = rcfg._f(d, "z_ref_w", rn.Z_REF_W)
    mult = rcfg._f(d, "z_mesh_z_mult", rn.Z_MESH_Z_MULT)
    return z * float(g) * ref * mult

def hill_seed (g, d):
    if g == 2:
        return rcfg._i(d, "noise_set_2_seed", 1)
    if g == 4:
        return rcfg._i(d, "noise_set_4_seed", 2)
    return rcfg._i(d, "noise_set_1_seed", 0)

def prep (g):
    hill, _p = rcfg.load_named(HILL_CFG[g])
    rcfg.apply_module(hill)
    mtn, _q = rcfg.load_named(MTN_CFG[g])
    modes = modes_of(mtn)
    wts = weights_of(mtn)
    if not any(m != MODE_OFF for m in modes):
        modes = modes_of(hill)
        wts = weights_of(hill)
    lin, eq = mtn_layers(g, hill_seed(g, hill))
    arrs, ww = pick(lin, eq, modes, wts)
    curve = mtn.get("curve") or hill.get("curve") or curve_lib.get_active()
    lut = rn.bake_curve_lut(curve_lib.load_line(curve))
    return {"arrs": arrs, "wts": ww, "lut": lut, "curve": curve, "noise": {}}

def noise_of (pack, g, sr, sc):
    key = (sr, sc)
    hit = pack["noise"].get(key)
    if hit is None:
        hit = noise_cell(pack["arrs"], pack["wts"], g, sr, sc, True)
        pack["noise"][key] = hit
    return hit

def board_bounds (g, n=N_SIDE):
    tw, th = UNIT_W * g, UNIT_H * g
    dx, dy = tw // 2, th // 2
    x0 = y0 = x1 = y1 = None
    for r in range(n):
        for c in range(n):
            cx = (c - r) * dx
            cy = (c + r) * dy
            L, R = cx - tw // 2, cx + tw // 2
            T, B = cy - th // 2, cy + th // 2
            x0 = L if x0 is None else min(x0, L)
            x1 = R if x1 is None else max(x1, R)
            y0 = T if y0 is None else min(y0, T)
            y1 = B if y1 is None else max(y1, B)
    return x0, y0, x1 - x0, y1 - y0, tw, th, dx, dy

def noise_board (g, pack):
    minx, miny, w, h, tw, th, dx, dy = board_bounds(g)
    sw, sh = sheet_wh(g, N_SIDE)
    if sw != w or sh != h:
        raise RuntimeError("s%d board %sx%s map %sx%s" % (g, w, h, sw, sh))
    dst = np.zeros((h, w, 4), np.uint8)
    dst[:, :, 0] = 255
    dst[:, :, 2] = 255
    dst[:, :, 3] = 255
    diam = make_mask(tw, th) > 0
    for r in range(N_SIDE):
        for c in range(N_SIDE):
            gray = np.rint(np.clip(noise_of(pack, g, r, c), 0.0, 1.0) * 255.0).astype(np.uint8)
            ox = (c - r) * dx - tw // 2 - minx
            oy = (c + r) * dy - th // 2 - miny
            tile = dst[oy:oy + th, ox:ox + tw]
            tile[diam, 0] = gray[diam]
            tile[diam, 1] = gray[diam]
            tile[diam, 2] = gray[diam]
    return dst

def grad_u8 (g, lut):
    p = rn.gsize_params(g)
    buf = np.zeros((16, p["h"], p["w"]), np.uint8)
    for m in range(16):
        stem = "%02d_%s" % (m, mate_mask_name(m))
        raw = load_outer(grad_path("minor-lvl1", g, "EW/" + stem), p["w"], p["h"])
        buf[m] = np.rint(np.clip(remap_mask(raw, lut), 0.0, 1.0) * 255.0).astype(np.uint8)
    return np.ascontiguousarray(buf)

DX = UNIT_W // 2
DY = UNIT_H // 2
UW = UNIT_W
UH = UNIT_H

def half_of (g, dr, dc):
    h = g // 2
    m = 1 if dr < h else 4
    m |= 8 if dc < h else 2
    return m

def canon_mask (g, dr, dc, allow):
    if g == 4:
        h = g // 2
        m = 0
        if dr < h and (allow & 1):
            m |= 1
        if dr >= h and (allow & 4):
            m |= 4
        if dc < h and (allow & 8):
            m |= 8
        if dc >= h and (allow & 2):
            m |= 2
        return m
    m = 0
    if g > 1 and dr > 0:
        m |= 1
    if g > 1 and dc < g - 1:
        m |= 2
    if g > 1 and dr < g - 1:
        m |= 4
    if g > 1 and dc > 0:
        m |= 8
    if dr == 0 and (allow & 1):
        m |= 1
    if dc == g - 1 and (allow & 2):
        m |= 2
    if dr == g - 1 and (allow & 4):
        m |= 4
    if dc == 0 and (allow & 8):
        m |= 8
    return m

def height_board (g, board, grads, src):
    minx, miny, w, h, _tw, _th, _dx, _dy = board_bounds(g)
    dst = np.zeros((h, w, 4), np.uint8)
    dst[:, :, 0] = 255
    dst[:, :, 2] = 255
    dst[:, :, 3] = 255
    ly, lx = np.nonzero(make_mask(UW, UH) > 0)
    lx = lx.astype(np.int32)
    ly = ly.astype(np.int32)
    n = N_SIDE * g
    stw, sth = UW * g, UH * g
    sdx, sdy = DX * g, DY * g
    for r in range(n):
        for c in range(n):
            dr, dc = r % g, c % g
            allow = int(board[r // g][c // g]) & 15
            mask = canon_mask(g, dr, dc, allow)
            sm = mask if g == 1 else (mask & half_of(g, dr, dc))
            sr, sc = r // g, c // g
            cx = (c - r) * DX
            cy = (c + r) * DY - (g - 1) * DY
            mx = cx - UW // 2 + lx - minx
            my = cy - UH // 2 + ly - miny
            wx = cx - UW // 2 + lx
            wy = cy - UH // 2 + ly
            sx = wx - ((sc - sr) * sdx - stw // 2)
            sy = wy - ((sc + sr) * sdy - sth // 2)
            ok = (sx >= 0) & (sy >= 0) & (sx < stw) & (sy < sth)
            ok &= (mx >= 0) & (my >= 0) & (mx < w) & (my < h)
            pix = src[my[ok], mx[ok]]
            mag = (pix[:, 0] == 255) & (pix[:, 1] == 0) & (pix[:, 2] == 255)
            ok_i = np.flatnonzero(ok)
            keep = ok_i[~mag]
            if keep.size == 0:
                continue
            nv = src[my[keep], mx[keep], 0].astype(np.int32)
            gv = grads[sm][sy[keep], sx[keep]].astype(np.int32)
            hh = np.clip((nv * gv + 127) // 255, 0, 255).astype(np.uint8)
            dst[my[keep], mx[keep], 0] = hh
            dst[my[keep], mx[keep], 1] = hh
            dst[my[keep], mx[keep], 2] = hh
    return dst

def lip_n (arr, rows, cols):
    n = 0
    for row in range(rows):
        for col in range(cols):
            if (col & 1) == 0:
                continue
            y, x = row * CH, col * CW
            top = arr[y:y + PAD, x:x + CW]
            mag = (top[:, :, 0] == 255) & (top[:, :, 1] == 0) & (top[:, :, 2] == 255)
            n += int((~mag).sum())
    return n

#================================================================================================================================#
#=> - Plain sheets -
#================================================================================================================================#

def bake_plain (g, pack):
    _name, board = load_board(HILL_CFG[g])
    src = noise_board(g, pack)
    mate = np.asarray(Image.open(mate_path(g)).convert("RGBA"))
    if mate.shape != src.shape:
        raise RuntimeError("s%d mate %s noise %s" % (g, mate.shape, src.shape))
    grads = grad_u8(g, pack["lut"])
    ht = height_board(g, board, grads, src)
    if g == 1:
        arr = build(g, src, mate, grads, allow_of(g, board), None, 2, ht)
    else:
        arr = build(g, src, mate, np.zeros(1, np.uint8), allow_of(g, board), grads, 2, ht)
    _sw, _sh, cw, ch, rows, cols = wh(g)
    if cw != CW or ch != CH or arr.shape != (_sh, _sw, 4):
        raise RuntimeError("s%d sheet %s" % (g, arr.shape))
    if lip_n(arr, rows, cols) <= 0:
        raise RuntimeError("s%d sheet has no lip" % g)
    nlive = 0
    view = arr.reshape(rows, ch, cols, cw, 4)
    cen = view[:, ch // 2, :, cw // 2, :]
    mag = (cen[:, :, 0] == 255) & (cen[:, :, 1] == 0) & (cen[:, :, 2] == 255)
    nlive = int(np.size(mag) - int(np.sum(mag)))
    return arr, N_SIDE * g, rows, cols, nlive

#================================================================================================================================#
#=> - Cross-size weld -
#================================================================================================================================#

def blank (rows, cols):
    dst = np.zeros((rows * CH, cols * CW, 4), np.uint8)
    dst[:, :, 0] = 255
    dst[:, :, 2] = 255
    dst[:, :, 3] = 255
    return dst

def max_at (big, small, scale):
    am = (big[:, :, 0] == 255) & (big[:, :, 1] == 0) & (big[:, :, 2] == 255)
    bm = (small[:, :, 0] == 255) & (small[:, :, 1] == 0) & (small[:, :, 2] == 255)
    ag = big[:, :, 0].astype(np.float32)
    bg = small[:, :, 0].astype(np.float32) * float(scale)
    ag[am] = 0.0
    bg[bm] = 0.0
    gg = np.clip(np.rint(np.maximum(ag, bg)), 0, 255).astype(np.uint8)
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

def weld_s2s1 (s1, s2, scale):
    b = s2s1_bake
    _name, board = b.load_board()
    n = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank(rows, cols)
    live = 0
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
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = max_at(b.cell(s2, row, sm2), b.cell(s1, s1_row, sm1), scale)
                live += 1
    return dst, n, rows, cols, live

def weld_s4s2 (s2, s4, scale):
    b = s4s2_bake
    _name, board = b.load_board()
    n = b.N_SUPER * b.G
    n2 = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank(rows, cols)
    live = 0
    for r in range(n):
        for c in range(n):
            row = r * n + c
            s2_row = (r % n2) * n2 + (c % n2)
            for col in range(cols):
                m0, m1 = col % b.N_MODE, col // b.N_MODE
                if not b.keep_col(r, c, m0, m1, board):
                    continue
                sm4, sm2 = b.masks_of(r, c, m0, m1)
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = max_at(b.cell(s4, row, sm4), b.cell(s2, s2_row, sm2), scale)
                live += 1
    return dst, n, rows, cols, live

def weld_s4s1 (s1, s2, s4, scale2, scale1):
    b = s4s1_bake
    _name, board = b.load_board()
    n = b.N_SUPER * b.G
    n2 = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank(rows, cols)
    live = 0
    for r in range(n):
        for c in range(n):
            row = r * n + c
            s2_row = (r % n2) * n2 + (c % n2)
            s1_row = (r % b.N_SUPER) * b.N_SUPER + (c % b.N_SUPER)
            dr, dc = r % b.G, c % b.G
            for col in range(cols):
                m0, m1 = col % b.N_MODE, col // b.N_MODE
                if not b.keep_col(r, c, m0, m1, board):
                    continue
                sm = b.s1_mask(dr, dc, m0, m1)
                cur = max_at(b.cell(s4, row, 0), b.cell(s2, s2_row, b.forced(dr % 2, dc % 2)), scale2)
                if sm:
                    cur = max_at(cur, b.cell(s1, s1_row, sm), scale1)
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = cur
                live += 1
    return dst, n, rows, cols, live

def weld_s4s1d (s1, s2, s4, scale2, scale1):
    b = s4s1d_bake
    _name, board = b.load_board()
    n = b.N_SUPER * b.G
    n2 = b.N_SUPER * 2
    rows, cols = n * n, b.N_MODE * b.N_MODE
    dst = blank(rows, cols)
    live = 0
    for r in range(n):
        for c in range(n):
            row = r * n + c
            s2_row = (r % n2) * n2 + (c % n2)
            s1_row = (r % b.N_SUPER) * b.N_SUPER + (c % b.N_SUPER)
            for col in range(cols):
                m0, m1 = col % b.N_MODE, col // b.N_MODE
                if not b.keep_col(r, c, m0, m1, board):
                    continue
                _s4, sm2, sm1 = b.masks_of(r, c, m0, m1)
                cur = b.cell(s4, row, _s4)
                if sm2:
                    cur = max_at(cur, b.cell(s2, s2_row, sm2), scale2)
                if sm1:
                    cur = max_at(cur, b.cell(s1, s1_row, sm1), scale1)
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = cur
                live += 1
    return dst, n, rows, cols, live

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

def save (name, g, arr, n, rows, cols, live, curve):
    out = os.path.join(OUT_ROOT, "sprite_sheets_mtn", name)
    ensure_dir(out)
    path = os.path.join(out, "sheet.png")
    Image.fromarray(arr, "RGBA").save(path)
    with open(os.path.join(out, "sheet.cfg"), "w", encoding="utf-8") as f:
        f.write("kind==mtn\n")
        f.write("mode==Mtn\n")
        f.write("src==%s\n" % name)
        f.write("gsize==%d\n" % g)
        f.write("n==%d\n" % n)
        f.write("n_rows==%d\n" % rows)
        f.write("n_cols==%d\n" % cols)
        f.write("cell_w==%d\n" % CW)
        f.write("cell_h==%d\n" % CH)
        f.write("pad==%d\n" % PAD)
        f.write("sheet_w==%d\n" % arr.shape[1])
        f.write("sheet_h==%d\n" % arr.shape[0])
        f.write("grad==minor-lvl1/EW\n")
        f.write("curve==%s\n" % curve)
        f.write("lip==cut\n")
        f.write("weld==max\n")
        f.write("live==%d\n" % live)
    return path, live

def bake ():
    packs = {}
    plains = {}
    out = []
    for g, name in PLAIN:
        packs[g] = prep(g)
        arr, n, rows, cols, live = bake_plain(g, packs[g])
        plains[g] = arr
        out.append(save(name, g, arr, n, rows, cols, live, packs[g]["curve"]))
    z1, z2, z4 = zlift(1), zlift(2), zlift(4)
    jobs = (
        ("s2s1", 2, weld_s2s1(plains[1], plains[2], z1 / z2)),
        ("s4s2", 4, weld_s4s2(plains[2], plains[4], z2 / z4)),
        ("s4s1", 4, weld_s4s1(plains[1], plains[2], plains[4], z2 / z4, z1 / z4)),
        ("s4s1d", 4, weld_s4s1d(plains[1], plains[2], plains[4], z2 / z4, z1 / z4)),
    )
    for name, g, got in jobs:
        arr, n, rows, cols, live = got
        out.append(save(name, g, arr, n, rows, cols, live, packs[g]["curve"]))
    return out

def main (argv):
    for path, nlive in bake():
        print("wrote %s  live %d" % (path, nlive))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
