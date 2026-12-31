#================================================================================================================================#
#=> - City layout: pick house configs, place them on a tile plot, and export the sprite -
#================================================================================================================================#

import os
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm

CITY_EXT = ".citycfg"
CITY_N = 1
CITY_PAD = 88
SHD_MUL = 0.42
SHD_A = 148
GND_RGB = (46, 52, 40)
OUT_DIR = os.path.join(cm.TEX_ROOT, "cities")

def bv ():
    import building_view as m
    return m

def out_path (name):
    return os.path.join(OUT_DIR, name + ".png")

def tile_xy (r, c):
    return float(c) * 50.0, float(r) * 50.0

def city_box ():
    m = bv()
    xs, ys = [], []
    for r in range(CITY_N):
        for c in range(CITY_N):
            wx, wy = tile_xy(r, c)
            for dx, dy in ((-50.0, 0.0), (50.0, 0.0), (0.0, -50.0), (0.0, 50.0)):
                sx, sy = m.iso_xy(wx + dx, wy + dy, 0.0)
                xs.append(sx)
                ys.append(sy)
    return min(xs) - CITY_PAD, max(xs) + CITY_PAD, min(ys) - CITY_PAD, max(ys) + CITY_PAD

def city_org ():
    minx, _maxx, miny, _maxy = city_box()
    return -minx, -miny

def city_size ():
    minx, maxx, miny, maxy = city_box()
    return int(np.ceil(maxx - minx)), int(np.ceil(maxy - miny))

def shd_xy (x, y, z):
    m = bv()
    t = float(z) / m.LIT[2]
    return float(x) - m.LIT[0] * t, float(y) - m.LIT[1] * t

def fill_tri_m (mask, p0, p1, p2):
    m = bv()
    xs = (p0[0], p1[0], p2[0])
    ys = (p0[1], p1[1], p2[1])
    x0, x1 = int(np.floor(min(xs))), int(np.ceil(max(xs)))
    y0, y1 = int(np.floor(min(ys))), int(np.ceil(max(ys)))
    h, w = mask.shape
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            if m.bary(x + 0.5, y + 0.5, p0, p1, p2) is not None:
                mask[y, x] = 1

def fill_face_m (mask, pts):
    fill_tri_m(mask, pts[0], pts[1], pts[2])
    if len(pts) > 3:
        fill_tri_m(mask, pts[0], pts[2], pts[3])

def stamp_at (dst, rgba, x0, y0):
    h, w = dst.shape[:2]
    rh, rw = rgba.shape[:2]
    x1, y1 = int(round(x0)), int(round(y0))
    sx0, sy0 = max(0, -x1), max(0, -y1)
    dx0, dy0 = max(0, x1), max(0, y1)
    sx1, sy1 = min(rw, w - x1), min(rh, h - y1)
    if sx0 >= sx1 or sy0 >= sy1:
        return
    src = rgba[sy0:sy1, sx0:sx1]
    a = src[:, :, 3].astype(np.float32) / 255.0
    on = a > 0.0
    dst_p = dst[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)]
    for c in range(3):
        dst_p[:, :, c] = np.where(
            on, np.rint(src[:, :, c] * a + dst_p[:, :, c] * (1.0 - a)).astype(np.uint8), dst_p[:, :, c])
    if dst.shape[2] > 3:
        dst_p[:, :, 3] = np.where(on, np.maximum(dst_p[:, :, 3], src[:, :, 3]), dst_p[:, :, 3])

def mark_diam_a (rgba, cx, cy):
    m = bv()
    h, w = rgba.shape[:2]
    x0, x1 = int(np.floor(cx - m.TILE_W * 0.5)), int(np.ceil(cx + m.TILE_W * 0.5))
    y0, y1 = int(np.floor(cy - m.TILE_H * 0.5)), int(np.ceil(cy + m.TILE_H * 0.5))
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            if m.in_diam(x + 0.5, y + 0.5, cx, cy):
                rgba[y, x, 3] = 255

def paint_gnd (gtex, ox, oy, rgba):
    m = bv()
    img = rgba[:, :, :3]
    for r in range(CITY_N):
        for c in range(CITY_N):
            wx, wy = tile_xy(r, c)
            sx, sy = m.iso_xy(wx, wy, 0.0)
            m.paint_tile(gtex, sx + ox, sy + oy, img)
            mark_diam_a(rgba, sx + ox, sy + oy)

