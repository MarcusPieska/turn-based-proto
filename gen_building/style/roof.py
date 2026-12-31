#================================================================================================================================#
#=> - Roof styles: texture and colour configs -
#================================================================================================================================#

import math
import os
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import numpy as np

from PIL import Image, ImageTk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm

ROW_PER = 6
ROW_SHD = 20
STR_OFF = 0
STR_V = 1
STR_H = 2
STR_TXT = ("Stripes off", "Stripes v.", "Stripes h.")

def blank_sty (tex):
    return {
        "tex": tex, "scl": cm.SCL_DEF, "rgb": cm.ROOF_RGB, "cat": "Terracotta",
        "rows": 0, "rper": ROW_PER, "rshd": ROW_SHD,
        "cfg": "", "cv": "", "ext": cm.ROOF_EXT, "def": "roof1"}

def cfg_of (sty):
    return {
        "tex": sty["tex"], "scl": cm.clampi(sty["scl"], 10, 200),
        "rgb": "%d,%d,%d" % tuple(int(c) for c in sty["rgb"]), "cat": sty["cat"],
        "rows": cm.clampi(sty.get("rows", 0), 0, 2),
        "rper": cm.clampi(sty.get("rper", ROW_PER), 2, 16),
        "rshd": cm.clampi(sty.get("rshd", ROW_SHD), 0, 40)}

def apply_cfg (sty, d, tex_ok):
    if d.get("tex") in tex_ok:
        sty["tex"] = d["tex"]
    sty["scl"] = cm.clampi(d.get("scl", cm.SCL_DEF), 10, 200)
    sty["rgb"] = cm.parse_rgb(d.get("rgb", ""), sty["rgb"])
    cat = d.get("cat", "")
    sty["cat"] = cat if cat in cm.ROOF_CAT else cm.cat_near(sty["rgb"], cm.ROOF_CAT)
    sty["rows"] = cm.clampi(d.get("rows", 0) or 0, 0, 2)
    sty["rper"] = cm.clampi(d.get("rper", ROW_PER), 2, 16)
    sty["rshd"] = cm.clampi(d.get("rshd", ROW_SHD), 0, 40)

def load_sty (name, fallback, tex_map):
    path = cm.cfg_path(name, cm.ROOF_EXT)
    sty = dict(fallback)
    if name and os.path.isfile(path):
        apply_cfg(sty, cm.read_cfg(path), tex_map)
    return sty

def look_of (sty, tex_map):
    tex = cm.load_rgb(tex_map.get(sty["tex"], ""))
    return {
        "tex": tex, "tone": cm.tone_of(tex), "rgb": sty["rgb"], "scl": sty["scl"],
        "rows": cm.clampi(sty.get("rows", 0), 0, 2),
        "rper": cm.clampi(sty.get("rper", ROW_PER), 2, 16),
        "rshd": cm.clampi(sty.get("rshd", ROW_SHD), 0, 40)}

def hou_look (sty, tex_map):
    look = look_of(sty, tex_map)
    look["rper"] = 2 if look["rper"] <= 2 else 3
    return look

def stripe_fac (look, u, v):
    if not look.get("rows"):
        return 1.0
    per = max(1, int(look.get("rper", ROW_PER)))
    shd = max(0, min(40, int(look.get("rshd", ROW_SHD))))
    if shd <= 0:
        return 1.0
    axis = float(v) if int(look.get("rows", 0)) == STR_V else float(u)
    wave = 0.5 + 0.5 * math.sin(2.0 * math.pi * axis / float(per))
    return 1.0 - (shd / 100.0) * wave

def roof_col (look, u, v, sh):
    return cm.tint_at(look["tone"], u, v, look["scl"], look["rgb"], sh * stripe_fac(look, u, v))

def paint_roof (look):
    img = np.zeros((cm.PREV_H, cm.PREV_W, 3), np.uint8)
    img[:, :] = cm.BG_RGB
    for y in range(cm.PREV_H):
        for x in range(cm.PREV_W):
            img[y, x] = roof_col(look, float(x), float(y), 1.0)
    return img

#================================================================================================================================#
#=> - Class: RoofPane
#================================================================================================================================#

