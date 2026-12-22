#================================================================================================================================#
#=> - 8x8 hill board: toggle tiles, assemble from sprite sheet -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from PIL import Image, ImageTk

from header import (OUT_ROOT, UNIT_W, UNIT_H, TILE_DX, TILE_DY, MAGENTA, MATE_N, MATE_BITS)
from common import make_mask
import mate_board as mb
import rect_noise as rn
from sprite_sheet.tex_project import layout_from_manifest, is_magenta

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

BOARD_N = 8
ZOOM_MIN = 1
ZOOM_MAX = 6
DRAG_MIN = 4
SHEET_ROOT = os.path.join(OUT_ROOT, "sprite_sheets_hill")

#================================================================================================================================#
#=> - Sheet IO -
#================================================================================================================================#

def list_sheets ():
    if not os.path.isdir(SHEET_ROOT):
        return []
    out = []
    for name in sorted(os.listdir(SHEET_ROOT)):
        d = os.path.join(SHEET_ROOT, name)
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, "manifest.cfg")):
            out.append(name)
    return out

def load_sheet (name):
    d = name if os.path.isdir(name) else os.path.join(SHEET_ROOT, name)
    man = os.path.join(d, "manifest.cfg")
    lay, meta = layout_from_manifest(man)
    tex_name = meta.get("sheet_tex", "sheet_tex.png")
    path = os.path.join(d, tex_name)
    if not os.path.isfile(path):
        path = os.path.join(d, "sheet_gray.png")
    img = np.array(Image.open(path).convert("RGBA"))
    fabric = meta.get("fabric", "") or rn.FABRIC
    if not os.path.isfile(fabric):
        fabric = rn.FABRIC
    return d, lay, meta, img, fabric

def cell_rgba (sheet, lay, row, col):
    ox, oy = lay.cell_origin(row, col)
    ch, cw = lay.m_ch, lay.m_cw
    patch = sheet[oy:oy + ch, ox:ox + cw].copy()
    if patch.shape[0] < ch or patch.shape[1] < cw:
        out = np.empty((ch, cw, 4), dtype=np.uint8)
        out[:, :, 0] = MAGENTA[0]
        out[:, :, 1] = MAGENTA[1]
        out[:, :, 2] = MAGENTA[2]
        out[:, :, 3] = 0
        return out
    mag = is_magenta(patch)
    patch[mag, 3] = 0
    return patch

def make_flat (fabric_path, w, h, pad_top, cell_r=0, cell_c=0, dx=TILE_DX, dy=TILE_DY):
    ch = h + pad_top
    rgba = np.zeros((ch, w, 4), dtype=np.uint8)
    mask = make_mask(w, h)
    path = fabric_path if fabric_path and os.path.isfile(fabric_path) else rn.FABRIC
    tex = np.array(Image.open(path).convert("RGB"))
    tht, twt = tex.shape[0], tex.shape[1]
    ys, xs = np.nonzero(mask)
    tcx, tcy = w * 0.5, h * 0.5
    ddx = float(dx) if dx > 0 else 1.0
    ddy = float(dy) if dy > 0 else 1.0
    for i in range(ys.size):
        x, y = int(xs[i]), int(ys[i])
        ix = (cell_c - cell_r) * ddx + (x + 0.5 - tcx)
        iy = (cell_c + cell_r) * ddy + (y + 0.5 - tcy)
        bx = 0.5 * (ix / ddx + iy / ddy)
        by = 0.5 * (iy / ddy - ix / ddx)
        sx = int(np.floor(bx * w)) % twt
        sy = int(np.floor(by * h)) % tht
        if sx < 0:
            sx += twt
        if sy < 0:
            sy += tht
        cr, cg, cb = tex[sy, sx]
        rgba[pad_top + y, x] = (int(cr), int(cg), int(cb), 255)
    return rgba

