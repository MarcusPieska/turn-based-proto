#================================================================================================================================#
#=> - Paths -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import os

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG_ROOT = "/home/w/Projects/img-content"
OUT_ROOT = os.path.join(IMG_ROOT, "hill")
NOISE_PATH = os.path.join(IMG_ROOT, "noise_base.png")
TEX_ROOT = IMG_ROOT
SAVE_DIR = os.path.join(OUT_ROOT, "saves")
SET_DIR = os.path.join(OUT_ROOT, "sets")

#================================================================================================================================#
#=> - Tile / UI -
#================================================================================================================================#

UNIT_W = 100
UNIT_H = 50
TILE_W = UNIT_W
TILE_H = UNIT_H
TILE_DX = UNIT_W // 2
TILE_DY = UNIT_H // 2
SPRITE_SIZE = 1
SPRITE_SIZES = (1, 2)
MAGENTA = (255, 0, 255, 255)

EDIT_S = 14
PREV_S = 2
EDIT_W = UNIT_W * EDIT_S
EDIT_H = UNIT_H * EDIT_S
PREV_W = UNIT_W * PREV_S
PREV_H = UNIT_H * PREV_S

#================================================================================================================================#
#=> - 1 Noise -
#================================================================================================================================#

NOISE_CX = 800.0
NOISE_CY = 400.0
NOISE_RAD = 250.0
NOISE_RAD_MIN = 10.0
NOISE_RAD_MAX = 400.0
NOISE_CFG_S1 = "s1-tuned-v2"
NOISE_CFG_S2 = "s2-tuned-v2"
NOISE_CFG_S4 = "s4-tuned-v2"
NOISE_CFGS = ((1, NOISE_CFG_S1), (2, NOISE_CFG_S2), (4, NOISE_CFG_S4))

#================================================================================================================================#
#=> - 2 Overlay -
#================================================================================================================================#

PEAK_X = UNIT_W * 0.5
PEAK_Y = UNIT_H * 0.5
ANCHOR_DIAMOND = "diamond"
ANCHOR_ROUND_DIAMOND = "round_diamond"
ANCHOR_MIN_ELLIPS = "min_ellips"
ANCHOR_MAX_ELLIPS = "max_ellips"
ANCHOR_NS_ELLIPS = "ns_ellips"
ANCHOR_MODE = ANCHOR_MIN_ELLIPS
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
CURVE_DEFAULT = "plateau1"
CURVE_EXT = ".mtnline"
CURVE_CANVAS_W = 800
CURVE_CANVAS_H = 400
CURVE_HIT = 8.0

#================================================================================================================================#
#=> - 3 Border -
#================================================================================================================================#

BORDER_DIR = os.path.join(ROOT, "borders")
BORDER_DEFAULT = "round2"
BORDER_EXT = ".mtnborder"
HEIGHT_SMOOTH_R = 1
HEIGHT_SMOOTH_N = 2

#================================================================================================================================#
#=> - 4 Lift -
#================================================================================================================================#

LIFT_SCALE = 0.04
LIFT_SCALE_MIN = 0.02
LIFT_SCALE_MAX = 0.50
BORDER_LIFT = 0.30
BORDER_LIFT_MIN = 0.02
BORDER_LIFT_MAX = 0.50
LIFT_LX = 3.0
LIFT_LY = 0.5
LIFT_LZ = 2.0
LIFT_PAD = 3
LIGHT_DISTANCE_MULT = 20.0
LIGHT_INTENSITY = 1.2
DEF_LIGHT_DIR = (1.0, 0.5, 2.0)

#================================================================================================================================#
#=> - 5 Regions -
#================================================================================================================================#

COL_BASE = (70, 140, 70)
COL_FACE = (140, 95, 55)
COL_PEAK = (245, 245, 245)
REG_BF = 125
REG_FP = 255
REG_TBF = 62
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
#=> - Mate map -
#================================================================================================================================#

MATE_DIR = os.path.join(ROOT, "mates")
MATE_DEFAULT = "board4"
MATE_EXT = ".mtnmate"
MATE_N = 4
MATE_PREVIEW_N = 8
MATE_N_BIT = 1
MATE_E_BIT = 2
MATE_S_BIT = 4
MATE_W_BIT = 8
MATE_BITS = (MATE_N_BIT, MATE_E_BIT, MATE_S_BIT, MATE_W_BIT)
MATE_LABS = ("N", "E", "S", "W")

#================================================================================================================================#
#=> - Sets -
#================================================================================================================================#

SET_MAX = 16

#================================================================================================================================#
#=> - Suppression gradients -
#================================================================================================================================#

GRAD_DIR = os.path.join(OUT_ROOT, "grads-s1")
GRAD_DIR_S2 = os.path.join(OUT_ROOT, "grads-s2")
GRAD_DIR_S4 = os.path.join(OUT_ROOT, "grads-s4")
GRAD_SCALE_DIRS = ((1, GRAD_DIR), (2, GRAD_DIR_S2), (4, GRAD_DIR_S4))
GRAD_EXT = ".png"
GRAD_N = MATE_N
GRAD_OUTER = "outer"
GRAD_INNER = "inner"
GRAD_NWSE = "linear_nwse"
GRAD_NESW = "linear_nesw"
GRAD_ALL = (GRAD_OUTER, GRAD_INNER, GRAD_NWSE, GRAD_NESW)

#================================================================================================================================#
