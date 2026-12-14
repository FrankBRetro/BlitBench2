"""Prototype: masked cube bobs for BlitBench 2 - each hall-of-mirrors variant (FXLAB effects 24-32) rendered as
normal, its cube region (128 x 140) drawn at half size (64 x 70) and kept as 64
frames (every 4th: one full turn), a mask where the pixel isn't 0. Then as many bobs as the screen holds, each its
own frame of the turn, on breathing ellipses, drawn far to near: what the STE and A500 would draw (4 planes).
(C) 2026 Francis C Bullen - MIT licence"""
import sys, os, math
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(here))
import numpy as np
from PIL import Image
import fx_mirror as MI
for k in MI.SCALE: MI.SCALE[k] *= 0.5                       # (drawn at half size: 64 x 70, the bob)
MI.FRS = {k: MI.frames(k) for k in MI.SHAPES}
NS, STR, WARM = 64, 4, 256
NBOB = int(sys.argv[1]) if len(sys.argv) > 1 else 24
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
pals = {}
MI._data(lambda *a: None, lambda name, ws, *a: pals.__setitem__(name, list(ws)), lambda *a, **k: None)
def store(m):
    mode, shape = MI.MODE[m]
    sh = MI.model(mode, WARM + NS * STR, shape)
    return [sh[WARM + i * STR][65:135, 128:192] for i in range(NS)]                                        # 64 frames of 70 x 64
def pos(t, k):
    r = 160 + (96 * math.sin(2 * math.pi * ((t * 3 + k * 32) & 255) / 256))
    a = 2 * math.pi * ((t * 2 + k * 256 // NBOB) & 255) / 256
    x = 128 + int(124 * math.cos(a) * r / 256); y = 65 + int(70 * math.sin(a) * r / 256)
    return x, y, r
def run(m, nfr=96):
    S = store(m); P = np.array([rgbw(w) for w in pals[MI.PALS[m]]], np.uint8)
    P[0] = (0, 0, 0)
    imgs = []
    for t in range(nfr):
        scr = np.zeros((200, 320), np.uint8)
        bl = sorted((pos(t, k) + (k,) for k in range(NBOB)), key=lambda b: b[2])    # far (small r) first
        for x, y, r, k in bl:
            s = S[((t >> 1) + k * 5) % NS]
            x0, y0 = max(0, x), max(0, y); x1, y1 = min(320, x + 64), min(200, y + 70)
            sub = s[y0 - y:y1 - y, x0 - x:x1 - x]
            v = scr[y0:y1, x0:x1]; scr[y0:y1, x0:x1] = np.where(sub > 0, sub, v)
        imgs.append(Image.fromarray(P[scr]).resize((640, 400), Image.NEAREST))
    return imgs
if __name__ == '__main__':
    od = os.path.join(here, 'cubebobs'); os.makedirs(od, exist_ok=True)
    sheet = Image.new('RGB', (3 * 640, 3 * 400))
    for m in range(9):
        im = run(m)
        im[0].save(os.path.join(od, 'cubebobs_%d.gif' % (24 + m)), save_all=True, append_images=im[1:], duration=40, loop=0)
        sheet.paste(im[40], ((m % 3) * 640, (m // 3) * 400))
        print(m, MI.NAMES[m], flush=True)
    sheet.save(os.path.join(od, 'cubebobs_all.png'))
