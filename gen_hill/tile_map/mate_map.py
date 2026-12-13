#================================================================================================================================#
#=> - mating map ctypes -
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
    return os.path.join(_dir(), "mate_map.c")

def _so ():
    return os.path.join(_dir(), "mate_map_c.so")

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
    lib.mm_wh.argtypes = [ctypes.c_int, ctypes.c_int, ip, ip]
    lib.mm_wh.restype = ctypes.c_int
    lib.mm_stamp.argtypes = [ctypes.c_int, ctypes.c_int, u8, ctypes.c_int, ctypes.c_int, u8]
    lib.mm_stamp.restype = ctypes.c_int
    _LIB = lib
    return lib

def sheet_wh (g, n):
    lib = load()
    w, h = ctypes.c_int(), ctypes.c_int()
    rc = lib.mm_wh(int(g), int(n), ctypes.byref(w), ctypes.byref(h))
    if rc != 0:
        raise RuntimeError("mm_wh %d" % rc)
    return int(w.value), int(h.value)

def stamp (g, n, cells):
    lib = load()
    src = np.ascontiguousarray(cells, dtype=np.uint8)
    if src.ndim != 3:
        raise RuntimeError("cells rank %d" % src.ndim)
    th, tw = int(src.shape[1]), int(src.shape[2])
    w, h = sheet_wh(g, n)
    dst = np.zeros((h, w, 4), dtype=np.uint8)
    u8 = ctypes.POINTER(ctypes.c_uint8)
    rc = lib.mm_stamp(int(g), int(n), src.ctypes.data_as(u8), tw, th, dst.ctypes.data_as(u8))
    if rc != 0:
        raise RuntimeError("mm_stamp %d" % rc)
    return dst

#================================================================================================================================#
