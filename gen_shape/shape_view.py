#================================================================================================================================#
#=> - Shape lumps: rough silhouettes, shiny metal textures, and combined sprite export -
#================================================================================================================================#

import math
import os
import random
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import numpy as np
from PIL import Image, ImageDraw, ImageTk

sys.dont_write_bytecode = True

MAG = (255, 0, 255)
CAN_W = 1400
CAN_H = 760
WIN_W = 1480
WIN_H = 960
ZOOM_PCT = (100, 200, 300, 400, 500, 600, 800)
SHP_EXT = ".shapecfg"
TEX_EXT = ".texcfg"
TEX_ROOT = "/home/w/Projects/img-content"
KIND_TXT = ("Circle", "Polygon")
METAL_TXT = ("Iron", "Copper", "Gold", "Silver", "Bronze")
METAL_RGB = (
    (132, 136, 142), (184, 115, 51), (212, 175, 55), (192, 196, 204), (176, 122, 64))
PAD = 4
SIZE_DEF = 24
ROUGH_DEF = 28
SIDES_DEF = 7
SEED_DEF = 1
SHINE_DEF = 70
GRAIN_DEF = 22
CON_DEF = 40
LIT_DEF = 135
ZOOM_DEF = 400

def here ():
    return os.path.dirname(os.path.abspath(__file__))

def shp_dir ():
    return os.path.join(here(), "shps")

def tex_dir ():
    return os.path.join(here(), "texs")

def out_dir ():
    return os.path.join(TEX_ROOT, "shape")

def shp_path (name):
    return os.path.join(shp_dir(), name + SHP_EXT)

def tex_path (name):
    return os.path.join(tex_dir(), name + TEX_EXT)

def list_ext (folder, ext):
    os.makedirs(folder, exist_ok=True)
    return [fn[:-len(ext)] for fn in sorted(os.listdir(folder)) if fn.endswith(ext)]

def list_shps ():
    return list_ext(shp_dir(), SHP_EXT)

def list_texs ():
    return list_ext(tex_dir(), TEX_EXT)

def save_name (raw):
    name = (raw or "").strip().replace("/", "").replace("\\", "").strip()
    if name.endswith(SHP_EXT):
        name = name[:-len(SHP_EXT)]
    if name.endswith(TEX_EXT):
        name = name[:-len(TEX_EXT)]
    if name.lower().endswith(".png"):
        name = name[:-4]
    return "" if name in ("", ".", "..") else name

