#================================================================================================================================#
#=> - Debug popup: facing colors and the slope gain by facing line, with its editor, save and load -
#================================================================================================================================#

import tkinter as tk
from tkinter import simpledialog, messagebox

import numpy as np

from mtn_pop.base import Pop
from mtn_pop.opts import FD, DBG, FL, FLAT, AXES, FL_DIR, FL_EXT, save_name, names_in, fl_path, fl_load, put_json

#================================================================================================================================#
#=> - Line canvas -
#================================================================================================================================#

FL_W = 480
FL_H = 180
FL_P = 14
FL_HIT = 8
DBG_MID = (128, 128, 128)
DBG_HOT = (255, 40, 40)
DBG_COLD = (40, 40, 255)

def fl_names ():
    return names_in(FL_DIR, FL_EXT)

def fl_xy (u, v):
    return FL_P + u * (FL_W - 2 * FL_P), FL_H - FL_P - v * (FL_H - 2 * FL_P)

def fl_uv (x, y):
    u = (x - FL_P) / float(FL_W - 2 * FL_P)
    v = (FL_H - FL_P - y) / float(FL_H - 2 * FL_P)
    return min(1.0, max(0.0, u)), min(1.0, max(0.0, v))

#================================================================================================================================#
#=> - Debug -
#================================================================================================================================#

