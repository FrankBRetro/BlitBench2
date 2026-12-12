;;; ---- the full-screen fill (../gen_fill.py): the rectangle x 3-316, rows 22-199, a colour a frame. 0, 1, 7, 8: the
;;;      span and pattern fills on it as a polygon; 10-13: blocks, the whole rectangle a plane at a time:
;;;      10: one blit a plane - A the end masks (BLTADAT $ffff), C = D the screen: D = A + ~AC (set) or ~AC (clear)
;;;      11: the same with B the pattern plane where the colour has the plane (D = AB + ~AC)
;;;      12: split - the middle words D only (all ones / zeros: nothing read), the two fringe columns C and D
;;;      13: split, the pattern: the middle D = B (the pattern plane), the fringe columns AB + ~AC
FX0		equ	3
FY0		equ	22
FROWS		equ	178
FML		equ	$1fff				; the left fringe (x 3)
FMR		equ	$fff8				; the right fringe (x 316)
fill_frame:
	move.w	fillf,d0
	addq.w	#1,fillf
	cmp.w	#15,fillf
	blo.s	.w
	clr.w	fillf
.w:	addq.w	#1,d0
	move.b	d0,fillrec+2			; the colour
	move.w	#1,objn
	move.l	#fillrec+2,objf
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	ffilltab,a0
	move.l	0(a0,d0.w),a0
	jsr	(a0)
	tst.w	fblt
	beq.s	.x
	bra	blt_fix				; (the blitter's line registers back)
.x:	rts

;;; 10, 11: one blit a plane
fill_block:
	moveq	#0,d5
	bra.s	fill_blk
fill_bpat:
	moveq	#1,d5
fill_blk:
	lea	CUSTOM,a5
	move.l	drawscr,a2
	add.l	#FY0*ROW,a2
	move.l	patpl,a4
	add.l	#FY0*40,a4
	move.b	fillrec+2,d6
	moveq	#3,d7
.p:
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#$030a,d0			; C, D: ~A C (clear) ...
	lsr.b	#1,d6
	bcc.s	.s
	move.w	#$03fa,d0			; ... A + C (set) ...
	tst.w	d5
	beq.s	.s
	move.w	#$07ca,d0			; ... AB + ~AC (the pattern)
	move.l	a4,BLTBPT(a5)
	clr.w	BLTBMOD(a5)
.s:	move.w	d0,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	move.w	#$ffff,BLTADAT(a5)
	move.w	#FML,BLTAFWM(a5)
	move.w	#FMR,BLTALWM(a5)
	move.w	#ROW-40,BLTCMOD(a5)
	move.w	#ROW-40,BLTDMOD(a5)
	move.l	a2,BLTCPT(a5)
	move.l	a2,BLTDPT(a5)
	move.w	#(FROWS<<6)|20,BLTSIZE(a5)	; go
	lea	40(a2),a2
	dbra	d7,.p
	rts

;;; 12, 13: split - a plane: the middle (18 words) with nothing read, then the two fringe columns
fill_split:
	moveq	#0,d5
	bra.s	fill_spl
fill_spat:
	moveq	#1,d5
fill_spl:
	lea	CUSTOM,a5
	move.l	drawscr,a2
	add.l	#FY0*ROW,a2
	move.l	patpl,a4
	add.l	#FY0*40,a4
	move.b	fillrec+2,d6
	moveq	#3,d7
.p:	moveq	#0,d4				; the plane's colour bit
	lsr.b	#1,d6
	bcc.s	.m
	moveq	#1,d4
.m:
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	clr.w	BLTCON1(a5)
	move.w	#$0100,d0			; the middle: D only, zeros ...
	tst.w	d4
	beq.s	.mz
	move.w	#$01ff,d0			; ... ones ...
	tst.w	d5
	beq.s	.mz
	move.w	#$05cc,d0			; ... or D = B: the pattern
	lea	2(a4),a0
	move.l	a0,BLTBPT(a5)
	move.w	#40-36,BLTBMOD(a5)
.mz:	move.w	d0,BLTCON0(a5)
	move.w	#$ffff,BLTAFWM(a5)
	move.w	#$ffff,BLTALWM(a5)
	move.w	#ROW-36,BLTDMOD(a5)
	lea	2(a2),a0
	move.l	a0,BLTDPT(a5)
	move.w	#(FROWS<<6)|18,BLTSIZE(a5)	; go
	move.w	#$030a,d0			; the fringe columns: ~A C ...
	tst.w	d4
	beq.s	.ez
	move.w	#$03fa,d0			; ... A + C ...
	tst.w	d5
	beq.s	.ez
	move.w	#$07ca,d0			; ... AB + ~AC
.ez:
.bw1:	btst	#6,DMACONR(a5)
	bne.s	.bw1
	move.w	d0,BLTCON0(a5)
	move.w	#$ffff,BLTADAT(a5)
	move.w	#FML,BLTAFWM(a5)		; the left column (one word: both masks)
	move.w	#ROW-2,BLTCMOD(a5)
	move.w	#ROW-2,BLTDMOD(a5)
	move.w	#38,BLTBMOD(a5)
	move.l	a4,BLTBPT(a5)
	move.l	a2,BLTCPT(a5)
	move.l	a2,BLTDPT(a5)
	move.w	#(FROWS<<6)|1,BLTSIZE(a5)
.bw2:	btst	#6,DMACONR(a5)
	bne.s	.bw2
	move.w	#$ffff,BLTAFWM(a5)
	move.w	#FMR,BLTALWM(a5)		; the right column
	lea	38(a4),a0
	move.l	a0,BLTBPT(a5)
	lea	38(a2),a0
	move.l	a0,BLTCPT(a5)
	move.l	a0,BLTDPT(a5)
	move.w	#(FROWS<<6)|1,BLTSIZE(a5)
	lea	40(a2),a2
	dbra	d7,.p
	rts
