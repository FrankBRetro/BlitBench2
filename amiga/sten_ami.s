;;; ---- stencil fills (the cube): each face a window onto its own image (6 images, 192 x 168, copied into chip
;;;      memory at stenchip, the screen's layout: a row the 4 planes' 24 bytes in turn, 96 bytes; fixed on the screen
;;;      at x %(SX)d, y %(SY)d). 4: the CPU (the face's spans, the image's words under the end masks); 5: the blitter, the
;;;      same spans (a blit a span: A the end masks, B the image's 4 plane rows, C = D the screen: D = AB + ~AC);
;;;      6: the blitter, the Amiga's own way - the face's mask by its line mode and area fill in the scratch plane,
;;;      then a blit a plane (A the mask, B the image, C = D the screen)
fill_sten_cpu:
	moveq	#0,d0
	bra.s	fill_sten
fill_sten_blt:
	moveq	#1,d0
fill_sten:
	move.w	d0,spblt
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
	tst.w	spblt
	beq.s	.face
	lea	CUSTOM,a6			; (a6: the custom chips, a5 the image)
.bw:	btst	#6,DMACONR(a6)
	bne.s	.bw
	move.w	#$07ca,BLTCON0(a6)		; B, C, D (A: BLTADAT): D = AB + ~AC
	clr.w	BLTCON1(a6)
	move.w	#$ffff,BLTADAT(a6)		; (A: the end masks only)
.face:	bsr	sten_face
	move.w	fymin,d2			; the span tables cleared for its rows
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
	lea	fvx,a2				; the edges into the span tables
	move.w	fnv,ecnt
	subq.w	#1,ecnt
.e:	movem.w	(a2),d0-d3
	bsr	span_edge
	addq.w	#4,a2
	subq.w	#1,ecnt
	bpl.s	.e
	move.w	fymin,d1			; the rows
	move.w	d1,d0
	sub.w	#%(SY)d,d0
	mulu	#%(SROW)d,d0
	add.l	simg,d0
	subq.l	#%(SX2)d,d0			; (so that word g of plane 0 is at g * 2, as on the screen)
	move.l	d0,a4				; the image's row
	move.w	fymax,d3
	sub.w	d1,d3
	add.w	d1,d1
	lea	ytab,a3
	move.l	drawscr,a2
	add.w	0(a3,d1.w),a2
	lea	spanl,a0
	add.w	d1,a0
	lea	spanr,a1
	add.w	d1,a1
	tst.w	spblt
	bne.s	.rb
.rc:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	stenrow_cpu
	lea	ROW(a2),a2
	lea	%(SROW)d(a4),a4
	dbra	d3,.rc
	bra.s	.nx
.rb:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	stenrow_blt
	lea	ROW(a2),a2
	lea	%(SROW)d(a4),a4
	dbra	d3,.rb
.nx:	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

;;; the face at fptr: its image (simg), its corners and rows (face_corners)
sten_face:
	move.l	fptr,a4
	moveq	#0,d0
	move.b	1(a4),d0			; the face
	mulu	#%(SIMG)d,d0
	add.l	stenchip,d0
	move.l	d0,simg
	bra	face_corners

;;; a span's ends: d0 = left x, d1 = right x -> d0 / d1 their masks, d2 the first word, d6 words - 1 (and the flags),
;;; a3 the screen's word (a2: the row), a5 the image's (a4: its row)
sten_ends:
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
	move.w	d2,d7
	add.w	d7,d7
	move.l	a2,a3
	add.w	d7,a3
	move.l	a4,a5
	add.w	d7,a5
	sub.w	d2,d6
	rts

;;; a span by the CPU: the image's words under the masks, a plane at a time (planes 40 apart on the screen, 24 in
;;; the image)
stenrow_cpu:
	bsr.s	sten_ends
	bne.s	.multi
	and.w	d1,d0
	bra.s	amasked
.multi:	bsr.s	amasked
	addq.w	#2,a3
	addq.w	#2,a5
	subq.w	#1,d6				; the full words
	beq.s	.last
	lsr.w	#1,d6
	bcc.s	.ev
	move.w	(a5),(a3)			; (an odd one)
	move.w	%(P1)d(a5),40(a3)
	move.w	%(P2)d(a5),80(a3)
	move.w	%(P3)d(a5),120(a3)
	addq.w	#2,a3
	addq.w	#2,a5
.ev:	subq.w	#1,d6
	bmi.s	.last
.full:	move.l	(a5),(a3)			; two words a plane a long (the STE: two planes a long)
	move.l	%(P1)d(a5),40(a3)
	move.l	%(P2)d(a5),80(a3)
	move.l	%(P3)d(a5),120(a3)
	addq.w	#4,a3
	addq.w	#4,a5
	dbra	d6,.full
