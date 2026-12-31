#================================================================================================================================#
#=> - Floor styles: main and corner looks; facades: floor-style mapping by level -
#================================================================================================================================#

import os
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm
import pick as pk

CUR_FLR = "(Floor style tab)"
WW_DEF = 2
IN_RGB = (36, 40, 48)
SH_RGB = (92, 62, 40)

def blank_sty (tex):
    d = cm.blank_fl(tex, cm.WALL_RGB, "Sandstone")
    d.update({
        "crn": cm.CRN_DEF, "win": 0, "bm": 0, "ww": WW_DEF,
        "cfg": "", "cv": "", "ext": cm.FLOOR_EXT, "def": "floor1"})
    return d

def blank_fac ():
    return {"flr": 2, "fl": [CUR_FLR] * cm.FLR_MAX, "cfg": "", "cv": "", "ext": cm.FAC_EXT, "def": "facade1"}

def look_of (sty, tex_map):
    tex = cm.load_rgb(tex_map.get(sty["tex"], ""))
    ctex = cm.load_rgb(tex_map.get(sty.get("ctex", sty["tex"]), ""))
    stex = cm.load_rgb(tex_map.get(sty.get("stex", sty["tex"]), ""))
    itex = cm.load_rgb(tex_map.get(sty.get("itex", sty["tex"]), ""))
    return {
        "tone": cm.tone_of(tex, sty.get("lft", cm.LFT_DEF), sty.get("ctr", cm.CTR_DEF)),
        "rgb": sty["rgb"], "scl": sty["scl"], "tex": tex,
        "cton": cm.tone_of(ctex, sty.get("clft", cm.LFT_DEF), sty.get("cctr", cm.CTR_DEF)),
        "crgb": sty.get("crgb", sty["rgb"]), "cscl": sty.get("cscl", sty["scl"]),
        "ston": cm.tone_of(stex, sty.get("slft", cm.LFT_DEF), sty.get("sctr", cm.CTR_DEF)),
        "srgb": sty.get("srgb", SH_RGB), "sscl": sty.get("sscl", sty["scl"]),
        "iton": cm.tone_of(itex, sty.get("ilft", cm.LFT_DEF), sty.get("ictr", cm.CTR_DEF)),
        "irgb": sty.get("irgb", IN_RGB), "iscl": sty.get("iscl", sty["scl"]),
        "crn": float(sty.get("crn", cm.CRN_DEF)), "ctex": ctex, "stex": stex, "itex": itex,
        "win": 1 if int(sty.get("win", 0)) else 0, "bm": 1 if int(sty.get("bm", 0)) else 0,
        "ww": cm.clampi(sty.get("ww", WW_DEF), 2, 16), "mod": "prev"}

def hou_look (sty, tex_map):
    look = look_of(sty, tex_map)
    look["crn"] = 1.0
    look["mod"] = "hou"
    look["ww"] = 2
    look["sht"] = 1 if look["win"] else 0
    return look

def cel_look (sty, tex_map):
    look = hou_look(sty, tex_map)
    look["crn"] = 0.0
    look["bm"] = 0
    look["sht"] = 0
    look["mod"] = "cel"
    return look

def shut_lr (ww):
    a = float(ww) * 0.5
    return a, float(ww) - a

def beam_hit (u, mid, bw):
    return abs(u - mid) <= bw * 0.5

def add_win (wins, mid, ww):
    sl, sr = shut_lr(ww)
    w0 = mid - ww * 0.5
    wins.append((w0 - sl, w0, w0 + ww, w0 + ww + sr))

def prev_ww (look, span, ht):
    crn = min(look["crn"], max(1.0, span * 0.5))
    bay = (span - 2.0 * crn - (crn if look["bm"] else 0.0)) * 0.5
    t = (float(cm.clampi(look["ww"], 2, 16)) - 2.0) / 14.0
    ww = bay * (0.18 + 0.22 * t)
    return max(8.0, min(ww, bay * 0.42, ht * 0.70))

def prev_lay (look, span, ht):
    crn = min(look["crn"], max(1.0, span * 0.5))
    beams = [span * 0.5] if look["bm"] else []
    wins = []
    ww = prev_ww(look, span, ht)
    if look["win"]:
        add_win(wins, (crn + span * 0.5) * 0.5, ww)
        add_win(wins, (span * 0.5 + span - crn) * 0.5, ww)
    return crn, beams, wins

