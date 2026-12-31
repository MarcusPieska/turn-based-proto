#================================================================================================================================#
#=> - Abstract colour and texture panels, and a popup that pairs them for one look -
#================================================================================================================================#

import os
import sys
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm

#================================================================================================================================#
#=> - Class: ColorPane
#================================================================================================================================#

class ColorPane:
    def __init__ (self, parent, cats, rgb, cat, on_chg):
        self.m_par = parent
        self.m_cats = tuple(cats)
        self.m_rgb = tuple(int(c) for c in rgb)
        self.m_ct = tk.StringVar(value=cat if cat in self.m_cats else self.m_cats[0])
        self.m_chg = on_chg
        self.m_rv = []
        self.m_bsy = 0
        self.m_box = tk.Frame(parent)
        tk.Label(self.m_box, text="Category").pack(side=tk.TOP, anchor=tk.W)
        cd = ttk.Combobox(self.m_box, textvariable=self.m_ct, values=self.m_cats, width=16, state="readonly")
        cd.pack(side=tk.TOP, anchor=tk.W, pady=(0, 6))
        cd.bind("<<ComboboxSelected>>", lambda _e: self.on_cat())
        self.m_sw = tk.Frame(self.m_box)
        self.m_sw.pack(side=tk.TOP, anchor=tk.W, pady=4)
        self.m_wc = tk.Canvas(self.m_box, width=cm.WHEEL_N, height=cm.WHEEL_N, bg="#202020", highlightthickness=0)
        self.m_wc.pack(side=tk.TOP, pady=6)
        self.m_wc.bind("<Button-1>", self.on_wheel)
        self.m_wc.bind("<B1-Motion>", self.on_wheel)
        rgb_box = tk.Frame(self.m_box)
        rgb_box.pack(side=tk.TOP, fill=tk.X, pady=4)
        for i, lab in enumerate(("R", "G", "B")):
            var = tk.IntVar(value=int(self.m_rgb[i]))
            self.m_rv.append(var)
            row = tk.Frame(rgb_box)
            row.pack(side=tk.TOP, fill=tk.X, pady=1)
            tk.Label(row, text=lab, width=10, anchor=tk.W).pack(side=tk.LEFT)
            sc = tk.Scale(
                row, from_=0, to=255, resolution=1, orient=tk.HORIZONTAL, length=160, variable=var, showvalue=True,
                command=lambda _v: self.on_rgb())
            sc.pack(side=tk.LEFT, padx=4)
        self.m_chip = tk.Label(self.m_box, text="      ", width=10, relief=tk.SUNKEN)
        self.m_chip.pack(side=tk.TOP, pady=6)
        self.draw_swatches()
        self.draw_wheel()

    def pack (self, **kw):
        self.m_box.pack(**kw)

    def get (self):
        return tuple(int(c) for c in self.m_rgb), self.m_ct.get()

    def set (self, rgb, cat):
        self.m_bsy = 1
        self.m_rgb = tuple(int(c) for c in rgb)
        self.m_ct.set(cat if cat in self.m_cats else cm.cat_near(self.m_rgb, self.m_cats))
        for i in range(3):
            self.m_rv[i].set(int(self.m_rgb[i]))
        self.m_bsy = 0
        self.draw_swatches()
        self.draw_wheel()

    def fire (self):
        if self.m_chg:
            self.m_chg()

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
        self.fire()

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
        self.fire()

    def on_cat (self):
        self.m_rgb = cm.CAT_DEF.get(self.m_ct.get(), self.m_rgb)
        self.draw_swatches()
        self.set_rgb(self.m_rgb)

#================================================================================================================================#
#=> - Class: TexPane
#================================================================================================================================#

