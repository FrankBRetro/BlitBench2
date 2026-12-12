;;; ---- pattern fills (gen_cube.PAT: 16 x 16, fixed to the screen; the face's colour where it is set, 0 where not).
;;;      7: the CPU (the spans, each row's 4 plane words as longs); 8: the blitter, the spans (B the row's block of
;;;      patblk); 9: the blitter, the Amiga's own way - the face's mask by its line mode and area fill in the scratch
;;;      plane, then a blit a plane: A the mask, B the pattern plane (patpl) where the colour has the plane (D = AB +
;;;      ~AC), else no B (D = ~AC)

;;; d0 = chip memory (40960 + 8000 bytes): patblk (16 colours x 16 rows x the 4 plane rows of 40 bytes), patpl (a plane
;;; of the pattern, 200 rows)
pat_init:
	move.l	d0,patblk
	move.l	d0,a0
	moveq	#0,d1				; the colour
.c:	lea	pattab,a1
	moveq	#15,d2				; the rows
.r:	move.w	(a1)+,d3
	moveq	#0,d4				; the plane
.p:	moveq	#0,d5
	btst	d4,d1
	beq.s	.z
	move.w	d3,d5
.z:	moveq	#19,d6
.w:	move.w	d5,(a0)+
	dbra	d6,.w
	addq.w	#1,d4
	cmp.w	#4,d4
	blo.s	.p
	dbra	d2,.r
	addq.w	#1,d1
	cmp.w	#16,d1
	blo.s	.c
	move.l	a0,patpl
	moveq	#0,d2
.y:	move.w	d2,d1
	and.w	#15,d1
	add.w	d1,d1
	lea	pattab,a1
	move.w	0(a1,d1.w),d3
	moveq	#19,d6
.yw:	move.w	d3,(a0)+
	dbra	d6,.yw
	addq.w	#1,d2
	cmp.w	#200,d2
	blo.s	.y
	rts

;;; the face's rows: ptab, 16 x the 4 planes' longs (the pattern word twice where the colour has the plane, else 0);
;;; d0 = the first row (0-15) -> a4 its 4 longs. (d3, a0-a2 kept)
pat_table:
	move.w	fcol,d1
	lea	pattab,a3
	lea	ptab,a4
	moveq	#15,d7
.r:	move.w	(a3)+,d2
	move.w	d2,d5
	swap	d5
	move.w	d2,d5				; the word twice
	moveq	#0,d6
.p:	moveq	#0,d2
	btst	d6,d1
	beq.s	.z
	move.l	d5,d2
.z:	move.l	d2,(a4)+
	addq.w	#1,d6
	cmp.w	#4,d6
	blo.s	.p
	dbra	d7,.r
	lsl.w	#4,d0
	lea	ptab,a4
	add.w	d0,a4
	rts

;;; a pattern span by the CPU: d0 = left x, d1 = right x, a2 = the row; the planes' words d4, d5, a5, a6 (longs: the
;;; word twice); the full words two at a time, a long a plane
pat_row:
	move.w	d0,d2
	lsr.w	#4,d2
	move.w	d1,d6
	lsr.w	#4,d6
	and.w	#15,d0
	add.w	d0,d0
	lea	emleft,a3
	move.w	0(a3,d0.w),d0
	and.w	#15,d1
	add.w	d1,d1
	lea	emright,a3
	move.w	0(a3,d1.w),d1
	move.l	a2,a3
	add.w	d2,a3
	add.w	d2,a3
	sub.w	d2,d6
	bne.s	.m
	and.w	d1,d0
	bra.s	pmask
.m:	bsr.s	pmask
	addq.w	#2,a3
	subq.w	#1,d6				; the full words
	beq.s	.l
	lsr.w	#1,d6
	bcc.s	.ev
	move.w	d4,(a3)				; (an odd one)
	move.w	d5,40(a3)
	move.w	a5,80(a3)
	move.w	a6,120(a3)
	addq.w	#2,a3
.ev:	subq.w	#1,d6
	bmi.s	.l
.f:	move.l	d4,(a3)
	move.l	d5,40(a3)
	move.l	a5,80(a3)
	move.l	a6,120(a3)
	addq.w	#4,a3
	dbra	d6,.f
