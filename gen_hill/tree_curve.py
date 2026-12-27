#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

from header import ROOT

#================================================================================================================================#
#=> - Defaults -
#================================================================================================================================#

TREE_DIR = os.path.join(ROOT, "trees")
TREE_DEFAULT = "fall1"
TREE_EXT = ".mtntree"
ENDS_DRAG_Y = True
GUIDE = ((0.0, 1.0), (1.0, 0.0))
TITLE = "Tree Density Line"

def default_pts ():
    return [(0.0, 1.0), (1.0, 0.0)]

def active_path ():
    return os.path.join(TREE_DIR, "active.txt")

def curve_path (name):
    return os.path.join(TREE_DIR, name + TREE_EXT)

#================================================================================================================================#
#=> - Eval -
#================================================================================================================================#

def clamp_pts (pts):
    out = []
    for x, y in pts:
        out.append((max(0.0, min(1.0, float(x))), max(0.0, min(1.0, float(y)))))
    if len(out) < 2:
        return default_pts()
    out.sort(key=lambda p: p[0])
    out[0] = (0.0, out[0][1])
    out[-1] = (1.0, out[-1][1])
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
    os.makedirs(TREE_DIR, exist_ok=True)
    path = curve_path(TREE_DEFAULT)
    if not os.path.isfile(path):
        _write_line(path, default_pts())
    if not os.path.isfile(active_path()):
        _write_active(TREE_DEFAULT)

def list_lines ():
    ensure_store()
    names = []
    for fn in sorted(os.listdir(TREE_DIR)):
        if fn.endswith(TREE_EXT):
            names.append(fn[:-len(TREE_EXT)])
    if TREE_DEFAULT not in names:
        save_line(TREE_DEFAULT, default_pts())
        names.append(TREE_DEFAULT)
        names.sort()
    if TREE_DEFAULT in names:
        names.remove(TREE_DEFAULT)
        names.insert(0, TREE_DEFAULT)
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
    fp.write("# mtntree\n")
    for x, y in pts:
        fp.write("%.6f %.6f\n" % (x, y))
    fp.close()

def _write_active (name):
    fp = open(active_path(), "w")
    fp.write(name.strip() + "\n")
    fp.close()

def save_line (name, pts):
    os.makedirs(TREE_DIR, exist_ok=True)
    name = name.strip()
    if not name:
        name = TREE_DEFAULT
    _write_line(curve_path(name), pts)
    return name

def get_active ():
    ensure_store()
    path = active_path()
    if not os.path.isfile(path):
        return TREE_DEFAULT
    name = open(path, "r").read().strip()
    if not name or not os.path.isfile(curve_path(name)):
        return TREE_DEFAULT
    return name

def set_active (name):
    os.makedirs(TREE_DIR, exist_ok=True)
    _write_active(name)

#================================================================================================================================#
#=> - Hill lines -
#================================================================================================================================#

HILL_EXT = ".hilltree"
HILL_DEFAULT = "hill1"
HILL_TITLE = "Hill Tree Density Line"

def hill_active_path ():
    return os.path.join(TREE_DIR, "hill_active.txt")

def hill_curve_path (name):
    return os.path.join(TREE_DIR, name + HILL_EXT)

def hill_ensure ():
    os.makedirs(TREE_DIR, exist_ok=True)
    path = hill_curve_path(HILL_DEFAULT)
    if not os.path.isfile(path):
        _write_hill(path, default_pts())
    if not os.path.isfile(hill_active_path()):
        _write_hill_active(HILL_DEFAULT)

def hill_list ():
    hill_ensure()
    names = []
    for fn in sorted(os.listdir(TREE_DIR)):
        if fn.endswith(HILL_EXT):
            names.append(fn[:-len(HILL_EXT)])
    if HILL_DEFAULT not in names:
        hill_save(HILL_DEFAULT, default_pts())
        names.append(HILL_DEFAULT)
        names.sort()
    if HILL_DEFAULT in names:
        names.remove(HILL_DEFAULT)
        names.insert(0, HILL_DEFAULT)
    return names

def hill_load (name):
    hill_ensure()
    path = hill_curve_path(name)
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

def _write_hill (path, pts):
    pts = clamp_pts(pts)
    fp = open(path, "w")
    fp.write("# hilltree\n")
    for x, y in pts:
        fp.write("%.6f %.6f\n" % (x, y))
    fp.close()

def _write_hill_active (name):
    fp = open(hill_active_path(), "w")
    fp.write(name.strip() + "\n")
    fp.close()

def hill_save (name, pts):
    os.makedirs(TREE_DIR, exist_ok=True)
    name = name.strip()
    if not name:
        name = HILL_DEFAULT
    _write_hill(hill_curve_path(name), pts)
    return name

def hill_get ():
    hill_ensure()
    path = hill_active_path()
    if not os.path.isfile(path):
        return HILL_DEFAULT
    name = open(path, "r").read().strip()
    if not name or not os.path.isfile(hill_curve_path(name)):
        return HILL_DEFAULT
    return name

def hill_set (name):
    os.makedirs(TREE_DIR, exist_ok=True)
    _write_hill_active(name)

class HillStore:
    TITLE = HILL_TITLE
    ENDS_DRAG_Y = ENDS_DRAG_Y
    GUIDE = GUIDE
    default_pts = staticmethod(default_pts)
    clamp_pts = staticmethod(clamp_pts)
    list_lines = staticmethod(hill_list)
    load_line = staticmethod(hill_load)
    save_line = staticmethod(hill_save)
    get_active = staticmethod(hill_get)
    set_active = staticmethod(hill_set)

hill = HillStore()

#================================================================================================================================#
