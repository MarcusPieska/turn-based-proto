#================================================================================================================================#
#=> - Bake s1 / s2 / s4 sprite containers (unit row, 16 mating columns) -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, UNIT_W, UNIT_H
from common import ensure_dir, mate_mask_name
import rect_noise_cfg as rcfg
import mate_board as mb
from tile_map.sheet import wh, build

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

CFG_S1 = "s1-tuned-v1"
CFG_S2 = "s2-tuned-v1"
CFG_S4 = "s3-tuned-v1"
CFGS = ((1, CFG_S1), (2, CFG_S2), (4, CFG_S4))
N_SIDE = 4

def out_dir (g):
    return os.path.join(OUT_ROOT, "sprite_containers", "s%d" % int(g))

def map_path (g):
    return os.path.join(OUT_ROOT, "tile_maps", "s%d" % int(g), "map.png")

def mate_path (g):
    return os.path.join(OUT_ROOT, "mate_maps", "s%d" % int(g), "map.png")

def grad_dir (g):
    return os.path.join(OUT_ROOT, "mate_grads", "s%d" % int(g))

def load_grad (g, tw, th):
    buf = np.zeros((16, th, tw), dtype=np.uint8)
    d = grad_dir(g)
    for mate in range(16):
        name = "%02d_%s.png" % (mate, mate_mask_name(mate))
        im = np.asarray(Image.open(os.path.join(d, name)))
        if im.shape[0] != th or im.shape[1] != tw:
            raise RuntimeError("%s is %s" % (name, im.shape))
        mag = (im[:, :, 0] == 255) & (im[:, :, 1] == 0) & (im[:, :, 2] == 255)
        gray = im[:, :, 0].copy()
        gray[mag] = 0
        buf[mate] = gray
    return buf

def load_board (name):
    d, _path = rcfg.load_named(name)
    board_name = d.get("mate", "").strip()
    if not board_name:
        raise RuntimeError("%s has no mate" % name)
    board = mb.load_board(board_name)
    if len(board) != N_SIDE or any(len(row) != N_SIDE for row in board):
        raise RuntimeError("%s board %s is not %d" % (name, board_name, N_SIDE))
    return board_name, board

def allow_of (g, board):
    g = int(g)
    n = N_SIDE * g
    buf = np.zeros(n * n, dtype=np.uint8)
    for r in range(n):
        for c in range(n):
            buf[r * n + c] = int(board[r // g][c // g]) & 15
    return buf

def live_n (arr, cw, ch, rows, cols):
    ys = np.arange(rows) * ch + ch // 2
    xs = np.arange(cols) * cw + cw // 2
    p = arr[np.ix_(ys, xs)]
    mag = (p[:, :, 0] == 255) & (p[:, :, 1] == 0) & (p[:, :, 2] == 255)
    return int(np.size(mag) - int(np.sum(mag)))

def bake (g, name, grad):
    g = int(g)
    board_name, board = load_board(name)
    src = np.asarray(Image.open(map_path(g)))
    mate = np.asarray(Image.open(mate_path(g)))
    grad2 = load_grad(g, UNIT_W * g, UNIT_H * g) if g > 1 else None
    arr = build(g, src, mate, grad, allow_of(g, board), grad2)
    d = out_dir(g)
    ensure_dir(d)
    path = os.path.join(d, "sheet.png")
    Image.fromarray(arr, "RGBA").save(path)
    sw, sh, cw, ch, rows, cols = wh(g)
    nlive = live_n(arr, cw, ch, rows, cols)
    cfg = os.path.join(d, "sheet.cfg")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("gsize==%d\n" % g)
        f.write("n==%d\n" % (4 * g))
        f.write("n_rows==%d\n" % rows)
        f.write("n_cols==%d\n" % cols)
        f.write("cell_w==%d\n" % cw)
        f.write("cell_h==%d\n" % ch)
        f.write("pad==%d\n" % ((cw - UNIT_W) // 2))
        f.write("sheet_w==%d\n" % sw)
        f.write("sheet_h==%d\n" % sh)
        f.write("row_order==r*n+c\n")
        f.write("col_order==mate_mask_0_to_15\n")
        f.write("grad==s1\n")
        f.write("board==%s\n" % board_name)
        f.write("fill==subset\n")
        f.write("mate_map==%s\n" % mate_path(g))
        for mate in range(16):
            f.write("col_%02d==%s\n" % (mate, mate_mask_name(mate)))
    return path, nlive

def main (argv):
    want = None
    if len(argv) > 1 and argv[1].strip():
        want = int(argv[1].strip())
    grad = load_grad(1, UNIT_W, UNIT_H)
    n = 0
    live = 0
    for g, name in CFGS:
        if want is not None and g != want:
            continue
        path, nlive = bake(g, name, grad)
        print("s%d live sprites: %d" % (g, nlive))
        print("wrote %s" % path)
        live += nlive
        n += 1
    if n == 0:
        raise RuntimeError("no container for gsize %s" % argv[1])
    if n > 1:
        print("all sheets live sprites: %d" % live)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
