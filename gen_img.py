"""Flip, zoom and rotate: an image (the stencils' 192 x 168 images, stencil_art) redrawn on the screen each frame -
  flip:   mirrored left to right, the whole image (x 64-255, rows 28-195)
  zoom:   a 96 x 84 part doubled both ways (the same place)
  rotate: a 128 x 128 part turned 90 degrees clockwise (x 96-223, rows 50-177)
by the CPU (both machines: byte tables / shifting the bits through registers) and by the STE's blitter in SMUDGE mode:
the halftone line chosen by the skewed source word's low 4 bits, so each destination word is a 16-entry table lookup
of 4 source pixels (the halftone RAM the table):
  flip:   4 passes a plane - each takes a nibble (skew 0, 4, 8, 12), the table its 4 pixels reversed and put in the
          mirrored place; the destination right to left (DST_XINC -8); the first pass replaces, the rest OR
  zoom:   the destination's even and odd words, each from a half of its source word: 2 nibbles, each table 4 pixels
          doubled into a byte; every other row, then the rows between (each row twice)
  rotate: a source word's 16 pixels go to 16 destination rows, so each pass puts one bit into each word: for each of
          the 16 source columns and 16 source rows a pass (a table with one bit set), all 8 x 8 blocks of the
          part in one blit (X along the blocks, Y down them) - 256 passes a plane
The Amiga's blitter has no table lookup: on the A500 these are the CPU's. (C) 2026 Francis C Bullen"""
import numpy as np
import stencil_art as SA

NFR = 6                                                # the 6 images in turn
FX0, FY0 = 64, 28                                      # flip and zoom: the image's place on the screen
ZX0, ZY0, ZW, ZH = 48, 42, 96, 84                      # zoom: the part of the image (x a multiple of 16)
RX0, RY0, RN = 32, 20, 128                             # rotate: the part (a square), and where it goes
RDX, RDY = 96, 50
SDX, SDY = 112, 70                                     # shrink: the whole image halved both ways (every other pixel)
NAMES = ['Flip, CPU', 'Flip, smudge', 'Zoom 2x, CPU', 'Zoom 2x, smudge', 'Rotate 90, CPU', 'Rotate 90, smudge',
         'Shrink 1/2, CPU', 'Shrink 1/2, smudge', 'Light, CPU', 'Light, smudge']
