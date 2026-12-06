#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os
import tkinter as tk
from tkinter import simpledialog, messagebox
from PIL import Image, ImageTk

from header import ROOT, SAVE_DIR, UNIT_W, UNIT_H, EDIT_S, PREV_S, SPRITE_SIZE
from common import diam_pts, to_png, ensure_dir
from noise.mode import Mode as NoiseMode
from overlay.mode import Mode as OverlayMode
from border.mode import Mode as BorderMode
from lift.mode import Mode as LiftMode
from regions.mode import Mode as RegionsMode
from texture.mode import Mode as TextureMode
from mate_win import MateWin

#================================================================================================================================#
#=> - App -
#================================================================================================================================#

class App:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("hillshop-mk1")
        self.m_name = "hill-01"
        self.m_root_dir = ROOT
        self.m_modes = {}
        self.m_cur = None
        self.m_edit = None
        self.m_prev = None
        self.m_tool = None
        self.m_bar = None
        self.m_mate = None
        self.m_ssize = int(SPRITE_SIZE)
        self.m_guide_s = float(EDIT_S) / float(self.m_ssize)
        self.m_edit_w = UNIT_W * EDIT_S
        self.m_edit_h = UNIT_H * EDIT_S
        self.m_prev_w = UNIT_W * self.m_ssize * PREV_S
        self.m_prev_h = UNIT_H * self.m_ssize * PREV_S
        self.m_set_name = ""
        self.m_set_n = 0
        self.m_set_idx = 0
        self.m_set_fr = None
        self.m_l_spr = None
        self._ui()
        self._modes()
        self.set_mode("noise")

    def spr_wh (self):
        return UNIT_W * self.m_ssize, UNIT_H * self.m_ssize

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
        self.m_canv = tk.Frame(self.m_root)
        self.m_canv.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4, anchor=tk.N)
        self.m_edit = tk.Canvas(
            self.m_canv, width=self.m_edit_w, height=self.m_edit_h, bg="#202020", highlightthickness=1)
        self.m_edit.pack(side=tk.LEFT, anchor=tk.N)
        self.m_prev = tk.Canvas(
            self.m_canv, width=self.m_prev_w, height=self.m_prev_h, bg="#e8e8e8", highlightthickness=1)
        self.m_prev.pack(side=tk.LEFT, padx=8, anchor=tk.N)
        self._guides()

    def _guides (self):
        self.m_prev.delete("guide")
        tw, th = self.spr_wh()
        pc = diam_pts(self.m_prev_w * 0.5, self.m_prev_h * 0.5, tw, th)
        self.m_prev.create_polygon(*pc, outline="#666666", fill="", width=1, dash=(4, 4), tags="guide")

    def set_sprite_size (self, size):
        size = 1 if int(size) < 2 else 2
        if size == self.m_ssize:
            return
        self.m_ssize = size
        self.m_guide_s = float(EDIT_S) / float(self.m_ssize)
        self.m_prev_w = UNIT_W * self.m_ssize * PREV_S
        self.m_prev_h = UNIT_H * self.m_ssize * PREV_S
        self.m_prev.config(width=self.m_prev_w, height=self.m_prev_h)
        self._guides()
        tw, th = self.spr_wh()
        ost = self.m_modes["overlay"].m_st
        ost.m_px = tw * 0.5
        ost.m_py = th * 0.5
        ost.m_has = False
        nm = self.m_modes["noise"]
        nm.m_size_v.set("2x2" if size > 1 else "1x1")
        nm.m_st.m_cache = None
        nm.on_samp(force=True)
        self.m_modes["overlay"].mark_dirty()
        self.m_modes["lift"].mark_dirty()
        self.m_modes["texture"].mark_dirty()
        if self.m_cur is not None:
            self.m_modes[self.m_cur].draw()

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
        tk.Button(self.m_bar, text="Mate Map", command=self.on_mate).pack(side=tk.LEFT, padx=8)
        self.m_set_fr = tk.Frame(self.m_bar)
        self.m_set_fr.pack(side=tk.LEFT, padx=8)
        tk.Button(self.m_set_fr, text="Sprite <", width=8, command=self.on_spr_prev).pack(side=tk.LEFT, padx=2)
        self.m_l_spr = tk.Label(self.m_set_fr, text="--/--", width=10, relief=tk.SUNKEN)
        self.m_l_spr.pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_set_fr, text="Sprite >", width=8, command=self.on_spr_next).pack(side=tk.LEFT, padx=2)
        tk.Button(self.m_bar, text="Exit", command=self.on_exit).pack(side=tk.RIGHT, padx=2)
        for m in self.m_modes.values():
            m.build(self.m_tool)
        self.sync_set_ui()

    def to_tile (self, x, y):
        tw, th = self.spr_wh()
        tx = tw * 0.5 + (x - self.m_edit_w * 0.5) / self.m_guide_s
        ty = th * 0.5 + (y - self.m_edit_h * 0.5) / self.m_guide_s
        return tx, ty

    def set_mode (self, key):
        if self.m_cur is not None:
            self.m_modes[self.m_cur].hide()
        self.m_cur = key
        self.m_modes[key].show()
        self.sync_set_ui()

    def sync_set_ui (self):
        if self.m_l_spr is None:
            return
        n = int(self.m_set_n)
        if n <= 0 or not self.m_set_name:
            self.m_l_spr.config(text="--/--")
            return
        idx = max(0, min(n - 1, int(self.m_set_idx)))
        self.m_set_idx = idx
        self.m_l_spr.config(text="%02d/%02d" % (idx, n))

    def on_spr_prev (self):
        if self.m_set_n <= 0:
            return
        self.m_set_idx = (int(self.m_set_idx) - 1) % int(self.m_set_n)
        self.load_set_sprite(self.m_set_idx)

    def on_spr_next (self):
        if self.m_set_n <= 0:
            return
        self.m_set_idx = (int(self.m_set_idx) + 1) % int(self.m_set_n)
        self.load_set_sprite(self.m_set_idx)

    def load_set_sprite (self, idx):
        nm = self.m_modes["noise"]
        nst = nm.m_st
        if not nst.m_samples or idx < 0 or idx >= len(nst.m_samples):
            return
        s = nst.m_samples[idx]
        nst.m_cx = float(s["cx"])
        nst.m_cy = float(s["cy"])
        nst.m_rad = float(s["rad"])
        nst.m_cache = None
        nm._load()
        nm.on_samp(force=True)
        self.m_set_idx = idx
        self.sync_set_ui()
        self.m_modes["overlay"].mark_dirty()
        if self.m_cur is not None and self.m_cur != "noise":
            self.m_modes[self.m_cur].draw()
        elif self.m_cur == "noise":
            nm.sync()
            nm.draw()

    def on_mate (self):
        if self.m_mate is not None:
            try:
                if self.m_mate.m_win.winfo_exists():
                    self.m_mate.m_win.lift()
                    return
            except tk.TclError:
                pass
        self.m_mate = MateWin(self)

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
        messagebox.showinfo("Save", "Saved under img-content/hill/saves/%s" % self.m_name, parent=self.m_root)

    def draw_prev_regions (self, img):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["regions"]
        if img is None:
            return
        small = img.resize((self.m_prev_w, self.m_prev_h), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(small)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_lift (self, img):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["lift"]
        if img is None:
            return
        small = img.resize((self.m_prev_w, self.m_prev_h), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(small)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_noise (self, nst):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["noise"]
        if nst.m_tile is None or nst.m_mask is None:
            return
        img = to_png(nst.m_tile, nst.m_mask).resize((self.m_prev_w, self.m_prev_h), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(img)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_height (self, ost):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["overlay"]
        if ost.m_out is None or ost.m_mask is None:
            return
        img = to_png(ost.m_out, ost.m_mask).resize((self.m_prev_w, self.m_prev_h), Image.NEAREST)
        mode.m_prev_photo = ImageTk.PhotoImage(img)
        c.create_image(0, 0, image=mode.m_prev_photo, anchor=tk.NW, tags="geom")

    def draw_prev_texture (self, img):
        c = self.m_prev
        c.delete("geom")
        mode = self.m_modes["texture"]
        if img is None:
            return
        small = img.resize((self.m_prev_w, self.m_prev_h), Image.NEAREST)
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
