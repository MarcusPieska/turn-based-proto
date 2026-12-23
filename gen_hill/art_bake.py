#================================================================================================================================#
#=> - Art-noise bake: a mix config in, static span sheets out (dx, dz, shade, blend), plus previews, timings and a tool check -
#================================================================================================================================#

import json
import os
import struct
import sys
import time
sys.dont_write_bytecode = True

import numpy as np
from PIL import Image

from header import OUT_ROOT
from common import ensure_dir
from mtn_view import HILL_CFG, MTN_CFG
from mix_view_hill import D_N
from tile_map.lift import head, scale, face
from tile_map import detail, span
from mtn_pop.opts import FD, DBG, TX, TXA, fd_path, fd_put, get_json, tex_put, tex_rgb, tex_face, fl_pts
import mix_view_mtn as mv
import mtn_bake

#================================================================================================================================#
#=> - Const -
#================================================================================================================================#

DEF_CFG = "ex-02-add"
SHEETS = (
    (1, "s1", 4, 16), (2, "s2", 8, 16), (4, "s4", 16, 16),
    (2, "s2s1", 8, 9), (4, "s4s2", 16, 9), (4, "s4s1d", 16, D_N * D_N))
EXOTIC = ("s2s1", "s4s2", "s4s1d")
MAGIC = b"ARTS"
TEX_MAGIC = b"ARTT"
FOOT_MAGIC = b"ARTQ"
CK_MAGIC = b"ARTC"
VERSION = 1
H_Q = 32.0
H_TOP = 4094
G_K = 31
G_ANG = np.arctan(40.0)
F_HOLE = 0xFFFFFFFF
F_GX, F_GY, F_FL, F_W = 12, 18, 24, 29
MAG = (255, 0, 255, 255)

def art_dir (cfg):
    return os.path.join(OUT_ROOT, "art_noise", cfg)

#================================================================================================================================#
#=> - Config -
#================================================================================================================================#

def load_mix (cfg):
    d = get_json(os.path.join(mv.MIX_DIR, cfg + mv.MIX_EXT))
    name = d.get("fd_cfg", "")
    fd_put(get_json(fd_path(name)) if name and os.path.isfile(fd_path(name)) else d.get("fd", {}))
    tex_put(d.get("tex", {}))
    DBG["dir"] = 0
    face(*TX["fcol"])
    tex_face()
    zh = {g: float(d["zh"][str(g)]) for g in mv.SIZES}
    zm = {g: float(d["zm"][str(g)]) for g in mv.SIZES}
    return d, zh, zm, 0 if int(d.get("add", 1)) else 1

def ratio (z, s, small, big):
    den = z[big] * s[big]
    return 0.0 if den <= 1e-12 else (z[small] * s[small]) / den

def sheets_of (zh, zm):
    hs = {g: mv.z_part(HILL_CFG[g], g, 0.06)[1] for g in mv.SIZES}
    ms = {g: mv.z_part(MTN_CFG[g], g, 0.14)[1] for g in mv.SIZES}
    mtn, hill = {}, {}
    for g, name, n, cols in SHEETS:
        if name in EXOTIC:
            continue
        mtn[name] = mv.load_sheet(name, n, cols)[0]
        hill[name] = mv.load_sheet(name, n, cols, mv.hill_dir(name), "sheet.png")[0]
    m12, m24, m14 = ratio(zm, ms, 1, 2), ratio(zm, ms, 2, 4), ratio(zm, ms, 1, 4)
    mtn["s2s1"] = mtn_bake.weld_s2s1(mtn["s1"], mtn["s2"], m12)[0]
    mtn["s4s2"] = mtn_bake.weld_s4s2(mtn["s2"], mtn["s4"], m24)[0]
    mtn["s4s1d"] = mtn_bake.weld_s4s1d(mtn["s1"], mtn["s2"], mtn["s4"], m24, m14)[0]
    h12, h24, h14 = ratio(zh, hs, 1, 2), ratio(zh, hs, 2, 4), ratio(zh, hs, 1, 4)
    hill["s2s1"] = mv.hill_s2s1(hill["s2"], hill["s1"], h12)
    hill["s4s2"] = mv.hill_s4s2(hill["s4"], hill["s2"], h24)
    hill["s4s1d"] = mv.hill_s4s1d(hill["s4"], hill["s2"], hill["s1"], h24, h14)
    return mtn, hill, hs, ms

def pair_of (row, col):
    return row, col

#================================================================================================================================#
#=> - Files -
#================================================================================================================================#

def put_span (path, blobs, rows, cols, cw, oh, hd, magic=MAGIC):
    offs = [0]
    for b in blobs:
        offs.append(offs[-1] + len(b))
    with open(path, "wb") as f:
        f.write(magic + struct.pack("<7H", VERSION, rows, cols, cw, oh, hd, 0))
        f.write(np.array(offs, "<u4").tobytes())
        for b in blobs:
            f.write(b.tobytes())
    return offs[-1]

