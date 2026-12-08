#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
from PIL import ImageTk

import tile_noise as tn

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

ZOOM_MIN = 1
ZOOM_MAX = 6

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class TileNoiseView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Noise Map 4x4 (periodic Perlin)")
        self.m_seed = 0
        self.m_zoom = 2
        self.m_img = None
        self.m_photo = None
        self.m_grads = tn.build_grads(tn.PERIOD, tn.FREQ, self.m_seed)
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x2", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Reseed", command=self.on_reseed).pack(side=tk.LEFT, padx=8)
        self.m_l_seed = tk.Label(bar, text="seed 0", width=10)
        self.m_l_seed.pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Save", command=self.on_save).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        wrap = tk.Frame(self.m_root)
        wrap.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_can = tk.Canvas(wrap, bg="#202020", highlightthickness=1)
        self.m_sx = tk.Scrollbar(wrap, orient=tk.HORIZONTAL, command=self.m_can.xview)
        self.m_sy = tk.Scrollbar(wrap, orient=tk.VERTICAL, command=self.m_can.yview)
        self.m_can.config(xscrollcommand=self.m_sx.set, yscrollcommand=self.m_sy.set)
        self.m_sy.pack(side=tk.RIGHT, fill=tk.Y)
        self.m_sx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.rebuild()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self.redraw()

    def on_reseed (self):
        self.m_seed += 1
        self.m_l_seed.config(text="seed %d" % self.m_seed)
        self.m_grads = tn.build_grads(tn.PERIOD, tn.FREQ, self.m_seed)
        self.rebuild()

    def on_save (self):
        path, img, grads = tn.save_sheet(seed=self.m_seed)
        self.m_grads = grads
        self.m_img = img
        self.redraw()
        messagebox.showinfo("Noise Map", "Saved\n%s" % path, parent=self.m_root)

    def rebuild (self):
        self.m_img = tn.build_sheet(self.m_grads, tn.PERIOD, tn.PERIOD, tn.FREQ)
        self.redraw()

    def redraw (self):
        if self.m_img is None:
            return
        z = int(self.m_zoom)
        self.m_l_zoom.config(text="x%d" % z)
        w, h = self.m_img.size
        view = self.m_img if z <= 1 else self.m_img.resize((w * z, h * z))
        vw, vh = view.size
        self.m_can.config(width=min(vw, 1000), height=min(vh, 700))
        self.m_can.delete("all")
        self.m_photo = ImageTk.PhotoImage(view)
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)
        self.m_can.config(scrollregion=(0, 0, vw, vh))

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    TileNoiseView().run()

#================================================================================================================================#
