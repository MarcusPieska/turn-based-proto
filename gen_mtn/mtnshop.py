#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os
import tkinter as tk
from tkinter import simpledialog, messagebox
from PIL import Image, ImageTk

from header import ROOT, SAVE_DIR, TILE_W, TILE_H, EDIT_S, EDIT_W, EDIT_H, PREV_W, PREV_H
from common import diam_pts, to_png, ensure_dir
from noise.mode import Mode as NoiseMode
from overlay.mode import Mode as OverlayMode
from border.mode import Mode as BorderMode
from lift.mode import Mode as LiftMode
from regions.mode import Mode as RegionsMode
from texture.mode import Mode as TextureMode

#================================================================================================================================#
#=> - App -
#================================================================================================================================#

class App:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("mtnshop-mk3")
        self.m_name = "sprite-01"
        self.m_root_dir = ROOT
        self.m_modes = {}
        self.m_cur = None
        self.m_edit = None
        self.m_prev = None
        self.m_tool = None
        self.m_bar = None
        self.m_guide_s = float(EDIT_S)
        self.m_edit_w = EDIT_W
        self.m_edit_h = EDIT_H
        self._ui()
        self._modes()
        self.set_mode("noise")

    def _ui (self):
        self.m_root.attributes("-fullscreen", True)
        top = tk.Frame(self.m_root)
        top.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_bar = tk.Frame(top)
        self.m_bar.pack(side=tk.TOP, fill=tk.X)
        self.m_tool = tk.Frame(top)
        self.m_tool.pack(side=tk.TOP, fill=tk.X, pady=2)
        io_fr = tk.Frame(top)
        io_fr.pack(side=tk.TOP, fill=tk.X, pady=2)
        tk.Button(io_fr, text="Save", command=self.on_save).pack(side=tk.LEFT, padx=2)
        self.m_l_name = tk.Label(io_fr, text=self.m_name, width=16, relief=tk.SUNKEN)
        self.m_l_name.pack(side=tk.LEFT, padx=2)
        canv = tk.Frame(self.m_root)
        canv.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4, anchor=tk.N)
        self.m_edit = tk.Canvas(canv, width=EDIT_W, height=EDIT_H, bg="#202020", highlightthickness=1)
        self.m_edit.pack(side=tk.LEFT, anchor=tk.N)
        self.m_prev = tk.Canvas(canv, width=PREV_W, height=PREV_H, bg="#e8e8e8", highlightthickness=1)
        self.m_prev.pack(side=tk.LEFT, padx=8, anchor=tk.N)
        self._guides()

    def _guides (self):
        pc = diam_pts(PREV_W * 0.5, PREV_H * 0.5, TILE_W, TILE_H)
        self.m_prev.create_polygon(*pc, outline="#666666", fill="", width=1, dash=(4, 4), tags="guide")

    def _modes (self):
        self.m_modes["noise"] = NoiseMode(self)
        self.m_modes["overlay"] = OverlayMode(self)
        self.m_modes["border"] = BorderMode(self)
        self.m_modes["lift"] = LiftMode(self)
        self.m_modes["regions"] = RegionsMode(self)
        self.m_modes["texture"] = TextureMode(self)
        tk.Button(self.m_bar, text="1 Noise", command=lambda: self.set_mode("noise")).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="2 Overlay", command=lambda: self.set_mode("overlay")).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="3 Border", command=lambda: self.set_mode("border")).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="4 Lift", command=lambda: self.set_mode("lift")).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="5 Regions", command=lambda: self.set_mode("regions")).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="6 Texture", command=lambda: self.set_mode("texture")).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="Exit", command=self.on_exit).pack(side=tk.RIGHT, padx=2)
        for m in self.m_modes.values():
            m.build(self.m_tool)

    def to_tile (self, x, y):
        tx = TILE_W * 0.5 + (x - EDIT_W * 0.5) / self.m_guide_s
        ty = TILE_H * 0.5 + (y - EDIT_H * 0.5) / self.m_guide_s
        return tx, ty

    def set_mode (self, key):
        if self.m_cur is not None:
            self.m_modes[self.m_cur].hide()
        self.m_cur = key
        self.m_modes[key].show()

    def on_exit (self):
        self.m_root.destroy()

    def save_dir (self):
        d = os.path.join(SAVE_DIR, self.m_name)
        ensure_dir(d)
        return d

    def auto_save_height (self):
        st = self.m_modes["overlay"].m_st
        if st.m_out is None or st.m_mask is None:
            return
        img = to_png(st.m_out, st.m_mask)
        path = os.path.join(self.save_dir(), "height.png")
        img.save(path)

    def on_save (self):
        name = simpledialog.askstring("Save", "Sprite name:", initialvalue=self.m_name, parent=self.m_root)
        if not name:
            return
        self.m_name = name
        self.m_l_name.config(text=self.m_name)
        self.m_modes["overlay"].rebuild()
        self.auto_save_height()
        nst = self.m_modes["noise"].m_st
        if nst.m_tile is not None and nst.m_mask is not None:
            to_png(nst.m_tile, nst.m_mask).save(os.path.join(self.save_dir(), "noise.png"))
        ost = self.m_modes["overlay"].m_st
        if ost.m_ov is not None and ost.m_mask is not None:
            to_png(ost.m_ov, ost.m_mask).save(os.path.join(self.save_dir(), "overlay.png"))
        self.m_modes["lift"].ensure(True)
        self.m_modes["regions"].draw()
        self.m_modes["texture"].ensure(True)
        messagebox.showinfo("Save", "Saved under img-content/mtn/saves/%s" % self.m_name, parent=self.m_root)

    def draw_prev_regions (self, img):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["regions"]
        if img is None:
            return
        small = img.resize((PREV_W, PREV_H), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(small)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_lift (self, img):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["lift"]
        if img is None:
            return
        small = img.resize((PREV_W, PREV_H), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(small)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_noise (self, nst):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["noise"]
        if nst.m_tile is None or nst.m_mask is None:
            return
        img = to_png(nst.m_tile, nst.m_mask).resize((PREV_W, PREV_H), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(img)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_height (self, ost):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["overlay"]
        if ost.m_out is None or ost.m_mask is None:
            return
        img = to_png(ost.m_out, ost.m_mask).resize((PREV_W, PREV_H), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(img)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_texture (self, img):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["texture"]
        if img is None:
            return
        small = img.resize((PREV_W, PREV_H), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(small)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    App().run()

#================================================================================================================================#
