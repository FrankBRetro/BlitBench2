"""The road, live: no precalculated frames. The world (gen_road.world(): the circuit, kerbs, parapets, pillars, the
river, the trees) kept as it is - static polygons, 9.7 fixed point, each with its centre, its normal and its colours
lit from either side (static light on a static world: baked, as games did) - and the circuit's centre line sampled
(1536 points by length: place, way and slope). Each frame the 68000 works out the rest:
  the camera 9 units behind the car and 4 up, looking 6 ahead (an integer square root to make its way a unit vector),
  pitched down; the car's two boxes from its place on the circuit (lit live);
  for each polygon: too far (its centre's squared distance against the draw distance's: no square root), facing away
  (the solid ones: the normal against the eye), its corners into the camera's axes (9 muls each), clipped in 3D to
  the near plane and the four screen edges (so nothing projected can overflow), projected (2 divs a corner), rounded,
  duplicates and flat ones dropped;
  sorted - the ground first, then far to near (an insertion sort on the squared distances);
  written as the precalculated road's record (gen_road.records), so the same drawing follows.
The Python here does the same integer sums as the 68000 code (gen_live_road.asm), step for step, for the tests.
(C) 2026 The Blitter Syndicate"""
import math
import numpy as np
import gen_road as R

SC = 128                                                     # 9.7: world units
ONE = 16384                                                  # 2.14: unit vectors
NS = 1536                                                    # the centre line's samples (by length)
STEP = NS // R.NFR                                           # samples a frame
D_BACK, D_LOOK = int(round(9.0 / R.LAP * NS)), int(round(6.0 / R.LAP * NS))
ZN = int(round(R.ZNEAR * SC))
FAR2 = (int(R.FAR * SC)) ** 2
FOC = int(R.FOCAL)
CXI, CYI = int(R.CX), int(R.CY)
CP, SP = int(round(math.cos(R.PITCH) * ONE)), int(round(math.sin(R.PITCH) * ONE))
LT = [int(round(v * ONE)) for v in R.LIGHT]
# the clipping planes: a x + b y + c z + d >= 0 (camera axes, 9.7), the value >> sh (to fit a word for the weights)
PLANES = [(0, 0, 1, -ZN, 1),                                 # near: z >= ZNEAR
          (FOC, 0, CXI - R.LEFT, 0, 9),                      # left: x' >= LEFT
          (-FOC, 0, R.RIGHT - CXI, 0, 9),                    # right: x' <= RIGHT
          (0, -FOC, CYI - R.TOP, 0, 9),                      # top: y' >= TOP
          (0, FOC, R.BOT - CYI, 0, 9)]                       # bottom: y' <= BOT
MAXP = 10                                                    # corners after clipping (4 + 5 planes, + 1 spare)

def q(v): return int(round(float(v) * SC))
def u14(v): return int(round(float(v) * ONE))
def trunc_div(n, d):
    qq = abs(n) // abs(d)
    return qq if (n >= 0) == (d >= 0) else -qq

def _poly(poly):
    """a world polygon as the 68000 keeps it: (flags, colour front, colour back, centre (3), normal (3), corners)"""
    P3 = poly['pts']
    n = np.cross(P3[1] - P3[0], P3[2] - P3[0]); nn = np.linalg.norm(n)
    if nn < 1e-9: return None
    n = n / nn
    cen = sum(P3) / len(P3)
    if isinstance(poly['colour'], int): cf = cb = poly['colour']
    else: cf, cb = R.light(n, poly['colour']), R.light(-n, poly['colour'])
    flags = poly['layer'] | (2 if poly['cull'] else 0) | (4 if poly.get('river') else 0)
    return (flags, cf, cb, [q(c) for c in cen], [u14(c) for c in n], [[q(c) for c in p] for p in P3])

def world_table():
    """the static polygons (the trees apart: their places and sizes, and one tree's polygons to scale - built live,
    a corner = place + (size x the tree's corner) >> 14); the world as the 68000 sees it (trees built), the trees"""
    trees = []
    orig = R.tree
    def tagged(p, sc):
        trees.append((p.copy(), sc))
        out = orig(p, sc)
        for f in out: f['tree'] = True
        return out
    R.tree = tagged
    try: W = R.world()
    finally: R.tree = orig
    tags = [w.get('tree', False) for w in W]
    assert tags == sorted(tags)                               # (the trees last: the polygons' order kept)
    static = [x for x in (_poly(w) for w in W if not w.get('tree')) if x]
    tmpl = [x for x in (_poly(w) for w in orig(np.zeros(3), 1.0)) if x]
    tq = [([q(c) for c in p], u14(sc)) for p, sc in trees]
    for p, sc in trees: assert len([x for x in (_poly(w) for w in orig(p, sc)) if x]) == len(tmpl)
    full = list(static)
    for P, S in tq:
        for flags, cf, cb, cen, n, pts in tmpl:
            full.append((flags, cf, cb, [P[j] + ((S * cen[j]) >> 14) for j in range(3)], n,
                         [[P[j] + ((S * c[j]) >> 14) for j in range(3)] for c in pts]))
    return full, static, tmpl, tq

