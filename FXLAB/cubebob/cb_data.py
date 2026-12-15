"""CUBEBOB's data: FXLAB's hall-of-mirrors cubes recorded, packed, and the reference of what each screen draws.
The screens: masked bobs of the small cubes (half size, 64 x 70: effects 25 see-through, 27 inside out, 28 three
rails, 29 torus; 33 frames, every 2nd, played forwards then back); then the large cube (effect 24, filled, 128 x 140;
17 frames, every 4th, forwards then back) as span rows, then as masked bobs. Only each cube's 4 planes are kept, the
runs of zero words packed; before each screen the CPU unpacks them and builds what that screen draws from (the masks,
the rows, the paths). (C) 2026 Francis C Bullen - MIT licence"""
import sys, os, math
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(here))
import fx_mirror as MI
for p in (os.path.join(os.path.dirname(os.path.dirname(here)), 'LINES', 'amiga'), '/home/claude/lines/amiga'): sys.path.insert(0, p)
from font8 import FONT8

WARM = 256
CUBES = {25: 'small', 27: 'small', 28: 'small', 29: 'small', 24: 'large'}
NFR = {'small': 33, 'large': 64}; STEP = {'small': 2, 'large': 4}
LK = ['sp', 'lm', 'gh', 'wb', 'xo', 'rf', 'ir', 'sh', 'sn', 'rl']       # the large cube's screens (cb_large)
LSHAPES = [24, 30, 29]                # the large shapes: the cube, the frustum, the torus - each with every pass
SCREENS = [(25, 'sm'), (27, 'sm'), (28, 'sm'), (29, 'sm')] + [(fx, k) for fx in LSHAPES for k in LK]
KINDIDX = ['sm'] + LK
MAXC = 255                            # cubes at most (3 digits)
NST = 10                              # the stages: a frame in 1 .. 10 VBLs (50 .. 5 Hz), a count each
RECPOS = [(21 + 4 * (i % 5), 4 + 8 * (i // 5)) for i in range(NST)]   # (the counts on the screen: 2 rows of 5; the cubes now: column 1)
HZ = ['50', '25', '16.7', '12.5', '10', '8.3', '7.1', '6.25', '5.6', '5']
TOUT = 500                            # a screen's test: 10 seconds (VBLs), a cube more every frame till then
BLKPH = 37                            # each further block of cubes: the paths 37 frames on
#            W words, H rows, the padding word, the cubes a block (the path table's width)
KIND = {'sm': dict(W=4, H=70, pad=1, maxn=32, entry=None)}
for k in LK: KIND[k] = dict(W=8, H=140, pad=1, maxn=12, entry=14)
for k in KIND.values(): k['BWD'] = k['W'] + k['pad']; k['PLB'] = k['H'] * k['BWD'] * 2
LXS = [96, 0, 192, 48, 144, 16, 176, 64, 128, 32, 160, 80]      # the large cubes' columns (16-pixel steps)
SIN = [int(round(16384 * math.sin(2 * math.pi * i / 256))) for i in range(256)]

_FRS_BIG = MI.FRS; _FRS_SMALL = None
def _small_frs():
    global _FRS_SMALL
    if _FRS_SMALL is None:
        old = dict(MI.SCALE)
        for k in MI.SCALE: MI.SCALE[k] *= 0.5
        _FRS_SMALL = {k: MI.frames(k) for k in MI.SHAPES}
        MI.SCALE.clear(); MI.SCALE.update(old)
    return _FRS_SMALL

def frames(fx):
    """the recorded frames (colour indices): small 70 x 64, large 140 x 128"""
    cache = os.path.join(here, 'cache_%d.npy' % fx)
    if os.path.exists(cache): return list(np.load(cache))
    sz = CUBES[fx]; small = sz == 'small'
    mode, shape = MI.MODE[fx - 24]
    MI.FRS = _small_frs() if small else _FRS_BIG
    n, st = NFR[sz], STEP[sz]
    sh = MI.model(mode, WARM + n * st, shape)
    MI.FRS = _FRS_BIG
    y0, x0, h, w = (65, 128, 70, 64) if small else (MI.RY0, MI.RX0, 140, 128)
    out = []
    for i in range(n):
        s = sh[WARM + i * st]
        c = s[y0:y0 + h, x0:x0 + w].copy()
        t = s.copy(); t[y0:y0 + h, x0:x0 + w] = 0
        assert not t.any(), ('outside the box', fx, i)
        out.append(c)
    np.save(cache, np.array(out))
    return out

def palette(fx):
    pals = {}
    MI._data(lambda *a: None, lambda name, ws, *a: pals.__setitem__(name, list(ws)), lambda *a, **k: None)
    return pals[MI.PALS[fx - 24]][:16]

def bits(row):
    """a row of colour indices -> per plane the words (16 pixels each)"""
    w = len(row) // 16
    return [[sum(((int(row[g * 16 + i]) >> p) & 1) << (15 - i) for i in range(16)) for g in range(w)] for p in range(4)]

def raw_words(img):
    """a frame as the CPU unpacks it: each row its 4 planes' words, plane after plane"""
    ws = []
    for y in range(img.shape[0]):
        b = bits(img[y])
        for p in range(4): ws += b[p]
    return ws

def rle(ws):
    """runs of 2 or more zero words: $8000 + n; otherwise n, then n words"""
    out = []; i = 0; N = len(ws)
    while i < N:
        if ws[i] == 0 and (i + 1 < N and ws[i + 1] == 0 or i + 1 == N):
            j = i
            while j < N and ws[j] == 0 and j - i < 0x7fff: j += 1
            out.append(0x8000 | (j - i)); i = j
        else:
            j = i
            while j < N and not (ws[j] == 0 and (j + 1 < N and ws[j + 1] == 0 or j + 1 == N)) and j - i < 0x7fff: j += 1
            out.append(j - i); out += ws[i:j]; i = j
    return out

def unrle(ws, n):
    out = []; i = 0
    while len(out) < n:
        c = ws[i]; i += 1
        if c & 0x8000: out += [0] * (c & 0x7fff)
        else: out += ws[i:i + c]; i += c
    return out, i

def packed(fx):
    """every frame packed, one after another (words)"""
    out = []
    import cb_large as L
    for f in (L.frames() if fx == 24 else frames(fx)):
        r = raw_words(f); p = rle(r); assert unrle(p, len(r))[0] == r; out += p
    return out

def spans(img):
    """each row: None, or (first group, the groups' words [group][plane], first and last pixel's masks)"""
    rows = []
    for y in range(img.shape[0]):
        nz = np.nonzero(img[y])[0]
        if not len(nz): rows.append(None); continue
        a, b = int(nz[0]), int(nz[-1])
        g0, g1 = a // 16, b // 16
        bb = bits(img[y])
        rows.append((g0, [[bb[p][g] for p in range(4)] for g in range(g0, g1 + 1)], 0xffff >> (a & 15), (0xffff << (15 - (b & 15))) & 0xffff))
    return rows

def span_bytes(img, ami):
    """a frame's span records as the CPU builds them (to size the work area)"""
    n = 0
    for r in spans(img):
        n += 2 if r is None else (10 + 8 * len(r[1]))
    return n

def pp(i, n): return i if i < n else 2 * n - 2 - i

def pos(kind, t, k):
    """cube k at frame t: x, y, its frame (k past a block's width: the block's paths, BLKPH frames on per block)"""
    b, k = divmod(k, KIND[kind]['maxn']); t = (t + BLKPH * b) & 255
    if kind == 'sm':
        r = 160 + ((96 * SIN[(t * 3 + k * 32) & 255]) >> 14)
        a = (t * 2 + k * 97) & 255
        x = 128 + ((((112 * SIN[(a + 64) & 255]) >> 14) * r) >> 8)
        y = 65 + ((((65 * SIN[a]) >> 14) * r) >> 8)
        return x, y, pp((t + k * 5) & 63, 33)
    y = 30 + ((30 * SIN[(t * 2 + k * 40) & 255]) >> 14)
    return LXS[k], y, pp(((t >> 1) + 7 * k) & 31, 17)

def work_size(ami=True):
    """the work area: a screen's frames as built at run time (the A500's span runs: + a mask row each)"""
    import cb_large as L
    w = (KIND['sm']['PLB'] * 5 + 12) * NFR['small']
    for fx in L.SHAPES:
        lm = 0; sp = 0
        for f in L.frames(fx):
            ys, xs = np.nonzero(f); h = ys.max() - ys.min() + 1; ww = xs.max() // 16 - xs.min() // 16 + 2
            lm += 20 + 5 * h * ww * 2
            sp += 20 + 16 * 10 + sum(2 + sum((12 if ami else 10) + (10 if ami else 8) * (b // 16 - a // 16 + 2) for a, b in R) for R in L.row_runs(f))
        w = max(w, lm, sp)
    return (w + 255) & ~255

def files():
    """the screens' files: the small cubes packed, the large shapes' (cb_large.file_bytes)"""
    import cb_large as L
    out = {'CB%d.PK' % fx: b''.join(v.to_bytes(2, 'big') for v in packed(fx)) for fx in (25, 27, 28, 29)}
    for fx, nm in L.FILES.items(): out[nm] = L.file_bytes(fx)
    return out

def file_of(fx, kind): 
    import cb_large as L
    return ('CB%d.PK' % fx) if kind == 'sm' else L.FILES[fx]

PTAB = 256 * 32 * 10                  # the path table's area (the most: 32 small cubes, 10 bytes an entry)

def font_bytes():
    return b''.join(bytes(g) for g in FONT8)       # (ASCII 32-126)

def fmt3(n): return '   ' if n == 0 else ('%3d' % n)
def text(sc, col, row, s):
    for i, ch in enumerate(s):
        g = FONT8[ord(ch) - 32]
        for r in range(8):
            for b in range(8): sc[row + r, (col + i) * 8 + b] = 15 if (g[r] >> (7 - b)) & 1 else 0

# ---------------------------------------------------------------- the reference: what each frame should draw
class Ref:
    def __init__(s, fx, kind):
        s.fx, s.kind = fx, kind; s.K = KIND[kind]; s.F = frames(fx)
        s.scr = [np.zeros((200, 320), np.uint8) for _ in range(3)]; s.prev = [[], [], []]
    def frame(s, buf, t, n, rec=(0,) * NST):
        sc = s.scr[buf]; K = s.K
        for (x, y) in s.prev[buf]: sc[y:y + K['H'], x & ~15:(x & ~15) + 16 * K['BWD']] = 0
        s.prev[buf] = []
        for k in range(n):
            x, y, f = pos(s.kind, t, k); im = s.F[f]; h, w = im.shape
            if s.kind == 'sp':
                for r in range(h):
                    nz = np.nonzero(im[r])[0]
                    if len(nz): a, b = int(nz[0]), int(nz[-1]) + 1; sc[y + r, x + a:x + b] = im[r, a:b]
            else:
                v = sc[y:y + h, x:x + w]; sc[y:y + h, x:x + w] = np.where(im > 0, im, v)
            s.prev[buf].append((x, y))
        text(sc, 1, 4, fmt3(n))
        for i, (c, r) in enumerate(RECPOS): text(sc, c, r, fmt3(rec[i]))
        return sc
