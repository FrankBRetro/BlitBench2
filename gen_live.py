"""Live 3D: the cube and the torus (normal and big) worked out by the 68000 every frame - no precalculated frames.
The same per-frame record the precalculated views read (gen_cube / gen_torus: corners, box, visible faces with their
lit colours, the cube's edges), built in lrec, so the drawing that follows is the very same code: the difference in
frame rate is the maths alone. Shared by the STE (gen.py) and the Amiga (amiga/gen_ami.py): plain 68000, no hardware.

The maths, fixed point: a 1024-entry sine table (2.14); the rotation matrix from 3 angles (muls, >> 14); the cube's
corners from the matrix's columns (+/-: a unit cube needs no multiplies); the torus's 96 corners by the matrix
(9 muls each); perspective (muls by the field of view, divs by the depth); the cube's faces seen when their normal
(a column of the matrix) points at the eye, the torus's by the sign of the projected diagonals' cross product
(2 muls); lighting by the normal's dot product with the light (the torus: the light turned into the object's own
axes once a frame, then 3 muls a face); the torus's faces sorted far to near (an insertion sort on their depths).
The Python mirror below does the same integer sums, step for step, for the tests.
(C) 2026 The Blitter Syndicate"""
import math
import gen_cube as G, gen_torus as T

ONE = 16384                                                  # 2.14
SIN = [int(round(math.sin(2 * math.pi * i / 1024) * ONE)) for i in range(1024)]
def s(i): return SIN[i & 1023]
def c(i): return SIN[(i + 256) & 1023]
def m14(a, b): return (a * b) >> 14                          # muls, asl.l #2, swap: floor
def trunc_div(n, d):
    q = abs(n) // abs(d)
    return q if (n >= 0) == (d >= 0) else -q
DIST = 7 * ONE
LIGHT = [int(round(v * ONE)) for v in G.LIGHT]              # (the same light: towards it)
BIG_CUBE_A = 0.45; BIG_TOR_A = 1.2
CA45, SA45 = int(round(math.cos(BIG_CUBE_A) * ONE)), int(round(math.sin(BIG_CUBE_A) * ONE))
TOR_A0 = int(round(0.6 / (2 * math.pi) * 1024))            # the torus's tilt (0.6 rad): a table step
BTOR_A0 = int(round(BIG_TOR_A / (2 * math.pi) * 1024))       # the big torus's (1.2 rad)
CUBE_EDGES = []                                              # the 12 edges (sorted), with their two faces
for a in range(8):
    for b in range(a + 1, 8):
        fs = [k for k, (_, _, idx) in enumerate(G.FACES) if a in idx and b in idx]
        if len(fs) == 2:
            CUBE_EDGES.append((a, b, fs[0], fs[1]))
assert len(CUBE_EDGES) == 12
TV, TFI, TN = [], [], []                                     # the torus: corners, faces, normals (2.14)
_V, _Fc = T.geometry()
for p in _V: TV.append([int(round(x * ONE)) for x in p])
for idx, n in _Fc: TFI.append(idx); TN.append([int(round(x * ONE)) for x in n])

def proj(px, py, pz, fov):
    den = (pz + DIST) >> 3
    return trunc_div((fov * px) >> 3, den), trunc_div((fov * py) >> 3, den)

def mat_cube(f):
    """the cube: Rz(f) Ry(2f) Rx(f) (the precalculated cube's turn: 2 pi f / 256 an index of 4)"""
    sa, ca, sb, cb, sc, cc = s(4 * f), c(4 * f), s(8 * f), c(8 * f), s(4 * f), c(4 * f)
    sbsa, sbca, cbsa, cbca = m14(sb, sa), m14(sb, ca), m14(cb, sa), m14(cb, ca)
    return [m14(cc, cb), m14(cc, sbsa) - m14(sc, ca), m14(cc, sbca) + m14(sc, sa),
            m14(sc, cb), m14(sc, sbsa) + m14(cc, ca), m14(sc, sbca) - m14(cc, sa),
            -sb, cbsa, cbca]
def mat_bigcube(f):
    """the big cube: Rx(0.45) Ry(2 pi f / 256 x 2)"""
    sb, cb = s(8 * f), c(8 * f)
    return [cb, 0, sb, m14(SA45, sb), CA45, -m14(SA45, cb), -m14(CA45, sb), SA45, m14(CA45, cb)]