class TexPane:
    def __init__ (self, parent, labs, tex_map, look, on_chg):
        self.m_labs = list(labs)
        self.m_map = tex_map
        tex = look.get("tex", "")
        self.m_tv = tk.StringVar(value=tex if tex in self.m_labs else (self.m_labs[0] if self.m_labs else ""))
        self.m_scl = tk.IntVar(value=cm.clampi(look.get("scl", cm.SCL_DEF), 10, 200))
        self.m_lft = tk.IntVar(value=cm.clampi(look.get("lft", cm.LFT_DEF), 0, 255))
        self.m_ctr = tk.IntVar(value=cm.clampi(look.get("ctr", cm.CTR_DEF), 0, 100))
        self.m_chg = on_chg
        self.m_bsy = 0
        self.m_box = tk.Frame(parent)
        tk.Label(self.m_box, text="Texture").pack(side=tk.TOP, anchor=tk.W)
        dd = ttk.Combobox(self.m_box, textvariable=self.m_tv, values=self.m_labs, width=22, state="readonly")
        dd.pack(side=tk.TOP, anchor=tk.W, pady=(0, 6))
        dd.bind("<<ComboboxSelected>>", lambda _e: self.on_ui())
        self.add_sl("Scale", self.m_scl, 10, 200)
        self.m_slf = self.add_sl("Lift", self.m_lft, 0, 255)
        self.add_sl("Contrast", self.m_ctr, 0, 100)
        self.tune_lft()

    def add_sl (self, lab, var, a, b):
        row = tk.Frame(self.m_box)
        row.pack(side=tk.TOP, fill=tk.X, pady=4)
        tk.Label(row, text=lab, width=10, anchor=tk.W).pack(side=tk.LEFT)
        sc = tk.Scale(
            row, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=160, variable=var, showvalue=True,
            command=lambda _v: self.on_ui())
        sc.pack(side=tk.LEFT, padx=4)
        return sc

    def pack (self, **kw):
        self.m_box.pack(**kw)

    def tex_now (self):
        return cm.load_rgb(self.m_map.get(self.m_tv.get(), ""))

    def tune_lft (self):
        was = self.m_bsy
        self.m_bsy = 1
        room = cm.tone_lim(self.tex_now(), cm.clampi(self.m_ctr.get(), 0, 100))
        self.m_slf.config(to=room)
        self.m_lft.set(cm.clampi(self.m_lft.get(), 0, room))
        self.m_bsy = was

    def get (self):
        self.tune_lft()
        return (
            self.m_tv.get(), cm.clampi(self.m_scl.get(), 10, 200),
            cm.clampi(self.m_lft.get(), 0, 255), cm.clampi(self.m_ctr.get(), 0, 100))

    def set (self, look):
        self.m_bsy = 1
        tex = look.get("tex", "")
        if tex in self.m_labs:
            self.m_tv.set(tex)
        self.m_scl.set(cm.clampi(look.get("scl", cm.SCL_DEF), 10, 200))
        self.m_ctr.set(cm.clampi(look.get("ctr", cm.CTR_DEF), 0, 100))
        self.m_lft.set(cm.clampi(look.get("lft", cm.LFT_DEF), 0, 255))
        self.tune_lft()
        self.m_bsy = 0

    def on_ui (self):
        if self.m_bsy:
            return
        self.tune_lft()
        if self.m_chg:
            self.m_chg()

#================================================================================================================================#
#=> - Class: LookPop
#================================================================================================================================#

class LookPop:
    def __init__ (self, parent, title, cats, labs, tex_map, look):
        self.m_ok = 0
        self.m_out = None
        self.m_map = tex_map
        self.m_win = tk.Toplevel(parent)
        self.m_win.title(title)
        self.m_win.transient(parent)
        self.m_win.grab_set()
        body = tk.Frame(self.m_win)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.m_col = ColorPane(body, cats, look["rgb"], look["cat"], self.on_chg)
        self.m_col.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        right = tk.Frame(body)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_tex = TexPane(right, labs, tex_map, look, self.on_chg)
        self.m_tex.pack(side=tk.TOP, anchor=tk.W)
        self.m_can = tk.Canvas(right, width=cm.PREV_W, height=cm.PREV_H, bg="#1a1a1a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, pady=8)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, pady=(0, 8))
        tk.Button(bar, text="OK", width=8, command=self.on_ok).pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Cancel", width=8, command=self.on_no).pack(side=tk.LEFT, padx=4)
        self.m_win.protocol("WM_DELETE_WINDOW", self.on_no)
        self.paint()

    def now (self):
        rgb, cat = self.m_col.get()
        tex, scl, lft, ctr = self.m_tex.get()
        return {"tex": tex, "scl": scl, "lft": lft, "ctr": ctr, "rgb": rgb, "cat": cat}

    def paint (self):
        d = self.now()
        tex = cm.load_rgb(self.m_map.get(d["tex"], ""))
        img = cm.paint_style(tex, d["rgb"], d["scl"], d["lft"], d["ctr"])
        self.m_ph = ImageTk.PhotoImage(Image.fromarray(img))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_ph, anchor=tk.NW)

    def on_chg (self):
        self.paint()

    def on_ok (self):
        self.m_ok = 1
        self.m_out = self.now()
        self.m_win.destroy()

    def on_no (self):
        self.m_win.destroy()

def ask_look (parent, title, cats, labs, tex_map, look):
    pop = LookPop(parent, title, cats, labs, tex_map, look)
    parent.wait_window(pop.m_win)
    return pop.m_out if pop.m_ok else None

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
