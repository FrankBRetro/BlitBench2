"""The road screen for gen.py: a camera following a car round a figure-of-eight circuit - a viaduct where it crosses
itself, a bridge over a river, alternating road colours, kerbs, trees, pillars. The maths precalculated per frame
(3D near clipping, projection, clipping to the screen, the drawing order); the drawing done in real time (the sky
and the grass, then each polygon by the chosen filler). (C) 2026 Francis C Bullen"""
import math
import numpy as np

NFR = 96                       # frames round the circuit
NSEG = 72                      # road segments
FOCAL, CX, CY = 150.0, 160.0, 111.0
PITCH = 0.22                   # camera tilt down (radians): the horizon on one row
HZ = int(round(CY - FOCAL * math.tan(PITCH)))
TOP, BOT, LEFT, RIGHT = 22, 199, 0, 319
FAR = 38.0                     # draw distance
ZNEAR = 0.35
A, B, H = 34.0, 52.0, 2.6      # the figure of eight; the raised section's height
ROADW, KERB = 2.2, 0.45
LIGHT = np.array([-0.5, 0.75, -0.45]); LIGHT /= np.linalg.norm(LIGHT)

# the palette (STE: 4 bits a gun, the 4th bit the low one) and the colour numbers
PAL = {0: 0x000, 1: 0x6af, 2: 0x384, 3: 0x262, 4: 0x999, 5: 0x666, 6: 0x24c, 7: 0xd22, 8: 0x811,
       9: 0x4b4, 10: 0x283, 11: 0x152, 12: 0x742, 13: 0xbb9, 14: 0x775, 15: 0xfff}
SKY, GRASS, GRASS2, ROAD1, ROAD2, RIVER, RED, RED2 = 1, 2, 3, 4, 5, 6, 7, 8
TREE = (9, 10, 11); TRUNK = 12; STONE = (13, 14); WHITE = 15
def ste(rgb):
    def g(v): return ((v >> 1) | ((v & 1) << 3)) & 15
    return (g(rgb >> 8 & 15) << 8) | (g(rgb >> 4 & 15) << 4) | g(rgb & 15)
PALETTE = [ste(PAL[i]) for i in range(16)]

def track(t):
    t = t % (2 * math.pi)
    x = A * math.sin(t); z = B * math.sin(t) * math.cos(t)
    c = math.cos(t)                                           # raised round t = 0 (the crossing at t = 0 / pi)
    u = min(1.0, max(0.0, (c - 0.05) / 0.45))
    return np.array([x, H * u * u * (3 - 2 * u), z])

_TS = np.linspace(0, 2 * math.pi, 4001)
_P = np.array([[A * math.sin(t), B * math.sin(t) * math.cos(t)] for t in _TS])
_L = np.concatenate([[0], np.cumsum(np.hypot(*(np.diff(_P, axis=0).T)))])
LAP = _L[-1]
def t_at(u):
    """t at the fraction u of the lap's length"""
    u = u % 1.0
    return float(np.interp(u * LAP, _L, _TS))
def frame_t(i): return t_at(i / NSEG)
def tangent(t, e=1e-3):
    d = track(t + e) - track(t - e); d[1] = 0; return d / np.linalg.norm(d)
def side(t):
    d = tangent(t); return np.array([d[2], 0.0, -d[0]])     # to the right of the direction of travel

# ---------------------------------------------------------------- the world: polygons (colour, points, layer, cull)
def box(c, ax, ay, az, size, colours, cull=True):
    """an axis-aligned-in-its-frame box: c = the bottom centre, ax/az the horizontal axes, size = (w, h, l)"""
    w, h, l = size; out = []
    P = {}
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                P[i, j, k] = c + ax * (i - 0.5) * w + ay * j * h + az * (k - 0.5) * l
    faces = [((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
             ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
             ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))]
    for f in faces:
        pts = [P[v] for v in f]
        out.append(dict(pts=pts, colour=colours, layer=1, cull=cull))
    return out

