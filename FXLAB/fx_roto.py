"""FXLAB: a roto-zoomer from skewed stripes - no chunky pixels. A turned checkerboard is two families of stripes,
and a row of stripes at any angle is one row of a stripe pattern, shifted: so each row is one blit per family,
its source a pre-drawn stripe row for that period, its skew and start the shift. The palette XORs the two
families into squares; planes 2-3 the same squares offset: a shadow. (C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D

NF = 256
QS = sorted({int(round(12 * 1.02 ** k)) for k in range(400) if 12 * 1.02 ** k <= 1400})   # (periods 2% apart: smooth zoom)
def rowlen(q): return (q + 352 + 15) // 16                # words: 320 + a period + a word to spare

SDX, SDY = 6, 5                                       # the shadow: the same squares, this far right and down
def params():
    """each frame, each family: (period index, period, o0, do) - o in 16.16 pixels. Planes 2-3: the shadow, the
    same families with o0 moved back by SDY rows' steps and SDX pixels"""
    out = []
    for i in range(NF):
        t = 2 * math.pi * i / NF; fr = []
        for layer, (z, a, ph) in enumerate(((12 + 6 * math.sin(t * 2), t, 40 * math.sin(t)),)):
            for fam in range(2):
                ang = a + fam * math.pi / 2
                c, s = math.cos(ang), math.sin(ang)
                sg = 1 if c >= 0 else -1; c = abs(c); s *= sg
                c = max(c, 2 * z / QS[-1])
                qx = 2 * z / c
                k = min(range(len(QS)), key=lambda j: abs(QS[j] - qx)); q = QS[k]
                zz = q * c / 2                                            # (the zoom this period gives)
                o0 = ((ph + i * (1.5 if layer == 0 else -0.8)) * sg / c) % q
                do = (s / c) % q
                fr.append((k, q, int(o0 * 65536), int(do * 65536)))
        for k, q, o0, do in list(fr):
            fr.append((k, q, (o0 - SDY * do - SDX * 65536) % (q << 16), do))
        out.append(fr)
    return out

def stripe_row(q):
    L = rowlen(q) * 16
    return [int(((x % q) < q // 2)) for x in range(L)]

def model(fr):
    out = np.zeros((4, 200, 320), np.uint8)
    for p, (k, q, o0, do) in enumerate(fr):
        row = stripe_row(q); o = o0; step = 1
        for y in range(0, 200, step):
            oi = o >> 16
            out[p, y:y + step] = row[oi:oi + 320]
            for _ in range(step):
                o += do
                if o >= q << 16: o -= q << 16
    return out[0] | out[1] << 1 | out[2] << 2 | out[3] << 3

def _data(a, words, bytes_):
    a('rotorows:')
    offs = []; pos = 0
    for q in QS:
        r = stripe_row(q)
        w = [int(sum(r[x * 16 + b] << (15 - b) for b in range(16))) for x in range(rowlen(q))]
        offs.append(pos); pos += 2 * len(w)
        for k in range(0, len(w), 16): a('\tdc.w\t' + ','.join('$%04x' % v for v in w[k:k + 16]))
    a('rotop:')
    for fr in params():
        for k, q, o0, do in fr: a('\tdc.l\trotorows+%d,%d,%d,%d' % (offs[k], q << 16, o0, do))
    pal = []
    for i in range(16):
        A = (i & 1) ^ (i >> 1 & 1); B = (i >> 2 & 1) ^ (i >> 3 & 1)
        pal.append(D.ste(*((250, 205, 70) if A else ((8, 10, 30) if B else (40, 70, 150)))))   # (squares, shadow, ground)
    words('rotopal', pal)

FX = [dict(name='Roto-zoomer from skewed stripes', init='roto_init', frame='roto_frame', pal='rotopal', data=_data,
    page=['No chunky pixels: a turned checkerboard',
          'is two families of stripes, and a row',
          'of stripes at any angle is one row of',
          'a stripe pattern, shifted.',
          'So each row is one blit a family: its',
          'source a pre-drawn row for the period,',
          'the skew and start word the shift, the',
          'CPU just adding the step each row.',
          'The palette XORs the two families into',
          'squares; planes 2-3 the same squares',
          'moved down and right: a shadow.'],
    asm=r'''roto_init:	rts
roto_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#2,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#$0203,$3a(a6)
	move.w	#20,$36(a6)
	move.w	ft,d0				; this frame's 4 families
	and.w	#%(M)d,d0
	lsl.w	#6,d0
	lea	rotop,a4
	add.w	d0,a4
	moveq	#0,d7				; the family: its plane
.fm:	move.l	(a4)+,a3			; its stripe row
	move.l	(a4)+,d3			; the period (16.16)
	move.l	(a4)+,d4			; the shift at row 0 (16.16)
	move.l	(a4)+,d5			; its step a row
	move.l	drawscr,a2
	add.w	d7,a2
	add.w	d7,a2
	move.w	#199,d6
	moveq	#1,d2				; a row a blit
	move.w	#8,$30(a6)
.rw:	move.l	d4,d0				; the shift: its word and its pixel
	swap	d0
	move.w	d0,d1
	lsr.w	#4,d1
	add.w	d1,d1
	lea	0(a3,d1.w),a0
	move.l	a0,$24(a6)
	move.l	a2,$32(a6)
	move.w	d2,$38(a6)
	and.w	#15,d0
	beq.s	.k0
	move.w	#-40,$22(a6)			; (FXSR: 21 reads, then back to the row's start)
	moveq	#16,d1				; left by m: skew 16 - m, FXSR
	sub.w	d0,d1
	or.w	#$8080,d1
	move.w	d1,d0
	bra.s	.go
.k0:	move.w	#-38,$22(a6)
	move.w	#$8000,d0
.go:	move.w	d0,$3c(a6)			; go (BUSY, no HOG) and restart it
.bw:	bset.b	#7,$3c(a6)
	nop
	bne.s	.bw
	lea	160(a2),a2
	add.l	d5,d4				; the next row: + the step, round the period
	cmp.l	d3,d4
	blo.s	.nw
	sub.l	d3,d4
.nw:	cmp.w	#1,d2
	beq.s	.n2
	lea	160(a2),a2			; (two rows: twice)
	add.l	d5,d4
	cmp.l	d3,d4
	blo.s	.n2
	sub.l	d3,d4
.n2:	dbra	d6,.rw
	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.fm
	rts
''' % dict(M=NF - 1))]
