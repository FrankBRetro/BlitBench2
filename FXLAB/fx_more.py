"""FXLAB's effects 3 onwards: skew, negative increments, the halftone as a 16 x 16 mask, end masks, logic ops,
register writes between the blitter's bus turns. (C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D

FX = []
SCROLL = ('    FXLAB  -  BLITTER TRICKS ON THE ATARI STE  -  SKEW SCROLLS THIS TEXT A PIXEL AT A TIME  -  '
          'HOP 3 ANDS IT WITH THE HALFTONE  -  THE HALFTONE RAM IS REWRITTEN EVERY FRAME  -  '
          'ONE BLIT A PLANE  -  (C) 2026 FRANCIS C BULLEN    ')
TXT = D.text_bitmap(SCROLL)
TXH, TXW = TXT.shape
TXWW = TXW // 16                                        # its words a row

def sinb(n=256, amp=1.0):
    return [int(round(amp * math.sin(2 * math.pi * i / n))) for i in range(n)]

def shared_data(a, words, bytes_):
    """the pictures and tables more than one effect uses"""
    A, B = D.picture_a(), D.picture_b()
    words('pica', D.planes(A))
    words('picb', D.planes(B))
    words('picbm', D.planes(B[:, ::-1]))                # B mirrored: the blitter turns words round, not bits
    words('sunpal', D.sunset_pal())
    bytes_('sin32', sinb(256, 31.5))                    # -32 .. 31
    bytes_('sin15', sinb(256, 15.4))                    # -15 .. 15

# ---------------------------------------------------------------- 3. a skew scroller, ANDed with the halftone
def _d3(a, words, bytes_):
    shared_data(a, words, bytes_)
    words('fx3txt', D.bitmap(TXT))
    grad = []
    for r in range(16):                                 # a gradient down 16 rows: dense at the top
        lv = 15 - r
        grad.append(0xffff if lv == 15 else sum(0x8000 >> x for x in range(16) if D.BAY4[r & 3][x & 3] < lv + 1))
    words('fx3ht', grad)
    bg = []
    for y in range(200):                                # plane 3: a dithered sky behind
        lv = int(16 * (1 - y / 200) ** 1.5)
        bg.append(0xffff if lv >= 16 else sum(0x8000 >> x for x in range(16) if D.BAY4[y & 3][x & 3] < lv))
    words('fx3bg', bg)
    pal = []
    for i in range(16):
        if i & 2: c = (255, 235, 120) if i & 1 else (240, 120, 30)
        elif i & 4: c = (20, 10, 40) if i & 8 else (10, 5, 20)
        elif i & 8: c = (70, 35, 120)
        else: c = (25, 12, 50)
        pal.append(D.ste(*c))
    words('fx3pal', pal)
    bytes_('fx3bob', sinb(256, 44))

FX.append(dict(name='Skew scroller, HOP 3', init='fx3_init', frame='fx3_frame', pal='fx3pal', data=_d3,
    page=['The text is one plane, a pixel a bit.',
          'SKEW shifts it to any pixel: FXSR reads',
          'one word ahead, SRC_YINC jumps back.',
          'Plane 1: the text (HOP 2, the source).',
          'Plane 0: the text AND the halftone (HOP',
          '3): a dithered gradient, its start line',
          'and the RAM itself changed every frame.',
          'Plane 2: the same blit, 4 pixels on -',
          'the shadow. Three blits a frame.'],
    asm=r'''fx3_init:	moveq	#1,d5				; plane 3: the sky, both screens (the CPU: once)
.sc:	move.l	scr0,a0
	tst.w	d5
	beq.s	.s0
	move.l	scr1,a0
.s0:	addq.l	#6,a0
	lea	fx3bg,a1
	move.w	#199,d1
.ro:	move.w	(a1)+,d0
	moveq	#19,d2
.wd:	move.w	d0,(a0)
	addq.l	#8,a0
	dbra	d2,.wd
	dbra	d1,.ro
	dbra	d5,.sc
	rts

;;; d0 = the scroll (pixels), d1 = the row, d2 = the plane's byte, d3 = HOP.OP word, d4 = the halftone line
fx3_text:	move.l	drawscr,a0
	mulu	#160,d1
	add.l	d1,a0
	add.w	d2,a0
	move.l	a0,$32(a6)
	move.w	d0,d1
	lsr.w	#4,d1
	add.w	d1,d1
	lea	fx3txt,a0
	add.w	d1,a0
	move.l	a0,$24(a6)
	move.w	d3,$3a(a6)
	and.w	#15,d0
	bne.s	.sk
	move.w	#%(SY0)d,$22(a6)		; on a word: no skew, 20 reads a row
	moveq	#0,d1
	bra.s	.go
.sk:	move.w	#%(SY1)d,$22(a6)		; else: skew 16 - f and FXSR: 21 reads
	moveq	#16,d1
	sub.w	d0,d1
	or.w	#$80,d1
.go:	move.w	#20,$36(a6)
	move.w	#%(H)d,$38(a6)
	move.w	d4,d0
	and.w	#15,d0
	or.w	#$c0,d0
	lsl.w	#8,d0
	or.w	d1,d0
	move.w	d0,$3c(a6)			; CTRL (the line) and SKEW in one write: go
	rts

fx3_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.w	#2,$20(a6)
	moveq	#0,d7				; planes 0-2 of rows 20-179 cleared (plane 3: the sky stays)
.cl:	move.l	drawscr,a0
	lea	20*160(a0),a0
	add.w	d7,a0
	add.w	d7,a0
	move.l	a0,$32(a6)
	move.w	#20,$36(a6)
	move.w	#160,$38(a6)
	move.w	#$0000,$3a(a6)
	move.w	#$c000,$3c(a6)
	addq.w	#1,d7
	cmp.w	#3,d7
	blo.s	.cl
	move.w	ft,d0				; the halftone rewritten: the gradient's words rotated with time
	lsr.w	#2,d0
	and.w	#15,d0
	lea	fx3ht,a0
	move.l	a6,a1
	moveq	#15,d1
.ht:	move.w	(a0)+,d2
	rol.w	d0,d2
	move.w	d2,(a1)+
	dbra	d1,.ht
	move.w	ft,d0				; the row: bobbing
	and.w	#255,d0
	lea	fx3bob,a0
	move.b	0(a0,d0.w),d6
	ext.w	d6
	add.w	#%(Y0)d,d6
	move.w	ft,d5				; the scroll: 3 pixels a frame, round again
	mulu	#3,d5
	divu	#%(WRAP)d,d5
	swap	d5
	addq.w	#4,d5
	move.w	d5,d0				; plane 2: the shadow, 4 pixels right and down
	subq.w	#4,d0
	move.w	d6,d1
	addq.w	#4,d1
	moveq	#4,d2
	move.w	#$0203,d3
	moveq	#0,d4
	bsr	fx3_text
	move.w	d5,d0				; plane 1: the text
	move.w	d6,d1
	moveq	#2,d2
	move.w	#$0203,d3
	moveq	#0,d4
	bsr	fx3_text
	move.w	d5,d0				; plane 0: the text AND the halftone, its line scrolling
	move.w	d6,d1
	moveq	#0,d2
	move.w	#$0303,d3
	move.w	ft,d4
	neg.w	d4
	bsr	fx3_text
	rts
''' % dict(SY0=TXWW * 2 - 38, SY1=TXWW * 2 - 40, H=TXH, Y0=100 - TXH // 2, WRAP=TXW - 320 - 32)))

# ---------------------------------------------------------------- 4. a wobble: a skew a row
def _d4(a, words, bytes_):
    pass
FX.append(dict(name='Skew wobble', init='fx4_init', frame='fx4_frame', pal='sunpal', data=_d4,
    page=['Each row: its own skew, its own start.',
          'The four planes are the four lines of',
          'one blit: Y_COUNT 4, and SRC_YINC and',
          'DST_YINC step back to the next plane.',
          'So a row is one blit: 200 a frame, the',
          'CPU only picks the source and the skew.',
          'The rows are read from wobbling lines',
          'too, for the water.'],
    asm=r'''fx4_init:	rts
fx4_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#-134,$30(a6)			; DST_YINC: from plane p's last word to plane p+1's first
	move.w	#$0203,$3a(a6)
	move.w	ft,d0				; the amplitude: growing, then breathing
	cmp.w	#64,d0
	blo.s	.am
	move.w	ft,d0
	add.w	d0,d0
	and.w	#255,d0
	lea	sin15,a0
	move.b	0(a0,d0.w),d0
	ext.w	d0
	asr.w	#2,d0
	add.w	#60,d0
.am:	move.w	d0,d5				; (0 .. 64)
	moveq	#0,d7				; the row
	move.l	drawscr,a2
	addq.l	#8,a2				; (columns 16 to 303)
	lea	sin15,a3
	lea	sin32,a4
.row:	move.w	d7,d0				; d = sin(2y + 3t) * amp / 64
	add.w	d0,d0
	move.w	ft,d1
	mulu	#3,d1
	add.w	d1,d0
	and.w	#255,d0
	move.b	0(a3,d0.w),d0
	ext.w	d0
	muls	d5,d0
	asr.w	#6,d0
	add.w	#16,d0				; s = 16 + d: 1 .. 31
	move.w	d7,d1				; the source row: y + sin(4y - 5t) / 8, kept on the picture
	lsl.w	#2,d1
	move.w	ft,d2
	mulu	#5,d2
	sub.w	d2,d1
	and.w	#255,d1
	move.b	0(a4,d1.w),d1
	ext.w	d1
	muls	d5,d1
	asr.w	#8,d1
	add.w	d7,d1
	bpl.s	.y0
	moveq	#0,d1
.y0:	cmp.w	#199,d1
	ble.s	.y1
	move.w	#199,d1
.y1:	mulu	#160,d1
	lea	pica,a0
	add.l	d1,a0
	move.w	d0,d1
	lsr.w	#4,d1
	lsl.w	#3,d1
	add.w	d1,a0
	move.l	a0,$24(a6)
	move.l	a2,$32(a6)
	move.w	#18,$36(a6)
	move.w	#4,$38(a6)
	and.w	#15,d0
	bne.s	.sk
	move.w	#-134,$22(a6)
	move.w	#$c000,$3c(a6)
	bra.s	.nx
.sk:	move.w	#-142,$22(a6)			; FXSR: one more read a line
	moveq	#16,d1
	sub.w	d0,d1
	or.w	#$c080,d1
	move.w	d1,$3c(a6)
.nx:	lea	160(a2),a2
	addq.w	#1,d7
	cmp.w	#200,d7
	blo	.row
	rts
'''))

# ---------------------------------------------------------------- 5. negative increments: a kaleidoscope
FX.append(dict(name='Negative increments', init='fx5_init', frame='fx5_frame', pal='sunpal', data=_d4,
    page=['A window on the plasma, four times.',
          'Top left: as it is. Bottom: SRC_YINC is',
          'negative, the blitter climbs the',
          'picture - an exact flip, for nothing.',
          'Right: a mirror. The blitter can turn',
          'the words round (a negative SRC_XINC)',
          'but not the bits in them, so it reads',
          'a mirrored copy, made once.',
          'The window moves a pixel at a time:',
          'skew and FXSR. 16 blits a frame.'],
    asm=r'''fx5_init:	rts
;;; d0 = the window's x, d1 = its first row, a0 = the picture, a1 = the screen, d4 = 1: upward
fx5_quad:	mulu	#160,d1
	add.l	d1,a0
	move.w	d0,d1
	lsr.w	#4,d1
	lsl.w	#3,d1
	add.w	d1,a0
	and.w	#15,d0
	moveq	#0,d2				; the skew word: none, or 16 - f with FXSR
	move.w	#88,d3				; SRC_YINC: 9 steps of 8 then down a row
	tst.w	d0
	beq.s	.k0
	moveq	#16,d2
	sub.w	d0,d2
	or.w	#$80,d2
	moveq	#80,d3				; (FXSR: one more step)
.k0:	tst.w	d4
	beq.s	.k1
	sub.w	#320,d3				; upward: a row back instead
.k1:	or.w	#$c000,d2
	moveq	#3,d7
.pl:	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	d3,$22(a6)
	move.w	#10,$36(a6)
	move.w	#100,$38(a6)
	move.w	d2,$3c(a6)
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d7,.pl
	rts
fx5_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#88,$30(a6)
	move.w	#$0203,$3a(a6)
	lea	sin32,a3			; the window: wx 2 .. 158, wy 3 .. 97
	move.w	ft,d0
	and.w	#255,d0
	move.b	0(a3,d0.w),d5
	ext.w	d5
	move.w	ft,d0
	mulu	#3,d0
	lsr.w	#1,d0
	add.w	#40,d0
	and.w	#255,d0
	move.b	0(a3,d0.w),d0
	ext.w	d0
	add.w	d0,d5
	add.w	#80,d5
	move.w	ft,d0
	add.w	d0,d0
	add.w	#64,d0
	and.w	#255,d0
	move.b	0(a3,d0.w),d6
	ext.w	d6
	add.w	#50,d6
	move.w	d6,d0
	asr.w	#1,d0
	add.w	d0,d6
	sub.w	#25,d6
	move.w	d5,d0				; top left
	move.w	d6,d1
	lea	picb,a0
	move.l	drawscr,a1
	moveq	#0,d4
	bsr	fx5_quad
	move.w	#160,d0				; top right: the mirror at 160 - wx
	sub.w	d5,d0
	move.w	d6,d1
	lea	picbm,a0
	move.l	drawscr,a1
	lea	80(a1),a1
	moveq	#0,d4
	bsr	fx5_quad
	move.w	d5,d0				; bottom left: upward from the window's last row
	move.w	d6,d1
	add.w	#99,d1
	lea	picb,a0
	move.l	drawscr,a1
	lea	100*160(a1),a1
	moveq	#1,d4
	bsr	fx5_quad
	move.w	#160,d0
	sub.w	d5,d0
	move.w	d6,d1
	add.w	#99,d1
	lea	picbm,a0
	move.l	drawscr,a1
	lea	100*160+80(a1),a1
	moveq	#1,d4
	bsr	fx5_quad
	rts
'''))

# ---------------------------------------------------------------- 6. a 256-level dissolve: the halftone a 16 x 16 Bayer mask
def _d6(a, words, bytes_):
    ht = []
    for t in range(257):
        ht += [sum(0x8000 >> x for x in range(16) if D.BAY16[y][x] < t) for y in range(16)]
    words('fx6ht', ht)
    ease = lambda u: u * u * (3 - 2 * u)              # (accelerates in, slows to a stop)
    seq = [0] * 40 + [int(256 * ease(i / 160)) for i in range(160)] + [256] * 40 + [256 - int(256 * ease(i / 160)) for i in range(160)]
    words('fx6t', seq)
FX.append(dict(name='A 256-level dissolve', init='fx6_init', frame='fx6_frame', pal='sunpal', data=_d6,
    page=['The halftone RAM holds a 16 x 16 Bayer',
          'matrix cut at a level: 256 steps from',
          'one picture to the other. The line',
          'counter walks it down the rows.',
          'Pass 1, a plane a blit: A AND mask',
          '(HOP 3, OP 3: replace).',
          'Pass 2: the mask inverted, B AND it',
          'ORed on (HOP 3, OP 7). The level eases',
          'in and out.',
          'Eight full-screen blits a frame.'],
    asm=r'''fx6_init:	rts
fx6_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$20(a6)
	move.w	#8,$22(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.w	ft,d0				; the level now
	ext.l	d0
	divu	#400,d0
	swap	d0
	add.w	d0,d0
	lea	fx6t,a0
	move.w	0(a0,d0.w),d0
	lsl.w	#5,d0
	lea	fx6ht,a5
	add.w	d0,a5
	moveq	#0,d6				; the pass: 0 A, 1 B
.ps:	move.l	a5,a0				; the mask (pass 2: inverted)
	move.l	a6,a1
	moveq	#15,d1
.ht:	move.w	(a0)+,d0
	tst.w	d6
	beq.s	.h0
	not.w	d0
.h0:	move.w	d0,(a1)+
	dbra	d1,.ht
	lea	pica,a0
	move.w	#$0303,d2			; HOP 3, OP 3
	tst.w	d6
	beq.s	.p0
	lea	picb,a0
	move.w	#$0307,d2			; HOP 3, OP 7: OR
.p0:	move.w	d2,$3a(a6)
	move.l	drawscr,a1
	moveq	#3,d7
.pl:	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	#20,$36(a6)
	move.w	#200,$38(a6)
	move.w	#$c000,$3c(a6)			; line 0
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d7,.pl
	addq.w	#1,d6
	cmp.w	#2,d6
	blo.s	.ps
	rts
'''))

# ---------------------------------------------------------------- 7. end-mask wipes
def _d7(a, words, bytes_):
    iris = []
    for t in range(101):
        r = t * 1.95
        for y in range(200):
            dy = y - 100
            iris.append(int(math.sqrt(r * r - dy * dy)) if abs(dy) < r else -1)
    bytes_('fx7iris', [v if v >= 0 else 255 for v in iris])     # (255: the row misses the circle)
    words('fx7ease', [int(round(100 * min(1, i / 100) ** 2.2)) for i in range(110)])   # t: accelerating
FX.append(dict(name='End-mask wipes', init='fx7_init', frame='fx7_frame', pal='sunpal', data=_d7,
    page=['Each row of the wipe: one blit, the 4',
          'planes its 4 lines. ENDMASK1 and 3 cut',
          'the first and last words to the pixel,',
          'so the edge can be any shape: a wave,',
          'a circle, a zigzag, a diamond.',
          'ENDMASK2 is all ones: the words between',
          'are copied whole. The CPU only works',
          'out where each row starts and ends.',
          'Each wipe accelerates as it goes.'],
    bss='fx7ph:\tds.w\t1\nfx7f:\tds.w\t1',
    asm=r'''fx7_init:	lea	picb,a0			; both screens: B
	move.l	scr0,a1
	bsr	copy_pic
	lea	picb,a0
	move.l	scr1,a1
	bsr	copy_pic
	clr.w	fx7ph
	clr.w	fx7f
	rts
fx7_frame:
	lea	$ffff8a00.w,a6
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#$0203,$3a(a6)
	move.w	fx7f,d6				; t: 0 .. 100, accelerating (then held, so both screens finish)
	add.w	d6,d6
	lea	fx7ease,a0
	move.w	0(a0,d6.w),d6
	lea	pica,a5				; phases 0, 2: A over; 1, 3: B over
	btst	#0,fx7ph+1
	beq.s	.t1
	lea	picb,a5
.t1:	moveq	#0,d7				; the row
.row:	move.w	fx7ph,d0
	bne.s	.n0
	moveq	#0,d4				; 0: a wave from the left: x1 = 4t - 40 + sin(4y + 8t) / 2
	move.w	d7,d0
	lsl.w	#2,d0
	move.w	d6,d1
	lsl.w	#3,d1
	add.w	d1,d0
	and.w	#255,d0
	lea	sin32,a0
	move.b	0(a0,d0.w),d5
	ext.w	d5
	move.w	d6,d0
	lsl.w	#2,d0
	add.w	d0,d5
	sub.w	#40,d5
	bra	.span
.n0:	cmp.w	#1,d0
	bne.s	.n1
	move.w	d6,d0				; 1: a circle (its half widths: a table)
	mulu	#200,d0
	lea	fx7iris,a0
	add.l	d0,a0
	moveq	#0,d0
	move.b	0(a0,d7.w),d0
	cmp.w	#255,d0
	beq	.skip
	move.w	#160,d4
	sub.w	d0,d4
	move.w	#159,d5
	add.w	d0,d5
	bra.s	.span
.n1:	cmp.w	#2,d0
	bne.s	.n2
	moveq	#0,d4				; 2: a zigzag: x1 = 6t - 230 + y/2 + |y&31 - 16| * 2
	move.w	d7,d0
	and.w	#31,d0
	sub.w	#16,d0
	bpl.s	.ab
	neg.w	d0
.ab:	add.w	d0,d0
	move.w	d7,d5
	lsr.w	#1,d5
	add.w	d0,d5
	move.w	d6,d0
	mulu	#6,d0
	add.w	d0,d5
	sub.w	#230,d5
	bra.s	.span
.n2:	move.w	d7,d0				; 3: a diamond: half width 3t - |y - 100|
	sub.w	#100,d0
	bpl.s	.ab2
	neg.w	d0
.ab2:	move.w	d6,d1
	mulu	#3,d1
	sub.w	d0,d1
	bmi	.skip
	move.w	#160,d4
	sub.w	d1,d4
	move.w	#159,d5
	add.w	d1,d5
.span:	tst.w	d4				; x0 .. x1 (d4, d5), on the screen
	bpl.s	.c0
	moveq	#0,d4
.c0:	cmp.w	#319,d5
	ble.s	.c1
	move.w	#319,d5
.c1:	cmp.w	d4,d5
	blt	.skip
	move.w	d4,d0				; the words: first, count
	lsr.w	#4,d0
	move.w	d5,d1
	lsr.w	#4,d1
	sub.w	d0,d1				; (count - 1)
	moveq	#-1,d2				; ENDMASK1: from x0
	move.w	d4,d3
	and.w	#15,d3
	lsr.w	d3,d2
	moveq	#-1,d3				; ENDMASK3: to x1
	move.w	d5,a0
	not.w	d5
	and.w	#15,d5
	lsl.w	d5,d3
	move.w	a0,d5
	tst.w	d1
	bne.s	.m1
	and.w	d3,d2				; (one word: ENDMASK1 is both)
.m1:	move.w	d2,$28(a6)
	move.w	#$ffff,$2a(a6)
	move.w	d3,$2c(a6)
	move.w	d1,d2				; S/DST_YINC: back (count - 1) words, on a plane
	lsl.w	#3,d2
	neg.w	d2
	addq.w	#2,d2
	move.w	d2,$22(a6)
	move.w	d2,$30(a6)
	move.w	d7,d2
	mulu	#160,d2
	lsl.w	#3,d0
	add.w	d0,d2
	lea	0(a5,d2.l),a0
	move.l	a0,$24(a6)
	move.l	drawscr,a0
	add.l	d2,a0
	move.l	a0,$32(a6)
	addq.w	#1,d1
	move.w	d1,$36(a6)
	move.w	#4,$38(a6)
	move.w	#$c000,$3c(a6)
.skip:	addq.w	#1,d7
	cmp.w	#200,d7
	blo	.row
	addq.w	#1,fx7f				; the next frame; a phase: 110 frames
	cmp.w	#110,fx7f
	blo.s	.ok
	clr.w	fx7f
	addq.w	#1,fx7ph
	and.w	#3,fx7ph
.ok:	rts
'''))

# ---------------------------------------------------------------- 8. XOR moire
def _d8(a, words, bytes_):
    words('fx8rings', D.bitmap(D.rings()))
    words('fx8pal', D.blend_pal([(230, 60, 40), (40, 200, 70), (50, 80, 240), (0, 0, 0)]))
    path = []
    for i in range(512):
        t = 2 * math.pi * i / 512
        for k in range(6):
            path += [int(159.5 + 159 * math.sin(t * (1 + k % 3) + k * 1.1)), int(99.5 + 99 * math.sin(t * (2 + k % 2) + k * 2.3))]
    words('fx8path', path)
FX.append(dict(name='XOR moire', init='fx8_init', frame='fx8_frame', pal='fx8pal', data=_d8,
    page=['One bitmap of rings, 640 x 400, one',
          'plane. Each screen plane: a window on',
          'it copied (OP 3), then another window',
          'XORed over it (OP 6). Skew puts each',
          'window on any pixel. Six blits, and the',
          'rings interfere: moire.'],
    asm=r'''fx8_init:	rts
;;; d0 = x, d1 = y (in the rings), a1 = the plane, d2 = OP
fx8_win:	mulu	#80,d1
	lea	fx8rings,a0
	add.l	d1,a0
	move.w	d0,d1
	lsr.w	#4,d1
	add.w	d1,d1
	add.w	d1,a0
	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	d2,$3a(a6)
	move.w	#20,$36(a6)
	move.w	#200,$38(a6)
	and.w	#15,d0
	bne.s	.sk
	move.w	#42,$22(a6)
	move.w	#$c000,$3c(a6)
	rts
.sk:	move.w	#40,$22(a6)
	moveq	#16,d1
	sub.w	d0,d1
	or.w	#$c080,d1
	move.w	d1,$3c(a6)
	rts
fx8_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#2,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.w	ft,d0
	and.w	#511,d0
	mulu	#24,d0
	lea	fx8path,a4
	add.w	d0,a4
	moveq	#0,d7
.pl:	move.l	drawscr,a1
	add.w	d7,a1
	add.w	d7,a1
	move.w	(a4)+,d0
	move.w	(a4)+,d1
	move.w	#$0203,d2
	bsr	fx8_win
	move.l	drawscr,a1
	add.w	d7,a1
	add.w	d7,a1
	move.w	(a4)+,d0
	move.w	(a4)+,d1
	move.w	#$0206,d2
	bsr	fx8_win
	addq.w	#1,d7
	cmp.w	#3,d7
	blo.s	.pl
	rts
'''))

# ---------------------------------------------------------------- 9, 10. register writes between the blitter's bus turns
def _d9(a, words, bytes_):
    m = []
    for i in range(2048):
        w = 0
        for x in range(16):
            ph = 9 * math.sin(2 * math.pi * i / 760)        # (the bands' slant swings: folding one way, then the other)
            v = math.sin(x * 0.4 + ph) + math.sin(i * 0.013 + x * 0.1) * 1.5
            if v > 0.3: w |= 0x8000 >> x
        m.append(w)
    words('fx9mask', m)
    words('fx9off', [int(round(511.5 * (1 - math.cos(2 * math.pi * i / 256)))) for i in range(256)])   # (eased: there and back)
    words('fx9pal', D.blend_pal([(110, 70, 90), (70, 100, 120), (130, 115, 80), (45, 40, 70)]))      # (muted)
    words('fx10pal', D.blend_pal([(80, 115, 95), (125, 85, 70), (70, 80, 120), (70, 70, 55)]))
NONHOG = ['Experimental: the blitter without HOG',
          'gives the bus back every 64 cycles.',
          'BSET #7 on CTRL restarts it at once, so',
          'the CPU gets one instruction between',
          'its turns - here, a register write.']
FX.append(dict(name='ENDMASK2 between bus turns', init='fx9_init', frame='fx9_frame', pal='fx9pal', data=_d9,
    page=NONHOG + ['Each turn of a full-screen fill gets',
                   'the next ENDMASK2 from a table: bands',
                   'of masks, as wide as a turn. Real STEs',
                   'and emulators may not agree on this.'],
    asm=r'''fx9_init:	rts
;;; a1 = the plane, a0 = the table (from where), d6 = 0: ENDMASK2 / 1: the halftone RAM
fx9_fill:	moveq	#-1,d0				; the plane cleared (HOG)
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.l	a1,$32(a6)
	move.w	#20,$36(a6)
	move.w	#200,$38(a6)
	move.w	#$0000,$3a(a6)
	move.w	#$c000,$3c(a6)
	move.l	a1,$32(a6)
	move.w	#20,$36(a6)
	move.w	#200,$38(a6)
	move.w	(a0)+,$2a(a6)
	moveq	#0,d2
	move.w	#1999,d1			; (a limit: then just waited for)
	tst.w	d6
	bne.s	.ht
	move.w	#$000f,$3a(a6)			; OP 15: ones, under the masks
	move.w	#$8000,$3c(a6)			; BUSY, no HOG
.lp:	move.w	(a0)+,$2a(a6)			; the CPU's turn: the next mask
	bset.b	#7,$3c(a6)			; and the blitter's again (still busy?)
	nop
	dbeq	d1,.lp
	bra.s	.wt
.ht:	move.w	#$0103,$3a(a6)			; HOP halftone, OP replace, the line counter
	move.w	#$8000,$3c(a6)
.lh:	move.w	(a0)+,0(a6,d2.w)		; the CPU's turn: a halftone word rewritten
	addq.w	#2,d2
	and.w	#30,d2
	bset.b	#7,$3c(a6)
	nop
	dbeq	d1,.lh
.wt:	bset.b	#7,$3c(a6)			; (to the end)
	nop
	bne.s	.wt
	rts
fx9_frame:
	moveq	#0,d6
fx9_go:	lea	$ffff8a00.w,a6
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	moveq	#0,d7
.pl:	move.w	ft,d0				; where in the table: easing there and back (accelerating, slowing)
	and.w	#255,d0
	add.w	d0,d0
	lea	fx9off,a0
	move.w	0(a0,d0.w),d0
	move.w	d7,d1
	mulu	#200,d1
	add.w	d1,d0
	and.w	#1023,d0
	add.w	d0,d0
	lea	fx9mask,a0
	add.w	d0,a0
	tst.w	d6				; (the halftone: its first 16 words from the table too)
	beq.s	.n
	move.l	a6,a1
	moveq	#15,d0
.h:	move.w	(a0)+,(a1)+
	dbra	d0,.h
.n:	move.l	drawscr,a1
	add.w	d7,a1
	add.w	d7,a1
	bsr	fx9_fill
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.pl
	rts
'''))
FX.append(dict(name='The halftone between bus turns', init='fx9_init', frame='fx10_frame', pal='fx10pal', data=lambda a, w, b: None,
    page=NONHOG + ['A full-screen halftone fill (HOP 1, the',
                   'line counter); each CPU turn rewrites',
                   'the next of the 16 halftone words, so',
                   'the pattern changes as it is drawn.'],
    asm=r'''fx10_frame:
	moveq	#1,d6
	bra	fx9_go
'''))
