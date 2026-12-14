"""Prototypes from Pike/Guibas/Ingalls (SIGGRAPH'84): rotation by three shears (any angle) and by recursive
subdivision (90 degrees, halftone masks), as the STE blitter would do them. (C) 2026 Francis C Bullen - MIT"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D

PAL = np.array(D.SUNSET, np.uint8)
N = 128
src = D.picture_a()[36:36 + N, 96:96 + N]                    # the sun and the sea: 128 x 128, 4 planes
def big(img, n=N): return Image.fromarray(PAL[img]).resize((n * 2, n * 2), Image.NEAREST)

# ---- three shears: x-shear (a blit a row: skew), y-shear (a blit a run of columns with the same offset:
# end masks), x-shear. |angle| <= 45 here; the 90-degree steps come from pre-turned copies.
def xshear(img, t, out):
    h, w = img.shape; o = np.zeros_like(img); blits = 0
    for y in range(h):
        d = int(round(t * (y - h / 2 + 0.5)))
        if d >= 0: o[y, d:] = img[y, :w - d]
        else: o[y, :w + d] = img[y, -d:]
        blits += 1
    out.append(blits); return o
def yshear(img, s, out):
    h, w = img.shape; o = np.zeros_like(img); runs = 0; last = None
    for x in range(w):
        d = int(round(s * (x - w / 2 + 0.5)))
        if d != last: runs += 1; last = d
        if d >= 0: o[d:, x] = img[:h - d, x]
        else: o[:h + d, x] = img[-d:, x]
    out.append(runs); return o
def rotate(img, a):
    k = int(round(a / (math.pi / 2)))                         # the quarter turn: a pre-turned copy
    img = np.rot90(img, -k); a -= k * math.pi / 2
    pad = np.zeros((N * 2, N * 2), int); pad[N // 2:N // 2 + N, N // 2:N // 2 + N] = img
    cnt = []
    r = xshear(pad, -math.tan(a / 2), cnt); r = yshear(r, math.sin(a), cnt); r = xshear(r, -math.tan(a / 2), cnt)
    return r, cnt
frames = []; worst = 0
for i in range(48):
    a = 2 * math.pi * i / 48
    r, cnt = rotate(src, a); worst = max(worst, cnt[1])
    frames.append(Image.fromarray(PAL[r]).resize((N * 4, N * 4), Image.NEAREST))
frames[0].save('rot_shear.gif', save_all=True, append_images=frames[1:], duration=60, loop=0)
print('three shears: row blits 2 x %d, column-run blits up to %d a frame' % (2 * N, worst))

# ---- recursive subdivision (Floyd): 7 steps for 128 x 128; at step k the mask is a checker of 2^k squares
# (k = 0-3: the halftone RAM, 16 x 16; k >= 4: word-aligned blocks, plain copies). Each step: 4 blits of
# source AND mask (HOP 3), shifted, ORed (OP 7) into the other buffer.
def subdiv_steps(img):
    out = [img.copy()]; m = img.shape[0]
    for k in range(int(math.log2(m))):
        j = 2 ** k
        yy, xx = np.mgrid[0:m, 0:m]
        M = ((xx // j) % 2 == 1) & ((yy // j) % 2 == 0)       # XBIT[k] and YBIT[k]: the top-right square of each 2j block
        def sh(a, dx, dy):                                      # a moved by (dx, dy), zeros in
            o = np.zeros_like(a); h, w = a.shape
            o[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = a[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
            return o
        T = np.zeros_like(img)                                  # each 2j block's 4 squares turned a quarter, clockwise
        TL = sh(M, -j, 0); TR = M; BR = sh(M, 0, j); BL = sh(M, -j, j)
        T = np.where(sh(TL, j, 0), sh(img, j, 0), T)            # top left -> top right
        T = np.where(sh(TR, 0, j), sh(img, 0, j), T)            # top right -> bottom right
        T = np.where(sh(BR, -j, 0), sh(img, -j, 0), T)          # bottom right -> bottom left
        T = np.where(sh(BL, 0, -j), sh(img, 0, -j), T)          # bottom left -> top left
        img = T; out.append(img.copy())
    return out
st = subdiv_steps(src)
assert (st[-1] == np.rot90(src, -1)).all(), 'not a quarter turn'
seq = []
cur = src
for turn in range(4):
    st = subdiv_steps(cur)
    for s in st[1:]: seq += [Image.fromarray(PAL[s]).resize((N * 4, N * 4), Image.NEAREST)] * 4
    seq += [seq[-1]] * 10
    cur = st[-1]
seq[0].save('rot_subdiv.gif', save_all=True, append_images=seq[1:], duration=70, loop=0)
sheet = Image.new('RGB', (8 * (N + 4), N + 4))
for i, s in enumerate(subdiv_steps(src)): sheet.paste(Image.fromarray(PAL[s]), (i * (N + 4), 2))
sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save('rot_subdiv_steps.png')
print('subdivision: 7 steps, 4 blits a plane a step')
