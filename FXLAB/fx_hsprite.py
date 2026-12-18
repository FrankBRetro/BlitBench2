"""FXLAB: halftone sprites - bullets, a swarm and big wasps, the blitter against the CPU: a test each, run by
fx_hsrun (the count rises until a frame takes over 5 VBLs; the most for 1-5 VBLs shown at the end and written to
FXHS1.TXT; then on to the next effect):
 1. bullets, 8 x 8 spinning stars from three spiral emitters and ring bursts, the blitter in HOG mode;
 2. the same, the blitter in the shared bus mode (no HOG: restarted each time it gives the bus back);
 3. the same, the CPU (a 32-bit shifter; a star at offset 0-8 fits a word: LSR.W);
 4. a swarm of 16 x 16 wasps (4 frames) on Lissajous waves, the blitter; 5. the CPU;
 6. big 32 x 32 wasps, the blitter column by column: the halftone RAM holds 16 lines of a word, so a sprite is 4
    tiles of 16 x 16 (left and right columns, top and bottom halves), a halftone load each a bucket and a blit each
    a sprite - each column's blit ORs its own two words (the middle word gets both);
 7. the same, the CPU: a row's two columns in a long, LSR.L by the offset (the left and middle words), LSL.W by
    16 - offset (the right word), 3 ORs.
Each sprite is one plane (plane 3) over an 8-colour picture (planes 0-2); colours 8-15 are the sprite's colour over
each of the picture's: solid, see-through, glow, shadow - 3 s each, the same blits (a blend costs nothing).
The blitter's way: the sprite's rows in the halftone RAM rotated right by its pixel offset (ROR) - the bits for the
left word and the right word never overlap - and one blit (HOP 1 halftone, OP 7 OR, XC 2): EM1 = $ffff >> s keeps
the left word's part, EM3 = NOT EM1 the right's. No source read, no skew, no masks, nothing pre-shifted. The sprites
come sorted by (frame, offset): the halftone RAM and the masks loaded once a bucket, then 3 register writes a sprite
(DST, Y COUNT, CTRL). XC 1 when the sprite fits a word (offset 0; a bullet's offset 0-8). Plane 3 is cleared each
frame by one blit.
Everything precalculated: each frame's buckets and the sprites' screen offsets, the count within each by level. The
swarm: 32 strands of 16 wasps, each strand a closed Lissajous path of 512 VBLs, its wasps evenly along it - so the
whole swarm repeats every 32 frames (a wasp takes the next one's place); the bullets repeat every 64.
(C) 2026 Francis C Bullen - MIT licence"""
import math, os
import numpy as np
import fx_data as D

_Z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fx_hs.npz'))
BG, BGPAL, LAB, DIG = _Z['bg'], _Z['pal'], _Z['labels'], _Z['digits']
PH, BLV, RAMP = 600, 150, 25
NPART = 6                           # a part 12 s, a blend 3 s, a level a half second
CYC = NPART * PH

def ror(v, s): return ((v >> s) | (v << (16 - s))) & 0xffff if s else v
def _bits(m): return [int(''.join('1' if v else '0' for v in r), 2) for r in m]
def wasp(f):
    y, x = np.mgrid[0:16, 0:16].astype(float)
    m = ((x - 7.5) / 2.6) ** 2 + ((y - 9) / 5.2) ** 2 < 1
    m |= np.hypot(x - 7.5, y - 3.2) < 2.3
    a = [0.15, 0.55, 0.95, 0.55][f]
    for sgn in (-1, 1):
        cx, cy = 7.5 + sgn * 4.6 * math.cos(a), 7.5 - 3.8 * math.sin(a)
        m |= ((x - cx) / 3.3) ** 2 + ((y - cy) / 2.2) ** 2 < 1
    m &= ~((np.abs(y - 9.5) < 0.6) & (np.abs(x - 7.5) < 2))
    m &= ~((np.abs(y - 12) < 0.6) & (np.abs(x - 7.5) < 1.6))
    return _bits(m)