def put_cfg (path, items):
    with open(path, "w", encoding="utf-8") as f:
        for k, v in items:
            f.write("%s==%s\n" % (k, v))

def put_raw (path, a):
    with open(path, "wb") as f:
        f.write(TEX_MAGIC + struct.pack("<2H", a.shape[1], a.shape[0]) + a.tobytes())

def put_tex (dest, land, face_t, snow):
    for name, a in (("tex_land", land), ("tex_face", face_t), ("tex_snow", snow)):
        if a is not None:
            rgb = np.ascontiguousarray(a[:, :, :3], np.uint8)
            Image.fromarray(rgb, "RGB").save(os.path.join(dest, name + ".png"))
            put_raw(os.path.join(dest, name + ".rgb"), rgb)

#================================================================================================================================#
#=> - Bake -
#================================================================================================================================#

def cell (img, row, col, ch, cw):
    return np.ascontiguousarray(img[row * ch:(row + 1) * ch, col * cw:(col + 1) * cw])

def is_mag (a):
    return (a[:, :, 0] == 255) & (a[:, :, 1] == 0) & (a[:, :, 2] == 255)

def g_code (g):
    return np.clip(np.rint(np.arctan(g) / G_ANG * G_K), -G_K, G_K).astype(np.int64) + G_K + 1

def u_code (v, k):
    return np.rint(np.clip(v, 0.0, 1.0) * k).astype(np.int64)

def ent_of (fo, on, face):
    ent = np.clip(np.rint(fo[0] * H_Q), 0, H_TOP).astype(np.int64) | (g_code(fo[2]) << F_GX) | (g_code(fo[3]) << F_GY)
    if face:
        ent |= (u_code(fo[4], 31) << F_FL) | (u_code(fo[5], 7) << F_W)
    ent = ent.astype("<u4")
    ent[~on] = F_HOLE
    return ent

def runs (on):
    out = []
    for x in range(on.shape[1]):
        ys = np.nonzero(on[:, x])[0]
        out.append((int(ys[0]), int(ys[-1]) + 1) if len(ys) else (0, 0))
    return out

def enc_foot (ent, on):
    ch, cw = on.shape
    starts, y0s, parts = [0], [], []
    for x, (a, b) in enumerate(runs(on)):
        y0s.append(a)
        parts.append(ent[a:b, x])
        starts.append(starts[-1] + b - a)
    head = struct.pack("<HHI", cw, ch, starts[-1]) + np.array(starts, "<u2").tobytes() + bytes(y0s)
    return np.frombuffer(head + b"".join(p.tobytes() for p in parts), np.uint8)

def enc_ck (ent, on):
    ch, cw = on.shape
    pad = np.zeros((ch + 2, cw + 2), bool)
    pad[1:-1, 1:-1] = on
    full = pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    yy, xx = np.mgrid[0:ch, 0:cw]
    ev = (xx + yy) % 2 == 0
    keep = ~ev & ~full
    starts, y0s, lens, parts = [0], [], [], []
    for x, (a, b) in enumerate(runs(on)):
        col = ent[a:b, x]
        p = np.concatenate([col[ev[a:b, x]], col[keep[a:b, x]]])
        y0s.append(a)
        lens.append(b - a)
        parts.append(p)
        starts.append(starts[-1] + len(p))
    head = struct.pack("<HHI", cw, ch, starts[-1]) + np.array(starts, "<u2").tobytes() + bytes(y0s) + bytes(lens)
    return np.frombuffer(head + b"".join(p.tobytes() for p in parts), np.uint8)

def live (a):
    return not (a[:, :, 0] == 255).all() or not ((a[:, :, 1] == 0) & (a[:, :, 2] == 255)).all()

def diff (a, b):
    on = ~((a[:, :, 0] == 255) & (a[:, :, 1] == 0) & (a[:, :, 2] == 255))
    if not on.any():
        return 0.0, 0, 0
    d = np.abs(a[on, :3].astype(np.int32) - b[on, :3].astype(np.int32))
    return float((d.astype(np.float64) ** 2).sum()), int(d.max()), int(d.size)

