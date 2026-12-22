#================================================================================================================================#
#=> - Color pick: brown or gray wheel, preset sets (GSA rock, pigments, web) as swatches, name of the last pick -
#================================================================================================================================#

import tkinter as tk
from tkinter import ttk

import numpy as np
from PIL import Image, ImageTk

from mtn_view import wheel_rgba, wheel_pick, wheel_xy
from mtn_pop.opts import PRESETS

#================================================================================================================================#
#=> - Wheels -
#================================================================================================================================#

PRE_COLS = 8

def gray_rgba (n):
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (n - 1) * 0.5
    rad = np.sqrt((xx - cx) ** 2 + (yy - cx) ** 2) / max(cx, 1.0)
    g = np.rint(np.clip(0.16 + 0.68 * np.clip(rad, 0.0, 1.0), 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba = np.zeros((n, n, 4), np.uint8)
    on = rad <= 1.0
    rgba[on, :3] = g[on][:, None]
    rgba[on, 3] = 255
    return rgba

def gray_pick (x, y, n):
    cx = (n - 1) * 0.5
    dx, dy = float(x) - cx, float(y) - cx
    rad = min((dx * dx + dy * dy) ** 0.5 / max(cx, 1.0), 1.0)
    c = int(round((0.16 + 0.68 * rad) * 255.0))
    return (c, c, c)

def gray_xy (rgb, n):
    rad = min(max((max(int(rgb[0]), int(rgb[1]), int(rgb[2])) / 255.0 - 0.16) / 0.68, 0.0), 1.0)
    cx = (n - 1) * 0.5
    return cx + rad * cx, cx

def hex_of (rgb):
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb)

def ink_of (rgb):
    return "#111111" if sum(rgb) > 420 else "#f2f2f2"

#================================================================================================================================#
#=> - Pick -
#================================================================================================================================#

class Pick:
    def __init__ (self, parent, n, rgb, base, on_pick, on_done):
        self.m_n = n
        self.m_rgb = tuple(int(c) for c in rgb)
        self.m_base = base
        self.m_pick = on_pick
        self.m_done = on_done
        self.m_fr = fr = tk.Frame(parent)
        top = tk.Frame(fr)
        top.pack(side=tk.TOP, fill=tk.X)
        self.m_bb = tk.Button(top, text=base.capitalize(), width=8, command=self.on_base)
        self.m_bb.pack(side=tk.LEFT)
        self.m_sv = tk.StringVar(value=next(iter(PRESETS)))
        dd = ttk.Combobox(top, textvariable=self.m_sv, values=list(PRESETS), width=10, state="readonly")
        dd.pack(side=tk.RIGHT)
        dd.bind("<<ComboboxSelected>>", lambda _e: self.swatch())
        self.m_can = can = tk.Canvas(fr, width=n, height=n, highlightthickness=0, bg="#202020")
        can.pack(side=tk.TOP, pady=4)
        self.m_img = can.create_image(0, 0, anchor=tk.NW)
        self.m_dot = can.create_oval(0, 0, 0, 0, outline="white", width=2)
        can.bind("<Button-1>", self.on_at)
        can.bind("<B1-Motion>", self.on_at)
        can.bind("<ButtonRelease-1>", lambda _e: self.m_done(self.m_rgb))
        self.m_sw = tk.Canvas(fr, width=n, height=n // PRE_COLS, highlightthickness=0, bg="#202020")
        self.m_sw.pack(side=tk.TOP)
        self.m_lab = tk.Label(fr, text="", anchor=tk.W)
        self.m_lab.pack(side=tk.TOP, fill=tk.X)
        self.wheel()
        self.swatch()
        self.mark()

    def at (self, x, y):
        return gray_pick(x, y, self.m_n) if self.m_base == "gray" else wheel_pick(x, y, self.m_n)

    def xy (self, rgb):
        return gray_xy(rgb, self.m_n) if self.m_base == "gray" else wheel_xy(rgb, self.m_n)

    def wheel (self):
        rgba = gray_rgba(self.m_n) if self.m_base == "gray" else wheel_rgba(self.m_n)
        self.m_ph = ImageTk.PhotoImage(Image.fromarray(rgba, "RGBA"))
        self.m_can.itemconfig(self.m_img, image=self.m_ph)
        self.m_bb.config(text=self.m_base.capitalize())

    def mark (self, name=""):
        x, y = self.xy(self.m_rgb)
        self.m_can.coords(self.m_dot, x - 6, y - 6, x + 6, y + 6)
        hx = hex_of(self.m_rgb)
        self.m_lab.config(text=("%s  %s" % (name, hx)) if name else hx, bg=hx, fg=ink_of(self.m_rgb))

    def swatch (self):
        c = self.m_sw
        c.delete("all")
        pre = PRESETS[self.m_sv.get()]
        s = self.m_n // PRE_COLS
        c.config(height=s * ((len(pre) + PRE_COLS - 1) // PRE_COLS))
        for i, (name, hx) in enumerate(pre):
            x, y = (i % PRE_COLS) * s, (i // PRE_COLS) * s
            t = c.create_rectangle(x + 1, y + 1, x + s - 1, y + s - 1, fill=hx, outline="#101010")
            c.tag_bind(t, "<Button-1>", lambda _e, n=name, h=hx: self.on_pre(n, h))

    def put (self, rgb, base):
        self.m_rgb = tuple(int(c) for c in rgb)
        self.m_base = base
        self.wheel()
        self.mark()

    def on_at (self, ev):
        self.m_rgb = self.at(ev.x, ev.y)
        self.mark()
        self.m_pick(self.m_rgb)

    def on_pre (self, name, hx):
        self.m_rgb = tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))
        self.mark(name)
        self.m_pick(self.m_rgb)
        self.m_done(self.m_rgb)

    def on_base (self):
        x, y = self.xy(self.m_rgb)
        self.m_base = "gray" if self.m_base == "brown" else "brown"
        self.m_rgb = self.at(x, y)
        self.wheel()
        self.mark()
        self.m_pick(self.m_rgb)
        self.m_done(self.m_rgb)

#================================================================================================================================#
