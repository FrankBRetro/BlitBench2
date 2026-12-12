# Reference models: CPU Bresenham (as the asm loops), blitter pattern lines (as the asm + blitter), tables.
import numpy as np
Q, F = 32, 8                                   # slope steps (0..32), phases (0..7)

def steep_off(q, f):                           # pixel offsets of a 16-row steep block from its start pixel
    return [int(np.floor((f + 0.5) / 8 + r * q / 32)) for r in range(16)]
def shal_row(q, g):                            # row of each pixel 0..15 in a 16-px shallow word block
    return [int(np.floor((g + 0.5) / 8 + p * q / 32)) for p in range(16)]

def tables():
    steep = np.zeros((Q + 1, F, 17), np.uint16); ntab = np.zeros((Q + 1, F, 16), np.uint8)
    shal_rows = np.zeros((Q + 1, F, 16), np.uint8); shal_pat = np.zeros((Q + 1, F, 16), np.uint16)
    for q in range(Q + 1):
        for f in range(F):
            off = steep_off(q, f)
            for r in range(16): steep[q, f, 1 + r] = 0x8000 >> off[r]
            for s in range(16):
                n = 0
                while n < 16 and off[n] <= 15 - s: n += 1
                ntab[q, f, s] = n
            ro = shal_row(q, f)
            for p in range(16):
                shal_rows[q, f, p] = ro[p]; shal_pat[q, f, ro[p]] |= 0x8000 >> p
    return steep, ntab, shal_rows, shal_pat

class Screen:
    def __init__(s): s.p = np.zeros((4, 200, 20), np.uint16)   # planes, rows, words
    def pix(s):
        out = np.zeros((200, 320), np.uint8)
        for p in range(4):
            bits = np.unpackbits(s.p[p].byteswap().view(np.uint8).reshape(200, 40), axis=1)
            out |= (bits << p).astype(np.uint8)
        return out

def cpu_line(S, x0, y0, x1, y1, c):
    dx, dy = x1 - x0, y1 - y0
    def put(x, y, m, w):
        for p in range(4):
            if c >> p & 1: S.p[p, y, w] |= m
            else: S.p[p, y, w] &= ~m & 0xffff
    if abs(dy) >= abs(dx):
        if dy < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        adx = abs(dx); err = dy >> 1; x, y = x0, y0
        for i in range(dy + 1):
            put(x, y, 0x8000 >> (x & 15), x >> 4)
            y += 1; err -= adx
            if err < 0: err += dy; x += 1 if dx > 0 else -1
    else:
        if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        ady = abs(dy); err = dx >> 1; x, y = x0, y0; acc = 0
        for i in range(dx + 1):
            acc |= 0x8000 >> (x & 15)
            nx = x + 1
            if (nx & 15) == 0 or i == dx: put(x, y, acc, x >> 4); acc = 0
            x = nx; err -= ady
            if err < 0:
                err += dx
                if acc: put(x - 1, y, acc, (x - 1) >> 4); acc = 0
                y += 1 if dy > 0 else -1

def blit(S, plane, op, rows, w0, y, yinc, n, skew=0, fxsr=False, em=0xffff):
    """xcount 1: per row (FXSR: two source words), shift register >> skew, endmask, OR / AND NOT"""
    sh = 0
    for r in range(n):
        words = rows[r]
        for wv in words: sh = ((sh << 16) | wv) & 0xffffffff
        v = (sh >> skew) & 0xffff & em
        if op == 'or': S.p[plane, y, w0] |= v
        else: S.p[plane, y, w0] &= ~v & 0xffff
        y += yinc

