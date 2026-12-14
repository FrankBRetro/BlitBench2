"""Prototype: filling by one XOR blit down the screen (Pike et al. p.18 / p.66). The CPU XORs one pixel per
column per edge; then a blit per plane, source = the row above the destination, OP 6 (XOR), going down: each
row reads the row just written, so the XOR carries down and fills between the edge pixels - holes and
overlaps for nothing. (C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
import fx_data as D

W, H = 320, 200
def edges_xor(bm, poly):
    """one pixel per column per edge (x-major): the pixel at the edge's height in the column's middle"""
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if int(round(x0)) == int(round(x1)): continue
        if x0 > x1: x0, y0, x1, y1 = x1, y1, x0, y0
        for x in range(int(round(x0)), int(round(x1))):
            y = y0 + (y1 - y0) * ((x + 0.5) - x0) / (x1 - x0)
            yi = int(math.ceil(y - 0.5))                  # (the first row whose centre is below the edge)
            if 0 <= x < W and 0 <= yi < H: bm[yi, x] ^= 1
def cascade(bm):
    """the blit: row y ^= row y - 1, top to bottom, reading what it has just written"""
    for y in range(1, H): bm[y] ^= bm[y - 1]
    return bm

def star(cx, cy, r1, r2, n, a):
    return [(cx + (r1 if k % 2 == 0 else r2) * math.cos(a + math.pi * k / n),
             cy + (r1 if k % 2 == 0 else r2) * math.sin(a + math.pi * k / n)) for k in range(2 * n)]
def circle(cx, cy, r, n=28): return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
tp = TextPath((0, 0), 'FXLAB', size=60, prop=FontProperties(family='DejaVu Sans', weight='bold'))
glyphs = [g for g in tp.to_polygons() if len(g) > 2]
gx = np.concatenate(glyphs); gc = (gx.min(0) + gx.max(0)) / 2

pal = D.blend_pal([(235, 60, 50), (50, 200, 90), (70, 110, 255), (0, 0, 0)])
def rgb(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
P = np.array([rgb(w) for w in pal], np.uint8)
frames = []
for i in range(72):
    t = 2 * math.pi * i / 72
    planes = np.zeros((3, H, W), np.uint8)
    edges_xor(planes[0], star(160 + 70 * math.sin(t), 100, 80, 34, 5, t * 1.5))
    for r in (70, 50, 30): edges_xor(planes[1], circle(160 + 60 * math.cos(t * 2), 100 + 30 * math.sin(t), r))
    s = 1.3 + 0.4 * math.sin(t * 3); a = 0.35 * math.sin(t)
    for g in glyphs:                                       # the text, turning and breathing
        q = [((x - gc[0]) * s * math.cos(a) - (y - gc[1]) * s * math.sin(a) + 160,
              -((x - gc[0]) * s * math.sin(a) + (y - gc[1]) * s * math.cos(a)) + 100) for x, y in g]
        edges_xor(planes[2], q)
    show = planes.copy()
    if i >= 6: show = np.array([cascade(p.copy()) for p in planes])
    idx = show[0] | (show[1] << 1) | (show[2] << 2)
    frames.append(Image.fromarray(P[idx]).resize((640, 400), Image.NEAREST))
frames[0].save('xorfill.gif', save_all=True, append_images=frames[1:], duration=50, loop=0)
c = Image.new('RGB', (1290, 400)); c.paste(frames[2], (0, 0)); c.paste(frames[20], (650, 0)); c.save('xorfill_two.png')
print('ok')
