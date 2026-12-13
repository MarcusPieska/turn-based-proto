#================================================================================================================================#
#=> - Bake s1 / s2 / s4 mating maps from the logical board -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, UNIT_W, UNIT_H, GRAD_SCALE_DIRS
from common import ensure_dir
import rect_noise_cfg as rcfg
import mate_board as mb
import mate_grad as mg
import grad_lib as gl
from tile_map.mate_map import sheet_wh, stamp

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

CFG_S1 = "s1-tuned-v1"
CFG_S2 = "s2-tuned-v1"
CFG_S4 = "s3-tuned-v1"
CFGS = ((1, CFG_S1), (2, CFG_S2), (4, CFG_S4))
N_SIDE = 4

def out_dir (g):
    return os.path.join(OUT_ROOT, "mate_maps", "s%d" % int(g))

def _u8 (arr):
    return np.clip(np.rint(np.clip(arr, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)

def _cells (board, grads):
    n = len(board)
    quads = gl._cache_quads(grads)
    h, w = grads[gl.GRAD_OUTER].shape
    buf = np.zeros((n * n, h, w), dtype=np.uint8)
    for r in range(n):
        for c in range(n):
            buf[r * n + c] = _u8(mg.assemble_cell(board, r, c, grads, quads))
    return buf

def bake (g, name, src):
    g = int(g)
    d, _path = rcfg.load_named(name)
    board_name = d.get("mate", "").strip()
    if not board_name:
        raise RuntimeError("%s has no mate" % name)
    board = mb.load_board(board_name)
    if len(board) != N_SIDE or any(len(row) != N_SIDE for row in board):
        raise RuntimeError("%s board %s is not %d" % (name, board_name, N_SIDE))
    grads = gl.load_all(src)
    arr = stamp(g, N_SIDE, _cells(board, grads))
    out = out_dir(g)
    ensure_dir(out)
    path = os.path.join(out, "map.png")
    Image.fromarray(arr, "RGBA").save(path)
    sw, sh = sheet_wh(g, N_SIDE)
    cfg = os.path.join(out, "map.cfg")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("gsize==%d\n" % g)
        f.write("n==%d\n" % N_SIDE)
        f.write("cfg==%s\n" % name)
        f.write("board==%s\n" % board_name)
        f.write("cell_w==%d\n" % (UNIT_W * g))
        f.write("cell_h==%d\n" % (UNIT_H * g))
        f.write("sheet_w==%d\n" % sw)
        f.write("sheet_h==%d\n" % sh)
        f.write("map==map.png\n")
    return path

def main (argv):
    dirs = {int(g): path for g, path in GRAD_SCALE_DIRS}
    n = 0
    for g, name in CFGS:
        print("wrote %s" % bake(g, name, dirs[g]))
        n += 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
