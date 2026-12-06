#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import tkinter as tk
from PIL import Image, ImageTk
import numpy as np

from header import NOISE_PATH, TILE_W, TILE_H, NOISE_RAD_MIN, NOISE_RAD_MAX
from common import sample_noise, to_png, diam_pts
from noise.state import State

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
                 variable=self.m_rad_v, length=180, command=self.on_rad).pack(side=tk.LEFT)
        self.m_l_pos = tk.Label(self.m_fr, text="", width=28, anchor=tk.W)
        self.m_l_pos.pack(side=tk.LEFT, padx=8)
        tk.Button(self.m_fr, text="Sample", command=self.on_samp).pack(side=tk.LEFT, padx=4)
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

    def on_rad (self, _v=None):
        self.m_st.m_rad = float(self.m_rad_v.get())
        self.sync()
        self.on_samp()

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

    def on_samp (self):
        if self.m_field is None:
            return
        tile, mask = sample_noise(
            self.m_field, self.m_st.m_cx, self.m_st.m_cy, self.m_st.m_rad, TILE_W, TILE_H)
        self.m_st.m_tile = tile
        self.m_st.m_mask = mask
        self.m_app.m_modes["overlay"].mark_dirty()
        self.draw()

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
