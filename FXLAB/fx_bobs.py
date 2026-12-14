"""FXLAB: shade bobs that intersect - four soft dithered discs, one a plane, each drawn with a zero margin so it
clears where it was (no other erasing); the palette adds them up where they overlap. Each bob is ANDed with the
halftone (HOP 3), whose words turn every frame; the pattern changes every few seconds. (C) 2026 Francis C Bullen - MIT"""
import math
import numpy as np
import fx_data as D

R, STEP = 36, 4                                       # the disc's radius; the most it moves a frame (x or y)
RE = math.ceil(R * 1.15)                              # (the dither reaches 1.15 R)
MARG = RE - R + 2 * STEP                              # its zero margin: clears 2 frames' motion (each screen's last)
IW = (2 * (R + MARG) + 15) // 16                      # image words
IH = 2 * (R + MARG)
NP = 512
XMAX, YMAX = 320 - (IW + 1) * 16, 200 - IH

def image():
    yy, xx = np.mgrid[0:IH, 0:IW * 16]
    r = np.hypot(xx - (R + MARG) + 0.5, yy - (R + MARG) + 0.5) / R
    dens = np.clip(1.15 - r, 0, 1) ** 0.8 * 255
    img = dens > D.BAY16[yy % 16, xx % 16]
    m = MARG - (RE - R)                                # (the clear margin, every side)
    assert not img[:m].any() and not img[-m:].any() and not img[:, :m].any() and not img[:, 2 * (R + MARG) - m:].any()
    return img

def paths():
    out = []; prev = None
    for i in range(NP):
        t = 2 * math.pi * i / NP; fr = []
        for b in range(4):
            x = XMAX / 2 + (XMAX / 2 - 2) * math.sin(t * (1 + b % 2) + b * 1.7)       # (the top left: the blit is
            y = YMAX / 2 + (YMAX / 2 - 1) * math.sin(t * (2 - b // 2) + b * 0.9 + 0.4)  # (IW + 1) words wide)
            fr += [int(x), int(y)]
        if prev: assert max(abs(fr[k] - prev[k]) for k in range(8)) <= STEP, 'too fast for the margin'
        prev = fr; out += fr
    return out

def patterns():
    P = []
    P.append([0xffff] * 16)                                                         # none
    P.append(D.bits16(lambda x, y: ((math.atan2(y - 7.5, x - 7.5) / (2 * math.pi) * 8 + math.hypot(x - 7.5, y - 7.5) / 3) % 2) < 1.2))
    P.append(D.bits16(lambda x, y: int(math.hypot(x - 7.5, y - 7.5)) % 4 < 3))      # rings
    P.append(D.bits16(lambda x, y: (x + y) % 8 < 5))                               # diagonals
    P.append(D.bits16(lambda x, y: D.BAY16[y][x] < 150))                           # a fine dither
    return P

def _data(a, words, bytes_):
    img = image(); rows = []
    for y in range(IH):
        rows += [0] + [int(sum(int(img[y, w * 16 + i]) << (15 - i) for i in range(16))) for w in range(IW)] + [0]
    words('bobimg', rows)
    words('bobpath', paths())
    words('bobpat', [w for p in patterns() for w in p])
    words('bobpal', D.blend_pal([(200, 40, 70), (40, 170, 90), (50, 80, 230), (150, 130, 60)]))

FX = [dict(name='Shade bobs that intersect', init='bob_init', frame='bob_frame', pal='bobpal', data=_data,
    page=['Four soft discs, one a plane, each',
          'dithered so it fades at the edge; the',
          'palette adds them up where they cross.',
          'Each is one blit with a zero margin',
          'round it: it clears where it was, so',
          'nothing else is erased.',
          'HOP 3: each bob AND the halftone, its',
          'words turned (ROL) every frame and its',
          'start line moved; the pattern changes',
          'every few seconds. Skew and FXSR put',
          'each on any pixel. 4 blits a frame.'],
    asm=r'''bob_init:	rts
bob_frame:
	lea	$ffff8a00.w,a6
	moveq	#-1,d0
	move.w	d0,$28(a6)
	move.l	d0,$2a(a6)
	move.w	#2,$20(a6)
	move.w	#2,$22(a6)			; (FXSR: 1 + %(IW)d reads, then the next row)
	move.w	#8,$2e(a6)
	move.w	#%(DY)d,$30(a6)
	move.w	#$0303,$3a(a6)			; HOP source AND halftone, OP replace
	move.w	ft,d0				; this frame's places
	and.w	#%(NM)d,d0
	lsl.w	#4,d0
	lea	bobpath,a4
	add.w	d0,a4
	move.w	ft,d0				; the pattern: a new one every 3 seconds
	ext.l	d0
	divu	#150,d0
	ext.l	d0
	divu	#%(NPAT)d,d0
	swap	d0
	lsl.w	#5,d0
	lea	bobpat,a3
	add.w	d0,a3
	moveq	#0,d7				; the bob (its plane)
.bb:	move.w	ft,d2				; the halftone: the pattern, each bob turned its own way
	move.w	d7,d1
	addq.w	#1,d1
	mulu	d1,d2
	lsr.w	#1,d2
	btst	#1,d7
	beq.s	.r0
	neg.w	d2
.r0:	and.w	#15,d2
	move.l	a3,a0
	move.l	a6,a1
	moveq	#15,d1
.ht:	move.w	(a0)+,d3
	rol.w	d2,d3
	move.w	d3,(a1)+
	dbra	d1,.ht
	move.w	(a4)+,d0			; x
	move.w	(a4)+,d1			; y
	move.w	d1,d3
	mulu	#160,d3
	move.w	d0,d2
	lsr.w	#4,d2
	lsl.w	#3,d2
	add.w	d2,d3
	move.l	drawscr,a0
	add.l	d3,a0
	add.w	d7,a0
	add.w	d7,a0
	move.l	a0,$32(a6)
	move.l	#bobimg,$24(a6)
	move.w	#%(XC)d,$36(a6)
	move.w	#%(IH)d,$38(a6)
	move.w	ft,d2				; the start line: moving
	lsr.w	#2,d2
	add.w	d7,d2
	add.w	d7,d2
	add.w	d7,d2
	and.w	#15,d2
	or.w	#$80,d2				; BUSY
	lsl.w	#8,d2
	and.w	#15,d0				; skew x & 15, FXSR
	or.w	d0,d2
	or.w	#$80,d2
	move.w	d2,d0
	bsr	blit_go
	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.bb
	rts
''' % dict(IW=IW, DY=160 - IW * 8, NM=NP - 1, NPAT=len(patterns()), XC=IW + 1, IH=IH))]
