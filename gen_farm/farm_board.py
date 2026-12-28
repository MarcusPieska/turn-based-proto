#================================================================================================================================#
#=> - ctypes loader for the 12x12 farm board drawn by MapArt -
#================================================================================================================================#

import os
import subprocess
import sys

import ctypes
import numpy as np

sys.dont_write_bytecode = True

_LIB = None
BOARD_N = 12
CLIM_RGB = ((48, 128, 38), (90, 170, 50), (210, 200, 80), (210, 160, 70))
LAND_RGB = ((34, 112, 48), (50, 140, 78), (76, 48, 30))
TREE_RGB = (34, 139, 34)
RIV_RGB = (38, 102, 188)
NONE_RGB = (0, 0, 0)
OV_RGB = (72, 72, 72)

def _dir ():
    return os.path.dirname(os.path.abspath(__file__))

def _src ():
    return os.path.join(_dir(), "farm_board.cpp")

def _so ():
    return os.path.join(_dir(), "farm_board_c.so")

def map_dir ():
    return os.path.join(_dir(), "maps")

def _hill ():
    return os.path.join(_dir(), "..", "gen_hill")

def _ge ():
    return os.path.join(_dir(), "..", "game_engine_dev")

def _need ():
    so = _so()
    if not os.path.isfile(so):
        return True
    mt = os.path.getmtime(so)
    hill, ge, m8 = _hill(), _ge(), os.path.join(_dir(), "..", "exp_blend", "blend_mk8")
    paths = [
        _src(), os.path.join(hill, "map_art.h"), os.path.join(hill, "map_art_view.cpp"),
        os.path.join(ge, "art_noise", "art_noise.cpp"), os.path.join(ge, "map_loader", "map_loader.cpp"),
        os.path.join(m8, "mk8_tw_blend.cpp"), os.path.join(m8, "mk8_jw_blend.cpp")]
    return any(os.path.isfile(p) and os.path.getmtime(p) > mt for p in paths)

def _ensure ():
    so = _so()
    if not _need():
        return so
    hill, ge, m8 = _hill(), _ge(), os.path.join(_dir(), "..", "exp_blend", "blend_mk8")
    inc = "-I%s -I%s -I%s -I%s -I%s -I%s -I%s" % (
        hill, ge, os.path.join(ge, "art_noise"), os.path.join(ge, "map_loader"),
        os.path.join(ge, "adv_map_gen"), os.path.join(hill, "dia_blend"), m8)
    sdl = subprocess.check_output(["sdl2-config", "--cflags"], text=True).split()
    libs = subprocess.check_output(["sdl2-config", "--libs"], text=True).split()
    cmd = [
        "g++", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-std=c++17"] + sdl + inc.split() + [
        "-o", so, _src(), os.path.join(hill, "map_art_view.cpp"),
        os.path.join(ge, "art_noise", "art_noise.cpp"),
        os.path.join(ge, "map_loader", "map_loader.cpp"),
        os.path.join(ge, "map_loader", "map_terrain_data.cpp"),
        os.path.join(ge, "map_loader", "map_terrain_validate.cpp"),
        os.path.join(hill, "dia_blend", "dia_map.cpp"),
        os.path.join(hill, "dia_blend", "dia_grid.cpp"),
        os.path.join(hill, "dia_blend", "dia_corn.cpp"),
        os.path.join(hill, "dia_blend", "dia_pat.cpp"),
        os.path.join(hill, "dia_blend", "dia_dat15.cpp"),
        os.path.join(hill, "dia_blend", "dia_sisj.cpp"),
        os.path.join(hill, "dia_blend", "dia_rim.cpp"),
        os.path.join(m8, "mk8_tw_blend.cpp"), os.path.join(m8, "mk8_jw_blend.cpp")] + libs + [
        "-lSDL2_image", "-lpng", "-lz"]
    subprocess.check_call(cmd)
    return so

