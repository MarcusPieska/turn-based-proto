#================================================================================================================================#
#=> - State -
#================================================================================================================================#

from header import LIFT_SCALE, LIFT_LX, LIFT_LY, LIFT_LZ

class State:
    def __init__ (self):
        self.m_scale = float(LIFT_SCALE)
        self.m_lx = float(LIFT_LX)
        self.m_ly = float(LIFT_LY)
        self.m_lz = float(LIFT_LZ)
        self.m_beauty = None
        self.m_zimg = None
        self.m_shadow = None
        self.m_dirty = True

#================================================================================================================================#
