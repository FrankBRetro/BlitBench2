"""The blitter lines for gen.py (v2): the registers written through a2-a6, 32-row steep blocks, erasing all 4
planes in one blit (X_COUNT 4). (C) 2026 The Blitter Syndicate"""
from model import tables2, HALF, QS, RS, F

STEEP_ROW_BYTES = (RS + 1) * 2            # a pattern: its leading 0, then RS rows
SM0_BYTES, SM1_BYTES = RS * 2, 16 * 2

HEAD = ''';;; ---- the blitter. Registers written through address registers set at each line's start:
;;;      a2 SRC_ADDR, a3 DST_ADDR (X_COUNT 4(a3)), a6 Y_COUNT, a4 HOP | OP (a word), a5 CTRL | SKEW (a word: the
;;;      write that starts it). X_COUNT, the increments and the end masks are set once a line, not per block.
;;;      Drawing: a blit per plane (OR / AND NOT). Erasing (colour 0): one blit for all 4 planes (X_COUNT 4).
blt_init:
	tst.b	hasblt
	beq.s	.no
	lea	$ffff8a00.w,a0			; the halftone: the one-pixel masks in de Bruijn order (smudge)
	lea	halftab,a1
	moveq	#7,d0
.ht:	move.l	(a1)+,(a0)+
	dbra	d0,.ht
	move.w	#2,$ffff8a20.w			; SRC_XINC
	moveq	#-1,d0
	move.w	d0,$ffff8a28.w			; ENDMASK1-3
	move.w	d0,$ffff8a2a.w
	move.w	d0,$ffff8a2c.w
	move.w	#2,$ffff8a2e.w			; DST_XINC (the 4-plane blits)
	move.w	#$0200,$ffff8a3a.w		; HOP source
.no:	rts

;;; d0-d3 = x0, y0, x1, y1, d4 = colour
blt_line:
	moveq	#0,d7				; the pattern method
	bra.s	bl_go
sm_line:
	moveq	#1,d7				; smudge
bl_go:	lea	$ffff8a24.w,a2			; SRC_ADDR
	lea	$ffff8a32.w,a3			; DST_ADDR
	lea	$ffff8a38.w,a6			; Y_COUNT
	lea	$ffff8a3a.w,a4			; HOP | OP
	lea	$ffff8a3c.w,a5			; CTRL | SKEW
	move.w	d4,blcol
	move.w	d7,blmode
	move.w	d2,d5
	sub.w	d0,d5				; dx
	move.w	d3,d6
	sub.w	d1,d6				; dy
	tst.w	d5				; x increasing
	bpl.s	.xr
	exg	d0,d2
	exg	d1,d3
	neg.w	d5
	neg.w	d6
.xr:	move.w	#160,byinc			; the rows' direction
	tst.w	d6
	bpl.s	.yd
	neg.w	d6
	move.w	#-160,byinc
.yd:	cmp.w	d5,d6
	blo	bl_shallow
	bsr	steep_setup
	tst.w	blcol
	beq.s	.er
	tst.w	blmode
	bne	sm_draw
	bra	pt_draw
.er:	tst.w	blmode
	bne	sm_erase
	bra	pt_erase

;;; steep: d0 = x0, d1 = y0, d5 = dx, d6 = |dy| -> d0 X (16.16, x0 + 0.5), d1 the row's address, d2 M = dx / dy (0.16),
;;; d3 rows, d6 q (the slope in 1/64: 0..64), ntq this slope's block lengths
steep_setup:
	move.w	d6,d3
	addq.w	#1,d3				; rows
	moveq	#0,d2
	tst.w	d6
	beq.s	.m0
	cmp.w	d5,d6
	bne.s	.md
	move.w	#$ffff,d2
	bra.s	.m0
.md:	move.w	d5,d2
	swap	d2
	clr.w	d2
	divu	d6,d2
	and.l	#$ffff,d2
.m0:	moveq	#0,d6
	move.w	d2,d6
	add.l	#$200,d6
	lsr.l	#8,d6
	lsr.l	#2,d6				; q = (M + $200) >> 10
	move.w	d6,d7
	lsl.w	#7,d7				; q * 8 phases * 16 starts
	lea	ntab2,a0
	add.w	d7,a0
	move.l	a0,ntq
	swap	d0
	move.w	#$8000,d0			; X
	add.w	d1,d1
	lea	ytab,a0
	moveq	#0,d7
	move.w	0(a0,d1.w),d7
	add.l	drawscr,d7
	move.l	d7,d1				; the first row's address
	rts
'''

