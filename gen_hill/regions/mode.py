#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os
import tkinter as tk
from PIL import Image, ImageTk
import numpy as np

from header import (MAGENTA, COL_BASE, COL_FACE, COL_PEAK, SHADOW_DARK_MIN, SHADOW_DARK_MAX)
from common import diam_pts, ensure_dir
from tile_win import open_tile_preview
from regions.state import State

#================================================================================================================================#
#=> - Mode -
#================================================================================================================================#

class Mode:
    def __init__ (self, app):
        self.m_app = app
        self.m_st = State()
        self.m_fr = None
        self.m_bf_v = None
        self.m_fp_v = None
        self.m_tbf_e = None
        self.m_tfp_e = None
        self.m_dark_v = None
        self.m_src = None
        self.m_photo = None
        self.m_prev_photo = None
        self.m_syncing = False

    def ost (self):
        return self.m_app.m_modes["overlay"].m_st

    def lst (self):
        return self.m_app.m_modes["lift"].m_st

    def build (self, parent):
        self.m_fr = tk.Frame(parent)
        tk.Label(self.m_fr, text="BF").pack(side=tk.LEFT, padx=(2, 2))
        self.m_bf_v = tk.IntVar(value=self.m_st.m_bf)
        tk.Scale(self.m_fr, from_=0, to=255, orient=tk.HORIZONTAL, variable=self.m_bf_v,
                 length=110, showvalue=1, command=self.on_lim).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="FP").pack(side=tk.LEFT, padx=(6, 2))
        self.m_fp_v = tk.IntVar(value=self.m_st.m_fp)
        tk.Scale(self.m_fr, from_=0, to=255, orient=tk.HORIZONTAL, variable=self.m_fp_v,
                 length=110, showvalue=1, command=self.on_lim).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="tBF").pack(side=tk.LEFT, padx=(6, 2))
        self.m_tbf_e = tk.Entry(self.m_fr, width=4)
        self.m_tbf_e.pack(side=tk.LEFT)
        self.m_tbf_e.insert(0, str(self.m_st.m_tbf))
        self.m_tbf_e.bind("<Return>", self.on_trans)
        self.m_tbf_e.bind("<FocusOut>", self.on_trans)
        tk.Label(self.m_fr, text="tFP").pack(side=tk.LEFT, padx=(6, 2))
        self.m_tfp_e = tk.Entry(self.m_fr, width=4)
        self.m_tfp_e.pack(side=tk.LEFT)
        self.m_tfp_e.insert(0, str(self.m_st.m_tfp))
        self.m_tfp_e.bind("<Return>", self.on_trans)
        self.m_tfp_e.bind("<FocusOut>", self.on_trans)
        self.m_src = tk.StringVar(value="height")
        tk.Radiobutton(self.m_fr, text="Height", variable=self.m_src, value="height",
                       command=self.draw).pack(side=tk.LEFT, padx=(8, 2))
        tk.Radiobutton(self.m_fr, text="Lift Z", variable=self.m_src, value="liftz",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Radiobutton(self.m_fr, text="Shaded", variable=self.m_src, value="shaded",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Label(self.m_fr, text="Dark").pack(side=tk.LEFT, padx=(8, 2))
        self.m_dark_v = tk.DoubleVar(value=self.m_st.m_dark)
        tk.Scale(self.m_fr, from_=SHADOW_DARK_MIN, to=SHADOW_DARK_MAX, resolution=0.01,
                 orient=tk.HORIZONTAL, variable=self.m_dark_v, length=100, command=self.on_dark).pack(side=tk.LEFT)
        tk.Button(self.m_fr, text="Tile Preview", command=self.on_tiles).pack(side=tk.LEFT, padx=8)
        return self.m_fr

    def on_tiles (self):
        img = self._make()
        self.m_st.m_img = img
        open_tile_preview(self.m_app, img, "Regions Tile Preview")

    def show (self):
        self.m_fr.pack(side=tk.LEFT, fill=tk.X)
        if self.ost().m_out is None:
            self.m_app.m_modes["overlay"].rebuild()
        self.sync()
        self.draw()

    def hide (self):
        self.m_fr.pack_forget()
        self.m_photo = None
        self.m_prev_photo = None

    def sync (self):
        self.m_syncing = True
        self.m_st.clamp()
        self.m_bf_v.set(int(self.m_st.m_bf))
        self.m_fp_v.set(int(self.m_st.m_fp))
        self.m_tbf_e.delete(0, tk.END)
        self.m_tbf_e.insert(0, str(self.m_st.m_tbf))
        self.m_tfp_e.delete(0, tk.END)
        self.m_tfp_e.insert(0, str(self.m_st.m_tfp))
        self.m_dark_v.set(float(self.m_st.m_dark))
        self.m_syncing = False

    def on_lim (self, _v=None):
        if self.m_syncing:
            return
        self.m_st.m_bf = int(self.m_bf_v.get())
        self.m_st.m_fp = int(self.m_fp_v.get())
        self.m_st.clamp()
        self.sync()
        self._persist()
        self.draw()

    def on_trans (self, ev=None):
        if self.m_syncing:
            return
        try:
            self.m_st.m_tbf = int(self.m_tbf_e.get().strip())
        except ValueError:
            self.m_st.m_tbf = 0
        try:
            self.m_st.m_tfp = int(self.m_tfp_e.get().strip())
        except ValueError:
            self.m_st.m_tfp = 0
        self.m_st.clamp()
        self.sync()
        self._persist()
        self.draw()

    def on_dark (self, _v=None):
        if self.m_syncing:
            return
        self.m_st.m_dark = float(self.m_dark_v.get())
        self.m_st.clamp()
        self.m_app.m_modes["texture"].mark_dirty()
        self._persist()
        self.draw()

    def _persist (self):
        d = self.m_app.save_dir()
        ensure_dir(d)
        fp = open(os.path.join(d, "parts.txt"), "w")
        self.m_st.clamp()
        fp.write("%d %d %d %d %.6f\n" % (
            self.m_st.m_bf, self.m_st.m_fp, self.m_st.m_tbf, self.m_st.m_tfp, self.m_st.m_dark))
        fp.close()
        if self.m_st.m_img is not None:
            self.m_st.m_img.save(os.path.join(d, "regions.png"))

    def _colorize (self, gray, mask=None):
        a = np.array(gray)
        if a.ndim == 2:
            g = a
            alpha = mask if mask is not None else np.full(g.shape, 255, dtype=np.uint8)
        else:
            g = a[:, :, 0]
            alpha = a[:, :, 3] if a.shape[2] >= 4 else np.full(g.shape[:2], 255, dtype=np.uint8)
            if mask is not None:
                alpha = np.where(mask > 0, alpha, 0).astype(np.uint8)
        h, w = g.shape
        out = np.zeros((h, w, 4), dtype=np.uint8)
        for y in range(h):
            for x in range(w):
                if alpha[y, x] == 0:
                    out[y, x] = (MAGENTA[0], MAGENTA[1], MAGENTA[2], 255)
                    continue
                wb, wf, wp = self.m_st.weights(int(g[y, x]))
                r = wb * COL_BASE[0] + wf * COL_FACE[0] + wp * COL_PEAK[0]
                gc = wb * COL_BASE[1] + wf * COL_FACE[1] + wp * COL_PEAK[1]
                b = wb * COL_BASE[2] + wf * COL_FACE[2] + wp * COL_PEAK[2]
                out[y, x] = (int(r + 0.5), int(gc + 0.5), int(b + 0.5), 255)
        return Image.fromarray(out, "RGBA")

    def _shade (self, color_img, shadow_img):
        c = np.array(color_img)
        s = np.array(shadow_img.convert("RGBA"))
        if s.shape[0] != c.shape[0] or s.shape[1] != c.shape[1]:
            s = np.array(shadow_img.resize((c.shape[1], c.shape[0]), Image.BILINEAR).convert("RGBA"))
        out = c.copy()
        mag = ((c[:, :, 0] == MAGENTA[0]) & (c[:, :, 1] == MAGENTA[1]) &
               (c[:, :, 2] == MAGENTA[2]))
        op = (c[:, :, 3] > 0) & (s[:, :, 3] > 0) & (~mag)
        if np.any(op):
            sh = s[:, :, 0].astype(np.float32) / 255.0
            dark = float(self.m_st.m_dark)
            f = 1.0 - dark * (1.0 - sh)
            for i in range(3):
                ch = out[:, :, i].astype(np.float32)
                ch[op] = ch[op] * f[op]
                out[:, :, i] = np.clip(ch + 0.5, 0, 255).astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    def _make (self, src=None):
        if src is None:
            src = self.m_src.get()
        if src == "height":
            ost = self.ost()
            if ost.m_out is None or ost.m_mask is None:
                return None
            return self._colorize(ost.m_out, ost.m_mask)
        lst = self.lst()
        if lst.m_zimg is None:
            self.m_app.m_modes["lift"].ensure(False)
            lst = self.lst()
        if lst.m_zimg is None:
            return None
        colored = self._colorize(lst.m_zimg)
        if src == "liftz":
            return colored
        if lst.m_shadow is None:
            self.m_app.m_modes["lift"].ensure(True)
            lst = self.lst()
        if lst.m_shadow is None:
            return colored
        return self._shade(colored, lst.m_shadow)

    def draw (self):
        c = self.m_app.m_edit
        c.delete("geom")
        img = self._make()
        self.m_st.m_img = img
        if img is None:
            self.m_app.draw_prev_regions(None)
            return
        self._persist()
        ew = int(c.cget("width"))
        eh = int(c.cget("height"))
        if self.m_src.get() == "height":
            big = img.resize((ew, eh), Image.NEAREST)
            self.m_photo = ImageTk.PhotoImage(big)
            c.create_image(0, 0, image=self.m_photo, anchor=tk.NW, tags="geom")
            gs = self.m_app.m_guide_s
            tw, th = self.m_app.spr_wh()
            pts = diam_pts(self.m_app.m_edit_w * 0.5, self.m_app.m_edit_h * 0.5, tw * gs, th * gs)
            c.create_polygon(*pts, outline="#666666", fill="", width=1, tags="geom")
        else:
            sc = min(ew / float(img.size[0]), eh / float(img.size[1]))
            dw, dh = max(1, int(img.size[0] * sc)), max(1, int(img.size[1] * sc))
            big = img.resize((dw, dh), Image.NEAREST)
            ox, oy = (ew - dw) // 2, (eh - dh) // 2
            self.m_photo = ImageTk.PhotoImage(big)
            c.create_image(ox, oy, image=self.m_photo, anchor=tk.NW, tags="geom")
        self.m_app.draw_prev_regions(img)

#================================================================================================================================#
