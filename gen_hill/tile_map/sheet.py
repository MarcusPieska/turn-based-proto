#================================================================================================================================#
#=> - sprite container ctypes -
#================================================================================================================================#

import os
import subprocess
import ctypes

import numpy as np

#================================================================================================================================#
#=> - Lib -
#================================================================================================================================#

_LIB = None

def _dir ():
    return os.path.dirname(os.path.abspath(__file__))

def _src ():
    return os.path.join(_dir(), "sheet.c")

def _so ():
    return os.path.join(_dir(), "sheet_c.so")

def _compile ():
    subprocess.check_call(["gcc", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-o", _so(), _src()])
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
    ip = ctypes.POINTER(ctypes.c_int)
    lib.sc_wh.argtypes = [ctypes.c_int, ip, ip, ip, ip, ip, ip]
    lib.sc_wh.restype = ctypes.c_int
    lib.sc_build.argtypes = [
        ctypes.c_int, u8, ctypes.c_int, ctypes.c_int, u8, u8, u8, u8, u8, ctypes.c_int, u8]
    lib.sc_build.restype = ctypes.c_int
    dp = ctypes.POINTER(ctypes.c_double)
    ci = ctypes.c_int
    lib.sc_mix.argtypes = [
        ci, u8, ci, ci, u8, u8, u8, u8, u8, ci, u8,
        u8, ci, ci, u8, ci, ci, u8, dp, ci, dp, ctypes.c_double]
    lib.sc_mix.restype = ctypes.c_int
    _LIB = lib
    return lib

def wh (g):
    lib = load()
    w, h = ctypes.c_int(), ctypes.c_int()
    cw, ch = ctypes.c_int(), ctypes.c_int()
    rows, cols = ctypes.c_int(), ctypes.c_int()
    rc = lib.sc_wh(int(g), ctypes.byref(w), ctypes.byref(h), ctypes.byref(cw), ctypes.byref(ch),
                   ctypes.byref(rows), ctypes.byref(cols))
    if rc != 0:
        raise RuntimeError("sc_wh %d" % rc)
    return int(w.value), int(h.value), int(cw.value), int(ch.value), int(rows.value), int(cols.value)

def build (g, map_rgba, mate_rgba, grad, allow, grad2=None, lip_mode=0, lipw=None):
    lib = load()
    src = np.ascontiguousarray(map_rgba, dtype=np.uint8)
    mate = np.ascontiguousarray(mate_rgba, dtype=np.uint8)
    gm = np.ascontiguousarray(grad, dtype=np.uint8)
    al = np.ascontiguousarray(allow, dtype=np.uint8)
    g2 = np.ascontiguousarray(grad2 if grad2 is not None else np.zeros(1, np.uint8), dtype=np.uint8)
    if mate.shape != src.shape:
        raise RuntimeError("mate map %s noise %s" % (mate.shape, src.shape))
    w, h, cw, ch, rows, cols = wh(g)
    if al.size != rows:
        raise RuntimeError("allow %d rows %d" % (al.size, rows))
    lw = np.ascontiguousarray(lipw if lipw is not None else np.zeros(1, np.uint8), dtype=np.uint8)
    dst = np.zeros((h, w, 4), dtype=np.uint8)
    u8 = ctypes.POINTER(ctypes.c_uint8)
    rc = lib.sc_build(int(g), src.ctypes.data_as(u8), int(src.shape[1]), int(src.shape[0]),
                      al.ctypes.data_as(u8), mate.ctypes.data_as(u8), gm.ctypes.data_as(u8),
                      g2.ctypes.data_as(u8), dst.ctypes.data_as(u8), int(lip_mode),
                      lw.ctypes.data_as(u8))
    if rc != 0:
        raise RuntimeError("sc_build %d" % rc)
    return dst

def _u8 (a):
    return np.ascontiguousarray(a if a is not None else np.zeros(1, np.uint8), dtype=np.uint8)

def mix (g, map_rgba, mate_rgba, grad, allow, grad2, map1, map2, gs2, lut, wts, add, lip_mode=0, lipw=None):
    lib = load()
    src, mate, gm, al, g2 = _u8(map_rgba), _u8(mate_rgba), _u8(grad), _u8(allow), _u8(grad2)
    m1, m2, s2, lw = _u8(map1), _u8(map2), _u8(gs2), _u8(lipw)
    if mate.shape != src.shape:
        raise RuntimeError("mate map %s noise %s" % (mate.shape, src.shape))
    w, h, cw, ch, rows, cols = wh(g)
    if al.size != rows:
        raise RuntimeError("allow %d rows %d" % (al.size, rows))
    lt = np.ascontiguousarray(lut if lut is not None else np.zeros(0), dtype=np.float64)
    wt = np.ascontiguousarray(wts, dtype=np.float64)
    if wt.size != 3:
        raise RuntimeError("mix needs 3 weights, got %d" % wt.size)
    w1, h1 = (int(m1.shape[1]), int(m1.shape[0])) if map1 is not None else (0, 0)
    w2, h2 = (int(m2.shape[1]), int(m2.shape[0])) if map2 is not None else (0, 0)
    dst = np.zeros((h, w, 4), dtype=np.uint8)
    u8 = ctypes.POINTER(ctypes.c_uint8)
    dp = ctypes.POINTER(ctypes.c_double)
    rc = lib.sc_mix(int(g), src.ctypes.data_as(u8), int(src.shape[1]), int(src.shape[0]),
                    al.ctypes.data_as(u8), mate.ctypes.data_as(u8), gm.ctypes.data_as(u8),
                    g2.ctypes.data_as(u8), dst.ctypes.data_as(u8), int(lip_mode), lw.ctypes.data_as(u8),
                    m1.ctypes.data_as(u8), w1, h1, m2.ctypes.data_as(u8), w2, h2, s2.ctypes.data_as(u8),
                    lt.ctypes.data_as(dp), int(lt.size), wt.ctypes.data_as(dp), float(add))
    if rc != 0:
        raise RuntimeError("sc_mix %d" % rc)
    return dst

#================================================================================================================================#
