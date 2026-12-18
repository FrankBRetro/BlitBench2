"""HSJAG: FXLAB's halftone sprite tests on the Atari Jaguar, to compare with the STE (FXLAB) and the A500 (HSAMI) -
the same precalculated frames (bullets, the swarm, big wasps, masked bees 16 x 16 and 64 x 64), run the same way:
the count rises a level at a time (past a list's end, whole lists of other frames of the loop too), each level timed
(the most vertical blanks of frames 3-5 at the level), the most sprites for 1-5 VBLs recorded; a test ends past 5.
Each set four ways:
  GPU     the GPU feeds the blitter: a sprite's registers from its precalculated tables, a blit a sprite
  68000   the 68000 feeds the blitter the same way
  CPU     the 68000 draws: compiled sprites (a routine per frame and byte parity: runs of pixels as move.l/w/b)
  OP      the Object Processor: an 8bpp object a sprite, the list rebuilt every frame by the GPU (banded: 16-line
          bands, two branch objects a band); its per-line limit is modelled (the emulators don't), past it the test ends
The screen: 320 x 240, 8 bits a pixel (CLUT): the STE's picture in rows 0-191, the status line in 192-199. Blitter and
CPU tests restore the picture with one blit a frame (192 rows from a clean copy), then draw. The blitter's ways, its
fastest: one colour - the 1-bit sprite expanded by the bit comparator (BCOMPEN, SRCENX: one source phrase a row, the
pattern register the colour, the destination read so the clear bits keep it); the comparator indexes the bits from
the destination phrase's start, so each row's bits are stored at the pixel offset (8 offsets, precalculated - as the
STE's halftone rows rotated by the offset); 64 wide: two blits (32 + offset fits a phrase). Masked: the 8-bit sprite,
colour 0 transparent (DCOMPEN against a zero pattern), the blitter realigning the source itself.
Results: on screen at the end, and at $2000 in RAM (5 words a test: the most sprites for 1-5 VBLs).
(C) 2026 Francis C Bullen - MIT licence"""
import os, sys, math
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
for p in (here, os.path.join(here, '..'), os.path.join(here, '..', '..', 'LINES', 'amiga'), os.path.join(here, '..', '..', 'amiga')): sys.path.insert(0, p)
import fx_hsprite as HS, fx_hsmask as HM
from font8 import FONT8

_Z = HS._Z
MAXR = int(os.environ.get('MAXR', 64))          # (repeats of a whole list: the count's ceiling)
SETTLE, JUDGE = 3, 5                             # (a level's frames: 1-2 settle, 3-5 judged)
SCR0, SCR1, BGPIC = 0x100000, 0x113000, 0x126000
LIST0, LIST1 = 0x140000, 0x160000
NB, CAP = 13, 600                                # OP: bands of 16 lines, objects a band
BANDSZ = 16 + CAP * 16
RESULTS, STATUS = 0x2000, 0x1ff0
GP = 0xF03000                                    # GPU RAM: parameters, band counts, tables, then the code
G_BCNT, G_TAB, G_CODE = 0xF03040, 0xF03080, 0xF03200
COL1, COLONE2 = 16, 28                           # (the one-colour sprites' CLUT entries: the bullets' set, the bees')

# ---------------------------------------------------------------- the sprites (as the STE's)
def bits_img(rows, W):
    return np.array([[(r >> (W - 1 - i)) & 1 for i in range(W)] for r in rows], np.uint8)
SPR = {
    'B': dict(W=8, H=8, img=[bits_img([v >> 8 for v in HS.STAR[f]], 8) * COL1 for f in range(4)], one=COL1),
    'S': dict(W=16, H=16, img=[bits_img(HS.WASP[f], 16) * COL1 for f in range(4)], one=COL1),
    'G': dict(W=32, H=32, img=[bits_img(HS.BIG[f], 32) * COL1 for f in range(4)], one=COL1),
    'M1': dict(W=16, H=16, img=[(HM.VAR[3]['m'][f] > 0).astype(np.uint8) * COLONE2 for f in range(4)], one=COLONE2),
    'MF': dict(W=16, H=16, img=[np.where(HM.VAR[2]['m'][f] > 0, 16 + HM.VAR[2]['m'][f].astype(int), 0).astype(np.uint8) for f in range(4)]),
    'N1': dict(W=64, H=64, img=[(np.array(HM.VAR64[0]['m']) > 0).astype(np.uint8) * COLONE2] * 4, one=COLONE2),
    'NF': dict(W=64, H=64, img=[np.where(np.array(HM.VAR64[3]['m']) > 0, 16 + np.array(HM.VAR64[3]['m']).astype(int), 0).astype(np.uint8)] * 4),
}
# the lists: (function, repeat, levels, stride, group)
LST = {'B': (HS.bullets, HS.PB, HS.LB, 23, 1), 'S': (HS.swarm, HS.PS, HS.LS, 11, 1), 'G': (HS.big, HS.PG, HS.LG, 11, 1),
       'M16': (HM.bees, HM.P, HM.L, 11, 2), 'M64': (HM.bees64, HM.P6, HM.L6, 23, 2)}
KINDS = [('B', 'B', 'BULLETS 8x8'), ('S', 'S', 'SWARM 16x16'), ('G', 'G', 'BIG 32x32'),
         ('MF', 'M16', 'MASKED 16x16'), ('NF', 'M64', 'MASKED 64x64')]
METH = [('g', 'GPU BLITTER'), ('b', '68000 BLITTER'), ('c', '68000 CPU'), ('o', 'OBJECT PROC')]
TESTS = [(s, l, m, nm + ' - ' + mn) for s, l, nm in KINDS for m, mn in METH]
NT = len(TESTS)

# ---------------------------------------------------------------- the Object Processor's per-line model
# OP clocks (26.59 MHz): a line 1702 (PAL; NTSC 1689). DRAM: page-mode transfers 2 ticks, a new row 5 more.
LINE = 1702
C_BR = 3                       # a branch object read (a phrase)
C_HDR = 3                      # a bitmap header not on the line: its first phrase read, on to its link
C_BG = 176                     # the picture: header (RAS + 2 phrases), 320 pixels at 2 a clock, written back
def c_act(W): return 12 + W // 2   # an active line of a sprite: RAS for its data, W pixels at 2 a clock, the header written back
def op_cost(items, W, H):
    """the worst line's OP clocks for a set of items (x, y): every band's first branch read; a band whose lines are on
    reads both and every header in it; the sprites on the line their pixels"""
    ys = np.array([y for _, y in items], int) if items else np.zeros(0, int)
    nl = 192 + H
    nb = np.bincount(ys >> 4, minlength=NB)[:NB] if len(ys) else np.zeros(NB, int)
    d = np.zeros(nl + 1, int)
    np.add.at(d, ys, 1); np.add.at(d, ys + H, -1)
    act = np.cumsum(d)[:nl]
    l = np.arange(nl)[:, None]; b = np.arange(NB)[None, :]
    before = l < 16 * b; after = l >= 16 * b + 16 + H
    band = np.where(before, C_BR, np.where(after, 2 * C_BR, 2 * C_BR + nb[None, :] * C_HDR))
    c = 2 * C_BR + C_BG + band.sum(1) + act * c_act(W)
    return int(c.max())
