"""FXLAB's 3D: shaded meshes drawn by the CPU and the blitter together, with rasters (Timer B).
The CPU walks each face's edges; for each row the blitter fills all four planes in one smudge blit: plane 0 the
light (stepping through a level table by SRC_XINC), planes 1-3 the face's colour (SRC_YINC jumps to tables of
0s and 15s: the halftone RAM's first and last words are none and solid in every dither phase).
(C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D

QM, B = 192, 640                                    # the level table: its margin, a bank's entries
FOC = 200                                           # the focal length (pixels)

# ---------------------------------------------------------------- the objects
def cube():
    V = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    F = [((0, 1, 3, 2), 1), ((4, 6, 7, 5), 2), ((0, 4, 5, 1), 3), ((2, 3, 7, 6), 4), ((0, 2, 6, 4), 5), ((1, 5, 7, 3), 6)]
    return np.array(V, float), F, None

def torus(nu=10, nv=5, R=1.0, r=0.45):
    V, N, F = [], [], []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        for j in range(nv):
            b = 2 * math.pi * j / nv
            c = np.array([math.cos(a), math.sin(a), 0]) * R
            n = np.array([math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)])
            V.append(c + r * n); N.append(n)
    for i in range(nu):
        for j in range(nv):
            q = (i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + (j + 1) % nv, i * nv + (j + 1) % nv)
            F.append((q, 1 + (i // 2) % 3))
    return np.array(V), F, np.array(N)

def sphere(nlat=6, nlon=8):
    V, N, F = [], [], []
    for i in range(nlat + 1):
        t = math.pi * i / nlat
        for j in range(nlon):
            p = 2 * math.pi * j / nlon
            n = np.array([math.sin(t) * math.cos(p), -math.cos(t), math.sin(t) * math.sin(p)])
            V.append(n); N.append(n)
    for i in range(nlat):
        for j in range(nlon):
            q = (i * nlon + j, i * nlon + (j + 1) % nlon, (i + 1) * nlon + (j + 1) % nlon, (i + 1) * nlon + j)
            F.append((q, 1 + (j // 2 + i // 3) % 3))
    return np.array(V), F, np.array(N)

def rotm(ax, ay, az):
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

def frames(obj, nf, pose, light, cy=100, spec=0.0, flat=False, ymax=199):
    """pose(i) -> (rotation, translation); light: a point (camera space). Each frame: (P, faces) with faces
    (hue, q (screen-clockwise), corner levels), sorted far to near"""
    V, F, N = obj
    out = []
    Lp = np.array(light, float)
    for i in range(nf):
        Rm, T = pose(i)
        W = V @ Rm.T + T
        WN = None if N is None else N @ Rm.T
        P = [(int(round(160 + FOC * w[0] / w[2])), int(round(cy + FOC * w[1] / w[2]))) for w in W]
        faces = []
        for q, hue in F:
            c = W[list(q)].mean(0)
            n = np.zeros(3)                                 # (Newell: copes with a corner repeated)
            for k in range(4):
                p0, p1 = W[q[k]], W[q[(k + 1) % 4]]
                n += np.array([(p0[1] - p1[1]) * (p0[2] + p1[2]), (p0[2] - p1[2]) * (p0[0] + p1[0]), (p0[0] - p1[0]) * (p0[1] + p1[1])])
            if np.linalg.norm(n) < 1e-9: continue
            out_ = WN[list(q)].sum(0) if WN is not None else c - T      # outward
            if np.dot(n, out_) < 0: n = -n
            if np.dot(n, c) >= 0: continue                  # facing away from the camera (at the origin)
            nn = n / np.linalg.norm(n)
            lev = []
            for j in q:
                nv = nn if (flat or WN is None) else WN[j]
                ld = Lp - W[j]; dist = np.linalg.norm(ld); ld /= dist
                diff = max(0.0, float(np.dot(nv, ld)))
                v = -W[j] / np.linalg.norm(W[j])
                h = ld + v; h /= np.linalg.norm(h)
                s = max(0.0, float(np.dot(nv, h))) ** 24 * spec
                lev.append(int(round(240 * min(1.0, 0.10 + 0.95 * diff * (3.2 / dist) ** 0.6 + s))))
            qq = list(q)
            area = sum(P[qq[k]][0] * P[qq[(k + 1) % 4]][1] - P[qq[(k + 1) % 4]][0] * P[qq[k]][1] for k in range(4))
            if area == 0: continue
            if area < 0: qq = qq[::-1]; lev = lev[::-1]
            faces.append((c[2], hue, qq, lev))
        faces.sort(key=lambda f: -f[0])
        for x, y in P: assert 0 <= x <= 319 and 0 <= y <= ymax, (i, x, y)
        for h, q, l in [(f[1], f[2], f[3]) for f in faces]:
            xs = [P[j][0] for j in q]; assert (max(xs) >> 4) - (min(xs) >> 4) < 14
        out.append((P, [(h, q, l) for z, h, q, l in faces]))
    return out

def grads(P, q, lev):
    """a face's light as a plane over the screen (least squares through its corners): (gxw, gy, base) in .7
    levels - per word, per row, and at the centre of word 0 of row 0 (+ 64, the rounding). Steep or thin
    faces get a flatter plane, so a row (a word either side of the face) stays inside the table."""
    X = np.array([[1, P[j][0], P[j][1]] for j in q], float); L = np.array(lev, float)
    sol, res, rank, sv = np.linalg.lstsq(X, L, rcond=None)
    a0, gx, gy = sol if rank == 3 else (L.mean(), 0.0, 0.0)
    mx, my, ml = X[:, 1].mean(), X[:, 2].mean(), L.mean()
    for _ in range(40):
        vals = [ml + gx * (P[j][0] + dx - mx) + gy * (P[j][1] - my) for j in q for dx in (-16, 16)]
        if min(vals) >= -QM + 8 and max(vals) <= 240 + QM - 8 and abs(gx * 16) <= 32: break
        gx *= 0.8; gy *= 0.8
    else: gx = gy = 0.0
    gxw = int(round(gx * 16 * 128)); gyw = int(round(gy * 128))
    base = int(round(ml * 128 - gxw / 16 * mx - gyw * my + gxw / 2)) + 64
    return gxw, gyw, base

def edges(P, q):
    xl = {}; xr = {}
    for j in range(4):
        a, b = q[j], q[(j + 1) % 4]
        (xa, ya), (xb, yb) = P[a], P[b]
        if ya == yb: continue
        side = xr if yb > ya else xl
        if yb < ya: xa, ya, xb, yb = xb, yb, xa, ya
        dx = int((xb - xa) * 128 / (yb - ya)); dx = max(-32768, min(32767, dx))
        x = xa * 128
        for y in range(ya, yb): side[y] = x; x += dx
    return xl, xr

def model(fr, img=None):
    """the screen the asm draws (an index image): faces far to near"""
    P, faces = fr
    if img is None: img = np.zeros((200, 320), int)
    for hue, q, lev in faces:
        gxw, gyw, base = grads(P, q, lev)
        d = (gxw + 64) >> 7
        xl, xr = edges(P, q)
        for y in sorted(set(xl) & set(xr)):
            a0 = (xl[y] + 64) >> 7; a1 = min(319, ((xr[y] + 64) >> 7) - 1)
            if a1 < a0: continue
            wl = a0 >> 4
            idx = ((base + gyw * y + wl * gxw) >> 7) + QM
            ht = D.bayer_ht(y & 3)
            for k in range((a1 >> 4) - wl + 1):
                i = idx + k * d
                lv = max(0, min(15, (i - QM) >> 4))
                assert 0 <= i < B
                for x in range(16):
                    X = 16 * (wl + k) + x
                    if a0 <= X <= a1: img[y, X] = 2 * hue + ((ht[lv] >> (15 - x)) & 1)
    return img

def box(P, extra=()):
    xs = [p[0] for p in P] + [e[0] for e in extra]; ys = [p[1] for p in P] + [e[1] for e in extra]
    x0, x1, y0, y1 = max(0, min(xs)) >> 4, min(319, max(xs)) >> 4, max(0, min(ys)), min(199, max(ys))
    xc = (x1 - x0 + 1) * 4
    return [y0 * 160 + x0 * 8, xc, 160 - (xc - 1) * 2, y1 - y0 + 1]

def emit(a, words, name, F, boxes):
    """an object's frames: vertices, faces (with their light planes), boxes"""
    vv = []
    for P, faces in F:
        for x, y in P: vv += [x, y]
    words(name + 'v', vv)
    a('%sf:' % name)
    offs = []; pos = 0
    for P, faces in F:
        e = [len(faces)]
        for hue, q, lev in faces:
            gxw, gyw, base = grads(P, q, lev)
            e += [hue] + [j * 4 for j in q] + [gxw, gyw, (base >> 16) & 0xffff, base & 0xffff]
        offs.append(pos); pos += 2 * len(e)
        for k in range(0, len(e), 16): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in e[k:k + 16]))
    a('%so:' % name)
    for o in offs: a('\tdc.l\t%d' % o)
    words(name + 'b', [v for b in boxes for v in b])

