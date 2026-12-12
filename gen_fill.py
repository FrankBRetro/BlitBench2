"""The full-screen fill screen for gen.py: one rectangle, nearly the whole screen below the status rows, its left and
right edges off the 16-pixel boundaries (a fringe: the end words masked, read-modify-write; the middle words whole) -
the case that should suit the STE's blitter: no source to read, the middle words only written. Its colour changes each
frame. Fills: the span fills and pattern fills (fill_span / fill_pat on a one-polygon record) and the block fills:
the whole rectangle in one blit a plane - 8: solid (HOP all ones, OP 0 or 15: nothing read but the masked end
words), 9: the pattern (HOP halftone, OP replace where the colour has the plane; OP 0 where not).
(C) 2026 The Blitter Syndicate"""
import gen_road as R

X0, X1, Y0, Y1 = 3, 316, R.TOP, 199            # the rectangle (inclusive): both ends inside a group
NFR = 15                                       # colours 1-15 in turn

def colour(f): return 1 + f % NFR

def frame(f):
    """the rectangle as a frame of the polygon mirrors (gen_cube.span_fill / pattern_fill)"""
    return dict(v=[(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], faces=[(colour(f), [0, 1, 2, 3])])

F1 = 'FILL   FILL SPAN CPU   COLOUR 00        '
assert len(F1) == 40
F_FILL, F_COL = F1.index('SPAN'), F1.index('COLOUR ') + 8

def fill_asm():
    g0, g1 = X0 >> 4, X1 >> 4
    return r''';;; ---- the full-screen fill (gen_fill.py): the rectangle x %(X0)d-%(X1)d, rows %(Y0)d-%(Y1)d, a colour a frame
fill_frame:
	move.w	fillf,d0
	addq.w	#1,fillf
	cmp.w	#%(NFR)d,fillf
	blo.s	.w
	clr.w	fillf
.w:	move.w	buf,d1
	add.w	d1,d1
	lea	cbfr,a0
	move.w	d0,0(a0,d1.w)			; (the frame in this buffer: for the tests)
	addq.w	#1,d0
	move.b	d0,fillrec+2			; the colour
	move.w	#1,objn
	move.l	#fillrec+2,objf
	clr.l	cbval
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	ffilltab,a0
	move.l	0(a0,d0.w),a0
	jsr	(a0)
	tst.b	hasblt
	beq.s	.nb
	bsr	blt_init			; (the line draw's registers and halftone back)
.nb:	rts

;;; the block fills: a blit a plane, the whole rectangle (X_COUNT the groups, Y_COUNT the rows), the end masks the fringe
fill_block:
	moveq	#0,d5				; (solid)
	bra.s	fill_blk
fill_bpat:
	lea	pattab,a0			; the pattern into the halftone RAM (lines 0-15: the rows, fixed to the screen)
	lea	$ffff8a00.w,a1
	moveq	#7,d0
.h:	move.l	(a0)+,(a1)+
	dbra	d0,.h
	moveq	#1,d5
fill_blk:
	lea	$ffff8a00.w,a3
	move.w	#8,$2e(a3)			; DST_XINC: the plane's next group
	move.w	#%(YINC)d,$30(a3)		; DST_YINC: the next row's first group
	move.w	#%(ML)d,$28(a3)			; ENDMASK1: the left fringe
	move.w	#$ffff,$2a(a3)			; ENDMASK2
	move.w	#%(MR)d,$2c(a3)			; ENDMASK3: the right fringe
	move.l	drawscr,a2
	add.l	#%(DOFF)d,a2			; the first group of row %(Y0)d
	move.b	fillrec+2,d6			; the colour
	moveq	#3,d7
.p:	move.w	#%(G)d,$36(a3)			; X_COUNT: the groups
	move.w	#%(ROWS)d,$38(a3)		; Y_COUNT: the rows
	move.l	a2,$32(a3)			; DST_ADDR
	lsr.b	#1,d6
	bcc.s	.z
	move.w	#$000f,d0			; HOP 0 (ones), OP 15: set ...
	tst.w	d5
	beq.s	.go
	move.w	#$0103,d0			; ... or HOP halftone, OP replace: the pattern
	bra.s	.go
.z:	move.w	#$0000,d0			; HOP 0, OP 0: clear
.go:	move.w	d0,$3a(a3)
	move.w	#%(Y0)d&15,d0
	or.w	#$c0,d0				; BUSY | HOG, the halftone line of row %(Y0)d
	move.b	d0,$3c(a3)			; go
	addq.w	#2,a2				; the next plane
	dbra	d7,.p
	rts

;;; ---- the fill's status lines
fill_status:
	lea	fline,a0
	move.w	fill,d0
	lsl.w	#3,d0
	lea	txt_fill,a1
	add.w	d0,a1
	lea	%(FF)d(a0),a2
	moveq	#7,d0
.f:	move.b	(a1)+,(a2)+
	dbra	d0,.f
	moveq	#0,d0
	move.b	fillrec+2,d0
	lea	fline+%(FC)d,a0
	moveq	#2,d1
	bsr	putnum
	bsr	cube_status_nums		; the second row: the cube's (VBL, FPS, frame)
	lea	cbline+40,a0
	lea	fline+40,a1
	moveq	#39,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	lea	fline,a3
	bra	draw_text
''' % dict(X0=X0, X1=X1, Y0=Y0, Y1=Y1, NFR=NFR, G=g1 - g0 + 1, G0=g0, ROWS=Y1 - Y0 + 1,
           YINC=160 - (g1 - g0) * 8, DOFF=Y0 * 160 + g0 * 8, ML=0xffff >> (X0 & 15), MR=(0xffff << (15 - (X1 & 15))) & 0xffff, FF=F_FILL, FC=F_COL)

def fill_data(a, words, bytes_):
    a('\t.even')
    a('ffilltab:\tdc.l\tfill_span_cpu,fill_span_blt,fill_span_cpu,fill_span_blt,fill_span_cpu,fill_span_blt,'
      'fill_pat_cpu,fill_pat_blt,fill_block,fill_bpat')
    a('fillrec:\tdc.b\t0,0,1,$84\t\t\t; (2 spare: the colour at +2) the rectangle: colour, 4 corners inline')
    a('\tdc.b\t%d,%d,%d, %d,%d,%d, %d,%d,%d, %d,%d,%d' % (X0 >> 8, X0 & 255, Y0, X1 >> 8, X1 & 255, Y0,
                                                         X1 >> 8, X1 & 255, Y1, X0 >> 8, X0 & 255, Y1))
    a("fline:\tdc.b\t'%s'\n\tdc.b\t'%s'" % (F1, ' ' * 40))
    a('\t.even')

BSS = '''fillf:	ds.w	1
'''
