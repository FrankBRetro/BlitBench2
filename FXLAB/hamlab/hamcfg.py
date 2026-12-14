"""HAMLAB: the two builds' constants (HAM6 on OCS, HAM8 on AGA) and the integer tables both the program and the
Python reference use. (C) 2026 Francis C Bullen - MIT licence"""
import math, os, sys
here = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(here, '..'), os.path.join(here, '..', 'hamproto'), '/home/claude/fxlab', '/home/claude/hamproto'):
    if p not in sys.path: sys.path.append(p)
import fx_mirror as MI

class Cfg:
    def __init__(s, aga):
        s.aga = aga
        s.NP = 8 if aga else 6                    # planes
        s.ND = 6 if aga else 4                    # value bits
        s.VMAX = (1 << s.ND) - 1
        s.MARG = 8 if aga else 2                  # bytes of blank margin left of each plane row: the scroll's extra
        s.PW = 40 + s.MARG                        # fetch (AGA FMODE 3: a 64-pixel block, OCS: a word)
        s.ROWB = s.NP * s.PW                      # interleaved: a row is the planes' rows one after another
        s.SCRB = 200 * s.ROWB
        s.DPL = list(range(2, 8)) if aga else list(range(0, 4))   # the value bits' planes (bit k: plane DPL[k])
        s.C0P, s.C1P = (0, 1) if aga else (4, 5)  # the control bits' planes (bit 0, bit 1)
        s.DDFSTRT, s.DDFSTOP = (0x18, 0xa0) if aga else (0x30, 0xd0)   # one extra fetch on the left: scrolling
        s.FETCH = 48 if aga else 42               # bytes fetched a plane a line
        s.BPLCON0 = 0x0a11 if aga else 0x6a00     # HAM8: BPU 8 (bit 4), HAM, COLOR, ECSENA; HAM6: BPU 6, HAM, COLOR
        s.LE = 48 if aga else 24                  # a line's copper entry: WAIT, BPLCON1, colours 1-4 (AGA: hi, lo)
        s.SCROLL = 64 if aga else 16              # the fine scroll's range (pixels) and the pointer step
        s.RINGW, s.RINGH = 640, 400
        s.RINGB = s.RINGW // 8 * s.RINGH          # a ring plane's bytes
        # the moire: which distance bit each plane shows (None: held set), ring set A on the odd planes, B the even
        if aga:
            s.AMAP = {0: 4, 2: 0, 4: 1, 6: None}; s.BMAP = {1: 4, 3: 1, 5: 2, 7: 3}; s.RSA, s.RSB = 1.6, 2.1; s.PLO = 40
        else:
            s.AMAP = {0: 0, 2: None, 4: 4}; s.BMAP = {1: 1, 3: 3, 5: 5}; s.RSA, s.RSB = 2.2, 2.9; s.PLO = 3
        s.NCOL = 64 if aga else 16
    def code(s, ctl, val):
        """a pixel: control (0 palette, 1 blue, 2 red, 3 green) and value, as the planes' bits"""
        out = 0
        if ctl & 1: out |= 1 << s.C0P
        if ctl & 2: out |= 1 << s.C1P
        for k in range(s.ND):
            if val >> k & 1: out |= 1 << s.DPL[k]
        return out
    def split(s, pix):
        """a pixel's bits -> (control, value)"""
        ctl = (pix >> s.C0P & 1) | (pix >> s.C1P & 1) << 1
        val = sum(((pix >> s.DPL[k]) & 1) << k for k in range(s.ND))
        return ctl, val

# per face (6): the component the ramp sets (0 R, 1 G, 2 B), the ramp's direction, the base's other two components
# at the face's top and bottom (0-15; AGA x 17)
FACE = [
    dict(x=0, up=1, top=(None, 3, 14), bot=(None, 13, 4)),
    dict(x=2, up=0, top=(14, 4, None), bot=(5, 14, None)),
    dict(x=1, up=1, top=(15, None, 3), bot=(4, None, 15)),
    dict(x=0, up=0, top=(None, 15, 6), bot=(None, 4, 15)),
    dict(x=2, up=1, top=(4, 15, None), bot=(15, 3, None)),
    dict(x=1, up=0, top=(6, None, 15), bot=(15, None, 4)),
]
CTL = {2: 1, 0: 2, 1: 3}                            # component -> control code: blue 1, red 2, green 3
NFR = 256
Y0, Y1 = MI.RY0, MI.RY1 - 1                         # the box: rows 30-169, words 5-13 (x 80-223)
W0, W1 = 5, 13
HX, HY, HW, HH = MI.HX, MI.HY, 64, 70               # the half picture: x 128-191, rows 65-134
PHX, PHY = 5, 6                                     # the colours' movement: the x ramp's phase, the y gradient's, a frame
EFR = 400                                           # frames an effect