def steep_loop(name, smudge, erase):
    a = []
    A = a.append
    A(';;; steep, %s, %s' % ('smudge' if smudge else 'pattern', 'erase: one blit, 4 planes' if erase else 'draw: a blit a plane'))
    A('%s:' % name)
    A('\tmove.w\t#%d,4(a3)\t\t\t; X_COUNT' % (4 if erase else 1))
    A('\tmove.w\tbyinc,d7')
    if erase: A('\tsubq.w\t#6,d7\t\t\t\t; (past the 4 plane words: the next row)')
    A('\tmove.w\td7,$ffff8a30.w\t\t; DST_YINC')
    if smudge:
        A('\tmove.w\t#2,$ffff8a22.w\t\t; SRC_YINC: a word a row')
        if erase: A('\tclr.w\t$ffff8a20.w\t\t\t; SRC_XINC 0: the same word for the 4 planes')
        A('\tmoveq\t#0,d7')
        A('\tmove.w\td6,d7')
        A('\tlsl.l\t#8,d7')
        A('\tlsl.l\t#1,d7\t\t\t\t; q * 8 * %d (up to 32768: long)' % SM0_BYTES)
        A('\tlea\tsmtab0,a0')
        A('\tadd.l\td7,a0')
        A('\tmove.l\ta0,smq0')
        A('\tlsr.l\t#1,d7\t\t\t\t; q * 8 * %d' % SM1_BYTES)
        A('\tlea\tsmtab1,a0')
        A('\tadd.l\td7,a0')
        A('\tmove.l\ta0,smq1')
    else:
        if erase:
            A('\tclr.w\t$ffff8a20.w\t\t\t; SRC_XINC 0 (FXSR reads the row\'s word too: nothing leaks in)')
            A('\tmove.w\t#2,$ffff8a22.w\t\t; SRC_YINC: a word a row')
        else:
            A('\tmove.w\t#2,$ffff8a20.w\t\t; SRC_XINC')
            A('\tclr.w\t$ffff8a22.w\t\t\t; SRC_YINC 0 (FXSR: each row reads the word before it again)')
        A('\tmulu\t#8*%d,d6' % STEEP_ROW_BYTES)
        A('\tlea\tsteeptab2%s,a0' % ('+2' if erase else ''))
        A('\tadd.l\td6,a0')
        A('\tmove.l\ta0,ptq')
    if erase:
        A('\tmove.w\t#$%04x,(a4)\t\t\t; HOP %d, OP 4: NOT S AND D' % ((1 if smudge else 2) << 8 | 4, 1 if smudge else 2))
    else:
        A('\tmove.w\tblcol,d7\t\t\t; the 4 planes\' HOP | OP')
        A('\tlsl.w\t#3,d7')
        A('\tlea\t%s,a0' % ('opw1' if smudge else 'opw2'))
        A('\tadd.w\td7,a0')
        A('\tmove.l\t(a0)+,opw')
        A('\tmove.l\t(a0),opw+4')
    A('''.blk:	move.l	d0,d6
	swap	d6				; px
	moveq	#15,d5
	and.w	d6,d5				; s
	lsr.w	#4,d6
	lsl.w	#3,d6
	move.l	d1,a0
	add.w	d6,a0				; the destination word
	move.w	d0,d6
	rol.w	#3,d6
	and.w	#7,d6				; f: the fraction's top 3 bits
	move.w	d6,d7
	lsl.w	#4,d7
	add.w	d5,d7
	move.l	ntq,a1
	moveq	#0,d4
	move.b	0(a1,d7.w),d4			; n: the rows that stay in this word
	cmp.w	d3,d4
	bls.s	.nk
	move.w	d3,d4
.nk:''')
    if smudge:
        A('''	cmp.w	#13,d5
	bhs.s	.k1
	lsl.w	#6,d6				; f * %d
	move.l	smq0,a1
	add.w	d6,a1				; the rows' source words
	or.w	#$e000,d5			; CTRL BUSY | HOG | SMUDGE, SKEW: the window s
	bra.s	.kk
.k1:	lsl.w	#5,d6				; f * %d
	move.l	smq1,a1
	add.w	d6,a1				; (the sequences rotated 4 more)
	add.w	#$e000-4,d5			; the window s - 4
.kk:''' % (SM0_BYTES, SM1_BYTES))
    else:
        A('''	mulu	#%d,d6
	move.l	ptq,a1
	add.w	d6,a1				; the pattern
	or.w	#$c080,d5			; CTRL BUSY | HOG, SKEW FXSR | s''' % STEEP_ROW_BYTES)
    if erase:
        A('''	move.l	a1,(a2)
	move.l	a0,(a3)
	move.w	d4,(a6)
	move.w	d5,(a5)				; go: 4 planes''')
    else:
        for p in range(4):
            A('\tmove.l\ta1,(a2)\n\tmove.l\ta0,(a3)\n\tmove.w\td4,(a6)\n\tmove.w\topw%s,(a4)\n\tmove.w\td5,(a5)\t\t\t\t; go: plane %d'
              % ('+%d' % (2 * p) if p else '', p))
            if p < 3: A('\taddq.w\t#2,a0')
    A('''	sub.w	d4,d3				; rows left
	beq.s	.done
	move.w	d4,d6
	muls	byinc,d6
	add.l	d6,d1				; the next block's row
	mulu	d2,d4
	add.l	d4,d0				; X += n * M
	bra	.blk
.done:	rts
''')
    return '\n'.join(a)

