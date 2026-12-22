#================================================================================================================================#
#=> - Texture popup: land, snow and face textures; the face texture is made gray, then tinted with the picked color -
#================================================================================================================================#

import tkinter as tk
from tkinter import ttk

import numpy as np
from PIL import Image, ImageTk

from mtn_pop.base import Pop
from mtn_pop.pick import Pick
from mtn_pop.opts import TX, list_tex, tex_lab, tex_rgb, tex_gray, tex_swap

#================================================================================================================================#
#=> - Texture -
#================================================================================================================================#

TX_KEYS = (("land", "Land"), ("snow", "Snow"), ("face", "Face"))
TX_W = 200
TX_S = 96
BL_MAX = 200
BLENDS = (("b0", "Face start"), ("b1", "Face stop"), ("s0", "Snow start"), ("s1", "Snow stop"))
SLIDES = (("con", "Contrast", 0.2, 10.0, 0.05), ("bri", "Brightness", -1.0, 1.0, 0.01), ("scale", "Scale", 0.25, 4.0, 0.05))

class TexPop (Pop):
    def __init__ (self, app):
        Pop.__init__(self, app, "Texture")
        self.m_g = None

    def build (self, win):
        self.m_p = {tex_lab(p): p for p in list_tex()}
        labs = ["-"] + sorted(self.m_p)
        self.m_v = {}
        self.m_c = {}
        self.m_ph = {}
        left = tk.Frame(win)
        left.grid(row=0, column=0, sticky=tk.N, padx=12, pady=12)
        for i, (key, lab) in enumerate(TX_KEYS):
            tk.Label(left, text=lab, width=6, anchor=tk.W).grid(row=i, column=0, sticky=tk.W)
            var = tk.StringVar(value=tex_lab(TX[key]) if TX[key] else "-")
            dd = ttk.Combobox(left, textvariable=var, values=labs, width=24, state="readonly")
            dd.grid(row=i, column=1, padx=4, pady=4)
            dd.bind("<<ComboboxSelected>>", lambda _e, k=key: self.show(k))
            can = tk.Canvas(left, width=TX_S, height=TX_S, bg="#202020", highlightthickness=1)
            can.grid(row=i, column=2, padx=4, pady=4)
            self.m_v[key] = var
            self.m_c[key] = can
        tk.Label(
            left, text="Land and snow are used as is; - keeps the default.\nFace is made gray, then tinted.",
            justify=tk.LEFT, anchor=tk.W).grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(8, 0))
        self.m_b = {k: tk.IntVar(value=TX[k]) for k, _l in BLENDS}
        for i, (key, lab) in enumerate(BLENDS, 4):
            tk.Label(left, text=lab, anchor=tk.W).grid(row=i, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))
            tk.Scale(
                left, from_=0, to=BL_MAX, resolution=1, orient=tk.HORIZONTAL, length=260,
                variable=self.m_b[key]).grid(row=i, column=1, columnspan=2, sticky=tk.E)
        tk.Label(
            left, text="Px of mountain (Add) or mountain over hill (Max).\nLand to face, then face to snow, linear between.",
            justify=tk.LEFT, anchor=tk.W).grid(row=8, column=0, columnspan=3, sticky=tk.W, pady=(4, 0))
        right = tk.Frame(win)
        right.grid(row=0, column=1, sticky=tk.N, padx=12, pady=12)
        self.m_pk = Pick(right, TX_W, TX["fcol"], TX["base"], self.on_pick, self.on_pick)
        self.m_pk.m_fr.grid(row=0, column=0, rowspan=4, sticky=tk.N)
        self.m_s = {k: tk.DoubleVar(value=TX[k]) for k, _l, _a, _b, _r in SLIDES}
        for i, (key, lab, lo, hi, res) in enumerate(SLIDES):
            tk.Label(right, text=lab, width=10, anchor=tk.W).grid(row=i, column=1, padx=(12, 2), sticky=tk.W)
            tk.Scale(
                right, from_=lo, to=hi, resolution=res, orient=tk.HORIZONTAL, length=180, variable=self.m_s[key],
                command=lambda _v, k=key: self.show("face") if k == "scale" else self.face()).grid(row=i, column=2, padx=2)
        self.m_big = tk.Canvas(right, width=TX_W, height=TX_W, bg="#202020", highlightthickness=1)
        self.m_big.grid(row=3, column=1, columnspan=2, padx=(12, 0), sticky=tk.N)
        tk.Button(win, text="Apply", width=8, command=self.on_apply).grid(row=1, column=0, columnspan=2, pady=8)
        self.m_g = None
        for key, _lab in TX_KEYS:
            self.show(key)

    def path (self, key):
        return self.m_p.get(self.m_v[key].get(), "")

    def show (self, key):
        can = self.m_c[key]
        can.delete("all")
        path = self.path(key)
        if key == "face":
            self.m_g = tex_gray(path, float(self.m_s["scale"].get())) if path else None
            self.face()
            return
        rgb = tex_rgb(path)
        if rgb is None:
            return
        self.m_ph[key] = ImageTk.PhotoImage(Image.fromarray(np.ascontiguousarray(rgb[:TX_S, :TX_S])))
        can.create_image(0, 0, image=self.m_ph[key], anchor=tk.NW)

    def face (self):
        for can in (self.m_c["face"], self.m_big):
            can.delete("all")
        if self.m_g is None:
            return
        n = min(TX_W, self.m_g.shape[0], self.m_g.shape[1])
        img = tex_swap(self.m_g[:n, :n], TX["fcol"], float(self.m_s["con"].get()), float(self.m_s["bri"].get()))
        self.m_ph["big"] = ImageTk.PhotoImage(Image.fromarray(img))
        self.m_ph["face"] = ImageTk.PhotoImage(Image.fromarray(np.ascontiguousarray(img[:TX_S, :TX_S])))
        self.m_big.create_image(0, 0, image=self.m_ph["big"], anchor=tk.NW)
        self.m_c["face"].create_image(0, 0, image=self.m_ph["face"], anchor=tk.NW)

    def on_pick (self, rgb):
        TX["fcol"] = list(rgb)
        TX["base"] = self.m_pk.m_base
        self.face()

    def on_apply (self):
        for key, _lab in TX_KEYS:
            TX[key] = self.path(key)
        for key in self.m_s:
            TX[key] = float(self.m_s[key].get())
        for lo, hi in (("b0", "b1"), ("s0", "s1")):
            TX[lo] = int(self.m_b[lo].get())
            TX[hi] = max(int(self.m_b[hi].get()), TX[lo])
            self.m_b[hi].set(TX[hi])
        self.m_app.tex_set()

#================================================================================================================================#
