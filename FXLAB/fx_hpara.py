"""FXLAB: Poorallax - halftone parallax by the blitter: 7 layers, drawn back to front in proper colours (no plane tricks: each
layer covers what is behind it), more rising into view as it runs. Each layer: its 16 x 16 texture loaded into the
halftone RAM by one blit, turned by the layer's scroll on the way in (SRC_XINC 0 with FXSR: each word read twice, the
skew rotating it); then its silhouette's edge rows, a blit a plane with the 640-pixel mask scrolled by FXSR and SKEW
(the colour's planes: ~mask AND D, then mask (AND the halftone: the texture's lighter colour) OR D); then its solid
rows a plane at a time with no source at all (HOP halftone or none). Rows a nearer layer covers solid are skipped.
From VBL 460 the layers bounce, each its own height (the nearer, the higher). Over it all, at the left, a 16-pixel column
with a vertical scroller saying how it's done: the text the right way up (turned a quarter left), reading up.
(C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D

W = 640                                                # the silhouettes' width (they wrap)
MWW = 1 + W // 16 + 20                                 # a mask row's words: 1 wrapped before, 40, 20 wrapped after
RISE = 60                                              # VBLs a layer takes to rise into place
NL = 7

def _tex(f): return [sum(0x8000 >> x for x in range(16) if f(x, y)) for y in range(16)]
TEX = [_tex(lambda x, y: (x * 5 + y * 3) % 23 == 0),                     # far peaks: a few light flecks
       _tex(lambda x, y: (x + 2 * y) % 16 < 3),                          # mountains: strata
       _tex(lambda x, y: (x * x + 3 * y) % 11 == 0),                     # hills: grass tufts
       _tex(lambda x, y: (x - 8) ** 2 + (y % 8 - 3) ** 2 * 3 < 12 and y % 8 < 6),  # a far forest: crowns
       _tex(lambda x, y: (x + y) % 8 == 0 or (x - y) % 8 == 0),          # hills: a lattice of hedges
       _tex(lambda x, y: (x * 3 + y * 7) % 13 < 3),                      # a near forest: leaves
       _tex(lambda x, y: y % 4 == 0 and (x + y // 4 * 5) % 16 < 9)]      # the ground: furrows

def _sil(k, x):
    """layer k's silhouette: its top at each x, 0 (its band's top) to 1 (its band's bottom)"""
    t = 2 * math.pi * x / W
    if k == 0: return 0.5 + 0.3 * np.sin(2 * t) + 0.15 * np.sin(5 * t + 1) - 0.2 * np.abs(((x * 9) % 80) - 40) / 40
    if k == 1: return 0.5 + 0.3 * np.sin(3 * t + 2) + 0.15 * np.sin(8 * t) - 0.2 * np.abs(((x * 5) % 48) - 24) / 24
    if k == 3 or k == 5:
        n = 34 if k == 3 else 24; r0 = 4.0 if k == 3 else 5.5
        f = np.full(W, 9.0)
        for i in range(n):
            cx = (i * W / n + 6 * math.sin(i * 2.1 + k)) % W; r = r0 + 1.5 * math.sin(i * 1.3 + k) ** 2
            d = (x - cx + W / 2) % W - W / 2
            f = np.minimum(f, np.where(np.abs(d) < r * 1.6, 1 - np.sqrt(np.maximum(1 - (d / (r * 1.6)) ** 2, 0)) * r / (r0 + 1.5), 9))
        return np.minimum(f, 1)
    if k == 2: return 0.5 + 0.35 * np.sin(2 * t + 0.7) + 0.15 * np.sin(9 * t)
    if k == 4: return 0.5 + 0.35 * np.sin(3 * t + 4) + 0.15 * np.sin(13 * t)
    return 0.5 + 0.35 * np.sin(4 * t) + 0.15 * np.sin(17 * t)
# (the edge rows' top in place, edge rows, speed in pixels a frame, the VBL it starts rising, colour B (texture 0),
#  colour A (texture 1: B's bits and one more)). The edge rows cost: the far peaks (the sky behind: written, not
#  read) about 120 bus accesses a row, the others (read, masked, written: 5 blits) about 300 - so those are kept low
LAYERS = [(40, 30, 1, 0, 1, 3), (72, 12, 2, 0, 4, 5), (92, 10, 3, 80, 6, 7), (108, 9, 4, 160, 8, 9),
          (124, 8, 5, 240, 10, 11), (140, 10, 7, 320, 12, 13), (168, 6, 9, 400, 14, 15)]
TOPS = [np.clip(np.round(np.clip(_sil(k, np.arange(W)), 0, 1) * (LAYERS[k][1] - 1)), 0, LAYERS[k][1] - 1).astype(int)
        for k in range(NL)]

def mask(k):
    return (np.arange(LAYERS[k][1])[:, None] >= TOPS[k][None, :]).astype(np.uint8)

def mask_words(k):
    out = []
    for row in mask(k):
        w = [int(''.join(str(b) for b in row[16 * i:16 * i + 16]), 2) for i in range(W // 16)]
        out += [w[-1]] + w + w[:20]
    return out

B0, BL = 460, 140                                      # the bounce: from VBL 460, all the layers in, to the end
AMP = [2, 4, 7, 10, 13, 16, 20]                         # rows up at the top of a bounce: the nearer, the higher
def bounce(k, t):
    if not B0 <= t < B0 + BL: return 0
    return int(round(AMP[k] * abs(math.sin(math.pi * (t - B0) / 35))))
SKY0 = LAYERS[0][0] - AMP[0]                           # (the sky's rows the far peaks can reach: cleared each frame)

def ypos(k, t):
    """layer k's top at VBL t (200: not in view)"""
    y, e, v, T, b, a = LAYERS[k]
    if t < T: return 200
    d = max(0, RISE - (t - T))
    return min(200, y + d * d // 12) - (bounce(k, t) if y + d * d // 12 < 200 else 0)

def offset(k, f): return (LAYERS[k][2] * (f + 1)) % W
def rol(w, n): n &= 15; return ((w << n) | (w >> (16 - n))) & 0xffff if n else w

def model(f, t):
    """the screen (200 x 320 colour numbers) frame f draws at VBL t"""
    out = np.zeros((200, 320), np.uint8)
    for k, (y0, e, v, T, b, a) in enumerate(LAYERS):
        y = ypos(k, t)
        if y >= 200: continue
        o = offset(k, f); m = mask(k); xs = (np.arange(320) + o) % W
        for r in range(200 - y):
            word = rol(TEX[k][r & 15], o & 15)
            bits = np.array([(word >> (15 - (x & 15))) & 1 for x in range(320)], bool)
            col = np.where(bits, a, b).astype(np.uint8)
            if r < e: out[y + r] = np.where(m[r, xs] == 1, col, out[y + r])
            else: out[y + r] = col
    c0 = col_row(t)
    out[:, :16] = np.where(COL[c0:c0 + 200] == 1, 2, out[:, :16])   # (the text over it all: colour 2)
    return out

COLTXT = ('POORALLAX - seven layers, no plane tricks. Each 16 x 16 texture is turned into the halftone RAM by the '
          'blitter on the way in; skewed silhouettes for the edges, the halftone alone for the rest.')
def column():
    """the scroller's column: the text turned a quarter left (the right way up, reading upwards), 16 pixels wide"""
    return np.rot90(D.text_bitmap(COLTXT, 13, 16), 1).astype(np.uint8)
COL = column()
def col_row(t):
    """the column's first row shown at VBL t: the text in from the top (its start at the bottom), 2 rows a VBL"""
    return max(0, COL.shape[0] - 320 - 2 * t)

def ops(k):
    """the edge rows' blits (plane offset, HOP.OP) and the solid rows' HOP.OP a plane"""
    y, e, v, T, b, a = LAYERS[k]
    edge, solid = [], []
    for p in range(4):
        ab, bb = (a >> p) & 1, (b >> p) & 1
        if k == 0:                                          # (the farthest, the sky behind: replace)
            edge.append((2 * p, 0x0203 if ab and bb else 0x0200 if not ab else 0x0303))   # mask / 0 / mask AND halftone
        elif ab and bb: edge.append((2 * p, 0x0207))                       # mask OR D
        elif not ab: edge.append((2 * p, 0x0204))                          # ~mask AND D
        else: edge += [(2 * p, 0x0204), (2 * p, 0x0307)]                    # cleared, then (mask AND halftone) OR D
        solid.append(0x000f if ab and bb else 0x0000 if not ab else 0x0103)    # ones / zeros / the halftone
    return edge, solid

def _pal():
    shades = {0: (8, 14, 40), 1: (90, 100, 150), 2: (230, 230, 245), 3: (150, 160, 200), 4: (90, 80, 130),
              5: (120, 110, 160), 6: (70, 110, 120), 7: (100, 140, 140), 8: (30, 70, 60), 9: (50, 100, 80),
              10: (60, 130, 60), 11: (100, 170, 80), 12: (20, 70, 30), 13: (40, 110, 40), 14: (90, 60, 30),
              15: (140, 100, 50)}
    return [D.ste(*shades[i]) for i in range(16)]

REC = 2 * 4 + 4 * 2 + 2 + 5 * 4 + 4 * 2                 # the layer record's bytes: 46
def _data(a, words, bytes_):
    words('fxhppal', _pal())
    a('fxhplay:')
    for k, (y, e, v, T, b, c) in enumerate(LAYERS):
        ed, so = ops(k); assert len(ed) <= 5
        a('\tdc.w\t%d,%d,%d,%d' % (v, y, e, T))
        a('\tdc.l\tfxhpm%d,fxhpt%d' % (k, k))
        a('\tdc.w\t%d' % len(ed))
        a('\tdc.w\t' + ','.join('%d,$%04x' % pe for pe in ed + [(0, 0)] * (5 - len(ed))))
        a('\tdc.w\t' + ','.join('$%04x' % s for s in so))
    words('fxhpe', [L[1] for L in LAYERS])
    words('fxhpcol', [int(''.join(str(b) for b in row), 2) for row in COL])
    bytes_('fxhpb', [bounce(k, B0 + i) for i in range(BL) for k in range(NL)])   # (the bounce: a byte a layer a VBL)
    for k in range(NL): words('fxhpt%d' % k, TEX[k])
    for k in range(NL): words('fxhpm%d' % k, mask_words(k))

FX = [dict(name='Poorallax: halftone parallax', init='fxhp_init', frame='fxhp_frame', pal='fxhppal', data=_data,
    bss='fxhpo:\tds.w\t%d\nfxhpy:\tds.w\t%d\nfxhpc:\tds.w\t%d\nfxhptm:\tds.w\t1' % (NL, NL, NL),
    page=['Seven layers rise into view, drawn back',
          'to front in their own colours: each',
          'covers the ones behind it. A layer\'s',
          '16 x 16 texture goes into the halftone',
          'RAM by one blit, turned by its scroll',
          'on the way in (FXSR, SRC_XINC 0: each',
          'word read twice, the skew rotating it).',
          'Its edge rows: a blit a plane through',
          'a scrolled 640-pixel silhouette; its',
          'solid rows: no source at all, just the',
          'halftone. Then they bounce. Poorallax.'],
    asm=r'''fxhp_init:	lea	fxhpo,a0
	moveq	#%(NL)d-1,d0
.oi:	clr.w	(a0)+
	dbra	d0,.oi
	rts
fxhp_frame:
	lea	$ffff8a00.w,a6
	move.l	$462.w,d0			; the time: VBLs since the start (the layers rise by it)
	sub.l	fx0,d0
	cmp.l	#$7fff,d0
	bls.s	.t0
	move.w	#$7fff,d0
.t0:	move.w	d0,fxhptm
	lea	fxhplay,a5			; each layer: its scroll on by its speed; its top (200: not yet)
	lea	fxhpo,a4
	lea	fxhpy,a3
	moveq	#%(NL)d-1,d7
.pl:	move.w	(a4),d0
	add.w	(a5),d0
	cmp.w	#640,d0
	blo.s	.p1
	sub.w	#640,d0
.p1:	move.w	d0,(a4)+
	move.w	fxhptm,d1
	sub.w	6(a5),d1			; t - its start
	bge.s	.p2
	move.w	#200,(a3)+
	bra.s	.p4
.p2:	moveq	#%(RISE)d,d2			; the rise left: (60 - (t - start))^2 / 12 rows below its place
	sub.w	d1,d2
	bgt.s	.p3
	moveq	#0,d2
.p3:	mulu	d2,d2
	divu	#12,d2
	add.w	2(a5),d2
	cmp.w	#200,d2
	blo.s	.p6
	move.w	#200,d2
	bra.s	.p5
.p6:	move.w	fxhptm,d0			; the bounce (VBL B0 on): its rows up, from a table
	sub.w	#%(B0)d,d0
	blo.s	.p5
	cmp.w	#%(BL)d,d0
	bhs.s	.p5
	mulu	#%(NL)d,d0
	add.w	#%(NL)d-1,d0
	sub.w	d7,d0
	lea	fxhpb,a0
	moveq	#0,d1
	move.b	0(a0,d0.w),d1
	sub.w	d1,d2
.p5:	move.w	d2,(a3)+
.p4:	lea	%(REC)d(a5),a5
	dbra	d7,.pl
	lea	fxhpy+(2*%(NL)d),a0		; front to back: each layer's cover - the first row a nearer one
	lea	fxhpe+(2*%(NL)d),a1		; covers solid
	lea	fxhpc+(2*%(NL)d),a2
	move.w	#200,d3
	moveq	#%(NL)d-1,d7
.cv:	move.w	-(a0),d0
	move.w	-(a1),d1
	move.w	d3,-(a2)
	cmp.w	#200,d0
	bhs.s	.c1
	add.w	d1,d0
	cmp.w	d3,d0
	bhs.s	.c1
	move.w	d0,d3
.c1:	dbra	d7,.cv
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	fxhpy,d0			; the sky the far peaks have left: cleared (rows SKY0 to their top)
	sub.w	#%(SKY0)d,d0
	ble.s	.sk
	move.w	d0,$38(a6)
	move.l	drawscr,a0
	add.l	#%(SKY0)d*160,a0
	move.l	a0,$32(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	move.w	#80,$36(a6)
	move.w	#$0000,$3a(a6)
	move.w	#$8000,d0
	bsr	blit_go
.sk:	lea	fxhplay,a5			; back to front
	lea	fxhpo,a4
	lea	fxhpy,a3
	lea	fxhpc,a2
	moveq	#%(NL)d-1,d7
.ly:	move.w	(a3)+,d4			; d4 its top, d5 its cover, d6 its scroll
	move.w	(a2)+,d5
	move.w	(a4)+,d6
	move.l	a4,-(sp)
	cmp.w	d5,d4
	bhs	.nx				; (not in view, or covered)
	move.l	12(a5),$24(a6)			; its texture into the halftone, turned by the scroll: SRC_XINC 0,
	move.l	#$ff8a00,$32(a6)		; FXSR - each word read twice, the skew 16 - (scroll & 15) rotating it
	clr.w	$20(a6)
	move.w	#2,$22(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	move.w	#1,$36(a6)
	move.w	#16,$38(a6)
	move.w	#$0203,$3a(a6)
	move.w	d6,d0
	neg.w	d0
	and.w	#15,d0
	or.w	#$8080,d0
	bsr	blit_go
	move.w	#8,$2e(a6)			; (the screen from here: a plane's words, 20 a row)
	move.w	#8,$30(a6)
	move.w	#20,$36(a6)
	move.w	d4,d0				; a1: its top row on the screen
	mulu	#160,d0
	move.l	drawscr,a1
	add.l	d0,a1
	move.w	d4,d1				; the edge rows: to its edge's end, or its cover
	add.w	4(a5),d1
	cmp.w	d5,d1
	bls.s	.e0
	move.w	d5,d1
.e0:	sub.w	d4,d1
	move.w	d6,d0				; the mask: from word q (+1 if not on a word), the skew 16 - r
	move.w	d0,d2
	and.w	#15,d2
	lsr.w	#4,d0
	tst.w	d2
	beq.s	.e1
	addq.w	#1,d0
.e1:	add.w	d0,d0
	move.l	8(a5),a0
	add.w	d0,a0
	neg.w	d2
	and.w	#15,d2
	or.w	#$8080,d2			; BUSY, line 0 (the texture's row 0 at its top); FXSR
	move.w	#2,$20(a6)
	move.w	#%(MSYI)d,$22(a6)
	move.w	16(a5),d3			; its edge blits
	subq.w	#1,d3
	lea	18(a5),a4
.eb:	move.l	a0,$24(a6)
	moveq	#0,d0
	move.w	(a4)+,d0
	add.l	a1,d0
	move.l	d0,$32(a6)
	move.w	(a4)+,$3a(a6)
	move.w	d1,$38(a6)
	move.w	d2,d0
	bsr	blit_go
	dbra	d3,.eb
	move.w	d4,d1				; the solid rows: from its edge's end to its cover
	add.w	4(a5),d1
	move.w	d5,d0
	sub.w	d1,d0
	ble.s	.nx
	move.w	d0,d3				; (d3 the rows)
	move.w	d1,d0
	mulu	#160,d0
	move.l	drawscr,a1
	add.l	d0,a1
	move.w	4(a5),d2			; the halftone's line there: the edge rows' count (and 15)
	and.w	#15,d2
	lsl.w	#8,d2
	or.w	#$8000,d2
	lea	38(a5),a4
	moveq	#0,d1
.sb:	moveq	#0,d0
	move.w	d1,d0
	add.l	a1,d0
	move.l	d0,$32(a6)
	move.w	(a4)+,$3a(a6)
	move.w	d3,$38(a6)
	move.w	d2,d0
	bsr	blit_go
	addq.w	#2,d1
	cmp.w	#8,d1
	blo.s	.sb
.nx:	move.l	(sp)+,a4
	lea	%(REC)d(a5),a5
	dbra	d7,.ly
	clr.w	$3a(a6)				; the column (x 0-15) over the sky the layers never reach: cleared
	move.w	#4,$36(a6)			; (its 4 plane words, rows 0 to the sky's clearing)
	move.w	#2,$2e(a6)
	move.w	#160-6,$30(a6)
	move.w	#%(SKY0)d,$38(a6)
	move.l	drawscr,$32(a6)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	#%(CTOP)d,d0			; the text over it all (x 0-15), the right way up, reading up: from row
	sub.w	fxhptm,d0			; N - 320 - 2t (0 at least) - plane 1 set where it is, planes 0, 2, 3
	sub.w	fxhptm,d0			; cleared there: colour 2
	bpl.s	.k0
	moveq	#0,d0
.k0:	add.w	d0,d0
	lea	fxhpcol,a2
	add.w	d0,a2			; (a2: the text's first row: SRC again for each plane)
	move.w	#2,$20(a6)
	move.w	#2,$22(a6)
	move.w	#8,$2e(a6)
	move.w	#160,$30(a6)
	move.w	#1,$36(a6)
	moveq	#3,d7
	move.l	drawscr,a1
	lea	fxhpcp,a0
.k1:	move.l	a2,$24(a6)
	moveq	#0,d0
	move.w	(a0)+,d0
	add.l	a1,d0
	move.l	d0,$32(a6)
	move.w	(a0)+,$3a(a6)
	move.w	#200,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	dbra	d7,.k1
	rts
fxhpcp:	dc.w	0,$0204,2,$0207,4,$0204,6,$0204	; (each plane: its offset, HOP.OP - NOT S AND D; S OR D in plane 1)
''' % dict(NL=NL, RISE=RISE, REC=REC, MSYI=MWW * 2 - 40, B0=B0, BL=BL, SKY0=SKY0, CTOP=COL.shape[0] - 320))]