def mate_from_hills (hills, r, c, n=BOARD_N, wrap=False, mate_board=None, use_mate_map=True,
                     step=1):
    m = 0
    step = max(1, int(step))
    bn = len(mate_board) if mate_board is not None else n
    for d, bit in enumerate(MATE_BITS):
        if d == 0:
            rr, cc = r - step, c
        elif d == 1:
            rr, cc = r, c + step
        elif d == 2:
            rr, cc = r + step, c
        else:
            rr, cc = r, c - step
        if wrap:
            rr %= n
            cc %= n
        elif rr < 0 or cc < 0 or rr >= n or cc >= n:
            continue
        if not hills[rr][cc]:
            continue
        if use_mate_map and mate_board is not None:
            # step>1 (s2): mate map is in super/large cells, same as large_board_view.
            br = (int(r) // step) % bn
            bc = (int(c) // step) % bn
            if not mb.edge_on(mate_board, br, bc, d, bn):
                continue
        m |= bit
    return m

def iso_xy (col, row, z=1):
    return (col - row) * TILE_DX * z, (col + row) * TILE_DY * z

def board_size (n, z, iw, ih):
    xs, ys = [], []
    for r in range(n):
        for c in range(n):
            x, y = iso_xy(c, r, z)
            xs.append(x)
            ys.append(y)
    pad = 12
    min_x = min(xs) - iw // 2
    min_y = min(ys) - ih // 2
    max_x = max(xs) + iw - iw // 2
    max_y = max(ys) + ih - ih // 2
    return (
        max(1, max_x - min_x + pad * 2),
        max(1, max_y - min_y + pad * 2),
        min_x, min_y, pad)

def hit_tile (mx, my, n, z, pan_x, pan_y, min_x, min_y, pad):
    best = None
    best_d = 1e18
    tw, th = UNIT_W * z, UNIT_H * z
    for r in range(n):
        for c in range(n):
            x, y = iso_xy(c, r, z)
            cx = pan_x + (x - min_x) + pad
            cy = pan_y + (y - min_y) + pad
            dx, dy = mx - cx, my - cy
            if abs(dx) / (tw * 0.5) + abs(dy) / (th * 0.5) > 1.05:
                continue
            d = dx * dx + dy * dy
            if d < best_d:
                best_d = d
                best = (r, c)
    return best

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class SpriteBoardView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Sprite Sheet Board")
        self.m_n = BOARD_N
        self.m_zoom = 2
        self.m_wrap = tk.BooleanVar(value=False)
        self.m_use_mate = tk.BooleanVar(value=True)
        self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.m_dir = ""
        self.m_lay = None
        self.m_meta = {}
        self.m_sheet = None
        self.m_fabric = rn.FABRIC
        self.m_photo = None
        self.m_cache = {}
        self.m_mate_name = mb.get_active()
        self.m_mate_board = mb.load_board(self.m_mate_name)
        self.m_pan_x = 0
        self.m_pan_y = 0
        self.m_drag = False
        self.m_dragged = False
        self.m_dx0 = 0
        self.m_dy0 = 0
        self.m_px0 = 0
        self.m_py0 = 0
        self.m_view = None
        names = list_sheets()
        mates = mb.list_boards()
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Sheet").pack(side=tk.LEFT, padx=(2, 2))
        self.m_name_v = tk.StringVar(value=names[0] if names else "")
        self.m_dd = ttk.Combobox(bar, textvariable=self.m_name_v, values=names, width=18, state="readonly")
        self.m_dd.pack(side=tk.LEFT, padx=2)
        self.m_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Button(bar, text="Reload", command=self.on_reload).pack(side=tk.LEFT, padx=2)
        tk.Label(bar, text="Mate").pack(side=tk.LEFT, padx=(8, 2))
        self.m_mate_v = tk.StringVar(value=self.m_mate_name)
        self.m_mate_dd = ttk.Combobox(bar, textvariable=self.m_mate_v, values=mates, width=12, state="readonly")
        self.m_mate_dd.pack(side=tk.LEFT, padx=2)
        self.m_mate_dd.bind("<<ComboboxSelected>>", self.on_mate_pick)
        tk.Button(bar, text="Reload Mate", command=self.on_mate_reload).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar, text="Use mate map", variable=self.m_use_mate, command=self.redraw).pack(side=tk.LEFT, padx=4)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x2", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        tk.Checkbutton(bar, text="Wrap", variable=self.m_wrap, command=self.redraw).pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Fill", command=self.on_fill).pack(side=tk.LEFT, padx=2)
        self.m_l = tk.Label(bar, text="", width=36, anchor=tk.W)
        self.m_l.pack(side=tk.LEFT, padx=8)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        body = tk.Frame(self.m_root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        tk.Label(
            body,
            text="Click: hill on/off (s2/s4 snap to 2x2/4x4). Drag: pan. Mate map gates NSEW when neighbors exist.").pack(
            side=tk.TOP, anchor=tk.W)
        self.m_can = tk.Canvas(body, bg="#2a2a2a", highlightthickness=1)
        self.m_can.pack(side=tk.TOP)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)
        if names:
            self.on_reload()
        else:
            self.m_l.config(text="no sheets in %s" % SHEET_ROOT)

    def on_pick (self, _ev=None):
        self.on_reload()

    def on_mate_pick (self, _ev=None):
        self.on_mate_reload()

    def on_mate_reload (self):
        name = self.m_mate_v.get().strip() or mb.get_active()
        self.m_mate_name = name
        self.m_mate_board = mb.load_board(name)
        self.m_mate_dd["values"] = mb.list_boards()
        self.m_cache = {}
        self.redraw()

    def on_reload (self):
        name = self.m_name_v.get().strip()
        if not name:
            return
        try:
            d, lay, meta, sheet, fabric = load_sheet(name)
        except Exception as ex:
            messagebox.showerror("Sheet", str(ex), parent=self.m_root)
            return
        prev_n = self.m_n
        self.m_dir = d
        self.m_lay = lay
        self.m_meta = meta
        self.m_sheet = sheet
        self.m_fabric = fabric
        self.m_cache = {}
        self.m_pan_x = 0
        self.m_pan_y = 0
        self.m_dd["values"] = list_sheets()
        self.m_n = self._board_n()
        if self.m_n != prev_n:
            self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.redraw()

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self.redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self.redraw()

    def _super_n (self):
        if self.m_lay is not None:
            return max(1, int(self.m_lay.m_super))
        return max(1, int(self.m_meta.get("super_n", 1)))

    def _board_n (self):
        # s1→8, s2→16, s4→32 unit cells (same count of supers as an 8-board of s1).
        return BOARD_N * self._super_n()

    def _set_super (self, sr, sc, val):
        step = self._super_n()
        if sr < 0 or sc < 0 or sr + step > self.m_n or sc + step > self.m_n:
            return False
        for dr in range(step):
            for dc in range(step):
                self.m_hills[sr + dr][sc + dc] = val
        return True

    def on_clear (self):
        self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.redraw()

    def on_fill (self):
        step = self._super_n()
        self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        if step <= 1:
            self.m_hills = [[1 for _ in range(self.m_n)] for _ in range(self.m_n)]
        else:
            for sr in range(0, self.m_n, step):
                for sc in range(0, self.m_n, step):
                    self._set_super(sr, sc, 1)
        self.redraw()

    def on_press (self, ev):
        self.m_drag = True
        self.m_dragged = False
        self.m_dx0 = ev.x
        self.m_dy0 = ev.y
        self.m_px0 = self.m_pan_x
        self.m_py0 = self.m_pan_y

    def on_drag (self, ev):
        if not self.m_drag:
            return
        dx = ev.x - self.m_dx0
        dy = ev.y - self.m_dy0
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            self.m_dragged = True
        if self.m_dragged:
            self.m_pan_x = self.m_px0 + dx
            self.m_pan_y = self.m_py0 + dy
            self._blit_view()

    def on_release (self, ev):
        if not self.m_drag:
            return
        self.m_drag = False
        if self.m_dragged:
            self.m_dragged = False
            return
        if self.m_lay is None:
            return
        z = self.m_zoom
        iw = self.m_lay.m_cw * z
        ih = self.m_lay.m_ch * z
        _bw, _bh, min_x, min_y, pad = board_size(self.m_n, z, iw, ih)
        hit = hit_tile(
            ev.x, ev.y, self.m_n, z, self.m_pan_x, self.m_pan_y, min_x, min_y, pad)
        if hit is None:
            return
        r, c = hit
        step = self._super_n()
        if step <= 1:
            self.m_hills[r][c] = 0 if self.m_hills[r][c] else 1
        else:
            sr, sc = (r // step) * step, (c // step) * step
            on = self.m_hills[sr][sc]
            self._set_super(sr, sc, 0 if on else 1)
        self.redraw()

    def _mate_n (self):
        if self.m_lay is not None and getattr(self.m_lay, "m_mate_n", None):
            return max(1, int(self.m_lay.m_mate_n))
        return max(1, int(self.m_meta.get("mate_n", MATE_N)))

    def sprite_for (self, r, c):
        lay = self.m_lay
        step = self._super_n()
        mn = self._mate_n()
        br, bc = r % mn, c % mn
        if not self.m_hills[r][c]:
            key = ("flat", br, bc)
            if key not in self.m_cache:
                self.m_cache[key] = make_flat(
                    self.m_fabric, lay.m_dw, lay.m_dh, lay.m_pad, br, bc, TILE_DX, TILE_DY)
            return self.m_cache[key]
        if step <= 1:
            mate = mate_from_hills(
                self.m_hills, r, c, self.m_n, self.m_wrap.get(),
                self.m_mate_board, self.m_use_mate.get(), 1)
            row = lay.row_for_cell(br, bc, mn)
        else:
            sr, sc = (r // step) * step, (c // step) * step
            quad = lay.quad_of(r, c)
            mate = mate_from_hills(
                self.m_hills, sr, sc, self.m_n, self.m_wrap.get(),
                self.m_mate_board, self.m_use_mate.get(), step)
            row = lay.row_for_super(sr % mn, sc % mn, quad, mn)
        col = lay.col_for_mate(mate)
        key = (row, col)
        if key not in self.m_cache:
            self.m_cache[key] = cell_rgba(self.m_sheet, lay, row, col)
        return self.m_cache[key]

    def redraw (self):
        if self.m_lay is None or self.m_sheet is None:
            return
        z = self.m_zoom
        self.m_l_zoom.config(text="x%d" % z)
        lay = self.m_lay
        pad_top = lay.m_pad
        ref_w, ref_h = lay.m_cw * z, lay.m_ch * z
        bw, bh, min_x, min_y, pad = board_size(self.m_n, z, ref_w, ref_h)
        self.m_can.config(width=bw, height=bh)
        canvas = np.zeros((bh, bw, 4), dtype=np.uint8)
        canvas[:, :, 3] = 255
        canvas[:, :, 0:3] = 42
        order = [(c, r) for r in range(self.m_n) for c in range(self.m_n)]
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        n_hill = 0
        step = self._super_n()
        for c, r in order:
            spr = self.sprite_for(r, c)
            if self.m_hills[r][c]:
                if step <= 1 or (r % step == 0 and c % step == 0):
                    n_hill += 1
                foot_cy0 = pad_top + lay.m_pp + lay.m_dh // 2
            else:
                foot_cy0 = pad_top + lay.m_dh // 2
            img = spr
            foot_cy = foot_cy0
            if z != 1:
                nw, nh = spr.shape[1] * z, spr.shape[0] * z
                img = np.array(Image.fromarray(spr, "RGBA").resize((nw, nh), Image.NEAREST))
                foot_cy = foot_cy0 * z
            x, y = iso_xy(c, r, z)
            cx = int((x - min_x) + pad)
            cy = int((y - min_y) + pad)
            ox = cx - img.shape[1] // 2
            oy = cy - int(foot_cy)
            self._blit(canvas, img, ox, oy)
        self.m_view = canvas
        self.m_l.config(text="%s  hills=%d/%d" % (
            os.path.basename(self.m_dir), n_hill, self.m_n * self.m_n))
        self._blit_view()

    def _blit_view (self):
        if self.m_view is None:
            return
        bh, bw = self.m_view.shape[0], self.m_view.shape[1]
        shown = np.zeros_like(self.m_view)
        shown[:, :, 0:3] = 42
        shown[:, :, 3] = 255
        ox, oy = int(self.m_pan_x), int(self.m_pan_y)
        self._blit(shown, self.m_view, ox, oy)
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
#=> - Main -
#================================================================================================================================#

def main (argv):
    v = SpriteBoardView()
    if len(argv) > 1 and argv[1].strip():
        name = argv[1].strip()
        v.m_name_v.set(name)
        v.on_reload()
    v.run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