def shared(a, words, bytes_):
    q = []
    for h in range(8):                                # a bank set a colour: the levels, then planes 1-3 solid
        q += [max(0, min(15, (i - QM) >> 4)) for i in range(B)]
        for p in range(3): q += [15 if h >> p & 1 else 0] * B
    words('mshq', q)
    words('mshht', [w for ph in range(4) for w in D.bayer_ht(ph)])

def hue_pal(hues, dark=0.22, tint=None):
    out = [0] * 16
    for h, c in enumerate(hues):
        if tint: c = [c[k] * tint[k] for k in range(3)]
        out[2 * (h + 1)] = D.ste(*(v * dark for v in c)); out[2 * (h + 1) + 1] = D.ste(*c)
    return out

def grad(stops, n):
    """a colour gradient through (pos 0-1, (r, g, b)) stops: n STE words"""
    out = []
    for i in range(n):
        t = i / max(1, n - 1)
        for k in range(len(stops) - 1):
            if stops[k][0] <= t <= stops[k + 1][0]:
                u = (t - stops[k][0]) / max(1e-9, stops[k + 1][0] - stops[k][0])
                c = [stops[k][1][m] + (stops[k + 1][1][m] - stops[k][1][m]) * u for m in range(3)]
                out.append(D.ste(*c)); break
        else: out.append(D.ste(*stops[-1][1]))
    assert len(out) == n
    return out