def track_table():
    """the centre line, NS samples by length: place (9.7), the way on the level (2.14: x, z), the slope (2.14)"""
    out = []
    for k in range(NS):
        t = R.t_at(k / NS)
        p = R.track(t); d = R.tangent(t)
        sl = R.track(t + 0.02) - R.track(t - 0.02); sl = sl / np.linalg.norm(sl)
        out.append(([q(c) for c in p], [u14(d[0]), u14(d[2])], [u14(c) for c in sl]))
    return out

def isqrt(n):
    """the 68000's: bit by bit"""
    r, b = 0, 1 << 30
    while b > n: b >>= 2
    while b:
        if n >= r + b: n -= r + b; r = (r >> 1) + b
        else: r >>= 1
        b >>= 2
    return r

CAR_BOXES = [  # (base: up, along) in units; size (w, h, l); colours
    (0.12, 0.0, (1.3, 0.5, 2.3), (R.RED, R.RED2)),
    (0.62, -0.15, (1.0, 0.42, 1.1), (R.RED2, R.RED))]
BOX_FACES = [((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
             ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
             ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))]
FACE_N = [(0, -1), (0, 1), (2, -1), (2, 1), (1, 1)]          # each face's normal: (axis: side / up / along, sign)

def m14(a, b): return (a * b) >> 14

def car_polys(tt):
    """the car's 10 faces at the centre line's sample: (flags, colour, centre, normal, corners)"""
    (p, d, sl) = tt
    s = [d[1], 0, -d[0]]                                     # to the right
    up = [0, ONE, 0]
    axes = [s, up, sl]
    out = []
    for upo, alo, (w, h, l), cols in CAR_BOXES:
        base = [p[k] + m14(up[k], q(upo)) + m14(sl[k], q(alo)) for k in range(3)]
        P = {}
        for i in (0, 1):
            for j in (0, 1):
                for kk in (0, 1):
                    a_, b_, c_ = q((i - 0.5) * w), q(j * h), q((kk - 0.5) * l)
                    P[i, j, kk] = [base[k] + m14(s[k], a_) + m14(up[k], b_) + m14(sl[k], c_) for k in range(3)]
        for f, (ax, sg) in zip(BOX_FACES, FACE_N):
            pts = [P[v] for v in f]
            cen = [(pts[0][k] + pts[1][k] + pts[2][k] + pts[3][k]) >> 2 for k in range(3)]
            n = [sg * axes[ax][k] for k in range(3)]
            lit = (n[0] * LT[0] + n[1] * LT[1] + n[2] * LT[2]) >> 14
            col = cols[min(1, ((ONE - max(0, lit)) * 2) >> 14)]
            out.append((1 | 2, col, col, cen, n, pts))
    return out

def camera(f):
    TT = TRACK
    pos = list(TT[(f * STEP - D_BACK) % NS][0]); pos[1] += 4 * SC
    look = TT[(f * STEP + D_LOOK) % NS][0]
    fx, fz = look[0] - pos[0], look[2] - pos[2]
    ln = isqrt(fx * fx + fz * fz)
    fx, fz = trunc_div(fx << 14, ln), trunc_div(fz << 14, ln)
    Rv = [fz, 0, -fx]
    Fv = [m14(fx, CP), -SP, m14(fz, CP)]
    Uv = [m14(fx, SP), CP, m14(fz, SP)]
    return pos, Rv, Uv, Fv

def clip(P, plane):
    a, b, c, d, sh = plane
    out = []
    f = [((a * x + b * y + c * z + d) >> sh) for x, y, z in P]
    for k in range(len(P)):
        k2 = (k + 1) % len(P)
        fa, fb = f[k], f[k2]
        if fa >= 0: out.append(P[k])
        if (fa >= 0) != (fb >= 0):
            t = trunc_div(fa << 14, fa - fb)
            A_, B_ = P[k], P[k2]
            out.append([A_[j] + ((((B_[j] - A_[j]) >> 1) * t) >> 13) for j in range(3)])
    return out