def blt_line(S, T, x0, y0, x1, y1, c):
    steep, ntab, shr, shp = T
    dx, dy = x1 - x0, y1 - y0
    ops = ['or' if c >> p & 1 else 'andn' for p in range(4)]
    if abs(dy) >= abs(dx):
        if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        ydir = 1 if dy >= 0 else -1; ady = abs(dy)
        M = 0 if ady == 0 else (0xffff if dx == ady else (dx << 16) // ady)
        q = (M + 0x400) >> 11
        X = (x0 << 16) | 0x8000; y = y0; rows = ady + 1
        while rows > 0:
            px = X >> 16; f = (X & 0xffff) >> 13; s = px & 15
            n = min(int(ntab[q, f, s]), rows)
            pat = steep[q, f]
            src = [[int(pat[r]), int(pat[r + 1])] for r in range(n)]   # (FXSR: the word before, then the row)
            for p in range(4): blit(S, p, ops[p], src, px >> 4, y, ydir, n, skew=s, fxsr=True)
            rows -= n; y += n * ydir; X += n * M
    else:
        if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        ydir = 1 if dy >= 0 else -1; ady = abs(dy)
        K = (ady << 16) // dx; q = (K + 0x400) >> 11
        Yw = ((y0 << 16) | 0x8000) - (x0 & 15) * K
        for w in range(x0 >> 4, (x1 >> 4) + 1):
            xs = (x0 & 15) if w == x0 >> 4 else 0; xe = (x1 & 15) if w == x1 >> 4 else 15
            rb = Yw >> 16; g = (Yw & 0xffff) >> 13
            ro = shr[q, g]; rs, re = int(ro[xs]), int(ro[xe]); n = re - rs + 1
            src = [[int(shp[q, g, rs + r])] for r in range(n)]
            rel = rb - y0 + rs; y = y0 + ydir * rel
            em = (0xffff >> xs) & ((0xffff << (15 - xe)) & 0xffff)
            for p in range(4): blit(S, p, ops[p], src, w, y, ydir, n, em=em)
            Yw += K << 4

if __name__ == '__main__':
    import random
    T = tables(); random.seed(1)
    tot = diff = miss = 0
    for k in range(3000):
        x0, x1 = random.randint(0, 319), random.randint(0, 319); y0, y1 = random.randint(12, 199), random.randint(12, 199)
        A = Screen(); B = Screen()
        cpu_line(A, x0, y0, x1, y1, 15); blt_line(B, T, x0, y0, x1, y1, 15)
        a = A.pix() > 0; b = B.pix() > 0
        tot += a.sum(); diff += (a ^ b).sum()
        # each line: same pixel count per major-axis step? (connected, 1 px per row/col)
        if b.sum() != a.sum(): miss += 1
        # erase with colour 0 by the same method must leave nothing
        blt_line(B, T, x0, y0, x1, y1, 0); cpu_line(A, x0, y0, x1, y1, 0)
        assert B.pix().sum() == 0 and A.pix().sum() == 0, (x0, y0, x1, y1)
    print('pixels %d, differing %d (%.2f%%), lines with a different count %d' % (tot, diff, 100 * diff / tot, miss))
    # out of range checks: the steep blocks never leave their word
    steep, ntab, _, _ = T
    for q in range(Q + 1):
        for f in range(F):
            off = steep_off(q, f)
            assert off[0] == 0 and max(off) <= 15
    print('tables ok:', steep.nbytes + ntab.nbytes, T[2].nbytes + T[3].nbytes, 'bytes')

# ---------------------------------------------------------------- smudge lines (steep), one source word a row
# The halftone holds the 16 single-pixel masks, but in de Bruijn order: a 16-bit cyclic sequence whose 16
# four-bit windows are all different. A row's source word is the sequence rotated by the row's pixel offset,
# the skew picks the window (bits k..k+3 of the skewed source: the halftone index), and so the pixel. Windows
# k <= 12 stay inside the word, so no FXSR and one source read a row; starts s >= 13 use k = s - 4 with the
# sequence rotated 4 more (a second table).
DB = [0,0,0,0,1,1,1,1,0,1,1,0,0,1,0,1]                 # B(2,4)
def db_window(i): return sum(DB[(i + b) % 16] << b for b in range(4))
assert len({db_window(i) for i in range(16)}) == 16
HALF = [0] * 16
for i in range(16): HALF[db_window(i)] = 0x8000 >> i
def db_word(rho): return sum(DB[(j + rho) % 16] << j for j in range(16))
def smudge_tables():
    t = np.zeros((2, Q + 1, F, 16), np.uint16)
    for c in range(2):
        for q in range(Q + 1):
            for f in range(F):
                off = steep_off(q, f)
                for r in range(16): t[c, q, f, r] = db_word(off[r] + 4 * c)
    return t

def blit_smudge(S, plane, op, words, w0, y, yinc, n, skew, garbage):
    sh = garbage                                   # whatever the last blit left in the buffer
    for r in range(n):
        sh = ((sh << 16) | words[r]) & 0xffffffff
        v = HALF[(sh >> skew) & 15]
        if op == 'or': S.p[plane, y, w0] |= v
        else: S.p[plane, y, w0] &= ~v & 0xffff
        y += yinc

def smudge_line(S, T, ST, x0, y0, x1, y1, c, rnd):
    steep, ntab, shr, shp = T
    dx, dy = x1 - x0, y1 - y0
    if abs(dy) < abs(dx): return blt_line(S, T, x0, y0, x1, y1, c)   # shallow: the pattern method
    ops = ['or' if c >> p & 1 else 'andn' for p in range(4)]
    if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
    ydir = 1 if dy >= 0 else -1; ady = abs(dy)
    M = 0 if ady == 0 else (0xffff if dx == ady else (dx << 16) // ady)
    q = (M + 0x400) >> 11
    X = (x0 << 16) | 0x8000; y = y0; rows = ady + 1
    while rows > 0:
        px = X >> 16; f = (X & 0xffff) >> 13; s = px & 15
        n = min(int(ntab[q, f, s]), rows)
        cl = 1 if s >= 13 else 0; k = s - 4 * cl
        words = [int(v) for v in ST[cl, q, f]]
        for p in range(4): blit_smudge(S, p, ops[p], words, px >> 4, y, ydir, n, k, rnd.getrandbits(32))
        rows -= n; y += n * ydir; X += n * M

if __name__ == '__main__':
    ST = smudge_tables(); random.seed(2); bad = 0
    for k in range(3000):
        x0, x1 = random.randint(0, 319), random.randint(0, 319); y0, y1 = random.randint(12, 199), random.randint(12, 199)
        B = Screen(); C = Screen()
        blt_line(B, T, x0, y0, x1, y1, 9); smudge_line(C, T, ST, x0, y0, x1, y1, 9, random)
        if (B.p != C.p).any(): bad += 1
        smudge_line(C, T, ST, x0, y0, x1, y1, 0, random); assert C.pix().sum() == 0
    print('smudge = pattern method on every line:', bad == 0, '(lines differing %d); table %d bytes' % (bad, ST.nbytes))
    print('halftone', ' '.join('%04x' % h for h in HALF))

# ---------------------------------------------------------------- v2: 32-row steep blocks, slopes in 1/64 steps
# (64 rows would need 1/128 steps to stay within 1/4 pixel: tables 4x the size.) Starts s >= 13 stay 16 rows.
QS, RS = 64, 32
def steep2_off(q, f, rows=RS):
    return [int(np.floor((f + 0.5) / 8 + r * q / QS)) for r in range(rows)]
def tables2():
    steep = np.zeros((QS + 1, F, RS + 1), np.uint16); ntab = np.zeros((QS + 1, F, 16), np.uint8)
    sm0 = np.zeros((QS + 1, F, RS), np.uint16); sm1 = np.zeros((QS + 1, F, 16), np.uint16)
    for q in range(QS + 1):
        for f in range(F):
            off = steep2_off(q, f)
            for r in range(RS):
                steep[q, f, 1 + r] = 0x8000 >> min(off[r], 15)
                sm0[q, f, r] = db_word(off[r] % 16)
            for r in range(16): sm1[q, f, r] = db_word((off[r] + 4) % 16)
            for s in range(16):
                n = 0; cap = 16 if s >= 13 else RS
                while n < cap and off[n] <= 15 - s: n += 1
                ntab[q, f, s] = n
    return steep, ntab, sm0, sm1

def steep2(S, T2, x0, y0, x1, y1, c, how):
    """steep lines in v2 blocks (the same pixels for 'pattern' and 'smudge'); None if shallow"""
    steep, ntab, sm0, sm1 = T2
    dx, dy = x1 - x0, y1 - y0
    if abs(dy) < abs(dx): return None
    if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
    ydir = 1 if dy >= 0 else -1; ady = abs(dy)
    M = 0 if ady == 0 else (0xffff if dx == ady else (dx << 16) // ady)
    q = (M + 0x200) >> 10
    X = (x0 << 16) | 0x8000; y = y0; rows = ady + 1
    while rows > 0:
        px = X >> 16; f = (X & 0xffff) >> 13; s = px & 15
        n = min(int(ntab[q, f, s]), rows)
        off = steep2_off(q, f)
        for r in range(n):
            m = 0x8000 >> (s + off[r]); w = px >> 4
            for p in range(4):
                if c >> p & 1: S.p[p, y + r * ydir, w] |= m
                else: S.p[p, y + r * ydir, w] &= ~m & 0xffff
        rows -= n; y += n * ydir; X += n * M
    return True

def blt_line2(S, T, T2, x0, y0, x1, y1, c):
    if steep2(S, T2, x0, y0, x1, y1, c, 'pattern') is None: blt_line(S, T, x0, y0, x1, y1, c)
smudge_line2 = blt_line2                              # (the same pixels by construction)

if __name__ == '__main__':
    T2 = tables2(); random.seed(3)
    worst = 0; bad = 0
    for k in range(3000):
        x0, x1 = random.randint(0, 319), random.randint(0, 319); y0, y1 = random.randint(22, 199), random.randint(22, 199)
        if abs(y1 - y0) < abs(x1 - x0): continue
        A = Screen(); blt_line2(A, T, T2, x0, y0, x1, y1, 15)
        P = A.pix() > 0
        # one pixel a row, within 1/2 pixel of the true line, connected
        ys = range(min(y0, y1), max(y0, y1) + 1)
        for y in ys:
            xs = np.nonzero(P[y])[0]
            if len(xs) != 1: bad += 1; break
            t = (y - y0) / (y1 - y0) if y1 != y0 else 0
            worst = max(worst, abs(xs[0] - (x0 + t * (x1 - x0))))
        B = A; blt_line2(B, T, T2, x0, y0, x1, y1, 0); assert B.pix().sum() == 0
    print('v2 steep: rows with != 1 pixel:', bad, ' worst distance from the true line: %.2f px' % worst)
    st, nt, s0, s1 = T2
    print('v2 tables: steep %d, ntab %d, smudge %d + %d bytes' % (st.nbytes, nt.nbytes, s0.nbytes, s1.nbytes))
