"""The cube screen for gen.py: a precalculated rotating cube (corners, bounding box, visible faces and their lit
colours, visible edges: per frame), drawn in real time with a span filler (CPU / blitter) or an XOR filler (CPU /
blitter), the edges outlined with the line draw. Also the Python mirror of the fillers, for the tests.
(C) 2026 Francis C Bullen"""
import math
import numpy as np

NFR, REC = 256, 128
CX, CY, FOV, DIST = 160, 111, 320, 7.0
VERTS = [(((i & 1) * 2 - 1), ((i >> 1 & 1) * 2 - 1), ((i >> 2 & 1) * 2 - 1)) for i in range(8)]
FACES = []                                                   # 6 faces: (axis, sign), corners in order round the face
for axis in range(3):
    for sign in (0, 1):
        o = [a for a in range(3) if a != axis]
        cyc = [(0, 0), (1, 0), (1, 1), (0, 1)]
        idx = [(sign << axis) | (u << o[0]) | (v << o[1]) for u, v in cyc]
        FACES.append((axis, sign * 2 - 1, idx))
LIGHT = np.array([-0.45, -0.6, -0.66]); LIGHT /= np.linalg.norm(LIGHT)

def rot(f):
    a, b, c = (2 * math.pi * f / NFR * k for k in (1, 2, 1))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

BIG_FOV = 396                                                # the big cube: as big as the 176 rows allow

def rot_big(f):
    """the big cube: a turn about the upright, tilted towards the viewer (so its height stays near the screen's)"""
    b = 2 * math.pi * f / NFR * 2; a = 0.45
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    return Rx @ Ry

def frames(big=False):
    out = []
    for f in range(NFR):
        R = rot_big(f) if big else rot(f)
        P = [R @ np.array(v, float) for v in VERTS]
        fov, cy = (BIG_FOV, CY) if big else (FOV, CY)
        if big:                                              # (centred on the view: rows 24-199)
            ys = [fov * p[1] / (p[2] + DIST) for p in P]; cy = 111.5 - (max(ys) + min(ys)) / 2
        scr = [(int(round(CX + fov * p[0] / (p[2] + DIST))), int(round(cy + fov * p[1] / (p[2] + DIST)))) for p in P]
        faces = []
        for axis, sign, idx in FACES:
            n = np.zeros(3); n[axis] = sign; n = R @ n
            centre = sum(P[i] for i in idx) / 4
            cam = np.array([0, 0, -DIST]) - centre
            if n @ cam <= 0: continue
            lit = max(0.0, float(n @ LIGHT))                  # LIGHT: towards the light (up, left, the viewer's side)
            colour = int(min(12, max(1, 1 + round((1 - lit) * 10))))
            faces.append((colour, idx))
        edges = {}; ecol = {}
        for colour, idx in faces:
            for k in range(4):
                e = tuple(sorted((idx[k], idx[(k + 1) % 4])))
                edges[e] = edges.get(e, 0) ^ colour
                ecol[e] = min(ecol.get(e, 99), colour)          # the outline: the lighter face's colour
        xs = [x for x, y in scr]; ys = [y for x, y in scr]
        used = sorted({i for _, idx in faces for i in idx})
        x0 = min(scr[i][0] for i in used); x1 = max(scr[i][0] for i in used)
        y0 = min(scr[i][1] for i in used); y1 = max(scr[i][1] for i in used)
        out.append(dict(v=scr, faces=faces, edges=sorted(edges.items()), ecol=ecol, box=(x0 >> 4, x1 >> 4, y0, y1)))
        assert 0 <= x0 and x1 <= 319 and 24 <= y0 and y1 <= 199, (f, x0, x1, y0, y1)
    return out

def face_id(idx):
    for k, (_, _, fidx) in enumerate(FACES):
        if set(fidx) == set(idx): return k
    raise ValueError(idx)

def records(F):
    b = bytearray()
    for fr in F:
        r = bytearray(REC)
        for i, (x, y) in enumerate(fr['v']): r[i * 4:i * 4 + 4] = x.to_bytes(2, 'big') + y.to_bytes(2, 'big')
        for k, v in enumerate(fr['box']): r[32 + k * 2:34 + k * 2] = v.to_bytes(2, 'big')
        r[40:42] = len(fr['faces']).to_bytes(2, 'big')
        for k, (c, idx) in enumerate(fr['faces']): r[42 + k * 6:48 + k * 6] = bytes([c, face_id(idx)] + idx)   # (+1: the face, for the stencil's image)
        r[60:62] = len(fr['edges']).to_bytes(2, 'big')
        for k, ((a, bb), m) in enumerate(fr['edges']): r[62 + k * 4:66 + k * 4] = bytes([a, bb, m, fr['ecol'][(a, bb)]])
        b += r
    return bytes(b)

# ---------------------------------------------------------------- the Python mirror of the fillers (as the asm)
def _row_masked(S, y, g, m, c):
    for p in range(4):
        cv = 0xffff if c >> p & 1 else 0
        w = int(S.p[p, y, g]); S.p[p, y, g] = w ^ ((w ^ cv) & m)

