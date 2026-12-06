#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os
import tkinter as tk
from PIL import Image, ImageTk

from header import (
    LIFT_SCALE_MIN, LIFT_SCALE_MAX, BORDER_LIFT_MIN, BORDER_LIFT_MAX)
from lift.state import State
from lift.render import lift_render

#================================================================================================================================#
#=> - Mode -
#================================================================================================================================#

class Mode:
    def __init__ (self, app):
        self.m_app = app
        self.m_st = State()
        self.m_fr = None
        self.m_scale_v = None
        self.m_lx_v = None
        self.m_ly_v = None
        self.m_lz_v = None
        self.m_view = None
        self.m_photo = None
        self.m_prev_photo = None

    def ost (self):
        return self.m_app.m_modes["overlay"].m_st

    def build (self, parent):
        self.m_fr = tk.Frame(parent)
        tk.Label(self.m_fr, text="Body Z").pack(side=tk.LEFT, padx=(2, 2))
        self.m_scale_v = tk.DoubleVar(value=self.m_st.m_scale)
        tk.Scale(self.m_fr, from_=LIFT_SCALE_MIN, to=LIFT_SCALE_MAX, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.m_scale_v, length=100, command=self.on_scale).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="Border Z").pack(side=tk.LEFT, padx=(6, 2))
        self.m_bscale_v = tk.DoubleVar(value=self.m_st.m_bscale)
        tk.Scale(self.m_fr, from_=BORDER_LIFT_MIN, to=BORDER_LIFT_MAX, resolution=0.01, orient=tk.HORIZONTAL,
                 variable=self.m_bscale_v, length=100, command=self.on_bscale).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="Lx").pack(side=tk.LEFT, padx=(8, 2))
        self.m_lx_v = tk.DoubleVar(value=self.m_st.m_lx)
        tk.Scale(self.m_fr, from_=-3.0, to=3.0, resolution=0.05, orient=tk.HORIZONTAL,
                 variable=self.m_lx_v, length=90, command=self.on_light).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="Ly").pack(side=tk.LEFT, padx=(4, 2))
        self.m_ly_v = tk.DoubleVar(value=self.m_st.m_ly)
        tk.Scale(self.m_fr, from_=-3.0, to=3.0, resolution=0.05, orient=tk.HORIZONTAL,
                 variable=self.m_ly_v, length=90, command=self.on_light).pack(side=tk.LEFT)
        tk.Label(self.m_fr, text="Lz").pack(side=tk.LEFT, padx=(4, 2))
        self.m_lz_v = tk.DoubleVar(value=self.m_st.m_lz)
        tk.Scale(self.m_fr, from_=0.05, to=4.0, resolution=0.05, orient=tk.HORIZONTAL,
                 variable=self.m_lz_v, length=90, command=self.on_light).pack(side=tk.LEFT)
        self.m_view = tk.StringVar(value="beauty")
        tk.Radiobutton(self.m_fr, text="Beauty", variable=self.m_view, value="beauty",
                       command=self.draw).pack(side=tk.LEFT, padx=4)
        tk.Radiobutton(self.m_fr, text="Z map", variable=self.m_view, value="zmap",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Radiobutton(self.m_fr, text="Shadow", variable=self.m_view, value="shadow",
                       command=self.draw).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Regenerate", command=self.on_regen).pack(side=tk.LEFT, padx=8)
        return self.m_fr

    def show (self):
        self.m_fr.pack(side=tk.LEFT, fill=tk.X)
        ost = self.ost()
        if ost.m_out is None:
            self.m_app.m_modes["overlay"].rebuild()
        self.ensure(False)
        self.draw()

    def hide (self):
        self.m_fr.pack_forget()
        self.m_photo = None
        self.m_prev_photo = None

    def mark_dirty (self):
        self.m_st.m_dirty = True
        self.m_app.m_modes["texture"].mark_dirty()

    def on_scale (self, _v=None):
        self.m_st.m_scale = float(self.m_scale_v.get())
        self.mark_dirty()

    def on_bscale (self, _v=None):
        self.m_st.m_bscale = float(self.m_bscale_v.get())
        self.mark_dirty()

    def on_light (self, _v=None):
        self.m_st.m_lx = float(self.m_lx_v.get())
        self.m_st.m_ly = float(self.m_ly_v.get())
        self.m_st.m_lz = float(self.m_lz_v.get())
        self.mark_dirty()

    def on_regen (self):
        self.ensure(True)
        self.draw()

    def ensure (self, force):
        if not force and not self.m_st.m_dirty and self.m_st.m_beauty is not None:
            return
        ost = self.ost()
        if ost.m_body_h is None or ost.m_bord is None or ost.m_mask is None:
            self.m_st.m_beauty = None
            self.m_st.m_zimg = None
            self.m_st.m_shadow = None
            return
        self.m_st.m_scale = float(self.m_scale_v.get())
        self.m_st.m_bscale = float(self.m_bscale_v.get())
        self.m_st.m_lx = float(self.m_lx_v.get())
        self.m_st.m_ly = float(self.m_ly_v.get())
        self.m_st.m_lz = float(self.m_lz_v.get())
        self.m_app.m_modes["overlay"].bake_out()
        self.m_app.auto_save_height()
        light_dir = (self.m_st.m_lx, self.m_st.m_ly, self.m_st.m_lz)
        beauty, zimg, shadow = lift_render(
            ost.m_out, ost.m_mask, self.m_st.m_bscale, light_dir=light_dir)
        self.m_st.m_beauty = beauty
        self.m_st.m_zimg = zimg
        self.m_st.m_shadow = shadow
        self.m_st.m_dirty = False
        self._save()

    def _save (self):
        d = self.m_app.save_dir()
        if self.m_st.m_beauty is not None:
            self.m_st.m_beauty.save(os.path.join(d, "lift.png"))
        if self.m_st.m_zimg is not None:
            self.m_st.m_zimg.save(os.path.join(d, "lift_z.png"))
        if self.m_st.m_shadow is not None:
            self.m_st.m_shadow.save(os.path.join(d, "lift_shadow.png"))

    def _cur (self):
        v = self.m_view.get()
        if v == "zmap":
            return self.m_st.m_zimg
        if v == "shadow":
            return self.m_st.m_shadow
        return self.m_st.m_beauty

    def draw (self):
        self.ensure(False)
        c = self.m_app.m_edit
        c.delete("geom")
        img = self._cur()
        if img is None:
            self.m_app.draw_prev_lift(None)
            return
        ew = int(c.cget("width"))
        eh = int(c.cget("height"))
        sc = min(ew / float(img.size[0]), eh / float(img.size[1]))
        dw, dh = max(1, int(img.size[0] * sc)), max(1, int(img.size[1] * sc))
        big = img.resize((dw, dh), Image.NEAREST)
        ox, oy = (ew - dw) // 2, (eh - dh) // 2
        self.m_photo = ImageTk.PhotoImage(big)
        c.create_image(ox, oy, image=self.m_photo, anchor=tk.NW, tags="geom")
        self.m_app.draw_prev_lift(img)

#================================================================================================================================#
