#================================================================================================================================#
#=> - s4 to s2 fallback sheet: max of the s4 subtile and the s2 tile -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, UNIT_W, UNIT_H, MATE_BITS, NOISE_CFG_S4
from common import ensure_dir
import rect_noise_cfg as rcfg
import mate_board as mb

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

CFG = NOISE_CFG_S4
N_SUPER = 4
PAD = 12
CW = UNIT_W + 2 * PAD
CH = UNIT_H + 2 * PAD
MODE_OFF = 0
MODE_S4 = 1
MODE_S2 = 2
N_MODE = 3
S2_DIV = 2
G = 4

def out_dir ():
    return os.path.join(OUT_ROOT, "sprite_containers", "s4s2")

def sheet_of (g):
    d = os.path.join(OUT_ROOT, "sprite_containers", "s%d" % int(g))
    return np.asarray(Image.open(os.path.join(d, "sheet.png")).convert("RGBA"))

def load_board ():
    d, _path = rcfg.load_named(CFG)
    name = d.get("mate", "").strip()
    if not name:
        raise RuntimeError("%s has no mate" % CFG)
    return name, mb.load_board(name)

def forced (dr, dc):
    m = 0
    if dr > 0:
        m |= 1
    if dc < 1:
        m |= 2
    if dr < 1:
        m |= 4
    if dc > 0:
        m |= 8
    return m

QUAD = ((0, 3), (0, 1), (2, 3), (2, 1))

def quad_dirs (dr, dc):
    return QUAD[(dr // 2) * 2 + (dc // 2)]

def face_s2 (dr, dc, d):
    a, b = QUAD[(dr % 2) * 2 + (dc % 2)]
    return d == a or d == b

def face_s4 (dr, dc, d):
    h = G // 2
    if d == 0:
        return dr < h
    if d == 1:
        return dc >= h
    if d == 2:
        return dr >= h
    return dc < h

def keep_col (r, c, m0, m1, board):
    if m0 != MODE_S2 and m1 != MODE_S2:
        return False
    dr, dc = r % G, c % G
    d0, d1 = quad_dirs(dr, dc)
    s4m = int(board[(r // G) % N_SUPER][(c // G) % N_SUPER]) & 15
    s2m = int(board[(r // 2) % N_SUPER][(c // 2) % N_SUPER]) & 15
    for mode, d in ((m0, d0), (m1, d1)):
        bit = MATE_BITS[d]
        if mode == MODE_S4 and (s4m & bit) == 0:
            return False
        if mode == MODE_S2 and (s2m & bit) == 0:
            return False
    return True

def masks_of (r, c, m0, m1):
    dr, dc = r % G, c % G
    d0, d1 = quad_dirs(dr, dc)
    s4 = 0
    s2 = forced(dr % 2, dc % 2)
    for mode, d in ((m0, d0), (m1, d1)):
        bit = MATE_BITS[d]
        if mode == MODE_S4 and face_s4(dr, dc, d):
            s4 |= bit
        elif mode == MODE_S2 and face_s2(dr, dc, d):
            s2 |= bit
    return s4, s2

def split_gray (big, small, div):
    am = (big[:, :, 0] == 255) & (big[:, :, 1] == 0) & (big[:, :, 2] == 255)
    bm = (small[:, :, 0] == 255) & (small[:, :, 1] == 0) & (small[:, :, 2] == 255)
    ag = big[:, :, 0].astype(np.uint16)
    bg = small[:, :, 0].astype(np.uint16) // div
    ag[am] = 0
    bg[bm] = 0
    return ag, bg, am & bm

def pack_gray (src, g, both):
    out = np.empty_like(src)
    gg = g.astype(np.uint8)
    out[:, :, 0] = gg
    out[:, :, 1] = gg
    out[:, :, 2] = gg
    out[:, :, 3] = 255
    out[both, 0] = 255
    out[both, 1] = 0
    out[both, 2] = 255
    return out

def max_cell (big, small):
    ag, bg, both = split_gray(big, small, S2_DIV)
    return pack_gray(big, np.maximum(ag, bg), both)

def add_cell (big, small):
    ag, bg, both = split_gray(big, small, S2_DIV)
    g = ag + bg
    g[g > 255] = 255
    return pack_gray(big, g, both)

def cell (sheet, row, col):
    y, x = row * CH, col * CW
    return sheet[y:y + CH, x:x + CW]

def bake ():
    board_name, board = load_board()
    s4 = sheet_of(4)
    s2 = sheet_of(2)
    n = N_SUPER * G
    n2 = N_SUPER * 2
    rows = n * n
    cols = N_MODE * N_MODE
    dst = np.zeros((rows * CH, cols * CW, 4), dtype=np.uint8)
    dst[:, :, 0] = 255
    dst[:, :, 2] = 255
    dst[:, :, 3] = 255
    add = dst.copy()
    live = 0
    for r in range(n):
        for c in range(n):
            row = r * n + c
            s2_row = (r % n2) * n2 + (c % n2)
            for col in range(cols):
                m0, m1 = col % N_MODE, col // N_MODE
                if not keep_col(r, c, m0, m1, board):
                    continue
                sm4, sm2 = masks_of(r, c, m0, m1)
                big = cell(s4, row, sm4)
                small = cell(s2, s2_row, sm2)
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = max_cell(big, small)
                add[y:y + CH, x:x + CW] = add_cell(big, small)
                live += 1
    d = out_dir()
    ensure_dir(d)
    path = os.path.join(d, "sheet.png")
    Image.fromarray(dst, "RGBA").save(path)
    Image.fromarray(add, "RGBA").save(os.path.join(d, "sheet_add.png"))
    cfg = os.path.join(d, "sheet.cfg")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("kind==s4s2\n")
        f.write("gsize==%d\n" % G)
        f.write("n==%d\n" % n)
        f.write("n_rows==%d\n" % rows)
        f.write("n_cols==%d\n" % cols)
        f.write("cell_w==%d\n" % CW)
        f.write("cell_h==%d\n" % CH)
        f.write("pad==%d\n" % PAD)
        f.write("board==%s\n" % board_name)
        f.write("col==e0+3*e1\n")
        f.write("mode_off==0\n")
        f.write("mode_s4==1\n")
        f.write("mode_s2==2\n")
        f.write("s2_div==%d\n" % S2_DIV)
        f.write("live==%d\n" % live)
        f.write("weld_max==sheet.png\n")
        f.write("weld_add==sheet_add.png\n")
    return path, live

def main (argv):
    path, live = bake()
    print("s4>s2 live sprites: %d" % live)
    print("wrote %s" % path)
    print("wrote %s" % os.path.join(os.path.dirname(path), "sheet_add.png"))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
