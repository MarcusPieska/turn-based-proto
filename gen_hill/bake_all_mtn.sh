#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 mtn_bake.py
python3 sheet_inv.py sprite_sheets_mtn
