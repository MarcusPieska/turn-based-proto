#================================================================================================================================#
#=> - Debug: iso-assemble carved sheet_height vs live combine_tile (8x8) -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from PIL import Image, ImageTk

from header import MATE_N, MAGENTA
from common import make_mask
from sprite_sheet.board_view import (
    SHEET_ROOT, BOARD_N, ZOOM_MIN, ZOOM_MAX, DRAG_MIN,
    load_sheet, cell_rgba, mate_from_hills, board_size, iso_xy)
from sprite_sheet.tex_project import is_magenta
from sprite_sheet.large_bake import LargeSheetBaker
import mate_board as mb

#================================================================================================================================#
#=> - Sheet pick -
#================================================================================================================================#

def list_carve_sheets ():
    out = []
    if not os.path.isdir(SHEET_ROOT):
        return out
    for name in sorted(os.listdir(SHEET_ROOT)):
        if name.endswith("-large"):
            continue
        d = os.path.join(SHEET_ROOT, name)
        man = os.path.join(d, "manifest.cfg")
        if not os.path.isfile(man):
            continue
        try:
            _d, lay, meta, _s, _f = load_sheet(name)
        except Exception:
            continue
        sn = max(1, int(lay.m_super if lay is not None else meta.get("super_n", 1)))
        if sn != 2:
            continue
        hname = meta.get("sheet_height", "sheet_height.png")
        if not os.path.isfile(os.path.join(d, hname)):
            continue
        out.append(name)
    return out

def load_height_sheet (name):
    d, lay, meta, _tex, _fab = load_sheet(name)
    hname = meta.get("sheet_height", "sheet_height.png")
    path = os.path.join(d, hname)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    sheet = np.array(Image.open(path).convert("RGBA"))
    return d, lay, meta, sheet

def _prefer (names, needle):
    hit = [n for n in names if needle in n]
    return hit[0] if hit else (names[0] if names else "")