ENGINE = r''';;; ---- the mesh engine. a5: an object (dc.l vertices, faces, face offsets, boxes; dc.w the frame's vertex bytes),
;;; d0: its frame. mesh_clear: last time's box on this screen cleared, this frame's kept; mesh_faces: the faces
mesh_clear:	lea	$ffff8a00.w,a6
	move.w	d0,mshfr
	move.l	a5,mshob
	lea	mshbox,a4
	move.l	drawscr,d1
	cmp.l	scr0,d1
	beq.s	.b0
	addq.l	#8,a4
.b0:	tst.w	6(a4)
	beq.s	.nc
	moveq	#-1,d1
	move.w	d1,$28(a6)
	move.l	d1,$2a(a6)
	move.w	#2,$2e(a6)
	move.w	4(a4),$30(a6)
	move.l	drawscr,a0
	add.w	(a4),a0
	move.l	a0,$32(a6)
	move.w	2(a4),$36(a6)
	move.w	6(a4),$38(a6)
	move.w	#$0000,$3a(a6)
	move.w	d0,-(sp)
	move.w	#$8000,d0
	bsr	blit_go
	move.w	(sp)+,d0
.nc:	move.l	12(a5),a0			; this frame's box: kept for next time
	lsl.w	#3,d0
	add.w	d0,a0
	move.l	(a0)+,(a4)+
	move.l	(a0)+,(a4)+
	rts

;;; one edge: a0, a1 = its vertices (x, y); its x into the left or right table (.7)
msh_edge:	move.w	2(a0),d0			; y0
	move.w	2(a1),d1			; y1
	cmp.w	d0,d1
	beq.s	.no
	lea	mshxr,a2			; going down: the right side
	bgt.s	.dn
	exg	a0,a1				; going up: the left, walked downwards
	exg	d0,d1
	lea	mshxl,a2
.dn:	sub.w	d0,d1				; dy
	move.w	(a1),d2				; dx (.7)
	sub.w	(a0),d2
	ext.l	d2
	lsl.l	#7,d2
	divs	d1,d2
	bvc.s	.d0
	move.w	#32767,d2			; (too steep: clamped)
	tst.l	d2
	bpl.s	.d0
	move.w	#-32768,d2
.d0:	ext.l	d2
	moveq	#0,d4
	move.w	(a0),d4
	lsl.l	#7,d4
	add.w	d0,d0
	add.w	d0,a2
	subq.w	#1,d1
.lp:	move.w	d4,(a2)+
	add.l	d2,d4
	dbra	d1,.lp
.no:	rts

mesh_faces:
	lea	$ffff8a00.w,a6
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
	move.w	#8,$2e(a6)			; the rows' blits: plane to plane, smudge, the halftone
	move.w	#$ffff,$2a(a6)
	move.w	#$0103,$3a(a6)
	move.w	(a4)+,d7			; the faces (far to near)
	subq.w	#1,d7
	bmi	.done
.face:	move.w	d7,-(sp)
	move.l	mshvx,a5
	move.w	(a4)+,d0			; its colour: its bank set (+ the margin)
	mulu	#%(BS)d,d0
	add.l	#mshq+%(QM2)d,d0
	move.l	d0,mshbk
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
	move.w	(a4)+,d0			; its light: per word (gxw), per row (gy), at row 0 (base)
	move.w	d0,mshgx
	add.w	#64,d0				; SRC_XINC: 2 * round(gxw / 128) - the same for every row
	asr.w	#7,d0
	add.w	d0,d0
	move.w	d0,$20(a6)
	lea	mshsy,a0			; SRC_YINC for each word count: the next bank, back (n - 1) steps
	move.w	#%(B2)d,d1
	move.w	#$a000,mshct			; BUSY SMUDGE (no HOG: blit_go)
	tst.w	d0
	bpl.s	.sp
	sub.w	d0,d1				; going left: smudge takes the word read before, so FXSR
	move.w	#$a080,mshct			; reads one more (and SRC_YINC goes back one more)
.sp:	moveq	#13,d2				; (no face is wider than 14 words)
.sy:	move.w	d1,(a0)+
	sub.w	d0,d1
	dbra	d2,.sy
	move.w	(a4)+,mshgy
	move.l	(a4)+,mshbs
	move.l	a4,mshfp
	move.l	mshbk,a5
	moveq	#0,d6				; 4 passes, a row phase each: the halftone loaded once a pass
.ph:	move.w	d6,-(sp)
	add.w	mshym,d6			; the pass's first row
	cmp.w	mshym+2,d6
	bhs	.pe
	move.w	d6,d0				; its halftone: 16 levels (0 none, 15 solid: the colour planes)
	and.w	#3,d0
	lsl.w	#5,d0
	lea	mshht,a0
	add.w	d0,a0
	movem.l	(a0)+,d0-d3
	movem.l	d0-d3,(a6)
	movem.l	(a0),d0-d3
	movem.l	d0-d3,16(a6)
	move.w	mshgy,d5			; Lrow = base + gy * y; 4 gy a step
	move.w	d5,d4
	muls	d6,d4
	add.l	mshbs,d4
	ext.l	d5
	asl.l	#2,d5
	move.w	d6,d0				; the row's address
	mulu	#160,d0
	move.l	drawscr,a3
	add.l	d0,a3
	move.w	mshym+2,d7
	lea	mshxl,a0
	lea	mshxr,a1
	lea	mshsy,a2
.row:	move.w	d6,d0
	add.w	d0,d0
	move.w	0(a0,d0.w),d2			; x0 = round(xl)
	add.w	#64,d2
	lsr.w	#7,d2
	move.w	0(a1,d0.w),d3			; x1 = round(xr) - 1
	add.w	#64,d3
	lsr.w	#7,d3
	subq.w	#1,d3
	cmp.w	#319,d3
	ble.s	.c1
	move.w	#319,d3
.c1:	cmp.w	d2,d3
	blt	.nr
	move.w	d2,d1				; wl
	lsr.w	#4,d1
	move.w	d1,d0				; DST: the row + wl * 8
	lsl.w	#3,d0
	lea	0(a3,d0.w),a4
	move.l	a4,$32(a6)
	move.w	mshgx,d0			; SRC: the bank set + 2 round((Lrow + wl gxw) / 128) (+ 64: in base)
	muls	d1,d0
	add.l	d4,d0
	asr.l	#7,d0
	add.l	d0,d0
	add.l	a5,d0
	move.l	d0,$24(a6)
	move.w	d3,d0				; count - 1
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
.m1:	move.w	d1,$28(a6)
	move.w	d2,$2c(a6)
	move.w	d0,d1
	addq.w	#1,d1
	move.w	d1,$36(a6)
	add.w	d0,d0
	move.w	0(a2,d0.w),$22(a6)		; SRC_YINC: to the next plane's bank
	lsl.w	#2,d0				; DST_YINC: back to the next plane
	neg.w	d0
	addq.w	#2,d0
	move.w	d0,$30(a6)
	move.w	#4,$38(a6)			; the 4 planes: the blit's 4 lines
	move.w	mshct,$3c(a6)			; go (no HOG: restarted at once each turn, so the rasters get in)
.bw:	bset.b	#7,$3c(a6)
	nop
	bne.s	.bw
.nr:	add.l	d5,d4				; 4 rows on
	lea	640(a3),a3
	addq.w	#4,d6
	cmp.w	d7,d6
	blo	.row
.pe:	move.w	(sp)+,d6
	addq.w	#1,d6
	cmp.w	#4,d6
	blo	.ph
	move.l	mshfp,a4
.nf:	move.w	(sp)+,d7
	dbra	d7,.face
.done:	rts
''' % dict(QM2=QM * 2, B2=B * 2, BS=B * 8)

