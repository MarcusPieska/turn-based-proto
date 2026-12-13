#================================================================================================================================#
#=> - Bake unit lip masks (16 mates, plus2 / plus4 / plus6) -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

from PIL import Image

from header import OUT_ROOT, UNIT_W, UNIT_H
from common import ensure_dir, mate_mask_name
from tile_map.lip import wh, build

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

STEPS = (2, 4, 6)

def out_dir ():
    return os.path.join(OUT_ROOT, "lip_masks")

def bake ():
    w, h = wh()
    pad = (w - UNIT_W) // 2
    root = out_dir()
    ensure_dir(root)
    n = 0
    for step in STEPS:
        d = os.path.join(root, "plus%d" % step)
        ensure_dir(d)
        for mate in range(16):
            arr = build(mate, step)
            name = "%02d_%s.png" % (mate, mate_mask_name(mate))
            Image.fromarray(arr, "L").save(os.path.join(d, name))
            n += 1
    cfg = os.path.join(root, "lip.cfg")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("unit_w==%d\n" % UNIT_W)
        f.write("unit_h==%d\n" % UNIT_H)
        f.write("pad==%d\n" % pad)
        f.write("sheet_w==%d\n" % w)
        f.write("sheet_h==%d\n" % h)
        f.write("steps==%s\n" % ",".join(str(s) for s in STEPS))
        f.write("mates==16\n")
    return root, n

def main (argv):
    root, n = bake()
    print("wrote %d masks in %s" % (n, root))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
