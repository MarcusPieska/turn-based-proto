#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

import numpy as np
from PIL import Image

from header import (
    UNIT_W, UNIT_H, MAGENTA, GRAD_DIR, GRAD_EXT, GRAD_ALL, GRAD_N,
    GRAD_OUTER, GRAD_INNER, GRAD_NWSE, GRAD_NESW, GRAD_SCALE_DIRS)
from common import make_mask, ensure_dir, in_diam
import grad_ellip_view as gev

#================================================================================================================================#
#=> - Diamond quadrants -
#================================================================================================================================#

Q_N, Q_E, Q_S, Q_W = 0, 1, 2, 3
GRAD_WHITE = "white"
_CORNER_2X2 = (
    ((-1, 0, GRAD_NWSE), (0, -1, GRAD_NESW), (-1, -1)),
    ((-1, 0, GRAD_NWSE), (0, 1, GRAD_NESW), (-1, 1)),
    ((0, 1, GRAD_NESW), (1, 0, GRAD_NWSE), (1, 1)),
    ((1, 0, GRAD_NWSE), (0, -1, GRAD_NESW), (1, -1)),
)

def _nxny (x, y, w, h):
    return ((x + 0.5) - w * 0.5) / max(w * 0.5, 1e-6), ((y + 0.5) - h * 0.5) / max(h * 0.5, 1e-6)

def diam_quad (nx, ny):
    if abs(nx) >= abs(ny):
        return Q_E if nx >= 0.0 else Q_W
    return Q_S if ny >= 0.0 else Q_N

def extract_quad (arr, q):
    import rect_noise as rn
    return rn.extract_quad(arr, q)

def _cache_quads (grads):
    cache = {}
    for name, arr in grads.items():
        cache[name] = [extract_quad(arr, q) for q in range(4)]
    return cache

#================================================================================================================================#
#=> - Build / IO -
#================================================================================================================================#

def build_named (name, w=UNIT_W, h=UNIT_H):
    if name == GRAD_OUTER:
        return gev.build_ellip(w, h)
    if name == GRAD_INNER:
        return gev.build_inner_corners(w, h)
    if name == GRAD_NWSE:
        return gev.build_linear_nwse(w, h)
    if name == GRAD_NESW:
        return gev.build_linear_nesw(w, h)
    if name == GRAD_WHITE:
        return np.ones((h, w), dtype=np.float64)
    raise KeyError(name)

def grad_path (name, out_dir=None):
    return os.path.join(out_dir or GRAD_DIR, name + GRAD_EXT)

def to_img (arr, w=UNIT_W, h=UNIT_H):
    return gev.to_img(arr, w, h)

def save_dir (out_dir, w=UNIT_W, h=UNIT_H):
    ensure_dir(out_dir)
    paths = []
    for name in GRAD_ALL:
        arr = build_named(name, w, h)
        path = grad_path(name, out_dir)
        to_img(arr, w, h).save(path)
        paths.append(path)
    return paths

def save_all (w=UNIT_W, h=UNIT_H):
    paths = []
    for scale, out_dir in GRAD_SCALE_DIRS:
        paths.extend(save_dir(out_dir, UNIT_W * scale, UNIT_H * scale))
    return paths

def load_named (name, out_dir=None, w=UNIT_W, h=UNIT_H):
    path = grad_path(name, out_dir)
    if not os.path.isfile(path):
        return build_named(name, w, h)
    img = Image.open(path).convert("RGBA")
    a = np.array(img)
    g = a[:, :, 0].astype(np.float64) / 255.0
    alpha = a[:, :, 3]
    return np.where(alpha > 0, g, 0.0)

def load_all (out_dir=None):
    out = {}
    for name in GRAD_ALL:
        out[name] = load_named(name, out_dir)
    h, w = out[GRAD_OUTER].shape
    out[GRAD_WHITE] = build_named(GRAD_WHITE, w, h)
    return out

def _hill (board, r, c, n):
    if r < 0 or c < 0 or r >= n or c >= n:
        return False
    return bool(board[r][c])

def _corner_grad (hu, hv, hd, lin_u, lin_v):
    if hu and hv:
        return GRAD_WHITE if hd else GRAD_INNER
    if hu:
        return lin_u
    if hv:
        return lin_v
    return GRAD_OUTER

def _choices (board, r, c):
    n = len(board)
    choice = [None] * 4
    if not _hill(board, r, c, n):
        return choice
    for q, (u, v, diag) in enumerate(_CORNER_2X2):
        hu = _hill(board, r + u[0], c + u[1], n)
        hv = _hill(board, r + v[0], c + v[1], n)
        hd = _hill(board, r + diag[0], c + diag[1], n)
        choice[q] = _corner_grad(hu, hv, hd, u[2], v[2])
    return choice

def assemble_cell (board, r, c, grads, quads=None):
    n = len(board)
    src = grads[GRAD_OUTER]
    h, w = src.shape
    if r < 0 or c < 0 or r >= n or c >= n or not board[r][c]:
        return np.zeros((h, w), dtype=np.float64)
    mask = make_mask(w, h) > 0
    out = np.where(mask, 1.0, 0.0)
    if quads is None:
        quads = _cache_quads(grads)
    for q, name in enumerate(_choices(board, r, c)):
        if name is None:
            continue
        out = np.minimum(out, quads[name][q])
    return np.where(mask, out, 0.0)

def assemble_board (board, grads=None):
    if grads is None:
        grads = load_all()
    quads = _cache_quads(grads)
    n = len(board)
    return [[assemble_cell(board, r, c, grads, quads) for c in range(n)] for r in range(n)]

#================================================================================================================================#
