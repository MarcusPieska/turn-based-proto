#================================================================================================================================#
#=> - rect_noise config IO (param==value) -
#================================================================================================================================#

import os

from header import (
    ROOT, OUT_ROOT, UNIT_W, UNIT_H, TILE_DX, TILE_DY, MATE_N, MAGENTA,
    LIFT_SCALE, LIFT_SCALE_MIN, LIFT_SCALE_MAX,
    DEF_LIGHT_DIR, LIGHT_DISTANCE_MULT, LIGHT_INTENSITY,
    GRAD_DIR, GRAD_DIR_S2, GRAD_DIR_S4, CURVE_DEFAULT, MATE_DEFAULT)
import rect_noise as rn

CFG_DIR = os.path.join(ROOT, "rect_noise_configs")
CFG_EXT = ".cfg"
DEFAULT_NAME = "default"

#================================================================================================================================#
#=> - Defaults -
#================================================================================================================================#

def _scale_tag (scale):
    return ("%.1f" % float(scale)).replace(".", "p")

def default_cfg ():
    d = {}
    d["seed"] = "0"
    d["zoom"] = "1"
    d["mate"] = MATE_DEFAULT
    d["curve"] = CURVE_DEFAULT
    d["add_back"] = "0.0"
    d["z_scale"] = str(LIFT_SCALE)
    d["z_scale_min"] = str(LIFT_SCALE_MIN)
    d["z_scale_max"] = str(LIFT_SCALE_MAX)
    d["diam_cmap"] = "br"
    d["zoom_min"] = "1"
    d["zoom_max"] = "6"
    d["bar_h"] = "44"
    d["thumb_r"] = "8"
    d["track_h"] = "6"
    d["weight_bar_pad"] = "14.0"
    d["mode_off"] = "Off"
    d["mode_norm"] = "Normal"
    d["mode_eq"] = "Equal"
    d["tile"] = str(rn.TILE)
    d["view"] = str(rn.VIEW)
    d["freq"] = str(rn.FREQ)
    d["scales"] = ",".join("%.1f" % s for s in rn.SCALES)
    d["period"] = str(rn.PERIOD)
    d["diam_n"] = str(rn.DIAM_N)
    d["lut_n"] = str(rn.LUT_N)
    d["gsizes"] = ",".join(str(g) for g in rn.GSIZES)
    d["z_ref_w"] = str(rn.Z_REF_W)
    d["fabric"] = rn.FABRIC
    d["noise_path"] = rn.NOISE_PATH
    d["diam_path"] = rn.DIAM_PATH
    d["noise_dir"] = rn.NOISE_DIR
    d["noise_dir_s2"] = rn.NOISE_DIR_S2
    d["noise_dir_s4"] = rn.NOISE_DIR_S4
    d["noise_set_1_seed"] = "0"
    d["noise_set_2_seed"] = "1"
    d["noise_set_4_seed"] = "2"
    d["grad_dir_s1"] = GRAD_DIR
    d["grad_dir_s2"] = GRAD_DIR_S2
    d["grad_dir_s4"] = GRAD_DIR_S4
    d["unit_w"] = str(UNIT_W)
    d["unit_h"] = str(UNIT_H)
    d["tile_dx"] = str(TILE_DX)
    d["tile_dy"] = str(TILE_DY)
    d["mate_n"] = str(MATE_N)
    d["magenta"] = "%d,%d,%d,%d" % MAGENTA
    d["out_root"] = OUT_ROOT
    d["z_cam_azimuth"] = "45"
    d["z_cam_elevation"] = "-8"
    d["z_cam_parallel_scale"] = "0.55"
    d["z_mesh_z_mult"] = "0.45"
    d["z_plot_w"] = "1100"
    d["z_plot_h"] = "800"
    d["z_bg"] = "dimgray"
    d["light_distance_mult"] = str(LIGHT_DISTANCE_MULT)
    d["light_intensity"] = str(LIGHT_INTENSITY)
    d["light_dir"] = "%g,%g,%g" % DEF_LIGHT_DIR
    d["diam_view_max_w"] = "800"
    d["diam_view_max_h"] = "500"
    for g in rn.GSIZES:
        d["grad_s%d" % g] = "1" if g == 1 else "0"
    for s in rn.SCALES:
        tag = _scale_tag(s)
        d["scale_mode_%s" % tag] = "Normal" if abs(s - 1.0) < 1e-9 else "Off"
        d["weight_%s" % tag] = ("%.10g" % (1.0 / float(len(rn.SCALES))))
    d["weight_divs"] = ""
    return d

#================================================================================================================================#
#=> - Path / IO -
#================================================================================================================================#

