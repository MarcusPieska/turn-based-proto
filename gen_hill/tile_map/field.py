#================================================================================================================================#
#=> - tile_map field ctypes -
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
    return os.path.join(_dir(), "field.c")

def _so ():
    return os.path.join(_dir(), "field_c.so")

def _compile ():
    subprocess.check_call(["gcc", "-shared", "-fPIC", "-O2", "-o", _so(), _src(), "-lm"])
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
    lib.tm_wh.argtypes = [ctypes.c_int, ctypes.c_int, ip, ip]
    lib.tm_wh.restype = ctypes.c_int
    dp = ctypes.POINTER(ctypes.c_double)
    lib.tm_build.argtypes = [
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        dp, dp, ip, u8]
    lib.tm_build.restype = ctypes.c_int
    lib.tm_tile2.argtypes = [u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, u8]
    lib.tm_tile2.restype = ctypes.c_int
    _LIB = lib
    return lib

def sheet_wh (g, n=4):
    lib = load()
    w, h = ctypes.c_int(), ctypes.c_int()
    rc = lib.tm_wh(int(g), int(n), ctypes.byref(w), ctypes.byref(h))
    if rc != 0:
        raise RuntimeError("tm_wh %d" % rc)
    return int(w.value), int(h.value)

def _ptr (arr):
    return arr.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8))

def build (g, n, seed, freq, tile, scales, weights, modes):
    lib = load()
    sc = np.ascontiguousarray(scales, dtype=np.float64)
    wt = np.ascontiguousarray(weights, dtype=np.float64)
    md = np.ascontiguousarray(modes, dtype=np.int32)
    w, h = sheet_wh(g, n)
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    dp = ctypes.POINTER(ctypes.c_double)
    ip = ctypes.POINTER(ctypes.c_int)
    rc = lib.tm_build(
        int(g), int(n), int(seed), int(freq), int(tile), int(sc.shape[0]),
        sc.ctypes.data_as(dp), wt.ctypes.data_as(dp), md.ctypes.data_as(ip), _ptr(arr))
    if rc != 0:
        raise RuntimeError("tm_build %d" % rc)
    return arr

def tile2 (src, g, n=4):
    lib = load()
    src = np.ascontiguousarray(src, dtype=np.uint8)
    sh, sw = int(src.shape[0]), int(src.shape[1])
    dw, dh = sheet_wh(g, int(n) * 2)
    dst = np.zeros((dh, dw, 4), dtype=np.uint8)
    rc = lib.tm_tile2(_ptr(src), sw, sh, int(g), int(n), _ptr(dst))
    if rc != 0:
        raise RuntimeError("tm_tile2 %d" % rc)
    return dst

#================================================================================================================================#
