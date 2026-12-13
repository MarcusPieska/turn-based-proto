#================================================================================================================================#
#=> - Mixed board: s1 → s2 (2x2) → s4 (4x4) carved units; recursive mating on mixed sheets -
#================================================================================================================================#
# Uses carved unit sprites (super_n 2/4), not *-large multi-tile sprites.
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
from PIL import Image, ImageTk

from header import MATE_N, TILE_DX, TILE_DY
from sprite_sheet.board_view import (
    SHEET_ROOT, ZOOM_MIN, ZOOM_MAX, DRAG_MIN,
    load_sheet, cell_rgba, make_flat, mate_from_hills, board_size, hit_tile, iso_xy)
from sprite_sheet.large_bake import _QUAD_EXTERNAL
from sprite_sheet.mixed_s2_bake import DIR_OFF, EXT_OFF, EXT_S2, EXT_S1, N_EXT_COLS
from sprite_sheet.mixed_s4_bake import (
    EXT_S4, EXT_S2 as S4_EXT_S2, EXT_S1 as S4_EXT_S1, N_EXT_COLS as N_S4_COLS,
    N_EXT_MODES as N_S4_MODES)
import mate_board as mb
import rect_noise as rn

#================================================================================================================================#
#=> - Board size (8 / 16 / 32 for s2 / s4 period checks) -
#================================================================================================================================#

MIXED_BOARD_N = 16

#================================================================================================================================#
#=> - Sheet pick helpers -
#================================================================================================================================#

def _meta_super (meta, lay):
    if lay is not None:
        return max(1, int(lay.m_super))
    return max(1, int(meta.get("super_n", 1)))

def list_s1_sheets ():
    out = []
    if not os.path.isdir(SHEET_ROOT):
        return out
    for name in sorted(os.listdir(SHEET_ROOT)):
        if name.endswith("-large"):
            continue
        d = os.path.join(SHEET_ROOT, name)
        if not os.path.isfile(os.path.join(d, "manifest.cfg")):
            continue
        try:
            _d, lay, meta, _s, _f = load_sheet(name)
        except Exception:
            continue
        if _meta_super(meta, lay) == 1:
            out.append(name)
    return out

def list_s2_unit_sheets ():
    out = []
    if not os.path.isdir(SHEET_ROOT):
        return out
    for name in sorted(os.listdir(SHEET_ROOT)):
        if name.endswith("-large"):
            continue
        d = os.path.join(SHEET_ROOT, name)
        if not os.path.isfile(os.path.join(d, "manifest.cfg")):
            continue
        try:
            _d, lay, meta, _s, _f = load_sheet(name)
        except Exception:
            continue
        if _meta_super(meta, lay) == 2:
            out.append(name)
    return out

def list_s4_unit_sheets ():
    out = []
    if not os.path.isdir(SHEET_ROOT):
        return out
    for name in sorted(os.listdir(SHEET_ROOT)):
        if name.endswith("-large"):
            continue
        d = os.path.join(SHEET_ROOT, name)
        if not os.path.isfile(os.path.join(d, "manifest.cfg")):
            continue
        try:
            _d, lay, meta, _s, _f = load_sheet(name)
        except Exception:
            continue
        if _meta_super(meta, lay) == 4:
            out.append(name)
    return out

def _prefer (names, needle):
    hit = [n for n in names if needle in n]
    return hit[0] if hit else (names[0] if names else "")

def _is_mixed_s2 (meta, lay):
    if meta.get("sheet_kind", "").startswith("mixed_s2"):
        return True
    return lay is not None and int(lay.m_cols) == N_EXT_COLS

