#================================================================================================================================#
#=> - Bake the 16 matings at s1 / s2 / s4 from the gradient geometry -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, GRAD_SCALE_DIRS, MATE_N, MATE_BITS, MAGENTA
from common import ensure_dir, make_mask, mate_mask_name
import mate_board as mb
import mate_grad as mg
import grad_lib as gl

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

CELL = 1

def out_dir (g):
    return os.path.join(OUT_ROOT, "mate_grads", "s%d" % int(g))

def _png (arr):
    h, w = arr.shape
    mask = make_mask(w, h) > 0
    g = np.clip(np.rint(np.clip(arr, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[:, :, 0] = MAGENTA[0]
    rgba[:, :, 1] = MAGENTA[1]
    rgba[:, :, 2] = MAGENTA[2]
    rgba[:, :, 3] = MAGENTA[3]
    rgba[mask, 0] = g[mask]
    rgba[mask, 1] = g[mask]
    rgba[mask, 2] = g[mask]
    rgba[mask, 3] = 255
    return Image.fromarray(rgba, "RGBA")

def _board (mask):
    board = mb.empty_board(MATE_N)
    for d, bit in enumerate(MATE_BITS):
        if int(mask) & bit:
            mb.set_edge(board, CELL, CELL, d, True, MATE_N)
    return board

def bake ():
    n = 0
    for g, src in GRAD_SCALE_DIRS:
        grads = gl.load_all(src)
        quads = gl._cache_quads(grads)
        d = out_dir(g)
        ensure_dir(d)
        for mask in range(16):
            arr = mg.assemble_cell(_board(mask), CELL, CELL, grads, quads)
            name = "%02d_%s.png" % (mask, mate_mask_name(mask))
            _png(arr).save(os.path.join(d, name))
            n += 1
        cfg = os.path.join(d, "mate.cfg")
        h, w = arr.shape
        with open(cfg, "w", encoding="utf-8") as f:
            f.write("gsize==%d\n" % int(g))
            f.write("src==%s\n" % src)
            f.write("sheet_w==%d\n" % w)
            f.write("sheet_h==%d\n" % h)
            f.write("mates==16\n")
    return n

def main (argv):
    n = bake()
    print("wrote %d matings" % n)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
