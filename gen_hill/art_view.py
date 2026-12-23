#================================================================================================================================#
#=> - Art-noise viewer: baked span sheets redrawn live, blend sliders, a bench, and a per-cell check against the tool -
#================================================================================================================================#

import os
import struct
import sys
sys.dont_write_bytecode = True

import tkinter as tk
from tkinter import messagebox
import numpy as np
from PIL import Image, ImageTk

from container_view import BG, CAN_W, CAN_H, DRAG_MIN
from lift_view import read_cfg
from tile_map import detail
from mtn_pop.tex_pop import BL_MAX, BLENDS
from art_bake import DEF_CFG, SHEETS, MAGIC, VERSION, MAG, art_dir

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

GAP = 8
Z_MAX = 8
N_REP = 20
N_BENCH = 10
DIFF_K = 4
LAYERS = ("mtn", "hill")

#================================================================================================================================#
#=> - Files -
#================================================================================================================================#

def get_span (path):
    with open(path, "rb") as f:
        raw = bytearray(f.read())
    if bytes(raw[:4]) != MAGIC:
        raise ValueError("%s: bad magic" % path)
    ver, rows, cols, cw, oh, hd, _z = struct.unpack_from("<7H", raw, 4)
    if ver != VERSION:
        raise ValueError("%s: version %d" % (path, ver))
    k = rows * cols + 1
    offs = np.frombuffer(raw, "<u4", k, 18).astype(np.int64)
    base = 18 + 4 * k
    data = np.frombuffer(raw, np.uint8, len(raw) - base, base)
    blobs = [data[offs[i]:offs[i + 1]] for i in range(k - 1)]
    return {"rows": rows, "cols": cols, "cw": cw, "oh": oh, "hd": hd, "blobs": blobs}

def get_rgb (path):
    return np.array(Image.open(path).convert("RGB")) if os.path.isfile(path) else None

