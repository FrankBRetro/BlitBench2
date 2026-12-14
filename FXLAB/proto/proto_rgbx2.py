"""Prototype: colour along the row, as layers - one colour word every 8 pixels streamed into colour 0 (a HOG blit
synced to the beam). Built each frame in a 40 x 100 buffer of colour words (each row shown twice):
1. the background, a row pattern copied in; 2. a scroller, each font pixel one cell: the font stored a word a
pixel, the word's 4-bit window (its bit and its height in the letter) picking a shaded colour from the halftone
(smudge); 3. its shaded self, a cell right and two rows down, only the blue gun (ENDMASK), XORed; 4. a logo on top,
OR, red and green guns. (C) 2026 Francis C Bullen - MIT licence"""
import sys, math
sys.path.insert(0, '..')
import numpy as np
from PIL import Image, ImageDraw, ImageFont
CW, RH = 40, 100
def rgbw(w):
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1)) * 17
    return (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
def ste4(r, g, b):
    c = lambda n: ((max(0, min(15, int(n))) >> 1) | ((max(0, min(15, int(n))) & 1) << 3)) & 15
    return (c(r) << 8) | (c(g) << 4) | c(b)
def glyphs(text, size, h):
    f = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', size)
    w = int(f.getlength(text)) + 8
    im = Image.new('L', (w, h)); ImageDraw.Draw(im).text((2, (h - size) // 2 - size // 8), text, font=f, fill=255)
    return np.array(im) > 110
TEXT = np.repeat(glyphs('     FXLAB  -  COLOUR ALONG THE ROW, 8 PIXELS A CELL  -  SMUDGE PICKS THE COLOURS     ', 10, 12), 3, axis=0)
LOGO = np.repeat(glyphs('STE', 9, 11), 2, axis=0)
# the font's words: bit 0 = the pixel, bits 1-3 = its height in the letter (the shading)
def text_index(bm):
    h = bm.shape[0]
    hgt = (np.arange(h) * 8 // h)[:, None]
    return np.where(bm, 1 | (hgt << 1), 0)
TI = text_index(TEXT); LI = np.where(LOGO, 1 | (2 << 1), 0)
LUT_TEXT = [0] * 16; LUT_SHADE = [0] * 16; LUT_LOGO = [0] * 16
for i in range(16):
    if i & 1:
        k = i >> 1
        LUT_TEXT[i] = ste4(15, 15 - k, 4 + k)          # white-yellow at the top to pink at the bottom
        LUT_SHADE[i] = ste4(0, 0, 9 - k)               # (only its blue gun survives the mask)
        LUT_LOGO[i] = ste4(15, 10, 0)
def frame(f):
    buf = np.zeros((RH, CW), np.int64)
    for y in range(RH):                                 # 1. the background row pattern (copied, shifted per row)
        for c in range(CW):
            v = 5 + 4 * math.sin((c + y * 0.3) * 0.4 - f * 0.15)
            buf[y, c] = ste4(v * 0.4, v * 0.25, v)
    off = (f // 2) % TI.shape[1]; y0 = int(50 + 14 * math.sin(f * 0.07))
    def put(idx, lut, mask, op, dx, dy):
        for y in range(idx.shape[0]):
            Y = y0 + y + dy
            if not 0 <= Y < RH: continue
            for c in range(CW):
                sx = (c - dx + off) % idx.shape[1]
                i = idx[y, sx] if op != 'logo' else 0
                if i:
                    v = lut[i] & mask
                    buf[Y, c] = buf[Y, c] ^ v if op == 'xor' else (buf[Y, c] & ~mask) | v
    put(TI, LUT_SHADE, 0x000f, 'xor', 1, 2)             # 3. the shaded self: a cell right, 2 rows down, blue only, XOR
    put(TI, LUT_TEXT, 0x0fff, 'rep', 0, 0)              # 2. the scroller: all guns (ENDMASK on the bits it sets)
    lx = int(12 + 10 * math.sin(f * 0.05)); ly = int(8 + 5 * math.sin(f * 0.11))
    for y in range(LI.shape[0]):                        # 4. the logo on top: red and green guns, OR
        for x in range(LI.shape[1]):
            if LI[y, x] and 0 <= lx + x < CW and 0 <= ly + y < RH: buf[ly + y, lx + x] |= LUT_LOGO[LI[y, x]] & 0x0ff0
    img = np.zeros((200, 320, 3), np.uint8)
    for y in range(RH):
        row = np.repeat(np.array([rgbw(int(w)) for w in buf[y]], np.uint8), 8, axis=0)
        img[2 * y] = row; img[2 * y + 1] = row
    return Image.fromarray(img).resize((640, 400), Image.NEAREST)
fr = [frame(i) for i in range(160)]
fr[0].save('rgb_scroller.gif', save_all=True, append_images=fr[1:], duration=40, loop=0)
fr[60].save('rgb_scroller.png')
print('ok')
