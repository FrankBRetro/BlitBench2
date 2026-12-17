"""FXLAB: Poorallax: Dull Playfield - the halftone parallax again, held until Space, round every 18 s: seven layers rise
into view (a moon setting behind the far peaks, see-through clouds drifting, birds between the hills and the far forest
from 4 s), then one by one, each staying as the next comes, 2 s each:
 1. textures that vary along a layer: each solid row's textured plane drawn with SMUDGE, a map's word picking the
    texture's row for each 16 pixels (the map scrolled with the layer), so it no longer repeats every 16 pixels;
 2. see-through mist: a band of plane 1 set through a checker in the halftone (HOP 3: mask AND halftone), the hills
    behind it showing through every other pixel;
 3. a lake: the rows below the horizon a reflection of the rows above it, a row a blit (the source row rippling),
    every other row the dark water.
Then all of it, the layers bouncing. The column's scroller says what is on.
Aiming at 50 frames a second all through: in the model 11-14 ms a frame for the layers, 15.5 with the varied
textures, 17.5-18 with the mist, the lake, the bounce (bus accesses counted: not the CPU's own cycles). The
view is 288 pixels wide (words 1-18; a 16-pixel border each side, the column's scroller over word 1), and only what
changes is drawn. A layer whose top hasn't moved for 2 frames (no nearer one come down) has its solid rows' flat
planes the same in both screens: only its textured plane is drawn there, and word 1 (under the column). The sky's
plane 1 is cleared below the clouds (copied, not ORed); all 4 planes only in the rows something drew over 2 frames
ago. Edge rows lying on the next layer back's solid rows know each plane underneath: a copy of the silhouette (or NOT
it), or no blit, in place of read-modify-write (the birds' and the mist's planes allowed for). The lake's dark rows
cleared only as it comes on; its reflected rows a blit a run of evenly stepping rows. Birds clipped at the borders.
Its blits run in HOG mode while the rasters are off (FXLAB's shared mode, restarted at each 64-access turn, costs about
a sixth more in Hatari: the CPU's bset, nop, bne and the bus handovers each turn); shared again in the raster pass.
(C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D
import fx_hpara as P

W, MWW = P.W, P.MWW
STAGE_VBL = 100
HZ = 140                                               # the horizon: the lake below it (stage 4)
NL = 7                                                 # the layers; the mist is record 7
TEX = P.TEX
# (the edge rows' top, edge rows, speed, colour B, colour A, the silhouette's shape (fx_hpara's), the solid rows' end)
LAYERS = [(30, 26, 1, 1, 3, 0, 200), (58, 12, 2, 4, 5, 1, 200), (76, 10, 3, 6, 7, 2, 200), (92, 9, 4, 8, 9, 3, 200),
          (108, 8, 5, 10, 11, 4, 200), (122, 10, 7, 12, 13, 5, 200), (140, 4, 9, 14, 15, 6, 200)]
MIST = (98, 8, 6, 0, 2, 7, 118)                       # (colour 2 through a checker; its solid rows to row 118)
REC_ALL = LAYERS + [MIST]
ORDER = [0, 1, 2, 'birds', 3, 'mist', 4, 5, 6]   # back to front (the sun and the clouds before all of it)
# the moon: a 24-pixel disc (colour 2) with dithered craters, in a 32 x 24 box, setting behind the far peaks through
# the cycle (its centre on the old sun's path)
SUNW, SUNH = 32, 24
def _sun():
    y, x = np.mgrid[0:SUNH, 0:SUNW].astype(float)
    m = np.hypot(x - 11.5, y - 11.5) < 11.6
    for cx, cy, r in ((6, 13, 3.4), (15, 16, 2.2), (13, 5, 1.6), (18, 10, 1.3)):
        m &= ~((np.hypot(x - cx, y - cy) < r) & ((x.astype(int) + y.astype(int)) % 2 == 0))
    return m.astype(np.uint8)
SUN = _sun()
def sun_pos(t): return 248 - t // 8, max(14, 52 - t // 16)
# the clouds: a 640-wide band, rows 2-23, the dither baked in; half the far peaks' speed
CY0, CH = 0, 24                                        # (the band: rows 0-23, its top 2 rows empty)
def _clouds():
    y, x = np.mgrid[0:CH - 2, 0:W].astype(float)
    m = np.zeros((CH - 2, W), bool)
    for i in range(9):
        cx = (i * W / 9 + 23 * math.sin(i * 1.7)) % W; cy = 8 + 5 * math.sin(i * 2.3); rx = 26 + 10 * math.sin(i) ** 2
        d = (x - cx + W / 2) % W - W / 2
        m |= (d / rx) ** 2 + ((y - cy) / 6.5) ** 2 < 1
        m |= ((d - rx * 0.4) / (rx * 0.6)) ** 2 + ((y - cy + 3) / 5) ** 2 < 1
    band = (m & ((x.astype(int) + y.astype(int)) % 2 == 0)).astype(np.uint8)
    return np.vstack([np.zeros((2, W), np.uint8), band])
CLOUD = _clouds()
def cloud_off(f): return (f // 2) % W
# the birds: 4, flapping (2 frames of 16 x 8), colour 14, between the hills (2) and the far forest (3), from VBL 200
BIRD_AT = 200
BIRD = [[0x0000, 0x6006, 0x381c, 0x0e70, 0x03c0, 0x0180, 0x0000, 0x0000],
        [0x0000, 0x0000, 0x0180, 0x03c0, 0x0e70, 0x381c, 0x6006, 0x0000]]
BCOL = 14
NBIRD = 2
def birds(f):
    out = []
    for b in range(NBIRD):
        x = ((60 + 194 * b - 2 * f) % 400) - 40
        y = [70, 79][b] + int(round(3 * math.sin(2 * math.pi * (f % 200) / 50 + b)))
        out.append((x, y, ((f // 4) + b) & 1))
    return out
CHECK = [0xaaaa, 0x5555] * 8

def _shape(s, x):
    if s == 7:                                         # (the mist's wisps)
        t = 2 * math.pi * x / W
        return 0.5 + 0.3 * np.sin(5 * t) + 0.2 * np.sin(11 * t + 1) + 0.1 * np.sin(23 * t)
    return P._sil(s, x)
TOPS = [np.clip(np.round(np.clip(_shape(R[5], np.arange(W)), 0, 1) * (R[1] - 1)), 0, R[1] - 1).astype(int) for R in REC_ALL]
def mask(k): return (np.arange(REC_ALL[k][1])[:, None] >= TOPS[k][None, :]).astype(np.uint8)
def mask_words(k):
    out = []
    for row in mask(k):
        w = [int(''.join(str(b) for b in row[16 * i:16 * i + 16]), 2) for i in range(W // 16)]
        out += [w[-1]] + w + w[:20]
    return out

X0, XW = 1, 18                                         # the view: words 1-18 (a 16-pixel border each side)
CYCLE = 900                                            # the whole show, round again (held: Space moves on)
RISE = 60
RISE_AT = [0, 0, 60, 120, 180, 240, 300]               # the VBL each layer starts rising (in place 60 later)
STAGE_AT = [400, 500, 600]                             # textures, mist, lake
B0, BL = 700, 200                                      # the bounce, all of it on
AMP = [2, 3, 5, 7, 9, 11, 0]
def stage(t):
    return sum(1 for a in STAGE_AT if t >= a)
def bounce(k, t):
    if not B0 <= t < B0 + BL: return 0
    return int(round(AMP[k] * abs(math.sin(math.pi * (t - B0) / 35))))
def ypos(k, t):
    """layer k's top at VBL t (in the cycle); 200: not in view"""
    y = REC_ALL[k][0]
    if k == 7: return y
    T = RISE_AT[k]
    if t < T: return 200
    d = max(0, RISE - (t - T)); y2 = y + d * d // 12
    return 200 if y2 >= 200 else y2 - bounce(k, t)
