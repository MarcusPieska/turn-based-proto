#================================================================================================================================#
#=> - lip mask ctypes -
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
    return os.path.join(_dir(), "lip.c")

def _so ():
    return os.path.join(_dir(), "lip_c.so")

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
    lib.lm_wh.argtypes = [ip, ip]
    lib.lm_wh.restype = ctypes.c_int
    lib.lm_build.argtypes = [ctypes.c_int, ctypes.c_int, u8]
    lib.lm_build.restype = ctypes.c_int
    _LIB = lib
    return lib

def wh ():
    lib = load()
    w, h = ctypes.c_int(), ctypes.c_int()
    rc = lib.lm_wh(ctypes.byref(w), ctypes.byref(h))
    if rc != 0:
        raise RuntimeError("lm_wh %d" % rc)
    return int(w.value), int(h.value)

def build (mate, steps):
    lib = load()
    w, h = wh()
    arr = np.zeros((h, w), dtype=np.uint8)
    rc = lib.lm_build(int(mate), int(steps), arr.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)))
    if rc != 0:
        raise RuntimeError("lm_build %d" % rc)
    return arr

#================================================================================================================================#