.l:	move.w	d1,d0
;;; the word at a3 in each plane, the pattern under the mask d0: w ^= (w ^ p) & mask
pmask:	move.w	(a3),d7
	eor.w	d4,d7
	and.w	d0,d7
	eor.w	d7,(a3)
	move.w	40(a3),d7
	eor.w	d5,d7
	and.w	d0,d7
	eor.w	d7,40(a3)
	move.w	a5,d2
	move.w	80(a3),d7
	eor.w	d2,d7
	and.w	d0,d7
	eor.w	d7,80(a3)
	move.w	a6,d2
	move.w	120(a3),d7
	eor.w	d2,d7
	and.w	d0,d7
	eor.w	d7,120(a3)
	rts

;;; 9: the mask by the line mode and the area fill, then a blit a plane with the pattern plane as B
fill_pat_area:
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.l	#$ffffffff,BLTAFWM(a5)
.face:	bsr	face_corners			; (the CPU's, while the last face's blits run)
	lea	CUSTOM,a5
.bt:	btst	#6,DMACONR(a5)
	bne.s	.bt
	move.w	#$ffff,BLTBDAT(a5)		; the lines' texture: the last face's pattern blits left pattern data in it
	move.w	#40,BLTCMOD(a5)			; (the scratch plane's rows for the lines)
	move.w	#40,BLTDMOD(a5)
	lea	fvx,a2
	move.w	fnv,ecnt
	subq.w	#1,ecnt
.e:	movem.w	(a2),d0-d3
	move.l	a2,-(sp)
	moveq	#1,d4
	move.l	scratch,a0
	lea	ytab40,a1
	bsr	blt_edge
	move.l	(sp)+,a2
	addq.w	#4,a2
	subq.w	#1,ecnt
	bpl.s	.e
	bsr	xf_box
	move.l	xsrc,a0
	move.w	xgn,d1
	move.w	xrows,d3
	addq.w	#1,d3
	bsr	area_fill			; the face's mask
	move.l	xsrc,a4				; the pattern plane under the box: the scratch's layout
	sub.l	scratch,a4
	add.l	patpl,a4
	move.w	xgn,d1
	moveq	#20,d4
	sub.w	d1,d4
	add.w	d4,d4				; the scratch's (and the pattern's) modulo: 40 - words * 2
	move.w	#ROW/2,d5
	sub.w	d1,d5
	add.w	d5,d5				; the screen's: 160 - words * 2
	move.w	xrows,d3
	addq.w	#1,d3
	lsl.w	#6,d3
	or.w	d1,d3				; BLTSIZE
	move.w	fcol,d6
	move.l	xdst,a2
	lea	CUSTOM,a5
.bw1:	btst	#6,DMACONR(a5)
	bne.s	.bw1
	clr.w	BLTCON1(a5)
	move.w	d4,BLTAMOD(a5)
	move.w	d4,BLTBMOD(a5)
	move.w	d5,BLTCMOD(a5)
	move.w	d5,BLTDMOD(a5)
	moveq	#3,d7
.pl:	move.w	#$0b0a,d0			; A, C, D: ~A C ...
	lsr.w	#1,d6
	bcc.s	.op
	move.w	#$0fca,d0			; ... or A, B, C, D: AB + ~AC
.op:
.bw2:	btst	#6,DMACONR(a5)
	bne.s	.bw2
	move.w	d0,BLTCON0(a5)
	move.l	xsrc,BLTAPT(a5)
	move.l	a4,BLTBPT(a5)
	move.l	a2,BLTCPT(a5)
	move.l	a2,BLTDPT(a5)
	move.w	d3,BLTSIZE(a5)			; go
	lea	40(a2),a2
	dbra	d7,.pl
.bw3:	btst	#6,DMACONR(a5)
	bne.s	.bw3
	move.w	#$0100,BLTCON0(a5)		; the scratch box cleared: D only, zeros
	move.w	d4,BLTDMOD(a5)
	move.l	xsrc,BLTDPT(a5)
	move.w	d3,BLTSIZE(a5)			; (not waited for: the next face's corners meanwhile)
	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts
