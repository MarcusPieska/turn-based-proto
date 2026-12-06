#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import tkinter as tk
from PIL import Image, ImageTk, ImageDraw
import numpy as np

from header import UNIT_W, UNIT_H, TILE_DX, TILE_DY, MAGENTA, MATE_N, MATE_PREVIEW_N
from common import mate_mode_lab, mate_mask_name
import mate_board as mb
import set_bake as sb

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

TILE_N = 3
ZOOM_MIN = 1
ZOOM_MAX = 12

def _clear_key (img):
    a = np.array(img.convert("RGBA"))
    mag = ((a[:, :, 0] == MAGENTA[0]) & (a[:, :, 1] == MAGENTA[1]) & (a[:, :, 2] == MAGENTA[2]))
    a[mag, 3] = 0
    return Image.fromarray(a, "RGBA")

def _iso_xy (col, row, ssize=1):
    s = max(1, int(ssize))
    return (col - row) * TILE_DX * s, (col + row) * TILE_DY * s

def _cells (n, ssize=1):
    out = []
    for row in range(n):
        for col in range(n):
            out.append((col, row, _iso_xy(col, row, ssize)))
    out.sort(key=lambda t: (t[0] + t[1], -t[0]))
    return out

def _sheet_size (iw, ih, n, ssize=1):
    cells = _cells(n, ssize)
    xs = [x for _, _, (x, _) in cells]
    ys = [y for _, _, (_, y) in cells]
    pad = 8
    min_x = min(xs) - iw // 2
    min_y = min(ys) - ih // 2
    max_x = max(xs) + (iw - iw // 2)
    max_y = max(ys) + (ih - ih // 2)
    cw = max(1, max_x - min_x + pad * 2)
    ch = max(1, max_y - min_y + pad * 2)
    return cw, ch, min_x, min_y, pad, cells

def _checker (w, h, s=8):
    out = Image.new("RGB", (w, h), (110, 140, 90))
    px = out.load()
    for y in range(h):
        for x in range(w):
            if ((x // s) + (y // s)) & 1:
                px[x, y] = (95, 125, 78)
    return out

def build_tile_sheet (img, grid=False, ssize=1, n=TILE_N):
    src = _clear_key(img)
    iw, ih = src.size
    ssize = max(1, int(ssize))
    n = max(1, int(n))
    cw, ch, min_x, min_y, pad, cells = _sheet_size(iw, ih, n, ssize)
    base = _checker(cw, ch).convert("RGBA")
    for col, row, (x, y) in cells:
        ox = int((x - min_x) + pad - iw // 2)
        oy = int((y - min_y) + pad - ih // 2)
        base.alpha_composite(src, (ox, oy))
    if grid:
        draw = ImageDraw.Draw(base)
        sw = UNIT_W * ssize
        sh = UNIT_H * ssize
        for col, row, (x, y) in cells:
            cx = int((x - min_x) + pad)
            cy = int((y - min_y) + pad)
            pts = [
                (cx, cy - sh // 2),
                (cx + sw // 2, cy),
                (cx, cy + sh // 2),
                (cx - sw // 2, cy),
            ]
            draw.polygon(pts, outline=(200, 200, 80))
    return base.convert("RGB")

def build_mate_sheet (grid_imgs, grid=False, ssize=1, labels=False, board=None):
    n = len(grid_imgs)
    bn = len(board) if board is not None else MATE_N
    first = None
    for row in grid_imgs:
        for im in row:
            if im is not None:
                first = im
                break
        if first is not None:
            break
    if first is None:
        return None
    src0 = _clear_key(first)
    iw, ih = src0.size
    ssize = max(1, int(ssize))
    cw, ch, min_x, min_y, pad, cells = _sheet_size(iw, ih, n, ssize)
    base = _checker(cw, ch).convert("RGBA")
    marks = []
    for col, row, (x, y) in cells:
        im = grid_imgs[row][col] if row < len(grid_imgs) and col < len(grid_imgs[row]) else None
        cx = int((x - min_x) + pad)
        cy = int((y - min_y) + pad)
        br, bc = row % bn, col % bn
        idx = br * bn + bc
        mask = 0
        if board is not None:
            mask = int(board[br][bc]) & 15
        marks.append((cx, cy, idx, mask))
        if im is None:
            continue
        src = _clear_key(im)
        if src.size != (iw, ih):
            src = src.resize((iw, ih), Image.NEAREST)
        ox = int(cx - iw // 2)
        oy = int(cy - ih // 2)
        base.alpha_composite(src, (ox, oy))
    if grid:
        draw = ImageDraw.Draw(base)
        sw = UNIT_W * ssize
        sh = UNIT_H * ssize
        for col, row, (x, y) in cells:
            cx = int((x - min_x) + pad)
            cy = int((y - min_y) + pad)
            pts = [
                (cx, cy - sh // 2),
                (cx + sw // 2, cy),
                (cx, cy + sh // 2),
                (cx - sw // 2, cy),
            ]
            draw.polygon(pts, outline=(200, 200, 80))
    if labels:
        draw = ImageDraw.Draw(base)
        for cx, cy, idx, mask in marks:
            lab = "%02d" % idx
            tag = mate_mask_name(mask)
            draw.text((cx - 10, cy - 18), lab, fill=(255, 255, 80))
            draw.text((cx - 18, cy + 4), tag, fill=(160, 220, 255))
    return base.convert("RGB")

def open_tile_preview (app, img, title="Tile Preview"):
    name = getattr(app, "m_set_name", "") or ""
    n = int(getattr(app, "m_set_n", 0) or 0)
    if name and n > 0:
        board = mb.load_board(mb.get_active())
        lifts = sb.load_board_lifts(app, name, board, MATE_PREVIEW_N)
        sheet = build_mate_sheet(lifts, False, getattr(app, "m_ssize", 1), False, board)
        if sheet is not None:
            TileWin(app, img, title, sheet=sheet, mate=True, board=board, lifts=lifts)
            return
    TileWin(app, img, title)

#================================================================================================================================#
#=> - Popup -
#================================================================================================================================#

class TileWin:
    def __init__ (self, app, img, title="Tile Preview", sheet=None, mate=False, board=None, lifts=None):
        self.m_app = app
        self.m_img = img
        self.m_sheet0 = sheet
        self.m_mate = bool(mate)
        self.m_board = board
        self.m_lifts = lifts
        self.m_live = False
        self.m_labels = False
        self.m_mmap = 0
        self.m_ssize = int(getattr(app, "m_ssize", 1))
        self.m_grid = False
        self.m_zoom = 1
        self.m_sheet = None
        self.m_photo = None
        self.m_win = tk.Toplevel(app.m_root)
        self.m_win.title(title)
        self.m_win.transient(app.m_root)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_b_grid = tk.Button(bar, text="Grid On", width=10, command=self.on_grid)
        self.m_b_grid.pack(side=tk.LEFT, padx=2)
        self.m_b_lab = tk.Button(bar, text="Index On", width=10, command=self.on_labels)
        self.m_b_lab.pack(side=tk.LEFT, padx=2)
        if self.m_mate:
            self.m_b_live = tk.Button(bar, text="Live Board", width=10, command=self.on_live)
            self.m_b_live.pack(side=tk.LEFT, padx=2)
            self.m_b_map = tk.Button(bar, text="Map %s" % mate_mode_lab(0), width=10, command=self.on_map)
            self.m_b_map.pack(side=tk.LEFT, padx=2)
            self.m_l_map = tk.Label(bar, text="disk", width=8)
            self.m_l_map.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="1:1", width=6, command=self.on_zoom_reset).pack(side=tk.LEFT, padx=2)
        self.m_l_zoom = tk.Label(bar, text="x1", width=4)
        self.m_l_zoom.pack(side=tk.LEFT, padx=4)
        if self.m_mate:
            tk.Label(bar, text="mate %dx%d" % (MATE_PREVIEW_N, MATE_PREVIEW_N)).pack(side=tk.LEFT, padx=6)
        else:
            tk.Label(bar, text="%dx%d" % (self.m_ssize, self.m_ssize)).pack(side=tk.LEFT, padx=6)
        tk.Button(bar, text="Close", command=self.m_win.destroy).pack(side=tk.RIGHT, padx=2)
        if img is None and sheet is None:
            tk.Label(self.m_win, text="No Tile Image").pack(padx=8, pady=8)
            return
        wrap = tk.Frame(self.m_win)
        wrap.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.m_can = tk.Canvas(wrap, bg="#202020", highlightthickness=1)
        self.m_sx = tk.Scrollbar(wrap, orient=tk.HORIZONTAL, command=self.m_can.xview)
        self.m_sy = tk.Scrollbar(wrap, orient=tk.VERTICAL, command=self.m_can.yview)
        self.m_can.config(xscrollcommand=self.m_sx.set, yscrollcommand=self.m_sy.set)
        self.m_sy.pack(side=tk.RIGHT, fill=tk.Y)
        self.m_sx.pack(side=tk.BOTTOM, fill=tk.X)
        self.m_can.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.m_can.bind("<MouseWheel>", self.on_wheel)
        self.m_can.bind("<Button-4>", self.on_wheel)
        self.m_can.bind("<Button-5>", self.on_wheel)
        self.m_can.bind("<ButtonPress-1>", self.on_pan_down)
        self.m_can.bind("<B1-Motion>", self.on_pan_move)
        self.m_pan = None
        self._rebuild_sheet()
        self._redraw()

    def on_grid (self):
        self.m_grid = not self.m_grid
        self.m_b_grid.config(text="Grid Off" if self.m_grid else "Grid On")
        self._rebuild_sheet()
        self._redraw()

    def on_labels (self):
        self.m_labels = not self.m_labels
        self.m_b_lab.config(text="Index Off" if self.m_labels else "Index On")
        self._rebuild_sheet()
        self._redraw()

    def on_live (self):
        name = getattr(self.m_app, "m_set_name", "") or ""
        if not name:
            return
        self.m_live = True
        self.m_board = mb.load_board(mb.get_active())
        self.m_lifts = sb.live_board_lifts(
            self.m_app, name, self.m_board, self.m_mmap, MATE_PREVIEW_N)
        self.m_l_map.config(text="live/%s" % mate_mode_lab(self.m_mmap))
        self.m_b_live.config(text="Live Done")
        self._rebuild_sheet()
        self._redraw()

    def on_map (self):
        self.m_mmap = (int(self.m_mmap) + 1) % 3
        self.m_b_map.config(text="Map %s" % mate_mode_lab(self.m_mmap))
        if self.m_live:
            self.on_live()
        else:
            self.m_l_map.config(text="disk")

    def on_zoom_in (self):
        if self.m_zoom < ZOOM_MAX:
            self.m_zoom += 1
            self._redraw()

    def on_zoom_out (self):
        if self.m_zoom > ZOOM_MIN:
            self.m_zoom -= 1
            self._redraw()

    def on_zoom_reset (self):
        self.m_zoom = 1
        self._redraw()

    def on_wheel (self, ev):
        if getattr(ev, "num", None) == 4 or getattr(ev, "delta", 0) > 0:
            self.on_zoom_in()
        elif getattr(ev, "num", None) == 5 or getattr(ev, "delta", 0) < 0:
            self.on_zoom_out()

    def on_pan_down (self, ev):
        self.m_can.scan_mark(ev.x, ev.y)
        self.m_pan = (ev.x, ev.y)

    def on_pan_move (self, ev):
        self.m_can.scan_dragto(ev.x, ev.y, gain=1)

    def _rebuild_sheet (self):
        if self.m_mate:
            lifts = self.m_lifts
            board = self.m_board
            if lifts is None:
                name = getattr(self.m_app, "m_set_name", "") or ""
                if name:
                    board = mb.load_board(mb.get_active())
                    lifts = sb.load_board_lifts(self.m_app, name, board, MATE_PREVIEW_N)
                    self.m_board = board
                    self.m_lifts = lifts
            if lifts is not None:
                self.m_sheet = build_mate_sheet(
                    lifts, self.m_grid, self.m_ssize, self.m_labels, board)
                return
        if self.m_img is None:
            self.m_sheet = None
            return
        self.m_sheet = build_tile_sheet(self.m_img, self.m_grid, self.m_ssize)

    def _redraw (self):
        if self.m_sheet is None:
            return
        z = int(self.m_zoom)
        self.m_l_zoom.config(text="x%d" % z)
        w, h = self.m_sheet.size
        view = self.m_sheet if z <= 1 else self.m_sheet.resize((w * z, h * z), Image.NEAREST)
        vw, vh = view.size
        self.m_can.config(width=min(vw, 1000), height=min(vh, 700))
        self.m_can.delete("all")
        self.m_photo = ImageTk.PhotoImage(view)
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)
        self.m_can.config(scrollregion=(0, 0, vw, vh))

#================================================================================================================================#
