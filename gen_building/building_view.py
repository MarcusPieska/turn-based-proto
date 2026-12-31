#================================================================================================================================#
#=> - Building tool: wall and roof style panes, house layout, and city placement -
#================================================================================================================================#

import os
import sys
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import numpy as np
from PIL import Image, ImageTk

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "style"))
import common as cm
import wall as wall_mod
import roof as roof_mod
import pick as pk
import city as city_mod

WIN_W = 1480
WIN_H = 960
ZOOM_DEF = 300
HOU_EXT = ".housecfg"
TILE_W = 100
TILE_H = 50
LEN_DEF = 56
WID_DEF = 40
LEN_MIN = 4
WID_MIN = 4
FLR_DEF = 2
LFT_DEF = 14
LFT_MIN = 2
OVH_DEF = 4
SLT_DEF = 1
HOU_PAD = 18
AMB = 0.40
LIT = (0.62, 0.28, 0.73)
BR_DEF = 1
SF_DEF = 2
SM_DEF = 40
CAN_SM_W = 280
CAN_SM_H = 240
TILE_RGB = (210, 220, 160)
G3_PATH = "/home/w/Projects/img-content/texture-grassland3/colors-grassland3_palette_texture_blurred.png"
CUR_FLR = wall_mod.CUR_FLR
CUR_FAC = "(Facade tab)"
CUR_ROOF = "(Roof tab)"
STY_CE = "Rural Central European"
STY_SA = "Rural Celtic Stone Age"
HOU_STY = (STY_CE, STY_SA)
RND_DEF = 80
SEG_N = 6
RKF_TXT = ("Roof cone", "Roof A-frame")
BG_RGB = cm.BG_RGB
CHM_DEF = 4
CHM_MIN = 2
CHM_MAX = 8
CHM_DK = (24, 24, 26)
SLT_TXT = ("Slant N/S", "Slant E/W")
ROT_TXT = ("Rotate 0", "Rotate 90", "Rotate 180", "Rotate 270")

def iso_xy (x, y, z):
    return float(x) - float(y), (float(x) + float(y)) * 0.5 - float(z)

def nrm_of (a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = (nx * nx + ny * ny + nz * nz) ** 0.5
    if ln < 1e-8:
        return (0.0, 0.0, 1.0)
    return (nx / ln, ny / ln, nz / ln)

def shade_of (n, rf=0):
    ny = -n[1] if rf else n[1]
    nd = n[0] * LIT[0] + ny * LIT[1] + n[2] * LIT[2]
    return AMB + (1.0 - AMB) * max(0.0, nd)

def front_ok (n):
    return n[0] + n[1] + n[2] > 1e-6

def depth_of (p):
    return float(p[0]) + float(p[1]) + float(p[2])

def rot_xy (x, y, cx, cy, k):
    dx, dy = float(x) - float(cx), float(y) - float(cy)
    k = int(k) % 4
    if k == 1:
        return float(cx) - dy, float(cy) + dx
    if k == 2:
        return float(cx) - dx, float(cy) - dy
    if k == 3:
        return float(cx) + dy, float(cy) - dx
    return float(x), float(y)

def rot_xyz (xyz, cx, cy, k):
    out = []
    for x, y, z in xyz:
        rx, ry = rot_xy(x, y, cx, cy, k)
        out.append((rx, ry, z))
    return tuple(out)

def bary (px, py, a, b, c):
    v0x, v0y = c[0] - a[0], c[1] - a[1]
    v1x, v1y = b[0] - a[0], b[1] - a[1]
    v2x, v2y = px - a[0], py - a[1]
    den = v0x * v1y - v1x * v0y
    if abs(den) < 1e-8:
        return None
    u = (v2x * v1y - v1x * v2y) / den
    v = (v0x * v2y - v2x * v0y) / den
    w = 1.0 - u - v
    if w < -1e-4 or v < -1e-4 or u < -1e-4:
        return None
    return w, v, u

def fill_tri (img, zbuf, fbuf, fid, p0, p1, p2, uv0, uv1, uv2, d0, d1, d2, samp, sh):
    xs = (p0[0], p1[0], p2[0])
    ys = (p0[1], p1[1], p2[1])
    x0, x1 = int(np.floor(min(xs))), int(np.ceil(max(xs)))
    y0, y1 = int(np.floor(min(ys))), int(np.ceil(max(ys)))
    h, w = img.shape[:2]
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            bw = bary(x + 0.5, y + 0.5, p0, p1, p2)
            if bw is None:
                continue
            dep = bw[0] * d0 + bw[1] * d1 + bw[2] * d2
            if dep < zbuf[y, x]:
                continue
            zbuf[y, x] = dep
            fbuf[y, x] = fid
            u = bw[0] * uv0[0] + bw[1] * uv1[0] + bw[2] * uv2[0]
            v = bw[0] * uv0[1] + bw[1] * uv1[1] + bw[2] * uv2[1]
            img[y, x] = samp(u, v, sh)

def fill_quad (img, zbuf, fbuf, fid, pts, uvs, deps, samp, sh):
    fill_tri(img, zbuf, fbuf, fid, pts[0], pts[1], pts[2], uvs[0], uvs[1], uvs[2], deps[0], deps[1], deps[2], samp, sh)
    fill_tri(img, zbuf, fbuf, fid, pts[0], pts[2], pts[3], uvs[0], uvs[2], uvs[3], deps[0], deps[2], deps[3], samp, sh)

def in_diam (x, y, cx, cy):
    return (abs(x - cx) / float(TILE_W * 0.5)) + (abs(y - cy) / float(TILE_H * 0.5)) <= 1.0

def draw_diam (img, cx, cy, rgb):
    h, w = img.shape[:2]
    x0, x1 = int(np.floor(cx - TILE_W * 0.5)) - 1, int(np.ceil(cx + TILE_W * 0.5)) + 1
    y0, y1 = int(np.floor(cy - TILE_H * 0.5)) - 1, int(np.ceil(cy + TILE_H * 0.5)) + 1
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            if not in_diam(x + 0.5, y + 0.5, cx, cy):
                continue
            edge = False
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if yy < 0 or xx < 0 or yy >= h or xx >= w or (not in_diam(xx + 0.5, yy + 0.5, cx, cy)):
                    edge = True
                    break
            if edge:
                img[y, x] = rgb

def face_pts (xyz, ox, oy):
    out = []
    for x, y, z in xyz:
        sx, sy = iso_xy(x, y, z)
        out.append((sx + ox, sy + oy))
    return out

def chm_dim (sz):
    w = float(cm.clampi(sz, CHM_MIN, CHM_MAX))
    return w, w + 1.0, max(1.0, w * 0.5)

def hou_box (ln, wd, ht, ov, rh, chm=0, sz=CHM_DEF, rot=0):
    xs = (-ov, ln + ov)
    ys = (-ov, wd + ov)
    zs = (0.0, ht + rh + (chm_dim(sz)[1] if chm else 0.0))
    cx, cy = ln * 0.5, wd * 0.5
    pts = []
    for x in xs:
        for y in ys:
            for z in zs:
                rx, ry = rot_xy(x, y, cx, cy, rot)
                pts.append(iso_xy(rx, ry, z))
    minx = min(p[0] for p in pts) - TILE_W * 0.5
    maxx = max(p[0] for p in pts) + TILE_W * 0.5
    miny = min(p[1] for p in pts) - TILE_H * 0.5
    maxy = max(p[1] for p in pts) + TILE_H * 0.5
    return minx, maxx, miny, maxy

def chm_box (ln, wd, ht, rh, ew, sz=CHM_DEF):
    w, h, _hole = chm_dim(sz)
    if ew:
        cx, cy = ln * 0.5, wd * 0.68
    else:
        cx, cy = ln * 0.68, wd * 0.5
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - w * 0.5, cy + w * 0.5
    z0, z1 = ht + rh - 1.0, ht + rh + h
    return x0, x1, y0, y1, z0, z1

def chm_faces (ln, wd, ht, rh, ew, fl, sz=CHM_DEF):
    w, h, _hole = chm_dim(sz)
    x0, x1, y0, y1, z0, z1 = chm_box(ln, wd, ht, rh, ew, sz)
    south = ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
    east = ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
    west = ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
    north = ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
    top = ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    su = ((0.0, z1), (w, z1), (w, z0), (0.0, z0))
    tu = ((0.0, 0.0), (w, 0.0), (w, w), (0.0, w))
    fi = max(0, int(fl) - 1)
    return [
        (west, su, 2, fi, w), (north, su, 2, fi, w), (south, su, 2, fi, w),
        (east, su, 2, fi, w), (top, tu, 3, fi, w)]

def hou_faces (ln, wd, ht, ov, rh, sl, fl, lf, ew=0, chm=0, sz=CHM_DEF):
    faces = []
    for i in range(int(fl)):
        z0, z1 = float(i * lf), float((i + 1) * lf)
        south = ((0.0, 0.0, z0), (ln, 0.0, z0), (ln, 0.0, z1), (0.0, 0.0, z1))
        east = ((ln, 0.0, z0), (ln, wd, z0), (ln, wd, z1), (ln, 0.0, z1))
        west = ((0.0, wd, z0), (0.0, 0.0, z0), (0.0, 0.0, z1), (0.0, wd, z1))
        north = ((ln, wd, z0), (0.0, wd, z0), (0.0, wd, z1), (ln, wd, z1))
        su = ((0.0, z1), (ln, z1), (ln, z0), (0.0, z0))
        eu = ((0.0, z1), (wd, z1), (wd, z0), (0.0, z0))
        faces += [(west, eu, 0, i, wd), (north, su, 0, i, ln), (south, su, 0, i, ln), (east, eu, 0, i, wd)]
    if sl <= 0:
        top = ((-ov, -ov, ht), (ln + ov, -ov, ht), (ln + ov, wd + ov, ht), (-ov, wd + ov, ht))
        tu = ((-ov, -ov), (ln + ov, -ov), (ln + ov, wd + ov), (-ov, wd + ov))
        faces.append((top, tu, 1, 0, ln))
        if chm:
            faces += chm_faces(ln, wd, ht, 0.0, ew, fl, sz)
        return faces
    rz = ht + rh
    topf = max(0, int(fl) - 1)
    if ew:
        mid = ln * 0.5
        wroof = ((-ov, -ov, ht), (mid, -ov, rz), (mid, wd + ov, rz), (-ov, wd + ov, ht))
        eroof = ((ln + ov, wd + ov, ht), (mid, wd + ov, rz), (mid, -ov, rz), (ln + ov, -ov, ht))
        wu = ((-ov, 0.0), (-ov, rh + ov), (wd + ov, rh + ov), (wd + ov, 0.0))
        euu = ((wd + ov, 0.0), (wd + ov, rh + ov), (-ov, rh + ov), (-ov, 0.0))
        sgab = ((0.0, 0.0, ht), (ln, 0.0, ht), (mid, 0.0, rz))
        ngab = ((ln, wd, ht), (0.0, wd, ht), (mid, wd, rz))
        sgu = ((0.0, ht), (ln, ht), (mid, rz))
        ngu = ((ln, ht), (0.0, ht), (mid, rz))
        faces += [(wroof, wu, 1, 0, wd), (eroof, euu, 1, 0, wd), (sgab, sgu, 0, topf, ln), (ngab, ngu, 0, topf, ln)]
    else:
        mid = wd * 0.5
        sroof = ((-ov, -ov, ht), (ln + ov, -ov, ht), (ln + ov, mid, rz), (-ov, mid, rz))
        nroof = ((ln + ov, wd + ov, ht), (-ov, wd + ov, ht), (-ov, mid, rz), (ln + ov, mid, rz))
        ru = ((-ov, 0.0), (ln + ov, 0.0), (ln + ov, rh + ov), (-ov, rh + ov))
        nu = ((ln + ov, 0.0), (-ov, 0.0), (-ov, rh + ov), (ln + ov, rh + ov))
        egab = ((ln, 0.0, ht), (ln, wd, ht), (ln, mid, rz))
        wgab = ((0.0, wd, ht), (0.0, 0.0, ht), (0.0, mid, rz))
        egu = ((0.0, ht), (wd, ht), (mid, rz))
        wgu = ((wd, ht), (0.0, ht), (mid, rz))
        faces += [(nroof, nu, 1, 0, ln), (sroof, ru, 1, 0, ln), (wgab, wgu, 0, topf, wd), (egab, egu, 0, topf, wd)]
    if chm:
        faces += chm_faces(ln, wd, ht, rh, ew, fl, sz)
    return faces

def rnd_rad (ln, wd, rnd):
    return (float(cm.clampi(rnd, 0, 100)) / 100.0) * 0.5 * min(float(ln), float(wd))

def sa_rise (ln, wd):
    return 0.5 * min(float(ln), float(wd))

def rnd_ring (x0, y0, x1, y1, rad, nseg):
    rad = max(0.0, min(float(rad), 0.5 * min(x1 - x0, y1 - y0)))
    pts = []
    def arc (cx, cy, a0, a1):
        for i in range(nseg + 1):
            t = a0 + (a1 - a0) * float(i) / float(nseg)
            pts.append((cx + rad * np.cos(t), cy + rad * np.sin(t)))
    if rad <= 1.0e-6:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    pts.append((x0 + rad, y0))
    pts.append((x1 - rad, y0))
    arc(x1 - rad, y0 + rad, -0.5 * np.pi, 0.0)
    pts.append((x1, y1 - rad))
    arc(x1 - rad, y1 - rad, 0.0, 0.5 * np.pi)
    pts.append((x0 + rad, y1))
    arc(x0 + rad, y1 - rad, 0.5 * np.pi, np.pi)
    pts.append((x0, y0 + rad))
    arc(x0 + rad, y0 + rad, np.pi, 1.5 * np.pi)
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) > 1.0e-6:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1]) <= 1.0e-6:
        out.pop()
    return out

