#================================================================================================================================#
#=> - Popup base: one Toplevel per popup, lifted when already open, closed by the window button -
#================================================================================================================================#

import tkinter as tk
from tkinter import ttk

#================================================================================================================================#
#=> - Pop -
#================================================================================================================================#

class Pop:
    def __init__ (self, app, title, size=None):
        self.m_app = app
        self.m_title = title
        self.m_size = size
        self.m_win = None

    def live (self):
        try:
            return self.m_win is not None and bool(self.m_win.winfo_exists())
        except Exception:
            return False

    def open (self):
        if self.live():
            self.m_win.lift()
            return
        win = tk.Toplevel(self.m_app.m_root)
        win.title(self.m_title)
        if self.m_size:
            win.geometry(self.m_size)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.on_x)
        self.m_win = win
        self.build(win)

    def build (self, win):
        pass

    def on_x (self):
        self.close()

    def close (self):
        if self.m_win is not None:
            try:
                self.m_win.destroy()
            except Exception:
                pass
        self.m_win = None

    def slide (self, row, lab, var, lo, hi, res, fmt, length):
        win = self.m_win
        tk.Label(win, text=lab, width=10, anchor=tk.W).grid(row=row, column=0, padx=(12, 4), pady=4, sticky=tk.W)
        val = tk.Label(win, text=fmt % var.get(), width=6, anchor=tk.W)
        tk.Scale(
            win, from_=lo, to=hi, resolution=res, orient=tk.HORIZONTAL, length=length, showvalue=0, variable=var,
            command=lambda _v: val.config(text=fmt % var.get())).grid(row=row, column=1, padx=4, pady=2, sticky=tk.EW)
        val.grid(row=row, column=2, padx=(4, 12), sticky=tk.W)

    def drop (self, parent, names, cur, on_load):
        var = tk.StringVar(value=cur)
        dd = ttk.Combobox(parent, textvariable=var, values=names(), width=16, state="readonly")
        dd.bind("<Button-1>", lambda _e: dd.config(values=names()))
        dd.bind("<<ComboboxSelected>>", lambda _e: on_load(var.get()))
        return var, dd

#================================================================================================================================#
