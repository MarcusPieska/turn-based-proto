#================================================================================================================================#
#=> - Tree placements on height-sheet cells: hill and mountain each have a density line, and hills scale the tree count -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import random
import time
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import numpy as np
from PIL import Image, ImageTk

from container_view import BG, CW, N_SUPER, unit_xy, blit, mask_of
from lift_view import cell_origin
from mix_view_hill import CAN_W, CAN_H
from header import OUT_ROOT
from common import ensure_dir, mate_mask_name
from mix_view_mtn import MtnMix, SIZES, list_saves, dt_opt, LIP_KEEP, hill_dir, mtn_dir
from tile_map import span as pspan
from tile_map.lift import head, scale
from tile_map.detail import span, span_draw, luts
from mtn_pop.opts import TX, TXA, FD, fl_pts, save_name, names_in, put_json, get_json
from curve_win import CurveWin
import tree_curve as tree_lib
import tree_lift as tl

LIFT_TXT = ("No trees", "Lift py", "Lift c", "Lift xy")
XY_B = 3
N_TM = 7
LIST_B = 6
SHD_B = 6
BAKE_B = 32

_CWD = os.getcwd()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen_decal"))
from tool_forrest_pattern_gen import PineTreeMaker
os.chdir(_CWD)

#================================================================================================================================#
#=> - Settings -
#================================================================================================================================#

K_HILL = 0
K_MTN = 1
K_BOTH = 2
KIND_TXT = ("Hill", "Mountain", "Both")
N_CELL = N_SUPER * N_SUPER
MATE_TXT = "NESW"
T_MAX = 60
T_DEF = 8
PAD = 16
N_PINE = 16
P_SEED = 3100
EMPTY = (26, 26, 26)
HIST = "#9a9a9a"
PLUS = (255, 0, 255)
N_REP = 20
N_TREE = 5
CFG_EXT = ".mtntreecfg"
SHEET_EXT = ".mtntreesheet"
SHEETS = ("s1", "s2", "s4", "s2s1", "s4s2", "s4s1", "s4s1d")
GSIZE = {"s1": 1, "s2": 2, "s4": 4, "s2s1": 2, "s4s2": 4, "s4s1": 4, "s4s1d": 4}
EXOTIC = ("s2s1", "s4s2", "s4s1", "s4s1d")

def list_cfgs ():
    return names_in(tree_lib.TREE_DIR, CFG_EXT)

def cfg_path (name):
    return os.path.join(tree_lib.TREE_DIR, name + CFG_EXT)

def sheet_path (name):
    return os.path.join(tree_lib.TREE_DIR, name + SHEET_EXT)

def tree_sheet_dir (name, kind, sheet):
    return os.path.join(OUT_ROOT, "sprite_trees", name, kind, sheet)