def tri(i, top): return int(round(top * (1 - abs(2 * (i % 256) / 256 - 1))))
TRIF = [tri(i, 255) for i in range(256)]
SINT = [int(round(127 * math.sin(2 * math.pi * i / 256))) for i in range(256)]
AMPT = [int(7.5 * (0.5 - 0.5 * math.cos(2 * math.pi * f / 128))) for f in range(128)]   # the shift's amplitude, 0-7

def frames():
    """each frame: the visible faces (far to near): (j, x0, x1, y0, y1, [(x, y) x 4], dx, dy)"""
    FRm, FACESm, _ = MI.FRS['cube']
    out = []
    for f in range(NFR):
        P, fc, order, fl = FRm[f]
        fs = []
        for j in order:
            if not fc[j][0]: continue
            poly = [P[k] for k in FACESm[j]]
            xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
            cx = sum(xs) >> 2; cy = sum(ys) >> 2
            fs.append((j, min(xs), max(xs), min(ys), max(ys), poly, cx - 160, cy - 100))
        assert len(fs) <= 3
        out.append(fs)
    return out
FRAMES = frames()

def gtab(c, j):
    """face j's base colour for each gradient index (0-255): the two components not ramped; (HAM6: a 12-bit word;
    AGA: (hi nibbles, lo nibbles) of 8-bit components)"""
    f = FACE[j]; out = []
    for i in range(256):
        v = TRIF[i]
        comp = [0, 0, 0]
        for ch in range(3):
            if ch == f['x']: continue
            t, b = f['top'][ch], f['bot'][ch]
            comp[ch] = (t + (b - t) * v // 255) if not c.aga else (t * 17 + (b - t) * 17 * v // 255)
        out.append(rgbw(c, comp))
    return out
def rgbw(c, comp):
    if not c.aga: return comp[0] << 8 | comp[1] << 4 | comp[2]
    hi = (comp[0] >> 4) << 8 | (comp[1] >> 4) << 4 | comp[2] >> 4
    lo = (comp[0] & 15) << 8 | (comp[1] & 15) << 4 | comp[2] & 15
    return hi, lo
def bgtab(c):
    """colour 1 down the screen (the background's base: the shift effect)"""
    out = []
    for i in range(256):
        v = TRIF[i]
        if c.aga: out.append(rgbw(c, [30 + 190 * v // 255, 200 - 150 * v // 255, 0]))
        else: out.append(rgbw(c, [2 + 11 * v // 255, 12 - 9 * v // 255, 0]))
    return out
def paltab(c):
    """the moire's palette: index i -> colour (each component a third of the way round)"""
    out = []
    for i in range(256):
        comp = [c.PLO * (1 if not c.aga else 1) + ((15 if not c.aga else 255) - c.PLO) * TRIF[(i + 85 * k) & 255] // 255 for k in range(3)]
        out.append(rgbw(c, comp))
    return out
def bgrow(c):
    """the background's row: x 0 a palette pixel (colour 1), then modify-blue, a ramp across the screen"""
    px = [c.code(0, 1)] + [c.code(1, tri((x * 2 // 5) & 255, c.VMAX)) for x in range(1, 320)]
    return px

def rings(c, scale):
    import numpy as np
    yy, xx = np.mgrid[0:c.RINGH, 0:c.RINGW]
    return (np.hypot(xx - c.RINGW // 2, yy - c.RINGH // 2) / scale).astype(int)
def ring_planes(c):
    """[(plane, bytes)]: the moire's ring planes (640 x 400 each), A's then B's; a held plane: None"""
    import numpy as np
    A, B = rings(c, c.RSA), rings(c, c.RSB)
    out = []
    for M, R in ((c.AMAP, A), (c.BMAP, B)):
        for p, b in sorted(M.items()):
            if b is None: out.append((p, None)); continue
            bits = ((R >> b) & 1).astype(np.uint8)
            out.append((p, np.packbits(bits, axis=1).tobytes()))
    return out
def moire_pos(ft):
    """the two ring sets' window origins (x, y) in their 640 x 400 images at frame ft"""
    t = (ft * 256 // 120) & 255
    ax = 160 + (120 * SINT[t] >> 7); ay = 100 + (80 * SINT[(2 * t) & 255] >> 7)
    bx = 160 + (120 * SINT[(t + 86) & 255] >> 7); by = 100 + (80 * SINT[(t + 29 + 64) & 255] >> 7)
    return ax, ay, bx, by

# ---- the bobs (effect 5): the mirror cube captured (bobs.py -> bobs6.npz / bobs8.npz), 32 frames of 64 x 70, each
#      row 6 words (the bob, its stop pixel, a zero word for the shift)
BOBN, BH, BWW, MAXB = 32, 70, 6, 32
def bob_data(c):
    """-> (the palette words, [each frame's bytes: the mask's rows (12 bytes each), then each row's planes (12 each)])"""
    import numpy as np
    d = np.load(os.path.join(here, 'bobs%d.npz' % (8 if c.aga else 6)))
    P, pix, bm = d['pal'], d['pix'], d['mask']
    pal = [rgbw(c, [int(v) for v in P[i]]) for i in range(c.NCOL)]
    frames = []
    for f in range(BOBN):
        W = BWW * 16
        m = np.zeros((BH, W), np.uint8); m[:, :pix.shape[2]] = bm[f]
        out = bytearray(np.packbits(m, axis=1).tobytes())
        for y in range(BH):
            for p in range(c.NP):
                bits = np.zeros(W, np.uint8); bits[:pix.shape[2]] = (pix[f, y] >> p) & 1
                out += np.packbits(bits).tobytes()
        frames.append(bytes(out))
    return pal, frames
def bob_pos(ft, i):
    x = 120 + (115 * SINT[(ft * 3 + i * 37) & 255] >> 7)
    y = 65 + (60 * SINT[(ft * 2 + i * 53 + 64) & 255] >> 7)
    return x, y
def mark_row(c, n):
    """the count's row (rows 1-3): n white palette pixels' marks, 3 wide, 4 apart (64 fit)"""
    row = bytearray(c.ROWB); code = c.code(0, c.NCOL - 1)
    for i in range(n):
        for x in range(4 + 4 * i, 7 + 4 * i):
            for p in range(c.NP):
                if code >> p & 1: row[p * c.PW + c.MARG + x // 8] |= 0x80 >> (x & 7)
    return bytes(row)

# ---- the trail (effect 5): the mirror cube (value planes only) rendered live, each face row starting with three
#      modify pixels (red, green, blue: its base colour - so a copy is right anywhere), each frame's render kept (a
#      slot: the box rows 30-169, words 5-13 + a zero word; the mask, then the planes) and the kept ones redrawn,
#      oldest first, each at its own place on the path
TRH, TRW = Y1 - Y0 + 1, 10                          # a slot: 140 rows of 10 words
def nslots(c): return 24 if c.aga else 8
def slot_bytes(c): return TRH * TRW * 2 * (1 + c.NP)
def trsp(c): return 3 if c.aga else 8                # (copy k's place: the path at ft - trsp k - HAM6's 8 evenly round)
TCX0, TCX1, TCY0, TCY1 = 24, 138, 15, 125           # the cube in a slot (and its stop pixels): x 24-138, rows 15-125
def trail_pos(t, ft=0, k=0):
    """the path at t, an ellipse whose size breathes, each copy on its own phase of the wave (in, they intersect;
    out, they part): where a slot's word 0 goes - x -24 to 182, y 0 to 74 (the cube itself stays on the screen)"""
    r = 160 + (96 * SINT[(ft * 3 + k * 32) & 255] >> 7)            # (64-255: the ellipse's size / 256)
    x = 79 + (((103 * SINT[(t * 4) & 255] >> 7) * r) >> 8)
    y = 37 + (((37 * SINT[(t * 4 + 64) & 255] >> 7) * r) >> 8)
    return x, y
def trail_rect(x, y):
    """the copy's clear: its first word, words (at most 9, not past the row), first row"""
    s = (x + TCX0) >> 4
    return s, min(9, 20 - s), y + TCY0
def gcomp(c, j):
    """face j's base for each gradient index: its components in modify values (HAM6 0-15, HAM8 0-63; the ramped one 0)"""
    out = []
    for w in gtab(c, j):
        if c.aga:
            hi, lo = w; comp = [((hi >> s & 15) << 4 | (lo >> s & 15)) >> 2 for s in (8, 4, 0)]
        else: comp = [w >> 8 & 15, w >> 4 & 15, w & 15]
        out.append(comp)
    return out

# ---- the sprites (effect 6): the mirror cube rendered and every SSTR-th frame kept (a sprite: rows 45-155, words
#      6-13 + a zero word - the mask, then the planes), then those frames bobbed, bouncing back and forth through them,
#      on the trail's breathing ellipse: one more copy each frame until a frame takes longer
SR0, SRH, SWW = 45, 111, 9                          # a sprite: its first row, its rows, its words
SCX0 = 8                                            # (the cube in a sprite from x 8: box x 104)
SWARM = 32                                          # frames rendered before the first kept one (the mirrors fill in)
def snf(c): return 48 if c.aga else 12
def sstr(c): return 2 if c.aga else 4
def smaxb(c): return 64 if c.aga else 32
SSP = 4
def sph(c): return 5 if c.aga else 3
def sprite_bytes(c): return (1 + c.NP) * SRH * SWW * 2
def sp2(c): return SWARM + snf(c) * sstr(c)
def pingpong(c, i):
    n = snf(c); i %= 2 * n - 2
    return i if i < n else 2 * n - 2 - i
def sprite_pos(c, t2, k):
    x, y = trail_pos(t2 - SSP * k, t2, k)
    return x + 16, y + 15
def sprite_rect(x, y):
    s = (x + SCX0) >> 4
    return s, min(SWW, 20 - s), y
