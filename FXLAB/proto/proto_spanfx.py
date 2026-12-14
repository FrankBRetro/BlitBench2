"""Prototype: what span rows open up - FXLAB's filled hall of mirrors (the large cube's 17 recorded frames) drawn a row
at a time with a twist per row, on a background. Each a GIF in cubebobs/: ghost (a screen-door pattern per row - the
A500's BLTADAT, the STE's halftone - fading through 4 x 4 Bayer levels), wobble (a shift per row), xor (the rows XORed
on: overlaps glenz), reflect (squash and stretch by repeated / skipped rows, a reflection drawn bottom up through a
50% screen door), iris (each span clipped to a circle), relight (smudge: light levels through the halftone RAM, the
light moving); smudge ideas: shimmer (the halftone RAM turned every frame inside each face, as dense as
its light), sheen (a light band sweeping across each row, the halftone turning levels into dots). The cubes on sinus
paths, any pixel; the large cube a full turn of 32 frames. (C) 2026 Francis C Bullen - MIT licence"""
import sys, os, math
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(here), 'cubebob')); sys.path.insert(0, os.path.dirname(here))
import numpy as np
from PIL import Image
import cb_data as C
import fx_mirror as MI
NLF = 32                                           # the large cube: a full turn, 32 frames (every 8th), no ping-pong
_cache = os.path.join(here, 'cubebobs', 'large32.npy')
if os.path.exists(_cache): F = list(np.load(_cache))
else:
    _sh = MI.model(0, C.WARM + NLF * 8, 'cube')
    F = [_sh[C.WARM + i * 8][MI.RY0:MI.RY0 + 140, MI.RX0:MI.RX0 + 128].copy() for i in range(NLF)]
    os.makedirs(os.path.dirname(_cache), exist_ok=True); np.save(_cache, np.array(F))
