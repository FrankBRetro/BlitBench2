"""Prototypes: (1) smudge as a colour look-up: a 1-plane bitmap's nibbles index the halftone, which holds 16
colours, written as a raster table (one word a line, ENDMASK picking red, green or blue) - three bitmap layers
blended into the per-line colours; (2) a wipe whose mask comes from the picture itself: smudge, the new
picture's own nibbles choosing the halftone word, the halftone's density rising, 2 blits a plane.
(C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
def save(fr, n, d=40): fr[0].save(n, save_all=True, append_images=fr[1:], duration=d, loop=0)

# ---- 1. raster tables from bitmaps through the smudge look-up
H = 200
def nib_column(img_bits, col, rows):
    """each row: the 4 pixels at col..col+3 of a 1-plane bitmap -> the halftone index (as smudge: skewed window)"""
    return [int(sum(img_bits[r % img_bits.shape[0], (col + b) % img_bits.shape[1]] << b for b in range(4))) for r in rows]
rng = np.random.default_rng(3)
yy, xx = np.mgrid[0:256, 0:256]
layers = [(np.sin(xx / 9.0 + np.sin(yy / 23.0) * 2) > 0).astype(int),            # three 1-plane bitmaps
          (np.hypot(xx - 128, yy - 128).astype(int) // 6 % 2),
          ((xx // 8 + yy // 8) % 2)]
def ramp(ch):
    """the halftone for one gun: the 16 indices -> a brightness by how many of the 4 pixels are set, in that gun"""
    out = []
    for i in range(16):
        v = bin(i).count('1') * 15 // 4
        w = D.ste(*[255 * v / 15 if k == ch else 0 for k in range(3)])
        out.append(w)
    return out
pic = D.picture_b(); pal = D.sunset_pal()
fr = []
for f in range(80):
    table = [0] * H
    for ch, L in enumerate(layers):                    # a blit a gun: ENDMASK = that gun's bits, OR
        HT = ramp(ch)
        idx = nib_column(L, f * (ch + 1) * 3, range(f * (2 - ch), f * (2 - ch) + H))
        for y in range(H): table[y] |= HT[idx[y]]
    idxs = (pic < 4).astype(int)                       # (show it as colour 0 behind a picture's dark parts)
    img = np.array([rgbw(w) for w in pal], np.uint8)[pic]
    for y in range(H): img[y][idxs[y] == 1] = rgbw(table[y])
    fr.append(Image.fromarray(img).resize((640, 400), Image.NEAREST))
save(fr, 'smudge_rgb_rasters.gif')

# ---- 2. a picture-driven wipe: per plane, M = HT[nibble of the new picture's word at the skew], the halftone's
# 16 words getting denser over time, index i a little later than i-1: dst = (dst AND NOT M) OR (new AND M)
A = D.picture_a(); B = D.picture_b()
def planes(img): return [(img >> p) & 1 for p in range(4)]
PA, PB = planes(A), planes(B)
bay = np.array(D.BAY16)
def ht_at(t):
    out = []
    for i in range(16):
        thr = np.clip((t * 1.6 - bin(i).count('1') * 0.12 - i * 0.02), 0, 1) * 256
        out.append(sum(1 << (15 - x) for x in range(16) if bay[(i * 5) % 16][x] < thr))
    return out
fr = []; cur = [p.copy() for p in PA]
for f in range(70):
    HT = ht_at(f / 60); skew = (f * 3) % 13
    for p in range(4):
        words = PB[p].reshape(200, 20, 16)
        nib = np.zeros((200, 20), int)
        for b in range(4): nib |= words[:, :, (15 - skew - b) % 16] << b   # (bits k..k+3 of the skewed word)
        Mw = np.array(HT)[nib]                                             # one halftone word a word
        Mbits = ((Mw[:, :, None] >> (15 - np.arange(16))) & 1).reshape(200, 320)
        cur[p] = np.where(Mbits == 1, PB[p], cur[p])
    img = cur[0] | cur[1] << 1 | cur[2] << 2 | cur[3] << 3
    fr.append(Image.fromarray(np.array([rgbw(w) for w in D.sunset_pal()], np.uint8)[img]).resize((640, 400), Image.NEAREST))
save(fr, 'smudge_wipe.gif', 50)
sheet = Image.new('RGB', (1950, 400))
g = Image.open('smudge_rgb_rasters.gif'); g.seek(30); sheet.paste(g.convert('RGB'), (0, 0))
g = Image.open('smudge_wipe.gif'); g.seek(25); sheet.paste(g.convert('RGB'), (650, 0)); g.seek(40); sheet.paste(g.convert('RGB'), (1300, 0))
sheet.save('ideas2.png')
print('ok')