def frame(f):
    pos, Rv, Uv, Fv = camera(f)
    polys = WORLD + car_polys(TRACK[(f * STEP) % NS])
    drawn = []
    for flags, cf, cb, cen, n, pts in polys:
        dx, dy, dz = cen[0] - pos[0], cen[1] - pos[1], cen[2] - pos[2]
        d2 = dx * dx + dy * dy + dz * dz
        if d2 > FAR2 and not flags & 4: continue
        facing = -(n[0] * dx + n[1] * dy + n[2] * dz)          # n . (eye - centre)
        if flags & 2 and facing <= 0: continue
        col = cf if facing > 0 else cb
        C = []
        for x, y, z in pts:
            ex, ey, ez = x - pos[0], y - pos[1], z - pos[2]
            C.append([(ex * Rv[0] + ey * Rv[1] + ez * Rv[2]) >> 14, (ex * Uv[0] + ey * Uv[1] + ez * Uv[2]) >> 14,
                      (ex * Fv[0] + ey * Fv[1] + ez * Fv[2]) >> 14])
        for pl in PLANES:
            C = clip(C, pl)
            if len(C) < 3: break
        if len(C) < 3: continue
        out = []
        for x, y, z in C:
            sx = CXI + trunc_div(FOC * x, z); sy = CYI - trunc_div(FOC * y, z)
            sx = min(R.RIGHT, max(R.LEFT, sx)); sy = min(R.BOT, max(R.TOP, sy))
            if not out or (sx, sy) != out[-1]: out.append((sx, sy))
        while len(out) > 1 and out[0] == out[-1]: out.pop()
        if len(out) < 3: continue
        area = sum(out[k][0] * out[(k + 1) % len(out)][1] - out[(k + 1) % len(out)][0] * out[k][1] for k in range(len(out)))
        if area == 0: continue
        drawn.append(((flags & 1), d2, col, out))
    srt = []                                                  # the ground first, then far to near (stable)
    for e in drawn:
        k = len(srt)
        while k and (srt[k - 1][0] > e[0] or (srt[k - 1][0] == e[0] and srt[k - 1][1] < e[1])): k -= 1
        srt.insert(k, e)
    return dict(faces=[(c, pts) for _, _, c, pts in srt])

WORLD, STATIC, TREE_T, TREES = world_table()
RT = int(math.ceil(1.25 * max(math.sqrt(sum(c * c for c in t[3])) for t in TREE_T))) + 2
TCULL2 = (int(R.FAR * SC) + RT) ** 2                         # a tree farther than this: none of its polygons near enough
TRACK = track_table()

def records_live():
    return R.records([frame(f) for f in range(R.NFR)])