def _is_mixed_s4 (meta, lay):
    return meta.get("sheet_kind", "").startswith("mixed_s4")

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class MixedBoardView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Mixed Board (s1 + s2 + s4)")
        self.m_n = MIXED_BOARD_N
        self.m_zoom = 2
        self.m_wrap = tk.BooleanVar(value=False)
        self.m_use_mate = tk.BooleanVar(value=True)
        self.m_recur_mate = tk.BooleanVar(value=False)
        self.m_hills = [[0 for _ in range(self.m_n)] for _ in range(self.m_n)]
        self.m_lay1 = None
        self.m_lay2 = None
        self.m_lay4 = None
        self.m_meta1 = {}
        self.m_meta2 = {}
        self.m_meta4 = {}
        self.m_sheet1 = None
        self.m_sheet2 = None
        self.m_sheet4 = None
        self.m_dir1 = ""
        self.m_dir2 = ""
        self.m_dir4 = ""
        self.m_fabric = rn.FABRIC
        self.m_photo = None
        self.m_overlays = []
        self.m_cache = {}
        self.m_zcache = {}
        self.m_mate_name = mb.get_active()
        self.m_mate_board = mb.load_board(self.m_mate_name)
        self.m_pan_x = 0
        self.m_pan_y = 0
        self.m_drag = False
        self.m_dragged = False
        self.m_dx0 = self.m_dy0 = 0
        self.m_px0 = self.m_py0 = 0
        self.m_view = None
        self.m_min_x = 0
        self.m_min_y = 0
        self.m_pad = 0
        self.m_bw = 0
        self.m_bh = 0
        self.m_s1_names = list_s1_sheets()
        self.m_s2_names = list_s2_unit_sheets()
        self.m_s4_names = list_s4_unit_sheets()
        mates = mb.list_boards()
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="S1").pack(side=tk.LEFT, padx=(2, 2))
        self.m_s1_v = tk.StringVar(value=_prefer(self.m_s1_names, "s1-tuned"))
        self.m_s1_dd = ttk.Combobox(
            bar, textvariable=self.m_s1_v, values=self.m_s1_names, width=16, state="readonly")
        self.m_s1_dd.pack(side=tk.LEFT, padx=2)
        self.m_s1_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Label(bar, text="S2").pack(side=tk.LEFT, padx=(6, 2))
        self.m_s2_v = tk.StringVar(
            value=_prefer(self.m_s2_names, "mixed") or _prefer(self.m_s2_names, "s2-tuned"))
        self.m_s2_dd = ttk.Combobox(
            bar, textvariable=self.m_s2_v, values=self.m_s2_names, width=16, state="readonly")
        self.m_s2_dd.pack(side=tk.LEFT, padx=2)
        self.m_s2_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Label(bar, text="S4").pack(side=tk.LEFT, padx=(6, 2))
        self.m_s4_v = tk.StringVar(
            value=_prefer(self.m_s4_names, "mixed") or _prefer(self.m_s4_names, "s4")
            or _prefer(self.m_s4_names, "s3-tuned"))
        self.m_s4_dd = ttk.Combobox(
            bar, textvariable=self.m_s4_v, values=self.m_s4_names, width=16, state="readonly")
        self.m_s4_dd.pack(side=tk.LEFT, padx=2)
        self.m_s4_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Button(bar, text="Reload", command=self.on_reload).pack(side=tk.LEFT, padx=2)
        tk.Label(bar, text="Mate").pack(side=tk.LEFT, padx=(8, 2))
        self.m_mate_v = tk.StringVar(value=self.m_mate_name)
        self.m_mate_dd = ttk.Combobox(
            bar, textvariable=self.m_mate_v, values=mates, width=12, state="readonly")
        self.m_mate_dd.pack(side=tk.LEFT, padx=2)
        self.m_mate_dd.bind("<<ComboboxSelected>>", self.on_mate_pick)
        tk.Button(bar, text="Reload Mate", command=self.on_mate_reload).pack(side=tk.LEFT, padx=2)
        tk.Checkbutton(bar, text="Use mate map", variable=self.m_use_mate, command=self.redraw).pack(
            side=tk.LEFT, padx=4)
        tk.Checkbutton(
            bar, text="Recursive Mating", variable=self.m_recur_mate, command=self.redraw).pack(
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
        tk.Label(
            body,
            text="Click: unit hill. 2x2→s2, 4x4→s4. Recursive Mating: s4→s2→s1 on mixed sheets.").pack(
            side=tk.TOP, anchor=tk.W)
        self.m_can = tk.Canvas(body, bg="#2a2a2a", highlightthickness=1)
        self.m_can.pack(side=tk.TOP)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)
        if self.m_s1_names:
            self.on_reload()
        else:
            self.m_l.config(text="no s1 sheets in %s" % SHEET_ROOT)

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
        self.m_zcache = {}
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
        if not self.m_drag:
            return
        self.m_drag = False
        if self.m_dragged:
            self.m_dragged = False
            return
        if self.m_lay1 is None or self.m_view is None:
            return
        z = self.m_zoom
        hit = hit_tile(
            ev.x, ev.y, self.m_n, z, self.m_pan_x, self.m_pan_y,
            self.m_min_x, self.m_min_y, self.m_pad)
        if hit is None:
            return
        r, c = hit
        self.m_hills[r][c] = 0 if self.m_hills[r][c] else 1
        self.redraw_dirty([(r, c)])

    def on_reload (self):
        n1 = self.m_s1_v.get().strip()
        n2 = self.m_s2_v.get().strip()
        n4 = self.m_s4_v.get().strip()
        if not n1:
            return
        try:
            d1, lay1, meta1, sheet1, fabric = load_sheet(n1)
        except Exception as ex:
            messagebox.showerror("S1 Sheet", str(ex), parent=self.m_root)
            return
        if _meta_super(meta1, lay1) != 1:
            messagebox.showerror("S1 Sheet", "need unit s1 (super_n==1)", parent=self.m_root)
            return
        d2 = lay2 = meta2 = sheet2 = None
        if n2:
            try:
                d2, lay2, meta2, sheet2, _f2 = load_sheet(n2)
            except Exception as ex:
                messagebox.showerror("S2 Sheet", str(ex), parent=self.m_root)
                return
            if _meta_super(meta2, lay2) != 2:
                messagebox.showerror(
                    "S2 Sheet", "need carved unit s2 (super_n==2), not *-large",
                    parent=self.m_root)
                return
        d4 = lay4 = meta4 = sheet4 = None
        if n4:
            try:
                d4, lay4, meta4, sheet4, _f4 = load_sheet(n4)
            except Exception as ex:
                messagebox.showerror("S4 Sheet", str(ex), parent=self.m_root)
                return
            if _meta_super(meta4, lay4) != 4:
                messagebox.showerror(
                    "S4 Sheet", "need carved unit s4 (super_n==4), not *-large",
                    parent=self.m_root)
                return
        self.m_dir1, self.m_lay1, self.m_meta1, self.m_sheet1 = d1, lay1, meta1, sheet1
        self.m_dir2, self.m_lay2, self.m_meta2, self.m_sheet2 = d2, lay2, meta2, sheet2
        self.m_dir4, self.m_lay4, self.m_meta4, self.m_sheet4 = d4, lay4, meta4, sheet4
        self.m_fabric = fabric
        self.m_cache = {}
        self.m_zcache = {}
        self.m_pan_x = self.m_pan_y = 0
        self.m_s1_names = list_s1_sheets()
        self.m_s2_names = list_s2_unit_sheets()
        self.m_s4_names = list_s4_unit_sheets()
        self.m_s1_dd["values"] = self.m_s1_names
        self.m_s2_dd["values"] = self.m_s2_names
        self.m_s4_dd["values"] = self.m_s4_names
        self.redraw()

    def _block_complete (self, sr, sc, step=2):
        step = int(step)
        if sr < 0 or sc < 0 or sr + step > self.m_n or sc + step > self.m_n:
            return False
        for dr in range(step):
            for dc in range(step):
                if not self.m_hills[sr + dr][sc + dc]:
                    return False
        return True

    def _nbr (self, r, c, d):
        nr = int(r) + DIR_OFF[d][0]
        nc = int(c) + DIR_OFF[d][1]
        if self.m_wrap.get():
            return nr % self.m_n, nc % self.m_n
        if nr < 0 or nc < 0 or nr >= self.m_n or nc >= self.m_n:
            return None
        return nr, nc

    def _mate_unit (self, r, c, d):
        if not self.m_use_mate.get() or self.m_mate_board is None:
            return True
        bn = len(self.m_mate_board)
        return mb.edge_on(self.m_mate_board, int(r) % bn, int(c) % bn, d, bn)

    def _mate_super (self, sr, sc, d, step):
        if not self.m_use_mate.get() or self.m_mate_board is None:
            return True
        bn = len(self.m_mate_board)
        br = (int(sr) // int(step)) % bn
        bc = (int(sc) // int(step)) % bn
        return mb.edge_on(self.m_mate_board, br, bc, d, bn)

    def _edge_mode (self, r, c, d):
        hit = self._nbr(r, c, d)
        if hit is None:
            return EXT_OFF
        nr, nc = hit
        if not self.m_hills[nr][nc]:
            return EXT_OFF
        nsr, nsc = (nr // 2) * 2, (nc // 2) * 2
        sr, sc = (r // 2) * 2, (c // 2) * 2
        is_s2 = (nsr, nsc) != (sr, sc) and self._block_complete(nsr, nsc, 2)
        if is_s2:
            if not self._mate_super(sr, sc, d, 2):
                if self.m_recur_mate.get() and self._mate_unit(r, c, d):
                    return EXT_S1
                return EXT_OFF
            return EXT_S2
        if not self._mate_unit(r, c, d):
            return EXT_OFF
        return EXT_S1

    def _s4_edge_mode (self, r, c, d):
        hit = self._nbr(r, c, d)
        if hit is None:
            return EXT_OFF
        nr, nc = hit
        if not self.m_hills[nr][nc]:
            return EXT_OFF
        sr4, sc4 = (r // 4) * 4, (c // 4) * 4
        nsr4, nsc4 = (nr // 4) * 4, (nc // 4) * 4
        if (nsr4, nsc4) != (sr4, sc4) and self._block_complete(nsr4, nsc4, 4):
            if self._mate_super(sr4, sc4, d, 4):
                return EXT_S4
            if self.m_recur_mate.get():
                sr2, sc2 = (r // 2) * 2, (c // 2) * 2
                if self._mate_super(sr2, sc2, d, 2):
                    return S4_EXT_S2
                if self._mate_unit(r, c, d):
                    return S4_EXT_S1
            return EXT_OFF
        nsr2, nsc2 = (nr // 2) * 2, (nc // 2) * 2
        if self._block_complete(nsr2, nsc2, 2):
            sr2, sc2 = (r // 2) * 2, (c // 2) * 2
            if self._mate_super(sr2, sc2, d, 2):
                return S4_EXT_S2
            if self.m_recur_mate.get() and self._mate_unit(r, c, d):
                return S4_EXT_S1
            return EXT_OFF
        if self._mate_unit(r, c, d):
            return S4_EXT_S1
        return EXT_OFF

    def _s2_col (self, r, c, quad):
        if _is_mixed_s2(self.m_meta2, self.m_lay2):
            ext = _QUAD_EXTERNAL[int(quad)]
            e0 = self._edge_mode(r, c, ext[0])
            e1 = self._edge_mode(r, c, ext[1])
            return int(e0) + 3 * int(e1)
        mate = mate_from_hills(
            self.m_hills, (r // 2) * 2, (c // 2) * 2, self.m_n, self.m_wrap.get(),
            self.m_mate_board, self.m_use_mate.get(), 2)
        return self.m_lay2.col_for_mate(mate)

    def _s4_col (self, r, c, ui):
        if _is_mixed_s4(self.m_meta4, self.m_lay4):
            step = 4
            dr, dc = int(ui) // step, int(ui) % step
            ext = []
            if dr == 0:
                ext.append(0)
            if dc == step - 1:
                ext.append(1)
            if dr == step - 1:
                ext.append(2)
            if dc == 0:
                ext.append(3)
            while len(ext) < 2:
                ext.append(None)
            e0 = EXT_OFF if ext[0] is None else self._s4_edge_mode(r, c, ext[0])
            e1 = EXT_OFF if ext[1] is None else self._s4_edge_mode(r, c, ext[1])
            return int(e0) + N_S4_MODES * int(e1)
        mate = mate_from_hills(
            self.m_hills, (r // 4) * 4, (c // 4) * 4, self.m_n, self.m_wrap.get(),
            self.m_mate_board, self.m_use_mate.get(), 4)
        return self.m_lay4.col_for_mate(mate)

    def sprite_for (self, r, c):
        lay1 = self.m_lay1
        br, bc = r % MATE_N, c % MATE_N
        if not self.m_hills[r][c]:
            key = ("flat", br, bc)
            if key not in self.m_cache:
                self.m_cache[key] = make_flat(
                    self.m_fabric, lay1.m_dw, lay1.m_dh, lay1.m_pad, br, bc, TILE_DX, TILE_DY)
            return key, self.m_cache[key], lay1
        sr4, sc4 = (r // 4) * 4, (c // 4) * 4
        if (self.m_lay4 is not None and self.m_sheet4 is not None
                and self._block_complete(sr4, sc4, 4)):
            lay4 = self.m_lay4
            ui = lay4.quad_of(r, c)
            row = lay4.row_for_super(sr4 % MATE_N, sc4 % MATE_N, ui, MATE_N)
            col = self._s4_col(r, c, ui)
            key = ("s4", row, col)
            if key not in self.m_cache:
                self.m_cache[key] = cell_rgba(self.m_sheet4, lay4, row, col)
            return key, self.m_cache[key], lay4
        sr, sc = (r // 2) * 2, (c // 2) * 2
        if self.m_lay2 is not None and self.m_sheet2 is not None and self._block_complete(sr, sc, 2):
            lay2 = self.m_lay2
            quad = lay2.quad_of(r, c)
            row = lay2.row_for_super(sr % MATE_N, sc % MATE_N, quad, MATE_N)
            col = self._s2_col(r, c, quad)
            key = ("s2", row, col)
            if key not in self.m_cache:
                self.m_cache[key] = cell_rgba(self.m_sheet2, lay2, row, col)
            return key, self.m_cache[key], lay2
        mate = mate_from_hills(
            self.m_hills, r, c, self.m_n, self.m_wrap.get(),
            self.m_mate_board, self.m_use_mate.get(), 1)
        row = lay1.row_for_cell(br, bc, MATE_N)
        col = lay1.col_for_mate(mate)
        key = ("s1", row, col)
        if key not in self.m_cache:
            self.m_cache[key] = cell_rgba(self.m_sheet1, lay1, row, col)
        return key, self.m_cache[key], lay1

    def _zoomed (self, key, spr, z):
        zk = (key, z)
        hit = self.m_zcache.get(zk)
        if hit is not None:
            return hit
        if z == 1:
            self.m_zcache[zk] = spr
            return spr
        nw, nh = spr.shape[1] * z, spr.shape[0] * z
        img = np.array(Image.fromarray(spr, "RGBA").resize((nw, nh), Image.NEAREST))
        self.m_zcache[zk] = img
        return img

    def _foot_cy (self, spr_lay, hill, z):
        if hill:
            foot_cy0 = spr_lay.m_pad + spr_lay.m_pp + spr_lay.m_dh // 2
        else:
            foot_cy0 = spr_lay.m_pad + spr_lay.m_dh // 2
        return foot_cy0 * z

    def _cell_blit_xy (self, r, c, img, foot_cy):
        z = self.m_zoom
        x, y = iso_xy(c, r, z)
        cx = int((x - self.m_min_x) + self.m_pad)
        cy = int((y - self.m_min_y) + self.m_pad)
        return cx - img.shape[1] // 2, cy - int(foot_cy)

    def _affected_cells (self, seeds):
        out = set()
        n = self.m_n
        for r0, c0 in seeds:
            for dr in range(-3, 4):
                for dc in range(-3, 4):
                    rr, cc = int(r0) + dr, int(c0) + dc
                    if 0 <= rr < n and 0 <= cc < n:
                        out.add((rr, cc))
        return out

    def _blit_cell (self, canvas, r, c):
        z = self.m_zoom
        key, spr, spr_lay = self.sprite_for(r, c)
        img = self._zoomed(key, spr, z)
        foot_cy = self._foot_cy(spr_lay, self.m_hills[r][c], z)
        ox, oy = self._cell_blit_xy(r, c, img, foot_cy)
        self._blit(canvas, img, ox, oy)
        return ox, oy, img.shape[1], img.shape[0]

    def _status (self):
        n_hill = 0
        n_s2 = 0
        n_s4 = 0
        for r in range(self.m_n):
            for c in range(self.m_n):
                if not self.m_hills[r][c]:
                    continue
                n_hill += 1
                if self._block_complete((r // 4) * 4, (c // 4) * 4, 4):
                    n_s4 += 1
                elif self._block_complete((r // 2) * 2, (c // 2) * 2, 2):
                    n_s2 += 1
        s2n = os.path.basename(self.m_dir2) if self.m_dir2 else "-"
        s4n = os.path.basename(self.m_dir4) if self.m_dir4 else "-"
        self.m_l.config(text="%s + %s + %s  hills=%d  s2=%d  s4=%d" % (
            os.path.basename(self.m_dir1), s2n, s4n, n_hill, n_s2 // 4, n_s4 // 16))

    def redraw (self):
        if self.m_lay1 is None or self.m_sheet1 is None:
            return
        z = self.m_zoom
        self.m_l_zoom.config(text="x%d" % z)
        lay = self.m_lay1
        bw, bh, min_x, min_y, pad = board_size(self.m_n, z, lay.m_cw * z, lay.m_ch * z)
        self.m_bw, self.m_bh = bw, bh
        self.m_min_x, self.m_min_y, self.m_pad = min_x, min_y, pad
        self.m_can.config(width=bw, height=bh)
        canvas = np.zeros((bh, bw, 4), dtype=np.uint8)
        canvas[:, :, 3] = 255
        canvas[:, :, 0:3] = 42
        order = [(c, r) for r in range(self.m_n) for c in range(self.m_n)]
        order.sort(key=lambda t: (t[0] + t[1], -t[0]))
        for c, r in order:
            self._blit_cell(canvas, r, c)
        self.m_view = canvas
        self._status()
        self._blit_view()

    def redraw_dirty (self, seeds):
        if self.m_view is None or self.m_lay1 is None:
            self.redraw()
            return
        aff = self._affected_cells(seeds)
        if not aff:
            return
        n = self.m_n
        z = self.m_zoom
        x0 = y0 = 10 ** 9
        x1 = y1 = -10 ** 9
        for r, c in aff:
            key, spr, spr_lay = self.sprite_for(r, c)
            img = self._zoomed(key, spr, z)
            foot_cy = self._foot_cy(spr_lay, self.m_hills[r][c], z)
            ox, oy = self._cell_blit_xy(r, c, img, foot_cy)
            x0 = min(x0, ox)
            y0 = min(y0, oy)
            x1 = max(x1, ox + img.shape[1])
            y1 = max(y1, oy + img.shape[0])
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.m_bw, x1)
        y1 = min(self.m_bh, y1)
        if x0 >= x1 or y0 >= y1:
            return
        rects = {}
        redraw = []
        for r in range(n):
            for c in range(n):
                key, spr, spr_lay = self.sprite_for(r, c)
                img = self._zoomed(key, spr, z)
                foot_cy = self._foot_cy(spr_lay, self.m_hills[r][c], z)
                ox, oy = self._cell_blit_xy(r, c, img, foot_cy)
                if ox >= x1 or oy >= y1 or ox + img.shape[1] <= x0 or oy + img.shape[0] <= y0:
                    continue
                rects[(r, c)] = (ox, oy, img)
                redraw.append((r, c))
        canvas = self.m_view
        canvas[y0:y1, x0:x1, 0:3] = 42
        canvas[y0:y1, x0:x1, 3] = 255
        redraw.sort(key=lambda t: (t[0] + t[1], -t[1]))
        for r, c in redraw:
            ox, oy, img = rects[(r, c)]
            self._blit_clip(canvas, img, ox, oy, x0, y0, x1, y1)
        self._status()
        self._blit_view_dirty(x0, y0, x1, y1)

    def _blit_clip (self, dst, src, ox, oy, cx0, cy0, cx1, cy1):
        ch, cw = src.shape[0], src.shape[1]
        y0, y1 = max(0, oy, cy0), min(dst.shape[0], oy + ch, cy1)
        x0, x1 = max(0, ox, cx0), min(dst.shape[1], ox + cw, cx1)
        if y0 >= y1 or x0 >= x1:
            return
        sy0, sx0 = y0 - oy, x0 - ox
        patch = src[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        a = patch[:, :, 3] > 0
        d = dst[y0:y1, x0:x1]
        d[a] = patch[a]

    def _blit_view (self):
        if self.m_view is None:
            return
        px, py = int(self.m_pan_x), int(self.m_pan_y)
        if px == 0 and py == 0:
            shown = self.m_view
        else:
            shown = np.zeros_like(self.m_view)
            shown[:, :, 0:3] = 42
            shown[:, :, 3] = 255
            self._blit(shown, self.m_view, px, py)
        self.m_overlays = []
        self.m_photo = ImageTk.PhotoImage(Image.fromarray(shown, "RGBA"))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)

    def _blit_view_dirty (self, x0, y0, x1, y1):
        if self.m_view is None:
            return
        if (self.m_photo is None or int(self.m_pan_x) != 0 or int(self.m_pan_y) != 0
                or len(self.m_overlays) >= 16):
            self._blit_view()
            return
        patch = ImageTk.PhotoImage(Image.fromarray(self.m_view[y0:y1, x0:x1], "RGBA"))
        self.m_overlays.append(patch)
        self.m_can.create_image(x0, y0, image=patch, anchor=tk.NW)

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
    v = MixedBoardView()
    if len(argv) > 1 and argv[1].strip():
        v.m_s1_v.set(argv[1].strip())
    if len(argv) > 2 and argv[2].strip():
        v.m_s2_v.set(argv[2].strip())
    if v.m_s1_names:
        v.on_reload()
    v.run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
