#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 map_bake.py
python3 lip_bake.py
python3 mate_bake.py
python3 mate_map_bake.py
python3 container_bake.py