BSS = '''mshbox:\tds.w\t8
mshxl:\tds.w\t200
mshxr:\tds.w\t200
mshym:\tds.w\t2
mshbk:\tds.l\t1
mshgx:\tds.w\t1
mshgy:\tds.w\t1
mshct:\tds.w\t1
mshbs:\tds.l\t1
mshfp:\tds.l\t1
mshvx:\tds.l\t1
mshob:\tds.l\t1
mshfr:\tds.w\t1
mshsy:\tds.w\t14
mshinit:\tds.w\t1'''

def objdesc(a, name, nv):
    a('%sd:\tdc.l\t%sv,%sf,%so,%sb\n\tdc.w\t%d' % (name, name, name, name, name, nv * 4))

MESH_INIT = r'''mesh_init:	lea	mshbox,a0			; no old boxes
	moveq	#7,d0
.cl:	clr.w	(a0)+
	dbra	d0,.cl
	rts
'''

# ---------------------------------------------------------------- 11. the cube: a point light, a raster sky
NF11 = 128
HUES11 = [(240, 60, 50), (60, 220, 70), (60, 110, 255), (240, 210, 40), (220, 70, 230), (50, 210, 220)]
def pose11(i):
    a = 2 * math.pi * i / NF11
    return rotm(a, 2 * a + 0.4, 0.3 * math.sin(a)), np.array([0, 0, 5.4])
