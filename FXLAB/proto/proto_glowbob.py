"""Wireframe shade bobs (prototype): each frame the object's lines go into a work plane that is ADDED into the
value planes (the blitter carry: XOR, then carry = ~value & carry); the frame N ago is drawn again and SUBTRACTED
(XOR, then borrow = value & borrow), like shade bobs with the last one undrawn: a trail of N frames that never
saturates (count <= N). (a) two objects, 4 planes, N = 7 each (count <= 14); (b) one object, 3 planes (N = 7) and
a filled object in plane 3: the glow ORed over it. (C) 2026 Francis C Bullen - MIT licence"""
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

def line_pixels(x0, y0, x1, y1):
    """the pixels a line lights (one a row if steep, one a column if not), and whether it is steep"""
    dx, dy = x1 - x0, y1 - y0; n = int(max(abs(dx), abs(dy))) + 1
    return [(int(round(x0 + dx * t / max(1, n - 1))), int(round(y0 + dy * t / max(1, n - 1)))) for t in range(n)], abs(dy) >= abs(dx)
def add(V, C):                                 # V: list of bool planes; the blitter's 2 blits a plane
    for p in range(len(V)):
        V[p] = V[p] ^ C; C = ~V[p] & C
    assert not C.any()                         # (never saturates)
def sub(V, B):
    for p in range(len(V)):
        V[p] = V[p] ^ B; B = V[p] & B
    assert not B.any()
VC = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
EC = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count('1') == 1]
VS = np.vstack([VC, 1.9 * np.eye(3), -1.9 * np.eye(3)])
ES = EC + [(8 + k, j) for k in range(6) for j in range(8) if abs(VC[j] @ VS[8 + k]) > 1]
PHI = (1 + 5 ** .5) / 2
VI = np.array([(0, s1, s2 * PHI) for s1 in (-1, 1) for s2 in (-1, 1)], float)
VI = np.vstack([VI, VI[:, [1, 2, 0]], VI[:, [2, 0, 1]]]) / 1.9
EI = [(a, b) for a in range(12) for b in range(a + 1, 12) if abs(np.linalg.norm(VI[a] - VI[b]) - 2 / 1.9) < 1e-6]
def plane_of(Vt, Ed, i, nf, cx, cy, sc, ph):
    a = 2 * math.pi * i / nf + ph
    R = M.rotm(a, 2 * a + 0.3, 0.5 * math.sin(a))
    Wc = Vt @ R.T * 0.75 + np.array([0, 0, 4.2])
    P = [(cx + sc * w[0] / w[2], cy + sc * w[1] / w[2]) for w in Wc]
    m = np.zeros((H, W), bool)
    for a_, b_ in Ed:
        for x, y in line_pixels(*P[a_], *P[b_])[0]:
            if 0 <= x < W and 0 <= y < H: m[y, x] = 1
    return m
def val(V): return sum(V[p].astype(int) << p for p in range(len(V)))
NF = 120; Nn = 7
# (a) two objects circling, each its own add/sub: brighter where they cross
def objs(i):
    t = 2 * math.pi * i / NF
    return [plane_of(VS, ES, i, NF, 160 + 70 * math.cos(t), 100 + 30 * math.sin(2 * t), 150, 0),
            plane_of(VI, EI, i, NF, 160 - 70 * math.cos(t), 100 - 30 * math.sin(2 * t), 190, 1.3)]
pal = [0]
for k in range(1, 16):
    t = min(1.0, k / 9)
    pal.append(D.ste(255 * min(1, t * 1.8) ** 1.2, 255 * max(0, min(1, t * 1.6 - 0.4)), 255 * max(0, min(1, t * 2 - 1)) + 60 * min(1, t)))
V = [np.zeros((H, W), bool) for _ in range(4)]; hist = []; fr = []
for i in range(NF + 2 * Nn):
    if len(hist) == Nn:
        for m in hist.pop(0): sub(V, m)              # the oldest undrawn first
    o = objs(i); hist.append(o)
    for m in o: add(V, m)
    if i >= Nn: fr.append(im(np.minimum(val(V), 15), pal))
save(fr[:NF], 'wirebobs_two.gif')
# (b) 3 planes of glow (N = 7) over a filled ball in plane 3 (a shaded-looking disc moving)
palb = [0] + [D.ste(255 * min(1, k / 7 * 1.6), 255 * max(0, k / 7 * 1.5 - .5), 255 * max(0, k / 7 - .6)) for k in range(1, 8)]
palb += [D.ste(30, 40, 110)] + [D.ste(min(255, 30 + 225 * k / 7), min(255, 40 + 215 * max(0, k / 7 * 1.4 - .4)), min(255, 110 + 145 * k / 7)) for k in range(1, 8)]
yy, xx = np.mgrid[0:H, 0:W]
V = [np.zeros((H, W), bool) for _ in range(3)]; hist = []; fr = []
for i in range(NF + Nn):
    t = 2 * math.pi * i / NF
    if len(hist) == Nn: sub(V, hist.pop(0))
    m = plane_of(VS, ES, i, NF, 160, 100, 200, 0); hist.append(m); add(V, m)
    bx, by = 160 + 90 * math.cos(t * 2), 100 + 50 * math.sin(t * 3)
    ball = (xx - bx) ** 2 + (yy - by) ** 2 < 45 ** 2
    if i >= Nn: fr.append(im(val(V) | (ball.astype(int) << 3), palb))
save(fr[:NF], 'wirebobs_ball.gif')
sheet = Image.new('RGB', (1290, 400))
for k, n in enumerate(('wirebobs_two.gif', 'wirebobs_ball.gif')):
    g = Image.open(n); g.seek(40); sheet.paste(g.convert('RGB'), (k * 650, 0))
sheet.save('wirebobs_sheet.png'); print('ok')