def ridge_pt (x, y, ln, wd, ov, ht, rh):
    x0, x1, y0, y1 = -ov, ln + ov, -ov, wd + ov
    if (x1 - x0) >= (y1 - y0):
        half = 0.5 * (y1 - y0)
        rx = min(max(x, x0 + half), x1 - half)
        return (rx, 0.5 * (y0 + y1), ht + rh)
    half = 0.5 * (x1 - x0)
    ry = min(max(y, y0 + half), y1 - half)
    return (0.5 * (x0 + x1), ry, ht + rh)

def hip_z (x, y, ln, wd, ov, ht, rh):
    rp = ridge_pt(x, y, ln, wd, ov, ht, rh)
    half = 0.5 * min(ln + 2.0 * ov, wd + 2.0 * ov)
    dist = ((x - rp[0]) ** 2 + (y - rp[1]) ** 2) ** 0.5
    t = 0.0 if half <= 1.0e-6 else min(1.0, dist / half)
    return ht + rh * (1.0 - t)

def wall_quad (p0, p1, z0, z1, kind, fi, span):
    xyz = ((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1))
    uvs = ((0.0, z1), (span, z1), (span, z0), (0.0, z0))
    return (xyz, uvs, kind, fi, span)

def cel_walls (ln, wd, ht, fl, lf, rnd):
    faces = []
    rad = rnd_rad(ln, wd, rnd)
    ring = rnd_ring(0.0, 0.0, ln, wd, rad, SEG_N)
    n = len(ring)
    for i in range(int(fl)):
        z0, z1 = float(i * lf), float((i + 1) * lf)
        for k in range(n):
            p0, p1 = ring[k], ring[(k + 1) % n]
            span = ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5
            if span < 1.0e-4:
                continue
            straight = rad <= 1.0e-6 or span > 1.25
            faces.append(wall_quad(p0, p1, z0, z1, 0 if straight else 4, i, span if straight else max(span, 1.0)))
    return faces