BAY = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
def stepal():
    import fx_mirror as MI
    p = C.palette(24)
    bg = [(0, 0, 0)] + [(10 + 6 * i, 14 + 9 * i, 40 + 16 * i) for i in range(7)]
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return np.array(bg + [(n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15)) for w in p[8:]], np.uint8)
P = stepal()
yy, xx = np.mgrid[0:200, 0:320]
BG = (1 + ((xx + yy) // 24) % 7).astype(np.uint8)          # diagonal stripes, colours 1-7
BG[(yy // 8 + xx // 8) % 2 == 0] = np.clip(BG[(yy // 8 + xx // 8) % 2 == 0] - 1, 1, 7)
def spans(im):
    out = []
    for r in range(im.shape[0]):
        nz = np.nonzero(im[r])[0]
        out.append(None if not len(nz) else (int(nz[0]), int(nz[-1]) + 1))
    return out
SP = [spans(f) for f in F]
def frame_of(t, k): return ((t >> 1) + 7 * k) & (NLF - 1)            # (a full turn every 64 frames)
NCUBE = 5
def place(t, k):                                    # sinus paths: any pixel in x
    return (96 + int(round(96 * math.sin(2 * math.pi * (t * 2 + k * 51) / 256))),
            30 + int(round(30 * math.sin(2 * math.pi * (t * 3 + k * 83) / 256))))
def row(scr, y, x, src, mode, pat=None):
    """one span: src the row's pixels; mode: copy / xor / or; pat: the screen-door mask (bool) or None"""
    if not (0 <= y < 200): return
    a, b = max(0, x), min(320, x + len(src)); s = src[a - x:b - x]
    if b <= a: return
    d = scr[y, a:b]
    if mode == 'xor': v = d ^ s
    else: v = s
    if pat is not None: v = np.where(pat[a:b], v, d)
    scr[y, a:b] = v
def run(fx, nfr=128):
    imgs = []
    for t in range(nfr):
        scr = BG.copy()
        for k in range(NCUBE):
            f = frame_of(t, k); im = F[f]; sp = SP[f]; x0, y0 = place(t, k)
            if fx == 'reflect':
                # a bounce: squash near the floor (rows skipped), the reflection below the floor line bottom up
                ph = (t * 3 + k * 40) % 128; h = abs(math.sin(math.pi * ph / 128))
                sq = 0.6 + 0.4 * min(1, h * 3); y0 = int(150 - 140 * sq - 60 * h)
                rows = [int(r / sq) for r in range(int(140 * sq))]
                for i, r in enumerate(rows):
                    if sp[r] is None: continue
                    a, b = sp[r]; row(scr, y0 + i, x0 + a, im[r, a:b], 'copy')
                    yr = 2 * 150 - (y0 + i)           # the reflection: the same row, upside down, 50% screen door
                    if yr >= 150: row(scr, yr, x0 + a, im[r, a:b], 'copy', pat=((np.arange(320) + yr) % 2 == 0))
                continue
            for r in range(140):
                if sp[r] is None: continue
                a, b = sp[r]; src = im[r, a:b].copy(); y = y0 + r; x = x0 + a
                if fx == 'ghost':
                    lvl = int(8 + 8 * math.sin(2 * math.pi * (t + k * 25) / 96))      # 0-16: the Bayer level
                    pat = BAY[y & 3][np.arange(320) & 3] < lvl
                    row(scr, y, x, src, 'copy', pat=pat)
                elif fx == 'wobble':
                    sh = int(round(7 * math.sin(r * 0.14 + t * 0.25 + k)))
                    row(scr, y, x + sh, src, 'copy')
                elif fx == 'xor':
                    row(scr, y, x, src, 'xor')
                elif fx == 'iris':
                    cx, cy = 160, 100; rad = 40 + 90 * abs(math.sin(math.pi * t / 128))
                    dy = y - cy
                    if abs(dy) >= rad: continue
                    hw = int(math.sqrt(rad * rad - dy * dy)); ca, cb = max(x, cx - hw), min(x + (b - a), cx + hw)
                    if cb > ca: row(scr, y, ca, src[ca - x:cb - x], 'copy')
                elif fx == 'shimmer':
                    xs = np.arange(x, x + len(src)); lvl = (src.astype(int) - 8) * 2 + 1
                    pat = BAY[(y + t) & 3][(xs + (t >> 1)) & 3]                   # the halftone RAM turned each frame
                    v = np.where(pat * 2 < lvl, 15, np.maximum(8, src.astype(int) - 3)).astype(np.uint8)
                    v[src == 0] = 0; v[src == 15] = 15
                    row(scr, y, x, v, 'copy')
                elif fx == 'sheen':
                    xs = np.arange(len(src)) + a; g = (np.cos(2 * math.pi * (xs / 128.0 - t / 64.0)) * 0.5 + 0.5)
                    lv = np.clip((src.astype(int) - 8) + 6 * g - 2, 0, 7)              # a light band across the rows
                    hi = np.floor(lv).astype(int); fr = ((lv - hi) * 16).astype(int)
                    d = BAY[y & 3][(np.arange(x, x + len(src))) & 3] < fr
                    v = (8 + np.minimum(7, hi + d)).astype(np.uint8); v[src == 0] = 0
                    row(scr, y, x, v, 'copy')
                elif fx == 'relight':
                    lv = (src.astype(int) - 8) * 2                                  # the light level of the face
                    lx = 160 + 150 * math.sin(2 * math.pi * t / 128)                # a light moving left and right
                    xs = np.arange(x, x + len(src))
                    lv = lv + (10 - np.abs(xs - lx) / 8).clip(-6, 10)
                    lv = lv.clip(0, 30)
                    hi = (lv / 2).astype(int); fr = ((lv % 2) * 8).astype(int)     # two levels mixed by the halftone
                    d = BAY[y & 3][xs & 3] < fr
                    v = (8 + np.minimum(7, hi + d)).astype(np.uint8)
                    v[src == 0] = 0
                    row(scr, y, x, v, 'copy')
        imgs.append(Image.fromarray(P[scr]).resize((640, 400), Image.NEAREST))
    return imgs
if __name__ == '__main__':
    od = os.path.join(here, 'cubebobs'); os.makedirs(od, exist_ok=True)
    names = ['ghost', 'wobble', 'xor', 'reflect', 'iris', 'relight', 'shimmer', 'sheen']
    sheet = Image.new('RGB', (3 * 640, 3 * 400))
    for i, n in enumerate(names):
        im = run(n)
        im[0].save(os.path.join(od, 'spanfx_%s.gif' % n), save_all=True, append_images=im[1:], duration=40, loop=0)
        sheet.paste(im[50], ((i % 3) * 640, (i // 3) * 400)); print(n, flush=True)
    sheet.save(os.path.join(od, 'spanfx_all.png'))
