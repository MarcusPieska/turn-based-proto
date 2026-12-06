#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import numpy as np

from header import (TEX_CON_MIN, TEX_CON_MAX, TEX_BRI_MIN, TEX_BRI_MAX, MAGENTA)
from common import ensure_dir
from lift.render import detail_render
from tile_win import open_tile_preview
from texture.state import State
from texture import io as tex_io

#================================================================================================================================#
#=> - Mode -
#================================================================================================================================#

class Mode:
    def __init__ (self, app):
        self.m_app = app
        self.m_st = State()
        self.m_st.m_paths = tex_io.list_textures()
        self.m_fr = None
        self.m_tex_var = None
        self.m_tex_dd = None
        self.m_con_v = None
        self.m_bri_v = None
        self.m_view = None
        self.m_labels = []
        self.m_photo = None
        self.m_prev_photo = None
        self.m_syncing = False

    def ost (self):
        return self.m_app.m_modes["overlay"].m_st

    def lst (self):
        return self.m_app.m_modes["lift"].m_st

    def rst (self):
        return self.m_app.m_modes["regions"]

    def _labels (self):
        return [os.path.basename(p) for p in self.m_st.m_paths]

    def _path_of (self, label):
        for p in self.m_st.m_paths:
            if os.path.basename(p) == label:
                return p
        return None

    def build (self, parent):
        self.m_fr = tk.Frame(parent)
        tk.Label(self.m_fr, text="Texture").pack(side=tk.LEFT, padx=(2, 2))
        self.m_labels = self._labels() or ["-"]
        self.m_tex_var = tk.StringVar(value=self.m_labels[0])
        self.m_tex_dd = ttk.Combobox(
            self.m_fr, textvariable=self.m_tex_var, values=self.m_labels, width=36, state="readonly")
        self.m_tex_dd.pack(side=tk.LEFT, padx=2)
        self.m_tex_dd.bind("<<ComboboxSelected>>", self.on_tex)
        tk.Label(self.m_fr, text="Con").pack(side=tk.LEFT, padx=(8, 2))
        self.m_con_v = tk.DoubleVar(value=self.m_st.m_con)
        tk.Scale(self.m_fr, from_=TEX_CON_MIN, to=TEX_CON_MAX, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.m_con_v, length=110, command=self.on_adj).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="Bri").pack(side=tk.LEFT, padx=(6, 2))
        self.m_bri_v = tk.DoubleVar(value=self.m_st.m_bri)
        tk.Scale(self.m_fr, from_=TEX_BRI_MIN, to=TEX_BRI_MAX, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.m_bri_v, length=110, command=self.on_adj).pack(side=tk.LEFT)
        self.m_view = tk.StringVar(value="final")
        tk.Radiobutton(self.m_fr, text="Gray", variable=self.m_view, value="gray",
                       command=self.draw).pack(side=tk.LEFT, padx=(8, 2))
        tk.Radiobutton(self.m_fr, text="Projected", variable=self.m_view, value="proj",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Radiobutton(self.m_fr, text="Final", variable=self.m_view, value="final",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Regenerate", command=self.on_regen).pack(side=tk.LEFT, padx=8)
        tk.Button(self.m_fr, text="Tile Preview", command=self.on_tiles).pack(side=tk.LEFT, padx=2)
        if self.m_st.m_paths:
            self.m_st.m_path = self.m_st.m_paths[0]
        return self.m_fr

    def on_tiles (self):
        self.ensure(False)
        img = self.m_st.m_img
        if img is None:
            img = self._cur()
        open_tile_preview(self.m_app, img, "Texture Tile Preview")

    def show (self):
        self.m_fr.pack(side=tk.LEFT, fill=tk.X)
        self.m_st.m_paths = tex_io.list_textures()
        self.m_labels = self._labels() or ["-"]
        self.m_tex_dd["values"] = self.m_labels
        if self.m_st.m_path:
            lab = os.path.basename(self.m_st.m_path)
            if lab in self.m_labels:
                self.m_tex_var.set(lab)
            elif self.m_labels[0] != "-":
                self.m_tex_var.set(self.m_labels[0])
                self.m_st.m_path = self._path_of(self.m_labels[0]) or ""
        elif self.m_labels[0] != "-":
            self.m_tex_var.set(self.m_labels[0])
            self.m_st.m_path = self._path_of(self.m_labels[0]) or ""
        if self.ost().m_out is None:
            self.m_app.m_modes["overlay"].rebuild()
        self.m_app.m_modes["lift"].ensure(False)
        self.sync()
        self.ensure(False)
        self.draw()

    def hide (self):
        self.m_fr.pack_forget()
        self.m_photo = None
        self.m_prev_photo = None

    def sync (self):
        self.m_syncing = True
        self.m_con_v.set(float(self.m_st.m_con))
        self.m_bri_v.set(float(self.m_st.m_bri))
        self.m_syncing = False

    def on_tex (self, ev=None):
        path = self._path_of(self.m_tex_var.get())
        if path is None:
            return
        self.m_st.m_path = path
        self.m_st.m_dirty = True
        self.ensure(True)
        self.draw()

    def on_adj (self, _v=None):
        if self.m_syncing:
            return
        self.m_st.m_con = float(self.m_con_v.get())
        self.m_st.m_bri = float(self.m_bri_v.get())
        self.m_st.m_dirty = True
        gray = self._load_gray()
        self.m_st.m_gray = None if gray is None else Image.fromarray(gray, "L")
        self.draw()

    def on_regen (self):
        self.ensure(True)
        self.draw()

    def mark_dirty (self):
        self.m_st.m_dirty = True

    def _adjust (self, gray):
        g = gray.astype(np.float32) / 255.0
        g = (g - 0.5) * float(self.m_st.m_con) + 0.5 + float(self.m_st.m_bri)
        return np.clip(g * 255.0 + 0.5, 0, 255).astype(np.uint8)

    def _load_gray (self):
        if not self.m_st.m_path or not os.path.isfile(self.m_st.m_path):
            return None
        raw = np.array(Image.open(self.m_st.m_path).convert("L"))
        return self._adjust(raw)

    def _blend (self, base, detail):
        b = np.array(base)
        d = np.array(detail.convert("RGBA"))
        if d.shape[0] != b.shape[0] or d.shape[1] != b.shape[1]:
            d = np.array(detail.resize((b.shape[1], b.shape[0]), Image.BILINEAR).convert("RGBA"))
        out = b.copy()
        mag = ((b[:, :, 0] == MAGENTA[0]) & (b[:, :, 1] == MAGENTA[1]) &
               (b[:, :, 2] == MAGENTA[2]))
        op = (b[:, :, 3] > 0) & (d[:, :, 3] > 0) & (~mag)
        if np.any(op):
            f = d[:, :, 0].astype(np.float32) / 128.0
            for i in range(3):
                ch = out[:, :, i].astype(np.float32)
                ch[op] = np.clip(ch[op] * f[op] + 0.5, 0, 255)
                out[:, :, i] = ch.astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    def ensure (self, force):
        if not force and not self.m_st.m_dirty and self.m_st.m_img is not None:
            return
        gray = self._load_gray()
        self.m_st.m_gray = None if gray is None else Image.fromarray(gray, "L")
        ost = self.ost()
        lst = self.lst()
        if gray is None or ost.m_out is None or ost.m_mask is None:
            self.m_st.m_proj = None
            self.m_st.m_img = None
            self.m_st.m_dirty = False
            return
        if lst.m_zimg is None:
            self.m_app.m_modes["lift"].ensure(False)
            lst = self.lst()
        self.m_st.m_proj = detail_render(
            ost.m_out, ost.m_mask, gray, lst.m_bscale, self.m_st.m_tile)
        base = self.rst()._make("shaded")
        if base is None:
            self.m_st.m_img = self.m_st.m_proj
        else:
            self.m_st.m_img = self._blend(base, self.m_st.m_proj)
        self.m_st.m_dirty = False
        self._save()

    def _save (self):
        d = self.m_app.save_dir()
        ensure_dir(d)
        fp = open(os.path.join(d, "texture.txt"), "w")
        fp.write("%s %.6f %.6f %.6f\n" % (
            self.m_st.m_path.replace(" ", "\\ "), self.m_st.m_con, self.m_st.m_bri, self.m_st.m_tile))
        fp.close()
        if self.m_st.m_gray is not None:
            self.m_st.m_gray.save(os.path.join(d, "tex_gray.png"))
        if self.m_st.m_proj is not None:
            self.m_st.m_proj.save(os.path.join(d, "tex_proj.png"))
        if self.m_st.m_img is not None:
            self.m_st.m_img.save(os.path.join(d, "tex_final.png"))

    def _cur (self):
        v = self.m_view.get()
        if v == "gray":
            return self.m_st.m_gray
        if v == "proj":
            return self.m_st.m_proj
        return self.m_st.m_img

    def draw (self):
        v = self.m_view.get()
        if v != "gray":
            self.ensure(False)
        elif self.m_st.m_gray is None:
            gray = self._load_gray()
            self.m_st.m_gray = None if gray is None else Image.fromarray(gray, "L")
        c = self.m_app.m_edit
        c.delete("geom")
        img = self._cur()
        if img is None:
            self.m_app.draw_prev_texture(None)
            return
        ew = int(c.cget("width"))
        eh = int(c.cget("height"))
        if img.mode == "L":
            show = img.convert("RGBA")
        else:
            show = img
        sc = min(ew / float(show.size[0]), eh / float(show.size[1]))
        dw, dh = max(1, int(show.size[0] * sc)), max(1, int(show.size[1] * sc))
        big = show.resize((dw, dh), Image.NEAREST)
        ox, oy = (ew - dw) // 2, (eh - dh) // 2
        self.m_photo = ImageTk.PhotoImage(big)
        c.create_image(ox, oy, image=self.m_photo, anchor=tk.NW, tags="geom")
        self.m_app.draw_prev_texture(self.m_st.m_img if self.m_st.m_img is not None else show)

#================================================================================================================================#