def span_fill(S, fr):
    for c, idx in fr['faces']:
        pts = [fr['v'][i] for i in idx]; nc = len(pts)
        ys = [p[1] for p in pts]; y0, y1 = min(ys), max(ys)
        L = {y: 0x7fff for y in range(y0, y1 + 1)}; R = {y: -1 for y in range(y0, y1 + 1)}
        for k in range(nc):
            (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % nc]
            if yb < ya: xa, ya, xb, yb = xb, yb, xa, ya
            dy = yb - ya
            if dy == 0:
                for x in (xa, xb): L[ya] = min(L[ya], x); R[ya] = max(R[ya], x)
                continue
            dx = xb - xa; adx = abs(dx); q, r = divmod(adx, dy); fr_ = (r << 16) // dy
            step = (q << 16) | fr_
            if dx < 0: step = -step
            X = (xa << 16) | 0x8000
            for y in range(ya, yb + 1):
                x = (X >> 16) & 0xffff
                if x >= 0x8000: x -= 0x10000
                L[y] = min(L[y], x); R[y] = max(R[y], x); X = (X + step) & 0xffffffff
        for y in range(y0, y1 + 1):
            l, r = L[y], R[y]; gl, gr = l >> 4, r >> 4
            ml = 0xffff >> (l & 15); mr = (0xffff << (15 - (r & 15))) & 0xffff
            if gl == gr: _row_masked(S, y, gl, ml & mr, c)
            else:
                _row_masked(S, y, gl, ml, c)
                for g in range(gl + 1, gr):
                    for p in range(4): S.p[p, y, g] = 0xffff if c >> p & 1 else 0
                _row_masked(S, y, gr, mr, c)

