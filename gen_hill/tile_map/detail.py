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
