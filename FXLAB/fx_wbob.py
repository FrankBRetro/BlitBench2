"""FXLAB: wireframe shade bobs. Each frame the object's smudge lines (precalculated blit lists) go into one work plane (plane 3), which is copied
to a ring slot and ADDED into the colour planes by the blitter (a plane at a time: plane ^= carry, then carry =
~plane & carry); the frame 2N ago (the same screen's N-th last) is SUBTRACTED from its slot (plane ^= borrow,
borrow = plane & borrow). The oldest goes first, so a pixel's value is how many of the last N frames lit it:
never more than N, never saturating. Part 1: two objects, 3 planes, N = 7. Part 2: one object, 3 planes, N = 7,
over a filled ball in plane 3 (ORed: the glow tinted where it crosses).
(C) 2026 Francis C Bullen - MIT licence"""
import math, colorsys
import numpy as np
import fx_data as D
import fx_mesh as M
import fx_wire as Wl

NF = 64
NA, NB = 7, 7                                   # the trail: frames per screen
SW = 120                                         # part 2 from this frame
PHI = (1 + 5 ** 0.5) / 2
IV = Wl.IV; IE = Wl.IE
CV = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
CE = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count('1') == 1]
VS = np.vstack([CV, 1.9 * np.eye(3), -1.9 * np.eye(3)])
ES = CE + [(8 + k, j) for k in range(6) for j in range(8) if abs(CV[j] @ VS[8 + k]) > 1]

def _proj(Vt, R, sc, cx, cy, z=4.2):
    Wc = Vt @ R.T + np.array([0, 0, z])
    return [(int(round(cx + sc * w[0] / w[2])), int(round(cy + sc * w[1] / w[2]))) for w in Wc], Wc[:, 2]

def frames(part):
    out = []
    for i in range(NF):
        t = 2 * math.pi * i / NF
        if part == 0:                            # an icosahedron, a cube inside it turning the other way: in place
            P1, z1 = _proj(IV * 1.25, M.rotm(t, 2 * t, 0.5 * math.sin(t)), 170, 160, 100)
            P2, z2 = _proj(CV * 0.5, M.rotm(-2 * t, t, 3 * t), 170, 160, 100)
            P = P1 + P2; z = np.concatenate([z1, z2]); E = IE + [(a + 12, b + 12) for a, b in CE]
        else:                                    # a cube and its star
            P, z = _proj(VS * 0.75, M.rotm(t, 2 * t + 0.3, 0.5 * math.sin(t)), 170, 160, 100); E = ES
        zmin, zmax = z.min(), z.max()
        lines = []
        for a, b in E:
            d = ((z[a] + z[b]) / 2 - zmin) / (zmax - zmin)
            lines.append((a, b, 0, 2 if d < 0.25 else 1))       # the brush: 2 pixels nearest, else 1
        xs = [x for x, y in P]; ys = [y for x, y in P]
        assert min(xs) >= 3 and max(xs) <= 316 and min(ys) >= 3 and max(ys) <= 196
        y0, y1 = min(ys) - 2, max(ys) + 2; w0, w1 = (min(xs) - 2) >> 4, (max(xs) + 2) >> 4
        wd = w1 - w0 + 1
        out.append((P, lines, (y0 * 160 + w0 * 8, wd, 160 - (wd - 1) * 8, y1 - y0 + 1)))
    return out
FA, FB = frames(0), frames(1)
SLOT = 8 + 2 * max(b[1] * b[3] for P, l, b in FA + FB)

def work_plane(fr):
    """the work plane (200 x 20 words) the lines leave: plane 0 of fx_wire's model, every line ORed"""
    P, lines, box = fr
    S = np.zeros((200, 20), np.uint16)
    H = Wl.brush(1)
    for a, b, c, w in lines:
        for bl in Wl.line_blits(*P[a], *P[b], w):
            if bl[0] == 's':
                _, px, y, ydir, n, cl, q, f, k = bl
                for r in range(n):
                    S[y, px >> 4] |= H[(int(Wl.ST[cl, q, f, r]) >> k) & 15]; y += ydir
            else:
                _, wd, y, ydir, n, q, g, rs, em = bl
                for r in range(n):
                    if 0 <= y < 200: S[y, wd] |= int(Wl.SHP[q, g, rs + r]) & em
                    y += ydir
    return np.unpackbits(S.byteswap().view(np.uint8).reshape(200, 40), axis=1).astype(bool)