def paint_dark (ox, oy, rgba):
    m = bv()
    img = rgba[:, :, :3]
    for r in range(CITY_N):
        for c in range(CITY_N):
            wx, wy = tile_xy(r, c)
            sx, sy = m.iso_xy(wx, wy, 0.0)
            cx, cy = sx + ox, sy + oy
            h, w = img.shape[:2]
            x0, x1 = int(np.floor(cx - m.TILE_W * 0.5)), int(np.ceil(cx + m.TILE_W * 0.5))
            y0, y1 = int(np.floor(cy - m.TILE_H * 0.5)), int(np.ceil(cy + m.TILE_H * 0.5))
            for y in range(max(0, y0), min(h, y1 + 1)):
                for x in range(max(0, x0), min(w, x1 + 1)):
                    if m.in_diam(x + 0.5, y + 0.5, cx, cy):
                        img[y, x] = GND_RGB
                        rgba[y, x, 3] = 255

def mark_tile (rgba, ox, oy):
    m = bv()
    img = rgba[:, :, :3]
    for r in range(CITY_N):
        for c in range(CITY_N):
            wx, wy = tile_xy(r, c)
            sx, sy = m.iso_xy(wx, wy, 0.0)
            m.draw_diam(img, sx + ox, sy + oy, m.TILE_RGB)

def shd_mask (items, spr, ox, oy):
    m = bv()
    w, h = city_size()
    mask = np.zeros((h, w), np.uint8)
    for it in items:
        rec = rec_of(spr, it)
        if rec is None:
            continue
        _rgba, _tcx, _tcy, faces, ln, wd = rec
        dx, dy = float(it["x"]) - ln * 0.5, float(it["y"]) - wd * 0.5
        for xyz, _kind in faces:
            pts = []
            for x, y, z in xyz:
                gx, gy = shd_xy(x + dx, y + dy, z)
                sx, sy = m.iso_xy(gx, gy, 0.0)
                pts.append((sx + ox, sy + oy))
            fill_face_m(mask, pts)
    return mask

def apply_shd (rgba, mask):
    on = mask > 0
    rgb = rgba[:, :, :3].astype(np.float32)
    rgb[on] *= SHD_MUL
    rgba[:, :, :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)

def spr_key (name, rot):
    return "%s#%d" % (name, int(rot) % 4)

def stamp_hou (rgba, rec, wx, wy, ox, oy):
    m = bv()
    img, tcx, tcy = rec[0], rec[1], rec[2]
    sx, sy = m.iso_xy(wx, wy, 0.0)
    stamp_at(rgba, img, sx + ox - tcx, sy + oy - tcy)

def hit_hou (rec, wx, wy, ox, oy, px, py):
    m = bv()
    img, tcx, tcy = rec[0], rec[1], rec[2]
    sx, sy = m.iso_xy(wx, wy, 0.0)
    x0, y0 = sx + ox - tcx, sy + oy - tcy
    ix, iy = int(round(px - x0)), int(round(py - y0))
    if iy < 0 or ix < 0 or iy >= img.shape[0] or ix >= img.shape[1]:
        return 0
    return 1 if int(img[iy, ix, 3]) > 0 else 0

def rec_of (spr, it):
    return spr.get(spr_key(it["n"], it.get("r", 0)))

def paint_city (items, spr, gtex, fill, outline):
    m = bv()
    ox, oy = city_org()
    w, h = city_size()
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[:, :, :3] = m.BG_RGB
    if fill:
        paint_gnd(gtex, ox, oy, rgba)
    else:
        paint_dark(ox, oy, rgba)
    mask = shd_mask(items, spr, ox, oy)
    apply_shd(rgba, mask)
    rgba[:, :, 3] = np.where(mask > 0, 255, rgba[:, :, 3])
    order = sorted(range(len(items)), key=lambda i: float(items[i]["x"]) + float(items[i]["y"]))
    for i in order:
        it = items[i]
        rec = rec_of(spr, it)
        if rec is not None:
            stamp_hou(rgba, rec, it["x"], it["y"], ox, oy)
    if outline:
        mark_tile(rgba, ox, oy)
    return rgba[:, :, :3].copy(), rgba

