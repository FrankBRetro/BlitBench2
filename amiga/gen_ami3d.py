"""BlitBench 2 stage 2: the cube, the torus and the road on the Amiga - the ST's precalculated frames (gen_cube,
gen_torus, gen_road: the same corners, faces, colours and drawing order), drawn each frame into the Amiga's
interleaved planes (a row: plane 0's 40 bytes, then 1, 2, 3) with the four fills:
  0 span, CPU       - the ST's: each face's edges stepped into left / right tables, a row at a time
  1 span, blitter   - the same spans, a blit each: A = the end masks, B = the colour (a 4-row block, $ffff where the
                      colour has the plane), C = D = the screen: D = AB + ~AC; the 4 planes in one blit (height 4)
  2 XOR, CPU        - the ST's: an edge pixel a column, then each row XORed into the next
  3 area, blitter   - the Amiga's own: the edges by the blitter's line mode (one dot a row, XOR), then its area fill
                      mode (descending, inclusive) over the box - one blit for all 4 planes
The cube's edges are outlined after the fill by the line method (CPU or blitter). The torus and road fill a face at
a time (the faces overlap: far first): the XOR fills go through a 1-plane scratch plane, then into the 4 planes under
the face's colour. (C) 2026 Francis C Bullen"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gen_cube, gen_torus, gen_road, stencil_art as SA

def _between(text, start, end):
    i = text.index(start); j = text.index(end, i + len(start))
    return text[i:j]

def plane_ops(c, op_set, op_clr, where):
    """the 4 planes of the group at `where` (an a3 offset form): op_set where colour c has the plane, op_clr where not"""
    out = []
    for p in range(4):
        o = ('%d%s' % (p * 40, where)) if p else where
        out.append('\t' + (op_set if c >> p & 1 else op_clr) + ',' + o)
    return out

def span_routines():
    """sr_<c>: a span in colour c (d0 = left x, d1 = right x, a2 = the row; d4 = -1, d5 = 0 kept; the full words
    two at a time, a long a plane, as the STE writes two planes a long);
    mk_<c>: the group at a3 under the mask d0 in colour c"""
    out = []
    for c in range(16):
        def masked():
            r = []
            if any(not (c >> p & 1) for p in range(4)): r += ['\tmove.w\td0,d7', '\tnot.w\td7']
            r += plane_ops(c, 'or.w\td0', 'and.w\td7', '(a3)')
            return r
        out += ['mk_%d:' % c] + masked() + ['\trts']
        out += ['sr_%d:' % c,
                '\tmove.w\td0,d2', '\tlsr.w\t#4,d2', '\tmove.w\td1,d6', '\tlsr.w\t#4,d6',
                '\tand.w\t#15,d0', '\tadd.w\td0,d0', '\tlea\temleft,a3', '\tmove.w\t0(a3,d0.w),d0',
                '\tand.w\t#15,d1', '\tadd.w\td1,d1', '\tlea\temright,a3', '\tmove.w\t0(a3,d1.w),d1',
                '\tmove.l\ta2,a3', '\tadd.w\td2,a3', '\tadd.w\td2,a3',
                '\tsub.w\td2,d6', '\tbne.s\t.m', '\tand.w\td1,d0'] + masked() + ['\trts',
                '.m:'] + masked() + ['\taddq.w\t#2,a3', '\tsubq.w\t#1,d6', '\tbeq.s\t.l',   # d6: the full words
                '\tlsr.w\t#1,d6', '\tbcc.s\t.ev'] + plane_ops(c, 'move.w\td4', 'move.w\td5', '(a3)') + [   # (an odd one)
                '\taddq.w\t#2,a3', '.ev:\tsubq.w\t#1,d6', '\tbmi.s\t.l',
                '.f:'] + plane_ops(c, 'move.l\td4', 'move.l\td5', '(a3)') + ['\taddq.w\t#4,a3', '\tdbra\td6,.f',   # 2 words a plane a long
                '.l:\tmove.w\td1,d0'] + masked() + ['\trts']
    return '\n'.join(out)

def xor_routines():
    """xr_<m>: the CPU's XOR edge (the ST's xr_m) for the planes m, in the interleaved rows"""
    out = []
    for m in range(1, 16):
        out.append('xr_%d:' % m)
        out.append('.l:\tmove.l\td0,d7\n\tswap\td7\n\tadd.w\td7,d7\n\tmove.w\t0(a4,d7.w),d7\t\t; the row')
        for p in range(4):
            if m >> p & 1: out.append('\teor.w\td5,%d(a3,d7.w)\t\t; plane %d' % (40 * p, p))
        out.append('\tadd.l\td2,d0\n\tror.w\t#1,d5\n\tbcc.s\t.n\n\taddq.w\t#2,a3\n.n:\tdbra\td4,.l\n\trts')
    return '\n'.join(out)

def asm():
    cube = gen_cube.cube_asm(); torus = gen_torus.torus_asm()
    face_corners = _between(cube, ';;; the face at fptr', ';;; an edge (d0, d1)')
    span_edge = _between(cube, ';;; an edge (d0, d1)', ';;; a span by the CPU')
    xor_edges = _between(cube, 'xor_edges:', ';;; d0-d3 = xa, ya, xb, yb, d6')
    xor_edge = _between(cube, ';;; d0-d3 = xa, ya, xb, yb, d6', 'xr_1:')
    assert 'lsl.w\t#3,d5\n\tadd.w\td5,a3' in xor_edge
    xor_edge = xor_edge.replace('lsl.w\t#3,d5\n\tadd.w\td5,a3', 'add.w\td5,d5\n\tadd.w\td5,a3')   # (a group: 2 bytes)
    xs_edge = _between(torus, ';;; d0-d3 = xa, ya, xb, yb: a pixel toggled', ';;; ---- the torus')
    return r''';;; ======== the 3D views (gen_ami3d.py)
;;; ---- the cube: the frame's corners, faces and edges (cubedat, 128 bytes a frame: the ST's)
cube_frame:
	move.w	cubef,d0
	addq.w	#1,cubef
	and.w	#255,cubef
	tst.w	live
	beq.s	.pc
	tst.w	lready				; (worked out already: frame did it while the last blits ran)
	bne.s	.lrd
	move.l	d7,-(sp)			; live: the 68000 works the frame out (gen_live.py) into lrec
	move.w	d0,d7
	bsr	live_cube
	move.l	(sp)+,d7
.lrd:	clr.w	lready
	lea	lrec,a5
	bra.s	.lv
.pc:	move.w	d0,d1				; (the shaded fills: the frame's corner levels)
	lsl.w	#3,d1
	lea	cubelev,a0
	tst.w	big
	beq.s	.l0
	lea	bcubelev,a0
.l0:	add.w	d1,a0
	move.l	a0,objl
	move.w	#1,shadd
	lsl.w	#7,d0
	lea	cubedat,a5
	tst.w	big
	beq.s	.sm
	lea	bcubedat,a5			; (the big cube: as big as the screen's height allows)
.sm:	add.w	d0,a5
.lv:	move.l	a5,cube
	move.l	a5,objv
	move.w	40(a5),objn
	pea	42(a5)
	move.l	(sp)+,objf
	bsr	box_clear			; this screen's previous cube
	move.l	cube,a5
	lea	32(a5),a0
	bsr	box_keep
	bsr	do_fill
	bra	cube_edges

;;; the fill: span / XOR, CPU / blitter (filltab: the cube's, tfilltab: a face at a time)
do_fill:
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	filltab,a0
	cmp.w	#1,scene
	beq.s	.c
	lea	tfilltab,a0
.c:	move.l	0(a0,d0.w),a0
	jsr	(a0)
	tst.w	fblt
	beq.s	.x
	bra	blt_fix				; (the blitter's line registers back)
.x:	rts

;;; the box at a0 (groups x0, x1, rows y0, y1) kept for this screen's next clear
box_keep:
	move.w	buf,d1
	lsl.w	#3,d1
	lea	cbbox,a1
	add.w	d1,a1
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	move.w	buf,d1
	add.w	d1,d1
	lea	cbval,a1
	move.w	#1,0(a1,d1.w)
	rts

;;; this screen's last box cleared: the CPU (longs, a plane row at a time), or (blitter fills) one blit for the
;;; 4 planes (D only, minterm 0)
box_clear:
	move.w	buf,d1
	add.w	d1,d1
	lea	cbval,a0
	tst.w	0(a0,d1.w)
	beq	.none
	add.w	d1,d1
	add.w	d1,d1
	lea	cbbox,a0
	add.w	d1,a0
	movem.w	(a0),d0-d3			; groups x0, x1, rows y0, y1
	sub.w	d0,d1
	addq.w	#1,d1				; words a plane row
	sub.w	d2,d3
	addq.w	#1,d3
	add.w	d3,d3
	add.w	d3,d3				; plane rows
	add.w	d2,d2
	lea	ytab,a1
	move.l	drawscr,a0
	add.w	0(a1,d2.w),a0
	add.w	d0,a0
	add.w	d0,a0				; the first word
	move.w	fill,d0				; (the one-plane shaded fills, 14-19: plane 0 only)
	sub.w	#14,d0
	cmp.w	#6,d0
	blo	.one
	tst.w	fblt
	bne.s	.blt
	subq.w	#1,d3
	move.w	d1,d4
	lsr.w	#1,d4				; longs
	and.w	#1,d1				; and a word?
	moveq	#0,d7
	subq.w	#1,d4
.r:	move.l	a0,a1
	move.w	d4,d0
	bmi.s	.o
.c:	move.l	d7,(a1)+
	dbra	d0,.c
.o:	tst.w	d1
	beq.s	.nx
	move.w	d7,(a1)
.nx:	lea	40(a0),a0
	dbra	d3,.r
.none:	rts
.blt:	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#$0100,BLTCON0(a5)		; D only: zeros
	clr.w	BLTCON1(a5)
	moveq	#20,d0
	sub.w	d1,d0
	add.w	d0,d0
	move.w	d0,BLTDMOD(a5)			; 40 - words * 2
	move.l	a0,BLTDPT(a5)
	lsl.w	#6,d3
	or.w	d1,d3
	move.w	d3,BLTSIZE(a5)			; go
	rts
.one:	lsr.w	#2,d3				; (the rows)
	tst.w	fblt
	bne.s	.ob
	subq.w	#1,d3
	moveq	#0,d7
.or:	move.l	a0,a1
	move.w	d1,d0
	subq.w	#1,d0
.oc:	move.w	d7,(a1)+
	dbra	d0,.oc
	lea	ROW(a0),a0
	dbra	d3,.or
	rts
.ob:	lea	CUSTOM,a5
.ow:	btst	#6,DMACONR(a5)
	bne.s	.ow
	move.w	#$0100,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	move.w	#ROW,d0
	sub.w	d1,d0
	sub.w	d1,d0
	move.w	d0,BLTDMOD(a5)			; a row - the words
	move.l	a0,BLTDPT(a5)
	lsl.w	#6,d3
	or.w	d1,d3
	move.w	d3,BLTSIZE(a5)
	rts

;;; ---- span fills: each face's edges stepped into a left / right table, then a row at a time
fill_span_cpu:
	moveq	#0,d0
	bra.s	fill_spn
fill_span_blt:
	moveq	#1,d0
fill_spn:
	clr.w	sppat
	bra.s	fill_span
;;; the pattern fills (the STE's): the same spans, the face's colour through the 16 x 16 pattern fixed to the screen
;;; (colour 0 where it is clear). The CPU: each row's 4 plane words (as longs) from the face's table; the blitter: a
;;; blit a span as the colour's, B the row's block of the pattern (patblk: colour x row, 4 plane rows of 40 bytes)
fill_pat_cpu:
	moveq	#0,d0
	bra.s	fill_pt
fill_pat_blt:
	moveq	#1,d0
fill_pt:
	move.w	#1,sppat
fill_span:
	move.w	d0,spblt
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
.face:	bsr	face_corners
	move.w	fymin,d2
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
	lea	fvx,a2				; the edges
	move.w	fnv,ecnt
	subq.w	#1,ecnt
.e:	movem.w	(a2),d0-d3
	bsr	span_edge
	addq.w	#4,a2
	subq.w	#1,ecnt
	bpl.s	.e
	move.w	fymin,d1			; the rows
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
	tst.w	sppat
	bne	.pat
	tst.w	spblt
	bne.s	.blt
	move.w	fcol,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	sr_kinds,a3
	move.l	0(a3,d0.w),a6			; the colour's span routine
	moveq	#-1,d4
	moveq	#0,d5
.rc:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	jsr	(a6)
	lea	ROW(a2),a2
	dbra	d3,.rc
	bra	.nx
.blt:	bsr	span_blt_colour
	move.l	spcol,a4
.rb:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	spanrow_blt
	lea	ROW(a2),a2
	dbra	d3,.rb
	bra	.nx
.pat:	move.w	fymin,d0			; the face's first row in the pattern
	and.w	#15,d0
	tst.w	spblt
	bne.s	.pb
	bsr	pat_table			; a4: the row's 4 longs
.pc:	movem.l	(a4)+,d4-d5/a5-a6
	cmp.l	#ptab+256,a4
	blo.s	.p1
	lea	ptab,a4
.p1:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	pat_row
	lea	ROW(a2),a2
	dbra	d3,.pc
	bra	.nx
.pb:	mulu	#160,d0
	move.w	fcol,d1
	mulu	#2560,d1
	add.l	patblk,d1
	move.l	d1,a6				; the colour's 16 rows
	lea	2560(a6),a5
	move.l	a5,patend
	add.l	d0,d1
	move.l	d1,a4
	bsr	span_blt_colour			; (the colour's set-up: B from a4)
.pr:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	spanrow_blt
	lea	160(a4),a4
	cmp.l	patend,a4
	blo.s	.p2
	move.l	a6,a4
.p2:	lea	ROW(a2),a2
	dbra	d3,.pr
.nx:	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

''' + face_corners + span_edge + r''';;; the blitter for a face's colour: A = $ffff (the end masks cut it), B = the colour's block (4 rows, a plane
;;; each), C = D = the screen; D = AB + ~AC (minterm $CA), all 4 planes in one blit (a span: 4 rows of 40)
span_blt_colour:
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#$07ca,BLTCON0(a5)		; B, C, D (A: BLTADAT)
	clr.w	BLTCON1(a5)
	move.w	#$ffff,BLTADAT(a5)
	move.w	fcol,d0
	mulu	#160,d0
	add.l	colblk,d0
	move.l	d0,spcol
	rts

;;; a span by the blitter: d0 = left x, d1 = right x, a2 = the row; one blit, the 4 plane rows (height 4)
spanrow_blt:
	move.w	d0,d2
	lsr.w	#4,d2				; the first group
	move.w	d1,d6
	lsr.w	#4,d6				; the last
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
	add.w	d2,a3				; the first word
	sub.w	d2,d6
	addq.w	#1,d6				; words
	moveq	#20,d7
	sub.w	d6,d7
	add.w	d7,d7				; the moduli: 40 - words * 2
	or.w	#4<<6,d6			; BLTSIZE: 4 rows (the planes)
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	d0,BLTAFWM(a5)			; (one word: both masks)
	move.w	d1,BLTALWM(a5)
	move.l	a4,BLTBPT(a5)
	move.w	d7,BLTCMOD(a5)
	move.w	d7,BLTBMOD(a5)
	move.w	d7,BLTDMOD(a5)
	move.l	a3,BLTCPT(a5)
	move.l	a3,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)			; go
	rts

;;; ---- the cube's XOR fills. The CPU: the ST's (an edge pixel a column in the planes of its faces' colours XOR,
;;;      then down the box each row XORed with the one above)
fill_xor_cpu:
	bsr	xor_edges
	move.l	cube,a5
	movem.w	32(a5),d0-d3			; groups x0, x1, rows y0, y1
	sub.w	d0,d1
	addq.w	#1,d1				; words a plane row
	sub.w	d2,d3				; the rows below y0
	beq.s	.done
	add.w	d3,d3
	add.w	d3,d3
	subq.w	#1,d3				; plane rows - 1
	addq.w	#1,d2
	add.w	d2,d2
	lea	ytab,a0
	move.l	drawscr,a1
	add.w	0(a0,d2.w),a1
	add.w	d0,a1
	add.w	d0,a1
	move.w	d1,d4
	lsr.w	#1,d4				; longs
	and.w	#1,d1
	subq.w	#1,d4
.r:	move.l	a1,a0
	move.w	d4,d5
	bmi.s	.o
.c:	move.l	-ROW(a0),d0
	eor.l	d0,(a0)+
	dbra	d5,.c
.o:	tst.w	d1
	beq.s	.nx
	move.w	-ROW(a0),d0
	eor.w	d0,(a0)
.nx:	lea	40(a1),a1
	dbra	d3,.r
.done:	rts

;;; the blitter: the Amiga's own - the edges by the line mode (one dot a row, XOR, in the planes of their faces'
;;; colours XOR), then the area fill over the box, the 4 planes in one blit
fill_area:
	lea	CUSTOM,a5
.b0:	btst	#6,DMACONR(a5)
	bne.s	.b0
	move.w	#ROW,BLTCMOD(a5)		; (the screen's rows: the box clear may have changed them)
	move.w	#ROW,BLTDMOD(a5)
	move.l	#$ffffffff,BLTAFWM(a5)
	move.w	#$ffff,BLTBDAT(a5)
	move.l	cube,a5
	move.w	60(a5),ecnt
	beq	.fill
	lea	62(a5),a4
	move.l	a4,eptr
.e:	move.l	eptr,a4
	move.l	cube,a5
	moveq	#0,d4
	move.b	2(a4),d4			; the planes
	beq.s	.nx
	moveq	#0,d0
	move.b	(a4),d0
	lsl.w	#2,d0
	moveq	#0,d2
	move.b	1(a4),d2
	lsl.w	#2,d2
	movem.w	0(a5,d0.w),d0-d1
	movem.w	0(a5,d2.w),d2-d3
	move.l	drawscr,a0
	lea	ytab,a1
	bsr	blt_edge
.nx:	addq.l	#4,eptr
	subq.w	#1,ecnt
	bne.s	.e
.fill:	move.l	cube,a5
	movem.w	32(a5),d0-d3			; groups x0, x1, rows y0, y1
	sub.w	d0,d1
	addq.w	#1,d1				; words
	move.w	d2,d4
	add.w	d4,d4
	lea	ytab,a1
	move.l	drawscr,a0
	add.w	0(a1,d4.w),a0
	add.w	d0,a0
	add.w	d0,a0				; the box's first word
	sub.w	d2,d3
	addq.w	#1,d3
	add.w	d3,d3
	add.w	d3,d3				; plane rows (of 40 bytes)
	bra	area_fill

;;; a0 = the first word of a box of d3 rows of 40 bytes, d1 words wide: filled by the blitter's area fill
;;; (inclusive), so from its last word back (descending)
area_fill:
	move.w	d3,d0
	subq.w	#1,d0
	mulu	#40,d0
	add.l	d0,a0
	move.w	d1,d0
	subq.w	#1,d0
	add.w	d0,d0
	add.w	d0,a0				; the last word
	moveq	#20,d0
	sub.w	d1,d0
	add.w	d0,d0				; 40 - words * 2
	lsl.w	#6,d3
	or.w	d1,d3
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#$09f0,BLTCON0(a5)		; A, D: D = A
	move.w	#$000a,BLTCON1(a5)		; IFE (inclusive fill), DESC
	move.l	#$ffffffff,BLTAFWM(a5)
	move.w	d0,BLTAMOD(a5)
	move.w	d0,BLTDMOD(a5)
	move.l	a0,BLTAPT(a5)
	move.l	a0,BLTDPT(a5)
	move.w	d3,BLTSIZE(a5)			; go
	rts

;;; an edge for the area fill: d0-d3 = xa, ya, xb, yb, d4 = the planes (bit 0: the first), a0 = the bitmap, a1 its
;;; row table (rows of 160: the screen's planes 40 apart; rows of 40: the scratch plane). From the top end, one dot
;;; a row (SING), XOR. The line's first pixel is left out - the blitter writes it through BLTDPT, here a spare word
;;; (every later pixel goes where C read) - so each edge covers its rows below the top to the bottom and where two
;;; edges meet the row gets one dot or none, as the fill needs. No CPU work on the bitmap: it never waits to touch it
blt_edge:
	cmp.w	d1,d3
	beq	.none				; (a horizontal edge: no rows)
	bgt.s	.o
	exg	d0,d2
	exg	d1,d3
.o:	bsr	blt_prep
	or.w	#2,d7				; SING
	or.w	#$4a,d0				; D = A XOR C
	move.l	spare,d1			; (the first pixel's word)
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	a4,BLTAMOD(a5)
	move.w	a2,BLTBMOD(a5)
	moveq	#3,d5
.p:	lsr.w	#1,d4
	bcc.s	.n
.bw2:	btst	#6,DMACONR(a5)
	bne.s	.bw2
	move.w	d0,BLTCON0(a5)			; (each plane: the blitter leaves BLTCON0's ASH and BLTCON1's SIGN
	move.w	d7,BLTCON1(a5)			;  where the last line ended)
	move.w	a3,BLTAPTL(a5)
	move.w	#$8000,BLTADAT(a5)
	move.l	a0,BLTCPT(a5)
	move.l	d1,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)			; go
.n:	tst.w	d4
	beq.s	.none
	lea	40(a0),a0
	dbra	d5,.p
.none:	rts

''' + xor_edges + xor_edge + xor_routines() + r'''

;;; ---- the outlines: the visible edges in their faces' colour, by the line method
cube_edges:
	cmp.w	#14,fill			; (the shaded fills: no outline)
	bhs.s	.done
	move.l	cube,a5
	move.w	60(a5),d7
	beq.s	.done
	subq.w	#1,d7
	lea	62(a5),a4
.e:	moveq	#0,d0
	move.b	(a4),d0
	lsl.w	#2,d0
	moveq	#0,d2
	move.b	1(a4),d2
	lsl.w	#2,d2
	movem.w	0(a5,d0.w),d0-d1
	movem.w	0(a5,d2.w),d2-d3
	moveq	#0,d4
	move.b	3(a4),d4			; the edge's colour: its (lighter) face's
	move.w	fill,d5
	subq.w	#4,d5
	cmp.w	#3,d5
	bhs.s	.c
	moveq	#1,d4				; (the stencils: white)
.c:	movem.l	d7/a4-a5,-(sp)
	bsr	line
	movem.l	(sp)+,d7/a4-a5
	addq.w	#4,a4
	dbra	d7,.e
.done:	rts

;;; ---- the torus: the frame's corners and faces (torusdat, the ST's), far first
torus_frame:
	move.w	torf,d0
	addq.w	#1,torf
	and.w	#%(TNM)d,torf
	tst.w	live
	beq.s	.pc
	tst.w	lready				; (worked out already: frame did it while the last blits ran)
	bne.s	.lrd
	move.l	d7,-(sp)			; live: the 68000 works the frame out (gen_live.py) into lrec
	move.w	d0,d7
	bsr	live_torus
	move.l	(sp)+,d7
.lrd:	clr.w	lready
	lea	lrec,a5
	bra.s	.lv
.pc:	move.w	d0,d1				; (the shaded fills: the frame's corner levels)
	mulu	#96,d1
	lea	toruslev,a0
	tst.w	big
	beq.s	.l0
	lea	btoruslev,a0
.l0:	add.l	d1,a0
	move.l	a0,objl
	clr.w	shadd
	mulu	#%(TREC)d,d0
	lea	torusdat,a5
	tst.w	big
	beq.s	.sm
	lea	btorusdat,a5			; (the big torus: near the screen's width)
.sm:	add.l	d0,a5
.lv:	move.l	a5,objv
	move.w	%(TOFFN)d(a5),objn
	pea	%(TOFFF)d(a5)
	move.l	(sp)+,objf
	bsr	box_clear
	move.l	objv,a5
	lea	%(TOFFBOX)d(a5),a0
	bsr	box_keep
	bra	do_fill

;;; ---- XOR fills a face at a time, through the scratch plane (40 bytes a row). The CPU: the ST's (an edge pixel a
;;;      column, the box filled down, written into the 4 planes under the colour, the scratch cleared as it goes)
fill_xorf_cpu:
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
.face:	bsr	face_corners
	lea	fvx,a2
	move.w	fnv,ecnt
	subq.w	#1,ecnt
.e:	movem.w	(a2),d0-d3
	bsr	xs_edge
	addq.w	#4,a2
	subq.w	#1,ecnt
	bpl.s	.e
	bsr	xf_box
	move.w	xgn,d1
	subq.w	#1,d1				; words - 1
	move.w	xrows,d3
	beq.s	.put
	subq.w	#1,d3
	move.l	xsrc,a1
	lea	40(a1),a1
.r:	move.l	a1,a0
	move.w	d1,d2
.c:	move.w	-40(a0),d0
	eor.w	d0,(a0)+
	dbra	d2,.c
	lea	40(a1),a1
	dbra	d3,.r
.put:	move.w	fcol,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	mk_kinds,a0
	move.l	0(a0,d0.w),a6			; the colour's masked group
	move.l	xsrc,a1
	move.l	xdst,a2
	move.w	xrows,d3
.pr:	move.l	a1,a4
	move.l	a2,a3
	move.w	d1,d2
.pc:	move.w	(a4),d0
	beq.s	.sk
	clr.w	(a4)
	jsr	(a6)
.sk:	addq.w	#2,a4
	addq.w	#2,a3
	dbra	d2,.pc
	lea	40(a1),a1
	lea	ROW(a2),a2
	dbra	d3,.pr
	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

;;; the face's box: xgn words, xrows rows - 1, xsrc its first word in the scratch plane, xdst on the screen
xf_box:
	move.w	fxmin,d0
	lsr.w	#4,d0
	move.w	fxmax,d1
	lsr.w	#4,d1
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,xgn
	move.w	fymax,d2
	sub.w	fymin,d2
	move.w	d2,xrows
	move.w	fymin,d3
	add.w	d3,d3
	lea	ytab40,a0
	move.l	scratch,a1
	add.w	0(a0,d3.w),a1
	add.w	d0,a1
	add.w	d0,a1
	move.l	a1,xsrc
	lea	ytab,a0
	move.l	drawscr,a1
	add.w	0(a0,d3.w),a1
	add.w	d0,a1
	add.w	d0,a1
	move.l	a1,xdst
	rts

;;; the blitter: the Amiga's own - the face's edges by the line mode into the scratch plane, its box area filled,
;;; then a blit a plane: the scratch as A, set (D = A + C) where the colour has the plane, cleared (D = ~A C) where
;;; not; the scratch box cleared
fill_xorf_blt:
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
	lea	CUSTOM,a5
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.l	#$ffffffff,BLTAFWM(a5)
	move.w	#$ffff,BLTBDAT(a5)
.face:	bsr	face_corners			; (the CPU's, while the last face's blits run)
	lea	CUSTOM,a5
.bwf:	btst	#6,DMACONR(a5)
	bne.s	.bwf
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
	bsr	area_fill			; the face in the scratch plane
	move.w	xgn,d1
	moveq	#20,d4
	sub.w	d1,d4
	add.w	d4,d4				; the scratch's modulo: 40 - words * 2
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
	move.w	d5,BLTCMOD(a5)
	move.w	d5,BLTDMOD(a5)
	moveq	#3,d7
.pl:	move.w	#$0b0a,d0			; A, C, D: ~A C ...
	lsr.w	#1,d6
	bcc.s	.op
	move.w	#$0bfa,d0			; ... or A + C
.op:
.bw2:	btst	#6,DMACONR(a5)
	bne.s	.bw2
	move.w	d0,BLTCON0(a5)
	move.l	xsrc,BLTAPT(a5)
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

''' % dict(TNM=gen_torus.NFR - 1, TREC=gen_torus.REC, TOFFN=gen_torus.OFF_N, TOFFF=gen_torus.OFF_F,
           TOFFBOX=gen_torus.OFF_BOX) + xs_edge.replace('lea\tscratch,a3', 'move.l\tscratch,a3') + road_asm() + '\n' + span_routines() + '\n' + sten_asm() + '\n' + pat_asm() + '\n' + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fill_ami.s')).read() + '\n' + img_asm()

def img_asm():
    import gen_img as GI
    return (r''';;; ---- flip, zoom, rotate (../gen_img.py): the image of the frame (the chip copy of the stencils' images; a row
;;;      the 4 planes' 24 bytes in turn), the CPU's (the same code as the STE's, this layout)
img_frame:
	move.w	imgf,d0
	addq.w	#1,imgf
	cmp.w	#%d,imgf
	blo.s	.w
	clr.w	imgf
.w:	move.w	d0,imgcur
	clr.w	objn
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	imgtab,a0
	move.l	0(a0,d0.w),a0
	jmp	(a0)
img_src:
	move.w	imgcur,d0
	mulu	#%d,d0
	move.l	stenchip,a0
	add.l	d0,a0
	rts
''' % (GI.NFR, SA.W // 2 * SA.H)) + GI.cpu_asm('', 2, 24, 2, 40, '\tbsr\timg_src') + r'''
;;; rotate by the blitter: the Hardware Reference Manual's RotateBits - line mode, a vertical line of 16 pixels down
;;; 16 destination rows, its texture (BLTBDAT) a source word: each pixel the word's next bit (BSH 15), set or cleared in
;;; the column ASH (D = AB + ~AC). A source word a blit: its 16 pixels into 16 destination words at once; the line's
;;; C / D pointers go on down, so the 8 blocks of a block row follow one another (a row of the 8 x 8 blocks of 16 x 16)
zoom_blt:
	lea	zoomtab,a3
	bra.s	blt_tab
shrink_blt:
	lea	shrinktab,a3
;;; a3: the table of column blits - each: BLTCON0, BLTCON1, the A masks, BLTCDAT, the A / B modulo, the D modulo,
;;; BLTSIZE, then A, B, D (base: 0 the image, 1 the screen, 2 the scratch plane; offset)
blt_tab:
	bsr	img_src
	lea	bltbase,a4
	move.l	a0,(a4)
	move.l	drawscr,4(a4)
	move.l	scratch,8(a4)
	lea	CUSTOM,a5
	move.w	(a3)+,d7
	subq.w	#1,d7
.e:	movem.w	(a3)+,d0-d6			; BLTCON0, BLTCON1, the masks, BLTCDAT, the modulos, BLTSIZE
	move.w	(a3)+,d0			; (the bases: d0 used again below - BLTCON0 back from the entry)
	lsl.w	#2,d0
	move.l	0(a4,d0.w),a0
	add.l	(a3)+,a0
	move.w	(a3)+,d0
	lsl.w	#2,d0
	move.l	0(a4,d0.w),a1
	add.l	(a3)+,a1
	move.w	(a3)+,d0
	lsl.w	#2,d0
	move.l	0(a4,d0.w),a2
	add.l	(a3)+,a2
	move.w	-32(a3),d0			; BLTCON0 (the entry: 32 bytes)
.w:	btst	#6,DMACONR(a5)
	bne.s	.w
	move.w	d0,BLTCON0(a5)
	move.w	d1,BLTCON1(a5)
	move.w	d2,BLTAFWM(a5)
	move.w	d2,BLTALWM(a5)
	move.w	d3,BLTCDAT(a5)
	move.w	d4,BLTAMOD(a5)
	move.w	d4,BLTBMOD(a5)
	move.w	d5,BLTDMOD(a5)
	move.l	a0,BLTAPT(a5)
	move.l	a1,BLTBPT(a5)
	move.l	a2,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)			; go
	dbra	d7,.e
	bra	blt_fix
''' + GI.light_map_asm('shademap', False) + r'''
rot_blt:
	bsr	img_src
	add.l	#%(RSRC)d,a0			; the part's first word (plane 0)
	move.l	drawscr,a1
	add.l	#%(RDST)d,a1			; the destination's row 0, last group (plane 0)
	lea	CUSTOM,a5
	lea	BLTBDAT(a5),a3
	lea	BLTSIZE(a5),a4
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#-60,BLTAMOD(a5)		; line mode: 4Y - 4X (Y 0, X 15)
	clr.w	BLTBMOD(a5)			; 4Y
	move.w	#ROW,BLTCMOD(a5)		; the bitmap's width
	move.w	#ROW,BLTDMOD(a5)
	move.w	#$f049,BLTCON1(a5)		; BSH 15, SIGN, LINE
	move.w	#$8000,BLTADAT(a5)
	moveq	#-1,d0
	move.w	d0,BLTAFWM(a5)
	move.w	d0,BLTALWM(a5)
	moveq	#3,d7				; the planes
.p:	moveq	#0,d6				; by: the block rows
.by:	moveq	#0,d5				; r: the source row in the block (the destination column 15 - r)
.r:	move.l	a0,a2				; the source word: (block row by, row r, plane), block 0
	move.w	d6,d0
	mulu	#16*96,d0
	add.l	d0,a2
	move.w	d5,d0
	mulu	#96,d0
	add.l	d0,a2
	move.l	a1,a6				; the destination: column group 7 - by, row 0
	move.w	d6,d0
	add.w	d0,d0
	sub.w	d0,a6
	moveq	#15,d0				; ASH: the column 15 - r
	sub.w	d5,d0
	ror.w	#4,d0
	or.w	#$0bca,d0			; USEA, USEC, USED, D = AB + ~AC
.w1:	btst	#6,DMACONR(a5)
	bne.s	.w1
	move.w	d0,BLTCON0(a5)
	move.l	#-30,BLTAPT(a5)			; 4Y - 2X
	move.l	a6,BLTCPT(a5)
	move.l	a6,BLTDPT(a5)
	moveq	#%(RB)d-1,d4			; the blocks along: one blit each
.bx:	move.w	(a2)+,d1
.w2:	btst	#6,DMACONR(a5)
	bne.s	.w2
	move.w	d1,(a3)				; the texture: the source word
	move.w	#$0402,(a4)			; 16 rows, width 2: go
	dbra	d4,.bx
	addq.w	#1,d5
	cmp.w	#16,d5
	blo.s	.r
	addq.w	#1,d6
	cmp.w	#%(RB)d,d6
	blo.s	.by
	lea	24(a0),a0			; the next plane
	lea	40(a1),a1
	dbra	d7,.p
	bra	blt_fix
''' % dict(RSRC=GI.RY0 * 96 + GI.RX0 // 16 * 2, RDST=GI.RDY * 160 + (GI.RDX // 16 + GI.RN // 16 - 1) * 2, RB=GI.RN // 16)

def img_blit_tables():
    """the A500's blitter zoom and shrink as a list of column blits (the idea: two copies of the source, A masked by the
    first / last word masks - so one word wide - and B shifted, a constant mask in C: D = AC + B~C - spreading the bits
    out (zoom) or packing them in (shrink) 4, 2, 1 at a time). Each entry: BLTCON0, BLTCON1, the A masks, BLTCDAT, the
    A / B modulo, the D modulo, BLTSIZE, then A, B, D as (base, offset): base 0 the image, 1 the screen, 2 scratch"""
    import gen_img as GI
    IMG, SCR, SCRA = 0, 1, 2
    zt, st = [], []
    H = GI.ZH
    stages = [(0x0de4, 0x4000, 0xf000, 0xff0f), (0x0de4, 0x2000, 0xc0c0, 0xf3f3), (0x0de4, 0x1000, 0x8888, 0xdddd),
              (0x0df8, 0x1000, 0xffff, 0x7fff)]                  # spread 4, 2, 1; then each bit doubled (x | x >> 1)
    for p in range(4):
        for g in range(GI.ZW // 16):
            src = GI.ZY0 * 96 + p * 24 + (GI.ZX0 // 16 + g) * 2
            de = GI.FY0 * 160 + p * 40 + (GI.FX0 // 16 + 2 * g) * 2
            do = de + 2
            zt.append((0x09f0, 0, 0xff00, 0, 94, 318, (H << 6) | 1, IMG, src, IMG, src, SCR, de))    # the high byte
            zt.append((0x89f0, 2, 0x00ff, 0, 94, 318, (H << 6) | 1, IMG, src + (H - 1) * 96, IMG, src + (H - 1) * 96,
                       SCR, do + (H - 1) * 320))                                                     # the low byte, << 8
            for col in (de, do):
                for c0, c1, m, cd in stages:
                    zt.append((c0, c1, m, cd, 318, 318, (H << 6) | 1, SCR, col, SCR, col, SCR, col))
        row = GI.FY0 * 160 + p * 40 + (GI.FX0 // 16) * 2                                             # each row twice
        zt.append((0x09f0, 0, 0xffff, 0, 296, 296, (H << 6) | (2 * GI.ZW // 16), SCR, row, SCR, row, SCR, row + 160))
    pack = [(0x0de4, 0x1002, 0x8888, 0xbbbb), (0x0de4, 0x2002, 0xc0c0, 0xcfcf), (0x0de4, 0x4002, 0xf000, 0xf0ff)]
    SH = GI.SA.H // 2
    for p in range(4):
        for c in range(GI.SA.W // 16):
            src = p * 24 + c * 2
            st.append((0x09f0, 0, 0xaaaa, 0, 190, 38, (SH << 6) | 1, IMG, src, IMG, src, SCRA, c * 2))  # the even pixels
            last = c * 2 + (SH - 1) * 40
            for c0, c1, m, cd in pack:                                                   # packed in: 1, 2, 4 (<<: desc)
                st.append((c0, c1, m, cd, 38, 38, (SH << 6) | 1, SCRA, last, SCRA, last, SCRA, last))
        for w in range(GI.SA.W // 32):                                                   # two packed words to a word
            st.append((0x0df8, 0x8000, 0xffff, 0x00ff, 38, 158, (SH << 6) | 1, SCRA, 4 * w, SCRA, 4 * w + 2,
                       SCR, GI.SDY * 160 + p * 40 + (GI.SDX // 16 + w) * 2))
    st.append((0x0100, 0, 0xffff, 0, 0, 16, (SH << 6) | 12, SCRA, 0, SCRA, 0, SCRA, 0))      # the scratch cleared
    return zt, st

def pat_asm():
    return open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pat_ami.s')).read()

def sten_asm():
    s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sten_ami.s')).read()
    for k, v in dict(SX=SA.X0, SY=SA.Y0, SROW=SA.W // 2, SX2=SA.X0 // 8, SX16=SA.X0 // 16, SIMG=SA.W // 2 * SA.H,
                     P1=SA.W // 8, P2=2 * SA.W // 8, P3=3 * SA.W // 8).items():
        s = s.replace('%%(%s)d' % k, str(v))
    assert '%(' not in s
    return s

def road_asm():
    R = gen_road
    def bg_cpu(colour, top_row, rows):
        """rows from the bottom up: each plane row two movems of 5 registers (ones: d0-d4, zeros: d5-d7/a2-a3)"""
        out = ['\tmove.l\tdrawscr,a1', '\tlea\t%d*ROW(a1),a1' % (top_row + rows), '\tmove.w\t#%d-1,d1' % rows, '.l%d:' % colour]
        for p in (3, 2, 1, 0):
            regs = 'd0/d2-d4/a4' if colour >> p & 1 else 'd5-d7/a2-a3'
            out += ['\tmovem.l\t%s,-(a1)' % regs] * 2
        out += ['\tdbra\td1,.l%d' % colour]
        return '\n'.join(out)
    return r''';;; ---- the road: the frame's polygons (the ST's: inline corners, in drawing order), the sky and the grass
road_frame:
	move.w	roadf,d0
	addq.w	#1,roadf
	cmp.w	#%(NFR)d,roadf
	blo.s	.w
	clr.w	roadf
.w:	tst.w	live
	beq.s	.pre
	lea	lroad,a5
	tst.w	lready				; (worked out already: frame did it while the last blits ran)
	bne.s	.lrd
	move.l	d7,-(sp)			; live: the 68000 works the frame out (gen_live_road.py) into lroad
	move.w	d0,d7
	bsr	live_road
	move.l	(sp)+,d7
	lea	lroad,a5
.lrd:	clr.w	lready
	bra.s	.got
.pre:	add.w	d0,d0
	add.w	d0,d0
	lea	roadoff,a0
	move.l	0(a0,d0.w),d0
	lea	roaddat,a5
	add.l	d0,a5
.got:	move.w	(a5)+,objn
	move.l	a5,objf
	bsr	road_bg
	bra	do_fill

;;; the sky (rows %(TOP)d-%(HZ1)d) and the grass (to the bottom): the CPU (movems from the bottom up), or a blit a plane
;;; for each (D only, ones or zeros; the modulo skips the other planes)
road_bg:
	tst.w	fblt
	bne.s	.blt
	moveq	#-1,d0
	move.l	d0,d2
	move.l	d0,d3
	move.l	d0,d4
	move.l	d0,a4
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	move.l	d5,a2
	move.l	d5,a3
%(SKY)s
%(GRASS)s
	rts
.blt:	lea	CUSTOM,a5
	move.l	drawscr,a0
	lea	%(TOP)d*ROW(a0),a0
	moveq	#%(SKYC)d,d0
	move.w	#(%(SKYR)d<<6)|20,d1
	bsr.s	.bb
	move.l	drawscr,a0
	lea	%(HZ)d*ROW(a0),a0
	moveq	#%(GRASSC)d,d0
	move.w	#(%(GRASSR)d<<6)|20,d1
.bb:	moveq	#3,d2
.bp:
.bw:	btst	#6,DMACONR(a5)
	bne.s	.bw
	move.w	#$0100,d3			; zeros ...
	lsr.w	#1,d0
	bcc.s	.z
	move.w	#$01ff,d3			; ... or ones
.z:	move.w	d3,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	move.w	#ROW-40,BLTDMOD(a5)
	move.l	a0,BLTDPT(a5)
	move.w	d1,BLTSIZE(a5)			; go
	lea	40(a0),a0
	dbra	d2,.bp
	rts
''' % dict(NFR=R.NFR, TOP=R.TOP, HZ=R.HZ, HZ1=R.HZ - 1, SKYC=R.SKY, GRASSC=R.GRASS, SKYR=R.HZ - R.TOP,
           GRASSR=200 - R.HZ, SKY=bg_cpu(R.SKY, R.TOP, R.HZ - R.TOP), GRASS=bg_cpu(R.GRASS, R.HZ, 200 - R.HZ))

def data(a, words, bytes_):
    a('\t.even')
    a('filltab:\tdc.l\tfill_span_cpu,fill_span_blt,fill_xor_cpu,fill_area,fill_sten_cpu,fill_sten_blt,fill_sten_area,fill_pat_cpu,fill_pat_blt,fill_pat_area,0,0,0,0' + ',fill_shade' * 16)
    words('pattab', gen_cube.PAT)
    import gen_img as GI
    a('imgtab:\tdc.l\tflip_cpu,0,zoom_cpu,zoom_blt,rot_cpu,rot_blt,shrink_cpu,shrink_blt,light_cpu,0')
    words('shademap', GI.light_map(), 22)
    zt, st_ = img_blit_tables()
    for name, tab in (('zoomtab', zt), ('shrinktab', st_)):
        a('%s:\tdc.w\t%d\t\t\t; the blits' % (name, len(tab)))
        for e in tab:
            a('\tdc.w\t$%04x,$%04x,$%04x,$%04x,%d,%d,$%04x,%d\n\tdc.l\t%d\n\tdc.w\t%d\n\tdc.l\t%d\n\tdc.w\t%d\n\tdc.l\t%d' % e)
    GI.tables(words, lambda name, v, per=16: (a(name + ':'), [a('\tdc.b\t' + ','.join(str(x) for x in v[i:i + per])) for i in range(0, len(v), per)]))
    a('\t.even')
    a('ffilltab:\tdc.l\tfill_span_cpu,fill_span_blt,0,0,0,0,0,fill_pat_cpu,fill_pat_blt,0,fill_block,fill_bpat,fill_split,fill_spat')
    import gen_fill as GF
    a('fillrec:\tdc.b\t0,0,1,$84')
    a('\tdc.b\t%d,%d,%d, %d,%d,%d, %d,%d,%d, %d,%d,%d' % (GF.X0 >> 8, GF.X0 & 255, GF.Y0, GF.X1 >> 8, GF.X1 & 255, GF.Y0,
                                                         GF.X1 >> 8, GF.X1 & 255, GF.Y1, GF.X0 >> 8, GF.X0 & 255, GF.Y1))
    a('\t.even')
    import gen_shade as GS
    a('fill_isblt:\tdc.w\t0,1,0,1,0,1,1,0,1,1,1,1,1,1,' + ','.join('0,%d' % (lk in ('1y', 'cy', 'ry')) for lk in GS.LOOKS) + '\t\t; (the fills that use the blitter)')
    words('stenpal', SA.PAL)
    a('tfilltab:\tdc.l\tfill_span_cpu,fill_span_blt,fill_xorf_cpu,fill_xorf_blt,0,0,0,fill_pat_cpu,fill_pat_blt,fill_pat_area,0,0,0,0' + ',fill_shade' * 16)
    a('sr_kinds:\tdc.l\t' + ','.join('sr_%d' % c for c in range(16)))
    a('mk_kinds:\tdc.l\t' + ','.join('mk_%d' % c for c in range(16)))
    a('xor_kinds:\tdc.l\t0,' + ','.join('xr_%d' % m for m in range(1, 16)))
    words('emleft', [0xffff >> i for i in range(16)])
    words('emright', [(0xffff << (15 - i)) & 0xffff for i in range(16)])
    words('roadpal', [gen_road.PAL[i] for i in range(16)])
    for name, n in [('cubef', 2), ('torf', 2), ('roadf', 2), ('cube', 4), ('objv', 4), ('objn', 2), ('objf', 4),
                    ('cbval', 6), ('cbbox', 24), ('spblt', 2), ('fcnt', 2), ('fptr', 4), ('fcol', 2), ('ecnt', 2),
                    ('eptr', 4), ('fvx', 40), ('fymin', 2), ('fymax', 2), ('fxmin', 2), ('fxmax', 2), ('fnv', 2),
                    ('fnext', 4), ('xgn', 2), ('xrows', 2), ('xsrc', 4), ('xdst', 4), ('simg', 4), ('stenchip', 4), ('fblt', 2), ('big', 2), ('live', 2), ('spare', 4), ('spanl', 400), ('spanr', 400)]:
        a('%s:\tdcb.b\t%d,0' % (name, n))
    a('\t.even')

def blobs(a):
    """the frames and the images, each in a hunk of its own (hk_<n>_<any|chip>: build.py splits the program there),
    so no one piece is too big for a 512K chip + 512K slow A500: the images straight into chip memory (the blitter's)"""
    import os as _os
    if _os.environ.get('FXONLY', '') not in ('', '0'):  # (FXONLY: only FXLAB's effects - the 3D frames and images left out)
        a('\t.even')
        for hk, labs in (('hk_1_any', ('cubedat', 'bcubedat')), ('hk_2_any', ('torusdat',)), ('hk_3_any', ('btorusdat',)),
                         ('hk_4_any', ('roadoff', 'roaddat')), ('hk_5_chip', ('stenimg',))):
            a(hk + ':')
            for l in labs: a(l + ':\tdc.l\t0')
        return
    def blob(name, rec):
        a(name + ':')
        for i in range(0, len(rec), 32): a('\tdc.b\t' + ','.join(str(b) for b in rec[i:i + 32]))
        a('\t.even')
    a('\t.even')
    a('hk_1_any:'); blob('cubedat', gen_cube.records(gen_cube.frames())); blob('bcubedat', gen_cube.records(gen_cube.frames(big=True)))
    a('hk_2_any:'); blob('torusdat', gen_torus.records(gen_torus.frames()))
    a('hk_3_any:'); blob('btorusdat', gen_torus.records(gen_torus.frames(big=True)))
    RF = gen_road.frames(); offs, rec = gen_road.records(RF)
    a('hk_4_any:'); a('roadoff:\tdc.l\t' + ','.join(str(o) for o in offs)); blob('roaddat', rec)
    a('hk_5_chip:')
    a('stenimg:\t\t\t\t; the stencils\' images, the screen\'s layout: a row the 4 planes\' 24 bytes in turn')
    for im in SA.images():
        P = SA.planes(im)
        for y in range(SA.H):
            a('\tdc.w\t' + ','.join('$%04x' % int(P[p, y, g]) for p in range(4) for g in range(SA.W // 16)))
    a('\t.even')
