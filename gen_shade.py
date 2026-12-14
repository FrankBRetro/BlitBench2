"""Shaded fills for the cube and the torus (fills 10-25): a light level at each corner, stepped down the edges with
the x, interpolated along each row. Eight looks, each by the CPU (even fill) and the blitter (odd):
  1x / 1y / 1xy   one plane: a 4 x 4 ordered dither of the level
  cx / cy / cxy   coloured: planes 1-3 a colour a face (colour 2h), plane 0 the dither between its dark (2h) and
                  light (2h + 1) shade
  rx / ry         a ramp: colours 8-15 eight shades - x: 15 levels, a shade or a checker of two neighbours;
                  y: 113 levels, a shade and the dither's 16 levels towards the next
x: a level a word (the blitter: smudge - the level the source word's low nibble, the halftone RAM the 16 patterns of
a row phase, the rows in 4 passes); y: a level a row (the row's words: the blitter's halftone lines, a pattern span);
xy: x, AND a light from above a level a row (the blitter: the row's pattern in its 3 end masks, over the smudge).
(C) 2026 Francis C Bullen"""
import math
import numpy as np

BAY = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
BAY2 = [[12, 9, 0, 7], [15, 14, 11, 10], [8, 13, 6, 1], [5, 2, 3, 4]]    # (with BAY: AND near a product)
LOOKS = ['1x', '1y', '1xy', 'cx', 'cy', 'cxy', 'rx', 'ry']
FIRST = 10                                              # fill = FIRST + 2 * look (+1: the blitter)
QN, QO = 1792, 768                                      # the tuned smudge's level table: levels -768 ... 1023
RECIP = [0] + [min(32767, int(round(65536 / dx))) for dx in range(1, 321)]   # (65536 / dx: the slope by a muls)
NAMES = ['Shading, 1 plane, by word', 'Shading, 1 plane, by row', 'Shading, 1 plane, word x row', 'Shading, colour, by word',
         'Shading, colour, by row', 'Shading, colour, word x row', 'Shading, ramp, by word', 'Shading, ramp, by row']
TXT = ['1PX CPU ', '1PX SMU ', '1PY CPU ', '1PY BLT ', '1PXY CPU', '1PXY SMU', 'COLX CPU', 'COLX SMU', 'COLY CPU',
       'COLY BLT', 'COLXYCPU', 'COLXYSMU', 'RMPX CPU', 'RMPX SMU', 'RMPY CPU', 'RMPY BLT']