def paint_exp (items, spr):
    ox, oy = city_org()
    w, h = city_size()
    rgba = np.zeros((h, w, 4), np.uint8)
    mask = shd_mask(items, spr, ox, oy)
    rgba[mask > 0, 3] = SHD_A
    order = sorted(range(len(items)), key=lambda i: float(items[i]["x"]) + float(items[i]["y"]))
    for i in order:
        it = items[i]
        rec = rec_of(spr, it)
        if rec is not None:
            stamp_hou(rgba, rec, it["x"], it["y"], ox, oy)
    return rgba

def paint_cur (rec, gtex):
    m = bv()
    if rec is None:
        ox, oy = city_org()
        w, h = city_size()
        rgba = np.zeros((h, w, 4), np.uint8)
        rgba[:, :, :3] = m.BG_RGB
        paint_gnd(gtex, ox, oy, rgba)
        return rgba[:, :, :3].copy()
    return m.compose_hou(rec[0], rec[1], rec[2], gtex, True, False)

def img_xy (e, pct):
    sc = max(1, int(pct) // 100)
    return (float(e.x) - 8.0) / float(sc), (float(e.y) - 8.0) / float(sc)

def pix_wld (px, py):
    m = bv()
    ox, oy = city_org()
    sx, sy = float(px) - ox, float(py) - oy
    return sy + sx * 0.5, sy - sx * 0.5

class CityPop:
    def __init__ (self, parent, names, sel):
        self.m_ok = 0
        self.m_out = []
        self.m_var = []
        self.m_win = tk.Toplevel(parent)
        self.m_win.title("Buildings")
        self.m_win.transient(parent)
        self.m_win.grab_set()
        body = tk.Frame(self.m_win)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=8)
        for name in names:
            v = tk.IntVar(value=1 if name in sel else 0)
            tk.Checkbutton(body, text=name, variable=v, anchor=tk.W).pack(side=tk.TOP, fill=tk.X)
            self.m_var.append((name, v))
        if not names:
            tk.Label(body, text="No house configs").pack(side=tk.TOP)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, pady=(0, 8))
        tk.Button(bar, text="OK", width=8, command=self.on_ok).pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Cancel", width=8, command=self.on_no).pack(side=tk.LEFT, padx=4)
        self.m_win.protocol("WM_DELETE_WINDOW", self.on_no)
        parent.wait_window(self.m_win)

    def on_ok (self):
        self.m_ok = 1
        self.m_out = [name for name, v in self.m_var if int(v.get())]
        self.m_win.destroy()

    def on_no (self):
        self.m_win.destroy()

def ask_blds (parent, names, sel):
    pop = CityPop(parent, names, sel)
    return pop.m_out if pop.m_ok else None

