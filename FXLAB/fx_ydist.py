"""FXLAB: a Y distorter on a pixel boundary - the scroller, every pixel column at its own height.
(C) 2026 Francis C Bullen - MIT licence"""
import math
import fx_data as D
import fx_more as FMORE
import fx_mesh as FM

Y0, AMP = 76, 40
def _data(a, words, bytes_):
    pal = [0] * 16
    pal[1] = D.ste(255, 230, 120)
    for i in range(2, 16): pal[i] = pal[1]
    words('fx16pal', pal)
    words('fx16ras', FM.grad([(0, (10, 0, 30)), (0.5, (60, 10, 90)), (1, (10, 0, 30))], 201))
    words('fx16ht', [0xffff if r < 8 else sum(0x8000 >> x for x in range(16) if D.BAY4[r & 3][x & 3] < 23 - r) for r in range(16)])
    bytes_('fx16sin', [int(round(AMP * 0.62 * math.sin(2 * math.pi * i / 256))) for i in range(256)])
    bytes_('fx16sx', [int(round(10 * math.sin(2 * math.pi * i / 256))) for i in range(256)] +
                     [int(round(5 * math.sin(2 * math.pi * i / 256))) for i in range(256)])
XT = 300                                             # (from here, half way: the rows swing in x too)
def xshift(y, ft, A):
    """row y of the band: its shift in x (- left, + right), A 0..16"""
    s1 = int(round(10 * math.sin(2 * math.pi * ((2 * y + 4 * ft) & 255) / 256)))
    s2 = int(round(5 * math.sin(2 * math.pi * ((5 * y - 3 * ft) & 255) / 256)))
    v = (s1 + s2) * A
    return v >> 4                                    # (asr: rounds down, as Python's >>)