def walk_items(fn, P, L, stride, t, lv, cache):
    rr, ll = divmod(lv, L)
    out = []; tt = t
    for _ in range(rr):
        out += [(x, y) for x, y, f, lev in cache[tt % P]]; tt += stride
    out += [(x, y) for x, y, f, lev in cache[tt % P] if lev <= ll]
    return out
def op_limit(kind, lst):
    """the most levels at which no line of any frame of the loop goes past LINE clocks (the cost only grows with the
    level: a binary search)"""
    fn, P, L, stride, _ = LST[lst]; W, H = SPR[kind]['W'], SPR[kind]['H']
    cache = [fn(t) for t in range(P)]
    ok = lambda lv: max(op_cost(walk_items(fn, P, L, stride, t, lv, cache), W, H) for t in range(P)) <= LINE
    lo, hi = -1, MAXR * L
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(mid): lo = mid
        else: hi = mid
    return lo, cache

# ---------------------------------------------------------------- the data
def dc(kind, vals, per=16, lab=None):
    out = ['%s:' % lab] if lab else []
    for i in range(0, len(vals), per): out.append('\tdc.%s\t' % kind + ','.join('$%x' % (v & {'b': 0xff, 'w': 0xffff, 'l': 0xffffffff}[kind]) for v in vals[i:i + per]))
    return '\n'.join(out) + '\n'
def lists_data(lst):
    """a frame's list: the count at each level (words, cumulative), then its items as longs - anim << 28 | y << 16 | x
    - by level"""
    fn, P, L, stride, _ = LST[lst]
    out = ['\t.long', 'lt_%s:\tdc.l\t' % lst + ','.join('l_%s_%d' % (lst, t) for t in range(P))]
    for t in range(P):
        it = sorted(fn(t), key=lambda e: e[3])
        cnt = [sum(1 for e in it if e[3] <= k) for k in range(L)]
        out.append('l_%s_%d:' % (lst, t))
        out.append(dc('w', cnt).rstrip('\n'))
        out.append(dc('l', [(f << 28) | (y << 16) | x for x, y, f, lev in it], 8).rstrip('\n'))
    return '\n'.join(out) + '\n'

def one_bit_rows(img, off, x0, w):
    """a 1-bit row a phrase: pixel i of columns x0..x0+w-1 at bit off + i (the comparator counts from the phrase's
    first pixel, bit 0 the last byte's low bit)"""
    out = []
    for r in img:
        v = 0
        for i in range(w):
            if r[x0 + i]: v |= 1 << (off + i)
        out += [(v >> 32) & 0xffffffff, v & 0xffffffff]
    return out
def nphr(off, w): return (off + w + 7) >> 3
def sprite_data(kind):
    """the 8-bit frames (phrase aligned: the masked blits' source, the OP's data); the 1-bit frames by offset (the
    one-colour blits); the blit tables: 8 sources an animation frame (by offset), the split's 8 more, A1 and A2 steps"""
    s = SPR[kind]; W, H = s['W'], s['H']; out = ['\t.phrase']
    for f in range(4):
        out.append(dc('b', list(s['img'][f].reshape(-1)), 32, 'sp8_%s_%d' % (kind, f)))
    tab = []
    for f in range(4):
        for o in range(8): tab.append('sp8_%s_%d' % (kind, f))
    tab += ['0'] * 32
    a1 = [(1 << 16) | ((o - 8 * nphr(o, W)) & 0xffff) for o in range(8)]
    a2 = [(1 << 16) | ((-8 * nphr(o, W)) & 0xffff) for o in range(8)]
    out.append('\t.long\nbt_%s:\tdc.l\t' % kind + ','.join(tab[:32]))
    out.append('\tdc.l\t' + ','.join(tab[32:]))
    out.append(dc('l', a1 + a2, 8))
    return '\n'.join(out) + '\n'

WIDC = {8: 0x1800, 16: 0x2000, 32: 0x2800, 64: 0x3000}
A1F = 0x4200 | 0x18                               # PITCH1 | PIXEL8 | WID320 | XADDPHR
CMD_ONE = 0x4 | 0x8 | 0x200 | 0x400 | 0x10000 | 0x4000000          # SRCENX DSTEN UPDA1 UPDA2 PATDSEL BCOMPEN
CMD_MSK = 0x1 | 0x8 | 0x200 | 0x400 | 0x8000000 | 0x1800000        # SRCEN DSTEN UPDA1 UPDA2 DCOMPEN LFU_S

# ---------------------------------------------------------------- the CPU's compiled sprites
def compiled(kind):
    """a routine per animation frame and byte parity: a1 the sprite's top-left byte, d6 the colour in every byte (one
    colour); runs of opaque pixels as move.l / move.w / move.b where the address allows (even for words and longs)"""
    s = SPR[kind]; W, H = s['W'], s['H']; out = []; one = 'one' in s
    nfr = 1 if kind in ('N1', 'NF') else 4
    for f in range(4):
        img = s['img'][min(f, nfr - 1)]
        for p in range(2):
            lab = 'cs_%s_%d_%d' % (kind, f, p)
            if f >= nfr: continue
            out.append(lab + ':')
            for y in range(H):
                x = 0
                while x < W:
                    if not img[y, x]: x += 1; continue
                    e = x
                    while e < W and img[y, e]: e += 1
                    while x < e:
                        o = y * 320 + x; even = (p + x) % 2 == 0; n = e - x
                        if even and n >= 4: sz, k = 'l', 4
                        elif even and n >= 2: sz, k = 'w', 2
                        else: sz, k = 'b', 1
                        if one: src = 'd6'
                        else:
                            v = 0
                            for i in range(k): v = (v << 8) | int(img[y, x + i])
                            src = '#$%x' % v
                        out.append('\tmove.%s\t%s,%s' % (sz, src, ('%d(a1)' % o) if o else '(a1)'))
                        x += k
            out.append('\trts')
    tab = []
    for f in range(4):
        for p in range(2): tab.append('cs_%s_%d_%d' % (kind, min(f, nfr - 1), p))
    out.append('\t.long\nct_%s:\tdc.l\t' % kind + ','.join(tab))
    return '\n'.join(out) + '\n'

# ---------------------------------------------------------------- the pictures, palettes, labels
def rgb16(r, g, b):
    return ((int(r) >> 3) << 11) | ((int(b) >> 3) << 6) | (int(g) >> 2)
