#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import numpy as np

from header import (
    ANCHOR_DIAMOND, ANCHOR_ROUND_DIAMOND, ANCHOR_MIN_ELLIPS, ANCHOR_MAX_ELLIPS,
    ANCHOR_NS_ELLIPS, ANCHOR_ORDER, ANCHOR_LABS, CURVE_DEFAULT)
from common import (
    peak_overlay, combine, norm_peak, smooth_height, bake_dual_z, border_stripes, to_png,
    diam_pts, in_diam, in_round_diam, in_ellip_min, in_ellip_max, in_ns_ellip, ns_ellip_pts,
    round_diam_pts, mate_mask_names, mate_mask_from_name, mate_mask_name)
import curve as curve_lib
import border_curve as border_lib
from curve_win import CurveWin

from overlay.state import State

#================================================================================================================================#
#=> - Mode -
#================================================================================================================================#

class Mode:
    def __init__ (self, app):
        self.m_app = app
        self.m_st = State()
        self.m_fr = None
        self.m_l_pk = None
        self.m_b_anch = None
        self.m_curve_var = None
        self.m_curve_dd = None
        self.m_view = None
        self.m_photo = None
        self.m_prev_photo = None
        self.m_dirty = True
        self.m_curve_win = None

    def nst (self):
        return self.m_app.m_modes["noise"].m_st

    def build (self, parent):
        self.m_fr = tk.Frame(parent)
        tk.Label(self.m_fr, text="Click peak on diamond").pack(side=tk.LEFT, padx=2)
        self.m_l_pk = tk.Label(self.m_fr, text="", width=22, relief=tk.SUNKEN)
        self.m_l_pk.pack(side=tk.LEFT, padx=4)
        self.m_view = tk.StringVar(value="combined")
        tk.Radiobutton(self.m_fr, text="Overlay", variable=self.m_view, value="overlay",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Radiobutton(self.m_fr, text="Noise", variable=self.m_view, value="noise",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Radiobutton(self.m_fr, text="Combined", variable=self.m_view, value="combined",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Radiobutton(self.m_fr, text="Border", variable=self.m_view, value="border",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Label(self.m_fr, text="Mate").pack(side=tk.LEFT, padx=(8, 2))
        self.m_mate_v = tk.StringVar(value=self.m_st.m_mate_name)
        self.m_mate_dd = ttk.Combobox(
            self.m_fr, textvariable=self.m_mate_v, values=mate_mask_names(), width=6, state="readonly")
        self.m_mate_dd.pack(side=tk.LEFT, padx=2)
        self.m_mate_dd.bind("<<ComboboxSelected>>", self.on_mate)
        aw = max(len(ANCHOR_LABS[k]) for k in ANCHOR_ORDER)
        self.m_b_anch = tk.Button(
            self.m_fr, text=ANCHOR_LABS[ANCHOR_DIAMOND], width=aw, command=self.on_anch)
        self.m_b_anch.pack(side=tk.LEFT, padx=8)
        tk.Label(self.m_fr, text="Line").pack(side=tk.LEFT, padx=(8, 2))
        names = curve_lib.list_lines()
        self.m_st.m_curve = curve_lib.get_active()
        if self.m_st.m_curve not in names:
            self.m_st.m_curve = names[0] if names else CURVE_DEFAULT
        self.m_curve_var = tk.StringVar(value=self.m_st.m_curve)
        self.m_curve_dd = ttk.Combobox(
            self.m_fr, textvariable=self.m_curve_var, values=names, width=14, state="readonly")
        self.m_curve_dd.pack(side=tk.LEFT, padx=2)
        self.m_curve_dd.bind("<<ComboboxSelected>>", self.on_curve)
        tk.Button(self.m_fr, text="Edit Line", command=self.on_edit_line).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Rebuild", command=self.on_rebuild).pack(side=tk.LEFT, padx=2)
        self._anch_lab()
        return self.m_fr

    def show (self):
        self.m_fr.pack(side=tk.LEFT, fill=tk.X)
        self.bind()
        if self.nst().m_tile is None:
            self.m_app.m_modes["noise"]._load()
            self.m_app.m_modes["noise"].on_samp()
        self._refresh_curves()
        self.rebuild()
        self.sync()
        self.draw()

    def hide (self):
        self.unbind()
        self.m_fr.pack_forget()
        self.m_photo = None
        self.m_prev_photo = None

    def bind (self):
        c = self.m_app.m_edit
        c.bind("<ButtonPress-1>", self.on_down)

    def unbind (self):
        self.m_app.m_edit.unbind("<ButtonPress-1>")

    def mark_dirty (self):
        self.m_dirty = True
        self.m_app.m_modes["lift"].mark_dirty()
        self.m_app.m_modes["texture"].mark_dirty()

    def sync (self):
        self.m_l_pk.config(text="peak=%.1f,%.1f" % (self.m_st.m_px, self.m_st.m_py))
        self._anch_lab()
        if self.m_curve_var is not None:
            self.m_curve_var.set(self.m_st.m_curve)

    def _anch_lab (self):
        if self.m_b_anch is None:
            return
        self.m_b_anch.config(text=ANCHOR_LABS.get(self.m_st.m_anchor, ANCHOR_LABS[ANCHOR_DIAMOND]))

    def _refresh_curves (self):
        names = curve_lib.list_lines()
        self.m_st.m_curve = curve_lib.get_active()
        if self.m_st.m_curve not in names and names:
            self.m_st.m_curve = names[0]
        if self.m_curve_dd is not None:
            self.m_curve_dd["values"] = names
            self.m_curve_var.set(self.m_st.m_curve)

    def on_curve (self, ev=None):
        name = self.m_curve_var.get()
        if not name:
            return
        self.m_st.m_curve = name
        curve_lib.set_active(name)
        self.m_dirty = True
        self.rebuild()
        self.draw()

    def on_edit_line (self):
        def done (name):
            self.m_st.m_curve = name
            self._refresh_curves()
            self.m_dirty = True
            self.rebuild()
            self.draw()
        self.m_curve_win = CurveWin(self.m_app, self.m_st.m_curve, done)

    def on_anch (self):
        try:
            i = ANCHOR_ORDER.index(self.m_st.m_anchor)
        except ValueError:
            i = 0
        self.m_st.m_anchor = ANCHOR_ORDER[(i + 1) % len(ANCHOR_ORDER)]
        self._anch_lab()
        self.m_dirty = True
        self.rebuild()
        self.draw()

    def on_rebuild (self):
        self.m_dirty = True
        self.rebuild()
        self.draw()

    def on_mate (self, _ev=None):
        name = self.m_mate_v.get()
        self.m_st.m_mate = mate_mask_from_name(name)
        self.m_st.m_mate_name = mate_mask_name(self.m_st.m_mate)
        self.m_mate_v.set(self.m_st.m_mate_name)
        self.m_dirty = True
        self.rebuild()
        self.draw()

    def _z_scales (self):
        lst = self.m_app.m_modes["lift"].m_st
        sz = float(self.m_app.m_ssize)
        return float(lst.m_scale) * sz, float(lst.m_bscale)

    def bake_out (self):
        st = self.m_st
        if st.m_body_h is None or st.m_bord is None or st.m_mask is None:
            return
        bz, rz = self._z_scales()
        out = bake_dual_z(st.m_body_h, st.m_bord, st.m_mask, bz, rz)
        st.m_out = smooth_height(out, st.m_mask)

    def _peak_ok (self, tx, ty):
        tw, th = self.m_app.spr_wh()
        if self.m_st.m_anchor == ANCHOR_MAX_ELLIPS:
            return in_ellip_max(tx, ty, tw, th)
        if self.m_st.m_anchor == ANCHOR_MIN_ELLIPS:
            return in_ellip_min(tx, ty, tw, th)
        if self.m_st.m_anchor == ANCHOR_NS_ELLIPS:
            return in_ns_ellip(tx, ty, tw, th)
        if self.m_st.m_anchor == ANCHOR_ROUND_DIAMOND:
            return in_round_diam(tx, ty, tw, th)
        return in_diam(tx, ty, tw, th)

    def on_down (self, ev):
        tx, ty = self.m_app.to_tile(ev.x, ev.y)
        if not self._peak_ok(tx, ty):
            return
        self.m_st.m_px = tx
        self.m_st.m_py = ty
        self.m_st.m_has = True
        self.m_dirty = True
        self.rebuild()
        self.sync()
        self.draw()

    def rebuild (self):
        if not self.m_dirty and self.m_st.m_out is not None:
            return
        tw, th = self.m_app.spr_wh()
        line = curve_lib.load_line(self.m_st.m_curve)
        ov, mask = peak_overlay(
            self.m_st.m_px, self.m_st.m_py, tw, th, self.m_st.m_anchor, line)
        self.m_st.m_ov = ov
        self.m_st.m_mask = mask
        nst = self.nst()
        nm = self.m_app.m_modes["noise"]
        if nm.m_field is not None:
            nm.on_samp()
        if nst.m_tile is None or nst.m_tile.shape != (th, tw):
            body = norm_peak(ov, mask)
        else:
            body = combine(nst.m_tile, ov, mask)
        bname = self.m_app.m_modes["border"].m_st.m_curve
        bpts = border_lib.load_line(bname)
        bord, _ = border_stripes(
            bpts, tw, th, reps=self.m_app.m_ssize, mate_mask=self.m_st.m_mate)
        self.m_st.m_body_h = body
        self.m_st.m_bord = bord
        self.bake_out()
        self.m_dirty = False
        self.m_app.m_modes["lift"].mark_dirty()
        self.m_app.auto_save_height()

    def _show_arr (self, arr, mask):
        c = self.m_app.m_edit
        c.delete("geom")
        png = to_png(arr, mask)
        ew = int(c.cget("width"))
        eh = int(c.cget("height"))
        big = png.resize((ew, eh), Image.NEAREST)
        self.m_photo = ImageTk.PhotoImage(big)
        c.create_image(0, 0, image=self.m_photo, anchor=tk.NW, tags="geom")
        gs = self.m_app.m_guide_s
        tw, th = self.m_app.spr_wh()
        ecx = self.m_app.m_edit_w * 0.5
        ecy = self.m_app.m_edit_h * 0.5
        pts = diam_pts(ecx, ecy, tw * gs, th * gs)
        c.create_polygon(*pts, outline="#666666", fill="", width=1, tags="geom")
        if self.m_st.m_anchor == ANCHOR_MIN_ELLIPS:
            rw = (tw * 0.5 / (2.0 ** 0.5)) * gs
            rh = (th * 0.5 / (2.0 ** 0.5)) * gs
            c.create_oval(ecx - rw, ecy - rh, ecx + rw, ecy + rh, outline="#88aacc", width=1, tags="geom")
        elif self.m_st.m_anchor == ANCHOR_MAX_ELLIPS:
            rw = tw * 0.5 * gs
            rh = th * 0.5 * gs
            c.create_oval(ecx - rw, ecy - rh, ecx + rw, ecy + rh, outline="#88aacc", width=1, tags="geom")
        elif self.m_st.m_anchor == ANCHOR_NS_ELLIPS:
            hp = ns_ellip_pts(ecx, ecy, tw * gs, th * gs)
            c.create_polygon(*hp, outline="#88aacc", fill="", width=1, tags="geom")
        elif self.m_st.m_anchor == ANCHOR_ROUND_DIAMOND:
            hp = round_diam_pts(ecx, ecy, tw * gs, th * gs)
            c.create_polygon(*hp, outline="#88aacc", fill="", width=1, tags="geom")
        ex = ecx + (self.m_st.m_px - tw * 0.5) * gs
        ey = ecy + (self.m_st.m_py - th * 0.5) * gs
        s = 6
        c.create_line(ex - s, ey - s, ex + s, ey + s, fill="#ff0000", width=2, tags="geom")
        c.create_line(ex - s, ey + s, ex + s, ey - s, fill="#ff0000", width=2, tags="geom")

    def draw (self):
        self.rebuild()
        view = self.m_view.get()
        nst = self.nst()
        if view == "overlay":
            self._show_arr(self.m_st.m_ov, self.m_st.m_mask)
        elif view == "noise" and nst.m_tile is not None:
            self._show_arr(nst.m_tile, nst.m_mask if nst.m_mask is not None else self.m_st.m_mask)
        elif view == "border" and self.m_st.m_bord is not None:
            self._show_arr(self.m_st.m_bord, self.m_st.m_mask)
        else:
            self._show_arr(self.m_st.m_out, self.m_st.m_mask)
        self.m_app.draw_prev_height(self.m_st)

#================================================================================================================================#
