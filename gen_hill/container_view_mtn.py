#================================================================================================================================#
#=> - Mountain height board: 4x4 supers, click to toggle, lips -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
import numpy as np
from PIL import Image

from header import OUT_ROOT
import container_view as cv

#================================================================================================================================#
#=> - Sheet -
#================================================================================================================================#

def sheet_dir (g):
    return os.path.join(OUT_ROOT, "sprite_sheets_mtn", "s%d" % int(g))

def load_sheet (g):
    d = sheet_dir(g)
    cfg = cv.read_cfg(os.path.join(d, "sheet.cfg"))
    img = np.array(Image.open(os.path.join(d, "sheet.png")).convert("RGBA"))
    return img, int(cfg["cell_w"]), int(cfg["cell_h"]), int(cfg["n"])

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class MtnContainers (cv.ContainerView):
    def _build (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_bsize = tk.Button(bar, text="Size s1", width=10, command=self.on_size)
        self.m_bsize.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=8)
        self.m_blips = tk.Button(bar, text="Lips on", width=10, command=self.on_lips)
        self.m_blips.pack(side=tk.LEFT, padx=2)
        self.m_bgrid = tk.Button(bar, text="Grid on", width=10, command=self.on_grid)
        self.m_bgrid.pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(
            bar, text="s2 to s1", variable=self.m_recur, command=self.on_recur).pack(side=tk.LEFT, padx=4)
        self.m_l = tk.Label(bar, text="", anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        tk.Label(
            self.m_root,
            text=("Click a super to toggle the mountain. Edges wrap. "
                  "Lips drops the band. s2 to s1 uses the fallback sheet.")).pack(
            side=tk.TOP, anchor=tk.W, padx=6)
        self.m_can = tk.Canvas(
            self.m_root, width=cv.CAN_W, height=cv.CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)
        self.m_root.title("Mountain height")

    def _load_fall (self):
        d = os.path.join(OUT_ROOT, "sprite_sheets_mtn", "s2s1", "sheet.png")
        if not os.path.isfile(d):
            return None
        img = np.array(Image.open(d).convert("RGBA"))
        if img.shape[0] < cv.CH or img.shape[1] < cv.CW:
            return None
        return img

    def reload (self):
        g = self.g()
        try:
            sheet, cw, ch, n = load_sheet(g)
            board = cv.load_board(g)
        except Exception as ex:
            messagebox.showerror("Mountain height", str(ex), parent=self.m_root)
            self.m_l.config(text=str(ex))
            return
        if n != cv.N_SUPER * g or cw != cv.CW or ch != cv.CH:
            messagebox.showerror(
                "Mountain height", "s%d sheet is n=%s cell=%sx%s" % (g, n, cw, ch), parent=self.m_root)
            return
        self.m_sheet = sheet
        self.m_cw = cw
        self.m_ch = ch
        self.m_board = board
        self.m_fall = self._load_fall()
        self.m_cache = {}
        self.m_fcache = {}
        self.redraw(True)

    def redraw (self, recenter):
        if self.m_sheet is None or self.m_board is None:
            return
        g = self.g()
        recur = g == 2 and bool(self.m_recur.get())
        img, minx, miny, nspr, nfall = cv.paint(
            self.m_sheet, self.m_cw, self.m_ch, g, self.m_hills, self.m_board, self.m_z, self.m_cache,
            self.m_fall, self.m_fcache, recur, bool(self.m_lips), bool(self.m_grid))
        self.m_view = img
        self.m_minx = minx
        self.m_miny = miny
        nh = sum(sum(row) for row in self.m_hills)
        text = "s%d  %dx%d  mountains %d/%d  sprites %d" % (
            g, cv.N_SUPER * g, cv.N_SUPER * g, nh, cv.N_SUPER * cv.N_SUPER, nspr)
        if recur:
            text += "  s2>s1 %d" % nfall
        if not self.m_lips:
            text += "  lips off"
        if not self.m_grid:
            text += "  grid off"
        self.m_l.config(text=text)
        if recenter:
            self.m_panx = (cv.CAN_W - img.shape[1]) // 2
            self.m_pany = (cv.CAN_H - img.shape[0]) // 2
        self._show()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    MtnContainers().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
