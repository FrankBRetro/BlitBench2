"""FXLAB: span fills four ways, timed - the blitter with the colour read from a table (SRC_XINC 0), the blitter with
the halftone as the source (no source reads), the same with its spans' registers streamed from a list by MOVEM, and
the CPU alone. A flat-lit torus, faces far to near.
(C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D
import fx_mesh as M

NFS = 64                                              # frames a turn (both objects)
LABELS = ['TAB', 'HT', 'LIST', 'CPU', 'FAST']        # the ways, a frame each in turn: each draws the same poses
NWAYS = len(LABELS)
OBJS = ['TORUS', 'CUBE']                              # the torus the first 6 s, a big cube the last 6
OBJ_VBL = 300
TEXT_ROWS = 24                                        # the readout: 3 text rows (0-23); the objects keep below 28
COL0, COLW = 7, 6                                     # the readout's columns: a way's at COL0 + w COLW
TEXT = [(' ' * COL0 + ''.join(l.ljust(COLW) for l in LABELS)).ljust(40)] + \
       [(o.ljust(COL0) + ' --.- ' * NWAYS).ljust(40)[:40] for o in OBJS]
assert all(len(t) == 40 for t in TEXT)
YTOP = 28

def pose(i):
    a = 2 * math.pi * i / NFS
    return M.rotm(1.0 + 0.4 * math.sin(a), a, 2 * a), np.array([0, 0, 4.9])

def frames():
    return M.frames(M.torus(nu=12, nv=6), NFS, pose, (-2.5, -3.0, 0.5), cy=114)

def cpose(i):
    a = 2 * math.pi * i / NFS
    return M.rotm(0.5 + 0.3 * math.sin(a), a, 0.4 * math.sin(2 * a)), np.array([0, 0, 4.4])

def cframes():
    """a big cube: faces up to ~16 words wide (M.frames keeps faces under 14 words for the mesh engine: this its own
    projection, the same rules - screen-clockwise faces, flat light, far to near)"""
    V, F, _ = M.cube()
    Lp = np.array((-2.0, -3.0, 0.0))
    out = []
    for i in range(NFS):
        Rm, T = cpose(i)
        W = V @ Rm.T + T
        P = [(int(round(160 + 200 * w[0] / w[2])), int(round(114 + 200 * w[1] / w[2]))) for w in W]
        faces = []
        for q, hue in F:
            c = W[list(q)].mean(0)
            n = np.cross(W[q[1]] - W[q[0]], W[q[2]] - W[q[0]])
            if np.dot(n, c - T) < 0: n = -n
            if np.dot(n, c) >= 0: continue
            nn = n / np.linalg.norm(n); ld = Lp - c; dist = np.linalg.norm(ld); ld /= dist
            lv = int(round(240 * min(1.0, 0.10 + 0.95 * max(0.0, float(np.dot(nn, ld))))))
            qq = list(q)
            area = sum(P[qq[k]][0] * P[qq[(k + 1) % 4]][1] - P[qq[(k + 1) % 4]][0] * P[qq[k]][1] for k in range(4))
            if area == 0: continue
            if area < 0: qq = qq[::-1]
            faces.append((c[2], hue, qq, [lv] * 4))
        faces.sort(key=lambda f: -f[0])
        for x, y in P: assert 0 <= x <= 319 and YTOP <= y <= 199, (i, x, y)
        out.append((P, [(h, q, l) for z, h, q, l in faces]))
    return out

def colour(lev):
    """a face's flat colour 1-15 from its corners' light (0-240)"""
    return max(1, min(15, 1 + int(round(sum(lev) / len(lev) / 240 * 14))))

def emit(a, words, F, name, nv):
    vv = []
    for P, faces in F:
        assert all(y >= YTOP for x, y in P), 'the object reaches the readout'
        for x, y in P: vv += [x, y]
    words(name + 'v', vv)
    a(name + 'f:')
    offs = []; pos = 0
    for P, faces in F:
        e = [len(faces)]
        for hue, q, lev in faces: e += [colour(lev)] + [j * 4 for j in q]
        offs.append(pos); pos += 2 * len(e)
        for k in range(0, len(e), 16): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in e[k:k + 16]))
    a(name + 'o:')
    for o in offs: a('\tdc.l\t%d' % o)
    words(name + 'b', [v for b in [M.box(P) for P, f in F] for v in b])
    M.objdesc(a, name, nv)

def model(fr):
    """the screen below the readout as the asm draws it (both ways the same): an index image"""
    P, faces = fr
    img = np.zeros((200, 320), int)
    for hue, q, lev in faces:
        xl, xr = M.edges(P, q)
        for y in sorted(set(xl) & set(xr)):
            a0 = (xl[y] + 64) >> 7; a1 = min(319, ((xr[y] + 64) >> 7) - 1)
            if a1 >= a0: img[y, a0:a1 + 1] = colour(lev)
    return img

def _data(a, words, bytes_):
    emit(a, words, frames(), 'sps', len(M.torus(nu=12, nv=6)[0]))
    emit(a, words, cframes(), 'spc', 8)
    words('spspal', [0x000] + M.grad([(0, (10, 20, 70)), (0.45, (40, 120, 200)), (0.8, (170, 220, 240)),
                                      (1, (255, 255, 255))], 15))
    words('spsct', [0xffff if (c >> p) & 1 else 0 for c in range(16) for p in range(4)])
    for k, t in enumerate(TEXT): a('spstpl%d:\tdc.b\t"%s"' % (k, t))
    a('\t.even')
    words('spsft', [0xffff >> i for i in range(16)] + [(0xffff << (15 - i)) & 0xffff for i in range(16)] +
          [(2 - 8 * c) & 0xffff for c in range(20)] + [c + 1 for c in range(20)])

ASM = r''';;; ---- span fills, four ways, timed. Each face: its edges walked by msh_edge (the mesh engine's), then its rows.
;;; The blitter ways: a blit a row, the 4 planes the blit's 4 lines (DST_YINC back to the next plane), ENDMASK1/3 cut
;;; to the pixel; started without HOG and restarted at once (BSET #7), as all FXLAB's raster effects.
;;;  way 0, TAB: the colour's 4 plane words read from a table (HOP source, SRC_XINC 0, SRC_YINC to the next
;;;     plane's word): a source read and a write each word; each span's registers written one by one.
;;;  way 1, HT: the colour's plane words in the halftone RAM once a face (HOP halftone: the line counter steps a
;;;     plane a line - down when DST_YINC is negative, so words 0-3 and 0, 15, 14, 13): no source at all, a write
;;;     a word; the registers still written span by span.
;;;  way 2, LIST: the halftone too, the face's spans first a list of register blocks ($28-$3C, 11 words), then
;;;     fed in by MOVEM.L, CTRL the last word: each block starts its blit.
;;;  way 3, CPU: no blitter - the middle 16-pixel groups two long writes (the 4 planes), the end groups masked a
;;;     plane at a time (OR or AND by the colour's bit).
;;;  way 4, FAST: HT with a lean set-up: the end masks, DST_YINC and X COUNT from tables (no variable shifts), DST
;;;     from x AND -16 halved, and only the registers that change written (no SRC; HOP once a face).
;;; The ways take turns a frame each, the object a step every 5 frames: each way draws the same poses. The torus
;;; the first 6 s, a big cube the last 6 (faces up to 16 words). The readout: each way's drawing time a frame for
;;; each object (the 200 Hz clock, averaged), '>' at the way just drawn.
sps_init:	bsr	mesh_init
	lea	spsacc,a0			; (no times yet)
	moveq	#2*2*%(NW)d-1,d0
.cl:	clr.l	(a0)+
	dbra	d0,.cl
	rts
sps_frame:
	lea	$ffff8a00.w,a6
	moveq	#0,d1				; the object: the torus, then the cube
	move.l	$462.w,d0
	sub.l	fx0,d0
	cmp.l	#%(OV)d,d0
	blo.s	.o0
	moveq	#1,d1
.o0:	move.w	d1,spsob
	moveq	#0,d0				; the way: a frame each in turn; the pose: a step every %(NW)d frames
	move.w	ft,d0
	divu	#%(NW)d,d0
	swap	d0
	move.w	d0,spsm
	swap	d0
	and.w	#%(NM)d,d0
	move.l	$4ba.w,spst0			; (timed: the clear and the faces)
	lea	spsd,a5
	tst.w	spsob
	beq.s	.o1
	lea	spcd,a5
.o1:	bsr	mesh_clear
	bsr	sps_faces
	move.l	$4ba.w,d0
	sub.l	spst0,d0
	lea	spsacc,a0			; this object's, this way's ticks and frames
	move.w	spsob,d1
	mulu	#%(NW)d,d1
	add.w	spsm,d1
	lsl.w	#3,d1
	add.w	d1,a0
	add.l	d0,(a0)+
	addq.l	#1,(a0)
	bra	sps_text

;;; the faces: as mesh_faces, a flat colour each
sps_faces:
	move.l	mshob,a5
	move.w	mshfr,d0
	move.w	16(a5),d1			; the frame's vertices
	mulu	d0,d1
	move.l	(a5),a0
	add.l	d1,a0
	move.l	a0,mshvx
	lsl.w	#2,d0				; its faces
	move.l	8(a5),a0
	move.l	0(a0,d0.w),d0
	move.l	4(a5),a4
	add.l	d0,a4
	move.w	#8,$2e(a6)			; DST_XINC: the plane's next word
	move.w	#$ffff,$2a(a6)			; ENDMASK2
	move.w	(a4)+,d7			; the faces (far to near)
	subq.w	#1,d7
	bmi	.done
.face:	move.w	d7,-(sp)
	move.l	mshvx,a5
	move.w	(a4)+,spscol			; its colour
	move.w	#199,d0				; its rows: ymin .. ymax
	moveq	#0,d1
	moveq	#3,d2
	move.l	a4,a0
.yr:	move.w	(a0)+,d3
	move.w	2(a5,d3.w),d3
	cmp.w	d0,d3
	bge.s	.r1
	move.w	d3,d0
.r1:	cmp.w	d1,d3
	ble.s	.r2
	move.w	d3,d1
.r2:	dbra	d2,.yr
	movem.w	d0-d1,mshym
	moveq	#3,d6				; its edges
	move.l	a4,a3
.ed:	move.w	(a3),d0
	lea	0(a5,d0.w),a0
	move.w	2(a3),d0
	tst.w	d6
	bne.s	.e1
	move.w	(a4),d0				; (the last: back to the first)
.e1:	lea	0(a5,d0.w),a1
	move.l	a3,-(sp)
	bsr	msh_edge
	move.l	(sp)+,a3
	addq.l	#2,a3
	dbra	d6,.ed
	addq.l	#8,a4
	move.l	a4,mshfp
	move.w	spscol,d0			; a0: the colour's 4 plane words
	lsl.w	#3,d0
	lea	spsct,a0
	add.w	d0,a0
	move.w	spsm,d0
	lsl.w	#2,d0
	move.l	.ways(pc,d0.w),a1
	jsr	(a1)
	move.l	mshfp,a4
	move.w	(sp)+,d7
	dbra	d7,.face
.done:	rts
.ways:	dc.l	sps_table,sps_ht,sps_stream,sps_cpu,sps_fast

;;; a row's span (d6 the row, a1/a2 mshxl/mshxr, a3 the row's address): d1 ENDMASK1, d2 ENDMASK3, d0 the words - 1,
;;; a4 DST; Z set if the row is empty
sps_span:
	move.w	d6,d0
	add.w	d0,d0
	move.w	0(a1,d0.w),d2			; x0 = round(xl)
	add.w	#64,d2
	lsr.w	#7,d2
	move.w	0(a2,d0.w),d3			; x1 = round(xr) - 1
	add.w	#64,d3
	lsr.w	#7,d3
	subq.w	#1,d3
	cmp.w	#319,d3
	ble.s	.c1
	move.w	#319,d3
.c1:	cmp.w	d2,d3
	blt.s	.none
	move.w	d2,d1				; wl
	lsr.w	#4,d1
	move.w	d1,d0				; DST: the row + wl * 8
	lsl.w	#3,d0
	lea	0(a3,d0.w),a4
	move.w	d3,d0				; words - 1
	lsr.w	#4,d0
	sub.w	d1,d0
	moveq	#-1,d1				; ENDMASK1
	and.w	#15,d2
	lsr.w	d2,d1
	moveq	#-1,d2				; ENDMASK3
	not.w	d3
	and.w	#15,d3
	lsl.w	d3,d2
	tst.w	d0
	bne.s	.m1
	and.w	d2,d1
.m1:	moveq	#1,d3				; (Z clear)
	rts
.none:	moveq	#0,d3				; (Z set)
	rts

;;; way 0: the table, each span's registers written one by one
sps_table:
	move.w	#$0203,$3a(a6)			; HOP source, OP replace
	clr.w	$20(a6)				; SRC_XINC 0: a plane's word again and again
	move.w	#2,$22(a6)			; SRC_YINC: the next plane's word
	bra.s	sps_rows
;;; way 1: the halftone, each span's registers written one by one
sps_ht:	bsr	sps_htload
	move.w	#$0103,$3a(a6)			; HOP halftone, OP replace
sps_rows:
	move.l	a0,a5				; a5: the colour's words
	lea	mshxl,a1
	lea	mshxr,a2
	move.w	mshym,d6
	move.w	d6,d0
	mulu	#160,d0
	move.l	drawscr,a3
	add.l	d0,a3
	bra.s	.rn
.row:	bsr	sps_span
	beq.s	.nx
	move.l	a5,$24(a6)			; SRC (the table's way; the halftone's ignores it)
	move.w	d1,$28(a6)
	move.w	d2,$2c(a6)
	move.l	a4,$32(a6)			; DST
	move.w	d0,d1
	addq.w	#1,d1
	move.w	d1,$36(a6)			; X COUNT
	lsl.w	#3,d0				; DST_YINC: back to the next plane
	neg.w	d0
	addq.w	#2,d0
	move.w	d0,$30(a6)
	move.w	#4,$38(a6)			; the 4 planes: 4 lines
	move.w	#$8000,$3c(a6)			; go (no HOG), restarted at once
.bw:	bset.b	#7,$3c(a6)
	nop
	bne.s	.bw
.nx:	lea	160(a3),a3
	addq.w	#1,d6
.rn:	cmp.w	mshym+2,d6
	blo.s	.row
	rts

;;; the colour's plane words (a0) into the halftone: words 0-3 (the line counter going up: a word a row), and 13,
;;; 14, 15 = planes 3, 2, 1 (going down: DST_YINC negative)
sps_htload:
	move.l	(a0),(a6)
	move.l	4(a0),4(a6)
	move.w	6(a0),26(a6)
	move.w	4(a0),28(a6)
	move.w	2(a0),30(a6)
	rts
;;; way 2: the halftone, the spans streamed
sps_stream:
	bsr	sps_htload
	lea	mshxl,a1			; the list: a register block a span
	lea	mshxr,a2
	lea	spslist,a5
	moveq	#0,d5				; d5: spans
	move.w	mshym,d6
	move.w	d6,d0
	mulu	#160,d0
	move.l	drawscr,a3
	add.l	d0,a3
	bra.s	.rn
.row:	bsr	sps_span
	beq.s	.nx
	move.w	d1,(a5)+			; $28 ENDMASK1
	move.w	#$ffff,(a5)+			; $2A ENDMASK2
	move.w	d2,(a5)+			; $2C ENDMASK3
	move.w	#8,(a5)+			; $2E DST_XINC
	move.w	d0,d1				; $30 DST_YINC
	lsl.w	#3,d1
	neg.w	d1
	addq.w	#2,d1
	move.w	d1,(a5)+
	move.l	a4,(a5)+			; $32 DST
	addq.w	#1,d0
	move.w	d0,(a5)+			; $36 X COUNT
	move.l	#$00040103,(a5)+		; $38 Y COUNT 4, $3A HOP halftone, OP replace
	move.w	#$8000,(a5)+			; $3C CTRL: BUSY (no HOG, LINE 0), SKEW 0
	addq.w	#1,d5
.nx:	lea	160(a3),a3
	addq.w	#1,d6
.rn:	cmp.w	mshym+2,d6
	blo.s	.row
	lea	spslist,a5			; fed in: 5 longs and CTRL a span, CTRL starting the blit
	bra.s	.fn
.feed:	movem.l	(a5)+,d0-d4
	move.w	(a5)+,d6
	movem.l	d0-d4,$28(a6)
	move.w	d6,$3c(a6)
.bw:	bset.b	#7,$3c(a6)			; (restarted at once)
	nop
	bne.s	.bw
.fn:	dbra	d5,.feed
	rts

;;; way 3: the CPU alone. d4/d5: the colour's 4 plane words (two longs) for the middle groups
sps_cpu:
	movem.l	(a0),d4-d5
	lea	mshxl,a1
	lea	mshxr,a2
	move.w	mshym,d6
	move.w	d6,d0
	mulu	#160,d0
	move.l	drawscr,a3
	add.l	d0,a3
	bra.s	.rn
.row:	bsr	sps_span			; d1 the left mask, d2 the right, d0 groups - 1, a4 the left group
	beq.s	.nx
	move.l	a4,a0
	tst.w	d0
	bne.s	.many
	bsr.s	.mask				; one group: both masks (d1 has them)
	bra.s	.nx
.many:	bsr.s	.mask				; the left group
	move.w	d2,d1
	subq.w	#1,d0
	bra.s	.mn
.mid:	move.l	d4,(a0)+			; the middle: the 4 planes
	move.l	d5,(a0)+
.mn:	dbra	d0,.mid
	bsr.s	.mask				; the right group
.nx:	lea	160(a3),a3
	addq.w	#1,d6
.rn:	cmp.w	mshym+2,d6
	blo.s	.row
	rts
.mask:	move.w	spscol,d3			; a group (a0, moved on 8) through the mask d1: OR or AND a plane
	move.w	d1,d7
	not.w	d7
	rept	4
	lsr.w	#1,d3
	bcc.s	*+6
	or.w	d1,(a0)+
	bra.s	*+4
	and.w	d7,(a0)+
	endr
	rts

;;; way 4: HT, set up lean. a5: the tables (ENDMASK1 by x0 & 15, ENDMASK3 by x1 & 15, DST_YINC and X COUNT by the
;;; words - 1), d7: Y COUNT 4
sps_fast:
	bsr	sps_htload
	move.w	#$0103,$3a(a6)			; HOP halftone, OP replace: once a face
	lea	spsft,a5
	moveq	#4,d7
	lea	mshxl,a1
	lea	mshxr,a2
	move.w	mshym,d6
	move.w	d6,d0
	mulu	#160,d0
	move.l	drawscr,a3
	add.l	d0,a3
	bra	.rn
.row:	move.w	d6,d0
	add.w	d0,d0
	move.w	0(a1,d0.w),d2			; x0 = round(xl)
	add.w	#64,d2
	lsr.w	#7,d2
	move.w	0(a2,d0.w),d3			; x1 = round(xr) - 1
	add.w	#64,d3
	lsr.w	#7,d3
	subq.w	#1,d3
	cmp.w	#319,d3
	ble.s	.c1
	move.w	#319,d3
.c1:	cmp.w	d2,d3
	blt	.nx
	move.w	d2,d0				; DST: the row + (x0 & -16) / 2
	and.w	#$fff0,d0
	lsr.w	#1,d0
	lea	0(a3,d0.w),a4
	move.l	a4,$32(a6)
	move.w	d3,d1				; words - 1 (x 2: an index)
	lsr.w	#4,d1
	move.w	d2,d0
	lsr.w	#4,d0
	sub.w	d0,d1
	add.w	d1,d1
	and.w	#15,d2				; ENDMASK1, ENDMASK3
	add.w	d2,d2
	move.w	0(a5,d2.w),d4
	and.w	#15,d3
	add.w	d3,d3
	move.w	32(a5,d3.w),d5
	tst.w	d1
	bne.s	.m1
	and.w	d5,d4
.m1:	move.w	d4,$28(a6)
	move.w	d5,$2c(a6)
	move.w	64(a5,d1.w),$30(a6)		; DST_YINC
	move.w	104(a5,d1.w),$36(a6)		; X COUNT
	move.w	d7,$38(a6)			; Y COUNT: the 4 planes
	move.w	#$8000,$3c(a6)			; go (no HOG), restarted at once
.bw:	bset.b	#7,$3c(a6)
	nop
	bne.s	.bw
.nx:	lea	160(a3),a3
	addq.w	#1,d6
.rn:	cmp.w	mshym+2,d6
	blo	.row
	rts

;;; the readout into rows 0-7: each way's ms a frame (ticks x 50 / frames, tenths), '>' at the way running
sps_text:
	lea	spstpl0,a0			; the 3 rows' text
	lea	spstxt,a1
	move.w	#3*40-1,d0
.cp:	move.b	(a0)+,(a1)+
	dbra	d0,.cp
	lea	spsacc,a2			; each object's, each way's number
	lea	spstxt+40+%(C0)d+5,a3
	moveq	#2*%(NW)d-1,d6
	moveq	#%(NW)d-1,d5
.xw:	move.l	a3,a1
	bsr.s	.num
	addq.l	#8,a2
	addq.l	#%(CW)d,a3
	subq.w	#1,d5
	bpl.s	.xn
	lea	40-(%(NW)d*%(CW)d)(a3),a3		; (the next object's row)
	moveq	#%(NW)d-1,d5
.xn:	dbra	d6,.xw
	move.w	spsob,d0				; '>' at the way just drawn
	mulu	#40,d0
	move.w	spsm,d1
	mulu	#%(CW)d,d1
	add.w	d1,d0
	lea	spstxt+40+%(C0)d,a0
	move.b	#'>',0(a0,d0.w)
	move.l	drawscr,a2			; 3 rows of text
	lea	spstxt,a3
	moveq	#2,d7
.r:	movem.l	d7/a2-a3,-(sp)
	bsr	draw_row
	movem.l	(sp)+,d7/a2-a3
	lea	8*160(a2),a2
	lea	40(a3),a3
	dbra	d7,.r
	rts
.num:	move.l	4(a2),d1			; (frames: none yet - the dashes stay)
	beq.s	.nn
	move.l	(a2),d0
	mulu	#50,d0
	divu	d1,d0
	and.l	#$ffff,d0
	cmp.w	#999,d0
	bls.s	.n1
	move.w	#999,d0
.n1:	divu	#10,d0				; "nn.n" (ends at a1 - 1: a1 points past the last digit)
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a1)
	move.b	#'.',-(a1)
	clr.w	d0
	swap	d0
	divu	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a1)
	swap	d0
	tst.w	d0
	beq.s	.n2
	add.b	#'0',d0
	move.b	d0,-(a1)
	rts
.n2:	move.b	#' ',-(a1)
.nn:	rts
'''

BSS = '''spsm:\tds.w\t1
spscol:\tds.w\t1
spst0:\tds.l\t1
spsob:\tds.w\t1\nspsacc:\tds.l\t20
spstxt:\tds.b\t120
\t.even
spslist:\tds.w\t11*200
'''

FX = [dict(name='Span fills, five ways, timed', init='sps_init', frame='sps_frame', pal='spspal', data=_data,
    bss=BSS,
    page=['A torus, then a big cube, filled five',
          'ways - a frame each in turn, each timed:',
          'TAB: a blit a row, the colour read from',
          'a table; registers set span by span.',
          'HT: the colour in the halftone RAM - no',
          'source reads. LIST: HT, the spans a',
          'list of register blocks fed by MOVEM.L.',
          'CPU: no blitter - MOVE.L and masks.',
          'FAST: HT, masks and counts from tables,',
          'only the registers that change written.',
          'Top: ms a frame, each object, each way.'],
    asm=ASM % dict(NM=NFS - 1, NW=NWAYS, OV=OBJ_VBL, C0=COL0, CW=COLW))]