def pal_data():
    g1 = [rgb16(*c) for c in _Z['pal']] + [0] * 8
    g2 = [rgb16(*c) for c in _Z['palF']]
    spr = [rgb16(255, 230, 60)] + [rgb16(*c) for c in _Z['palF'][1:]]      # 16: the bullets' yellow; 17-31: the bees' colours
    return dc('w', g1, 16, 'clut1') + dc('w', g2, 16, 'clut2') + dc('w', spr, 16, 'clutsp')
def text_row(s, fg=255, bg=254):
    """a 320 x 8 strip of text (8 x 8 font)"""
    a = np.full((8, 320), bg, np.uint8)
    for i, ch in enumerate(s[:40]):
        g = FONT8[max(0, ord(ch) - 32)] if 32 <= ord(ch) < 127 else FONT8[0]
        for y in range(8):
            for xx in range(8):
                if (g[y] >> (7 - xx)) & 1: a[y, 8 * i + xx] = fg
    return a
def labels_data():
    out = ['\t.phrase']
    for i, (_, _, _, nm) in enumerate(TESTS):
        out.append(dc('l', list(text_row(nm).view('>u4').reshape(-1)), 16, 'lab%d' % i))
    return '\n'.join(out) + '\n'
def font_data():
    return dc('b', [b for g in FONT8 for b in g], 16, 'font')

# ---------------------------------------------------------------- the GPU's code (blit feeder, OP list builder)
GPU = r'''
	.gpu
	.org	$%(G_CODE)x
;;; ---- g_blit: a blit a sprite - P0 items, P1 count, P2 split (two halves), P5 B_CMD, P6 B_COUNT; the tables at
;;;      G_TAB: 32 sources (frame * 8 + offset), 32 for the split's right half, 8 A1 steps, 8 A2 steps (by offset)
g_blit:
	movei	#$%(GP)x,r14
	load	(r14),r20
	load	(r14+1),r21
	load	(r14+2),r22
	load	(r14+5),r25
	load	(r14+6),r26
	movei	#$%(G_TAB)x,r15
	movei	#$%(G_TAB)x+256,r14
	movei	#$0fffffff,r27
	movei	#B_CMD,r28
	movei	#A1_PIXEL,r10
	movei	#A1_STEP,r11
	movei	#A2_BASE,r12
	movei	#A2_PIXEL,r13
	movei	#A2_STEP,r16
	movei	#B_COUNT,r17
	movei	#g_loop,r18
	movei	#g_next,r19
	movei	#g_stop,r9
	moveq	#7,r24
	moveq	#0,r29
	cmpq	#0,r21
	jump	eq,(r9)
	nop
g_loop:	load	(r20),r1
	addq	#4,r20
	move	r1,r2
	shrq	#28,r2				; the frame
	move	r1,r3
	and	r24,r3				; the offset
	shlq	#3,r2
	add	r3,r2
	shlq	#2,r2
	shlq	#2,r3
	load	(r15+r2),r4			; the source
	load	(r14+r3),r5			; A1 step
	addq	#32,r3
	load	(r14+r3),r6			; A2 step
	and	r27,r1				; y << 16 | x
g_w:	load	(r28),r0
	btst	#0,r0
	jr	eq,g_w
	nop
	store	r1,(r10)
	store	r5,(r11)
	store	r4,(r12)
	store	r29,(r13)
	store	r6,(r16)
	store	r26,(r17)
	store	r25,(r28)
	cmpq	#0,r22
	jump	eq,(r19)
	nop
	movei	#128,r7				; the right half: x + 32, its sources
	addq	#32,r1
	add	r7,r2
	load	(r15+r2),r4
g_w2:	load	(r28),r0
	btst	#0,r0
	jr	eq,g_w2
	nop
	store	r1,(r10)
	store	r5,(r11)
	store	r4,(r12)
	store	r29,(r13)
	store	r6,(r16)
	store	r26,(r17)
	store	r25,(r28)
g_next:	subq	#1,r21
	jump	ne,(r18)
	nop
g_stop:	movei	#G_CTRL,r0
	moveq	#0,r1
	store	r1,(r0)
	nop
	nop

;;; ---- g_opadd: the items into the list's bands - P0 items, P1 count, P3 the band area, P4 height, P5 the top
;;;      half-line, P6 x offset, P7 phrase 2 high, P8 phrase 2 low (without XPOS), P9 the frames' data (4 longs)
g_opadd:
	movei	#$%(GP)x,r14
	load	(r14),r20
	load	(r14+1),r21
	load	(r14+3),r22
	load	(r14+4),r23
	load	(r14+5),r24
	load	(r14+6),r25
	load	(r14+7),r26
	load	(r14+8),r27
	movei	#$%(GP)x+36,r28			; the frames' data
	movei	#$%(G_BCNT)x,r14
	movei	#%(BANDSZ)d,r29
	movei	#%(CAP)d,r30
	movei	#g_oloop,r18
	movei	#g_onext,r19
	movei	#g_stop,r9
	movei	#$3ff,r17
	movei	#$ff,r16
	shlq	#14,r23				; HEIGHT << 14
	cmpq	#0,r21
	jump	eq,(r9)
	nop
g_oloop:	load	(r20),r1
	addq	#4,r20
	move	r1,r2
	shrq	#16,r2
	and	r16,r2				; y
	move	r2,r3
	shrq	#4,r3				; the band
	move	r3,r4
	shlq	#2,r4
	load	(r14+r4),r5			; its count
	cmp	r30,r5				; (full: left out)
	jump	pl,(r19)
	nop
	move	r5,r6
	addq	#1,r6
	store	r6,(r14+r4)
	mult	r29,r3				; band * BANDSZ
	shlq	#4,r5
	add	r22,r3
	add	r5,r3
	addq	#16,r3				; the object's address
	move	r3,r7
	addq	#16,r7				; LINK: the next slot
	move	r1,r8
	shrq	#28,r8
	shlq	#2,r8
	add	r28,r8
	load	(r8),r8				; DATA (the frame's)
	shlq	#8,r8
	move	r7,r10
	shrq	#11,r10
	or	r10,r8				; phrase 1, high: DATA << 11 | LINK >> 8
	move	r7,r10
	shrq	#3,r10
	and	r16,r10
	shlq	#24,r10
	shlq	#1,r2
	add	r24,r2				; YPOS: top + 2y
	shlq	#3,r2
	or	r2,r10
	or	r23,r10				; phrase 1, low: LINK << 24 | HEIGHT << 14 | YPOS << 3
	move	r1,r11
	and	r17,r11
	add	r25,r11
	or	r27,r11				; phrase 2, low: ... | XPOS
	store	r8,(r3)
	addq	#4,r3
	store	r10,(r3)
	addq	#4,r3
	store	r26,(r3)
	addq	#4,r3
	store	r11,(r3)
g_onext:	subq	#1,r21
	jump	ne,(r18)
	nop
	movei	#g_stop,r9
	jump	(r9)
	nop

;;; ---- g_opfin: each band's two branches (past its lines, or empty: on to the next band), its last object linked on;
;;;      the counts cleared - P3 the band area, P4 height, P5 the top half-line
g_opfin:
	movei	#$%(GP)x,r14
	load	(r14+3),r22
	load	(r14+4),r23
	load	(r14+5),r24
	movei	#$%(G_BCNT)x,r14
	movei	#%(BANDSZ)d,r29
	movei	#$ff,r16
	movei	#g_fl,r18
	movei	#g_fe,r19
	movei	#g_fn,r9
	moveq	#0,r20				; the band
	moveq	#0,r21				; its count's offset
	move	r22,r1				; its head
g_fl:	move	r1,r2
	add	r29,r2				; the next head (the last band's: the stop)
	move	r2,r3
	shrq	#11,r3				; LINK >> 8: the branches' high longs
	move	r2,r4
	shrq	#3,r4
	and	r16,r4
	shlq	#24,r4				; LINK << 24
	load	(r14+r21),r5			; the count
	cmpq	#0,r5
	jump	eq,(r19)
	nop
	move	r20,r6				; ys = top + 32b, ye = ys + 32 + 2h
	shlq	#5,r6
	add	r24,r6
	move	r6,r7
	addq	#32,r7
	add	r23,r7
	add	r23,r7
	shlq	#3,r6
	shlq	#3,r7
	movei	#$4003,r8			; branch 1: VC < ys (CC 1)
	or	r4,r8
	or	r6,r8
	store	r3,(r1)
	move	r1,r10
	addq	#4,r10
	store	r8,(r10)
	movei	#$8003,r8			; branch 2: VC > ye (CC 2)
	or	r4,r8
	or	r7,r8
	addq	#4,r10
	store	r3,(r10)
	addq	#4,r10
	store	r8,(r10)
	move	r5,r6				; the last object: head + 16 * count
	shlq	#4,r6
	add	r1,r6
	load	(r6),r7				; LINK on: high 11 bits, low top byte
	movei	#$fffff800,r8
	and	r8,r7
	or	r3,r7
	store	r7,(r6)
	addq	#4,r6
	load	(r6),r7
	movei	#$00ffffff,r8
	and	r8,r7
	or	r4,r7
	store	r7,(r6)
	moveq	#0,r5
	store	r5,(r14+r21)
	jump	(r9)
	nop
g_fe:	movei	#$8003,r8			; empty: VC > 0 - on to the next (CC 2)
	or	r4,r8
	store	r3,(r1)
	move	r1,r10
	addq	#4,r10
	store	r8,(r10)
g_fn:	move	r2,r1
	addq	#1,r20
	addq	#4,r21
	cmpq	#%(NB)d,r20
	jump	ne,(r18)
	nop
	movei	#g_stop,r9
	jump	(r9)
	nop
g_end:
	.68000
'''