class DbgPop (Pop):
    def __init__ (self, app):
        Pop.__init__(self, app, "Debug")
        self.m_v = {}
        self.m_ax = None
        self.m_hold = None

    def build (self, win):
        v = self.m_v = {"dir": tk.IntVar(value=DBG["dir"]), "gain": tk.DoubleVar(value=DBG["gain"])}
        self.m_ax = tk.IntVar(value=FL["axis"])
        self.m_hold = None
        fr = tk.Frame(win)
        fr.grid(row=0, column=0, columnspan=3, sticky=tk.W, padx=12, pady=(12, 4))
        tk.Checkbutton(fr, text="Facing colors", variable=v["dir"]).pack(side=tk.LEFT)
        tk.Label(fr, text="Red faces", anchor=tk.W).pack(side=tk.LEFT, padx=(16, 4))
        for i, name in enumerate(AXES):
            tk.Radiobutton(fr, text=name, variable=self.m_ax, value=i, command=self.draw).pack(side=tk.LEFT, padx=4)
        self.slide(1, "Gain", v["gain"], 0.25, 8.0, 0.05, "%.2f", 400)
        tk.Label(
            win, text="Brown pixels only. Red faces the chosen way, blue faces away, gray is flat.",
            anchor=tk.W).grid(row=2, column=0, columnspan=3, sticky=tk.W, padx=12, pady=4)
        tk.Label(
            win, text="Slope gain by facing, x1/4 to x4. Flat is x1. Right click drops a point. Detail lift only.",
            anchor=tk.W).grid(row=3, column=0, columnspan=3, sticky=tk.W, padx=12, pady=(8, 2))
        self.m_c = tk.Canvas(win, width=FL_W, height=FL_H, bg="#1a1a1a", highlightthickness=1)
        self.m_c.grid(row=4, column=0, columnspan=3, padx=12, pady=(2, 0))
        self.m_c.bind("<ButtonPress-1>", self.on_down)
        self.m_c.bind("<B1-Motion>", self.on_move)
        self.m_c.bind("<ButtonRelease-1>", lambda _e: setattr(self, "m_hold", None))
        self.m_c.bind("<ButtonPress-3>", self.on_cut)
        self.m_s = tk.Canvas(win, width=FL_W, height=34, bg="#1a1a1a", highlightthickness=0)
        self.m_s.grid(row=5, column=0, columnspan=3, padx=12, pady=(0, 4))
        fr = tk.Frame(win)
        fr.grid(row=6, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=8)
        tk.Button(fr, text="Apply", width=8, command=self.on_apply).pack(side=tk.LEFT, padx=2)
        tk.Button(fr, text="Flat", width=6, command=self.on_flat).pack(side=tk.LEFT, padx=2)
        tk.Button(fr, text="Save", width=6, command=self.on_save).pack(side=tk.RIGHT, padx=2)
        self.m_nv, dd = self.drop(fr, fl_names, FL["name"], self.on_load)
        dd.pack(side=tk.RIGHT, padx=2)
        self.draw()

    def draw (self):
        c = self.m_c
        c.delete("all")
        x0, y0 = fl_xy(0.0, 0.0)
        x1, y1 = fl_xy(1.0, 1.0)
        c.create_rectangle(x0, y1, x1, y0, outline="#444444")
        for u in (0.25, 0.5, 0.75):
            x, _y = fl_xy(u, 0.0)
            c.create_line(x, y0, x, y1, fill="#333333", dash=(2, 4))
        for vv, lab in ((0.25, "x1/2"), (0.5, "x1"), (0.75, "x2")):
            _x, y = fl_xy(0.0, vv)
            c.create_line(x0, y, x1, y, fill="#555555" if vv == 0.5 else "#333333", dash=(4, 4))
            c.create_text(x0 + 3, y - 7, text=lab, fill="#777777", anchor=tk.W, font=("TkDefaultFont", 7))
        c.create_line(*[k for u, vv in FL["pts"] for k in fl_xy(u, vv)], fill="#66ccff", width=2)
        for i, (u, vv) in enumerate(FL["pts"]):
            x, y = fl_xy(u, vv)
            end = i == 0 or i == len(FL["pts"]) - 1
            c.create_oval(x - 5, y - 5, x + 5, y + 5, fill="#88aa88" if end else "#ffcc66", outline="#ffffff")
        s = self.m_s
        s.delete("all")
        mid, hot, cold = np.array(DBG_MID), np.array(DBG_HOT), np.array(DBG_COLD)
        for x in range(int(x0), int(x1) + 1):
            t = float(np.cos((x - x0) / float(x1 - x0) * 2.0 * np.pi - np.pi))
            col = mid + (hot - mid) * max(t, 0.0) + (cold - mid) * max(-t, 0.0)
            s.create_line(x, 0, x, 16, fill="#%02x%02x%02x" % tuple(int(k) for k in col))
        for u, lab in ((0.0, "-180"), (0.25, "-90"), (0.5, "0 " + AXES[self.m_ax.get()]), (0.75, "+90"), (1.0, "+180")):
            x, _y = fl_xy(u, 0.0)
            s.create_text(x, 26, text=lab, fill="#aaaaaa", font=("TkDefaultFont", 7))

    def hit (self, x, y):
        for i, (u, v) in enumerate(FL["pts"]):
            px, py = fl_xy(u, v)
            if abs(px - x) <= FL_HIT and abs(py - y) <= FL_HIT:
                return i
        return None

    def on_down (self, ev):
        i = self.hit(ev.x, ev.y)
        if i is None:
            u, v = fl_uv(ev.x, ev.y)
            if u <= 0.0 or u >= 1.0:
                return
            pts = FL["pts"]
            i = next(k for k in range(1, len(pts)) if pts[k][0] > u)
            pts.insert(i, [u, v])
        self.m_hold = i
        self.draw()

    def on_move (self, ev):
        i = self.m_hold
        if i is None:
            return
        pts = FL["pts"]
        u, v = fl_uv(ev.x, ev.y)
        if i == 0 or i == len(pts) - 1:
            pts[0][1] = v
            pts[-1][1] = v
        else:
            pts[i] = [min(pts[i + 1][0] - 1e-4, max(pts[i - 1][0] + 1e-4, u)), v]
        self.draw()

    def on_cut (self, ev):
        i = self.hit(ev.x, ev.y)
        if i is not None and 0 < i < len(FL["pts"]) - 1:
            del FL["pts"][i]
            self.draw()

    def on_flat (self):
        FL["pts"] = [list(p) for p in FLAT]
        self.draw()

    def on_save (self):
        name = save_name(simpledialog.askstring("Save line", "Name:", initialvalue=FL["name"], parent=self.m_win))
        if not name:
            return
        FL["axis"] = int(self.m_ax.get())
        try:
            put_json(fl_path(name), {"axis": FL["axis"], "pts": FL["pts"]})
        except Exception as ex:
            messagebox.showerror("Save line", str(ex), parent=self.m_win)
            return
        FL["name"] = name
        FD["line"] = name
        self.m_nv.set(name)

    def on_load (self, name):
        try:
            fl_load(name)
        except Exception as ex:
            messagebox.showerror("Load line", str(ex), parent=self.m_win)
            return
        FD["line"] = FL["name"]
        self.m_ax.set(FL["axis"])
        self.draw()
        self.on_apply()

    def on_apply (self):
        for key, var in self.m_v.items():
            DBG[key] = type(DBG[key])(var.get())
        FL["axis"] = int(self.m_ax.get())
        self.m_app.drop()

#================================================================================================================================#
