#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import numpy as np

from header import MATE_N, UNIT_W, UNIT_H
from common import make_mask
import mate_board as mb
import grad_lib as gl

#================================================================================================================================#
#=> - Corner from mates -
#================================================================================================================================#

# Per quadrant: (dir_u, lin_u, dir_v, lin_v). Diag joins via u→v and v→u on the neighbor cells.
_CORNER = (
    (0, gl.GRAD_NWSE, 3, gl.GRAD_NESW),
    (0, gl.GRAD_NWSE, 1, gl.GRAD_NESW),
    (1, gl.GRAD_NESW, 2, gl.GRAD_NWSE),
    (2, gl.GRAD_NWSE, 3, gl.GRAD_NESW),
)

def _diag_on (board, r, c, du, dv, n):
    ur, uc = mb.nbr(r, c, du, n)
    vr, vc = mb.nbr(r, c, dv, n)
    return mb.edge_on(board, ur, uc, dv, n) and mb.edge_on(board, vr, vc, du, n)

def choices (board, r, c):
    n = len(board)
    out = [None] * 4
    for q, (du, lin_u, dv, lin_v) in enumerate(_CORNER):
        hu = mb.edge_on(board, r, c, du, n)
        hv = mb.edge_on(board, r, c, dv, n)
        hd = _diag_on(board, r, c, du, dv, n)
        out[q] = gl._corner_grad(hu, hv, hd, lin_u, lin_v)
    return out

def assemble_cell (board, r, c, grads, quads=None):
    import rect_noise as rn
    src = grads[gl.GRAD_OUTER]
    h, w = src.shape
    n = len(board)
    if r < 0 or c < 0 or r >= n or c >= n:
        return np.zeros((h, w), dtype=np.float64)
    if quads is None:
        quads = gl._cache_quads(grads)
    picks = []
    for q, name in enumerate(choices(board, r, c)):
        if name is None:
            picks.append(None)
        else:
            picks.append(quads[name][q])
    return rn.assemble_supp(picks, w, h)

def assemble_board (board, grads=None):
    if grads is None:
        grads = gl.load_all()
    quads = gl._cache_quads(grads)
    n = len(board)
    return [[assemble_cell(board, r, c, grads, quads) for c in range(n)] for r in range(n)]

#================================================================================================================================#
