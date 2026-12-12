"""The torus screen for gen.py: a 12 x 8 torus (96 quads), 128 precalculated frames (corners, the box, the visible
faces in drawing order - far to near - with their lit colours), drawn in real time: span fills over each other in
that order, or XOR fills one face at a time through a 1-plane scratch buffer (the faces overlap: an XOR fill of all
of them at once would XOR the overlaps away). (C) 2026 Francis C Bullen"""
import math
import numpy as np
from gen_cube import _row_masked

NU, NV = 12, 8
NFR, REC = 128, 768
OFF_BOX, OFF_N, OFF_F, MAXF = 384, 392, 394, 62
RMAJ, RMIN = 1.0, 0.45
CX, CY, FOV, DIST = 160, 111, 300, 7.0
LIGHT = np.array([-0.45, -0.6, -0.66]); LIGHT /= np.linalg.norm(LIGHT)

def rot(f):
    a, b, c = (2 * math.pi * f / NFR * k for k in (1, 1, 0))
    a += 0.6                                                  # (tilted, so the hole shows)
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    return Ry @ Rx

def geometry():
    V = []
    for i in range(NU):
        u = 2 * math.pi * i / NU
        for j in range(NV):
            v = 2 * math.pi * j / NV
            V.append(((RMAJ + RMIN * math.cos(v)) * math.cos(u), (RMAJ + RMIN * math.cos(v)) * math.sin(u), RMIN * math.sin(v)))
    Fc = []
    for i in range(NU):
        for j in range(NV):
            idx = [i * NV + j, ((i + 1) % NU) * NV + j, ((i + 1) % NU) * NV + (j + 1) % NV, i * NV + (j + 1) % NV]
            u = 2 * math.pi * (i + 0.5) / NU; v = 2 * math.pi * (j + 0.5) / NV
            n = (math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v))      # outward, at its middle
            Fc.append((idx, np.array(n)))
    return [np.array(p) for p in V], Fc

BIG_FOV = 655                                                # the big torus: near the screen's width

def rot_big(f):
    """the big torus: turning about its own axis, tilted well back (so it stays wide), rocking a little"""
    t = 2 * math.pi * f / NFR
    a, c = 1.2 + 0.12 * math.sin(t), t
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rx @ Rz

def frames(big=False):
    V, Fc = geometry(); out = []
    for f in range(NFR):
        R = rot_big(f) if big else rot(f)
        P = [R @ p for p in V]
        fov, cy = (BIG_FOV, CY) if big else (FOV, CY)
        if big:
            ys = [fov * p[1] / (p[2] + DIST) for p in P]; cy = 111.5 - (max(ys) + min(ys)) / 2
        scr = [(int(round(CX + fov * p[0] / (p[2] + DIST))), int(round(cy + fov * p[1] / (p[2] + DIST)))) for p in P]
        faces = []
        for idx, n0 in Fc:
            n = R @ n0; centre = sum(P[i] for i in idx) / 4
            if n @ (np.array([0, 0, -DIST]) - centre) <= 0: continue
            lit = max(0.0, float(n @ LIGHT))
            colour = int(min(13, max(1, 1 + round((1 - lit) * 11))))
            faces.append((centre[2], colour, idx))
        faces.sort(key=lambda t: -t[0])                       # far first: the near ones drawn over them
        faces = [(c, idx) for _, c, idx in faces]
        assert len(faces) <= MAXF, len(faces)
        used = sorted({i for _, idx in faces for i in idx})
        x0 = min(scr[i][0] for i in used); x1 = max(scr[i][0] for i in used)
        y0 = min(scr[i][1] for i in used); y1 = max(scr[i][1] for i in used)
        assert 0 <= x0 and x1 <= 319 and 24 <= y0 and y1 <= 199, (f, x0, x1, y0, y1)
        out.append(dict(v=scr, faces=faces, box=(x0 >> 4, x1 >> 4, y0, y1)))
    return out

