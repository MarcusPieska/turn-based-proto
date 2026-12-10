#================================================================================================================================#
#=> - CLI: python -m sprite_sheet [cfg] [gsize] -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import rect_noise_cfg as rcfg
from sprite_sheet.sheet_bake import SpriteSheetBaker

#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

def main (argv):
    cfg = rcfg.DEFAULT_NAME
    gsize = 1
    if len(argv) > 1 and argv[1].strip():
        cfg = argv[1].strip()
    if len(argv) > 2 and argv[2].strip():
        gsize = int(argv[2].strip())
    baker = SpriteSheetBaker(cfg_name=cfg, gsize=gsize)
    paths = baker.bake_sheet()
    for p in paths:
        print("wrote %s" % p)
    print("out %s" % baker.m_out)
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#================================================================================================================================#
