#================================================================================================================================#
#=> - ctypes loader for sprite_sheet/sprite_c.so -
#================================================================================================================================#

import ctypes
import os
import subprocess

import numpy as np

from header import ROOT

_LIB = None

#================================================================================================================================#
#=> - Build / load -
#================================================================================================================================#

def _src_path ():
    return os.path.join(ROOT, "sprite_sheet", "sprite_c.c")

def _so_path ():
    return os.path.join(ROOT, "sprite_sheet", "sprite_kern.so")

def _compile ():
    so = _so_path()
    subprocess.check_call(["gcc", "-shared", "-fPIC", "-O2", "-o", so, _src_path(), "-lm"])
    return so

def _ensure ():
    so = _so_path()
    src = _src_path()
    if os.path.isfile(so) and os.path.getmtime(so) >= os.path.getmtime(src):
        return so
    return _compile()

def get_lib ():
    global _LIB
    if _LIB is not None:
        return _LIB
    try:
        so = _ensure()
        lib = ctypes.CDLL(so)
    except Exception:
        return None
    c_d = ctypes.POINTER(ctypes.c_double)
    c_u8 = ctypes.POINTER(ctypes.c_uint8)
    lib.sp_foot_shadow.argtypes = [
        c_d, c_u8, ctypes.c_int, ctypes.c_int,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int, c_d]
    lib.sp_foot_shadow.restype = None
    lib.sp_face_lit.argtypes = [
        c_d, c_u8, ctypes.c_int, ctypes.c_int,
        ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double,
        ctypes.c_double, ctypes.c_double, c_d]
    lib.sp_face_lit.restype = None
    lib.sp_tex_foot.argtypes = [
        ctypes.c_int, ctypes.c_int, c_u8, ctypes.c_int, ctypes.c_int,
        c_d, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, c_u8]
    lib.sp_tex_foot.restype = None
    lib.sp_gray_foot.argtypes = [c_d, c_u8, ctypes.c_int, ctypes.c_int, c_u8]
    lib.sp_gray_foot.restype = None
    lib.sp_scalar_foot.argtypes = [
        c_d, c_u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_u8]
    lib.sp_scalar_foot.restype = None
    lib.sp_lift_paint.argtypes = [
        c_d, c_u8, ctypes.c_int, ctypes.c_int, c_u8,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_double,
        ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8,
        c_u8, c_d, c_u8]
    lib.sp_lift_paint.restype = None
    lib.sp_rim_support.argtypes = [
        c_d, c_u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        c_d, c_u8, c_u8]
    lib.sp_rim_support.restype = None
    lib.sp_extend_rgba.argtypes = [
        c_u8, c_u8, c_u8, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_u8]
    lib.sp_extend_rgba.restype = None
    lib.sp_borrow_support.argtypes = [
        c_d, ctypes.c_int, ctypes.c_int, c_u8, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, c_d, c_u8, c_u8]
    lib.sp_borrow_support.restype = None
    lib.sp_stamp_height.argtypes = [
        c_d, c_u8, ctypes.c_int, ctypes.c_int, c_d, c_u8, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int]
    lib.sp_stamp_height.restype = None
    _LIB = lib
    return _LIB

def _f64 (a):
    return np.ascontiguousarray(a, dtype=np.float64)

def _u8 (a):
    return np.ascontiguousarray(a, dtype=np.uint8)

def _pd (a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))

def _pu (a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8))

#================================================================================================================================#
#=> - Wrappers -
#================================================================================================================================#

def foot_shadow (height, mask, dx, dy, dz, steps):
    lib = get_lib()
    th, tw = height.shape
    out = np.zeros((th, tw), dtype=np.float64)
    if lib is None:
        return None
    lib.sp_foot_shadow(
        _pd(_f64(height)), _pu(_u8(mask)), th, tw,
        float(dx), float(dy), float(dz), int(steps), _pd(out))
    return out

def face_lit (height, mask, lift_px, lx, ly, lz, intensity, ambient):
    lib = get_lib()
    th, tw = height.shape
    out = np.zeros((th, tw), dtype=np.float64)
    if lib is None:
        return None
    lib.sp_face_lit(
        _pd(_f64(height)), _pu(_u8(mask)), th, tw,
        float(lift_px), float(lx), float(ly), float(lz),
        float(intensity), float(ambient), _pd(out))
    return out

