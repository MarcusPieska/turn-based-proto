#================================================================================================================================#
#=> - Civ3-like sprite sheet layout -
#================================================================================================================================#

from header import UNIT_W, UNIT_H, MATE_N, MAGENTA

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

# Quadrant offsets inside an even-aligned super: NW, NE, SW, SE
QUAD_OFF = ((0, 0), (0, 1), (1, 0), (1, 1))
QUAD_LABS = ("NW", "NE", "SW", "SE")

class SheetLayout:
    def __init__ (self, cell_w=None, tile_h=None, pad_top=None, n_rows=None, n_cols=16,
                  gap_x=0, diam_w=None, diam_h=None, pix_pad=0, super_n=1, mate_n=None):
        self.m_cw = int(cell_w if cell_w is not None else UNIT_W)
        self.m_th = int(tile_h if tile_h is not None else UNIT_H)
        self.m_pad = int(pad_top if pad_top is not None else UNIT_H)
        self.m_ch = self.m_th + self.m_pad
        self.m_mate_n = int(MATE_N if mate_n is None else mate_n)
        self.m_rows = int(n_rows if n_rows is not None else self.m_mate_n * self.m_mate_n)
        self.m_cols = int(n_cols)
        self.m_gap_x = int(gap_x)
        self.m_dw = int(diam_w if diam_w is not None else self.m_cw)
        self.m_dh = int(diam_h if diam_h is not None else self.m_th)
        self.m_pp = int(pix_pad)
        self.m_super = max(1, int(super_n))
        self.m_mag = MAGENTA

    def sheet_wh (self):
        gw = self.m_cw * self.m_cols + self.m_gap_x * max(0, self.m_cols - 1)
        return gw, self.m_ch * self.m_rows

    def cell_origin (self, row, col):
        return int(col) * (self.m_cw + self.m_gap_x), int(row) * self.m_ch

    def row_for_cell (self, r, c, n=MATE_N):
        return int(r) * int(n) + int(c)

    def cell_for_row (self, row, n=MATE_N):
        row = int(row)
        return row // int(n), row % int(n)

    def super_origin (self, r, c):
        s = self.m_super
        return (int(r) // s) * s, (int(c) // s) * s

    def quad_of (self, r, c):
        s = self.m_super
        return (int(r) % s) * s + (int(c) % s)

    def row_for_super (self, sr, sc, quad, n=MATE_N):
        s = self.m_super
        ns = max(1, int(n) // s)
        si = (int(sr) // s) * ns + (int(sc) // s)
        return si * (s * s) + int(quad)

    def col_for_mate (self, mate_mask):
        return int(mate_mask) & 15

    def to_dict (self):
        return {
            "cell_w": str(self.m_cw),
            "tile_h": str(self.m_th),
            "pad_top": str(self.m_pad),
            "cell_h": str(self.m_ch),
            "n_rows": str(self.m_rows),
            "n_cols": str(self.m_cols),
            "mate_n": str(self.m_mate_n),
            "gap_x": str(self.m_gap_x),
            "diam_w": str(self.m_dw),
            "diam_h": str(self.m_dh),
            "pix_pad": str(self.m_pp),
            "super_n": str(self.m_super),
        }

#================================================================================================================================#
