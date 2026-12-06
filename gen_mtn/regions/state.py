#================================================================================================================================#
#=> - State -
#================================================================================================================================#

from header import REG_BF, REG_FP, REG_TBF, REG_TFP, SHADOW_DARK

class State:
    def __init__ (self):
        self.m_bf = int(REG_BF)
        self.m_fp = int(REG_FP)
        self.m_tbf = int(REG_TBF)
        self.m_tfp = int(REG_TFP)
        self.m_dark = float(SHADOW_DARK)
        self.m_img = None

    def max_tbf (self):
        r1 = max(0, int(self.m_bf))
        r2 = max(0, int(self.m_fp) - int(self.m_bf))
        if r1 < 1 or r2 < 1:
            return 0
        return min(r1, r2)

    def max_tfp (self):
        r1 = max(0, int(self.m_fp) - int(self.m_bf))
        r2 = max(0, 255 - int(self.m_fp))
        if r1 < 1 or r2 < 1:
            return 0
        return min(r1, r2)

    def clamp (self):
        self.m_bf = max(0, min(255, int(self.m_bf)))
        self.m_fp = max(0, min(255, int(self.m_fp)))
        if self.m_bf > self.m_fp:
            self.m_bf = self.m_fp
        self.m_tbf = max(0, min(int(self.m_tbf), self.max_tbf()))
        self.m_tfp = max(0, min(int(self.m_tfp), self.max_tfp()))
        self.m_dark = max(0.0, min(1.0, float(self.m_dark)))

    def weights (self, g):
        self.clamp()
        g = float(max(0, min(255, int(g))))
        bf = float(self.m_bf)
        fp = float(self.m_fp)
        t1 = float(self.m_tbf)
        t2 = float(self.m_tfp)
        if t1 <= 0.0:
            wb = 1.0 if g < bf else 0.0
        else:
            lo = bf - t1 * 0.5
            hi = bf + t1 * 0.5
            if g <= lo:
                wb = 1.0
            elif g >= hi:
                wb = 0.0
            else:
                wb = 1.0 - (g - lo) / t1
        if t2 <= 0.0:
            wp = 1.0 if g > fp else 0.0
        else:
            lo = fp - t2 * 0.5
            hi = fp + t2 * 0.5
            if g >= hi:
                wp = 1.0
            elif g <= lo:
                wp = 0.0
            else:
                wp = (g - lo) / t2
        wf = 1.0 - wb - wp
        if wf < 0.0:
            s = wb + wp
            if s <= 0.0:
                return 0.0, 1.0, 0.0
            return wb / s, 0.0, wp / s
        return wb, wf, wp

#================================================================================================================================#
