#================================================================================================================================#
#=> - Imports -
#================================================================================================================================#

import os

from header import TEX_ROOT

#================================================================================================================================#
#=> - List -
#================================================================================================================================#

def _ok_tex (fn):
    return fn.lower().endswith("_blurred.png")

def list_textures (root=TEX_ROOT):
    paths = []
    if not os.path.isdir(root):
        return paths
    for name in sorted(os.listdir(root)):
        if not name.startswith("texture-"):
            continue
        full = os.path.join(root, name)
        if os.path.isdir(full):
            for fn in sorted(os.listdir(full)):
                if _ok_tex(fn):
                    paths.append(os.path.join(full, fn))
        elif _ok_tex(name):
            paths.append(full)
    return paths

#================================================================================================================================#