def world():
    W = []
    ts = [frame_t(i) for i in range(NSEG + 1)]
    for i in range(NSEG):
        t0, t1 = ts[i], ts[i + 1]
        p0, p1 = track(t0), track(t1); s0, s1 = side(t0), side(t1)
        lay = 0 if p0[1] < 0.02 and p1[1] < 0.02 else 1
        up = np.array([0, 0.01, 0])
        road = [p0 - s0 * ROADW, p1 - s1 * ROADW, p1 + s1 * ROADW, p0 + s0 * ROADW]
        W.append(dict(pts=road, colour=ROAD1 if i % 2 else ROAD2, layer=lay, cull=False, road=True))
        for sg in (-1, 1):                                    # kerbs: red / white
            k = [p0 + s0 * sg * ROADW, p1 + s1 * sg * ROADW, p1 + s1 * sg * (ROADW + KERB), p0 + s0 * sg * (ROADW + KERB)]
            W.append(dict(pts=[q + up for q in k], colour=RED if i % 2 else WHITE, layer=lay, cull=False, road=True))
        if p0[1] > 0.3 or p1[1] > 0.3:                        # raised: parapets, the deck's edge, pillars
            for sg in (-1, 1):
                e0 = p0 + s0 * sg * (ROADW + KERB); e1 = p1 + s1 * sg * (ROADW + KERB)
                lift = np.array([0, 0.3, 0]); drop = np.array([0, -0.5, 0])
                W.append(dict(pts=[e0, e1, e1 + lift, e0 + lift], colour=STONE, layer=1, cull=False, wall=True))
                W.append(dict(pts=[e0 + drop, e1 + drop, e1, e0], colour=STONE, layer=1, cull=False, wall=True))
            if i % 4 == 0 and p0[1] > 1.0:                    # pillars
                d = tangent(t0)
                W += box(np.array([p0[0], 0, p0[2]]), s0, np.array([0, 1.0, 0]), d, (1.0, p0[1] - 0.5, 1.0), STONE)
    # the river: a strip on the ground across the raised section (t ~ 0.9)
    tr = t_at(0.11); pr = track(tr); d = tangent(tr); s = side(tr)
    W.append(dict(pts=[pr - s * 60 - d * 3 + [0, 0.002, 0], pr - s * 60 + d * 3 + [0, 0.002, 0],
                       pr + s * 60 + d * 3 + [0, 0.002, 0], pr + s * 60 - d * 3 + [0, 0.002, 0]],
                  colour=RIVER, layer=0, cull=False, river=True))
    # trees: along both sides, away from any road and the river
    rng = np.random.default_rng(7)
    centre = [track(frame_t(i / 4)) for i in range(NSEG * 4)]
    for i in range(0, NSEG, 2):
        t = frame_t(i + 0.5)
        for sg in (-1, 1):
            p = track(t) + side(t) * sg * (ROADW + 3.2 + rng.uniform(0, 2.5)); p[1] = 0
            if min(np.hypot(*(q - p)[[0, 2]]) for q in centre) < ROADW + 2.4: continue
            if abs(np.dot(p - pr, d)) < 5: continue
            W += tree(p, rng.uniform(0.85, 1.25))
    return W

def tree(p, sc):
    out = box(p, np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), (0.35 * sc, 1.1 * sc, 0.35 * sc), (TRUNK,))
    out = [f for f in out if not np.allclose(f['pts'][0][1], f['pts'][1][1]) or f['pts'][0][1] < 0.5]
    top = p + np.array([0, 4.0 * sc, 0]); r = 1.25 * sc; base = p + np.array([0, 0.9 * sc, 0])
    corners = [base + np.array([r * math.cos(a), 0, r * math.sin(a)]) for a in (0.3, 0.3 + math.pi / 2, 0.3 + math.pi, 0.3 + 3 * math.pi / 2)]
    for k in range(4):
        out.append(dict(pts=[corners[k], corners[(k + 1) % 4], top][::-1], colour=TREE, layer=1, cull=True))
    return out

def car(t):
    p = track(t); d = tangent(t); s = side(t)
    slope = (track(t + 0.02) - track(t - 0.02)); up = np.array([0, 1.0, 0])
    fwd = slope / np.linalg.norm(slope)
    return (box(p + up * 0.12, s, up, fwd, (1.3, 0.5, 2.3), (RED, RED2)) +
            box(p + up * 0.62 - fwd * 0.15, s, up, fwd, (1.0, 0.42, 1.1), (RED2, RED)))

# ---------------------------------------------------------------- the camera and the clipping
def camera(f):
    u = f / NFR
    tc = t_at(u)                                              # the car's place
    pos = track(t_at(u - 9.0 / LAP)) + np.array([0, 4.0, 0])  # the camera: 9 units behind it, up
    look = track(t_at(u + 6.0 / LAP)); fwd = look - pos; fwd[1] = 0; fwd /= np.linalg.norm(fwd)
    right = np.array([fwd[2], 0, -fwd[0]])
    # pitch: tilt the forward / up axes down by PITCH
    up0 = np.array([0, 1.0, 0])
    F = fwd * math.cos(PITCH) - up0 * math.sin(PITCH); U = up0 * math.cos(PITCH) + fwd * math.sin(PITCH)
    return tc, pos, right, U, F

def clip_near(P):
    out = []
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        ina, inb = a[2] >= ZNEAR, b[2] >= ZNEAR
        if ina: out.append(a)
        if ina != inb:
            u = (ZNEAR - a[2]) / (b[2] - a[2]); out.append(a + (b - a) * u)
    return out