class RoofPane:
    def __init__ (self, view, tab, tex0):
        self.m_view = view
        self.m_tab = tab
        self.m_sty = blank_sty(tex0)
        self.m_tv = tk.StringVar(value=tex0)
        self.m_scl = tk.IntVar(value=cm.SCL_DEF)
        self.m_rows = STR_OFF
        self.m_rper = tk.IntVar(value=ROW_PER)
        self.m_rshd = tk.IntVar(value=ROW_SHD)
        self.m_ct = tk.StringVar(value="Terracotta")
        self.m_cv = tk.StringVar(value="")
        self.m_rgb = cm.ROOF_RGB
        self.m_rv = []
        self.m_bsy = 0
        self.build()
        self.pull()

    def build (self):
        bar = tk.Frame(self.m_tab)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Texture").pack(side=tk.LEFT, padx=(2, 2))
        dd = ttk.Combobox(bar, textvariable=self.m_tv, values=self.m_view.m_tl, width=22, state="readonly")
        dd.pack(side=tk.LEFT, padx=2)
        dd.bind("<<ComboboxSelected>>", lambda _e: self.on_ui())
        self.m_view.add_scale(bar, "Scale", self.m_scl, 10, 200, 160)
        self.m_sbtn = tk.Button(bar, text=STR_TXT[0], width=12, command=self.on_rows)
        self.m_sbtn.pack(side=tk.LEFT, padx=6)
        self.m_rpsc = self.m_view.add_scale(bar, "Period", self.m_rper, 2, 16, 100)
        self.m_rshs = self.m_view.add_scale(bar, "Shade", self.m_rshd, 0, 40, 100)
        self.m_zl = self.m_view.add_zoom(bar)
        self.add_cfg(bar)
        body = tk.Frame(self.m_tab)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=2)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        tk.Label(left, text="Category").pack(side=tk.TOP, anchor=tk.W)
        cd = ttk.Combobox(left, textvariable=self.m_ct, values=cm.ROOF_CAT, width=16, state="readonly")
        cd.pack(side=tk.TOP, anchor=tk.W, pady=(0, 6))
        cd.bind("<<ComboboxSelected>>", lambda _e: self.on_cat())
        self.m_sw = tk.Frame(left)
        self.m_sw.pack(side=tk.TOP, anchor=tk.W, pady=4)
        self.m_wc = tk.Canvas(left, width=cm.WHEEL_N, height=cm.WHEEL_N, bg="#202020", highlightthickness=0)
        self.m_wc.pack(side=tk.TOP, pady=6)
        self.m_wc.bind("<Button-1>", self.on_wheel)
        self.m_wc.bind("<B1-Motion>", self.on_wheel)
        rgb_box = tk.Frame(left)
        rgb_box.pack(side=tk.TOP, fill=tk.X, pady=4)
        for i, lab in enumerate(("R", "G", "B")):
            var = tk.IntVar(value=int(self.m_rgb[i]))
            self.m_rv.append(var)
            self.m_view.add_vscale(rgb_box, lab, var, 0, 255, lambda _v: self.on_rgb(), 160)
        self.m_chip = tk.Label(left, text="      ", width=10, relief=tk.SUNKEN)
        self.m_chip.pack(side=tk.TOP, pady=6)
        can = tk.Canvas(body, width=cm.CAN_W, height=cm.CAN_H, bg="#1a1a1a", highlightthickness=0)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can = can
        self.draw_swatches()
        self.draw_wheel()

    def add_cfg (self, bar):
        tk.Label(bar, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        self.m_drop = ttk.Combobox(bar, textvariable=self.m_cv, values=cm.list_cfgs(cm.ROOF_EXT), width=16, state="readonly")
        self.m_drop.pack(side=tk.LEFT, padx=2)
        self.m_drop.bind("<Button-1>", lambda _e: self.m_drop.config(values=cm.list_cfgs(cm.ROOF_EXT)))
        self.m_drop.bind("<<ComboboxSelected>>", lambda _e: self.on_load())
        tk.Button(bar, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Delete", width=8, command=self.on_del).pack(side=tk.LEFT, padx=2)

    def push (self):
        self.m_sty["tex"] = self.m_tv.get()
        self.m_sty["scl"] = cm.clampi(self.m_scl.get(), 10, 200)
        self.m_sty["rgb"] = tuple(int(c) for c in self.m_rgb)
        self.m_sty["cat"] = self.m_ct.get()
        self.m_sty["rows"] = cm.clampi(self.m_rows, 0, 2)
        self.m_sty["rper"] = cm.clampi(self.m_rper.get(), 2, 16)
        self.m_sty["rshd"] = cm.clampi(self.m_rshd.get(), 0, 40)

    def pull (self):
        self.m_bsy = 1
        self.m_tv.set(self.m_sty["tex"])
        self.m_scl.set(self.m_sty["scl"])
        self.m_rows = cm.clampi(self.m_sty.get("rows", 0), 0, 2)
        self.m_rper.set(cm.clampi(self.m_sty.get("rper", ROW_PER), 2, 16))
        self.m_rshd.set(cm.clampi(self.m_sty.get("rshd", ROW_SHD), 0, 40))
        self.m_ct.set(self.m_sty["cat"])
        self.m_rgb = tuple(int(c) for c in self.m_sty["rgb"])
        for i in range(3):
            self.m_rv[i].set(int(self.m_rgb[i]))
        self.m_bsy = 0
        self.draw_swatches()
        self.draw_wheel()
        self.sync_rows()

    def sync_rows (self):
        on = int(self.m_rows) != STR_OFF
        self.m_sbtn.config(text=STR_TXT[int(self.m_rows)])
        self.m_rpsc.config(state=tk.NORMAL if on else tk.DISABLED)
        self.m_rshs.config(state=tk.NORMAL if on else tk.DISABLED)

    def on_rows (self):
        self.m_rows = (int(self.m_rows) + 1) % 3
        self.sync_rows()
        self.push()
        self.m_view.redraw()

    def on_ui (self):
        if self.m_bsy:
            return
        self.push()
        self.m_view.redraw()

    def draw_swatches (self):
        for w in self.m_sw.winfo_children():
            w.destroy()
        pal = cm.CAT_PAL.get(self.m_ct.get(), ())
        row = None
        for i, rgb in enumerate(pal):
            if i % 4 == 0:
                row = tk.Frame(self.m_sw)
                row.pack(side=tk.TOP, anchor=tk.W)
            btn = tk.Button(
                row, text="", width=2, bg=cm.hex_of(rgb), activebackground=cm.hex_of(rgb),
                command=lambda c=rgb: self.on_swatch(c))
            btn.pack(side=tk.LEFT, padx=1, pady=1)

    def draw_wheel (self):
        hue, span, satm = cm.cat_prm(self.m_ct.get())
        rgba = cm.wheel_rgba(cm.WHEEL_N, hue, span, satm)
        self.m_wph = ImageTk.PhotoImage(Image.fromarray(rgba, "RGBA"))
        self.m_wc.delete("all")
        self.m_wc.create_image(0, 0, image=self.m_wph, anchor=tk.NW)
        x, y = cm.wheel_xy(self.m_rgb, cm.WHEEL_N, hue, span, satm)
        self.m_wc.create_oval(x - 6, y - 6, x + 6, y + 6, outline="white", width=2)
        self.m_chip.config(bg=cm.hex_of(self.m_rgb))

    def set_rgb (self, rgb):
        self.m_rgb = tuple(int(c) for c in rgb)
        self.m_bsy = 1
        for i in range(3):
            self.m_rv[i].set(int(self.m_rgb[i]))
        self.m_bsy = 0
        self.draw_wheel()
        self.push()
        self.m_view.redraw()

    def on_wheel (self, ev):
        hue, span, satm = cm.cat_prm(self.m_ct.get())
        self.set_rgb(cm.wheel_pick(ev.x, ev.y, cm.WHEEL_N, hue, span, satm))

    def on_swatch (self, rgb):
        self.set_rgb(rgb)

    def on_rgb (self):
        if self.m_bsy:
            return
        self.m_rgb = tuple(cm.clampi(self.m_rv[i].get(), 0, 255) for i in range(3))
        self.draw_wheel()
        self.push()
        self.m_view.redraw()

    def on_cat (self):
        self.m_rgb = cm.CAT_DEF.get(self.m_ct.get(), self.m_rgb)
        self.draw_swatches()
        self.set_rgb(self.m_rgb)

    def on_save (self):
        self.push()
        name = cm.save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_sty["cfg"] or self.m_sty["def"],
            parent=self.m_view.m_root), cm.ROOF_EXT)
        if not name:
            return
        cm.write_cfg(cm.cfg_path(name, cm.ROOF_EXT), cfg_of(self.m_sty))
        self.m_sty["cfg"] = name
        self.m_cv.set(name)
        self.m_drop.config(values=cm.list_cfgs(cm.ROOF_EXT))

    def on_load (self):
        name = cm.save_name(self.m_cv.get(), cm.ROOF_EXT)
        path = cm.cfg_path(name, cm.ROOF_EXT)
        if not name or not os.path.isfile(path):
            return
        apply_cfg(self.m_sty, cm.read_cfg(path), self.m_view.m_tex)
        self.m_sty["cfg"] = name
        self.pull()
        self.m_view.redraw()

    def on_del (self):
        name = cm.save_name(self.m_sty["cfg"] or self.m_cv.get(), cm.ROOF_EXT)
        path = cm.cfg_path(name, cm.ROOF_EXT)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete config %s?" % name, parent=self.m_view.m_root):
            return
        os.remove(path)
        if self.m_sty["cfg"] == name:
            self.m_sty["cfg"] = ""
        self.m_cv.set("")
        self.m_drop.config(values=cm.list_cfgs(cm.ROOF_EXT))

    def preview (self):
        self.push()
        look = look_of(self.m_sty, self.m_view.m_tex)
        return paint_roof(look)

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