def star(f):                                           # 8 x 8 in a word's left half
    y, x = np.mgrid[0:8, 0:8].astype(float) - 3.5
    r, th = np.hypot(x, y), np.arctan2(y, x) + f * math.pi / 8
    m = (r < 2.0) | ((r < 3.9) & (np.cos(4 * th) > 0.55))
    if f & 1: m &= ~(r < 0.8)
    return [v << 8 for v in _bits(m)]
def wasp32(f):                                        # 32 x 32: a big wasp, rows as 32-bit values
    y, x = np.mgrid[0:32, 0:32].astype(float) / 2
    m = ((x - 7.75) / 2.7) ** 2 + ((y - 9.2) / 5.6) ** 2 < 1
    m |= np.hypot(x - 7.75, y - 3.0) < 2.4
    a = [0.15, 0.55, 0.95, 0.55][f]
    for sgn in (-1, 1):
        cx, cy = 7.75 + sgn * 4.8 * math.cos(a), 7.6 - 3.9 * math.sin(a)
        w = ((x - cx) / 3.5) ** 2 + ((y - cy) / 2.3) ** 2
        m |= w < 1
        m &= ~((np.abs(w - 0.55) < 0.07) & (w < 1))     # (a vein)
    for yy in (8.4, 10.6, 12.8): m &= ~((np.abs(y - yy) < 0.35) & (np.abs(x - 7.75) < 2.6))
    m &= ~((np.hypot(x - 6.6, y - 2.6) < 0.55) | (np.hypot(x - 8.9, y - 2.6) < 0.55))   # (eyes)
    return [int(''.join('1' if v else '0' for v in r), 2) for r in m]
WASP, STAR, BIG = [wasp(f) for f in range(4)], [star(f) for f in range(4)], [wasp32(f) for f in range(4)]

# ---------------------------------------------------------------- the swarm: strands of evenly spaced wasps
K, TS, PS, NSTR, LS = 16, 512, 32, 32, 16              # a strand's wasps, its path's VBLs; the repeat; strands; levels
def _strands():
    r = np.random.default_rng(11); out = []
    for k in range(NSTR):
        out.append(dict(a=int(r.integers(1, 3)), b=int(r.integers(1, 4)), c=int(r.integers(0, 2)), d=int(r.integers(2, 5)),
                        e=int(r.integers(2, 4)), p=r.uniform(0, 2 * math.pi, 5)))
    return out
