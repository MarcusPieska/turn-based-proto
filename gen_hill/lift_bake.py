#================================================================================================================================#
#=> - facing shade sheets and grassland z-projection -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT, LIGHT_INTENSITY, DEF_LIGHT_DIR, NOISE_CFG_S1, NOISE_CFG_S2, NOISE_CFG_S4
import rect_noise as rn
import rect_noise_cfg as rcfg
from common import ensure_dir
from tile_map.lift import head, cell

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

JOBS = (
    (1, "s1", NOISE_CFG_S1, "s1"),
    (2, "s2", NOISE_CFG_S2, "s2"),
    (4, "s4", NOISE_CFG_S4, "s4"),
    (2, "s2s1", NOISE_CFG_S2, "s2s1"),
    (4, "s4s2", NOISE_CFG_S4, "s4s2"),
    (4, "s4s1", NOISE_CFG_S4, "s4s1"),
    (4, "s4s1d", NOISE_CFG_S4, "s4s1d"),
)
AMBIENT = 0.22
LIP_KEEP = 2
BORD = (28, 22, 16)
FABRIC = "/home/w/Projects/img-content/texture-grassland3/colors-grassland3_palette_texture_blurred.png"

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

def fget (d, key, default):
    s = str(d.get(key, "")).strip()
    if not s:
        return float(default)
    return float(s)

def light_of (d):
    s = str(d.get("light_dir", "")).strip()
    parts = [p.strip() for p in s.split(",") if p.strip()]
    if len(parts) >= 3:
        return float(parts[0]), float(parts[1]), float(parts[2])
    return DEF_LIGHT_DIR

def lift_px (d, g):
    z = fget(d, "z_scale", 0.04)
    ref = fget(d, "z_ref_w", rn.Z_REF_W)
    mult = fget(d, "z_mesh_z_mult", rn.Z_MESH_Z_MULT)
    return z * float(g) * ref * mult, z, ref, mult

def sheet_cfg (name):
    path = os.path.join(OUT_ROOT, "sprite_containers", name, "sheet.cfg")
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" not in line:
                continue
            k, v = line.split("==", 1)
            d[k] = v
    return d

def out_dir (name):
    return os.path.join(OUT_ROOT, "sprite_lift", name)

def paint_sheet (src, rows, cols, n, cw, ch, oh, tex, lift, light, intensity, hd):
    shade = np.empty((rows * oh, cols * cw, 4), dtype=np.uint8)
    proj = np.empty((rows * oh, cols * cw, 4), dtype=np.uint8)
    bord = np.empty((rows * oh, cols * cw, 4), dtype=np.uint8)
    times = []
    for row in range(rows):
        r, c = row // n, row % n
        for col in range(cols):
            y0, x0 = row * ch, col * cw
            tile = np.ascontiguousarray(src[y0:y0 + ch, x0:x0 + cw])
            sh = np.empty((oh, cw, 4), dtype=np.uint8)
            pr = np.empty((oh, cw, 4), dtype=np.uint8)
            bd = np.empty((oh, cw, 4), dtype=np.uint8)
            sec = cell(tile, r, c, tex, lift, light, intensity, AMBIENT, LIP_KEEP, sh, pr, bd, BORD, hd)
            oy, ox = row * oh, col * cw
            shade[oy:oy + oh, ox:ox + cw] = sh
            proj[oy:oy + oh, ox:ox + cw] = pr
            bord[oy:oy + oh, ox:ox + cw] = bd
            if sec >= 0.0:
                times.append(sec)
    return shade, proj, bord, times

