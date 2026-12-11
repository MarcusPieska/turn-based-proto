#================================================================================================================================#
#=> - Lifted cast-shadow bake (white=lit, black=shadow, magenta key) -
#================================================================================================================================#

import numpy as np

from sprite_sheet.bake_base import BakePlugin
from sprite_sheet.lift_paint import LiftPainter, ShadowMap
import sprite_sheet.sprite_c as sc

#================================================================================================================================#
#=> - Plugin -
#================================================================================================================================#

class ShadowBake (BakePlugin):
    def __init__ (self, lift_px=1.0, light_dir=None):
        self.m_paint = LiftPainter(lift_px)
        self.m_sh = ShadowMap(light_dir, lift_px)

    def name (self):
        return "shadow"

    def bake (self, height, mask, layout, keep=None):
        keep_m = mask if keep is None else keep
        sh = self.m_sh.foot_shadow(height, mask)
        shade = sc.scalar_foot(sh, mask, invert=True)
        if shade is None:
            th, tw = height.shape
            shade = np.zeros((th, tw, 4), dtype=np.uint8)
            g = np.clip(np.rint((1.0 - sh) * 255.0), 0, 255).astype(np.uint8)
            on = mask > 0
            shade[on, 0] = g[on]
            shade[on, 1] = g[on]
            shade[on, 2] = g[on]
            shade[on, 3] = 255
        return self.m_paint.paint_map(height, keep_m, layout, shade, rim=False)

#================================================================================================================================#
