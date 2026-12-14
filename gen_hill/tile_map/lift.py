#================================================================================================================================#
#=> - facing shade and z-lift ctypes -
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
    return os.path.join(_dir(), "lift.c")

def _so ():
    return os.path.join(_dir(), "lift_c.so")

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
    ip = ctypes.POINTER(ctypes.c_int)
    dp = ctypes.POINTER(ctypes.c_double)
    lib.lf_head.argtypes = [ctypes.c_int, ctypes.c_double, ip, ip]
    lib.lf_head.restype = ctypes.c_int
    lib.lf_cell.argtypes = [
        u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        u8, ctypes.c_int, ctypes.c_int,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_double, ctypes.c_int,
        u8, u8, u8, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, dp]
    lib.lf_cell.restype = ctypes.c_int
    _LIB = lib
    return lib

def head (ch, lift):
    lib = load()
    oh, hd = ctypes.c_int(), ctypes.c_int()
    rc = lib.lf_head(int(ch), float(lift), ctypes.byref(oh), ctypes.byref(hd))
    if rc != 0:
        raise RuntimeError("lf_head %d" % rc)
    return int(oh.value), int(hd.value)

def cell (src, r, c, tex, lift, light, intensity, ambient, keep, shade, proj, border, rgb, head_px):
    lib = load()
    s = np.ascontiguousarray(src, dtype=np.uint8)
    t = np.ascontiguousarray(tex, dtype=np.uint8)
    sh = np.ascontiguousarray(shade, dtype=np.uint8)
    pr = np.ascontiguousarray(proj, dtype=np.uint8)
    bd = np.ascontiguousarray(border, dtype=np.uint8)
    sec = ctypes.c_double()
    u8 = ctypes.POINTER(ctypes.c_uint8)
    lx, ly, lz = float(light[0]), float(light[1]), float(light[2])
    rc = lib.lf_cell(
        s.ctypes.data_as(u8), int(s.shape[1]), int(s.shape[0]), int(r), int(c),
        t.ctypes.data_as(u8), int(t.shape[1]), int(t.shape[0]),
        float(lift), lx, ly, lz, float(intensity), float(ambient), int(keep),
        sh.ctypes.data_as(u8), pr.ctypes.data_as(u8), bd.ctypes.data_as(u8),
        int(rgb[0]), int(rgb[1]), int(rgb[2]), int(sh.shape[0]), int(head_px),
        ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("lf_cell %d" % rc)
    return float(sec.value)

#================================================================================================================================#