# ---------------------------------------------------------------- the 68000 code
def asm():
    A = dict(STEP=STEP, NS=NS, DB=D_BACK, DL=D_LOOK, UP4=4 * SC, CP=CP, SP=SP, FAR2=FAR2, FOC=FOC, CX=CXI, CY=CYI,
             LEFT=R.LEFT, RIGHT=R.RIGHT, TOP=R.TOP, BOT=R.BOT, NW=len(STATIC), NT=len(TREES), NTP=len(TREE_T), TCULL2=TCULL2, ONE=ONE, LT0=LT[0], LT1=LT[1], LT2=LT[2])
    s = r''';;; ======== the live road (gen_live_road.py): the camera, the car, every polygon culled, turned, clipped (3D:
;;;          near, left, right, top, bottom), projected and sorted by the 68000 each frame -> lroad (gen_road's record)
;;; polygons: flags.b (1 raised layer, 2 solid: culled, 4 the river: no distance limit), colour front.b, back.b,
;;; corners.b, centre 3w, normal 3w (2.14), corners 4 x 3w (9.7): 40 bytes

;;; d0 = n (long) -> d1 = its integer square root (bit by bit)
lr_isqrt:
	moveq	#0,d1
	move.l	#$40000000,d2
.s1:	cmp.l	d0,d2
	bls.s	.s2
	lsr.l	#2,d2
	bne.s	.s1
.s2:	tst.l	d2
	beq.s	.sx
	move.l	d1,d3
	add.l	d2,d3
	cmp.l	d3,d0
	blo.s	.s3
	sub.l	d3,d0
	lsr.l	#1,d1
	add.l	d2,d1
	bra.s	.s4
.s3:	lsr.l	#1,d1
.s4:	lsr.l	#2,d2
	bra.s	.s2
.sx:	rts

;;; a sample of the centre line: d0 = its number (any) -> a0 = it
lr_sample:
.w1:	tst.w	d0
	bpl.s	.w2
	add.w	#%(NS)d,d0
	bra.s	.w1
.w2:	cmp.w	#%(NS)d,d0
	blo.s	.w3
	sub.w	#%(NS)d,d0
	bra.s	.w2
.w3:	move.w	d0,d1				; (kept: only the samples used, n %% 16 = 0, 3 or 12: 3 a group)
	and.w	#15,d1
	lsr.w	#4,d0
	mulu	#3,d0
	cmp.w	#3,d1
	blo.s	.w4
	addq.w	#1,d0
	cmp.w	#12,d1
	blo.s	.w4
	addq.w	#1,d0
.w4:	lsl.w	#4,d0
	lea	lr_track,a0
	add.w	d0,a0
	rts

;;; ---- d7 = the frame (0-95) -> lroad
live_road:
	movem.l	d2-d7/a2-a6,-(sp)
	move.w	d7,d0				; the camera: 9 behind the car, 4 up
	mulu	#%(STEP)d,d0
	sub.w	#%(DB)d,d0
	bsr	lr_sample
	movem.w	(a0),d4-d6
	add.w	#%(UP4)d,d5
	movem.w	d4-d6,lr_pos
	move.w	d7,d0				; looking at the centre line 6 ahead
	mulu	#%(STEP)d,d0
	add.w	#%(DL)d,d0
	bsr	lr_sample
	move.w	(a0),d4
	sub.w	lr_pos,d4			; fx
	move.w	4(a0),d5
	sub.w	lr_pos+4,d5			; fz
	move.w	d4,d0
	muls	d0,d0
	move.w	d5,d1
	muls	d1,d1
	add.l	d1,d0
	bsr	lr_isqrt			; d1 = the length
	ext.l	d4
	asl.l	#8,d4
	asl.l	#6,d4
	divs	d1,d4				; fx: a unit (2.14)
	ext.l	d5
	asl.l	#8,d5
	asl.l	#6,d5
	divs	d1,d5				; fz
	move.w	d5,lr_r				; right: (fz, 0, -fx)
	clr.w	lr_r+2
	move.w	d4,d0
	neg.w	d0
	move.w	d0,lr_r+4
	move.w	d4,d0				; forward, pitched down: (fx cp, -sp, fz cp)
	muls	#%(CP)d,d0
	asl.l	#2,d0
	swap	d0
	move.w	d0,lr_f
	move.w	#-%(SP)d,lr_f+2
	move.w	d5,d0
	muls	#%(CP)d,d0
	asl.l	#2,d0
	swap	d0
	move.w	d0,lr_f+4
	move.w	d4,d0				; up: (fx sp, cp, fz sp)
	muls	#%(SP)d,d0
	asl.l	#2,d0
	swap	d0
	move.w	d0,lr_u
	move.w	#%(CP)d,lr_u+2
	move.w	d5,d0
	muls	#%(SP)d,d0
	asl.l	#2,d0
	swap	d0
	move.w	d0,lr_u+4
	move.w	d7,d0				; the car, from its sample
	mulu	#%(STEP)d,d0
	bsr	lr_sample
	bsr	lr_car_build
;;; every polygon: the world's, then the car's
	clr.w	lr_n
	lea	lr_ent,a6			; the entries kept (variable size)
	lea	lr_world,a4
	move.w	#%(NW)d-1,d7
.pw:	bsr	lr_poly
	lea	40(a4),a4
	dbra	d7,.pw
	bsr	lr_trees
	lea	lr_cars,a4
	moveq	#9,d7
.pc:	bsr	lr_poly
	lea	40(a4),a4
	dbra	d7,.pc
;;; the record: the count, then each: colour, $80 | corners, the corners (x word, y byte)
	lea	lroad,a3
	move.w	lr_n,(a3)+
	lea	lr_idx,a5
	move.w	lr_n,d7
	subq.w	#1,d7
	bmi.s	.rx
.ro:	move.l	(a5)+,a0
	move.b	7(a0),(a3)+			; the colour
	move.w	8(a0),d0
	move.b	d0,d1
	or.b	#$80,d1
	move.b	d1,(a3)+
	lea	10(a0),a0
	subq.w	#1,d0
.rc:	move.b	(a0)+,(a3)+			; x (high, low)
	move.b	(a0)+,(a3)+
	addq.w	#1,a0
	move.b	(a0)+,(a3)+			; y
	dbra	d0,.rc
	dbra	d7,.ro
.rx:	movem.l	(sp)+,d2-d7/a2-a6
	rts

;;; ---- a polygon (a4): kept or not; kept: its entry at a6 (layer w, squared distance l, colour w, corners w, then
;;;      x, y words), its pointer into lr_idx sorted (the ground first, then far to near)
lr_poly:
	movem.w	4(a4),d0-d2			; the centre, from the eye
	sub.w	lr_pos,d0
	sub.w	lr_pos+2,d1
	sub.w	lr_pos+4,d2
	move.w	d0,d3
	muls	d3,d3
	move.w	d1,d4
	muls	d4,d4
	add.l	d4,d3
	move.w	d2,d4
	muls	d4,d4
	add.l	d4,d3				; the squared distance
	btst	#2,(a4)
	bne.s	.nr				; (the river: always)
	cmp.l	#%(FAR2)d,d3
	bgt	.no
.nr:	move.l	d3,lr_d2
	movem.w	10(a4),d4-d6			; facing: the normal . (eye - centre)
	muls	d0,d4
	muls	d1,d5
	muls	d2,d6
	add.l	d5,d4
	add.l	d6,d4
	neg.l	d4
	move.b	2(a4),d0			; the colour: the back's ...
	tst.l	d4
	ble.s	.bk
	move.b	1(a4),d0			; ... or the front's
	bra.s	.cl
.bk:	btst	#1,(a4)				; (solid and turned away: not drawn)
	bne	.no
.cl:	move.b	d0,lr_col
;;; the corners into the camera's axes
	lea	16(a4),a0
	lea	lr_c0,a1
	moveq	#0,d6
	move.b	3(a4),d6
	move.w	d6,lr_np
	subq.w	#1,d6
.tc:	movem.w	(a0)+,d0-d2
	sub.w	lr_pos,d0
	sub.w	lr_pos+2,d1
	sub.w	lr_pos+4,d2
	lea	lr_r,a2
	moveq	#2,d5
.ta:	move.w	(a2)+,d3
	muls	d0,d3
	move.w	(a2)+,d4
	muls	d1,d4
	add.l	d4,d3
	move.w	(a2)+,d4
	muls	d2,d4
	add.l	d4,d3
	asr.l	#8,d3
	asr.l	#6,d3
	move.w	d3,(a1)+
	dbra	d5,.ta
	dbra	d6,.tc
;;; clipped by the 5 planes (in turn between two lists)
	lea	lr_planes,a2
	lea	lr_c0,a0
	lea	lr_c1,a1
	moveq	#4,d5
.cp:	move.w	lr_np,d6
	bsr	lr_clip
	move.w	d6,lr_np
	cmp.w	#3,d6
	blo	.no
	tst.w	d0
	beq.s	.cn
	exg	a0,a1
.cn:	lea	10(a2),a2
	dbra	d5,.cp
;;; projected, rounded to the screen, duplicates dropped (a0: the clipped corners)
	lea	10(a6),a1			; the entry's corners
	moveq	#0,d5				; kept
	move.w	lr_np,d6
	subq.w	#1,d6
.pj:	movem.w	(a0)+,d0-d2
	muls	#%(FOC)d,d0
	divs	d2,d0
	add.w	#%(CX)d,d0
	muls	#%(FOC)d,d1
	divs	d2,d1
	neg.w	d1
	add.w	#%(CY)d,d1
	cmp.w	#%(LEFT)d,d0
	bge.s	.k1
	moveq	#%(LEFT)d,d0
.k1:	cmp.w	#%(RIGHT)d,d0
	ble.s	.k2
	move.w	#%(RIGHT)d,d0
.k2:	cmp.w	#%(TOP)d,d1
	bge.s	.k3
	moveq	#%(TOP)d,d1
.k3:	cmp.w	#%(BOT)d,d1
	ble.s	.k4
	move.w	#%(BOT)d,d1
.k4:	tst.w	d5
	beq.s	.ad
	cmp.w	-4(a1),d0
	bne.s	.ad
	cmp.w	-2(a1),d1
	beq.s	.dp
.ad:	move.w	d0,(a1)+
	move.w	d1,(a1)+
	addq.w	#1,d5
.dp:	dbra	d6,.pj
.ld:	cmp.w	#2,d5				; (the last as the first: dropped)
	blo.s	.l3
	move.l	10(a6),d0
	cmp.l	-4(a1),d0
	bne.s	.l3
	subq.w	#4,a1
	subq.w	#1,d5
	bra.s	.ld
.l3:	cmp.w	#3,d5
	blo	.no
	lea	10(a6),a0			; the area: not flat
	moveq	#0,d3
	move.w	d5,d6
	subq.w	#1,d6
.ar:	move.w	(a0),d0
	move.w	2(a0),d1
	lea	4(a0),a2
	tst.w	d6
	bne.s	.a1
	lea	10(a6),a2
.a1:	move.w	(a2),d2
	move.w	2(a2),d4
	muls	d4,d0				; x_k y_k+1
	muls	d2,d1				; x_k+1 y_k
	sub.l	d1,d0
	add.l	d0,d3
	addq.w	#4,a0
	dbra	d6,.ar
	tst.l	d3
	beq	.no
	moveq	#1,d0				; the entry
	and.b	(a4),d0
	move.w	d0,(a6)				; layer
	move.l	lr_d2,2(a6)
	moveq	#0,d1
	move.b	lr_col,d1
	move.w	d1,6(a6)
	move.w	d5,8(a6)
	lea	lr_idx,a0			; its pointer, sorted: after those that come first (stable)
	move.w	lr_n,d1
	lsl.w	#2,d1
	add.w	d1,a0
	move.l	lr_d2,d2
.so:	cmp.l	#lr_idx,a0
	beq.s	.sp
	move.l	-4(a0),a1
	cmp.w	(a1),d0
	blo.s	.sh				; (its layer after ours: moved on)
	bne.s	.sp
	cmp.l	2(a1),d2
	ble.s	.sp				; (as far or farther: stays first)
.sh:	move.l	-4(a0),(a0)
	subq.w	#4,a0
	bra.s	.so
.sp:	move.l	a6,(a0)
	addq.w	#1,lr_n
	lsl.w	#2,d5
	lea	10(a6,d5.w),a6			; the next entry
.no:	rts

;;; one plane: a0 = the corners (x, y, z words), d6 = how many, a2 = the plane (a, b, c, d, shift) -> a1 the corners
;;; on its side, d6 = how many. f = (a x + b y + c z + d) >> shift; an edge crossing it: t = (fa << 14) / (fa - fb),
;;; the new corner a + ((b - a) / 2 x t) >> 13
lr_clip:
	movem.l	d5/a0-a1/a3,-(sp)
	lea	lr_fv,a3				; the values
	moveq	#0,d3
	move.w	d6,d0
	subq.w	#1,d0
	move.l	a0,-(sp)
.cf:	move.w	(a2),d1
	muls	(a0)+,d1
	move.w	2(a2),d2
	muls	(a0)+,d2
	add.l	d2,d1
	move.w	4(a2),d2
	muls	(a0)+,d2
	add.l	d2,d1
	move.w	6(a2),d2
	ext.l	d2
	add.l	d2,d1
	move.w	8(a2),d2
	cmp.w	#1,d2
	beq.s	.s1
	asr.l	#8,d1
.s1:	asr.l	#1,d1
	move.w	d1,(a3)+
	or.w	d1,d3				; (any outside: its sign)
	dbra	d0,.cf
	move.l	(sp)+,a0
	tst.w	d3
	bpl	.all				; (all inside: kept as they are, nothing copied)
	lea	lr_fv,a3
	moveq	#0,d5				; out
	moveq	#0,d4				; k
.ed:	move.w	d4,d0
	addq.w	#1,d0
	cmp.w	d6,d0
	blo.s	.e1
	moveq	#0,d0				; k + 1, round
.e1:	move.w	d4,d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d2			; fa
	move.w	d0,d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d3			; fb
	move.w	d4,d1
	mulu	#6,d1
	lea	0(a0,d1.w),a5			; A
	tst.w	d2
	bmi.s	.e2
	move.l	(a5),(a1)+			; (in: kept)
	move.w	4(a5),(a1)+
	addq.w	#1,d5
.e2:	move.w	d2,d1
	eor.w	d3,d1
	bpl.s	.e4				; (both the same side)
	move.w	d0,d1
	mulu	#6,d1
	move.l	a6,-(sp)
	lea	0(a0,d1.w),a6			; B
	move.w	d2,d1
	ext.l	d1
	asl.l	#8,d1
	asl.l	#6,d1				; fa << 14
	sub.w	d3,d2				; fa - fb
	divs	d2,d1				; t (2.14)
	moveq	#2,d0
.e3:	move.w	(a6)+,d2
	sub.w	(a5),d2				; b - a
	asr.w	#1,d2
	muls	d1,d2
	asr.l	#8,d2
	asr.l	#5,d2
	add.w	(a5)+,d2
	move.w	d2,(a1)+
	dbra	d0,.e3
	move.l	(sp)+,a6
	addq.w	#1,d5
.e4:	addq.w	#1,d4
	cmp.w	d6,d4
	blo	.ed
	move.w	d5,d6
	movem.l	(sp)+,d5/a0-a1/a3
	moveq	#1,d0				; (clipped: the corners in a1)
	rts
.all:	movem.l	(sp)+,d5/a0-a1/a3
	moveq	#0,d0				; (not: still in a0)
	rts

;;; ---- the trees: each (place 3w, size w) too far for any of its polygons skipped, else its polygons built (a corner
;;;      = place + (size x the tree's corner) >> 14; the normals and colours the tree's) and each taken as the world's
lr_trees:
	lea	lr_tree,a3
	move.w	#%(NT)d-1,d7
.tr:	movem.w	(a3),d0-d2
	sub.w	lr_pos,d0
	sub.w	lr_pos+2,d1
	sub.w	lr_pos+4,d2
	muls	d0,d0
	muls	d1,d1
	muls	d2,d2
	add.l	d1,d0
	add.l	d2,d0
	cmp.l	#%(TCULL2)d,d0
	bgt.s	.tn
	lea	lr_ttm,a5
	moveq	#%(NTP)d-1,d6
.tp:	lea	lr_tp,a4
	move.l	(a5),(a4)			; flags, colours, corners
	move.l	10(a5),10(a4)			; the normal
	move.w	14(a5),14(a4)
	lea	4(a5),a0
	lea	4(a4),a1
	moveq	#0,d5				; the centre, then the 4 corners
.tc:	cmp.w	#1,d5
	bne.s	.t1
	lea	16(a5),a0
	lea	16(a4),a1
.t1:	moveq	#2,d4
	move.l	a3,a2
.t2:	move.w	(a0)+,d0
	muls	6(a3),d0
	asr.l	#8,d0
	asr.l	#6,d0
	add.w	(a2)+,d0
	move.w	d0,(a1)+
	dbra	d4,.t2
	addq.w	#1,d5
	cmp.w	#5,d5
	blo.s	.tc
	movem.l	d6-d7/a3/a5,-(sp)
	bsr	lr_poly
	movem.l	(sp)+,d6-d7/a3/a5
	lea	40(a5),a5
	dbra	d6,.tp
.tn:	addq.w	#8,a3
	dbra	d7,.tr
	rts

;;; ---- the car: its two boxes from the sample at a0 (place, way, slope) -> lr_cars (10 polygons)
lr_car_build:
	movem.w	(a0),d0-d2
	movem.w	d0-d2,lr_cp			; place
	move.w	8(a0),lr_cs			; side: (dz, 0, -dx)
	clr.w	lr_cs+2
	move.w	6(a0),d0
	neg.w	d0
	move.w	d0,lr_cs+4
	clr.w	lr_cu				; up
	move.w	#%(ONE)d,lr_cu+2
	clr.w	lr_cu+4
	movem.w	10(a0),d0-d2
	movem.w	d0-d2,lr_cl			; along (the slope)
	lea	lr_cars,a4
	lea	lr_carm,a3			; the model: a box: up, along (words), colours (bytes), 8 corners (a, b, c)
	moveq	#1,d7
.bx:	moveq	#2,d6				; the base: place + up x u + along x l
	lea	lr_cp,a0
	lea	lr_cb,a1
	lea	lr_cu,a2
	lea	lr_cl,a5
.bb:	move.w	(a2)+,d0
	muls	(a3),d0
	asl.l	#2,d0
	swap	d0
	move.w	(a5)+,d1
	muls	2(a3),d1
	asl.l	#2,d1
	swap	d1
	add.w	d1,d0
	add.w	(a0)+,d0
	move.w	d0,(a1)+
	dbra	d6,.bb
	lea	lr_cpts,a1			; the 8 corners: base + side x a + up x b + along x c
	lea	6(a3),a0
	moveq	#7,d6
.cq:	moveq	#2,d5
	lea	lr_cb,a2
	lea	lr_cs,a5
.cc:	move.w	(a5),d0
	muls	(a0),d0
	asl.l	#2,d0
	swap	d0
	move.w	6(a5),d1			; (up: lr_cu, 6 bytes on)
	muls	2(a0),d1
	asl.l	#2,d1
	swap	d1
	add.w	d1,d0
	move.w	12(a5),d1			; (along: lr_cl)
	muls	4(a0),d1
	asl.l	#2,d1
	swap	d1
	add.w	d1,d0
	add.w	(a2)+,d0
	move.w	d0,(a1)+
	addq.w	#2,a5
	dbra	d5,.cc
	addq.w	#6,a0
	dbra	d6,.cq
	lea	lr_cfaces,a2			; the 5 faces: corners (4 bytes), the normal's axis (0 side, 1 up, 2 along), sign
	moveq	#4,d6
.cf:	move.b	#3,(a4)				; solid, raised
	move.w	#4,d0
	move.b	d0,3(a4)
	lea	16(a4),a1
	moveq	#3,d5
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
.c4:	moveq	#0,d0
	move.b	(a2)+,d0
	mulu	#6,d0
	lea	lr_cpts,a0
	add.w	d0,a0
	move.w	(a0),d0
	move.w	d0,(a1)+
	ext.l	d0
	add.l	d0,d1
	move.w	2(a0),d0
	move.w	d0,(a1)+
	ext.l	d0
	add.l	d0,d2
	move.w	4(a0),d0
	move.w	d0,(a1)+
	ext.l	d0
	add.l	d0,d3
	dbra	d5,.c4
	asr.l	#2,d1
	asr.l	#2,d2
	asr.l	#2,d3
	movem.w	d1-d3,4(a4)			; the centre
	moveq	#0,d0				; the normal: sign x the axis
	move.b	(a2)+,d0
	mulu	#6,d0
	lea	lr_cs,a0
	add.w	d0,a0
	movem.w	(a0),d1-d3
	tst.b	(a2)+
	bpl.s	.np
	neg.w	d1
	neg.w	d2
	neg.w	d3
.np:	movem.w	d1-d3,10(a4)
	muls	#%(LT0)d,d1			; lit: the normal . the light
	muls	#%(LT1)d,d2
	muls	#%(LT2)d,d3
	add.l	d2,d1
	add.l	d3,d1
	asr.l	#8,d1
	asr.l	#6,d1
	bpl.s	.lp
	moveq	#0,d1
.lp:	move.l	#%(ONE)d,d0
	sub.l	d1,d0
	add.l	d0,d0
	asr.l	#8,d0
	asr.l	#6,d0				; 0, 1 or 2
	cmp.w	#1,d0
	bls.s	.l1
	moveq	#1,d0
.l1:	move.b	4(a3,d0.w),d0			; the box's colours
	move.b	d0,1(a4)
	move.b	d0,2(a4)
	lea	40(a4),a4
	dbra	d6,.cf
	lea	6+48(a3),a3			; the next box
	dbra	d7,.bx
	rts
'''
    return s % A

