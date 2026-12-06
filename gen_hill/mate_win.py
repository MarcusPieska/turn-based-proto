#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

from header import MATE_N, MATE_LABS, MATE_DEFAULT
import mate_board as mb

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

CELL = 72
GAP = 18
MARGIN = 36
HIT = 14.0

def _cell_xy (r, c):
    x = MARGIN + c * (CELL + GAP) + CELL * 0.5
    y = MARGIN + r * (CELL + GAP) + CELL * 0.5
    return x, y

def _edge_seg (r, c, d):
    x, y = _cell_xy(r, c)
    h = CELL * 0.5
    if d == 0:
        return (x, y - h, x, y - h - GAP)
    if d == 1:
        return (x + h, y, x + h + GAP, y)
    if d == 2:
        return (x, y + h, x, y + h + GAP)
    return (x - h, y, x - h - GAP, y)

def _unique_edges (n=MATE_N):
    out = []
    for r in range(n):
        for c in range(n):
            out.append((r, c, 1))
            out.append((r, c, 2))
    return out

#================================================================================================================================#
#=> - Window -
#================================================================================================================================#

class MateWin:
    def __init__ (self, app=None, root=None):
        self.m_app = app
        if root is None:
            if app is not None:
                root = app.m_root
            else:
                root = tk.Tk()
                root.withdraw()
        self.m_own = app is None
        self.m_win = tk.Toplevel(root)
        self.m_win.title("Hill Mate Map")
        if app is not None:
            self.m_win.transient(app.m_root)
        self.m_name = mb.get_active()
        self.m_board = mb.load_board(self.m_name)
        self.m_n = len(self.m_board)
        bar = tk.Frame(self.m_win)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Board").pack(side=tk.LEFT, padx=(2, 2))
        self.m_name_v = tk.StringVar(value=self.m_name)
        self.m_dd = ttk.Combobox(
            bar, textvariable=self.m_name_v, values=mb.list_boards(), width=14, state="readonly")
        self.m_dd.pack(side=tk.LEFT, padx=2)
        self.m_dd.bind("<<ComboboxSelected>>", self.on_pick)
        tk.Button(bar, text="Save", command=self.on_save).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Save As", command=self.on_save_as).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Clear", command=self.on_clear).pack(side=tk.LEFT, padx=2)
        tk.Label(bar, text="Click an edge to toggle mating (wraps, mutual)").pack(
            side=tk.LEFT, padx=10)
        tk.Button(bar, text="Close", command=self.m_win.destroy).pack(side=tk.RIGHT, padx=2)
        body = tk.Frame(self.m_win)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)
        side = self.m_n * (CELL + GAP) - GAP + MARGIN * 2
        self.m_can = tk.Canvas(body, width=side, height=side, bg="#1a1a1a", highlightthickness=1)
        self.m_can.pack(side=tk.LEFT, padx=(0, 8))
        self.m_can.bind("<ButtonPress-1>", self.on_click)
        self.m_stats = tk.Text(body, width=28, height=28, bg="#222222", fg="#dddddd",
                              font=("Courier", 10), relief=tk.SUNKEN)
        self.m_stats.pack(side=tk.LEFT, fill=tk.Y)
        self.m_stats.config(state=tk.DISABLED)
        self.draw()

    def on_pick (self, _ev=None):
        name = self.m_name_v.get()
        if not name:
            return
        self.m_name = name
        self.m_board = mb.load_board(name)
        self.m_n = len(self.m_board)
        self.draw()

    def on_save (self):
        mb.save_board(self.m_name, self.m_board)
        self.m_dd["values"] = mb.list_boards()
        messagebox.showinfo("Mate Map", "Saved %s" % self.m_name, parent=self.m_win)

    def on_save_as (self):
        name = simpledialog.askstring("Save As", "Board name:", initialvalue=self.m_name, parent=self.m_win)
        if not name:
            return
        self.m_name = name
        self.m_name_v.set(name)
        mb.save_board(name, self.m_board)
        self.m_dd["values"] = mb.list_boards()
        messagebox.showinfo("Mate Map", "Saved %s" % name, parent=self.m_win)

    def on_clear (self):
        self.m_board = mb.empty_board(self.m_n)
        self.draw()

    def on_click (self, ev):
        best = None
        best_d = HIT
        for r, c, d in _unique_edges(self.m_n):
            x0, y0, x1, y1 = _edge_seg(r, c, d)
            mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            dist = ((ev.x - mx) ** 2 + (ev.y - my) ** 2) ** 0.5
            if dist < best_d:
                best_d = dist
                best = (r, c, d)
        if best is None:
            return
        mb.toggle_edge(self.m_board, best[0], best[1], best[2], self.m_n)
        self.draw()

    def _stats_text (self):
        counts = mb.mask_counts(self.m_board, self.m_n)
        used = mb.used_masks(self.m_board, self.m_n)
        lines = []
        lines.append("Sprites: %d" % (self.m_n * self.m_n))
        lines.append("Live edges: %d" % mb.edge_count(self.m_board, self.m_n))
        lines.append("Masks used: %d / 16" % len(used))
        lines.append("")
        lines.append("mask  NESW  count")
        lines.append("----  ----  -----")
        for m in range(16):
            if counts[m] <= 0:
                continue
            bits = "".join(MATE_LABS[i] if (m & (1 << i)) else "." for i in range(4))
            lines.append("%4d  %s  %5d" % (m, bits, counts[m]))
        if not used:
            lines.append("(no matings yet)")
        lines.append("")
        lines.append("Per cell:")
        for r in range(self.m_n):
            row = []
            for c in range(self.m_n):
                row.append("%02d:%s" % (r * self.m_n + c, mb.mask_lab(self.m_board[r][c])))
            lines.append(" ".join(row))
        return "\n".join(lines)

    def draw (self):
        c = self.m_can
        c.delete("all")
        n = self.m_n
        for r in range(n):
            for col in range(n):
                x, y = _cell_xy(r, col)
                h = CELL * 0.5
                c.create_rectangle(
                    x - h, y - h, x + h, y + h, outline="#666666", fill="#2a2a2a", width=1)
                idx = r * n + col
                lab = mb.mask_lab(self.m_board[r][col])
                c.create_text(x, y - 8, text="%d" % idx, fill="#ffffff", font=("Helvetica", 12, "bold"))
                c.create_text(x, y + 12, text=lab, fill="#aaddff", font=("Courier", 10))
        for r, col, d in _unique_edges(n):
            x0, y0, x1, y1 = _edge_seg(r, col, d)
            on = mb.edge_on(self.m_board, r, col, d, n)
            colr = "#66ff88" if on else "#444444"
            wid = 4 if on else 2
            c.create_line(x0, y0, x1, y1, fill=colr, width=wid, capstyle=tk.ROUND)
            mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            c.create_oval(mx - 4, my - 4, mx + 4, my + 4, fill=colr, outline="")
        self.m_stats.config(state=tk.NORMAL)
        self.m_stats.delete("1.0", tk.END)
        self.m_stats.insert("1.0", self._stats_text())
        self.m_stats.config(state=tk.DISABLED)

#================================================================================================================================#