def cel_roof (ln, wd, ht, ov, rh, rnd):
    faces = []
    rad = rnd_rad(ln, wd, rnd) + float(ov)
    eave = rnd_ring(-ov, -ov, ln + ov, wd + ov, rad, SEG_N)
    n = len(eave)
    for k in range(n):
        a, b = eave[k], eave[(k + 1) % n]
        ra = ridge_pt(a[0], a[1], ln, wd, ov, ht, rh)
        rb = ridge_pt(b[0], b[1], ln, wd, ov, ht, rh)
        za, zb = ht, ht
        if abs(ra[0] - rb[0]) + abs(ra[1] - rb[1]) <= 1.0e-6:
            xyz = ((a[0], a[1], za), (b[0], b[1], zb), (ra[0], ra[1], ra[2]))
            uvs = ((a[0], a[1]), (b[0], b[1]), (ra[0], ra[1]))
            faces.append((xyz, uvs, 1, 0, ln))
        else:
            xyz = ((a[0], a[1], za), (b[0], b[1], zb), (rb[0], rb[1], rb[2]), (ra[0], ra[1], ra[2]))
            uvs = ((a[0], a[1]), (b[0], b[1]), (rb[0], rb[1]), (ra[0], ra[1]))
            faces.append((xyz, uvs, 1, 0, ln))
    return faces

def sa_nchm (ln, wd):
    lo, sh = max(float(ln), float(wd)), max(1.0e-6, min(float(ln), float(wd)))
    return max(1, int(round(lo / sh - 2.0)))

def sa_chm_xy (ln, wd, i, n):
    t = float(i + 1) / float(n + 1)
    if float(ln) >= float(wd):
        return t * float(ln), float(wd) * 0.5
    return float(ln) * 0.5, t * float(wd)

def cel_chm (ln, wd, ov, ht, rh, fl, sz, cx, cy, afr=0):
    w, h, _hole = chm_dim(sz)
    z0 = (ht + rh - 1.0) if afr else (hip_z(cx, cy, ln, wd, ov, ht, rh) - 1.0)
    z1 = z0 + h + 1.0
    x0, x1 = cx - w * 0.5, cx + w * 0.5
    y0, y1 = cy - w * 0.5, cy + w * 0.5
    south = ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
    east = ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
    west = ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
    north = ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
    top = ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    su = ((0.0, z1), (w, z1), (w, z0), (0.0, z0))
    tu = ((0.0, 0.0), (w, 0.0), (w, w), (0.0, w))
    fi = max(0, int(fl) - 1)
    return [
        (west, su, 2, fi, w), (north, su, 2, fi, w), (south, su, 2, fi, w),
        (east, su, 2, fi, w), (top, tu, 3, fi, w)]

def cel_chms (ln, wd, ov, ht, rh, fl, sz, afr=0):
    faces = []
    n = sa_nchm(ln, wd)
    for i in range(n):
        cx, cy = sa_chm_xy(ln, wd, i, n)
        faces += cel_chm(ln, wd, ov, ht, rh, fl, sz, cx, cy, afr)
    return faces

def cel_faces (ln, wd, ht, ov, rh, fl, lf, rnd, afr, chm, sz):
    afr = 1 if afr and int(rnd) <= 0 else 0
    if afr:
        ew = 0 if ln >= wd else 1
        faces = hou_faces(ln, wd, ht, ov, rh, 1, fl, lf, ew, 0, sz)
    else:
        faces = cel_walls(ln, wd, ht, fl, lf, rnd)
        faces += cel_roof(ln, wd, ht, ov, rh, rnd)
    if chm:
        faces += cel_chms(ln, wd, ov, ht, rh, fl, sz, afr)
    return faces

def paint_face (img, zbuf, fbuf, fid, xyz, uvs, ox, oy, samp, rf=0):
    n = nrm_of(xyz[0], xyz[1], xyz[2])
    if not front_ok(n):
        return
    sh = shade_of(n, rf)
    pts = face_pts(xyz, ox, oy)
    deps = [depth_of(p) for p in xyz]
    if len(xyz) == 3:
        fill_tri(img, zbuf, fbuf, fid, pts[0], pts[1], pts[2], uvs[0], uvs[1], uvs[2], deps[0], deps[1], deps[2], samp, sh)
        return
    fill_quad(img, zbuf, fbuf, fid, pts, uvs, deps, samp, sh)

def bake_wall (look, span, ht):
    w, h = max(8, int(round(span))), max(8, int(round(ht)))
    img = np.zeros((h, w, 3), np.uint8)
    for y in range(h):
        for x in range(w):
            img[y, x] = wall_mod.wall_col(look, float(x) + 0.5, float(y) + 0.5, float(span), 1.0, float(ht))
    return img

def blank_chm (tex):
    return {
        "tex": tex, "scl": cm.SCL_DEF, "rgb": cm.CAT_DEF["Brick"], "cat": "Brick",
        "lft": cm.LFT_DEF, "ctr": cm.CTR_DEF}

def chm_of (sty, tex_map):
    tex = cm.load_rgb(tex_map.get(sty["tex"], ""))
    tone = cm.tone_of(tex, sty.get("lft", cm.LFT_DEF), sty.get("ctr", cm.CTR_DEF))
    return {"tone": tone, "rgb": sty["rgb"], "scl": sty["scl"], "tex": tex}

def in_hole (u, v, sz=CHM_DEF):
    w, _h, hole = chm_dim(sz)
    m = (w - hole) * 0.5
    return m <= u < w - m and m <= v < w - m

def chm_samp (look, top=0, sz=CHM_DEF):
    def samp (u, v, sh):
        if top and in_hole(u, v, sz):
            return CHM_DK
        return cm.tint_at(look["tone"], u, v, look["scl"], look["rgb"], sh)
    return samp

def bake_chm (look, span, ht, top=0, sz=CHM_DEF):
    w, h = max(8, int(round(span))), max(8, int(round(ht)))
    img = np.zeros((h, w, 3), np.uint8)
    for y in range(h):
        for x in range(w):
            u = (float(x) + 0.5) * float(span) / float(w)
            v = (float(y) + 0.5) * float(span if top else ht) / float(h)
            if top and in_hole(u, v, sz):
                img[y, x] = CHM_DK
            else:
                img[y, x] = cm.tint_at(look["tone"], u, v, look["scl"], look["rgb"], 1.0)
    return img

def paint_pv (looks, roof, ln, wd, fl, lf, ov, sl, img_w, img_h, ew=0, chm=0, chm_look=None, sz=CHM_DEF, rot=0):
    import pyvista as pv
    lf = max(LFT_MIN, int(lf))
    ht = float(fl * lf)
    rh = float(sl * lf)
    ln, wd, ov = float(ln), float(wd), float(ov)
    faces = hou_faces(ln, wd, ht, ov, rh, sl, fl, lf, ew, chm, sz)
    rimg = np.zeros(roof["tone"].shape + (3,), np.uint8)
    th, tw = roof["tone"].shape
    for y in range(th):
        for x in range(tw):
            rimg[y, x] = roof_mod.roof_col(roof, float(x), float(y), 1.0)
    pv.OFF_SCREEN = True
    pl = pv.Plotter(off_screen=True, window_size=(max(8, img_w), max(8, img_h)))
    pl.set_background([c / 255.0 for c in BG_RGB])
    cx0, cy0 = ln * 0.5, wd * 0.5
    for xyz, uvs, kind, fi, span in faces:
        xyz_r = rot_xyz(xyz, cx0, cy0, rot)
        n = nrm_of(xyz_r[0], xyz_r[1], xyz_r[2])
        if not front_ok(n):
            continue
        sh = shade_of(n, 1 if kind == 1 else 0)
        pts = np.array(xyz_r, dtype=np.float64)
        conn = np.array([3, 0, 1, 2] if len(xyz) == 3 else [4, 0, 1, 2, 3], dtype=np.int64)
        mesh = pv.PolyData(pts, conn)
        if kind == 1:
            tw, th, sc = rimg.shape[1], rimg.shape[0], max(1.0, float(roof["scl"]) / 100.0)
            tc = np.array([[u / (tw * sc), v / (th * sc)] for u, v in uvs], dtype=np.float64)
            wimg = np.clip(rimg.astype(np.float32) * sh, 0, 255).astype(np.uint8)
            tex = pv.Texture(wimg)
        elif kind in (2, 3) and chm_look is not None:
            top = 1 if kind == 3 else 0
            ht_ch = span if top else chm_dim(sz)[1] + 1.0
            wimg = bake_chm(chm_look, span, ht_ch, top, sz)
            wimg = np.clip(wimg.astype(np.float32) * sh, 0, 255).astype(np.uint8)
            tc = np.array([[u / max(span, 1.0), v / max(ht_ch, 1.0)] for u, v in uvs], dtype=np.float64)
            tex = pv.Texture(wimg)
        else:
            wimg = bake_wall(looks[fi], span, lf if len(xyz) == 4 else max(1.0, rh))
            wimg = np.clip(wimg.astype(np.float32) * sh, 0, 255).astype(np.uint8)
            tc = np.array([[u / max(span, 1.0), v / max(lf if len(xyz) == 4 else rh, 1.0)] for u, v in uvs], dtype=np.float64)
            tex = pv.Texture(wimg)
        mesh.active_texture_coordinates = tc
        tex.repeat = True
        pl.add_mesh(mesh, texture=tex, lighting=False, smooth_shading=False)
    cx, cy, cz = ln * 0.5, wd * 0.5, (ht + rh) * 0.35
    dist = max(ln, wd, ht + rh) * 3.0 + 40.0
    pl.camera_position = [(cx + dist, cy + dist, cz + dist), (cx, cy, cz), (0.0, 0.0, 1.0)]
    pl.enable_parallel_projection()
    pl.reset_camera()
    shot = pl.screenshot(return_img=True)
    pl.close()
    if shot is None:
        return np.full((img_h, img_w, 3), BG_RGB, np.uint8)
    return np.ascontiguousarray(np.asarray(shot)[:, :, :3][:, ::-1])