def hou_need (look):
    ww = float(look.get("ww", 2))
    if look["win"] and look.get("sht", 1):
        return 2.0 * ww + 2.0
    return ww + 2.0

def add_hou_win (wins, mid, look):
    ww = float(look.get("ww", 2))
    if look.get("sht", 1):
        sl = ww * 0.5
        wins.append((mid - ww, mid - ww + sl, mid + ww - sl, mid + ww))
        return
    wins.append((mid - ww * 0.5, mid - ww * 0.5, mid + ww * 0.5, mid + ww * 0.5))

def hou_lay (look, span):
    crn = 0.0 if look.get("mod") == "cel" else min(look["crn"], max(1.0, span * 0.5))
    need = hou_need(look)
    bw = crn
    inner = span - 2.0 * crn
    beams, wins = [], []
    if inner < need:
        return crn, beams, wins
    n = 0
    if look["bm"]:
        while (n + 1) * need + n * bw <= inner + 1e-6:
            n += 1
    else:
        while (n + 1) * need <= inner + 1e-6:
            n += 1
    if n <= 0:
        return crn, beams, wins
    used = n * need + ((n - 1) * bw if look["bm"] else 0.0)
    extra = max(0.0, inner - used)
    pad = extra / float(n + (0 if look["bm"] else 1))
    x = crn + (0.0 if look["bm"] else pad)
    for i in range(n):
        if look["win"]:
            add_hou_win(wins, x + pad * 0.5 + need * 0.5, look)
        x += pad + need
        if look["bm"] and i + 1 < n:
            beams.append(x + bw * 0.5)
            x += bw
    return crn, beams, wins

def lay_of (look, span, ht):
    if look.get("mod") in ("hou", "cel"):
        crn, beams, wins = hou_lay(look, span)
        if not look["win"]:
            wins = []
        return crn, beams, wins
    return prev_lay(look, span, ht)

def in_beam (u, crn, beams, span):
    if u <= crn or u >= span - crn:
        return True
    for mid in beams:
        if beam_hit(u, mid, crn):
            return True
    return False

def win_part (u, wins):
    for a, b, c, d in wins:
        if a <= u < d:
            if b <= u < c:
                return 2
            return 1
    return 0

def wall_col (look, u, v, span, sh, ht):
    crn, beams, wins = lay_of(look, span, ht)
    if in_beam(u, crn, beams, span):
        return cm.tint_at(look["cton"], u, v, look["cscl"], look["crgb"], sh)
    if look["win"] and wins:
        ww = float(look["ww"]) if look.get("mod") in ("hou", "cel") else prev_ww(look, span, ht)
        if look.get("mod") in ("hou", "cel"):
            wh = min(max(1.0, ht - 1.0), ww)
        else:
            wh = min(max(1.0, ht - 2.0), ht * 0.58)
        v0 = (ht - wh) * 0.5
        if v0 <= v < v0 + wh:
            part = win_part(u, wins)
            if part == 2:
                return cm.tint_at(look["iton"], u, v, look["iscl"], look["irgb"], sh)
            if part == 1:
                return cm.tint_at(look["ston"], u, v, look["sscl"], look["srgb"], sh)
    return cm.tint_at(look["tone"], u, v, look["scl"], look["rgb"], sh)

def paint_floor (sty, tex_map):
    look = look_of(sty, tex_map)
    img = np.zeros((cm.PREV_FH, cm.PREV_W, 3), np.uint8)
    img[:, :] = cm.BG_RGB
    span = float(cm.PREV_W)
    ht = float(cm.PREV_FH)
    for y in range(cm.PREV_FH):
        for x in range(cm.PREV_W):
            img[y, x] = wall_col(look, float(x) + 0.5, float(y) + 0.5, span, 1.0, ht)
    return img

def paint_fac (looks):
    n = max(1, len(looks))
    img = np.zeros((cm.PREV_FH * n, cm.PREV_W, 3), np.uint8)
    img[:, :] = cm.BG_RGB
    span = float(cm.PREV_W)
    ht = float(cm.PREV_FH)
    for i, look in enumerate(looks):
        y0 = (n - 1 - i) * cm.PREV_FH
        for y in range(cm.PREV_FH):
            for x in range(cm.PREV_W):
                img[y0 + y, x] = wall_col(look, float(x) + 0.5, float(y) + 0.5, span, 1.0, ht)
    return img

