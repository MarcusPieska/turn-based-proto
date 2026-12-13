#================================================================================================================================#
#=> - Bake s1 / s2 / s4 tile maps (4x4 of that size) -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

from PIL import Image

from header import OUT_ROOT, UNIT_W, UNIT_H
from common import ensure_dir
import rect_noise_cfg as rcfg
from tile_map.field import build

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

CFG_S1 = "s1-tuned-v1"
CFG_S2 = "s2-tuned-v1"
CFG_S4 = "s3-tuned-v1"
CFGS = ((1, CFG_S1), (2, CFG_S2), (4, CFG_S4))
N_SIDE = 4
MODE_OFF = 0
MODE_NORM = 1
MODE_EQ = 2

def out_dir (g):
    return os.path.join(OUT_ROOT, "tile_maps", "s%d" % int(g))

def _mode (s):
    t = str(s).strip().lower()
    if t == "equal":
        return MODE_EQ
    if t == "normal":
        return MODE_NORM
    return MODE_OFF

def _layers (d):
    scales = rcfg._csv_f(d.get("scales", ""))
    wts, modes = [], []
    for s in scales:
        tag = rcfg._scale_tag(s)
        wts.append(rcfg._f(d, "weight_%s" % tag, 0.0))
        modes.append(_mode(d.get("scale_mode_%s" % tag, "Off")))
    return scales, wts, modes

def bake (g, name):
    g = int(g)
    d, _path = rcfg.load_named(name)
    seed = rcfg._i(d, "seed", 0)
    freq = rcfg._i(d, "freq", 16)
    tile = rcfg._i(d, "tile", 400)
    period = rcfg._i(d, "period", 0)
    mate = rcfg._i(d, "mate_n", 0)
    need = N_SIDE * g
    if period != need or mate != need:
        raise RuntimeError("%s period/mate %d/%d, map is %d" % (name, period, mate, need))
    scales, wts, modes = _layers(d)
    if not scales:
        raise RuntimeError("%s has no scales" % name)
    arr = build(g, N_SIDE, seed, freq, tile, scales, wts, modes)
    out = out_dir(g)
    ensure_dir(out)
    path = os.path.join(out, "map.png")
    Image.fromarray(arr, "RGBA").save(path)
    cfg = os.path.join(out, "map.cfg")
    h, w = arr.shape[0], arr.shape[1]
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("gsize==%d\n" % g)
        f.write("n==%d\n" % N_SIDE)
        f.write("cfg==%s\n" % name)
        f.write("seed==%d\n" % seed)
        f.write("freq==%d\n" % freq)
        f.write("tile==%d\n" % tile)
        f.write("period==%d\n" % period)
        f.write("cell_w==%d\n" % (UNIT_W * g))
        f.write("cell_h==%d\n" % (UNIT_H * g))
        f.write("sheet_w==%d\n" % w)
        f.write("sheet_h==%d\n" % h)
        f.write("map==map.png\n")
    return path

def main (argv):
    want = None
    if len(argv) > 1 and argv[1].strip():
        want = int(argv[1].strip())
    n = 0
    for g, name in CFGS:
        if want is not None and g != want:
            continue
        print("wrote %s" % bake(g, name))
        n += 1
    if n == 0:
        raise RuntimeError("no map for gsize %s" % argv[1])
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