def bake_sheet (dest, g, name, n, cols, mtn, hill, zh, zm, hs, ms, mode, land, snow, lf, ls):
    ch, cw = mv.UNIT_H + 24, mv.CW
    rows = n * n
    h_lift, m_lift = zh[g] * hs[g], zm[g] * ms[g]
    _lp, light, inten, _fab = mv.lift_of(g)
    use = max(scale(h_lift, m_lift, mode), 1e-12)
    oh, hd = head(ch, use)
    hoh, hhd = head(ch, h_lift)
    pairs, hills, mft, hft, mck, hck = [], [], [], [], [], []
    flat = np.zeros((ch, cw, 4), np.uint8)
    flat[:, :, 3] = 255
    pim = np.empty((rows * oh, cols * cw, 4), np.uint8)
    him = np.empty((rows * hoh, cols * cw, 4), np.uint8)
    pim[:, :] = MAG
    him[:, :] = MAG
    po, ho = mv.dt_opt(FD["eng"] and FD["mtn"], light), mv.dt_opt(FD["eng"] and FD["hill"], light)
    pts, fcol = fl_pts(), TX["fcol"]
    st = {"bake": 0.0, "art": [], "artp": 0, "hill": [], "hillp": 0, "plain": [], "plainp": 0, "se": 0.0, "mx": 0, "nv": 0}
    for row in range(rows):
        r, c = row // n, row % n
        for col in range(cols):
            hr, hc = pair_of(row, col)
            ht, mt = cell(hill[name], hr, hc, ch, cw), cell(mtn[name], row, col, ch, cw)
            t0 = time.perf_counter()
            pb = detail.span(ht, mt, use, h_lift, m_lift, mode, light, inten, po, pts, oh, hd)
            hb = detail.span(ht, None, h_lift, h_lift, 0.0, 0, light, inten, ho, pts, hoh, hhd)
            mf, mc = np.zeros(0, np.uint8), np.zeros(0, np.uint8)
            if live(mt):
                flat[:, :] = (0, 0, 0, 255)
                flat[is_mag(mt)] = MAG
                fo = detail.foot(flat, mt, use, h_lift, m_lift, mode, light, inten, po, pts)
                on = (fo[1] > 0) & ~is_mag(mt)
                ent = ent_of(fo, on, True)
                mf, mc = enc_foot(ent, on), enc_ck(ent, on)
            hf, hc = np.zeros(0, np.uint8), np.zeros(0, np.uint8)
            if live(ht):
                fo = detail.foot(ht, None, h_lift, h_lift, 0.0, 0, light, inten, ho, pts)
                ent = ent_of(fo, fo[1] > 0, False)
                hf, hc = enc_foot(ent, fo[1] > 0), enc_ck(ent, fo[1] > 0)
            mft.append(mf)
            hft.append(hf)
            mck.append(mc)
            hck.append(hc)
            st["bake"] += time.perf_counter() - t0
            pairs.append(pb)
            hills.append(hb)
            dst = pim[row * oh:(row + 1) * oh, col * cw:(col + 1) * cw]
            got = np.ascontiguousarray(dst)
            sec = detail.span_draw(pb, got, land, TXA["face"], fcol, snow, lf, ls, r, c, hd)
            dst[:] = got
            hdst = np.ascontiguousarray(him[row * hoh:(row + 1) * hoh, col * cw:(col + 1) * cw])
            hsec = detail.span_draw(hb, hdst, land, None, fcol, None, lf, ls, r, c, hhd)
            him[row * hoh:(row + 1) * hoh, col * cw:(col + 1) * cw] = hdst
            if live(mt):
                st["art"].append(sec)
                st["artp"] += (len(pb) - 8 - (oh + 1) * 2) // 4
                ref = mv.lift_pair(ht, mt, r, c, land, snow, h_lift, m_lift, mode, light, inten)
                se, mx, nv = diff(ref, got)
                st["se"] += se
                st["mx"] = max(st["mx"], mx)
                st["nv"] += nv
            if live(ht):
                st["hill"].append(hsec)
                st["hillp"] += (len(hb) - 8 - (hoh + 1) * 2) // 4
                _sh, blob, _nb = span.cell(ht, h_lift, light, inten, FD["amb"], mv.LIP_KEEP, hoh, hhd)
                can = np.empty((hoh, cw, 4), np.uint8)
                can[:, :] = MAG
                st["plain"].append(span.draw(blob, can, land, r, c, hhd))
                st["plainp"] += span.nbytes(blob)
    out = os.path.join(dest, name)
    ensure_dir(out)
    pbytes = put_span(os.path.join(out, "mtn.span"), pairs, rows, cols, cw, oh, hd)
    hbytes = put_span(os.path.join(out, "hill.span"), hills, rows, cols, cw, hoh, hhd)
    st["mft"] = put_span(os.path.join(out, "mtn.foot"), mft, rows, cols, cw, ch, 0, FOOT_MAGIC)
    st["hft"] = put_span(os.path.join(out, "hill.foot"), hft, rows, cols, cw, ch, 0, FOOT_MAGIC)
    st["mck"] = put_span(os.path.join(out, "mtn.fck"), mck, rows, cols, cw, ch, 0, CK_MAGIC)
    st["hck"] = put_span(os.path.join(out, "hill.fck"), hck, rows, cols, cw, ch, 0, CK_MAGIC)
    Image.fromarray(pim, "RGBA").save(os.path.join(out, "mtn.png"))
    Image.fromarray(him, "RGBA").save(os.path.join(out, "hill.png"))
    psnr = 10.0 * np.log10(255.0 ** 2 / max(st["se"] / max(st["nv"], 1), 1e-9))
    us = lambda v: 1e6 * sum(v) / max(len(v), 1)
    ns = lambda v, p: 1e9 * sum(v) / max(p, 1)
    put_cfg(os.path.join(out, "sheet.cfg"), (
        ("kind", "art"), ("src", name), ("gsize", g), ("n", n), ("n_rows", rows), ("n_cols", cols),
        ("cell_w", cw), ("foot_h", ch), ("mtn_cell_h", oh), ("mtn_head", hd), ("hill_cell_h", hoh), ("hill_head", hhd),
        ("h_lift", "%.6g" % h_lift), ("m_lift", "%.6g" % m_lift), ("mode", "add" if mode == 0 else "max"),
        ("pair", "same_slot"), ("mtn", "mtn.span"), ("hill", "hill.span"), ("mtn_bytes", pbytes), ("hill_bytes", hbytes),
        ("mtn_foot", "mtn.foot"), ("hill_foot", "hill.foot"), ("mtn_foot_bytes", st["mft"]), ("hill_foot_bytes", st["hft"]),
        ("mtn_ck", "mtn.fck"), ("hill_ck", "hill.fck"), ("mtn_ck_bytes", st["mck"]), ("hill_ck_bytes", st["hck"]),
        ("foot_format", "col_runs_u32_h12q32_gx6atan32_gy6atan32_fl5_w3_or_flags8"),
        ("ck_format", "foot_format_even_cells_then_odd_edges_u8_run_lens"),
        ("span_format", "u8_dx_u8_dz_u8_shade_u8_blend_d_plus_1"),
        ("art_us_avg", "%.2f" % us(st["art"])), ("art_ns_px", "%.2f" % ns(st["art"], st["artp"])),
        ("hill_us_avg", "%.2f" % us(st["hill"])), ("plain_us_avg", "%.2f" % us(st["plain"])),
        ("psnr_vs_tool", "%.2f" % psnr), ("max_vs_tool", st["mx"])))
    return st, psnr, us, ns, pbytes, hbytes