TXT = ['FLIP CPU', 'FLIP SMU', 'ZOOM CPU', 'ZOOM SMU', 'ROT  CPU', 'ROT  SMU', 'SHRK CPU', 'SHRK SMU', 'LITE CPU', 'LITE SMU']
# light: a dithered pool of light (16 levels, a level a 16-pixel word: a 22 x 128 word map of levels round a light) on a
# 192 x 128 area; the light moves 2 words a frame (the map read from a moving column). Smudge: the level is the source
# word's low 4 bits, the halftone RAM the 16 dither patterns (4 x 4 ordered dither) - the lit area in one blit a plane a row phase
LX, LY, LG, LR = 64, 36, 12, 128                      # the area: x, y, groups, rows
MAPW = LG + 10                                        # the map's width (words): the light's 6 places, 2 words apart
LCOL = 15                                             # the colour
def light_level(wm, y):
    d2 = (16 * wm + 8 - 16 * MAPW // 2) ** 2 + (y - LR // 2) ** 2
    lev = 15
    for k in range(1, 16):
        if d2 >= (6 * k) ** 2: lev = 15 - k
    return lev
def light_map(): return [light_level(wm, y) for y in range(LR) for wm in range(MAPW)]
def dither(L, ph):
    """a 4 x 4 ordered (Bayer) dither: row phase ph's 16 pixels, L of every 16 in the 4 x 4 cell set"""
    B = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    return sum(1 << (15 - x) for x in range(16) if B[ph][x % 4] < L)

def rev8(b): return int('{:08b}'.format(b)[::-1], 2)
def dbl8(b): return sum(3 << (14 - 2 * j) for j in range(8) if b >> (7 - j) & 1)
def ht_flip(k): return [sum(1 << (15 - 4 * k - i) for i in range(4) if n >> i & 1) for n in range(16)]
def ht_zoom(m): return [sum(3 << (14 - 8 * m - 2 * j) for j in range(4) if n >> (3 - j) & 1) for n in range(16)]
def ht_rot(j, r): return [((n >> j) & 1) << r for n in range(16)]
def ev8(b): return sum(1 << (3 - j) for j in range(4) if b >> (7 - 2 * j) & 1)       # the even pixels of a byte
def ht_shrink(h, k): return [(((n >> 3) & 1) << (15 - (8 * h + 6 - 2 * k))) | (((n >> 1) & 1) << (15 - (8 * h + 7 - 2 * k)))
                             for n in range(16)]

def screen(test, f):
    """the mirror: the screen's 320 x 200 pixels after a frame of test (0-5) (0 where it does not draw)"""
    img = SA.images()[f % NFR]
    out = np.zeros((200, 320), np.uint8)
    if test in (0, 1): out[FY0:FY0 + SA.H, FX0:FX0 + SA.W] = img[:, ::-1]
    elif test in (2, 3):
        part = img[ZY0:ZY0 + ZH, ZX0:ZX0 + ZW]
        out[FY0:FY0 + 2 * ZH, FX0:FX0 + 2 * ZW] = part.repeat(2, 0).repeat(2, 1)
    elif test in (4, 5):
        part = img[RY0:RY0 + RN, RX0:RX0 + RN]
        out[RDY:RDY + RN, RDX:RDX + RN] = np.rot90(part, -1)        # clockwise
    elif test in (6, 7): out[SDY:SDY + SA.H // 2, SDX:SDX + SA.W // 2] = img[::2, ::2]
    else:
        m = light_map(); o = 2 * (f % NFR)
        for y in range(LR):
            for g in range(LG):
                w = dither(m[y * MAPW + o + g], y & 3)
                for b in range(16):
                    if w >> (15 - b) & 1: out[LY + y, LX + 16 * g + b] = LCOL
    return out

def cpu_asm(pre, SG, SP, DG, DP, imgbase):
    """the CPU's three, for a layout: a source word (plane p, group g) at g*SG + p*SP in its 96-byte row, a screen
    word at g*DG + p*DP in its 160-byte row. imgbase: code leaving the image in a0. pre: the label prefix"""
    S = lambda p, g: g * SG + p * SP
    D = lambda p, g: g * DG + p * DP
    L = []
    a = L.append
    # flip: a row at a time, each word reversed by two byte tables (rev << 8 by the low byte, rev by the high)
    a('%sflip_cpu:' % pre)
    a(imgbase)
    a('\tmove.l\tdrawscr,a1\n\tadd.l\t#%d,a1' % (FY0 * 160 + D(0, FX0 // 16 + SA.W // 16 - 1)))
    a('\tlea\twrevtab,a2\n\tlea\tbrevtab,a3\n\tmove.w\t#%d-1,d7' % SA.H)
    a('.r:\tmove.l\ta0,a4\n\tmove.l\ta1,a5\n\tmoveq\t#%d-1,d6' % (SA.W // 16))
    a('.g:')
    for p in range(4):
        a('\tmove.w\t%d(a4),d0\n\tmoveq\t#0,d1\n\tmove.b\td0,d1\n\tadd.w\td1,d1\n\tmove.w\t0(a2,d1.w),d2'
          '\n\tlsr.w\t#8,d0\n\tor.b\t0(a3,d0.w),d2\n\tmove.w\td2,%d(a5)' % (S(p, 0), D(p, 0)))
    a('\tlea\t%d(a4),a4\n\tlea\t%d(a5),a5\n\tdbra\td6,.g' % (SG, -DG))
    a('\tlea\t96(a0),a0\n\tlea\t160(a1),a1\n\tdbra\td7,.r\n\trts')
    # zoom: each source byte doubled to a word by a table, the row then copied to the row below
    a('%szoom_cpu:' % pre)
    a(imgbase)
    a('\tadd.l\t#%d,a0' % (ZY0 * 96 + S(0, ZX0 // 16)))
    a('\tmove.l\tdrawscr,a1\n\tadd.l\t#%d,a1' % (FY0 * 160 + D(0, FX0 // 16)))
    a('\tlea\tdbltab,a2\n\tmove.w\t#%d-1,d7' % ZH)
    a('.r:\tmove.l\ta0,a4\n\tmove.l\ta1,a5\n\tmoveq\t#%d-1,d6' % (ZW // 16))
    a('.g:')
    for p in range(4):
        a('\tmove.w\t%d(a4),d0\n\tmoveq\t#0,d1\n\tmove.b\td0,d1\n\tadd.w\td1,d1\n\tmove.w\t0(a2,d1.w),%d(a5)'
          '\n\tlsr.w\t#8,d0\n\tadd.w\td0,d0\n\tmove.w\t0(a2,d0.w),%d(a5)' % (S(p, 0), D(p, 1), D(p, 0)))
    a('\tlea\t%d(a4),a4\n\tlea\t%d(a5),a5\n\tdbra\td6,.g' % (SG, 2 * DG))
    offs = sorted(D(p, gi) for p in range(4) for gi in range(2 * ZW // 16))
    i = 0
    while i < len(offs):                                    # the row below: longs where two words sit together
        if i + 1 < len(offs) and offs[i + 1] == offs[i] + 2:
            a('\tmove.l\t%d(a1),%d(a1)' % (offs[i], offs[i] + 160)); i += 2
        else:
            a('\tmove.w\t%d(a1),%d(a1)' % (offs[i], offs[i] + 160)); i += 1
    a('\tlea\t96(a0),a0\n\tlea\t320(a1),a1\n\tdbra\td7,.r\n\trts')
    # rotate: a 16 x 16 block of a plane at a time; each source row's bits shifted out (add) into 4 destination
    # rows' registers (addx), 4 destination rows a pass, 4 passes
    a('%srot_cpu:' % pre)
    a(imgbase)
    a('\tadd.l\t#%d,a0\n\tmove.l\ta0,a2' % (RY0 * 96 + S(0, RX0 // 16)))
    a('\tmove.l\tdrawscr,a3\n\tadd.l\t#%d,a3' % (RDY * 160 + D(0, RDX // 16 + RN // 16 - 1)))
    a('\tmoveq\t#%d-1,d7' % (RN // 16))                    # the block rows (by)
    a('.by:\tmoveq\t#%d-1,d6' % (RN // 16))                 # the blocks along (bx)
    a('\tmove.l\ta2,a4\n\tmove.l\ta3,a5')
    a('.bx:\tmoveq\t#3,d5')
    a('\tmove.l\ta4,a0\n\tmove.l\ta5,a1')
    a('.p:\tbsr\t%srot_blk' % pre)
    a('\tlea\t%d(a0),a0\n\tlea\t%d(a1),a1\n\tdbra\td5,.p' % (SP, DP))
    a('\tlea\t%d(a4),a4\n\tlea\t%d(a5),a5\n\tdbra\td6,.bx' % (SG, 16 * 160))
    a('\tlea\t%d(a2),a2\n\tlea\t%d(a3),a3\n\tdbra\td7,.by\n\trts' % (16 * 96, -DG))
    # shrink: each source byte's even pixels by a table (high nibble, low nibble), two source words to a word
    a('%sshrink_cpu:' % pre)
    a(imgbase)
    a('\tmove.l\tdrawscr,a1\n\tadd.l\t#%d,a1' % (SDY * 160 + D(0, SDX // 16)))
    a('\tlea\tevhtab,a2\n\tlea\tevltab,a3\n\tmove.w\t#%d-1,d7' % (SA.H // 2))
    a('.r:\tmove.l\ta0,a4\n\tmove.l\ta1,a5\n\tmoveq\t#%d-1,d6' % (SA.W // 32))
    a('.g:')
    for p in range(4):
        for half, reg in ((0, 'd2'), (1, 'd3')):
            a('\tmove.w\t%d(a4),d0\n\tmoveq\t#0,d1\n\tmove.b\td0,d1\n\tmove.b\t0(a3,d1.w),%s\n\tlsr.w\t#8,d0'
              '\n\tor.b\t0(a2,d0.w),%s' % (S(p, half), reg, reg))
        a('\tlsl.w\t#8,d2\n\tor.b\td3,d2\n\tmove.w\td2,%d(a5)' % D(p, 0))
    a('\tlea\t%d(a4),a4\n\tlea\t%d(a5),a5\n\tdbra\td6,.g' % (2 * SG, DG))
    a('\tlea\t192(a0),a0\n\tlea\t160(a1),a1\n\tdbra\td7,.r\n\trts')
    # light: each word's level from the map, its dither pattern (even / odd rows) into the 4 planes (colour 15)
    a('%slight_cpu:' % pre)
    a('\tbsr\t%slight_map' % pre)
    a('\tmove.w\timgcur,d0\n\tadd.w\td0,d0\n\tadd.w\td0,d0\n\tadd.w\td0,a0\t\t; the light: 2 words a frame')
    a('\tmove.l\tdrawscr,a1\n\tadd.l\t#%d,a1' % (LY * 160 + D(0, LX // 16)))
    a('\tlea\tlitpat,a2\n\tmove.w\t#%d/4-1,d7' % LR)
    a('.r:')
    for ph in range(4):                               # the 4 row phases' patterns: 32 bytes apart
        a('\tmove.l\ta0,a4\n\tmove.l\ta1,a5\n\tmoveq\t#%d-1,d6' % LG)
        a('.g%d:\tmove.w\t(a4)+,d0\n\tadd.w\td0,d0\n\tmove.w\t%d(a2,d0.w),d1' % (ph, 32 * ph))
        for p in range(4): a('\tmove.w\td1,%d(a5)' % D(p, 0))
        a('\tlea\t%d(a5),a5\n\tdbra\td6,.g%d' % (DG, ph))
        a('\tlea\t%d(a0),a0\n\tlea\t160(a1),a1' % (MAPW * 2))
    a('\tdbra\td7,.r\n\trts')
    a('%srot_blk:' % pre)
    a('\tmove.l\td5,-(sp)\n\tmove.l\ta1,-(sp)\n\tmoveq\t#0,d5\t\t\t; the pass: its shift (0, 4, 8, 12)')
    a('.q:')
    for r in range(15, -1, -1):
        a('\tmove.w\t%d(a0),d0\n\tlsl.w\td5,d0' % (r * 96))
        for k in range(4): a('\tadd.w\td0,d0\n\taddx.w\td%d,d%d' % (k + 1, k + 1))
    for k in range(4): a('\tmove.w\td%d,%d(a1)' % (k + 1, k * 160))
    a('\tlea\t640(a1),a1\n\taddq.w\t#4,d5\n\tcmp.w\t#16,d5\n\tblo\t.q')
    a('\tmove.l\t(sp)+,a1\n\tmove.l\t(sp)+,d5\n\trts')
    return '\n'.join(L) + '\n'

def ste_asm():
    """the STE's: the blitter in smudge mode (ST layout: a group's 4 plane words together)"""
    G = SA.W // 16
    L = []
    a = L.append
    a(''';;; ---- flip, zoom, rotate by the blitter in SMUDGE mode (gen_img.py): HOP 1, the halftone line the skewed source
;;;      word's low 4 bits - each destination word a 16-entry lookup of 4 source pixels
img_ht:						; a0: 16 words into the halftone RAM
	lea	$ffff8a00.w,a1
	moveq	#7,d0
.h:	move.l	(a0)+,(a1)+
	dbra	d0,.h
	rts
flip_smu:
	bsr	img_src
	move.l	a0,a4
	lea	$ffff8a00.w,a3
	move.w	#8,$20(a3)			; SRC_XINC
	move.w	#8,$22(a3)			; SRC_YINC: the next row's first group
	move.w	#-8,$2e(a3)			; DST_XINC: right to left
	move.w	#%(DYF)d,$30(a3)			; DST_YINC: the next row's last group
	moveq	#-1,d0
	move.w	d0,$28(a3)
	move.l	d0,$2a(a3)			; ENDMASK1-3 all ones
	lea	htflip,a5
	moveq	#0,d6				; the nibble pass
.k:	move.l	a5,a0
	bsr	img_ht
	lea	32(a5),a5
	move.l	drawscr,a2
	add.l	#%(DFL)d,a2			; the last group of the first row
	move.l	a4,a0
	moveq	#3,d7
.p:	move.w	#%(G)d,$36(a3)
	move.w	#%(H)d,$38(a3)
	move.l	a0,$24(a3)			; SRC_ADDR
	move.l	a2,$32(a3)			; DST_ADDR
	move.w	#$0107,$3a(a3)			; HOP halftone, OP OR ...
	tst.w	d6
	bne.s	.o
	move.w	#$0103,$3a(a3)			; ... the first pass: OP replace
.o:	move.w	d6,d0
	lsl.w	#2,d0				; SKEW 4k: the nibble k
	move.b	d0,$3d(a3)
	move.b	#$e0,$3c(a3)			; BUSY | HOG | SMUDGE: go
	addq.w	#2,a0
	addq.w	#2,a2
	dbra	d7,.p
	addq.w	#1,d6
	cmp.w	#4,d6
	blo	.k
	rts
zoom_smu:
	bsr	img_src
	add.l	#%(ZSRC)d,a0
	move.l	a0,a4
	lea	$ffff8a00.w,a3
	move.w	#8,$20(a3)			; SRC_XINC
	move.w	#%(SYZ)d,$22(a3)			; SRC_YINC: the part's next row
	move.w	#16,$2e(a3)			; DST_XINC: every other group
	move.w	#%(DYZ)d,$30(a3)			; DST_YINC: four rows down
	moveq	#-1,d0
	move.w	d0,$28(a3)
	move.l	d0,$2a(a3)
	lea	htzoom,a5
	moveq	#0,d6				; m: the nibble (the high byte, then the low)
.m:	move.l	a5,a0
	bsr	img_ht
	lea	32(a5),a5
	moveq	#0,d5				; h: the even groups (the source word's left half), the odd (the right)
.h:	move.l	drawscr,a2
	add.l	#%(DZ)d,a2
	move.w	d5,d0
	lsl.w	#3,d0
	add.w	d0,a2
	move.l	a4,a0
	moveq	#3,d7
.p:	moveq	#1,d4				; v: the rows, then the rows between
	move.l	a2,a1
.v:	move.w	#%(ZG)d,$36(a3)
	move.w	#%(ZH)d,$38(a3)
	move.l	a0,$24(a3)
	move.l	a1,$32(a3)
	move.w	#$0107,$3a(a3)
	tst.w	d6
	bne.s	.o
	move.w	#$0103,$3a(a3)
.o:	moveq	#12,d0				; SKEW 12 - 8h - 4m
	move.w	d5,d1
	lsl.w	#3,d1
	sub.w	d1,d0
	move.w	d6,d1
	lsl.w	#2,d1
	sub.w	d1,d0
	move.b	d0,$3d(a3)
	move.b	#$e0,$3c(a3)
	lea	160(a1),a1
	dbra	d4,.v
	addq.w	#2,a0
	addq.w	#2,a2
	dbra	d7,.p
	addq.w	#1,d5
	cmp.w	#2,d5
	blo	.h
	addq.w	#1,d6
	cmp.w	#2,d6
	blo	.m
	rts
rot_smu:
	bsr	img_src
	add.l	#%(RSRC)d,a0
	move.l	a0,a4
	lea	$ffff8a00.w,a3
	move.w	#8,$20(a3)			; SRC_XINC: the next block along
	move.w	#%(SYR)d,$22(a3)			; SRC_YINC: the next block row's first block
	move.w	#16*160,$2e(a3)			; DST_XINC: 16 rows down
	move.w	#%(DYR)d,$30(a3)		; DST_YINC: back up, one group left
	moveq	#-1,d0
	move.w	d0,$28(a3)
	move.l	d0,$2a(a3)
	lea	htrot,a5			; the tables (column j in the nibble): its bit, 0 or 1 - shifted to row r
	moveq	#0,d6				; c: the source column (the destination row in its block)
.c:	moveq	#0,d5				; r: the source row (the destination bit)
.r:	move.w	d6,d0				; the table j = (15 - c) & 3, each word << r into the halftone RAM
	not.w	d0
	and.w	#3,d0
	lsl.w	#5,d0
	lea	0(a5,d0.w),a0
	lea	$ffff8a00.w,a1
	moveq	#15,d2
.t:	move.w	(a0)+,d0
	lsl.w	d5,d0
	move.w	d0,(a1)+
	dbra	d2,.t
	moveq	#15,d1				; SKEW: (15 - c) & 12
	sub.w	d6,d1
	and.w	#12,d1
	move.w	d5,d0
	mulu	#96,d0
	lea	0(a4,d0.l),a0			; the source row r of the first block
	move.w	d6,d0
	mulu	#160,d0
	move.l	drawscr,a2
	add.l	#%(DR)d,a2
	add.l	d0,a2				; the destination row c of the first block, its last group
	moveq	#3,d7
.p:	move.w	#%(RB)d,$36(a3)
	move.w	#%(RB)d,$38(a3)
	move.l	a0,$24(a3)
	move.l	a2,$32(a3)
	move.w	#$0107,$3a(a3)
	tst.w	d5
	bne.s	.o
	move.w	#$0103,$3a(a3)
.o:	move.b	d1,$3d(a3)
	move.b	#$e0,$3c(a3)
	addq.w	#2,a0
	addq.w	#2,a2
	dbra	d7,.p
	addq.w	#1,d5
	cmp.w	#16,d5
	blo	.r
	addq.w	#1,d6
	cmp.w	#16,d6
	blo	.c
	rts
light_smu:
	bsr	light_map
	move.w	imgcur,d0
	add.w	d0,d0
	add.w	d0,d0
	add.w	d0,a0				; the light: 2 words a frame
	move.l	a0,a4
	lea	$ffff8a00.w,a3
	move.w	#2,$20(a3)			; SRC_XINC: the map's next word
	move.w	#%(LSY)d,$22(a3)			; SRC_YINC: four map rows down
	move.w	#8,$2e(a3)			; DST_XINC
	move.w	#%(LDY)d,$30(a3)			; DST_YINC: four rows down
	moveq	#-1,d0
	move.w	d0,$28(a3)
	move.l	d0,$2a(a3)
	moveq	#0,d6				; v: the rows' 4 phases (4n, 4n+1 ...)
.v:	lea	litpat,a0			; their dither patterns
	move.w	d6,d0
	lsl.w	#5,d0
	add.w	d0,a0
	bsr	img_ht
	move.l	a4,a0
	move.w	d6,d0
	mulu	#%(MW2)d,d0
	add.l	d0,a0				; the map's row v
	move.l	drawscr,a2
	add.l	#%(LD)d,a2
	move.w	d6,d0
	mulu	#160,d0
	add.l	d0,a2				; the screen's row v
	moveq	#3,d7
.p:	move.w	#%(LG)d,$36(a3)
	move.w	#%(LR2)d,$38(a3)
	move.l	a0,$24(a3)
	move.l	a2,$32(a3)
	move.w	#$0103,$3a(a3)			; HOP halftone, OP replace (colour 15: every plane the pattern)
	clr.b	$3d(a3)				; no skew: the level is the map word's low nibble
	move.b	#$e0,$3c(a3)			; BUSY | HOG | SMUDGE: go
	addq.w	#2,a2
	dbra	d7,.p
	addq.w	#1,d6
	cmp.w	#4,d6
	blo.s	.v
	rts
shrink_smu:
	bsr	img_src
	move.l	a0,a4
	lea	$ffff8a00.w,a3
	move.w	#16,$20(a3)			; SRC_XINC: every other group
	move.w	#%(SYS)d,$22(a3)			; SRC_YINC: two rows down
	move.w	#8,$2e(a3)			; DST_XINC
	move.w	#%(DYS)d,$30(a3)			; DST_YINC
	moveq	#-1,d0
	move.w	d0,$28(a3)
	move.l	d0,$2a(a3)
	lea	htshrink,a5			; the tables (h, k): 2 pixels of nibble k into the half h
	moveq	#0,d6				; the pass: h * 4 + k
.k:	move.l	a5,a0
	bsr	img_ht
	lea	32(a5),a5
	move.l	a4,a0
	move.w	d6,d0
	and.w	#4,d0
	add.w	d0,d0
	add.w	d0,a0				; h: the source's odd groups
	move.l	drawscr,a2
	add.l	#%(DS)d,a2
	moveq	#3,d7
.p:	move.w	#%(SG)d,$36(a3)
	move.w	#%(SH)d,$38(a3)
	move.l	a0,$24(a3)
	move.l	a2,$32(a3)
	move.w	#$0107,$3a(a3)
	tst.w	d6
	bne.s	.o
	move.w	#$0103,$3a(a3)
.o:	move.w	d6,d0				; SKEW 4k
	and.w	#3,d0
	lsl.w	#2,d0
	move.b	d0,$3d(a3)
	move.b	#$e0,$3c(a3)
	addq.w	#2,a0
	addq.w	#2,a2
	dbra	d7,.p
	addq.w	#1,d6
	cmp.w	#8,d6
	blo	.k
	rts
''' % dict(LSY=MAPW * 8 - (LG - 1) * 2, LDY=640 - (LG - 1) * 8, LD=LY * 160 + (LX // 16) * 8, LG=LG, LR2=LR // 4,
           MW2=MAPW * 2, SYS=192 - (SA.W // 32 - 1) * 16, DYS=160 - (SA.W // 32 - 1) * 8, DS=SDY * 160 + (SDX // 16) * 8,
           SG=SA.W // 32, SH=SA.H // 2, G=G, H=SA.H, DYF=160 + (G - 1) * 8, DFL=FY0 * 160 + (FX0 // 16 + G - 1) * 8,
           ZSRC=ZY0 * 96 + (ZX0 // 16) * 8, SYZ=96 - (ZW // 16 - 1) * 8, DYZ=320 - (ZW // 16 - 1) * 16,
           DZ=FY0 * 160 + (FX0 // 16) * 8, ZG=ZW // 16, ZH=ZH,
           RSRC=RY0 * 96 + (RX0 // 16) * 8, SYR=16 * 96 - (RN // 16 - 1) * 8, DYR=-(RN // 16 - 1) * 16 * 160 - 8,
           DR=RDY * 160 + (RDX // 16 + RN // 16 - 1) * 8, RB=RN // 16))
    return '\n'.join(L)

def light_map_asm(mapbuf, gen):
    """light_map: a0 = the light's level map; gen: built here the first time (the ST, into a borrowed work area)"""
    if not gen: return 'light_map:\n\tlea\t%s,a0\n\trts\n' % mapbuf
    return r'''light_map:					; a0: the level map (made the first time: the road live borrows its area)
	lea	%(BUF)s,a0
	tst.w	litok
	bne.s	.x
	move.l	a0,a1
	moveq	#0,d7				; y
.y:	move.w	d7,d1
	sub.w	#%(CY)d,d1
	muls	d1,d1
	moveq	#0,d6				; the map's word
.w:	move.w	d6,d0
	lsl.w	#4,d0
	sub.w	#%(CX)d,d0
	muls	d0,d0
	add.l	d1,d0				; the distance squared
	moveq	#15,d2				; the level: 15 less the radii (6, 12 ... 90) it is beyond
	lea	litthr,a2
	moveq	#14,d3
.k:	cmp.l	(a2)+,d0
	blo.s	.kd
	subq.w	#1,d2
	dbra	d3,.k
.kd:	move.w	d2,(a1)+
	addq.w	#1,d6
	cmp.w	#%(MW)d,d6
	blo.s	.w
	addq.w	#1,d7
	cmp.w	#%(LR)d,d7
	blo.s	.y
	move.w	#1,litok
.x:	rts
''' % dict(BUF=mapbuf, CY=LR // 2, CX=16 * MAPW // 2 - 8, MW=MAPW, LR=LR)

def tables(words, bytes_):
    words('wrevtab', [rev8(b) << 8 for b in range(256)], 16)
    bytes_('brevtab', [rev8(b) for b in range(256)], 16)
    words('dbltab', [dbl8(b) for b in range(256)], 16)
    bytes_('evhtab', [ev8(b) << 4 for b in range(256)], 16)
    bytes_('evltab', [ev8(b) for b in range(256)], 16)
    words('litpat', [dither(L, ph) for ph in range(4) for L in range(16)], 16)
    words('litthr', [v for k in range(1, 16) for v in ((6 * k) ** 2 >> 16, (6 * k) ** 2 & 0xffff)], 16)

def ste_tables(words):
    words('htflip', [v for k in range(4) for v in ht_flip(k)], 16)
    words('htzoom', [v for m in range(2) for v in ht_zoom(m)], 16)
    words('htrot', [v for j in range(4) for v in ht_rot(j, 0)], 16)
    words('htshrink', [v for h in range(2) for k in range(4) for v in ht_shrink(h, k)], 16)

I1 = 'IMAGE  TEST FLIP CPU   IMAGE 0          '
assert len(I1) == 40
F_TEST, F_IMG = I1.index('FLIP'), I1.index('IMAGE 0') + 6

def st_asm():
    """the ST side: the frame (the image of the frame, the test), its status line, the CPU's, the smudge ones"""
    return r''';;; ---- flip, zoom, rotate (gen_img.py): the image of the frame (6 in turn), the test the fill (0-5)
img_frame:
	move.w	imgf,d0
	addq.w	#1,imgf
	cmp.w	#%(NFR)d,imgf
	blo.s	.w
	clr.w	imgf
.w:	move.w	d0,imgcur
	move.w	buf,d1
	add.w	d1,d1
	lea	cbfr,a0
	move.w	d0,0(a0,d1.w)			; (the frame in this buffer: for the tests)
	clr.w	objn
	clr.l	cbval
	move.w	fill,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	imgtab,a0
	move.l	0(a0,d0.w),a0
	jsr	(a0)
	tst.b	hasblt
	beq.s	.nb
	bsr	blt_init			; (the line draw's registers and halftone back)
.nb:	rts
img_src:					; a0: the frame's image
	move.w	imgcur,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	stenimg_tab,a0
	move.l	0(a0,d0.w),a0
	rts

img_status:
	lea	iline,a0
	move.w	fill,d0
	lsl.w	#3,d0
	lea	txt_img,a1
	add.w	d0,a1
	lea	%(FT)d(a0),a2
	moveq	#7,d0
.f:	move.b	(a1)+,(a2)+
	dbra	d0,.f
	move.w	imgcur,d0
	lea	iline+%(FI)d,a0
	moveq	#1,d1
	bsr	putnum
	bsr	cube_status_nums
	lea	cbline+40,a0
	lea	iline+40,a1
	moveq	#39,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	lea	iline,a3
	bra	draw_text
''' % dict(NFR=NFR, FT=F_TEST, FI=F_IMG) + cpu_asm('', 8, 2, 8, 2, '\tbsr\timg_src') + ste_asm() + light_map_asm('lr_ent', True)

def st_data(a, words, bytes_):
    a('\t.even')
    a('imgtab:\tdc.l\tflip_cpu,flip_smu,zoom_cpu,zoom_smu,rot_cpu,rot_smu,shrink_cpu,shrink_smu,light_cpu,light_smu')
    tables(words, bytes_)
    ste_tables(words)
    a("txt_img:\tdc.b\t'" + "','".join(TXT) + "'")
    a("iline:\tdc.b\t'%s'\n\tdc.b\t'%s'" % (I1, ' ' * 40))
    a('\t.even')

ST_BSS = '''litok:	ds.w	1
imgf:	ds.w	1
imgcur:	ds.w	1
'''
