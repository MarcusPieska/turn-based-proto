#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import numpy as np

from header import NOISE_PATH, NOISE_RAD_MIN, NOISE_RAD_MAX, SET_MAX
from common import sample_noise, to_png
from noise.state import State
import set_bake as sb

#================================================================================================================================#
#=> - Mode -
#================================================================================================================================#

class Mode:
    def __init__ (self, app):
        self.m_app = app
        self.m_st = State()
        self.m_fr = None
        self.m_rad_v = None
        self.m_l_pos = None
        self.m_set_e = None
        self.m_set_dd = None
        self.m_set_pick = None
        self.m_l_set = None
        self.m_field = None
        self.m_photo = None
        self.m_prev_photo = None
        self.m_scale = 1.0
        self.m_ox = 0
        self.m_oy = 0

    def build (self, parent):
        self.m_fr = tk.Frame(parent)
        tk.Label(self.m_fr, text="Radius").pack(side=tk.LEFT, padx=(2, 2))
        self.m_rad_v = tk.DoubleVar(value=self.m_st.m_rad)
        tk.Scale(self.m_fr, from_=NOISE_RAD_MIN, to=NOISE_RAD_MAX, resolution=1.0, orient=tk.HORIZONTAL,
                 variable=self.m_rad_v, length=140, command=self.on_rad).pack(side=tk.LEFT)
        self.m_l_pos = tk.Label(self.m_fr, text="", width=24, anchor=tk.W)
        self.m_l_pos.pack(side=tk.LEFT, padx=4)
        tk.Button(self.m_fr, text="Sample", command=self.on_samp).pack(side=tk.LEFT, padx=2)
        tk.Label(self.m_fr, text="Size").pack(side=tk.LEFT, padx=(8, 2))
        self.m_size_v = tk.StringVar(value="1x1")
        self.m_size_dd = tk.OptionMenu(self.m_fr, self.m_size_v, "1x1", "2x2", command=self.on_size)
        self.m_size_dd.pack(side=tk.LEFT, padx=2)
        tk.Label(self.m_fr, text="Set").pack(side=tk.LEFT, padx=(10, 2))
        self.m_set_e = tk.Entry(self.m_fr, width=12)
        self.m_set_e.pack(side=tk.LEFT, padx=2)
        self.m_set_pick = tk.StringVar(value="")
        self.m_set_dd = ttk.Combobox(
            self.m_fr, textvariable=self.m_set_pick, values=sb.list_sets(), width=12, state="readonly")
        self.m_set_dd.pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Load Set", command=self.on_load_set).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Bake From", command=self.on_bake_from).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Add To Set", command=self.on_add_set).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Rebake Set", command=self.on_rebake_set).pack(side=tk.LEFT, padx=2)
        self.m_l_set = tk.Label(self.m_fr, text="0/%d" % SET_MAX, width=8, anchor=tk.W)
        self.m_l_set.pack(side=tk.LEFT, padx=4)
        return self.m_fr

    def show (self):
        self.m_fr.pack(side=tk.LEFT, fill=tk.X)
        self._load()
        self.bind()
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
        c = self.m_app.m_edit
        c.unbind("<ButtonPress-1>")

    def _load (self):
        if self.m_field is not None:
            return
        img = Image.open(NOISE_PATH).convert("L")
        self.m_field = np.array(img)

    def sync (self):
        self.m_rad_v.set(float(self.m_st.m_rad))
        self.m_l_pos.config(text="cx=%.1f cy=%.1f r=%.1f" % (
            self.m_st.m_cx, self.m_st.m_cy, self.m_st.m_rad))
        self.m_l_set.config(text="%d/%d" % (len(self.m_st.m_samples), SET_MAX))
        if self.m_set_e is not None and self.m_st.m_set:
            self.m_set_e.delete(0, tk.END)
            self.m_set_e.insert(0, self.m_st.m_set)
        if self.m_set_dd is not None:
            names = sb.list_sets()
            self.m_set_dd["values"] = names
            if self.m_st.m_set in names:
                self.m_set_pick.set(self.m_st.m_set)

    def on_rad (self, _v=None):
        self.m_st.m_rad = float(self.m_rad_v.get())
        self.sync()
        self.on_samp()

    def on_size (self, _v=None):
        lab = self.m_size_v.get()
        size = 2 if lab.startswith("2") else 1
        self.m_app.set_sprite_size(size)

    def on_down (self, ev):
        if self.m_field is None:
            return
        nx = (ev.x - self.m_ox) / self.m_scale
        ny = (ev.y - self.m_oy) / self.m_scale
        nh, nw = self.m_field.shape
        self.m_st.m_cx = max(0.0, min(float(nw - 1), nx))
        self.m_st.m_cy = max(0.0, min(float(nh - 1), ny))
        self.sync()
        self.on_samp()

    def on_samp (self, force=False):
        if self.m_field is None:
            return
        w, h = self.m_app.spr_wh()
        rad = float(self.m_st.m_rad) * float(self.m_app.m_ssize)
        key = (self.m_st.m_cx, self.m_st.m_cy, rad, w, h)
        if (not force) and self.m_st.m_cache == key and self.m_st.m_tile is not None:
            return
        tile, mask = sample_noise(self.m_field, self.m_st.m_cx, self.m_st.m_cy, rad, w, h)
        self.m_st.m_tile = tile
        self.m_st.m_mask = mask
        self.m_st.m_cache = key
        self.m_app.m_modes["overlay"].mark_dirty()
        self.draw()

    def on_load_set (self):
        name = self.m_set_pick.get().strip() or self.m_set_e.get().strip()
        if not name:
            messagebox.showwarning("Set", "Pick or enter a set name.", parent=self.m_app.m_root)
            return
        _n, ssize, samples = sb.load_manifest(name)
        if not samples:
            messagebox.showwarning("Set", "No samples in set '%s'." % name, parent=self.m_app.m_root)
            return
        self.m_app.set_sprite_size(ssize)
        self.m_size_v.set("2x2" if ssize > 1 else "1x1")
        self.m_st.m_set = name
        self.m_st.m_samples = list(samples)
        self.m_app.m_set_name = name
        self.m_app.m_set_n = len(samples)
        self.m_app.m_set_idx = 0
        self.m_app.sync_set_ui()
        self.m_app.load_set_sprite(0)
        self.sync()
        messagebox.showinfo(
            "Set", "Loaded '%s' (%d sprites). Rebake to refresh mates." % (name, len(samples)),
            parent=self.m_app.m_root)

    def on_bake_from (self):
        src = self.m_set_pick.get().strip()
        dst = self.m_set_e.get().strip()
        if not src:
            messagebox.showwarning("Set", "Pick a source set in the dropdown.", parent=self.m_app.m_root)
            return
        if not dst:
            messagebox.showwarning("Set", "Enter a new set name in the Set field.", parent=self.m_app.m_root)
            return
        _n, ssize, samples = sb.load_manifest(src)
        if not samples:
            messagebox.showwarning("Set", "Source '%s' has no samples." % src, parent=self.m_app.m_root)
            return
        if dst != src and os.path.isdir(sb.set_root(dst)):
            if not messagebox.askyesno(
                    "Set", "Set '%s' exists. Overwrite with bake from '%s'?" % (dst, src),
                    parent=self.m_app.m_root):
                return
        n = sb.bake_from_set(self.m_app, src, dst)
        self.m_size_v.set("2x2" if self.m_app.m_ssize > 1 else "1x1")
        self.m_st.m_set = dst
        self.m_st.m_samples = list(samples)
        self.m_app.m_set_name = dst
        self.m_app.m_set_n = n
        self.m_app.m_set_idx = 0
        self.m_app.sync_set_ui()
        self.m_app.load_set_sprite(0)
        self.sync()
        messagebox.showinfo(
            "Set", "Baked '%s' from '%s' (%d sprites x 16 mates)." % (dst, src, n),
            parent=self.m_app.m_root)

    def on_rebake_set (self):
        name = self.m_st.m_set or self.m_set_e.get().strip()
        if not name or not self.m_st.m_samples:
            messagebox.showwarning("Set", "Load or build a set first.", parent=self.m_app.m_root)
            return
        sb.rebake_set(self.m_app, name, self.m_st.m_samples)
        self.m_app.m_set_name = name
        self.m_app.m_set_n = len(self.m_st.m_samples)
        self.m_app.sync_set_ui()
        self.sync()
        messagebox.showinfo(
            "Set", "Rebaked '%s' (%d sprites x 16 mates)." % (name, len(self.m_st.m_samples)),
            parent=self.m_app.m_root)

    def on_add_set (self):
        name = self.m_set_e.get().strip()
        if not name:
            messagebox.showwarning("Set", "Enter a set name first.", parent=self.m_app.m_root)
            return
        if len(self.m_st.m_samples) >= SET_MAX:
            messagebox.showwarning("Set", "Set already has %d sprites." % SET_MAX, parent=self.m_app.m_root)
            return
        self._load()
        self.on_samp(force=True)
        if self.m_st.m_tile is None:
            return
        if self.m_st.m_set and self.m_st.m_set != name and self.m_st.m_samples:
            messagebox.showwarning("Set", "Clear or finish current set before renaming.", parent=self.m_app.m_root)
            return
        self.m_st.m_set = name
        self.m_app.m_set_name = name
        idx = len(self.m_st.m_samples)
        self.m_app.m_modes["overlay"].rebuild()
        sb.bake_sprite_all_mates(self.m_app, name, idx, self.m_st.m_tile)
        self.m_st.m_samples.append({
            "cx": float(self.m_st.m_cx), "cy": float(self.m_st.m_cy), "rad": float(self.m_st.m_rad)})
        sb.write_manifest(name, self.m_st.m_samples, self.m_app.m_ssize)
        self.m_app.m_set_n = len(self.m_st.m_samples)
        self.m_app.m_set_idx = idx
        self.m_app.sync_set_ui()
        self.sync()
        messagebox.showinfo(
            "Set", "Added sprite %02d (%d/16) with 16 NSEW variants." % (idx, self.m_app.m_set_n),
            parent=self.m_app.m_root)

    def draw (self):
        c = self.m_app.m_edit
        c.delete("geom")
        if self.m_field is None:
            return
        nh, nw = self.m_field.shape
        ew = int(c.cget("width"))
        eh = int(c.cget("height"))
        sc = min(ew / float(nw), eh / float(nh))
        self.m_scale = sc
        dw, dh = int(nw * sc), int(nh * sc)
        self.m_ox = (ew - dw) // 2
        self.m_oy = (eh - dh) // 2
        img = Image.fromarray(self.m_field, mode="L").resize((dw, dh), Image.NEAREST)
        self.m_photo = ImageTk.PhotoImage(img)
        c.create_image(self.m_ox, self.m_oy, image=self.m_photo, anchor=tk.NW, tags="geom")
        sx = self.m_ox + self.m_st.m_cx * sc
        sy = self.m_oy + self.m_st.m_cy * sc
        r = self.m_st.m_rad * sc
        c.create_oval(sx - r, sy - r, sx + r, sy + r, outline="#ffcc00", width=2, tags="geom")
        c.create_oval(sx - 3, sy - 3, sx + 3, sy + 3, fill="#ff0000", outline="", tags="geom")
        self.m_app.draw_prev_noise(self.m_st)

#================================================================================================================================#
