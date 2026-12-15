#================================================================================================================================#
#=> - s4 to s1: non-mating s2 on the s4, then the mating s1 on the facing cell -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, MATE_BITS
from common import ensure_dir
from s4s2_bake import (
    CW, CH, G, S2_DIV, quad_dirs, face_s2, forced, cell, max_cell, add_cell, split_gray, pack_gray,
    sheet_of, load_board)

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

N_SUPER = 4
PAD = 12
MODE_OFF = 0
MODE_S1 = 1
N_MODE = 2
S1_DIV = 4

def out_dir ():
    return os.path.join(OUT_ROOT, "sprite_containers", "s4s1")

def keep_col (r, c, m0, m1, board):
    dr, dc = r % G, c % G
    d0, d1 = quad_dirs(dr, dc)
    unit = int(board[r % N_SUPER][c % N_SUPER]) & 15
    for mode, d in ((m0, d0), (m1, d1)):
        if mode == MODE_OFF:
            continue
        if not face_s2(dr, dc, d) or (unit & MATE_BITS[d]) == 0:
            return False
    return True

def s1_mask (dr, dc, m0, m1):
    d0, d1 = quad_dirs(dr, dc)
    m = 0
    if m0 == MODE_S1 and face_s2(dr, dc, d0):
        m |= MATE_BITS[d0]
    if m1 == MODE_S1 and face_s2(dr, dc, d1):
        m |= MATE_BITS[d1]
    return m

def with_s1 (mid, s1, mask, add):
    if mask == 0:
        return mid
    ag, bg, both = split_gray(mid, s1, S1_DIV)
    if add:
        g = ag + bg
        g[g > 255] = 255
    else:
        g = np.maximum(ag, bg)
    return pack_gray(mid, g, both)

def fuse (fn, big, s2, s1, mask, add):
    return with_s1(fn(big, s2), s1, mask, add)

def bake ():
    board_name, board = load_board()
    s4 = sheet_of(4)
    s2 = sheet_of(2)
    s1 = sheet_of(1)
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
            s1_row = (r % N_SUPER) * N_SUPER + (c % N_SUPER)
            dr, dc = r % G, c % G
            for col in range(cols):
                m0, m1 = col % N_MODE, col // N_MODE
                if not keep_col(r, c, m0, m1, board):
                    continue
                sm = s1_mask(dr, dc, m0, m1)
                big = cell(s4, row, 0)
                small = cell(s2, s2_row, forced(dr % 2, dc % 2))
                one = cell(s1, s1_row, sm) if sm else None
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = fuse(max_cell, big, small, one, sm, False)
                add[y:y + CH, x:x + CW] = fuse(add_cell, big, small, one, sm, True)
                live += 1
    d = out_dir()
    ensure_dir(d)
    path = os.path.join(d, "sheet.png")
    Image.fromarray(dst, "RGBA").save(path)
    Image.fromarray(add, "RGBA").save(os.path.join(d, "sheet_add.png"))
    cfg = os.path.join(d, "sheet.cfg")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("kind==s4s1\n")
        f.write("gsize==%d\n" % G)
        f.write("n==%d\n" % n)
        f.write("n_rows==%d\n" % rows)
        f.write("n_cols==%d\n" % cols)
        f.write("cell_w==%d\n" % CW)
        f.write("cell_h==%d\n" % CH)
        f.write("pad==%d\n" % PAD)
        f.write("board==%s\n" % board_name)
        f.write("col==e0+2*e1\n")
        f.write("mode_off==0\n")
        f.write("mode_s1==1\n")
        f.write("s2_div==%d\n" % S2_DIV)
        f.write("s1_div==%d\n" % S1_DIV)
        f.write("live==%d\n" % live)
        f.write("weld_max==sheet.png\n")
        f.write("weld_add==sheet_add.png\n")
    return path, live

def main (argv):
    path, live = bake()
    print("s4>s1 live sprites: %d" % live)
    print("wrote %s" % path)
    print("wrote %s" % os.path.join(os.path.dirname(path), "sheet_add.png"))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
