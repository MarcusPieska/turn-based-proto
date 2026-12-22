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
    lib.lf_tone.argtypes = [ip, ip, ip, ip, ip]
    lib.lf_tone.restype = ctypes.c_int
    lib.lf_face.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.lf_face.restype = ctypes.c_int
    lib.lf_margin.argtypes = [ctypes.c_double]
    lib.lf_margin.restype = ctypes.c_int
    lib.lf_span.argtypes = [u8, u8, ctypes.c_int, ctypes.c_double, ctypes.c_double, dp, dp, dp]
    lib.lf_span.restype = ctypes.c_int
    lib.lf_bands.argtypes = [ctypes.c_double, ctypes.c_double]
    lib.lf_bands.restype = ctypes.c_int
    lib.lf_scale.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_int, dp]
    lib.lf_scale.restype = ctypes.c_int
    lib.lf_add.argtypes = [
        u8, u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        u8, ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_int,
        u8, u8, u8, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, dp]
    lib.lf_add.restype = ctypes.c_int
    lib.lf_max.argtypes = lib.lf_add.argtypes
    lib.lf_max.restype = ctypes.c_int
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

def bands (hill, surf):
    lib = load()
    rc = lib.lf_bands(float(hill), float(surf))
    if rc != 0:
        raise RuntimeError("lf_bands %d" % rc)

def scale (h_lift, m_lift, mode):
    lib = load()
    out = ctypes.c_double()
    rc = lib.lf_scale(float(h_lift), float(m_lift), int(mode), ctypes.byref(out))
    if rc != 0:
        raise RuntimeError("lf_scale %d" % rc)
    return float(out.value)

def tune (pairs):
    lib = load()
    hill = 0.0
    add = 0.0
    mx = 0.0
    u8 = ctypes.POINTER(ctypes.c_uint8)
    for himg, h_lift, mimg, m_lift in pairs:
        h = np.ascontiguousarray(himg, dtype=np.uint8)
        t = np.ascontiguousarray(mimg, dtype=np.uint8)
        if h.shape != t.shape:
            raise RuntimeError("hill and mountain sheets differ")
        n = int(h.shape[0] * h.shape[1])
        hp, ap, mp = ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
        rc = lib.lf_span(
            h.ctypes.data_as(u8), t.ctypes.data_as(u8), n, float(h_lift), float(m_lift),
            ctypes.byref(hp), ctypes.byref(ap), ctypes.byref(mp))
        if rc != 0:
            raise RuntimeError("lf_span %d" % rc)
        if float(hp.value) > hill:
            hill = float(hp.value)
        if float(ap.value) > add:
            add = float(ap.value)
        if float(mp.value) > mx:
            mx = float(mp.value)
    rc = lib.lf_bands(hill, add)
    if rc != 0:
        raise RuntimeError("lf_bands %d" % rc)
    return hill, add, mx

def margin (px):
    lib = load()
    rc = lib.lf_margin(float(px))
    if rc != 0:
        raise RuntimeError("lf_margin %d" % rc)

def face (r, g, b):
    lib = load()
    rc = lib.lf_face(int(r), int(g), int(b))
    if rc != 0:
        raise RuntimeError("lf_face %d" % rc)

def tone ():
    lib = load()
    face_h, snow_h = ctypes.c_int(), ctypes.c_int()
    r, g, b = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    rc = lib.lf_tone(
        ctypes.byref(face_h), ctypes.byref(snow_h), ctypes.byref(r), ctypes.byref(g), ctypes.byref(b))
    if rc != 0:
        raise RuntimeError("lf_tone %d" % rc)
    return int(face_h.value), int(snow_h.value), (int(r.value), int(g.value), int(b.value))

def head (ch, lift):
    lib = load()
    oh, hd = ctypes.c_int(), ctypes.c_int()
    rc = lib.lf_head(int(ch), float(lift), ctypes.byref(oh), ctypes.byref(hd))
    if rc != 0:
        raise RuntimeError("lf_head %d" % rc)
    return int(oh.value), int(hd.value)

def pair (
        hill, mtn, r, c, tex, h_lift, m_lift, mode, lo, hi, light, intensity, ambient, keep,
        shade, proj, border, rgb, head_px):
    lib = load()
    h = np.ascontiguousarray(hill, dtype=np.uint8)
    m = np.ascontiguousarray(mtn, dtype=np.uint8)
    t = np.ascontiguousarray(tex, dtype=np.uint8)
    sh = np.ascontiguousarray(shade, dtype=np.uint8)
    pr = np.ascontiguousarray(proj, dtype=np.uint8)
    bd = np.ascontiguousarray(border, dtype=np.uint8)
    sec = ctypes.c_double()
    u8 = ctypes.POINTER(ctypes.c_uint8)
    lx, ly, lz = float(light[0]), float(light[1]), float(light[2])
    fn = lib.lf_add if int(mode) == 0 else lib.lf_max
    rc = fn(
        h.ctypes.data_as(u8), m.ctypes.data_as(u8),
        int(h.shape[1]), int(h.shape[0]), int(r), int(c),
        t.ctypes.data_as(u8), int(t.shape[1]), int(t.shape[0]),
        float(h_lift), float(m_lift), float(lo), float(hi),
        lx, ly, lz, float(intensity), float(ambient), int(keep),
        sh.ctypes.data_as(u8), pr.ctypes.data_as(u8), bd.ctypes.data_as(u8),
        int(rgb[0]), int(rgb[1]), int(rgb[2]), int(sh.shape[0]), int(head_px),
        ctypes.byref(sec))
    if rc != 0:
        raise RuntimeError("lf_pair %d" % rc)
    return float(sec.value)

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