STR = _strands()
def swarm(t):
    out = []
    for k, s in enumerate(STR):
        for j in range(K):
            u = 2 * math.pi * (t + PS * j) / TS
            x = 152 + 118 * math.sin(s['a'] * u + s['p'][0]) * math.cos(s['c'] * u + s['p'][1]) + 24 * math.sin(s['d'] * u + s['p'][2])
            y = 88 + 62 * math.sin(s['b'] * u + s['p'][3]) + 18 * math.sin(s['e'] * u + s['p'][4])
            out.append((min(303, max(0, int(x))), min(175, max(0, int(y))), (t // 2 + 2 * (k & 1)) & 3, k // 2))
    return out

# ---------------------------------------------------------------- the bullets: spirals and rings, every 64 frames
PB, LB = 64, 8
A384 = [2 * math.pi * k / 384 for k in range(384)]           # (angles in steps: the same float each time round)
def bullets(t):
    out = []
    def emit(ex, ey, a, spd, age, e, lev):
        r = spd * age
        x = int(ex + r * math.cos(a) - 4); y = int(ey + r * math.sin(a) - 4)
        if 0 <= x <= 312 and 0 <= y <= 183: out.append((x, y, (t // 2 + 2 * (e & 1)) & 3, lev))
    for age in range(400):
        tau = t - age
        if tau % 2: continue
        lev = (tau // 2) % LB
        for j in range(8): emit(160, 36, A384[(3 * tau + 48 * j) % 384], 1.25, age, 0, lev)
        for ex, sg in ((60, -1), (260, 1)):
            for j in range(4): emit(ex, 60, A384[(sg * 3 * tau + 96 * j) % 384], 1.05, age, 1, lev)
        if tau % 32 == 16:
            q = (tau // 32) % 2
            for j in range(24): emit(160, 36, A384[16 * j + 8 * q], 0.9, age, 0, 4 * q)
    return out

# ---------------------------------------------------------------- big wasps: 20 strands of 8, every 32 frames
KG, TG, PG, NG, LG = 8, 256, 32, 20, 20
def _gstrands():
    r = np.random.default_rng(23)
    return [dict(a=int(r.integers(1, 3)), b=int(r.integers(1, 3)), c=int(r.integers(0, 2)), d=int(r.integers(2, 4)),
                 e=int(r.integers(2, 4)), p=r.uniform(0, 2 * math.pi, 5)) for k in range(NG)]
GSTR = _gstrands()
def big(t):
    out = []
    for k, s in enumerate(GSTR):
        for j in range(KG):
            u = 2 * math.pi * (t + PG * j) / TG
            x = 144 + 128 * math.sin(s['a'] * u + s['p'][0]) * math.cos(s['c'] * u + s['p'][1]) + 12 * math.sin(s['d'] * u + s['p'][2])
            y = 80 + 64 * math.sin(s['b'] * u + s['p'][3]) + 12 * math.sin(s['e'] * u + s['p'][4])
            out.append((min(287, max(0, int(x))), min(159, max(0, int(y))), (t // 2 + 2 * (k & 1)) & 3, k))
    return out

# ---------------------------------------------------------------- the lists: buckets (frame, offset), levels within
def buckets(items, L):
    B = {}
    for x, y, f, lev in items: B.setdefault(f * 16 + (x & 15), []).append((lev, y * 160 + (x >> 4) * 8))
    bs, ws = [], []
    rec = []
    for i in sorted(B):
        es = sorted(B[i]); cnt = [sum(1 for l, _ in es if l <= k) for k in range(L)]
        assert cnt[-1] < 256
        rec.append(([i] + cnt + ([0] if (1 + L) & 1 else []), [o for _, o in es]))
    return rec
def tables(rows, wide):
    ht, mk = [], []
    for i in range(64):
        f, s = i >> 4, i & 15
        h = [ror(r, s) for r in rows[f]]; ht += h + [0] * (16 - len(h))
        if s + wide <= 16: mk += [0xffff, 0xffff, 1, 160]
        else: mk += [0xffff >> s, ~(0xffff >> s) & 0xffff, 2, 152]
    return ht, mk

def _pal(c, b):
    out = []
    for p in BGPAL.astype(float):
        if b == 0: v = np.array(c, float)
        elif b == 1: v = p * 0.5 + np.array(c) * 0.5
        elif b == 2: v = np.minimum(255, p + np.array(c) * 0.55)
        else: v = p * 0.35
        out.append(D.ste(*v))
    return out
COLS = [(255, 200, 60), (255, 90, 210), (90, 225, 255)]

def _data(a, words, bytes_):
    words('fxhspal', [D.ste(*p) for p in BGPAL.astype(float)] + _pal(COLS[0], 0))
    words('fxhspb', [v for k in range(3) for b in range(4) for v in _pal(COLS[k], b)])
    bg = []
    for y in range(192):
        for w in range(20):
            for p in range(3): bg.append(int(''.join(str((BG[y, 16 * w + i] >> p) & 1) for i in range(16)), 2))
    words('fxhsbg', bg)
    words('fxhsl1', [int(''.join(str(int(b)) for b in row[16 * w:16 * w + 16]), 2) for lab in _Z['lab1'] for row in lab for w in range(20)])
    a(RDATA)
    bytes_('fxhsdg', [int(''.join(str(int(b)) for b in row), 2) for dg in DIG for row in dg])
    for nm, rows, wide in (('S', WASP, 16), ('B', STAR, 8)):
        ht, mk = tables(rows, wide)
        words('fxhs%sh' % nm, ht); words('fxhs%sm' % nm, mk)
    words('fxhsSl', [v for f in WASP for r in f for v in (0, r)])          # (longs: the row in the low word - ROR)
    words('fxhsSk', [v for f in WASP for r in f for v in (r, 0)])          # (the high word - ROL)
    words('fxhsBw', [r for f in STAR for r in f])
    words('fxhsBk', [v for f in STAR for r in f for v in (r, 0)])
    gh, gm = [], []                                    # the big wasps: 4 tiles a bucket (left, right; top, bottom)
    for i in range(64):
        f, sft = i >> 4, i & 15
        for h in (0, 1):
            for c in (0, 1):
                gh += [ror((r >> (16 * (1 - c))) & 0xffff, sft) for r in BIG[f][16 * h:16 * h + 16]]
        gm += [0xffff, 0xffff, 1, 160] if sft == 0 else [0xffff >> sft, ~(0xffff >> sft) & 0xffff, 2, 152]
    words('fxhsGh', gh); words('fxhsGm', gm)
    words('fxhsGo', [0, 8, 2560, 2568, 0xffff])
    words('fxhsGl', [v for f in BIG for r in f for v in (r >> 16, r & 0xffff)])   # (a row: both columns, a long)
    a('fxhsdt:')                                       # each part: its lists, its routine; the repeat - 1, the levels
    for nm, P, L in (('S', PS, LS), ('B', PB, LB), ('G', PG, LG)):
        for w in 'bc': a('\tdc.l\tfxhs%st,fxhs_%s%s\n\tdc.w\t%d,%d' % (nm, w, nm, P - 1, L))
    for nm, fn, P, L in (('S', swarm, PS, LS), ('B', bullets, PB, LB), ('G', big, PG, LG)):
        a('fxhs%st:\tdc.l\t' % nm + ','.join('fxhs%s%d' % (nm, t) for t in range(P)))
        for t in range(P):
            a('fxhs%s%d:' % (nm, t))
            for hdr, offs in buckets(fn(t), L):
                a('\tdc.b\t' + ','.join(str(v) for v in hdr))
                for i in range(0, len(offs), 16): a('\tdc.w\t' + ','.join('$%04x' % o for o in offs[i:i + 16]))
            a('\tdc.b\t$ff,0')
    a('\t.even')

def _blit(nm, rows, hdr, last):
    return r'''fxhs_b%(N)s:	move.w	#$0107,$3a(a6)			; HOP 1 halftone, OP 7 OR
	move.w	#8,$2e(a6)			; (XC 2: the plane's next word)
	moveq	#%(R)d,d7
	moveq	#-64,d6				; BUSY | HOG ($c0), line 0 (a byte: SKEW stays 0)
.bk:	tst.b	(a0)				; a bucket: its id (frame * 16 + offset), the counts by level
	bmi	.dn
	moveq	#0,d5
	move.b	0(a0,d4.w),d5			; this level's
	moveq	#0,d3
	move.b	%(LAST)d(a0),d3			; (all of them: the rest passed over)
	sub.w	d5,d3
	add.w	d5,fxhscn
	subq.w	#1,d5
	bmi.s	.sk
	moveq	#0,d0
	move.b	(a0),d0
	move.w	d0,d1
	lsl.w	#5,d1
	lea	fxhs%(N)sh,a3			; the halftone RAM: the frame's rows, rotated right by the offset
	add.w	d1,a3
	movem.l	(a3)+,d0-d2/a1
	movem.l	d0-d2/a1,(a6)
%(HT2)s	moveq	#0,d0
	move.b	(a0),d0
	lsl.w	#3,d0
	lea	fxhs%(N)sm,a3			; EM1, EM3, X COUNT, DST_YINC
	add.w	d0,a3
	move.w	(a3)+,$28(a6)
	move.w	(a3)+,$2c(a6)
	move.w	(a3)+,$36(a6)
	move.w	(a3)+,$30(a6)
	lea	%(HDR)d(a0),a0
.sp:	move.w	(a0)+,d1			; a sprite: DST, Y COUNT, go (the CPU waits: HOG)
	lea	0(a5,d1.w),a1
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d5,.sp
	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.sk:	lea	%(HDR)d(a0),a0
	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
''' % dict(N=nm, R=rows, HDR=hdr, LAST=last,
           HT2='\tmovem.l\t(a3)+,d0-d2/a1\n\tmovem.l\td0-d2/a1,16(a6)\n' if rows > 8 else '')

def _rows(op, rows, word=False):
    out = []
    for r in range(rows):
        o = '%d(a1)' % (160 * r) if r else '(a1)'
        if word:
            out += ['\tmove.w\t(a2)+,d0', '\tlsr.w\td2,d0', '\tor.w\td0,%s' % o]
        else:
            out += ['\tmove.l\t(a2)+,d0', '\t%s.l\td2,d0' % op, '\tor.w\td0,%s' % o, '\tswap\td0', '\tor.w\td0,%d(a1)' % (160 * r + 8)]
    return '\n'.join(out) + '\n'

def _cpu(nm, rows, hdr, last):
    lo = ('\tlea\tfxhsBw,a3\n\tlsr.w\t#1,d0\n\tadd.w\td0,a3\n', _rows('', rows, True)) if nm == 'B' else \
         ('\tlea\tfxhsSl,a3\n\tadd.w\td0,a3\n', _rows('ror', rows))
    return r'''fxhs_c%(N)s:
.bk:	tst.b	(a0)
	bmi	.dn
	moveq	#0,d0
	move.b	(a0),d0				; frame * 16 + offset
	moveq	#0,d5
	move.b	0(a0,d4.w),d5
	moveq	#0,d3
	move.b	%(LAST)d(a0),d3
	sub.w	d5,d3
	add.w	d5,fxhscn
	lea	%(HDR)d(a0),a0
	subq.w	#1,d5
	bmi	.nx
	moveq	#15,d2
	and.w	d0,d2				; the offset
	lsr.w	#4,d0
	lsl.w	#%(SH)d,d0			; the frame's rows (longs)
	cmp.w	#8,d2
	bhi	.rl
%(LO)s.rr:	move.w	(a0)+,d1			; (offset 0-8: ROR%(W)s)
	lea	0(a5,d1.w),a1
	move.l	a3,a2
%(LOR)s	dbra	d5,.rr
	bra	.nx
.rl:	neg.w	d2				; (offset 9-15: ROL.L by 16 - offset, the row in the high word)
	add.w	#16,d2
	lea	fxhs%(N)sk,a3
	add.w	d0,a3
.rk:	move.w	(a0)+,d1
	lea	0(a5,d1.w),a1
	move.l	a3,a2
%(ROL)s	dbra	d5,.rk
.nx:	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
''' % dict(N=nm, HDR=hdr, LAST=last, SH={16: 6, 8: 5}[rows], LO=lo[0], LOR=lo[1], ROL=_rows('rol', rows),
           W='.W: a word' if nm == 'B' else '.L')

BLIT32 = r"""fxhs_bG:	move.w	#$0107,$3a(a6)			; 32 x 32, column by column: 4 tiles of 16 x 16
	move.w	#8,$2e(a6)
	moveq	#16,d7
	moveq	#-64,d6
.bk:	tst.b	(a0)
	bmi	.dn
	moveq	#0,d5
	move.b	0(a0,d4.w),d5
	moveq	#0,d3
	move.b	%(LAST)d(a0),d3
	sub.w	d5,d3
	add.w	d5,fxhscn
	subq.w	#1,d5
	bmi	.sk
	moveq	#0,d0
	move.b	(a0),d0
	move.w	d0,d1
	lsl.w	#3,d0
	lea	fxhsGm,a3			; the masks: the same for all 4 tiles
	add.w	d0,a3
	move.w	(a3)+,$28(a6)
	move.w	(a3)+,$2c(a6)
	move.w	(a3)+,$36(a6)
	move.w	(a3)+,$30(a6)
	lsl.w	#7,d1				; the 4 tiles' halftone rows (rotated)
	lea	fxhsGh,a3
	add.w	d1,a3
	lea	%(HDR)d(a0),a0
	lea	fxhsGo,a2			; the tiles' offsets: 0, 8 (the right column), 2560 (16 rows down), 2568
.tl:	move.w	(a2)+,d0
	bmi.s	.te
	lea	0(a5,d0.w),a4
	movem.l	(a3)+,d0-d2/a1			; a tile into the halftone RAM
	movem.l	d0-d2/a1,(a6)
	movem.l	(a3)+,d0-d2/a1
	movem.l	d0-d2/a1,16(a6)
	move.w	d5,d2
.sp:	move.w	(a0)+,d1			; each sprite of the bucket: this tile
	lea	0(a4,d1.w),a1
	move.l	a1,$32(a6)
	move.w	d7,$38(a6)
	move.b	d6,$3c(a6)
	dbra	d2,.sp
	move.w	d5,d0				; (back to the bucket's first, for the next tile)
	addq.w	#1,d0
	add.w	d0,d0
	sub.w	d0,a0
	bra.s	.tl
.te:	move.w	d5,d0
	addq.w	#1,d0
	add.w	d0,d0
	add.w	d0,a0
	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.sk:	lea	%(HDR)d(a0),a0
	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
""" % dict(LAST=LG, HDR=(1 + LG + 1) & ~1)
def _rows32():
    out = []
    for r in range(32):
        o = 160 * r
        out += ['\tmove.l\t(a2)+,d0', '\tmove.l\td0,d1', '\tlsr.l\td2,d0', '\tlsl.w\td7,d1', '\tor.w\td1,%d(a1)' % (o + 16),
                '\tor.w\td0,%d(a1)' % (o + 8), '\tswap\td0', '\tor.w\td0,%s' % ('%d(a1)' % o if r else '(a1)')]
    return '\n'.join(out) + '\n'
CPU32 = r"""fxhs_cG:
.bk:	tst.b	(a0)
	bmi	.dn
	moveq	#0,d0
	move.b	(a0),d0
	moveq	#0,d5
	move.b	0(a0,d4.w),d5
	moveq	#0,d3
	move.b	%(LAST)d(a0),d3
	sub.w	d5,d3
	add.w	d5,fxhscn
	lea	%(HDR)d(a0),a0
	subq.w	#1,d5
	bmi	.nx
	moveq	#15,d2
	and.w	d0,d2				; the offset; 16 - it
	moveq	#16,d7
	sub.w	d2,d7
	lsr.w	#4,d0
	lsl.w	#7,d0
	lea	fxhsGl,a3
	add.w	d0,a3
.sp:	move.w	(a0)+,d1
	lea	0(a5,d1.w),a1
	move.l	a3,a2
%(ROWS)s	dbra	d5,.sp
.nx:	add.w	d3,d3
	add.w	d3,a0
	bra	.bk
.dn:	rts
""" % dict(LAST=LG, HDR=(1 + LG + 1) & ~1, ROWS=_rows32())

HS, HB, HG = (1 + LS + 1) & ~1, (1 + LB + 1) & ~1, (1 + LG + 1) & ~1           # (the bucket headers, even)
import fx_hsrun
# the tests, in order: (set-up, clear all, clear a list, draw, the lists, the name; repeat, levels, stride, a5 offset)
TESTS = [('fxhs_s0', 'fxhs_clr', None, 'fxhs_bB', 'fxhsBt', 'BULLETS BLT HOG', PB, LB, 23, 6),
         ('fxhs_s1', 'fxhs_clr', None, 'fxhs_bBs', 'fxhsBt', 'BULLETS BLT SHR', PB, LB, 23, 6),
         ('fxhs_s2', 'fxhs_clr', None, 'fxhs_cB', 'fxhsBt', 'BULLETS CPU', PB, LB, 23, 6),
         ('fxhs_s3', 'fxhs_clr', None, 'fxhs_bS', 'fxhsSt', 'SWARM 16 BLT', PS, LS, 11, 6),
         ('fxhs_s4', 'fxhs_clr', None, 'fxhs_cS', 'fxhsSt', 'SWARM 16 CPU', PS, LS, 11, 6),
         ('fxhs_s5', 'fxhs_clr', None, 'fxhs_bG', 'fxhsGt', 'BIG 32 BLT', PG, LG, 11, 6),
         ('fxhs_s6', 'fxhs_clr', None, 'fxhs_cG', 'fxhsGt', 'BIG 32 CPU', PG, LG, 11, 6)]
KIND = [1, 1, 1, 0, 0, 2, 2]                            # (the colours: the swarm's, the bullets', the big wasps')
RASM, RDATA, RBSS = fx_hsrun.runner('fxr1', TESTS, 'FXHS1.TXT', 3)
SETUPS = ''.join(r'''fxhs_s%(I)d:	lea	fxhspal,a1
	jsr	set_pal
	move.l	#fxhspb+%(K)d,fxr1_pb
	lea	fxhsl1+%(L)d,a2
	bra	fxhs_lab
''' % dict(I=i, K=64 * KIND[i], L=320 * i) for i in range(len(TESTS))) + r'''fxhs_lab:	move.l	scr0,a1			; a2: the strip's label, both screens, planes 0-2 (colour 7)
	bsr.s	.l1
	move.l	scr1,a1
.l1:	move.l	a2,a0
	lea	192*160(a1),a1
	move.w	#159,d1
.l2:	move.w	(a0)+,d0
	move.w	d0,(a1)+
	move.w	d0,(a1)+
	move.w	d0,(a1)+
	clr.w	(a1)+
	dbra	d1,.l2
	rts
fxhs_clr:	moveq	#-1,d0				; plane 3 cleared, rows 0-191: one blit, no reads (a5: plane 3)
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#8,$2e(a6)
	move.w	#8,$30(a6)
	move.l	a5,$32(a6)
	move.w	#20,$36(a6)
	move.w	#192,$38(a6)
	clr.w	$3a(a6)
	clr.b	$3d(a6)
	move.b	#$c0,$3c(a6)			; (HOG: this effect isn't in the raster set)
	rts
'''
def _shared():
    """the bullets drawn by the blitter in the shared bus mode: no HOG, restarted at once each time it gives the
    bus back (BSET #7 of CTRL: it was still busy - again)"""
    t = _blit('B', 8, HB, LB).replace('fxhs_bB:', 'fxhs_bBs:').replace(
        '\tmoveq\t#-64,d6\t\t\t\t; BUSY | HOG ($c0), line 0 (a byte: SKEW stays 0)', '\tmoveq\t#-128,d6\t\t\t\t; BUSY ($80): shared, line 0').replace(
        '\tmove.b\td6,$3c(a6)\n\tdbra\td5,.sp', '\tmove.b\td6,$3c(a6)\n.rs:\tbset.b\t#7,$3c(a6)\t\t; (restarted)\n\tnop\n\tbne.s\t.rs\n\tdbra\td5,.sp')
    assert '.rs:' in t and '#-128' in t
    return t
ASM = r'''fxhs_init:	move.l	scr0,a1			; the picture into both screens: planes 0-2, rows 0-191
	bsr.s	.bg
	move.l	scr1,a1
	bsr.s	.bg
	bra	fxr1_init
.bg:	lea	fxhsbg,a0
	move.w	#192*20-1,d0
.b1:	move.w	(a0)+,(a1)+
	move.w	(a0)+,(a1)+
	move.w	(a0)+,(a1)+
	addq.l	#2,a1
	dbra	d0,.b1
	rts
''' + RASM + SETUPS + _shared() + \
    _blit('S', 16, HS, LS) + _blit('B', 8, HB, LB) + _cpu('S', 16, HS, LS) + _cpu('B', 8, HB, LB) + BLIT32 + CPU32


FX = [dict(name='Halftone sprites: swarm, bullets', init='fxhs_init', frame='fxr1_frame', pal='fxhspal', data=_data,
    bss='fxhscn:\tds.w\t1\nfxhsck:\tds.l\t1\nfxhslv:\tds.w\t1\nfxhslk:\tds.w\t1\nfxhswm:\tds.w\t1\n' + RBSS,
    hold=True, late=True, asm=ASM,
    page=['One plane of sprites over a picture:',
          'the sprite\'s rows in the halftone RAM,',
          'rotated by its pixel offset; one blit',
          'ORs it, EM1 the left word, EM3 the',
          'right. Sorted by offset: a load a',
          'bucket, 3 writes a sprite. Bullets (HOG,',
          'shared bus), wasps, 32 x 32 (4 blits),',
          'each then the CPU (32-bit shifts). The',
          'count rises till a frame takes 5 VBLs;',
          'the most for 1-5 VBLs shown at the end,',
          'written to FXHS1.TXT. Then the next.'])]
