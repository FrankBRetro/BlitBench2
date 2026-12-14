"""FXLAB: shaded glenz vectors - transparent faces filled by one XOR blit a plane. The CPU XORs one pixel a column
for each edge (pre-worked: each edge's start, slope and length); a blit per plane with its source the row above
its destination then carries the XOR down the screen, filling between the edges. Front faces' light in planes
2-3, back faces' in 0-1, the palette mixing them. (C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D
import fx_mesh as M

NF = 128
PHI = (1 + 5 ** 0.5) / 2
ICO_V = np.array([(-1, PHI, 0), (1, PHI, 0), (-1, -PHI, 0), (1, -PHI, 0), (0, -1, PHI), (0, 1, PHI), (0, -1, -PHI), (0, 1, -PHI),
                  (PHI, 0, -1), (PHI, 0, 1), (-PHI, 0, -1), (-PHI, 0, 1)], float) / 1.9
ICO_F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
LIGHT = np.array([-0.4, -0.6, -0.7]); LIGHT /= np.linalg.norm(LIGHT)
FRONT = [(0, 0, 0), (60, 180, 255), (130, 220, 255), (220, 245, 255)]
BACK = [(0, 0, 0), (110, 30, 100), (190, 60, 130), (255, 120, 170)]

def frames():
    out = []
    for i in range(NF):
        a = 2 * math.pi * i / NF
        R = M.rotm(a, 2 * a, 0.7 * math.sin(a))
        Wc = ICO_V @ R.T * 1.5 + np.array([0.9 * math.sin(a), 0.25 * math.sin(3 * a), 4.2])
        P = [(int(round(160 + 160 * w[0] / w[2])), int(round(100 + 160 * w[1] / w[2]))) for w in Wc]
        bits = {}
        for f in ICO_F:
            n = np.cross(Wc[f[1]] - Wc[f[0]], Wc[f[2]] - Wc[f[0]]); n /= np.linalg.norm(n)
            c = Wc[list(f)].mean(0)
            if np.dot(n, c - Wc.mean(0)) < 0: n = -n
            front = np.dot(n, c) < 0
            d = np.dot(n if front else -n, -LIGHT) * 0.5 + 0.5
            lv = 1 + min(2, int(d ** 1.5 * 3))
            for b in range(2):
                if lv >> b & 1:
                    p = (2 if front else 0) + b
                    for k in range(3):
                        e = tuple(sorted((f[k], f[(k + 1) % 3])))
                        bits[(p, e)] = bits.get((p, e), 0) ^ 1      # (an edge two faces share in a plane cancels)
        planes = [[e for (p, e), v in bits.items() if p == pl and v] for pl in range(4)]
        out.append((P, planes))
    return out

def edge(P, a, b):
    """x0, count, y start and slope (.7): the pixel each column x0 .. x0+count-1, y = floor(yf / 128)"""
    (x0, y0), (x1, y1) = P[a], P[b]
    if x0 == x1: return None
    if x0 > x1: x0, y0, x1, y1 = x1, y1, x0, y0
    dx, dy = x1 - x0, y1 - y0
    s = int(round(dy * 128 / dx))
    yf = int(math.floor((y0 + dy * 0.5 / dx + 0.5) * 128))
    return x0, dx, yf, s

def model(fr):
    P, planes = fr
    bm = np.zeros((4, 200, 320), np.uint8)
    for p in range(4):
        for a, b in planes[p]:
            e = edge(P, a, b)
            if e is None: continue
            x0, n, yf, s = e
            for k in range(n):
                y = (yf + k * s) >> 7
                bm[p, y, x0 + k] ^= 1
        for y in range(1, 200): bm[p, y] ^= bm[p, y - 1]
    return bm[0] | bm[1] << 1 | bm[2] << 2 | bm[3] << 3

def _data(a, words, bytes_):
    F = frames()
    a('glzf:')
    offs = []; pos = 0
    for P, planes in F:
        xs = [x for x, y in P]; ys = [y for x, y in P]
        y0, y1 = min(ys), max(ys); w0, w1 = min(xs) >> 4, max(xs) >> 4
        nw = w1 - w0 + 1
        e = [y0 * 160 + w0 * 8, nw * 4, 160 - (nw * 4 - 1) * 2, y1 - y0 + 1,       # the clear: offset, xcount, yinc, rows
             y0 * 160 + w0 * 8, nw, 160 - (nw - 1) * 8, y1 - y0]                    # the fill: offset, xcount, yinc, rows - 1
        for p in range(4):
            es = [edge(P, x, y) for x, y in planes[p]]
            es = [v for v in es if v is not None]
            e.append(len(es))
            for x0, n, yf, s in es: e += [x0 * 2, n - 1, yf, s]
        offs.append(pos); pos += 2 * len(e)
        for k in range(0, len(e), 16): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in e[k:k + 16]))
    a('glzo:')
    for o in offs: a('\tdc.l\t%d' % o)
    words('glzpal', [mix(c >> 2, c & 3) for c in range(16)])

def mix(fl, bl, bg=(0, 0, 0)):
    c = np.array(bg, float)
    if bl: c = 0.5 * c + 0.5 * np.array(BACK[bl])
    if fl: c = 0.62 * c + 0.38 * np.array(FRONT[fl]) if bl else 0.3 * c + 0.7 * np.array(FRONT[fl])
    return D.ste(*c)

FX = [dict(name='Glenz: transparent, shaded', init='glz_init', frame='glz_frame', pal='glzpal', data=_data,
    bss='glzbox:\tds.w\t8',
    page=['Glass faces, filled by one blit a',
          'plane: the CPU XORs one pixel a column',
          'for each edge; then a blit whose source',
          'is the row above its destination XORs',
          'down the screen, reading what it has',
          'just written - so it fills between the',
          'edges, holes and overlaps for nothing.',
          'Front faces\' light in planes 2-3, back',
          'faces\' in 0-1: the palette mixes them,',
          'so you see the far faces through the',
          'near ones. 4 fills a frame.'],
    asm=r'''glz_init:	lea	glzbox,a0
	moveq	#7,d0
.cl:	clr.w	(a0)+
	dbra	d0,.cl
	rts
glz_frame:
	lea	$ffff8a00.w,a6
	move.w	ft,d0				; this frame's record
	and.w	#%(M)d,d0
	lsl.w	#2,d0
	lea	glzo,a0
	move.l	0(a0,d0.w),d0
	lea	glzf,a3
	add.l	d0,a3
	lea	glzbox,a4			; this screen's last box: cleared (4 planes)
	move.l	drawscr,d0
	cmp.l	scr0,d0
	beq.s	.b0
	addq.l	#8,a4
.b0:	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#$0000,$3a(a6)
	move.w	#2,$2e(a6)
	tst.w	6(a4)
	beq.s	.nc
	move.w	4(a4),$30(a6)
	move.l	drawscr,a0
	add.w	(a4),a0
	move.l	a0,$32(a6)
	move.w	2(a4),$36(a6)
	move.w	6(a4),$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
.nc:	move.l	(a3)+,(a4)+			; (this frame's: kept for next time)
	move.l	(a3)+,(a4)+
	movem.w	(a3)+,d0-d3			; the fill's box
	movem.w	d0-d3,glzfb
	lea	ymul160,a4
	lea	xbyte,a5
	moveq	#0,d6				; the plane
.pl:	move.l	drawscr,a0
	add.w	d6,a0
	move.w	(a3)+,d5			; its edges: each column's pixel XORed
	subq.w	#1,d5
	bmi.s	.fl
.ed:	move.w	(a3)+,d1			; x0 * 2
	move.w	(a3)+,d7			; count - 1
	move.w	(a3)+,d2			; y (.7)
	move.w	(a3)+,d3			; slope (.7)
.px:	move.w	d2,d4
	asr.w	#7,d4
	add.w	d4,d4
	move.w	0(a4,d4.w),d4			; y * 160
	add.w	0(a5,d1.w),d4			; + the pixel's byte
	move.w	d1,d0
	lsr.w	#1,d0
	not.w	d0				; (bit 7 - x & 7: BCHG takes it mod 8)
	bchg	d0,0(a0,d4.w)
	add.w	d3,d2
	addq.w	#2,d1
	dbra	d7,.px
	dbra	d5,.ed
.fl:	movem.w	glzfb,d0-d3			; the fill: rows y0+1 .. y1 ^= the row above, going down
	tst.w	d3
	beq.s	.nx
	move.l	drawscr,a1
	add.w	d6,a1
	add.w	d0,a1
	move.l	a1,$24(a6)
	lea	160(a1),a1
	move.l	a1,$32(a6)
	move.w	#8,$20(a6)
	move.w	#8,$2e(a6)
	move.w	d2,$22(a6)
	move.w	d2,$30(a6)
	move.w	d1,$36(a6)
	move.w	d3,$38(a6)
	move.w	#$0206,$3a(a6)			; HOP source, OP XOR
	move.w	#$8000,d0
	bsr	blit_go
.nx:	addq.w	#2,d6
	cmp.w	#8,d6
	blo	.pl
	rts
''' % dict(M=NF - 1))]

SHARED_BSS = 'glzfb:\tds.w\t4'
def shared_data(a, words, bytes_):
    words('ymul160', [y * 160 for y in range(200)])
    words('xbyte', [(x >> 4) * 8 + ((x >> 3) & 1) for x in range(320)])
FX[0]['bss'] += '\n' + SHARED_BSS
_d = FX[0]['data']
def _d2(a, words, bytes_): _d(a, words, bytes_); shared_data(a, words, bytes_)
FX[0]['data'] = _d2
