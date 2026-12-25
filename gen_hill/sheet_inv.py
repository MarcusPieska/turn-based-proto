#================================================================================================================================#
#=> - Readable live-cell inventory for packed hill and mountain height sheets -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, MATE_LABS, NOISE_CFG_S1, NOISE_CFG_S2, NOISE_CFG_S4
from common import mate_mask_name
import mate_board as mb
import rect_noise_cfg as rcfg
import s2s1_bake
import s4s2_bake
import s4s1_bake
import s4s1d_bake

#================================================================================================================================#
#=> - Paths and sheet list -
#================================================================================================================================#

HILL = os.path.join(OUT_ROOT, "sprite_containers")
MTN = os.path.join(OUT_ROOT, "sprite_sheets_mtn")
JOBS = (
    (HILL, "s1"), (HILL, "s2"), (HILL, "s4"), (HILL, "s2s1"), (HILL, "s4s2"), (HILL, "s4s1"), (HILL, "s4s1d"),
    (MTN, "s1"), (MTN, "s2"), (MTN, "s4"), (MTN, "s2s1"), (MTN, "s4s2"), (MTN, "s4s1"), (MTN, "s4s1d"))
CFG_OF = {1: NOISE_CFG_S1, 2: NOISE_CFG_S2, 4: NOISE_CFG_S4}
MODE_S2S1 = ("off", "s2", "s1")
MODE_S4S2 = ("off", "s4", "s2")
MODE_S4S1 = ("off", "s1")
MODE_S4S1D = ("off", "s4", "s2", "s1", "body")

def cfg_of (path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" not in line:
                continue
            k, v = line.split("==", 1)
            d[k] = v
    return d

def board_of (cfg):
    name = cfg.get("board", "").strip()
    if not name:
        g = int(cfg.get("gsize", "1"))
        d, _path = rcfg.load_named(CFG_OF[g])
        name = d.get("mate", "").strip()
    if not name:
        raise RuntimeError("no mate board")
    return mb.load_board(name)

def live (cell):
    p = cell[cell.shape[0] // 2, cell.shape[1] // 2]
    return not (int(p[0]) == 255 and int(p[1]) == 0 and int(p[2]) == 255)

def line (xs, ys, xm, ym, mate, extra=""):
    s = "(%d, %d) : (%d, %d) : %s" % (xs, ys, xm, ym, mate)
    return s if not extra else s + " : " + extra

#================================================================================================================================#
#=> - Regular and exotic keys -
#================================================================================================================================#

def face (d, mode, names):
    return "%s=%s" % (MATE_LABS[d], names[mode])

def extra_s2s1 (r, c, col, board):
    b = s2s1_bake
    dr, dc = r % 2, c % 2
    d0, d1 = b.EXT[dr * 2 + dc]
    m0, m1 = col % b.N_MODE, col // b.N_MODE
    sm2, sm1 = b.masks_of(dr, dc, m0, m1)
    extra = "s2s1 %s %s s2=%s s1=%s" % (
        face(d0, m0, MODE_S2S1), face(d1, m1, MODE_S2S1), mate_mask_name(sm2), mate_mask_name(sm1))
    return mate_mask_name(sm2), extra

def extra_s4s2 (r, c, col, board):
    b = s4s2_bake
    dr, dc = r % b.G, c % b.G
    d0, d1 = b.quad_dirs(dr, dc)
    m0, m1 = col % b.N_MODE, col // b.N_MODE
    sm4, sm2 = b.masks_of(r, c, m0, m1)
    extra = "s4s2 %s %s s4=%s s2=%s" % (
        face(d0, m0, MODE_S4S2), face(d1, m1, MODE_S4S2), mate_mask_name(sm4), mate_mask_name(sm2))
    return mate_mask_name(sm4), extra

def extra_s4s1 (r, c, col, board):
    b = s4s1_bake
    dr, dc = r % b.G, c % b.G
    d0, d1 = b.quad_dirs(dr, dc)
    m0, m1 = col % b.N_MODE, col // b.N_MODE
    sm = b.s1_mask(dr, dc, m0, m1)
    extra = "s4s1 %s %s s1=%s" % (face(d0, m0, MODE_S4S1), face(d1, m1, MODE_S4S1), mate_mask_name(sm))
    return mate_mask_name(sm), extra

def extra_s4s1d (r, c, col, board):
    b = s4s1d_bake
    dr, dc = r % b.G, c % b.G
    d0, d1 = b.quad_dirs(dr, dc)
    m0, m1 = col % b.N_MODE, col // b.N_MODE
    sm4, sm2, sm1 = b.masks_of(r, c, m0, m1)
    extra = "s4s1d %s %s s4=%s s2=%s s1=%s" % (
        face(d0, m0, MODE_S4S1D), face(d1, m1, MODE_S4S1D),
        mate_mask_name(sm4), mate_mask_name(sm2), mate_mask_name(sm1))
    return mate_mask_name(sm4), extra

EXOTIC = {
    "s2s1": extra_s2s1, "s4s2": extra_s4s2, "s4s1": extra_s4s1, "s4s1d": extra_s4s1d}

def key_of (name, r, c, col, board):
    fn = EXOTIC.get(name)
    if fn is None:
        return mate_mask_name(col), ""
    return fn(r, c, col, board)

#================================================================================================================================#
#=> - Write -
#================================================================================================================================#

def invent (root, name):
    d = os.path.join(root, name)
    cfg = cfg_of(os.path.join(d, "sheet.cfg"))
    arr = np.asarray(Image.open(os.path.join(d, "sheet.png")).convert("RGBA"))
    n, rows, cols = int(cfg["n"]), int(cfg["n_rows"]), int(cfg["n_cols"])
    cw, ch = int(cfg["cell_w"]), int(cfg["cell_h"])
    board = board_of(cfg)
    out = []
    for row in range(rows):
        r, c = row // n, row % n
        for col in range(cols):
            cell = arr[row * ch:(row + 1) * ch, col * cw:(col + 1) * cw]
            if cell.shape[0] != ch or cell.shape[1] != cw or not live(cell):
                continue
            mate, extra = key_of(name, r, c, col, board)
            out.append(line(col, row, c, r, mate, extra))
    path = os.path.join(d, "sheet.inv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# (xs, ys) : (xm, ym) : NSEW : exotic\n")
        f.write("# xs ys sheet col row; xm ym board c r; NSEW upper mating, lower free\n")
        for s in out:
            f.write(s + "\n")
    return path, len(out)

def main (argv):
    want = argv[1].strip() if len(argv) > 1 and argv[1].strip() else ""
    n = 0
    for root, name in JOBS:
        tag = os.path.basename(root) + "/" + name
        if want and want != name and want != tag and want != os.path.basename(root) and want != root:
            continue
        path, live_n = invent(root, name)
        print("%s live %d" % (path, live_n))
        n += 1
    if n == 0:
        raise RuntimeError("no height sheet %s" % want)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
