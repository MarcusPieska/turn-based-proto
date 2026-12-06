#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import tkinter as tk

from header import MATE_LABS, MATE_BITS
from common import mate_bit_sides, mate_mode_lab

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

CW = 420
CH = 360
CX = CW * 0.5
CY = CH * 0.5
HW = 140
HH = 70

def _pts ():
    return [
        (CX, CY - HH),
        (CX + HW, CY),
        (CX, CY + HH),
        (CX - HW, CY),
    ]

def _mid (a, b):
    return ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)

SIDE_EDGE = {
    "ne": (0, 1),
    "se": (1, 2),
    "sw": (2, 3),
    "nw": (3, 0),
}

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class MateCheck:
    def __init__ (self, root=None):
        own = root is None
        if own:
            root = tk.Tk()
            root.withdraw()
        self.m_own = own
        self.m_root = root
        self.m_mode = 0
        self.m_win = tk.Toplevel(root)
        self.m_win.title("Mate Edge Check")
        if own:
            self.m_win.protocol("WM_DELETE_WINDOW", self.on_close)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Cycle Map", command=self.on_cycle).pack(side=tk.LEFT, padx=2)
        self.m_l = tk.Label(bar, text="", width=28, anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Close", command=self.on_close).pack(side=tk.RIGHT, padx=2)
        self.m_can = tk.Canvas(self.m_win, width=CW, height=CH, bg="#1a1a1a", highlightthickness=1)
        self.m_can.pack(side=tk.TOP, padx=4, pady=4)
        self.draw()

    def on_cycle (self):
        self.m_mode = (self.m_mode + 1) % 3
        self.draw()

    def on_close (self):
        self.m_win.destroy()
        if self.m_own:
            self.m_root.destroy()

    def draw (self):
        c = self.m_can
        c.delete("all")
        pts = _pts()
        flat = []
        for p in pts:
            flat.extend(p)
        c.create_polygon(*flat, outline="#888888", fill="#2a2a2a", width=2)
        labs = ("N", "E", "S", "W")
        for i, lab in enumerate(labs):
            x, y = pts[i]
            c.create_text(x, y, text=lab, fill="#ffffff", font=("Helvetica", 12, "bold"))
        pairs = mate_bit_sides(self.m_mode)
        bit_side = {bit: side for bit, side in pairs}
        for i, bit in enumerate(MATE_BITS):
            side = bit_side[bit]
            a, b = SIDE_EDGE[side]
            mx, my = _mid(pts[a], pts[b])
            c.create_line(pts[a][0], pts[a][1], pts[b][0], pts[b][1], fill="#66ff88", width=4)
            c.create_text(mx, my, text="%s→%s" % (MATE_LABS[i], side), fill="#ffee88",
                          font=("Courier", 11, "bold"))
        self.m_l.config(text="mode %d (%s)" % (self.m_mode, mate_mode_lab(self.m_mode)))

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

if __name__ == "__main__":
    app = MateCheck()
    app.m_root.mainloop()

#================================================================================================================================#