def bake (g, name, cfg_name, sheet_name):
    d, _path = rcfg.load_named(cfg_name)
    sc = sheet_cfg(sheet_name)
    cw, ch = int(sc["cell_w"]), int(sc["cell_h"])
    rows, cols = int(sc["n_rows"]), int(sc["n_cols"])
    n = int(sc["n"])
    src_path = os.path.join(OUT_ROOT, "sprite_containers", sheet_name, "sheet.png")
    src = np.asarray(Image.open(src_path).convert("RGBA"))
    fabric = str(d.get("fabric", "")).strip() or FABRIC
    tex = np.asarray(Image.open(fabric).convert("RGB"))
    lift, z, ref, mult = lift_px(d, g)
    intensity = fget(d, "light_intensity", LIGHT_INTENSITY)
    light = light_of(d)
    oh, hd = head(ch, lift)
    shade, proj, bord, times = paint_sheet(
        src, rows, cols, n, cw, ch, oh, tex, lift, light, intensity, hd)
    dest = out_dir(name)
    ensure_dir(dest)
    Image.fromarray(shade, "RGBA").save(os.path.join(dest, "sheet_shade.png"))
    Image.fromarray(proj, "RGBA").save(os.path.join(dest, "sheet_project.png"))
    Image.fromarray(bord, "RGBA").save(os.path.join(dest, "sheet_border.png"))
    ms = [t * 1e3 for t in times]
    with open(os.path.join(dest, "sheet.cfg"), "w", encoding="utf-8") as f:
        f.write("kind==lift\n")
        f.write("gsize==%d\n" % g)
        f.write("n==%d\n" % n)
        f.write("n_rows==%d\n" % rows)
        f.write("n_cols==%d\n" % cols)
        f.write("cell_w==%d\n" % cw)
        f.write("cell_h==%d\n" % oh)
        f.write("foot_h==%d\n" % ch)
        f.write("head==%d\n" % hd)
        f.write("lift_px==%.6g\n" % lift)
        f.write("z_scale==%.10g\n" % z)
        f.write("z_ref_w==%.10g\n" % ref)
        f.write("z_mesh_z_mult==%.10g\n" % mult)
        f.write("lip_keep==%d\n" % LIP_KEEP)
        f.write("light_dir==%g,%g,%g\n" % light)
        f.write("light_intensity==%g\n" % intensity)
        f.write("ambient==%g\n" % AMBIENT)
        f.write("fabric==%s\n" % fabric)
        f.write("shade==sheet_shade.png\n")
        f.write("project==sheet_project.png\n")
        f.write("border==sheet_border.png\n")
        f.write("shade_format==png_rgba_lifted_ndotl_magenta\n")
        f.write("project_format==png_rgba_lifted_fabric_x_shade_magenta\n")
        f.write("border_format==png_rgba_contour_top_magenta\n")
        f.write("border_px==1\n")
        f.write("border_a==0.2\n")
        f.write("border_rgb==%d,%d,%d\n" % BORD)
        f.write("tiles==%d\n" % len(times))
        if ms:
            f.write("lift_ms_min==%.2f\n" % min(ms))
            f.write("lift_ms_max==%.2f\n" % max(ms))
            f.write("lift_ms_avg==%.2f\n" % (sum(ms) / float(len(ms))))
    del shade, proj, bord
    add_path = os.path.join(OUT_ROOT, "sprite_containers", sheet_name, "sheet_add.png")
    if os.path.isfile(add_path):
        src_a = np.asarray(Image.open(add_path).convert("RGBA"))
        _sh, proj_a, _bd, _tm = paint_sheet(
            src_a, rows, cols, n, cw, ch, oh, tex, lift, light, intensity, hd)
        Image.fromarray(proj_a, "RGBA").save(os.path.join(dest, "sheet_project_add.png"))
        with open(os.path.join(dest, "sheet.cfg"), "a", encoding="utf-8") as f:
            f.write("project_add==sheet_project_add.png\n")
    return ms, lift

def report (name, ms):
    if not ms:
        print("%s z-lift tiles 0" % name)
        return
    print("%s z-lift tiles %d  min %.2f ms  max %.2f ms  avg %.2f ms" % (
        name, len(ms), min(ms), max(ms), sum(ms) / float(len(ms))))

def main (argv):
    want = argv[1].strip() if len(argv) > 1 and argv[1].strip() else ""
    n = 0
    for g, name, cfg_name, sheet_name in JOBS:
        if want and want != name and not (want == str(g) and name == "s%d" % g):
            continue
        ms, lift = bake(g, name, cfg_name, sheet_name)
        report(name, ms)
        print("wrote %s  lift %.2f px" % (out_dir(name), lift))
        n += 1
    if n == 0:
        raise RuntimeError("no lift job %s" % want)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