def mat_torus(f):
    """the torus: Ry(t) Rx(t + 0.6), t = 2 pi f / 128"""
    sa, ca, sb, cb = s(8 * f + TOR_A0), c(8 * f + TOR_A0), s(8 * f), c(8 * f)
    return [cb, m14(sb, sa), m14(sb, ca), 0, ca, -sa, -sb, m14(cb, sa), m14(cb, ca)]
def big_tor_ai(f): return BTOR_A0 + ((s(8 * f) * 20) >> 14)
def mat_bigtorus(f):
    """the big torus: Rx(1.2 + 0.12 sin t) Rz(t)"""
    ai = big_tor_ai(f); sa, ca, sc, cc = s(ai), c(ai), s(8 * f), c(8 * f)
    return [cc, -sc, 0, m14(ca, sc), m14(ca, cc), -sa, m14(sa, sc), m14(sa, cc), ca]

def cube(f, big=False):
    """the live cube's frame f: (record bytes, frame dict as gen_cube's)"""
    M = mat_bigcube(f) if big else mat_cube(f)
    fov = G.BIG_FOV if big else G.FOV
    P = []
    for (x, y, z) in G.VERTS:
        P.append([x * M[0] + y * M[1] + z * M[2], x * M[3] + y * M[4] + z * M[5], x * M[6] + y * M[7] + z * M[8]])
    Q = [proj(px, py, pz, fov) for px, py, pz in P]
    cy = (223 - (min(q[1] for q in Q) + max(q[1] for q in Q))) >> 1 if big else G.CY
    v = [(G.CX + qx, cy + qy) for qx, qy in Q]
    faces = []; vis = {}
    for k, (axis, sign, idx) in enumerate(G.FACES):
        n = [sign * M[axis], sign * M[3 + axis], sign * M[6 + axis]]
        if not n[2] * 7 < -ONE: continue
        lit = (n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2]) >> 14
        col = 1 + (((ONE - max(0, lit)) * 10 + 8192) >> 14)
        faces.append((col, idx)); vis[k] = col
    edges = []; ecol = {}
    for a, b, fa, fb in CUBE_EDGES:
        if fa not in vis and fb not in vis: continue
        m = vis.get(fa, 0) ^ vis.get(fb, 0)
        edges.append(((a, b), m)); ecol[(a, b)] = min(vis[k] for k in (fa, fb) if k in vis)
    used = sorted({i for _, idx in faces for i in idx})
    box = (min(v[i][0] for i in used) >> 4, max(v[i][0] for i in used) >> 4, min(v[i][1] for i in used), max(v[i][1] for i in used))
    fr = dict(v=v, faces=faces, edges=edges, ecol=ecol, box=box)
    return G.records([fr]), fr

def torus(f, big=False):
    M = mat_bigtorus(f) if big else mat_torus(f)
    fov = T.BIG_FOV if big else T.FOV
    P = [[(M[0] * x + M[1] * y + M[2] * z) >> 14, (M[3] * x + M[4] * y + M[5] * z) >> 14, (M[6] * x + M[7] * y + M[8] * z) >> 14]
         for x, y, z in TV]
    Q = [proj(px, py, pz, fov) for px, py, pz in P]
    cy = (223 - (min(q[1] for q in Q) + max(q[1] for q in Q))) >> 1 if big else T.CY
    v = [(T.CX + qx, cy + qy) for qx, qy in Q]
    L = [(M[0 + j] * LIGHT[0] + M[3 + j] * LIGHT[1] + M[6 + j] * LIGHT[2]) >> 14 for j in range(3)]   # the light, turned back
    faces = []
    for idx, n in zip(TFI, TN):
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = (v[i] for i in idx)
        if not (x2 - x0) * (y3 - y1) - (y2 - y0) * (x3 - x1) < 0: continue
        lit = (n[0] * L[0] + n[1] * L[1] + n[2] * L[2]) >> 14
        col = 1 + (((ONE - max(0, lit)) * 11 + 8192) >> 14)
        col = min(13, col)
        z = (P[idx[0]][2] + P[idx[1]][2] + P[idx[2]][2] + P[idx[3]][2]) >> 2
        faces.append((z, col, idx))
    out = []                                                 # far first (the larger depth), stable
    for fc in faces:
        k = len(out)
        while k and out[k - 1][0] < fc[0]: k -= 1
        out.insert(k, fc)
    assert len(out) <= T.MAXF, len(out)
    faces = [(col, idx) for _, col, idx in out]
    used = sorted({i for _, idx in faces for i in idx})
    box = (min(v[i][0] for i in used) >> 4, max(v[i][0] for i in used) >> 4, min(v[i][1] for i in used), max(v[i][1] for i in used))
    fr = dict(v=v, faces=faces, box=box)
    return T.records([fr]), fr

