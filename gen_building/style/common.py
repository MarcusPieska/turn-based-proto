#================================================================================================================================#
#=> - Shared building-style helpers: configs, textures, colour families, and tone -
#================================================================================================================================#

import colorsys
import os

import numpy as np
from PIL import Image

WALL_RGB = (168, 156, 140)
ROOF_RGB = (160, 72, 56)
CAN_W = 1400
CAN_H = 760
ZOOM_PCT = (100, 200, 300, 400, 500, 600, 800)
SCL_DEF = 100
LFT_DEF = 0
CTR_DEF = 0
PREV_W = 240
PREV_H = 160
PREV_FH = 48
WHEEL_N = 148
FLOOR_EXT = ".floorcfg"
FAC_EXT = ".faccfg"
ROOF_EXT = ".roofcfg"
TEX_ROOT = "/home/w/Projects/img-content"
BG_RGB = (26, 26, 26)
FLR_MAX = 10
CRN_DEF = 8
WALL_CAT = (
    "Brick", "Gray", "Brown", "Wheat", "White", "Ochre", "Sandstone", "Timber", "Fire", "Red", "Green", "Blue")
ROOF_CAT = (
    "Terracotta", "Slate", "Thatch", "Brown", "Charcoal", "Copper", "Clay", "Timber", "Fire", "Red", "Green", "Blue")
CAT_HUE = {
    "Brick": (8.0, 26.0, 0.72), "Gray": (220.0, 18.0, 0.16), "Brown": (28.0, 22.0, 0.62),
    "Wheat": (42.0, 20.0, 0.48), "White": (40.0, 16.0, 0.18), "Ochre": (36.0, 18.0, 0.70),
    "Sandstone": (34.0, 18.0, 0.42), "Timber": (26.0, 16.0, 0.58), "Terracotta": (12.0, 24.0, 0.74),
    "Slate": (215.0, 20.0, 0.22), "Thatch": (44.0, 18.0, 0.52), "Charcoal": (230.0, 16.0, 0.14),
    "Copper": (150.0, 28.0, 0.46), "Clay": (18.0, 22.0, 0.64),
    "Fire": (18.0, 28.0, 0.82), "Red": (2.0, 22.0, 0.78), "Green": (125.0, 28.0, 0.62), "Blue": (220.0, 28.0, 0.64)}
CAT_PAL = {
    "Brick": (
        (132, 58, 46), (148, 66, 50), (164, 74, 54), (176, 86, 62),
        (188, 98, 70), (120, 52, 42), (156, 70, 52), (198, 112, 82)),
    "Gray": (
        (88, 90, 94), (112, 114, 118), (136, 138, 142), (160, 162, 166),
        (184, 186, 188), (72, 74, 78), (124, 126, 130), (204, 206, 208)),
    "Brown": (
        (92, 62, 40), (112, 76, 48), (132, 90, 56), (148, 104, 66),
        (164, 118, 76), (80, 54, 36), (124, 84, 52), (176, 130, 86)),
    "Wheat": (
        (176, 150, 96), (188, 164, 110), (200, 176, 124), (210, 188, 138),
        (164, 140, 88), (196, 170, 116), (220, 198, 150), (152, 128, 80)),
    "White": (
        (214, 210, 200), (226, 222, 212), (236, 232, 224), (244, 240, 232),
        (202, 198, 188), (220, 216, 206), (232, 226, 214), (248, 244, 236)),
    "Ochre": (
        (176, 124, 48), (188, 138, 56), (200, 150, 64), (210, 162, 74),
        (164, 112, 42), (196, 144, 60), (220, 174, 86), (152, 104, 38)),
    "Sandstone": (
        (176, 150, 112), (188, 162, 124), (198, 174, 136), (208, 186, 148),
        (164, 138, 102), (192, 168, 130), (216, 196, 160), (152, 128, 94)),
    "Timber": (
        (78, 52, 34), (96, 64, 40), (114, 76, 46), (128, 88, 54),
        (68, 46, 30), (88, 58, 36), (106, 70, 42), (140, 98, 60)),
    "Terracotta": (
        (148, 62, 42), (164, 72, 46), (180, 82, 50), (194, 94, 56),
        (136, 56, 38), (172, 76, 48), (206, 106, 64), (124, 50, 34)),
    "Slate": (
        (62, 70, 80), (78, 86, 96), (94, 102, 112), (110, 118, 128),
        (52, 58, 68), (86, 94, 104), (126, 134, 142), (46, 52, 60)),
    "Thatch": (
        (156, 124, 64), (170, 138, 74), (184, 152, 84), (196, 164, 96),
        (144, 114, 56), (178, 146, 80), (208, 176, 108), (132, 104, 50)),
    "Charcoal": (
        (42, 42, 44), (56, 56, 58), (70, 70, 72), (86, 86, 88),
        (34, 34, 36), (64, 64, 66), (98, 98, 100), (28, 28, 30)),
    "Copper": (
        (62, 112, 96), (74, 128, 108), (86, 142, 120), (98, 154, 132),
        (54, 100, 86), (80, 136, 114), (112, 166, 144), (48, 90, 78)),
    "Clay": (
        (156, 84, 58), (170, 96, 66), (184, 108, 74), (196, 120, 84),
        (144, 76, 52), (178, 102, 70), (208, 132, 94), (132, 68, 48)),
    "Fire": (
        (176, 64, 28), (196, 78, 32), (214, 96, 36), (228, 118, 42),
        (160, 52, 24), (204, 86, 34), (236, 140, 52), (148, 44, 20)),
    "Red": (
        (132, 36, 36), (152, 42, 40), (172, 48, 44), (188, 58, 50),
        (116, 30, 32), (164, 44, 42), (204, 72, 60), (104, 26, 28)),
    "Green": (
        (36, 92, 48), (44, 112, 56), (52, 132, 64), (64, 148, 74),
        (28, 76, 40), (48, 120, 60), (78, 164, 86), (24, 64, 34)),
    "Blue": (
        (36, 64, 124), (44, 78, 148), (52, 92, 168), (64, 108, 184),
        (28, 52, 104), (48, 84, 156), (80, 124, 196), (24, 44, 88))}