# ---------------------------------------------------------------- the 68000's code
MAIN = r''';;; HSJAG (Atari Jaguar): FXLAB's halftone sprite tests, the Jaguar's ways. (C) 2026 Francis C Bullen - MIT licence
	.include "jag.inc"
	.68000
	.org	$4000
SCR0	equ	$%(SCR0)x
SCR1	equ	$%(SCR1)x
BGPIC	equ	$%(BGPIC)x
LIST0	equ	$%(LIST0)x
LIST1	equ	$%(LIST1)x
GP	equ	$%(GP)x
GTAB	equ	$%(G_TAB)x
GBCNT	equ	$%(G_BCNT)x
RESULTS	equ	$%(RESULTS)x
STATUS	equ	$%(STATUS)x
BLT	equ	$f02200
start:	move.w	#$2700,sr
	lea	$3ff0,sp
	clr.l	$3ff8				; the OP: a stop object until the lists are made
	move.l	#STOPOBJ,$3ffc
	move.l	#$3ff8<<16,OLP
	move.l	#$70007,G_END
	move.l	#$70007,D_END
	move.w	#$ffff,VI
	moveq	#0,d0
	move.l	d0,G_CTRL
	lea	RESULTS,a0			; the results cleared
	move.w	#%(NT)d*5-1,d1
.xr:	move.w	d0,(a0)+
	dbra	d1,.xr
	move.w	d0,STATUS
	move.w	d0,STATUS+2
	lea	bss_start,a0
	lea	bss_end,a1
.xb:	move.l	d0,(a0)+
	cmp.l	a1,a0
	blo.s	.xb
	lea	gpu_code,a0			; the GPU's code into its RAM
	lea	g_blit,a1
	move.w	#(g_end-g_blit)/4,d1
.xg:	move.l	(a0)+,(a1)+
	dbra	d1,.xg
	bsr	vinit
	lea	CLUT+(16*2),a0			; the sprites' colours: 16-31 (rmac: left to right - brackets)
	lea	clutsp,a1
	moveq	#15,d1
.xc:	move.w	(a1)+,(a0)+
	dbra	d1,.xc
	move.w	#$ffff,CLUT+(255*2)		; 255 white, 254 black (the status line)
	move.w	#0,CLUT+(254*2)
	bsr	statics
	move.l	#vbl,LEVEL0
	move.w	vde,d0
	or.w	#1,d0
	move.w	d0,VI
	move.w	#C_VIDENA,INT1
	move.w	#$2000,sr
	move.w	#$6c7,VMODE
	move.w	#-1,cur
	move.w	#%(FIRST)d,ti
	clr.w	buf
;;; ---- the runner: each frame timed, the level judged, drawn, the count shown, flipped
frame:	move.w	ti,d0
	move.w	d0,STATUS+2
	cmp.w	cur,d0
	beq.s	.xgo
	move.w	d0,cur				; a new test: its set-up
	bsr	setup
	clr.w	lv
	clr.w	fa
	clr.w	mx
	clr.w	lm
	move.l	ticks,ck
	bra	.xdraw
.xgo:	move.l	ticks,d0			; the vertical blanks since the last frame began
	move.l	d0,d1
	sub.l	ck,d0
	move.l	d1,ck
	move.w	d0,lm
	addq.w	#1,fa
	cmp.w	#%(SETTLE)d,fa
	blo	.xdraw
	cmp.w	mx,d0
	bls.s	.xm1
	move.w	d0,mx
.xm1:	cmp.w	#%(JUDGE)d,fa
	blo	.xdraw
	move.w	mx,d0
	cmp.w	#5,d0
	bhi	.xend
	move.w	ti,d1				; the count for mx VBLs, and every slower allowance
	mulu	#10,d1
	lea	RESULTS,a0
	add.w	d1,a0
	move.w	d0,d1
	subq.w	#1,d1
	add.w	d1,d1
	add.w	d1,a0
	moveq	#5,d2
	sub.w	d0,d2
.xm2:	move.w	cl,(a0)+
	dbra	d2,.xm2
	clr.w	fa
	clr.w	mx
	add.w	#%(LVSTEP)d,lv
	move.w	lv,d0
	cmp.w	oplim,d0			; (the OP: past its modelled line limit)
	bhi.s	.xend
	moveq	#0,d0
	move.w	lv,d0
	move.l	tr,a4
	divu	10(a4),d0
	cmp.w	#%(MAXR)d,d0
	blo.s	.xdraw
.xend:	addq.w	#1,ti				; the next test
	cmp.w	#%(LAST)d,ti
	blo	frame
	bra	results
.xdraw:	bsr	draw
	add.w	#%(TSTEP)d,t			; (the next frame of the loop)
	move.w	cl,d0
	bsr	digits
	st	fliprq				; shown from the next vertical blank
.xw:	tst.b	fliprq
	bne.s	.xw
	eor.w	#1,buf
	bra	frame

;;; ---- a frame: OP - the GPU builds the other list; the rest - the picture restored (one blit), then each list drawn
draw:	move.l	tr,a4
	clr.w	cl
	cmp.b	#'o',1(a4)
	beq	draw_op
	lea	SCR0,a3
	tst.w	buf
	beq.s	.x0
	lea	SCR1,a3
.x0:	move.l	a3,back
	lea	BLT,a6
.xw0:	btst	#0,$3b(a6)
	beq.s	.xw0
	move.l	a3,(a6)				; A1_BASE: the back screen
	move.l	#$%(A1F)x,4(a6)			; A1_FLAGS
	move.l	#0,$0c(a6)			; A1_PIXEL
	move.l	#BGPIC,$24(a6)			; A2_BASE: the clean picture
	move.l	#$%(A1F)x,$28(a6)		; A2_FLAGS
	move.l	#0,$30(a6)			; A2_PIXEL
	move.l	#$0001f000,$3c(a6)		; B_COUNT: one row of 61440 pixels (192 rows)
	move.l	#$01800001,$38(a6)		; B_CMD: SRCEN, LFU_S
.xw1:	btst	#0,$3b(a6)
	beq.s	.xw1
	move.l	a3,(a6)				; the sprites' constants
	move.l	#$%(A1F)x,4(a6)
	move.l	14(a4),$28(a6)			; A2_FLAGS
	move.l	18(a4),$68(a6)			; B_PATD
	move.l	18(a4),$6c(a6)
	cmp.b	#'g',1(a4)
	bne.s	.x1
	move.l	22(a4),GP+20			; the GPU's: B_CMD, B_COUNT, split
	move.l	26(a4),GP+24
	moveq	#0,d0
	move.b	30(a4),d0
	move.l	d0,GP+8
	lea	act_g,a1
	bra	walk
.x1:	cmp.b	#'b',1(a4)
	bne.s	.x2
	lea	act_b,a1
	bra	walk
.x2:	lea	act_c,a1
	bra	walk
draw_op:
	move.l	#LIST0+32,d0
	tst.w	buf
	beq.s	.x0
	move.l	#LIST1+32,d0
.x0:	move.l	d0,GP+12
	lea	act_o,a1
	bsr	walk
	move.l	#g_opfin,G_PC			; the bands linked
	move.l	#1,G_CTRL
.xw:	btst	#0,G_CTRL+3
	bne.s	.xw
	rts

;;; ---- the walk: lv's whole lists (frames t, t + stride, ...), then the last one to its level; a1 the action (a0
;;;      the items, d7 their count)
walk:	move.l	a1,act
	move.l	tr,a4
	moveq	#0,d0
	move.w	lv,d0
	divu	10(a4),d0
	move.w	d0,rr
	swap	d0
	move.w	d0,ll
	move.w	t,tt
.xr:	tst.w	rr
	beq.s	.xl
	move.l	tr,a4
	move.w	10(a4),d4
	subq.w	#1,d4
	bsr.s	.xone
	move.l	tr,a4
	move.w	12(a4),d0
	add.w	d0,tt
	subq.w	#1,rr
	bra.s	.xr
.xl:	move.w	ll,d4
.xone:	move.l	tr,a4
	move.w	tt,d0
	and.w	8(a4),d0
	lsl.w	#2,d0
	move.l	2(a4),a0
	move.l	0(a0,d0.w),a0			; the frame's list
	add.w	d4,d4
	moveq	#0,d7
	move.w	0(a0,d4.w),d7			; the count at the level
	move.l	tr,a4
	move.w	10(a4),d0
	add.w	d0,d0
	add.w	d0,a0				; the items
	add.w	d7,cl
	tst.w	d7
	beq.s	.xz
	move.l	act,a1
	jmp	(a1)
.xz:	rts

;;; the GPU feeds the blitter
act_g:	move.l	a0,GP
	move.l	d7,GP+4
	move.l	#g_blit,G_PC
	move.l	#1,G_CTRL
.xw:	btst	#0,G_CTRL+3
	bne.s	.xw
	rts
;;; the OP: the GPU adds the items' objects
act_o:	move.l	a0,GP
	move.l	d7,GP+4
	move.l	#g_opadd,G_PC
	move.l	#1,G_CTRL
.xw:	btst	#0,G_CTRL+3
	bne.s	.xw
	rts
;;; the 68000 feeds the blitter: a sprite's registers from the tables (bt_: sources, A1 / A2 steps by offset)
act_b:	move.l	tr,a4
	move.l	32(a4),a5			; the tables
	move.l	22(a4),d6			; B_CMD
	move.l	26(a4),d5			; B_COUNT
	move.b	30(a4),d4			; split
	lea	BLT,a6
	lea	256(a5),a3			; (the steps)
	lea	128(a5),a1			; (the split's sources)
	move.l	#$0fffffff,d2
.xl:	move.l	(a0)+,d0
	move.l	d0,d1
	rol.l	#4,d1
	and.w	#3,d1				; the frame
	lsl.w	#3,d1
	moveq	#7,d3
	and.w	d0,d3				; the offset
	add.w	d3,d1
	lsl.w	#2,d1
	lsl.w	#2,d3
	and.l	d2,d0				; y << 16 | x
	move.l	0(a5,d1.w),a2			; the source
.xw:	btst	#0,$3b(a6)
	beq.s	.xw
	move.l	d0,$0c(a6)			; A1_PIXEL
	move.l	0(a3,d3.w),$10(a6)		; A1_STEP
	move.l	a2,$24(a6)			; A2_BASE
	move.l	#0,$30(a6)			; A2_PIXEL
	move.l	32(a3,d3.w),$34(a6)		; A2_STEP
	move.l	d5,$3c(a6)			; B_COUNT
	move.l	d6,$38(a6)			; B_CMD: go
	tst.b	d4
	beq.s	.xn
	add.w	#32,d0				; the right half
	move.l	0(a1,d1.w),a2
.xw2:	btst	#0,$3b(a6)
	beq.s	.xw2
	move.l	d0,$0c(a6)
	move.l	0(a3,d3.w),$10(a6)
	move.l	a2,$24(a6)
	move.l	#0,$30(a6)
	move.l	32(a3,d3.w),$34(a6)
	move.l	d5,$3c(a6)
	move.l	d6,$38(a6)
.xn:	subq.l	#1,d7
	bne	.xl
	rts
;;; the 68000 draws: a compiled routine a frame and byte parity
act_c:	move.l	tr,a4
	move.l	36(a4),a5			; the routines
	move.l	back,a4
	lea	ytab,a3
	move.l	colw,d6				; (the colour in every byte)
.xl:	move.l	(a0)+,d0
	move.w	d0,d1				; x
	swap	d0
	moveq	#0,d2
	move.b	d0,d2				; y
	add.w	d2,d2
	add.w	d2,d2
	move.l	0(a3,d2.w),a1
	add.l	a4,a1
	add.w	d1,a1
	lsr.w	#8,d0
	lsr.w	#4,d0
	and.w	#3,d0				; the frame
	add.w	d0,d0
	and.w	#1,d1				; the parity
	add.w	d1,d0
	lsl.w	#2,d0
	move.l	0(a5,d0.w),a2
	jsr	(a2)
	subq.l	#1,d7
	bne.s	.xl
	rts

;;; ---- a test's set-up: the picture and palette, the label, the blit tables into GPU RAM, the lists' heads
setup:	sf	lok				; (the lists: not shown while remade)
	move.w	ti,d0
	mulu	#%(TRSZ)d,d0
	lea	trec,a4
	add.l	d0,a4
	move.l	a4,tr
	move.w	40(a4),oplim
	move.l	42(a4),colw
	clr.w	t
	move.l	44+2(a4),a0			; the picture (192 rows) into BGPIC
	lea	BGPIC,a1
	move.w	#192*320/4-1,d1
.xp:	move.l	(a0)+,(a1)+
	dbra	d1,.xp
	move.l	50(a4),a0			; its palette: 0-15
	lea	CLUT,a1
	moveq	#15,d1
.xq:	move.w	(a0)+,(a1)+
	dbra	d1,.xq
	lea	SCR0,a1				; the screens: the picture, the label (rows 192-199), black below
	bsr	.xs
	lea	SCR1,a1
	bsr	.xs
	lea	BGPIC,a1
	bsr	.xs
	move.l	32(a4),a0			; the blit tables into GPU RAM
	lea	GTAB,a1
	moveq	#80-1,d1
.xt:	move.l	(a0)+,(a1)+
	dbra	d1,.xt
	move.l	54(a4),a0			; (the OP: the frames' data, its constants)
	lea	GP+36,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.w	58(a4),GP+18			; height
	move.l	60(a4),GP+28			; phrase 2 high
	move.l	64(a4),GP+32			; phrase 2 low
	moveq	#0,d0
	move.w	ytop,d0
	move.l	d0,GP+20
	move.w	xoff,d0
	move.l	d0,GP+24
	clr.w	GP+16
	lea	GBCNT,a0			; the band counts cleared
	moveq	#15,d1
.xc:	clr.l	(a0)+
	dbra	d1,.xc
	cmp.b	#'o',1(a4)
	beq	setup_op
	move.l	#LIST0,d0			; the blit tests: list 0 shows SCR0, list 1 SCR1 (each: 2 branches, the
	move.l	#SCR0,d1			; picture, stop)
	lea	tpl0,a0
	bsr	mklist
	move.l	#LIST1,d0
	move.l	#SCR1,d1
	lea	tpl1,a0
	bsr	mklist
	clr.w	shown
	st	lok
	rts
.xs:	lea	BGPIC,a0			; a1: a screen (BGPIC itself: the label only)
	cmp.l	a0,a1
	beq.s	.xs1
	move.w	#192*320/4-1,d1
.xs0:	move.l	(a0)+,(a1)+
	dbra	d1,.xs0
	bra.s	.xs2
.xs1:	add.l	#192*320,a1
.xs2:	move.l	68(a4),a0
	move.w	#8*320/4-1,d1
.xs3:	move.l	(a0)+,(a1)+
	dbra	d1,.xs3
	move.w	#40*320/4-1,d1
.xs4:	move.l	#$fefefefe,(a1)+
	dbra	d1,.xs4
	rts
setup_op:
	move.l	#LIST0,d0			; the OP tests: both lists show BGPIC, the bands after it
	move.l	#BGPIC,d1
	lea	tpl0,a0
	bsr	mklist_op
	move.l	#LIST1,d0
	move.l	#BGPIC,d1
	lea	tpl1,a0
	bsr	mklist_op
	move.l	#LIST0+32,GP+12			; an empty list in each (their bands linked)
	move.l	#g_opfin,G_PC
	move.l	#1,G_CTRL
.xw:	btst	#0,G_CTRL+3
	bne.s	.xw
	move.l	#LIST1+32,GP+12
	move.l	#g_opfin,G_PC
	move.l	#1,G_CTRL
.xw1:	btst	#0,G_CTRL+3
	bne.s	.xw1
	clr.w	shown
	st	lok
	rts

;;; ---- a list: d0 its address, d1 the picture's data, a0 its picture template (16 bytes, put back each VBL);
;;;      blit tests: branch, branch, the picture, stop
mklist:	move.l	d0,a1
	move.l	d0,d2
	add.l	#32,d2				; the stop
	bsr	lhead
	clr.l	(a1)+
	move.l	#STOPOBJ,(a1)+
	rts
mklist_op:
	move.l	d0,a1
	move.l	d0,d2
	add.l	#32+(%(NB)d*%(BANDSZ)d),d2	; the stop, after the bands
	move.l	d2,a2
	clr.l	(a2)+
	move.l	#STOPOBJ,(a2)
	move.l	d0,d3				; the picture links on to band 0
	add.l	#32,d3
	bra.s	lhead2
lhead:	move.l	d2,d3				; d2 the stop, d3 the picture's next
lhead2:	movem.l	d0-d1,-(sp)
	move.l	d2,d4				; the branches: to the stop
	lsr.l	#3,d4
	move.l	d4,d5
	lsr.l	#8,d5				; high long: LINK >> 8
	swap	d4
	clr.w	d4
	lsl.l	#8,d4				; low long: LINK << 24
	move.l	d4,d6
	or.l	#BRANCHOBJ|(1<<14),d6		; (CC 1: VC < YPOS)
	move.w	vdb,d7
	lsl.w	#3,d7
	or.w	d7,d6
	move.l	d5,(a1)+
	move.l	d6,(a1)+
	move.l	d4,d6
	or.l	#BRANCHOBJ|(2<<14),d6		; (CC 2: VC > YPOS)
	move.w	vde,d7
	lsl.w	#3,d7
	or.w	d7,d6
	move.l	d5,(a1)+
	move.l	d6,(a1)+
	move.l	d3,d4				; the picture: LINK d3, DATA d1, 240 rows, at ytop
	lsr.l	#3,d4
	move.l	d4,d5
	lsr.l	#8,d5
	swap	d4
	clr.w	d4
	lsl.l	#8,d4
	lsl.l	#8,d1
	or.l	d1,d5				; DATA << 11 (phrase address): the byte address << 8
	or.l	#240<<14,d4
	move.w	ytop,d7
	lsl.w	#3,d7
	or.w	d7,d4
	move.l	d5,(a0)
	move.l	d4,4(a0)
	moveq	#40>>4,d5
	move.l	#O_DEPTH8|O_NOGAP|(40<<18)|(40<<28),d4
	or.w	xoff,d4
	move.l	d5,8(a0)
	move.l	d4,12(a0)
	move.l	(a0),(a1)+
	move.l	4(a0),(a1)+
	move.l	8(a0),(a1)+
	move.l	12(a0),(a1)+
	movem.l	(sp)+,d0-d1
	rts

;;; ---- the vertical blank: a flip asked for - the other list; the shown list's picture header put back
vbl:	movem.l	d0/a0-a1,-(sp)
	tst.b	lok				; (no lists yet, or being remade: the stop object)
	bne.s	.xok
	move.l	#$3ff8<<16,OLP
	clr.b	fliprq
	bra.s	.xt
.xok:	tst.b	fliprq
	beq.s	.x0
	move.w	buf,d0
	move.w	d0,shown
	clr.b	fliprq
.x0:	lea	tpl0,a0
	move.l	#LIST0,d0
	tst.w	shown
	beq.s	.x1
	lea	tpl1,a0
	move.l	#LIST1,d0
.x1:	move.l	d0,a1
	swap	d0
	move.l	d0,OLP
	lea	16(a1),a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
.xt:	addq.l	#1,ticks
	move.w	#$101,INT1
	move.w	#0,INT2
	movem.l	(sp)+,d0/a0-a1
	rte

;;; ---- the status line: the count (5 digits) at column 33, the last frame's VBLs at 39
digits:	move.l	tr,a4
	move.l	back,a2
	cmp.b	#'o',1(a4)
	bne.s	.x0
	lea	BGPIC,a2
.x0:	add.l	#192*320,a2
	ext.l	d0
	moveq	#33,d1
	move.l	#10000,d2
	bsr.s	.xd
	move.l	#1000,d2
	bsr.s	.xd
	moveq	#100,d2
	bsr.s	.xd
	moveq	#10,d2
	bsr.s	.xd
	moveq	#1,d2
	bsr.s	.xd
	moveq	#0,d0
	move.w	lm,d0
	cmp.w	#9,d0
	bls.s	.x1
	moveq	#9,d0
.x1:	moveq	#39,d1
	moveq	#1,d2
.xd:	divu	d2,d0				; d0 / d2: the digit at column d1
	move.w	d0,d3
	add.w	#'0'-32,d3
	bsr	glyph
	clr.w	d0
	swap	d0
	addq.w	#1,d1
	rts
;;; glyph d3 (font index) at column d1 of the 8-row strip at a2
glyph:	movem.l	d0-d4/a0-a1,-(sp)
	lea	font,a0
	lsl.w	#3,d3
	add.w	d3,a0
	move.l	a2,a1
	lsl.w	#3,d1
	add.w	d1,a1
	moveq	#7,d2
.xr:	move.b	(a0)+,d0
	moveq	#7,d4
.xc:	add.b	d0,d0
	scs	d3
	or.b	#$fe,d3				; 255 set, 254 clear
	move.b	d3,(a1)+
	dbra	d4,.xc
	lea	320-8(a1),a1
	dbra	d2,.xr
	movem.l	(sp)+,d0-d4/a0-a1
	rts

;;; ---- the results: each test's line - its name (cut to 26), the most for 1-5 VBLs
results:
	move.w	#$d0e0,STATUS
	sf	lok
	move.l	#BGPIC,d1			; a plain screen: BGPIC cleared, shown by the blit-test lists
	lea	BGPIC,a0
	move.w	#240*320/4-1,d0
.xc:	move.l	#$fefefefe,(a0)+
	dbra	d0,.xc
	move.l	#LIST0,d0
	lea	tpl0,a0
	bsr	mklist
	move.l	#LIST1,d0
	move.l	#BGPIC,d1
	lea	tpl1,a0
	bsr	mklist
	st	lok
	lea	BGPIC,a2
	lea	restit,a3
	bsr	text
	moveq	#0,d5				; the test
.xt:	move.w	d5,d0
	addq.w	#1,d0
	mulu	#8*320,d0
	lea	BGPIC,a2
	add.l	d0,a2
	move.w	d5,d0
	mulu	#%(TRSZ)d,d0
	lea	trec,a4
	add.l	d0,a4
	lea	72(a4),a3			; its short name
	bsr	text
	move.w	d5,d0
	mulu	#10,d0
	lea	RESULTS,a5
	add.w	d0,a5
	moveq	#15,d1				; 5 counts, 4 digits each and a space
	moveq	#4,d6
.xn:	moveq	#0,d0
	move.w	(a5)+,d0
	cmp.l	#9999,d0
	bls.s	.xn1
	move.l	#9999,d0			; (more: the screen says 9999; RAM has it)
.xn1:	move.l	#1000,d2
	bsr	.xd
	moveq	#100,d2
	bsr	.xd
	moveq	#10,d2
	bsr	.xd
	moveq	#1,d2
	bsr	.xd
	addq.w	#1,d1
	dbra	d6,.xn
	addq.w	#1,d5
	cmp.w	#%(NT)d,d5
	blo	.xt
.xh:	bra.s	.xh
.xd:	divu	d2,d0
	move.w	d0,d3
	add.w	#'0'-32,d3
	bsr	glyph
	clr.w	d0
	swap	d0
	addq.w	#1,d1
	rts
;;; a zero-ended string at a3 into the strip at a2
text:	moveq	#0,d1
.xl:	moveq	#0,d3
	move.b	(a3)+,d3
	beq.s	.xe
	sub.w	#32,d3
	bsr	glyph
	addq.w	#1,d1
	bra.s	.xl
.xe:	rts

;;; ---- video: PAL / NTSC from CONFIG, the window as the SDK's start-up; the 320 x 240 picture centred
vinit:	move.w	CONFIG,d0
	and.w	#VIDTYPE,d0
	beq.s	.pal
	move.w	#NTSC_HMID,d2
	move.w	#NTSC_WIDTH,d0
	move.w	#NTSC_VMID,d6
	move.w	#NTSC_HEIGHT,d4
	bra.s	.c
.pal:	move.w	#PAL_HMID,d2
	move.w	#PAL_WIDTH,d0
	move.w	#PAL_VMID,d6
	move.w	#PAL_HEIGHT,d4
.c:	move.w	d0,d1
	asr.w	#1,d1
	sub.w	d1,d2
	addq.w	#4,d2
	subq.w	#1,d1
	or.w	#$400,d1
	move.w	d1,HDE
	move.w	d2,HDB1
	move.w	d2,HDB2
	move.w	d6,d5
	sub.w	d4,d5
	move.w	d5,vdb
	move.w	d5,VDB
	move.w	d6,d7
	add.w	d4,d7
	move.w	d7,vde
	move.w	#$ffff,VDE
	sub.w	#240,d6
	and.w	#$fffe,d6
	move.w	d6,ytop				; the picture's top half-line
	lsr.w	#2,d0
	sub.w	#320,d0
	lsr.w	#1,d0
	move.w	d0,xoff
	move.l	#0,BORD1
	move.w	#0,BG
	rts
;;; the y table (y * 320, longs)
statics:
	lea	ytab,a0
	moveq	#0,d0
	move.w	#255,d1
.xy:	move.l	d0,(a0)+
	add.l	#320,d0
	dbra	d1,.xy
	rts
'''