def cfg_of (sty):
    return {
        "tex": sty["tex"], "scl": cm.clampi(sty["scl"], 10, 200),
        "rgb": "%d,%d,%d" % tuple(int(c) for c in sty["rgb"]), "cat": sty["cat"],
        "lft": cm.clampi(sty.get("lft", cm.LFT_DEF), 0, 255), "ctr": cm.clampi(sty.get("ctr", cm.CTR_DEF), 0, 100),
        "ctex": sty["ctex"], "cscl": cm.clampi(sty["cscl"], 10, 200),
        "crgb": "%d,%d,%d" % tuple(int(c) for c in sty["crgb"]), "ccat": sty["ccat"],
        "clft": cm.clampi(sty.get("clft", cm.LFT_DEF), 0, 255), "cctr": cm.clampi(sty.get("cctr", cm.CTR_DEF), 0, 100),
        "stex": sty["stex"], "sscl": cm.clampi(sty["sscl"], 10, 200),
        "srgb": "%d,%d,%d" % tuple(int(c) for c in sty["srgb"]), "scat": sty["scat"],
        "slft": cm.clampi(sty.get("slft", cm.LFT_DEF), 0, 255), "sctr": cm.clampi(sty.get("sctr", cm.CTR_DEF), 0, 100),
        "itex": sty["itex"], "iscl": cm.clampi(sty["iscl"], 10, 200),
        "irgb": "%d,%d,%d" % tuple(int(c) for c in sty["irgb"]), "icat": sty["icat"],
        "ilft": cm.clampi(sty.get("ilft", cm.LFT_DEF), 0, 255), "ictr": cm.clampi(sty.get("ictr", cm.CTR_DEF), 0, 100),
        "crn": cm.clampi(sty["crn"], 1, 32), "win": 1 if int(sty["win"]) else 0,
        "bm": 1 if int(sty["bm"]) else 0, "ww": cm.clampi(sty["ww"], 2, 16)}

def fac_cfg (sty):
    d = {"flr": cm.clampi(sty["flr"], 1, cm.FLR_MAX)}
    for i in range(d["flr"]):
        d["fl" + str(i + 1)] = sty["fl"][i]
    return d

def apply_cfg (sty, d, tex_ok):
    if d.get("tex") in tex_ok:
        sty["tex"] = d["tex"]
    sty["scl"] = cm.clampi(d.get("scl", cm.SCL_DEF), 10, 200)
    sty["rgb"] = cm.parse_rgb(d.get("rgb", ""), sty["rgb"])
    cat = d.get("cat", "")
    sty["cat"] = cat if cat in cm.WALL_CAT else cm.cat_near(sty["rgb"], cm.WALL_CAT)
    sty["lft"] = cm.clampi(d.get("lft", cm.LFT_DEF), 0, 255)
    sty["ctr"] = cm.clampi(d.get("ctr", cm.CTR_DEF), 0, 100)
    if d.get("ctex") in tex_ok:
        sty["ctex"] = d["ctex"]
    else:
        sty["ctex"] = sty.get("ctex", sty["tex"])
    sty["cscl"] = cm.clampi(d.get("cscl", sty["scl"]), 10, 200)
    sty["crgb"] = cm.parse_rgb(d.get("crgb", ""), sty["rgb"])
    ccat = d.get("ccat", "")
    sty["ccat"] = ccat if ccat in cm.WALL_CAT else cm.cat_near(sty["crgb"], cm.WALL_CAT)
    sty["clft"] = cm.clampi(d.get("clft", cm.LFT_DEF), 0, 255)
    sty["cctr"] = cm.clampi(d.get("cctr", cm.CTR_DEF), 0, 100)
    if d.get("stex") in tex_ok:
        sty["stex"] = d["stex"]
    else:
        sty["stex"] = sty.get("stex", sty["tex"])
    sty["sscl"] = cm.clampi(d.get("sscl", sty["scl"]), 10, 200)
    sty["srgb"] = cm.parse_rgb(d.get("srgb", ""), sty.get("srgb", SH_RGB))
    scat = d.get("scat", "")
    sty["scat"] = scat if scat in cm.WALL_CAT else cm.cat_near(sty["srgb"], cm.WALL_CAT)
    sty["slft"] = cm.clampi(d.get("slft", cm.LFT_DEF), 0, 255)
    sty["sctr"] = cm.clampi(d.get("sctr", cm.CTR_DEF), 0, 100)
    if d.get("itex") in tex_ok:
        sty["itex"] = d["itex"]
    else:
        sty["itex"] = sty.get("itex", sty["tex"])
    sty["iscl"] = cm.clampi(d.get("iscl", sty["scl"]), 10, 200)
    sty["irgb"] = cm.parse_rgb(d.get("irgb", ""), sty.get("irgb", IN_RGB))
    icat = d.get("icat", "")
    sty["icat"] = icat if icat in cm.WALL_CAT else cm.cat_near(sty["irgb"], cm.WALL_CAT)
    sty["ilft"] = cm.clampi(d.get("ilft", cm.LFT_DEF), 0, 255)
    sty["ictr"] = cm.clampi(d.get("ictr", cm.CTR_DEF), 0, 100)
    sty["crn"] = cm.clampi(d.get("crn", cm.CRN_DEF), 1, 32)
    sty["win"] = 1 if int(d.get("win", 0) or 0) else 0
    sty["bm"] = 1 if int(d.get("bm", 0) or 0) else 0
    sty["ww"] = cm.clampi(d.get("ww", WW_DEF), 2, 16)

