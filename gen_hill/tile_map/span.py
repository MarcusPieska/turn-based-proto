#================================================================================================================================#
#=> - span-list draw ctypes -
#================================================================================================================================#

import ctypes

import numpy as np

from tile_map.lift import load as lift_load

#================================================================================================================================#
#=> - Lib -
#================================================================================================================================#

_READY = False

def lib ():
    global _READY
    so = lift_load()
    if _READY:
        return so
    u8 = ctypes.POINTER(ctypes.c_uint8)
    ip = ctypes.POINTER(ctypes.c_int)
    dp = ctypes.POINTER(ctypes.c_double)
    so.lf_span_bound.argtypes = [ctypes.c_int, ctypes.c_int]
    so.lf_span_bound.restype = ctypes.c_int
    so.lf_span_bytes.argtypes = [u8]
    so.lf_span_bytes.restype = ctypes.c_int
    so.lf_span_draw.argtypes = [
        u8, u8, u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, dp]
    so.lf_span_draw.restype = ctypes.c_int
    so.lf_span_cell.argtypes = [
        u8, ctypes.c_int, ctypes.c_int,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_double, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, u8, u8, ctypes.c_int, ip]
    so.lf_span_cell.restype = ctypes.c_int
    _READY = True
    return so

def bound (oh, tw):
    n = lib().lf_span_bound(int(oh), int(tw))
    if n < 0:
        raise RuntimeError("lf_span_bound")
    return int(n)

def nbytes (blob):
    b = np.ascontiguousarray(blob, dtype=np.uint8)
    n = lib().lf_span_bytes(b.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)))
    if n < 0:
        raise RuntimeError("lf_span_bytes")
    return int(n)

def cell (src, lift, light, intensity, ambient, keep, oh, head):
    so = lib()
    s = np.ascontiguousarray(src, dtype=np.uint8)
    cap = bound(oh, s.shape[1])
    shade = np.empty((int(oh), int(s.shape[1]), 4), dtype=np.uint8)
    blob = np.empty(cap, dtype=np.uint8)
    used = ctypes.c_int()
    u8 = ctypes.POINTER(ctypes.c_uint8)
    lx, ly, lz = float(light[0]), float(light[1]), float(light[2])
    rc = so.lf_span_cell(
        s.ctypes.data_as(u8), int(s.shape[1]), int(s.shape[0]),
        float(lift), lx, ly, lz, float(intensity), float(ambient), int(keep),
        int(oh), int(head), shade.ctypes.data_as(u8), blob.ctypes.data_as(u8), int(cap),
        ctypes.byref(used))
    if rc != 0:
        raise RuntimeError("lf_span_cell %d" % rc)
    n = int(used.value)
    return shade, np.ascontiguousarray(blob[:n]), n

def draw (blob, canvas, tex, r, c, head):
    b = np.ascontiguousarray(blob, dtype=np.uint8)
    dst = np.ascontiguousarray(canvas, dtype=np.uint8)
    t = np.ascontiguousarray(tex, dtype=np.uint8)
    sec = ctypes.c_double()
    u8 = ctypes.POINTER(ctypes.c_uint8)
    rc = lib().lf_span_draw(
        b.ctypes.data_as(u8), dst.ctypes.data_as(u8), t.ctypes.data_as(u8),
        int(t.shape[1]), int(t.shape[0]), int(r), int(c), int(head), ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("lf_span_draw %d" % rc)
    return float(sec.value)

#================================================================================================================================#
