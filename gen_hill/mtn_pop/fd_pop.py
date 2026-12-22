#================================================================================================================================#
#=> - Face details popup: Base or Detail lift, slope, grain, steps, smoothing, height and brown weighting, save and load -
#================================================================================================================================#

import tkinter as tk
from tkinter import simpledialog, messagebox

from mtn_pop.base import Pop
from mtn_pop.opts import (
    FD, ENGINES, SLOPES, FD_DIR, FD_EXT, save_name, names_in, fd_path, fd_put, fd_dump, put_json, get_json)

#================================================================================================================================#
#=> - Face details -
#================================================================================================================================#

ROWS = (
    ("amb", "Ambient", 0.0, 0.6, 0.01, "%.2f"), ("grain", "Grain", 0.0, 4.0, 0.05, "%.2f"),
    ("steps", "Steps", 0, 128, 1, "%d"), ("smooth", "Smooth", 0.0, 1.0, 0.01, "%.2f"),
    ("rad", "Smooth r", 1, 4, 1, "%d"), ("cut", "Cut px", 0.0, 160.0, 0.5, "%.1f"),
    ("fade", "Fade px", 0.0, 80.0, 0.5, "%.1f"))
INTS = ("eng", "hill", "mtn", "slope", "steps", "rad", "brown")

def fd_names ():
    return names_in(FD_DIR, FD_EXT)

class FdPop (Pop):
    def __init__ (self, app):
        Pop.__init__(self, app, "Face details")
        self.m_v = {}

    def build (self, win):
        v = self.m_v = {k: (tk.IntVar if k in INTS else tk.DoubleVar)(value=FD[k]) for k in INTS + tuple(r[0] for r in ROWS)}
        fr = tk.Frame(win)
        fr.grid(row=0, column=0, columnspan=3, sticky=tk.W, padx=12, pady=(12, 4))
        tk.Label(fr, text="Lift", width=10, anchor=tk.W).pack(side=tk.LEFT)
        for i, name in enumerate(ENGINES):
            tk.Radiobutton(fr, text=name, variable=v["eng"], value=i).pack(side=tk.LEFT, padx=4)
        tk.Checkbutton(fr, text="Hills", variable=v["hill"]).pack(side=tk.LEFT, padx=(16, 4))
        tk.Checkbutton(fr, text="Mountains", variable=v["mtn"]).pack(side=tk.LEFT, padx=4)
        fr = tk.Frame(win)
        fr.grid(row=1, column=0, columnspan=3, sticky=tk.W, padx=12, pady=4)
        tk.Label(fr, text="Slope", width=10, anchor=tk.W).pack(side=tk.LEFT)
        for i, name in enumerate(SLOPES):
            tk.Radiobutton(fr, text=name, variable=v["slope"], value=i).pack(side=tk.LEFT, padx=4)
        tk.Checkbutton(fr, text="Brown only", variable=v["brown"]).pack(side=tk.LEFT, padx=(16, 4))
        for row, (key, lab, lo, hi, res, fmt) in enumerate(ROWS, 2):
            self.slide(row, lab, v[key], lo, hi, res, fmt, 480)
        row = 2 + len(ROWS)
        tk.Label(
            win, text="Ambient works for both lifts; the rest only for Detail. Effects start at Cut px, full at Cut + Fade.",
            anchor=tk.W).grid(row=row, column=0, columnspan=3, sticky=tk.W, padx=12, pady=4)
        fr = tk.Frame(win)
        fr.grid(row=row + 1, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=8)
        tk.Button(fr, text="Apply", width=8, command=self.on_apply).pack(side=tk.LEFT, padx=2)
        tk.Button(fr, text="Save", width=6, command=self.on_save).pack(side=tk.RIGHT, padx=2)
        self.m_nv, dd = self.drop(fr, fd_names, self.m_app.m_fdname, self.on_load)
        dd.pack(side=tk.RIGHT, padx=2)

    def on_apply (self):
        for key, var in self.m_v.items():
            FD[key] = type(FD[key])(var.get())
        self.m_app.drop()

    def on_save (self):
        name = save_name(simpledialog.askstring("Save face", "Name:", initialvalue=self.m_app.m_fdname, parent=self.m_win))
        if not name:
            return
        self.on_apply()
        try:
            put_json(fd_path(name), fd_dump())
        except Exception as ex:
            messagebox.showerror("Save face", str(ex), parent=self.m_win)
            return
        self.m_app.m_fdname = name
        self.m_nv.set(name)

    def on_load (self, name):
        try:
            fd_put(get_json(fd_path(name)))
        except Exception as ex:
            messagebox.showerror("Load face", str(ex), parent=self.m_win)
            return
        self.m_app.m_fdname = name
        for key, var in self.m_v.items():
            var.set(FD[key])
        self.on_apply()

#================================================================================================================================#