CAT_DEF = {
    "Brick": (164, 74, 54), "Gray": (160, 162, 166), "Brown": (132, 90, 56), "Wheat": (200, 176, 124),
    "White": (236, 232, 224), "Ochre": (200, 150, 64), "Sandstone": (198, 174, 136), "Timber": (114, 76, 46),
    "Terracotta": (180, 82, 50), "Slate": (94, 102, 112), "Thatch": (184, 152, 84), "Charcoal": (56, 56, 58),
    "Copper": (86, 142, 120), "Clay": (184, 108, 74),
    "Fire": (214, 96, 36), "Red": (172, 48, 44), "Green": (52, 132, 64), "Blue": (52, 92, 168)}

def here ():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def cfg_dir ():
    return os.path.join(here(), "cfgs")

def cfg_path (name, ext):
    return os.path.join(cfg_dir(), name + ext)

def clampi (v, a, b):
    return max(a, min(b, int(v)))

def hex_of (rgb):
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb)

def save_name (raw, ext):
    name = (raw or "").strip().replace("/", "").replace("\\", "").strip()
    if name.endswith(ext):
        name = name[:-len(ext)]
    if name.lower().endswith(".png"):
        name = name[:-4]
    return "" if name in ("", ".", "..") else name

def list_cfgs (ext):
    os.makedirs(cfg_dir(), exist_ok=True)
    return [fn[:-len(ext)] for fn in sorted(os.listdir(cfg_dir())) if fn.endswith(ext)]

