#================================================================================================================================#
#=> - ctypes loader for forest corner masks and RGBA board tiling -
#================================================================================================================================#

import os
import sys
sys.dont_write_bytecode = True

import ctypes
import subprocess
from PIL import Image

_LIB = None

def _dir ():
    return os.path.dirname (os.path.abspath (__file__))

def _src ():
    return os.path.join (_dir (), "forest_tile.cpp")

def _hdr ():
    return os.path.join (_dir (), "forest_tile.h")

def _so ():
    return os.path.join (_dir (), "forest_tile_c.so")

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
    lib.ft_mask.argtypes = [u8, ci, ci, ci, ci]
    lib.ft_mask.restype = ci
    lib.ft_cut.argtypes = [u8, ci, ci, ci, ci]
    lib.ft_cut.restype = ci
    lib.ft_grid.argtypes = [u8, ci, ci, u8]
    lib.ft_grid.restype = None
    lib.ft_cuts.argtypes = [u8, ci, ci, u8]
    lib.ft_cuts.restype = None
    lib.ft_board.argtypes = [u8, ci, ci, u8, ci, ci, u8, ci, ci, ci, i32, ci]
    lib.ft_board.restype = ci
    _LIB = lib
    return lib

def _p (buf):
    return (ctypes.c_uint8 * len (buf)).from_buffer (buf)

def mask_at (fo, rows, cols, r, c):
    lib = load ()
    raw = bytearray (fo)
    return int (lib.ft_mask (_p (raw), rows, cols, r, c))

def grid (fo, rows, cols):
    lib = load ()
    raw = bytearray (fo)
    out = bytearray (rows * cols)
    lib.ft_grid (_p (raw), rows, cols, _p (out))
    return out

def cuts (fo, rows, cols):
    lib = load ()
    raw = bytearray (fo)
    out = bytearray (rows * cols)
    lib.ft_cuts (_p (raw), rows, cols, _p (out))
    return out

def paint_onto (img, gnd, stamps, jobs):
    lib = load ()
    dw, dh = img.size
    gw, gh = gnd.size
    ba = bytearray (img.tobytes ())
    gb = bytearray (gnd.tobytes ())
    if stamps:
        sw, sh = stamps[0].size
        sb = bytearray ().join (bytearray (im.tobytes ()) for im in stamps)
        sp = _p (sb)
        ns = len (stamps)
    else:
        sw = sh = ns = 0
        sb = bytearray (1)
        sp = _p (sb)
    jb = (ctypes.c_int32 * (len (jobs) * 5)) ()
    for i, job in enumerate (jobs):
        for k in range (5):
            jb[i * 5 + k] = int (job[k])
    rc = lib.ft_board (_p (ba), dw, dh, _p (gb), gw, gh, sp, sw, sh, ns, jb, len (jobs))
    if rc < 0:
        raise RuntimeError ("ft_board failed")
    img.frombytes (bytes (ba))
    return img

#================================================================================================================================#
#=> - End of file -
#================================================================================================================================#
