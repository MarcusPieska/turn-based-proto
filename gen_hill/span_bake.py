#================================================================================================================================#
#=> - Experimental span draw: time the list walk, write the second sheet -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import LIGHT_INTENSITY
import rect_noise_cfg as rcfg
from common import ensure_dir
from tile_map.lift import head
from tile_map import span
from lift_bake import (
    JOBS, AMBIENT, LIP_KEEP, FABRIC, lift_px, light_of, fget, sheet_cfg, out_dir)

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

MAG = np.array([255, 0, 255, 255], dtype=np.uint8)

def pix_of (blob, oh):
    n = span.nbytes(blob)
    return (n - 8 - (oh + 1) * 2) // 3

def bake (g, name, cfg_name, sheet_name):
    d, _path = rcfg.load_named(cfg_name)
    sc = sheet_cfg(sheet_name)
    cw, ch = int(sc["cell_w"]), int(sc["cell_h"])
    rows, cols = int(sc["n_rows"]), int(sc["n_cols"])
    n = int(sc["n"])
    src_path = os.path.join(
        os.path.dirname(os.path.dirname(out_dir(name))), "sprite_containers", sheet_name, "sheet.png")
    src = np.asarray(Image.open(src_path).convert("RGBA"))
    lift, _z, _ref, _mult = lift_px(d, g)
    intensity = fget(d, "light_intensity", LIGHT_INTENSITY)
    light = light_of(d)
    fabric = str(d.get("fabric", "")).strip() or FABRIC
    tex = np.asarray(Image.open(fabric).convert("RGB"))
    oh, hd = head(ch, lift)
    drawn = np.empty((rows * oh, cols * cw, 4), dtype=np.uint8)
    stats = []
    for row in range(rows):
        rr, cc = row // n, row % n
        for col in range(cols):
            y0, x0 = row * ch, col * cw
            tile = np.ascontiguousarray(src[y0:y0 + ch, x0:x0 + cw])
            live = not (tile[ch // 2, cw // 2, 0] == 255 and tile[ch // 2, cw // 2, 1] == 0
                and tile[ch // 2, cw // 2, 2] == 255)
            _shade, blob, _nb = span.cell(
                tile, lift, light, intensity, AMBIENT, LIP_KEEP, oh, hd)
            canvas = np.empty((oh, cw, 4), dtype=np.uint8)
            canvas[:, :] = MAG
            sec = span.draw(blob, canvas, tex, rr, cc, hd)
            oy, ox = row * oh, col * cw
            drawn[oy:oy + oh, ox:ox + cw] = canvas
            if live:
                stats.append((pix_of(blob, oh), span.nbytes(blob), sec))
    dest = out_dir(name)
    ensure_dir(dest)
    Image.fromarray(drawn, "RGBA").save(os.path.join(dest, "sheet_span.png"))
    return stats

def report (name, stats):
    if not stats:
        print("%s span tiles 0" % name)
        return
    pix = [p for p, _b, _s in stats]
    bs = [b for _p, b, _s in stats]
    ms = [s * 1e3 for _p, _b, s in stats]
    print(
        "%s span tiles %d  pix avg %.0f  bytes min %d max %d avg %.0f  total %d"
        "  draw min %.3f ms  max %.3f ms  avg %.3f ms" % (
            name, len(stats), sum(pix) / float(len(pix)), min(bs), max(bs),
            sum(bs) / float(len(bs)), sum(bs), min(ms), max(ms), sum(ms) / float(len(ms))))

def main (argv):
    want = argv[1].strip() if len(argv) > 1 and argv[1].strip() else ""
    n = 0
    for g, name, cfg_name, sheet_name in JOBS:
        if want and want != name and not (want == str(g) and name == "s%d" % g):
            continue
        stats = bake(g, name, cfg_name, sheet_name)
        report(name, stats)
        print("wrote %s" % os.path.join(out_dir(name), "sheet_span.png"))
        n += 1
    if n == 0:
        raise RuntimeError("no span job %s" % want)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
