"""FXLAB: a wireframe in smudge lines (LINES's: steep lines a block of up to 16 rows a blit, each row's pixel
picked by the halftone through the source's de Bruijn window; shallow lines a word column a blit). The halftone
holds the brush: 1, 2 or 3 pixels wide by depth. Three ways: depth-coloured and cleared; plane trails (one
plane cleared and drawn a frame, the palette turned); and again in depth colours, the palette fading through hues.
(C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D
import fx_mesh as M

Q, F = 32, 8
def steep_off(q, f): return [int(np.floor((f + 0.5) / 8 + r * q / 32)) for r in range(16)]
def shal_row(q, g): return [int(np.floor((g + 0.5) / 8 + p * q / 32)) for p in range(16)]
DB = [0, 0, 0, 0, 1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1]                 # B(2,4): its 16 four-bit windows all differ
def db_window(i): return sum(DB[(i + b) % 16] << b for b in range(4))
def db_word(rho): return sum(DB[(j + rho) % 16] << j for j in range(16))
BROWS = {1: [0], 2: [0, 1], 3: [-1, 0, 1], 4: [-2, 2], 5: [-2, 0, 2], 6: [-3, -1, 1, 3]}   # the brushes: offsets
NBR = len(BROWS)                                 # (4: a double line, 5: a line and two dotted-off rails, 6: four)
def brush(width):
    """the halftone: window(i) -> the pixel i (and its neighbours, staying in the word)"""
    h = [0] * 16
    for i in range(16):
        if width <= 3: px = {1: [i], 2: [i, i + 1 if i < 15 else i - 1], 3: [max(0, i - 1), i, min(15, i + 1)]}[width]
        else: px = [i + o for o in BROWS[width] if 0 <= i + o <= 15]       # (wider: what stays in the word)
        h[db_window(i)] = sum(0x8000 >> p for p in set(px))
    return h
def tables():
    ntab = np.zeros((Q + 1, F, 16), np.uint8); st = np.zeros((2, Q + 1, F, 16), np.uint16)
    shr = np.zeros((Q + 1, F, 16), np.uint8); shp = np.zeros((Q + 1, F, 16), np.uint16)
    for q in range(Q + 1):
        for f in range(F):
            off = steep_off(q, f)
            for s in range(16):
                n = 0
                while n < 16 and off[n] <= 15 - s: n += 1
                ntab[q, f, s] = n
            for c in range(2):
                for r in range(16): st[c, q, f, r] = db_word(off[r] + 4 * c)
            ro = shal_row(q, f)
            for p in range(16): shr[q, f, p] = ro[p]; shp[q, f, ro[p]] |= 0x8000 >> p
    return ntab, st, shr, shp
NTAB, ST, SHR, SHP = tables()

# ---- the object: an icosahedron round a turning cube
NF = 64
PHI = (1 + 5 ** 0.5) / 2
IV = np.array([(-1, PHI, 0), (1, PHI, 0), (-1, -PHI, 0), (1, -PHI, 0), (0, -1, PHI), (0, 1, PHI), (0, -1, -PHI), (0, 1, -PHI),
               (PHI, 0, -1), (PHI, 0, 1), (-PHI, 0, -1), (-PHI, 0, 1)], float) / 1.9
IE = sorted({tuple(sorted((a, b))) for a in range(12) for b in range(12) if a != b and abs(np.linalg.norm(IV[a] - IV[b]) - 2 / 1.9) < 1e-6})
CV = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * 0.45
CE = [(a + 12, b + 12) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count('1') == 1]
def frames():
    out = []
    for i in range(NF):
        t = 2 * math.pi * i / NF
        R1 = M.rotm(t, 2 * t, 0.5 * math.sin(t)); R2 = M.rotm(-2 * t, t, 3 * t)
        T = np.array([0.8 * math.sin(t), 0.3 * math.sin(2 * t), 4.0])
        W = np.vstack([IV @ R1.T * 1.4, CV @ R2.T]) + T
        P = [(int(round(160 + 160 * w[0] / w[2])), int(round(100 + 160 * w[1] / w[2]))) for w in W]
        zs = W[:, 2]; zmin, zmax = zs.min(), zs.max()
        lines = []
        for a, b in IE + CE:
            d = ((zs[a] + zs[b]) / 2 - zmin) / (zmax - zmin)
            lines.append((d, a, b, max(1, int(round(15 - 13 * d))), 3 if d < 0.3 else (2 if d < 0.62 else 1)))
        lines.sort(key=lambda l: -l[0])
        out.append((P, [(a, b, c, w) for d, a, b, c, w in lines]))
    return out

def sub_lines(x0, y0, x1, y1, width):
    """a wide steep line: 1-pixel lines side by side, one per brush offset (a smudge block can't reach into the next
    word, so a brush in the halftone thins at word edges); otherwise the line itself"""
    if width > 1 and abs(y1 - y0) >= abs(x1 - x0):
        return [(x0 + o, y0, x1 + o, y1, 1) for o in BROWS[width]]
    return [(x0, y0, x1, y1, width)]
def line_blits(x0, y0, x1, y1, width):
    """the blits of one line (wide steep lines: their 1-pixel lines'): ('s', px, y, ydir, n, cl, q, f, k) smudge
    blocks (the halftone: brush(1)) / ('h', w, y, ydir, n, q, g, rs, em)"""
    out = []
    if width > 1 and abs(y1 - y0) >= abs(x1 - x0):
        for sl in sub_lines(x0, y0, x1, y1, width): out += line_blits(*sl)
        return out
    dx, dy = x1 - x0, y1 - y0
    if abs(dy) >= abs(dx):
        if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        ydir = 1 if dy >= 0 else -1; ady = abs(dy)
        Mx = 0 if ady == 0 else (0xffff if dx == ady else (dx << 16) // ady)
        q = (Mx + 0x400) >> 11
        X = (x0 << 16) | 0x8000; y = y0; rows = ady + 1
        while rows > 0:
            px = X >> 16; f = (X & 0xffff) >> 13; s = px & 15
            n = min(int(NTAB[q, f, s]), rows)
            cl = 1 if s >= 13 else 0
            out.append(('s', px, y, ydir, n, cl, q, f, s - 4 * cl))
            rows -= n; y += n * ydir; X += n * Mx
    else:
        if dx < 0: x0, y0, x1, y1 = x1, y1, x0, y0; dx, dy = -dx, -dy
        ydir = 1 if dy >= 0 else -1; ady = abs(dy)
        K = (ady << 16) // dx; q = (K + 0x400) >> 11
        Yw = ((y0 << 16) | 0x8000) - (x0 & 15) * K
        for w in range(x0 >> 4, (x1 >> 4) + 1):
            xs = (x0 & 15) if w == x0 >> 4 else 0; xe = (x1 & 15) if w == x1 >> 4 else 15
            rb = Yw >> 16; g = (Yw & 0xffff) >> 13
            rs, re = int(SHR[q, g, xs]), int(SHR[q, g, xe]); n = re - rs + 1
            y = y0 + ydir * (rb - y0 + rs)
            em = (0xffff >> xs) & ((0xffff << (15 - xe)) & 0xffff)
            for t in BROWS[width]:
                out.append(('h', w, y + t, ydir, n, q, g, rs, em))
            Yw += K << 4
    return out

def model(fr, mode_planes=None):
    """mode 0: the screen (4 planes, colours, far to near) the asm should draw from cleared"""
    P, lines = fr
    S = np.zeros((4, 200, 20), np.uint16)
    H = brush(1)                                 # (steep lines are 1 pixel wide: wide ones drawn side by side)
    for a, b, c, w in lines:
        for bl in line_blits(*P[a], *P[b], w):
            if bl[0] == 's':
                _, px, y, ydir, n, cl, q, f, k = bl
                for r in range(n):
                    v = H[(int(ST[cl, q, f, r]) >> k) & 15]
                    for p in range(4):
                        if c >> p & 1: S[p, y, px >> 4] |= v
                        else: S[p, y, px >> 4] &= ~v & 0xffff
                    y += ydir
            else:
                _, wd, y, ydir, n, q, g, rs, em = bl
                for r in range(n):
                    v = int(SHP[q, g, rs + r]) & em
                    if 0 <= y < 200:
                        for p in range(4):
                            if c >> p & 1: S[p, y, wd] |= v
                            else: S[p, y, wd] &= ~v & 0xffff
                    y += ydir
    out = np.zeros((200, 320), np.uint8)
    for p in range(4):
        bits = np.unpackbits(S[p].byteswap().view(np.uint8).reshape(200, 40), axis=1)
        out |= (bits << p).astype(np.uint8)
    return out

def trail_pal(f):
    out = []
    for i in range(16):
        age = None
        for k in range(4):
            if i >> ((f - k) & 3) & 1: age = k; break
        out.append(0 if age is None else D.ste(*(int(v * (1 - age / 4.3)) for v in (255, 150, 60))))
    return out

def _data(a, words, bytes_):
    words('wlntab', [int(v) for v in NTAB.flatten()])          # (bytes as words: simple indexing)
    words('wlst', [int(v) for v in ST.flatten()])
    words('wlshr', [int(v) for v in SHR.flatten()])
    words('wlshp', [int(v) for v in SHP.flatten()])
    words('wlbrush', [w for k in range(1, NBR + 1) for w in brush(1)])        # (every brush's halftone: 1 pixel)
    br = []
    for k in range(1, NBR + 1):
        o = BROWS[k]; st = o[1] - o[0] if len(o) > 1 else 1
        assert all(o[j] == o[0] + j * st for j in range(len(o)))
        br += [len(o) - 1, o[0] & 0xffff, st]
    words('wlbrows', br)
    Fr = frames()
    nv = len(Fr[0][0]); nl = len(Fr[0][1])
    a('wlfr:')
    for P, lines in Fr:
        e = [v for xy in P for v in xy]
        xs = [x for x, y in P]; ys = [y for x, y in P]
        y0 = max(0, min(ys) - 2); y1 = min(199, max(ys) + 2); w0 = max(0, min(xs) - 2) >> 4; w1 = min(319, max(xs) + 2) >> 4
        xc = (w1 - w0 + 1) * 4
        e += [y0 * 160 + w0 * 8, xc, 160 - (xc - 1) * 2, y1 - y0 + 1]
        for a_, b_, c, w in lines: e += [a_ * 4, b_ * 4, c, w]
        for k in range(0, len(e), 16): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in e[k:k + 16]))
    a('WLREC\tequ\t%d' % (2 * (nv * 2 + 4 + nl * 4)))
    a('WLNV\tequ\t%d' % nv)
    a('WLNL\tequ\t%d' % nl)
    words('wlpal0', [0] + [D.ste(*(int(v * ((i - 1) / 14) ** 1.1) for v in (110, 225, 255))) for i in range(1, 16)])
    words('wlpal1', [w for f in range(4) for w in trail_pal(f)])
    pal2 = [0]
    for i in range(1, 16):
        h = (i - 1) / 15
        pal2.append(D.ste(*[255 * max(0, min(1, abs(((h * 6 + o) % 6) - 3) - 1)) for o in (0, 4, 2)]))
    words('wlpal2', pal2)
    import colorsys
    def depth(h):                                        # (mode 0's ramp in another hue)
        r, g, b = colorsys.hsv_to_rgb(h, 0.65, 1.0)
        return [0] + [D.ste(*(int(255 * v * ((i - 1) / 14) ** 1.1) for v in (r, g, b))) for i in range(1, 16)]
    hs = [0.53, 0.08, 0.33, 0.83]
    pf = []
    for k in range(128):                                 # (4 palettes, each held, then faded into the next)
        a, t = divmod(k, 32); t = max(0.0, (t - 16) / 16)
        p0, p1 = depth(hs[a]), depth(hs[(a + 1) % 4])
        dec = lambda v: [((v >> s_ & 7) << 1 | (v >> s_ + 3 & 1)) for s_ in (8, 4, 0)]
        pf += [D.ste(*(int((x0 + (x1 - x0) * t) * 17) for x0, x1 in zip(dec(c0), dec(c1)))) for c0, c1 in zip(p0, p1)]
    words('wlpalf', pf)

FX = [dict(name='Wireframe: smudge lines', init='wl_init', frame='wl_frame', pal='wlpal0', data=_data,
    bss='wlforce:\tds.w\t1\nwlbox:\tds.w\t8\nwlops:\tds.w\t4\nwlmode:\tds.w\t1\nwlcol:\tds.w\t1\nwlwid:\tds.w\t1\nwlcnt:\tds.w\t1',
    page=['LINES\'s smudge lines: a steep line is',
          'a blit a block of up to 16 rows, each',
          'row\'s pixel picked by the halftone',
          'through the source\'s de Bruijn window;',
          'a shallow one, a blit a word column.',
          'The halftone holds the brush: 1, 2 or 3',
          'pixels wide, by depth.',
          'Then: plane trails - one plane cleared',
          'and drawn a frame, the palette turned;',
          'then depth colours again, the palette',
          'fading from one hue to the next.'],
    asm=r'''wl_init:	move.w	#-1,wlforce
	lea	wlbox,a0
	moveq	#7,d0
.cl:	clr.w	(a0)+
	dbra	d0,.cl
	clr.w	wlmode
	clr.w	wlwid
	rts

;;; one line: d0-d3 = x0, y0, x1, y1; wlops: each plane's HOP.OP (0: not drawn); wlwid: the brush (1-3)
wl_line:	movem.l	d4-d7/a2-a5,-(sp)
	move.w	d2,d4				; dx, dy
	sub.w	d0,d4
	move.w	d3,d5
	sub.w	d1,d5
	move.w	d4,d6
	bpl.s	.a1
	neg.w	d6
.a1:	move.w	d5,d7
	bpl.s	.a2
	neg.w	d7
.a2:	cmp.w	d6,d7
	blt	.shal
;;; steep: smudge blocks
	tst.w	d4				; left to right
	bpl.s	.s1
	exg	d0,d2
	exg	d1,d3
	neg.w	d4
	neg.w	d5
.s1:	move.w	#160,a5				; ydir: DST_YINC
	tst.w	d5
	bpl.s	.s2
	move.w	#-160,a5
.s2:	moveq	#0,d6				; M = dx * 65536 / |dy| (0xffff if 45 degrees)
	tst.w	d7
	beq.s	.s3
	move.l	#$ffff,d6
	cmp.w	d4,d7
	beq.s	.s3
	moveq	#0,d6
	move.w	d4,d6
	swap	d6
	divu	d7,d6
	and.l	#$ffff,d6
.s3:	move.l	d6,wlM
	move.l	d6,d4				; q = (M + $400) >> 11
	add.l	#$400,d4
	lsr.l	#8,d4
	lsr.l	#3,d4
	move.w	d4,wlq
	move.w	d0,d4				; X = x0.8000 (16.16)
	swap	d4
	move.w	#$8000,d4
	addq.w	#1,d7				; rows
	move.w	d1,d3				; y
	move.w	a5,$30(a6)
	move.w	#2,$22(a6)
	move.w	#1,$36(a6)
.sb:	move.l	d4,d0				; px, f, s
	swap	d0
	move.w	d4,d1
	lsr.w	#8,d1
	lsr.w	#5,d1				; f
	move.w	d0,d2
	and.w	#15,d2				; s
	move.w	wlq,d5				; n = min(ntab[q][f][s], rows)
	lsl.w	#3,d5
	add.w	d1,d5
	lsl.w	#4,d5
	add.w	d2,d5				; ((q * 8 + f) * 16 + s)
	add.w	d5,d5
	lea	wlntab,a0
	move.w	0(a0,d5.w),d5
	cmp.w	d7,d5
	ble.s	.n1
	move.w	d7,d5
.n1:	lea	wlst,a0				; the source: st[cl][q][f]; k = s - 4 cl
	moveq	#0,d6
	cmp.w	#13,d2
	blt.s	.c0
	add.l	#%(STC)d,a0
	subq.w	#4,d2
.c0:	move.w	wlq,d6
	lsl.w	#3,d6
	add.w	d1,d6
	lsl.w	#5,d6				; (q * 8 + f) * 32
	add.w	d6,a0
	move.w	d3,d6				; the destination: row y, word px >> 4
	add.w	d6,d6
	lea	ymul160,a2
	move.w	0(a2,d6.w),d6
	lsr.w	#4,d0
	lsl.w	#3,d0
	add.w	d0,d6
	move.l	drawscr,a1
	add.w	d6,a1
	or.w	#$a000,d2			; BUSY SMUDGE, skew k
	lea	wlops,a3
	moveq	#3,d6
.sp:	move.w	(a3)+,d0
	beq.s	.sx
	move.w	d0,$3a(a6)
	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	d5,$38(a6)
	move.w	d2,d0
	bsr	blit_go
.sx:	addq.l	#2,a1
	dbra	d6,.sp
	sub.w	d5,d7				; rows -= n; y += n * ydir; X += n * M
	cmp.w	#160,a5
	beq.s	.yp
	sub.w	d5,d3
	bra.s	.yq
.yp:	add.w	d5,d3
.yq:
	move.l	wlM,d0
	mulu	d5,d0
	add.l	d0,d4
	tst.w	d7
	bgt	.sb
	bra	.done
;;; shallow: a word column a blit, the pattern rows
.shal:	tst.w	d4
	bpl.s	.h1
	exg	d0,d2
	exg	d1,d3
	neg.w	d4
	neg.w	d5
.h1:	move.w	#160,a5
	tst.w	d5
	bpl.s	.h2
	move.w	#-160,a5
	neg.w	d5
.h2:	moveq	#0,d6				; K = |dy| * 65536 / dx
	move.w	d5,d6
	swap	d6
	divu	d4,d6
	and.l	#$ffff,d6
	move.l	d6,wlM
	move.l	d6,d7				; q
	add.l	#$400,d7
	lsr.l	#8,d7
	lsr.l	#3,d7
	move.w	d7,wlq
	move.w	d1,d7				; Yw = y0.8000 - (x0 & 15) * K
	swap	d7
	move.w	#$8000,d7
	move.w	d0,d5
	and.w	#15,d5
	move.l	d6,d4
	mulu	d5,d4
	sub.l	d4,d7
	move.w	d1,wly0
	move.w	d0,wlx0
	move.w	d2,wlx1
	move.w	a5,$30(a6)
	move.w	#2,$22(a6)
	move.w	#1,$36(a6)
	move.w	#$0200,d0			; (HOP source; the OP per plane)
	move.w	d0,wlhop
	move.w	d0,d6
	lsr.w	#4,d6				; w from x0 >> 4 to x1 >> 4
	move.w	wlx0,d6
	lsr.w	#4,d6
.hw:	moveq	#0,d4				; xs, xe
	move.w	wlx0,d0
	lsr.w	#4,d0
	cmp.w	d0,d6
	bne.s	.x0
	move.w	wlx0,d4
	and.w	#15,d4
.x0:	moveq	#15,d5
	move.w	wlx1,d0
	lsr.w	#4,d0
	cmp.w	d0,d6
	bne.s	.x1
	move.w	wlx1,d5
	and.w	#15,d5
.x1:	move.l	d7,d0				; rb, g
	swap	d0
	move.w	d0,wlrb
	move.w	d7,d1
	lsr.w	#8,d1
	lsr.w	#5,d1
	move.w	wlq,d2				; ro = shr[q][g]
	lsl.w	#3,d2
	add.w	d1,d2
	lsl.w	#4,d2				; ((q * 8 + g) * 16)
	move.w	d2,d3
	add.w	d4,d3
	add.w	d3,d3
	lea	wlshr,a0
	move.w	0(a0,d3.w),d0			; rs
	move.w	d2,d3
	add.w	d5,d3
	add.w	d3,d3
	move.w	0(a0,d3.w),d1			; re
	sub.w	d0,d1
	addq.w	#1,d1				; n
	move.w	d1,wln
	add.w	d0,d2				; the source: shp[q][g][rs]
	add.w	d2,d2
	lea	wlshp,a0
	add.w	d2,a0
	move.w	wlrb,d1				; y = y0 + ydir * (rb - y0 + rs)
	sub.w	wly0,d1
	add.w	d0,d1
	cmp.w	#160,a5
	beq.s	.yd
	neg.w	d1
.yd:	add.w	wly0,d1
	moveq	#-1,d0				; the end mask: xs .. xe
	lsr.w	d4,d0
	moveq	#-1,d2
	not.w	d5
	and.w	#15,d5
	lsl.w	d5,d2
	and.w	d2,d0
	move.w	d0,$28(a6)
	lea	wlbrows,a1			; the brush: its rows (count - 1, the first, the step)
	move.w	wlwid,d2
	subq.w	#1,d2
	mulu	#6,d2
	add.w	d2,a1
	move.w	d1,d3
	add.w	2(a1),d3
	move.w	(a1),d5
.tr:	bsr	wl_col				; (d3: the row, d6: the word)
	add.w	4(a1),d3
	dbra	d5,.tr
	add.l	wlM,d7				; Yw += K << 4
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	add.l	wlM,d7
	addq.w	#1,d6
	move.w	wlx1,d0
	lsr.w	#4,d0
	cmp.w	d0,d6
	bls	.hw
	moveq	#-1,d0
	move.w	d0,$28(a6)
.done:	movem.l	(sp)+,d4-d7/a2-a5
	rts
;;; a word column's blit, each plane: a0 the source rows, d3 the first row, d6 the word, wln the rows
wl_col:	movem.l	d0-d2/d6/a0-a3,-(sp)
	move.w	d3,d0				; (the brush's extra rows may leave the screen: clipped)
	move.w	wln,d1
	cmp.w	#160,a5
	bne.s	.up
	tst.w	d0
	bmi.s	.no
	move.w	d0,d2
	add.w	d1,d2
	cmp.w	#200,d2
	bgt.s	.no
	bra.s	.ok
.up:	cmp.w	#199,d0
	bgt.s	.no
	move.w	d0,d2
	sub.w	d1,d2
	addq.w	#1,d2
	bmi.s	.no
.ok:	add.w	d0,d0
	lea	ymul160,a2
	move.w	0(a2,d0.w),d0
	lsl.w	#3,d6
	add.w	d6,d0
	move.l	drawscr,a1
	add.w	d0,a1
	lea	wlops,a3
	moveq	#3,d2
.pl:	move.w	(a3)+,d0
	beq.s	.px
	and.w	#$00ff,d0			; (the OP; HOP source)
	or.w	#$0200,d0
	move.w	d0,$3a(a6)
	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	d1,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
.px:	addq.l	#2,a1
	dbra	d2,.pl
.no:	movem.l	(sp)+,d0-d2/d6/a0-a3
	rts

wl_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	ft,d0				; the mode: a new one every 4 seconds (or the one wlforce says)
	ext.l	d0
	divu	#200,d0
	cmp.w	#3,d0
	blo.s	.m0
	moveq	#2,d0
.m0:	tst.w	wlforce
	bmi.s	.mf
	move.w	wlforce,d0
.mf:	cmp.w	wlmode,d0
	beq.s	.same
	move.w	d0,wlmode			; a new mode: both screens cleared
	bsr	clr_both
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	lea	wlbox,a0
	moveq	#7,d0
.cb:	clr.w	(a0)+
	dbra	d0,.cb
	clr.w	wlwid
.same:	move.w	ft,d0				; this frame's record
	and.w	#%(M)d,d0
	mulu	#WLREC,d0
	lea	wlfr,a4
	add.l	d0,a4
	move.l	a4,a5				; (the vertices)
	lea	WLNV*4(a4),a4
	move.w	wlmode,d0
	bne	.m1
;;; mode 0: last time's box cleared; each line its colour and brush, far to near
.md0:	lea	wlbox,a3
	move.l	drawscr,d0
	cmp.l	scr0,d0
	beq.s	.b0
	addq.l	#8,a3
.b0:	tst.w	6(a3)
	beq.s	.nc
	move.w	#$0000,$3a(a6)
	move.w	#2,$2e(a6)
	move.w	4(a3),$30(a6)
	move.l	drawscr,a0
	add.w	(a3),a0
	move.l	a0,$32(a6)
	move.w	2(a3),$36(a6)
	move.w	6(a3),$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
.nc:	move.l	(a4)+,(a3)+
	move.l	(a4)+,(a3)+
	move.w	#WLNL-1,wlcnt
.l0:	move.w	4(a4),d0			; its colour: OR the planes it has, AND NOT the others
	lea	wlops,a0
	moveq	#3,d1
.co:	lsr.w	#1,d0
	bcc.s	.c0
	move.w	#$0107,(a0)+
	bra.s	.c1
.c0:	move.w	#$0104,(a0)+
.c1:	dbra	d1,.co
	bsr	wl_brush
	bsr	wl_one
	addq.l	#8,a4
	subq.w	#1,wlcnt
	bpl.s	.l0
	rts
.m1:	cmp.w	#1,d0
	bne	.m2
;;; mode 1: plane f & 3 cleared, every line into it (OR); the palette turned
	move.w	ft,d0
	and.w	#3,d0
	move.w	d0,d1
	lsl.w	#5,d1
	lea	wlpal1,a1
	add.w	d1,a1
	movem.l	d0/a4-a5,-(sp)
	bsr	set_pal
	movem.l	(sp)+,d0/a4-a5
	lea	$ffff8a00.w,a6
	move.l	drawscr,a0			; the plane cleared (the others: earlier frames)
	add.w	d0,a0
	add.w	d0,a0
	move.w	#$0000,$3a(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.l	a0,$32(a6)
	move.w	#20,$36(a6)
	move.w	#200,$38(a6)
	move.w	d0,-(sp)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	(sp)+,d0
	lea	wlops,a0			; only that plane: OR
	clr.l	(a0)
	clr.l	4(a0)
	add.w	d0,d0
	move.w	#$0107,0(a0,d0.w)
	lea	8(a4),a4
	move.w	#WLNL-1,wlcnt
.l1:	bsr	wl_brush
	bsr	wl_one
	addq.l	#8,a4
	subq.w	#1,wlcnt
	bpl.s	.l1
	rts
;;; mode 2: as mode 0, the palette fading from one to the next
.m2:	move.w	ft,d0
	lsr.w	#1,d0
	and.w	#127,d0
	lsl.w	#5,d0
	lea	wlpalf,a1
	add.w	d0,a1
	movem.l	a4-a5,-(sp)
	bsr	set_pal
	movem.l	(sp)+,a4-a5
	lea	$ffff8a00.w,a6
	bra	.md0
;;; (a wide steep line: 1-pixel lines side by side at the brush's offsets - a smudge block stays in one word)
wl_one:	move.w	(a4),d0
	move.w	2(a5,d0.w),d1
	move.w	0(a5,d0.w),d0
	move.w	2(a4),d2
	move.w	2(a5,d2.w),d3
	move.w	0(a5,d2.w),d2
	movem.l	a4-a5,-(sp)
	move.w	wlwid,d4
	cmp.w	#1,d4
	beq.s	.one
	move.w	d2,d5				; steep? |dy| >= |dx|
	sub.w	d0,d5
	bpl.s	.p1
	neg.w	d5
.p1:	move.w	d3,d6
	sub.w	d1,d6
	bpl.s	.p2
	neg.w	d6
.p2:	cmp.w	d5,d6
	blt.s	.one
	lea	wlbrows,a0
	subq.w	#1,d4
	mulu	#6,d4
	add.w	d4,a0
	movem.w	d0-d3,-(sp)			; (sp: step, count - 1, offset, x0 y0 x1 y1)
	move.w	2(a0),-(sp)
	move.w	(a0),-(sp)
	move.w	4(a0),-(sp)
.ps:	movem.w	6(sp),d0-d3
	add.w	4(sp),d0
	add.w	4(sp),d2
	bsr	wl_line
	move.w	(sp),d0
	add.w	d0,4(sp)
	subq.w	#1,2(sp)
	bpl.s	.ps
	lea	14(sp),sp
	bra.s	.wx
.one:	bsr	wl_line
.wx:	movem.l	(sp)+,a4-a5
	rts
;;; the halftone: this line's brush (only when it changes)
wl_brush:	move.w	6(a4),d0
	cmp.w	wlwid,d0
	beq.s	.bx
	move.w	d0,wlwid
	subq.w	#1,d0
	lsl.w	#5,d0
	lea	wlbrush,a0
	add.w	d0,a0
	movem.l	(a0)+,d0-d3
	movem.l	d0-d3,(a6)
	movem.l	(a0),d0-d3
	movem.l	d0-d3,16(a6)
.bx:	rts
''' % dict(M=NF - 1, STC=(Q + 1) * F * 16 * 2))]
FX[0]['bss'] += '\nwlq:\tds.w\t1\nwlM:\tds.l\t1\nwly0:\tds.w\t1\nwlx0:\tds.w\t1\nwlx1:\tds.w\t1\nwlrb:\tds.w\t1\nwln:\tds.w\t1\nwlhop:\tds.w\t1'
