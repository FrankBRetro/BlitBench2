"""FXLAB: blend modes by blitter arithmetic. Two 16-level pictures, each as 4 one-plane bitmaps (a level's bits): A
fixed rings, B a plasma whose window drifts over them (copied each frame, FXSR and SKEW). Each frame the blitter blends
them into a third, R, in one of five modes, 2.4 s each: XOR, OR, AND (the blitter's own draw modes, a blit a plane),
AVERAGE ((A + B) / 2: full adders a blit an operation - XOR, AND, OR over the whole picture - halving free) and ADD
(A + B, saturated: the adders, then the carry out ORed into every bit). R is shown 128 x 80, each row twice, in a
16-level palette; the mode's name above it. (C) 2026 Francis C Bullen - MIT licence"""
import math
import numpy as np
import fx_data as D

WW, WH = 8, 80                                         # the picture: 8 words (128 pixels) x 80 rows
BW, BH = 16, 160                                       # B: 256 x 160, its window drifting over it
BSW = 1 + BW + 1                                       # (B's rows as stored: a word before, 16, a word after)
X0W, Y0 = 6, 32                                        # on the screen: words 6-13, rows 32-191 (each row twice)
MODE_VBL = 120
MODES = ['XOR', 'OR', 'AND', 'AVERAGE', 'ADD, SATURATED']

def _a():
    y, x = np.mgrid[0:WH, 0:WW * 16].astype(float)
    r = np.hypot(x - 64, (y - 40) * 1.4)
    return np.clip(np.round(7.5 + 7.5 * np.cos(r / 4.5) * np.exp(-r / 90)), 0, 15).astype(int)
def _b():
    y, x = np.mgrid[0:BH, 0:BW * 16].astype(float)
    v = np.sin(x / 13) + np.sin(y / 9 + x / 31) + np.sin(np.hypot(x - 128, y - 80) / 11)
    return np.clip(np.round((v + 3) / 6 * 15), 0, 15).astype(int)
A, B = _a(), _b()

def window(t):
    """B's window at VBL t: its top left (x, y)"""
    return (int(round(64 + 63 * math.sin(2 * math.pi * t / 300))), int(round(40 + 39 * math.sin(2 * math.pi * t / 220 + 1))))
