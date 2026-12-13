#================================================================================================================================#
#=> - 2x2 self-tile view of a saved tile map -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import numpy as np

from header import OUT_ROOT, UNIT_W, UNIT_H
from tile_map.field import tile2

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

ROOT = os.path.join(OUT_ROOT, "tile_maps")
ZOOM_MIN = 1
ZOOM_MAX = 4
COL_MAP = "#ffe14a"
COL_ATOM = "#7ec8ff"
COL_SUPER = "#ff9a3c"
_EDGE_NBR = ((-1, 0), (0, 1), (1, 0), (0, -1))

def _sheet_min (n, tw, th, dx, dy):
    x0 = y0 = None
    for r in range(n):
        for c in range(n):
            cx = (c - r) * dx
            cy = (c + r) * dy
            L, T = cx - tw // 2, cy - th // 2
            x0 = L if x0 is None else min(x0, L)
            y0 = T if y0 is None else min(y0, T)
    return x0, y0

def _diam (c, r, dx, dy):
    cx = (c - r) * dx
    cy = (c + r) * dy
    return ((cx, cy - dy), (cx + dx, cy), (cx, cy + dy), (cx - dx, cy))

def _atom_diam (c, r, g):
    dx, dy = UNIT_W // 2, UNIT_H // 2
    cx = (c - r) * dx
    cy = (c + r) * dy - (g - 1) * dy
    return ((cx, cy - dy), (cx + dx, cy), (cx, cy + dy), (cx - dx, cy))

def list_maps ():
    if not os.path.isdir(ROOT):
        return []
    out = []
    for name in sorted(os.listdir(ROOT)):
        d = os.path.join(ROOT, name)
        if os.path.isfile(os.path.join(d, "map.png")) and os.path.isfile(os.path.join(d, "map.cfg")):
            out.append(name)
    return out

def read_cfg (name):
    d = {}
    path = os.path.join(ROOT, name, "map.cfg")
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "==" not in line:
                continue
            k, v = line.split("==", 1)
            d[k] = v
    return d

class MapView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Tile map 2x2")
        self.m_names = list_maps()
        self.m_name = self.m_names[0] if self.m_names else ""
        self.m_z = 1
        self.m_photo = None
        self.m_dst = None
        self.m_g = 1
        self.m_n = 4
        self.m_show_map = tk.IntVar(value=0)
        self.m_show_atom = tk.IntVar(value=0)
        self.m_show_super = tk.IntVar(value=0)
        self._build()
        if self.m_name:
            self.redraw()
        else:
            self.m_l.config(text="no maps in %s" % ROOT)

    def _build (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Map").pack(side=tk.LEFT, padx=(2, 2))
        self.m_name_v = tk.StringVar(value=self.m_name)
        self.m_dd = ttk.Combobox(
            bar, textvariable=self.m_name_v, values=self.m_names, width=12, state="readonly")
        self.m_dd.pack(side=tk.LEFT, padx=2)
        self.m_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Button(bar, text="Reload", command=self.on_reload).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar, text="Map", variable=self.m_show_map, command=self._paint).pack(side=tk.LEFT, padx=(8, 2))
        tk.Checkbutton(bar, text="Atomic", variable=self.m_show_atom, command=self._paint).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar, text="Super", variable=self.m_show_super, command=self._paint).pack(side=tk.LEFT, padx=2)
        self.m_l = tk.Label(bar, text="", width=28, anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        self.m_can = tk.Canvas(self.m_root, width=960, height=640, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_down)
        self.m_can.bind("<B1-Motion>", self.on_drag)

    def on_pick (self, _ev=None):
        self.m_name = self.m_name_v.get()
        self.redraw()

    def on_reload (self):
        self.m_names = list_maps()
        self.m_dd["values"] = self.m_names
        if self.m_name not in self.m_names and self.m_names:
            self.m_name = self.m_names[0]
            self.m_name_v.set(self.m_name)
        self.redraw()

    def on_zoom_in (self):
        if self.m_z < ZOOM_MAX:
            self.m_z += 1
            self._paint()

    def on_zoom_out (self):
        if self.m_z > ZOOM_MIN:
            self.m_z -= 1
            self._paint()

    def on_down (self, ev):
        self.m_can.scan_mark(ev.x, ev.y)

    def on_drag (self, ev):
        self.m_can.scan_dragto(ev.x, ev.y, gain=1)

    def redraw (self):
        if not self.m_name:
            return
        cfg = read_cfg(self.m_name)
        g = int(cfg.get("gsize", "1"))
        n = int(cfg.get("n", "4"))
        path = os.path.join(ROOT, self.m_name, cfg.get("map", "map.png"))
        src = np.array(Image.open(path).convert("RGBA"))
        try:
            dst = tile2(src, g, n)
        except Exception as ex:
            messagebox.showerror("Tile map", str(ex), parent=self.m_root)
            return
        self.m_dst = dst
        self.m_g = g
        self.m_n = n
        self._paint()

    def _stroke (self, pts, z, minx, miny, color, width):
        flat = []
        for x, y in pts:
            flat.append((x - minx) * z)
            flat.append((y - miny) * z)
        self.m_can.create_line(*flat, fill=color, width=width)

    def _grids (self, z, minx, miny):
        g, n = self.m_g, self.m_n
        n2 = n * 2
        sdx, sdy = (UNIT_W * g) // 2, (UNIT_H * g) // 2
        if self.m_show_atom.get():
            na = n2 * g
            for r in range(na):
                for c in range(na):
                    pts = _atom_diam(c, r, g)
                    self._stroke(pts + (pts[0],), z, minx, miny, COL_ATOM, 1)
        if self.m_show_super.get():
            for r in range(n2):
                for c in range(n2):
                    pts = _diam(c, r, sdx, sdy)
                    self._stroke(pts + (pts[0],), z, minx, miny, COL_SUPER, 2)
        if self.m_show_map.get():
            for br in (0, n):
                for bc in (0, n):
                    for r in range(br, br + n):
                        for c in range(bc, bc + n):
                            pts = _diam(c, r, sdx, sdy)
                            for i, (dr, dc) in enumerate(_EDGE_NBR):
                                nr, nc = r + dr, c + dc
                                if br <= nr < br + n and bc <= nc < bc + n:
                                    continue
                                edge = (pts[i], pts[(i + 1) % 4])
                                self._stroke(edge, z, minx, miny, COL_MAP, 2)

    def _paint (self):
        if self.m_dst is None:
            return
        g, n = self.m_g, self.m_n
        z = self.m_z
        img = Image.fromarray(self.m_dst, "RGBA")
        if z != 1:
            img = img.resize((img.size[0] * z, img.size[1] * z), Image.NEAREST)
        self.m_photo = ImageTk.PhotoImage(img)
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)
        tw, th = UNIT_W * g, UNIT_H * g
        dx, dy = tw // 2, th // 2
        minx, miny = _sheet_min(n * 2, tw, th, dx, dy)
        self._grids(z, minx, miny)
        self.m_can.config(scrollregion=(0, 0, img.size[0], img.size[1]))
        self.m_l.config(text="%s  g%d  %dx%d  x%d" % (self.m_name, g, img.size[0], img.size[1], z))

    def run (self):
        self.m_root.mainloop()

def main (argv):
    MapView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
