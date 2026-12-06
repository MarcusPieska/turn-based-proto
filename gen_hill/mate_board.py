#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

from header import (
    MATE_DIR, MATE_DEFAULT, MATE_EXT, MATE_N, MATE_BITS, MATE_LABS,
    MATE_N_BIT, MATE_E_BIT, MATE_S_BIT, MATE_W_BIT)

#================================================================================================================================#
#=> - Paths -
#================================================================================================================================#

def ensure_dir ():
    os.makedirs(MATE_DIR, exist_ok=True)

def board_path (name):
    return os.path.join(MATE_DIR, name + MATE_EXT)

def active_path ():
    return os.path.join(MATE_DIR, "active.txt")

#================================================================================================================================#
#=> - Board -
#================================================================================================================================#

_DR = (-1, 0, 1, 0)
_DC = (0, 1, 0, -1)

def empty_board (n=MATE_N):
    return [[0 for _ in range(n)] for _ in range(n)]

def wrap (v, n=MATE_N):
    return v % n

def nbr (r, c, d, n=MATE_N):
    return wrap(r + _DR[d], n), wrap(c + _DC[d], n)

def opp (d):
    return (d + 2) % 4

def has_mate (mask, d):
    return (int(mask) & MATE_BITS[d]) != 0

def mask_lab (mask):
    parts = []
    for i, lab in enumerate(MATE_LABS):
        if int(mask) & MATE_BITS[i]:
            parts.append(lab)
    return "".join(parts) if parts else "-"

def set_edge (board, r, c, d, on, n=MATE_N):
    rr, cc = nbr(r, c, d, n)
    od = opp(d)
    bit = MATE_BITS[d]
    obit = MATE_BITS[od]
    if on:
        board[r][c] = int(board[r][c]) | bit
        board[rr][cc] = int(board[rr][cc]) | obit
    else:
        board[r][c] = int(board[r][c]) & ~bit
        board[rr][cc] = int(board[rr][cc]) & ~obit

def toggle_edge (board, r, c, d, n=MATE_N):
    on = not has_mate(board[r][c], d)
    set_edge(board, r, c, d, on, n)
    return on

def edge_on (board, r, c, d, n=MATE_N):
    rr, cc = nbr(r, c, d, n)
    return has_mate(board[r][c], d) and has_mate(board[rr][cc], opp(d))

def repair_mutual (board, n=MATE_N):
    out = empty_board(n)
    for r in range(n):
        for c in range(n):
            for d in range(4):
                if has_mate(board[r][c], d):
                    set_edge(out, r, c, d, True, n)
    return out

def mask_counts (board, n=MATE_N):
    counts = [0] * 16
    for r in range(n):
        for c in range(n):
            counts[int(board[r][c]) & 15] += 1
    return counts

def used_masks (board, n=MATE_N):
    return [m for m, k in enumerate(mask_counts(board, n)) if k > 0]

def edge_count (board, n=MATE_N):
    n_edges = 0
    for r in range(n):
        for c in range(n):
            if has_mate(board[r][c], 1):
                n_edges += 1
            if has_mate(board[r][c], 2):
                n_edges += 1
    return n_edges

#================================================================================================================================#
#=> - IO -
#================================================================================================================================#

def save_board (name, board):
    ensure_dir()
    board = repair_mutual(board)
    lines = ["# mtnmate", "n %d" % len(board)]
    for r, row in enumerate(board):
        lines.append("r%d %s" % (r, " ".join(str(int(v) & 15) for v in row)))
    with open(board_path(name), "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines) + "\n")
    with open(active_path(), "w", encoding="utf-8") as fp:
        fp.write(name + "\n")

def load_board (name):
    ensure_dir()
    path = board_path(name)
    if not os.path.isfile(path):
        b = empty_board()
        save_board(name, b)
        return b
    n = MATE_N
    rows = {}
    with open(path, "r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts[0] == "n" and len(parts) >= 2:
                n = max(1, int(parts[1]))
            elif parts[0].startswith("r") and len(parts) >= 2:
                ri = int(parts[0][1:])
                rows[ri] = [int(x) & 15 for x in parts[1:1 + n]]
    board = empty_board(n)
    for r in range(n):
        if r in rows:
            for c in range(min(n, len(rows[r]))):
                board[r][c] = rows[r][c]
    return repair_mutual(board, n)

def get_active ():
    ensure_dir()
    ap = active_path()
    if os.path.isfile(ap):
        with open(ap, "r", encoding="utf-8") as fp:
            name = fp.read().strip()
        if name:
            return name
    return MATE_DEFAULT

def list_boards ():
    ensure_dir()
    names = []
    for fn in os.listdir(MATE_DIR):
        if fn.endswith(MATE_EXT):
            names.append(fn[: -len(MATE_EXT)])
    if MATE_DEFAULT not in names:
        save_board(MATE_DEFAULT, empty_board())
        names.append(MATE_DEFAULT)
    names.sort()
    return names

#================================================================================================================================#
