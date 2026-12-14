"""Prototype: intersecting shade bobs, cleared every frame - each bob adds its level into the 4 planes (the
blitter carry: 2 blits a plane), so where they overlap they add up; each bob a disc ANDed with a halftone that
turns (HOP 3), so the overlaps shimmer. (C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D
W, H = 320, 200
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
pal = [D.ste(5, 0, 25)]
for i in range(1, 16):
    t = i / 15
    pal.append(D.ste(255 * min(1, t * 1.5), 255 * max(0, t * 1.7 - 0.7), 120 * (1 - t) + 255 * max(0, t * 3 - 2)))
P16 = np.array([rgbw(w) for w in pal], np.uint8)
R = 36
gy, gx = np.mgrid[0:2 * R, 0:2 * R]
dist = np.hypot(gx - R + 0.5, gy - R + 0.5) / R
rings = [dist < r for r in (1.0, 0.72, 0.42)]             # a bob: 3 nested discs, each one more level (3 adds)
fr = []
for f in range(100):
    val = np.zeros((H, W), int)                            # (cleared every frame)
    ht = np.roll(np.roll(np.array(D.BAY16) < 160, f % 16, 1), (f // 2) % 16, 0)
    for b in range(5):
        t = f * 0.06
        cx = int(160 + 105 * math.sin(t * (1 + 0.23 * b) + b * 1.3)); cy = int(100 + 55 * math.sin(t * (1.4 + 0.17 * b) + b * 2.1))
        y0, x0 = cy - R, cx - R
        hy = (np.arange(y0, y0 + 2 * R) % 16)[:, None]; hx = (np.arange(x0, x0 + 2 * R) % 16)[None, :]
        for k, ring in enumerate(rings):
            m = ring & (ht[hy, hx] if k == 0 else True)    # the outer ring through the turning halftone
            val[y0:y0 + 2 * R, x0:x0 + 2 * R] += 2 * m
    val = np.minimum(val, 15)                              # (on the STE: saturate, or let it wrap round)
    fr.append(Image.fromarray(P16[val]).resize((640, 400), Image.NEAREST))
fr[0].save('shadebobs2.gif', save_all=True, append_images=fr[1:], duration=40, loop=0)
fr[40].save('shadebobs2.png')
