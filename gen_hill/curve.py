#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

from header import CURVE_DIR, CURVE_DEFAULT, CURVE_EXT

#================================================================================================================================#
#=> - Defaults -
#================================================================================================================================#

ENDS_DRAG_Y = False
GUIDE = ((0.0, 0.0), (1.0, 1.0))
TITLE = "Height Line"

def default_pts ():
    return [(0.0, 0.0), (1.0, 1.0)]

def active_path ():
    return os.path.join(CURVE_DIR, "active.txt")

def curve_path (name):
    return os.path.join(CURVE_DIR, name + CURVE_EXT)

#================================================================================================================================#
#=> - Eval -
#================================================================================================================================#

def clamp_pts (pts):
    out = []
    for i, (x, y) in enumerate(pts):
        x = max(0.0, min(1.0, float(x)))
        y = max(0.0, min(1.0, float(y)))
        out.append((x, y))
    out[0] = (0.0, 0.0)
    out[-1] = (1.0, 1.0)
    out.sort(key=lambda p: p[0])
    out[0] = (0.0, 0.0)
    out[-1] = (1.0, 1.0)
    return out

def eval_line (pts, u):
    if not pts:
        pts = default_pts()
    u = max(0.0, min(1.0, float(u)))
    pts = clamp_pts(pts)
    if u <= pts[0][0]:
        return pts[0][1]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if u <= x1 or i == len(pts) - 2:
            if x1 <= x0:
                return y1
            t = (u - x0) / (x1 - x0)
            return y0 + t * (y1 - y0)
    return pts[-1][1]

#================================================================================================================================#
#=> - IO -
#================================================================================================================================#

def ensure_store ():
    os.makedirs(CURVE_DIR, exist_ok=True)
    path = curve_path(CURVE_DEFAULT)
    if not os.path.isfile(path):
        _write_line(path, default_pts())
    if not os.path.isfile(active_path()):
        _write_active(CURVE_DEFAULT)

def list_lines ():
    ensure_store()
    names = []
    for fn in sorted(os.listdir(CURVE_DIR)):
        if fn.endswith(CURVE_EXT):
            names.append(fn[:-len(CURVE_EXT)])
    if CURVE_DEFAULT not in names:
        save_line(CURVE_DEFAULT, default_pts())
        names.append(CURVE_DEFAULT)
        names.sort()
    if CURVE_DEFAULT in names:
        names.remove(CURVE_DEFAULT)
        names.insert(0, CURVE_DEFAULT)
    return names

def load_line (name):
    ensure_store()
    path = curve_path(name)
    if not os.path.isfile(path):
        return default_pts()
    pts = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            pts.append((float(parts[0]), float(parts[1])))
    if len(pts) < 2:
        return default_pts()
    return clamp_pts(pts)

def _write_line (path, pts):
    pts = clamp_pts(pts)
    fp = open(path, "w")
    fp.write("# mtnline\n")
    for x, y in pts:
        fp.write("%.6f %.6f\n" % (x, y))
    fp.close()

def _write_active (name):
    fp = open(active_path(), "w")
    fp.write(name.strip() + "\n")
    fp.close()

def save_line (name, pts):
    os.makedirs(CURVE_DIR, exist_ok=True)
    name = name.strip()
    if not name:
        name = CURVE_DEFAULT
    _write_line(curve_path(name), pts)
    return name

def get_active ():
    ensure_store()
    path = active_path()
    if not os.path.isfile(path):
        return CURVE_DEFAULT
    name = open(path, "r").read().strip()
    if not name or not os.path.isfile(curve_path(name)):
        return CURVE_DEFAULT
    return name

def set_active (name):
    os.makedirs(CURVE_DIR, exist_ok=True)
    _write_active(name)

#================================================================================================================================#
