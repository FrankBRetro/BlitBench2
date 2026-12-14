"""FXLAB's tables: patterns, maps, pictures, palettes - generated, nothing copied. (C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import os, zlib

BAY4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
def bayer(n):
    """an n x n ordered (Bayer) dither matrix, values 0 .. n*n-1"""
    if n == 1: return np.zeros((1, 1), int)
    m = bayer(n // 2)
    return np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
BAY16 = bayer(16)

def ste(r, g, b):
    """0-255 RGB to an STE palette word (4 bits a gun, the low bit on top)"""
    def c(v):
        n = int(round(max(0, min(255, v)) / 255 * 15)); return ((n >> 1) | ((n & 1) << 3)) & 15
    return (c(r) << 8) | (c(g) << 4) | c(b)

def bits16(f):
    """a 16 x 16 one-plane pattern from f(x, y) -> bool: 16 words"""
    return [sum(0x8000 >> x for x in range(16) if f(x, y)) for y in range(16)]

def patterns():
    P = []
    c = 7.5
    P.append(bits16(lambda x, y: int(math.hypot(x - c, y - c)) % 4 < 2))                       # rings
    P.append(bits16(lambda x, y: (x + y) % 8 < 3))                                             # diagonals
    P.append(bits16(lambda x, y: abs(y - 7.5 - 5 * math.sin(x * math.pi / 8)) < 2))            # a wave
    P.append(bits16(lambda x, y: (x // 4 + y // 4) % 2 == 0))                                  # a checker
    P.append(bits16(lambda x, y: (x % 4 - 1.5) ** 2 + (y % 4 - 1.5) ** 2 < 1.6))               # dots
    P.append(bits16(lambda x, y: y % 8 == 0 or (x + (8 if y % 16 >= 8 else 0)) % 16 == 0))     # bricks
    P.append(bits16(lambda x, y: ((x // 2) % 2 == 0) != ((y // 2) % 2 == 0) if (x // 4 + y // 4) % 2 else (x + y) % 2 == 0))  # weave
    P.append(bits16(lambda x, y: BAY16[y][x] < 16 * x))                                        # a dithered ramp across
    P.append(bits16(lambda x, y: abs(x - c) + abs(y - c) < 7 and (abs(x - c) + abs(y - c)) % 3 < 2))   # a diamond
    P.append(bits16(lambda x, y: (x * x + y * 3) % 7 == 0))                                    # noise-ish
    P.append(bits16(lambda x, y: x % 8 < 2 or y % 8 < 2))                                      # a grid
    P.append(bits16(lambda x, y: (abs(x - c) < 1.5 or abs(y - c) < 1.5) and math.hypot(x - c, y - c) < 7))   # a plus
    P.append(bits16(lambda x, y: math.sin(x * 0.8) + math.sin(y * 0.8) > 0))                   # blobs
    P.append(bits16(lambda x, y: (x ^ y) & 4))                                                 # xor squares
    P.append(bits16(lambda x, y: BAY16[y][x] < 16 * y))                                        # a dithered ramp down
    P.append(bits16(lambda x, y: (x + 2 * y) % 16 < 4))                                        # steep stripes
    return P

def rainbow16():
    out = [ste(0, 0, 0)]
    for i in range(1, 16):
        h = (i - 1) / 15
        r, g, b = [255 * max(0, min(1, abs(((h * 6 + o) % 6) - 3) - 1)) for o in (0, 4, 2)]
        out.append(ste(r * 0.9, g * 0.9, b * 0.9))
    return out

def blend_pal(cols):
    """16 colours: index bit p adds cols[p] (0-255 RGB), clamped - planes as additive coloured lights"""
    out = []
    for i in range(16):
        r = g = b = 0
        for p in range(4):
            if i >> p & 1: r += cols[p][0]; g += cols[p][1]; b += cols[p][2]
        out.append(ste(min(r, 255), min(g, 255), min(b, 255)))
    return out

def bayer_ht(ph):
    """the halftone RAM for row phase ph: 16 levels of a 4 x 4 Bayer dither (15: solid)"""
    return [0xffff if l == 15 else sum(0x8000 >> x for x in range(16) if BAY4[ph][x & 3] < l) for l in range(16)]

# ---------------------------------------------------------------- pictures (drawn here, so nothing copied)
SUNSET = [(10, 8, 40), (30, 12, 70), (60, 15, 95), (95, 20, 110), (135, 25, 115), (175, 35, 105), (210, 55, 85),
          (235, 85, 60), (250, 120, 45), (255, 155, 50), (255, 190, 70), (255, 220, 110), (255, 240, 170),
          (255, 255, 230), (20, 60, 90), (60, 130, 150)]
def sunset_pal(): return [ste(*c) for c in SUNSET]

def dither(level, w=320, h=200):
    """level: floats 0..13 (the ramp) -> indices with a 4 x 4 Bayer dither"""
    yy, xx = np.mgrid[0:h, 0:w]
    th = (np.array(BAY4)[yy & 3, xx & 3] + 0.5) / 16
    return np.clip(np.floor(level + th), 0, 13).astype(int)

def picture_a(w=320, h=200):
    """a sunset: a dithered sky, the sun, the sea with its reflection (colours 0-13, 14-15 the sea)"""
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    hz = 120
    sky = 1 + 10 * (yy / hz) ** 1.3
    r = np.hypot(xx - 160, (yy - 92) * 1.1)
    sky = np.where(r < 34, 13.0, sky + np.clip(3 - r / 30, 0, 3))
    img = dither(sky, w, h)
    sea = yy >= hz
    d = (yy - hz) / (h - hz)
    wave = np.sin(xx * 0.15 + yy * yy * 0.02) * 0.5 + np.sin(xx * 0.05 - yy * 0.4) * 0.5
    refl = (np.abs(xx - 160) < 40 * (1 - d * 0.3) + 10 * wave) & (wave > -0.2 + d * 0.8)
    seav = np.where(refl, 9 + 3 * (1 - d), 0)
    base = np.where((xx.astype(int) + yy.astype(int) * 3) % 7 < 2 + 3 * d, 15, 14)
    img = np.where(sea, np.where(refl, dither(seav, w, h), base), img)
    for cx, cy, s in ((60, 40, 1), (250, 30, 1.3), (200, 60, 0.8)):                    # clouds
        cl = (((xx - cx) / (30 * s)) ** 2 + ((yy - cy) / (6 * s)) ** 2) < 1
        img = np.where(cl & (yy < hz), np.maximum(img - 2, 1), img)
    return img

def picture_b(w=320, h=200):
    """a plasma in the same colours"""
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    v = (np.sin(xx / 23) + np.sin(yy / 17) + np.sin((xx + yy) / 31) + np.sin(np.hypot(xx - 200, yy - 70) / 13)) / 4
    return dither(6.5 + 6.5 * v, w, h)

def planes(img):
    """indices (h, w) -> interleaved 4-plane screen words"""
    h, w = img.shape
    out = []
    for y in range(h):
        for wd in range(w // 16):
            seg = img[y, wd * 16:wd * 16 + 16]
            for p in range(4): out.append(int(sum(((int(v) >> p) & 1) << (15 - i) for i, v in enumerate(seg))))
    return out

def bitmap(m):
    """bools (h, w) -> one-plane words, row by row"""
    h, w = m.shape
    return [int(sum(int(m[y, wd * 16 + i]) << (15 - i) for i in range(16))) for y in range(h) for wd in range(w // 16)]

def rings(w=640, h=400, cx=320, cy=200, step=10):
    yy, xx = np.mgrid[0:h, 0:w]
    return (np.hypot(xx - cx, yy - cy) // step).astype(int) % 2 == 0

FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
TEXT_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fx_text.npz')
def text_bitmap(text, size=40, h=48):
    """the text in Liberation Sans Bold; where that font isn't installed (macOS), the bitmaps made where it is, from
    fx_text.npz (so every machine builds the same program)"""
    key = 'k%08x' % (zlib.crc32(repr((text, size, h)).encode()))
    if not os.path.exists(FONT):
        return np.load(TEXT_CACHE)[key]
    m = _text_bitmap(text, size, h)
    try: old = dict(np.load(TEXT_CACHE)) if os.path.exists(TEXT_CACHE) else {}
    except Exception: old = {}
    if key not in old or not np.array_equal(old[key], m):
        old[key] = m; np.savez_compressed(TEXT_CACHE, **old)
    return m
def _text_bitmap(text, size, h):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(FONT, size)
    w = int(f.getlength(text)) + 16
    w = (w + 15) // 16 * 16 + 320 + 320                                      # a screen of blank each side
    im = Image.new('1', (w, h)); ImageDraw.Draw(im).text((320, (h - size) // 2 - 4), text, font=f, fill=1)
    return np.array(im, bool)