TRSZ = 112
def trec(i, s, lst, m, nm, oplim):
    """a test's record (TRSZ bytes): 0 group.b, 1 method.b, 2 lists.l, 6 (pad).w, 8 frame mask.w, 10 levels.w,
    12 stride.w, 14 A2_FLAGS.l, 18 PATD.l, 22 B_CMD.l, 26 B_COUNT.l, 30 split.b, 31 pad.b, 32 tables.l,
    36 compiled routines.l, 40 OP limit.w, 42 colour (CPU, in every byte).l, 44 (pad).w, 46 picture.l, 50 palette.l,
    54 OP frames' data.l, 58 height.w, 60 phrase 2 high.l, 64 phrase 2 low.l, 68 label.l, 72 short name (40 bytes)"""
    sp = SPR[s]; W, H = sp['W'], sp['H']; fn, P, L, stride, grp = LST[lst]
    one = 'one' in sp; split = False
    a2f = 0x18 | WIDC[W]                         # the 8-bit source, phrase mode
    pat = 0                                      # (colour 0 transparent: compared against a zero pattern)
    cmd = CMD_MSK
    cnt = (H << 16) | W
    dw = W // 8
    p2hi = (dw >> 4) | 0x8000                    # IWIDTH's top bits, TRANS
    p2lo = ((dw & 15) << 28) | (dw << 18) | 0x8000 | 0x3000      # IWIDTH low, DWIDTH, PITCH 1, DEPTH 8 bits
    colw = (sp['one'] * 0x01010101) if one else 0
    short = (nm.replace('MASKED ', 'M').replace(' ONE COLOUR', ' 1C').replace(' 16 COLOURS', ' 16C').replace('BULLETS', 'BULLET')
             .replace(' - GPU BLITTER', ' GPU').replace(' - 68000 BLITTER', ' 68K').replace(' - 68000 CPU', ' CPU').replace(' - OBJECT PROC', ' OP'))[:14]
    return ('trec%d:\n\tdc.b\t%d,\'%s\'\n\tdc.l\tlt_%s\n\tdc.w\t0,%d,%d,%d\n\tdc.l\t$%x,$%x,$%x,$%x\n\tdc.b\t%d,0\n\tdc.l\tbt_%s,ct_%s\n'
            '\tdc.w\t%d\n\tdc.l\t$%x\n\tdc.l\tpic%d,clut%d,od_%s\n\tdc.w\t%d\n\tdc.l\t$%x,$%x,lab%d\n\tdc.b\t"%-39s",0\n'
            % (i, grp, m, lst, P - 1, L, stride, a2f, pat, cmd, cnt, int(split), s, s,
               oplim if m == 'o' else 0xffff, colw, grp, grp, s, H, p2hi, p2lo, i, short))