def read_cfg (path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" in line:
                k, v = line.split("==", 1)
                d[k] = v
    return d

def write_cfg (path, d, keys):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for k in keys:
            if k in d:
                f.write("%s==%s\n" % (k, d[k]))

def write_shp (path, d):
    write_cfg(path, d, ("kind", "size", "rough", "sides", "seed"))

def write_tex (path, d):
    write_cfg(path, d, ("metal", "rgb", "shine", "grain", "con", "lit", "seed"))

def clampi (v, a, b):
    return max(a, min(b, int(v)))

def metal_rgb (name):
    if name in METAL_TXT:
        return METAL_RGB[METAL_TXT.index(name)]
    return METAL_RGB[0]

def parse_rgb (raw, fallback):
    parts = [int(x) for x in (raw or "").split(",") if x != ""]
    if len(parts) != 3:
        return fallback
    return tuple(clampi(v, 0, 255) for v in parts)

def shp_prm (d):
    kind = d.get("kind", KIND_TXT[0])
    if kind not in KIND_TXT:
        kind = KIND_TXT[0]
    return {
        "kind": kind, "size": clampi(d.get("size", SIZE_DEF), 8, 64),
        "rough": clampi(d.get("rough", ROUGH_DEF), 0, 80),
        "sides": clampi(d.get("sides", SIDES_DEF), 3, 16),
        "seed": clampi(d.get("seed", SEED_DEF), 1, 999999)}

def tex_prm (d):
    metal = d.get("metal", METAL_TXT[0])
    if metal not in METAL_TXT:
        metal = METAL_TXT[0]
    return {
        "metal": metal, "rgb": parse_rgb(d.get("rgb", ""), metal_rgb(metal)),
        "shine": clampi(d.get("shine", SHINE_DEF), 0, 100),
        "grain": clampi(d.get("grain", GRAIN_DEF), 0, 100),
        "con": clampi(d.get("con", CON_DEF), 0, 100),
        "lit": clampi(d.get("lit", LIT_DEF), 0, 359),
        "seed": clampi(d.get("seed", SEED_DEF), 1, 999999)}

def shape_pts (kind, size, rough, sides, seed):
    rng = random.Random(int(seed))
    rad = max(2.0, float(size) * 0.5)
    n = 48 if kind == KIND_TXT[0] else max(3, int(sides))
    amp = float(rough) / 100.0
    pts = []
    for i in range(n):
        ang = 2.0 * math.pi * i / float(n)
        if kind == KIND_TXT[1]:
            ang += (rng.random() - 0.5) * amp * (math.pi / float(n))
        rr = rad * (1.0 + (rng.random() * 2.0 - 1.0) * amp * 0.45)
        pts.append((rr * math.cos(ang), rr * math.sin(ang)))
    return pts

def shape_mask (prm):
    n = int(prm["size"]) + PAD * 2
    img = Image.new("L", (n, n), 0)
    draw = ImageDraw.Draw(img)
    cx = cy = n * 0.5
    pts = [(cx + x, cy + y) for x, y in shape_pts(
        prm["kind"], prm["size"], prm["rough"], prm["sides"], prm["seed"])]
    if len(pts) >= 3:
        draw.polygon(pts, fill=255)
    return np.array(img)

def shape_rgb (mask):
    img = np.zeros((mask.shape[0], mask.shape[1], 3), np.uint8)
    img[:, :] = MAG
    img[mask >= 128] = (236, 236, 236)
    return img

def light_vec (deg):
    ang = math.radians(float(deg) % 360.0)
    lx, ly, lz = math.cos(ang), -math.sin(ang), 0.70
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    return lx / ln, ly / ln, lz / ln

def metal_rgba (mask, prm):
    h, w = mask.shape
    rng = np.random.RandomState(int(prm["seed"]) & 0x7fffffff)
    noise = rng.rand(h, w)
    out = np.zeros((h, w, 4), np.uint8)
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    rad = max(cx, cy, 1.0)
    lx, ly, lz = light_vec(prm.get("lit", LIT_DEF))
    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn
    base = np.array(prm["rgb"], np.float32)
    sh = prm["shine"] / 100.0
    gr = prm["grain"] / 100.0
    cf = max(0.05, prm["con"] / 40.0)
    spec_p = 6.0 + prm["shine"] * 0.18
    for y in range(h):
        for x in range(w):
            if mask[y, x] < 128:
                continue
            nx = (x - cx) / rad
            ny = (y - cy) / rad
            nz2 = 1.0 - nx * nx - ny * ny
            nz = math.sqrt(nz2) if nz2 > 0.0 else 0.0
            nd = max(0.0, nx * lx + ny * ly + nz * lz)
            spec = max(0.0, nx * hx + ny * hy + nz * hz) ** spec_p
            t = 0.32 + 0.68 * nd
            t = 0.5 + (t - 0.5) * cf
            g = (float(noise[y, x]) - 0.5) * gr
            col = base * (t + g) + 255.0 * spec * sh
            out[y, x, :3] = np.clip(col, 0, 255).astype(np.uint8)
            out[y, x, 3] = 255
    return out

def rgba_show (rgba):
    img = np.zeros((rgba.shape[0], rgba.shape[1], 3), np.uint8)
    img[:, :] = MAG
    a = rgba[:, :, 3]
    on = a > 0
    img[on] = rgba[:, :, :3][on]
    return img

def zoom_im (arr, pct):
    im = Image.fromarray(arr, "RGB")
    scale = max(1, int(pct) // 100)
    if scale == 1:
        return im
    return im.resize((im.size[0] * scale, im.size[1] * scale), Image.NEAREST)

def combo_rgba (shp, tex):
    return metal_rgba(shape_mask(shp), tex)

#================================================================================================================================#
#=> - Class: ShapeView
#================================================================================================================================#

class ShapeView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Shapes")
        self.m_root.geometry("%dx%d" % (WIN_W, WIN_H))
        self.m_kind = tk.StringVar(value=KIND_TXT[0])
        self.m_size = tk.IntVar(value=SIZE_DEF)
        self.m_rough = tk.IntVar(value=ROUGH_DEF)
        self.m_sides = tk.IntVar(value=SIDES_DEF)
        self.m_sseed = tk.IntVar(value=SEED_DEF)
        self.m_metal = tk.StringVar(value=METAL_TXT[0])
        self.m_rgb = METAL_RGB[0]
        self.m_shine = tk.IntVar(value=SHINE_DEF)
        self.m_grain = tk.IntVar(value=GRAIN_DEF)
        self.m_con = tk.IntVar(value=CON_DEF)
        self.m_lit = tk.IntVar(value=LIT_DEF)
        self.m_tseed = tk.IntVar(value=SEED_DEF)
        self.m_zp = ZOOM_DEF
        self.m_shpn = ""
        self.m_texn = ""
        self.m_shp_pick = tk.StringVar(value="Current")
        self.m_tex_pick = tk.StringVar(value="Current")
        self.m_ph = []
        self.m_nb = ttk.Notebook(self.m_root)
        self.m_nb.pack(fill=tk.BOTH, expand=True)
        self.m_shp = tk.Frame(self.m_nb)
        self.m_tex = tk.Frame(self.m_nb)
        self.m_spr = tk.Frame(self.m_nb)
        self.m_nb.add(self.m_shp, text="Shape")
        self.m_nb.add(self.m_tex, text="Texture")
        self.m_nb.add(self.m_spr, text="Sprite")
        self.build_shape()
        self.build_tex()
        self.build_spr()
        self.m_nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.redraw()

    def add_scale (self, bar, lab, var, a, b, length=120):
        sc = tk.Scale(
            bar, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=length, variable=var, label=lab,
            command=lambda _v: self.redraw())
        sc.pack(side=tk.LEFT, padx=4)
        return sc

    def add_zoom (self, bar):
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        lab = tk.Label(bar, text=self.zoom_txt(), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        lab.pack(side=tk.LEFT, padx=10)
        return lab

    def zoom_txt (self):
        return "Zoom %d%%" % int(self.m_zp)

    def shp_now (self):
        return {
            "kind": self.m_kind.get(), "size": int(self.m_size.get()), "rough": int(self.m_rough.get()),
            "sides": int(self.m_sides.get()), "seed": int(self.m_sseed.get())}

    def tex_now (self):
        return {
            "metal": self.m_metal.get(), "rgb": self.m_rgb, "shine": int(self.m_shine.get()),
            "grain": int(self.m_grain.get()), "con": int(self.m_con.get()), "lit": int(self.m_lit.get()),
            "seed": int(self.m_tseed.get())}

    def build_shape (self):
        bar = tk.Frame(self.m_shp)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Kind").pack(side=tk.LEFT, padx=(2, 2))
        dd = ttk.Combobox(bar, textvariable=self.m_kind, values=KIND_TXT, width=10, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", self.on_kind)
        self.add_scale(bar, "Size", self.m_size, 8, 64)
        self.add_scale(bar, "Rough", self.m_rough, 0, 80)
        self.m_sdsc = self.add_scale(bar, "Sides", self.m_sides, 3, 16)
        self.add_scale(bar, "Seed", self.m_sseed, 1, 9999, 140)
        tk.Button(bar, text="New", width=6, command=self.on_shp_new).pack(side=tk.LEFT, padx=4)
        self.m_zl_shp = self.add_zoom(bar)
        bar2 = tk.Frame(self.m_shp)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        tk.Label(bar2, text="Shape").pack(side=tk.LEFT, padx=(2, 2))
        self.m_sfv = tk.StringVar(value="")
        self.m_sfd = ttk.Combobox(bar2, textvariable=self.m_sfv, values=list_shps(), width=16, state="readonly")
        self.m_sfd.pack(side=tk.LEFT, padx=2)
        self.m_sfd.bind("<Button-1>", lambda _e: self.m_sfd.config(values=list_shps()))
        self.m_sfd.bind("<<ComboboxSelected>>", self.on_shp_load)
        tk.Button(bar2, text="Save as", width=8, command=self.on_shp_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar2, text="Delete", width=8, command=self.on_shp_del).pack(side=tk.LEFT, padx=2)
        self.m_can_shp = tk.Canvas(self.m_shp, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_can_shp.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_sdsc.config(state=tk.DISABLED)

    def build_tex (self):
        bar = tk.Frame(self.m_tex)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Metal").pack(side=tk.LEFT, padx=(2, 2))
        dd = ttk.Combobox(bar, textvariable=self.m_metal, values=METAL_TXT, width=10, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", self.on_metal)
        self.m_chip = tk.Label(bar, text="      ", width=6, relief=tk.SUNKEN, bg=self.hex_of(self.m_rgb))
        self.m_chip.pack(side=tk.LEFT, padx=8)
        self.add_scale(bar, "Shine", self.m_shine, 0, 100)
        self.add_scale(bar, "Grain", self.m_grain, 0, 100)
        self.add_scale(bar, "Contrast", self.m_con, 0, 100)
        self.add_scale(bar, "Seed", self.m_tseed, 1, 9999, 140)
        tk.Button(bar, text="New", width=6, command=self.on_tex_new).pack(side=tk.LEFT, padx=4)
        self.m_zl_tex = self.add_zoom(bar)
        bar2 = tk.Frame(self.m_tex)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.add_scale(bar2, "Light", self.m_lit, 0, 359, 180)
        tk.Label(bar2, text="Texture").pack(side=tk.LEFT, padx=(12, 2))
        self.m_tfv = tk.StringVar(value="")
        self.m_tfd = ttk.Combobox(bar2, textvariable=self.m_tfv, values=list_texs(), width=16, state="readonly")
        self.m_tfd.pack(side=tk.LEFT, padx=2)
        self.m_tfd.bind("<Button-1>", lambda _e: self.m_tfd.config(values=list_texs()))
        self.m_tfd.bind("<<ComboboxSelected>>", self.on_tex_load)
        tk.Button(bar2, text="Save as", width=8, command=self.on_tex_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar2, text="Delete", width=8, command=self.on_tex_del).pack(side=tk.LEFT, padx=2)
        self.m_can_tex = tk.Canvas(self.m_tex, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_can_tex.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)

    def build_spr (self):
        bar = tk.Frame(self.m_spr)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Shape").pack(side=tk.LEFT, padx=(2, 2))
        self.m_psd = ttk.Combobox(
            bar, textvariable=self.m_shp_pick, values=["Current"] + list_shps(), width=16, state="readonly")
        self.m_psd.pack(side=tk.LEFT, padx=2)
        self.m_psd.bind("<Button-1>", lambda _e: self.fill_picks())
        self.m_psd.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
        tk.Label(bar, text="Texture").pack(side=tk.LEFT, padx=(8, 2))
        self.m_ptd = ttk.Combobox(
            bar, textvariable=self.m_tex_pick, values=["Current"] + list_texs(), width=16, state="readonly")
        self.m_ptd.pack(side=tk.LEFT, padx=2)
        self.m_ptd.bind("<Button-1>", lambda _e: self.fill_picks())
        self.m_ptd.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
        self.m_zl_spr = self.add_zoom(bar)
        tk.Button(
            bar, text="Export", width=8, command=self.on_export, bg="#ffb0b0",
            activebackground="#ffc8c8").pack(side=tk.LEFT, padx=8)
        self.m_elb = tk.Label(bar, text="", anchor=tk.W)
        self.m_elb.pack(side=tk.LEFT, padx=10)
        self.m_can_spr = tk.Canvas(self.m_spr, width=CAN_W, height=CAN_H, bg="#1a1a1a", highlightthickness=0)
        self.m_can_spr.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)

    def hex_of (self, rgb):
        return "#%02x%02x%02x" % tuple(int(c) for c in rgb)

    def on_kind (self, _e=None):
        on = self.m_kind.get() == KIND_TXT[1]
        self.m_sdsc.config(state=tk.NORMAL if on else tk.DISABLED)
        self.redraw()

    def on_metal (self, _e=None):
        self.m_rgb = metal_rgb(self.m_metal.get())
        self.m_chip.config(bg=self.hex_of(self.m_rgb))
        self.redraw()

    def on_shp_new (self):
        self.m_sseed.set(random.randint(1, 9999))
        self.redraw()

    def on_tex_new (self):
        self.m_tseed.set(random.randint(1, 9999))
        self.redraw()

    def on_zoom_in (self):
        i = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[min(len(ZOOM_PCT) - 1, i + 1)]
        self.redraw()

    def on_zoom_out (self):
        i = ZOOM_PCT.index(self.m_zp) if self.m_zp in ZOOM_PCT else 0
        self.m_zp = ZOOM_PCT[max(0, i - 1)]
        self.redraw()

    def apply_shp (self, d):
        p = shp_prm(d)
        self.m_kind.set(p["kind"])
        self.m_size.set(p["size"])
        self.m_rough.set(p["rough"])
        self.m_sides.set(p["sides"])
        self.m_sseed.set(p["seed"])
        self.on_kind()

    def apply_tex (self, d):
        p = tex_prm(d)
        self.m_metal.set(p["metal"])
        self.m_rgb = p["rgb"]
        self.m_shine.set(p["shine"])
        self.m_grain.set(p["grain"])
        self.m_con.set(p["con"])
        self.m_lit.set(p["lit"])
        self.m_tseed.set(p["seed"])
        self.m_chip.config(bg=self.hex_of(self.m_rgb))
        self.redraw()

    def on_shp_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Shape name", initialvalue=self.m_shpn or "shape1", parent=self.m_root))
        if not name:
            return
        d = self.shp_now()
        write_shp(shp_path(name), d)
        self.m_shpn = name
        self.m_sfv.set(name)
        self.m_sfd.config(values=list_shps())
        self.fill_picks()

    def on_shp_load (self, _e=None):
        name = save_name(self.m_sfv.get())
        path = shp_path(name)
        if not name or not os.path.isfile(path):
            return
        self.m_shpn = name
        self.apply_shp(read_cfg(path))

    def on_shp_del (self):
        name = save_name(self.m_sfv.get() or self.m_shpn)
        path = shp_path(name)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete shape %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_shpn == name:
            self.m_shpn = ""
        self.m_sfv.set("")
        self.m_sfd.config(values=list_shps())
        self.fill_picks()

    def on_tex_save (self):
        name = save_name(simpledialog.askstring(
            "Save as", "Texture name", initialvalue=self.m_texn or "ore1", parent=self.m_root))
        if not name:
            return
        d = self.tex_now()
        d["rgb"] = "%d,%d,%d" % tuple(int(c) for c in d["rgb"])
        write_tex(tex_path(name), d)
        self.m_texn = name
        self.m_tfv.set(name)
        self.m_tfd.config(values=list_texs())
        self.fill_picks()

    def on_tex_load (self, _e=None):
        name = save_name(self.m_tfv.get())
        path = tex_path(name)
        if not name or not os.path.isfile(path):
            return
        self.m_texn = name
        self.apply_tex(read_cfg(path))

    def on_tex_del (self):
        name = save_name(self.m_tfv.get() or self.m_texn)
        path = tex_path(name)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete texture %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_texn == name:
            self.m_texn = ""
        self.m_tfv.set("")
        self.m_tfd.config(values=list_texs())
        self.fill_picks()

    def fill_picks (self):
        shps = ["Current"] + list_shps()
        texs = ["Current"] + list_texs()
        self.m_psd.config(values=shps)
        self.m_ptd.config(values=texs)
        if self.m_shp_pick.get() not in shps:
            self.m_shp_pick.set("Current")
        if self.m_tex_pick.get() not in texs:
            self.m_tex_pick.set("Current")

    def pick_shp (self):
        name = self.m_shp_pick.get()
        if name and name != "Current" and os.path.isfile(shp_path(name)):
            return shp_prm(read_cfg(shp_path(name)))
        return self.shp_now()

    def pick_tex (self):
        name = self.m_tex_pick.get()
        if name and name != "Current" and os.path.isfile(tex_path(name)):
            return tex_prm(read_cfg(tex_path(name)))
        return self.tex_now()

    def on_export (self):
        name = save_name(simpledialog.askstring(
            "Export", "Sprite name", initialvalue="ore1", parent=self.m_root))
        if not name:
            return
        rgba = combo_rgba(self.pick_shp(), self.pick_tex())
        os.makedirs(out_dir(), exist_ok=True)
        path = os.path.join(out_dir(), name + ".png")
        Image.fromarray(rgba, "RGBA").save(path)
        self.m_elb.config(text=path)

    def on_tab (self, _e=None):
        tab = self.m_nb.index(self.m_nb.select())
        if tab == 2:
            self.fill_picks()
        self.redraw()

    def show (self, can, arr):
        im = zoom_im(arr, self.m_zp)
        photo = ImageTk.PhotoImage(im)
        self.m_ph.append(photo)
        can.delete("all")
        can.create_image(8, 8, anchor=tk.NW, image=photo)
        can.config(scrollregion=(0, 0, im.size[0] + 16, im.size[1] + 16))

    def redraw (self):
        self.m_ph = []
        txt = self.zoom_txt()
        self.m_zl_shp.config(text=txt)
        self.m_zl_tex.config(text=txt)
        self.m_zl_spr.config(text=txt)
        tab = self.m_nb.index(self.m_nb.select())
        if tab == 0:
            self.show(self.m_can_shp, shape_rgb(shape_mask(self.shp_now())))
        elif tab == 1:
            self.show(self.m_can_tex, rgba_show(combo_rgba(self.shp_now(), self.tex_now())))
        else:
            self.show(self.m_can_spr, rgba_show(combo_rgba(self.pick_shp(), self.pick_tex())))

    def run (self):
        self.m_root.mainloop()

def main ():
    ShapeView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