def frames11(): return frames(cube(), NF11, pose11, (-2.6, -2.4, 2.2), flat=True)
def _d11(a, words, bytes_):
    shared(a, words, bytes_)
    F = frames11()
    emit(a, words, 'cub', F, [box(P) for P, f in F])
    objdesc(a, 'cub', 8)
    words('fx11pal', hue_pal(HUES11))
    words('fx11sky', grad([(0, (0, 0, 30)), (0.55, (40, 10, 80)), (0.8, (150, 40, 90)), (1, (240, 130, 60))], 201))

FX = [dict(name='Hybrid: a Gouraud cube', init='fx11_init', frame='fx11_frame', pal='fx11pal', data=_d11,
    bss=BSS,
    page=['The CPU walks the edges of each face',
          'and works out where each row starts,',
          'ends and how its light changes. The',
          'blitter fills it: smudge mode, stepping',
          'through a table of levels by SRC_XINC,',
          'the end masks cutting it to the pixel.',
          'The 4 planes are the blit\'s 4 lines:',
          'SRC_YINC jumps to tables of 0s or 15s',
          'for the colour\'s planes. A blit a row.',
          'A point light: each face its gradient.',
          'Behind: rasters, Timer B, a line each.'],
    asm=ENGINE + MESH_INIT + r'''fx11_init:	bsr	mesh_init
	rts
fx11_frame:
	lea	cubd,a5
	move.w	ft,d0
	and.w	#%(M)d,d0
	bsr	mesh_clear
	bra	mesh_faces
''' % dict(M=NF11 - 1))]

# ---------------------------------------------------------------- 12. a torus over a raster sea, its reflection
NF12, HZ = 64, 120                                  # frames; the horizon
HUES12 = [(250, 80, 40), (250, 200, 50), (80, 180, 250)]
def pose12(i):
    a = 2 * math.pi * i / NF12
    return rotm(1.1 + 0.35 * math.sin(a), a, a * 2), np.array([0, 0, 6.0])