SKY0 = REC_ALL[0][0] - AMP[0]
def offset(k, f): return (REC_ALL[k][2] * (f + 1)) % W
rol = P.rol

# SMUDGE's maps. The varied textures: row r, column c: (r + OFF[c]) & 15 (a texture row for each 16 pixels)
_rng = np.random.RandomState(5)
OFF = [int(v) for v in _rng.randint(0, 16, 40)]
VROWS = 200
def vmap_row(r): return [(r + OFF[c % 40]) & 15 for c in range(60)]
# the lake's ripple: for row 140 + i (i even) the source row 139 - (i + ripple), 36 VBLs round
def ripple(i, t): return int(round(2 * math.sin(i / 2.5 + 2 * math.pi * (t % 36) / 36)))
LSTEP = 2                                              # (every other row reflected, the rest dark water)
def lake_src(i, t): return max(HZ - 60, HZ - 1 - max(0, i + ripple(i, t)))

def lake_runs(t):
    """the lake's even rows for VBL t (mod 36) as runs of a blit each: rows whose source rows step evenly
    (src row, dst row, rows, the source's step)"""
    src = [lake_src(i, t) for i in range(0, 60, LSTEP)]; out = []; j = 0; N = len(src)
    while j < N:
        n = 1; st = src[j + 1] - src[j] if j + 1 < N else -2
        while j + n < N and src[j + n] - src[j + n - 1] == st: n += 1
        out.append((src[j], HZ + LSTEP * j, n, st)); j += n
    return out

def covers(t):
    lake = stage(t) >= 3
    c = [0] * 8; cov = HZ if lake else 200
    for k in range(NL - 1, -1, -1):
        c[k] = cov
        if k == NL - 1 and lake: continue
        y = ypos(k, t)
        if y < 200: cov = min(cov, y + LAYERS[k][1])
    c[7] = c[3]                                        # (the mist: covered by what layer 3 is)
    return c

def model(f, t):
    out = np.zeros((200, 320), np.uint8)
    st = stage(t); cov = covers(t)
    sx, sy = sun_pos(t)
    out[sy:sy + SUNH, sx:sx + SUNW] |= SUN * 2
    co = cloud_off(f)
    out[CY0:CY0 + CH] |= CLOUD[:, (np.arange(320) + co) % W] * 2
    for it in ORDER:
        if it == 'birds':
            if t < BIRD_AT: continue
            for x, y, fr in birds(f):
                for r in range(8):
                    for b in range(16):
                        if (BIRD[fr][r] >> (15 - b)) & 1 and 0 <= x + b < 320: out[y + r, x + b] = BCOL
            continue
        k = 7 if it == 'mist' else it
        if k == 7 and st < 2: continue
        if k == NL - 1 and st >= 3: continue
        _, e, v, cb, ca, s, bot = REC_ALL[k]
        y0 = ypos(k, t)
        y1 = min(cov[k], bot)
        if y0 >= y1: continue
        o = offset(k, f); m = mask(k); xs = (np.arange(320) + o) % W; q = o >> 4
        tex = CHECK if k == 7 else TEX[k]
        for r in range(y1 - y0):
            if r < e or k == 7 or st < 1:
                idx = [r & 15] * 20
            else:
                idx = [(r + OFF[(w + q) % 40]) & 15 for w in range(20)]
            bits = np.zeros(320, bool)
            for w in range(20):
                word = rol(tex[idx[w]], o & 15)
                bits[16 * w:16 * w + 16] = [(word >> (15 - b)) & 1 for b in range(16)]
            if k == 7:
                on = bits & (m[r, xs] == 1) if r < e else bits
                out[y0 + r] = np.where(on, out[y0 + r] | 2, out[y0 + r])   # (plane 1 only: a tint)
            else:
                col = np.where(bits, ca, cb).astype(np.uint8)
                if r < e: out[y0 + r] = np.where(m[r, xs] == 1, col, out[y0 + r])
                else: out[y0 + r] = col
    if st >= 3:
        for i in range(0, 60, LSTEP): out[HZ + i] = out[lake_src(i, t)]
        for i in range(60):
            if i % LSTEP: out[HZ + i] = 0
    out[:, :X0 * 16] = 0; out[:, (X0 + XW) * 16:] = 0                 # (the borders: 16 pixels each side)
    c0 = col_row(t)
    out[:, :16] = COL[c0:c0 + 200] * 2                           # (the text in the left border, word 0: copied)
    return out

COLTXT = ('POORALLAX: DULL PLAYFIELD - layers drawn back to front, each texture turned into the halftone by the blitter. '
          'Then: textures varied by SMUDGE, a see-through mist, a rippling lake, birds between the hills - all at once.')