def npx (b, oh):
    return max(0, (len(b) - 8 - (oh + 1) * 2) // 4)

def is_mag (a):
    return (a[:, :, 0] == 255) & (a[:, :, 1] == 0) & (a[:, :, 2] == 255)

def psnr_of (a, b):
    on = ~(is_mag(a) & is_mag(b))
    if not on.any():
        return 0.0, 0
    d = np.abs(a[on, :3].astype(np.int32) - b[on, :3].astype(np.int32))
    mse = max(float((d.astype(np.float64) ** 2).mean()), 1e-9)
    return 10.0 * np.log10(255.0 ** 2 / mse), int(d.max())

def diff_img (a, b):
    on = ~(is_mag(a) & is_mag(b))
    d = np.abs(a[:, :, :3].astype(np.int32) - b[:, :, :3].astype(np.int32)).max(axis=2)
    out = np.empty_like(a)
    out[:, :] = MAG
    v = np.clip(d * DIFF_K, 0, 255).astype(np.uint8)
    out[on, 0] = v[on]
    out[on, 1] = v[on]
    out[on, 2] = v[on]
    out[on, 3] = 255
    return out

def hcat (parts):
    h = max(p.shape[0] for p in parts)
    w = sum(p.shape[1] for p in parts) + GAP * (len(parts) - 1)
    out = np.empty((h, w, 4), np.uint8)
    out[:, :] = MAG
    x = 0
    for p in parts:
        out[:p.shape[0], x:x + p.shape[1]] = p
        x += p.shape[1] + GAP
    return out

#================================================================================================================================#
#=> - View -
#================================================================================================================================#

class ArtView:
    def __init__ (self, cfg):
        self.m_root = tk.Tk()
        self.m_root.title("Art-noise " + cfg)
        self.m_cfg = cfg
        self.m_dir = art_dir(cfg)
        self.m_art = read_cfg(os.path.join(self.m_dir, "art.cfg"))
        self.m_land = get_rgb(os.path.join(self.m_dir, "tex_land.png"))
        self.m_face = get_rgb(os.path.join(self.m_dir, self.m_art["face_tex"])) if self.m_art.get("face_tex") else None
        self.m_snow = get_rgb(os.path.join(self.m_dir, "tex_snow.png"))
        self.m_fcol = [int(v) for v in self.m_art["fcol"].split(",")]
        self.m_si = 0
        self.m_lay = 0
        self.m_z = 1
        self.m_ref = 0
        self.m_cell = None
        self.m_sh = None
        self.m_img = None
        self.m_photo = None
        self.m_tool = None
        self.m_rc = {}
        self.m_lf = None
        self.m_ls = None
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
        self._luts()
        self.load()

    def _build (self):
        bar = tk.Frame(self.m_root)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        self.m_bsh = tk.Button(bar, text="Sheet s1", width=11, command=self.on_sheet)
        self.m_bsh.pack(side=tk.LEFT, padx=2)
        self.m_blay = tk.Button(bar, text="Layer mtn", width=10, command=self.on_lay)
        self.m_blay.pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zout).pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zin).pack(side=tk.LEFT, padx=2)
        self.m_bref = tk.Button(bar, text="Ref off", width=8, command=self.on_ref)
        self.m_bref.pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(bar, text="Bench", width=8, command=self.on_bench).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Back", width=8, command=self.on_back).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Exit", command=self.m_root.destroy).pack(side=tk.RIGHT, padx=2)
        bar2 = tk.Frame(self.m_root)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4)
        for key, lab in BLENDS:
            tk.Scale(
                bar2, from_=0, to=BL_MAX, resolution=1, orient=tk.HORIZONTAL, length=180, label=lab,
                variable=self.m_b[key], command=lambda _v: self.on_blend()).pack(side=tk.LEFT, padx=4)
        tk.Button(bar2, text="Reset blend", command=self.on_reset).pack(side=tk.LEFT, padx=8)
        self.m_l = tk.Label(self.m_root, text="", anchor=tk.W, justify=tk.LEFT)
        self.m_l.pack(side=tk.TOP, fill=tk.X, padx=6)
        tk.Label(
            self.m_root, anchor=tk.W,
            text="Click a cell to open it; arrows step, Escape goes back. Ref: mtn vs the tool, hill vs plain z-lift.").pack(
            side=tk.TOP, anchor=tk.W, padx=6)
        self.m_can = tk.Canvas(self.m_root, width=CAN_W, height=CAN_H, bg="#2a2a2a", highlightthickness=0)
        self.m_can.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.m_can.bind("<ButtonPress-1>", self.on_press)
        self.m_can.bind("<B1-Motion>", self.on_drag)
        self.m_can.bind("<ButtonRelease-1>", self.on_release)
        for key, dr, dc in (("Left", 0, -1), ("Right", 0, 1), ("Up", -1, 0), ("Down", 1, 0)):
            self.m_root.bind("<%s>" % key, lambda _e, a=dr, b=dc: self.on_step(a, b))
        self.m_root.bind("<Escape>", lambda _e: self.on_back())

    def sd (self):
        return SHEETS[self.m_si]

    def sp (self):
        return self.m_sh[LAYERS[self.m_lay]]

    def _luts (self):
        b = {k: int(v.get()) for k, v in self.m_b.items()}
        self.m_lf, self.m_ls = detail.luts(b["b0"], b["b1"], b["s0"], b["s1"])

    def load (self):
        name = self.sd()[1]
        d = os.path.join(self.m_dir, name)
        try:
            self.m_sh = {
                "cfg": read_cfg(os.path.join(d, "sheet.cfg")),
                "mtn": get_span(os.path.join(d, "mtn.span")), "hill": get_span(os.path.join(d, "hill.span"))}
        except Exception as ex:
            messagebox.showerror("Art-noise", str(ex), parent=self.m_root)
            self.m_l.config(text=str(ex))
            return
        self.m_cell = None
        self.m_z = 1
        self.redraw(True)

    def draw (self, b, dst, r, c, hd):
        mt = self.m_lay == 0
        return detail.span_draw(
            b, dst, self.m_land, self.m_face if mt else None, self.m_fcol, self.m_snow if mt else None,
            self.m_lf, self.m_ls, r, c, hd)

    def one (self, row, col):
        sp, n = self.sp(), self.sd()[2]
        oh, cw = sp["oh"], sp["cw"]
        b = sp["blobs"][row * sp["cols"] + col]
        can = np.empty((oh, cw, 4), np.uint8)
        best = 1e9
        for _i in range(N_REP):
            can[:, :] = MAG
            best = min(best, self.draw(b, can, row // n, row % n, sp["hd"]))
        return can, best, npx(b, oh)

    def sheet (self):
        sp, n = self.sp(), self.sd()[2]
        rows, cols, cw, oh, hd = sp["rows"], sp["cols"], sp["cw"], sp["oh"], sp["hd"]
        img = np.empty((rows * oh, cols * cw, 4), np.uint8)
        img[:, :] = MAG
        can = np.empty((oh, cw, 4), np.uint8)
        st = [0.0, 0, 0]
        for row in range(rows):
            for col in range(cols):
                b = sp["blobs"][row * cols + col]
                k = npx(b, oh)
                if not k:
                    continue
                can[:, :] = MAG
                st[0] += self.draw(b, can, row // n, row % n, hd)
                st[1] += k
                st[2] += 1
                img[row * oh:(row + 1) * oh, col * cw:(col + 1) * cw] = can
        return img, st

    def tool (self):
        if self.m_tool is None:
            self.m_l.config(text="loading the tool sheets ...")
            self.m_root.update_idletasks()
            import art_bake as ab
            import mix_view_mtn as mv
            _d, zh, zm, mode = ab.load_mix(self.m_cfg)
            mtn, hill, hs, ms = ab.sheets_of(zh, zm)
            self.m_tool = (ab, mv, mtn, hill, hs, ms, zh, zm, mode)
        return self.m_tool

    def ref (self, row, col):
        key = (self.m_si, self.m_lay, row, col) + tuple(int(v.get()) for v in self.m_b.values())
        if key in self.m_rc:
            return self.m_rc[key]
        ab, mv, mtn, hill, hs, ms, zh, zm, mode = self.tool()
        from mtn_pop.opts import FD, TX
        from tile_map import span
        g, name, n, _cols = self.sd()
        ch, cw = mv.UNIT_H + 24, mv.CW
        hr, hc = ab.pair_of(row, col)
        ht, mt = ab.cell(hill[name], hr, hc, ch, cw), ab.cell(mtn[name], row, col, ch, cw)
        _lp, light, inten, _fab = mv.lift_of(g)
        h_lift, m_lift = zh[g] * hs[g], zm[g] * ms[g]
        r, c = row // n, row % n
        if self.m_lay == 0:
            for k, v in self.m_b.items():
                TX[k] = int(v.get())
            out = mv.lift_pair(ht, mt, r, c, self.m_land, self.m_snow, h_lift, m_lift, mode, light, inten)
        else:
            sp = self.sp()
            _sh, blob, _nb = span.cell(ht, h_lift, light, inten, FD["amb"], mv.LIP_KEEP, sp["oh"], sp["hd"])
            out = np.empty((sp["oh"], cw, 4), np.uint8)
            out[:, :] = MAG
            span.draw(blob, out, self.m_land, r, c, sp["hd"])
        self.m_rc[key] = out
        return out

    def redraw (self, center):
        if self.m_sh is None:
            return
        g, name, n, _cols = self.sd()
        cfg, lay = self.m_sh["cfg"], LAYERS[self.m_lay]
        bl = "  blend %s" % " ".join("%s %d" % (k, int(v.get())) for k, v in self.m_b.items())
        if self.m_cell is None:
            img, st = self.sheet()
            sp = self.sp()
            self.m_l.config(text=(
                "%s %s  %dx%d cells %dx%d  live %d  avg %.1f us  %.2f ns/px  pass %.1f ms%s\n"
                "baked: art %s us  hill %s us  plain z-lift %s us  psnr %s dB  max %s") % (
                name, lay, sp["rows"], sp["cols"], sp["cw"], sp["oh"], st[2], 1e6 * st[0] / max(st[2], 1),
                1e9 * st[0] / max(st[1], 1), 1e3 * st[0], bl, cfg.get("art_us_avg"), cfg.get("hill_us_avg"),
                cfg.get("plain_us_avg"), cfg.get("psnr_vs_tool"), cfg.get("max_vs_tool")))
        else:
            row, col = self.m_cell
            img, sec, k = self.one(row, col)
            txt = "%s %s  row %d col %d  (r %d c %d)  art %.1f us  %d px  %.2f ns/px%s" % (
                name, lay, row, col, row // n, row % n, 1e6 * sec, k, 1e9 * sec / max(k, 1), bl)
            if self.m_ref:
                rf = self.ref(row, col)
                ps, mx = psnr_of(img, rf)
                txt += "\nref %s  psnr %.1f dB  max %d   [art | ref | diff x%d]" % (
                    "tool" if self.m_lay == 0 else "plain z-lift", ps, mx, DIFF_K)
                img = hcat([img, rf, diff_img(img, rf)])
            self.m_l.config(text=txt)
        self.m_img = img
        if center:
            self.m_x = (img.shape[1] - CAN_W / float(self.m_z)) / 2.0
            self.m_y = (img.shape[0] - CAN_H / float(self.m_z)) / 2.0 if self.m_cell is not None else 0.0
        self.show()

    def show (self):
        if self.m_img is None:
            return
        z, img = self.m_z, self.m_img
        w, h = CAN_W // z + 1, CAN_H // z + 1
        x0, y0 = int(np.floor(self.m_x)), int(np.floor(self.m_y))
        sub = np.empty((h, w, 4), np.uint8)
        sub[:, :] = MAG
        ax0, ay0 = max(0, x0), max(0, y0)
        ax1, ay1 = min(img.shape[1], x0 + w), min(img.shape[0], y0 + h)
        if ax0 < ax1 and ay0 < ay1:
            sub[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0] = img[ay0:ay1, ax0:ax1]
        sub[is_mag(sub)] = BG
        if z > 1:
            sub = np.repeat(np.repeat(sub, z, 0), z, 1)
        self.m_photo = ImageTk.PhotoImage(Image.fromarray(sub[:CAN_H, :CAN_W], "RGBA"))
        self.m_can.delete("all")
        self.m_can.create_image(0, 0, image=self.m_photo, anchor=tk.NW)

    def on_sheet (self):
        self.m_si = (self.m_si + 1) % len(SHEETS)
        self.m_bsh.config(text="Sheet " + self.sd()[1])
        self.load()

    def on_lay (self):
        self.m_lay = 1 - self.m_lay
        self.m_blay.config(text="Layer " + LAYERS[self.m_lay])
        self.redraw(self.m_cell is not None)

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

    def on_zin (self):
        self.zoom(self.m_z + 1)

    def on_zout (self):
        self.zoom(self.m_z - 1)

    def on_ref (self):
        self.m_ref = 1 - self.m_ref
        self.m_bref.config(text="Ref on" if self.m_ref else "Ref off")
        if self.m_cell is not None:
            self.redraw(True)

    def on_bench (self):
        if self.m_sh is None:
            return
        best, st = 1e9, None
        for _i in range(N_BENCH):
            _img, s = self.sheet()
            if s[0] < best:
                best, st = s[0], s
        self.m_l.config(text="bench %s %s  %d passes  best %.1f ms  %d cells  %.1f us/cell  %.2f ns/px  %d px" % (
            self.sd()[1], LAYERS[self.m_lay], N_BENCH, 1e3 * best, st[2], 1e6 * best / max(st[2], 1),
            1e9 * best / max(st[1], 1), st[1]))

    def on_back (self):
        if self.m_cell is None:
            return
        self.m_cell = None
        self.m_z = 1
        self.redraw(True)

    def on_step (self, dr, dc):
        if self.m_cell is None:
            return
        sp = self.sp()
        row, col = self.m_cell
        self.m_cell = ((row + dr) % sp["rows"], (col + dc) % sp["cols"])
        self.redraw(False)

    def on_blend (self):
        for a, b in (("b0", "b1"), ("s0", "s1")):
            if self.m_b[b].get() < self.m_b[a].get():
                self.m_b[b].set(self.m_b[a].get())
        if self.m_job is not None:
            self.m_root.after_cancel(self.m_job)
        self.m_job = self.m_root.after(60, self._blend)

    def _blend (self):
        self.m_job = None
        self._luts()
        self.redraw(False)

    def on_reset (self):
        for k, v in self.m_b.items():
            v.set(int(self.m_art[k]))
        self._blend()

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
        if self.m_moved or self.m_cell is not None or self.m_sh is None:
            return
        sp = self.sp()
        x = self.m_x + ev.x / float(self.m_z)
        y = self.m_y + ev.y / float(self.m_z)
        row, col = int(y // sp["oh"]), int(x // sp["cw"])
        if 0 <= row < sp["rows"] and 0 <= col < sp["cols"]:
            self.m_cell = (row, col)
            self.m_z = 4
            self.redraw(True)

    def run (self):
        self.m_root.mainloop()

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    cfg = argv[1].strip() if len(argv) > 1 and argv[1].strip() else DEF_CFG
    ArtView(cfg).run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
