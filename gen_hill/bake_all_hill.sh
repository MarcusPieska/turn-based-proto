#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

# Noise config tool. Not run here. Tune and save named configs to rect_noise_configs/*.cfg:
#   python3 rect_noise_view.py
# The bakes use the configs named by NOISE_CFG_S1, NOISE_CFG_S2 and NOISE_CFG_S4 in header.py (NOISE_CFGS lists all three).

python3 map_bake.py
python3 lip_bake.py
python3 mate_bake.py
python3 mate_map_bake.py
python3 container_bake.py
python3 s2s1_bake.py
python3 s4s2_bake.py
python3 s4s1_bake.py
python3 s4s1d_bake.py
python3 lift_bake.py

# Testing tools. Not run here. None take arguments; the window holds the options.
#   python3 map_view.py        2x2 of a saved tile map. Map, atomic, and super grids.
#   python3 container_view.py  Container sheet. Click toggles a super. Size, lips, s2 to s1.
#   python3 lift_view.py       Projected sheet, one size. Click toggles a whole super. Tile and super grids, Z-lift borders.
#   python3 mix_view_hills.py  Mixed sheets. Click one tile. 2x2 is s2, 4x4 is s4. Skip hides s1 or s4. Recursive s2 down to s1.
#   python3 mix_view_mtn.py    Mountains on flat land. Click one tile. 2x2 is s2, 4x4 is s4.