def clip2d(P):
    for axis, lim, keep_ge in ((0, LEFT, True), (0, RIGHT, False), (1, TOP, True), (1, BOT, False)):
        out = []
        for k in range(len(P)):
            a, b = P[k], P[(k + 1) % len(P)]
            ina = a[axis] >= lim if keep_ge else a[axis] <= lim
            inb = b[axis] >= lim if keep_ge else b[axis] <= lim
            if ina: out.append(a)
            if ina != inb:
                u = (lim - a[axis]) / (b[axis] - a[axis]); out.append(a + (b - a) * u)
        P = out
        if not P: return []
    return P

def light(n, colours):
    if len(colours) == 1: return colours[0]
    lit = max(0.0, float(n @ LIGHT))
    k = min(len(colours) - 1, int((1 - lit) * len(colours)))
    return colours[k]

def frames(W=None):
    W = W or world(); out = []
    for f in range(NFR):
        tc, pos, R, U, Fw = camera(f)
        polys = W + car(tc)
        drawn = []
        for poly in polys:
            P3 = poly['pts']
            n = np.cross(P3[1] - P3[0], P3[2] - P3[0]); nn = np.linalg.norm(n)
            if nn < 1e-9: continue
            n /= nn
            centre = sum(P3) / len(P3)
            if poly['cull'] and n @ (pos - centre) <= 0: continue
            dist = np.linalg.norm(centre - pos)
            if dist > FAR and not poly.get('river'): continue
            C = [np.array([(p - pos) @ R, (p - pos) @ U, (p - pos) @ Fw]) for p in P3]
            C = clip_near(C)
            if len(C) < 3: continue
            S2 = [np.array([CX + FOCAL * c[0] / c[2], CY - FOCAL * c[1] / c[2]]) for c in C]
            S2 = clip2d(S2)
            pts = []
            for p in S2:
                q = (int(round(min(RIGHT, max(LEFT, p[0])))), int(round(min(BOT, max(TOP, p[1])))))
                if not pts or q != pts[-1]: pts.append(q)
            while len(pts) > 1 and pts[0] == pts[-1]: pts.pop()
            if len(pts) < 3: continue
            area = sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts)))
            if area == 0: continue
            colour = poly['colour'] if isinstance(poly['colour'], int) else light(n if n @ (pos - centre) > 0 else -n, poly['colour'])
            drawn.append((poly['layer'], -dist, colour, pts))
        drawn.sort(key=lambda d: (d[0], d[1]))                # the ground first, then far to near
        faces = [(c, pts) for _, _, c, pts in drawn]
        out.append(dict(faces=faces))
    return out

def records(F):
    """per frame: the polygon count, then each: colour, $80 | corners, the corners (x word, y byte)"""
    offs = []; b = bytearray()
    for fr in F:
        offs.append(len(b))
        b += len(fr['faces']).to_bytes(2, 'big')
        for c, pts in fr['faces']:
            b += bytes([c, 0x80 | len(pts)])
            for x, y in pts: b += x.to_bytes(2, 'big') + bytes([y])
        if len(b) & 1: b += b'\0'
    return offs, bytes(b)

def as_vfaces(fr):
    """the frame as the mirrors want it: corners in a list, faces by index"""
    v = []; faces = []
    for c, pts in fr['faces']:
        idx = []
        for p in pts: idx.append(len(v)); v.append(p)
        faces.append((c, idx))
    return dict(v=v, faces=faces)

if __name__ == '__main__':
    import time
    t0 = time.time(); F = frames(); offs, rec = records(F)
    n = [len(fr['faces']) for fr in F]; nc = max(len(p) for fr in F for _, p in fr['faces'])
    print('horizon row', HZ, 'polygons a frame %d..%d (mean %.0f), most corners %d' % (min(n), max(n), sum(n) / len(n), nc))
    print('data %d bytes (%d frames, %.0f a frame), %.1fs' % (len(rec), NFR, len(rec) / NFR, time.time() - t0))

# ---------------------------------------------------------------- the 68000 side
R1 = 'ROAD   FILL SPAN CPU   POLYGONS 000     '
assert len(R1) == 40
F_FILL, F_POLY = R1.index('SPAN'), R1.index('POLYGONS ') + 12