def sizes():
    """the work areas, from the 96 frames: the most polygons kept, their entries' bytes, the record's bytes (+ a margin)"""
    F = [frame(f)['faces'] for f in range(R.NFR)]
    n = max(len(x) for x in F); e = max(sum(10 + 4 * len(p) for _, p in x) for x in F)
    r = max(2 + sum(2 + 3 * len(p) for _, p in x) for x in F)
    return n + 16, e + 16 * 34, (r + 16 * 20 + 1) & ~1

def data(a, words):
    NMAX, EMAX, RMAX = sizes()
    a('\t.even')
    def poly(flags, cf, cb, cen, n, pts):
        p4 = pts + [pts[-1]] * (4 - len(pts))
        a('\tdc.b\t%d,%d,%d,%d\n\tdc.w\t%s' % (flags, cf, cb, len(pts), ','.join(str(v) for v in cen + n + [c for p in p4 for c in p])))
    a('lr_ttm:\t\t\t\t\t; a tree\'s polygons, to scale (size 1)')
    for t in TREE_T: poly(*t)
    a('lr_tree:\t\t\t\t; the trees: place, size (2.14)')
    for P, S_ in TREES: a('\tdc.w\t%d,%d,%d,%d' % (P[0], P[1], P[2], S_))
    a('lr_world:\t\t\t\t; the static world (gen_live_road.world_table)')
    for flags, cf, cb, cen, n, pts in STATIC:
        p4 = pts + [pts[-1]] * (4 - len(pts))
        a('\tdc.b\t%d,%d,%d,%d\n\tdc.w\t%s' % (flags, cf, cb, len(pts), ','.join(str(v) for v in cen + n + [c for p in p4 for c in p])))
    a('lr_track:\t\t\t\t; the centre line: place (9.7), way on the level (x, z), slope (2.14)')
    for k, (p, d, sl) in enumerate(TRACK):
        if k % 16 in (0, 3, 12): a('\tdc.w\t%s' % ','.join(str(v) for v in p + d + sl))
    a('lr_carm:\t\t\t\t; the car\'s boxes: up, along, colours, 8 corners (side, up, along)')
    for upo, alo, (w, h, l), cols in CAR_BOXES:
        v = []
        for i in (0, 1):
            for j in (0, 1):
                for kk in (0, 1):
                    v += [q((i - 0.5) * w), q(j * h), q((kk - 0.5) * l)]
        a('\tdc.w\t%d,%d\n\tdc.b\t%d,%d\n\tdc.w\t%s' % (q(upo), q(alo), cols[0], cols[1], ','.join(str(x) for x in v)))
    a('lr_cfaces:')
    order = [(i, j, kk) for i in (0, 1) for j in (0, 1) for kk in (0, 1)]
    for f, (ax, sg) in zip(BOX_FACES, FACE_N):
        a('\tdc.b\t%s,%d,%d' % (','.join(str(order.index(v)) for v in f), ax, sg))
    a('lr_planes:')
    for pl in PLANES: a('\tdc.w\t%s' % ','.join(str(v) for v in pl))
    for name, n in [('lr_pos', 6), ('lr_r', 6), ('lr_u', 6), ('lr_f', 6), ('lr_n', 2), ('lr_np', 2), ('lr_d2', 4),
                    ('lr_col', 2), ('lr_cp', 6), ('lr_cs', 6), ('lr_cu', 6), ('lr_cl', 6), ('lr_cb', 6), ('lr_cpts', 48),
                    ('lr_cars', 400), ('lr_tp', 40), ('lr_c0', 6 * MAXP), ('lr_c1', 6 * MAXP), ('lr_fv', 2 * MAXP),
                    ('lr_idx', 4 * NMAX), ('lr_ent', EMAX), ('lroad', RMAX)]:
        a('%s:\tdcb.b\t%d,0' % (name, n))
    a('\t.even')