def brush_rad (br):
    return 0.5 * float(max(1, int(br)))

def chamfer (seed):
    h, w = seed.shape
    d = np.where(seed, 0.0, 1.0e6).astype(np.float32)
    for y in range(h):
        for x in range(w):
            v = float(d[y, x])
            if y > 0:
                v = min(v, float(d[y - 1, x]) + 1.0)
            if x > 0:
                v = min(v, float(d[y, x - 1]) + 1.0)
            if y > 0 and x > 0:
                v = min(v, float(d[y - 1, x - 1]) + 1.414)
            if y > 0 and x + 1 < w:
                v = min(v, float(d[y - 1, x + 1]) + 1.414)
            d[y, x] = v
    for y in range(h - 1, -1, -1):
        for x in range(w - 1, -1, -1):
            v = float(d[y, x])
            if y + 1 < h:
                v = min(v, float(d[y + 1, x]) + 1.0)
            if x + 1 < w:
                v = min(v, float(d[y, x + 1]) + 1.0)
            if y + 1 < h and x + 1 < w:
                v = min(v, float(d[y + 1, x + 1]) + 1.414)
            if y + 1 < h and x > 0:
                v = min(v, float(d[y + 1, x - 1]) + 1.414)
            d[y, x] = v
    return d

def near_rgb (img, mask, x, y):
    h, w = mask.shape
    acc = np.zeros(3, np.int32)
    n = 0
    for yy in range(max(0, y - 2), min(h, y + 3)):
        for xx in range(max(0, x - 2), min(w, x + 3)):
            if mask[yy, xx]:
                acc += img[yy, xx]
                n += 1
    if n <= 0:
        return img[y, x]
    return tuple(int(v // n) for v in acc)

def edge_map (mask, fbuf):
    h, w = mask.shape
    edge = np.zeros((h, w), np.uint8)
    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            fid = int(fbuf[y, x])
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if yy < 0 or xx < 0 or yy >= h or xx >= w or (not mask[yy, xx]) or int(fbuf[yy, xx]) != fid:
                    edge[y, x] = 1
                    break
    return edge

def smooth_hou (img, mask, fbuf, rad, soft, sm):
    if sm <= 0 or soft <= 0:
        return img
    h, w = mask.shape
    src = img.copy()
    edge = edge_map(mask, fbuf)
    dist = chamfer(edge > 0)
    reach = rad + float(soft)
    out = img.copy()
    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            d = float(dist[y, x])
            if d > reach:
                continue
            acc = np.zeros(3, np.int32)
            n = 0
            for yy in range(max(0, y - soft), min(h, y + soft + 1)):
                for xx in range(max(0, x - soft), min(w, x + soft + 1)):
                    if not mask[yy, xx]:
                        continue
                    acc += src[yy, xx]
                    n += 1
            if n <= 0:
                continue
            t = (float(sm) / 100.0) * (1.0 - d / max(reach, 1.0))
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            mix = src[y, x].astype(np.float32) * (1.0 - t) + (acc.astype(np.float32) / float(n)) * t
            out[y, x] = tuple(cm.clampi(int(round(mix[i])), 0, 255) for i in range(3))
    return out

def aa_hou (img, mask, rad):
    h, w = mask.shape
    dist = chamfer(mask)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[mask, :3] = img[mask]
    rgba[mask, 3] = 255
    reach = rad + 1.0
    for y in range(h):
        for x in range(w):
            if mask[y, x]:
                continue
            d = float(dist[y, x])
            if d > reach:
                continue
            cov = 1.0 - (d - rad)
            if cov <= 0.0:
                continue
            rgba[y, x, :3] = near_rgb(img, mask, x, y)
            rgba[y, x, 3] = cm.clampi(int(round(min(1.0, cov) * 255.0)), 1, 255)
    return rgba

def hard_rgba (img, mask):
    h, w = mask.shape
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[mask, :3] = img[mask]
    rgba[mask, 3] = 255
    return rgba

def hou_mask (img):
    bg = np.array(BG_RGB, np.uint8)
    return np.any(img != bg, axis=2)

def finish_hou (img, fbuf, aa, br, sf, sm):
    mask = hou_mask(img) if fbuf is None else (fbuf >= 0)
    rad = brush_rad(br)
    img = smooth_hou(
        img, mask, fbuf if fbuf is not None else np.where(mask, 0, -1), rad, max(1, int(sf)), cm.clampi(sm, 0, 100))
    mask = hou_mask(img) if fbuf is None else (fbuf >= 0)
    if aa:
        return aa_hou(img, mask, rad)
    return hard_rgba(img, mask)

def paint_tile (tex, cx, cy, img):
    h, w = img.shape[:2]
    th, tw = tex.shape[:2]
    x0, x1 = int(np.floor(cx - TILE_W * 0.5)), int(np.ceil(cx + TILE_W * 0.5))
    y0, y1 = int(np.floor(cy - TILE_H * 0.5)), int(np.ceil(cy + TILE_H * 0.5))
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            if not in_diam(x + 0.5, y + 0.5, cx, cy):
                continue
            img[y, x] = tex[y % th, x % tw]

def stamp_rgba (dst, rgba):
    a = rgba[:, :, 3].astype(np.float32) / 255.0
    on = a > 0.0
    for c in range(3):
        dst[:, :, c] = np.where(
            on, np.rint(rgba[:, :, c] * a + dst[:, :, c] * (1.0 - a)).astype(np.uint8), dst[:, :, c])

def compose_hou (rgba, tcx, tcy, gtex, fill, outline):
    img = np.zeros((rgba.shape[0], rgba.shape[1], 3), np.uint8)
    img[:, :] = BG_RGB
    if fill and gtex is not None:
        paint_tile(gtex, tcx, tcy, img)
    stamp_rgba(img, rgba)
    if outline:
        draw_diam(img, tcx, tcy, TILE_RGB)
    return img

def roof_samp (roof):
    return lambda u, v, sh: roof_mod.roof_col(roof, u, v, sh)

def wall_samp (look, span, z0, ht):
    z1 = float(z0) + float(ht)
    return lambda u, v, sh: wall_mod.wall_col(look, u, z1 - v, span, sh, ht)

def gable_samp (look, span, ht):
    g = dict(look)
    g["win"] = 0
    g["bm"] = 0
    z1 = float(ht)
    return lambda u, v, sh: wall_mod.wall_col(g, u, z1 - v, span, sh, max(1.0, ht))

def paint_hou (
        looks, roof, ln, wd, fl, lf, ov, sl, use_pv=False, aa=1, br=BR_DEF, sf=SF_DEF, sm=SM_DEF, ew=0, chm=0,
        chm_look=None, sz=CHM_DEF, rot=0, cel=0, rnd=0, afr=0):
    lf = max(LFT_MIN, int(lf))
    fl = cm.clampi(fl, 1, cm.FLR_MAX)
    ht = float(fl * lf)
    ln, wd, ov = float(max(LEN_MIN, ln)), float(max(WID_MIN, wd)), float(ov)
    rh = sa_rise(ln, wd) if cel else float(sl * lf)
    sz = cm.clampi(sz, CHM_MIN, CHM_MAX)
    rot = int(rot) % 4
    rnd = 0 if afr else cm.clampi(rnd, 0, 100)
    minx, maxx, miny, maxy = hou_box(ln, wd, ht, ov, rh, chm, sz, rot)
    img_w = int(np.ceil(maxx - minx)) + HOU_PAD * 2
    img_h = int(np.ceil(maxy - miny)) + HOU_PAD * 2
    img_w, img_h = max(8, img_w), max(8, img_h)
    ox, oy = HOU_PAD - minx, HOU_PAD - miny
    tcx, tcy = iso_xy(ln * 0.5, wd * 0.5, 0.0)
    tcx, tcy = tcx + ox, tcy + oy
    if use_pv:
        img = paint_pv(looks, roof, ln, wd, fl, lf, ov, sl, img_w, img_h, ew, chm, chm_look, sz, rot)
        return finish_hou(img, None, aa, br, sf, sm), tcx, tcy
    img = np.zeros((img_h, img_w, 3), np.uint8)
    img[:, :] = BG_RGB
    zbuf = np.full((img_h, img_w), -1.0e9, np.float32)
    fbuf = np.full((img_h, img_w), -1, np.int16)
    ch_h = chm_dim(sz)[1]
    cx, cy = ln * 0.5, wd * 0.5
    faces = cel_faces(ln, wd, ht, ov, rh, fl, lf, rnd, afr, chm, sz) if cel else hou_faces(
        ln, wd, ht, ov, rh, sl, fl, lf, ew, chm, sz)
    for i, (xyz, uvs, kind, fi, span) in enumerate(faces):
        if kind == 1:
            samp = roof_samp(roof)
        elif kind in (2, 3):
            if chm_look is not None:
                samp = chm_samp(chm_look, 1 if kind == 3 else 0, sz)
            else:
                samp = gable_samp(looks[fi], span, ch_h)
        elif kind == 4 or len(xyz) == 3:
            samp = gable_samp(looks[fi], span, rh if rh > 0.0 else ch_h)
        else:
            samp = wall_samp(looks[fi], span, float(fi * lf), float(lf))
        paint_face(img, zbuf, fbuf, i, rot_xyz(xyz, cx, cy, rot), uvs, ox, oy, samp, 1 if kind == 1 else 0)
    return finish_hou(img, fbuf, aa, br, sf, sm), tcx, tcy

def hou_cfg_num (d, key, fallback):
    try:
        return int(d.get(key, fallback))
    except (TypeError, ValueError):
        return int(fallback)

def paint_hou_cfg (d, tex_map, rot=None):
    tex0 = next(iter(tex_map), "")
    fl_ok = [CUR_FLR] + cm.list_cfgs(cm.FLOOR_EXT)
    fac = wall_mod.load_fac(d.get("facade", ""), wall_mod.blank_fac(), fl_ok)
    rst = roof_mod.load_sty(d.get("roof", ""), roof_mod.blank_sty(tex0), tex_map)
    roof = roof_mod.hou_look(rst, tex_map)
    roof["rper"] = 2 if hou_cfg_num(d, "rper", 3) <= 2 else 3
    sty = d.get("sty", STY_CE)
    cel = 1 if sty == STY_SA else 0
    fl = cm.clampi(hou_cfg_num(d, "fl", FLR_DEF), 1, cm.FLR_MAX)
    fn = cm.clampi(fac["flr"], 1, cm.FLR_MAX)
    looks = []
    for i in range(fl):
        name = fac["fl"][min(i, fn - 1)]
        fst = wall_mod.load_sty(name, wall_mod.blank_sty(tex0), tex_map)
        look = wall_mod.cel_look(fst, tex_map) if cel else wall_mod.hou_look(fst, tex_map)
        look["ww"] = cm.clampi(hou_cfg_num(d, "ww", 2), 2, 4)
        looks.append(look)
    chs = blank_chm(tex0)
    if d.get("chmtex") in tex_map:
        chs["tex"] = d["chmtex"]
    chs["scl"] = cm.clampi(hou_cfg_num(d, "chmscl", chs["scl"]), 10, 200)
    chs["rgb"] = cm.parse_rgb(d.get("chmrgb", ""), chs["rgb"])
    chs["lft"] = cm.clampi(hou_cfg_num(d, "chmlft", cm.LFT_DEF), 0, 255)
    chs["ctr"] = cm.clampi(hou_cfg_num(d, "chmctr", cm.CTR_DEF), 0, 100)
    ln = cm.clampi(hou_cfg_num(d, "ln", LEN_DEF), LEN_MIN, 128)
    wd = cm.clampi(hou_cfg_num(d, "wd", WID_DEF), WID_MIN, 96)
    lf = cm.clampi(hou_cfg_num(d, "lf", LFT_DEF), LFT_MIN, 32)
    ov = cm.clampi(hou_cfg_num(d, "ov", OVH_DEF), 0, 16)
    sl = cm.clampi(hou_cfg_num(d, "sl", SLT_DEF), 0, 3)
    aa = 1 if hou_cfg_num(d, "aa", 1) else 0
    br = cm.clampi(hou_cfg_num(d, "br", BR_DEF), 1, 4)
    sf = cm.clampi(hou_cfg_num(d, "sf", SF_DEF), 1, 4)
    sm = cm.clampi(hou_cfg_num(d, "sm", SM_DEF), 0, 100)
    ew = 1 if hou_cfg_num(d, "ew", 0) else 0
    chm = 1 if hou_cfg_num(d, "chm", 0) else 0
    sz = cm.clampi(hou_cfg_num(d, "chmsz", CHM_DEF), CHM_MIN, CHM_MAX)
    rot = hou_cfg_num(d, "rot", 0) % 4 if rot is None else int(rot) % 4
    rnd = 0 if hou_cfg_num(d, "afr", 0) else cm.clampi(hou_cfg_num(d, "rnd", RND_DEF), 0, 100)
    afr = 1 if hou_cfg_num(d, "afr", 0) else 0
    rgba, tcx, tcy = paint_hou(
        looks, roof, ln, wd, fl, lf, ov, sl, False, aa, br, sf, sm, ew, chm, chm_of(chs, tex_map), sz, rot, cel, rnd, afr)
    ht = float(fl * max(LFT_MIN, lf))
    rh = sa_rise(ln, wd) if cel else float(sl * lf)
    faces0 = cel_faces(float(ln), float(wd), ht, float(ov), rh, fl, lf, rnd, afr, chm, sz) if cel else hou_faces(
        float(ln), float(wd), ht, float(ov), rh, sl, fl, lf, ew, chm, sz)
    cx, cy = float(ln) * 0.5, float(wd) * 0.5
    faces = [(rot_xyz(xyz, cx, cy, rot), kind) for xyz, _uvs, kind, _fi, _span in faces0]
    return rgba, tcx, tcy, faces, float(ln), float(wd)

#================================================================================================================================#
#=> - Class: BuildingView
#================================================================================================================================#

class BuildingView:
    def __init__ (self):
        self.m_root = tk.Tk()
        self.m_root.title("Buildings")
        self.m_root.geometry("%dx%d" % (WIN_W, WIN_H))
        self.m_zp = ZOOM_DEF
        self.m_ph = []
        self.m_rd = 0
        self.m_txp = cm.list_tex()
        self.m_tl = [cm.tex_lab(p) for p in self.m_txp]
        self.m_tex = {cm.tex_lab(p): p for p in self.m_txp}
        tex0 = self.m_tl[0] if self.m_tl else ""
        self.m_g3 = cm.load_rgb(G3_PATH)
        self.m_nb = ttk.Notebook(self.m_root)
        self.m_nb.pack(fill=tk.BOTH, expand=True)
        self.m_wal = tk.Frame(self.m_nb)
        self.m_fac = tk.Frame(self.m_nb)
        self.m_rof = tk.Frame(self.m_nb)
        self.m_hou = tk.Frame(self.m_nb)
        self.m_cty = tk.Frame(self.m_nb)
        self.m_nb.add(self.m_wal, text="Floor style")
        self.m_nb.add(self.m_fac, text="Facade")
        self.m_nb.add(self.m_rof, text="Roof")
        self.m_nb.add(self.m_hou, text="House")
        self.m_nb.add(self.m_cty, text="Cities")
        self.m_wall = wall_mod.FloorPane(self, self.m_wal, tex0)
        self.m_facp = wall_mod.FacadePane(self, self.m_fac)
        self.m_roof = roof_mod.RoofPane(self, self.m_rof, tex0)
        self.build_hou()
        self.m_city = city_mod.CityPane(self, self.m_cty)
        self.m_nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.redraw()

    def add_scale (self, bar, lab, var, a, b, length=160):
        sc = tk.Scale(
            bar, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=length, variable=var, label=lab,
            command=lambda _v: self.redraw())
        sc.pack(side=tk.LEFT, padx=4)
        return sc

    def add_vscale (self, box, lab, var, a, b, cmd, length=180):
        row = tk.Frame(box)
        row.pack(side=tk.TOP, fill=tk.X, pady=1)
        tk.Label(row, text=lab, width=10, anchor=tk.W).pack(side=tk.LEFT)
        sc = tk.Scale(
            row, from_=a, to=b, resolution=1, orient=tk.HORIZONTAL, length=length, variable=var, showvalue=True,
            command=cmd)
        sc.pack(side=tk.LEFT, padx=4)
        return sc

    def add_zoom (self, bar):
        tk.Button(bar, text="Zoom -", width=8, command=self.on_zoom_out).pack(side=tk.LEFT, padx=2)
        tk.Button(bar, text="Zoom +", width=8, command=self.on_zoom_in).pack(side=tk.LEFT, padx=2)
        lab = tk.Label(bar, text=self.zoom_txt(), font=("TkDefaultFont", 14, "bold"), width=12, anchor=tk.W)
        lab.pack(side=tk.LEFT, padx=10)
        return lab

    def zoom_txt (self):
        return "Zoom %d%%" % int(self.m_zp)

    def build_hou (self):
        bar = tk.Frame(self.m_hou)
        bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        tk.Label(bar, text="Style").pack(side=tk.LEFT, padx=(2, 2))
        self.m_hsv = tk.StringVar(value=HOU_STY[0])
        hd = ttk.Combobox(bar, textvariable=self.m_hsv, values=HOU_STY, width=26, state="readonly")
        hd.pack(side=tk.LEFT, padx=2)
        hd.bind("<<ComboboxSelected>>", lambda _e: self.on_sty())
        self.m_aa = tk.IntVar(value=1)
        tk.Checkbutton(bar, text="AA", variable=self.m_aa, command=self.redraw).pack(side=tk.LEFT, padx=8)
        self.m_zl_hou = self.add_zoom(bar)
        bar2 = tk.Frame(self.m_hou)
        bar2.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)
        self.m_rot = 0
        self.m_rbtn = tk.Button(bar2, text=ROT_TXT[0], width=10, command=self.on_rot)
        self.m_rbtn.pack(side=tk.LEFT, padx=4)
        cfg = tk.Frame(bar2)
        cfg.pack(side=tk.RIGHT)
        tk.Label(cfg, text="Config").pack(side=tk.LEFT, padx=(2, 2))
        self.m_hcfg = ""
        self.m_hcv = tk.StringVar(value="")
        self.m_hdrop = ttk.Combobox(cfg, textvariable=self.m_hcv, values=cm.list_cfgs(HOU_EXT), width=16, state="readonly")
        self.m_hdrop.pack(side=tk.LEFT, padx=2)
        self.m_hdrop.bind("<Button-1>", lambda _e: self.m_hdrop.config(values=cm.list_cfgs(HOU_EXT)))
        self.m_hdrop.bind("<<ComboboxSelected>>", lambda _e: self.on_hload())
        tk.Button(cfg, text="Save as", width=8, command=self.on_hsave).pack(side=tk.LEFT, padx=2)
        tk.Button(cfg, text="Delete", width=8, command=self.on_hdel).pack(side=tk.LEFT, padx=2)
        body = tk.Frame(self.m_hou)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=2)
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        self.m_ln = tk.IntVar(value=LEN_DEF)
        self.m_wd = tk.IntVar(value=WID_DEF)
        self.m_fl = tk.IntVar(value=FLR_DEF)
        self.m_lf = tk.IntVar(value=LFT_DEF)
        self.m_ov = tk.IntVar(value=OVH_DEF)
        self.m_sl = tk.IntVar(value=SLT_DEF)
        self.m_br = tk.IntVar(value=BR_DEF)
        self.m_sf = tk.IntVar(value=SF_DEF)
        self.m_sm = tk.IntVar(value=SM_DEF)
        self.m_hww = tk.IntVar(value=2)
        self.m_hrp = tk.IntVar(value=3)
        self.m_chsz = tk.IntVar(value=CHM_DEF)
        self.m_hfv = tk.StringVar(value=CUR_FAC)
        self.m_hrv = tk.StringVar(value=CUR_ROOF)
        self.m_chm = tk.IntVar(value=0)
        self.m_ew = 0
        tk.Label(left, text="Facade").pack(side=tk.TOP, anchor=tk.W)
        self.m_hfd = ttk.Combobox(left, textvariable=self.m_hfv, values=self.fac_opts(), width=16, state="readonly")
        self.m_hfd.pack(side=tk.TOP, anchor=tk.W, pady=(0, 6))
        self.m_hfd.bind("<Button-1>", lambda _e: self.m_hfd.config(values=self.fac_opts()))
        self.m_hfd.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
        tk.Label(left, text="Roof").pack(side=tk.TOP, anchor=tk.W)
        self.m_hrd = ttk.Combobox(left, textvariable=self.m_hrv, values=self.roof_opts(), width=16, state="readonly")
        self.m_hrd.pack(side=tk.TOP, anchor=tk.W, pady=(0, 6))
        self.m_hrd.bind("<Button-1>", lambda _e: self.m_hrd.config(values=self.roof_opts()))
        self.m_hrd.bind("<<ComboboxSelected>>", lambda _e: self.redraw())
        tk.Checkbutton(left, text="Chimney", variable=self.m_chm, command=self.redraw).pack(side=tk.TOP, anchor=tk.W)
        self.m_cchip = tk.Label(left, text="      ", width=12, relief=tk.SUNKEN)
        self.m_cchip.pack(side=tk.TOP, pady=(2, 4))
        tk.Button(left, text="Chimney look", width=12, command=self.on_chm).pack(side=tk.TOP, pady=(0, 8))
        self.m_sdir = tk.Button(left, text=SLT_TXT[0], width=12, command=self.on_sdir)
        self.m_sdir.pack(side=tk.TOP, pady=(0, 8))
        self.m_rnd = tk.IntVar(value=RND_DEF)
        self.m_afr = 0
        self.m_rk = tk.Button(left, text=RKF_TXT[0], width=12, command=self.on_rk)
        self.m_rk.pack(side=tk.TOP, pady=(0, 8))
        self.m_rndsc = self.add_vscale(left, "Round", self.m_rnd, 0, 100, lambda _v: self.on_rnd(), 180)
        self.m_lnsc = self.add_vscale(left, "Length", self.m_ln, LEN_MIN, 128, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Width", self.m_wd, WID_MIN, 96, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Floors", self.m_fl, 1, cm.FLR_MAX, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Z-lift", self.m_lf, LFT_MIN, 32, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Overhang", self.m_ov, 0, 16, lambda _v: self.redraw(), 180)
        self.m_slsc = self.add_vscale(left, "Slant", self.m_sl, 0, 3, lambda _v: self.redraw(), 180)
        self.m_brsc = self.add_vscale(left, "Brush", self.m_br, 1, 4, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Soft", self.m_sf, 1, 4, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Smooth", self.m_sm, 0, 100, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Window", self.m_hww, 2, 4, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Period", self.m_hrp, 2, 3, lambda _v: self.redraw(), 180)
        self.add_vscale(left, "Chimney", self.m_chsz, CHM_MIN, CHM_MAX, lambda _v: self.redraw(), 180)
        self.m_chsty = blank_chm(self.m_tl[0] if self.m_tl else "")
        self.m_cchip.config(bg=cm.hex_of(self.m_chsty["rgb"]))
        self.sync_sty()
        can = tk.Canvas(body, width=800, height=800, bg="#1a1a1a", highlightthickness=0)
        can.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)
        self.m_can_hou = can
        sm = tk.Canvas(body, width=CAN_SM_W, height=CAN_SM_H, bg="#1a1a1a", highlightthickness=0)
        sm.pack(side=tk.RIGHT, padx=(8, 0), anchor=tk.N)
        self.m_can_sm = sm

    def on_sdir (self):
        self.m_ew = 0 if int(self.m_ew) else 1
        self.m_sdir.config(text=SLT_TXT[self.m_ew])
        self.redraw()

    def cel_on (self):
        return self.m_hsv.get() == STY_SA

    def sync_sty (self):
        cel = self.cel_on()
        if cel:
            self.m_sdir.pack_forget()
            self.m_slsc.master.pack_forget()
            self.m_rk.pack(side=tk.TOP, pady=(0, 8), before=self.m_lnsc.master)
            self.m_rndsc.master.pack(side=tk.TOP, fill=tk.X, pady=1, before=self.m_lnsc.master)
        else:
            self.m_rk.pack_forget()
            self.m_rndsc.master.pack_forget()
            self.m_sdir.pack(side=tk.TOP, pady=(0, 8), before=self.m_lnsc.master)
            self.m_slsc.master.pack(side=tk.TOP, fill=tk.X, pady=1, before=self.m_brsc.master)
        if cel and int(self.m_afr) and int(self.m_rnd.get()) > 0:
            self.m_afr = 0
            self.m_rk.config(text=RKF_TXT[0])
        if cel and int(self.m_rnd.get()) > 0:
            self.m_rk.config(state=tk.DISABLED)
        else:
            self.m_rk.config(state=tk.NORMAL)

    def on_sty (self):
        self.sync_sty()
        self.redraw()

    def on_rnd (self):
        if self.cel_on() and int(self.m_rnd.get()) > 0 and int(self.m_afr):
            self.m_afr = 0
            self.m_rk.config(text=RKF_TXT[0])
        self.sync_sty()
        self.redraw()

    def on_rk (self):
        if not self.cel_on():
            return
        self.m_afr = 0 if int(self.m_afr) else 1
        if self.m_afr:
            self.m_rnd.set(0)
        self.m_rk.config(text=RKF_TXT[self.m_afr])
        self.sync_sty()
        self.redraw()

    def on_rot (self):
        self.m_rot = (int(self.m_rot) + 1) % 4
        self.m_rbtn.config(text=ROT_TXT[self.m_rot])
        self.redraw()

    def on_chm (self):
        got = pk.ask_look(self.m_root, "Chimney look", cm.WALL_CAT, self.m_tl, self.m_tex, self.m_chsty)
        if not got:
            return
        self.m_chsty["tex"] = got["tex"]
        self.m_chsty["scl"] = got["scl"]
        self.m_chsty["rgb"] = got["rgb"]
        self.m_chsty["cat"] = got["cat"]
        self.m_chsty["lft"] = got["lft"]
        self.m_chsty["ctr"] = got["ctr"]
        self.m_cchip.config(bg=cm.hex_of(self.m_chsty["rgb"]))
        self.redraw()

    def flr_opts (self):
        return [CUR_FLR] + cm.list_cfgs(cm.FLOOR_EXT)

    def fac_opts (self):
        return [CUR_FAC] + cm.list_cfgs(cm.FAC_EXT)

    def roof_opts (self):
        return [CUR_ROOF] + cm.list_cfgs(cm.ROOF_EXT)

    def on_zoom_in (self):
        i = cm.ZOOM_PCT.index(self.m_zp) if self.m_zp in cm.ZOOM_PCT else 0
        self.m_zp = cm.ZOOM_PCT[min(len(cm.ZOOM_PCT) - 1, i + 1)]
        self.redraw()

    def on_zoom_out (self):
        i = cm.ZOOM_PCT.index(self.m_zp) if self.m_zp in cm.ZOOM_PCT else 0
        self.m_zp = cm.ZOOM_PCT[max(0, i - 1)]
        self.redraw()

    def on_tab (self, _e=None):
        self.m_hrd.config(values=self.roof_opts())
        self.m_hfd.config(values=self.fac_opts())
        self.m_hdrop.config(values=cm.list_cfgs(HOU_EXT))
        self.m_facp.show_rows()
        if hasattr(self, "m_city"):
            self.m_city.drop_sync()
        self.redraw()

    def flr_sty (self, name):
        self.m_wall.push()
        if name in ("", CUR_FLR):
            return self.m_wall.m_sty
        return wall_mod.load_sty(name, self.m_wall.m_sty, self.m_tex)

    def fac_sty (self, name):
        self.m_facp.push()
        if name in ("", CUR_FAC):
            return self.m_facp.m_sty
        return wall_mod.load_fac(name, self.m_facp.m_sty, self.flr_opts())

    def roof_sty (self, name):
        self.m_roof.push()
        if name in ("", CUR_ROOF):
            return self.m_roof.m_sty
        return roof_mod.load_sty(name, self.m_roof.m_sty, self.m_tex)

    def hou_looks (self):
        n = cm.clampi(self.m_fl.get(), 1, cm.FLR_MAX)
        fac = self.fac_sty(self.m_hfv.get())
        fn = cm.clampi(fac["flr"], 1, cm.FLR_MAX)
        looks = []
        for i in range(n):
            sty = self.flr_sty(fac["fl"][min(i, fn - 1)])
            look = wall_mod.cel_look(sty, self.m_tex) if self.cel_on() else wall_mod.hou_look(sty, self.m_tex)
            look["ww"] = cm.clampi(self.m_hww.get(), 2, 4)
            looks.append(look)
        return looks

    def hou_now (self):
        d = {
            "sty": self.m_hsv.get(), "roof": self.m_hrv.get(),
            "ln": cm.clampi(self.m_ln.get(), LEN_MIN, 128), "wd": cm.clampi(self.m_wd.get(), WID_MIN, 96),
            "fl": cm.clampi(self.m_fl.get(), 1, cm.FLR_MAX), "lf": cm.clampi(self.m_lf.get(), LFT_MIN, 32),
            "ov": cm.clampi(self.m_ov.get(), 0, 16), "sl": cm.clampi(self.m_sl.get(), 0, 3),
            "aa": 1 if int(self.m_aa.get()) else 0, "br": cm.clampi(self.m_br.get(), 1, 4),
            "sf": cm.clampi(self.m_sf.get(), 1, 4), "sm": cm.clampi(self.m_sm.get(), 0, 100),
            "facade": self.m_hfv.get(),
            "ww": cm.clampi(self.m_hww.get(), 2, 4), "rper": cm.clampi(self.m_hrp.get(), 2, 3),
            "chm": 1 if int(self.m_chm.get()) else 0, "ew": 1 if int(self.m_ew) else 0,
            "chmtex": self.m_chsty["tex"], "chmscl": cm.clampi(self.m_chsty["scl"], 10, 200),
            "chmrgb": "%d,%d,%d" % tuple(int(c) for c in self.m_chsty["rgb"]), "chmcat": self.m_chsty["cat"],
            "chmlft": cm.clampi(self.m_chsty.get("lft", cm.LFT_DEF), 0, 255),
            "chmctr": cm.clampi(self.m_chsty.get("ctr", cm.CTR_DEF), 0, 100),
            "chmsz": cm.clampi(self.m_chsz.get(), CHM_MIN, CHM_MAX), "rot": int(self.m_rot) % 4,
            "rnd": cm.clampi(self.m_rnd.get(), 0, 100), "afr": 1 if int(self.m_afr) else 0}
        return d

    def apply_hou (self, d):
        if d.get("sty") in HOU_STY:
            self.m_hsv.set(d["sty"])
        self.m_rnd.set(cm.clampi(d.get("rnd", RND_DEF), 0, 100))
        self.m_afr = 1 if int(d.get("afr", 0) or 0) else 0
        if self.m_afr:
            self.m_rnd.set(0)
        self.m_rk.config(text=RKF_TXT[self.m_afr])
        self.sync_sty()
        roof = d.get("roof", CUR_ROOF)
        self.m_hrd.config(values=self.roof_opts())
        if roof in self.roof_opts():
            self.m_hrv.set(roof)
        self.m_ln.set(cm.clampi(d.get("ln", LEN_DEF), LEN_MIN, 128))
        self.m_wd.set(cm.clampi(d.get("wd", WID_DEF), WID_MIN, 96))
        self.m_fl.set(cm.clampi(d.get("fl", FLR_DEF), 1, cm.FLR_MAX))
        self.m_lf.set(cm.clampi(d.get("lf", LFT_DEF), LFT_MIN, 32))
        self.m_ov.set(cm.clampi(d.get("ov", OVH_DEF), 0, 16))
        self.m_sl.set(cm.clampi(d.get("sl", SLT_DEF), 0, 3))
        self.m_aa.set(1 if int(d.get("aa", 1)) else 0)
        self.m_br.set(cm.clampi(d.get("br", BR_DEF), 1, 4))
        self.m_sf.set(cm.clampi(d.get("sf", SF_DEF), 1, 4))
        self.m_sm.set(cm.clampi(d.get("sm", SM_DEF), 0, 100))
        fac = d.get("facade", CUR_FAC)
        self.m_hfd.config(values=self.fac_opts())
        self.m_hfv.set(fac if fac in self.fac_opts() else CUR_FAC)
        self.m_hww.set(cm.clampi(d.get("ww", 2), 2, 4))
        self.m_hrp.set(cm.clampi(d.get("rper", 3), 2, 3))
        self.m_chm.set(1 if int(d.get("chm", 0) or 0) else 0)
        self.m_ew = 1 if int(d.get("ew", 0) or 0) else 0
        self.m_sdir.config(text=SLT_TXT[self.m_ew])
        if d.get("chmtex") in self.m_tex:
            self.m_chsty["tex"] = d["chmtex"]
        self.m_chsty["scl"] = cm.clampi(d.get("chmscl", self.m_chsty["scl"]), 10, 200)
        self.m_chsty["rgb"] = cm.parse_rgb(d.get("chmrgb", ""), self.m_chsty["rgb"])
        cat = d.get("chmcat", "")
        self.m_chsty["cat"] = cat if cat in cm.WALL_CAT else cm.cat_near(self.m_chsty["rgb"], cm.WALL_CAT)
        self.m_chsty["lft"] = cm.clampi(d.get("chmlft", cm.LFT_DEF), 0, 255)
        self.m_chsty["ctr"] = cm.clampi(d.get("chmctr", cm.CTR_DEF), 0, 100)
        self.m_cchip.config(bg=cm.hex_of(self.m_chsty["rgb"]))
        self.m_chsz.set(cm.clampi(d.get("chmsz", CHM_DEF), CHM_MIN, CHM_MAX))
        self.m_rot = int(d.get("rot", 0) or 0) % 4
        self.m_rbtn.config(text=ROT_TXT[self.m_rot])
        self.redraw()

    def on_hsave (self):
        name = cm.save_name(simpledialog.askstring(
            "Save as", "Config name", initialvalue=self.m_hcfg or "house1", parent=self.m_root), HOU_EXT)
        if not name:
            return
        cm.write_cfg(cm.cfg_path(name, HOU_EXT), self.hou_now())
        self.m_hcfg = name
        self.m_hcv.set(name)
        self.m_hdrop.config(values=cm.list_cfgs(HOU_EXT))

    def on_hload (self):
        name = cm.save_name(self.m_hcv.get(), HOU_EXT)
        path = cm.cfg_path(name, HOU_EXT)
        if not name or not os.path.isfile(path):
            return
        self.m_hcfg = name
        self.apply_hou(cm.read_cfg(path))

    def on_hdel (self):
        name = cm.save_name(self.m_hcfg or self.m_hcv.get(), HOU_EXT)
        path = cm.cfg_path(name, HOU_EXT)
        if not name or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Delete", "Delete config %s?" % name, parent=self.m_root):
            return
        os.remove(path)
        if self.m_hcfg == name:
            self.m_hcfg = ""
        self.m_hcv.set("")
        self.m_hdrop.config(values=cm.list_cfgs(HOU_EXT))

    def show (self, can, arr, pct=None):
        im = cm.zoom_im(arr, self.m_zp if pct is None else pct)
        photo = ImageTk.PhotoImage(im)
        self.m_ph.append(photo)
        can.delete("all")
        can.create_image(8, 8, anchor=tk.NW, image=photo)
        can.config(scrollregion=(0, 0, im.size[0] + 16, im.size[1] + 16))

    def redraw (self):
        if not hasattr(self, "m_can_sm") or not hasattr(self, "m_wall") or not hasattr(self, "m_facp") or self.m_rd:
            return
        if not hasattr(self, "m_city"):
            return
        self.m_rd = 1
        self.m_ph = []
        self.m_wall.m_zl.config(text=self.zoom_txt())
        self.m_facp.m_zl.config(text=self.zoom_txt())
        self.m_roof.m_zl.config(text=self.zoom_txt())
        self.m_zl_hou.config(text=self.zoom_txt())
        self.m_city.m_zl.config(text=self.zoom_txt())
        tab = self.m_nb.index(self.m_nb.select())
        try:
            if tab == 4:
                big, sml, cur = self.m_city.preview()
                self.show(self.m_city.m_can, big)
                self.show(self.m_city.m_can_sm, sml, 100)
                self.show(self.m_city.m_can_cur, cur, 100)
                return
            if tab == 3:
                looks = self.hou_looks()
                roof = roof_mod.hou_look(self.roof_sty(self.m_hrv.get()), self.m_tex)
                roof["rper"] = cm.clampi(self.m_hrp.get(), 2, 3)
                rgba, tcx, tcy = paint_hou(
                    looks, roof, self.m_ln.get(), self.m_wd.get(), self.m_fl.get(),
                    self.m_lf.get(), self.m_ov.get(), self.m_sl.get(), False,
                    int(self.m_aa.get()), self.m_br.get(), self.m_sf.get(), self.m_sm.get(),
                    int(self.m_ew), int(self.m_chm.get()), chm_of(self.m_chsty, self.m_tex),
                    cm.clampi(self.m_chsz.get(), CHM_MIN, CHM_MAX), int(self.m_rot) % 4,
                    1 if self.cel_on() else 0, cm.clampi(self.m_rnd.get(), 0, 100), int(self.m_afr))
                big = compose_hou(rgba, tcx, tcy, self.m_g3, False, True)
                sml = compose_hou(rgba, tcx, tcy, self.m_g3, True, False)
                self.show(self.m_can_hou, big)
                self.show(self.m_can_sm, sml, 100)
                return
            if tab == 0:
                self.show(self.m_wall.m_can, self.m_wall.preview())
                return
            if tab == 1:
                self.show(self.m_facp.m_can, self.m_facp.preview())
                return
            self.show(self.m_roof.m_can, self.m_roof.preview())
        finally:
            self.m_rd = 0

    def run (self):
        self.m_root.mainloop()

def main ():
    BuildingView().run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================#
#=> - End -
#================================================================================================================================#
