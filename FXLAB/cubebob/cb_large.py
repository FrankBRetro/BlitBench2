"""CUBEBOB's large cube: FXLAB's filled hall of mirrors (effect 24), 128 x 140, a full turn of 64 frames (every 4th), a frame each frame,
on sinus paths at any pixel - as span rows (and their variants) and as masked bobs. This file is the specification:
the frames, the paths, the tables, and Ref, what each frame must show; the 68000 code follows it exactly.
Span variants (a row one blit; each only changes the row's operation):
  sp  span rows (a copy, the first and last pixel cut by the end masks)      xo  the rows XORed on
  gh  ghost: the rows ORed on through a Bayer screen door, fading per cube    wb  wobble: a shift per row
  rf  reflect: a second blit per row, upside down below a floor, ghosted     ir  iris: each span clipped to a circle
  sh  shimmer: a turning halftone clears plane 3 over the cube (a highlight)
  sn  sheen: a light band across the screen, rl relight: a moving light - their levels in 16-pixel steps (the STE's
      smudge: each source word picks the halftone word; the A500: the A channel reads pre-dithered pattern rows)
  lm  masked bobs (the frame's box trimmed)
(C) 2026 Francis C Bullen - MIT licence"""
import os, math
import numpy as np
import cb_data as C
import fx_mirror as MI

NLF, LSTEP = 64, 4
LKINDS = ['sp', 'lm', 'gh', 'wb', 'xo', 'rf', 'ir', 'sh', 'sn', 'rl']
FLOOR = 160
BAY = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
LV = [0, 4, 10, 16]                                  # the highlight's 4 levels (Bayer)
SIN = C.SIN

SHAPES = {24: ('cb', 0, 'cube'), 30: ('fr', 0, 'frustum'), 29: ('to', 1, 'torus')}
FILES = {24: 'CUBE.PK', 30: 'FRUSTUM.PK', 29: 'TORUS.PK'}

def frames(fx=24):
    """the 64 frames: every 4th of a turn of 256 (the cube's colour 8 joins 9: 0-7 free for the highlights, the XOR)"""
    nm, mode, shape = SHAPES[fx]
    cache = os.path.join(C.here, 'cache_%s256.npy' % ('large' if fx == 24 else shape))
    if os.path.exists(cache): F = list(np.load(cache))
    else:
        MI.FRS = C._FRS_BIG
        sh = MI.model(mode, C.WARM + 256, shape)
        F = []
        for i in range(256):
            full = sh[C.WARM + i]; f = full[MI.RY0:MI.RY0 + 140, MI.RX0:MI.RX0 + 128].copy()
            assert int((full != 0).sum()) == int((f != 0).sum()), ('outside the box', shape, i)
            if fx == 24: f[f == 8] = 9
            F.append(f)
        np.save(cache, np.array(F))
    out = [F[i * LSTEP].copy() for i in range(NLF)]
    if fx == 30:
        for f in out: f[f == 8] = 9                   # (the frustum's colour 8 joins 9 too: 0-7 free for the passes)
    return out

def row_runs(img):
    """each row's runs of pixels: [(first, last), ...] - a span blit each"""
    out = []
    for r in range(img.shape[0]):
        nz = np.nonzero(img[r])[0]; R = []
        if len(nz):
            st = p = int(nz[0])
            for x in nz[1:]:
                x = int(x)
                if x != p + 1: R.append((st, p)); st = x
                p = x
            R.append((st, p))
        out.append(R)
    return out

