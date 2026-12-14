"""FXLAB: more smudge wireframes, turned in real time (a 1024-step sine table, the matrix and every vertex
worked out by the CPU each frame: no frames stored). Three shapes, three ways, three brushes in the halftone:
a torus knot, rings round a sphere and a spiked ball (a three-rail brush: the smudge window picks pixels i - 2,
i and i + 2), each turning quickly, cleared each frame and drawn in depth colours.
(C) 2026 Francis C Bullen - MIT licence"""
import math, colorsys
import numpy as np
import fx_data as D
import fx_wire as Wl

SC = 256                                             # the shapes' coordinates: +-SC at most
DZ, FOC = 760, 240                                   # the distance, the focal length (px = 160 + X FOC / (Z + DZ))
SN = [int(round(16384 * math.sin(2 * math.pi * i / 1024))) for i in range(1024)]

def knot(n=48, p=2, q=3):
    V = []
    for i in range(n):
        t = 2 * math.pi * i / n; r = 0.62 + 0.3 * math.cos(q * t)
        V.append((r * math.cos(p * t), r * math.sin(p * t), 0.34 * math.sin(q * t)))
    return V, [(i, (i + 1) % n) for i in range(n)]
def rings(n=18):
    V = []; E = []
    for k in range(3):
        b = len(V)
        for i in range(n):
            t = 2 * math.pi * i / n; c, s = math.cos(t) * 0.95, math.sin(t) * 0.95
            V.append([(c, s, 0), (0, c, s), (s, 0, c)][k])
            E.append((b + i, b + (i + 1) % n))
    return V, E
def spiky():
    V = [tuple(v * 0.62) for v in Wl.IV]; E = list(Wl.IE)
    for i, v in enumerate(Wl.IV):
        V.append(tuple(v * 1.0)); E.append((i, 12 + i))                    # a spike out of each vertex
    return V, E
PARTS = [  # shape, (speeds: 1/4 table steps a frame), mode, brush
    (knot(), (0, 12, 0), 0, 3),                      # (quick: cleared each frame, so no trails to smear)
    (rings(), (7, 11, 3), 1, 2),
    (spiky(), (11, 6, 8), 2, 5),
]
OFFS = [(150, 0, 80), (0, 0, 0), (0, 0, 0)]          # (fixed angles added: the knot turns about one tilted axis)
MOVE = [1, 1, 0]                                     # (and drifts about: x, y from these tables, by ft)
MX = [int(round(34 * math.sin(2 * math.pi * i / 512))) for i in range(512)]
MY = [int(round(14 * math.sin(4 * math.pi * i / 512 + 0.7))) for i in range(512)]
def ints(V): return [tuple(int(round(c * SC)) for c in v) for v in V]

def m14(a, b): return (a * b) >> 14
def matrix(ft, sp, off=(0, 0, 0)):
    ax, ay, az = [(((ft * s) >> 2) + o) & 1023 for s, o in zip(sp, off)]
    sx, cx = SN[ax], SN[(ax + 256) & 1023]; sy, cy = SN[ay], SN[(ay + 256) & 1023]; sz, cz = SN[az], SN[(az + 256) & 1023]
    return [m14(cz, cy), m14(m14(cz, sy), sx) - m14(sz, cx), m14(m14(cz, sy), cx) + m14(sz, sx),
            m14(sz, cy), m14(m14(sz, sy), sx) + m14(cz, cx), m14(m14(sz, sy), cx) - m14(cz, sx),
            -sy, m14(cy, sx), m14(cy, cx)]
def tdiv(a, b): q = abs(a) // abs(b); return q if (a >= 0) == (b > 0) else -q
def project(part, ft):
    """the vertices on the screen and their depths, as the asm works them out"""
    V = ints(PARTS[part][0][0]); R = matrix(ft, PARTS[part][1], OFFS[part]); P = []; Z = []
    mx, my = (MX[ft & 511], MY[ft & 511]) if MOVE[part] else (0, 0)
    for x, y, z in V:
        X = (R[0] * x + R[1] * y + R[2] * z) >> 14
        Y = (R[3] * x + R[4] * y + R[5] * z) >> 14
        Zr = (R[6] * x + R[7] * y + R[8] * z) >> 14
        P.append((160 + mx + tdiv(X * FOC, Zr + DZ), 100 + my + tdiv(Y * FOC, Zr + DZ))); Z.append(Zr)
    return P, Z
