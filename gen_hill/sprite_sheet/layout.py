#================================================================================================================================#
#=> - Civ3-like sprite sheet layout -
#================================================================================================================================#

from header import UNIT_W, UNIT_H, MATE_N, MAGENTA

#================================================================================================================================#
#=> - Layout -
#================================================================================================================================#

class SheetLayout:
    def __init__ (self, cell_w=None, tile_h=None, pad_top=None, n_rows=None, n_cols=16):
        self.m_cw = int(cell_w if cell_w is not None else UNIT_W)
        self.m_th = int(tile_h if tile_h is not None else UNIT_H)
        self.m_pad = int(pad_top if pad_top is not None else UNIT_H)
        self.m_ch = self.m_th + self.m_pad
        self.m_rows = int(n_rows if n_rows is not None else MATE_N * MATE_N)
        self.m_cols = int(n_cols)
        self.m_mag = MAGENTA

    def sheet_wh (self):
        return self.m_cw * self.m_cols, self.m_ch * self.m_rows

    def cell_origin (self, row, col):
        return int(col) * self.m_cw, int(row) * self.m_ch

    def row_for_cell (self, r, c, n=MATE_N):
        return int(r) * int(n) + int(c)

    def cell_for_row (self, row, n=MATE_N):
        row = int(row)
        return row // int(n), row % int(n)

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
            "mate_n": str(MATE_N),
        }

#================================================================================================================================#
