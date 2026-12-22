#================================================================================================================================#
#=> - Z popup: z scale per size for hills and mountains -
#================================================================================================================================#

import tkinter as tk

from mtn_pop.base import Pop

#================================================================================================================================#
#=> - Z -
#================================================================================================================================#

SIZES = (1, 2, 4)
Z_MAX = 0.50

class ZPop (Pop):
    def __init__ (self, app):
        Pop.__init__(self, app, "Z scale", "800x300")
        self.m_e = {}

    def build (self, win):
        a = self.m_app
        self.m_e = {}
        row = 0
        for kind, store, key in (("Hill", a.m_zh, "h"), ("Mtn", a.m_zm, "m")):
            for g in SIZES:
                var = tk.DoubleVar(value=min(max(float(store[g]), 0.0), Z_MAX))
                self.slide(row, "%s s%d" % (kind, g), var, 0.0, Z_MAX, 0.001, "%.3f", 640)
                self.m_e[(key, g)] = var
                row += 1
        tk.Button(win, text="Apply", width=8, command=self.on_apply).grid(row=row, column=0, columnspan=3, pady=8)

    def on_apply (self):
        a = self.m_app
        for g in SIZES:
            a.m_zh[g] = max(float(self.m_e[("h", g)].get()), 0.0)
            a.m_zm[g] = max(float(self.m_e[("m", g)].get()), 0.0)
        a.push_z()

#================================================================================================================================#