def colour(za, zb): return max(1, min(15, 8 - ((za + zb) >> 6)))
def frame_lines(part, ft):
    P, Z = project(part, ft); E = PARTS[part][0][1]; br = PARTS[part][3]
    return P, [(a, b, colour(Z[a], Z[b]), br) for a, b in E]
def bounds():
    """the rows every shape reaches (each frame of a turn), and a check that it stays on the screen"""
    lo, hi = 200, 0
    for part in range(3):
        for ft in range(0, 4096 * 2):
            P, Z = project(part, ft)
            assert all(5 <= x <= 314 for x, y in P), (part, ft)
            lo = min(lo, min(y for x, y in P)); hi = max(hi, max(y for x, y in P))
    return lo, hi
_LO, _HI = bounds()
YB = max(0, _LO - 4)                                 # the box cleared (modes 0, 1): those rows, the brushes' reach too
NB = min(200, _HI + 5) - YB
assert 0 <= YB and YB + NB <= 200

def _data(a, words, bytes_):
    words('w2sin', SN)
    for k, ((V, E), sp, mode, br) in enumerate(PARTS):
        words('w2v%d' % k, [c for v in ints(V) for c in v])
        words('w2e%d' % k, [w for a_, b_ in E for w in (a_ * 4, b_ * 4, 0, br)])
    words('w2sp', [s for p in PARTS for s in p[1]] )
    words('w2off', [o for p in OFFS for o in p])
    words('w2mx', MX)
    words('w2my', MY)
    words('w2pal0', [0] + [D.ste(*(int(v * (0.25 + 0.75 * ((i - 1) / 14) ** 1.2)) for v in (235, 120, 255))) for i in range(1, 16)])
    def trail(f):
        out = []
        for i in range(16):
            age = None
            for k in range(4):
                if i >> ((f - k) & 3) & 1: age = k; break
            out.append(0 if age is None else D.ste(*(int(v * (1 - age / 4.3)) for v in (90, 230, 255))))
        return out
    words('w2pal1', [0] + [D.ste(*(int(v * (0.25 + 0.75 * ((i - 1) / 14) ** 1.2)) for v in (90, 230, 255))) for i in range(1, 16)])   # (the rings' cyan, by depth)
    pal2 = [0]
    for i in range(1, 16):
        r, g, b = colorsys.hsv_to_rgb(0.12 + 0.25 * (i - 1) / 14, 0.85, 1.0)
        pal2.append(D.ste(int(255 * r), int(255 * g), int(255 * b)))
    words('w2pal2', pal2)

