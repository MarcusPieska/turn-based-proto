#================================================================================================================================#
#=> - Art-noise board: a 16x16 mix board drawn from baked spans by the engine module (libart_noise.so), timed per frame -
#================================================================================================================================#

import ctypes
import os
import subprocess
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from PIL import Image, ImageDraw, ImageTk

from header import UNIT_W, UNIT_H
from container_view import BG, DRAG_MIN, CW, unit_xy, load_board, blit, px_ring
from lift_view import cell_origin, read_cfg
from mix_view_hill import N_UNIT, CAN_W, CAN_H, kind_of, slot, s2_fall, s4_fall, s4_s1d, hit_unit, bounds_of, flat_spr
from mix_view_mtn import ST_FLAT, ST_HILL, ST_MTN, SIZES, BRUSH, MIX_DIR, MIX_EXT, brush_at, grid_of, over_lines, list_saves
from mtn_pop.opts import get_json
from mtn_pop.tex_pop import BL_MAX, BLENDS
from art_view import get_rgb
from art_bake import DEF_CFG, art_dir

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

ENG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game_engine_dev", "art_noise")
LIB_SO = os.path.join(ENG_DIR, "libart_noise.so")
FOOT = UNIT_H + 24
Z_MAX = 4
N_BENCH = 50
COL_ODD = (255, 60, 60, 255)
GRID_TXT = ("No grid", "Grid")
ADD_TXT = ("Baked pairs", "Runtime add", "Fused cache")
CK_TXT = ("Full feet", "Checker feet")
N_ITEM = 12

#================================================================================================================================#
#=> - Engine -
#================================================================================================================================#

class ArtLib:
    def __init__ (self, adir):
        if not os.path.isfile(LIB_SO):
            subprocess.run([os.path.join(ENG_DIR, "art_comp")], check=True)
        lib = ctypes.CDLL(LIB_SO)
        vp, ci, cp = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
        pi, pu = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint8)
        lib.an_open.restype, lib.an_open.argtypes = vp, [cp]
        lib.an_close.argtypes = [vp]
        lib.an_err.restype, lib.an_err.argtypes = cp, [vp]
        lib.an_blend.argtypes = [vp, ci, ci, ci, ci]
        lib.an_find.restype, lib.an_find.argtypes = ci, [vp, cp]
        lib.an_feet.restype, lib.an_feet.argtypes = ci, [vp]
        lib.an_drop.argtypes = [vp]
        lib.an_ck.restype, lib.an_ck.argtypes = ci, [vp, ci]
        lib.an_pairs.restype = ctypes.c_long
        lib.an_pairs.argtypes = [vp, ctypes.POINTER(ctypes.c_long)]
        lib.an_info.restype, lib.an_info.argtypes = ci, [vp, ci, ci, pi]
        lib.an_frame.restype = ctypes.c_long
        lib.an_frame.argtypes = [vp, pu, ci, ci, pi, ci, ctypes.POINTER(ctypes.c_double)]
        self.m_lib = lib
        self.m_h = lib.an_open(adir.encode())
        err = lib.an_err(self.m_h).decode()
        if err:
            raise RuntimeError(err)

    def find (self, name):
        return self.m_lib.an_find(self.m_h, name.encode())

    def feet (self):
        return self.m_lib.an_feet(self.m_h) != 0

    def drop (self):
        self.m_lib.an_drop(self.m_h)

    def ck (self, on):
        return self.m_lib.an_ck(self.m_h, on)

    def pairs (self):
        nb = ctypes.c_long()
        n = self.m_lib.an_pairs(self.m_h, ctypes.byref(nb))
        return n, nb.value

    def info (self, si, lay):
        out = (ctypes.c_int * 5)()
        if self.m_lib.an_info(self.m_h, si, lay, out) != 0:
            raise RuntimeError("no sheet %d" % si)
        return tuple(out)

    def blend (self, b0, b1, s0, s1):
        self.m_lib.an_blend(self.m_h, b0, b1, s0, s1)

    def frame (self, fr, it):
        sec = ctypes.c_double()
        n = len(it) // N_ITEM
        px = self.m_lib.an_frame(
            self.m_h, fr.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), fr.shape[1], fr.shape[0],
            it.ctypes.data_as(ctypes.POINTER(ctypes.c_int)), n, ctypes.byref(sec))
        return px, sec.value