def bake (cfg, want=""):
    d, zh, zm, mode = load_mix(cfg)
    mtn, hill, hs, ms = sheets_of(zh, zm)
    land = tex_rgb(TX["land"])
    if land is None:
        land = tex_rgb(mv.lift_of(1)[3])
    snow = tex_rgb(TX["snow"])
    if snow is None:
        snow = mv.WHITE
    lf, ls = detail.luts(TX["b0"], TX["b1"], TX["s0"], TX["s1"])
    dest = art_dir(cfg)
    ensure_dir(dest)
    put_tex(dest, land, TXA["face"], snow)
    put_cfg(os.path.join(dest, "art.cfg"), (
        ("kind", "art_noise"), ("mix", cfg), ("mode", "add" if mode == 0 else "max"),
        ("fcol", "%d,%d,%d" % tuple(TX["fcol"])), ("face_tex", "tex_face.png" if TXA["face"] is not None else ""),
        ("land_tex", "tex_land.png"), ("snow_tex", "tex_snow.png"),
        ("b0", TX["b0"]), ("b1", TX["b1"]), ("s0", TX["s0"]), ("s1", TX["s1"]),
        ("light", "%g,%g,%g" % tuple(mv.lift_of(1)[1][:3])), ("amb", "%g" % FD["amb"]),
        ("fd", json.dumps(FD, sort_keys=True)), ("sheets", ",".join(s[1] for s in SHEETS))))
    for g, name, n, cols in SHEETS:
        if want and want != name:
            continue
        t0 = time.time()
        st, psnr, us, ns, pb, hb = bake_sheet(dest, g, name, n, cols, mtn, hill, zh, zm, hs, ms, mode, land, snow, lf, ls)
        print("%-6s bake %.1fs  art %.1f us %.2f ns/px  hill %.1f us  plain z-lift %.1f us  psnr %.1f dB  max %d  %d+%d KB" % (
            name, time.time() - t0, us(st["art"]), ns(st["art"], st["artp"]), us(st["hill"]), us(st["plain"]),
            psnr, st["mx"], pb // 1024, hb // 1024))
        kb = [st[k] // 1024 for k in ("mft", "hft", "mck", "hck")]
        print("       foot %d+%d KB  checker %d+%d KB" % tuple(kb))
    return dest

def main (argv):
    cfg = argv[1].strip() if len(argv) > 1 and argv[1].strip() else DEF_CFG
    want = argv[2].strip() if len(argv) > 2 else ""
    print("wrote %s" % bake(cfg, want))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