def road_asm():
    return ''';;; ---- the road screen: the frame's precalculated polygons (inline corners, in drawing order)
road_frame:
	move.w	roadf,d0
	addq.w	#1,roadf
	cmp.w	#%d,roadf
	blo.s	.w
	clr.w	roadf
.w:	move.w	buf,d1
	add.w	d1,d1
	lea	cbfr,a0
	move.w	d0,0(a0,d1.w)			; (the frame in this buffer: for the tests)
	tst.w	live
	beq.s	.pre
	clr.w	litok				; (the light's map shares the live road's work area)
	move.l	d7,-(sp)			; live: the 68000 works the frame out (gen_live_road.py) into lroad
	move.w	d0,d7
	bsr	live_road
	move.l	(sp)+,d7
	lea	lroad,a5
	bra.s	.got
.pre:	add.w	d0,d0
	add.w	d0,d0
	lea	roadoff,a0
	move.l	0(a0,d0.w),d0
	lea	roaddat,a5
	add.l	d0,a5
.got:	move.w	(a5)+,objn
	move.l	a5,objf
	clr.l	cbval				; (no boxes: the whole view is redrawn)
	bsr	road_bg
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

;;; the sky (rows %d-%d) and the grass (to the bottom): the CPU (movem, from the bottom up), or 8 blits (a plane
;;; each: HOP all ones, OP ones or zeros from the colour)
road_bg:
	move.w	fill,d0
	btst	#0,d0
	bne.s	.blt
	moveq	#%d,d0				; the sky's colour
	move.l	drawscr,a1
	lea	%d*160(a1),a1			; the end of the sky
	move.w	#%d*5-1,d7			; rows x 5 movems (32 bytes)
	bsr.s	.cpu
	moveq	#%d,d0				; the grass
	move.l	drawscr,a1
	lea	200*160(a1),a1
	move.w	#%d*5-1,d7
.cpu:	lsl.w	#3,d0
	lea	collong,a0
	add.w	d0,a0
	move.l	(a0)+,d0			; planes 0:1
	move.l	(a0),d1				; planes 2:3
	move.l	d0,d2
	move.l	d1,d3
	move.l	d0,d4
	move.l	d1,d5
	move.l	d0,a2
	move.l	d1,a3
.l:	movem.l	d0-d5/a2-a3,-(a1)		; 32 bytes: 4 groups
	dbra	d7,.l
	rts
.blt:	move.w	#8,$ffff8a2e.w			; DST_XINC
	move.w	#8,$ffff8a30.w			; DST_YINC: from the last group to the next row's first
	move.w	#20,$ffff8a36.w			; X_COUNT
	move.l	drawscr,a1
	lea	%d*160(a1),a1
	moveq	#%d,d0
	move.w	#%d,d1
	bsr.s	.bb
	move.l	drawscr,a1
	lea	%d*160(a1),a1
	moveq	#%d,d0
	move.w	#%d,d1
.bb:	moveq	#3,d2
.bp:	move.l	a1,$ffff8a32.w			; DST_ADDR
	move.w	d1,$ffff8a38.w			; Y_COUNT
	move.w	#$0000,d3			; HOP 0, OP 0: zeros ...
	lsr.w	#1,d0
	bcc.s	.z
	moveq	#$0f,d3				; ... or OP 15: ones
.z:	move.w	d3,$ffff8a3a.w
	move.w	#$c000,$ffff8a3c.w		; go
	addq.w	#2,a1
	dbra	d2,.bp
	rts

;;; ---- the road's status lines
road_status:
	lea	rline,a0
	move.w	fill,d0
	lsl.w	#3,d0
	lea	txt_fill,a1
	add.w	d0,a1
	lea	%d(a0),a2
	moveq	#7,d0
.f:	move.b	(a1)+,(a2)+
	dbra	d0,.f
	move.w	objn,d0
	lea	rline+%d,a0
	moveq	#3,d1
	bsr	putnum
	bsr	cube_status_nums		; the second row: the cube's (VBL, FPS, frame)
	lea	cbline+40,a0
	lea	rline+40,a1
	moveq	#39,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	lea	rline,a3
	bra	draw_text
''' % (NFR, TOP, HZ - 1, SKY, HZ, HZ - TOP, GRASS, 200 - HZ,
       TOP, SKY, HZ - TOP, HZ, GRASS, 200 - HZ, F_FILL, F_POLY)

def road_data(a, words, bytes_):
    F = frames()
    offs, rec = records(F)
    a('\t.even')
    a('roadoff:\tdc.l\t' + ','.join(str(o) for o in offs))
    words('roadpal', PALETTE, 16)
    a("rline:\tdc.b\t'%s'\n\tdc.b\t'%s'" % (R1, ' ' * 40))
    a('\t.even')
    a('roaddat:')
    for i in range(0, len(rec), 32):
        a('\tdc.b\t' + ','.join(str(b) for b in rec[i:i + 32]))
    return F

BSS = '''roadf:	ds.w	1
fnv:	ds.w	1
fnext:	ds.l	1
'''
