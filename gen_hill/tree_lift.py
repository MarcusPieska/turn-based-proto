import os
import subprocess
import ctypes

import numpy as np

T_NONE = 0
T_SEMI = 1
T_OPAQUE = 2
T_ROOT = 3

_LIB = None

def _dir ():
    return os.path.dirname(os.path.abspath(__file__))

def _src ():
    return os.path.join(_dir(), "tree_lift.c")

def _so ():
    return os.path.join(_dir(), "tree_lift_c.so")

def _ensure ():
    so, src = _so(), _src()
    if os.path.isfile(so) and os.path.getmtime(so) >= os.path.getmtime(src):
        return so
    subprocess.check_call(["gcc", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-o", so, src, "-lm"])
    return so

def load ():
    global _LIB
    if _LIB is not None:
        return _LIB
    lib = ctypes.CDLL(_ensure())
    u8 = ctypes.POINTER(ctypes.c_uint8)
    u16 = ctypes.POINTER(ctypes.c_uint16)
    i16 = ctypes.POINTER(ctypes.c_int16)
    i32 = ctypes.POINTER(ctypes.c_int32)
    f32 = ctypes.POINTER(ctypes.c_float)
    dp = ctypes.POINTER(ctypes.c_double)
    ci = ctypes.c_int
    lib.tl_ground.argtypes = [u8, u8, u8, ci, ci, u8, ci, ci, u8, u8, ci, ci, u16, u16, ci, ci, ci, dp]
    lib.tl_ground.restype = ci
    lib.tl_sky.argtypes = [f32, ci, ci, ci, f32]
    lib.tl_sky.restype = ci
    lib.tl_over.argtypes = [
        u8, ci, ci, ci, ci, i32, ci, u8, i32, i32, ci, f32, ci, ci, ci, ci, u8, ci, ci, ci, ci, dp]
    lib.tl_over.restype = ci
    lib.tl_ground2.argtypes = [
        u8, u8, u8, ci, ci, u8, ci, ci, u8, u8, ci, ci, u16, u16, ci, ci, ci, u8, u8, u8, ci, ci, ci, ci, ci, dp]
    lib.tl_ground2.restype = ci
    lib.tl_prep.argtypes = [
        u8, ci, ci, ci, ci, i32, ci, u8, i32, i32, ci, f32, ci, ci, ci, ci, u8, u8, u8, i32, u8, ci, i32, u8, ci,
        ctypes.POINTER(ci), ctypes.POINTER(ci), dp]
    lib.tl_prep.restype = ci
    lib.tl_list.argtypes = [u8, ci, ci, i32, u8, ci, i32, u8, ci, dp]
    lib.tl_list.restype = ci
    lib.tl_rest.argtypes = [u8, ci, ci, u8, u8, dp]
    lib.tl_rest.restype = ci
    lib.tl_bake.argtypes = [ci, ci, ci, ci, i32, ci, u8, i32, i32, ci, f32, ci, ci, ci, ci, u8, dp]
    lib.tl_bake.restype = ci
    lib.tl_bake_draw.argtypes = [u8, ci, ci, u8, ci, u8, i32, i32, ci, dp]
    lib.tl_bake_draw.restype = ci
    lib.tl_pack.argtypes = [
        ci, ci, ci, ci, i32, ci, u8, i32, i32, ci, f32, ci, ci, ci, ci, u8, ci, u8, ci,
        ctypes.POINTER(ci), ctypes.POINTER(ci), dp]
    lib.tl_pack.restype = ci
    lib.tl_pack_draw.argtypes = [u8, ci, ci, u8, ci, u8, ci, u8, i32, i32, ci, dp]
    lib.tl_pack_draw.restype = ci
    lib.tl_xy.argtypes = [
        u8, ci, ci, ci, ci, u8, ci, i32, ci, f32, ci, ci, ci, ci, ci, i16, u8, i32, i32, i16, u8, i32, i32, f32, u8, dp]
    lib.tl_xy.restype = ci
    lib.tl_xcull.argtypes = [
        u8, ci, i32, ci, f32, ci, ci, ci, ci, ci, i16, i32, i32, i16, i32, i32, f32, u8]
    lib.tl_xcull.restype = ci
    lib.tl_xvis.argtypes = [
        ci, ci, ci, ci, u8, ci, i32, ci, f32, ci, ci, ci, ci, ci, i16, u8, i32, i32, i16, u8, i32, i32, f32,
        u8, ci, u8, ci, ctypes.POINTER(ci), ctypes.POINTER(ci)]
    lib.tl_xvis.restype = ci
    lib.tl_xdraw.argtypes = [u8, ci, ci, u8, ci, u8, ci, dp]
    lib.tl_xdraw.restype = ci
    lib.tl_sheet.argtypes = [
        u8, ci, ci, f32, ci, ci, ci, ci, i32, ci, ci, i16, i32, i32, i16, i32, i32, f32, ci]
    lib.tl_sheet.restype = ci
    _LIB = lib
    return lib

def _p (a, t):
    return None if a is None else a.ctypes.data_as(ctypes.POINTER(t))

def _rgb (a):
    return None if a is None else np.ascontiguousarray(a[:, :, :3], dtype=np.uint8)

def ground (blob, dst, tex, ftex, fcol, stex, lf, ls, r, c, hd):
    lib = load()
    b = np.ascontiguousarray(blob, np.uint8)
    t, ft, st = _rgb(tex), _rgb(ftex), _rgb(stex)
    fc = np.array(fcol[:3], np.uint8)
    lf = np.ascontiguousarray(lf, np.uint16)
    ls = np.ascontiguousarray(ls, np.uint16)
    sec = ctypes.c_double()
    rc = lib.tl_ground(
        _p(b, ctypes.c_uint8), _p(dst, ctypes.c_uint8), _p(t, ctypes.c_uint8), t.shape[1], t.shape[0],
        _p(ft, ctypes.c_uint8), 0 if ft is None else ft.shape[1], 0 if ft is None else ft.shape[0],
        _p(fc, ctypes.c_uint8), _p(st, ctypes.c_uint8), 0 if st is None else st.shape[1], 0 if st is None else st.shape[0],
        _p(lf, ctypes.c_uint16), _p(ls, ctypes.c_uint16), int(r), int(c), int(hd), ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("tl_ground %d" % rc)
    return float(sec.value)

def sky (zz, y0):
    lib = load()
    z = np.ascontiguousarray(zz, np.float32)
    out = np.empty((z.shape[0] + 1, z.shape[1]), np.float32)
    rc = lib.tl_sky(_p(z, ctypes.c_float), z.shape[0], z.shape[1], int(y0), _p(out, ctypes.c_float))
    if rc != 0:
        raise RuntimeError("tl_sky %d" % rc)
    return out

def pack (bank):
    buf, off, dim = [], [], []
    n = 0
    for d, s in bank:
        d8 = np.clip(np.rint(d), 0, 255).astype(np.uint8)
        off.append(n)
        n += d8.size
        buf.append(d8.reshape(-1))
        if s is None:
            off.append(n)
            dim.append((d8.shape[1], d8.shape[0], 0, 0))
        else:
            s8 = np.clip(np.rint(s), 0, 255).astype(np.uint8)
            off.append(n)
            n += s8.size
            buf.append(s8.reshape(-1))
            dim.append((d8.shape[1], d8.shape[0], s8.shape[1], s8.shape[0]))
    return np.concatenate(buf), np.array(off, np.int32), np.array(dim, np.int32).reshape(-1)

def spr_list (bank):
    spx, spc, spo, spn = [], [], [], []
    n = 0
    for d, _s in bank:
        d8 = np.clip(np.rint(d), 0, 255).astype(np.uint8)
        h, w = d8.shape[:2]
        ys, xs = np.nonzero(d8[:, :, 3] > 0)
        spo.append(n)
        spn.append(len(xs))
        for y, x in zip(ys, xs):
            spx.append((int(x) - w // 2, int(y) - h + 1))
            spc.append(d8[y, x])
        n += len(xs)
    return (np.array(spx, np.int16).reshape(-1, 2), np.array(spc, np.uint8).reshape(-1, 4),
        np.array(spo, np.int32), np.array(spn, np.int32))

def shd_list (bank):
    spx, spc, spo, spn = [], [], [], []
    n = 0
    for _d, s in bank:
        if s is None:
            spo.append(n)
            spn.append(0)
            continue
        s8 = np.clip(np.rint(s), 0, 255).astype(np.uint8)
        h, w = s8.shape[:2]
        ys, xs = np.nonzero(s8[:, :, 3] > 0)
        spo.append(n)
        spn.append(len(xs))
        for y, x in zip(ys, xs):
            spx.append((int(x) + 1 - w // 2, int(y) - h // 2))
            spc.append(s8[y, x])
        n += len(xs)
    return (np.array(spx, np.int16).reshape(-1, 2), np.array(spc, np.uint8).reshape(-1, 4),
        np.array(spo, np.int32), np.array(spn, np.int32))

def tree_arr (trees):
    a = np.zeros((len(trees), 4), np.int32)
    for i, (gx, gy, h, v) in enumerate(trees):
        a[i] = (gx, gy, int(round(h)), v)
    return a

def ground2 (blob, dst, tex, ftex, fcol, stex, lf, ls, r, c, hd, mask, lay, shd, ox, oy, mode):
    lib = load()
    b = np.ascontiguousarray(blob, np.uint8)
    t, ft, st = _rgb(tex), _rgb(ftex), _rgb(stex)
    fc = np.array(fcol[:3], np.uint8)
    lf = np.ascontiguousarray(lf, np.uint16)
    ls = np.ascontiguousarray(ls, np.uint16)
    sec = ctypes.c_double()
    rc = lib.tl_ground2(
        _p(b, ctypes.c_uint8), _p(dst, ctypes.c_uint8), _p(t, ctypes.c_uint8), t.shape[1], t.shape[0],
        _p(ft, ctypes.c_uint8), 0 if ft is None else ft.shape[1], 0 if ft is None else ft.shape[0],
        _p(fc, ctypes.c_uint8), _p(st, ctypes.c_uint8), 0 if st is None else st.shape[1], 0 if st is None else st.shape[0],
        _p(lf, ctypes.c_uint16), _p(ls, ctypes.c_uint16), int(r), int(c), int(hd),
        _p(mask, ctypes.c_uint8), _p(lay, ctypes.c_uint8), _p(shd, ctypes.c_uint8), lay.shape[1], lay.shape[0],
        int(ox), int(oy), int(mode), ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("tl_ground2 %d" % rc)
    return float(sec.value)

def prep (dst, minx, miny, ta, pk, sk, x0, y0, lcap):
    lib = load()
    spr, off, dim = pk
    dh, dw = dst.shape[:2]
    mask = np.zeros((dh, dw), np.uint8)
    lay = np.zeros((dh, dw, 4), np.uint8)
    shd = np.zeros((dh, dw), np.uint8)
    lp = np.zeros((lcap, 2), np.int32)
    lc = np.zeros((lcap, 4), np.uint8)
    sp = np.zeros((lcap, 2), np.int32)
    sc = np.zeros(lcap, np.uint8)
    nl, nsx = ctypes.c_int(), ctypes.c_int()
    sec = ctypes.c_double()
    rc = lib.tl_prep(
        _p(dst, ctypes.c_uint8), dw, dh, int(minx), int(miny), _p(ta, ctypes.c_int32), len(ta),
        _p(spr, ctypes.c_uint8), _p(off, ctypes.c_int32), _p(dim, ctypes.c_int32), len(off) // 2,
        _p(sk, ctypes.c_float), sk.shape[0] - 1, sk.shape[1], int(x0), int(y0),
        _p(mask, ctypes.c_uint8), _p(lay, ctypes.c_uint8), _p(shd, ctypes.c_uint8),
        _p(lp, ctypes.c_int32), _p(lc, ctypes.c_uint8), lcap, _p(sp, ctypes.c_int32), _p(sc, ctypes.c_uint8), lcap,
        ctypes.byref(nl), ctypes.byref(nsx), ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_prep %d" % rc)
    return mask, lay, shd, lp[:nl.value], lc[:nl.value], sp[:nsx.value], sc[:nsx.value], float(sec.value), int(rc)

def draw_list (dst, lp, lc, sp, sc):
    lib = load()
    sec = ctypes.c_double()
    rc = lib.tl_list(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], _p(lp, ctypes.c_int32), _p(lc, ctypes.c_uint8), len(lp),
        _p(sp, ctypes.c_int32), _p(sc, ctypes.c_uint8), len(sp), ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_list %d" % rc)
    return float(sec.value)

def rest (dst, lay, shd):
    lib = load()
    sec = ctypes.c_double()
    rc = lib.tl_rest(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], _p(lay, ctypes.c_uint8), _p(shd, ctypes.c_uint8),
        ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("tl_rest %d" % rc)
    return float(sec.value)

def bake (dw, dh, minx, miny, ta, pk, sk, x0, y0):
    lib = load()
    spr, off, dim = pk
    rec = np.zeros((max(len(ta), 1), 32), np.uint8)
    sec = ctypes.c_double()
    n = lib.tl_bake(
        int(dw), int(dh), int(minx), int(miny), _p(ta, ctypes.c_int32), len(ta),
        _p(spr, ctypes.c_uint8), _p(off, ctypes.c_int32), _p(dim, ctypes.c_int32), len(off) // 2,
        _p(sk, ctypes.c_float), sk.shape[0] - 1, sk.shape[1], int(x0), int(y0), _p(rec, ctypes.c_uint8),
        ctypes.byref(sec))
    if n < 0:
        raise RuntimeError("tl_bake %d" % n)
    return rec[:n], float(sec.value)

def bake_draw (dst, rec, pk):
    lib = load()
    spr, off, dim = pk
    sec = ctypes.c_double()
    rc = lib.tl_bake_draw(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], _p(rec, ctypes.c_uint8), len(rec),
        _p(spr, ctypes.c_uint8), _p(off, ctypes.c_int32), _p(dim, ctypes.c_int32), len(off) // 2, ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_bake_draw %d" % rc)
    return float(sec.value), int(rc)

def pack_list (dw, dh, minx, miny, ta, pk, sk, x0, y0, cap):
    lib = load()
    spr, off, dim = pk
    tp = np.zeros((cap, 6), np.uint8)
    sp = np.zeros((cap, 6), np.uint8)
    nt, ns = ctypes.c_int(), ctypes.c_int()
    sec = ctypes.c_double()
    rc = lib.tl_pack(
        int(dw), int(dh), int(minx), int(miny), _p(ta, ctypes.c_int32), len(ta),
        _p(spr, ctypes.c_uint8), _p(off, ctypes.c_int32), _p(dim, ctypes.c_int32), len(off) // 2,
        _p(sk, ctypes.c_float), sk.shape[0] - 1, sk.shape[1], int(x0), int(y0),
        _p(tp, ctypes.c_uint8), cap, _p(sp, ctypes.c_uint8), cap, ctypes.byref(nt), ctypes.byref(ns), ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_pack %d" % rc)
    return tp[:nt.value], sp[:ns.value], float(sec.value), int(rc)

def pack_draw (dst, tp, sp, pk):
    lib = load()
    spr, off, dim = pk
    sec = ctypes.c_double()
    rc = lib.tl_pack_draw(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], _p(tp, ctypes.c_uint8), len(tp),
        _p(sp, ctypes.c_uint8), len(sp), _p(spr, ctypes.c_uint8), _p(off, ctypes.c_int32), _p(dim, ctypes.c_int32),
        len(off) // 2, ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_pack_draw %d" % rc)
    return float(sec.value)

def xy_cull (xy, org, zz, x0, y0, sl, hl, sk):
    lib = load()
    spx, _spc, spo, spn = sl
    shx, _shc, sho, shn = hl
    xy = np.ascontiguousarray(xy, np.uint8)
    org = np.ascontiguousarray(org, np.int32)
    z = np.ascontiguousarray(zz, np.float32)
    out = np.zeros((max(len(xy), 1), 3), np.uint8)
    n = lib.tl_xcull(
        _p(xy, ctypes.c_uint8), len(xy), _p(org, ctypes.c_int32), len(org), _p(z, ctypes.c_float), z.shape[0], z.shape[1],
        int(x0), int(y0), len(spn), _p(spx, ctypes.c_int16), _p(spo, ctypes.c_int32), _p(spn, ctypes.c_int32),
        _p(shx, ctypes.c_int16), _p(sho, ctypes.c_int32), _p(shn, ctypes.c_int32), _p(sk, ctypes.c_float),
        _p(out, ctypes.c_uint8))
    if n < 0:
        raise RuntimeError("tl_xcull %d" % n)
    return out[:n]

def xy_vis (dw, dh, minx, miny, xy, org, zz, x0, y0, sl, hl, sk, cap):
    lib = load()
    spx, spc, spo, spn = sl
    shx, shc, sho, shn = hl
    xy = np.ascontiguousarray(xy, np.uint8)
    org = np.ascontiguousarray(org, np.int32)
    z = np.ascontiguousarray(zz, np.float32)
    tp = np.zeros((cap, 8), np.uint8)
    sp = np.zeros((cap, 5), np.uint8)
    nt, ns = ctypes.c_int(), ctypes.c_int()
    rc = lib.tl_xvis(
        int(dw), int(dh), int(minx), int(miny), _p(xy, ctypes.c_uint8), len(xy), _p(org, ctypes.c_int32), len(org),
        _p(z, ctypes.c_float), z.shape[0], z.shape[1], int(x0), int(y0), len(spn),
        _p(spx, ctypes.c_int16), _p(spc, ctypes.c_uint8), _p(spo, ctypes.c_int32), _p(spn, ctypes.c_int32),
        _p(shx, ctypes.c_int16), _p(shc, ctypes.c_uint8), _p(sho, ctypes.c_int32), _p(shn, ctypes.c_int32),
        _p(sk, ctypes.c_float), _p(tp, ctypes.c_uint8), cap, _p(sp, ctypes.c_uint8), cap, ctypes.byref(nt),
        ctypes.byref(ns))
    if rc < 0:
        raise RuntimeError("tl_xvis %d" % rc)
    if nt.value > cap or ns.value > cap:
        raise RuntimeError("tl_xvis overflow %d %d" % (nt.value, ns.value))
    return tp[:nt.value], sp[:ns.value], int(rc)

def xy_vdraw (dst, tp, sp):
    lib = load()
    dst = np.ascontiguousarray(dst, np.uint8)
    tp = np.ascontiguousarray(tp, np.uint8)
    sp = np.ascontiguousarray(sp, np.uint8)
    sec = ctypes.c_double()
    rc = lib.tl_xdraw(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], _p(tp, ctypes.c_uint8), len(tp),
        _p(sp, ctypes.c_uint8), len(sp), ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_xdraw %d" % rc)
    return float(sec.value), int(rc)

def xy_draw (dst, minx, miny, xy, org, zz, x0, y0, sl, hl, sk, shd=None):
    lib = load()
    spx, spc, spo, spn = sl
    shx, shc, sho, shn = hl
    dst = np.ascontiguousarray(dst, np.uint8)
    xy = np.ascontiguousarray(xy, np.uint8)
    org = np.ascontiguousarray(org, np.int32)
    z = np.ascontiguousarray(zz, np.float32)
    spx = np.ascontiguousarray(spx, np.int16)
    spc = np.ascontiguousarray(spc, np.uint8)
    spo = np.ascontiguousarray(spo, np.int32)
    spn = np.ascontiguousarray(spn, np.int32)
    shx = np.ascontiguousarray(shx, np.int16)
    shc = np.ascontiguousarray(shc, np.uint8)
    sho = np.ascontiguousarray(sho, np.int32)
    shn = np.ascontiguousarray(shn, np.int32)
    sec = ctypes.c_double()
    rc = lib.tl_xy(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], int(minx), int(miny), _p(xy, ctypes.c_uint8), len(xy),
        _p(org, ctypes.c_int32), len(org), _p(z, ctypes.c_float), z.shape[0], z.shape[1], int(x0), int(y0), len(spn),
        _p(spx, ctypes.c_int16), _p(spc, ctypes.c_uint8), _p(spo, ctypes.c_int32), _p(spn, ctypes.c_int32),
        _p(shx, ctypes.c_int16), _p(shc, ctypes.c_uint8), _p(sho, ctypes.c_int32), _p(shn, ctypes.c_int32),
        _p(sk, ctypes.c_float), _p(shd, ctypes.c_uint8), ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_xy %d" % rc)
    return float(sec.value), int(rc)

def over (dst, minx, miny, ta, pk, sk, x0, y0, mask=None, mx0=0, my0=0):
    lib = load()
    spr, off, dim = pk
    dst = np.ascontiguousarray(dst, np.uint8)
    m = None if mask is None else np.ascontiguousarray(mask, np.uint8)
    sec = ctypes.c_double()
    rc = lib.tl_over(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], int(minx), int(miny), _p(ta, ctypes.c_int32), len(ta),
        _p(spr, ctypes.c_uint8), _p(off, ctypes.c_int32), _p(dim, ctypes.c_int32), len(off) // 2,
        _p(sk, ctypes.c_float), sk.shape[0] - 1, sk.shape[1], int(x0), int(y0),
        _p(m, ctypes.c_uint8), 0 if m is None else m.shape[1], 0 if m is None else m.shape[0], int(mx0), int(my0),
        ctypes.byref(sec))
    if rc < 0:
        raise RuntimeError("tl_over %d" % rc)
    if mask is not None:
        mask[:, :] = m
    return dst, float(sec.value), int(rc)

def sheet (dst, zz, x0, y0, trees, sl, hl, cull=1):
    lib = load()
    spx, _spc, spo, spn = sl
    shx, _shc, sho, shn = hl
    dst = np.ascontiguousarray(dst, np.uint8)
    z = np.ascontiguousarray(zz, np.float32)
    ta = tree_arr(trees) if not isinstance(trees, np.ndarray) else np.ascontiguousarray(trees, np.int32)
    sk = sky(z, y0) if cull else None
    rc = lib.tl_sheet(
        _p(dst, ctypes.c_uint8), dst.shape[1], dst.shape[0], _p(z, ctypes.c_float), z.shape[0], z.shape[1], int(x0),
        int(y0), _p(ta, ctypes.c_int32), len(ta), len(spn), _p(spx, ctypes.c_int16), _p(spo, ctypes.c_int32),
        _p(spn, ctypes.c_int32), _p(shx, ctypes.c_int16), _p(sho, ctypes.c_int32), _p(shn, ctypes.c_int32),
        _p(sk, ctypes.c_float), int(cull))
    if rc < 0:
        raise RuntimeError("tl_sheet %d" % rc)
    return int(rc)