def load ():
    global _LIB
    if _LIB is not None:
        return _LIB
    lib = ctypes.CDLL(_ensure())
    u8 = ctypes.POINTER(ctypes.c_uint8)
    ci = ctypes.c_int
    cp = ctypes.c_char_p
    lib.fb_open.argtypes = [cp]
    lib.fb_open.restype = ci
    lib.fb_close.argtypes = []
    lib.fb_close.restype = None
    lib.fb_err.argtypes = []
    lib.fb_err.restype = cp
    lib.fb_maps.argtypes = [cp]
    lib.fb_maps.restype = ci
    lib.fb_span.argtypes = [ctypes.POINTER(ci), ctypes.POINTER(ci), ctypes.POINTER(ci), ctypes.POINTER(ci)]
    lib.fb_span.restype = None
    lib.fb_hit.argtypes = [ci, ci]
    lib.fb_hit.restype = ci
    lib.fb_draw.argtypes = [u8, ci, ci]
    lib.fb_draw.restype = None
    i16 = ctypes.POINTER(ctypes.c_int16)
    lib.fb_farms.argtypes = [u8, u8, ci, ci, i16, i16]
    lib.fb_farms.restype = None
    _LIB = lib
    return lib

def _ppm (path, rgb):
    n = rgb.shape[0]
    with open(path, "wb") as f:
        f.write(("P6\n%d %d\n255\n" % (n, rgb.shape[1])).encode("ascii"))
        f.write(np.ascontiguousarray(rgb, np.uint8).tobytes())

def write_maps (clim, land, tree, riv):
    n = clim.shape[0]
    os.makedirs(map_dir(), exist_ok=True)
    terr = np.zeros((n, n, 3), np.uint8)
    clm = np.zeros((n, n, 3), np.uint8)
    ov = np.zeros((n, n, 3), np.uint8)
    rv = np.zeros((n, n, 3), np.uint8)
    ov[:, :] = OV_RGB
    for r in range(n):
        for c in range(n):
            terr[r, c] = LAND_RGB[int(land[r, c]) % 3]
            clm[r, c] = CLIM_RGB[int(clim[r, c]) % 4]
            if int(tree[r, c]) and int(clim[r, c]) % 4 != 3:
                ov[r, c] = TREE_RGB
            if int(riv[r, c]):
                rv[r, c] = RIV_RGB
    root = map_dir()
    _ppm(os.path.join(root, "terrain.ppm"), terr)
    _ppm(os.path.join(root, "climate.ppm"), clm)
    _ppm(os.path.join(root, "overlay.ppm"), ov)
    _ppm(os.path.join(root, "rivers.ppm"), rv)
    return root

def open_maps (clim, land, tree, riv):
    root = write_maps(clim, land, tree, riv)
    lib = load()
    if not lib.fb_open(root.encode("utf-8")):
        raise RuntimeError(lib.fb_err().decode("utf-8", "replace"))
    return root

def set_maps (clim, land, tree, riv):
    root = write_maps(clim, land, tree, riv)
    lib = load()
    if not lib.fb_maps(root.encode("utf-8")):
        raise RuntimeError(lib.fb_err().decode("utf-8", "replace"))

def span ():
    w, h, x0, y0 = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    load().fb_span(ctypes.byref(w), ctypes.byref(h), ctypes.byref(x0), ctypes.byref(y0))
    return int(w.value), int(h.value), int(x0.value), int(y0.value)

def hit (x, y):
    return int(load().fb_hit(int(x), int(y)))

def farms (on, rgba, dx, dy):
    on = np.ascontiguousarray(on, np.uint8)
    rgba = np.ascontiguousarray(rgba, np.uint8)
    dx = np.ascontiguousarray(dx, np.int16)
    dy = np.ascontiguousarray(dy, np.int16)
    ch, cw = int(rgba.shape[1]), int(rgba.shape[2])
    load().fb_farms(
        on.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        rgba.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), cw, ch,
        dx.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
        dy.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)))

def draw ():
    w, h, _x0, _y0 = span()
    dst = np.zeros((h, w, 3), np.uint8)
    load().fb_draw(dst.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)), w, h)
    return dst

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
