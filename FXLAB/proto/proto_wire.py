"""Wireframe prototypes (pixel-level models of the blits): smudge lines whose halftone RAM holds the brush -
1, 2 or 3 pixels wide by depth, the colour by depth; then the same object drawn without erasing: (a) plane
trails - each frame one plane cleared and the object drawn into it, the palette turned so the newest is
brightest; (b) light painting - each line ADDED into the 4 planes (the shade-bob carry), and a halftone-masked
'minus one' each frame so the trails fade. (C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D
import fx_mesh as M
W, H = 320, 200
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
def im(idx, pal): return Image.fromarray(np.array([rgbw(w) for w in pal], np.uint8)[idx]).resize((640, 400), Image.NEAREST)
def save(fr, name, d=40): fr[0].save(name, save_all=True, append_images=fr[1:], duration=d, loop=0)

V, F, N = M.torus(14, 8, 1.0, 0.42)
E = set()
for q, h in F:
    for k in range(4):
        a, b = q[k], q[(k + 1) % 4]
        E.add((min(a, b), max(a, b)))
E = sorted(E)
def project(i, nf):
    a = 2 * math.pi * i / nf
    R = M.rotm(1.0 + 0.4 * math.sin(a), a, 2 * a)
    Wc = V @ R.T + np.array([0, 0, 4.2])
    P = [(160 + 190 * w[0] / w[2], 100 + 190 * w[1] / w[2]) for w in Wc]
    return P, Wc[:, 2]
def line_pixels(x0, y0, x1, y1):
    """the pixels a line lights (one a row if steep, one a column if not), and whether it is steep"""
    dx, dy = x1 - x0, y1 - y0; n = int(max(abs(dx), abs(dy))) + 1
    return [(int(round(x0 + dx * t / max(1, n - 1))), int(round(y0 + dy * t / max(1, n - 1)))) for t in range(n)], abs(dy) >= abs(dx)
BRUSH = {1: [0], 2: [0, 1], 3: [-1, 0, 1]}            # the halftone's 16 masks: 1, 2 or 3 pixels from the chosen one
def draw(bm, P, z, edges, mode):
    zmin, zmax = z.min(), z.max()
    order = sorted(edges, key=lambda e: -(z[e[0]] + z[e[1]]))      # far to near
    for a, b in order:
        d = ((z[a] + z[b]) / 2 - zmin) / (zmax - zmin + 1e-9)      # 0 near .. 1 far
        pix, steep = line_pixels(*P[a], *P[b])
        w = 3 if d < 0.33 else (2 if d < 0.66 else 1)               # the brush: a halftone set a line
        c = max(1, int(round(15 - 13 * d)))                         # the colour: the planes' OR / AND NOT
        for x, y in pix:
            for o in BRUSH[w]:
                X, Y = (x + o, y) if steep else (x, y + o)
                if 0 <= X < W and 0 <= Y < H: mode(bm, X, Y, c)

# ---- 1. depth: colour and brush by depth, cleared each frame
pal = [D.ste(*(int(v * t) for v in (120, 220, 255))) for t in [0] + [((i - 1) / 14) ** 1.2 for i in range(1, 16)]]
def setc(bm, x, y, c): bm[y, x] = c
fr = []
for i in range(80):
    P, z = project(i, 80); bm = np.zeros((H, W), int); draw(bm, P, z, E, setc); fr.append(im(bm, pal))
save(fr, 'wire_depth.gif')

# ---- 2. plane trails: frame f clears plane f & 3 and ORs the object into it (one colour); the palette turns
# so a pixel's colour is that of its newest plane: 4 echoes for one plane's clear a frame
def palette_for(f):
    out = []
    for i in range(16):
        age = None
        for k in range(4):                                         # k frames ago: plane (f - k) & 3
            if i >> ((f - k) & 3) & 1: age = k; break
        out.append(0 if age is None else D.ste(*(int(v * (1 - age / 4.5)) for v in (255, 140, 60))))
    return out
planes = np.zeros((4, H, W), np.uint8); fr = []
def orp(bm, x, y, c): bm[y, x] = 1
for i in range(80):
    p = i & 3; planes[p][:] = 0
    P, z = project(i, 80); draw(planes[p], P, z, E, orp)
    idx = planes[0] | planes[1] << 1 | planes[2] << 2 | planes[3] << 3
    fr.append(im(idx, palette_for(i)))
save(fr, 'wire_trails.gif')

# ---- 3. light painting: lines into a work plane, ADDED to the 4-plane value (saturating carry); then each frame
# a 'minus one' through a 1-in-4 halftone that scrolls, so old trails fade unevenly, like phosphor
pal = []
for i in range(16):
    t = i / 15
    pal.append(D.ste(255 * min(1, t * 1.8) ** 1.2, 255 * max(0, t * 1.6 - 0.4), 255 * max(0, t * 2 - 1) + 70 * t))
val = np.zeros((H, W), int); fr = []
VC = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)   # (a cube and its star: fewer lines)
EC = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count('1') == 1]
VS = np.vstack([VC, 1.9 * np.eye(3), -1.9 * np.eye(3)])
ES = EC + [(8 + k, j) for k in range(6) for j in range(8) if (VC[j] * VS[8 + k] > 0).any() and abs(VC[j] @ VS[8 + k]) > 1]
def project2(i, nf):
    a = 2 * math.pi * i / nf
    R = M.rotm(a, 2 * a + 0.3, 0.5 * math.sin(a))
    Wc = VS @ R.T * 0.75 + np.array([0, 0, 4.2])
    return [(160 + 190 * w[0] / w[2], 100 + 190 * w[1] / w[2]) for w in Wc], Wc[:, 2]
for i in range(120):
    m = np.zeros((H, W), np.uint8)
    P, z = project2(i, 120); draw(m, P, z, ES, orp)
    val = np.minimum(15, val + 2 * m)                              # (two adds: brighter where it passes)
    dec = (np.array(D.BAY4)[(np.arange(H)[:, None] + i) & 3, np.arange(W)[None, :] & 3] < 8)
    val = np.where(dec & (val > 0), val - 1, val)
    fr.append(im(val, pal))
save(fr, 'wire_glow.gif')
sheet = Image.new('RGB', (1950, 400))
for k, n in enumerate(('wire_depth.gif', 'wire_trails.gif', 'wire_glow.gif')):
    g = Image.open(n); g.seek(60); sheet.paste(g.convert('RGB'), (k * 650, 0))
sheet.save('wire_sheet.png')
print('edges', len(E))