# ---------------------------------------------------------------- the 68000 code
def _mul(dst, x, y):
    """dst = x * y >> 14 (x, y: words in memory or registers / immediates)"""
    return ['\tmove.w\t%s,%s' % (x, dst), '\tmuls\t%s,%s' % (y, dst), '\tasl.l\t#2,%s' % dst, '\tswap\t%s' % dst]

def asm():
    L = []
    a = L.append
    a(''';;; ======== live 3D (gen_live.py): no precalculated frames - the 68000's maths every frame, into lrec (the same
;;;          record the precalculated views read)
;;; d0 = the angle's table index -> d1 = sin, d2 = cos (2.14)
sincos:
	and.w	#1023,d0
	add.w	d0,d0
	lea	lsintab,a0
	move.w	0(a0,d0.w),d1
	add.w	#512,d0
	and.w	#2047,d0
	move.w	0(a0,d0.w),d2
	rts

;;; ---- the cube's matrix (lm: 9 words, row by row)
lv_mat_cube:
	move.w	d7,d0
	lsl.w	#2,d0				; a = c: 4f
	bsr	sincos
	move.w	d1,lsa
	move.w	d2,lca
	move.w	d7,d0
	lsl.w	#3,d0				; b: 8f
	bsr	sincos
	move.w	d1,lsb
	move.w	d2,lcb''')
    for dst, x, y in (('d3', 'lsb', 'lsa'), ('d4', 'lsb', 'lca'), ('d5', 'lcb', 'lsa'), ('d6', 'lcb', 'lca')):
        L.extend(_mul(dst, x, y))
    a('\tmovem.w\td3-d6,lsbsa\t\t\t; sb sa, sb ca, cb sa, cb ca')
    # m00 = cc cb; m01 = cc sbsa - sc ca; m02 = cc sbca + sc sa; m10 = sc cb; m11 = sc sbsa + cc ca; m12 = sc sbca - cc sa
    # (sc = sa, cc = ca: the same angle)
    def term(dst, x, y): L.extend(_mul(dst, x, y))
    term('d3', 'lca', 'lcb'); a('\tmove.w\td3,lm')
    term('d3', 'lca', 'lsbsa'); term('d4', 'lsa', 'lca'); a('\tsub.w\td4,d3'); a('\tmove.w\td3,lm+2')
    term('d3', 'lca', 'lsbca'); term('d4', 'lsa', 'lsa'); a('\tadd.w\td4,d3'); a('\tmove.w\td3,lm+4')
    term('d3', 'lsa', 'lcb'); a('\tmove.w\td3,lm+6')
    term('d3', 'lsa', 'lsbsa'); term('d4', 'lca', 'lca'); a('\tadd.w\td4,d3'); a('\tmove.w\td3,lm+8')
    term('d3', 'lsa', 'lsbca'); term('d4', 'lca', 'lsa'); a('\tsub.w\td4,d3'); a('\tmove.w\td3,lm+10')
    a('\tmove.w\tlsb,d3\n\tneg.w\td3\n\tmove.w\td3,lm+12\n\tmove.w\tlcbsa,lm+14\n\tmove.w\tlcbca,lm+16\n\trts')
    a('''
;;; the big cube's: Rx(0.45) Ry(8f)
lv_mat_bigcube:
	move.w	d7,d0
	lsl.w	#3,d0
	bsr	sincos				; d1 = sb, d2 = cb
	move.w	d2,lm
	clr.w	lm+2
	move.w	d1,lm+4
	move.w	#%d,d3
	muls	d1,d3
	asl.l	#2,d3
	swap	d3
	move.w	d3,lm+6				; sa sb
	move.w	#%d,lm+8			; ca
	move.w	#%d,d3
	muls	d2,d3
	asl.l	#2,d3
	swap	d3
	neg.w	d3
	move.w	d3,lm+10			; -sa cb
	move.w	#%d,d3
	muls	d1,d3
	asl.l	#2,d3
	swap	d3
	neg.w	d3
	move.w	d3,lm+12			; -ca sb
	move.w	#%d,lm+14			; sa
	move.w	#%d,d3
	muls	d2,d3
	asl.l	#2,d3
	swap	d3
	move.w	d3,lm+16			; ca cb
	rts
''' % (SA45, CA45, SA45, CA45, SA45, CA45))
    # the cube's corners: +/- the columns, then projected
    a(''';;; ---- the live cube: d7 = the frame (0-255), big -> lrec (corners, box, faces, edges: gen_cube's record)
live_cube:
	movem.l	d2-d7/a2-a6,-(sp)
	tst.w	big
	bne.s	.lvb
	bsr	lv_mat_cube
	move.w	#%d,lfov
	bra.s	.lvc
.lvb:	bsr	lv_mat_bigcube
	move.w	#%d,lfov
.lvc:	movem.w	llt_cube,d0-d2			; the light (as it is: the cube's faces' normals are the matrix's columns)
	movem.w	d0-d2,llt
	lea	lm,a1
	lea	lqv,a2				; the projected corners (x, y offsets), then the depths
''' % (G.FOV, G.BIG_FOV))
    for i, (x, y, z) in enumerate(G.VERTS):
        for comp in range(3):
            reg = ['d1', 'd2', 'd3'][comp]
            first = True
            for j, sgn in enumerate((x, y, z)):
                off = (3 * comp + j) * 2
                src = '%d(a1)' % off if off else '(a1)'
                if first:
                    a('\tmove.w\t%s,%s' % (src, reg))
                    if sgn < 0: a('\tneg.w\t%s' % reg)
                    first = False
                else:
                    a('\t%s.w\t%s,%s' % ('add' if sgn > 0 else 'sub', src, reg))
        a('\tbsr\tlv_proj')
        a('\tmove.w\td1,(a2)+\n\tmove.w\td2,(a2)+')
    a('''	tst.w	big				; the centre row: the precalculated's, or the big one centred on the view
	bne.s	.lcy
	move.w	#%d,d6
	bra.s	.lcz
.lcy:	move.w	#8,lnv
	bsr	lv_centre
.lcz:	lea	lqv,a2
	lea	lrec,a3
	moveq	#7,d0
.lv:	move.w	(a2)+,d1
	add.w	#%d,d1
	move.w	d1,(a3)+
	move.w	(a2)+,d1
	add.w	d6,d1
	move.w	d1,(a3)+
	dbra	d0,.lv
''' % (G.CY, G.CX))
    # faces
    a(''';;; the faces: seen when the normal (a column of the matrix, its sign) points at the eye: nz < -1/7; lit
	lea	lrec+42,a3			; the faces
	clr.w	lnf
	clr.l	lvis				; (the faces' colours, 0 not seen: 6 bytes)
	clr.w	lvis+4''')
    for k, (axis, sign, idx) in enumerate(G.FACES):
        a('\tmove.w\tlm+%d,d1' % (2 * axis)); a('\tmove.w\tlm+%d,d2' % (2 * (3 + axis))); a('\tmove.w\tlm+%d,d3' % (2 * (6 + axis)))
        if sign < 0: a('\tneg.w\td1\n\tneg.w\td2\n\tneg.w\td3')
        a('\tmove.w\td3,d4\n\tmuls\t#7,d4\n\tcmp.l\t#%d,d4\n\tbge\t.nf%d' % (-ONE, k))
        a('\tmoveq\t#10,d5\n\tbsr\tlv_light\t\t\t; d0 = the colour')
        a('\tmove.b\td0,lvis+%d' % k)
        a('\tmove.b\td0,(a3)+\n\tmove.b\t#%d,(a3)+' % k)
        a('\tmove.l\t#$%08x,(a3)+' % ((idx[0] << 24) | (idx[1] << 16) | (idx[2] << 8) | idx[3]))
        a('\taddq.w\t#1,lnf')
        a('.nf%d:' % k)
    a('\tmove.w\tlnf,lrec+40')
    # edges
    a(''';;; the edges (sorted): where either face is seen - the planes XOR, the outline the lighter (lower) colour
	lea	lrec+62,a3
	moveq	#0,d6				; the count''')
    for k, (ea, eb, fa, fb) in enumerate(CUBE_EDGES):
        a('\tmove.b\tlvis+%d,d1\n\tmove.b\tlvis+%d,d2' % (fa, fb))
        a('\tmove.b\td1,d3\n\tor.b\td2,d3\n\tbeq.s\t.ne%d' % k)
        a('\tmove.b\t#%d,(a3)+\n\tmove.b\t#%d,(a3)+' % (ea, eb))
        a('\tmove.b\td1,d3\n\teor.b\td2,d3\n\tmove.b\td3,(a3)+')
        a('\ttst.b\td1\n\tbeq.s\t.e1%d\n\ttst.b\td2\n\tbeq.s\t.e2%d\n\tcmp.b\td1,d2\n\tbhs.s\t.e2%d\n.e1%d:\tmove.b\td2,d1\n.e2%d:\tmove.b\td1,(a3)+'
          % (k, k, k, k, k))
        a('\taddq.w\t#1,d6\n.ne%d:' % k)
    a('\tmove.w\td6,lrec+60')
    # box: over the seen faces' corners
    a(''';;; the box: the seen faces' corners
	moveq	#0,d5				; the corners used (a bit each)
	lea	lrec+42,a3
	move.w	lnf,d4
	subq.w	#1,d4
.bu:	moveq	#3,d3
	lea	2(a3),a4
.bc:	move.b	(a4)+,d0
	bset	d0,d5
	dbra	d3,.bc
	addq.w	#6,a3
	dbra	d4,.bu
	lea	lrec,a3
	moveq	#7,d3
	bsr	lv_box
	movem.w	d0-d3,lrec+32
	movem.l	(sp)+,d2-d7/a2-a6
	rts

;;; the corners' box: a3 = their (x, y) words, d3 = their count - 1, d5 = the ones used (a bit each, the cube) or -1
;;; -> d0 = x0 >> 4, d1 = x1 >> 4, d2 = y0, d3 = y1
lv_box:
	move.w	#$7fff,d0
	move.w	#-32768,d1
	move.w	d0,d2
	move.w	d1,d6
	moveq	#0,d4
.bx:	btst	d4,d5
	beq.s	.bn
	move.w	(a3),d7
	cmp.w	d0,d7
	bge.s	.b1
	move.w	d7,d0
.b1:	cmp.w	d1,d7
	ble.s	.b2
	move.w	d7,d1
.b2:	move.w	2(a3),d7
	cmp.w	d2,d7
	bge.s	.b3
	move.w	d7,d2
.b3:	cmp.w	d6,d7
	ble.s	.bn
	move.w	d7,d6
.bn:	addq.w	#4,a3
	addq.w	#1,d4
	dbra	d3,.bx
	asr.w	#4,d0
	asr.w	#4,d1
	move.w	d6,d3
	rts

;;; perspective: d1, d2, d3 = x, y, z (2.14, words) -> d1, d2 = the screen offsets (lfov x / (z + 7) and the same for y)
lv_proj:
	ext.l	d3
	add.l	#%d,d3
	asr.l	#3,d3				; (all / 8: the divisor fits divs)
	muls	lfov,d1
	asr.l	#3,d1
	divs	d3,d1
	muls	lfov,d2
	asr.l	#3,d2
	divs	d3,d2
	rts

;;; the big views' centre row: the projected rows' middle onto the view's (rows 24-199) -> d6
lv_centre:
	lea	lqv+2,a2
	move.w	#$7fff,d1
	move.w	#-32768,d2
	move.w	lnv,d0
	subq.w	#1,d0
.cn:	move.w	(a2),d3
	addq.w	#4,a2
	cmp.w	d1,d3
	bge.s	.c1
	move.w	d3,d1
.c1:	cmp.w	d2,d3
	ble.s	.c2
	move.w	d3,d2
.c2:	dbra	d0,.cn
	move.w	#223,d6
	sub.w	d1,d6
	sub.w	d2,d6
	asr.w	#1,d6
	rts

;;; a face's colour: d1-d3 = its normal (2.14), d5 = the shades (10 the cube, 11 the torus): 1 + round((1 - lit) x d5),
;;; lit = the normal . the light (light: llt, 3 words) -> d0
lv_light:
	muls	llt,d1
	muls	llt+2,d2
	muls	llt+4,d3
	add.l	d2,d1
	add.l	d3,d1
	asr.l	#8,d1
	asr.l	#6,d1				; lit (2.14)
	bpl.s	.lp
	moveq	#0,d1
.lp:	move.l	#%d,d0
	sub.l	d1,d0
	mulu	d5,d0
	add.l	#8192,d0
	asr.l	#8,d0
	asr.l	#6,d0
	addq.w	#1,d0
	rts
''' % (DIST, ONE))
    # torus
    a(''';;; ---- the torus's matrices: Ry(8f) Rx(8f + %d), the big one Rx(%d + 20 sin(8f) >> 14) Rz(8f)
lv_mat_torus:
	move.w	d7,d0
	lsl.w	#3,d0
	add.w	#%d,d0
	bsr	sincos
	move.w	d1,lsa
	move.w	d2,lca
	move.w	d7,d0
	lsl.w	#3,d0
	bsr	sincos
	move.w	d1,lsb
	move.w	d2,lcb
	move.w	d2,lm				; cb
''' % (TOR_A0, BTOR_A0, TOR_A0))
    L.extend(_mul('d3', 'lsb', 'lsa')); a('\tmove.w\td3,lm+2')
    L.extend(_mul('d3', 'lsb', 'lca')); a('\tmove.w\td3,lm+4')
    a('\tclr.w\tlm+6\n\tmove.w\tlca,lm+8\n\tmove.w\tlsa,d3\n\tneg.w\td3\n\tmove.w\td3,lm+10\n\tmove.w\tlsb,d3\n\tneg.w\td3\n\tmove.w\td3,lm+12')
    L.extend(_mul('d3', 'lcb', 'lsa')); a('\tmove.w\td3,lm+14')
    L.extend(_mul('d3', 'lcb', 'lca')); a('\tmove.w\td3,lm+16\n\trts')
    a('''
lv_mat_bigtorus:
	move.w	d7,d0
	lsl.w	#3,d0
	bsr	sincos				; d1 = sin t, d2 = cos t
	move.w	d1,lsb				; (sc)
	move.w	d2,lcb				; (cc)
	muls	#20,d1
	asl.l	#2,d1
	swap	d1				; 20 sin t >> 14
	move.w	d1,d0
	add.w	#%d,d0
	bsr	sincos
	move.w	d1,lsa
	move.w	d2,lca
	move.w	lcb,lm				; cc
	move.w	lsb,d3
	neg.w	d3
	move.w	d3,lm+2				; -sc
	clr.w	lm+4
''' % BTOR_A0)
    L.extend(_mul('d3', 'lca', 'lsb')); a('\tmove.w\td3,lm+6')
    L.extend(_mul('d3', 'lca', 'lcb')); a('\tmove.w\td3,lm+8')
    a('\tmove.w\tlsa,d3\n\tneg.w\td3\n\tmove.w\td3,lm+10')
    L.extend(_mul('d3', 'lsa', 'lsb')); a('\tmove.w\td3,lm+12')
    L.extend(_mul('d3', 'lsa', 'lcb')); a('\tmove.w\td3,lm+14')
    a('\tmove.w\tlca,lm+16\n\trts')
    a(''';;; ---- the live torus: d7 = the frame (0-127), big -> lrec (corners, box, faces far to near: gen_torus's record)
live_torus:
	movem.l	d2-d7/a2-a6,-(sp)
	tst.w	big
	bne.s	.tb
	bsr	lv_mat_torus
	move.w	#%(FOV)d,lfov
	bra.s	.tc
.tb:	bsr	lv_mat_bigtorus
	move.w	#%(BFOV)d,lfov
.tc:	lea	tv_obj,a4			; the 96 corners: turned (9 muls), their depth kept, projected
	lea	lqv,a2
	lea	lz,a5
	move.w	#95,d7
.tv:	movem.w	(a4)+,d4-d6			; x, y, z
	lea	lm,a1
	move.w	(a1)+,d1
	muls	d4,d1
	move.w	(a1)+,d0
	muls	d5,d0
	add.l	d0,d1
	move.w	(a1)+,d0
	muls	d6,d0
	add.l	d0,d1
	asr.l	#8,d1
	asr.l	#6,d1
	move.w	(a1)+,d2
	muls	d4,d2
	move.w	(a1)+,d0
	muls	d5,d0
	add.l	d0,d2
	move.w	(a1)+,d0
	muls	d6,d0
	add.l	d0,d2
	asr.l	#8,d2
	asr.l	#6,d2
	move.w	(a1)+,d3
	muls	d4,d3
	move.w	(a1)+,d0
	muls	d5,d0
	add.l	d0,d3
	move.w	(a1)+,d0
	muls	d6,d0
	add.l	d0,d3
	asr.l	#8,d3
	asr.l	#6,d3
	move.w	d3,(a5)+			; the depth
	bsr	lv_proj
	move.w	d1,(a2)+
	move.w	d2,(a2)+
	dbra	d7,.tv
	tst.w	big
	bne.s	.ty
	move.w	#%(CY)d,d6
	bra.s	.tz
.ty:	move.w	#96,lnv
	bsr	lv_centre
.tz:	lea	lqv,a2				; the screen corners into the record
	lea	lrec,a3
	move.w	#95,d0
.tw:	move.w	(a2)+,d1
	add.w	#%(CX)d,d1
	move.w	d1,(a3)+
	move.w	(a2)+,d1
	add.w	d6,d1
	move.w	d1,(a3)+
	dbra	d0,.tw
	lea	lm,a1				; the light, turned back into the torus's own axes: llt = M^T light
	lea	llt,a3
	moveq	#2,d4
.tl:	move.w	(a1),d1
	muls	#%(L0)d,d1
	move.w	6(a1),d0
	muls	#%(L1)d,d0
	add.l	d0,d1
	move.w	12(a1),d0
	muls	#%(L2)d,d0
	add.l	d0,d1
	asr.l	#8,d1
	asr.l	#6,d1
	move.w	d1,(a3)+
	addq.w	#2,a1
	dbra	d4,.tl
;;; the faces: seen when the projected diagonals' cross product is negative; lit; their depth (the corners' mean)
	lea	tf_obj,a4			; corners (4 bytes) and normal (3 words) a face
	lea	lsort,a5			; seen: depth, colour, face (words)
	moveq	#0,d7				; seen
	moveq	#0,d6				; the face
.tf:	moveq	#0,d0
	move.b	(a4),d0
	lsl.w	#2,d0
	lea	lrec,a3
	movem.w	0(a3,d0.w),d1-d2		; corner 0
	moveq	#0,d0
	move.b	2(a4),d0
	lsl.w	#2,d0
	movem.w	0(a3,d0.w),d3-d4		; corner 2
	sub.w	d1,d3				; x2 - x0
	sub.w	d2,d4				; y2 - y0
	moveq	#0,d0
	move.b	1(a4),d0
	lsl.w	#2,d0
	movem.w	0(a3,d0.w),d1-d2		; corner 1
	moveq	#0,d0
	move.b	3(a4),d0
	lsl.w	#2,d0
	move.w	0(a3,d0.w),d5
	sub.w	d1,d5				; x3 - x1
	move.w	2(a3,d0.w),d0
	sub.w	d2,d0				; y3 - y1
	muls	d3,d0				; (x2 - x0)(y3 - y1)
	muls	d4,d5				; (y2 - y0)(x3 - x1)
	sub.l	d5,d0
	bge	.tn				; (not negative: turned away)
	movem.w	4(a4),d1-d3			; the normal
	moveq	#11,d5
	bsr	lv_light
	cmp.w	#13,d0
	bls.s	.tc13
	moveq	#13,d0
.tc13:	move.w	d0,d5				; the colour
	lea	lz,a3				; the depth: the 4 corners' mean
	moveq	#0,d1
	move.b	(a4),d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d0
	ext.l	d0
	moveq	#0,d1
	move.b	1(a4),d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d1
	ext.l	d1
	add.l	d1,d0
	moveq	#0,d1
	move.b	2(a4),d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d1
	ext.l	d1
	add.l	d1,d0
	moveq	#0,d1
	move.b	3(a4),d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d1
	ext.l	d1
	add.l	d1,d0
	asr.l	#2,d0
	move.l	a5,a3				; insertion, far first: after those as far or farther (stable)
.ti:	cmp.l	#lsort,a3
	beq.s	.tp
	cmp.w	-6(a3),d0
	ble.s	.tp
	move.l	-6(a3),(a3)
	move.w	-2(a3),4(a3)
	subq.w	#6,a3
	bra.s	.ti
.tp:	move.w	d0,(a3)+
	move.w	d5,(a3)+
	move.w	d6,(a3)
	addq.w	#6,a5
	addq.w	#1,d7
.tn:	lea	10(a4),a4
	addq.w	#1,d6
	cmp.w	#96,d6
	blo	.tf
	move.w	d7,lrec+%(OFFN)d		; the faces into the record, far first
	lea	lsort,a5
	lea	lrec+%(OFFF)d,a3
	lea	tf_obj,a4
	moveq	#0,d5				; the corners used: 96 bits (12 bytes, lused)
	lea	lused,a2
	clr.l	(a2)
	clr.l	4(a2)
	clr.l	8(a2)
	subq.w	#1,d7
	bmi	.tx
.tr:	move.w	2(a5),d0
	move.b	d0,(a3)+			; the colour
	clr.b	(a3)+
	move.w	4(a5),d0
	mulu	#10,d0
	lea	0(a4,d0.w),a1
	moveq	#3,d4
.tq:	moveq	#0,d0
	move.b	(a1)+,d0
	move.b	d0,(a3)+
	move.w	d0,d1
	lsr.w	#3,d1
	bset	d0,0(a2,d1.w)
	dbra	d4,.tq
	addq.w	#6,a5
	dbra	d7,.tr
.tx:	move.w	#$7fff,d0			; the box: the used corners
	move.w	#-32768,d1
	move.w	d0,d2
	move.w	d1,d3
	lea	lrec,a3
	moveq	#0,d4
.tbx:	move.w	d4,d5
	lsr.w	#3,d5
	btst	d4,0(a2,d5.w)
	beq.s	.tbn
	move.w	(a3),d6
	cmp.w	d0,d6
	bge.s	.tb1
	move.w	d6,d0
.tb1:	cmp.w	d1,d6
	ble.s	.tb2
	move.w	d6,d1
.tb2:	move.w	2(a3),d6
	cmp.w	d2,d6
	bge.s	.tb3
	move.w	d6,d2
.tb3:	cmp.w	d3,d6
	ble.s	.tbn
	move.w	d6,d3
.tbn:	addq.w	#4,a3
	addq.w	#1,d4
	cmp.w	#96,d4
	blo.s	.tbx
	asr.w	#4,d0
	asr.w	#4,d1
	movem.w	d0-d3,lrec+%(OFFB)d
	movem.l	(sp)+,d2-d7/a2-a6
	rts
''' % dict(FOV=T.FOV, BFOV=T.BIG_FOV, CY=T.CY, CX=T.CX, L0=LIGHT[0], L1=LIGHT[1], L2=LIGHT[2],
           OFFN=T.OFF_N, OFFF=T.OFF_F, OFFB=T.OFF_BOX))
    return '\n'.join(L) + '\n'

def data(a, words):
    a('\t.even')
    words('lsintab', SIN, 16)
    words('llt_cube', LIGHT)
    v = []
    for p in TV: v += p
    words('tv_obj', v, 12)
    a('tf_obj:')                                              # corners (bytes), normal (words): 10 bytes a face
    for idx, n in zip(TFI, TN):
        a('\tdc.b\t%d,%d,%d,%d\n\tdc.w\t%d,%d,%d' % (idx[0], idx[1], idx[2], idx[3], n[0], n[1], n[2]))
    for name, n in [('lm', 18), ('lsa', 2), ('lca', 2), ('lsb', 2), ('lcb', 2), ('lsbsa', 2), ('lsbca', 2), ('lcbsa', 2),
                    ('lcbca', 2), ('lfov', 2), ('lnf', 2), ('lnv', 2), ('lvis', 6), ('llt', 6), ('lused', 12),
                    ('lqv', 96 * 4), ('lz', 96 * 2), ('lsort', 64 * 6), ('lrec', T.REC)]:
        a('%s:\tdcb.b\t%d,0' % (name, n))
    a('\t.even')