#================================================================================================================================#
#=> - Board -
#================================================================================================================================#

def pick (boards, grid, r, c, recur, skip):
    g = kind_of(grid, r, c, skip)
    if g is None:
        return None
    if g == 2:
        got = s2_fall(grid, boards[2], r, c, recur, skip)
        if got is not None:
            return ("s2s1",) + tuple(got)
    if g == 4:
        got = s4_s1d(grid, boards[4], r, c, recur, skip)
        if got is not None:
            return ("s4s1d",) + tuple(got)
        got = s4_fall(grid, boards[4], r, c, recur, skip)
        if got is not None:
            return ("s4s2",) + tuple(got)
    return ("s%d" % g,) + tuple(slot(g, r, c, grid, boards[g]))

def tiles_of (lib, st, boards, recur, skip):
    mtn, hill = grid_of(st, ST_MTN), grid_of(st, ST_HILL)
    land = [[1 if st[r][c] != ST_FLAT else 0 for c in range(N_UNIT)] for r in range(N_UNIT)]
    order = sorted(((r, c) for r in range(N_UNIT) for c in range(N_UNIT)), key=lambda t: (t[0] + t[1], -t[1]))
    out, odd = [], []
    for r, c in order:
        s = st[r][c]
        if s == ST_FLAT:
            continue
        own = pick(boards, mtn if s == ST_MTN else hill, r, c, recur, skip)
        if own is None:
            continue
        hp = pick(boards, land, r, c, recur, skip) or own
        if s == ST_MTN:
            if hp != own:
                odd.append((r, c))
            name, row, col, lay = own + (0,)
        else:
            name, row, col, lay = hp + (1,)
        si = lib.find(name)
        _rows, _cols, cw, _oh, hd = lib.info(si, lay)
        cx, cy = unit_xy(r, c)
        ox, oy = cell_origin(cx, cy, cw, FOOT, hd)
        out.append((name, si, lay, row, col, r, c, ox - cx, oy - cy, hp[0], lib.find(hp[0]), hp[1], hp[2]))
    return out, odd

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class ArtBoard:
    def __init__ (self, cfg, save):
        self.m_root = tk.Tk()
        self.m_root.title("Art-noise board " + cfg)
        self.m_dir = art_dir(cfg)
        self.m_art = read_cfg(os.path.join(self.m_dir, "art.cfg"))
        self.m_lib = ArtLib(self.m_dir)
        self.m_land = get_rgb(os.path.join(self.m_dir, "tex_land.png"))
        self.m_boards = {g: load_board(g) for g in SIZES}
        top = max(self.m_lib.info(si, 0)[4] for si in range(len(self.m_art["sheets"].split(","))))
        self.m_minx, self.m_miny, bw, bh = bounds_of(CW, FOOT, top)
        self.m_bw, self.m_bh = bw, bh
        self.m_st = [[ST_FLAT for _ in range(N_UNIT)] for _ in range(N_UNIT)]
        self.m_recur = 0
        self.m_skip = 2
        self.m_brush = 1
        self.m_grid = 0
        self.m_mark = 0
        self.m_add = 1 if self.m_lib.feet() else 0
        self.m_ck = 0
        self.m_z = 1
        self.m_save = save
        self.m_base = None
        self.m_img = None
        self.m_photo = None
        self.m_tiles = []
        self.m_odd = []
        self.m_job = None
        self.m_x = 0.0
        self.m_y = 0.0
        self.m_drag = False
        self.m_moved = False
        self.m_x0 = 0
        self.m_y0 = 0
        self.m_px = 0.0
        self.m_py = 0.0
        self.m_b = {k: tk.IntVar(value=int(self.m_art[k])) for k, _l in BLENDS}
        self._build()
        self._base()
        self.load(save)

    def _build (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Button(bar, text="Zoom -", width=8, command=lambda: self.zoom(self.m_z - 1)).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=lambda: self.zoom(self.m_z + 1)).pack(side=tk.LEFT, padx=2)
        self.m_bbr = tk.Button(bar, text="s1", width=5, command=self.on_brush)
        self.m_bbr.pack(side=tk.LEFT, padx=(8, 2))
        self.m_bgrid = tk.Button(bar, text=GRID_TXT[0], width=8, command=self.on_grid)
        self.m_bgrid.pack(side=tk.LEFT, padx=2)
        self.m_bmark = tk.Button(bar, text="Mark off", width=8, command=self.on_mark)
        self.m_bmark.pack(side=tk.LEFT, padx=2)
        self.m_badd = tk.Button(bar, text=ADD_TXT[self.m_add], width=12, command=self.on_add)
        self.m_badd.pack(side=tk.LEFT, padx=2)
        self.m_bck = tk.Button(bar, text=CK_TXT[self.m_ck], width=12, command=self.on_ck)
        self.m_bck.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Bench", width=8, command=self.on_bench).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Export", width=8, command=self.on_export).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        self.m_sv = tk.StringVar(value=self.m_save)
        dd = ttk.Combobox(bar, textvariable=self.m_sv, values=list_saves(), width=16, state="readonly")
        dd.pack(side=tk.RIGHT, padx=2)
        dd.bind("<<ComboboxSelected>>", lambda _e: self.load(self.m_sv.get()))
        bar2 = tk.Frame(self.m_root)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4)
        for key, lab in BLENDS:
            tk.Scale(
                bar2, from_=0, to=BL_MAX, resolution=1, orient=tk.HORIZONTAL, length=180, label=lab,
                variable=self.m_b[key], command=lambda _v: self.on_blend()).pack(side=tk.LEFT, padx=4)
        self.m_l = tk.Label(self.m_root, text="", anchor=tk.W, justify=tk.LEFT)
        self.m_l.pack(side=tk.TOP, fill=tk.X, padx=6)
        tk.Label(
            self.m_root, anchor=tk.W,
            text="Left click cycles the brush, right click back. Mark: mountains whose land hill is not the baked pair.").pack(
            side=tk.TOP, anchor=tk.W, padx=6)
        self.m_can = tk.Canvas(self.m_root, width=CAN_W, height=CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        for b in (1, 3):
            self.m_can.bind("<ButtonPress-%d>" % b, self.on_press)
            self.m_can.bind("<B%d-Motion>" % b, self.on_drag)
            self.m_can.bind("<ButtonRelease-%d>" % b, self.on_release)

    def _base (self):
        base = np.empty((self.m_bh, self.m_bw, 4), np.uint8)
        base[:, :] = BG
        self.m_base = base
        self.m_flats = {}

    def load (self, name):
        if not name:
            return
        try:
            d = get_json(os.path.join(MIX_DIR, name + MIX_EXT))
        except Exception as ex:
            messagebox.showerror("Art board", str(ex), parent=self.m_root)
            return
        self.m_st = [[int(v) % 3 for v in row] for row in d.get("tiles", self.m_st)]
        self.m_recur = 1 if int(d.get("recur", 0)) else 0
        self.m_skip = int(d.get("skip", 2)) % 3
        self.m_save = name
        self.rebuild(True)

    def rebuild (self, center):
        self.m_tiles, self.m_odd = tiles_of(self.m_lib, self.m_st, self.m_boards, bool(self.m_recur), self.m_skip)
        self.items()
        self.redraw(center)

    def items (self):
        it = []
        for _n, si, lay, row, col, r, c, dx, dy, _hn, hsi, hrow, hcol in self.m_tiles:
            cx, cy = unit_xy(r, c)
            if lay == 0 and self.m_add:
                x, y = cx - CW // 2 - self.m_minx, cy - FOOT // 2 - self.m_miny
                it.append((self.m_add, si, 0, row, col, hsi, hrow, hcol, r, c, x, y))
            else:
                it.append((0, si, lay, row, col, -1, 0, 0, r, c, cx + dx - self.m_minx, cy + dy - self.m_miny))
        self.m_it = np.ascontiguousarray(np.array(it, np.int32).reshape(-1))

    def flats (self):
        fr = self.m_base.copy()
        for r in range(N_UNIT):
            for c in range(N_UNIT):
                if self.m_st[r][c] != ST_FLAT:
                    continue
                cx, cy = unit_xy(r, c)
                spr = flat_spr(self.m_land, r, c, 1, self.m_flats)
                blit(fr, spr, cx - UNIT_W // 2 - self.m_minx, cy - UNIT_H // 2 - self.m_miny)
        return fr

    def redraw (self, center):
        fr = self.flats()
        px, sec = self.m_lib.frame(fr, self.m_it)
        if self.m_grid:
            fr = over_lines(fr, self.m_minx, self.m_miny, 1)
        if self.m_mark and self.m_odd:
            im = Image.fromarray(fr, "RGBA")
            pen = ImageDraw.Draw(im)
            for r, c in self.m_odd:
                cx, cy = unit_xy(r, c)
                pen.line(px_ring(cx, cy, UNIT_W // 2, UNIT_H // 2, self.m_minx, self.m_miny, 1), fill=COL_ODD, width=2)
            fr = np.array(im)
        self.m_img = fr
        nh = sum(v == ST_HILL for row in self.m_st for v in row)
        nm = sum(v == ST_MTN for row in self.m_st for v in row)
        self.m_l.config(text=(
            "%s  hills %d  mountains %d  sprites %d   %s   engine draw %.3f ms  %d px  %.2f ns/px   "
            "pairs off-slot %d/%d   frame %dx%d") % (
            self.m_save, nh, nm, len(self.m_tiles), self.mode(), 1e3 * sec, px, 1e9 * sec / max(px, 1),
            len(self.m_odd), nm, self.m_bw, self.m_bh) + ("   cache %d pairs %d KB" % self.cache() if self.m_add == 2 else ""))
        if center:
            self.m_x = (self.m_bw - CAN_W / float(self.m_z)) / 2.0
            self.m_y = (self.m_bh - CAN_H / float(self.m_z)) / 2.0
        self.show()

    def show (self):
        if self.m_img is None:
            return
        z, img = self.m_z, self.m_img
        w, h = CAN_W // z + 1, CAN_H // z + 1
        x0, y0 = int(np.floor(self.m_x)), int(np.floor(self.m_y))
        sub = np.empty((h, w, 4), np.uint8)
        sub[:, :] = BG
        ax0, ay0 = max(0, x0), max(0, y0)
        ax1, ay1 = min(img.shape[1], x0 + w), min(img.shape[0], y0 + h)
        if ax0 < ax1 and ay0 < ay1:
            sub[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0] = img[ay0:ay1, ax0:ax1]
        if z > 1:
            sub = np.repeat(np.repeat(sub, z, 0), z, 1)
        self.m_photo = ImageTk.PhotoImage(Image.fromarray(sub[:CAN_H, :CAN_W], "RGBA"))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)

    def zoom (self, z):
        z = max(1, min(Z_MAX, z))
        if z == self.m_z:
            return
        cx = self.m_x + CAN_W / (2.0 * self.m_z)
        cy = self.m_y + CAN_H / (2.0 * self.m_z)
        self.m_z = z
        self.m_x = cx - CAN_W / (2.0 * z)
        self.m_y = cy - CAN_H / (2.0 * z)
        self.show()

    def on_brush (self):
        self.m_brush = BRUSH[(BRUSH.index(self.m_brush) + 1) % len(BRUSH)]
        self.m_bbr.config(text="s%d" % self.m_brush)

    def on_grid (self):
        self.m_grid = 1 - self.m_grid
        self.m_bgrid.config(text=GRID_TXT[self.m_grid])
        self.redraw(False)

    def on_mark (self):
        self.m_mark = 1 - self.m_mark
        self.m_bmark.config(text="Mark on" if self.m_mark else "Mark off")
        self.redraw(False)

    def on_add (self):
        if not self.m_lib.feet():
            self.m_l.config(text="no foot data in this bake; re-run bake_art.sh")
            return
        self.m_add = (self.m_add + 1) % len(ADD_TXT)
        self.m_badd.config(text=ADD_TXT[self.m_add])
        if self.m_add == 2:
            self.m_lib.drop()
        self.items()
        self.redraw(False)

    def mode (self):
        return ADD_TXT[self.m_add].lower() + (", " + CK_TXT[self.m_ck].lower() if self.m_add else "")

    def on_ck (self):
        if self.m_lib.ck(-1) < 0:
            self.m_l.config(text="no checker feet in this bake; re-run bake_art.sh")
            return
        self.m_ck = self.m_lib.ck(1 - self.m_ck)
        self.m_bck.config(text=CK_TXT[self.m_ck])
        self.redraw(False)

    def cache (self):
        n, nb = self.m_lib.pairs()
        return n, nb // 1024

    def on_blend (self):
        for a, b in (("b0", "b1"), ("s0", "s1")):
            if self.m_b[b].get() < self.m_b[a].get():
                self.m_b[b].set(self.m_b[a].get())
        if self.m_job is not None:
            self.m_root.after_cancel(self.m_job)
        self.m_job = self.m_root.after(60, self._blend)

    def _blend (self):
        self.m_job = None
        self.m_lib.blend(*[int(self.m_b[k].get()) for k, _l in BLENDS])
        self.redraw(False)

    def on_bench (self):
        fr = self.flats()
        best, px = 1e9, 0
        for _i in range(N_BENCH):
            work = fr.copy()
            px, sec = self.m_lib.frame(work, self.m_it)
            best = min(best, sec)
        self.m_l.config(text="bench %s  %s  %d passes  best %.3f ms  %d sprites  %d px  %.2f ns/px  %.1f us/sprite" % (
            self.m_save, self.mode(), N_BENCH, 1e3 * best, len(self.m_tiles), px,
            1e9 * best / max(px, 1), 1e6 * best / max(len(self.m_tiles), 1)))

    def on_export (self):
        path = os.path.join(self.m_dir, (self.m_save or "board") + ".board")
        with open(path, "w", encoding="utf-8") as f:
            f.write("art_board %d\n" % N_UNIT)
            for name, _si, lay, row, col, r, c, dx, dy, hname, _hsi, hrow, hcol in self.m_tiles:
                f.write("%s %d %d %d %d %d %d %d %s %d %d\n" % (name, lay, row, col, r, c, dx, dy, hname, hrow, hcol))
        self.m_l.config(text="wrote %s  (run: game_engine_dev/art_noise/art_tester %s %s)" % (path, self.m_dir, path))

    def on_press (self, ev):
        self.m_drag = True
        self.m_moved = False
        self.m_x0, self.m_y0 = ev.x, ev.y
        self.m_px, self.m_py = self.m_x, self.m_y

    def on_drag (self, ev):
        if not self.m_drag:
            return
        dx, dy = ev.x - self.m_x0, ev.y - self.m_y0
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            self.m_moved = True
        if self.m_moved:
            self.m_x = self.m_px - dx / float(self.m_z)
            self.m_y = self.m_py - dy / float(self.m_z)
            self.show()

    def on_release (self, ev):
        if not self.m_drag:
            return
        self.m_drag = False
        if self.m_moved:
            return
        wx = self.m_minx + self.m_x + ev.x / float(self.m_z)
        wy = self.m_miny + self.m_y + ev.y / float(self.m_z)
        hit = hit_unit(wx, wy)
        if hit is None:
            return
        brush_at(self.m_st, hit[0], hit[1], self.m_brush, 1 if ev.num == 1 else -1)
        self.rebuild(False)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    cfg = argv[1].strip() if len(argv) > 1 and argv[1].strip() else DEF_CFG
    save = argv[2].strip() if len(argv) > 2 and argv[2].strip() else cfg
    ArtBoard(cfg, save).run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