def column(): return np.rot90(D.text_bitmap(COLTXT, 13, 16), 1).astype(np.uint8)
COL = column()
def col_row(t): return max(0, COL.shape[0] - 320 - 2 * t)

def ops(k):
    y, e, v, b, a, s, bot = REC_ALL[k]
    edge, solid = [], []
    if k == 7:                                         # the mist: plane 1 set through the checker (mask AND halftone):
        edge.append((2, 0x0307))                       # a tint of what's behind; no blit for the other planes
        solid = [0xffff, 0x0107, 0xffff, 0xffff]
        return edge, solid
    for p in range(4):
        ab, bb = (a >> p) & 1, (b >> p) & 1
        if k == 0 and not ab and not bb: pass             # (behind the far peaks only sky, sun, cloud: planes 2, 3 are 0)
        elif ab and bb: edge.append((2 * p, 0x0203 if k == 0 else 0x0207))   # (the far peaks: over the sky, 0)
        elif not ab: edge.append((2 * p, 0x0204))
        elif k == 0: edge.append((2 * p, 0x0303))        # (the far peaks: plane 1 copied, the sun drawn after them)
        else: edge += [(2 * p, 0x0204), (2 * p, 0x0307)]
        solid.append(0x000f if ab and bb else 0x0000 if not ab else 0x0103)
    return edge, solid

def over_ops(k, also=None):
    """layer k's edge rows when they lie on the next layer back's solid rows: each plane known underneath (that layer's
    colour, or its texture): a copy of the silhouette (NOT it), the silhouette AND the texture, or nothing at all"""
    out = []
    if not 1 <= k < NL: return out
    a, b = REC_ALL[k][4], REC_ALL[k][3]; fa, fb = REC_ALL[k - 1][4], REC_ALL[k - 1][3]
    for p in range(4):
        n, nt = (a >> p) & 1, ((a ^ b) >> p) & 1
        c, ft = (fa >> p) & 1, ((fa ^ fb) >> p) & 1
        if also is not None and not ft and (also >> p) & 1 != c: ft = 1   # (that plane not known underneath)
        if nt: assert n == 1 and not (b >> p) & 1
        if not nt and not ft:
            if n != c: out.append((2 * p, 0x0203 if n else 0x020c))
        elif not nt: out.append((2 * p, 0x0207 if n else 0x0204))
        elif ft: out += [(2 * p, 0x0204), (2 * p, 0x0307)]
        elif c: out += [(2 * p, 0x020c), (2 * p, 0x0307)]
        else: out.append((2 * p, 0x0303))
    return out
def over_lists(k):
    """the 2 over_ops lists a record carries: layer 3's safe over the birds (always); layer 4's second, over the mist"""
    if k == 3: o = over_ops(3, BCOL); return o, o
    if k == 4: return over_ops(4), over_ops(4, REC_ALL[3][3] | 2)   # (the mist: plane 1 set where layer 3's is 0)
    o = over_ops(k); return o, o
