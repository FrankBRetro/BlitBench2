"""Prototype: colour along the row - a buffer of colour words, 40 a line (one per 8 pixels), streamed into colour 0
by one HOG blit synced to the beam (DST_XINC 0, DST_YINC 0: every word to $ff8240, 8 cycles a word = 8 pixels).
The buffer is built each frame: a background row pattern, then 1-bit layer images expanded by smudge - each
source word's 4-bit window picks one of 16 colours from the halftone - ENDMASK keeping only some guns and the
OP (OR / XOR) blending them where they cross. (C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image
import fx_data as D
CW, H = 40, 200                                        # cells a line (8 pixels each), lines
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
def ste4(r, g, b):                                     # 0-15 guns -> an STE word
    c = lambda n: ((n >> 1) | ((n & 1) << 3)) & 15
    return (c(r) << 8) | (c(g) << 4) | c(b)
def lut(fn):                                           # the halftone: 16 colours
    return [ste4(*fn(i)) for i in range(16)]
RED = lut(lambda i: (i, i // 3, 0)); GRN = lut(lambda i: (0, i, i // 2)); BLU = lut(lambda i: (i // 4, i // 2, i))
WHITE = lut(lambda i: (i, i, i))
def layer_cells(shape, w, h):
    """a layer image at cell resolution: its 4-bit window values (what the smudge picks), 0 = empty"""
    return shape
# the layer images (4-bit values a cell: in the real thing, 4 pixels of each 16-pixel source word)
yy, xx = np.mgrid[0:H, 0:CW]
def blob(cx, cy, rx, ry):
    r = np.hypot((xx - cx) / rx, (yy - cy) / ry)
    return np.clip((1 - r) * 18, 0, 15).astype(int)
from PIL import ImageDraw, ImageFont
f = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', 44)
tim = Image.new('L', (CW * 3, 60)); ImageDraw.Draw(tim).text((4, 2), 'FXLAB', font=f, fill=255)
tb = (np.array(tim) > 128)
tw = tb.shape[1]
def text_cells(x0, y0):
    out = np.zeros((H, CW), int)
    for y in range(tb.shape[0]):
        yy_ = y0 + y
        if 0 <= yy_ < H:
            for c in range(CW):
                src = c + x0
                if 0 <= src < tw and tb[y, src]: out[yy_, c] = 8 + (y * 7 // tb.shape[0])
    return out
def frame(t):
    buf = np.zeros((H, CW), np.int64)
    # 1. the background: a row pattern written each frame (bars across, colour cycling down) - OP replace
    for y in range(H):
        for c in range(CW):
            v = int(4 + 3 * math.sin(c * 0.35 + t * 2 + y * 0.05) + 2 * math.sin(y * 0.11 - t))
            buf[y, c] = ste4(v // 3, 0, max(0, v // 2))
    # 2. a blob: blue LUT, ENDMASK all guns, OR
    for idx, L, mask, op in ((blob(20 + 12 * math.sin(t), 100 + 60 * math.sin(t * 1.3), 9, 55), BLU, 0x0fff, 'or'),
                             (blob(20 + 14 * math.cos(t * 0.8), 100 + 50 * math.cos(t * 1.1), 11, 45), RED, 0x0f00, 'or'),
                             (text_cells(int((t * 40) % (tw + CW)) - CW, int(70 + 30 * math.sin(t * 2))), GRN, 0x00f0, 'xor')):
        v = np.array(L)[idx] & mask
        hit = idx > 0
        if op == 'or': buf[hit] = buf[hit] | v[hit]            # (OR: the guns add, bit-wise)
        else: buf[hit] = buf[hit] ^ v[hit]                   # (XOR: where they cross, the colours flip)
    img = np.zeros((H, CW * 8, 3), np.uint8)
    for y in range(H):
        row = np.array([rgbw(int(w)) for w in buf[y]], np.uint8)
        img[y] = np.repeat(row, 8, axis=0)
    return Image.fromarray(img).resize((640, 400), Image.NEAREST)
fr = [frame(i * 0.05) for i in range(120)]
fr[0].save('rgb_x.gif', save_all=True, append_images=fr[1:], duration=40, loop=0)
fr[40].save('rgb_x.png')
print('ok')
