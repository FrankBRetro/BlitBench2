"""FXLAB: a picture scattered - its pixels in 4 sets (the halftone: a repeating 16-line pattern), each set copied
(HOP 3: picture AND set) from along its own sine path, so the window bursts into moving dots, strands or lines
and comes back together. (C) 2026 Francis C Bullen - MIT licence"""
import math
import fx_data as D

NF = 150                                               # frames a burst (3 s)
X0, Y0, WW, WH = 80, 40, 10, 120                      # the window: 160 x 120 in the middle
AMP = 36

def sets():
    """3 ways of splitting the pixels in 4 (each 4 x 16 halftone words): Bayer dots, columns, rows"""
    out = []
    for kind in range(3):
        for k in range(4):
            if kind == 0: f = lambda x, y: D.BAY4[y & 3][x & 3] // 4 == k
            elif kind == 1: f = lambda x, y: (x >> 1) & 3 == k
            else: f = lambda x, y: (y >> 1) & 3 == k
            out += D.bits16(f)
    return out

def shifts():
    out = []
    for i in range(NF):
        t = i / NF; amp = AMP * math.sin(math.pi * t) ** 2
        for k in range(4):
            dx = int(round(amp * math.sin(2 * math.pi * t * 2 + k * 1.6)))
            dy = int(round(amp * 0.7 * math.cos(2 * math.pi * t * 1.5 + k * 2.2)))
            out += [dx, dy]
    return out

def _data(a, words, bytes_):
    words('scsets', sets())
    words('scshift', shifts())

FX = [dict(name='A picture scattered', init='sc_init', frame='sc_frame', pal='sunpal', data=_data,
    page=['The window\'s pixels in 4 sets - Bayer',
          'dots, then columns, then rows - each',
          'set one blit a plane: the picture AND',
          'the halftone (HOP 3, its 16 lines',
          'repeating down the screen), copied from',
          'along its own sine path: skew for x,',
          'the source row for y. The paths grow',
          'and shrink, so the picture bursts and',
          'comes back. 16 blits a frame.'],
    asm=r'''sc_init:	lea	pica,a0			; the picture on both screens
	move.l	scr0,a1
	bsr	copy_pic
	lea	pica,a0
	move.l	scr1,a1
	bra	copy_pic
sc_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#%(DY)d,$30(a6)
	move.w	ft,d0				; this frame's paths
	ext.l	d0
	divu	#%(NF)d,d0
	move.w	d0,d1				; (the burst: which split)
	swap	d0
	lsl.w	#4,d0
	lea	scshift,a4
	add.w	d0,a4
	ext.l	d1
	divu	#3,d1
	swap	d1
	lsl.w	#7,d1
	lea	scsets,a3
	add.w	d1,a3
	moveq	#0,d7				; the set
.st:	move.l	a3,a0				; its halftone
	movem.l	(a0)+,d0-d3
	movem.l	d0-d3,(a6)
	movem.l	(a0),d0-d3
	movem.l	d0-d3,16(a6)
	lea	32(a3),a3
	move.w	(a4)+,d4			; dx
	move.w	(a4)+,d5			; dy
	move.w	#%(Y0)d,d0			; the source: (X0 - dx, Y0 - dy)
	sub.w	d5,d0
	mulu	#160,d0
	move.w	#%(X0)d,d1
	sub.w	d4,d1
	move.w	d1,d2
	lsr.w	#4,d2
	lsl.w	#3,d2
	add.w	d2,d0
	lea	pica,a1
	add.l	d0,a1
	and.w	#15,d1				; left by m: skew 16 - m with FXSR
	move.w	#%(SY0)d,d3
	moveq	#0,d2
	tst.w	d1
	beq.s	.k0
	moveq	#16,d2
	sub.w	d1,d2
	or.w	#$80,d2
	move.w	#%(SY1)d,d3
.k0:	move.w	d3,$22(a6)
	move.w	#$0307,d3			; HOP 3; the first set replaces, the rest OR
	tst.w	d7
	bne.s	.or
	move.w	#$0303,d3
.or:	move.w	d3,$3a(a6)
	move.l	drawscr,a0
	add.l	#%(DOFF)d,a0
	moveq	#3,d6				; the 4 planes
.pl:	move.l	a1,$24(a6)
	move.l	a0,$32(a6)
	move.w	#%(WW)d,$36(a6)
	move.w	#%(WH)d,$38(a6)
	move.w	#%(CTL)d,d0			; BUSY, line Y0 & 15: the halftone in screen rows
	or.w	d2,d0
	bsr	blit_go
	addq.l	#2,a1
	addq.l	#2,a0
	dbra	d6,.pl
	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.st
	rts
''' % dict(DY=160 - (WW - 1) * 8, NF=NF, Y0=Y0, X0=X0, SY0=160 - (WW - 1) * 8, SY1=160 - WW * 8,
           DOFF=Y0 * 160 + (X0 >> 4) * 8, WW=WW, WH=WH, CTL=(0x80 | (Y0 & 15)) << 8))]