def tex_foot (th, tw, tex_rgb, foot_shade, tile_uv, cell_r=0, cell_c=0, dx=50, dy=25,
              uv_pad=0, uv_w=0, uv_h=0):
    lib = get_lib()
    if lib is None:
        return None
    tex = _u8(tex_rgb)
    if tex.ndim == 2:
        tex = np.stack([tex] * 3, axis=-1)
    tex = np.ascontiguousarray(tex[:, :, :3], dtype=np.uint8)
    out = np.empty((th, tw, 4), dtype=np.uint8)
    sh = None if foot_shade is None else _f64(foot_shade)
    uw = int(uv_w) if int(uv_w) > 0 else int(tw)
    uh = int(uv_h) if int(uv_h) > 0 else int(th)
    lib.sp_tex_foot(
        int(th), int(tw), _pu(tex), int(tex.shape[0]), int(tex.shape[1]),
        ctypes.POINTER(ctypes.c_double)() if sh is None else _pd(sh),
        1 if tile_uv else 0, int(cell_r), int(cell_c), int(dx), int(dy),
        int(uv_pad), uw, uh, _pu(out))
    return out

def gray_foot (height, mask):
    lib = get_lib()
    if lib is None:
        return None
    th, tw = height.shape
    out = np.empty((th, tw, 4), dtype=np.uint8)
    lib.sp_gray_foot(_pd(_f64(height)), _pu(_u8(mask)), th, tw, _pu(out))
    return out

def scalar_foot (val, mask, invert=False):
    lib = get_lib()
    if lib is None:
        return None
    th, tw = val.shape
    out = np.empty((th, tw, 4), dtype=np.uint8)
    lib.sp_scalar_foot(
        _pd(_f64(val)), _pu(_u8(mask)), th, tw, 1 if invert else 0, _pu(out))
    return out

def lift_paint (height, mask, shade_foot, layout, lift_px, magenta=(255, 0, 255)):
    lib = get_lib()
    if lib is None:
        return None
    th, tw = height.shape
    cw, ch, pad = layout.m_cw, layout.m_ch, layout.m_pad
    rgba = np.empty((ch, cw, 4), dtype=np.uint8)
    foot_h = np.zeros((ch, cw), dtype=np.float64)
    foot_m = np.zeros((ch, cw), dtype=np.uint8)
    sh = _u8(shade_foot)
    lib.sp_lift_paint(
        _pd(_f64(height)), _pu(_u8(mask)), th, tw, _pu(sh),
        int(cw), int(ch), int(pad), float(lift_px),
        int(magenta[0]), int(magenta[1]), int(magenta[2]),
        _pu(rgba), _pd(foot_h), _pu(foot_m))
    return rgba, foot_h, foot_m

def rim_support (height, mask, steps_out=2, keep_steps=1):
    lib = get_lib()
    th, tw = height.shape
    out_h = np.empty((th, tw), dtype=np.float64)
    out_m2 = np.empty((th, tw), dtype=np.uint8)
    out_keep = np.empty((th, tw), dtype=np.uint8)
    if lib is None:
        return None
    lib.sp_rim_support(
        _pd(_f64(height)), _pu(_u8(mask)), int(th), int(tw),
        int(steps_out), int(keep_steps),
        _pd(out_h), _pu(out_m2), _pu(out_keep))
    return out_h, out_m2, out_keep

def extend_rgba (shade_foot, src_mask, dst_mask, passes=4):
    lib = get_lib()
    if lib is None:
        return None
    th, tw = dst_mask.shape
    out = np.empty((th, tw, 4), dtype=np.uint8)
    lib.sp_extend_rgba(
        _pu(_u8(shade_foot)), _pu(_u8(src_mask)), _pu(_u8(dst_mask)),
        int(th), int(tw), int(passes), _pu(out))
    return out

def borrow_support (tiles9, tile_h, tile_w, base_mask, pad, cell_r, cell_c, dx, dy,
                    steps_out=4, keep_steps=1):
    lib = get_lib()
    if lib is None:
        return None
    th, tw = base_mask.shape
    out_h = np.empty((th, tw), dtype=np.float64)
    out_m2 = np.empty((th, tw), dtype=np.uint8)
    out_keep = np.empty((th, tw), dtype=np.uint8)
    packed = np.ascontiguousarray(tiles9, dtype=np.float64)
    lib.sp_borrow_support(
        _pd(packed), int(tile_h), int(tile_w), _pu(_u8(base_mask)),
        int(th), int(tw), int(pad), int(cell_r), int(cell_c), int(dx), int(dy),
        int(steps_out), int(keep_steps),
        _pd(out_h), _pu(out_m2), _pu(out_keep))
    return out_h, out_m2, out_keep

def stamp_height (src_h, src_m, dst_h, dst_m, ox, oy):
    lib = get_lib()
    if lib is None:
        return False
    sh, sw = src_h.shape
    dh, dw = dst_h.shape
    lib.sp_stamp_height(
        _pd(_f64(src_h)), _pu(_u8(src_m)), int(sh), int(sw),
        _pd(_f64(dst_h)), _pu(_u8(dst_m)), int(dh), int(dw), int(ox), int(oy))
    return True

#================================================================================================================================#