def frames12(): return frames(torus(), NF12, pose12, (-2.5, -3.5, 1.0), cy=60, spec=0.7, ymax=HZ - 1)
def _d12(a, words, bytes_):
    F = frames12()
    emit(a, words, 'tor', F, [box(P) for P, f in F])
    objdesc(a, 'tor', len(torus()[0]))
    words('fx12pal', hue_pal(HUES12))
    words('fx12pal2', hue_pal(HUES12, dark=0.3, tint=(0.45, 0.6, 0.85)))
    words('fx12ras', grad([(0, (10, 0, 40)), (0.6, (90, 20, 90)), (1, (240, 120, 60))], HZ) +
          grad([(0, (30, 60, 110)), (1, (0, 10, 40))], 201 - HZ))
FX.append(dict(name='Torus, a raster sea, reflection', init='fx12_init', frame='fx12_frame', pal='fx12pal', data=_d12,
    page=['The hybrid fill again, a smooth torus:',
          'a light a vertex, a glint, the faces',
          'drawn far to near.',
          'The sea: each row a blit, the planes',
          'its lines, reading the picture above',
          'upwards (a negative source step), with',
          'a skew a row for the ripples.',
          'Rasters: the sky and the sea a colour a',
          'line, and at the horizon Timer B swaps',
          'the palette for darker, bluer colours.'],
    asm=r'''fx12_init:	bsr	mesh_init
	rts
fx12_frame:
	lea	tord,a5
	move.w	ft,d0
	and.w	#%(M)d,d0
	bsr	mesh_clear
	bsr	mesh_faces
	moveq	#-1,d0				; the reflection: rows HZ.. from HZ-1 upwards, a skew a row
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	d0,$2c(a6)
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	#-134,$30(a6)			; DST_YINC: plane to plane
	move.w	#$0203,$3a(a6)
	moveq	#0,d7				; k: the row below the horizon
	move.l	drawscr,a2
	lea	%(HZ)d*160+8(a2),a3		; (dst: columns 16-303)
	lea	%(HZ1)d*160(a2),a4		; (src: the row above, going up)
	lea	sin15,a1
.rw:	move.w	d7,d0				; d = sin(5k - 6t) * (k + 8) / 96: wider down the sea
	mulu	#5,d0
	move.w	ft,d1
	mulu	#6,d1
	sub.w	d1,d0
	and.w	#255,d0
	move.b	0(a1,d0.w),d0
	ext.w	d0
	move.w	d7,d1
	addq.w	#8,d1
	muls	d1,d0
	divs	#96,d0
	add.w	#16,d0				; s = 16 + d (1 .. 31)
	move.w	d0,d1
	lsr.w	#4,d1
	lsl.w	#3,d1
	lea	0(a4,d1.w),a0
	move.l	a0,$24(a6)
	move.l	a3,$32(a6)
	move.w	#18,$36(a6)
	move.w	#4,$38(a6)
	and.w	#15,d0
	bne.s	.sk
	move.w	#-134,$22(a6)
	move.w	#$8000,d0
	bra.s	.go
.sk:	move.w	#-142,$22(a6)			; FXSR: one more read a line
	moveq	#16,d1
	sub.w	d0,d1
	move.w	d1,d0
	or.w	#$8080,d0
.go:	bsr	blit_go
	lea	160(a3),a3
	lea	-160(a4),a4
	addq.w	#1,d7
	cmp.w	#%(NR)d,d7
	blo.s	.rw
	rts
''' % dict(HZ=HZ, HZ1=HZ - 1, M=NF12 - 1, NR=200 - HZ)))

# ---------------------------------------------------------------- 13. a bouncing ball: a glint, a dithered shadow
NF13, FLOOR = 100, 176                               # frames (one bounce); the shadow's row
HUES13 = [(240, 50, 60), (250, 240, 230), (40, 120, 250)]
def ball_y(i):
    t = i / NF13
    return -1.7 + 2.98 * (2 * t - 1) ** 2            # (camera space: up is -y; 1.28: on the floor)
def pose13(i):
    a = 2 * math.pi * i / NF13
    return rotm(0.5, a, 0.35), np.array([1.1 * math.sin(a / 2) * 0, ball_y(i), 6.0])