def read_cfg (path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" in line:
                k, v = line.split("==", 1)
                d[k] = v
    return d

def read_inv (path):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line[0] == "#":
                continue
            a, b, _rest = line.split(" : ", 2)
            xs, ys = [int(t) for t in a.strip("()").split(",")]
            xm, ym = [int(t) for t in b.strip("()").split(",")]
            out.append((xs, ys, xm, ym))
    return out

def mag (a):
    return (a[:, :, 0] == 255) & (a[:, :, 1] == 0) & (a[:, :, 2] == 255)

def ramp (d, lo, hi):
    return np.clip((d - lo) / float(hi - lo), 0.0, 1.0) if hi > lo else (d > lo).astype(np.float64)

def subs (allow):
    return [m for m in range(16) if not (m & ~allow)]

def mates (m):
    s = "".join(MATE_TXT[d] for d in range(4) if m & (1 << d))
    return s if s else "none"

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class TreeView(MtnMix):
    def __init__ (self):
        self.m_g = 1
        self.m_k = 0
        self.m_mi = -1
        self.m_kd = K_BOTH
        self.m_sd = 0
        self.m_ln = tree_lib.get_active()
        self.m_lp = tree_lib.load_line(self.m_ln)
        self.m_hn = tree_lib.hill.get_active()
        self.m_hp = tree_lib.hill.load_line(self.m_hn)
        self.m_cwin = None
        self.m_cw_h = False
        self.m_cimg = None
        self.m_bins = (None, None)
        self.m_gnd = {}
        self.m_sp = {}
        self.m_nt = 0
        self.m_nv = 0
        self.m_pb = None
        self.m_bt = []
        self.m_lf = 1
        self.m_pk = None
        self.m_sl = None
        self.m_hl = None
        self.m_tp = 0.0
        self.m_opt = []
        self.m_xo = []
        self.m_fc = None
        self.m_fx = None
        self.m_mk = None
        self.m_sh = None
        self.m_mb = (None, 0.0)
        self.m_xy = (None, 0.0)
        self.m_sw = None
        self.m_st = None
        self.m_bx = None
        MtnMix.__init__(self)
        self.m_root.title("Trees")

    def _build (self):
        top = tk.Frame(self.m_root)
        top.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(4, 1))
        bot = tk.Frame(self.m_root)
        bot.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(1, 4))
        tk.Button(top, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(top, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_lz = tk.Label(top, text="x1", width=4)
        self.m_lz.pack(side=tk.LEFT, padx=4)
        self.m_bg = tk.Button(top, text="s1", width=6, command=self.on_size)
        self.m_bg.pack(side=tk.LEFT, padx=(8, 2))
        self.m_bk = tk.Button(top, text="Cell 1/16", width=10, command=self.on_cell)
        self.m_bk.pack(side=tk.LEFT, padx=2)
        self.m_bm = tk.Button(top, text="Mates", width=14, command=self.on_mates)
        self.m_bm.pack(side=tk.LEFT, padx=2)
        self.m_bkd = tk.Button(top, text=KIND_TXT[self.m_kd], width=10, command=self.on_kind)
        self.m_bkd.pack(side=tk.LEFT, padx=2)
        self.m_badd = tk.Checkbutton(top, text="Add", variable=self.m_add, command=self.on_add)
        self.m_badd.pack(side=tk.LEFT, padx=4)
        self.m_flat = tk.IntVar(value=0)
        tk.Checkbutton(top, text="Flat", variable=self.m_flat, command=self.on_flat).pack(side=tk.LEFT, padx=4)
        self.m_ho = tk.IntVar(value=0)
        tk.Checkbutton(top, text="Holes", variable=self.m_ho, command=self.on_flat).pack(side=tk.LEFT, padx=4)
        tk.Button(top, text="Density line", width=12, command=self.on_line).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(top, text="Texture", width=8, command=self.m_pops["tex"].open).pack(side=tk.LEFT, padx=2)
        tk.Button(top, text="Reroll", width=8, command=self.on_roll).pack(side=tk.LEFT, padx=2)
        self.m_lf_v = tk.StringVar(value=LIFT_TXT[self.m_lf])
        self.m_lf_dd = ttk.Combobox(top, textvariable=self.m_lf_v, values=LIFT_TXT, width=9, state="readonly")
        self.m_lf_dd.pack(side=tk.LEFT, padx=2)
        self.m_lf_dd.bind("<<ComboboxSelected>>", self.on_lift)
        self.m_fc = tk.Frame(top)
        self.m_fc.pack(side=tk.LEFT)
        for txt in ("Bake", "List", "Skip", "Pass"):
            v = tk.IntVar(value=0)
            tk.Checkbutton(self.m_fc, text=txt, variable=v, command=self.on_flat).pack(side=tk.LEFT, padx=1)
            self.m_opt.append(v)
        self.m_cu = tk.IntVar(value=0)
        tk.Checkbutton(self.m_fc, text="Cull", variable=self.m_cu, command=self.on_flat).pack(side=tk.LEFT, padx=1)
        self.m_fx = tk.Frame(top)
        for txt in ("Cull", "Holes", "CCull", "Vis", "Mark"):
            v = tk.IntVar(value=0)
            tk.Checkbutton(self.m_fx, text=txt, variable=v, command=self.on_flat).pack(side=tk.LEFT, padx=1)
            self.m_xo.append(v)
        self.m_fc.pack_forget()
        self.m_sh = tk.IntVar(value=1)
        self.m_bs = tk.Checkbutton(top, text="Shadows", variable=self.m_sh, command=self.on_sh)
        self.m_bs.pack(side=tk.LEFT, padx=1)
        tk.Button(top, text="Sheet", width=7, command=self.on_sheet).pack(side=tk.LEFT, padx=2)
        self.m_cnt = tk.IntVar(value=T_DEF)
        tk.Scale(
            bot, from_=0, to=T_MAX, orient=tk.HORIZONTAL, length=240, variable=self.m_cnt,
            label="Trees per tile cell", command=lambda _v: self.redraw(False)).pack(
            side=tk.LEFT, padx=4)
        self.m_hf = tk.DoubleVar(value=1.0)
        tk.Scale(
            bot, from_=0.0, to=4.0, resolution=0.1, orient=tk.HORIZONTAL, length=180, variable=self.m_hf,
            label="Hill tree factor", command=lambda _v: self.redraw(False)).pack(
            side=tk.LEFT, padx=4)
        self.m_l = tk.Label(bot, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bot, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        self.m_save_v = tk.StringVar(value="")
        self.m_save_dd = ttk.Combobox(
            bot, textvariable=self.m_save_v, values=list_saves(), width=16, state="readonly")
        self.m_save_dd.pack(side=tk.RIGHT, padx=2)
        self.m_save_dd.bind("<Button-1>", lambda _e: self._fill_saves())
        self.m_save_dd.bind("<<ComboboxSelected>>", self.on_load)
        tk.Label(bot, text="Mix:").pack(side=tk.RIGHT)
        tk.Button(bot, text="Save", width=6, command=self.on_save_cfg).pack(side=tk.RIGHT, padx=(8, 2))
        self.m_cfg_v = tk.StringVar(value="")
        self.m_cfg_dd = ttk.Combobox(bot, textvariable=self.m_cfg_v, values=list_cfgs(), width=14, state="readonly")
        self.m_cfg_dd.pack(side=tk.RIGHT, padx=2)
        self.m_cfg_dd.bind("<Button-1>", lambda _e: self.m_cfg_dd.config(values=list_cfgs()))
        self.m_cfg_dd.bind("<<ComboboxSelected>>", self.on_load_cfg)
        tk.Label(bot, text="Trees:").pack(side=tk.RIGHT)
        self.m_btiles = tk.Button(self.m_root)
        self.m_bbrush = tk.Button(self.m_root)
        self.m_bskip = tk.Button(self.m_root)
        self.m_bshow = tk.Button(self.m_root)
        self.m_btile = tk.Button(self.m_root)
        side = tk.Frame(self.m_root)
        side.pack(side=tk.RIGHT, fill=tk.Y, padx=(2, 6), pady=4)
        self.m_tm = []
        for _ in range(N_TM):
            lb = tk.Label(side, text="", anchor=tk.W, width=26)
            lb.pack(side=tk.TOP, anchor=tk.W)
            self.m_tm.append(lb)
        self.m_can = tk.Canvas(
            self.m_root, width=CAN_W, height=CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)

    def on_release (self, ev):
        self.m_drag = False

    def on_size (self):
        self.m_g = SIZES[(SIZES.index(self.m_g) + 1) % len(SIZES)]
        self.m_bg.config(text="s%d" % self.m_g)
        self.m_mi = -1
        self.redraw(True)

    def on_cell (self):
        self.m_k = (self.m_k + 1) % N_CELL
        self.m_mi = -1
        self.redraw(True)

    def on_mates (self):
        n = len(subs(self.allow()))
        self.m_mi = (self.m_mi % n + 1) % n
        self.redraw(False)

    def on_kind (self):
        self.m_kd = (self.m_kd + 1) % len(KIND_TXT)
        self.m_bkd.config(text=KIND_TXT[self.m_kd])
        if self.m_cwin is not None and self.m_cwin.alive():
            self.m_cwin.m_win.destroy()
            self.m_cwin = None
        self.redraw(True)

    def on_flat (self):
        self.redraw(True)

    def on_sh (self):
        self.m_pk = None
        self.m_hl = None
        self.m_mb = (None, (0.0, 0.0))
        self.redraw(False)

    def on_roll (self):
        self.m_sd += 1
        self.redraw(False)

    def on_lift (self, _ev=None):
        self.m_lf = LIFT_TXT.index(self.m_lf_v.get())
        self.m_fc.pack_forget()
        self.m_fx.pack_forget()
        if self.m_lf == 2:
            self.m_fc.pack(side=tk.LEFT, before=self.m_bs)
        elif self.m_lf == 3:
            self.m_fx.pack(side=tk.LEFT, before=self.m_bs)
        self.redraw(False)

    def show_tm (self, rows):
        for i, lb in enumerate(self.m_tm):
            lb.config(text=rows[i] if i < len(rows) else "")

    def note (self, s, last=False):
        if self.m_st is None:
            return
        self.m_st.config(state=tk.NORMAL)
        if last:
            self.m_st.delete("end-2l", "end-1c")
        self.m_st.insert(tk.END, s + "\n")
        self.m_st.see(tk.END)
        self.m_st.config(state=tk.DISABLED)
        self.m_sw.update()

    def on_shut (self):
        if self.m_sw is not None:
            self.m_sw.destroy()
        self.m_sw = None
        self.m_st = None
        self.m_bx = None

    def bake_sheets (self, name):
        kd, g, k0 = self.m_kd, self.m_g, self.m_k
        sl, hl = self.spr(), tl.shd_list(self.bank())
        kept = placed = 0
        add = int(self.m_add.get())
        pd = os.path.join(OUT_ROOT, "sprite_trees", name, "pine")
        ensure_dir(pd)
        self.note("pines")
        for i, (d, s) in enumerate(self.bank()):
            Image.fromarray(np.clip(np.rint(d), 0, 255).astype(np.uint8), "RGBA").save(os.path.join(pd, "%02d.png" % i))
            if s is not None:
                Image.fromarray(np.clip(np.rint(s), 0, 255).astype(np.uint8), "RGBA").save(os.path.join(pd, "%02ds.png" % i))
        try:
            for kind, tag in ((K_HILL, "hill"), (K_BOTH, "both")):
                self.m_kd = kind
                for sheet in SHEETS:
                    self.m_g = GSIZE[sheet]
                    self.clear()
                    hcfg = read_cfg(os.path.join(hill_dir(sheet), "sheet.cfg"))
                    n, rows, cols = int(hcfg["n"]), int(hcfg["n_rows"]), int(hcfg["n_cols"])
                    cw, ch = int(hcfg["cell_w"]), int(hcfg["cell_h"])
                    leaf = "sheet_add.png" if add and sheet in EXOTIC else "sheet.png"
                    himg = np.asarray(Image.open(os.path.join(hill_dir(sheet), leaf)).convert("RGBA"))
                    mimg = np.asarray(Image.open(os.path.join(mtn_dir(sheet), "sheet.png")).convert("RGBA"))
                    inv = read_inv(os.path.join(hill_dir(sheet), "sheet.inv"))
                    hlift, mlift, _use, mode = self.lifts()
                    img = np.empty((rows * ch, cols * cw, 4), np.uint8)
                    img[:, :] = (255, 0, 255, 255)
                    roots = {}
                    ncell = len(inv)
                    self.note("%s  %s  %d cells" % (tag, sheet, ncell))
                    done = 0
                    for xs, ys, xm, ym in inv:
                        hc = himg[ys * ch:(ys + 1) * ch, xs * cw:(xs + 1) * cw]
                        mc = mimg[ys * ch:(ys + 1) * ch, xs * cw:(xs + 1) * cw]
                        hm, mm = mag(hc), mag(mc)
                        a = np.where(hm, 0.0, hc[:, :, 0] / 255.0 * hlift)
                        b = np.where(mm, 0.0, mc[:, :, 0] / 255.0 * mlift)
                        if kind == K_HILL:
                            zz = np.where(hm, -1.0, a)
                        else:
                            zz = np.where(hm & mm, -1.0, a + b if mode == 0 else np.maximum(a, b))
                        cx, cy = unit_xy(ym, xm)
                        x0, y0 = cx - CW // 2, cy - ch // 2
                        trees = self.plant_at(zz, x0, y0, (sheet, ys, xs))
                        cell = np.empty((ch, cw, 4), np.uint8)
                        nkeep = tl.sheet(cell, zz, x0, y0, trees, sl, hl, 1)
                        kept += nkeep
                        placed += len(trees)
                        img[ys * ch:(ys + 1) * ch, xs * cw:(xs + 1) * cw] = cell
                        rec = []
                        for gx, gy, _h, v in trees:
                            px, py = gx - x0, gy - y0
                            if 0 <= px < cw and 0 <= py < ch and int(cell[py, px, 0]) == 0:
                                rec.append((px, py, v))
                        roots[(ys, xs)] = rec
                        done += 1
                        self.note("%s  %s  %d/%d  roots %d of %d" % (tag, sheet, done, ncell, kept, placed), done > 1)
                    d = tree_sheet_dir(name, tag, sheet)
                    ensure_dir(d)
                    Image.fromarray(img, "RGBA").save(os.path.join(d, "sheet.png"))
                    with open(os.path.join(d, "sheet.cfg"), "w", encoding="utf-8") as f:
                        f.write("kind==%s\n" % tag)
                        f.write("src==%s\n" % sheet)
                        f.write("gsize==%d\n" % self.m_g)
                        f.write("n==%d\n" % n)
                        f.write("n_rows==%d\n" % rows)
                        f.write("n_cols==%d\n" % cols)
                        f.write("cell_w==%d\n" % cw)
                        f.write("cell_h==%d\n" % ch)
                        f.write("sheet_w==%d\n" % img.shape[1])
                        f.write("sheet_h==%d\n" % img.shape[0])
                        f.write("row_order==r*n+c\n")
                        f.write("col_order==height_sheet\n")
                        f.write("cull==1\n")
                        f.write("mix==%s\n" % (self.m_save_v.get() or "ex-02-add"))
                        f.write("cnt==%d\n" % int(self.m_cnt.get()))
                        f.write("hfac==%.1f\n" % float(self.m_hf.get()))
                        f.write("seed==%d\n" % self.m_sd)
                        f.write("line==%s\n" % (self.m_hn if kind == K_HILL else self.m_ln))
                        f.write("add==%d\n" % add)
                    with open(os.path.join(d, "sheet.inv"), "w", encoding="utf-8") as f:
                        f.write("# (xs, ys) : (xm, ym) : NSEW : exotic\n")
                        with open(os.path.join(hill_dir(sheet), "sheet.inv"), encoding="utf-8") as src:
                            for line in src:
                                if line[:1] != "#":
                                    f.write(line)
                    with open(os.path.join(d, "roots.bin"), "wb") as f:
                        f.write(b"TRRT" + np.array([rows, cols], "<u2").tobytes())
                        for row in range(rows):
                            for col in range(cols):
                                rec = roots.get((row, col), [])
                                f.write(np.array([len(rec)], "<u2").tobytes())
                                for px, py, v in rec:
                                    f.write(np.array([px, py], "<u2").tobytes() + np.array([v], np.uint8).tobytes())
            return kept, placed
        finally:
            self.m_kd, self.m_g, self.m_k = kd, g, k0
            self.clear()

    def on_sheet (self):
        if self.m_pack is None or self.m_sheets is None or self.m_tone is None or self.m_peaks is None:
            return
        name = save_name(simpledialog.askstring(
            "Tree sheet", "Name:", initialvalue=self.m_cfg_v.get() or "trees", parent=self.m_root), CFG_EXT)
        if not name:
            return
        self.on_shut()
        self.m_sw = tk.Toplevel(self.m_root)
        self.m_sw.title("Tree sheet")
        self.m_sw.transient(self.m_root)
        self.m_sw.protocol("WM_DELETE_WINDOW", lambda: None)
        self.m_st = tk.Text(
            self.m_sw, width=52, height=18, bg="#222222", fg="#dddddd", font=("Courier", 10), relief=tk.SUNKEN)
        self.m_st.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.m_st.config(state=tk.DISABLED)
        self.m_bx = tk.Button(self.m_sw, text="Close", command=self.on_shut, state=tk.DISABLED)
        self.m_bx.pack(side=tk.BOTTOM, pady=(0, 6))
        self.note("sheet %s" % name)
        try:
            kept, placed = self.bake_sheets(name)
            self.note("done  roots %d of %d" % (kept, placed))
            self.m_l.config(text="sheet %s  roots %d of %d" % (name, kept, placed))
            self.redraw(False)
        except Exception as ex:
            self.note(str(ex))
            messagebox.showerror("Tree sheet", str(ex), parent=self.m_root)
        if self.m_sw is not None:
            self.m_sw.protocol("WM_DELETE_WINDOW", self.on_shut)
            self.m_bx.config(state=tk.NORMAL)

    def on_line (self):
        hill = self.m_kd == K_HILL
        if self.m_cwin is not None and self.m_cwin.alive():
            if self.m_cw_h == hill:
                self.m_cwin.m_win.lift()
                return
            self.m_cwin.m_win.destroy()
        self.m_cw_h = hill
        store = tree_lib.hill if hill else tree_lib
        name = self.m_hn if hill else self.m_ln
        self.m_cwin = CurveWin(
            self, name, self.on_line_done, store=store, paint=self.paint_bg, edit=self.on_line_edit)

    def on_line_done (self, name):
        if self.m_cw_h:
            self.m_hn = name
            self.m_hp = tree_lib.hill.load_line(name)
        else:
            self.m_ln = name
            self.m_lp = tree_lib.load_line(name)
        self.redraw(False)

    def on_line_edit (self, pts):
        if self.m_cw_h:
            self.m_hp = pts
        else:
            self.m_lp = pts
        self.redraw(False)

    def line_pts (self):
        return self.m_hp if self.m_kd == K_HILL else self.m_lp

    def line_name (self):
        return self.m_hn if self.m_kd == K_HILL else self.m_ln

    def tree_n (self):
        n = int(self.m_cnt.get())
        if self.m_kd == K_HILL:
            n = int(round(n * float(self.m_hf.get())))
        return n

    def state (self):
        cells = []
        for k in range(N_CELL):
            nb = self.allow(k)
            cells.append({"nb": nb, "trees": [[gx, gy, round(h, 3), v] for gx, gy, h, v in self.plant(k, nb)]})
        return {
            "mix": self.m_save_v.get(), "g": self.m_g, "kind": self.m_kd, "add": int(self.m_add.get()),
            "cnt": int(self.m_cnt.get()), "hfac": float(self.m_hf.get()), "seed": self.m_sd, "line": self.m_ln,
            "pts": [[float(x), float(y)] for x, y in self.m_lp],
            "hline": self.m_hn, "hpts": [[float(x), float(y)] for x, y in self.m_hp],
            "b0": TX["b0"], "b1": TX["b1"],
            "s0": TX["s0"], "s1": TX["s1"], "cells": cells}

    def on_save_cfg (self):
        if self.m_pack is None or self.m_sheets is None or self.m_tone is None or self.m_peaks is None:
            return
        name = save_name(simpledialog.askstring(
            "Save trees", "Name:", initialvalue=self.m_cfg_v.get(), parent=self.m_root), CFG_EXT)
        if not name:
            return
        try:
            put_json(cfg_path(name), self.state())
            self.m_cfg_v.set(name)
            self.m_cfg_dd.config(values=list_cfgs())
        except Exception as ex:
            messagebox.showerror("Save trees", str(ex), parent=self.m_root)

    def on_load_cfg (self, _ev=None):
        name = save_name(self.m_cfg_v.get(), CFG_EXT)
        if not name:
            return
        try:
            d = get_json(cfg_path(name))
            if d.get("mix") and d["mix"] != self.m_save_v.get():
                self.m_save_v.set(d["mix"])
                self.on_load()
            self.m_g = int(d["g"]) if int(d["g"]) in SIZES else self.m_g
            self.m_bg.config(text="s%d" % self.m_g)
            self.m_kd = int(d["kind"]) % len(KIND_TXT)
            self.m_bkd.config(text=KIND_TXT[self.m_kd])
            self.m_add.set(1 if int(d["add"]) else 0)
            self.m_badd.config(text="Add" if self.m_add.get() else "Max")
            self.m_cnt.set(int(d["cnt"]))
            if "hfac" in d:
                self.m_hf.set(float(d["hfac"]))
            self.m_sd = int(d["seed"])
            self.m_ln = str(d["line"])
            self.m_lp = tree_lib.clamp_pts([(float(x), float(y)) for x, y in d["pts"]])
            if "hline" in d and "hpts" in d:
                self.m_hn = str(d["hline"])
                self.m_hp = tree_lib.clamp_pts([(float(x), float(y)) for x, y in d["hpts"]])
            self.m_k, self.m_mi = 0, -1
            now = self.state()["cells"]
            bad = sum(1 for k, c in enumerate(d["cells"]) if c["trees"] != now[k]["trees"])
            if bad:
                messagebox.showerror("Load trees", "%d cells differ from the saved placements" % bad, parent=self.m_root)
            self.redraw(True)
        except Exception as ex:
            messagebox.showerror("Load trees", str(ex), parent=self.m_root)

    def clear (self):
        MtnMix.clear(self)
        self.m_sp = {}
        self.m_gnd = {}
        self.m_bins = (None, None)
        self.m_pk = None
        self.m_sl = None
        self.m_hl = None
        self.m_mb = (None, (0.0, 0.0))
        self.m_xy = (None, 0.0)

    def xy_mb (self):
        key = (self.m_save_v.get(), self.m_kd, int(self.m_add.get()), self.tree_n(), self.m_sd,
            tuple(map(tuple, self.line_pts())), TX["b0"], TX["b1"], TX["s0"], TX["s1"])
        if self.m_xy[0] == key:
            return self.m_xy[1]
        g0, k0, tot = self.m_g, self.m_k, 0
        for g in SIZES:
            self.m_g = g
            for k in range(N_CELL):
                for nb in subs(self.allow(k)):
                    tot += len(self.plant(k, nb))
        self.m_g, self.m_k = g0, k0
        self.m_xy = (key, tot * XY_B / 1e6)
        return self.m_xy[1]

    def list_mb (self):
        key = (self.m_save_v.get(), self.m_kd, int(self.m_add.get()), self.tree_n(), self.m_sd,
            tuple(map(tuple, self.line_pts())), TX["b0"], TX["b1"], TX["s0"], TX["s1"], int(self.m_sh.get()))
        if self.m_mb[0] == key:
            return self.m_mb[1]
        pb, g0, k0 = self.bank_use(), self.m_g, self.m_k
        tot, rec = 0, 0
        for g in SIZES:
            self.m_g = g
            for k in range(N_CELL):
                for nb in subs(self.allow(k)):
                    zz, _t, x0, y0, _s = self.ground(k, nb)
                    s, ww = self.sky(zz, y0), zz.shape[1]
                    for gx, gy, h, var in self.plant(k, nb):
                        d, sd = pb[var]
                        by = gy - int(round(h))
                        vis = 0
                        parts = [(d, gx - d.shape[1] // 2, by - d.shape[0] + 1, LIST_B)]
                        if sd is not None:
                            parts.append((sd, gx + 1 - sd.shape[1] // 2, by - sd.shape[0] // 2, SHD_B))
                        for img, ox, oy, nb_ in parts:
                            ys, xs = np.nonzero(img[:, :, 3] > 0)
                            wx, wy = ox + xs, oy + ys
                            c, r = wx - x0, gy - y0
                            cc = np.clip(c, 0, ww - 1)
                            lim = np.where(cc < gx - x0, s[r, cc], s[r + 1, cc])
                            n = int((((c < 0) | (c >= ww)) | (wy < lim)).sum())
                            tot += nb_ * n
                            if img is d:
                                vis = n
                        rec += BAKE_B if vis else 0
        self.m_g, self.m_k = g0, k0
        self.m_mb = (key, (tot / 1e6, rec / 1e6))
        return self.m_mb[1]

    def allow (self, k=None):
        k = self.m_k if k is None else k
        return int(self.m_pack[self.m_g][7][k // N_SUPER][k % N_SUPER]) & 15

    def mate (self):
        s = subs(self.allow())
        return s[self.m_mi % len(s)]

    def tiles (self, k, nb):
        g = self.m_g
        sr, sc, al, n = k // N_SUPER, k % N_SUPER, self.allow(k), N_SUPER * g
        out = []
        for dr in range(g):
            for dc in range(g):
                r, c = sr * g + dr, sc * g + dc
                out.append((r, c, r * n + c, mask_of(g, dr, dc, al, nb)))
        return out

    def lifts (self):
        g = self.m_g
        hl, ml = self.m_sheets["s%d" % g][1], self.m_pack[g][2]
        mode = 0 if self.m_add.get() else 1
        if self.m_kd == K_HILL:
            return hl, ml, hl, mode
        if self.m_kd == K_MTN:
            return hl, ml, ml, mode
        return hl, ml, scale(hl, ml, mode), mode

    def hmax (self):
        hill, add, mx = self.m_peaks
        if self.m_kd == K_HILL:
            return max(hill, 1e-6)
        return max(add if self.m_add.get() else mx, 1e-6)

    def ground (self, k, nb):
        key = (self.m_g, k, nb, self.m_kd, int(self.m_add.get()), TX["b0"], TX["b1"], TX["s0"], TX["s1"])
        got = self.m_gnd.get(key)
        if got is not None:
            return got
        g = self.m_g
        sheet, ch = self.m_pack[g][0], self.m_pack[g][1]
        himg = self.m_sheets["s%d" % g][0]
        hl, ml, _use, mode = self.lifts()
        ts = self.tiles(k, nb)
        cs = [unit_xy(r, c) for r, c, _row, _col in ts]
        x0 = min(cx for cx, _cy in cs) - CW // 2
        y0 = min(cy for _cx, cy in cs) - ch // 2
        w = max(cx for cx, _cy in cs) - CW // 2 + CW - x0
        h = max(cy for _cx, cy in cs) - ch // 2 + ch - y0
        zz = np.full((h, w), -1.0)
        tt = np.zeros((h, w))
        ss = np.zeros((h, w))
        for (r, c, row, col), (cx, cy) in zip(ts, cs):
            hc = himg[row * ch:(row + 1) * ch, col * CW:(col + 1) * CW]
            mc = sheet[row * ch:(row + 1) * ch, col * CW:(col + 1) * CW]
            hm, mm = mag(hc), mag(mc)
            a = np.where(hm, 0.0, hc[:, :, 0] / 255.0 * hl)
            b = np.where(mm, 0.0, mc[:, :, 0] / 255.0 * ml)
            t = np.zeros_like(a)
            sn = np.zeros_like(a)
            if self.m_kd == K_HILL:
                on, z = ~hm, a
            elif self.m_kd == K_MTN:
                on, z = ~mm, b
            else:
                on, z = ~(hm & mm), (a + b if mode == 0 else np.maximum(a, b))
                d = np.maximum(b - (a if mode == 1 else 0.0), 0.0)
                t = np.where(~mm & (b > 0.0), ramp(d, TX["b0"], TX["b1"]), 0.0)
                sn = np.where(~mm & (b > 0.0), ramp(d, TX["s0"], TX["s1"]), 0.0)
            ox, oy = cx - CW // 2 - x0, cy - ch // 2 - y0
            zr, tr = zz[oy:oy + ch, ox:ox + CW], tt[oy:oy + ch, ox:ox + CW]
            sr = ss[oy:oy + ch, ox:ox + CW]
            sel = on & (z > zr)
            zr[sel] = z[sel]
            tr[sel] = t[sel]
            sr[sel] = sn[sel]
        got = (zz, tt, x0, y0, ss)
        self.m_gnd[key] = got
        return got

    def plant (self, k, nb):
        zz, _tt, x0, y0, _ss = self.ground(k, nb)
        ys, xs = np.nonzero(zz >= 0.0)
        if not len(xs):
            return []
        px, py = zip(*tree_lib.clamp_pts(self.line_pts()))
        w = np.interp(np.clip(zz[ys, xs] / self.hmax(), 0.0, 1.0), px, py)
        n = min(self.tree_n() * self.m_g * self.m_g, int(np.count_nonzero(w)))
        if n <= 0:
            return []
        rng = np.random.default_rng((self.m_sd, self.m_g, k, nb))
        idx = rng.choice(len(xs), size=n, replace=False, p=w / w.sum())
        vs = rng.integers(0, N_PINE, size=n)
        out = [(x0 + int(xs[i]), y0 + int(ys[i]), float(zz[ys[i], xs[i]]), int(v)) for i, v in zip(idx, vs)]
        out.sort(key=lambda t: (t[1], -t[0]))
        return out

    def plant_at (self, zz, x0, y0, key):
        ys, xs = np.nonzero(zz >= 0.0)
        if not len(xs):
            return []
        px, py = zip(*tree_lib.clamp_pts(self.line_pts()))
        w = np.interp(np.clip(zz[ys, xs] / self.hmax(), 0.0, 1.0), px, py)
        n = min(self.tree_n(), int(np.count_nonzero(w)))
        if n <= 0:
            return []
        rng = np.random.default_rng((self.m_sd, SHEETS.index(key[0]), int(key[1]), int(key[2])))
        idx = rng.choice(len(xs), size=n, replace=False, p=w / w.sum())
        vs = rng.integers(0, N_PINE, size=n)
        out = [(x0 + int(xs[i]), y0 + int(ys[i]), float(zz[ys[i], xs[i]]), int(v)) for i, v in zip(idx, vs)]
        out.sort(key=lambda t: (t[1], -t[0]))
        return out

    def bank (self):
        if self.m_pb is None:
            st = random.getstate()
            random.seed(P_SEED)
            mk = PineTreeMaker()
            out = []
            for _ in range(N_PINE):
                d = mk.generateTreeDecal(mk.getRandomTreeColor())
                s = mk.generateTreeShadow(d.height)
                sp = None if s is None else np.array(s, np.float64)[:, ::-1]
                out.append((np.array(d.convert("RGBA"), np.float64)[:, ::-1], sp))
            random.setstate(st)
            self.m_pb = out
        return self.m_pb

    def sky (self, zz, y0):
        h, w = zz.shape
        ys = np.where(zz >= 0.0, (y0 + np.arange(h))[:, None] - np.rint(zz), np.inf)
        s = np.full((h + 1, w), np.inf)
        s[:h] = np.minimum.accumulate(ys[::-1], axis=0)[::-1]
        return s

    def spans (self, ts):
        key = (self.m_g, tuple(ts), self.m_kd, int(self.m_add.get()))
        got = self.m_sp.get(key)
        if got is not None:
            return got
        g = self.m_g
        sheet, ch, _ml, light, inten = self.m_pack[g][:5]
        himg = self.m_sheets["s%d" % g][0]
        hl, ml, use, mode = self.lifts()
        dt = self.m_kd == K_BOTH or bool(FD["eng"] and FD["hill"])
        lift = use if self.m_kd == K_BOTH else (hl if self.m_kd == K_HILL else ml)
        oh, hd = head(ch, lift)
        opt = dt_opt(FD["eng"] and (FD["mtn"] if self.m_kd == K_BOTH else FD["hill"]), light)
        out = []
        for r, c, row, col in ts:
            y, x = row * ch, col * CW
            mt = np.ascontiguousarray(sheet[y:y + ch, x:x + CW])
            ht = np.ascontiguousarray(himg[y:y + ch, x:x + CW])
            if self.m_kd == K_BOTH:
                b = span(ht, mt, use, hl, ml, mode, light, inten, opt, fl_pts(), oh, hd)
            elif dt:
                b = span(ht if self.m_kd == K_HILL else mt, None, lift, lift, 0.0, 0, light, inten, opt, fl_pts(), oh, hd)
            else:
                b = pspan.cell(ht if self.m_kd == K_HILL else mt, lift, light, inten, FD["amb"], LIP_KEEP, oh, hd)[1]
            out.append(((r, c), b, 4 if dt else 3, oh, hd))
        self.m_sp[key] = out
        return out

    def holes (self, blob, es, cov, own, tid, ox, oy):
        oh, cw = int(blob[0]) | (int(blob[1]) << 8), int(blob[2]) | (int(blob[3]) << 8)
        off = np.frombuffer(blob, "<u2", oh + 1, 8).astype(np.int64)
        ent = np.frombuffer(blob, np.uint8, int(off[oh]) * es, 8 + 2 * (oh + 1)).reshape(-1, es)
        xs = np.concatenate(
            [np.cumsum(ent[off[y]:off[y + 1], 0].astype(np.int64)) - 1 for y in range(oh) if off[y + 1] > off[y]])
        ys = np.repeat(np.arange(oh), np.diff(off))
        px, py = xs + ox, ys + oy
        ins = (px >= 0) & (py >= 0) & (px < cov.shape[1]) & (py < cov.shape[0])
        hit = np.zeros(len(xs), bool)
        hit[ins] = cov[py[ins], px[ins]] & (own[py[ins], px[ins]] == tid)
        keep = ~hit
        rows, cols = ys[keep], xs[keep]
        prev = np.concatenate([[-1], cols[:-1]])
        first = np.concatenate([[True], rows[1:] != rows[:-1]])
        dx = np.where(first, cols + 1, cols - prev)
        out = ent[keep].copy()
        out[:, 0] = dx
        cnt = np.bincount(rows, minlength=oh)
        starts = np.concatenate([[0], np.cumsum(cnt)]).astype("<u2")
        hdr = np.array([oh, cw], "<u2").tobytes() + np.array([len(out)], "<u4").tobytes()
        return np.frombuffer(hdr + starts.tobytes() + out.tobytes(), np.uint8).copy(), int(hit.sum())

    def cover (self, trees, minx, miny, gnd, bh, bw):
        zz, x0, y0 = gnd[0], gnd[2], gnd[3]
        s, pb = self.sky(zz, y0), self.bank()
        ww = zz.shape[1]
        cov = np.zeros((bh, bw), bool)
        self.m_nv = 0
        for gx, gy, h, v in trees:
            d = pb[v][0]
            by = gy - int(round(h))
            ys, xs = np.nonzero(d[:, :, 3] > 0)
            wx, wy = gx - d.shape[1] // 2 + xs, by - d.shape[0] + 1 + ys
            c, r = wx - x0, gy - y0
            cc = np.clip(c, 0, ww - 1)
            lim = np.where(cc < gx - x0, s[r, cc], s[r + 1, cc])
            px, py = wx - minx, wy - miny
            m = ((c < 0) | (c >= ww) | (wy < lim)) & (px >= 0) & (py >= 0) & (px < bw) & (py < bh)
            cov[py[m], px[m]] = True
            self.m_nv += bool(m.any())
        return cov

    def paint_cell (self, ts, cov=None):
        sps = self.spans(ts)
        oh, hd = sps[0][3], sps[0][4]
        ch = self.m_pack[self.m_g][1]
        org = [cell_origin(*unit_xy(r, c), CW, ch, hd) for (r, c), _b, _e, _o, _h in sps]
        minx = min(ox for ox, _oy in org) - PAD
        miny = min(oy for _ox, oy in org) - PAD
        bw = max(ox for ox, _oy in org) + CW + PAD - minx
        bh = max(oy for _ox, oy in org) + oh + PAD - miny
        face, snow = self.m_tone[:2]
        lf, ls = luts(TX["b0"], TX["b1"], TX["s0"], TX["s1"])
        both = self.m_kd == K_BOTH
        jobs = []
        nh = 0
        for ((r, c), b, es, _oh, _hd), (ox, oy) in zip(sps, org):
            if cov is not None:
                b, k = self.holes(b, es, cov[0], cov[1], len(jobs), ox - minx, oy - miny)
                nh += k
            jobs.append((r, c, b, es, ox - minx, oy - miny))
        best, own = 1e9, np.full((bh, bw), -1, np.int16)
        order = sorted(enumerate(jobs), key=lambda t: (t[1][0] + t[1][1], -t[1][1]))
        for _ in range(N_REP):
            dst = np.empty((bh, bw, 4), np.uint8)
            dst[:, :] = BG
            sec = 0.0
            for tid, (r, c, b, es, px, py) in order:
                can = np.zeros((oh, CW, 4), np.uint8)
                if es == 4:
                    sec += span_draw(
                        b, can, self.m_tex, TXA["face"] if both else None, TX["fcol"], snow if both else None, lf, ls, r, c, hd)
                else:
                    sec += pspan.draw(b, can, self.m_tex, r, c, hd)
                blit(dst, can, px, py)
                y0, x0 = max(py, 0), max(px, 0)
                y1, x1 = min(py + oh, bh), min(px + CW, bw)
                sub = can[y0 - py:y1 - py, x0 - px:x1 - px, 3] > 0
                own[y0:y1, x0:x1][sub] = tid
            best = min(best, sec)
        return dst, minx, miny, best, nh, own

    def bank_use (self):
        pb = self.bank()
        if self.m_sh is None or int(self.m_sh.get()):
            return pb
        return [(d, None) for d, _s in pb]

    def pack (self):
        if self.m_pk is None:
            self.m_pk = tl.pack(self.bank_use())
        return self.m_pk

    def spr (self):
        if self.m_sl is None:
            self.m_sl = tl.spr_list(self.bank())
        return self.m_sl

    def shd (self):
        if self.m_hl is None:
            self.m_hl = tl.shd_list(self.bank_use())
        return self.m_hl

    def xy_pack (self, trees, ts):
        ch = self.m_pack[self.m_g][1]
        org = []
        for r, c, _rw, _cl in ts:
            cx, cy = unit_xy(r, c)
            org.append((cx - CW // 2, cy - ch // 2))
        out = np.zeros((max(len(trees), 1), 3), np.uint8)
        for i, (gx, gy, _h, var) in enumerate(trees):
            for ti, (tx, ty) in enumerate(org):
                lx, ly = gx - tx, gy - ty
                if 0 <= lx < CW and 0 <= ly < ch:
                    out[i] = (lx, ly, (ti << 4) | var)
                    break
        return out[:len(trees)], np.array(org, np.int32)

    def xy_cull (self, trees, gnd):
        zz, x0, y0 = gnd[0], gnd[2], gnd[3]
        s, pb, ww = self.sky(zz, y0), self.bank_use(), zz.shape[1]
        out = []
        for gx, gy, h, v in trees:
            d, sd = pb[v]
            by = gy - int(round(h))
            keep = False
            for img, ox, oy in ((d, gx - d.shape[1] // 2, by - d.shape[0] + 1),
                    (sd, 0 if sd is None else gx + 1 - sd.shape[1] // 2, 0 if sd is None else by - sd.shape[0] // 2)):
                if img is None:
                    continue
                ys, xs = np.nonzero(img[:, :, 3] > 0)
                wx, wy = ox + xs, oy + ys
                c = wx - x0
                cc = np.clip(c, 0, ww - 1)
                lim = np.where(cc < gx - x0, s[gy - y0, cc], s[gy - y0 + 1, cc])
                if (((c < 0) | (c >= ww)) | (wy < lim)).any():
                    keep = True
                    break
            if keep:
                out.append((gx, gy, h, v))
        return out

    def xy_cov (self, trees, gnd, minx, miny, bh, bw):
        zz, x0, y0 = gnd[0], gnd[2], gnd[3]
        s, pb, ww = self.sky(zz, y0), self.bank(), zz.shape[1]
        cov = np.zeros((bh, bw), bool)
        for gx, gy, h, v in trees:
            d = pb[v][0]
            by = gy - int(round(h))
            ys, xs = np.nonzero(d[:, :, 3] > 0)
            wx, wy = gx - d.shape[1] // 2 + xs, by - d.shape[0] + 1 + ys
            c = wx - x0
            cc = np.clip(c, 0, ww - 1)
            lim = np.where(cc < gx - x0, s[gy - y0, cc], s[gy - y0 + 1, cc])
            px, py = wx - minx, wy - miny
            m = ((c < 0) | (c >= ww) | (wy < lim)) & (px >= 0) & (py >= 0) & (px < bw) & (py < bh)
            cov[py[m], px[m]] = np.rint(d[ys[m], xs[m], 3]) >= 255
        return cov

    def xy_holes (self, jobs, trees, gnd, minx, miny, bh, bw, oh, hd, ft, st, lf, ls):
        own = np.full((bh, bw), -1, np.int16)
        dst = np.empty((bh, bw, 4), np.uint8)
        dst[:, :] = BG
        for tid, ((r, c), b, es, px, py) in enumerate(jobs):
            can = np.zeros((oh, CW, 4), np.uint8)
            if es == 4:
                tl.ground(b, can, self.m_tex, ft, TX["fcol"], st, lf, ls, r, c, hd)
            else:
                pspan.draw(b, can, self.m_tex, r, c, hd)
            blit(dst, can, px, py)
            y0, x0 = max(py, 0), max(px, 0)
            y1, x1 = min(py + oh, bh), min(px + CW, bw)
            sub = can[y0 - py:y1 - py, x0 - px:x1 - px, 3] > 0
            own[y0:y1, x0:x1][sub] = tid
        cov = self.xy_cov(trees, gnd, minx, miny, bh, bw)
        out = []
        for tid, ((r, c), b, es, px, py) in enumerate(jobs):
            b, _k = self.holes(b, es, cov, own, tid, px, py)
            out.append(((r, c), b, es, px, py))
        return out

    def paint_xy (self, ts, trees, gnd):
        sps = self.spans(ts)
        oh, hd = sps[0][3], sps[0][4]
        ch = self.m_pack[self.m_g][1]
        org = [cell_origin(*unit_xy(r, c), CW, ch, hd) for (r, c), _b, _e, _o, _h in sps]
        minx = min(ox for ox, _oy in org) - PAD
        miny = min(oy for _ox, oy in org) - PAD
        bw = max(ox for ox, _oy in org) + CW + PAD - minx
        bh = max(oy for _ox, oy in org) + oh + PAD - miny
        snow = self.m_tone[1]
        lf, ls = luts(TX["b0"], TX["b1"], TX["s0"], TX["s1"])
        both = self.m_kd == K_BOTH
        jobs = sorted(
            [((r, c), b, es, ox - minx, oy - miny) for ((r, c), b, es, _o, _h), (ox, oy) in zip(sps, org)],
            key=lambda t: (t[0][0] + t[0][1], -t[0][1]))
        ft = TXA["face"] if both else None
        st = snow if both else None
        t0 = time.perf_counter()
        if int(self.m_xo[0].get()) and not int(self.m_xo[2].get()):
            trees = self.xy_cull(trees, gnd)
        xy, tor = self.xy_pack(trees, ts)
        sk = tl.sky(gnd[0], gnd[3])
        if int(self.m_xo[2].get()):
            xy = tl.xy_cull(xy, tor, gnd[0], gnd[2], gnd[3], self.spr(), self.shd(), sk)
        vis = None
        if int(self.m_xo[3].get()):
            sl, hl = self.spr(), self.shd()
            mx = max([1] + [int(v) for v in sl[3]] + [int(v) for v in hl[3]])
            vis = tl.xy_vis(bw, bh, minx, miny, xy, tor, gnd[0], gnd[2], gnd[3], sl, hl, sk, max(1, len(xy) * mx))
        if int(self.m_xo[4].get()) and (self.m_mk is None or self.m_mk.shape != (bh, bw)):
            self.m_mk = np.zeros((bh, bw), np.uint8)
        if int(self.m_xo[1].get()):
            jobs = self.xy_holes(jobs, trees, gnd, minx, miny, bh, bw, oh, hd, ft, st, lf, ls)
        self.m_tp = time.perf_counter() - t0
        best, tb, img, seen = 1e9, 1e9, None, 0
        for _ in range(N_REP):
            dst = np.empty((bh, bw, 4), np.uint8)
            dst[:, :] = BG
            sec = 0.0
            for (r, c), b, es, px, py in jobs:
                can = np.zeros((oh, CW, 4), np.uint8)
                if es == 4:
                    sec += tl.ground(b, can, self.m_tex, ft, TX["fcol"], st, lf, ls, r, c, hd)
                else:
                    sec += pspan.draw(b, can, self.m_tex, r, c, hd)
                blit(dst, can, px, py)
            if vis is not None:
                tb_, seen = tl.xy_vdraw(dst, vis[0], vis[1])
            else:
                tb_, seen = tl.xy_draw(
                    dst, minx, miny, xy, tor, gnd[0], gnd[2], gnd[3], self.spr(), self.shd(), sk,
                    self.m_mk if int(self.m_xo[4].get()) else None)
            best, tb = min(best, sec), min(tb, tb_)
            img = dst
        self.m_nv = (vis[2] if vis is not None else seen) if trees else 0
        return img, minx, miny, best, tb

    def paint_c (self, ts, trees, gnd):
        sps = self.spans(ts)
        oh, hd = sps[0][3], sps[0][4]
        ch = self.m_pack[self.m_g][1]
        org = [cell_origin(*unit_xy(r, c), CW, ch, hd) for (r, c), _b, _e, _o, _h in sps]
        minx = min(ox for ox, _oy in org) - PAD
        miny = min(oy for _ox, oy in org) - PAD
        bw = max(ox for ox, _oy in org) + CW + PAD - minx
        bh = max(oy for _ox, oy in org) + oh + PAD - miny
        snow = self.m_tone[1]
        lf, ls = luts(TX["b0"], TX["b1"], TX["s0"], TX["s1"])
        both = self.m_kd == K_BOTH
        jobs = sorted(
            [((r, c), b, es, ox - minx, oy - miny) for ((r, c), b, es, _o, _h), (ox, oy) in zip(sps, org)],
            key=lambda t: (t[0][0] + t[0][1], -t[0][1]))
        tc = 0.0
        if trees and int(self.m_cu.get()):
            t0 = time.perf_counter()
            trees = self.xy_cull(trees, gnd)
            tc = time.perf_counter() - t0
        ta, sk = tl.tree_arr(trees), tl.sky(gnd[0], gnd[3])
        bake, lst, skip, pas = (int(v.get()) for v in self.m_opt)
        use = bool(trees) and (bake or lst or skip or pas)
        lcap = max(1, len(trees) * 128)
        mode = 2 if pas else (1 if skip else 0)
        ft = TXA["face"] if both else None
        st = snow if both else None

        def ground_all (dst, pr):
            sec = 0.0
            for (r, c), b, es, px, py in jobs:
                can = np.zeros((oh, CW, 4), np.uint8)
                if es == 4 and pr is not None and mode:
                    sec += tl.ground2(b, can, self.m_tex, ft, TX["fcol"], st, lf, ls, r, c, hd,
                        pr[0], pr[1], pr[2], px, py, mode)
                elif es == 4:
                    sec += tl.ground(b, can, self.m_tex, ft, TX["fcol"], st, lf, ls, r, c, hd)
                else:
                    sec += pspan.draw(b, can, self.m_tex, r, c, hd)
                blit(dst, can, px, py)
            return sec

        def blank ():
            dst = np.empty((bh, bw, 4), np.uint8)
            dst[:, :] = BG
            if pas:
                dst[:, :, 3] = 0
            return dst

        pr, tp, seen, rec, pkd = None, 0.0, 0, None, None
        if use and (skip or pas or not (bake or lst)):
            dst = blank()
            ground_all(dst, None)
            pr = tl.prep(dst, minx, miny, ta, self.pack(), sk, gnd[2], gnd[3], lcap)
            tp, seen = pr[7], pr[8]
        if use and lst:
            pkd = tl.pack_list(bw, bh, minx, miny, ta, self.pack(), sk, gnd[2], gnd[3], lcap)
            tp, seen = pkd[2], pkd[3]
        elif use and bake:
            rec, tp = tl.bake(bw, bh, minx, miny, ta, self.pack(), sk, gnd[2], gnd[3])
            seen = len(rec)
        best, tb, img = 1e9, 1e9, None
        for _ in range(N_REP):
            dst = blank()
            sec = ground_all(dst, pr if (skip or pas) else None)
            if pas and pr is not None:
                tb_ = tl.rest(dst, pr[1], pr[2])
            elif pkd is not None:
                tb_ = tl.pack_draw(dst, pkd[0], pkd[1], self.pack())
            elif rec is not None:
                tb_, seen = tl.bake_draw(dst, rec, self.pack())
            else:
                img, tb_, seen = tl.over(dst, minx, miny, ta, self.pack(), sk, gnd[2], gnd[3])
            best, tb = min(best, sec), min(tb, tb_)
            img = dst
        if pas:
            img[:, :, 3] = 255
        self.m_nv = seen if trees else 0
        self.m_tp = tp + tc
        return img, minx, miny, best, tb

    def place_mask (self, k, nb):
        ts = self.tiles(k, nb)
        gnd = self.ground(k, nb)
        trees = self.plant(k, nb)
        sps = self.spans(ts)
        oh, hd = sps[0][3], sps[0][4]
        ch = self.m_pack[self.m_g][1]
        org = [cell_origin(*unit_xy(r, c), CW, ch, hd) for (r, c), _b, _e, _o, _h in sps]
        minx = min(ox for ox, _oy in org) - PAD
        miny = min(oy for _ox, oy in org) - PAD
        bw = max(ox for ox, _oy in org) + CW + PAD - minx
        bh = max(oy for _ox, oy in org) + oh + PAD - miny
        snow = self.m_tone[1]
        lf, ls = luts(TX["b0"], TX["b1"], TX["s0"], TX["s1"])
        dst = np.empty((bh, bw, 4), np.uint8)
        dst[:, :] = BG
        order = sorted(zip(sps, org), key=lambda t: (t[0][0][0] + t[0][0][1], -t[0][0][1]))
        for ((r, c), b, es, _oh, _hd), (ox, oy) in order:
            can = np.zeros((oh, CW, 4), np.uint8)
            if es == 4:
                tl.ground(b, can, self.m_tex, TXA["face"], TX["fcol"], snow, lf, ls, r, c, hd)
            else:
                pspan.draw(b, can, self.m_tex, r, c, hd)
            blit(dst, can, ox - minx, oy - miny)
        mask = np.zeros((bh, bw), np.uint8)
        tl.over(dst, minx, miny, tl.tree_arr(trees), self.pack(), tl.sky(gnd[0], gnd[3]), gnd[2], gnd[3], mask, minx, miny)
        return mask, minx, miny

    def paint_flat (self, gnd):
        zz, tt, x0, y0, ss = gnd
        h, w = zz.shape
        on = zz >= 0.0
        light = self.m_pack[self.m_g][3]
        grn = np.array(self.m_tex.reshape(-1, 3).mean(0) if self.m_tex is not None else (92, 138, 48), np.float64)
        brn = np.array(TX["fcol"][:3], np.float64) if TXA["face"] is None else TXA["face"].reshape(-1, 3).mean(0)
        wht = self.m_tone[1].reshape(-1, self.m_tone[1].shape[2])[:, :3].mean(0)
        col = grn * (1.0 - tt[:, :, None]) + brn * tt[:, :, None]
        col = col * (1.0 - ss[:, :, None]) + wht * ss[:, :, None]
        dy, dx = np.gradient(np.where(on, zz, 0.0))
        lx, ly, lz = (float(v) for v in light[:3])
        ln = max((lx * lx + ly * ly + lz * lz) ** 0.5, 1e-9)
        lam = (-dx * lx - dy * ly + lz) / (np.sqrt(dx * dx + dy * dy + 1.0) * ln)
        col *= np.clip(lam / max(lz / ln, 1e-6), 0.35, 1.5)[:, :, None]
        dst = np.empty((h + 2 * PAD, w + 2 * PAD, 4), np.uint8)
        dst[:, :] = BG
        dst[PAD:PAD + h, PAD:PAD + w, :3][on] = np.clip(np.rint(col), 0, 255).astype(np.uint8)[on]
        return dst, x0 - PAD, y0 - PAD

    def put_plus (self, dst, trees, minx, miny):
        bh, bw = dst.shape[:2]
        for gx, gy, _h, _v in trees:
            for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                px, py = gx + dx - minx, gy + dy - miny
                if 0 <= px < bw and 0 <= py < bh:
                    dst[py, px, :3] = PLUS
        self.m_nv = len(trees)
        return dst

    def put_trees (self, dst, trees, minx, miny, gnd):
        zz, x0, y0 = gnd[0], gnd[2], gnd[3]
        s, pb = self.sky(zz, y0), self.bank_use()
        hh, ww = zz.shape
        bh, bw = dst.shape[:2]
        out = dst.astype(np.float64)
        land = np.any(dst != np.array(BG, np.uint8), axis=2)
        shd = np.zeros((bh, bw))
        self.m_nv = 0

        def at (gx, gy, img, ox, oy):
            ys, xs = np.nonzero(img[:, :, 3] > 0)
            wx, wy = ox + xs, oy + ys
            c, r = wx - x0, gy - y0
            cc = np.clip(c, 0, ww - 1)
            lim = np.where(cc < gx - x0, s[r, cc], s[r + 1, cc])
            px, py = wx - minx, wy - miny
            m = ((c < 0) | (c >= ww) | (wy < lim)) & (px >= 0) & (py >= 0) & (px < bw) & (py < bh)
            return ys[m], xs[m], py[m], px[m]

        for gx, gy, h, v in trees:
            sd = pb[v][1]
            if sd is None:
                continue
            by = gy - int(round(h))
            ys, xs, py, px = at(gx, gy, sd, gx + 1 - sd.shape[1] // 2, by - sd.shape[0] // 2)
            shd[py, px] = np.maximum(shd[py, px], sd[ys, xs, 3] / 255.0)
        out[:, :, :3] *= (1.0 - np.where(land, shd, 0.0))[:, :, None]
        for gx, gy, h, v in trees:
            d = pb[v][0]
            by = gy - int(round(h))
            ys, xs, py, px = at(gx, gy, d, gx - d.shape[1] // 2, by - d.shape[0] + 1)
            a = d[ys, xs, 3:4] / 255.0
            out[py, px, :3] = out[py, px, :3] * (1.0 - a) + d[ys, xs, :3] * a
            self.m_nv += len(ys) > 0
        return np.clip(np.rint(out), 0, 255).astype(np.uint8)

    def bins (self, nb_x):
        key = (self.m_g, self.m_kd, int(self.m_add.get()), TX["b0"], TX["b1"], nb_x)
        if self.m_bins[0] == key:
            return self.m_bins[1]
        cnt, tin = np.zeros(nb_x), np.zeros(nb_x)
        hm = self.hmax()
        for k in range(N_CELL):
            zz, tt = self.ground(k, self.allow(k))[:2]
            on = zz >= 0.0
            i = np.clip((zz[on] / hm * nb_x).astype(np.int64), 0, nb_x - 1)
            cnt += np.bincount(i, minlength=nb_x)
            tin += np.bincount(i, weights=tt[on], minlength=nb_x)
        self.m_bins = (key, (cnt, tin))
        return cnt, tin

    def paint_bg (self, can, x0, y0, x1, y1):
        if self.m_pack is None or self.m_peaks is None:
            return
        w, h = int(x1 - x0), int(y1 - y0)
        cnt, tin = self.bins(w)
        grn = np.array(self.m_tex.reshape(-1, 3).mean(0) if self.m_tex is not None else (92, 138, 48), np.float64)
        brn = np.array(TX["fcol"][:3], np.float64)
        m = np.where(cnt > 0, tin / np.maximum(cnt, 1), 0.0)[:, None]
        col = np.where(cnt[:, None] > 0, grn * (1.0 - m) + brn * m, np.array(EMPTY, np.float64))
        img = np.repeat(np.rint(col).astype(np.uint8)[None, :, :], h, 0)
        self.m_cimg = ImageTk.PhotoImage(Image.fromarray(img, "RGB"))
        can.create_image(x0, y0, image=self.m_cimg, anchor=tk.NW)
        top = max(cnt[1:].max(), 1.0)
        pts = []
        for i in range(w):
            pts.extend((x0 + i, y1 - min(cnt[i] / top, 1.0) * h * 0.25))
        can.create_line(*pts, fill=HIST)
        can.create_text(x0 + 4, y1 - 4, text="0 px", anchor=tk.SW, fill="#dddddd")
        can.create_text(x1 - 4, y1 - 4, text="%.0f px" % self.hmax(), anchor=tk.SE, fill="#dddddd")

    def redraw (self, recenter):
        if self.m_pack is None or self.m_sheets is None or self.m_tone is None or self.m_peaks is None:
            return
        nb = self.mate()
        ts = self.tiles(self.m_k, nb)
        gnd = self.ground(self.m_k, nb)
        trees = self.plant(self.m_k, nb)
        self.m_nt = len(trees)
        self.m_bt = []
        if self.m_flat.get():
            img, minx, miny = self.paint_flat(gnd)
            if self.m_lf:
                img = self.put_plus(img, trees, minx, miny)
            else:
                self.m_nv = 0
        elif self.m_lf == 0:
            img, minx, miny, tf, _tt = self.paint_c(ts, [], gnd)
            self.m_nv = 0
            self.m_bt = ["ground %.0f us" % (tf * 1e6)]
        elif self.m_lf == 3:
            img, minx, miny, tf, tt = self.paint_xy(ts, trees, gnd)
            self.m_bt = ["ground %.0f us" % (tf * 1e6), "trees %.0f us" % (tt * 1e6), "total %.0f us" % ((tf + tt) * 1e6)]
            self.m_bt.append("bake %.0f us" % (self.m_tp * 1e6))
            self.m_bt.append("xy %.1f MB" % self.xy_mb())
        elif self.m_lf == 2:
            img, minx, miny, tf, tt = self.paint_c(ts, trees, gnd)
            self.m_bt = ["ground %.0f us" % (tf * 1e6), "trees %.0f us" % (tt * 1e6), "total %.0f us" % ((tf + tt) * 1e6)]
            if self.m_tp:
                self.m_bt.append("bake %.0f us" % (self.m_tp * 1e6))
            lm, bm = self.list_mb()
            if int(self.m_opt[1].get()):
                self.m_bt.append("list %.1f MB" % lm)
            elif int(self.m_opt[0].get()):
                self.m_bt.append("bake %.1f MB" % bm)
            else:
                self.m_bt.append("list %.1f MB" % lm)
        else:
            full, minx, miny, tf, _n, own = self.paint_cell(ts)
            tt = 1e9
            for _ in range(N_TREE):
                t0 = time.perf_counter()
                drawn = self.put_trees(full, trees, minx, miny, gnd)
                tt = min(tt, time.perf_counter() - t0)
            if self.m_ho.get():
                cov = self.cover(trees, minx, miny, gnd, full.shape[0], full.shape[1])
                img, minx, miny, th, nh, _o = self.paint_cell(ts, (cov, own))
                self.m_bt = [
                    "ground %.0f us" % (tf * 1e6), "trees %.0f us" % (tt * 1e6),
                    "holes %.0f us" % (th * 1e6), "holes %+.1f%%" % ((th - tf) / tf * 100.0), "holed px %d" % nh]
            else:
                img = drawn
                self.m_bt = ["ground %.0f us" % (tf * 1e6), "trees %.0f us" % (tt * 1e6), "total %.0f us" % ((tf + tt) * 1e6)]
        z = self.m_z
        if z != 1:
            img = np.array(Image.fromarray(img, "RGBA").resize((img.shape[1] * z, img.shape[0] * z), Image.NEAREST))
        self.m_view = img
        self.m_minx, self.m_miny = minx, miny
        self.m_lz.config(text="x%d" % self.m_z)
        self.m_bk.config(text="Cell %d/%d" % (self.m_k + 1, N_CELL))
        self.m_bm.config(text="Mates %s" % mates(nb))
        on = int(np.count_nonzero(self.ground(self.m_k, nb)[0] >= 0.0))
        self.m_l.config(text="s%d  cell %d  %s  mates %s of %s  trees %d (%d seen)  ground px %d  line %s" % (
            self.m_g, self.m_k + 1, KIND_TXT[self.m_kd].lower(), mates(nb), mates(self.allow()), self.m_nt, self.m_nv, on,
            self.line_name()))
        self.show_tm(self.m_bt)
        if recenter:
            self.m_panx = (CAN_W - self.m_view.shape[1]) // 2
            self.m_pany = (CAN_H - self.m_view.shape[0]) // 2
        self._show()
        if self.m_cwin is not None and self.m_cwin.alive():
            self.m_cwin.draw()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    if len(argv) > 1 and argv[1] == "sheet":
        name = argv[2] if len(argv) > 2 else "dense1"
        view = TreeView()
        view.m_root.withdraw()
        view.m_save_v.set("ex-02-add")
        view.m_cnt.set(60)
        view.m_sd = 0
        view.m_ln = "base-dist4"
        view.m_lp = tree_lib.load_line(view.m_ln)
        view.m_add.set(1)
        kept, placed = view.bake_sheets(name)
        print("sheet %s  roots %d of %d" % (name, kept, placed))
        view.m_root.destroy()
        return 0
    TreeView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
