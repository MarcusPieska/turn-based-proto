#================================================================================================================================#
#=> - Main -
#================================================================================================================================#

import sys
sys.dont_write_bytecode = True

import grad_lib as gl
from header import GRAD_SCALE_DIRS, GRAD_ALL, UNIT_W, UNIT_H

if __name__ == "__main__":
    paths = gl.save_all()
    print("wrote %d gradients" % len(paths))
    for scale, out_dir in GRAD_SCALE_DIRS:
        print("  s%d  %dx%d  %s" % (scale, UNIT_W * scale, UNIT_H * scale, out_dir))
    for name in GRAD_ALL:
        print(" ", name)

#================================================================================================================================#