REC = 100
BAND = (65, 91)                                        # (the birds' rows: always redrawn)
def _data(a, words, bytes_):
    words('fxp2pal', P._pal())
    a('fxp2rec:')
    for k, (y, e, v, b, c, s, bot) in enumerate(REC_ALL):
        ed, so = ops(k); assert len(ed) <= 5
        a('\tdc.w\t%d,%d,%d,%d' % (v, y, e, bot))
        a('\tdc.l\tfxp2m%d,fxp2t%d' % (k, k))
        a('\tdc.w\t%d' % len(ed))
        a('\tdc.w\t' + ','.join('%d,$%04x' % pe for pe in ed + [(0, 0)] * (5 - len(ed))))
        a('\tdc.w\t' + ','.join('$%04x' % s_ for s_ in so))
        a('\tdc.w\t' + ','.join('$ffff' if o == 0x000f else '0' for o in so))   # (word 0, the 4 planes)
        for ov in over_lists(k):
            assert len(ov) <= 5
            a('\tdc.w\t%d' % len(ov))
            a('\tdc.w\t' + ','.join('%d,$%04x' % pe for pe in ov + [(0, 0)] * (5 - len(ov))))
        a('\tdc.w\t%d' % (e * 120))                       # (the varied map's offset at the solid rows)
    a('fxp2ra:\tdc.l\t' + ','.join('fxp2rec+%d' % (REC * k) for k in range(8)))
    words('fxp2rt', [r * 160 for r in range(201)])
    for k in range(NL): words('fxp2t%d' % k, TEX[k])
    words('fxp2t7', CHECK)
    for k in range(8): words('fxp2m%d' % k, mask_words(k))
    words('fxp2vm', [v for r in range(VROWS) for v in vmap_row(r)])
    lr, li = [], []
    for t in range(36):
        li.append(2 * len(lr)); ru = lake_runs(t); lr.append(len(ru) - 1)
        for sr, dr, n, st in ru: lr += [sr * 160 + 8 * X0, dr * 160 + 8 * X0, n, st * 160 - 2 * (4 * XW - 1)]
    words('fxp2lki', li)
    words('fxp2lkr', lr)
    words('fxp2col', [int(''.join(str(b) for b in row), 2) for row in COL])
    a('\t.even')
    bytes_('fxp2ord', [7 if x == 'mist' else 9 if x == 'birds' else x for x in ORDER] + [255])
    a('\t.even')
    bytes_('fxp2yt', [ypos(k, t) for t in range(CYCLE) for k in range(NL)])   # (each VBL of the cycle: the tops)
    a('\t.even')
    words('fxp2sun', [int(''.join(str(int(b)) for b in row[16 * i:16 * i + 16]), 2) if 0 < i < 3 else 0
                      for row in np.pad(SUN, ((0, 0), (16, 16))) for i in range(4)])   # (a row: 0, 2 words, 0)
    words('fxp2sp', [v for t in range(CYCLE) for v in sun_pos(t)])
    cw = []
    for row in CLOUD:
        w = [int(''.join(str(int(b)) for b in row[16 * i:16 * i + 16]), 2) for i in range(W // 16)]
        cw += [w[-1]] + w + w[:20]
    words('fxp2cl', cw)
    words('fxp2bd', [w for fr in BIRD for r in fr for w in (0, r, 0)])
    words('fxp2bp', [v for f in range(200) for x, y, fr in birds(f) for v in (x, y, fr)])   # (6 words a bird)
    a('\t.even')

FX = [dict(name='Poorallax: Dull Playfield', init='fxp2_init', frame='fxp2_frame', pal='fxp2pal', data=_data,
    bss='fxp2o:\tds.w\t8\nfxp2c:\tds.w\t8\nfxp2y:\tds.w\t8\nfxp2p1:\tds.w\t8\nfxp2p2:\tds.w\t8\nfxp2sl:\tds.w\t8\nfxp2tm:\tds.w\t1\nfxp2st:\tds.w\t1\n'
        'fxp2hg:\tds.w\t1\nfxp2sd:\tds.w\t1\nfxp2s0:\tds.w\t1\nfxp2q1:\tds.w\t1\nfxp2q2:\tds.w\t1\nfxp2lk2:\tds.w\t1\nfxp2np:\tds.w\t1', hold=True,
    page=['Seven layers rise, a moon sets, clouds',
          'and birds drift by; then one by one:',
          'textures varied by SMUDGE (a map picks',
          'the texture\'s row for each 16 pixels);',
          'a mist the hills show through (mask AND',
          'a checker in the halftone); a lake, the',
          'rows above reflected a row a blit,',
          'rippling. Then all of them, bouncing.',
          'Held until Space, round every 18 s.',
          '50 frames a second, a 288-pixel view:',
          'a dull playfield, but a busy blitter.'],
    asm=r'''fxp2_init:	lea	fxp2o,a0
	moveq	#7,d0
.oi:	clr.w	(a0)+
	dbra	d0,.oi
	lea	fxp2p1,a0			; (the last 2 frames' tops: none yet - 0, all dirty)
	moveq	#15,d0
.oj:	clr.w	(a0)+
	dbra	d0,.oj
	clr.l	fxp2q1				; (the last 2 frames' stages)
	lea	fxp2sl,a0
	moveq	#7,d0
.ok:	clr.w	(a0)+
	dbra	d0,.ok
	rts
fxp2_frame:
	lea	$ffff8a00.w,a6
	moveq	#0,d0				; HOG when the rasters are off (nothing to get in between); shared,
	tst.w	rason				; restarted at once, when they're on
	bne.s	.h0
	move.w	#$4000,d0
.h0:	move.w	d0,fxp2hg
	move.l	$462.w,d0			; the time; the stage (one effect more every 100 VBLs, 4 at most)
	sub.l	fx0,d0
	cmp.l	#$7fff,d0
	bls.s	.t0
	move.w	#$7fff,d0
.t0:	ext.l	d0				; (the cycle: round again)
	divu	#%(CY)d,d0
	swap	d0
	move.w	d0,fxp2tm
	moveq	#0,d1				; the stage: how many of the effects are on
	lea	fxp2sa,a0
	moveq	#2,d2
.t1:	cmp.w	(a0)+,d0
	blo.s	.t2
	addq.w	#1,d1
.t2:	dbra	d2,.t1
	move.w	d1,fxp2st
	move.w	fxp2q2,fxp2lk2			; (the stage 2 frames ago: this screen's; then kept)
	move.w	fxp2q1,fxp2q2
	move.w	d1,fxp2q1
	mulu	#%(NL)d,d0			; the tops from the table (rising, bouncing); the mist's its own
	lea	fxp2yt,a0
	add.l	d0,a0
	lea	fxp2y,a1
	moveq	#%(NL)d-1,d2
.t3:	moveq	#0,d0
	move.b	(a0)+,d0
	move.w	d0,(a1)+
	dbra	d2,.t3
	move.w	#%(MY)d,(a1)
	lea	fxp2y+%(NL2)d,a0		; still, a layer at a time, front to back: its top the same the last 2
	lea	fxp2p1+%(NL2)d,a1		; frames (this screen drawn so), the nearer ones not come down (rows
	lea	fxp2p2+%(NL2)d,a2		; theirs 2 frames ago); the tops kept for the next frames
	lea	fxp2sl+%(NL2)d,a3
	moveq	#1,d3
	moveq	#-1,d6				; d6: the nearer layers' highest top 2 frames ago (the sky's rows
	moveq	#%(NL)d-1,d2			; dirty from there)
.q0:	move.w	-(a0),d0
	move.w	-(a1),d1
	move.w	-(a2),d4
	moveq	#0,d5
	tst.w	d3
	beq.s	.q1
	cmp.w	d0,d1
	bne.s	.q1
	cmp.w	d0,d4
	bne.s	.q1
	moveq	#1,d5
.q1:	move.w	d5,-(a3)
	cmp.w	d1,d0				; (come down: lower than the last frame's, or the last lower than the one
	bhi.s	.q2				; before)
	cmp.w	d4,d1
	bls.s	.q3
.q2:	moveq	#0,d3
.q3:	move.w	d1,(a2)
	move.w	d0,(a1)
	tst.w	d2
	beq.s	.q6
	cmp.w	d4,d6
	bls.s	.q6
	move.w	d4,d6
.q6:	dbra	d2,.q0
	move.w	d6,fxp2sd
	moveq	#-1,d6				; the far peaks come down: their old top (plane 0 left above the new)
	cmp.w	d0,d4
	bhs.s	.q7
	move.w	d4,d6
.q7:	move.w	d6,fxp2s0
	lea	fxp2rec,a5			; the scrolls, on by their speeds (the mist's too)
	lea	fxp2o,a4
	moveq	#7,d7
.sc:	move.w	(a4),d0
	add.w	(a5),d0
	cmp.w	#640,d0
	blo.s	.s1
	sub.w	#640,d0
.s1:	move.w	d0,(a4)+
	lea	%(REC)d(a5),a5
	dbra	d7,.sc
	move.w	#200,d3				; the covers, front to back (the lake: from the horizon; the ground left out)
	cmp.w	#3,fxp2st
	blo.s	.c0
	move.w	#%(HZ)d,d3
.c0:	lea	fxp2rec+(%(NL)d*%(REC)d),a5
	lea	fxp2c+(2*%(NL)d),a2
	moveq	#%(NL)d-1,d7
.cv:	lea	-%(REC)d(a5),a5
	move.w	d3,-(a2)
	cmp.w	#%(NL)d-1,d7
	bne.s	.c1
	cmp.w	#3,fxp2st
	bhs.s	.c2
.c1:	move.w	d7,d0
	add.w	d0,d0
	lea	fxp2y,a0
	move.w	0(a0,d0.w),d0
	cmp.w	#200,d0
	bhs.s	.c2
	add.w	4(a5),d0
	cmp.w	d3,d0
	bhs.s	.c2
	move.w	d0,d3
.c2:	dbra	d7,.cv
	move.w	fxp2c+6,fxp2c+14		; (the mist: layer 3's cover)
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	clr.w	$3a(a6)				; the sky, down to the far peaks' edge rows' end: plane 1 below the
	move.w	fxp2y,d0			; clouds (the sun's left there; planes 0, 2, 3 are 0 - the far peaks'
	cmp.w	#200,d0				; plane 0 a copy); all 4 planes only in the rows dirty this screen: from
	bhs.s	.sk0				; the nearer layers' highest top 2 frames ago, or the far peaks' old top
	add.w	fxp2rec+4,d0
	cmp.w	#200,d0
	bls.s	.sk1
.sk0:	move.w	#200,d0
.sk1:	move.w	d0,d4				; (d4: the sky's end, the sun's too)
	move.l	drawscr,a0
	lea	%(CHX)d(a0),a0
	move.w	#8,$2e(a6)
	move.w	#%(DYW)d,$30(a6)
	move.w	#%(XW)d,$36(a6)
	move.w	fxp2y,d0			; (plane 1: to the far peaks' top - their edge rows' plane 1 a copy)
	sub.w	#%(CH)d,d0
	move.w	d0,$38(a6)
	move.l	a0,$32(a6)
	move.w	#$8000,d0
	bsr	fxp2_go
	move.w	fxp2sd,d1			; all 4 planes: from the lower of the two, to the sky's end (just the
	move.w	d4,d2				; far peaks come down: to their new top)
	cmp.w	d4,d1
	blo.s	.sk2
	move.w	fxp2y,d2
.sk2:	cmp.w	fxp2s0,d1
	bls.s	.sk3
	move.w	fxp2s0,d1
.sk3:	sub.w	d1,d2
	bls.s	.sk4
	move.w	d2,$38(a6)
	mulu	#160,d1
	move.l	drawscr,a0
	add.l	d1,a0
	addq.l	#%(XB)d,a0
	move.l	a0,$32(a6)
	move.w	#2,$2e(a6)
	move.w	#%(DYW4)d,$30(a6)
	move.w	#%(XW4)d,$36(a6)
	move.w	#$8000,d0
	bsr	fxp2_go
.sk4:	tst.w	fxp2sd				; (the first 2 frames: the borders cleared, words 0 and 19)
	bne.s	.sk6
	move.w	#2,$2e(a6)
	move.w	#154,$30(a6)
	move.w	#4,$36(a6)
	move.l	drawscr,a0
	moveq	#1,d1
.sk5:	move.l	a0,$32(a6)
	move.w	#200,$38(a6)
	move.w	#$8000,d0
	bsr	fxp2_go
	lea	152(a0),a0
	dbra	d1,.sk5
.sk6:
	move.w	ft,d0				; the clouds, copied into plane 1 (rows 0-23): the band scrolled -
	lsr.w	#1,d0				; from word q (+1 if not on a word), the skew 16 - r
	ext.l	d0
	divu	#640,d0
	swap	d0
	move.w	d0,d2
	and.w	#15,d2
	lsr.w	#4,d0
	tst.w	d2
	beq.s	.cl0
	addq.w	#1,d0
.cl0:	add.w	d0,d0
	lea	fxp2cl+2*%(X0)d,a0
	add.w	d0,a0
	move.l	a0,$24(a6)
	move.w	#2,$20(a6)
	move.w	#%(MSYIN)d,$22(a6)
	move.w	#8,$2e(a6)
	move.w	#%(DYW)d,$30(a6)
	move.w	#%(XW)d,$36(a6)
	move.w	#%(CH)d,$38(a6)
	move.w	#$0203,$3a(a6)
	move.l	drawscr,a0
	lea	%(XB)d+2(a0),a0
	move.l	a0,$32(a6)
	neg.w	d2
	and.w	#15,d2
	or.w	#$8080,d2
	move.w	d2,d0
	bsr	fxp2_go
	lea	fxp2ord,a3			; back to front: the layers, the birds, the mist
.it:	moveq	#0,d0
	move.b	(a3)+,d0
	cmp.b	#255,d0
	beq	.lk
	cmp.w	#9,d0
	bne.s	.i4
	cmp.w	#%(BAT)d,fxp2tm
	blo	.it
	bsr	fxp2_birds
	bra	.it
.i4:	cmp.w	#7,d0
	bne.s	.i2
	cmp.w	#2,fxp2st
	blo	.it
	bra.s	.i3
.i2:	cmp.w	#%(NL)d-1,d0
	bne.s	.i3
	cmp.w	#3,fxp2st
	bhs	.it
.i3:	move.l	a3,-(sp)
	move.w	d0,-(sp)
	bsr	fxp2_layer
	tst.w	(sp)+
	bne.s	.i5
	bsr	fxp2_sun			; (after the far peaks: the sun behind them)
.i5:	move.l	(sp)+,a3
	bra	.it
.lk:	cmp.w	#3,fxp2st			; the lake: rows 140, 142 ... each a row above (rippling), a blit a
	blo	.col				; run of them; the rest the dark water
	move.w	fxp2tm,d0
	ext.l	d0
	divu	#36,d0
	swap	d0
	add.w	d0,d0
	lea	fxp2lki,a0
	move.w	0(a0,d0.w),d0
	lea	fxp2lkr,a0
	add.w	d0,a0
	move.l	drawscr,a1
	clr.w	$3a(a6)				; the dark water: the lake's 60 rows cleared as it comes on (2 frames:
	lea	%(HZX)d(a1),a2			; both screens); after, nothing
	move.w	#60,$38(a6)
	move.w	#2,$2e(a6)
	cmp.w	#3,fxp2lk2
	bhs.s	.l9
	move.w	#%(DYW4)d,$30(a6)
	move.w	#%(XW4)d,$36(a6)
	move.l	a2,$32(a6)
	move.w	#$8000,d0
	bsr	fxp2_go
	bra.s	.la
.l9:
.la:	move.w	(a0)+,d7			; the reflected rows (every other): the runs, rows whose source rows step
	move.w	#2,$20(a6)			; evenly, a blit each
	move.w	#%(DYL)d,$30(a6)
	move.w	#%(XW4)d,$36(a6)
	move.w	#$0203,$3a(a6)
	move.w	#$8000,d5
	or.w	fxp2hg,d5
.lr:	moveq	#0,d0
	move.w	(a0)+,d0
	add.l	a1,d0
	move.l	d0,$24(a6)
	moveq	#0,d0
	move.w	(a0)+,d0
	add.l	a1,d0
	move.l	d0,$32(a6)
	move.w	(a0)+,$38(a6)
	move.w	(a0)+,$22(a6)
	move.w	d5,$3c(a6)
.l8:	bset.b	#7,$3c(a6)
	nop
	bne.s	.l8
	dbra	d7,.lr
.col:	move.w	#%(CTOP)d,d0			; the column's text over it all: from row N - 320 - 2t (0 at least)
	sub.w	fxp2tm,d0
	sub.w	fxp2tm,d0
	bpl.s	.k0
	moveq	#0,d0
.k0:	add.w	d0,d0
	lea	fxp2col,a2
	add.w	d0,a2
	move.w	#2,$20(a6)
	move.w	#2,$22(a6)
	move.w	#8,$2e(a6)
	move.w	#160,$30(a6)
	move.w	#1,$36(a6)
	move.l	a2,$24(a6)			; (in the left border, word 0, outside the playfield: plane 1 copied)
	move.l	drawscr,a1
	addq.l	#2,a1
	move.l	a1,$32(a6)
	move.w	#$0203,$3a(a6)
	move.w	#200,$38(a6)
	move.w	#$8000,d0
	bsr	fxp2_go
	rts
fxp2_go:	or.w	fxp2hg,d0			; (the blitter: HOG or not)
	move.w	d0,$3c(a6)
.g0:	bset.b	#7,$3c(a6)
	nop
	bne.s	.g0
	rts
fxp2sa:	dc.w	%(SA)s

;;; the sun, after the far peaks: ORed in, then cleared through their silhouette in its box and their texture put
;;; back there (the halftone still theirs)
fxp2_sun:	move.w	fxp2y,d4			; (d4: the sky's end - the far peaks' edge rows' end)
	cmp.w	#200,d4
	bhs.s	.sv0
	add.w	fxp2rec+4,d4
	cmp.w	#200,d4
	bls.s	.sv1
.sv0:	move.w	#200,d4
.sv1:	move.w	#2,$20(a6)
	move.w	#8,$2e(a6)
	move.w	fxp2tm,d0			; the sun (plane 1: colour 2) at its place in the cycle, down to the
	lsl.w	#2,d0				; sky's end: a row 0, 2 words, 0 - FXSR, the skew x & 15
	lea	fxp2sp,a0
	move.w	0(a0,d0.w),d1			; x
	move.w	2(a0,d0.w),d2			; y
	move.w	d4,d3
	sub.w	d2,d3
	ble	.su9
	cmp.w	#%(SUNH)d,d3
	bls.s	.su0
	move.w	#%(SUNH)d,d3
.su0:	mulu	#160,d2
	move.w	d1,d0
	lsr.w	#4,d0
	lsl.w	#3,d0
	add.w	d0,d2
	move.l	drawscr,a0
	add.l	d2,a0
	addq.l	#2,a0
	move.l	a0,$32(a6)
	move.l	#fxp2sun,$24(a6)
	move.w	#2,$22(a6)
	move.w	#160-16,$30(a6)
	move.w	#3,$36(a6)
	move.w	d3,$38(a6)
	move.w	#$0207,$3a(a6)			; S OR D
	and.w	#15,d1
	or.w	#$8080,d1
	move.w	d1,d0
	bsr	fxp2_go
	move.w	fxp2tm,d0			; under the far peaks' edge rows the sun cleared through their
	lsl.w	#2,d0				; silhouette (NOT S AND D): its 3 words, its rows there
	lea	fxp2sp,a0
	move.w	0(a0,d0.w),d1			; x
	move.w	2(a0,d0.w),d2			; y
	move.w	fxp2y,d5			; (the far peaks' top)
	cmp.w	d5,d2
	bhs.s	.sb0
	move.w	d5,d2				; d2: the first row
.sb0:	move.w	2(a0,d0.w),d0
	add.w	d3,d0
	sub.w	d2,d0
	ble	.su9
	move.w	d0,d4				; (d4: its rows there)
	move.w	d0,$38(a6)
	move.w	d2,d0
	mulu	#160,d0
	move.w	d1,d3
	lsr.w	#4,d3
	move.w	d3,d6				; d6: the sun's first word
	lsl.w	#3,d3
	add.w	d3,d0
	move.l	drawscr,a0
	add.l	d0,a0
	addq.l	#2,a0
	move.l	a0,a1				; (a1: its place on the screen)
	move.l	a0,$32(a6)
	move.w	d2,d0				; the silhouette: its row, scrolled, at the sun's word
	sub.w	d5,d0
	move.w	d0,d7
	mulu	#%(MWW2)d,d0
	lea	fxp2m0,a0
	add.l	d0,a0
	add.w	d6,a0
	add.w	d6,a0
	move.w	fxp2o,d0
	move.w	d0,d2
	and.w	#15,d2
	lsr.w	#4,d0
	tst.w	d2
	beq.s	.sb1
	addq.w	#1,d0
.sb1:	add.w	d0,a0
	add.w	d0,a0
	move.l	a0,$24(a6)
	move.w	#%(MSYI4)d,$22(a6)
	move.w	#$0204,$3a(a6)
	neg.w	d2
	and.w	#15,d2
	or.w	#$8080,d2
	move.l	a0,a2				; (the silhouette's place)
	move.w	d2,d0
	bsr	fxp2_go
	move.l	a2,$24(a6)			; the far peaks' texture there again (S AND halftone, OR): the
	move.l	a1,$32(a6)			; halftone's line the row's in their edge rows
	move.w	d4,$38(a6)
	move.w	#$0307,$3a(a6)
	move.w	d7,d0
	and.w	#15,d0
	lsl.w	#8,d0
	or.w	d2,d0
	bsr	fxp2_go
.su9:	rts

;;; the birds (from VBL BIRD_AT): 4, 16 x 8, colour 14 (plane 0 cleared, 1-3 set under the bird), one fixed
;;; routine: a row 0, the frame's word, 0 - FXSR, the skew x & 15, 2 words; the 4 planes unrolled
fxp2_birds:	move.l	a3,-(sp)			; (a3: the drawing order's place)
	move.w	ft,d0
	ext.l	d0
	divu	#200,d0
	swap	d0
	mulu	#%(BPF)d,d0
	lea	fxp2bp,a3
	add.w	d0,a3
	move.w	#2,$20(a6)
	move.w	#2,$22(a6)
	move.w	#8,$2e(a6)
	move.w	#152,$30(a6)
	move.w	#2,$36(a6)
	moveq	#%(NBIRD)d-1,d7
.bb:	move.w	(a3)+,d1			; x, y, the frame
	move.w	(a3)+,d2
	move.w	(a3)+,d3
	cmp.w	#1,d1				; (wholly in a border: not drawn)
	blt	.bn
	cmp.w	#303,d1
	bgt	.bn
	lea	fxp2bd,a2
	tst.w	d3
	beq.s	.b0
	lea	48(a2),a2
.b0:	add.w	d2,d2				; (row x 160: the table)
	lea	fxp2rt,a1
	move.w	0(a1,d2.w),d2
	move.w	d1,d0
	lsr.w	#4,d0
	lsl.w	#3,d0
	add.w	d0,d2
	move.l	drawscr,a1
	add.w	d2,a1
	move.w	#2,$36(a6)			; 2 words; clipped at the left: word 1 only, from the bird's word (its
	move.w	#2,$22(a6)			; right half); at the right: word 18 only, from the 0 before it
	move.w	#152,$30(a6)
	cmp.w	#16,d1
	bge.s	.b1
	addq.l	#8,a1
	addq.l	#2,a2
	bra.s	.b2
.b1:	cmp.w	#288,d1
	ble.s	.b3
.b2:	move.w	#1,$36(a6)
	move.w	#4,$22(a6)
	move.w	#160,$30(a6)
.b3:	and.w	#15,d1
	or.w	#$8080,d1
	move.l	a2,$24(a6)			; plane 0: NOT S AND D
	move.l	a1,$32(a6)
	move.w	#$0204,$3a(a6)
	move.w	#8,$38(a6)
	move.w	d1,d0
	bsr	fxp2_go
	move.l	a2,$24(a6)			; planes 1-3: S OR D
	addq.l	#2,a1
	move.l	a1,$32(a6)
	move.w	#$0207,$3a(a6)
	move.w	#8,$38(a6)
	move.w	d1,d0
	bsr	fxp2_go
	move.l	a2,$24(a6)
	addq.l	#2,a1
	move.l	a1,$32(a6)
	move.w	#8,$38(a6)
	move.w	d1,d0
	bsr	fxp2_go
	move.l	a2,$24(a6)
	addq.l	#2,a1
	move.l	a1,$32(a6)
	move.w	#8,$38(a6)
	move.w	d1,d0
	bsr	fxp2_go
.bn:	dbra	d7,.bb
	move.l	(sp)+,a3
	rts

;;; a layer (d0: its number; 7 the mist): its texture into the halftone, turned by its scroll; its edge rows through
;;; its silhouette; its solid rows (to its cover or its end) - the textured plane by SMUDGE from stage 1 (not the mist)
fxp2_layer:	move.w	d0,d7
	add.w	d0,d0				; (its record: the table)
	add.w	d0,d0
	lea	fxp2ra,a5
	move.l	0(a5,d0.w),a5
	move.w	d7,d0
	add.w	d0,d0
	lea	fxp2o,a0
	move.w	0(a0,d0.w),d6			; d6 its scroll
	lea	fxp2c,a0
	move.w	0(a0,d0.w),d5			; d5 its cover, or its end
	cmp.w	6(a5),d5
	bls.s	.l0
	move.w	6(a5),d5
.l0:	move.w	d7,d0				; d4 its top
	add.w	d0,d0
	lea	fxp2y,a0
	move.w	0(a0,d0.w),d4
	cmp.w	d5,d4
	bhs	.lx
	move.l	12(a5),$24(a6)
	move.l	#$ff8a00,$32(a6)
	clr.w	$20(a6)
	move.w	#2,$22(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	move.w	#1,$36(a6)
	move.w	#16,$38(a6)
	move.w	#$0203,$3a(a6)
	move.w	d6,d0
	neg.w	d0
	and.w	#15,d0
	or.w	#$8080,d0
	bsr	fxp2_go
	move.w	#8,$2e(a6)
	move.w	#%(DYW)d,$30(a6)
	move.w	#%(XW)d,$36(a6)
	move.w	d4,d0
	add.w	d0,d0
	lea	fxp2rt,a1
	move.w	0(a1,d0.w),d0
	move.l	drawscr,a1
	add.w	d0,a1
	addq.l	#%(XB)d,a1
	move.w	d4,d1				; the edge rows
	add.w	4(a5),d1
	cmp.w	d5,d1
	bls.s	.e0
	move.w	d5,d1
.e0:	sub.w	d4,d1
	move.w	d6,d0
	move.w	d0,d2
	and.w	#15,d2
	lsr.w	#4,d0
	tst.w	d2
	beq.s	.e1
	addq.w	#1,d0
.e1:	add.w	d0,d0
	move.l	8(a5),a0
	add.w	d0,a0
	addq.l	#2*%(X0)d,a0
	neg.w	d2
	and.w	#15,d2
	or.w	#$8080,d2
	or.w	fxp2hg,d2
	move.w	#2,$20(a6)
	move.w	#%(MSYIN)d,$22(a6)
	move.w	16(a5),d3
	lea	18(a5),a4
	tst.w	d7				; on the next layer back's solid rows (its top + its edge rows at
	beq.s	.f9				; this one's top at most; not on the birds' rows, not on the mist):
	cmp.w	#7,d7				; over_ops
	beq.s	.f9
	lea	fxp2y-2,a3
	add.w	d7,a3
	add.w	d7,a3
	move.w	(a3),d0
	cmp.w	#200,d0
	bhs.s	.f9
	add.w	4-%(REC)d(a5),d0
	cmp.w	d4,d0
	bhi.s	.f9
	cmp.w	#4,d7			; (layer 4 with the mist on: the list over it)
	bne.s	.f8
	cmp.w	#2,fxp2st
	blo.s	.f8
	move.w	76(a5),d3
	lea	78(a5),a4
	bra.s	.f9
.f8:	move.w	54(a5),d3
	lea	56(a5),a4
.f9:	subq.w	#1,d3
.eb:	move.l	a0,$24(a6)			; (each plane's blit started here: no call)
	move.l	a1,a3
	add.w	(a4)+,a3
	move.l	a3,$32(a6)
	move.w	(a4)+,$3a(a6)
	move.w	d1,$38(a6)
	move.w	d2,$3c(a6)
.e8:	bset.b	#7,$3c(a6)
	nop
	bne.s	.e8
	dbra	d3,.eb
	move.w	d4,d1				; the solid rows: from row d1, d3 of them
	add.w	4(a5),d1
	move.w	d5,d3
	sub.w	d1,d3
	ble	.lx
	clr.w	fxp2np				; still rows (the layer still, not the mist): from the top of the solid
	cmp.w	#7,d7				; rows down to the first nearer thing that crosses them - a nearer
	beq	.p9				; layer's top, the mist's, the birds' rows. In them only the textured
	lea	fxp2sl,a0			; plane is drawn (the others the same in both screens) and word 0
	add.w	d7,a0				; (the column over it)
	add.w	d7,a0
	tst.w	(a0)
	beq	.p9
	move.w	d5,d0				; d0: where they end
	lea	fxp2y+2,a0
	add.w	d7,a0
	add.w	d7,a0
	moveq	#%(NL)d-2,d2
	sub.w	d7,d2
	cmp.w	#3,fxp2st
	blo.s	.p0
	subq.w	#1,d2				; (the lake: the ground not drawn)
.p0:	tst.w	d2
	bmi.s	.p3
.p1:	cmp.w	(a0)+,d0
	bls.s	.p2
	move.w	-2(a0),d0
.p2:	dbra	d2,.p1
.p3:	cmp.w	#2,fxp2st			; the mist (between layers 3 and 4)
	blo.s	.p4
	cmp.w	#3,d7
	bhi.s	.p4
	cmp.w	#%(MY)d,d0
	bls.s	.p4
	move.w	#%(MY)d,d0
.p4:	cmp.w	#%(BB1)d,d1			; the birds' rows
	bhs.s	.p6
	cmp.w	#%(BB0)d,d1
	bhs.s	.p9
	cmp.w	#%(BB0)d,d0
	bls.s	.p6
	move.w	#%(BB0)d,d0
.p6:	sub.w	d1,d0
	tst.w	d0
	ble.s	.p9
	move.w	d0,fxp2np
.p9:	lea	fxp2rt,a1			; (rows x 160: the table)
	move.w	fxp2np,d0
	add.w	d0,d0
	move.w	0(a1,d0.w),a3			; a3: the still rows' bytes
	move.w	d1,d0
	add.w	d0,d0
	move.w	0(a1,d0.w),d0
	move.l	drawscr,a1
	add.w	d0,a1
	addq.l	#%(XB)d,a1
.w9:	move.w	4(a5),d2			; (the halftone's line: the edge rows' count)
	and.w	#15,d2
	lsl.w	#8,d2
	or.w	#$8000,d2
	or.w	fxp2hg,d2
	lea	fxp2vm,a2			; a2: the varied map at its first solid row, at the scroll's word
	add.w	98(a5),a2
	move.w	d6,d0
	lsr.w	#4,d0
	add.w	d0,d0
	add.w	d0,a2
	addq.l	#2*%(X0)d,a2
	lea	38(a5),a4
	moveq	#0,d1
.sb:	move.l	a1,a0
	add.w	d1,a0
	move.w	(a4)+,d0
	cmp.w	#-1,d0				; (no blit)
	beq.s	.sn
	move.w	d0,$3a(a6)
	cmp.w	#$0103,d0
	bne.s	.sc
	move.l	a0,$32(a6)			; the textured plane: all the rows (from stage 1 by SMUDGE, the map)
	move.w	d3,$38(a6)
	move.w	d2,d0
	tst.w	fxp2st
	beq.s	.s9
	move.l	a2,$24(a6)
	move.w	#2,$20(a6)
	move.w	#%(VSYI)d,$22(a6)
	move.w	#$a000,d0
	or.w	fxp2hg,d0
	bra.s	.s9
.sc:	move.w	d3,d0				; the others: below the still rows
	sub.w	fxp2np,d0
	ble.s	.sn
	move.w	d0,$38(a6)
	add.l	a3,a0
	move.l	a0,$32(a6)
	move.w	d2,d0
.s9:	move.w	d0,$3c(a6)
.s8:	bset.b	#7,$3c(a6)
	nop
	bne.s	.s8
.sn:	addq.w	#2,d1
	cmp.w	#8,d1
	blo.s	.sb
.lx:	rts
''' % dict(CY=CYCLE, REC=REC, NL=NL, HZ=HZ, MSYI=MWW * 2 - 40, CTOP=COL.shape[0] - 320, MY=MIST[0],
           SKY0=SKY0, HZ1=(HZ + 1) * 160, SUNH=SUNH, CH=CH, BB0=BAND[0], XB=8 * X0, XW=XW, XW4=4 * XW, DYW=160 - 8 * (XW - 1), DYW4=160 - 2 * (4 * XW - 1), MSYIN=MWW * 2 - 2 * XW, VSYI=120 - 2 * (XW - 1), CHX=CH * 160 + 8 * X0 + 2, HZX=HZ * 160 + 8 * X0, HZ1X=(HZ + 1) * 160 + 8 * X0, DYL=160 * LSTEP - 2 * (4 * XW - 1), BPF=6 * NBIRD, NBIRD=NBIRD, X0=X0, NL2=2 * NL, BB1=BAND[1], MWW2=MWW * 2, MSYI4=MWW * 2 - 6, CY0=CY0, BAT=BIRD_AT, SA=','.join(str(a) for a in STAGE_AT)))]