def stencil_fill(S, fr, imgs):
    """the stencil fill: each face's spans (as span_fill's) copied from its image (imgs: stencil_art.images(), placed at
    X0, Y0 on the screen)"""
    import stencil_art as SA
    planes = [SA.planes(im) for im in imgs]
    for c, idx in fr['faces']:
        P = planes[face_id(idx)]
        T = type('T', (), {})(); T.p = np.zeros((4, 200, 20), np.uint16)
        span_fill(T, dict(v=fr['v'], faces=[(15, idx)]))           # the face's mask: all 4 planes set where it is
        m = T.p[0]
        full = np.zeros((4, 200, 20), np.uint16); full[:, SA.Y0:SA.Y0 + SA.H, SA.X0 // 16:(SA.X0 + SA.W) // 16] = P
        S.p[:] = (S.p & ~m) | (full & m)

def _pattern():
    """16 x 16, fixed to the screen: diamonds"""
    out = []
    for r in range(16):
        w = 0
        for x in range(16):
            if abs((x % 8) - 3.5) + abs((r % 8) - 3.5) < 3.6: w |= 0x8000 >> x
        out.append(w)
    return out
PAT = _pattern()

def pattern_fill(S, fr):
    """the pattern fill: each face's spans (as span_fill's), the face's colour where the pattern is set, 0 where not"""
    PW = np.array([PAT[y & 15] for y in range(200)], np.uint16)[:, None].repeat(20, 1)
    for c, idx in fr['faces']:
        T = type('T', (), {})(); T.p = np.zeros((4, 200, 20), np.uint16)
        span_fill(T, dict(v=fr['v'], faces=[(15, idx)]))
        m = T.p[0]
        for p in range(4):
            v = PW if c >> p & 1 else np.zeros_like(PW)
            S.p[p] = (S.p[p] & ~m) | (v & m)

def xor_fill(S, fr):
    for (a, b), m in fr['edges']:
        if not m: continue
        (xa, ya), (xb, yb) = fr['v'][a], fr['v'][b]
        if xa == xb: continue
        if xa > xb: xa, ya, xb, yb = xb, yb, xa, ya
        dx = xb - xa; dy = yb - ya; ady = abs(dy); q, r = divmod(ady, dx); step = (q << 16) | ((r << 16) // dx)
        if dy < 0: step = -step
        Y = (ya << 16) | 0x8000
        for x in range(xa, xb):
            y = (Y >> 16) & 0xffff
            for p in range(4):
                if m >> p & 1: S.p[p, y, x >> 4] ^= 0x8000 >> (x & 15)
            Y = (Y + step) & 0xffffffff
    gx0, gx1, y0, y1 = fr['box']
    for y in range(y0 + 1, y1 + 1):
        S.p[:, y, gx0:gx1 + 1] ^= S.p[:, y - 1, gx0:gx1 + 1]

# ---------------------------------------------------------------- the 68000 side
def xor_routines():
    out = []; names = ['0']
    for m in range(1, 16):
        names.append('xr_%d' % m)
        out.append('xr_%d:' % m)
        out.append('.l:\tmove.l\td0,d7\n\tswap\td7\n\tadd.w\td7,d7\n\tmove.w\t0(a4,d7.w),d7\t\t; the row')
        for p in range(4):
            if m >> p & 1: out.append('\teor.w\td5,%d(a3,d7.w)\t\t; plane %d' % (2 * p, p))
        out.append('\tadd.l\td2,d0\n\tror.w\t#1,d5\n\tbcc.s\t.n\n\taddq.w\t#8,a3\n.n:\tdbra\td4,.l\n\trts')
    return '\n'.join(out), names

R1 = 'CUBE   FILL SPAN CPU   EDGES CPU        '
R2 = 'VBL 0  FPS 00  FR 00000  C/F/B: SWITCH  '
assert len(R1) == 40 and len(R2) == 40
F_FILL, F_EDGE = R1.index('SPAN'), R1.index('EDGES ') + 6
F_VBL, F_FPS, F_FR = 40 + R2.index('VBL ') + 5, 40 + R2.index('FPS ') + 6, 40 + R2.index('FR ') + 8

def cube_asm():
    import stencil_art as SA
    xr, names = xor_routines()
    return (''';;; ---- the cube screen: the frame's precalculated corners, faces and edges (cubedat, %d bytes a frame);
;;;      the drawing is done here, each frame: the old box cleared, the faces filled, the edges outlined
cube_frame:
	move.w	cubef,d0
	addq.w	#1,cubef
	and.w	#255,cubef
	move.w	buf,d1
	add.w	d1,d1
	lea	cbfr,a0
	move.w	d0,0(a0,d1.w)			; (the frame in this buffer: for the tests)
	tst.w	live
	beq.s	.pc
	move.l	d7,-(sp)			; live: the 68000 works the frame out (gen_live.py) into lrec
	move.w	d0,d7
	bsr	live_cube
	move.l	(sp)+,d7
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
	move.l	a5,objv				; (the fillers' object: corners, faces)
	move.w	40(a5),objn
	pea	42(a5)
	move.l	(sp)+,objf
	bsr	cube_clear			; this buffer's previous cube
	move.l	cube,a5
	move.w	buf,d1
	lsl.w	#3,d1
	lea	cbbox,a0
	add.w	d1,a0
	move.l	32(a5),(a0)+			; its box, for the next clear: groups x0, x1
	move.l	36(a5),(a0)			; rows y0, y1
	move.w	buf,d1
	add.w	d1,d1
	lea	cbval,a0
	move.w	#1,0(a0,d1.w)
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	filltab,a0
	move.l	0(a0,d0.w),a0
	jsr	(a0)
	move.w	fill,d0
	btst	#0,d0
	beq.s	.nb
	bsr	blt_init			; (the line draw's registers and halftone back)
.nb:	bra	cube_edges

;;; the box of this buffer's previous cube cleared: the CPU, or (blitter fills) one blit, HOP 0 OP 0
cube_clear:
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
	move.w	d1,d4
	sub.w	d0,d4
	addq.w	#1,d4				; groups
	move.w	d3,d5
	sub.w	d2,d5
	addq.w	#1,d5				; rows
	add.w	d2,d2
	lea	ytab,a1
	move.l	drawscr,a0
	add.w	0(a1,d2.w),a0
	lsl.w	#3,d0
	add.w	d0,a0				; the first word
	move.w	fill,d0
	sub.w	#10,d0				; (the one-plane shaded fills, 10-15: plane 0 only)
	cmp.w	#6,d0
	blo.s	.one
	move.w	fill,d0
	btst	#0,d0
	bne.s	.blt
	move.w	d4,d6
	add.w	d6,d6
	subq.w	#1,d6				; longs - 1
	moveq	#0,d7
.r:	move.l	a0,a1
	move.w	d6,d0
.c:	move.l	d7,(a1)+
	dbra	d0,.c
	lea	160(a0),a0
	subq.w	#1,d5
	bne.s	.r
.none:	rts
.blt:	move.w	#2,$ffff8a2e.w			; DST_XINC
	move.w	d4,d0
	lsl.w	#3,d0
	move.w	#162,d1
	sub.w	d0,d1
	move.w	d1,$ffff8a30.w			; DST_YINC: the next row's first word
	lsl.w	#2,d4
	move.w	d4,$ffff8a36.w			; X_COUNT: all the words (4 planes)
	move.l	a0,$ffff8a32.w			; DST_ADDR
	move.w	d5,$ffff8a38.w			; Y_COUNT
	move.w	#$0000,$ffff8a3a.w		; HOP 0, OP 0: zeros
	move.w	#$c000,$ffff8a3c.w		; go (no skew)
	rts
.one:	btst	#0,d0				; one plane: the CPU a word a group, or a blit of plane 0's words
	bne.s	.ob
	moveq	#0,d7
.or:	move.l	a0,a1
	move.w	d4,d0
	subq.w	#1,d0
.oc:	move.w	d7,(a1)
	addq.w	#8,a1
	dbra	d0,.oc
	lea	160(a0),a0
	subq.w	#1,d5
	bne.s	.or
	rts
.ob:	move.w	#8,$ffff8a2e.w			; DST_XINC: plane 0's next word
	move.w	d4,d0
	subq.w	#1,d0
	lsl.w	#3,d0
	move.w	#160,d1
	sub.w	d0,d1
	move.w	d1,$ffff8a30.w			; DST_YINC
	move.w	d4,$ffff8a36.w			; X_COUNT
	move.l	a0,$ffff8a32.w
	move.w	d5,$ffff8a38.w
	move.w	#$0000,$ffff8a3a.w
	move.w	#$c000,$ffff8a3c.w
	rts

;;; ---- span fills: each visible face's edges stepped into a left / right table, then a row at a time
fill_span_cpu:
	moveq	#0,d0
	bra.s	fill_spn
fill_span_blt:
	moveq	#1,d0
fill_spn:
	clr.w	sppat
	bra.s	fill_span
;;; the pattern fills: the same spans, the face's colour through a 16 x 16 pattern fixed to the screen (pattab; colour 0
;;; where the pattern is clear): the CPU (each row's 4 plane words from the face's table, two planes a long), or a blit
;;; a span with the halftone RAM as the source - each row's 4 plane words put into it (HOP halftone, OP replace)
fill_pat_cpu:
	moveq	#0,d0
	bra.s	fill_pt
fill_pat_blt:
	moveq	#1,d0
fill_pt:
	move.w	#1,sppat
fill_span:
	move.w	d0,spblt
	move.w	objn,fcnt			; the object: its faces (in drawing order) and corners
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
	tst.w	sppat
	beq.s	.np
	bsr	pat_table			; (the pattern: the face's rows, a4 its first row's)
.np:	move.w	fymin,d1			; the rows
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
	move.w	fcol,d0
	tst.w	spblt
	bne.s	.blt
	lsl.w	#3,d0
	lea	collong,a3
	move.l	0(a3,d0.w),d4			; planes 0:1 of the colour
	move.l	4(a3,d0.w),d5			; planes 2:3
.rc:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	spanrow_cpu
	lea	160(a2),a2
	dbra	d3,.rc
	bra.s	.nx
.blt:	bsr	span_blt_colour
.rb:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	spanrow_blt
	lea	160(a2),a2
	dbra	d3,.rb
	bra.s	.nx
.pat:	tst.w	spblt
	bne.s	.pb
.pc:	movem.l	(a4)+,d4-d5			; the row's planes 0:1, 2:3
	cmp.l	#ptab+128,a4
	blo.s	.p1
	lea	ptab,a4
.p1:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	spanrow_cpu
	lea	160(a2),a2
	dbra	d3,.pc
	bra.s	.nx
.pb:	move.w	#$0103,$ffff8a3a.w		; HOP halftone, OP 3: replace
	move.w	#8,$ffff8a2e.w			; DST_XINC
.pr:	move.l	(a4)+,$ffff8a1a.w		; the row's plane words: halftone lines 13 (plane 0), 14 (1), 15 (2), 0 (3)
	move.w	(a4)+,$ffff8a1e.w
	move.w	(a4)+,$ffff8a00.w
	cmp.l	#ptab+128,a4
	blo.s	.p2
	lea	ptab,a4
.p2:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	spanrow_pblt
	lea	160(a2),a2
	dbra	d3,.pr
.nx:	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

;;; the face at fptr: its colour (fcol), its corners (x, y) and the first again (fvx), how many (fnv), the next
;;; face (fnext), its rows and columns. Faces: colour, 0, 4 corner numbers (objv: the corners) - or colour, $80 | n,
;;; then the n corners inline (x word, y byte)
face_corners:
	move.l	fptr,a4
	moveq	#0,d0
	move.b	(a4)+,d0
	move.w	d0,fcol
	moveq	#0,d1
	move.b	(a4)+,d1
	lea	fvx,a1
	tst.b	d1
	bmi.s	.inl
	move.l	objv,a5
	moveq	#4,d1
	move.w	d1,fnv
	moveq	#3,d1
.v:	moveq	#0,d0
	move.b	(a4)+,d0
	lsl.w	#2,d0
	move.l	0(a5,d0.w),(a1)+
	dbra	d1,.v
	bra.s	.cl
.inl:	and.w	#$7f,d1
	move.w	d1,fnv
	subq.w	#1,d1
.iv:	move.b	(a4)+,(a1)+			; x
	move.b	(a4)+,(a1)+
	clr.b	(a1)+				; y
	move.b	(a4)+,(a1)+
	dbra	d1,.iv
.cl:	move.l	a4,fnext
	move.l	fvx,(a1)			; the first again
	lea	fvx,a0
	movem.w	(a0)+,d4-d5			; x, y of the first
	move.w	d4,d6				; x min / max
	move.w	d4,d7
	move.w	d5,d2				; y min / max
	move.w	d5,d3
	move.w	fnv,d1
	subq.w	#2,d1
.m:	movem.w	(a0)+,d4-d5
	cmp.w	d6,d4
	bge.s	.m1
	move.w	d4,d6
.m1:	cmp.w	d7,d4
	ble.s	.m2
	move.w	d4,d7
.m2:	cmp.w	d2,d5
	bge.s	.m3
	move.w	d5,d2
.m3:	cmp.w	d3,d5
	ble.s	.m4
	move.w	d5,d3
.m4:	dbra	d1,.m
	movem.w	d2-d3/d6-d7,fymin		; fymin, fymax, fxmin, fxmax
	rts

;;; an edge (d0, d1)-(d2, d3) into spanl / spanr: an x a row, 16.16 from the top end (keeps a2)
span_edge:
	cmp.w	d1,d3
	bge.s	.o
	exg	d0,d2
	exg	d1,d3
.o:	lea	spanl,a0
	lea	spanr,a1
	move.w	d3,d4
	sub.w	d1,d4				; dy
	bne.s	.sl
	add.w	d1,d1				; flat: both ends on the row
	bsr.s	.put
	move.w	d2,d0
.put:	cmp.w	0(a0,d1.w),d0
	bge.s	.p1
	move.w	d0,0(a0,d1.w)
.p1:	cmp.w	0(a1,d1.w),d0
	ble.s	.p2
	move.w	d0,0(a1,d1.w)
.p2:	rts
.sl:	move.w	d2,d5
	sub.w	d0,d5				; dx
	smi	d6
	bpl.s	.ps
	neg.w	d5
.ps:	moveq	#0,d7
	move.w	d5,d7
	divu	d4,d7				; r : q
	moveq	#0,d3
	move.w	d7,d3
	swap	d3				; q << 16
	clr.w	d7
	divu	d4,d7				; (r << 16) / dy
	move.w	d7,d3				; the step
	tst.b	d6
	beq.s	.pos
	neg.l	d3
.pos:	swap	d0
	move.w	#$8000,d0			; X
	add.w	d1,d1
.l:	swap	d0
	cmp.w	0(a0,d1.w),d0
	bge.s	.a
	move.w	d0,0(a0,d1.w)
.a:	cmp.w	0(a1,d1.w),d0
	ble.s	.b
	move.w	d0,0(a1,d1.w)
.b:	swap	d0
	add.l	d3,d0
	addq.w	#2,d1
	dbra	d4,.l
	rts

;;; a span by the CPU: d0 = left x, d1 = right x, a2 = the row, d4 / d5 = the colour's planes 0:1 / 2:3
spanrow_cpu:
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
	move.w	d2,d7
	lsl.w	#3,d7
	add.w	d7,a3
	sub.w	d2,d6				; groups - 1
	bne.s	.multi
	and.w	d1,d0
	bra.s	masked
.multi:	bsr.s	masked
	subq.w	#2,d6				; the full groups - 1
	bmi.s	.last
.full:	move.l	d4,(a3)+
	move.l	d5,(a3)+
	dbra	d6,.full
.last:	move.w	d1,d0
;;; a group's 4 planes, the colour where the mask d0 is set: w ^= (w ^ colour) & mask, two planes at a time
masked:	move.w	d0,d7
	swap	d0
	move.w	d7,d0
	move.l	(a3),d7
	eor.l	d4,d7
	and.l	d0,d7
	eor.l	d7,(a3)+
	move.l	(a3),d7
	eor.l	d5,d7
	and.l	d0,d7
	eor.l	d7,(a3)+
	rts

;;; the blitter for a face's colour: the halftone's lines 0-3 (and 0, 15, 14, 13) are the planes' words, HOP
;;; halftone, OP replace, DST_XINC 8 (a plane's next group)
span_blt_colour:
	move.w	fcol,d0
	lea	$ffff8a00.w,a3
	moveq	#0,d6
	moveq	#0,d7
	btst	#0,d0
	beq.s	.c0
	moveq	#-1,d6
.c0:	move.w	d6,(a3)				; line 0: plane 0
	moveq	#0,d6
	btst	#1,d0
	beq.s	.c1
	moveq	#-1,d6
.c1:	move.w	d6,2(a3)			; lines 1 / 15: plane 1
	move.w	d6,30(a3)
	moveq	#0,d6
	btst	#2,d0
	beq.s	.c2
	moveq	#-1,d6
.c2:	move.w	d6,4(a3)			; lines 2 / 14: plane 2
	move.w	d6,28(a3)
	moveq	#0,d6
	btst	#3,d0
	beq.s	.c3
	moveq	#-1,d6
.c3:	move.w	d6,6(a3)			; lines 3 / 13: plane 3
	move.w	d6,26(a3)
	move.w	#$0103,$ffff8a3a.w		; HOP halftone, OP 3: replace
	move.w	#8,$ffff8a2e.w			; DST_XINC
	rts

;;; a span by the blitter: one blit, the rows are the 4 planes (Y_COUNT 4: DST_YINC back to the next plane's
;;; first word, the halftone line counter picking the plane's colour word); end masks clip the ends
spanrow_blt:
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
	move.w	d2,d7
	lsl.w	#3,d7
	add.w	d7,a3
	move.l	a3,$ffff8a32.w			; DST_ADDR
	sub.w	d2,d6				; groups - 1
	bne.s	.multi
	and.w	d1,d0
	move.w	d0,$ffff8a28.w			; ENDMASK1
	move.w	#1,$ffff8a36.w			; X_COUNT
	move.w	#2,$ffff8a30.w			; DST_YINC: the next plane (line 0, 1, 2, 3)
	bra.s	.go
.multi:	move.w	d0,$ffff8a28.w			; ENDMASK1
	move.w	d1,$ffff8a2c.w			; ENDMASK3
	move.w	d6,d7
	addq.w	#1,d7
	move.w	d7,$ffff8a36.w			; X_COUNT: the groups
	lsl.w	#3,d6
	moveq	#2,d7
	sub.w	d6,d7
	move.w	d7,$ffff8a30.w			; DST_YINC < 0: lines 0, 15, 14, 13
.go:	move.w	#4,$ffff8a38.w			; Y_COUNT: the 4 planes
	move.b	#$c0,$ffff8a3c.w		; BUSY | HOG, halftone line 0: go
	rts

;;; a pattern span by the blitter: as spanrow_blt, but from plane 3 back to plane 0 (DST_YINC < 0 always, so the
;;; halftone lines 0, 15, 14, 13 are planes 3, 2, 1, 0: the 4 words put there for the row)
spanrow_pblt:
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
	lea	6(a2),a3			; (plane 3)
	move.w	d2,d7
	lsl.w	#3,d7
	add.w	d7,a3
	move.l	a3,$ffff8a32.w			; DST_ADDR
	sub.w	d2,d6				; groups - 1
	bne.s	.multi
	and.w	d1,d0
	move.w	d0,$ffff8a28.w			; ENDMASK1
	move.w	#1,$ffff8a36.w			; X_COUNT
	move.w	#-2,$ffff8a30.w			; DST_YINC: the plane before
	bra.s	.go
.multi:	move.w	d0,$ffff8a28.w			; ENDMASK1
	move.w	d1,$ffff8a2c.w			; ENDMASK3
	move.w	d6,d7
	addq.w	#1,d7
	move.w	d7,$ffff8a36.w			; X_COUNT: the groups
	lsl.w	#3,d6
	moveq	#-2,d7
	sub.w	d6,d7
	move.w	d7,$ffff8a30.w			; DST_YINC: back to the plane before's first group
.go:	move.w	#4,$ffff8a38.w			; Y_COUNT: the 4 planes
	move.b	#$c0,$ffff8a3c.w		; BUSY | HOG, halftone line 0: go
	rts

;;; the face's pattern rows (ptab: 16 rows x the 4 planes' words - the pattern where the colour has the plane, else 0);
;;; a4 = the row of fymin (the pattern fixed to the screen)
pat_table:
	move.w	fcol,d0
	lea	pattab,a3
	lea	ptab,a4
	moveq	#15,d7
.r:	move.w	(a3)+,d1
	moveq	#0,d2
	btst	#0,d0
	beq.s	.z0
	move.w	d1,d2
.z0:	move.w	d2,(a4)+
	moveq	#0,d2
	btst	#1,d0
	beq.s	.z1
	move.w	d1,d2
.z1:	move.w	d2,(a4)+
	moveq	#0,d2
	btst	#2,d0
	beq.s	.z2
	move.w	d1,d2
.z2:	move.w	d2,(a4)+
	moveq	#0,d2
	btst	#3,d0
	beq.s	.z3
	move.w	d1,d2
.z3:	move.w	d2,(a4)+
	dbra	d7,.r
	move.w	fymin,d0
	and.w	#15,d0
	lsl.w	#3,d0
	lea	ptab,a4
	add.w	d0,a4
	rts

;;; ---- stencil fills: each face a window onto its own image (stenimg: 6 images, 192 x 168, in the screen's layout,
;;;      96 bytes a row, fixed on the screen at x %(SX)d, y %(SY)d). The face's spans as the span fill's; each row's words
;;;      copied from the image under the end masks - the CPU (two planes a long), or a blit a span (the 4 planes as 4 rows,
;;;      HOP source, OP replace)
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
	move.w	#8,$ffff8a20.w			; SRC_XINC: a plane's next group
	move.w	#8,$ffff8a2e.w			; DST_XINC
	move.w	#-1,$ffff8a2a.w			; ENDMASK2
	move.w	#$0203,$ffff8a3a.w		; HOP source, OP 3: replace
	clr.b	$ffff8a3d.w			; no skew (the image is on the screen's words)
.face:	move.l	fptr,a4
	moveq	#0,d0
	move.b	1(a4),d0			; the face: its image
	lsl.w	#2,d0
	lea	stenimg_tab,a0
	move.l	0(a0,d0.w),simg
	bsr	face_corners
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
	move.w	d1,d0
	sub.w	#%(SY)d,d0
	mulu	#%(SROW)d,d0
	add.l	simg,d0
	sub.l	#%(SX8)d,d0			; (so that group g is at g * 8, as on the screen)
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
	lea	160(a2),a2
	lea	%(SROW)d(a4),a4
	dbra	d3,.rc
	bra.s	.nx
.rb:	move.w	(a0)+,d0
	move.w	(a1)+,d1
	bsr	stenrow_blt
	lea	160(a2),a2
	lea	%(SROW)d(a4),a4
	dbra	d3,.rb
.nx:	move.l	fnext,fptr
	subq.w	#1,fcnt
	bne	.face
.done:	rts

;;; a span's ends: d0 = left x, d1 = right x -> d0 / d1 their masks, d2 the first group, d6 groups - 1 (and the flags),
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
	lsl.w	#3,d7
	move.l	a2,a3
	add.w	d7,a3
	move.l	a4,a5
	add.w	d7,a5
	sub.w	d2,d6
	rts

;;; a span by the CPU: the image's words where the masks are set, two planes a long
stenrow_cpu:
	bsr.s	sten_ends
	bne.s	.multi
	and.w	d1,d0
	bra.s	smasked
.multi:	bsr.s	smasked
	subq.w	#2,d6				; the full groups - 1
	bmi.s	.last
.full:	move.l	(a5)+,(a3)+
	move.l	(a5)+,(a3)+
	dbra	d6,.full
.last:	move.w	d1,d0
;;; a group's 4 planes from the image where the mask d0 is set: w ^= (w ^ image) & mask
smasked:
	move.w	d0,d7
	swap	d0
	move.w	d7,d0
	move.l	(a5)+,d7
	move.l	(a3),d4
	eor.l	d4,d7
	and.l	d0,d7
	eor.l	d7,(a3)+
	move.l	(a5)+,d7
	move.l	(a3),d4
	eor.l	d4,d7
	and.l	d0,d7
	eor.l	d7,(a3)+
	rts

;;; a span by the blitter: one blit, the 4 planes as 4 rows (YINC back to the next plane's first group), the image as
;;; the source on the same words
stenrow_blt:
	bsr.s	sten_ends
	move.l	a5,$ffff8a24.w			; SRC_ADDR
	move.l	a3,$ffff8a32.w			; DST_ADDR
	tst.w	d6
	bne.s	.multi
	and.w	d1,d0
	move.w	d0,$ffff8a28.w			; ENDMASK1
	move.w	#1,$ffff8a36.w			; X_COUNT
	moveq	#2,d7				; YINC: the next plane
	bra.s	.go
.multi:	move.w	d0,$ffff8a28.w			; ENDMASK1
	move.w	d1,$ffff8a2c.w			; ENDMASK3
	move.w	d6,d7
	addq.w	#1,d7
	move.w	d7,$ffff8a36.w			; X_COUNT: the groups
	lsl.w	#3,d6
	moveq	#2,d7
	sub.w	d6,d7				; YINC < 0: back to the next plane's first group
.go:	move.w	d7,$ffff8a22.w			; SRC_YINC
	move.w	d7,$ffff8a30.w			; DST_YINC
	move.w	#4,$ffff8a38.w			; Y_COUNT: the 4 planes
	move.b	#$c0,$ffff8a3c.w		; BUSY | HOG: go
	rts

;;; ---- XOR fills: each edge toggles one pixel a column (x0 <= x < x1) in the planes of the XOR of its faces'
;;;      colours, then each row XORs the one above into it, down the box (the CPU, or one blit)
fill_xor_cpu:
	bsr	xor_edges
	move.l	cube,a5
	movem.w	32(a5),d0-d3			; groups x0, x1, rows y0, y1
	sub.w	d0,d1
	addq.w	#1,d1
	add.w	d1,d1
	subq.w	#1,d1				; longs - 1
	sub.w	d2,d3				; the rows below y0
	beq.s	.done
	subq.w	#1,d3
	addq.w	#1,d2
	add.w	d2,d2
	lea	ytab,a0
	move.l	drawscr,a1
	add.w	0(a0,d2.w),a1
	lsl.w	#3,d0
	add.w	d0,a1
.r:	move.l	a1,a0
	move.w	d1,d4
.c:	move.l	-160(a0),d0
	eor.l	d0,(a0)+
	dbra	d4,.c
	lea	160(a1),a1
	dbra	d3,.r
.done:	rts

fill_xor_blt:
	bsr	xor_edges
	move.l	cube,a5
	movem.w	32(a5),d0-d3
	sub.w	d0,d1
	addq.w	#1,d1				; groups
	sub.w	d2,d3				; the rows below y0
	beq.s	.done
	add.w	d2,d2
	lea	ytab,a0
	move.l	drawscr,a1
	add.w	0(a0,d2.w),a1
	lsl.w	#3,d0
	add.w	d0,a1
	move.l	a1,$ffff8a24.w			; SRC_ADDR: the row above (already filled: the blitter goes in order)
	lea	160(a1),a1
	move.l	a1,$ffff8a32.w			; DST_ADDR
	move.w	#2,$ffff8a20.w			; SRC_XINC
	move.w	#2,$ffff8a2e.w			; DST_XINC
	move.w	d1,d0
	lsl.w	#3,d0
	move.w	#162,d4
	sub.w	d0,d4
	move.w	d4,$ffff8a22.w			; SRC_YINC
	move.w	d4,$ffff8a30.w			; DST_YINC
	lsl.w	#2,d1
	move.w	d1,$ffff8a36.w			; X_COUNT: all the words
	move.w	d3,$ffff8a38.w			; Y_COUNT
	move.w	#$0206,$ffff8a3a.w		; HOP source, OP 6: S XOR D
	move.w	#$c000,$ffff8a3c.w		; go (no skew)
.done:	rts

xor_edges:
	move.l	cube,a5
	move.w	60(a5),ecnt
	beq	.done
	lea	62(a5),a4
	move.l	a4,eptr
.e:	move.l	eptr,a4
	move.l	cube,a5
	moveq	#0,d6
	move.b	2(a4),d6			; the planes to toggle
	beq.s	.nx
	moveq	#0,d0
	move.b	(a4),d0
	lsl.w	#2,d0
	moveq	#0,d2
	move.b	1(a4),d2
	lsl.w	#2,d2
	movem.w	0(a5,d0.w),d0-d1
	movem.w	0(a5,d2.w),d2-d3
	bsr	xor_edge
.nx:	addq.l	#4,eptr
	subq.w	#1,ecnt
	bne.s	.e
.done:	rts

;;; d0-d3 = xa, ya, xb, yb, d6 = the planes (1-15): a pixel toggled a column, x from xa to xb - 1
xor_edge:
	cmp.w	d0,d2
	beq	.none
	bgt.s	.o
	exg	d0,d2
	exg	d1,d3
.o:	move.w	d2,d4
	sub.w	d0,d4				; dx: the columns
	move.w	d3,d5
	sub.w	d1,d5				; dy
	smi	d7
	bpl.s	.ps
	neg.w	d5
.ps:	moveq	#0,d2
	move.w	d5,d2
	divu	d4,d2				; r : q
	moveq	#0,d3
	move.w	d2,d3
	swap	d3
	clr.w	d2
	divu	d4,d2
	move.w	d2,d3				; the step (16.16)
	tst.b	d7
	beq.s	.pos
	neg.l	d3
.pos:	move.l	d3,d2
	move.l	drawscr,a3
	move.w	d0,d5
	lsr.w	#4,d5
	lsl.w	#3,d5
	add.w	d5,a3				; the column's group
	and.w	#15,d0
	add.w	d0,d0
	lea	bittab,a4
	move.w	0(a4,d0.w),d5			; the pixel
	move.w	d1,d0
	swap	d0
	move.w	#$8000,d0			; Y
	subq.w	#1,d4
	lea	ytab,a4
	add.w	d6,d6
	add.w	d6,d6
	lea	xor_kinds,a0
	move.l	0(a0,d6.w),a0
	jmp	(a0)
.none:	rts

%s

;;; ---- the outlines: the visible edges in their faces' colour, by the current line method
cube_edges:
	cmp.w	#10,fill			; (the shaded fills: no outline)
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
	cmp.w	#2,d5
	bhs.s	.c
	moveq	#1,d4				; (the stencils: white)
.c:	movem.l	d7/a4-a5,-(sp)
	bsr	line
	movem.l	(sp)+,d7/a4-a5
	addq.w	#4,a4
	dbra	d7,.e
.done:	rts

;;; ---- the cube's status lines
cube_status:
	lea	cbline,a0
	move.w	fill,d0
	lsl.w	#3,d0
	lea	txt_fill,a1
	add.w	d0,a1
	lea	%d(a0),a2
	moveq	#7,d0
.f:	move.b	(a1)+,(a2)+
	dbra	d0,.f
	lea	txt_cpu,a1
	move.w	mode,d0
	lsl.w	#3,d0
	add.w	d0,a1
	tst.b	hasblt
	bne.s	.hb
	lea	txt_nob,a1
.hb:	lea	%d(a0),a2
	moveq	#7,d0
.m:	move.b	(a1)+,(a2)+
	dbra	d0,.m
	bsr.s	cube_status_nums
	lea	cbline,a3
	bra	draw_text
;;; the second row's numbers (VBLs a frame, frames a second, the frame), in cbline
cube_status_nums:
	move.w	vblper,d0
	cmp.w	#9,d0
	bls.s	.v
	moveq	#9,d0
.v:	lea	cbline+%d,a0
	moveq	#1,d1
	bsr	putnum
	move.w	fps,d0
	lea	cbline+%d,a0
	moveq	#2,d1
	bsr	putnum
	move.w	frames+2,d0
	lea	cbline+%d,a0
	moveq	#5,d1
	bra	putnum
''').replace('%(SX)d', str(SA.X0)).replace('%(SY)d', str(SA.Y0)).replace('%(SROW)d', str(SA.W // 2)).replace(
        '%(SX8)d', str(SA.X0 // 2)) % (REC, xr, F_FILL, F_EDGE, F_VBL, F_FPS, F_FR)

def cube_data(a, words, bytes_):
    F = frames()
    _, names = xor_routines()
    a('\t.even')
    a('xor_kinds:\tdc.l\t0,' + ','.join(names[1:]))
    a('filltab:\tdc.l\tfill_span_cpu,fill_span_blt,fill_xor_cpu,fill_xor_blt,fill_sten_cpu,fill_sten_blt,fill_pat_cpu,fill_pat_blt,fill_span_cpu,fill_span_blt' + ',fill_shade' * 16)
    words('pattab', PAT, 16)
    cl = []
    for c in range(16):
        p = [0xffff if c >> k & 1 else 0 for k in range(4)]
        cl += [p[0], p[1], p[2], p[3]]
    words('collong', cl, 4)
    a("txt_fill:\tdc.b\t'SPAN CPU','SPAN BLT','XOR CPU ','XOR BLT ','STEN CPU','STEN BLT','PATT CPU','PATT BLT','BLOCK   ','BLOCK PT'")
    import gen_shade
    a('\tdc.b\t' + ','.join("'%s'" % t for t in gen_shade.TXT))
    a("cbline:\tdc.b\t'%s'\n\tdc.b\t'%s'" % (R1, R2))
    a('\t.even')
    import stencil_art as SA                                     # the stencils' images: the screen's layout (a row: groups of 4 planes)
    import gen_road
    words('stenpal', [gen_road.ste(c) for c in SA.PAL], 16)
    a('stenimg_tab:\tdc.l\t' + ','.join('stenimg+%d' % (k * SA.W // 2 * SA.H) for k in range(6)))
    a('stenimg:')
    for im in SA.images():
        P = SA.planes(im)                                         # [plane][row][word]
        for y in range(SA.H):
            a('\tdc.w\t' + ','.join('$%04x' % int(P[p, y, g]) for g in range(SA.W // 16) for p in range(4)))
    rec = records(F)
    a('cubedat:')
    for i in range(0, len(rec), 32):
        a('\tdc.b\t' + ','.join(str(b) for b in rec[i:i + 32]))
    rec = records(frames(big=True))
    a('bcubedat:')
    for i in range(0, len(rec), 32):
        a('\tdc.b\t' + ','.join(str(b) for b in rec[i:i + 32]))
    return F

BSS = '''scene:	ds.w	1
big:	ds.w	1
live:	ds.w	1
simg:	ds.l	1
fill:	ds.w	1
cubef:	ds.w	1
cube:	ds.l	1
cbfr:	ds.w	2
cbval:	ds.w	2
cbbox:	ds.w	8
spblt:	ds.w	1
sppat:	ds.w	1
ptab:	ds.w	64				; the face's pattern rows (16 x 4 planes)
fcnt:	ds.w	1
fptr:	ds.l	1
fcol:	ds.w	1
ecnt:	ds.w	1
eptr:	ds.l	1
fvx:	ds.w	20				; (up to 9 corners and the first again)
fymin:	ds.w	1				; (in this order: face_corners stores them together)
fymax:	ds.w	1
fxmin:	ds.w	1
fxmax:	ds.w	1
objv:	ds.l	1
objn:	ds.w	1
objf:	ds.l	1
spanl:	ds.w	200
spanr:	ds.w	200
'''