def records(F):
    b = bytearray()
    for fr in F:
        r = bytearray(REC)
        for i, (x, y) in enumerate(fr['v']): r[i * 4:i * 4 + 4] = x.to_bytes(2, 'big') + y.to_bytes(2, 'big')
        for k, v in enumerate(fr['box']): r[OFF_BOX + k * 2:OFF_BOX + 2 + k * 2] = v.to_bytes(2, 'big')
        r[OFF_N:OFF_N + 2] = len(fr['faces']).to_bytes(2, 'big')
        for k, (c, idx) in enumerate(fr['faces']): r[OFF_F + k * 6:OFF_F + 6 + k * 6] = bytes([c, 1 + (idx[0] // NV // 2) % 3] + idx)   # (+1: the band's colour, for the shaded fills)
        b += r
    return bytes(b)

# ---------------------------------------------------------------- the Python mirror of the per-face XOR fill
def xor_faces(S, fr):
    for c, idx in fr['faces']:
        pts = [fr['v'][i] for i in idx]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        gx0, gx1, y0, y1 = min(xs) >> 4, max(xs) >> 4, min(ys), max(ys)
        sc = np.zeros((200, 20), np.uint16)
        for k in range(len(pts)):
            (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % len(pts)]
            if xa == xb: continue
            if xa > xb: xa, ya, xb, yb = xb, yb, xa, ya
            dx = xb - xa; dy = yb - ya; q, r = divmod(abs(dy), dx); step = (q << 16) | ((r << 16) // dx)
            if dy < 0: step = -step
            Y = (ya << 16) | 0x8000
            for x in range(xa, xb):
                sc[(Y >> 16) & 0xffff, x >> 4] ^= 0x8000 >> (x & 15); Y = (Y + step) & 0xffffffff
        for y in range(y0 + 1, y1 + 1): sc[y, gx0:gx1 + 1] ^= sc[y - 1, gx0:gx1 + 1]
        for y in range(y0, y1 + 1):
            for g in range(gx0, gx1 + 1):
                m = int(sc[y, g])
                if m: _row_masked(S, y, g, m, c)

# ---------------------------------------------------------------- the 68000 side
R1 = 'TORUS  FILL SPAN CPU   96 QUADS, 00 SHOWN'[:40]
R1 = 'TORUS  FILL SPAN CPU   FACES 00 OF 96   '
assert len(R1) == 40
F_FILL, F_FACES = R1.index('SPAN'), R1.index('FACES ') + 8

def torus_asm():
    return ''';;; ---- the torus screen: the frame's precalculated corners and faces (torusdat, %d bytes a frame)
torus_frame:
	move.w	torf,d0
	addq.w	#1,torf
	and.w	#%d,torf
	move.w	buf,d1
	add.w	d1,d1
	lea	cbfr,a0
	move.w	d0,0(a0,d1.w)			; (the frame in this buffer: for the tests)
	tst.w	live
	beq.s	.pc
	move.l	d7,-(sp)			; live: the 68000 works the frame out (gen_live.py) into lrec
	move.w	d0,d7
	bsr	live_torus
	move.l	(sp)+,d7
	lea	lrec,a5
	bra.s	.lv
.pc:	move.w	d0,d1				; (the shaded fills: the frame's corner levels)
	mulu	#%d,d1
	lea	toruslev,a0
	tst.w	big
	beq.s	.l0
	lea	btoruslev,a0
.l0:	add.l	d1,a0
	move.l	a0,objl
	clr.w	shadd
	mulu	#%d,d0
	lea	torusdat,a5
	tst.w	big
	beq.s	.sm
	lea	btorusdat,a5			; (the big torus: near the screen's width)
.sm:	add.l	d0,a5
.lv:
	move.l	a5,objv
	move.w	%d(a5),objn
	pea	%d(a5)
	move.l	(sp)+,objf
	bsr	cube_clear			; this buffer's previous torus (the same box clearing as the cube)
	move.l	objv,a5
	move.w	buf,d1
	lsl.w	#3,d1
	lea	cbbox,a0
	add.w	d1,a0
	move.l	%d(a5),(a0)+			; its box, for the next clear
	move.l	%d(a5),(a0)
	move.w	buf,d1
	add.w	d1,d1
	lea	cbval,a0
	move.w	#1,0(a0,d1.w)
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	tfilltab,a0
	move.l	0(a0,d0.w),a0
	jsr	(a0)
	move.w	fill,d0
	btst	#0,d0
	beq.s	.nb
	bsr	blt_init
.nb:	rts

;;; ---- XOR fills a face at a time: its edges toggled into the 1-plane scratch buffer (40 bytes a row), the box
;;;      filled down, written into the 4 planes under the face's colour, the scratch box cleared again
fill_xorf_cpu:
	moveq	#0,d0
	bra.s	fill_xorf
fill_xorf_blt:
	moveq	#1,d0
fill_xorf:
	move.w	d0,spblt
	move.w	objn,fcnt
	beq	.done
	move.l	objf,fptr
.face:	bsr	face_corners
	lea	fvx,a2				; the edges into the scratch plane
	move.w	fnv,ecnt
	subq.w	#1,ecnt
.e:	movem.w	(a2),d0-d3
	bsr	xs_edge
	addq.w	#4,a2
	subq.w	#1,ecnt
	bpl.s	.e
	move.w	fxmin,d0			; the box: groups
	lsr.w	#4,d0
	move.w	fxmax,d1
	lsr.w	#4,d1
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,xgn				; groups
	move.w	fymax,d2
	sub.w	fymin,d2
	move.w	d2,xrows			; rows - 1
	move.w	fymin,d3
	add.w	d3,d3
	lea	ytab40,a0
	lea	scratch,a1
	add.w	0(a0,d3.w),a1
	add.w	d0,a1
	add.w	d0,a1
	move.l	a1,xsrc				; the box's first word in the scratch plane
	lea	ytab,a0
	move.l	drawscr,a1
	add.w	0(a0,d3.w),a1
	lsl.w	#3,d0
	add.w	d0,a1
	move.l	a1,xdst				; and on the screen
	tst.w	spblt
	bne.s	.blt
	bsr	xf_cpu
	bra.s	.nx
.blt:	bsr	xf_blt
.nx:	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

;;; the CPU: fill down, then the 4 planes under the colour where the scratch is set (and the scratch cleared)
xf_cpu:
	move.w	xgn,d1
	subq.w	#1,d1				; groups - 1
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
	lsl.w	#3,d0
	lea	collong,a0
	move.l	0(a0,d0.w),d4
	move.l	4(a0,d0.w),d5
	move.l	xsrc,a1
	move.l	xdst,a2
	move.w	xrows,d3
.pr:	move.l	a1,a4
	move.l	a2,a3
	move.w	d1,d2
.pc:	move.w	(a4),d0
	beq.s	.skip
	clr.w	(a4)
	bsr	masked				; (a3 on 8)
	addq.w	#2,a4
	dbra	d2,.pc
	bra.s	.pn
.skip:	addq.w	#2,a4
	addq.w	#8,a3
	dbra	d2,.pc
.pn:	lea	40(a1),a1
	lea	160(a2),a2
	dbra	d3,.pr
	rts

;;; the blitter: the fill (one blit, the row above XORed in), the 4 planes (a blit each: the scratch box as the
;;; source, OR where the colour has the plane, AND NOT where not), the scratch box cleared (HOP 0, OP 0)
xf_blt:
	move.w	xgn,d1
	add.w	d1,d1
	moveq	#42,d4
	sub.w	d1,d4				; the scratch plane's YINC: 40 - (groups * 2 - 2)
	move.w	xgn,d1
	lsl.w	#3,d1
	move.w	#168,d5
	sub.w	d1,d5				; the screen's: 160 - (groups * 8 - 8)
	lea	$ffff8a20.w,a0			; SRC_XINC
	move.w	#2,(a0)+			; SRC_XINC
	move.w	d4,(a0)				; SRC_YINC
	move.w	xgn,$ffff8a36.w			; X_COUNT
	move.w	xrows,d3
	beq.s	.put
	move.l	xsrc,a1
	move.l	a1,$ffff8a24.w			; the fill: SRC the row above
	lea	40(a1),a1
	move.l	a1,$ffff8a32.w			; DST the row
	move.w	#2,$ffff8a2e.w			; DST_XINC
	move.w	d4,$ffff8a30.w			; DST_YINC
	move.w	d3,$ffff8a38.w			; Y_COUNT: rows - 1
	move.w	#$0206,$ffff8a3a.w		; HOP source, OP S XOR D
	move.w	#$c000,$ffff8a3c.w		; go
.put:	move.w	#8,$ffff8a2e.w			; DST_XINC: a plane's next group
	move.w	d5,$ffff8a30.w			; DST_YINC
	addq.w	#1,d3				; rows
	move.w	fcol,d6
	move.l	xdst,a2
	lea	$ffff8a24.w,a3			; SRC_ADDR
	lea	$ffff8a32.w,a4			; DST_ADDR
	lea	$ffff8a38.w,a5			; Y_COUNT
	lea	$ffff8a3a.w,a6			; HOP | OP
	moveq	#3,d7
.pl:	move.l	xsrc,(a3)
	move.l	a2,(a4)
	move.w	d3,(a5)
	move.w	#$0204,d0			; NOT S AND D ...
	lsr.w	#1,d6
	bcc.s	.op
	move.w	#$0207,d0			; ... or S OR D: this plane's in the colour
.op:	move.w	d0,(a6)
	move.w	#$c000,$ffff8a3c.w		; go
	addq.w	#2,a2
	dbra	d7,.pl
	move.l	xsrc,(a4)			; the scratch box cleared
	move.w	#2,$ffff8a2e.w			; DST_XINC
	move.w	d4,$ffff8a30.w			; DST_YINC
	move.w	d3,(a5)
	move.w	#$0000,(a6)			; HOP 0, OP 0
	move.w	#$c000,$ffff8a3c.w		; go
	rts

;;; d0-d3 = xa, ya, xb, yb: a pixel toggled a column (xa <= x < xb) in the scratch plane
xs_edge:
	cmp.w	d0,d2
	beq	.none
	bgt.s	.o
	exg	d0,d2
	exg	d1,d3
.o:	move.w	d2,d4
	sub.w	d0,d4				; dx
	move.w	d3,d5
	sub.w	d1,d5				; dy
	smi	d7
	bpl.s	.ps
	neg.w	d5
.ps:	moveq	#0,d2
	move.w	d5,d2
	divu	d4,d2
	moveq	#0,d3
	move.w	d2,d3
	swap	d3
	clr.w	d2
	divu	d4,d2
	move.w	d2,d3				; the step
	tst.b	d7
	beq.s	.pos
	neg.l	d3
.pos:	move.l	d3,d2
	lea	scratch,a3
	move.w	d0,d5
	lsr.w	#4,d5
	add.w	d5,d5
	add.w	d5,a3				; the column's word
	and.w	#15,d0
	add.w	d0,d0
	lea	bittab,a4
	move.w	0(a4,d0.w),d5			; the pixel
	move.w	d1,d0
	swap	d0
	move.w	#$8000,d0			; Y
	subq.w	#1,d4
	lea	ytab40,a4
.l:	move.l	d0,d7
	swap	d7
	add.w	d7,d7
	move.w	0(a4,d7.w),d7
	eor.w	d5,0(a3,d7.w)
	add.l	d2,d0
	ror.w	#1,d5
	bcc.s	.n
	addq.w	#2,a3
.n:	dbra	d4,.l
.none:	rts

;;; ---- the torus's status lines
torus_status:
	lea	tline,a0
	move.w	fill,d0
	lsl.w	#3,d0
	lea	txt_fill,a1
	add.w	d0,a1
	lea	%d(a0),a2
	moveq	#7,d0
.f:	move.b	(a1)+,(a2)+
	dbra	d0,.f
	move.w	objn,d0
	lea	tline+%d,a0
	moveq	#2,d1
	bsr	putnum
	bsr	cube_status_nums		; the second row: the cube's (VBL, FPS, frame)
	lea	cbline+40,a0
	lea	tline+40,a1
	moveq	#39,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	lea	tline,a3
	bra	draw_text
''' % (REC, NFR - 1, NU * NV, REC, OFF_N, OFF_F, OFF_BOX, OFF_BOX + 4, F_FILL, F_FACES)

def torus_data(a, words, bytes_):
    F = frames()
    a('\t.even')
    a('tfilltab:\tdc.l\tfill_span_cpu,fill_span_blt,fill_xorf_cpu,fill_xorf_blt,fill_span_cpu,fill_span_blt,fill_pat_cpu,fill_pat_blt,fill_span_cpu,fill_span_blt' + ',fill_shade' * 16)
    words('ytab40', [y * 40 for y in range(200)], 20)
    a("tline:\tdc.b\t'%s'\n\tdc.b\t'%s'" % (R1, ' ' * 40))
    a('\t.even')
    rec = records(F)
    a('torusdat:')
    for i in range(0, len(rec), 32):
        a('\tdc.b\t' + ','.join(str(b) for b in rec[i:i + 32]))
    rec = records(frames(big=True))
    a('btorusdat:')
    for i in range(0, len(rec), 32):
        a('\tdc.b\t' + ','.join(str(b) for b in rec[i:i + 32]))
    return F

BSS = '''torf:	ds.w	1
xgn:	ds.w	1
xrows:	ds.w	1
xsrc:	ds.l	1
xdst:	ds.l	1
scratch:	ds.b	8000
'''
