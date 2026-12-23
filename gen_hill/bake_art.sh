#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 art_bake.py "${1:-ex-02-add}"