def thr(q): return q if q < 15 else 16                  # a level index (0-15): 15 is all set
def pat(q, ph, M=BAY): return sum(0x8000 >> x for x in range(16) if M[ph][x & 3] < thr(q))
def patn(n, ph, M=BAY): return sum(0x8000 >> x for x in range(16) if M[ph][x & 3] < n)
def ylev(y): return max(0, 16 - (y - 24) // 16)         # xy: the light from above (16 at the top row ... 6)
def mp(y): return patn(ylev(y), y & 3, BAY2)
RQ = [(q * 14 + 7) // 15 for q in range(16)]           # ramp x: a level index to its 15 levels
def chk(y): return 0x5555 if y & 1 == 0 else 0xaaaa
def ramp_words(R, y):
    c = 8 + R // 2; c1 = c + 1 if R & 1 else c
    return [((0xffff ^ chk(y)) if c >> p & 1 else 0) | (chk(y) if c1 >> p & 1 else 0) for p in range(4)]
def rampy_words(v, y):
    F = (v * 112) >> 8; c = 8 + F // 16; P = patn(F % 16, y & 3)
    c1 = min(15, c + 1)
    return [((0xffff ^ P) if c >> p & 1 else 0) | (P if c1 >> p & 1 else 0) for p in range(4)]
CODE = {0: 0, 0xffff: 1, 0x5555: 2, 0xaaaa: 3}          # ramp x by smudge: a plane's word as a 2-bit code
def ramp_code(R, par):
    w = ramp_words(R, par)
    return sum(CODE[w[p]] << (4 * p) for p in range(4))

# ---------------------------------------------------------------- the corners' levels
def level(nl): return int(round(255 * (0.12 + 0.88 * max(0.0, float(nl)))))

def cube_levels(big=False):
    import gen_cube as C
    out = []
    for f in range(C.NFR):
        R = C.rot_big(f) if big else C.rot(f)
        out.append(bytes(level((R @ (np.array(v, float) / np.linalg.norm(v))) @ C.LIGHT) for v in C.VERTS))
    return out

def torus_levels(big=False):
    import gen_torus as T, math
    out = []
    for f in range(T.NFR):
        R = T.rot_big(f) if big else T.rot(f)
        b = []
        for i in range(T.NU):
            u = 2 * math.pi * i / T.NU
            for j in range(T.NV):
                v = 2 * math.pi * j / T.NV
                b.append(level((R @ np.array((math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v)))) @ T.LIGHT))
        out.append(bytes(b))
    return out

def torus_hue(idx): return 1 + (idx[0] // 8 // 2) % 3  # (gen_torus: NV 8; 3 colours, a colour every 2 segments)
def cube_hue(idx):
    import gen_cube as C
    return 1 + C.FACES[C.face_id(idx)][0]                # a colour an axis: opposite faces alike (colours 4-15)
def colF(F, ph):
    """coloured: a face's 4 shades (colours 4h + 0-3): F 0-48 -> planes 0 / 1's words (the dither towards the next)"""
    s = min(3, F >> 4); sub = F - 16 * s; P = patn(sub, ph); s1 = min(3, s + 1)
    return [((0xffff ^ P) if s >> p & 1 else 0) | (P if s1 >> p & 1 else 0) for p in (0, 1)]
def colq(q): return q * 48 // 15                       # a level index (by word) -> F
def colv(v): return (v * 48) >> 8                       # a level (by row) -> F

# ---------------------------------------------------------------- the mirror (as the asm, integer for integer)
def tdiv(a, b): return -(abs(a) // abs(b)) if (a < 0) != (b < 0) else abs(a) // abs(b)

def face_spans(pts, lv):
    """spanl / spanr / levl / levr as the asm's span_edge_l: the x stepped 16.16 from the top end, the level 9.7"""
    ys = [p[1] for p in pts]; y0, y1 = min(ys), max(ys)
    L = {y: 0x7fff for y in range(y0, y1 + 1)}; R = {y: -1 for y in range(y0, y1 + 1)}; LL = {}; LR = {}
    n = len(pts)
    for k in range(n):
        (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % n]; va, vb = lv[k], lv[(k + 1) % n]
        if yb < ya: xa, ya, xb, yb, va, vb = xb, yb, xa, ya, vb, va
        dy = yb - ya
        if dy == 0:
            for x, v in ((xa, va), (xb, vb)):
                if x < L[ya]: L[ya] = x; LL[ya] = v
                if x > R[ya]: R[ya] = x; LR[ya] = v
            continue
        dx = xb - xa; adx = abs(dx); q, r = divmod(adx, dy); step = (q << 16) | ((r << 16) // dy)
        if dx < 0: step = -step
        X = (xa << 16) | 0x8000
        lstep = tdiv((vb - va) << 7, dy); Lv = va << 7
        for y in range(ya, yb + 1):
            x = (X >> 16) & 0xffff
            if x >= 0x8000: x -= 0x10000
            v = (Lv & 0xffff) >> 7
            if x < L[y]: L[y] = x; LL[y] = v
            if x > R[y]: R[y] = x; LR[y] = v
            X = (X + step) & 0xffffffff; Lv = (Lv + lstep) & 0xffff
    return y0, y1, L, R, LL, LR

def xlevels(xl, xr, l, r):
    """a q (0-15) a word from gl to gr, as the asm's xlev"""
    dx = xr - xl
    s = tdiv((r - l) << 7, dx) if dx else 0
    gl, gr = xl >> 4, xr >> 4
    Lw = (l << 7) + (16 * gl + 8 - xl) * s
    out = []
    for g in range(gl, gr + 1):
        v = Lw >> 7
        v = 0 if v < 0 else 255 if v > 255 else v
        out.append(v >> 4); Lw += 16 * s
    return out

def tuned_levels(xl, xr, l, r):
    """the tuned smudge's: the slope by the reciprocal table, the first group's level, then a fixed step a group (the
    source stepping through qtab by SRC_XINC)"""
    if xr - xl < 16: l, s = (l + r) >> 1, 0           # (a short row: its middle's level, flat)
    else: s = ((r - l) * RECIP[xr - xl]) >> 9
    gl, gr = xl >> 4, xr >> 4
    v0 = l + (((16 * gl + 8 - xl) * s) >> 7)
    d = (s + 4) >> 3
    return [min(255, max(0, v0 + k * d)) >> 4 for k in range(gr - gl + 1)]

def shade_fill(S, fr, lev, look, hues, tuned=False):
    """S.p[plane, y, group]; fr: v (corners), faces (colour, idx); lev: the frame's corner levels; hues: a face's"""
    lk = LOOKS[look]
    for (c, idx), h in zip(fr['faces'], hues):
        pts = [fr['v'][i] for i in idx]; lv = [lev[i] for i in idx]
        y0, y1, L, R, LL, LR = face_spans(pts, lv)
        for y in range(y0, y1 + 1):
            xl, xr = L[y], R[y]; gl, gr = xl >> 4, xr >> 4
            ml = 0xffff >> (xl & 15); mr = (0xffff << (15 - (xr & 15))) & 0xffff
            if lk[1] == 'y': vrow = (LL[y] + LR[y]) >> 1
            elif tuned: qs = tuned_levels(xl, xr, LL[y], LR[y])
            else: qs = xlevels(xl, xr, LL[y], LR[y])
            for g in range(gl, gr + 1):
                m = 0xffff
                if g == gl: m &= ml
                if g == gr: m &= mr
                if lk == '1y': w0 = pat(vrow >> 4, y & 3)
                elif lk in ('1x', '1xy'):
                    w0 = pat(qs[g - gl], y & 3)
                    if lk.endswith('xy'): w0 &= mp(y)
                if lk[0] == '1': W = [w0]
                elif lk[0] == 'c':
                    W = colF(colv(vrow) if lk == 'cy' else colq(qs[g - gl]), y & 3)
                    if lk == 'cxy': W = [w & mp(y) for w in W]
                    W = W + [0xffff if h >> p & 1 else 0 for p in (0, 1)]
                elif lk == 'rx': W = ramp_words(RQ[qs[g - gl]], y)
                else: W = rampy_words(vrow, y)
                for p, w in enumerate(W):
                    o = int(S.p[p, y, g]); S.p[p, y, g] = o ^ ((o ^ w) & m)

PAL1 = [(0, 0, 0), (224, 208, 176)] + [(0, 0, 0)] * 13 + [(255, 255, 255)]
_H = [(0, 0, 0), (230, 80, 60), (90, 200, 90), (80, 120, 240), (240, 200, 70), (200, 90, 220), (70, 210, 220), (255, 255, 255)]
_H4 = [(0, 0, 0), (235, 75, 55), (80, 215, 95), (90, 140, 255)]  # (colours 0-3: the background)
PALC = [tuple(v * k for v in _H4[i // 4]) for i in range(16) for k in ([0.2, 0.45, 0.72, 1.0][i % 4],)]
PALR = [(0, 0, 0)] + [(224, 208, 176)] + [(0, 0, 0)] * 6 + [(255 * t, 200 * t ** 1.3, 140 * t ** 2) for t in [(i + 1) / 8 for i in range(8)]]
def ste_word(rgb):
    def g(v):
        n = int(round(v / 255 * 15)); return ((n >> 1) | ((n & 1) << 3)) & 15
    return (g(rgb[0]) << 8) | (g(rgb[1]) << 4) | g(rgb[2])

# ---------------------------------------------------------------- the STE: the CPU and the blitter
def _cpu_asm(first=FIRST):
    return r''';;; ---- the shaded fills (gen_shade.py): fill 10-25 on the cube and the torus. Each face: its corners' levels
;;;      (objl: the frame's, a byte a corner), the edges stepped into spanl / spanr and levl / levr, then its rows
fill_shade:
	move.w	fill,d0
	sub.w	#%(FIRST)d,d0
	move.w	d0,d1
	and.w	#1,d1
	move.w	d1,spblt
	lsr.w	#1,d0
	move.w	d0,slook
	move.l	#lbuf,xlbase
	clr.w	shp4				; shp4: coloured; shp1: one plane; shxy: x 0, y 1, xy 2
	clr.w	shp1
	cmp.w	#3,d0
	bhs.s	.c
	move.w	#1,shp1
	bra.s	.k
.c:	cmp.w	#6,d0
	bhs.s	.k
	move.w	#1,shp4
	subq.w	#3,d0
.k:	move.w	d0,shxy
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
.face:	move.l	fptr,a4
	moveq	#0,d0
	move.b	1(a4),d0			; the face's colour (1-3): the cube's by its face's axis, the torus's band
	tst.w	shadd
	beq.s	.th
	lea	cubehue,a0
	move.b	0(a0,d0.w),d0
.th:	move.w	d0,fhue
	move.l	objl,a5				; the corners' levels
	lea	fvl,a1
	lea	2(a4),a3
	moveq	#3,d1
.lv:	moveq	#0,d0
	move.b	(a3)+,d0
	moveq	#0,d2
	move.b	0(a5,d0.w),d2
	move.w	d2,(a1)+
	dbra	d1,.lv
	move.w	fvl,(a1)			; (the first again)
	bsr	face_corners
	move.w	fymin,d2
	move.w	fymax,d3
	sub.w	d2,d3
	add.w	d2,d2
	lea	spanl,a0
	add.w	d2,a0
	lea	spanr,a1
	add.w	d2,a1
	move.w	#$7fff,d0
	moveq	#-1,d1
.i:	move.w	d0,(a0)+
	move.w	d1,(a1)+
	dbra	d3,.i
	lea	fvx,a2
	lea	fvl,a3
	move.w	fnv,ecnt
	subq.w	#1,ecnt
.e:	movem.w	(a2),d0-d3
	movem.w	(a3),d6-d7
	move.l	a3,-(sp)
	bsr	span_edge_l
	move.l	(sp)+,a3
	addq.w	#4,a2
	addq.w	#2,a3
	subq.w	#1,ecnt
	bpl.s	.e
	move.w	slook,d0
	add.w	d0,d0
	add.w	spblt,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	shrows,a0
	move.l	0(a0,d0.w),a0
	jsr	(a0)
	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

;;; an edge (d0, d1)-(d2, d3) with its ends' levels d6, d7 into spanl / spanr and levl / levr: the x 16.16, the
;;; level 9.7, from the top end (keeps a2)
span_edge_l:
	cmp.w	d1,d3
	bge.s	.o
	exg	d0,d2
	exg	d1,d3
	exg	d6,d7
.o:	lea	spanl,a0
	lea	spanr,a1
	lea	levl,a5
	lea	levr,a6
	move.w	d3,d4
	sub.w	d1,d4				; dy
	bne.s	.sl
	add.w	d1,d1				; flat: both ends on the row
	move.w	d6,d5
	bsr.s	.put
	move.w	d2,d0
	move.w	d7,d5
.put:	cmp.w	0(a0,d1.w),d0
	bge.s	.p1
	move.w	d0,0(a0,d1.w)
	move.w	d5,0(a5,d1.w)
.p1:	cmp.w	0(a1,d1.w),d0
	ble.s	.p2
	move.w	d0,0(a1,d1.w)
	move.w	d5,0(a6,d1.w)
.p2:	rts
.sl:	sub.w	d6,d7				; the level's step: (end - start) << 7 / dy
	ext.l	d7
	lsl.l	#7,d7
	divs	d4,d7
	lsl.w	#7,d6				; the level, 9.7
	moveq	#0,d5
	move.w	d2,d5
	sub.w	d0,d5				; dx
	smi	esgn
	bpl.s	.ps
	neg.w	d5
.ps:	divu	d4,d5				; r : q
	moveq	#0,d3
	move.w	d5,d3
	swap	d3				; q << 16
	clr.w	d5
	divu	d4,d5				; (r << 16) / dy
	move.w	d5,d3
	tst.b	esgn
	beq.s	.pos
	neg.l	d3
.pos:	swap	d0
	move.w	#$8000,d0			; X
	add.w	d1,d1
.l:	swap	d0
	move.w	d6,d5
	lsr.w	#7,d5
	cmp.w	0(a0,d1.w),d0
	bge.s	.a
	move.w	d0,0(a0,d1.w)
	move.w	d5,0(a5,d1.w)
.a:	cmp.w	0(a1,d1.w),d0
	ble.s	.b
	move.w	d0,0(a1,d1.w)
	move.w	d5,0(a6,d1.w)
.b:	swap	d0
	add.l	d3,d0
	add.w	d7,d6
	addq.w	#2,d1
	dbra	d4,.l
	rts

;;; the row srow: d0 = left x, d1 = right x, d2 / d3 = the left / right levels, a2 = the row on the screen
row_get:
	move.w	srow,d4
	add.w	d4,d4
	lea	spanl,a0
	move.w	0(a0,d4.w),d0
	lea	spanr,a0
	move.w	0(a0,d4.w),d1
	lea	levl,a0
	move.w	0(a0,d4.w),d2
	lea	levr,a0
	move.w	0(a0,d4.w),d3
	lea	ytab,a0
	move.l	drawscr,a2
	add.w	0(a0,d4.w),a2
	rts

;;; a word a group into lbuf (gl to gr): table a6's word for the level's q (0-15) at the group's middle - the
;;; level from d2 (at x d0) to d3 (at x d1); keeps d0-d3, a2
xlev:	movem.l	d0-d3,-(sp)
	move.w	d1,d4
	sub.w	d0,d4				; dx
	sub.w	d2,d3
	ext.l	d3
	lsl.l	#7,d3
	tst.w	d4
	beq.s	.z
	divs	d4,d3				; the level a pixel, 9.7
	bra.s	.s
.z:	moveq	#0,d3
.s:	move.w	d0,d5
	lsr.w	#4,d5				; gl
	move.w	d1,d6
	lsr.w	#4,d6				; gr
	move.w	d5,d7
	lsl.w	#4,d7
	addq.w	#8,d7
	sub.w	d0,d7				; the first group's middle - x
	muls	d3,d7
	ext.l	d2
	lsl.l	#7,d2
	add.l	d7,d2				; the level at it
	muls	#16,d3				; a group's step
	move.l	xlbase,a0
	add.w	d5,a0
	add.w	d5,a0
	sub.w	d5,d6
	move.l	#255,d5
.w:	move.l	d2,d7
	asr.l	#7,d7
	bpl.s	.p
	moveq	#0,d7
.p:	cmp.l	d5,d7
	ble.s	.q
	move.l	d5,d7
.q:	lsr.w	#4,d7
	add.w	d7,d7
	move.w	0(a6,d7.w),(a0)+
	add.l	d3,d2
	dbra	d6,.w
	movem.l	(sp)+,d0-d3
	rts

;;; the end masks: d0 / d1 = left / right x -> d4 = the left mask, d5 = the right, d6 = gl, d7 = groups - 1
masks:	move.w	d0,d6
	lsr.w	#4,d6
	move.w	d1,d7
	lsr.w	#4,d7
	sub.w	d6,d7
	move.w	d0,d4
	and.w	#15,d4
	add.w	d4,d4
	lea	emleft,a0
	move.w	0(a0,d4.w),d4
	move.w	d1,d5
	and.w	#15,d5
	add.w	d5,d5
	lea	emright,a0
	move.w	0(a0,d5.w),d5
	tst.w	d7
	bne.s	.m
	and.w	d5,d4
	move.w	d4,d5
.m:	rts

;;; the CPU: lbuf's words (gl on) into plane 0 (AND d3 when the look is xy), and the colour's planes 1-3 (shcol) if
;;; shp4; the end words masked
cpu_row:
	bsr	masks
	move.l	a2,a3
	move.w	d6,d0
%(GOFF)s
	add.w	d0,a3
	lea	lbuf,a1
	add.w	d6,a1
	add.w	d6,a1
	move.w	d4,d2				; this group's mask
.g:	move.w	(a1)+,d1
	and.w	d3,d1
	tst.w	d7
	bne.s	.n
	move.w	d5,d2				; (the last group: the right mask; one group: both)
.n:	move.w	(a3),d0
	eor.w	d1,d0
	and.w	d2,d0
	eor.w	d0,(a3)
	addq.w	#%(GS)d,a3
	moveq	#-1,d2
	dbra	d7,.g
	rts

;;; the CPU, coloured: lbuf's words are offsets into the row phase's table (a5: planes 0 and 1's words a level), AND
;;; d3 when xy; planes 2 and 3 the colour's (shcol)
cpu_row2:
	bsr	masks
	move.l	a2,a3
	move.w	d6,d0
%(GOFF)s
	add.w	d0,a3
	lea	lbuf,a1
	add.w	d6,a1
	add.w	d6,a1
	move.w	d4,d2
	movem.w	shcol,d4/d6
.g:	move.w	(a1)+,d0
	lea	0(a5,d0.w),a4
	tst.w	d7
	bne.s	.n
	move.w	d5,d2
.n:	move.w	(a4)+,d1
	and.w	d3,d1
	move.w	(a3),d0
	eor.w	d1,d0
	and.w	d2,d0
	eor.w	d0,(a3)
	move.w	(a4),d1
	and.w	d3,d1
	move.w	%(P1)d(a3),d0
	eor.w	d1,d0
	and.w	d2,d0
	eor.w	d0,%(P1)d(a3)
	move.w	%(P2)d(a3),d0
	eor.w	d4,d0
	and.w	d2,d0
	eor.w	d0,%(P2)d(a3)
	move.w	%(P3)d(a3),d0
	eor.w	d6,d0
	and.w	d2,d0
	eor.w	d0,%(P3)d(a3)
	addq.w	#%(GS)d,a3
	moveq	#-1,d2
	dbra	d7,.g
	rts

;;; the CPU, the ramp: lbuf's words are offsets into the row's 4-word table (a5)
cpu_rowt:
	bsr	masks
	move.l	a2,a3
	move.w	d6,d0
%(GOFF)s
	add.w	d0,a3
	lea	lbuf,a1
	add.w	d6,a1
	add.w	d6,a1
	move.w	d4,d2
.g:	move.w	(a1)+,d0
	lea	0(a5,d0.w),a4
	tst.w	d7
	bne.s	.n
	move.w	d5,d2
.n:
%(T4)s
	addq.w	#%(GS)d,a3
	moveq	#-1,d2
	dbra	d7,.g
	rts

;;; a row by the CPU, a word for all its groups: d0 / d1 = x, a2 = the row, d4 = plane 0's word (planes 1-3 too, as
;;; d5 / d6 / d7, if shp4)
cpu_rowc:
	movem.w	d4-d7,shw
	bsr	masks
	move.l	a2,a3
	move.w	d6,d0
%(GOFF)s
	add.w	d0,a3
	move.w	d4,d2
	lea	shw,a4
.g:	tst.w	d7
	bne.s	.n
	move.w	d5,d2
.n:	move.w	(a3),d0
	move.w	(a4),d1
	eor.w	d1,d0
	and.w	d2,d0
	eor.w	d0,(a3)
	tst.w	shp4
	beq.s	.x
%(C3)s
.x:	addq.w	#%(GS)d,a3
	moveq	#-1,d2
	dbra	d7,.g
	rts

;;; ---- the looks' rows: the CPU's (the rows top to bottom)
;;; the colour 4h's planes 2 and 3 into shcol
sh_hue:	move.w	fhue,d7
	lea	shcol,a0
	moveq	#0,d6
	btst	#0,d7
	beq.s	.c0
	moveq	#-1,d6
.c0:	move.w	d6,(a0)+
	moveq	#0,d6
	btst	#1,d7
	beq.s	.c1
	moveq	#-1,d6
.c1:	move.w	d6,(a0)+
	rts

sh_rows_cpu:
	bsr	sh_hue
	move.w	fymin,srow
.r:	bsr	sh_cpu_one
	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble.s	.r
	rts
sh_cpu_one:					; the CPU's row srow
	bsr	row_get
	move.w	srow,d4
	and.w	#3,d4
	move.w	slook,d5
	cmp.w	#6,d5
	bhs	.ramp
	tst.w	shp4
	bne.s	.col
	cmp.w	#1,shxy
	beq.s	.y
	lsl.w	#5,d4				; one plane, x / xy: the row phase's 16 patterns
	lea	shpat,a6
	add.w	d4,a6
	bsr	xlev
	bsr	.mp
	bsr	cpu_row
	bra	.nx
.y:	add.w	d3,d2				; one plane, y: the row's level (the middle's)
	lsr.w	#1,d2
	lsr.w	#4,d2
	add.w	d2,d2
	lsl.w	#5,d4
	lea	shpat,a0
	add.w	d4,a0
	move.w	0(a0,d2.w),d4
	bsr	cpu_rowc
	bra	.nx
.col:	cmp.w	#1,shxy
	beq.s	.cy
	lsl.w	#6,d4				; coloured, x / xy: the row phase's planes 0 / 1 words a level
	lea	colx,a5
	add.w	d4,a5
	lea	shq4,a6
	bsr	xlev
	bsr	.mp
	bsr	cpu_row2
	bra	.nx
.cy:	add.w	d3,d2				; coloured, y: the row's 4 words
	lsr.w	#1,d2
	add.w	d2,d2
	add.w	d2,d2
	lsl.w	#5,d4
	lsl.w	#5,d4
	lea	coly,a0
	add.w	d4,a0
	add.w	d2,a0
	movem.w	(a0),d4-d5
	movem.w	shcol,d6-d7
	move.w	#1,shp4
	bsr	cpu_rowc
	bra	.nx
.mp:	moveq	#-1,d3				; xy: AND the light from above
	cmp.w	#2,shxy
	bne.s	.m0
	move.w	srow,d3
	add.w	d3,d3
	lea	shmp,a0
	move.w	0(a0,d3.w),d3
.m0:	rts
.ramp:	cmp.w	#7,d5
	beq	.ry
	move.w	srow,d4				; ramp x: the row parity's table
	and.w	#1,d4
	lea	rxoff,a6
	lea	rxw,a5
	tst.w	d4
	beq.s	.r0
	lea	rxw+120,a5
.r0:	bsr	xlev
	bsr	cpu_rowt
	bra.s	.nx
.ry:	add.w	d3,d2				; ramp y: the row's 4 words
	lsr.w	#1,d2
	add.w	d2,d2
	add.w	d2,d2
	add.w	d2,d2				; v * 8
	lsl.w	#5,d4
	lsl.w	#6,d4				; (2048 bytes a row phase)
	lea	rywords,a0
	add.w	d4,a0
	add.w	d2,a0
	movem.w	(a0),d4-d7
	move.w	#1,shp4
	bsr	cpu_rowc
	clr.w	shp4
.nx:	rts

'''.replace('%(FIRST)d', str(first))

TUNED = r''';;; ---- the tuned smudge (the fill's high byte bit 2, or T): no level words worked out at all - the level is linear
;;;      along a row, so the source steps through a table of them (qtab: a word a level, the q its low nibble) with
;;;      SRC_XINC twice the level's step a group (a source stepping back shifts the other way: FXSR, a word read
;;;      first). The rows in one tight pass (pointers, no calls; the slope by a reciprocal table, a muls), a
;;;      descriptor each (dsc: SRC, DST, ENDMASK1-3, X_COUNT, SRC_XINC, CTRL+SKEW) by row phase; then the blits from
;;;      the descriptors - 9 moves a blit, the word write to CTRL+SKEW its start
sh_rows_bt:
	lea	dsc,a0				; the row phases' lists
	lea	dp,a1
	moveq	#3,d0
.dl:	move.l	a0,(a1)+
	lea	%(DL)d(a0),a0
	dbra	d0,.dl
	move.l	#qtab,shqb
	clr.w	shqo
	cmp.w	#6,slook
	blo.s	.nr
	move.l	#rxq,shqb			; (the ramp: its codes, by the row's parity)
	move.w	#%(QN2)d,shqo
.nr:	clr.w	shmk				; xy: the light from above in the masks
	cmp.w	#2,shxy
	bne.s	.nx0
	cmp.w	#6,slook
	bhs.s	.nx0
	move.w	#1,shmk
.nx0:	move.w	fymin,d7			; the rows
	move.w	d7,d0
	add.w	d0,d0
	lea	spanl,a0
	add.w	d0,a0
	lea	spanr,a1
	add.w	d0,a1
	lea	levl,a2
	add.w	d0,a2
	lea	levr,a3
	add.w	d0,a3
	lea	ytab,a4
	move.l	drawscr,a5
	add.w	0(a4,d0.w),a5
.r:	move.w	(a0)+,d0			; xl
	move.w	(a1)+,d1			; xr
	move.w	(a2)+,d2			; the left level
	move.w	(a3)+,d3			; the right
	move.w	d1,d4
	sub.w	d0,d4
	cmp.w	#16,d4				; (a short row: its middle's level, flat)
	bhs.s	.lo
	add.w	d3,d2
	lsr.w	#1,d2
	moveq	#0,d3
	bra.s	.sl
.lo:	add.w	d4,d4
	sub.w	d2,d3
	lea	recip,a4
	muls	0(a4,d4.w),d3
	asr.l	#8,d3
	asr.l	#1,d3				; the level a pixel (9.7)
.sl:
	move.w	d0,d6
	lsr.w	#4,d6				; gl
	move.w	d6,d4
	lsl.w	#4,d4
	addq.w	#8,d4
	sub.w	d0,d4				; the first group's middle - xl
	muls	d3,d4
	asr.l	#7,d4
	add.w	d4,d2				; the level there
	addq.w	#4,d3
	asr.w	#3,d3
	add.w	d3,d3				; SRC_XINC: twice the step a group (rounded)
	add.w	#%(QO)d,d2
	add.w	d2,d2
	move.l	shqb,a4
	btst	#0,d7
	beq.s	.e
	add.w	shqo,a4
.e:	add.w	d2,a4				; SRC
	move.w	d7,d2
	and.w	#3,d2
	lsl.w	#2,d2
	lea	dp,a6
	move.l	0(a6,d2.w),a6			; this row phase's next descriptor
	move.l	a4,(a6)+			; SRC
	move.w	d6,d4
	lsl.w	#3,d4
	lea	0(a5,d4.w),a4
	move.l	a4,(a6)+			; DST
	move.w	d0,d4				; the end masks
	and.w	#15,d4
	add.w	d4,d4
	lea	emleft,a4
	move.w	0(a4,d4.w),d4
	move.w	d1,d5
	and.w	#15,d5
	add.w	d5,d5
	lea	emright,a4
	move.w	0(a4,d5.w),d5
	lsr.w	#4,d1
	sub.w	d6,d1				; groups - 1
	bne.s	.mw
	and.w	d5,d4
	move.w	d4,d5
.mw:	move.w	d4,12(a6)			; (the edge masks: the first passes')
	move.w	d5,14(a6)
	moveq	#-1,d0
	tst.w	shmk
	beq.s	.nm
	move.w	d7,d0
	add.w	d0,d0
	lea	shmp,a4
	move.w	0(a4,d0.w),d0
	and.w	d0,d4
	and.w	d0,d5
.nm:	move.w	d4,(a6)+			; ENDMASK1, 2, 3
	move.w	d0,(a6)+
	move.w	d5,(a6)+
	addq.w	#1,d1
	move.w	d1,(a6)+			; X_COUNT
	move.w	d3,(a6)+			; SRC_XINC
	move.w	#$e000,d4			; CTRL + SKEW: BUSY | HOG | SMUDGE (FXSR when stepping back)
	tst.w	d3
	bpl.s	.f
	move.w	#$e080,d4
.f:	move.w	d4,(a6)+
	addq.w	#4,a6				; (24 bytes a descriptor)
	lea	dp,a4
	move.l	a6,0(a4,d2.w)
	lea	160(a5),a5
	addq.w	#1,d7
	cmp.w	fymax,d7
	ble	.r
	lea	$ffff8a00.w,a3			; the blits
	cmp.w	#3,slook			; coloured: the colour 4h's span a row first (4 planes, a blit)
	blo	.p1
	cmp.w	#6,slook
	bhs	.p1
	move.w	fhue,d0
	add.w	d0,d0
	add.w	d0,d0
	move.w	d0,fcol
	bsr	span_blt_colour
	moveq	#0,d7
	bsr	.fp
	bra	.p2
.p1:	tst.w	shp1				; one plane, xy: plane 0 cleared under the span first
	beq	.p2
	tst.w	shmk
	beq	.p2
	move.w	#8,$2e(a3)
	move.w	#$0000,$3a(a3)			; HOP all ones, OP 0
	moveq	#1,d7
	bsr	.fp
	bra	.p2
.fp:	moveq	#0,d5				; a first pass over every descriptor (d7: 0 the colour, 1 the clear)
.f0:	move.w	d5,d0
	lsl.w	#2,d0
	lea	dp,a0
	move.l	0(a0,d0.w),a1
	move.w	d5,d0
	mulu	#%(DL)d,d0
	lea	dsc,a4
	add.w	d0,a4
	bra.s	.ft
.f1:	move.l	4(a4),$32(a3)			; DST
	move.w	20(a4),$28(a3)			; the edge masks
	move.w	#-1,$2a(a3)
	move.w	22(a4),$2c(a3)
	move.w	14(a4),d0
	move.w	d0,$36(a3)			; X_COUNT
	tst.w	d7
	bne.s	.fc
	moveq	#2,d1				; the colour: the 4 planes as 4 rows (DST_YINC back to the next plane)
	subq.w	#1,d0
	lsl.w	#3,d0
	sub.w	d0,d1
	move.w	d1,$30(a3)
	move.w	#4,$38(a3)
	move.w	#$c000,$3c(a3)			; go: halftone line 0, no skew
	bra.s	.fn
.fc:	move.w	#1,$38(a3)			; the clear: plane 0
	move.w	#$c000,$3c(a3)
.fn:	lea	24(a4),a4
.ft:	cmp.l	a1,a4
	blo.s	.f1
	addq.w	#1,d5
	cmp.w	#4,d5
	blo.s	.f0
	rts
.p2:	move.w	#8,$2e(a3)			; DST_XINC
	move.w	#$0103,$3a(a3)			; HOP halftone, OP replace
	moveq	#1,d6				; (Y_COUNT)
	cmp.w	#6,slook
	bhs	.rx
	moveq	#0,d2				; the plane's offset: 0 (and 2: coloured)
	move.l	#shpat,a5
	tst.w	shp1
	bne.s	.pl
	move.l	#colht,a5
.pl:	moveq	#0,d5				; the row phase
.ph:	move.w	d5,d0
	lsl.w	#5,d0
	lea	0(a5,d0.w),a0			; its 16 patterns into the halftone RAM
	move.l	a3,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.w	d5,d0
	lsl.w	#2,d0
	lea	dp,a0
	move.l	0(a0,d0.w),a1			; this phase's list: from its start to here
	move.w	d5,d0
	mulu	#%(DL)d,d0
	lea	dsc,a4
	add.w	d0,a4
	bra.s	.dt
.d:	move.l	(a4)+,$24(a3)			; a blit: SRC, DST, the masks, X_COUNT, SRC_XINC, Y_COUNT, go
	move.l	(a4)+,d0
	add.l	d2,d0
	move.l	d0,$32(a3)
	move.l	(a4)+,$28(a3)
	move.w	(a4)+,$2c(a3)
	move.w	(a4)+,$36(a3)
	move.w	(a4)+,$20(a3)
	move.w	d6,$38(a3)
	move.w	(a4)+,$3c(a3)			; go
	addq.w	#4,a4
.dt:	cmp.l	a1,a4
	blo.s	.d
	addq.w	#1,d5
	cmp.w	#4,d5
	blo.s	.ph
	tst.w	shp1				; coloured: plane 1's passes
	bne.s	.x
	tst.w	d2
	bne.s	.x
	moveq	#2,d2
	lea	128(a5),a5
	bra	.pl
.x:	rts
.rx:	move.l	#$0000ffff,(a3)			; the ramp: the halftone RAM its 4 codes' words; each descriptor 4 blits
	move.l	#$5555aaaa,4(a3)
	moveq	#0,d5
.rp:	move.w	d5,d0
	lsl.w	#2,d0
	lea	dp,a0
	move.l	0(a0,d0.w),a1
	move.w	d5,d0
	mulu	#%(DL)d,d0
	lea	dsc,a4
	add.w	d0,a4
	bra.s	.rt
.rd:	moveq	#0,d2				; the plane: skew 0, 4, 8, 12; DST + 0, 2, 4, 6
	moveq	#0,d1
.rq:	move.l	(a4),$24(a3)
	move.l	4(a4),d0
	add.l	d2,d0
	move.l	d0,$32(a3)
	move.l	8(a4),$28(a3)
	move.w	12(a4),$2c(a3)
	move.w	14(a4),$36(a3)
	move.w	16(a4),$20(a3)
	move.w	d6,$38(a3)
	move.w	18(a4),d0
	or.b	d1,d0				; (the plane's skew)
	move.w	d0,$3c(a3)			; go
	addq.w	#2,d2
	addq.w	#4,d1
	cmp.w	#16,d1
	blo.s	.rq
	lea	24(a4),a4
.rt:	cmp.l	a1,a4
	blo.s	.rd
	addq.w	#1,d5
	cmp.w	#4,d5
	blo.s	.rp
	rts

;;; the rows' first pass (coloured: the colour's spans; one plane xy: plane 0 cleared): (a6) each row, d0 / d1 = x, a2
sh_pre:	move.w	fymin,srow
.r:	bsr	row_get
	movem.l	a6,-(sp)
	jsr	(a6)
	movem.l	(sp)+,a6
	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble.s	.r
	rts
sh_clr:	bsr	masks
	bra	blt_clear1
'''.replace('%(DL)d', str(60 * 24)).replace('%(QN2)d', str(QN * 2)).replace('%(QO)d', str(QO))

def _ste_blt():
    return TUNED + r''';;; ---- the blitter's: x by smudge (the rows in 4 passes, one a row phase: its 16 patterns in the halftone RAM);
;;;      y by a pattern span (the row's 4 words in the halftone lines); xy by smudge with the row's light in the masks
sh_rows_blt:
	bsr	sh_hue
	tst.w	tuned				; tuned: the by-word looks (1x, 1xy, cx, cxy, rx)
	beq.s	.old
	move.w	slook,d0
	cmp.w	#1,d0
	beq.s	.old
	cmp.w	#4,d0
	beq.s	.old
	cmp.w	#7,d0
	bne	sh_rows_bt
.old:
	move.w	slook,d5
	cmp.w	#6,d5
	bhs	.ramp
	cmp.w	#1,shxy
	beq	.y4
	tst.w	shp4
	beq.s	.x
	move.w	fhue,d0				; coloured: the colour 4h's spans first (the 4 planes, one blit a row)
	add.w	d0,d0
	add.w	d0,d0
	move.w	d0,fcol
	bsr	span_blt_colour
	move.w	fymin,srow
.cr:	bsr	row_get
	bsr	spanrow_blt
	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble.s	.cr
.x:	clr.w	shpl				; the plane (coloured: 0, then 1)
	move.l	#shpat,shht
	tst.w	shp4
	beq.s	.pl
	move.l	#colht,shht
.pl:	lea	$ffff8a00.w,a3
	move.w	#2,$20(a3)			; SRC_XINC
	move.w	#8,$2e(a3)			; DST_XINC
	moveq	#0,d7				; the row phase
.ph:	move.w	d7,d0
	lsl.w	#5,d0
	move.l	shht,a0
	add.w	d0,a0
	moveq	#15,d0
	move.l	a3,a1
.ht:	move.w	(a0)+,(a1)+
	dbra	d0,.ht
	move.w	fymin,d0			; the first row of this phase
	move.w	d0,d1
	and.w	#3,d1
	sub.w	d1,d0
	add.w	d7,d0
	cmp.w	fymin,d0
	bge.s	.f
	addq.w	#4,d0
.f:	move.w	d0,srow
.rw:	move.w	srow,d0
	cmp.w	fymax,d0
	bgt	.np
	move.w	d7,-(sp)
	bsr	row_get
	lea	shid,a6
	bsr	xlev
	bsr	masks
	moveq	#-1,d3
	cmp.w	#2,shxy
	bne.s	.m
	move.w	srow,d3
	add.w	d3,d3
	lea	shmp,a0
	move.w	0(a0,d3.w),d3
	tst.w	shp1
	beq.s	.m
	bsr	blt_clear1			; (xy, one plane: the span's plane 0 cleared first)
.m:	lea	$ffff8a00.w,a3
	and.w	d3,d4
	and.w	d3,d5
	move.w	d4,$28(a3)
	move.w	d3,$2a(a3)
	move.w	d5,$2c(a3)
	lea	lbuf,a0
	add.w	d6,a0
	add.w	d6,a0
	move.l	a0,$24(a3)			; SRC_ADDR
	lsl.w	#3,d6
	add.w	d6,a2
	add.w	shpl,a2
	add.w	shpl,a2
	move.l	a2,$32(a3)			; DST_ADDR
	addq.w	#1,d7
	move.w	d7,$36(a3)			; X_COUNT
	move.w	#1,$38(a3)			; Y_COUNT (a row; 0 after each blit)
	move.w	#$0103,$3a(a3)			; HOP halftone, OP replace
	clr.b	$3d(a3)
	move.b	#$e0,$3c(a3)			; BUSY | HOG | SMUDGE
	move.w	(sp)+,d7
	addq.w	#4,srow
	bra	.rw
.np:	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.ph
	tst.w	shp4
	beq.s	.pd
	tst.w	shpl
	bne.s	.pd
	move.w	#1,shpl				; coloured: plane 1's passes
	add.l	#128,shht
	bra	.pl
.pd:	rts
.y4:	move.w	#$0103,$ffff8a3a.w
	move.w	#8,$ffff8a2e.w
	move.w	fymin,srow
.yr:	bsr	row_get
	add.w	d3,d2
	lsr.w	#1,d2
	lsr.w	#4,d2
	add.w	d2,d2
	move.w	srow,d4
	and.w	#3,d4
	lsl.w	#5,d4
	lea	shpat,a0
	add.w	d4,a0
	move.w	0(a0,d2.w),d4
	tst.w	shp1
	beq.s	.y4w
	move.w	d4,$ffff8a00.w
	bsr	blt_row1
	bra.s	.yn
.y4w:	bsr	row_get				; coloured: planes 0 / 1 the row's words, 2 / 3 the colour's
	move.w	srow,d4
	and.w	#3,d4
	lsl.w	#5,d4
	lsl.w	#5,d4
	add.w	d3,d2
	lsr.w	#1,d2
	add.w	d2,d2
	add.w	d2,d2
	lea	coly,a0
	add.w	d4,a0
	add.w	d2,a0
	move.w	(a0)+,$ffff8a1a.w		; halftone lines 13 (plane 0), 14, 15, 0 (plane 3)
	move.w	(a0)+,$ffff8a1c.w
	movem.w	shcol,d5-d6
	move.w	d5,$ffff8a1e.w
	move.w	d6,$ffff8a00.w
	bsr	spanrow_pblt
.yn:	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble	.yr
	rts
.ramp:	cmp.w	#7,d5
	beq	.ry
	lea	$ffff8a00.w,a3			; ramp x: the halftone RAM the 4 codes' words; a smudge blit a plane, its
	move.l	#$0000ffff,(a3)			; code the skewed source word's low nibble
	move.l	#$5555aaaa,4(a3)
	move.w	#2,$20(a3)
	move.w	#8,$2e(a3)
	move.w	#1,$38(a3)
	move.w	fymin,srow
.xr:	bsr	row_get
	lea	rxcode,a6
	move.w	srow,d4
	btst	#0,d4
	beq.s	.x0
	lea	rxcode+32,a6
.x0:	bsr	xlev
	bsr	masks
	lea	$ffff8a00.w,a3
	move.w	d4,$28(a3)
	move.w	#-1,$2a(a3)
	move.w	d5,$2c(a3)
	lsl.w	#3,d6
	add.w	d6,a2
	lsr.w	#2,d6
	lea	lbuf,a0
	add.w	d6,a0
	addq.w	#1,d7
	moveq	#0,d1				; the plane: skew 0, 4, 8, 12
.xp:	move.w	d7,$36(a3)
	move.w	#1,$38(a3)
	move.l	a0,$24(a3)
	move.l	a2,$32(a3)
	move.w	#$0103,$3a(a3)
	move.b	d1,$3d(a3)
	move.b	#$e0,$3c(a3)
	addq.w	#2,a2
	addq.w	#4,d1
	cmp.w	#16,d1
	blo.s	.xp
	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble	.xr
	rts
.ry:	move.w	#$0103,$ffff8a3a.w		; ramp y: the row's 4 words, a pattern span
	move.w	#8,$ffff8a2e.w
	move.w	fymin,srow
.rr:	bsr	row_get
	add.w	d3,d2
	lsr.w	#1,d2
	lsl.w	#3,d2
	move.w	srow,d4
	and.w	#3,d4
	lsl.w	#5,d4
	lsl.w	#6,d4
	lea	rywords,a0
	add.w	d4,a0
	add.w	d2,a0
	move.w	(a0)+,$ffff8a1a.w
	move.w	(a0)+,$ffff8a1c.w
	move.w	(a0)+,$ffff8a1e.w
	move.w	(a0)+,$ffff8a00.w
	bsr	spanrow_pblt
	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble.s	.rr
	rts

;;; one plane's span by the blitter: d0 / d1 = x, a2 = the row; halftone line 0 (the word), HOP halftone, OP replace
blt_row1:
	bsr	masks
	lea	$ffff8a00.w,a3
	move.w	d4,$28(a3)
	move.w	#-1,$2a(a3)
	move.w	d5,$2c(a3)
	lsl.w	#3,d6
	add.w	d6,a2
	move.l	a2,$32(a3)
	addq.w	#1,d7
	move.w	d7,$36(a3)
	move.w	#1,$38(a3)
	move.w	#$0103,$3a(a3)
	move.b	#$c0,$3c(a3)
	rts

;;; xy, one plane: the span's plane 0 cleared (OP 0) under the edge masks d4 / d5 (keeps the registers)
blt_clear1:
	movem.l	d0-d7/a2,-(sp)
	lea	$ffff8a00.w,a3
	move.w	d4,$28(a3)
	move.w	#-1,$2a(a3)
	move.w	d5,$2c(a3)
	lsl.w	#3,d6
	add.w	d6,a2
	move.l	a2,$32(a3)
	addq.w	#1,d7
	move.w	d7,$36(a3)
	move.w	#1,$38(a3)
	move.w	#$0000,$3a(a3)			; HOP all ones, OP 0
	move.b	#$c0,$3c(a3)
	movem.l	(sp)+,d0-d7/a2
	rts
'''

def layout(P, GS, first=FIRST):
    """the CPU's code for a screen layout: P the planes' offsets in a group, GS a group's size"""
    goff = '\tlsl.w\t#3,d0' if GS == 8 else '\tadd.w\td0,d0'
    t4 = '\n'.join('\tmove.w\t%d(a3),d0\n\tmove.w\t(a4)+,d1\n\teor.w\td1,d0\n\tand.w\td2,d0\n\teor.w\td0,%d(a3)' % (o, o) for o in P)
    c3 = '\n'.join('\tmove.w\t%d(a3),d0\n\tmove.w\t%d(a4),d1\n\teor.w\td1,d0\n\tand.w\td2,d0\n\teor.w\td0,%d(a3)' % (o, 2 * k + 2, o) for k, o in enumerate(P[1:]))
    return _cpu_asm(first).replace('%(GOFF)s', goff).replace('%(T4)s', t4).replace('%(C3)s', c3).replace(
        '%(P1)d', str(P[1])).replace('%(P2)d', str(P[2])).replace('%(P3)d', str(P[3])).replace('%(GS)d', str(GS))

def ste_asm(): return layout((0, 2, 4, 6), 8) + _ste_blt()

def ami_blt():
    return r''';;; ---- the A500's blitter: y looks only (a level a row) - each row's plane words through BLTBDAT, B's DMA off: D =
;;;      A.B + ~A.C (A: BLTADAT $ffff, cut by the first / last word masks; C = D = the screen), a blit a plane a row
sh_rows_ablt:
	bsr	sh_hue
	lea	CUSTOM,a5
.w0:	btst	#6,DMACONR(a5)
	bne.s	.w0
	move.w	#$03ca,BLTCON0(a5)		; C, D; minterm $CA
	clr.w	BLTCON1(a5)
	move.w	#$ffff,BLTADAT(a5)
	move.w	fymin,srow
.r:	bsr	row_get
	move.w	srow,d4
	and.w	#3,d4
	add.w	d3,d2
	lsr.w	#1,d2				; the row's level
	lea	shw,a4
	move.w	slook,d5
	cmp.w	#1,d5
	bne.s	.c
	lsr.w	#4,d2				; one plane: the pattern
	add.w	d2,d2
	lsl.w	#5,d4
	lea	shpat,a0
	add.w	d4,a0
	move.w	0(a0,d2.w),(a4)
	moveq	#0,d3				; (planes - 1)
	bra.s	.go
.c:	cmp.w	#4,d5
	bne.s	.rm
	add.w	d2,d2				; coloured: planes 0 / 1 from coly, 2 / 3 the colour's
	add.w	d2,d2
	lsl.w	#5,d4
	lsl.w	#5,d4
	lea	coly,a0
	add.w	d4,a0
	add.w	d2,a0
	move.l	(a0),(a4)
	move.l	shcol,4(a4)
	moveq	#3,d3
	bra.s	.go
.rm:	lsl.w	#3,d2				; the ramp: the row's 4 words
	lsl.w	#5,d4
	lsl.w	#6,d4
	lea	rywords,a0
	add.w	d4,a0
	add.w	d2,a0
	move.l	(a0)+,(a4)
	move.l	(a0),4(a4)
	moveq	#3,d3
.go:	bsr	masks				; d4 / d5 masks, d6 gl, d7 groups - 1
	add.w	d6,a2
	add.w	d6,a2
	addq.w	#1,d7
	or.w	#1<<6,d7			; BLTSIZE: a row of the groups
.p:	btst	#6,DMACONR(a5)
	bne.s	.p
	move.w	d4,BLTAFWM(a5)
	move.w	d5,BLTALWM(a5)
	move.w	(a4)+,BLTBDAT(a5)
	move.l	a2,BLTCPT(a5)
	move.l	a2,BLTDPT(a5)
	move.w	d7,BLTSIZE(a5)
	lea	40(a2),a2
	dbra	d3,.p
	addq.w	#1,srow
	move.w	srow,d0
	cmp.w	fymax,d0
	ble	.r
	rts
'''

def ami_data(a, words):
    """the A500's tables (its own palette words: plain $RGB)"""
    words('shpat', [pat(q, ph) for ph in range(4) for q in range(16)], 16)
    words('shmp', [mp(y) for y in range(200)], 20)
    words('rxoff', [RQ[q] * 8 for q in range(16)], 16)
    words('rxw', [w for par in (0, 1) for R in range(15) for w in ramp_words(R, par)], 20)
    words('rywords', [w for ph in range(4) for v in range(256) for w in rampy_words(v, ph)], 16)
    words('shq4', [q * 4 for q in range(16)], 16)
    words('colx', [w for ph in range(4) for q in range(16) for w in colF(colq(q), ph)], 16)
    words('coly', [w for ph in range(4) for v in range(256) for w in colF(colv(v), ph)], 16)
    def am(c): return (int(round(c[0] / 255 * 15)) << 8) | (int(round(c[1] / 255 * 15)) << 4) | int(round(c[2] / 255 * 15))
    words('shpal1', [am(c) for c in PAL1], 16)
    words('shpalc', [am(c) for c in PALC], 16)
    words('shpalr', [am(c) for c in PALR], 16)
    import gen_cube
    a('cubehue:\tdc.b\t' + ','.join(str(1 + ax) for ax, _, _ in gen_cube.FACES))
    a('\t.even')
    a('shrows:\tdc.l\t' + ','.join('sh_rows_cpu,' + ('sh_rows_ablt' if lk in ('1y', 'cy', 'ry') else '0') for lk in LOOKS))

def ami_levels(a):
    for name, L in (('cubelev', cube_levels()), ('toruslev', torus_levels())):     # (the A500 shades the normal ones only)
        b = b''.join(L)
        a('%s:' % name)
        for i in range(0, len(b), 32): a('\tdc.b\t' + ','.join(str(x) for x in b[i:i + 32]))
    a('\t.even')
    a('bcubelev\tequ\tcubelev')
    a('btoruslev\tequ\ttoruslev')

AMI_BSS = [('xlbase', 4), ('slook', 2), ('shp4', 2), ('shp1', 2), ('shxy', 2), ('fhue', 2), ('shadd', 2), ('srow', 2), ('esgn', 2), ('objl', 4),
           ('fvl', 20), ('shcol', 6), ('shpl', 2), ('shht', 4), ('shw', 8), ('lbuf', 40), ('levl', 400), ('levr', 400)]

def ste_data(a, words, bytes_):
    words('shpat', [pat(q, ph) for ph in range(4) for q in range(16)], 16)
    words('shid', list(range(16)), 16)
    words('recip', RECIP, 16)
    words('qtab', [min(255, max(0, v)) >> 4 for v in range(-QO, QN - QO)], 16)
    words('rxq', [ramp_code(RQ[min(255, max(0, v)) >> 4], par) for par in (0, 1) for v in range(-QO, QN - QO)], 16)
    words('shmp', [mp(y) for y in range(200)], 20)
    words('rxoff', [RQ[q] * 8 for q in range(16)], 16)
    words('shq4', [q * 4 for q in range(16)], 16)
    words('colx', [w for ph in range(4) for q in range(16) for w in colF(colq(q), ph)], 16)
    words('coly', [w for ph in range(4) for v in range(256) for w in colF(colv(v), ph)], 16)
    words('colht', [colF(colq(q), ph)[p] for p in (0, 1) for ph in range(4) for q in range(16)], 16)
    import gen_cube
    a('cubehue:\tdc.b\t' + ','.join(str(1 + ax) for ax, _, _ in gen_cube.FACES))
    a('\t.even')
    words('rxw', [w for par in (0, 1) for R in range(15) for w in ramp_words(R, par)], 20)
    words('rxcode', [ramp_code(RQ[q], par) for par in (0, 1) for q in range(16)], 16)
    words('rywords', [w for ph in range(4) for v in range(256) for w in rampy_words(v, ph)], 16)
    words('shpal1', [ste_word(c) for c in PAL1], 16)
    words('shpalc', [ste_word(c) for c in PALC], 16)
    words('shpalr', [ste_word(c) for c in PALR], 16)
    for name, L in (('cubelev', cube_levels()), ('bcubelev', cube_levels(True)), ('toruslev', torus_levels()),
                    ('btoruslev', torus_levels(True))):
        b = b''.join(L)
        a('%s:' % name)
        for i in range(0, len(b), 32): a('\tdc.b\t' + ','.join(str(x) for x in b[i:i + 32]))
    a('\t.even')
    a('shrows:\tdc.l\t' + ','.join(['sh_rows_cpu,sh_rows_blt'] * 8))

STE_BSS = '''tuned:	ds.w	1
xlbase:	ds.l	1
dn:	ds.w	4
dsc:	ds.b	4*60*24
shxi:	ds.w	1
dp:	ds.l	4
shqb:	ds.l	1
shqo:	ds.w	1
shmk:	ds.w	1
slook:	ds.w	1
shp4:	ds.w	1
shp1:	ds.w	1
shxy:	ds.w	1
fhue:	ds.w	1
shadd:	ds.w	1
srow:	ds.w	1
esgn:	ds.w	1
objl:	ds.l	1
fvl:	ds.w	10
shcol:	ds.w	3
shpl:	ds.w	1
shht:	ds.l	1
shw:	ds.w	4
lbuf:	ds.w	20
levl:	ds.w	200
levr:	ds.w	200
'''

# ---------------------------------------------------------------- the show (BLTBNCHS.INF): each shaded fill, a page first
LOOKTXT = [
    ['One plane, a level a word (x).', 'Each corner has a light level; the', 'level is stepped down the edges and',
     'along each row, one level for each', '16 pixels, as a 4x4 ordered dither.'],
    ['One plane, a level a row (y).', 'The row\'s level (its middle\'s) as', 'one dither word for the whole row:',
     'Gouraud down the face, flat along', 'each row. No 16-pixel steps.'],
    ['One plane, x and y.', 'A level a word (x), AND a light', 'from above a level a row (y): on', 'the STE the row\'s pattern goes in',
     'the 3 end masks over the smudge.'],
    ['Colour, a level a word (x).', 'Planes 1-3: a colour a face (solid', 'spans). Plane 0: the dither between', 'the colour\'s dark and light shade,',
     'a level each 16 pixels.'],
    ['Colour, a level a row (y).', 'Planes 1-3 the face\'s colour, plane', '0 the row\'s dither word: the 4', 'plane words a row, one pattern span',
     '(the STE: its halftone lines).'],
    ['Colour, x and y.', 'The colour\'s shades a level a word,', 'AND a light from above a level a', 'row (the end masks on the STE).', ''],
    ['Ramp, a level a word (x).', 'Colours 8-15: 8 shades. 15 levels:', 'a shade, or a checker of two', 'neighbours. Smudge on the STE: a',
     'blit a plane, its code by the skew.'],
    ['Ramp, a level a row (y).', '8 shades and the dither\'s 16 steps', 'between neighbours: 113 levels down', 'the face, a pattern span a row.', ''],
]
METHTXT = ['By the CPU (the same code on the A500).', 'By the blitter: smudge shading.', 'By the blitter: a halftone row pattern.']
def show_list():
    out = []
    for scene, obj in ((1, 'CUBE'), (2, 'TORUS')):
        for f in range(FIRST, FIRST + 2 * len(LOOKS)):
            look, blt = (f - FIRST) // 2, (f - FIRST) & 1
            lines = ['%s %d: %s' % (obj, f, NAMES[look].upper()), ''] + LOOKTXT[look] + ['', METHTXT[blt and (2 if LOOKS[look] in ('1y', 'cy', 'ry') else 1)], '']
            out.append((scene, f, [l[:40].ljust(40) for l in lines]))
    return out
SHOW_INTRO, SHOW_RUN = 125, 250                         # VBLs: the page, the test

def show_asm():
    return r''';;; ---- the show (BLTBNCHS.INF next to the program, run.sh show): each shaded fill on the cube and the torus, a
;;;      page of text for 2.5 seconds first, then the test for 5; round again (the keys still work; Esc quits)
show_step:
	move.l	_frclock.w,d0
	sub.l	showt0,d0
	tst.w	showin
	beq.s	.run
	cmp.l	#%(INTRO)d,d0
	blo.s	.r0
	clr.w	showin				; the page done: the test
	move.l	_frclock.w,showt0
	move.w	showi,d1
	mulu	#%(EL)d,d1
	lea	showtab,a0
	add.l	d1,a0
	move.w	(a0)+,scene
	move.w	(a0)+,fill
	clr.w	big
	clr.w	live
	clr.w	mode
	bra	clear_both
.r0:	rts
.run:	cmp.l	#%(RUN)d,d0
	blo.s	.r0
	move.w	showi,d1			; the next (no blitter: the CPU's only)
.nx:	addq.w	#1,d1
	cmp.w	#%(N)d,d1
	blo.s	.ok
	moveq	#0,d1
.ok:	tst.b	hasblt
	bne.s	.go
	btst	#0,d1
	bne.s	.nx
.go:	move.w	d1,showi
	bsr	show_tab
	bra	show_page
show_tab:					; the show's pages (not the report's)
	move.l	#showtab+4,showtb
	move.w	#%(EL)d,showst
	rts
show_page:					; the page: both screens cleared, the lines written into both
	move.w	#1,showin
	move.l	_frclock.w,showt0
	bsr	clear_both
	moveq	#1,d5
.sc:	lea	scr0,a0
	move.w	d5,d0
	lsl.w	#2,d0
	move.l	0(a0,d0.w),drawscr
	move.w	showi,d1
	mulu	showst,d1
	move.l	showtb,a3			; (the show's table, or the report's pages)
	add.l	d1,a3
	move.l	drawscr,a2
	lea	%(Y0)d*160(a2),a2
	moveq	#%(NL)d-1,d4
.l:	movem.l	d4-d5/a2,-(sp)
	bsr	draw_row
	movem.l	(sp)+,d4-d5/a2
	lea	12*160(a2),a2
	dbra	d4,.l
	dbra	d5,.sc
.x:	rts
''' % dict(INTRO=SHOW_INTRO, RUN=SHOW_RUN, EL=4 + 40 * 10, N=len(show_list()), Y0=40, NL=10)

def show_data(a):
    a('\t.even')
    a('showtab:')
    for scene, f, lines in show_list():
        assert len(lines) == 10
        a('\tdc.w\t%d,%d' % (scene, f))
        for l in lines: a('\tdc.b\t"%s"' % l)
    a("shows_name:\tdc.b\t'BLTBNCHS.INF',0")
    a('\t.even')
SHOW_BSS = '''showon:	ds.w	1
showst:	ds.w	1
showtb:	ds.l	1
showin:	ds.w	1
showi:	ds.w	1
showt0:	ds.l	1
'''
