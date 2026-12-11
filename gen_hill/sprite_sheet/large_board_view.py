#================================================================================================================================#
#=> - Parallel board view for true large-tile sheets (*-large) -
#================================================================================================================================#
# Does not modify board_view.py. Pitch comes from manifest tile_dx/tile_dy (e.g. 100/50).
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from PIL import Image, ImageTk

from header import OUT_ROOT, MATE_N, TILE_DX, TILE_DY
import mate_board as mb
from sprite_sheet.board_view import (
    SHEET_ROOT, ZOOM_MIN, ZOOM_MAX, DRAG_MIN, BOARD_N,
    load_sheet, cell_rgba, make_flat, mate_from_hills, SpriteBoardView)

#================================================================================================================================#
#=> - Large-sheet helpers -
#================================================================================================================================#

def list_large_sheets ():
    if not os.path.isdir(SHEET_ROOT):
        return []
    out = []
    for name in sorted(os.listdir(SHEET_ROOT)):
        if not name.endswith("-large"):
            continue
        d = os.path.join(SHEET_ROOT, name)
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, "manifest.cfg")):
            out.append(name)
    return out

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class LargeBoardView (SpriteBoardView):
    def __init__ (self):
        self.m_tdx = TILE_DX * 2
        self.m_tdy = TILE_DY * 2
        SpriteBoardView.__init__(self)
        self.m_root.title("Large Tile Board")
        names = list_large_sheets()
        self.m_dd["values"] = names
        if names:
            prefer = [n for n in names if "s2-tuned" in n]
            self.m_name_v.set(prefer[0] if prefer else names[0])
            self.on_reload()
        else:
            self.m_l.config(text="no *-large sheets in %s" % SHEET_ROOT)

    def _iso (self, col, row, z=1):
        return (col - row) * self.m_tdx * z, (col + row) * self.m_tdy * z

    def _board_size (self, n, z, iw, ih):
        xs, ys = [], []
        for r in range(n):
            for c in range(n):
                x, y = self._iso(c, r, z)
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

    def _hit_tile (self, mx, my, n, z, pan_x, pan_y, min_x, min_y, pad):
        best = None
        best_d = 1e18
        lay = self.m_lay
        tw = (lay.m_dw if lay is not None else self.m_tdx * 2) * z
        th = (lay.m_dh if lay is not None else self.m_tdy * 2) * z
        for r in range(n):
            for c in range(n):
                x, y = self._iso(c, r, z)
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

    def on_reload (self):
        name = self.m_name_v.get().strip()
        if not name:
            return
        try:
            d, lay, meta, sheet, fabric = load_sheet(name)
        except Exception as ex:
            messagebox.showerror("Sheet", str(ex), parent=self.m_root)
            return
        self.m_dir = d
        self.m_lay = lay
        self.m_meta = meta
        self.m_sheet = sheet
        self.m_fabric = fabric
        self.m_tdx = int(meta.get("tile_dx", lay.m_dw // 2))
        self.m_tdy = int(meta.get("tile_dy", lay.m_dh // 2))
        self.m_cache = {}
        self.m_pan_x = 0
        self.m_pan_y = 0
        self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.m_dd["values"] = list_large_sheets()
        self.redraw()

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
        _bw, _bh, min_x, min_y, pad = self._board_size(self.m_n, z, iw, ih)
        hit = self._hit_tile(
            ev.x, ev.y, self.m_n, z, self.m_pan_x, self.m_pan_y, min_x, min_y, pad)
        if hit is None:
            return
        r, c = hit
        self.m_hills[r][c] = 0 if self.m_hills[r][c] else 1
        self.redraw()

    def sprite_for (self, r, c):
        lay = self.m_lay
        br, bc = r % MATE_N, c % MATE_N
        if not self.m_hills[r][c]:
            key = ("flat", br, bc)
            if key not in self.m_cache:
                self.m_cache[key] = make_flat(
                    self.m_fabric, lay.m_dw, lay.m_dh, lay.m_pad, br, bc,
                    self.m_tdx, self.m_tdy)
            return self.m_cache[key]
        mate = mate_from_hills(
            self.m_hills, r, c, self.m_n, self.m_wrap.get(),
            self.m_mate_board, self.m_use_mate.get(), 1)
        row = lay.row_for_cell(br, bc, MATE_N)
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
        bw, bh, min_x, min_y, pad = self._board_size(self.m_n, z, ref_w, ref_h)
        self.m_can.config(width=bw, height=bh)
        canvas = np.zeros((bh, bw, 4), dtype=np.uint8)
        canvas[:, :, 3] = 255
        canvas[:, :, 0:3] = 42
        order = [(c, r) for r in range(self.m_n) for c in range(self.m_n)]
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        n_hill = 0
        for c, r in order:
            spr = self.sprite_for(r, c)
            if self.m_hills[r][c]:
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
            x, y = self._iso(c, r, z)
            cx = int((x - min_x) + pad)
            cy = int((y - min_y) + pad)
            ox = cx - img.shape[1] // 2
            oy = cy - int(foot_cy)
            self._blit(canvas, img, ox, oy)
        self.m_view = canvas
        self.m_l.config(text="%s  hills=%d/%d" % (
            os.path.basename(self.m_dir), n_hill, self.m_n * self.m_n))
        self._blit_view()

#================================================================================================================================#

def main ():
    LargeBoardView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
