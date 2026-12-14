"""FXLAB: a 16-level fire by blitter arithmetic. The level's 4 bits are 4 one-plane bitmaps; each frame a list of
blits (worked out here) adds each pixel's two neighbours below (full adders: XOR, AND, OR, each a blit over the
whole fire, the neighbours just skewed and offset sources), halves it (taking bits 1-4: free) and takes one off
where a scrolling halftone says (a borrow chain). The CPU only seeds the bottom rows. (C) 2026 Francis C Bullen - MIT"""
import numpy as np
import fx_data as D

BW, IWD = 12, 10                                       # buffer words a row (a zero word each side); interior words
FH = 56                                                # rows (the last 2: the seed)
ROWS = FH - 2                                          # rows worked out each frame
BUFS = ['F0', 'F1', 'F2', 'F3', 'G0', 'G1', 'G2', 'G3', 'TA', 'TC', 'TT', 'TU', 'TN', 'TB']
BYTES = BW * 2 * (FH + 2)
import random as _r
_r.seed(7)
DECAY = [sum(0x8000 >> x for x in _r.sample(range(16), 2)) for y in range(16)]   # 2 in 16 a row, cooled each frame
DECAY2 = [sum(0x8000 >> x for x in _r.sample(range(16), NCOOL2)) for y in range(16)] if (NCOOL2 := 5) else None  # (the wireframe's: shorter flames)
DECAY3 = [sum(0x8000 >> x for x in _r.sample(range(16), 8)) for y in range(16)]     # (the raster pass's: water, fading hard)
def rol(w, n): n &= 15; return ((w << n) | (w >> (16 - n))) & 0xffff if n else w

# an op: (dst, src, dx, dy, hop_op): dx -1 = the pixel on the left (skew 1 right), +1 = on the right
def program(F, G, side=1):
    ops = []
    def o(d, s, dx, dy, code): ops.append((d, s, dx, dy, code))
    COPY, AND, XOR, OR, ANDN, HT = 0x0203, 0x0201, 0x0206, 0x0207, 0x0204, 0x0103
    A, Bx = 0, side                                                           # the pixel below, and below left or right
    o('TC', F[0], A, 1, COPY); o('TC', F[0], Bx, 1, AND)                      # carry of bit 0
    for k in (1, 2, 3):
        o('TT', F[k], A, 1, COPY); o('TT', F[k], Bx, 1, XOR)                  # t = a ^ b
        o(G[k - 1], 'TT', 0, 0, COPY); o(G[k - 1], 'TC', 0, 0, XOR)          # sum bit k -> new bit k - 1
        o('TU', F[k], A, 1, COPY); o('TU', F[k], Bx, 1, AND)                  # a & b
        o('TT', 'TC', 0, 0, AND)                                              # t & c
        o('TC', 'TU', 0, 0, COPY); o('TC', 'TT', 0, 0, OR)                    # the new carry
    o(G[3], 'TC', 0, 0, COPY)                                                 # bit 4 -> new bit 3
    o('TN', G[0], 0, 0, COPY)
    for k in (1, 2, 3): o('TN', G[k], 0, 0, OR)                              # not zero
    o('TB', None, 0, 0, HT); o('TB', 'TN', 0, 0, AND)                         # the borrow: where the halftone says
    for k in range(4):
        o('TT', 'TB', 0, 0, COPY); o('TT', G[k], 0, 0, ANDN)                 # borrow out = borrow & ~bit
        o(G[k], 'TB', 0, 0, XOR)
        if k < 3: o('TB', 'TT', 0, 0, COPY)
    return ops

def entries(ops):
    """each op as registers: src address, dst address, SRC_YINC, HOP.OP, CTRL.SKEW"""
    out = []
    for d, s, dx, dy, code in ops:
        dst = (d, 2)                                                          # (word 1 of row 0)
        if s is None: src = ('fireb', 0); syi = 6; cs = 0x8000
        elif dx == 0: src = (s, 2 + dy * BW * 2); syi = 6; cs = 0x8000
        elif dx == -1: src = (s, 0 + dy * BW * 2); syi = 4; cs = 0x8081      # FXSR, skew 1
        else: src = (s, 2 + dy * BW * 2); syi = 4; cs = 0x808f               # FXSR, skew 15
        out.append((src, dst, syi, code, cs))
    return out

def model_step(st, rng_words):
    """st: dict of buffers (FH x 16 BW bits arrays); runs one frame's ops F -> G like the blitter"""
    pass

# ---- the model (pixel level), to check the asm
def xorshift(x):
    x ^= (x << 7) & 0xffff; x ^= x >> 9; x ^= (x << 8) & 0xffff
    return x & 0xffff