def frames13(): return frames(sphere(), NF13, pose13, (-3.0, -4.0, 1.5), cy=100, spec=0.9)
def shadow(i):
    """the shadow's ellipse: (cx, half width, half height), smaller and fainter the higher the ball"""
    h = (1.28 - ball_y(i)) / 2.98                    # 0 on the floor .. 1 at the top
    return 160, int(54 - 26 * h), int(9 - 4 * h)
def _d13(a, words, bytes_):
    F = frames13()
    boxes = []
    for i, (P, f) in enumerate(F):
        cx, hw, hh = shadow(i)
        boxes.append(box(P, [(cx - hw, FLOOR - hh), (cx + hw, FLOOR + hh)]))
    emit(a, words, 'bal', F, boxes)
    objdesc(a, 'bal', len(sphere()[0]))
    sh = []
    for i in range(NF13):
        cx, hw, hh = shadow(i)
        rows = []
        for dy in range(-hh, hh + 1):
            w = int(hw * math.sqrt(max(0, 1 - (dy / (hh + 0.5)) ** 2)))
            if w > 0: rows += [FLOOR + dy, cx - w, cx + w - 1]
        sh += ([len(rows) // 3] + rows + [0] * 60)[:58]
    words('fx13sh', sh)
    pal = hue_pal(HUES13)
    pal[8] = D.ste(20, 30, 40)
    for k in range(9, 16): pal[k] = pal[k - 8]
    words('fx13pal', pal)
    words('fx13ras', grad([(0, (20, 50, 120)), (0.6, (120, 170, 230)), (1, (200, 220, 240))], 120) +
          grad([(0, (90, 120, 80)), (1, (30, 70, 30))], 81))
    words('fx13dith', [0xaaaa, 0x5555] * 8)
FX.append(dict(name='A ball, a glint, a shadow', init='fx13_init', frame='fx13_frame', pal='fx13pal', data=_d13,
    page=['A smooth sphere, the same hybrid fill;',
          'a glint where the light reflects at the',
          'eye, folded into the levels.',
          'Its shadow: plane 3, a blit a row of',
          'the ellipse, the end masks its edge,',
          'the halftone a checker (HOP 1): half',
          'the floor shows through. The ball\'s',
          'colour tables clear plane 3: it hides',
          'its shadow for nothing.',
          'Rasters: sky and grass a line at a time.'],
    asm=r'''fx13_init:	bsr	mesh_init
	rts
fx13_frame:
	lea	bald,a5
	move.w	ft,d0
	ext.l	d0
	divu	#%(NF)d,d0
	swap	d0
	move.w	d0,-(sp)
	bsr	mesh_clear
	lea	fx13dith,a0			; the shadow: the halftone a checker
	move.l	a6,a1
	moveq	#7,d0
.ht:	move.l	(a0)+,(a1)+
	dbra	d0,.ht
	move.w	#$0103,$3a(a6)
	move.w	#8,$2e(a6)
	move.w	(sp)+,d0
	mulu	#116,d0
	lea	fx13sh,a4
	add.w	d0,a4
	move.w	(a4)+,d7
	subq.w	#1,d7
	bmi	.fc
.sr:	move.w	(a4)+,d6			; a row: y, x0, x1
	move.w	(a4)+,d4
	move.w	(a4)+,d5
	move.w	d4,d1
	lsr.w	#4,d1
	move.w	d5,d2
	lsr.w	#4,d2
	sub.w	d1,d2				; (count - 1)
	moveq	#-1,d3
	and.w	#15,d4
	lsr.w	d4,d3
	moveq	#-1,d0
	not.w	d5
	and.w	#15,d5
	lsl.w	d5,d0
	tst.w	d2
	bne.s	.m1
	and.w	d0,d3
.m1:	move.w	d3,$28(a6)
	move.w	#$ffff,$2a(a6)
	move.w	d0,$2c(a6)
	move.w	d6,d0
	mulu	#160,d0
	lsl.w	#3,d1
	add.w	d1,d0
	move.l	drawscr,a0
	add.l	d0,a0
	addq.l	#6,a0				; plane 3
	move.l	a0,$32(a6)
	addq.w	#1,d2
	move.w	d2,$36(a6)
	move.w	#1,$38(a6)
	move.w	d6,d0				; the halftone line: the row's (the checker by row)
	and.w	#1,d0
	or.w	#$80,d0
	lsl.w	#8,d0
	bsr	blit_go
	dbra	d7,.sr
.fc:	bra	mesh_faces
''' % dict(NF=NF13)))