def apply_fac (sty, d, fl_ok):
    sty["flr"] = cm.clampi(d.get("flr", 1), 1, cm.FLR_MAX)
    for i in range(cm.FLR_MAX):
        name = d.get("fl" + str(i + 1), CUR_FLR)
        sty["fl"][i] = name if name in fl_ok else CUR_FLR

def load_sty (name, fallback, tex_map):
    path = cm.cfg_path(name, cm.FLOOR_EXT)
    sty = blank_sty(fallback["tex"])
    keys = (
        "tex", "scl", "rgb", "cat", "lft", "ctr", "ctex", "cscl", "crgb", "ccat", "clft", "cctr",
        "stex", "sscl", "srgb", "scat", "slft", "sctr", "itex", "iscl", "irgb", "icat", "ilft", "ictr",
        "crn", "win", "bm", "ww")
    for k in keys:
        sty[k] = fallback[k]
    if name and os.path.isfile(path):
        apply_cfg(sty, cm.read_cfg(path), tex_map)
    return sty

def load_fac (name, fallback, fl_ok):
    path = cm.cfg_path(name, cm.FAC_EXT)
    sty = blank_fac()
    sty["flr"] = fallback["flr"]
    sty["fl"] = list(fallback["fl"])
    if name and os.path.isfile(path):
        apply_fac(sty, cm.read_cfg(path), fl_ok)
    return sty

def main_look (sty):
    return {
        "tex": sty["tex"], "scl": sty["scl"], "rgb": sty["rgb"], "cat": sty["cat"],
        "lft": sty.get("lft", cm.LFT_DEF), "ctr": sty.get("ctr", cm.CTR_DEF)}

def crn_look (sty):
    return {
        "tex": sty["ctex"], "scl": sty["cscl"], "rgb": sty["crgb"], "cat": sty["ccat"],
        "lft": sty.get("clft", cm.LFT_DEF), "ctr": sty.get("cctr", cm.CTR_DEF)}

def sht_look (sty):
    return {
        "tex": sty["stex"], "scl": sty["sscl"], "rgb": sty["srgb"], "cat": sty["scat"],
        "lft": sty.get("slft", cm.LFT_DEF), "ctr": sty.get("sctr", cm.CTR_DEF)}

def inn_look (sty):
    return {
        "tex": sty["itex"], "scl": sty["iscl"], "rgb": sty["irgb"], "cat": sty["icat"],
        "lft": sty.get("ilft", cm.LFT_DEF), "ctr": sty.get("ictr", cm.CTR_DEF)}

#================================================================================================================================#
#=> - Class: FloorPane
#================================================================================================================================#