RB = 34                                          # the light sources: shade-bob discs (dithered: 1.15 RB), plane 3
DW, DH = 6, 80                                   # (5 words of disc and one for the shift; 80 rows)
def disc(k):
    """disc k: the shade bob's soft dither, its Bayer matrix offset so that where discs cross they ORed denser"""
    o = [(0, 0), (6, 10), (11, 4)][k]
    yy, xx = np.mgrid[0:DH, 0:DW * 16]
    r = np.hypot(xx - 39.5, yy - 39.5) / RB
    dens = np.clip(1.15 - r, 0, 1) ** 0.8 * 255
    img = dens > D.BAY16[(yy + o[1]) % 16, (xx + o[0]) % 16]
    assert not img[:, 80:].any()
    return img
DISCS = [disc(k) for k in range(3)]
def disc_pos(k, i):
    t = 2 * math.pi * i / NF
    return (int(round(112 + 108 * math.sin(t * (1 + k % 2) + 2.1 * k))),
            int(round(60 + 58 * math.sin(t * (2 - k // 2) + 1.3 * k + 0.5))))     # its top left (x, y)

def model(nfr):
    """the screens after frames 0 .. nfr-1 of the effect: a list of (200, 320) colour indices, one a frame"""
    shown = []; scr = [[np.zeros((200, 320), bool) for _ in range(4)] for _ in range(2)]
    ring = [None] * (2 * NA)
    for ft in range(nfr):
        if ft == SW: scr = [[np.zeros((200, 320), bool) for _ in range(4)] for _ in range(2)]; ring = [None] * (2 * NB)
        pb = ft >= SW; n = ft - SW if pb else ft; N = NB if pb else NA; npl = 3
        s = n & 1                                                         # (whichever screen: alternating)
        V = scr[s]; slot = n % (2 * N)
        if n >= 2 * N:
            B = ring[slot].copy()
            for p in range(npl):
                V[p] = V[p] ^ B; B = V[p] & B
            assert not B.any()
        m = work_plane((FB if pb else FA)[n & (NF - 1)]); ring[slot] = m; C = m.copy()
        for p in range(npl):
            V[p] = V[p] ^ C; C = ~V[p] & C
        assert not C.any()
        V[3][:] = False
        if pb:
            for k in range(3):
                x, y = disc_pos(k, n & (NF - 1)); V[3][y:y + DH, x:x + DW * 16] |= DISCS[k]
        shown.append(sum(V[p].astype(np.uint8) << p for p in range(4)))
    return shown

CL1 = (Wl.Q + 1) * Wl.F * 16 * 2               # (the second steep table: the sequences rotated 4 more)
STB = -Wl.ST.nbytes                              # offsets from wlshr: wlst before it, wlshp after
SHB = Wl.SHR.size * 2                            # (wlshr: words)
def blit_list(fr):
    """the frame's lines, precalculated. A line: (flags | brush, its table's offset from wlshr), then its blits,
    two words each: (s or rs << 12 | f or g << 9 | n-1 << 5 | an end mask follows << 1 | the line's last, the
    destination's offset) and the end mask if one follows. flags: $8000 shallow, $4000 going up. The end: $ffff"""
    P, lines, box = fr
    out = []
    for sl in [sl for a, b, c, w in lines for sl in Wl.sub_lines(*P[a], *P[b], w)]:
        w = sl[4]
        bl = Wl.line_blits(*sl)
        if bl[0][0] == 's':
            ydir, q = bl[0][3], bl[0][6]
            out += [(0x4000 if ydir < 0 else 0) | w, (STB + q * Wl.F * 32) & 0xffff]
            prev = None
            for _, px, y, yd, n, cl, q2, f, k in bl:
                assert q2 == q and yd == ydir and 1 <= n <= 16 and 0 <= y < 200 and 0 <= y + ydir * (n - 1) < 200
                s_ = k + 4 * cl; d = y * 160 + (px >> 4) * 8
                if prev is None: out += [s_ << 12 | f << 9 | (n - 1) << 5, d]
                else:                            # (after the first: the destination follows on - n rows on, a word on?)
                    ws = d - (prev[0] + prev[1] * 160 * ydir); assert ws in (0, 8)
                    out += [s_ << 12 | f << 9 | (n - 1) << 5 | (2 if ws else 0)]
                prev = (d, n)
        else:
            ydir, q = bl[0][3], bl[0][5]
            out += [0x8000 | (0x4000 if ydir < 0 else 0) | w, SHB + q * Wl.F * 32]
            cols = [x for x in bl if x[2] == min(z[2] for z in bl if z[1] == x[1]) or True]
            seen = []
            for x in bl:                         # (the brush's extra rows: the asm repeats each column)
                if x[1] not in [c[1] for c in seen]: seen.append(x)
            t0 = -1 if w == 3 else 0
            for _, wd, y, yd, n, q2, g, rs, em in seen:
                y0 = y - t0 if False else y      # (the first of the brush rows as listed)
                yc = y - t0                      # the line's own row
                for t in range(w):
                    yy = yc + t0 + t; assert 0 <= yy < 200 and 0 <= yy + ydir * (n - 1) < 200
                assert 1 <= n <= 16
                out += [rs << 12 | g << 9 | (n - 1) << 5 | (2 if em != 0xffff else 0), yc * 160 + wd * 8] + ([em] if em != 0xffff else [])
        if bl[0][0] == 's': out[-1 if len(bl) > 1 else -2] |= 1
        else: out[-2 - (1 if bl[-1][8] != 0xffff else 0)] |= 1
    return out + [0xffff]

def decode(lst):
    """the blits a list stands for, as Wl.line_blits gives them (to check the encoding)"""
    out = []; i = 0
    while lst[i] != 0xffff:
        h, qb = lst[i], lst[i + 1]; i += 2
        w = h & 3; ydir = -1 if h & 0x4000 else 1
        if h & 0x8000:
            q = (qb - SHB) // (Wl.F * 32)
            while True:
                e, d = lst[i], lst[i + 1]; i += 2
                em = 0xffff
                if e & 2: em = lst[i]; i += 1
                rs, g, n = e >> 12, e >> 9 & 7, (e >> 5 & 15) + 1
                y, wd = d // 160, (d % 160) // 8
                for t in ([0] if w == 1 else ([0, 1] if w == 2 else [-1, 0, 1])):
                    out.append(('h', wd, y + t, ydir, n, q, g, rs, em))
                if e & 1: break
        else:
            q = ((qb - STB) & 0xffff) // (Wl.F * 32); d = None
            while True:
                e = lst[i]; i += 1
                if d is None: d = lst[i]; i += 1
                else: d += pn * 160 * ydir + (8 if e & 2 else 0)
                s_, f, n = e >> 12, e >> 9 & 7, (e >> 5 & 15) + 1; pn = n
                cl = 1 if s_ >= 13 else 0
                out.append(('s', (d % 160) // 8 * 16 + s_, d // 160, ydir, n, cl, q, f, s_ - 4 * cl))
                if e & 1: break
    return out

def _rec(fr):
    P, lines, box = fr
    e = [v for xy in P for v in xy] + list(box)
    for a, b, c, w in lines: e += [a * 4, b * 4, c, w]
    return e
def _data(a, words, bytes_):
    for nm, Fs in (('wbfra', FA), ('wbfrb', FB)):
        a(nm + ':')                              # each frame: its box (4 words), its blit list's address
        for i, fr in enumerate(Fs): a('\tdc.w\t%d,%d,%d,%d\n\tdc.l\t%s%d' % (fr[2] + (nm, i)))
        for i, fr in enumerate(Fs):
            e = blit_list(fr); a('%s%d:' % (nm, i))
            for k in range(0, len(e), 16): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in e[k:k + 16]))
    for k in range(3):
        words('wbdisc%d' % k, [sum(int(DISCS[k][y, w * 16 + j]) << (15 - j) for j in range(16)) for y in range(DH) for w in range(DW)])
    bp = []
    for i in range(NF):
        for k in range(3):
            x, y = disc_pos(k, i); assert 0 <= x <= 320 - DW * 16 and 0 <= y <= 200 - DH
            bp += [y * 160 + (x >> 4) * 8 + 6, x & 15]
    words('wbball', bp)
    words('wbpala', [w for i in range(64) for w in fire_pal(i / 64, 0)])        # (64 palettes a part: the hue turning)
    words('wbpalb', [w for i in range(64) for w in fire_pal(i / 64 + 0.3, 1)])

def fire_pal(h, part):
    """the glow's 7 levels: a flame whose hue turns (h 0..1: red, through green and blue, back); part 2: colours
    8-15 the discs, the glow over them whiter"""
    def hsv(hh, s_, v):
        r, g, b = colorsys.hsv_to_rgb(hh % 1, max(0, min(1, s_)), max(0, min(1, v)))
        return D.ste(int(255 * r), int(255 * g), int(255 * b))
    lo = [0] + [hsv(h + 0.13 * k / 7, 1 - 0.85 * (k / 7) ** 2, (1.7 * k / 7) ** 0.9) for k in range(1, 8)]
    if part == 0: return lo + lo
    hi = [hsv(h + 0.5, 0.6, 0.35)] + [hsv(h + 0.5 + 0.1 * k / 7, 0.6 - 0.55 * k / 7, 0.45 + 0.55 * k / 7) for k in range(1, 8)]
    return lo + hi

FX = [dict(name='Wireframe shade bobs', init='wb_init', frame='wb_frame', pal='wbpala', data=_data,
    bss='\t.even\nwbslots:\tds.b\t%d\nwbn:\tds.w\t1\nwbn2:\tds.w\t1\nwbnp:\tds.w\t1\n'
        'wbfr:\tds.l\t1\nwbpart:\tds.w\t1\nwbold:\tds.w\t6' % (SLOT * 2 * NA),
    page=['Shade bobs made of lines: each frame the',
          'object\'s smudge lines (precalculated',
          'blit lists) go into a work plane, ADDED',
          'by the blitter (plane ^= carry, carry =',
          '~plane & carry); the frame N ago comes',
          'off from its ring slot (borrow = plane',
          '& borrow). The oldest goes first: each',
          'pixel counts the last N frames to light',
          'it, never saturating.',
          'Then 3 shade-bob discs in plane 3 as',
          'lights: the glow tinted over them.'],
    asm=r'''wb_init:	clr.w	wbn
	clr.w	wbpart
	bsr	wb_old6
	move.w	#%(N2A)d,wbn2
	move.w	#3,wbnp
	move.l	#wbfra,wbfr
	bra	clr_both			; (plane 3, the work plane, starts clear: the lines are cleared after each use)

wb_old6:	lea	wbold,a0			; (the discs' last places: plane 3 at the top left)
	moveq	#5,d0
.o6:	move.w	#6,(a0)+
	dbra	d0,.o6
	rts
wb_frame:	move.w	wbn,d0				; the fire's hue turning: this frame's palette
	lsr.w	#1,d0
	and.w	#63,d0
	lsl.w	#5,d0
	lea	wbpala,a1
	tst.w	wbpart
	beq.s	.pa
	lea	wbpalb,a1
.pa:	add.w	d0,a1
	bsr	set_pal
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	cmp.w	#%(SW)d,ft			; part 2: 3 planes over a ball
	bne.s	.np
	bsr	wb_part2
.np:	move.w	wbn,d0				; the ring slot: wbn mod 2N
	ext.l	d0
	divu	wbn2,d0
	swap	d0
	mulu	#%(SLOT)d,d0
	lea	wbslots,a3
	add.l	d0,a3
	move.w	wbn,d0
	cmp.w	wbn2,d0
	blo.s	.ns
	lea	8(a3),a2			; the frame 2N ago (this screen's N-th last) subtracted: its slot the borrow
	moveq	#2,d4
	moveq	#2,d5
	move.w	#$0201,d3			; (borrow = plane AND borrow)
	bsr	wb_chain
.ns:	move.w	wbn,d0				; this frame's record: its box, its blit list
	and.w	#%(M)d,d0
	mulu	#12,d0
	move.l	wbfr,a4
	add.l	d0,a4
	move.l	(a4)+,(a3)			; (plane 0's offset, words; DST_YINC, rows)
	move.l	(a4)+,4(a3)
	move.l	(a4),a4
	tst.w	wbpart				; (part 2: the ball's plane: the last ball cleared - the work plane now)
	beq.s	.nc
	bsr	wb_bclr
.nc:	move.l	drawscr,a0			; the lines into the work plane: plane 3
	addq.l	#6,a0
	bsr	wb_lines
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	drawscr,a2			; the work plane's box copied to the slot
	addq.l	#6,a2
	add.w	(a3),a2
	move.w	#$0203,$3a(a6)
	move.w	#8,$20(a6)
	move.w	4(a3),$22(a6)
	move.l	a2,$24(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	lea	8(a3),a0
	move.l	a0,$32(a6)
	move.w	2(a3),$36(a6)
	move.w	6(a3),$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	moveq	#8,d4				; added: the work plane the carry
	move.w	4(a3),d5
	move.w	#$0204,d3			; (carry = NOT plane AND carry)
	bsr	wb_chain
	move.w	#$0000,$3a(a6)			; the work plane's box cleared
	move.w	#8,$2e(a6)
	move.w	4(a3),$30(a6)
	move.l	a2,$32(a6)
	move.w	2(a3),$36(a6)
	move.w	6(a3),$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	tst.w	wbpart
	beq.s	.nb
	bsr	wb_bdraw
.nb:	addq.w	#1,wbn
	rts

;;; the precalculated lines (a4: the list) into a plane (a0: rows of 160 bytes, a word every 8): X_COUNT 1,
;;; SRC_YINC 2 throughout
wb_lines:	movem.l	d3-d7/a2-a3/a5,-(sp)
	move.l	a0,a3
	lea	wlshr,a5
	move.w	#1,$36(a6)
	move.w	#2,$22(a6)
	moveq	#0,d7				; (the brush in the halftone: none yet)
.ln:	move.w	(a4)+,d6			; a line: flags | brush, its table
	cmp.w	#-1,d6
	beq	.end
	move.w	(a4)+,d0
	lea	0(a5,d0.w),a2
	move.w	#160,d3				; DST_YINC: down or up
	btst	#14,d6
	beq.s	.yp
	neg.w	d3
.yp:	move.w	d3,$30(a6)
	tst.w	d6
	bmi	.sh
	moveq	#3,d0				; steep: its brush in the halftone (when it changes)
	and.w	d6,d0
	cmp.w	d0,d7
	beq.s	.bk
	move.w	d0,d7
	subq.w	#1,d0
	lsl.w	#5,d0
	lea	wlbrush,a0
	add.w	d0,a0
	movem.l	(a0),d0-d2/d4-d6/a0-a1
	movem.l	d0-d2/d4-d6/a0-a1,(a6)
.bk:	move.w	#$0107,$3a(a6)
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.w	(a4)+,d1			; the first block: its destination given
	move.w	(a4)+,d0
	lea	0(a3,d0.w),a1
.sb:	move.w	d1,d2				; s: the window, the table (s >= 13: the second, the window s - 4)
	rol.w	#4,d2
	and.w	#15,d2
	move.w	d1,d0
	lsr.w	#4,d0
	and.w	#$e0,d0				; f * 32
	lea	0(a2,d0.w),a0
	cmp.w	#13,d2
	blo.s	.c0
	lea	%(CL1)d(a0),a0
	subq.w	#4,d2
.c0:	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	d1,d4
	lsr.w	#5,d4
	and.w	#15,d4
	addq.w	#1,d4				; n
	move.w	d4,$38(a6)
	move.w	d2,d0
	or.w	#$a000,d0			; BUSY SMUDGE, the skew
	bsr	blit_go
	btst	#0,d1
	bne	.ln
	move.w	(a4)+,d1			; the next block: n rows on, a word on?
	muls	d3,d4
	add.w	d4,a1
	btst	#1,d1
	beq.s	.sb
	addq.l	#8,a1
	bra.s	.sb
.sh:	move.w	#$0207,$3a(a6)			; shallow: a word column of the pattern a blit, each brush row
	moveq	#3,d5
	and.w	d6,d5
.hc:	move.w	(a4)+,d1
	move.w	(a4)+,d0
	lea	0(a3,d0.w),a1
	moveq	#-1,d0
	btst	#1,d1
	beq.s	.nm
	move.w	(a4)+,d0
.nm:	move.w	d0,$28(a6)
	move.w	d1,d0				; the pattern: g * 32 + rs * 2
	lsr.w	#4,d0
	and.w	#$e0,d0
	lea	0(a2,d0.w),a0
	move.w	d1,d0
	rol.w	#4,d0
	and.w	#15,d0
	add.w	d0,d0
	add.w	d0,a0
	move.w	d1,d4
	lsr.w	#5,d4
	and.w	#15,d4
	addq.w	#1,d4
	cmp.w	#3,d5
	bne.s	.r1
	lea	-160(a1),a1
.r1:	move.w	d5,d2
	subq.w	#1,d2
.rr:	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.w	d4,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	lea	160(a1),a1
	dbra	d2,.rr
	btst	#0,d1
	beq.s	.hc
	bra	.ln
.end:	moveq	#-1,d0
	move.w	d0,$28(a6)
	movem.l	(sp)+,d3-d7/a2-a3/a5
	rts

;;; a3: the slot (its box); a2: the carry / borrow, d4/d5 its X/Y increments; d3: HOP.OP of its update
wb_chain:	move.l	drawscr,a1
	add.w	(a3),a1
	move.w	wbnp,d6
	subq.w	#1,d6
.pl:	move.w	#$0206,$3a(a6)			; plane ^= carry
	move.w	d4,$20(a6)
	move.w	d5,$22(a6)
	move.l	a2,$24(a6)
	move.w	#8,$2e(a6)
	move.w	4(a3),$30(a6)
	move.l	a1,$32(a6)
	move.w	2(a3),$36(a6)
	move.w	6(a3),$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	tst.w	d6				; (the last plane: no carry left)
	beq.s	.cx
	move.w	d3,$3a(a6)			; carry = f(plane, carry)
	move.w	#8,$20(a6)
	move.w	4(a3),$22(a6)
	move.l	a1,$24(a6)
	move.w	d4,$2e(a6)
	move.w	d5,$30(a6)
	move.l	a2,$32(a6)
	move.w	2(a3),$36(a6)
	move.w	6(a3),$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	addq.l	#2,a1
	dbra	d6,.pl
.cx:	rts

wb_part2:	move.w	#1,wbpart
	clr.w	wbn
	move.w	#%(N2B)d,wbn2
	move.w	#3,wbnp
	move.l	#wbfrb,wbfr
	bsr	wb_old6
	move.l	#tint2,tintbase			; (the second pass: its palette layer from the second palette)
	bsr	clr_both
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	rts

;;; the light sources, plane 3: 3 shade-bob discs. This screen's last ones cleared (before the lines use the
;;; plane), the new ones ORed in after (skewed: ENDMASK1 hides the buffer's leftovers); where they cross, their
;;; dithers (each its own phase) OR denser
wb_bold:	lea	wbold,a0
	move.l	drawscr,d0
	cmp.l	scr0,d0
	beq.s	.b0
	addq.l	#6,a0
.b0:	rts
wb_bclr:	bsr	wb_bold
	move.w	#$0000,$3a(a6)
	move.w	#8,$2e(a6)
	move.w	#%(DYI)d,$30(a6)
	move.w	#%(DW)d,$36(a6)
	moveq	#2,d7
.cd:	move.l	drawscr,a1
	add.w	(a0)+,a1
	move.l	a1,$32(a6)
	move.w	#%(DH)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	dbra	d7,.cd
	rts
wb_bdraw:	bsr	wb_bold
	move.w	#8,$2e(a6)
	move.w	#%(DYI)d,$30(a6)
	move.w	#%(DW)d,$36(a6)
	move.w	#$0207,$3a(a6)
	move.w	#2,$20(a6)
	move.w	#2,$22(a6)
	move.w	wbn,d0
	and.w	#%(M)d,d0
	mulu	#12,d0
	lea	wbball,a2
	add.w	d0,a2
	lea	wbdisc0,a3
	moveq	#2,d7
.dd:	move.w	(a2)+,d1			; the offset, the shift
	move.w	(a2)+,d2
	move.w	d1,(a0)+
	move.l	drawscr,a1
	add.w	d1,a1
	moveq	#-1,d0
	lsr.w	d2,d0
	move.w	d0,$28(a6)
	move.l	a3,$24(a6)
	move.l	a1,$32(a6)
	move.w	#%(DH)d,$38(a6)
	move.w	d2,d0
	or.w	#$8000,d0
	bsr	blit_go
	lea	%(DB)d(a3),a3
	dbra	d7,.dd
	moveq	#-1,d0
	move.w	d0,$28(a6)
	rts
''' % dict(N2A=2 * NA, N2B=2 * NB, SW=SW, SLOT=SLOT, M=NF - 1, CL1=CL1, DW=DW, DH=DH, DYI=160 - (DW - 1) * 8, DB=DW * DH * 2))]
FX[0]['page'] = [l[:40] for l in FX[0]['page']]
assert all(len(l) <= 40 for l in FX[0]['page'])
