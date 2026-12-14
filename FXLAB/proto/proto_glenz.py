"""Prototypes: shaded glenz (transparent filled) vectors by the one-blit XOR fill - front faces' light in planes
2-3, back faces' in planes 0-1, the palette mixing the two (16 colours: 4 x 4) over raster bars; and a burning
wireframe - the lines drawn into the 16-level fire as its hottest level each frame.
(C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D
import fx_mesh as M
from proto_xorfill import edges_xor, cascade
W, H = 320, 200
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
def save(fr, name, d=40): fr[0].save(name, save_all=True, append_images=fr[1:], duration=d, loop=0)

# an icosahedron (convex: front faces never overlap each other, nor back faces)
p = (1 + 5 ** 0.5) / 2
V = np.array([(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p),
              (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)], float) / 1.9
F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
     (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
L = np.array([-0.4, -0.6, -0.7]); L /= np.linalg.norm(L)
FRONT = [(0, 0, 0), (70, 200, 255), (140, 230, 255), (230, 250, 255)]       # glass: 3 lights
BACK = [(0, 0, 0), (120, 30, 90), (200, 60, 120), (255, 120, 160)]
def mix(fl, bl, bg):
    """the colour of front level fl over back level bl over the background bg (colour 0's raster)"""
    c = np.array(bg, float)
    if bl: c = 0.5 * c + 0.5 * np.array(BACK[bl])
    if fl: c = 0.62 * c + 0.38 * np.array(FRONT[fl])
    return D.ste(*c)
bars = []
for y in range(400):
    t = y / 400
    k = abs(math.sin(math.pi * y / 40))
    bars.append((int(30 + 60 * k * (0.5 + 0.5 * math.sin(6.28 * t))), int(10 + 40 * k), int(50 + 90 * k * (0.5 + 0.5 * math.cos(6.28 * t)))))
fr = []
for i in range(90):
    a = 2 * math.pi * i / 90
    R = M.rotm(a, 2 * a, 0.7 * math.sin(a))
    Wc = V @ R.T * 1.5 + np.array([0, 0, 4.0])
    P = [(160 + 230 * w[0] / w[2], 100 + 230 * w[1] / w[2]) for w in Wc]
    planes = np.zeros((4, H, W), np.uint8)
    for f in F:
        n = np.cross(Wc[f[1]] - Wc[f[0]], Wc[f[2]] - Wc[f[0]]); n /= np.linalg.norm(n)
        c = Wc[list(f)].mean(0)
        if np.dot(n, Wc[list(f)].mean(0) - Wc.mean(0)) < 0: n = -n         # outward
        front = np.dot(n, c) < 0
        d = np.dot(n if front else -n, -L) * 0.5 + 0.5
        lv = 1 + min(2, int(d ** 1.5 * 3))                                  # 1..3
        base = 2 if front else 0
        for b in range(2):                                                   # its level's bits: those planes
            if lv >> b & 1: edges_xor(planes[base + b], [P[j] for j in f])
    for k in range(4): cascade(planes[k])                                    # 4 blits
    idx = planes[0] | planes[1] << 1 | planes[2] << 2 | planes[3] << 3
    img = np.zeros((H, W, 3), np.uint8)
    for y in range(H):                                                       # (the rasters: colour 0 a line)
        bg = bars[(y + i * 3) % 400]
        P16 = np.array([rgbw(mix(c >> 2, c & 3, bg)) for c in range(16)], np.uint8)
        img[y] = P16[idx[y]]
    fr.append(Image.fromarray(img).resize((640, 400), Image.NEAREST))
save(fr, 'glenz_shaded.gif')

# ---- the burning wireframe: the wire into the fire's planes as level 15 (4 OR blits from the line plane), then
# the fire's averaging blits carry it up and cool it
from proto_wire import project, draw, orp, E
FW, FH = W, H
def add(a, b):
    out = []; c = None
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else np.zeros_like(a[0]); y = b[i] if i < len(b) else np.zeros_like(a[0])
        if c is None: s = x ^ y; c = x & y
        else: t = x ^ y; s = t ^ c; c = (x & y) | (t & c)
        out.append(s)
    out.append(c); return out
def sh(b, dx, dy):
    o = np.zeros_like(b)
    o[:FH - dy if dy else FH, max(0, dx):FW + min(0, dx)] = b[dy:, max(0, -dx):FW - max(0, dx)]
    return o
pal = []
for i in range(16):
    t = i / 15
    pal.append(D.ste(255 * min(1, t * 1.6), 255 * max(0, min(1, t * 2 - 0.6)), 255 * max(0, t * 3 - 2)))
P16 = np.array([rgbw(w) for w in pal], np.uint8)
fire = [np.zeros((FH, FW), np.uint8) for _ in range(4)]; fr = []
for i in range(100):
    m = np.zeros((H, W), np.uint8); Pp, z = project(i, 100); draw(m, Pp, z, E[::2], orp)
    for k in range(4): fire[k] |= m                                          # the wire: hottest
    Lb = [sh(b, 1, 1) for b in fire]; Rb = [sh(b, -1, 1) for b in fire]; Bb = [sh(b, 0, 1) for b in fire]; B2 = [sh(b, 0, 2) for b in fire]
    s = add(add(Lb, Rb), add(Bb, B2))[2:6]
    dec = (np.array(D.BAY4)[(np.arange(FH)[:, None] + i) & 3, np.arange(FW)[None, :] & 3] < 6)
    zero = ~(s[0] | s[1] | s[2] | s[3]) & 1; br = np.ones_like(s[0]); outp = []
    for x in s: outp.append(x ^ br); br = (~x & 1) & br
    fire = [np.where(dec & ~zero.astype(bool), o, x).astype(np.uint8) & 1 for o, x in zip(outp, s)]
    idx = fire[0] | fire[1] << 1 | fire[2] << 2 | fire[3] << 3
    idx = np.where(m, 15, idx)                                               # (the wire on top, crisp)
    fr.append(Image.fromarray(P16[idx]).resize((640, 400), Image.NEAREST))
save(fr, 'wire_fire.gif')
sheet = Image.new('RGB', (1290, 400))
for k, (n, f) in enumerate((('glenz_shaded.gif', 20), ('wire_fire.gif', 70))):
    g = Image.open(n); g.seek(f); sheet.paste(g.convert('RGB'), (k * 650, 0))
sheet.save('glenz_sheet.png')
print('ok')