def file_bytes(fx):
    """a shape's file: each frame - its box (rows r0-r1, columns g0-g1), its run list (a byte a row: the runs; then
    each run's first and last pixel), its 4 planes packed"""
    out = bytearray()
    w = lambda v: out.extend((int(v) & 0xffff).to_bytes(2, 'big'))
    for f in frames(fx):
        ys, xs = np.nonzero(f)
        w(ys.min()); w(ys.max()); w(xs.min() // 16); w(xs.max() // 16)
        rl = bytearray()
        for R in row_runs(f):
            rl.append(len(R))
            for a, b in R: rl += bytes((a, b))
        if len(rl) & 1: rl.append(0)
        w(len(rl)); out += rl
        for v in C.rle(C.raw_words(f)): w(v)
    return bytes(out)

def pat(level, row):
    """the 4 x 4 Bayer screen door at a level (0-16): row's 16-pixel word"""
    return sum(0x8000 >> x for x in range(16) if BAY[row & 3][x & 3] < level)

def path(kind, t, k):
    """cube k at frame t: x, y, its frame, its ghost level"""
    ax = 80 if kind == 'wb' else 88
    x = 88 + ((ax * SIN[(2 * t + 51 * k) & 255]) >> 14)
    if kind == 'rf': y = 20 - ((20 * SIN[(3 * t + 83 * k) & 127]) >> 14)
    else: y = 30 + ((30 * SIN[(3 * t + 83 * k) & 255]) >> 14)
    lev = 8 + ((8 * SIN[(2 * t + 50 * k) & 255]) >> 14)
    return x, y, (t + 7 * k) & (NLF - 1), lev

def wob(i): return (7 * SIN[i & 255]) >> 14
def iris_r(t): return 40 + ((90 * SIN[(t >> 1) & 127]) >> 14)
IRR = sorted({iris_r(t) for t in range(256)})
def isqrt(v): return int(math.isqrt(v))
def iris_hw(r, ady): return isqrt(r * r - ady * ady) if ady < r else -1
def sheen_col(t): return ((t >> 2) % 40) - 10
def relight_col(t): return 10 + ((12 * SIN[t & 255]) >> 14)
def hl_level(kind, d):
    if kind == 'sn': return max(0, 3 - abs(d))
    return min(3, max(0, 3 - (abs(d) >> 1)))
def shimmer_words(t):
    r = (t >> 1) & 3
    return [((pat(6, (i + t) & 3) >> r) | (pat(6, (i + t) & 3) << (16 - r))) & 0xffff for i in range(4)]

def palette(kind, fx=24):
    """the cube's and frustum's passes: 1-7 the XOR's glass, the highlights' lit colours; the torus's own (its lines
    use 1-7: there the highlights dim)"""
    if fx == 29: return list(C.palette(fx))
    p = list(C.palette(fx))
    n = lambda v: (((v & 7) << 1) | (v >> 3 & 1))
    s = lambda r, g, b: ((r >> 1) | ((r & 1) << 3)) << 8 | ((g >> 1) | ((g & 1) << 3)) << 4 | ((b >> 1) | ((b & 1) << 3))
    rgb = lambda w: (n(w >> 8 & 15), n(w >> 4 & 15), n(w & 15))
    if kind == 'xo':                                  # (cube XOR cube: 1-7, glassy)
        for i in range(1, 8):
            r, g, b = rgb(p[8 + i]); p[i] = s(r // 3, g // 2, min(15, b // 2 + 4))
    if kind in ('sh', 'sn', 'rl'):                    # (plane 3 cleared: 1-7, the cube's colours lit)
        for i in range(1, 8):
            r, g, b = rgb(p[8 + i]); p[i] = s(min(15, r + 5), min(15, g + 5), min(15, b + 3))
    return p

# ---------------------------------------------------------------- the reference
def row_spans(img):
    out = []
    for r in range(img.shape[0]):
        nz = np.nonzero(img[r])[0]
        out.append(None if not len(nz) else (int(nz[0]), int(nz[-1])))
    return out

class RefL:
    def __init__(s, kind, fx=24):
        s.kind = kind; s.F = frames(fx); s.SP = [row_runs(f) for f in s.F]
        s.scr = [np.zeros((200, 320), np.uint8) for _ in range(3)]; s.prev = [[], [], []]
    def clear(s, sc, x, y):
        if s.kind == 'wb': g = (x - 8) >> 4; sc[y:y + 140, g * 16:g * 16 + 160] = 0
        else: g = x >> 4; sc[y:y + 140, g * 16:g * 16 + 144] = 0
    def frame(s, buf, t, n, rec=(0,) * C.NST):
        sc = s.scr[buf]; kind = s.kind
        for (x, y) in s.prev[buf]: s.clear(sc, x, y)
        if kind == 'rf': sc[FLOOR:200] = 0
        s.prev[buf] = []
        for k in range(n):
            b_, kk = divmod(k, 12); tt = (t + C.BLKPH * b_) & 255
            x, y, f, lev = path(kind, tt, kk); im = s.F[f]; sp = s.SP[f]
            s.prev[buf].append((x, y))
            if kind == 'lm':
                v = sc[y:y + 140, x:x + 128]; sc[y:y + 140, x:x + 128] = np.where(im > 0, im, v); continue
            for r in range(140):
              for (a, b) in sp[r]:
                yy = y + r; xr = x
                if kind == 'wb': xr = x + wob(5 * r + 6 * tt + 40 * kk)
                if kind == 'ir':
                    hw = iris_hw(iris_r(t), abs(yy - 100))
                    if hw < 0: continue
                    a, b = max(a, 160 - hw - xr), min(b, 159 + hw - xr)
                    if a > b: continue
                src = im[r, a:b + 1]; d = sc[yy, xr + a:xr + b + 1]
                if kind == 'xo': d ^= src
                elif kind == 'gh':
                    m = np.array([(pat(lev, yy) >> (15 - ((xr + a + i) & 15))) & 1 for i in range(len(src))], bool)
                    d |= np.where(m, src, 0).astype(np.uint8)
                else: d[:] = src
                if kind in ('sh', 'sn', 'rl'):
                    xs = np.arange(xr + a, xr + b + 1)
                    if kind == 'sh': w = shimmer_words(t)[yy & 3]; hb = (w >> (15 - (xs & 15))) & 1
                    else:
                        c = relight_col(t) if kind == 'rl' else sheen_col(t)
                        hb = np.array([(pat(LV[hl_level(kind, (xx >> 4) - c)], yy) >> (15 - (xx & 15))) & 1 for xx in xs])
                    d &= np.where(hb.astype(bool), 7, 15).astype(np.uint8)
                if kind == 'rf':
                    yr = 2 * FLOOR - 1 - yy
                    if yr < 200:
                        m = np.array([(pat(8, yr) >> (15 - ((xr + a + i) & 15))) & 1 for i in range(len(src))], bool)
                        sc[yr, xr + a:xr + b + 1] |= np.where(m, src, 0).astype(np.uint8)
        C.text(sc, 1, 4, C.fmt3(n))
        for i, (c, r) in enumerate(C.RECPOS): C.text(sc, c, r, C.fmt3(rec[i]))
        return sc

if __name__ == '__main__':
    F = frames(); print(len(F), F[0].shape, 'radii', len(IRR), IRR[:5], IRR[-3:])
    xs = [path('sp', t, k)[0] for t in range(256) for k in range(12)]; print('x', min(xs), max(xs))
    xs = [path('wb', t, k)[0] for t in range(256) for k in range(12)]; print('wb x', min(xs), max(xs))
    ys = [path('rf', t, k)[1] for t in range(256) for k in range(12)]; print('rf y', min(ys), max(ys))
    import time; R = RefL('gh'); t0 = time.time(); R.frame(0, 5, 6); print('ref frame', time.time() - t0)
