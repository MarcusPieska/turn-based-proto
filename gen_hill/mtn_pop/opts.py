#================================================================================================================================#
#=> - Shared settings for the mountain mix popups: face details, debug line, textures, color presets -
#================================================================================================================================#

import json
import os

import numpy as np
from PIL import Image

from header import SAVE_DIR, TEX_ROOT

#================================================================================================================================#
#=> - Settings -
#================================================================================================================================#

AMBIENT = 0.22
ENGINES = ("Base", "Detail")
SLOPES = ("Central", "Forward", "Quad")
AXES = ("Light", "Right", "Front")
FLAT = [[0.0, 0.5], [1.0, 0.5]]
FD = {
    "eng": 0, "hill": 1, "mtn": 1, "slope": 0, "amb": AMBIENT, "grain": 0.0, "steps": 0, "smooth": 0.0, "rad": 1,
    "cut": 0.0, "fade": 0.0, "brown": 0, "line": ""}
DBG = {"dir": 0, "gain": 2.0}
FL = {"name": "", "axis": 0, "pts": [list(p) for p in FLAT]}
TX = {
    "land": "", "snow": "", "face": "", "fcol": [154, 98, 56], "con": 1.5, "bri": 0.0, "scale": 1.0, "base": "brown",
    "b0": 0, "b1": 0, "s0": 100, "s1": 100}
TXA = {"face": None}
BLEND = ("b0", "b1", "s0", "s1")
FD_DIR = os.path.join(SAVE_DIR, "face_mtn")
FD_EXT = ".mtnface"
FL_DIR = os.path.join(SAVE_DIR, "face_lines")
FL_EXT = ".mtnline"

PRESETS = {
    "GSA rock": (
        ("pale brown 5YR 5/2", "#8a756a"), ("light brown 5YR 6/4", "#b48b74"),
        ("moderate brown 5YR 4/4", "#7d5843"), ("grayish brown 5YR 3/2", "#56443a"),
        ("dusky brown 5YR 2/2", "#3e2d24"), ("pale yellowish brown 10YR 6/2", "#a19181"),
        ("moderate yellowish brown 10YR 5/4", "#917456"), ("dark yellowish brown 10YR 4/2", "#6c5e4f"),
        ("grayish orange 10YR 7/4", "#c8a888"), ("moderate reddish brown 10R 4/6", "#904d42"),
        ("grayish red 10R 4/2", "#725b56"), ("light olive gray 5Y 5/2", "#817967"),
        ("olive gray 5Y 4/1", "#646057"), ("light gray N 7/0", "#adadad"),
        ("medium gray N 5/0", "#797979"), ("dark gray N 3/0", "#484847")),
    "Pigments": (
        ("raw umber", "#826644"), ("burnt umber", "#8a3324"), ("raw sienna", "#d68a59"),
        ("burnt sienna", "#e97451"), ("yellow ochre", "#cc7722"), ("sepia", "#704214"),
        ("Van Dyke brown", "#664228")),
    "Web": (
        ("SaddleBrown", "#8b4513"), ("Sienna", "#a0522d"), ("Chocolate", "#d2691e"), ("Peru", "#cd853f"),
        ("Tan", "#d2b48c"), ("BurlyWood", "#deb887"), ("RosyBrown", "#bc8f8f"), ("Brown", "#a52a2a"),
        ("SandyBrown", "#f4a460"), ("Maroon", "#800000"))}

#================================================================================================================================#
#=> - Files -
#================================================================================================================================#

def save_name (raw, ext=""):
    name = (raw or "").strip()
    if ext and name.endswith(ext):
        name = name[:-len(ext)]
    name = name.replace("/", "").replace("\\", "").strip()
    return "" if name in ("", ".", "..") else name

def names_in (d, ext):
    os.makedirs(d, exist_ok=True)
    return [fn[:-len(ext)] for fn in sorted(os.listdir(d)) if fn.endswith(ext)]

def fd_path (name):
    return os.path.join(FD_DIR, name + FD_EXT)

def fl_path (name):
    return os.path.join(FL_DIR, name + FL_EXT)

def put_json (path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(d, f, indent=1)

def get_json (path):
    with open(path) as f:
        return json.load(f)

def fd_put (d):
    for k, v in d.items():
        if k in FD:
            FD[k] = type(FD[k])(v)
    FD["line"] = str(d.get("line", ""))
    if FD["line"] and os.path.isfile(fl_path(FD["line"])):
        fl_load(FD["line"])
    else:
        FL.update({"name": "", "pts": [list(p) for p in FLAT]})

def fd_dump ():
    return dict(FD)

def fl_load (name):
    d = get_json(fl_path(name))
    FL.update({"name": name, "axis": int(d.get("axis", 0)) % len(AXES), "pts": [list(map(float, p)) for p in d["pts"]]})

def fl_pts ():
    return None if all(abs(v - 0.5) < 1e-9 for _u, v in FL["pts"]) else FL["pts"]

def dbg_axis (light):
    if FL["axis"] == 1:
        return 1.0, 0.0
    if FL["axis"] == 2:
        return 0.0, 1.0
    lx, ly = float(light[0]), float(light[1])
    ln = (lx * lx + ly * ly) ** 0.5
    return (lx / ln, ly / ln) if ln > 1e-9 else (1.0, 0.0)

#================================================================================================================================#
#=> - Textures -
#================================================================================================================================#

def list_tex ():
    out = []
    if not os.path.isdir(TEX_ROOT):
        return out
    for name in sorted(os.listdir(TEX_ROOT)):
        if not name.startswith("texture-"):
            continue
        full = os.path.join(TEX_ROOT, name)
        if os.path.isdir(full):
            out += [os.path.join(full, fn) for fn in sorted(os.listdir(full)) if fn.lower().endswith("_blurred.png")]
        elif name.lower().endswith("_blurred.png"):
            out.append(full)
    return out

def tex_lab (path):
    d = os.path.dirname(path)
    return os.path.basename(d) if d != TEX_ROOT else os.path.basename(path)

def tex_rgb (path):
    return np.asarray(Image.open(path).convert("RGB")) if path and os.path.isfile(path) else None

def tex_gray (path, scale):
    im = Image.open(path).convert("L")
    if abs(scale - 1.0) > 1e-6:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    g = np.asarray(im).astype(np.float64) / 255.0
    return g - g.mean() + 0.5

def tex_swap (g, rgb, con, bri):
    a = np.clip((g - 0.5) * con + 0.5 + bri, 0.0, 1.0) * (255.0 / 128.0)
    return np.clip(np.array(rgb, np.float64) * a[:, :, None] + 0.5, 0, 255).astype(np.uint8)

def tex_face ():
    ok = TX["face"] and os.path.isfile(TX["face"])
    TXA["face"] = tex_swap(tex_gray(TX["face"], TX["scale"]), TX["fcol"], TX["con"], TX["bri"]) if ok else None

def tex_put (d):
    for k, v in d.items():
        if k in TX:
            TX[k] = [int(c) for c in v] if k == "fcol" else type(TX[k])(round(float(v)) if k in BLEND else v)
    if TX["base"] not in ("brown", "gray"):
        TX["base"] = "brown"

#================================================================================================================================#