SHALLOW = ''';;; shallow (both methods): a block per 16-px word column, HOP source, no skew, the end masks clip the first and
;;; last word. d0..d3 = x0, y0, x1, y1 (x0 <= x1), d5 = dx, d6 = |dy|
bl_shallow:
	move.w	d2,shx1
	move.w	d2,d7
	lsr.w	#4,d7
	move.w	d7,shw1				; the last word column
	move.w	d1,shy0
	moveq	#0,d7				; y0's row address
	add.w	d1,d1
	lea	ytab,a0
	move.w	0(a0,d1.w),d7
	add.l	drawscr,d7
	move.l	d7,y0row
	moveq	#0,d2				; K = |dy| / dx (0.16)
	move.w	d6,d2
	swap	d2
	clr.w	d2
	divu	d5,d2
	and.l	#$ffff,d2
	move.l	d2,d7
	add.l	#$400,d7
	lsr.l	#8,d7
	lsr.l	#3,d7				; q
	mulu	#8*48,d7
	lea	shaltab,a0
	add.l	d7,a0
	move.l	a0,shq
	moveq	#0,d1
	move.w	shy0,d1
	swap	d1
	move.w	#$8000,d1			; Y = y0 . 0.5 ...
	move.w	d0,d7
	and.w	#15,d7
	move.w	d7,d3				; xs of the first word
	mulu	d2,d7
	sub.l	d7,d1				; ... back to the first word's left edge
	lsl.l	#4,d2
	move.l	d2,shk16			; 16 K: a word on
	move.w	d0,d2
	lsr.w	#4,d2				; d2 = the word column
	move.w	#$0200,(a4)			; HOP source (OP per plane below)
	clr.b	$ffff8a3d.w			; no skew
	move.w	#2,$ffff8a22.w			; SRC_YINC: a word a row
	tst.w	blcol
	beq	sh_erase
	move.w	byinc,$ffff8a30.w		; DST_YINC
	move.w	#1,4(a3)			; X_COUNT
	move.w	blcol,d7
	lsl.w	#3,d7
	lea	opw2,a0
	add.w	d7,a0
	move.l	(a0)+,opw
	move.l	(a0),opw+4
	move.w	#$c000,d5			; CTRL BUSY | HOG
'''