def _height_to_cell (vals, lay):
    ch, cw = lay.m_ch, lay.m_cw
    out = np.empty((ch, cw, 4), dtype=np.uint8)
    out[:, :, 0] = MAGENTA[0]
    out[:, :, 1] = MAGENTA[1]
    out[:, :, 2] = MAGENTA[2]
    out[:, :, 3] = 0
    uh, uw = int(vals.shape[0]), int(vals.shape[1])
    mask = make_mask(uw, uh)
    y0 = lay.m_pad + lay.m_pp
    x0 = lay.m_pp
    g = np.clip(np.rint(np.clip(vals, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
    for y in range(uh):
        yy = y0 + y
        if yy < 0 or yy >= ch:
            continue
        for x in range(uw):
            if mask[y, x] == 0:
                continue
            xx = x0 + x
            if xx < 0 or xx >= cw:
                continue
            out[yy, xx, 0] = g[y, x]
            out[yy, xx, 1] = g[y, x]
            out[yy, xx, 2] = g[y, x]
            out[yy, xx, 3] = 255
    return out

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class CarveHeightView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Carve Height Board")
        self.m_n = BOARD_N
        self.m_zoom = 2
        self.m_wrap = tk.BooleanVar(value=False)
        self.m_use_mate = tk.BooleanVar(value=True)
        self.m_stretch = tk.BooleanVar(value=False)
        self.m_src = tk.StringVar(value="Sheet")
        self.m_hills = [[1 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.m_dir = ""
        self.m_lay = None
        self.m_meta = {}
        self.m_sheet = None
        self.m_photo = None
        self.m_cache = {}
        self.m_baker = None
        self.m_live_ok = False
        self.m_mate_name = mb.get_active()
        self.m_mate_board = mb.load_board(self.m_mate_name)
        self.m_pan_x = 0
        self.m_pan_y = 0
        self.m_drag = False
        self.m_dragged = False
        self.m_dx0 = self.m_dy0 = 0
        self.m_px0 = self.m_py0 = 0
        self.m_view = None
        names = list_carve_sheets()
        mates = mb.list_boards()
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Sheet").pack(side=tk.LEFT, padx=(2, 2))
        self.m_name_v = tk.StringVar(value=_prefer(names, "s2-tuned"))
        self.m_dd = ttk.Combobox(
            bar, textvariable=self.m_name_v, values=names, width=18, state="readonly")
        self.m_dd.pack(side=tk.LEFT, padx=2)
        self.m_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Button(bar, text="Reload", command=self.on_reload).pack(side=tk.LEFT, padx=2)
        tk.Label(bar, text="Src").pack(side=tk.LEFT, padx=(8, 2))
        self.m_src_dd = ttk.Combobox(
            bar, textvariable=self.m_src, values=("Sheet", "Live"), width=8, state="readonly")
        self.m_src_dd.pack(side=tk.LEFT, padx=2)
        self.m_src_dd.bind("<<ComboboxSelected>>", self.on_src)
        tk.Label(bar, text="Mate").pack(side=tk.LEFT, padx=(8, 2))
        self.m_mate_v = tk.StringVar(value=self.m_mate_name)
        self.m_mate_dd = ttk.Combobox(
            bar, textvariable=self.m_mate_v, values=mates, width=12, state="readonly")
        self.m_mate_dd.pack(side=tk.LEFT, padx=2)
        self.m_mate_dd.bind("<<ComboboxSelected>>", self.on_mate_pick)
        tk.Checkbutton(bar, text="Use mate map", variable=self.m_use_mate, command=self.redraw).pack(
            side=tk.LEFT, padx=4)
        tk.Checkbutton(bar, text="Stretch", variable=self.m_stretch, command=self.redraw).pack(
            side=tk.LEFT, padx=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x2", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        tk.Checkbutton(bar, text="Wrap", variable=self.m_wrap, command=self.redraw).pack(
            side=tk.LEFT, padx=8)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Fill", command=self.on_fill).pack(side=tk.LEFT, padx=2)
        self.m_l = tk.Label(bar, text="", width=48, anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        body = tk.Frame(self.m_root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_l_help = tk.Label(
            body,
            text="Sheet=baked sprites. Live=s2 large+detail at world cells, carved to units (no sheet reuse).",
            anchor=tk.W)
        self.m_l_help.pack(side=tk.TOP, anchor=tk.W)
        self.m_can = tk.Canvas(body, bg="#2a2a2a", highlightthickness=1)
        self.m_can.pack(side=tk.TOP)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)
        if names:
            self.on_reload()
        else:
            self.m_l.config(text="no carved sheets in %s" % SHEET_ROOT)

    def on_pick (self, _ev=None):
        self.on_reload()

    def on_src (self, _ev=None):
        self.m_cache = {}
        self.redraw()

    def on_mate_pick (self, _ev=None):
        name = self.m_mate_v.get().strip() or mb.get_active()
        self.m_mate_name = name
        self.m_mate_board = mb.load_board(name)
        self.m_cache = {}
        self.redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self.redraw()

    def on_clear (self):
        self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.redraw()

    def on_fill (self):
        self.m_hills = [[1 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.redraw()

    def on_press (self, ev):
        self.m_drag = True
        self.m_dragged = False
        self.m_dx0, self.m_dy0 = ev.x, ev.y
        self.m_px0, self.m_py0 = self.m_pan_x, self.m_pan_y

    def on_drag (self, ev):
        if not self.m_drag:
            return
        dx, dy = ev.x - self.m_dx0, ev.y - self.m_dy0
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            self.m_dragged = True
        if self.m_dragged:
            self.m_pan_x = self.m_px0 + dx
            self.m_pan_y = self.m_py0 + dy
            self._blit_view()

    def on_release (self, ev):
        self.m_drag = False
        self.m_dragged = False

    def _load_live (self, meta):
        cfg_name = (meta.get("cfg") or "").strip() or "s2-tuned-v1"
        gsize = int(meta.get("gsize", 2) or 2)
        if gsize < 2:
            gsize = 2
        baker = LargeSheetBaker(cfg_name=cfg_name, gsize=gsize)
        baker.prepare()
        baker.m_tile_cache = {}
        baker.m_s1_cache = {}
        baker.m_carve_cache = {}
        self.m_baker = baker
        self.m_live_ok = True

    def on_reload (self):
        name = self.m_name_v.get().strip()
        if not name:
            return
        try:
            d, lay, meta, sheet = load_height_sheet(name)
        except Exception as ex:
            messagebox.showerror("Sheet", str(ex), parent=self.m_root)
            return
        if max(1, int(lay.m_super)) != 2:
            messagebox.showerror("Sheet", "need carved unit sheet (super_n==2)", parent=self.m_root)
            return
        self.m_dir, self.m_lay, self.m_meta, self.m_sheet = d, lay, meta, sheet
        try:
            self._load_live(meta)
        except Exception as ex:
            self.m_live_ok = False
            messagebox.showwarning("Live", "live noise load failed:\n%s" % ex, parent=self.m_root)
        self.m_cache = {}
        self.m_pan_x = self.m_pan_y = 0
        self.m_dd["values"] = list_carve_sheets()
        self.redraw()

    def sprite_sheet (self, r, c):
        lay = self.m_lay
        if not self.m_hills[r][c]:
            return None
        sr, sc = (r // 2) * 2, (c // 2) * 2
        quad = lay.quad_of(r, c)
        mate = mate_from_hills(
            self.m_hills, sr, sc, self.m_n, self.m_wrap.get(),
            self.m_mate_board, self.m_use_mate.get(), 2)
        row = lay.row_for_super(sr % MATE_N, sc % MATE_N, quad, MATE_N)
        col = lay.col_for_mate(mate)
        key = ("sheet", row, col)
        if key not in self.m_cache:
            self.m_cache[key] = cell_rgba(self.m_sheet, lay, row, col)
        return self.m_cache[key]

    def sprite_live (self, r, c):
        if not self.m_hills[r][c] or not self.m_live_ok or self.m_baker is None:
            return None
        lay = self.m_lay
        sr, sc = (r // 2) * 2, (c // 2) * 2
        lr, lc = sr // 2, sc // 2
        qi = lay.quad_of(r, c)
        mate = mate_from_hills(
            self.m_hills, sr, sc, self.m_n, self.m_wrap.get(),
            self.m_mate_board, self.m_use_mate.get(), 2)
        key = ("live", lr, lc, qi, mate, self.m_use_mate.get(), self.m_wrap.get())
        if key in self.m_cache:
            return self.m_cache[key]
        baker = self.m_baker
        board = baker.board_for_mate(lr % MATE_N, lc % MATE_N, mate)
        quads_h, _qm = baker._carved_quads(lr, lc, board, mate, lr, lc)
        cell = _height_to_cell(quads_h[qi], lay)
        self.m_cache[key] = cell
        return cell

    def sprite_for (self, r, c):
        if self.m_src.get() == "Live":
            return self.sprite_live(r, c)
        return self.sprite_sheet(r, c)

    def _stretch_board (self, canvas):
        mag = is_magenta(canvas) | (canvas[:, :, 3] == 0)
        on = ~mag
        if not np.any(on):
            return canvas
        g = canvas[:, :, 0].astype(np.float64)
        vals = g[on]
        lo, hi = float(vals.min()), float(vals.max())
        if hi <= lo + 1e-6:
            return canvas
        out = canvas.copy()
        mapped = np.clip(np.rint((g - lo) * (255.0 / (hi - lo))), 0, 255).astype(np.uint8)
        out[on, 0] = mapped[on]
        out[on, 1] = mapped[on]
        out[on, 2] = mapped[on]
        out[on, 3] = 255
        return out

    def redraw (self):
        if self.m_lay is None or self.m_sheet is None:
            return
        if self.m_src.get() == "Live" and not self.m_live_ok:
            self.m_l.config(text="live noise not loaded")
            return
        z = self.m_zoom
        self.m_l_zoom.config(text="x%d" % z)
        lay = self.m_lay
        bw, bh, min_x, min_y, pad = board_size(self.m_n, z, lay.m_cw * z, lay.m_ch * z)
        self.m_can.config(width=bw, height=bh)
        canvas = np.zeros((bh, bw, 4), dtype=np.uint8)
        canvas[:, :, 3] = 255
        canvas[:, :, 0:3] = 42
        order = [(c, r) for r in range(self.m_n) for c in range(self.m_n)]
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        n_hill = 0
        for c, r in order:
            spr = self.sprite_for(r, c)
            if spr is None:
                continue
            n_hill += 1
            foot_cy0 = lay.m_pad + lay.m_pp + lay.m_dh // 2
            img = spr
            foot_cy = foot_cy0
            if z != 1:
                nw, nh = spr.shape[1] * z, spr.shape[0] * z
                img = np.array(Image.fromarray(spr, "RGBA").resize((nw, nh), Image.NEAREST))
                foot_cy = foot_cy0 * z
            x, y = iso_xy(c, r, z)
            cx = int((x - min_x) + pad)
            cy = int((y - min_y) + pad)
            self._blit(canvas, img, cx - img.shape[1] // 2, cy - int(foot_cy))
        if self.m_stretch.get():
            canvas = self._stretch_board(canvas)
        self.m_view = canvas
        self.m_l.config(text="%s  [%s]  hills=%d" % (
            os.path.basename(self.m_dir), self.m_src.get(), n_hill))
        self._blit_view()

    def _blit_view (self):
        if self.m_view is None:
            return
        shown = np.zeros_like(self.m_view)
        shown[:, :, 0:3] = 42
        shown[:, :, 3] = 255
        self._blit(shown, self.m_view, int(self.m_pan_x), int(self.m_pan_y))
        self.m_photo = ImageTk.PhotoImage(Image.fromarray(shown, "RGBA"))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)

    def _blit (self, dst, src, ox, oy):
        ch, cw = src.shape[0], src.shape[1]
        dh, dw = dst.shape[0], dst.shape[1]
        y0, y1 = max(0, oy), min(dh, oy + ch)
        x0, x1 = max(0, ox), min(dw, ox + cw)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        a = patch[:, :, 3] > 0
        d = dst[y0:y1, x0:x1]
        d[a] = patch[a]

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#

def main (argv):
    v = CarveHeightView()
    if len(argv) > 1 and argv[1].strip():
        v.m_name_v.set(argv[1].strip())
        v.on_reload()
    if len(argv) > 2 and argv[2].strip().lower() in ("live", "sheet"):
        v.m_src.set(argv[2].strip().capitalize())
        v.on_src()
    v.run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
