#================================================================================================================================#
#=> - Paths -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG_ROOT = "/home/w/Projects/img-content"
OUT_ROOT = os.path.join(IMG_ROOT, "mtn")
NOISE_PATH = os.path.join(IMG_ROOT, "noise_base.png")
TEX_ROOT = IMG_ROOT
SAVE_DIR = os.path.join(OUT_ROOT, "saves")

#================================================================================================================================#
#=> - Tile / UI -
#================================================================================================================================#

TILE_W = 100
TILE_H = 50
TILE_DX = TILE_W // 2
TILE_DY = TILE_H // 2
MAGENTA = (255, 0, 255, 255)

EDIT_S = 14
PREV_S = 2
EDIT_W = TILE_W * EDIT_S
EDIT_H = TILE_H * EDIT_S
PREV_W = TILE_W * PREV_S
PREV_H = TILE_H * PREV_S

#================================================================================================================================#
#=> - 1 Noise -
#================================================================================================================================#

NOISE_CX = 800.0
NOISE_CY = 400.0
NOISE_RAD = 50.0
NOISE_RAD_MIN = 10.0
NOISE_RAD_MAX = 400.0

#================================================================================================================================#
#=> - 2 Overlay -
#================================================================================================================================#

PEAK_X = TILE_W * 0.5
PEAK_Y = TILE_H * 0.5
ANCHOR_DIAMOND = "diamond"
ANCHOR_ROUND_DIAMOND = "round_diamond"
ANCHOR_MIN_ELLIPS = "min_ellips"
ANCHOR_MAX_ELLIPS = "max_ellips"
ANCHOR_NS_ELLIPS = "ns_ellips"
ANCHOR_MODE = ANCHOR_DIAMOND
ANCHOR_LAB_DIAMOND = "Diamond Anchors"
ANCHOR_LAB_ROUND_DIAMOND = "Round Diamond Anchors"
ANCHOR_LAB_MIN_ELLIPS = "Min Ellips Anchors"
ANCHOR_LAB_MAX_ELLIPS = "Max Ellips Anchors"
ANCHOR_LAB_NS_ELLIPS = "NS Ellips Anchors"
ANCHOR_ORDER = (
    ANCHOR_DIAMOND, ANCHOR_ROUND_DIAMOND, ANCHOR_MIN_ELLIPS, ANCHOR_MAX_ELLIPS, ANCHOR_NS_ELLIPS)
ANCHOR_LABS = {
    ANCHOR_DIAMOND: ANCHOR_LAB_DIAMOND,
    ANCHOR_ROUND_DIAMOND: ANCHOR_LAB_ROUND_DIAMOND,
    ANCHOR_MIN_ELLIPS: ANCHOR_LAB_MIN_ELLIPS,
    ANCHOR_MAX_ELLIPS: ANCHOR_LAB_MAX_ELLIPS,
    ANCHOR_NS_ELLIPS: ANCHOR_LAB_NS_ELLIPS,
}
ROUND_CORNER_F = 0.25

CURVE_DIR = os.path.join(ROOT, "curves")
CURVE_DEFAULT = "linear"
CURVE_EXT = ".mtnline"
CURVE_CANVAS_W = 800
CURVE_CANVAS_H = 400
CURVE_HIT = 8.0

#================================================================================================================================#
#=> - 3 Border -
#================================================================================================================================#

BORDER_DIR = os.path.join(ROOT, "borders")
BORDER_DEFAULT = "flat"
BORDER_EXT = ".mtnborder"

#================================================================================================================================#
#=> - 4 Lift -
#================================================================================================================================#

LIFT_SCALE = 0.30
LIFT_SCALE_MIN = 0.05
LIFT_SCALE_MAX = 1.0
LIFT_LX = 3.0
LIFT_LY = 0.5
LIFT_LZ = 2.0
LIGHT_DISTANCE_MULT = 20.0
LIGHT_INTENSITY = 1.2
DEF_LIGHT_DIR = (1.0, 0.5, 2.0)

#================================================================================================================================#
#=> - 5 Regions -
#================================================================================================================================#

COL_BASE = (70, 140, 70)
COL_FACE = (140, 95, 55)
COL_PEAK = (245, 245, 245)
REG_BF = 40
REG_FP = 175
REG_TBF = 30
REG_TFP = 15
SHADOW_DARK = 0.75
SHADOW_DARK_MIN = 0.0
SHADOW_DARK_MAX = 1.0

#================================================================================================================================#
#=> - 6 Texture -
#================================================================================================================================#

TEX_CON = 1.5
TEX_BRI = 0.0
TEX_CON_MIN = 0.2
TEX_CON_MAX = 3.0
TEX_BRI_MIN = -1.0
TEX_BRI_MAX = 1.0
TEX_TILE = 1.0 

#================================================================================================================================#
