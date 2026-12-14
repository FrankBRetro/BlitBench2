import sys, numpy as np
from PIL import Image
from hamcfg import *
import ref
def pal_for(c, cop, ft, eff):
    lines = []
    if eff == 3:
        P = paltab(c); pal = [ref.colw(c, P[(i * (256 // c.NCOL) + ft * 2) & 255]) for i in range(c.NCOL)]
        return [pal] * 200
    cur = [[0, 0, 0] for _ in range(c.NCOL)]
    for y in range(200):
        for k, w in enumerate(cop['col'][y]):
            if w is not None: cur[k] = ref.colw(c, w)
        lines.append([list(v) for v in cur])
    return lines
if __name__ == '__main__':
    aga = int(sys.argv[1]); eff = int(sys.argv[2]); n = int(sys.argv[3])
    c = Cfg(aga); S = ref.State(c); S.effect_init(eff); ims = []
    for ft in range(n):
        b = ft & 1; S.frame(eff, ft, b)
        img = ref.decode(c, S.scr[b], pal_for(c, S.cop[b], ft, eff), S.cop[b]['con1'] if eff == 4 else None)
        ims.append(Image.fromarray(img).resize((640, 400), Image.NEAREST))
    ims[-1].save('/tmp/ref_%d_%d.png' % (aga, eff))
    if n > 1: ims[0].save('/tmp/ref_%d_%d.gif' % (aga, eff), save_all=True, append_images=ims[1:], duration=40, loop=0)
