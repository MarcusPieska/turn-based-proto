#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

from header import BORDER_DEFAULT
from common import to_png, diam_pts
import border_curve as border_lib
from curve_win import CurveWin
from border.state import State

#================================================================================================================================#
#=> - Mode -
#================================================================================================================================#

class Mode:
    def __init__ (self, app):
        self.m_app = app
        self.m_st = State()
        self.m_fr = None
        self.m_curve_var = None
        self.m_curve_dd = None
        self.m_photo = None
        self.m_prev_photo = None
        self.m_curve_win = None

    def ost (self):
        return self.m_app.m_modes["overlay"]

    def build (self, parent):
        self.m_fr = tk.Frame(parent)
        tk.Label(self.m_fr, text="Diamond Border Heights").pack(side=tk.LEFT, padx=2)
        tk.Label(self.m_fr, text="Line").pack(side=tk.LEFT, padx=(8, 2))
        names = border_lib.list_lines()
        self.m_st.m_curve = border_lib.get_active()
        if self.m_st.m_curve not in names:
            self.m_st.m_curve = names[0] if names else BORDER_DEFAULT
        self.m_curve_var = tk.StringVar(value=self.m_st.m_curve)
        self.m_curve_dd = ttk.Combobox(
            self.m_fr, textvariable=self.m_curve_var, values=names, width=14, state="readonly")
        self.m_curve_dd.pack(side=tk.LEFT, padx=2)
        self.m_curve_dd.bind("<<ComboboxSelected>>", self.on_curve)
        tk.Button(self.m_fr, text="Edit Line", command=self.on_edit).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_fr, text="Rebuild", command=self.on_rebuild).pack(side=tk.LEFT, padx=8)
        return self.m_fr

    def show (self):
        self.m_fr.pack(side=tk.LEFT, fill=tk.X)
        self._refresh()
        self.ost().rebuild()
        self.draw()

    def hide (self):
        self.m_fr.pack_forget()
        self.m_photo = None
        self.m_prev_photo = None

    def _refresh (self):
        names = border_lib.list_lines()
        self.m_st.m_curve = border_lib.get_active()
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
        border_lib.set_active(name)
        self.ost().m_dirty = True
        self.ost().rebuild()
        self.draw()

    def on_edit (self):
        def done (name):
            self.m_st.m_curve = name
            self._refresh()
            self.ost().m_dirty = True
            self.ost().rebuild()
            self.draw()
        self.m_curve_win = CurveWin(self.m_app, self.m_st.m_curve, done, store=border_lib)

    def on_rebuild (self):
        self.ost().m_dirty = True
        self.ost().rebuild()
        self.draw()

    def draw (self):
        ost = self.ost().m_st
        c = self.m_app.m_edit
        c.delete("geom")
        if ost.m_out is None or ost.m_mask is None:
            self.m_app.draw_prev_height(ost)
            return
        png = to_png(ost.m_out, ost.m_mask)
        ew = int(c.cget("width"))
        eh = int(c.cget("height"))
        big = png.resize((ew, eh), Image.NEAREST)
        self.m_photo = ImageTk.PhotoImage(big)
        c.create_image(0, 0, image=self.m_photo, anchor=tk.NW, tags="geom")
        gs = self.m_app.m_guide_s
        tw, th = self.m_app.spr_wh()
        pts = diam_pts(self.m_app.m_edit_w * 0.5, self.m_app.m_edit_h * 0.5, tw * gs, th * gs)
        c.create_polygon(*pts, outline="#666666", fill="", width=1, tags="geom")
        self.m_app.draw_prev_height(ost)

#================================================================================================================================#