FX = [dict(name='Y distorter, 4 pixels a column', init='fx16_init', frame='fx16_frame', pal='fx16pal', data=_data,
    bss='fx16a:\tds.w\t1\nfx16po:\tds.w\t1',
    page=['Every 4-pixel column of the scroller',
          'at its own height: one blit a column,',
          'one word wide, 48 lines down.',
          'ENDMASK1 lets 4 bits through. SKEW',
          'and FXSR bring the text\'s pixels to',
          'them: two words read a line, shifted.',
          'The 20 columns of a nibble share a',
          'mask and a skew: only addresses change.',
          'HOP 3: the text AND a halftone ramp.',
          'Half way the rows swing in x: a blit a',
          'row, skewed, plane 1 to plane 0.'],
    asm=r'''fx16_init:	rts
fx16_frame:
	lea	$ffff8a00.w,a6
	moveq	#0,d0				; the x swing's size: 0 for the first half, then up to 16
	move.l	$462.w,d1
	sub.l	fx0,d1
	sub.l	#%(XT)d,d1
	bmi.s	.a0
	divu	#6,d1
	cmp.w	#16,d1
	bls.s	.a1
	moveq	#16,d1
.a1:	move.w	d1,d0
.a0:	move.w	d0,fx16a
	clr.w	fx16po				; (the columns: plane 0; swinging, plane 1 then each row shifted to plane 0)
	tst.w	d0
	beq.s	.p0
	move.w	#2,fx16po
.p0:	moveq	#-1,d0				; planes 0 and 1 of the band cleared (2 words a group: one blit)
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#2,$2e(a6)
	move.w	#6,$30(a6)
	move.l	drawscr,a0
	lea	%(YC)d*160(a0),a0
	move.l	a0,$32(a6)
	move.w	#2,$36(a6)
	move.w	#20*%(HC)d,$38(a6)
	move.w	#$0000,$3a(a6)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	ft,d0				; the halftone: the gradient, rotated
	lsr.w	#2,d0
	and.w	#15,d0
	lea	fx16ht,a0
	move.l	a6,a1
	moveq	#15,d1
.ht:	move.w	(a0)+,d2
	rol.w	d0,d2
	move.w	d2,(a1)+
	dbra	d1,.ht
	move.w	#2,$20(a6)			; a column: 1 word (2 read with FXSR), 48 lines
	move.w	#%(SY)d,$22(a6)
	move.w	#160,$30(a6)
	move.w	#$0303,$3a(a6)			; HOP 3, OP 3
	move.w	ft,d5				; s: the scroll (16 .. ), 3 pixels a frame
	mulu	#3,d5
	divu	#%(WRAP)d,d5
	swap	d5
	add.w	#16,d5
	moveq	#0,d6				; b: the bit
.bt:	move.w	#$f000,d0			; ENDMASK1: those 4 bits
	lsr.w	d6,d0
	move.w	d0,$28(a6)
	move.w	d6,d0				; bs = (b + s) & 15; k = b - bs: >= 0 from the word before, else + 16
	add.w	d5,d0
	and.w	#15,d0
	move.w	d6,d4
	sub.w	d0,d4
	moveq	#-2,d3				; (the word before: -2 bytes)
	tst.w	d4
	bpl.s	.k0
	add.w	#16,d4
	moveq	#0,d3
.k0:	or.w	#$8080,d4			; BUSY, line 0; FXSR, skew k
	move.w	d4,a5
	moveq	#0,d7				; w: the column's word
.cl:	move.w	d7,d0				; x = 16 w + b
	lsl.w	#4,d0
	add.w	d6,d0
	move.w	d0,d1				; X = x + s: its word (- 1)
	add.w	d5,d1
	lsr.w	#4,d1
	add.w	d1,d1
	add.w	d3,d1
	lea	fx3txt,a0
	add.w	d1,a0
	move.l	a0,$24(a6)
	move.w	ft,d1				; dy = sin(x + 3t) + sin(3x - 2t) / 2
	move.w	d1,d2
	add.w	d1,d1
	add.w	d2,d1
	add.w	d0,d1
	and.w	#255,d1
	lea	fx16sin,a1
	move.b	0(a1,d1.w),d1
	ext.w	d1
	move.w	d0,d2
	add.w	d0,d2
	add.w	d0,d2
	sub.w	ft,d2
	sub.w	ft,d2
	and.w	#255,d2
	move.b	0(a1,d2.w),d2
	ext.w	d2
	asr.w	#1,d2
	add.w	d2,d1
	add.w	#%(Y0)d,d1
	mulu	#160,d1
	move.w	d7,d2
	lsl.w	#3,d2
	add.w	d2,d1
	move.l	drawscr,a0
	add.l	d1,a0
	add.w	fx16po,a0
	move.l	a0,$32(a6)
	move.w	#1,$36(a6)
	move.w	#%(H)d,$38(a6)
	move.w	a5,d0
	bsr	blit_go
	addq.w	#1,d7
	cmp.w	#20,d7
	blo	.cl
	addq.w	#4,d6
	cmp.w	#16,d6
	blo	.bt
	tst.w	fx16a
	bne.s	fx16_rows
	rts
;;; the swing: each row of the band copied from plane 1 to plane 0, shifted by its own sum of sines (-15 .. 15):
;;; right by k: skew k, FXSR from the word before, ENDMASK1 keeps the cleared bits; left by m: skew 16 - m, FXSR
;;; from the row's first word, ENDMASK3 keeps them
fx16_rows:	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#$0203,$3a(a6)
	moveq	#-1,d0
	move.w	d0,$2a(a6)
	move.l	drawscr,a2
	lea	%(YC)d*160(a2),a2
	lea	fx16sx,a1
	lea	256(a1),a3
	moveq	#0,d7
.rw:	move.w	d7,d0				; s1 (2y + 4t) + s2 (5y - 3t), times the size / 16
	add.w	d0,d0
	move.w	ft,d1
	lsl.w	#2,d1
	add.w	d1,d0
	and.w	#255,d0
	move.b	0(a1,d0.w),d2
	ext.w	d2
	move.w	d7,d0
	mulu	#5,d0
	move.w	ft,d1
	mulu	#3,d1
	sub.w	d1,d0
	and.w	#255,d0
	move.b	0(a3,d0.w),d1
	ext.w	d1
	add.w	d1,d2
	muls	fx16a,d2
	asr.w	#4,d2
	bmi.s	.lf
	lea	-6(a2),a0			; right: from plane 1's word before
	move.l	a0,$24(a6)
	moveq	#-1,d0
	lsr.w	d2,d0
	move.w	d0,$28(a6)
	move.w	#-1,$2c(a6)
	move.w	d2,d0
	bra.s	.go
.lf:	lea	2(a2),a0			; left
	move.l	a0,$24(a6)
	move.w	#-1,$28(a6)
	moveq	#-1,d0
	neg.w	d2
	lsl.w	d2,d0
	move.w	d0,$2c(a6)
	moveq	#16,d0
	sub.w	d2,d0
.go:	move.l	a2,$32(a6)
	move.w	#20,$36(a6)
	move.w	#1,$38(a6)
	or.w	#$8080,d0
	bsr	blit_go
	lea	160(a2),a2
	addq.w	#1,d7
	cmp.w	#%(HC)d,d7
	blo	.rw
fx16_c1:	moveq	#-1,d0				; plane 1 of the band cleared
	move.w	d0,$28(a6)
	move.w	d0,$2c(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.l	drawscr,a0
	lea	%(YC)d*160+2(a0),a0
	move.l	a0,$32(a6)
	move.w	#20,$36(a6)
	move.w	#%(HC)d,$38(a6)
	move.w	#$0000,$3a(a6)
	move.w	#$8000,d0
	bra	blit_go
''' % dict(XT=XT, YC=Y0 - AMP, HC=2 * AMP + FMORE.TXH, SY=FMORE.TXWW * 2 - 2, WRAP=FMORE.TXW - 320 - 48, Y0=Y0, H=FMORE.TXH))]