def shallow_loop(name, erase):
    a = []
    A = a.append
    if erase:
        A('''%s:
	move.w	byinc,d7
	subq.w	#6,d7
	move.w	d7,$ffff8a30.w			; DST_YINC (past the 4 plane words)
	move.w	#4,4(a3)			; X_COUNT: the 4 planes
	clr.w	$ffff8a20.w			; SRC_XINC 0: the same word for the 4 planes
	move.w	#$0204,(a4)			; HOP source, OP NOT S AND D
	move.w	#$c000,d5''' % name)
    else:
        A('sh_draw:')
    A('''.w:	move.w	d2,d6
	lsl.w	#4,d6				; the word's first x
	move.w	shx1,d7
	sub.w	d6,d7
	cmp.w	#15,d7
	bls.s	.xe
	moveq	#15,d7				; xe
.xe:	move.w	d1,d6
	rol.w	#3,d6
	and.w	#7,d6				; g
	mulu	#48,d6
	move.l	shq,a1
	add.w	d6,a1				; this phase: 16 row numbers (bytes), then 16 row patterns
	moveq	#0,d6
	move.b	0(a1,d3.w),d6			; rs
	moveq	#0,d4
	move.b	0(a1,d7.w),d4			; re
	sub.w	d6,d4
	addq.w	#1,d4				; n
	add.w	d3,d3
	add.w	d7,d7
	lea	emleft,a0
	move.w	0(a0,d3.w),d3
	lea	emright,a0
	and.w	0(a0,d7.w),d3			; the end mask''')
    if erase:
        A('''	move.w	d3,$ffff8a28.w			; ENDMASK1-3: all 4 plane words
	move.w	d3,$ffff8a2a.w
	move.w	d3,$ffff8a2c.w''')
    else:
        A('\tmove.w\td3,$ffff8a28.w\t\t; ENDMASK1')
    A('''	lea	16(a1,d6.w),a1
	add.w	d6,a1				; from row rs
	move.l	d1,d7
	swap	d7				; rb
	add.w	d6,d7
	sub.w	shy0,d7				; rows from y0
	muls	byinc,d7
	add.l	y0row,d7
	move.w	d2,d6
	lsl.w	#3,d6
	ext.l	d6
	add.l	d6,d7				; (long: the low word may carry)
	move.l	d7,a0				; the destination''')
    if erase:
        A('''	move.l	a1,(a2)
	move.l	a0,(a3)
	move.w	d4,(a6)
	move.w	d5,(a5)				; go: 4 planes''')
    else:
        for p in range(4):
            A('\tmove.l\ta1,(a2)\n\tmove.l\ta0,(a3)\n\tmove.w\td4,(a6)\n\tmove.w\topw%s,(a4)\n\tmove.w\td5,(a5)\t\t\t\t; go: plane %d'
              % ('+%d' % (2 * p) if p else '', p))
            if p < 3: A('\taddq.w\t#2,a0')
    A('''	moveq	#0,d3				; xs = 0 from the second word on
	cmp.w	shw1,d2
	beq.s	.end
	addq.w	#1,d2
	add.l	shk16,d1			; Y += 16 K
	bra	.w
.end:	moveq	#-1,d7				; the end masks back
	move.w	d7,$ffff8a28.w
	move.w	d7,$ffff8a2a.w
	move.w	d7,$ffff8a2c.w
	rts
''')
    return '\n'.join(a)

def blitter_asm():
    return '\n'.join([HEAD, steep_loop('pt_draw', False, False), steep_loop('pt_erase', False, True),
                      steep_loop('sm_draw', True, False), steep_loop('sm_erase', True, True),
                      SHALLOW, shallow_loop('sh_draw', False), shallow_loop('sh_erase', True)])

def blitter_tables(words, bytes_):
    steep, ntab, sm0, sm1 = tables2()
    words('steeptab2', [int(v) for v in steep.flatten()], RS + 1)
    bytes_('ntab2', [int(v) for v in ntab.flatten()], 16)
    words('smtab0', [int(v) for v in sm0.flatten()], RS)
    words('smtab1', [int(v) for v in sm1.flatten()], 16)
    for name, hop in (('opw1', 1), ('opw2', 2)):           # per colour: 4 words HOP | OP (S OR D / NOT S AND D)
        v = []
        for c in range(16): v += [(hop << 8) | (7 if c >> p & 1 else 4) for p in range(4)]
        words(name, v, 4)

BSS = '''blcol:	ds.w	1
blmode:	ds.w	1
byinc:	ds.w	1
ntq:	ds.l	1
ptq:	ds.l	1
smq0:	ds.l	1
smq1:	ds.l	1
opw:	ds.w	4
shy0:	ds.w	1
shw1:	ds.w	1
y0row:	ds.l	1
shq:	ds.l	1
'''
