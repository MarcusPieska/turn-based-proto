#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import tkinter as tk
from tkinter import simpledialog, messagebox

from header import CURVE_CANVAS_W, CURVE_CANVAS_H, CURVE_HIT, CURVE_DEFAULT
import curve as curve_lib

#================================================================================================================================#
#=> - Editor -
#================================================================================================================================#

class CurveWin:
    def __init__ (self, app, name, on_done, store=None, title=None, paint=None, edit=None):
        self.m_app = app
        self.m_on = on_done
        self.m_paint = paint
        self.m_edit = edit
        self.m_lib = store if store is not None else curve_lib
        self.m_name = name if name else self.m_lib.get_active()
        self.m_pts = self.m_lib.load_line(self.m_name)
        self.m_drag = None
        self.m_ends_y = bool(getattr(self.m_lib, "ENDS_DRAG_Y", False))
        lab = title if title else getattr(self.m_lib, "TITLE", "Height Line")
        self.m_title = lab
        self.m_win = tk.Toplevel(app.m_root)
        self.m_win.title("%s: %s" % (lab, self.m_name))
        self.m_win.transient(app.m_root)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Save", command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Save As", command=self.on_save_as).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Set Default", command=self.on_default).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Reset", command=self.on_reset).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Close", command=self.on_close).pack(side=tk.RIGHT, padx=2)
        pick = tk.Frame(self.m_win)
        pick.pack(side=tk.TOP, fill=tk.X, padx=4)
        self.m_list = tk.Listbox(pick, height=5, width=28, exportselection=False)
        self.m_list.pack(side=tk.LEFT, padx=2, pady=2)
        sb = tk.Scrollbar(pick, command=self.m_list.yview)
        self.m_list.config(yscrollcommand=sb.set)
        sb.pack(side=tk.LEFT, fill=tk.Y)
        tk.Button(pick, text="Load", command=self.on_load).pack(side=tk.LEFT, padx=8)
        self.m_list.bind("<Double-Button-1>", lambda _e: self.on_load())
        self._fill()
        self.m_can = tk.Canvas(
            self.m_win, width=CURVE_CANVAS_W, height=CURVE_CANVAS_H,
            bg="#1a1a1a", highlightthickness=1)
        self.m_can.pack(side=tk.TOP, padx=4, pady=4)
        self.m_can.bind("<ButtonPress-1>", self.on_down)
        self.m_can.bind("<B1-Motion>", self.on_move)
        self.m_can.bind("<ButtonRelease-1>", self.on_up)
        self.draw()

    def _pad (self):
        return 24.0

    def to_xy (self, u, v):
        p = self._pad()
        x = p + u * (CURVE_CANVAS_W - 2.0 * p)
        y = CURVE_CANVAS_H - p - v * (CURVE_CANVAS_H - 2.0 * p)
        return x, y

    def from_xy (self, x, y):
        p = self._pad()
        uw = CURVE_CANVAS_W - 2.0 * p
        uh = CURVE_CANVAS_H - 2.0 * p
        u = (x - p) / uw if uw > 0 else 0.0
        v = (CURVE_CANVAS_H - p - y) / uh if uh > 0 else 0.0
        return max(0.0, min(1.0, u)), max(0.0, min(1.0, v))

    def draw (self):
        c = self.m_can
        c.delete("all")
        p = self._pad()
        if self.m_paint:
            self.m_paint(c, p, p, CURVE_CANVAS_W - p, CURVE_CANVAS_H - p)
        c.create_rectangle(p, p, CURVE_CANVAS_W - p, CURVE_CANVAS_H - p, outline="#444444")
        g0, g1 = getattr(self.m_lib, "GUIDE", ((0.0, 0.0), (1.0, 1.0)))
        x0, y0 = self.to_xy(*g0)
        x1, y1 = self.to_xy(*g1)
        c.create_line(x0, y0, x1, y1, fill="#333333", dash=(4, 4))
        pts = self.m_lib.clamp_pts(self.m_pts)
        self.m_pts = pts
        flat = []
        for u, v in pts:
            flat.extend(self.to_xy(u, v))
        if len(flat) >= 4:
            c.create_line(*flat, fill="#66ccff", width=2)
        for i, (u, v) in enumerate(pts):
            x, y = self.to_xy(u, v)
            end = (i == 0 or i == len(pts) - 1)
            col = "#88aa88" if end and self.m_ends_y else ("#888888" if end else "#ffcc66")
            c.create_oval(x - 5, y - 5, x + 5, y + 5, fill=col, outline="#ffffff", tags="pt")

    def _hit_pt (self, x, y):
        best, bi = CURVE_HIT + 1.0, None
        for i, (u, v) in enumerate(self.m_pts):
            px, py = self.to_xy(u, v)
            d = ((px - x) ** 2 + (py - y) ** 2) ** 0.5
            if d < best:
                best, bi = d, i
        return bi if best <= CURVE_HIT else None

    def _hit_seg (self, x, y):
        best, bi, bu, bv = CURVE_HIT + 1.0, None, 0.0, 0.0
        for i in range(len(self.m_pts) - 1):
            x0, y0 = self.to_xy(*self.m_pts[i])
            x1, y1 = self.to_xy(*self.m_pts[i + 1])
            dx, dy = x1 - x0, y1 - y0
            L2 = dx * dx + dy * dy
            if L2 < 1e-8:
                continue
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2))
            qx, qy = x0 + t * dx, y0 + t * dy
            d = ((qx - x) ** 2 + (qy - y) ** 2) ** 0.5
            if d < best:
                best = d
                bi = i
                bu, bv = self.from_xy(qx, qy)
        if best <= CURVE_HIT and bi is not None:
            return bi, bu, bv
        return None, 0.0, 0.0

    def on_down (self, ev):
        i = self._hit_pt(ev.x, ev.y)
        if i is not None:
            end = (i == 0 or i == len(self.m_pts) - 1)
            if end and not self.m_ends_y:
                return
            self.m_drag = i
            return
        si, u, v = self._hit_seg(ev.x, ev.y)
        if si is None:
            return
        if u <= 0.0 or u >= 1.0:
            return
        self.m_pts.insert(si + 1, (u, v))
        self.m_pts = self.m_lib.clamp_pts(self.m_pts)
        self.m_drag = si + 1
        if self.m_drag == 0 or self.m_drag == len(self.m_pts) - 1:
            if not self.m_ends_y:
                self.m_drag = None
        self.draw()

    def on_move (self, ev):
        if self.m_drag is None:
            return
        i = self.m_drag
        u, v = self.from_xy(ev.x, ev.y)
        if i == 0 or i == len(self.m_pts) - 1:
            if not self.m_ends_y:
                return
            self.m_pts[i] = (0.0 if i == 0 else 1.0, v)
            self.draw()
            return
        lo = self.m_pts[i - 1][0] + 1e-4
        hi = self.m_pts[i + 1][0] - 1e-4
        u = max(lo, min(hi, u))
        self.m_pts[i] = (u, v)
        self.draw()

    def on_up (self, ev):
        was = self.m_drag is not None
        self.m_drag = None
        self.m_pts = self.m_lib.clamp_pts(self.m_pts)
        self.draw()
        if was and self.m_edit:
            self.m_edit(list(self.m_pts))

    def _fill (self):
        self.m_list.delete(0, tk.END)
        names = self.m_lib.list_lines()
        for name in names:
            self.m_list.insert(tk.END, name)
        if self.m_name in names:
            i = names.index(self.m_name)
            self.m_list.selection_set(i)
            self.m_list.see(i)

    def on_load (self):
        sel = self.m_list.curselection()
        if not sel:
            return
        name = self.m_list.get(int(sel[0]))
        self.m_name = name
        self.m_pts = self.m_lib.load_line(name)
        self.m_win.title("%s: %s" % (self.m_title, self.m_name))
        self.draw()
        if self.m_on:
            self.m_on(self.m_name)

    def on_reset (self):
        self.m_pts = self.m_lib.default_pts()
        self.draw()
        if self.m_edit:
            self.m_edit(list(self.m_pts))

    def on_save (self):
        self.m_lib.save_line(self.m_name, self.m_pts)
        self.m_lib.set_active(self.m_name)
        if self.m_on:
            self.m_on(self.m_name)
        messagebox.showinfo("Save", "Saved %s" % self.m_name, parent=self.m_win)

    def on_save_as (self):
        name = simpledialog.askstring("Save As", "Line name:", initialvalue=self.m_name, parent=self.m_win)
        if not name:
            return
        self.m_name = self.m_lib.save_line(name, self.m_pts)
        self.m_lib.set_active(self.m_name)
        self.m_win.title("%s: %s" % (self.m_title, self.m_name))
        self._fill()
        if self.m_on:
            self.m_on(self.m_name)

    def on_default (self):
        self.m_lib.save_line(self.m_name, self.m_pts)
        self.m_lib.set_active(self.m_name)
        if self.m_on:
            self.m_on(self.m_name)
        messagebox.showinfo("Default", "Default line set to %s" % self.m_name, parent=self.m_win)

    def on_close (self):
        self.m_win.destroy()

    def alive (self):
        return bool(self.m_win.winfo_exists())

#================================================================================================================================#