def seed_words(rs):
    """the bottom 2 rows' words (interior), the same for all 4 planes: 3 in 4 hot"""
    out = []
    for i in range(2 * IWD):
        rs = xorshift(rs); a = rs; rs = xorshift(rs); out.append(a | rs)
    return out, rs
def model(nframes, obj=False):
    """the fire's 4 planes after n frames (bits arrays FH x 16*BW), as the asm would leave them"""
    W = BW * 16
    buf = {n: np.zeros((FH + 2, W), np.uint8) for n in BUFS}
    rs = 0xace1
    cur, nxt = ['F0', 'F1', 'F2', 'F3'], ['G0', 'G1', 'G2', 'G3']
    def bits(w): return np.array([(w >> (15 - i)) & 1 for i in range(16)], np.uint8)
    for f in range(nframes):
        ht = [((w << (f & 15)) | (w >> (16 - (f & 15)))) & 0xffff if False else w for w in DECAY]
        for d, s, dx, dy, code in program(cur, nxt, -1 if f & 1 else 1):
            D_ = buf[d]
            if s is None:
                S = np.zeros((ROWS, IWD * 16), np.uint8)
                for y in range(ROWS): S[y] = np.tile(bits(rol((DECAY3 if obj == 2 else DECAY2 if obj else DECAY)[(y + 2 * f) & 15], 5 * f)), IWD)
            else:
                src = buf[s]
                S = src[dy:dy + ROWS, 16 + dx:16 + dx + IWD * 16]
            T = D_[0:ROWS, 16:16 + IWD * 16]
            op = code & 15
            T[:] = {3: S, 1: S & T, 6: S ^ T, 7: S | T, 4: (1 - S) & T}[op]
        if not obj:
            sw, rs = seed_words(rs)
            for p in nxt:
                for r in range(2):
                    for w in range(IWD): buf[p][FH - 2 + r, 16 + w * 16:32 + w * 16] = bits(sw[r * IWD + w])
        else:                                    # the object's lines: level 15 (all 4 planes ORed)
            h = hot_plane(f & (NO - 1))
            for p in nxt[HOTP:]: buf[p][:ROWS, 16:16 + IWD * 16] |= h[:ROWS]
        cur, nxt = nxt, cur
    return [buf[p][:FH] for p in cur]

# ---- the second screen: no seed rows; a wireframe turning in place sets the hot pixels (its smudge lines,
# precalculated as fx_wbob's lists, into a scratch plane, ORed into all 4 planes: level 15)
NO = 64
CUBE = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * 0.95
CE = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count('1') == 1]
HOTP = 3                                         # the lines: OR into planes HOTP..3 (3: level 8 up)
def obj_frames():
    import math, fx_mesh as FM, fx_wire as Wl
    out = []
    for i in range(NO):
        t = 2 * math.pi * i / NO
        W_ = CUBE @ FM.rotm(t, 2 * t + 0.4, 0.6 * math.sin(t)).T + np.array([0, 0, 4.0])
        P = [(int(round(80 + 110 * w[0] / w[2])), int(round(31 + 44 * w[1] / w[2]))) for w in W_]   # (rows shown twice)
        assert all(3 <= x <= 156 and 2 <= y <= ROWS - 3 for x, y in P), P
        out.append((P, [(a, b, 0, 1) for a, b in CE], None))
    return out
OBJ = obj_frames()
def hot_plane(i):
    import fx_wbob as WB
    return WB.work_plane(OBJ[i])[:FH, :IWD * 16]

def _data(a, words, bytes_):
    import fx_wbob as WB
    a('fireol:')
    for i in range(NO): a('\tdc.l\tfireo%d' % i)
    for i in range(NO):
        e = WB.blit_list(OBJ[i]); a('fireo%d:' % i)
        for k in range(0, len(e), 16): a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in e[k:k + 16]))
    FF_, GG_ = ['F0', 'F1', 'F2', 'F3'], ['G0', 'G1', 'G2', 'G3']
    for prog, lab in ((program(FF_, GG_, 1), 'fireprg0'), (program(GG_, FF_, -1), 'fireprg1')):
        a('%s:' % lab)
        for (sb, so), (db, do), syi, code, cs in entries(prog):
            a('\tdc.l\t%s+%d,%s+%d' % ('fire' + sb if sb != 'fireb' else 'firedum', so, 'fire' + db, do))
            a('\tdc.w\t%d,$%04x,$%04x' % (syi, code, cs))
        a('\tdc.l\t0')
    words('firedec', DECAY)
    words('firedec2', DECAY2)
    words('firedec3', DECAY3)
    words('firepalw', [D.ste(int(255 * min(1, max(0, t * 2.2 - 1.2))), int(255 * min(1, max(0, t * 1.7 - 0.5))),
                             int(255 * min(1, t * 1.3))) for t in [i / 15 for i in range(16)]])   # (blue: water)
    pal = []
    for i in range(16):
        t = i / 15
        pal.append(D.ste(255 * min(1, t * 1.6), 255 * max(0, min(1, t * 2 - 0.6)), 255 * max(0, t * 3 - 2)))
    words('firepal', pal)

