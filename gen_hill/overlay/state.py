#================================================================================================================================#
#=> - State -
#================================================================================================================================#

from header import PEAK_X, PEAK_Y, ANCHOR_MODE
import curve as curve_lib
from common import mate_mask_name

class State:
    def __init__ (self):
        self.m_px = float(PEAK_X)
        self.m_py = float(PEAK_Y)
        self.m_anchor = ANCHOR_MODE
        self.m_curve = curve_lib.get_active()
        self.m_mate = 15
        self.m_mate_name = mate_mask_name(15)
        self.m_ov = None
        self.m_mask = None
        self.m_body_h = None
        self.m_out = None
        self.m_bord = None
        self.m_has = False

#================================================================================================================================#
