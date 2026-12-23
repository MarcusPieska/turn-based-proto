#================================================================================================================================#
#=> - face detail lift ctypes: lift.c steps plus slope, grain, steps, smoothing, facing line, face texture and debug colors -
#================================================================================================================================#

import os
import subprocess
import ctypes

import numpy as np

#================================================================================================================================#
#=> - Lib -
#================================================================================================================================#

OPT = (
    "fx", "slope", "amb", "grain", "steps", "smooth", "rad", "cut", "fade", "brown", "b0", "b1", "s0", "s1",
    "fr", "fg", "fb", "dbg", "gain", "ax", "ay", "keep")

_LIB = None

def _dir ():
    return os.path.dirname(os.path.abspath(__file__))

def _src ():
    return os.path.join(_dir(), "detail.c")

def _so ():
    return os.path.join(_dir(), "detail_c.so")

def _compile ():
    subprocess.check_call(
        ["gcc", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-o", _so(), _src(), "-lm"])
    return _so()

def _ensure ():
    so, src = _so(), _src()
    if os.path.isfile(so) and os.path.getmtime(so) >= os.path.getmtime(src):
        return so
    return _compile()

def load ():
    global _LIB
    if _LIB is not None:
        return _LIB
    lib = ctypes.CDLL(_ensure())
    u8 = ctypes.POINTER(ctypes.c_uint8)
    dp = ctypes.POINTER(ctypes.c_double)
    ci, cd = ctypes.c_int, ctypes.c_double
    lib.dt_draw.argtypes = [
        u8, u8, ci, ci, ci, ci, u8, ci, ci, u8, ci, ci, u8, ci, ci,
        cd, cd, cd, ci, cd, cd, dp, cd, dp, dp, ci, u8, ci, ci]
    lib.dt_draw.restype = ci
    u16 = ctypes.POINTER(ctypes.c_uint16)
    lib.dt_span_bound.argtypes = [ci, ci]
    lib.dt_span_bound.restype = ci
    lib.dt_span.argtypes = [u8, u8, ci, ci, cd, cd, cd, ci, dp, cd, dp, dp, ci, ci, ci, u8, ci]
    lib.dt_span.restype = ci
    lib.dt_span_draw.argtypes = [u8, u8, u8, ci, ci, u8, ci, ci, u8, u8, ci, ci, u16, u16, ci, ci, ci, dp]
    lib.dt_span_draw.restype = ci
    lib.dt_foot.argtypes = [u8, u8, ci, ci, cd, cd, cd, ci, dp, cd, dp, dp, ci, dp]
    lib.dt_foot.restype = ci
    _LIB = lib
    return lib

#================================================================================================================================#
#=> - Draw -
#================================================================================================================================#

def _rgb (a):
    return None if a is None else np.ascontiguousarray(a[:, :, :3], dtype=np.uint8)

def draw (hill, mtn, r, c, tex, ftex, stex, lift, h_lift, m_lift, mode, lo, hi, light, inten, opt, pts, oh, hd):
    lib = load()
    u8 = ctypes.POINTER(ctypes.c_uint8)
    dp = ctypes.POINTER(ctypes.c_double)
    h = np.ascontiguousarray(hill, dtype=np.uint8)
    m = None if mtn is None else np.ascontiguousarray(mtn, dtype=np.uint8)
    t, ft, st = _rgb(tex), _rgb(ftex), _rgb(stex)
    o = np.array([float(opt.get(k, 0.0)) for k in OPT], np.float64)
    p = None if not pts else np.ascontiguousarray(np.array(pts, np.float64).reshape(-1))
    lt = np.array([float(v) for v in light[:3]], np.float64)
    out = np.empty((oh, h.shape[1], 4), np.uint8)
    rc = lib.dt_draw(
        h.ctypes.data_as(u8), None if m is None else m.ctypes.data_as(u8), h.shape[1], h.shape[0], int(r), int(c),
        t.ctypes.data_as(u8), t.shape[1], t.shape[0],
        None if ft is None else ft.ctypes.data_as(u8), 0 if ft is None else ft.shape[1], 0 if ft is None else ft.shape[0],
        None if st is None else st.ctypes.data_as(u8), 0 if st is None else st.shape[1], 0 if st is None else st.shape[0],
        float(lift), float(h_lift), float(m_lift), int(mode), float(lo), float(hi), lt.ctypes.data_as(dp), float(inten),
        o.ctypes.data_as(dp), None if p is None else p.ctypes.data_as(dp), 0 if p is None else len(p) // 2,
        out.ctypes.data_as(u8), int(oh), int(hd))
    if rc != 0:
        raise RuntimeError("dt_draw %d" % rc)
    return out

#================================================================================================================================#
#=> - Span -
#================================================================================================================================#

def _ptr (a, t):
    return None if a is None else a.ctypes.data_as(ctypes.POINTER(t))

def span (hill, mtn, lift, h_lift, m_lift, mode, light, inten, opt, pts, oh, hd):
    lib = load()
    h = np.ascontiguousarray(hill, dtype=np.uint8)
    m = None if mtn is None else np.ascontiguousarray(mtn, dtype=np.uint8)
    o = np.array([float(opt.get(k, 0.0)) for k in OPT], np.float64)
    p = None if not pts else np.ascontiguousarray(np.array(pts, np.float64).reshape(-1))
    lt = np.array([float(v) for v in light[:3]], np.float64)
    cap = lib.dt_span_bound(int(oh), h.shape[1])
    blob = np.empty(cap, np.uint8)
    u8, dd = ctypes.c_uint8, ctypes.c_double
    nb = lib.dt_span(
        _ptr(h, u8), _ptr(m, u8), h.shape[1], h.shape[0], float(lift), float(h_lift), float(m_lift), int(mode),
        _ptr(lt, dd), float(inten), _ptr(o, dd), _ptr(p, dd), 0 if p is None else len(p) // 2, int(oh), int(hd),
        _ptr(blob, u8), cap)
    if nb < 0:
        raise RuntimeError("dt_span %d" % nb)
    return blob[:nb].copy()

def ramp (d, lo, hi):
    return np.clip((d - lo) / float(hi - lo), 0.0, 1.0) if hi > lo else (d > lo).astype(np.float64)

def luts (b0, b1, s0, s1):
    d = np.arange(256, dtype=np.float64) - 1.0
    out = []
    for lo, hi in ((b0, b1), (s0, s1)):
        w = np.rint(ramp(d, float(lo), float(hi)) * 256.0).astype(np.uint16)
        w[0] = 0
        out.append(w)
    return out

def span_draw (blob, dst, tex, ftex, fcol, stex, lf, ls, r, c, hd):
    lib = load()
    u8, u16 = ctypes.c_uint8, ctypes.c_uint16
    t, ft, st = _rgb(tex), _rgb(ftex), _rgb(stex)
    fc = np.array(fcol[:3], np.uint8)
    sec = ctypes.c_double()
    rc = lib.dt_span_draw(
        _ptr(blob, u8), _ptr(dst, u8), _ptr(t, u8), t.shape[1], t.shape[0],
        _ptr(ft, u8), 0 if ft is None else ft.shape[1], 0 if ft is None else ft.shape[0], _ptr(fc, u8),
        _ptr(st, u8), 0 if st is None else st.shape[1], 0 if st is None else st.shape[0],
        _ptr(lf, u16), _ptr(ls, u16), int(r), int(c), int(hd), ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("dt_span_draw %d" % rc)
    return float(sec.value)

#================================================================================================================================#
#=> - Foot: per foot pixel height px, keep, grad x, grad y, face shade, face weight, lit -
#================================================================================================================================#

F_N = 7

def foot (hill, mtn, lift, h_lift, m_lift, mode, light, inten, opt, pts):
    lib = load()
    h = np.ascontiguousarray(hill, dtype=np.uint8)
    m = None if mtn is None else np.ascontiguousarray(mtn, dtype=np.uint8)
    o = np.array([float(opt.get(k, 0.0)) for k in OPT], np.float64)
    p = None if not pts else np.ascontiguousarray(np.array(pts, np.float64).reshape(-1))
    lt = np.array([float(v) for v in light[:3]], np.float64)
    out = np.zeros((F_N, h.shape[0], h.shape[1]), np.float64)
    u8, dd = ctypes.c_uint8, ctypes.c_double
    rc = lib.dt_foot(
        _ptr(h, u8), _ptr(m, u8), h.shape[1], h.shape[0], float(lift), float(h_lift), float(m_lift), int(mode),
        _ptr(lt, dd), float(inten), _ptr(o, dd), _ptr(p, dd), 0 if p is None else len(p) // 2, _ptr(out, dd))
    if rc != 0:
        raise RuntimeError("dt_foot %d" % rc)
    return out

#================================================================================================================================#