def source():
    a = []
    a.append(MAIN % dict(SCR0=SCR0, SCR1=SCR1, BGPIC=BGPIC, LIST0=LIST0, LIST1=LIST1, GP=GP, G_TAB=G_TAB, G_BCNT=G_BCNT,
                         RESULTS=RESULTS, STATUS=STATUS, NT=NT, SETTLE=SETTLE, JUDGE=JUDGE, MAXR=MAXR, A1F=A1F, TRSZ=TRSZ,
                         NB=NB, BANDSZ=BANDSZ, FIRST=int(os.environ.get('FIRST', 0)), LVSTEP=0 if os.environ.get('HOLD') else 1, TSTEP=0 if os.environ.get('HOLD') else 1, LAST=int(os.environ.get('LAST', NT))))
    a.append('\t.long\ngpu_code:')
    a.append(GPU % dict(G_CODE=G_CODE, GP=GP, G_TAB=G_TAB, G_BCNT=G_BCNT, BANDSZ=BANDSZ, CAP=CAP, NB=NB))
    a.append('\t.long')
    # the tests' records
    lims = {}
    a.append('\t.even\ntrec:')
    for i, (s, lst, m, nm) in enumerate(TESTS):
        if m == 'o' and (s, lst) not in lims:
            lims[(s, lst)] = op_limit(s, lst)[0] if not os.environ.get('NOOPLIM') else 0xfffe
        a.append(trec(i, s, lst, m, nm, lims.get((s, lst), 0xffff)))
    a.append('restit:\tdc.b\t"TEST           1VBL 2VBL 3VBL 4VBL 5VBL",0\n\t.even')
    # the OP's frames' data (4 phrase addresses a kind)
    for s in SPR:
        a.append('\t.long\nod_%s:\tdc.l\t' % s + ','.join('sp8_%s_%d' % (s, f) for f in range(4)))
    for s in SPR:
        a.append(sprite_data(s)); a.append(compiled(s))
    for lst in LST: a.append(lists_data(lst))
    a.append(pal_data())
    a.append('\t.phrase')
    a.append(dc('l', list(_Z['bg'].astype(np.uint8).view('>u4').reshape(-1)), 16, 'pic1'))
    a.append(dc('l', list(_Z['bgF'].astype(np.uint8).view('>u4').reshape(-1)), 16, 'pic2'))
    a.append(labels_data())
    a.append(font_data())
    a.append('''	.long
bss_start:
ticks:	ds.l	1
ck:	ds.l	1
tr:	ds.l	1
back:	ds.l	1
act:	ds.l	1
colw:	ds.l	1
ti:	ds.w	1
cur:	ds.w	1
lv:	ds.w	1
fa:	ds.w	1
mx:	ds.w	1
lm:	ds.w	1
cl:	ds.w	1
t:	ds.w	1
tt:	ds.w	1
rr:	ds.w	1
ll:	ds.w	1
buf:	ds.w	1
shown:	ds.w	1
oplim:	ds.w	1
ytop:	ds.w	1
xoff:	ds.w	1
vdb:	ds.w	1
vde:	ds.w	1
fliprq:	ds.w	1
lok:	ds.w	1
	.phrase
tpl0:	ds.l	4
tpl1:	ds.l	4
ytab:	ds.l	256
bss_end:
''')
    return '\n'.join(a) + '\n', lims

if __name__ == '__main__':
    src, lims = source()
    open(os.path.join(here, 'hsjag.s'), 'w').write(src)
    print('tests', NT, 'OP limits (levels)', lims)