class CityPane:
    def __init__ (self, view, tab):
        self.m_view = view
        self.m_tab = tab
        self.m_sel = []
        self.m_cur = 0
        self.m_it = []
        self.m_spr = {}
        self.m_rot = 0
        self.m_cfg = ""
        self.m_cv = tk.StringVar(value="")
        self.build()

    def build (self):
        bar = tk.Frame(self.m_tab)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_zl = self.m_view.add_zoom(bar)
        cfg = tk.Frame(bar)
        cfg.pack(side=tk.RIGHT)
        tk.Label(cfg, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        self.m_drop = ttk.Combobox(cfg, textvariable=self.m_cv, values=cm.list_cfgs(CITY_EXT), width=16, state="readonly")
        self.m_drop.pack(side=tk.LEFT, padx=2)
        self.m_drop.bind("<Button-1>", lambda _e: self.m_drop.config(values=cm.list_cfgs(CITY_EXT)))
        self.m_drop.bind("<<ComboboxSelected>>", lambda _e: self.on_load())
        tk.Button(cfg, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(cfg, text="Delete", width=8, command=self.on_del).pack(side=tk.LEFT, padx=2)
        body = tk.Frame(self.m_tab)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=2)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        tk.Button(left, text="Buildings", width=12, command=self.on_pick).pack(side=tk.TOP, pady=(0, 8))
        row = tk.Frame(left)
        row.pack(side=tk.TOP, pady=(0, 8))
        tk.Button(row, text="<", width=4, command=self.on_prev).pack(side=tk.LEFT, padx=2)
        tk.Button(row, text=">", width=4, command=self.on_next).pack(side=tk.LEFT, padx=2)
        self.m_blab = tk.Label(left, text="(none)", width=18, anchor=tk.W, wraplength=160, justify=tk.LEFT)
        self.m_blab.pack(side=tk.TOP, anchor=tk.W, pady=(0, 8))
        self.m_rbtn = tk.Button(left, text=bv().ROT_TXT[0], width=12, command=self.on_rot)
        self.m_rbtn.pack(side=tk.TOP, pady=(0, 8))
        tk.Button(left, text="Undo", width=12, command=self.on_undo).pack(side=tk.TOP, pady=(0, 8))
        tk.Button(left, text="Export", width=12, command=self.on_exp).pack(side=tk.TOP, pady=(0, 8))
        can = tk.Canvas(body, width=800, height=800, bg="#1a1a1a", highlightthickness=0)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)
        can.bind("<Button-1>", lambda e: self.on_put(e, self.m_view.m_zp))
        can.bind("<Button-3>", lambda e: self.on_delb(e, self.m_view.m_zp))
        self.m_can = can
        right = tk.Frame(body)
        right.pack(side=tk.RIGHT, padx=(8, 0), anchor=tk.N)
        sm = tk.Canvas(right, width=bv().CAN_SM_W, height=bv().CAN_SM_H, bg="#1a1a1a", highlightthickness=0)
        sm.pack(side=tk.TOP)
        sm.bind("<Button-1>", lambda e: self.on_put(e, 100))
        sm.bind("<Button-3>", lambda e: self.on_delb(e, 100))
        self.m_can_sm = sm
        cur = tk.Canvas(right, width=bv().CAN_SM_W, height=bv().CAN_SM_H, bg="#1a1a1a", highlightthickness=0)
        cur.pack(side=tk.TOP, pady=(8, 0))
        self.m_can_cur = cur
        self.m_view.m_root.bind("<Left>", self.on_key_l)
        self.m_view.m_root.bind("<Right>", self.on_key_r)
        self.sync_lab()

    def hou_opts (self):
        return cm.list_cfgs(bv().HOU_EXT)

    def cur_name (self):
        if not self.m_sel:
            return ""
        self.m_cur = int(self.m_cur) % len(self.m_sel)
        return self.m_sel[self.m_cur]

    def sync_lab (self):
        name = self.cur_name()
        self.m_blab.config(text=name if name else "(none)")

    def city_on (self):
        return self.m_view.m_nb.index(self.m_view.m_nb.select()) == 4

    def on_key_l (self, _e=None):
        if self.city_on():
            self.on_prev()

    def on_key_r (self, _e=None):
        if self.city_on():
            self.on_next()

    def on_prev (self):
        if self.m_sel:
            self.m_cur = (int(self.m_cur) - 1) % len(self.m_sel)
            self.sync_lab()
            self.m_view.redraw()

    def on_next (self):
        if self.m_sel:
            self.m_cur = (int(self.m_cur) + 1) % len(self.m_sel)
            self.sync_lab()
            self.m_view.redraw()

    def on_rot (self):
        self.m_rot = (int(self.m_rot) + 1) % 4
        self.m_rbtn.config(text=bv().ROT_TXT[self.m_rot])
        self.m_view.redraw()

    def on_pick (self):
        got = ask_blds(self.m_view.m_root, self.hou_opts(), self.m_sel)
        if got is None:
            return
        self.m_sel = got
        self.m_cur = 0
        self.sync_lab()
        self.m_view.redraw()

    def spr_of (self, name, rot=0):
        key = spr_key(name, rot)
        if key in self.m_spr:
            return self.m_spr[key]
        path = cm.cfg_path(name, bv().HOU_EXT)
        if not name or not os.path.isfile(path):
            return None
        d = cm.read_cfg(path)
        base = bv().hou_cfg_num(d, "rot", 0)
        rec = bv().paint_hou_cfg(d, self.m_view.m_tex, (base + int(rot)) % 4)
        self.m_spr[key] = rec
        return rec

    def need_spr (self):
        names = set(self.m_sel)
        for it in self.m_it:
            names.add(it["n"])
        cur = self.cur_name()
        if cur:
            self.spr_of(cur, self.m_rot)
        for it in self.m_it:
            self.spr_of(it["n"], it.get("r", 0))

    def preview (self, fill_sm=1):
        self.need_spr()
        big, _rgba = paint_city(self.m_it, self.m_spr, self.m_view.m_g3, 0, 1)
        sml, _r2 = paint_city(self.m_it, self.m_spr, self.m_view.m_g3, 1, 0)
        cur = paint_cur(self.spr_of(self.cur_name(), self.m_rot) if self.cur_name() else None, self.m_view.m_g3)
        return big, sml, cur

    def export_rgba (self):
        self.need_spr()
        return paint_exp(self.m_it, self.m_spr)

    def on_put (self, e, pct):
        name = self.cur_name()
        if not name:
            return
        px, py = img_xy(e, pct)
        wx, wy = pix_wld(px, py)
        self.m_it.append({"n": name, "x": wx, "y": wy, "r": int(self.m_rot) % 4})
        self.m_view.redraw()

    def on_delb (self, e, pct):
        px, py = img_xy(e, pct)
        self.need_spr()
        ox, oy = city_org()
        hit = -1
        order = sorted(range(len(self.m_it)), key=lambda i: float(self.m_it[i]["x"]) + float(self.m_it[i]["y"]))
        for i in reversed(order):
            it = self.m_it[i]
            rec = rec_of(self.m_spr, it)
            if rec is not None and hit_hou(rec, it["x"], it["y"], ox, oy, px, py):
                hit = i
                break
        if hit >= 0:
            del self.m_it[hit]
            self.m_view.redraw()

    def on_undo (self):
        if self.m_it:
            self.m_it.pop()
            self.m_view.redraw()

    def now (self):
        d = {"sel": ",".join(self.m_sel), "cur": self.cur_name(), "rot": int(self.m_rot) % 4, "n": len(self.m_it)}
        for i, it in enumerate(self.m_it):
            d["n" + str(i)] = it["n"]
            d["x" + str(i)] = "%.3f" % float(it["x"])
            d["y" + str(i)] = "%.3f" % float(it["y"])
            d["r" + str(i)] = int(it.get("r", 0)) % 4
        return d

    def apply (self, d):
        raw = d.get("sel", "")
        opts = self.hou_opts()
        self.m_sel = [n for n in raw.split(",") if n in opts]
        cur = d.get("cur", "")
        self.m_cur = self.m_sel.index(cur) if cur in self.m_sel else 0
        self.m_rot = int(d.get("rot", 0) or 0) % 4
        self.m_rbtn.config(text=bv().ROT_TXT[self.m_rot])
        self.m_it = []
        n = max(0, int(d.get("n", 0) or 0))
        for i in range(n):
            name = d.get("n" + str(i), "")
            if name not in opts:
                continue
            self.m_it.append({
                "n": name, "x": float(d.get("x" + str(i), 0.0) or 0.0),
                "y": float(d.get("y" + str(i), 0.0) or 0.0),
                "r": int(d.get("r" + str(i), 0) or 0) % 4})
        self.sync_lab()
        self.m_view.redraw()

    def on_save (self):
        name = cm.save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_cfg or "city1", parent=self.m_view.m_root), CITY_EXT)
        if not name:
            return
        cm.write_cfg(cm.cfg_path(name, CITY_EXT), self.now())
        self.m_cfg = name
        self.m_cv.set(name)
        self.m_drop.config(values=cm.list_cfgs(CITY_EXT))

    def on_load (self):
        name = cm.save_name(self.m_cv.get(), CITY_EXT)
        path = cm.cfg_path(name, CITY_EXT)
        if not name or not os.path.isfile(path):
            return
        self.m_cfg = name
        self.apply(cm.read_cfg(path))

    def on_del (self):
        name = cm.save_name(self.m_cfg or self.m_cv.get(), CITY_EXT)
        path = cm.cfg_path(name, CITY_EXT)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete config %s?" % name, parent=self.m_view.m_root):
            return
        os.remove(path)
        self.m_cfg = ""
        self.m_cv.set("")
        self.m_drop.config(values=cm.list_cfgs(CITY_EXT))

    def on_exp (self):
        name = cm.save_name(simpledialog.askstring(
            "Export", "Sprite name", initialvalue=self.m_cfg or "city1", parent=self.m_view.m_root), ".png")
        if not name:
            return
        os.makedirs(OUT_DIR, exist_ok=True)
        path = out_path(name)
        Image.fromarray(self.export_rgba(), "RGBA").save(path)

    def drop_sync (self):
        self.m_drop.config(values=cm.list_cfgs(CITY_EXT))
        self.m_spr = {}

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
