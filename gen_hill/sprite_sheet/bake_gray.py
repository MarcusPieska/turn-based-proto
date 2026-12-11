#================================================================================================================================#
#=> - Grayscale height bake (Z-lifted, magenta key) -
#================================================================================================================================#

import numpy as np

from sprite_sheet.bake_base import BakePlugin
from sprite_sheet.lift_paint import LiftPainter
import sprite_sheet.sprite_c as sc

#================================================================================================================================#
#=> - Plugin -
#================================================================================================================================#

class HeightGrayBake (BakePlugin):
    def __init__ (self, lift_px=1.0):
        self.m_paint = LiftPainter(lift_px)

    def name (self):
        return "height_gray"

    def bake (self, height, mask, layout):
        shade = sc.gray_foot(height, mask)
        if shade is None:
            th, tw = height.shape
            shade = np.zeros((th, tw, 4), dtype=np.uint8)
            g = np.clip(np.rint(np.clip(height, 0, 1) * 255.0), 0, 255).astype(np.uint8)
            on = mask > 0
            shade[on, 0] = g[on]
            shade[on, 1] = g[on]
            shade[on, 2] = g[on]
            shade[on, 3] = 255
        return self.m_paint.paint_map(height, mask, layout, shade, rim=False)

#================================================================================================================================#