class FloorPane:
    def __init__ (self, view, tab, tex0):
        self.m_view = view
        self.m_tab = tab
        self.m_sty = blank_sty(tex0)
        self.m_crn = tk.IntVar(value=cm.CRN_DEF)
        self.m_ww = tk.IntVar(value=WW_DEF)
        self.m_win = tk.IntVar(value=0)
        self.m_bm = tk.IntVar(value=0)
        self.m_cv = tk.StringVar(value="")
        self.m_bsy = 0
        self.build()
        self.pull()

    def build (self):
        bar = tk.Frame(self.m_tab)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_view.add_scale(bar, "Corner px", self.m_crn, 1, 32, 120)
        self.m_view.add_scale(bar, "Window", self.m_ww, 2, 16, 120)
        tk.Checkbutton(bar, text="Windows", variable=self.m_win, command=self.on_ui).pack(side=tk.LEFT, padx=6)
        tk.Checkbutton(bar, text="Beams", variable=self.m_bm, command=self.on_ui).pack(side=tk.LEFT, padx=6)
        self.m_zl = self.m_view.add_zoom(bar)
        self.add_cfg(bar)
        body = tk.Frame(self.m_tab)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=2)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        self.add_look(left, "Main", "m_mchip", self.on_main, "Main look")
        self.add_look(left, "Corner", "m_cchip", self.on_crn, "Corner look")
        self.add_look(left, "Shutters", "m_schip", self.on_sht, "Shutter look")
        self.add_look(left, "Inside", "m_ichip", self.on_inn, "Inside look")
        can = tk.Canvas(body, width=cm.CAN_W, height=cm.CAN_H, bg="#1a1a1a", highlightthickness=0)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can = can

    def add_look (self, left, lab, chip, cmd, btn):
        tk.Label(left, text=lab).pack(side=tk.TOP, anchor=tk.W)
        w = tk.Label(left, text="      ", width=12, relief=tk.SUNKEN)
        w.pack(side=tk.TOP, pady=(2, 4))
        setattr(self, chip, w)
        tk.Button(left, text=btn, width=12, command=cmd).pack(side=tk.TOP, pady=(0, 8))

    def add_cfg (self, bar):
        tk.Label(bar, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        self.m_drop = ttk.Combobox(bar, textvariable=self.m_cv, values=cm.list_cfgs(cm.FLOOR_EXT), width=16, state="readonly")
        self.m_drop.pack(side=tk.LEFT, padx=2)
        self.m_drop.bind("<Button-1>", lambda _e: self.m_drop.config(values=cm.list_cfgs(cm.FLOOR_EXT)))
        self.m_drop.bind("<<ComboboxSelected>>", lambda _e: self.on_load())
        tk.Button(bar, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Delete", width=8, command=self.on_del).pack(side=tk.LEFT, padx=2)

    def push (self):
        self.m_sty["crn"] = cm.clampi(self.m_crn.get(), 1, 32)
        self.m_sty["ww"] = cm.clampi(self.m_ww.get(), 2, 16)
        self.m_sty["win"] = 1 if int(self.m_win.get()) else 0
        self.m_sty["bm"] = 1 if int(self.m_bm.get()) else 0

    def pull (self):
        self.m_bsy = 1
        self.m_crn.set(self.m_sty["crn"])
        self.m_ww.set(self.m_sty.get("ww", WW_DEF))
        self.m_win.set(1 if int(self.m_sty.get("win", 0)) else 0)
        self.m_bm.set(1 if int(self.m_sty.get("bm", 0)) else 0)
        self.m_mchip.config(bg=cm.hex_of(self.m_sty["rgb"]))
        self.m_cchip.config(bg=cm.hex_of(self.m_sty["crgb"]))
        self.m_schip.config(bg=cm.hex_of(self.m_sty["srgb"]))
        self.m_ichip.config(bg=cm.hex_of(self.m_sty["irgb"]))
        self.m_bsy = 0

    def on_ui (self):
        if self.m_bsy:
            return
        self.push()
        self.m_view.redraw()

    def ask (self, title, look):
        return pk.ask_look(
            self.m_view.m_root, title, cm.WALL_CAT, self.m_view.m_tl, self.m_view.m_tex, look)

    def on_main (self):
        self.push()
        got = self.ask("Main look", main_look(self.m_sty))
        if not got:
            return
        self.m_sty["tex"] = got["tex"]
        self.m_sty["scl"] = got["scl"]
        self.m_sty["rgb"] = got["rgb"]
        self.m_sty["cat"] = got["cat"]
        self.m_sty["lft"] = got["lft"]
        self.m_sty["ctr"] = got["ctr"]
        self.pull()
        self.m_view.redraw()

    def on_crn (self):
        self.push()
        got = self.ask("Corner look", crn_look(self.m_sty))
        if not got:
            return
        self.m_sty["ctex"] = got["tex"]
        self.m_sty["cscl"] = got["scl"]
        self.m_sty["crgb"] = got["rgb"]
        self.m_sty["ccat"] = got["cat"]
        self.m_sty["clft"] = got["lft"]
        self.m_sty["cctr"] = got["ctr"]
        self.pull()
        self.m_view.redraw()

    def on_sht (self):
        self.push()
        got = self.ask("Shutter look", sht_look(self.m_sty))
        if not got:
            return
        self.m_sty["stex"] = got["tex"]
        self.m_sty["sscl"] = got["scl"]
        self.m_sty["srgb"] = got["rgb"]
        self.m_sty["scat"] = got["cat"]
        self.m_sty["slft"] = got["lft"]
        self.m_sty["sctr"] = got["ctr"]
        self.pull()
        self.m_view.redraw()

    def on_inn (self):
        self.push()
        got = self.ask("Inside look", inn_look(self.m_sty))
        if not got:
            return
        self.m_sty["itex"] = got["tex"]
        self.m_sty["iscl"] = got["scl"]
        self.m_sty["irgb"] = got["rgb"]
        self.m_sty["icat"] = got["cat"]
        self.m_sty["ilft"] = got["lft"]
        self.m_sty["ictr"] = got["ctr"]
        self.pull()
        self.m_view.redraw()

    def on_save (self):
        self.push()
        name = cm.save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_sty["cfg"] or self.m_sty["def"],
            parent=self.m_view.m_root), cm.FLOOR_EXT)
        if not name:
            return
        cm.write_cfg(cm.cfg_path(name, cm.FLOOR_EXT), cfg_of(self.m_sty))
        self.m_sty["cfg"] = name
        self.m_cv.set(name)
        self.m_drop.config(values=cm.list_cfgs(cm.FLOOR_EXT))

    def on_load (self):
        name = cm.save_name(self.m_cv.get(), cm.FLOOR_EXT)
        path = cm.cfg_path(name, cm.FLOOR_EXT)
        if not name or not os.path.isfile(path):
            return
        apply_cfg(self.m_sty, cm.read_cfg(path), self.m_view.m_tex)
        self.m_sty["cfg"] = name
        self.pull()
        self.m_view.redraw()

    def on_del (self):
        name = cm.save_name(self.m_sty["cfg"] or self.m_cv.get(), cm.FLOOR_EXT)
        path = cm.cfg_path(name, cm.FLOOR_EXT)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete config %s?" % name, parent=self.m_view.m_root):
            return
        os.remove(path)
        if self.m_sty["cfg"] == name:
            self.m_sty["cfg"] = ""
        self.m_cv.set("")
        self.m_drop.config(values=cm.list_cfgs(cm.FLOOR_EXT))

    def preview (self):
        self.push()
        return paint_floor(self.m_sty, self.m_view.m_tex)