def cfg_path (name):
    base = os.path.basename(str(name)).strip()
    if base.endswith(CFG_EXT):
        base = base[:-len(CFG_EXT)]
    if not base:
        base = DEFAULT_NAME
    return os.path.join(CFG_DIR, base + CFG_EXT)

def parse_line (line):
    s = line.strip()
    if not s or s.startswith("#"):
        return None, None
    if "==" not in s:
        return None, None
    k, v = s.split("==", 1)
    return k.strip(), v.strip()

def read_cfg (path):
    out = default_cfg()
    if not os.path.isfile(path):
        return out
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            k, v = parse_line(line)
            if k is None:
                continue
            out[k] = v
    return out

def write_cfg (path, d):
    ensure = os.path.dirname(path)
    if ensure and not os.path.isdir(ensure):
        os.makedirs(ensure)
    keys = list(default_cfg().keys())
    extra = [k for k in d.keys() if k not in keys]
    with open(path, "w", encoding="utf-8") as f:
        for k in keys + sorted(extra):
            f.write("%s==%s\n" % (k, d.get(k, "")))

def load_named (name=DEFAULT_NAME):
    path = cfg_path(name)
    if not os.path.isfile(path) and name == DEFAULT_NAME:
        write_cfg(path, default_cfg())
    return read_cfg(path), path

def save_named (name, d):
    path = cfg_path(name)
    write_cfg(path, d)
    return path

#================================================================================================================================#
#=> - Apply module constants -
#================================================================================================================================#

def _f (d, k, fallback):
    try:
        return float(d.get(k, fallback))
    except Exception:
        return float(fallback)

def _i (d, k, fallback):
    try:
        return int(float(d.get(k, fallback)))
    except Exception:
        return int(fallback)

def _csv_f (s):
    if not s or not str(s).strip():
        return []
    return [float(x.strip()) for x in str(s).split(",") if x.strip() != ""]

def _csv_i (s):
    if not s or not str(s).strip():
        return []
    return [int(float(x.strip())) for x in str(s).split(",") if x.strip() != ""]

def apply_module (d):
    rn.TILE = _i(d, "tile", rn.TILE)
    rn.VIEW = _i(d, "view", rn.VIEW)
    rn.FREQ = _i(d, "freq", rn.FREQ)
    scales = _csv_f(d.get("scales", ""))
    if scales:
        rn.SCALES = tuple(scales)
    rn.PERIOD = _i(d, "period", rn.PERIOD)
    rn.DIAM_N = _i(d, "diam_n", rn.DIAM_N)
    rn.LUT_N = _i(d, "lut_n", rn.LUT_N)
    gs = _csv_i(d.get("gsizes", ""))
    if gs:
        rn.GSIZES = tuple(gs)
    rn.Z_REF_W = _i(d, "z_ref_w", rn.Z_REF_W)
    if d.get("fabric"):
        rn.FABRIC = d["fabric"]
    if d.get("noise_path"):
        rn.NOISE_PATH = d["noise_path"]
    if d.get("diam_path"):
        rn.DIAM_PATH = d["diam_path"]
    if d.get("noise_dir"):
        rn.NOISE_DIR = d["noise_dir"]
    if d.get("noise_dir_s2"):
        rn.NOISE_DIR_S2 = d["noise_dir_s2"]
    if d.get("noise_dir_s4"):
        rn.NOISE_DIR_S4 = d["noise_dir_s4"]
    rn.NOISE_SETS = (
        (1, _i(d, "noise_set_1_seed", 0), rn.NOISE_DIR),
        (2, _i(d, "noise_set_2_seed", 1), rn.NOISE_DIR_S2),
        (4, _i(d, "noise_set_4_seed", 2), rn.NOISE_DIR_S4),
    )
    rn.Z_CAM_AZIMUTH = _f(d, "z_cam_azimuth", 45)
    rn.Z_CAM_ELEVATION = _f(d, "z_cam_elevation", -8)
    rn.Z_CAM_PARALLEL_SCALE = _f(d, "z_cam_parallel_scale", 0.55)
    rn.Z_MESH_Z_MULT = _f(d, "z_mesh_z_mult", 0.45)
    rn.Z_PLOT_W = _i(d, "z_plot_w", 1100)
    rn.Z_PLOT_H = _i(d, "z_plot_h", 800)
    rn.Z_BG = d.get("z_bg", "dimgray")
    rn.LIGHT_DISTANCE_MULT = _f(d, "light_distance_mult", LIGHT_DISTANCE_MULT)
    rn.LIGHT_INTENSITY = _f(d, "light_intensity", LIGHT_INTENSITY)
    ld = _csv_f(d.get("light_dir", ""))
    if len(ld) == 3:
        rn.DEF_LIGHT_DIR = tuple(ld)
    else:
        rn.DEF_LIGHT_DIR = DEF_LIGHT_DIR

#================================================================================================================================#