def mode(t): return (t // MODE_VBL) % len(MODES)

def blend(m, a, b):
    if m == 0: return a ^ b
    if m == 1: return a | b
    if m == 2: return a & b
    if m == 3: return (a + b) >> 1
    return np.minimum(a + b, 15)

def label(m):
    """the mode's name: 128 x 16, centred"""
    bm = D.text_bitmap(MODES[m], 13, 16)
    cols = np.where(bm.any(0))[0]; a0, a1 = cols.min(), cols.max() + 1
    out = np.zeros((16, 128), np.uint8); w = a1 - a0; x = (128 - w) // 2
    out[:, x:x + w] = bm[:, a0:a1]
    return out

def model(t):
    """the screen (200 x 320 colour numbers) drawn at VBL t"""
    out = np.zeros((200, 320), np.uint8)
    bx, by = window(t); m = mode(t)
    r = blend(m, A, B[by:by + WH, bx:bx + WW * 16])
    out[Y0:Y0 + 2 * WH, X0W * 16:X0W * 16 + 128] = np.repeat(r, 2, 0)
    out[8:24, X0W * 16:X0W * 16 + 128] = label(m) * 15
    return out

# ---- the blitter's programs: (dst, src, op) over the whole picture; 'A0'.. 'B0'.. (B's window), 'R0'.., temporaries
COPY, AND, XOR, OR = 3, 1, 6, 7
def program(m):
    P = []
    def o(d, s, op): P.append((d, s, op))
    A_, B_, R_ = ['A%d' % k for k in range(4)], ['B%d' % k for k in range(4)], ['R%d' % k for k in range(4)]
    if m < 3:
        for k in range(4): o(R_[k], A_[k], COPY); o(R_[k], B_[k], [XOR, OR, AND][m])
        return P
    if m == 3:                                         # average: sum bit k -> R bit k - 1 (bit 0 dropped)
        o('TC', A_[0], COPY); o('TC', B_[0], AND)
        for k in (1, 2, 3):
            o('TT', A_[k], COPY); o('TT', B_[k], XOR)
            o(R_[k - 1], 'TT', COPY); o(R_[k - 1], 'TC', XOR)
            o('TU', A_[k], COPY); o('TU', B_[k], AND)
            o('TT', 'TC', AND)
            o('TC', 'TU', COPY); o('TC', 'TT', OR)
        o(R_[3], 'TC', COPY)
        return P
    o(R_[0], A_[0], COPY); o(R_[0], B_[0], XOR)          # add: sum bits 0-3, the carry out saturating them all
    o('TC', A_[0], COPY); o('TC', B_[0], AND)
    for k in (1, 2, 3):
        o('TT', A_[k], COPY); o('TT', B_[k], XOR)
        o(R_[k], 'TT', COPY); o(R_[k], 'TC', XOR)
        o('TU', A_[k], COPY); o('TU', B_[k], AND)
        o('TT', 'TC', AND)
        o('TC', 'TU', COPY); o('TC', 'TT', OR)
    for k in range(4): o(R_[k], 'TC', OR)
    return P

def program_model(m, a, b):
    """the program run on numpy bit planes: it must give blend()"""
    buf = {}
    for k in range(4): buf['A%d' % k] = (a >> k) & 1; buf['B%d' % k] = (b >> k) & 1
    for d, s, op in program(m):
        S = buf[s]; T = buf.get(d, np.zeros_like(S))
        buf[d] = {COPY: S, AND: S & T, XOR: S ^ T, OR: S | T}[op]
    return sum(buf['R%d' % k] << k for k in range(4))

def _planes(img, words):
    out = []
    for k in range(4):
        bits = (img >> k) & 1
        out.append([int(''.join(str(int(v)) for v in row[16 * i:16 * i + 16]), 2) for row in bits for i in range(words)])
    return out

BUFS = ['B0', 'B1', 'B2', 'B3', 'R0', 'R1', 'R2', 'R3', 'TC', 'TT', 'TU']
PB = WW * 2 * WH                                       # a plane buffer's bytes

def _pal():
    out = []
    for i in range(16):
        t = i / 15
        out.append(D.ste(255 * min(1, t * 1.8) ** 1.2, 255 * max(0, min(1, t * 1.6 - 0.35)), 255 * (0.35 * (1 - t) + max(0, t * 2.5 - 1.5))))
    return out

def _data(a, words, bytes_):
    words('fxblpal', _pal())
    for k, p in enumerate(_planes(A, WW)): words('fxblA%d' % k, p)
    bst = np.zeros((BH, BSW * 16), int); bst[:, 16:16 + BW * 16] = B
    for k, p in enumerate(_planes(bst, BSW)): words('fxblb%d' % k, p)
    lab = []
    for m in range(len(MODES)): lab += [int(''.join(str(int(v)) for v in row[16 * i:16 * i + 16]), 2) for row in label(m) for i in range(8)]
    words('fxbllab', lab)
    for m in range(len(MODES)):
        a('fxblp%d:' % m)
        for d, s, op in program(m):
            a('\tdc.l\t%s,%s' % ('fxbl' + s, 'fxbl' + d))
            a('\tdc.w\t$02%02x' % op)
        a('\tdc.l\t0')
    a('fxblps:\tdc.l\t' + ','.join('fxblp%d' % m for m in range(len(MODES))))

FX = [dict(name='Blend modes, blitter arithmetic', init='fxbl_init', frame='fxbl_frame', pal='fxblpal', data=_data,
    bss='\n'.join('fxbl%s:\tds.b\t%d' % (n, PB) for n in BUFS) + '\nfxbltm:\tds.w\t1',
    page=['Two 16-level pictures, each as 4',
          'one-plane bitmaps: fixed rings, and a',
          'plasma drifting over them. Each frame',
          'the blitter blends them, a pixel at a',
          'time but a whole plane a blit: XOR, OR,',
          'AND (its own draw modes), AVERAGE',
          '(full adders: XOR, AND, OR blits, the',
          'halving free) and ADD (the adders, the',
          'carry out ORed into every bit to',
          'saturate). 8 to 35 blits a frame -',
          'at 25 frames a second, not 50.'],
    asm=r'''fxbl_init:	rts
fxbl_frame:
	lea	$ffff8a00.w,a6
	move.l	$462.w,d0			; the time: VBLs since the start (the mode, B's window)
	sub.l	fx0,d0
	cmp.l	#$7fff,d0
	bls.s	.t0
	move.w	#$7fff,d0
.t0:	move.w	d0,fxbltm
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	fxbltm,d0			; 1. B's window (x, y from the table) into B0-B3: from word q (+1 if
	mulu	#%(WSZ)d,d0			; not on a word), FXSR, the skew 16 - (x & 15)
	divu	#%(WPER)d,d0			; (the table's entry: t mod the period)
	swap	d0
	lsl.w	#2,d0
	lea	fxblwin,a0
	move.w	0(a0,d0.w),d1			; x
	move.w	2(a0,d0.w),d2			; y
	mulu	#%(BSW)d*2,d2
	move.w	d1,d0
	and.w	#15,d1
	lsr.w	#4,d0
	tst.w	d1
	beq.s	.w0
	addq.w	#1,d0
.w0:	add.w	d0,d0
	add.w	d0,d2				; d2: the byte offset in B's planes
	neg.w	d1
	and.w	#15,d1
	or.w	#$8080,d1			; BUSY; FXSR, the skew
	move.w	#2,$20(a6)
	move.w	#%(BSYI)d,$22(a6)
	move.w	#2,$2e(a6)
	move.w	#2,$30(a6)
	move.w	#%(WW)d,$36(a6)
	move.w	#$0203,$3a(a6)
	lea	fxblbs,a1
	lea	fxblB0,a2
	moveq	#3,d7
.wb:	move.l	(a1)+,a0
	add.l	d2,a0
	move.l	a0,$24(a6)
	move.l	a2,$32(a6)
	move.w	#%(WH)d,$38(a6)
	move.w	d1,d0
	bsr	blit_go
	add.w	#%(PB)d,a2
	dbra	d7,.wb
	move.w	fxbltm,d0			; 2. the mode's program: a blit an operation, the whole picture each
	ext.l	d0
	divu	#%(MV)d,d0
	ext.l	d0
	divu	#%(NM)d,d0
	swap	d0
	move.w	d0,d6				; (d6: the mode)
	lsl.w	#2,d0
	lea	fxblps,a0
	move.l	0(a0,d0.w),a4
	move.w	#2,$22(a6)
	move.w	#2,$30(a6)
.op:	move.l	(a4)+,d0
	beq.s	.sh
	move.l	d0,$24(a6)
	move.l	(a4)+,$32(a6)
	move.w	(a4)+,$3a(a6)
	move.w	#%(WH)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	bra.s	.op
.sh:	move.w	#8,$2e(a6)			; 3. R on the screen: each plane, each row twice (even rows, odd rows)
	move.w	#%(DYI)d,$30(a6)
	move.w	#$0203,$3a(a6)
	lea	fxblR0,a2
	moveq	#0,d7
.sp:	moveq	#1,d5
.sr:	move.l	a2,$24(a6)
	move.l	drawscr,a0
	add.l	#%(SCR)d,a0
	add.w	d7,a0
	add.w	d7,a0
	tst.w	d5
	bne.s	.s0
	lea	160(a0),a0
.s0:	move.l	a0,$32(a6)
	move.w	#%(WH)d,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	dbra	d5,.sr
	add.w	#%(PB)d,a2
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.sp
	move.w	d6,d0				; 4. the mode's name above it: colour 15 (all 4 planes the label)
	mulu	#16*%(WW)d*2,d0
	lea	fxbllab,a2
	add.w	d0,a2
	move.w	#%(LDYI)d,$30(a6)
	move.l	drawscr,a1
	add.l	#%(LSCR)d,a1
	moveq	#3,d7
.lb:	move.l	a2,$24(a6)
	move.l	a1,$32(a6)
	move.w	#16,$38(a6)
	move.w	#$8000,d0
	bsr	blit_go
	addq.l	#2,a1
	dbra	d7,.lb
	rts
fxblbs:	dc.l	fxblb0,fxblb1,fxblb2,fxblb3
''' % dict(WW=WW, WH=WH, BSW=BSW, BSYI=BSW * 2 - 2 * WW, PB=PB, MV=MODE_VBL, NM=len(MODES), WSZ=1, WPER=WPER if False else 660,
           DYI=320 - (WW - 1) * 8, SCR=Y0 * 160 + X0W * 8, LDYI=160 - (WW - 1) * 8, LSCR=8 * 160 + X0W * 8))]

WPER = 660                                             # (the window's motion repeats every 660 VBLs: 300 and 220 divide it)
def _data2(a, words, bytes_):
    _data(a, words, bytes_)
    words('fxblwin', [v for t in range(WPER) for v in window(t)])
FX[0]['data'] = _data2
