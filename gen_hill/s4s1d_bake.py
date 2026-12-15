#================================================================================================================================#
#=> - s1 directly on s4: other face is off, an s4 lip, an s2 lip, or an s2 body -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, MATE_BITS
from common import ensure_dir
from s4s2_bake import (
    CW, CH, G, S2_DIV, quad_dirs, face_s2, face_s4, forced, cell, split_gray, pack_gray,
    sheet_of, load_board)

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

N_SUPER = 4
PAD = 12
MODE_OFF = 0
MODE_S4 = 1
MODE_S2 = 2
MODE_S1 = 3
MODE_BODY = 4
N_MODE = 5
S1_DIV = 4

def out_dir ():
    return os.path.join(OUT_ROOT, "sprite_containers", "s4s1d")

def legal (dr, dc, d, mode, s4m, s2m, s1m):
    if mode == MODE_OFF:
        return True
    bit = MATE_BITS[d]
    if mode == MODE_S4:
        return face_s4(dr, dc, d) and (s4m & bit) != 0
    if mode == MODE_S2:
        return face_s2(dr, dc, d) and (s2m & bit) != 0
    if mode == MODE_S1:
        return face_s2(dr, dc, d) and (s1m & bit) != 0
    if mode == MODE_BODY:
        return (not face_s2(dr, dc, d)) and (s2m & bit) != 0
    return False

def keep_col (r, c, m0, m1, board):
    if m0 != MODE_S1 and m1 != MODE_S1:
        return False
    dr, dc = r % G, c % G
    d0, d1 = quad_dirs(dr, dc)
    s4m = int(board[(r // G) % N_SUPER][(c // G) % N_SUPER]) & 15
    s2m = int(board[(r // 2) % N_SUPER][(c // 2) % N_SUPER]) & 15
    s1m = int(board[r % N_SUPER][c % N_SUPER]) & 15
    for mode, d in ((m0, d0), (m1, d1)):
        if not legal(dr, dc, d, mode, s4m, s2m, s1m):
            return False
    return True

def masks_of (r, c, m0, m1):
    dr, dc = r % G, c % G
    d0, d1 = quad_dirs(dr, dc)
    s4 = 0
    s2 = 0
    s1 = 0
    body = False
    for mode, d in ((m0, d0), (m1, d1)):
        bit = MATE_BITS[d]
        if mode == MODE_S4 and face_s4(dr, dc, d):
            s4 |= bit
        elif mode == MODE_S2 and face_s2(dr, dc, d):
            s2 |= bit
        elif mode == MODE_BODY and not face_s2(dr, dc, d):
            body = True
        elif mode == MODE_S1 and face_s2(dr, dc, d):
            s1 |= bit
    if s2 or body:
        s2 |= forced(dr % 2, dc % 2)
    return s4, s2, s1

def combine (big, small, div, add):
    ag, bg, both = split_gray(big, small, div)
    if add:
        g = ag + bg
        g[g > 255] = 255
    else:
        g = np.maximum(ag, bg)
    return pack_gray(big, g, both)

def weld (big, s2, s1, s2m, s1m, add):
    cur = combine(big, s2, S2_DIV, add) if s2m else big
    if s1m:
        cur = combine(cur, s1, S1_DIV, add)
    return cur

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
            for col in range(cols):
                m0, m1 = col % N_MODE, col // N_MODE
                if not keep_col(r, c, m0, m1, board):
                    continue
                sm4, sm2, sm1 = masks_of(r, c, m0, m1)
                big = cell(s4, row, sm4)
                mid = cell(s2, s2_row, sm2) if sm2 else None
                one = cell(s1, s1_row, sm1) if sm1 else None
                y, x = row * CH, col * CW
                dst[y:y + CH, x:x + CW] = weld(big, mid, one, sm2, sm1, False)
                add[y:y + CH, x:x + CW] = weld(big, mid, one, sm2, sm1, True)
                live += 1
    d = out_dir()
    ensure_dir(d)
    path = os.path.join(d, "sheet.png")
    Image.fromarray(dst, "RGBA").save(path)
    Image.fromarray(add, "RGBA").save(os.path.join(d, "sheet_add.png"))
    cfg = os.path.join(d, "sheet.cfg")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("kind==s4s1d\n")
        f.write("gsize==%d\n" % G)
        f.write("n==%d\n" % n)
        f.write("n_rows==%d\n" % rows)
        f.write("n_cols==%d\n" % cols)
        f.write("cell_w==%d\n" % CW)
        f.write("cell_h==%d\n" % CH)
        f.write("pad==%d\n" % PAD)
        f.write("board==%s\n" % board_name)
        f.write("col==e0+5*e1\n")
        f.write("mode_off==0\n")
        f.write("mode_s4==1\n")
        f.write("mode_s2==2\n")
        f.write("mode_s1==3\n")
        f.write("mode_body==4\n")
        f.write("s2_div==%d\n" % S2_DIV)
        f.write("s1_div==%d\n" % S1_DIV)
        f.write("live==%d\n" % live)
        f.write("weld_max==sheet.png\n")
        f.write("weld_add==sheet_add.png\n")
    return path, live

def main (argv):
    path, live = bake()
    print("s4>s1 direct sprites: %d" % live)
    print("wrote %s" % path)
    print("wrote %s" % os.path.join(os.path.dirname(path), "sheet_add.png"))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