.last:	move.w	d1,d0
;;; a word's 4 planes from the image where the mask d0 is set: w ^= (w ^ image) & mask
amasked:
	move.w	(a5),d7
	move.w	(a3),d4
	eor.w	d4,d7
	and.w	d0,d7
	eor.w	d7,(a3)
	move.w	24(a5),d7
	move.w	40(a3),d4
	eor.w	d4,d7
	and.w	d0,d7
	eor.w	d7,40(a3)
	move.w	48(a5),d7
	move.w	80(a3),d4
	eor.w	d4,d7
	and.w	d0,d7
	eor.w	d7,80(a3)
	move.w	72(a5),d7
	move.w	120(a3),d4
	eor.w	d4,d7
	and.w	d0,d7
	eor.w	d7,120(a3)
	rts

;;; a span by the blitter: one blit, the 4 plane rows (height 4): A = $ffff under the end masks, B = the image's rows
;;; (24 bytes apart), C = D = the screen's (40 apart)
stenrow_blt:
	bsr	sten_ends
	addq.w	#1,d6				; words
	moveq	#20,d7
	sub.w	d6,d7
	add.w	d7,d7				; the screen's modulo: 40 - words * 2
	moveq	#12,d2
	sub.w	d6,d2
	add.w	d2,d2				; the image's: 24 - words * 2
	or.w	#4<<6,d6			; BLTSIZE: 4 rows (the planes)
.bw:	btst	#6,DMACONR(a6)
	bne.s	.bw
	move.w	d0,BLTAFWM(a6)			; (one word: both masks)
	move.w	d1,BLTALWM(a6)
	move.w	d2,BLTBMOD(a6)
	move.w	d7,BLTCMOD(a6)
	move.w	d7,BLTDMOD(a6)
	move.l	a5,BLTBPT(a6)
	move.l	a3,BLTCPT(a6)
	move.l	a3,BLTDPT(a6)
	move.w	d6,BLTSIZE(a6)			; go
	rts

;;; 6: the Amiga's own: the face's mask in the scratch plane (its edges by the line mode, the area fill), then a
;;; blit a plane: A the mask, B the image's plane, C = D the screen's: D = AB + ~AC; the scratch box cleared
fill_sten_area:
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.l	#$ffffffff,BLTAFWM(a5)
.face:	bsr	sten_face			; (the CPU's, while the last face's blits run)
	lea	CUSTOM,a5
.bt:	btst	#6,DMACONR(a5)
	bne.s	.bt
	move.w	#$ffff,BLTBDAT(a5)		; the lines' texture: the last face's image blits left image data in it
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
	move.w	fymin,d0			; the image's first word under the box
	sub.w	#%(SY)d,d0
	mulu	#%(SROW)d,d0
	add.l	simg,d0
	move.w	fxmin,d1
	lsr.w	#4,d1
	sub.w	#%(SX16)d,d1
	add.w	d1,d1
	add.w	d1,d0
	move.l	d0,a4
	move.w	xgn,d1
	moveq	#20,d4
	sub.w	d1,d4
	add.w	d4,d4				; the scratch's modulo: 40 - words * 2
	move.w	#ROW/2,d5
	sub.w	d1,d5
	add.w	d5,d5				; the screen's: 160 - words * 2
	moveq	#%(SROW)d/2,d6
	sub.w	d1,d6
	add.w	d6,d6				; the image's: 96 - words * 2
	move.w	xrows,d3
	addq.w	#1,d3
	lsl.w	#6,d3
	or.w	d1,d3				; BLTSIZE
	move.l	xdst,a2
	lea	CUSTOM,a5
.bw1:	btst	#6,DMACONR(a5)
	bne.s	.bw1
	move.w	#$0fca,BLTCON0(a5)		; A, B, C, D: D = AB + ~AC
	clr.w	BLTCON1(a5)
	move.w	d4,BLTAMOD(a5)
	move.w	d6,BLTBMOD(a5)
	move.w	d5,BLTCMOD(a5)
	move.w	d5,BLTDMOD(a5)
	moveq	#3,d7
.pl:
.bw2:	btst	#6,DMACONR(a5)
	bne.s	.bw2
	move.l	xsrc,BLTAPT(a5)
	move.l	a4,BLTBPT(a5)
	move.l	a2,BLTCPT(a5)
	move.l	a2,BLTDPT(a5)
	move.w	d3,BLTSIZE(a5)			; go
	lea	40(a2),a2
	lea	%(P1)d(a4),a4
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