FX = [dict(name='Fire: blitter arithmetic', init='fire_init', frame='fire_frame', pal='firepal', data=_data,
    bss='\n'.join('fire%s:\tds.b\t%d' % (n, BYTES) for n in BUFS) + '\nfiredum:\tds.w\t2\nfirers:\tds.w\t1\nfirecur:\tds.w\t1'
        '\nfireobj:\tds.w\t1\nfirehot:\tds.b\t%d' % (FH * 160),
    page=['A 16-level fire, each pixel the average',
          'below it and one beside that, cooled.',
          'The level\'s 4 bits are 4 one-plane',
          'bitmaps, and the sums are done by the',
          'blitter: full adders, bit by bit - XOR,',
          'AND, OR - each one blit over the whole',
          'fire, the neighbours skewed sources.',
          'Halving is free (take bits 1-4); the',
          'cooling is a borrow chain where a',
          'scrolling halftone says. 51 blits a',
          'frame; the CPU seeds the bottom rows.'],
    asm=r'''fire_init3:	move.w	#2,fireobj			; (the water, whatever the pass)
	bra.s	fire_i
fire_init2:	move.w	#1,fireobj			; (the second screen: the wireframe the fuel;
	tst.w	pass				; the raster pass: blue water, fading hard)
	beq.s	fire_i
	move.w	#2,fireobj
	bra.s	fire_i
fire_init:	clr.w	fireobj
fire_i:	lea	fireF0,a0			; all the buffers cleared
	move.w	#%(NCLR)d,d0
.cl:	clr.l	(a0)+
	dbra	d0,.cl
	move.w	#$ace1,firers
	clr.w	firecur
	rts
fire_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#2,$20(a6)
	move.w	#2,$2e(a6)
	move.w	#6,$30(a6)
	move.w	ft,d1				; the cooling's halftone: line y = pattern row y + 2f (a rising pixel
	move.w	d1,d3				; meets every row), turned 5f
	mulu	#5,d3
	and.w	#15,d3
	add.w	d1,d1
	lea	firedec,a0
	tst.w	fireobj				; (the wireframe's: cooled more; the water's: much more)
	beq.s	.dk
	lea	firedec2,a0
	cmp.w	#2,fireobj
	bne.s	.dk
	lea	firedec3,a0
	move.l	#tint2,tintbase			; (and its palette layer from the blue palette)
.dk:
	moveq	#15,d2
.hd:	move.w	d1,d0
	and.w	#15,d0
	add.w	d0,d0
	move.w	0(a0,d0.w),d0
	rol.w	d3,d0
	move.w	d0,(a6)+
	addq.w	#1,d1
	dbra	d2,.hd
	lea	-32(a6),a6
	lea	fireprg0,a4			; the program: F -> G, or G -> F
	tst.w	firecur
	beq.s	.p0
	lea	fireprg1,a4
.p0:	move.w	#%(IWD)d,d4
	move.w	#%(ROWS)d,d5
.op:	move.l	(a4)+,d0
	beq.s	.sd
	move.l	d0,$24(a6)
	move.l	(a4)+,$32(a6)
	move.w	(a4)+,$22(a6)
	move.w	(a4)+,$3a(a6)
	move.w	d4,$36(a6)
	move.w	d5,$38(a6)
	move.w	(a4)+,d0
	bsr	blit_go
	bra.s	.op
.sd:	tst.w	fireobj				; (the wireframe instead: no seed)
	bne	.so
	lea	fireG0+%(SEED)d,a0		; the seed: the new buffers' bottom 2 rows, 3 in 4 hot
	tst.w	firecur
	beq.s	.s0
	lea	fireF0+%(SEED)d,a0
.s0:	move.w	firers,d1
	moveq	#%(NSEED)d,d7
.sw:	move.w	d1,d2				; xorshift: x ^= x << 7; x ^= x >> 9; x ^= x << 8
	lsl.w	#7,d2
	eor.w	d2,d1
	move.w	d1,d2
	lsr.w	#8,d2
	lsr.w	#1,d2
	eor.w	d2,d1
	move.w	d1,d2
	lsl.w	#8,d2
	eor.w	d2,d1
	move.w	d1,d3
	move.w	d1,d2
	lsl.w	#7,d2
	eor.w	d2,d1
	move.w	d1,d2
	lsr.w	#8,d2
	lsr.w	#1,d2
	eor.w	d2,d1
	move.w	d1,d2
	lsl.w	#8,d2
	eor.w	d2,d1
	or.w	d1,d3
	move.w	d7,d0				; (which word: row, word)
	move.w	d3,(a0)				; all 4 planes the same: level 15 or 0
	move.w	d3,%(B)d(a0)
	move.w	d3,%(B2)d(a0)
	move.w	d3,%(B3)d(a0)
	addq.l	#2,a0
	cmp.w	#%(IWD)d,d7			; (after a row's words: on to the next row's)
	bne.s	.sn
	addq.l	#4,a0
.sn:	dbra	d7,.sw
	move.w	d1,firers
.so:	eor.w	#1,firecur
	lea	fireG0+2,a3			; on the screen: the new planes, each row twice, at the bottom
	tst.w	firecur
	bne.s	.d0
	lea	fireF0+2,a3
.d0:	tst.w	fireobj
	beq.s	.dz
	bsr	fire_obj
.dz:	move.w	#2,$20(a6)
	move.w	#6,$22(a6)
	move.w	#8,$2e(a6)
	move.w	#%(DYI)d,$30(a6)
	move.w	#$0203,$3a(a6)
	moveq	#0,d7
.dp:	moveq	#1,d6				; the even rows, then the odd
.dr:	move.l	a3,$24(a6)
	move.l	drawscr,a0
	add.l	#%(SCR)d,a0
	add.w	d7,a0
	add.w	d7,a0
	tst.w	d6
	bne.s	.de
	lea	160(a0),a0
.de:	move.l	a0,$32(a6)
	move.w	#%(IWD)d,$36(a6)
	move.w	#%(ROWS)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	dbra	d6,.dr
	add.w	#%(BYTES)d,a3
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.dp
	rts
;;; the wireframe (this frame's lines) into the scratch plane, ORed into the new planes (a3: plane 0, word 1), the
;;; scratch cleared again
fire_obj:	move.w	ft,d0
	and.w	#%(NO)d-1,d0
	lsl.w	#2,d0
	lea	fireol,a0
	move.l	0(a0,d0.w),a4
	lea	firehot,a0
	bsr	wb_lines
	move.w	#$0207,$3a(a6)
	move.w	#8,$20(a6)
	move.w	#%(HYI)d,$22(a6)
	move.w	#2,$2e(a6)
	move.w	#6,$30(a6)
	move.l	a3,a1
	add.w	#%(HOTP)d*%(BYTES)d,a1
	moveq	#3-%(HOTP)d,d7
.op:	move.l	#firehot,$24(a6)
	move.l	a1,$32(a6)
	move.w	#%(IWD)d,$36(a6)
	move.w	#%(ROWS)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	add.w	#%(BYTES)d,a1
	dbra	d7,.op
	move.w	#$0000,$3a(a6)
	move.w	#8,$2e(a6)
	move.w	#%(HYI)d,$30(a6)
	move.l	#firehot,$32(a6)
	move.w	#%(ROWS)d,$38(a6)
	move.w	#$8000,d0
	bra	blit_go
''' % dict(HOTP=HOTP, NO=NO, HYI=160 - (IWD - 1) * 8, NCLR=len(BUFS) * BYTES // 4 - 1, IWD=IWD, ROWS=ROWS, SEED=(FH - 2) * BW * 2 + 2, NSEED=2 * IWD - 1,
           B=BYTES, B2=2 * BYTES, B3=3 * BYTES, DYI=320 - (IWD - 1) * 8, SCR=(200 - 2 * ROWS) * 160 + 5 * 8, BYTES=BYTES))]

FX.append(dict(name='Fire from a wireframe', init='fire_init2', frame='fire_frame', pal='firepal', data=lambda a, w, b: None, asm='',
    page=['The same fire, no fuel at the bottom:',
          'a cube turning in place is the fuel.',
          'Each frame its smudge lines (the blits',
          'precalculated, a word or two each) go',
          'into a scratch plane, ORed into the top',
          'bit plane: at least level 8 wherever a',
          'line is. The adders carry the heat up',
          'and out, a stronger halftone cools it:',
          'flames rising off every edge.']))
