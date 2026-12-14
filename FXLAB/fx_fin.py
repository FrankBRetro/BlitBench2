"""FXLAB's finale: three smudge spheres, a skew scroller, raster bars - together. (C) 2026 Francis C Bullen - MIT licence"""
import math
import fx_data as D
import fx_more as FMORE

_src = open(__file__.replace('fx_fin.py', 'fx_list.py')).read()
_i = _src.index("asm=r'''fx2_init:") + len("asm=r'''"); _j = _src.index("''' % dict(R=R2, H=2 * R2 + 1)))")
SPH = (_src[_i:_j].replace('fx2_init', 'fx15_sinit').replace('fx2_frame', 'fx15_sph').replace('fx2box', 'fx15box')
       .replace("""	move.w	#$0000,$3a(a6)			; HOP ones, OP 0: clear
	move.w	#$c000,$3c(a6)""", """	move.w	#$0000,$3a(a6)			; HOP ones, OP 0: clear
	move.w	#$8000,d0			; (no HOG: the rasters)
	bsr	blit_go""")
       .replace("""	move.w	#$e000,$3c(a6)			; BUSY HOG SMUDGE, skew 0""", """	move.w	#$a000,d0			; BUSY SMUDGE, skew 0 (no HOG: the rasters)
	bsr	blit_go""")
       .replace("""	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.pl""", """	addq.w	#1,d7
	cmp.w	#3,d7				; (3 spheres: plane 3 is the scroller's)
	blo	.pl""")
       .replace("""	add.w	d0,d0
	and.w	#511,d0
	lsl.w	#4,d0""", """	mulu	#3,d0
	lsr.w	#1,d0
	and.w	#511,d0
	lsl.w	#4,d0"""))
import fx_list as _fl
SPH = SPH % dict(R=_fl.R2, H=2 * _fl.R2 + 1)

BAR = 15
def _data(a, words, bytes_):
    pal = D.blend_pal([(230, 40, 60), (40, 200, 90), (60, 90, 250), (0, 0, 0)])
    for i in range(8, 16): pal[i] = D.ste(255, 240, 150) if i & 1 else D.ste(250, 160, 40)
    words('fx15pal', pal)
    bars = []
    for c in ((255, 60, 120), (80, 230, 255), (255, 220, 60), (160, 90, 255)):
        bars += [D.ste(*(v * (1 - abs(k - 7) / 8) ** 1.3 for v in c)) for k in range(BAR)]
    words('fx15bar', bars)
    bytes_('fx15sinb', [int(round(92 + 88 * math.sin(2 * math.pi * i / 256))) for i in range(256)])

FX = [dict(name='Finale: all together', init='fx15_init', frame='fx15_frame', pal='fx15pal', data=_data,
    bss='fx15box:\tds.l\t8\nfx15t0:\tds.w\t202\nfx15t1:\tds.w\t202',
    page=['Three smudge spheres (planes 0-2),',
          'mixed by the palette like light.',
          'The skew scroller in plane 3, ANDed',
          'with a halftone that changes as it',
          'goes.',
          'Behind it all: raster bars, a colour a',
          'line from Timer B, the table rebuilt',
          'by the CPU every frame.',
          'The blits run without HOG, restarted',
          'at once each turn, so Timer B gets in.'],
    asm=SPH + r'''fx15_init:	bsr	fx15_sinit
	lea	fx15t0,a0
	moveq	#0,d0
	move.w	#201,d1
.c:	move.w	d0,(a0)+
	dbra	d1,.c
	rts
fx15_frame:
	bsr	fx15_sph
	lea	$ffff8a00.w,a6			; the scroller: plane 3, rows 152-199 cleared, the text
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.w	#2,$20(a6)
	move.l	drawscr,a0
	lea	%(Y0)d*160+6(a0),a0
	move.l	a0,$32(a6)
	move.w	#20,$36(a6)
	move.w	#%(H)d,$38(a6)
	move.w	#$0000,$3a(a6)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	ft,d0				; the halftone: the gradient, rotated
	lsr.w	#1,d0
	and.w	#15,d0
	lea	fx3ht,a0
	move.l	a6,a1
	moveq	#15,d1
.ht:	move.w	(a0)+,d2
	ror.w	d0,d2
	move.w	d2,(a1)+
	dbra	d1,.ht
	move.w	ft,d5				; 4 pixels a frame
	lsl.w	#2,d5
	ext.l	d5
	divu	#%(WRAP)d,d5
	swap	d5
	move.l	drawscr,a0
	lea	%(Y0)d*160+6(a0),a0
	move.l	a0,$32(a6)
	move.w	d5,d1
	lsr.w	#4,d1
	add.w	d1,d1
	lea	fx3txt,a0
	add.w	d1,a0
	move.l	a0,$24(a6)
	move.w	#$0303,$3a(a6)			; HOP 3: the text AND the halftone
	move.w	#20,$36(a6)
	move.w	#%(H)d,$38(a6)
	and.w	#15,d5
	bne.s	.sk
	move.w	#%(SY0)d,$22(a6)
	moveq	#0,d1
	bra.s	.go
.sk:	move.w	#%(SY1)d,$22(a6)
	moveq	#16,d1
	sub.w	d5,d1
	or.w	#$80,d1
.go:	move.w	ft,d0
	and.w	#15,d0
	or.w	#$80,d0
	lsl.w	#8,d0
	or.w	d1,d0
	bsr	blit_go
	lea	fx15t0,a3			; the raster table: not the one the VBL has
	btst	#0,ft+1
	beq.s	.t0
	lea	fx15t1,a3
.t0:	move.l	a3,a0
	move.w	#$0102,d0			; the background, dark blue
	move.w	#200,d1
.bg:	move.w	d0,(a0)+
	dbra	d1,.bg
	lea	fx15sinb,a1			; 4 bars: each its sine
	lea	fx15bar,a2
	moveq	#3,d7
.br:	move.w	ft,d0
	move.w	d7,d1
	addq.w	#2,d1
	mulu	d1,d0
	move.w	d7,d1
	lsl.w	#6,d1
	add.w	d1,d0
	and.w	#255,d0
	moveq	#0,d1
	move.b	0(a1,d0.w),d1			; its first row
	add.w	d1,d1
	lea	0(a3,d1.w),a0
	moveq	#%(B1)d,d2
.bl:	move.w	(a2)+,(a0)+
	dbra	d2,.bl
	dbra	d7,.br
	move.l	a3,rasnext			; (the VBL picks it up)
	rts
''' % dict(Y0=200 - FMORE.TXH, H=FMORE.TXH, WRAP=FMORE.TXW - 320 - 32, SY0=FMORE.TXWW * 2 - 38, SY1=FMORE.TXWW * 2 - 40, B1=BAR - 1))]