#================================================================================================================================#
#=> - Class: FacadePane
#================================================================================================================================#

class FacadePane:
    def __init__ (self, view, tab):
        self.m_view = view
        self.m_tab = tab
        self.m_sty = blank_fac()
        self.m_flr = tk.IntVar(value=2)
        self.m_cv = tk.StringVar(value="")
        self.m_fv = [tk.StringVar(value=CUR_FLR) for _i in range(cm.FLR_MAX)]
        self.m_row = []
        self.m_dd = []
        self.m_bsy = 0
        self.build()
        self.pull()

    def build (self):
        bar = tk.Frame(self.m_tab)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_view.add_scale(bar, "Floors", self.m_flr, 1, cm.FLR_MAX, 120)
        self.m_zl = self.m_view.add_zoom(bar)
        self.add_cfg(bar)
        body = tk.Frame(self.m_tab)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=2)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        opts = self.m_view.flr_opts()
        for i in range(cm.FLR_MAX):
            row = tk.Frame(left)
            tk.Label(row, text="Floor %d" % (i + 1), width=10, anchor=tk.W).pack(side=tk.LEFT)
            dd = ttk.Combobox(row, textvariable=self.m_fv[i], values=opts, width=18, state="readonly")
            dd.pack(side=tk.LEFT, padx=4)
            dd.bind("<Button-1>", lambda _e, d=dd: d.config(values=self.m_view.flr_opts()))
            dd.bind("<<ComboboxSelected>>", lambda _e: self.on_ui())
            self.m_row.append(row)
            self.m_dd.append(dd)
        can = tk.Canvas(body, width=cm.CAN_W, height=cm.CAN_H, bg="#1a1a1a", highlightthickness=0)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can = can

    def add_cfg (self, bar):
        tk.Label(bar, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        self.m_drop = ttk.Combobox(bar, textvariable=self.m_cv, values=cm.list_cfgs(cm.FAC_EXT), width=16, state="readonly")
        self.m_drop.pack(side=tk.LEFT, padx=2)
        self.m_drop.bind("<Button-1>", lambda _e: self.m_drop.config(values=cm.list_cfgs(cm.FAC_EXT)))
        self.m_drop.bind("<<ComboboxSelected>>", lambda _e: self.on_load())
        tk.Button(bar, text="Save as", width=8, command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Delete", width=8, command=self.on_del).pack(side=tk.LEFT, padx=2)

    def show_rows (self):
        n = cm.clampi(self.m_sty["flr"], 1, cm.FLR_MAX)
        opts = self.m_view.flr_opts()
        for i, row in enumerate(self.m_row):
            self.m_dd[i].config(values=opts)
            if i < n:
                row.pack(side=tk.TOP, fill=tk.X, pady=3)
            else:
                row.pack_forget()

    def push (self):
        self.m_sty["flr"] = cm.clampi(self.m_flr.get(), 1, cm.FLR_MAX)
        opts = self.m_view.flr_opts()
        for i in range(cm.FLR_MAX):
            name = self.m_fv[i].get()
            self.m_sty["fl"][i] = name if name in opts else CUR_FLR

    def pull (self):
        self.m_bsy = 1
        self.m_flr.set(self.m_sty["flr"])
        opts = self.m_view.flr_opts()
        for i in range(cm.FLR_MAX):
            name = self.m_sty["fl"][i]
            self.m_fv[i].set(name if name in opts else CUR_FLR)
        self.m_bsy = 0
        self.show_rows()

    def on_ui (self):
        if self.m_bsy:
            return
        self.push()
        self.pull()
        self.m_view.redraw()

    def on_save (self):
        self.push()
        name = cm.save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_sty["cfg"] or self.m_sty["def"],
            parent=self.m_view.m_root), cm.FAC_EXT)
        if not name:
            return
        cm.write_cfg(cm.cfg_path(name, cm.FAC_EXT), fac_cfg(self.m_sty))
        self.m_sty["cfg"] = name
        self.m_cv.set(name)
        self.m_drop.config(values=cm.list_cfgs(cm.FAC_EXT))

    def on_load (self):
        name = cm.save_name(self.m_cv.get(), cm.FAC_EXT)
        path = cm.cfg_path(name, cm.FAC_EXT)
        if not name or not os.path.isfile(path):
            return
        apply_fac(self.m_sty, cm.read_cfg(path), self.m_view.flr_opts())
        self.m_sty["cfg"] = name
        self.pull()
        self.m_view.redraw()

    def on_del (self):
        name = cm.save_name(self.m_sty["cfg"] or self.m_cv.get(), cm.FAC_EXT)
        path = cm.cfg_path(name, cm.FAC_EXT)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete config %s?" % name, parent=self.m_view.m_root):
            return
        os.remove(path)
        if self.m_sty["cfg"] == name:
            self.m_sty["cfg"] = ""
        self.m_cv.set("")
        self.m_drop.config(values=cm.list_cfgs(cm.FAC_EXT))

    def preview (self):
        self.push()
        self.show_rows()
        looks = []
        for i in range(self.m_sty["flr"]):
            sty = self.m_view.flr_sty(self.m_sty["fl"][i])
            looks.append(look_of(sty, self.m_view.m_tex))
        return paint_fac(looks)

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