def read_cfg (path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" in line:
                k, v = line.split("==", 1)
                d[k] = v
    return d

def write_cfg (path, d):
    os.makedirs(cfg_dir(), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for k, v in d.items():
            f.write("%s==%s\n" % (k, v))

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

def load_rgb (path):
    if not path or not os.path.isfile(path):
        return np.full((8, 8, 3), 70, np.uint8)
    return np.asarray(Image.open(path).convert("RGB"))

def to_gray (tex):
    a = tex.astype(np.float32)
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]

def gray_span (gray):
    gmin = float(np.min(gray))
    gmax = float(np.max(gray))
    return gmin, gmax, max(0.0, gmax - gmin)

def contrast_map (gray, ctr):
    gmin, gmax, span = gray_span(gray)
    if span <= 1.0e-6:
        return gray
    fac = 1.0 + (float(clampi(ctr, 0, 100)) / 100.0) * (255.0 / span - 1.0)
    mid = 0.5 * (gmin + gmax)
    return mid + (gray - mid) * fac

def tone_room (gray):
    _gmin, _gmax, span = gray_span(gray)
    return max(0, int(np.floor(255.0 - span + 1.0e-6)))

def lift_map (gray, lft):
    _gmin, gmax, span = gray_span(gray)
    room = max(0.0, 255.0 - span)
    pull = min(float(clampi(lft, 0, int(np.floor(room + 1.0e-6)))), room)
    return gray + (255.0 - gmax) - pull

def tone_of (tex, lft=LFT_DEF, ctr=CTR_DEF):
    return lift_map(contrast_map(to_gray(tex), ctr), lft)

def tone_lim (tex, ctr=CTR_DEF):
    return tone_room(contrast_map(to_gray(tex), ctr))

def tex_xy (img, x, y, scl):
    h, w = img.shape[:2]
    sx = int(np.floor(x * 100.0 / float(max(1, scl)))) % w
    sy = int(np.floor(y * 100.0 / float(max(1, scl)))) % h
    return sy, sx

def tint_at (tone, x, y, scl, rgb, sh):
    sy, sx = tex_xy(tone, x, y, scl)
    g = float(tone[sy, sx]) / 255.0 * sh
    return tuple(clampi(int(round(c * g)), 0, 255) for c in rgb)

def paint_style (tex, rgb, scl, lft=LFT_DEF, ctr=CTR_DEF):
    tone = tone_of(tex, lft, ctr)
    img = np.zeros((PREV_H, PREV_W, 3), np.uint8)
    img[:, :] = BG_RGB
    for y in range(PREV_H):
        for x in range(PREV_W):
            img[y, x] = tint_at(tone, x, y, scl, rgb, 1.0)
    return img

def parse_rgb (raw, fallback):
    parts = [int(x) for x in (raw or "").split(",") if x != ""]
    if len(parts) != 3:
        return fallback
    return tuple(clampi(v, 0, 255) for v in parts)

def zoom_im (arr, pct):
    im = Image.fromarray(arr)
    scale = max(1, int(pct) // 100)
    if scale == 1:
        return im
    return im.resize((im.size[0] * scale, im.size[1] * scale), Image.NEAREST)

def cat_near (rgb, cats):
    best, bd = cats[0], 1e9
    for name in cats:
        d0 = CAT_DEF[name]
        d = (rgb[0] - d0[0]) ** 2 + (rgb[1] - d0[1]) ** 2 + (rgb[2] - d0[2]) ** 2
        if d < bd:
            best, bd = name, d
    return best

def cat_prm (name):
    return CAT_HUE.get(name, (0.0, 40.0, 0.7))

def _hsv_rgb (h, s, v):
    h6 = np.mod(h, 360.0) / 60.0
    i = np.floor(h6).astype(np.int32) % 6
    f = h6 - np.floor(h6)
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return r, g, b

def wheel_rgba (n, hue, span, satm):
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (n - 1) * 0.5
    dx, dy = xx - cx, yy - cx
    rad = np.sqrt(dx * dx + dy * dy) / max(cx, 1.0)
    ang = np.arctan2(dy, dx)
    ang = np.where(ang < 0.0, ang + 2.0 * np.pi, ang)
    h = hue + (ang / (2.0 * np.pi) - 0.5) * span
    s = np.clip(rad, 0.0, 1.0) * satm
    v = 0.55 + 0.40 * (1.0 - np.clip(rad, 0.0, 1.0) * 0.35)
    r, g, b = _hsv_rgb(h, s, v)
    rgba = np.zeros((n, n, 4), np.uint8)
    on = rad <= 1.0
    rgba[on, 0] = np.rint(np.clip(r[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 1] = np.rint(np.clip(g[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 2] = np.rint(np.clip(b[on], 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[on, 3] = 255
    return rgba

def wheel_pick (x, y, n, hue, span, satm):
    cx = (n - 1) * 0.5
    dx, dy = float(x) - cx, float(y) - cx
    rad = (dx * dx + dy * dy) ** 0.5 / max(cx, 1.0)
    if rad > 1.0:
        rad = 1.0
    ang = float(np.arctan2(dy, dx))
    if ang < 0.0:
        ang += 2.0 * np.pi
    h = (hue + (ang / (2.0 * np.pi) - 0.5) * span) / 360.0
    s = rad * satm
    v = 0.55 + 0.40 * (1.0 - rad * 0.35)
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (int(round(r * 255.0)), int(round(g * 255.0)), int(round(b * 255.0)))

def wheel_xy (rgb, n, hue, span, satm):
    h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    rel = h * 360.0 - hue
    while rel > 180.0:
        rel -= 360.0
    while rel < -180.0:
        rel += 360.0
    t = 0.5 + rel / max(span, 1.0)
    t = max(0.0, min(1.0, t))
    ang = t * 2.0 * np.pi
    rad = 0.0 if satm <= 0.0 else max(0.0, min(1.0, s / satm))
    cx = (n - 1) * 0.5
    return cx + np.cos(ang) * rad * cx, cx + np.sin(ang) * rad * cx

def blank_fl (tex, rgb, cat):
    rgb = tuple(int(c) for c in rgb)
    return {
        "tex": tex, "scl": SCL_DEF, "rgb": rgb, "cat": cat, "lft": LFT_DEF, "ctr": CTR_DEF,
        "ctex": tex, "cscl": SCL_DEF, "crgb": rgb, "ccat": cat, "clft": LFT_DEF, "cctr": CTR_DEF,
        "stex": tex, "sscl": SCL_DEF, "srgb": (92, 62, 40), "scat": "Brown", "slft": LFT_DEF, "sctr": CTR_DEF,
        "itex": tex, "iscl": SCL_DEF, "irgb": (36, 40, 48), "icat": "Gray", "ilft": LFT_DEF, "ictr": CTR_DEF}

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