NV = max(len(p[0][0]) for p in PARTS)
FX = [dict(name='Wireframes: more shapes', init='w2_init', frame='w2_frame', pal='w2pal0', data=_data,
    bss='w2force:\tds.w\t1\nw2vp:\tds.l\t%d\nw2vz:\tds.w\t%d\nw2m:\tds.w\t9\nw2part:\tds.w\t1\nw2cnt:\tds.w\t1\nw2dx:\tds.w\t1\nw2dy:\tds.w\t1' % (NV, NV),
    page=['Turned in real time: a 1024-step sine',
          'table, the matrix and every vertex',
          'each frame by the CPU. Wide lines are',
          'drawn side by side (a smudge block',
          'stays in one word): three rails.',
          'A torus knot, rings round a sphere and',
          'a spiked ball (three rails), turning',
          'quickly, cleared each frame, in depth',
          'colours.',
          ''],
    asm=r'''w2_init:	move.w	#-1,w2part
	move.w	#-1,w2force
	clr.w	wlwid
	rts

w2_frame:	move.l	$462.w,d0			; the part: a third of the time each
	sub.l	fx0,d0
	divu	#%(PV)d,d0
	cmp.w	#2,d0
	bls.s	.p0
	moveq	#2,d0
.p0:	tst.w	w2force				; (or the part w2force says)
	bmi.s	.pf
	move.w	w2force,d0
.pf:	cmp.w	w2part,d0
	beq	.same
	move.w	d0,w2part			; a new part: both screens cleared, its palette
	bsr	clr_both
	clr.w	wlwid
	move.w	w2part,d0
	lea	w2pal0,a1
	cmp.w	#1,d0
	bne.s	.q1
	lea	w2pal1,a1
.q1:	cmp.w	#2,d0
	bne.s	.q2
	lea	w2pal2,a1
.q2:	bsr	set_pal
.same:	bsr	w2_xform
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
;;; every part: the box cleared, each line its colour from its depth (OR the planes it has, AND NOT the others)
	move.w	#$0000,$3a(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	move.l	drawscr,a0
	add.l	#%(YB)d*160,a0
	move.l	a0,$32(a6)
	move.w	#80,$36(a6)
	move.w	#%(NB)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	lea	w2e0,a4				; the part's edges
	move.w	#%(NE0)d-1,w2cnt
	move.w	w2part,d0
	beq.s	.l0
	lea	w2e1,a4
	move.w	#%(NE1)d-1,w2cnt
	cmp.w	#1,d0
	beq.s	.l0
	lea	w2e2,a4
	move.w	#%(NE2)d-1,w2cnt
.l0:	move.w	(a4),d0				; its colour: from the two depths
	move.w	2(a4),d1
	lea	w2vz,a0
	lsr.w	#1,d0
	lsr.w	#1,d1
	move.w	0(a0,d0.w),d0
	add.w	0(a0,d1.w),d0
	asr.w	#6,d0
	moveq	#8,d1
	sub.w	d0,d1
	cmp.w	#1,d1
	bge.s	.c1
	moveq	#1,d1
.c1:	cmp.w	#15,d1
	ble.s	.c2
	moveq	#15,d1
.c2:	lea	wlops,a0
	moveq	#3,d2
.co:	lsr.w	#1,d1
	bcc.s	.cz
	move.w	#$0107,(a0)+
	bra.s	.cy
.cz:	move.w	#$0104,(a0)+
.cy:	dbra	d2,.co
	bsr	w2_one
	addq.l	#8,a4
	subq.w	#1,w2cnt
	bpl.s	.l0
	rts
;;; a4: an edge (v0 * 4, v1 * 4, -, brush): its brush, the line
w2_one:	bsr	wl_brush
	lea	w2vp,a5
	bra	wl_one

;;; the part's vertices turned and projected: w2vp (x, y), w2vz (z)
w2_xform:	move.w	w2part,d7			; the angles: ft * speed / 4, the 1024 steps
	move.w	d7,d0
	add.w	d0,d0
	add.w	d7,d0
	add.w	d0,d0
	lea	w2sp,a0
	add.w	d0,a0
	lea	w2off-w2sp(a0),a3
	lea	w2sin,a1
	moveq	#2,d6
	lea	-12(sp),sp
	move.l	sp,a2
.an:	move.w	ft,d0
	mulu	(a0)+,d0
	lsr.l	#2,d0
	add.w	(a3)+,d0
	and.w	#1023,d0
	add.w	d0,d0
	move.w	0(a1,d0.w),(a2)+		; sin
	add.w	#512,d0
	and.w	#2047,d0
	move.w	0(a1,d0.w),(a2)+		; cos
	dbra	d6,.an
	movem.w	(sp)+,d0-d5			; sx cx sy cy sz cz
	lea	w2m,a0
	move.w	d5,d6				; r00 = cz cy
	muls	d3,d6
	bsr	.m14
	move.w	d6,(a0)
	move.w	d5,d6				; r01 = (cz sy) sx - sz cx
	muls	d2,d6
	bsr	.m14
	muls	d0,d6
	bsr	.m14
	move.w	d4,d7
	muls	d1,d7
	lsl.l	#2,d7
	swap	d7
	sub.w	d7,d6
	move.w	d6,2(a0)
	move.w	d5,d6				; r02 = (cz sy) cx + sz sx
	muls	d2,d6
	bsr	.m14
	muls	d1,d6
	bsr	.m14
	move.w	d4,d7
	muls	d0,d7
	lsl.l	#2,d7
	swap	d7
	add.w	d7,d6
	move.w	d6,4(a0)
	move.w	d4,d6				; r10 = sz cy
	muls	d3,d6
	bsr	.m14
	move.w	d6,6(a0)
	move.w	d4,d6				; r11 = (sz sy) sx + cz cx
	muls	d2,d6
	bsr	.m14
	muls	d0,d6
	bsr	.m14
	move.w	d5,d7
	muls	d1,d7
	lsl.l	#2,d7
	swap	d7
	add.w	d7,d6
	move.w	d6,8(a0)
	move.w	d4,d6				; r12 = (sz sy) cx - cz sx
	muls	d2,d6
	bsr	.m14
	muls	d1,d6
	bsr	.m14
	move.w	d5,d7
	muls	d0,d7
	lsl.l	#2,d7
	swap	d7
	sub.w	d7,d6
	move.w	d6,10(a0)
	move.w	d2,d6				; r20 = -sy
	neg.w	d6
	move.w	d6,12(a0)
	move.w	d3,d6				; r21 = cy sx
	muls	d0,d6
	bsr	.m14
	move.w	d6,14(a0)
	move.w	d3,d6				; r22 = cy cx
	muls	d1,d6
	bsr	.m14
	move.w	d6,16(a0)
	bra.s	.vx
.m14:	lsl.l	#2,d6				; (>> 14: the high word of << 2)
	swap	d6
	rts
.vx:	clr.l	w2dx				; the drift (the knot, the rings)
	cmp.w	#2,w2part
	beq.s	.vy
	move.w	ft,d0
	and.w	#511,d0
	add.w	d0,d0
	lea	w2mx,a0
	move.w	0(a0,d0.w),w2dx
	lea	w2my,a0
	move.w	0(a0,d0.w),w2dy
.vy:	move.w	w2part,d0			; the vertices
	lea	w2v0,a1
	move.w	#%(NV0)d-1,d7
	tst.w	d0
	beq.s	.v1
	lea	w2v1,a1
	move.w	#%(NV1)d-1,d7
	cmp.w	#1,d0
	beq.s	.v1
	lea	w2v2,a1
	move.w	#%(NV2)d-1,d7
.v1:	lea	w2vp,a2
	lea	w2vz,a3
.vl:	movem.w	(a1)+,d0-d2			; x y z
	lea	w2m,a0
	bsr	.row				; X
	move.l	d6,a4
	bsr	.row				; Y
	move.l	d6,a5
	bsr	.row				; Z
	move.w	d6,(a3)+
	add.w	#%(DZ)d,d6
	move.l	a4,d3				; x = 160 + X FOC / (Z + DZ)
	muls	#%(FOC)d,d3
	divs	d6,d3
	add.w	#160,d3
	add.w	w2dx,d3
	move.w	d3,(a2)+
	move.l	a5,d3
	muls	#%(FOC)d,d3
	divs	d6,d3
	add.w	#100,d3
	add.w	w2dy,d3
	move.w	d3,(a2)+
	dbra	d7,.vl
	rts
.row:	move.w	(a0)+,d6			; (r . v) >> 14
	muls	d0,d6
	move.w	(a0)+,d3
	muls	d1,d3
	add.l	d3,d6
	move.w	(a0)+,d3
	muls	d2,d3
	add.l	d3,d6
	lsl.l	#2,d6
	swap	d6
	ext.l	d6
	rts
''' % dict(PV=200, YB=YB, NB=NB, NE0=len(PARTS[0][0][1]), NE1=len(PARTS[1][0][1]), NE2=len(PARTS[2][0][1]),
           NV0=len(PARTS[0][0][0]), NV1=len(PARTS[1][0][0]), NV2=len(PARTS[2][0][0]), DZ=DZ, FOC=FOC))]
