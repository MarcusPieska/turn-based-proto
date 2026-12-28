#================================================================================================================================#
#=> - ctypes loader for C++ forest stamp baking -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import ctypes
import subprocess
from PIL import Image

from tool_forrest_pattern_gen import PineTreeMaker, BroadleafTreeMaker
from tool_forest_tile_gen import DIA_W, DIA_H, PAD_TOP, PAD_SIDE

_LIB = None
_SH = None

def _dir ():
    return os.path.dirname (os.path.abspath (__file__))

def _src ():
    return os.path.join (_dir (), "forest_bake.cpp")

def _hdr ():
    return os.path.join (_dir (), "forest_bake.h")

def _so ():
    return os.path.join (_dir (), "forest_bake_c.so")

def _ensure ():
    so, src, hdr = _so (), _src (), _hdr ()
    fresh = os.path.isfile (so) and os.path.getmtime (so) >= os.path.getmtime (src)
    if fresh and os.path.getmtime (so) >= os.path.getmtime (hdr):
        return so
    subprocess.check_call ([
        "g++", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-std=c++17", "-o", so, src])
    return so

def load ():
    global _LIB
    if _LIB is not None:
        return _LIB
    lib = ctypes.CDLL (_ensure ())
    u8 = ctypes.POINTER (ctypes.c_uint8)
    i32 = ctypes.POINTER (ctypes.c_int32)
    ci = ctypes.c_int
    lib.fb_bake.argtypes = [u8, ci, ci, i32, ci, ci, u8, i32, ci, u8, i32, ci]
    lib.fb_bake.restype = ci
    lib.fb_place.argtypes = [u8, ci, ci, ci, ci, ci, ci, i32, ci]
    lib.fb_place.restype = ci
    _LIB = lib
    return lib

def _bank (maker):
    pix, meta = bytearray (), []
    for ht in range (1, 24):
        sh = maker.generateTreeShadow (ht)
        if sh is None:
            continue
        sh = sh.transpose (Image.FLIP_LEFT_RIGHT)
        meta.extend ((ht, sh.size[0], sh.size[1], len (pix)))
        pix.extend (sh.tobytes ())
    return pix, meta

def shadows ():
    global _SH
    if _SH is None:
        _SH = (_bank (PineTreeMaker ()), _bank (BroadleafTreeMaker ()))
    return _SH

def bake (feet, seed, size):
    lib = load ()
    (pp, pm), (bp, bm) = shadows ()
    cw, ch = size
    raw = bytearray (cw * ch * 4)
    flat = []
    for x, y, k in feet:
        flat.extend ((int (x), int (y), int (k)))
    nf = len (feet)
    fa = (ctypes.c_int32 * max (len (flat), 1)) (*flat) if flat else (ctypes.c_int32 * 1) (0)
    pa = (ctypes.c_uint8 * len (pp)).from_buffer (pp)
    pma = (ctypes.c_int32 * len (pm)) (*pm)
    ba = (ctypes.c_uint8 * len (bp)).from_buffer (bp)
    bma = (ctypes.c_int32 * len (bm)) (*bm)
    dst = (ctypes.c_uint8 * len (raw)).from_buffer (raw)
    if lib.fb_bake (dst, cw, ch, fa, nf, int (seed), pa, pma, len (pm) // 4, ba, bma, len (bm) // 4) < 0:
        raise RuntimeError ("forest bake failed")
    return Image.frombytes ("RGBA", (cw, ch), bytes (raw))

def place (feet, size):
    lib = load ()
    cw, ch = size
    raw = bytearray (cw * ch * 4)
    flat = []
    for ft in feet:
        flat.extend ((int (ft[0]), int (ft[1]), int (ft[2]) if len (ft) > 2 else 0))
    nf = len (feet)
    fa = (ctypes.c_int32 * max (len (flat), 1)) (*flat) if flat else (ctypes.c_int32 * 1) (0)
    dst = (ctypes.c_uint8 * len (raw)).from_buffer (raw)
    if lib.fb_place (dst, cw, ch, PAD_SIDE, PAD_TOP, DIA_W, DIA_H, fa, nf) < 0:
        raise RuntimeError ("forest place failed")
    return Image.frombytes ("RGBA", (cw, ch), bytes (raw))
