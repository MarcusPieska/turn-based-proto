#================================================================================================================================#
#=> - Lifted face-shade bake (N·L grayscale, magenta key) -
#================================================================================================================================#

import numpy as np

from sprite_sheet.bake_base import BakePlugin
from sprite_sheet.lift_paint import LiftPainter, FaceLit
import sprite_sheet.sprite_c as sc

#================================================================================================================================#
#=> - Plugin -
#================================================================================================================================#

class ShadeBake (BakePlugin):
    def __init__ (self, lift_px=1.0, light_dir=None, intensity=None):
        self.m_paint = LiftPainter(lift_px)
        self.m_lit = FaceLit(light_dir, lift_px, intensity)

    def name (self):
        return "face_shade"

    def bake (self, height, mask, layout, keep=None):
        m2 = mask
        keep_m = mask if keep is None else keep
        sh = self.m_lit.foot_shade(height, m2)
        shade = sc.scalar_foot(sh, m2, invert=False)
        if shade is None:
            th, tw = height.shape
            shade = np.zeros((th, tw, 4), dtype=np.uint8)
            g = np.clip(np.rint(sh * 255.0), 0, 255).astype(np.uint8)
            on = m2 > 0
            shade[on, 0] = g[on]
            shade[on, 1] = g[on]
            shade[on, 2] = g[on]
            shade[on, 3] = 255
        return self.m_paint.paint_map(height, keep_m, layout, shade, rim=False)

#================================================================================================================================#
