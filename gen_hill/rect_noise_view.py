#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os
import tkinter as tk
from tkinter import messagebox, simpledialog
import numpy as np
from PIL import Image, ImageTk

import rect_noise as rn
import mate_board as mb
import grad_lib as gl
import curve as curve_lib
import rect_noise_cfg as rcfg
from curve_win import CurveWin
from header import GRAD_SCALE_DIRS, LIFT_SCALE, LIFT_SCALE_MIN, LIFT_SCALE_MAX
from common import ensure_dir

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

ZOOM_MIN = 1
ZOOM_MAX = 6
BAR_H = 44
THUMB_R = 8
TRACK_H = 6
MODE_OFF = "Off"
MODE_NORM = "Normal"
MODE_EQ = "Equal"
MODE_OPTS = (MODE_OFF, MODE_NORM, MODE_EQ)

#================================================================================================================================#
#=> - Multi-thumb weight bar -
#================================================================================================================================#

class WeightBar (tk.Canvas):
    def __init__ (self, parent, **kw):
        kw.setdefault("height", BAR_H)
        kw.setdefault("bg", "#2a2a2a")
        kw.setdefault("highlightthickness", 1)
        kw.setdefault("highlightbackground", "#555555")
        tk.Canvas.__init__(self, parent, **kw)
        self.m_n = 1
        self.m_labs = []
        self.m_divs = []
        self.m_drag = None
        self.m_pad = 14.0
        self.bind("<Configure>", self.on_cfg)
        self.bind("<ButtonPress-1>", self.on_down)
        self.bind("<B1-Motion>", self.on_move)
        self.bind("<ButtonRelease-1>", self.on_up)

    def set_segments (self, n, labels=None):
        n = max(1, int(n))
        self.m_n = n
        self.m_labs = list(labels) if labels else ["%d" % (i + 1) for i in range(n)]
        self.m_divs = rn.dividers_equal(n) if n > 1 else []
        self.redraw()

    def set_labels (self, labels):
        self.m_labs = list(labels)
        if len(self.m_labs) < self.m_n:
            self.m_labs += ["%d" % (i + 1) for i in range(len(self.m_labs), self.m_n)]
        self.redraw()

    def add_seg (self, j, lab):
        j = max(0, min(int(j), self.m_n))
        pts = [0.0] + list(self.m_divs) + [1.0]
        if self.m_n <= 0:
            self.m_n = 1
            self.m_labs = [lab]
            self.m_divs = []
            self.redraw()
            return
        if j >= self.m_n:
            lo, hi = pts[-2], pts[-1]
            mid = 0.5 * (lo + hi)
            self.m_divs.append(mid)
            self.m_labs.append(lab)
        elif j <= 0:
            lo, hi = pts[0], pts[1]
            mid = 0.5 * (lo + hi)
            self.m_divs.insert(0, mid)
            self.m_labs.insert(0, lab)
        else:
            mid = 0.5 * (pts[j] + pts[j + 1])
            self.m_divs.insert(j, mid)
            self.m_labs.insert(j, lab)
        self.m_n = len(self.m_labs)
        self.redraw()

    def rem_seg (self, j):
        if self.m_n <= 1:
            return
        j = max(0, min(int(j), self.m_n - 1))
        if j < self.m_n - 1:
            del self.m_divs[j]
        else:
            del self.m_divs[j - 1]
        del self.m_labs[j]
        self.m_n = len(self.m_labs)
        self.redraw()

    def get_divs (self):
        return list(self.m_divs)

    def _track (self):
        w = max(1, int(self.winfo_width()))
        y = BAR_H * 0.42
        return self.m_pad, w - self.m_pad, y

    def _x_to_u (self, x):
        x0, x1, _y = self._track()
        if x1 <= x0:
            return 0.0
        return max(0.0, min(1.0, (float(x) - x0) / (x1 - x0)))

    def _u_to_x (self, u):
        x0, x1, _y = self._track()
        return x0 + float(u) * (x1 - x0)

    def redraw (self):
        self.delete("all")
        x0, x1, y = self._track()
        if x1 <= x0:
            return
        self.create_rectangle(x0, y - TRACK_H * 0.5, x1, y + TRACK_H * 0.5, fill="#666666", outline="")
        pts = [0.0] + self.m_divs + [1.0]
        for i in range(self.m_n):
            xa = self._u_to_x(pts[i])
            xb = self._u_to_x(pts[i + 1])
            cx = 0.5 * (xa + xb)
            lab = self.m_labs[i] if i < len(self.m_labs) else ""
            w = pts[i + 1] - pts[i]
            self.create_text(cx, BAR_H - 10, text="%s  %.2f" % (lab, w), fill="#dddddd", font=("Helvetica", 9))
        for i, u in enumerate(self.m_divs):
            x = self._u_to_x(u)
            self.create_oval(
                x - THUMB_R, y - THUMB_R, x + THUMB_R, y + THUMB_R,
                fill="#ffcc66", outline="#ffffff", width=1, tags=("thumb", "t%d" % i))

    def on_cfg (self, _ev=None):
        self.redraw()

    def _hit (self, x, y):
        _x0, _x1, ty = self._track()
        best, bi = THUMB_R + 4.0, None
        for i, u in enumerate(self.m_divs):
            tx = self._u_to_x(u)
            d = ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5
            if d < best:
                best, bi = d, i
        return bi

    def on_down (self, ev):
        self.m_drag = self._hit(ev.x, ev.y)

    def on_move (self, ev):
        if self.m_drag is None:
            return
        i = self.m_drag
        u = self._x_to_u(ev.x)
        lo = self.m_divs[i - 1] if i > 0 else 0.0
        hi = self.m_divs[i + 1] if i + 1 < len(self.m_divs) else 1.0
        self.m_divs[i] = max(lo, min(hi, u))
        self.redraw()

    def on_up (self, _ev):
        self.m_drag = None

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class RectNoiseView:
    def __init__ (self, cfg_name=rcfg.DEFAULT_NAME):
        self.m_cfg, self.m_cfg_path = rcfg.load_named(cfg_name)
        self.m_cfg_name = os.path.splitext(os.path.basename(self.m_cfg_path))[0]
        self.m_next = None
        rcfg.apply_module(self.m_cfg)
        global MODE_OFF, MODE_NORM, MODE_EQ, MODE_OPTS, ZOOM_MIN, ZOOM_MAX
        global BAR_H, THUMB_R, TRACK_H
        MODE_OFF = self.m_cfg.get("mode_off", MODE_OFF)
        MODE_NORM = self.m_cfg.get("mode_norm", MODE_NORM)
        MODE_EQ = self.m_cfg.get("mode_eq", MODE_EQ)
        MODE_OPTS = (MODE_OFF, MODE_NORM, MODE_EQ)
        ZOOM_MIN = rcfg._i(self.m_cfg, "zoom_min", ZOOM_MIN)
        ZOOM_MAX = rcfg._i(self.m_cfg, "zoom_max", ZOOM_MAX)
        BAR_H = rcfg._i(self.m_cfg, "bar_h", BAR_H)
        THUMB_R = rcfg._i(self.m_cfg, "thumb_r", THUMB_R)
        TRACK_H = rcfg._i(self.m_cfg, "track_h", TRACK_H)
        self.m_root = tk.Tk()
        self.m_root.title("Rect Perlin → Diamond + Mate × Curve  [%s]" % self.m_cfg_name)
        self.m_seed = rcfg._i(self.m_cfg, "seed", 0)
        self.m_zoom = rcfg._i(self.m_cfg, "zoom", 1)
        self.m_diam_cmap = self.m_cfg.get("diam_cmap", "br")
        self.m_diam_max_w = rcfg._i(self.m_cfg, "diam_view_max_w", 800)
        self.m_diam_max_h = rcfg._i(self.m_cfg, "diam_view_max_h", 500)
        self.m_layers = []
        self.m_arr = None
        self.m_img = None
        self.m_diam = None
        self.m_photo = None
        self.m_photo_d = None
        self.m_curve_win = None
        self.m_mate_name = mb.get_active()
        self.m_mate = mb.load_board(self.m_mate_name)
        self.m_gdir = {
            1: self.m_cfg.get("grad_dir_s1", GRAD_SCALE_DIRS[0][1]),
            2: self.m_cfg.get("grad_dir_s2", GRAD_SCALE_DIRS[1][1]),
            4: self.m_cfg.get("grad_dir_s4", GRAD_SCALE_DIRS[2][1]),
        }
        self.m_grads_by = {}
        self.m_quads_by = {}
        self.m_g_vars = []
        self.m_w_vars = {}
        self.m_lay_win = None
        self._load_grads()
        self.m_curve = self.m_cfg.get("curve") or curve_lib.get_active()
        self.m_lut = rn.bake_curve_lut(curve_lib.load_line(self.m_curve))
        self.m_lib_ok = rn.get_lib() is not None
        self.m_scale_mode = []
        self.m_mode_btn = []
        self.m_bar_scales = []
        self.m_layers_eq = []
        self.m_weights = []
        for s in rn.SCALES:
            tag = rcfg._scale_tag(s)
            self.m_weights.append(rcfg._f(self.m_cfg, "weight_%s" % tag, 1.0 / len(rn.SCALES)))
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Reseed", command=self.on_reseed).pack(side=tk.LEFT, padx=2)
        self.m_l_seed = tk.Label(bar, text="seed %d" % self.m_seed, width=10)
        self.m_l_seed.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Reload Mate", command=self.on_reload_mate).pack(side=tk.LEFT, padx=8)
        self.m_l_mate = tk.Label(bar, text="mate %s" % self.m_mate_name, width=16)
        self.m_l_mate.pack(side=tk.LEFT, padx=4)
        for g in rn.GSIZES:
            on = rcfg._i(self.m_cfg, "grad_s%d" % g, 1 if g == 1 else 0) != 0
            self.m_g_vars.append((g, tk.BooleanVar(value=on)))
        sel = self._selected_gsizes()
        gtop = float(max(sel)) if sel else 1.0
        for g in rn.GSIZES:
            self.m_w_vars[g] = tk.DoubleVar(value=rcfg._f(self.m_cfg, "layer_w_s%d" % g, min(1.0, g / gtop)))
        self.m_add_var = tk.DoubleVar(value=rcfg._f(self.m_cfg, "add_back", 0.0))
        tk.Button(bar, text="Layers", command=self.on_layers).pack(side=tk.LEFT, padx=(8, 2))
        self.m_l_lay = tk.Label(bar, text="", width=26, anchor=tk.W)
        self.m_l_lay.pack(side=tk.LEFT, padx=2)
        self._sync_lay_lab()
        tk.Button(bar, text="Tone Curve", command=self.on_curve).pack(side=tk.LEFT, padx=8)
        self.m_l_curve = tk.Label(bar, text="curve %s" % self.m_curve, width=16)
        self.m_l_curve.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Rebake", command=self.on_rebake).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Z Preview", command=self.on_z_preview).pack(side=tk.LEFT, padx=8)
        tk.Label(bar, text="Z").pack(side=tk.LEFT, padx=(4, 2))
        z0 = rcfg._f(self.m_cfg, "z_scale", LIFT_SCALE)
        zmin = rcfg._f(self.m_cfg, "z_scale_min", LIFT_SCALE_MIN)
        zmax = rcfg._f(self.m_cfg, "z_scale_max", LIFT_SCALE_MAX)
        self.m_z_var = tk.DoubleVar(value=z0)
        self.m_z_sld = tk.Scale(
            bar, from_=zmin, to=zmax, resolution=0.01,
            orient=tk.HORIZONTAL, length=100, showvalue=0, variable=self.m_z_var,
            command=self.on_z_slide)
        self.m_z_sld.pack(side=tk.LEFT)
        self.m_l_z = tk.Label(bar, text="%.2f" % z0, width=5)
        self.m_l_z.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Save Tile", command=self.on_save).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Save Diam", command=self.on_save_diam).pack(side=tk.LEFT, padx=2)
        self.m_l_c = tk.Label(bar, text="C ok" if self.m_lib_ok else "C off", width=6)
        self.m_l_c.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        sbar = tk.Frame(self.m_root)
        sbar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(0, 2))
        self.m_l_cfg = tk.Label(sbar, text=self.m_cfg_name, width=12)
        self.m_l_cfg.pack(side=tk.RIGHT, padx=2)
        self.m_mb_load = tk.Menubutton(sbar, text="Load Cfg", relief=tk.RAISED)
        self.m_mn_load = tk.Menu(self.m_mb_load, tearoff=0, postcommand=self.on_load_menu)
        self.m_mb_load["menu"] = self.m_mn_load
        self.m_mb_load.pack(side=tk.RIGHT, padx=2)
        tk.Button(sbar, text="Save Cfg", command=self.on_save_cfg).pack(side=tk.RIGHT, padx=2)
        self.m_b_size = tk.Button(sbar, text=self._size_txt(), command=self.on_size)
        self.m_b_size.pack(side=tk.RIGHT, padx=(2, 8))
        tk.Label(sbar, text="Scales").pack(side=tk.LEFT, padx=(2, 6))
        for i, s in enumerate(rn.SCALES):
            tag = rcfg._scale_tag(s)
            init = self.m_cfg.get("scale_mode_%s" % tag, MODE_NORM if abs(s - 1.0) < 1e-9 else MODE_OFF)
            if init not in MODE_OPTS:
                init = MODE_OFF
            var = tk.StringVar(value=init)
            self.m_scale_mode.append((s, var))
            cell = tk.Frame(sbar)
            cell.pack(side=tk.LEFT, padx=4)
            tk.Label(cell, text="%.1f" % s).pack(side=tk.LEFT)
            btn = tk.Button(cell, text=init, width=7, command=lambda k=i: self.on_cycle_mode(k))
            btn.pack(side=tk.LEFT)
            self.m_mode_btn.append(btn)
        tk.Button(sbar, text="Update Weights", command=self.on_update_weights).pack(side=tk.LEFT, padx=12)
        self.m_l_w = tk.Label(sbar, text="", anchor=tk.W)
        self.m_l_w.pack(side=tk.LEFT, padx=4)
        wrow = tk.Frame(self.m_root)
        wrow.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(0, 4))
        self.m_wbar = WeightBar(wrow)
        self.m_wbar.m_pad = rcfg._f(self.m_cfg, "weight_bar_pad", 14.0)
        self.m_wbar.pack(side=tk.TOP, fill=tk.X, expand=True)
        body = tk.Frame(self.m_root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, padx=(0, 8))
        self.m_l_tile = tk.Label(left, text="400x400 aggregate tile  →  800x800 (2x2)", anchor=tk.W)
        self.m_l_tile.pack(side=tk.TOP, anchor=tk.W)
        self.m_can = tk.Canvas(left, width=rn.VIEW, height=rn.VIEW, bg="#202020", highlightthickness=1)
        self.m_can.pack(side=tk.TOP)
        right = tk.Frame(body)
        right.pack(side=tk.LEFT)
        rbar = tk.Frame(right)
        rbar.pack(side=tk.TOP, fill=tk.X)
        self.m_l_diam = tk.Label(rbar, text="", anchor=tk.W)
        self.m_l_diam.pack(side=tk.LEFT)
        tk.Button(rbar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=(12, 2))
        tk.Button(rbar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(rbar, text="x%d" % self.m_zoom, width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        self._sync_diam_lab()
        self.m_wrap = tk.Frame(right)
        self.m_wrap.pack(side=tk.TOP)
        self.m_can_d = tk.Canvas(self.m_wrap, bg="#202020", highlightthickness=1)
        self.m_sx = tk.Scrollbar(self.m_wrap, orient=tk.HORIZONTAL, command=self.m_can_d.xview)
        self.m_sy = tk.Scrollbar(self.m_wrap, orient=tk.VERTICAL, command=self.m_can_d.yview)
        self.m_can_d.config(xscrollcommand=self.m_sx.set, yscrollcommand=self.m_sy.set)
        self.m_sy.pack(side=tk.RIGHT, fill=tk.Y)
        self.m_sx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_can_d.pack(side=tk.LEFT)
        self.m_can_d.bind("<MouseWheel>", self.on_wheel)
        self.m_can_d.bind("<Button-4>", self.on_wheel)
        self.m_can_d.bind("<Button-5>", self.on_wheel)
        self._load_noise()
        self._sync_weight_bar(init=True)
        divs = rcfg._csv_f(self.m_cfg.get("weight_divs", ""))
        if divs and len(divs) == max(0, self.m_wbar.m_n - 1):
            self.m_wbar.m_divs = divs
            self.m_wbar.redraw()
        self._sync_weight_lab()
        self.rebuild()

    def _selected_gsizes (self):
        return [g for g, var in self.m_g_vars if var.get()]

    def _load_grads (self):
        self.m_grads_by = {}
        self.m_quads_by = {}
        for g, d in self.m_gdir.items():
            grads = gl.load_all(d)
            self.m_grads_by[g] = grads
            self.m_quads_by[g] = gl._cache_quads(grads)

    def _sync_diam_lab (self):
        sel = self._selected_gsizes()
        if not sel:
            self.m_l_diam.config(text="no grad sizes  blue→red  weighted×mate×curve")
            return
        gmax = max(sel)
        tags = "+".join("s%d" % g for g in sel)
        self.m_l_diam.config(
            text="%s max/%d  blue→red  weighted×mate×curve" % (tags, gmax))

    def on_gsize_toggle (self):
        if not self._selected_gsizes():
            messagebox.showwarning("Grad", "Keep at least one size on.", parent=self.m_root)
            for g, var in self.m_g_vars:
                if g == 1:
                    var.set(True)
                    break
        self._sync_diam_lab()
        self._sync_lay_lab()
        self._rebuild_diam()

    def _sync_lay_lab (self):
        parts = ["s%d %.2f" % (g, float(self.m_w_vars[g].get())) for g in self._selected_gsizes()]
        parts.append("add %.2f" % float(self.m_add_var.get()))
        self.m_l_lay.config(text="  ".join(parts))

    def on_layers (self):
        if self.m_lay_win is not None and self.m_lay_win.winfo_exists():
            self.m_lay_win.lift()
            return
        win = tk.Toplevel(self.m_root)
        win.title("Layers")
        win.transient(self.m_root)
        self.m_lay_win = win
        for g, var in self.m_g_vars:
            r = tk.Frame(win)
            r.pack(side=tk.TOP, fill=tk.X, padx=8, pady=2)
            tk.Checkbutton(r, text="s%d" % g, width=4, anchor=tk.W, variable=var,
                           command=self.on_gsize_toggle).pack(side=tk.LEFT)
            self._lay_sld(r, self.m_w_vars[g])
        r = tk.Frame(win)
        r.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(6, 2))
        tk.Label(r, text="Add", width=6, anchor=tk.W).pack(side=tk.LEFT)
        self._lay_sld(r, self.m_add_var)
        tk.Button(win, text="Close", command=win.destroy).pack(side=tk.TOP, anchor=tk.E, padx=8, pady=(4, 8))

    def _lay_sld (self, fr, var):
        s = tk.Scale(fr, from_=0.0, to=1.0, resolution=0.01, orient=tk.HORIZONTAL, length=220,
                     variable=var, command=self.on_lay_slide)
        s.pack(side=tk.LEFT, padx=4)
        s.bind("<ButtonRelease-1>", self.on_lay_done)

    def on_lay_slide (self, _v=None):
        self._sync_lay_lab()

    def on_lay_done (self, _ev=None):
        self._sync_lay_lab()
        self._rebuild_diam()

    def _combined_height (self, arrs, wts):
        sel = self._selected_gsizes()
        if not sel:
            return None, None, 1
        gmax = max(sel)
        heights, masks, scales = [], [], []
        for g in sel:
            p = rn.gsize_params(g)
            h, m = rn.build_diam_height(
                arrs, p["n"], rn.PERIOD, p["w"], p["h"],
                board=self.m_mate, grads=self.m_grads_by[g], quads=self.m_quads_by[g],
                lut=self.m_lut, weights=wts, dx=p["dx"], dy=p["dy"])
            heights.append(h)
            masks.append(m)
            scales.append(float(self.m_w_vars[g].get()))
        out_h, out_m = rn.max_combine_heights(
            heights, masks, scales, float(self.m_add_var.get()))
        return out_h, out_m, gmax

    def _mode_at (self, i):
        if i < 0 or i >= len(self.m_scale_mode):
            return MODE_OFF
        return self.m_scale_mode[i][1].get()

    def _enabled_scales (self):
        out = []
        for s, var in self.m_scale_mode:
            if var.get() != MODE_OFF:
                out.append(s)
        return out

    def _mode_lab (self, s, mode):
        if mode == MODE_EQ:
            return "%.1fe" % s
        if mode == MODE_NORM:
            return "%.1fn" % s
        return "%.1f" % s

    def _enabled_entries (self):
        out = []
        for s, var in self.m_scale_mode:
            mode = var.get()
            if mode != MODE_OFF:
                out.append((s, mode))
        return out

    def _sync_weight_bar (self, init=False):
        entries = self._enabled_entries()
        if not entries:
            entries = [(1.0, MODE_NORM)]
        new_scales = [s for s, _m in entries]
        new_labs = [self._mode_lab(s, m) for s, m in entries]
        if init or not self.m_bar_scales:
            self.m_wbar.set_segments(len(new_labs), new_labs)
            self.m_bar_scales = list(new_scales)
            return
        old = list(self.m_bar_scales)
        for s in list(old):
            if s not in new_scales:
                j = old.index(s)
                self.m_wbar.rem_seg(j)
                del old[j]
        for i, s in enumerate(new_scales):
            if s not in old:
                self.m_wbar.add_seg(i, new_labs[i])
                old.insert(i, s)
            else:
                j = old.index(s)
                if j < len(self.m_wbar.m_labs):
                    self.m_wbar.m_labs[j] = new_labs[i]
        self.m_bar_scales = list(new_scales)
        self.m_wbar.set_labels(new_labs)

    def _sync_weight_lab (self):
        parts = []
        for i, s in enumerate(rn.SCALES):
            mode = self._mode_at(i)
            if mode == MODE_OFF:
                continue
            w = self.m_weights[i] if i < len(self.m_weights) else 0.0
            parts.append("%s:%.2f" % (self._mode_lab(s, mode), w))
        self.m_l_w.config(text="  ".join(parts))

    def on_cycle_mode (self, i):
        s, var = self.m_scale_mode[i]
        cur = var.get()
        nxt = MODE_OPTS[(MODE_OPTS.index(cur) + 1) % len(MODE_OPTS)]
        if nxt == MODE_OFF:
            others = [v.get() != MODE_OFF for j, (_s, v) in enumerate(self.m_scale_mode) if j != i]
            if not any(others):
                messagebox.showwarning("Scales", "Keep at least one scale on.", parent=self.m_root)
                return
        var.set(nxt)
        self.m_mode_btn[i].config(text=nxt)
        self._sync_weight_bar()
        self._rebuild_tile()

    def on_update_weights (self):
        en = self._enabled_scales()
        if not en:
            messagebox.showwarning("Scales", "Enable at least one scale.", parent=self.m_root)
            return
        divs = self.m_wbar.get_divs()
        local = rn.weights_from_dividers(divs, len(en))
        full = [0.0] * len(rn.SCALES)
        j = 0
        for i, s in enumerate(rn.SCALES):
            if s in en and j < len(local):
                full[i] = local[j]
                j += 1
        self.m_weights = full
        self._sync_weight_lab()
        self._rebuild_tile()
        self._rebuild_diam()

    def _active_arrs_w (self):
        raw = list(self.m_weights)
        if len(raw) != len(rn.SCALES):
            raw = [1.0 / float(len(rn.SCALES))] * len(rn.SCALES)
            self.m_weights = raw
        arrs, wts = [], []
        for i, s in enumerate(rn.SCALES):
            mode = self._mode_at(i)
            if mode == MODE_OFF:
                continue
            w = raw[i] if i < len(raw) else 0.0
            if w <= 0.0:
                continue
            src = self.m_layers_eq if mode == MODE_EQ else self.m_layers
            if i >= len(src):
                continue
            arrs.append(src[i][1])
            wts.append(w)
        wsum = sum(wts)
        if wsum <= 1e-12:
            return [], []
        return arrs, [w / wsum for w in wts]

    def _blend_tile (self):
        arrs, wts = self._active_arrs_w()
        if not arrs:
            return self.m_arr, 0
        acc = np.zeros(arrs[0].shape, dtype=np.float64)
        for a, w in zip(arrs, wts):
            acc += np.asarray(a, dtype=np.float64) * float(w)
        return acc, len(arrs)

    def _load_noise (self):
        self.m_layers = rn.cached_layers(self.m_seed, rn.TILE, rn.FREQ, rn.SCALES, False)
        self.m_layers_eq = rn.cached_layers(self.m_seed, rn.TILE, rn.FREQ, rn.SCALES, True)
        self.m_arr = None
        for s, arr, grads, freq in self.m_layers:
            if abs(s - 1.0) < 1e-9:
                self.m_arr = arr
                break
        if self.m_arr is None and self.m_layers:
            self.m_arr = self.m_layers[0][1]

    def on_reseed (self):
        self.m_seed += 1
        self.m_l_seed.config(text="seed %d" % self.m_seed)
        self._load_noise()
        self.rebuild()

    def on_reload_mate (self):
        self.m_mate_name = mb.get_active()
        self.m_mate = mb.load_board(self.m_mate_name)
        self.m_l_mate.config(text="mate %s" % self.m_mate_name)
        self._rebuild_diam()

    def on_curve (self):
        if self.m_curve_win is not None:
            try:
                if self.m_curve_win.m_win.winfo_exists():
                    self.m_curve_win.m_win.lift()
                    return
            except Exception:
                pass
        self.m_curve_win = CurveWin(self, self.m_curve, self.on_curve_done, title="Noise Tone Curve")

    def on_curve_done (self, name):
        self.m_curve = name
        self.m_l_curve.config(text="curve %s" % name)
        self.m_lut = rn.bake_curve_lut(curve_lib.load_line(name))
        self._rebuild_diam()

    def on_rebake (self):
        self.m_curve = curve_lib.get_active()
        self.m_l_curve.config(text="curve %s" % self.m_curve)
        self.m_lut = rn.bake_curve_lut(curve_lib.load_line(self.m_curve))
        self.m_mate_name = mb.get_active()
        self.m_mate = mb.load_board(self.m_mate_name)
        self.m_l_mate.config(text="mate %s" % self.m_mate_name)
        self._rebuild_diam()

    def on_z_slide (self, _v=None):
        self.m_l_z.config(text="%.2f" % float(self.m_z_var.get()))

    def on_z_preview (self):
        try:
            arrs, wts = self._active_arrs_w()
            height, mask, gmax = self._combined_height(arrs, wts)
            if height is None:
                return
            hs = rn.z_height_scale(self.m_z_var.get(), gmax)
            rn.show_z_preview(height, mask, rn.FABRIC, height_scale=hs, gsize=gmax)
        except Exception as ex:
            messagebox.showerror("Z Preview", str(ex), parent=self.m_root)

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self._draw_diam()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self._draw_diam()

    def on_wheel (self, ev):
        if getattr(ev, "num", None) == 4 or getattr(ev, "delta", 0) > 0:
            self.on_zoom_in()
        elif getattr(ev, "num", None) == 5 or getattr(ev, "delta", 0) < 0:
            self.on_zoom_out()

    def on_save (self):
        path, paths, arr, grads = rn.save_tile(seed=self.m_seed)
        self._load_noise()
        self.rebuild()
        msg = "Saved scale 1.0\n%s\n\nAll scales:\n%s" % (path, "\n".join(paths))
        messagebox.showinfo("Rect Noise", msg, parent=self.m_root)

    def on_save_diam (self):
        arrs, wts = self._active_arrs_w()
        height, mask, _gmax = self._combined_height(arrs, wts)
        if height is None:
            return
        img = rn.sheet_from_height(height, mask, self.m_diam_cmap)
        path = rn.DIAM_PATH
        ensure_dir(os.path.dirname(path))
        img.save(path)
        self.m_diam = img
        self._draw_diam()
        messagebox.showinfo("Diam Noise", "Saved\n%s" % path, parent=self.m_root)

    def collect_cfg (self):
        d = rcfg.default_cfg()
        d.update(self.m_cfg)
        d["seed"] = str(int(self.m_seed))
        d["zoom"] = str(int(self.m_zoom))
        d["mate"] = self.m_mate_name
        d["curve"] = self.m_curve
        d["add_back"] = "%.10g" % float(self.m_add_var.get())
        d["z_scale"] = "%.10g" % float(self.m_z_var.get())
        d["z_scale_min"] = "%.10g" % float(self.m_z_sld.cget("from"))
        d["z_scale_max"] = "%.10g" % float(self.m_z_sld.cget("to"))
        d["diam_cmap"] = self.m_diam_cmap
        d["diam_view_max_w"] = str(int(self.m_diam_max_w))
        d["diam_view_max_h"] = str(int(self.m_diam_max_h))
        d["tile"] = str(rn.TILE)
        d["view"] = str(rn.VIEW)
        d["freq"] = str(rn.FREQ)
        d["scales"] = ",".join("%.1f" % s for s in rn.SCALES)
        d["period"] = str(rn.PERIOD)
        d["diam_n"] = str(rn.DIAM_N)
        d["lut_n"] = str(rn.LUT_N)
        d["gsizes"] = ",".join(str(g) for g in rn.GSIZES)
        d["z_ref_w"] = str(rn.Z_REF_W)
        d["fabric"] = rn.FABRIC
        d["noise_path"] = rn.NOISE_PATH
        d["diam_path"] = rn.DIAM_PATH
        d["noise_dir"] = rn.NOISE_DIR
        d["noise_dir_s2"] = rn.NOISE_DIR_S2
        d["noise_dir_s4"] = rn.NOISE_DIR_S4
        for tag, seed, _d in rn.NOISE_SETS:
            d["noise_set_%d_seed" % tag] = str(int(seed))
        d["grad_dir_s1"] = self.m_gdir.get(1, d.get("grad_dir_s1", ""))
        d["grad_dir_s2"] = self.m_gdir.get(2, d.get("grad_dir_s2", ""))
        d["grad_dir_s4"] = self.m_gdir.get(4, d.get("grad_dir_s4", ""))
        d["z_cam_azimuth"] = str(rn.Z_CAM_AZIMUTH)
        d["z_cam_elevation"] = str(rn.Z_CAM_ELEVATION)
        d["z_cam_parallel_scale"] = str(rn.Z_CAM_PARALLEL_SCALE)
        d["z_mesh_z_mult"] = str(rn.Z_MESH_Z_MULT)
        d["z_plot_w"] = str(rn.Z_PLOT_W)
        d["z_plot_h"] = str(rn.Z_PLOT_H)
        d["z_bg"] = rn.Z_BG
        d["light_distance_mult"] = str(rn.LIGHT_DISTANCE_MULT)
        d["light_intensity"] = str(rn.LIGHT_INTENSITY)
        d["light_dir"] = "%g,%g,%g" % tuple(rn.DEF_LIGHT_DIR)
        d["mode_off"] = MODE_OFF
        d["mode_norm"] = MODE_NORM
        d["mode_eq"] = MODE_EQ
        d["zoom_min"] = str(ZOOM_MIN)
        d["zoom_max"] = str(ZOOM_MAX)
        d["bar_h"] = str(BAR_H)
        d["thumb_r"] = str(THUMB_R)
        d["track_h"] = str(TRACK_H)
        d["weight_bar_pad"] = str(self.m_wbar.m_pad)
        for g, var in self.m_g_vars:
            d["grad_s%d" % g] = "1" if var.get() else "0"
            d["layer_w_s%d" % g] = "%.10g" % float(self.m_w_vars[g].get())
        for i, s in enumerate(rn.SCALES):
            tag = rcfg._scale_tag(s)
            d["scale_mode_%s" % tag] = self._mode_at(i)
            w = self.m_weights[i] if i < len(self.m_weights) else 0.0
            d["weight_%s" % tag] = "%.10g" % float(w)
        d["weight_divs"] = ",".join("%.10g" % u for u in self.m_wbar.get_divs())
        return d

    def on_save_cfg (self):
        name = simpledialog.askstring(
            "Save Cfg", "Config name:", initialvalue=self.m_cfg_name, parent=self.m_root)
        if not name:
            return
        path = rcfg.save_named(name, self.collect_cfg())
        self.m_cfg_name = os.path.splitext(os.path.basename(path))[0]
        self.m_cfg_path = path
        self.m_cfg = rcfg.read_cfg(path)
        self.m_l_cfg.config(text=self.m_cfg_name)
        self.m_root.title("Rect Perlin → Diamond + Mate × Curve  [%s]" % self.m_cfg_name)
        messagebox.showinfo("Save Cfg", "Wrote\n%s" % path, parent=self.m_root)

    def _size_txt (self):
        return "Size %d/%d" % (rn.PERIOD, rcfg._i(self.m_cfg, "mate_n", rn.PERIOD))

    def on_size (self):
        win = tk.Toplevel(self.m_root)
        win.title("Size")
        win.transient(self.m_root)
        p_var = tk.IntVar(value=rn.PERIOD)
        m_var = tk.IntVar(value=rcfg._i(self.m_cfg, "mate_n", rn.PERIOD))
        row = tk.Frame(win)
        row.pack(side=tk.TOP, padx=8, pady=(8, 4))
        for g in (1, 2, 4):
            tk.Button(row, text="s%d" % g, width=4,
                      command=lambda n=4 * g: (p_var.set(n), m_var.set(n))).pack(side=tk.LEFT, padx=2)
        for lab, var in (("Period", p_var), ("Mate N", m_var)):
            r = tk.Frame(win)
            r.pack(side=tk.TOP, fill=tk.X, padx=8, pady=2)
            tk.Label(r, text=lab, width=8, anchor=tk.W).pack(side=tk.LEFT)
            tk.Spinbox(r, from_=1, to=64, width=6, textvariable=var).pack(side=tk.LEFT)
        bot = tk.Frame(win)
        bot.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(4, 8))
        tk.Button(bot, text="Apply", command=lambda: self.on_size_set(win, p_var, m_var)).pack(side=tk.LEFT, padx=2)
        tk.Button(bot, text="Cancel", command=win.destroy).pack(side=tk.RIGHT, padx=2)

    def on_size_set (self, win, p_var, m_var):
        try:
            p, m = int(p_var.get()), int(m_var.get())
        except (tk.TclError, ValueError):
            p, m = 0, 0
        if p < 1 or m < 1:
            messagebox.showerror("Size", "Period and Mate N must be positive integers", parent=win)
            return
        rn.PERIOD = p
        self.m_cfg["period"] = str(p)
        self.m_cfg["mate_n"] = str(m)
        self.m_b_size.config(text=self._size_txt())
        win.destroy()
        self._rebuild_diam()

    def on_load_menu (self):
        m = self.m_mn_load
        m.delete(0, tk.END)
        names = []
        if os.path.isdir(rcfg.CFG_DIR):
            ext = rcfg.CFG_EXT
            names = sorted(f[:-len(ext)] for f in os.listdir(rcfg.CFG_DIR) if f.endswith(ext))
        for n in names:
            m.add_command(label=n, command=lambda n=n: self.on_load_cfg(n))

    def on_load_cfg (self, name):
        msg = "Load %s?\nUnsaved changes to %s are lost." % (name, self.m_cfg_name)
        if not messagebox.askyesno("Load Cfg", msg, parent=self.m_root):
            return
        self.m_next = name
        self.m_root.destroy()

    def _rebuild_tile (self):
        arr, n = self._blend_tile()
        if arr is None:
            return
        self.m_l_tile.config(text="400x400 aggregate (%d scales)  →  800x800 (2x2)" % max(1, n))
        self.m_img = rn.build_view(arr, rn.VIEW, rn.TILE)
        self.m_can.delete("all")
        self.m_photo = ImageTk.PhotoImage(self.m_img)
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)
        self.m_can.create_line(rn.TILE, 0, rn.TILE, rn.VIEW, fill="#cc4444", width=1)
        self.m_can.create_line(0, rn.TILE, rn.VIEW, rn.TILE, fill="#cc4444", width=1)

    def rebuild (self):
        self._rebuild_tile()
        self._rebuild_diam()

    def _rebuild_diam (self):
        arrs, wts = self._active_arrs_w()
        if not arrs:
            return
        height, mask, _gmax = self._combined_height(arrs, wts)
        if height is None:
            return
        self.m_diam = rn.sheet_from_height(height, mask, self.m_diam_cmap)
        self._draw_diam()

    def _draw_diam (self):
        if self.m_diam is None:
            return
        z = int(self.m_zoom)
        self.m_l_zoom.config(text="x%d" % z)
        w, h = self.m_diam.size
        view = self.m_diam if z <= 1 else self.m_diam.resize((w * z, h * z), Image.NEAREST)
        vw, vh = view.size
        self.m_can_d.config(
            width=min(vw, self.m_diam_max_w), height=min(vh, self.m_diam_max_h))
        self.m_can_d.delete("all")
        self.m_photo_d = ImageTk.PhotoImage(view)
        self.m_can_d.create_image(0, 0, image=self.m_photo_d, anchor=tk.NW)
        self.m_can_d.config(scrollregion=(0, 0, vw, vh))

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    name = rcfg.DEFAULT_NAME
    if len(sys.argv) > 1 and sys.argv[1].strip():
        name = sys.argv[1].strip()
    while name:
        view = RectNoiseView(name)
        view.run()
        name = view.m_next

#================================================================================================================================#
