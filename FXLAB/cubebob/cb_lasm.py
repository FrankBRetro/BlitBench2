"""CUBEBOB's large cube in 68000: the screen's data built (span rows, masked frames, the path table), and each large
screen's frame - the STE's and the A500's. The span row: n (0: none), the first and last pixel within their words,
the first word's offset; then each plane's n words and a 0 (so a shifted row reads a clean word). At a cube's shift s
each row works out its words (n, or n + 1 where the last pixel spills) and its end masks; the variants add to that.
(C) 2026 Francis C Bullen - MIT licence"""
import cb_data as C, cb_large as L

BLK_HEAD = """	move.w	nbob,rem			; the cubes, a block at a time (a block: the path table's width)
	clr.w	blk
.xbk:	move.w	blk,d0				; this block's paths: %d frames on per block
	mulu	#%d,d0
	add.w	t,d0
	and.w	#255,d0
	mulu	posstr,d0
	move.l	ptab,a2
	add.l	d0,a2
	move.w	rem,d7
	cmp.w	maxn,d7
	bls.s	.xbn
	move.w	maxn,d7
.xbn:	sub.w	d7,rem
	subq.w	#1,d7
""" % (C.BLKPH, C.BLKPH)
BLK_TAIL = """	addq.w	#1,blk
	tst.w	rem
	bne	.xbk
"""

_n = [0]
def lab():
    _n[0] += 1; return '.y%d' % _n[0]
def bw():
    l = lab(); return '\tbtst\t#6,DMACONR(a5)\n%s:\tbtst\t#6,DMACONR(a5)\n\tbne.s\t%s\n' % (l, l)

# ---------------------------------------------------------------- building the data (both machines)
def gen(ami):
    gb = 2 if ami else 8; rowb = 40 if ami else 160
    mr = '''	move.w	-6(a1),d0			; the mask row (the A500's A): the first pixel on, the last, then a 0
	move.w	-4(a1),d1
	moveq	#-1,d4
	lsr.w	d0,d4
	moveq	#15,d3
	sub.w	d1,d3
	moveq	#-1,d1
	lsl.w	d3,d1
	cmp.w	#1,d6
	bne.s	.xm2
	and.w	d1,d4
	move.w	d4,(a1)+
	bra.s	.xm3
.xm2:	move.w	d4,(a1)+
	move.w	d6,d3
	subq.w	#3,d3
	bmi.s	.xm4
.xm5:	move.w	#-1,(a1)+
	dbra	d3,.xm5
.xm4:	move.w	d1,(a1)+
.xm3:	clr.w	(a1)+
''' if ami else ''
    return gen_sp(ami) + GEN % dict(GB=gb, GBS=1 if ami else 3, ROWB=rowb, NLF=L.NLF, MASKROW=mr, MRDOC='the mask row (n + 1 words), ' if ami else '')

GEN = r'''
;;; ---- the large shape's span rows: each row its runs (from the file's run list), each run n, its first / last pixel
;;;      within their words, the first word's offset, %(MRDOC)sthe planes' words + a 0
gen_lsp:
	lea	frp,a6
	moveq	#%(NLF)d-1,d5
.xf:	bsr	mkboxl				; (the frame's box record, before it)
	move.l	a1,(a6)+
	addq.l	#8,a0				; (the box: for the masked bobs)
	move.w	(a0)+,d0			; the run list
	move.l	a0,a3
	add.w	d0,a0
	move.l	a1,-(sp)
	lea	rawbuf,a1
	move.w	#140*32,d0
	bsr	unpack
	move.l	(sp)+,a1
	lea	rawbuf,a2
	move.w	#139,d7
.xr:	moveq	#0,d0
	move.b	(a3)+,d0			; the row's runs
	move.w	d0,(a1)+
	move.w	d0,rcnt
	beq	.xnx
.xrn:	moveq	#0,d0
	move.b	(a3)+,d0			; the first pixel
	moveq	#0,d1
	move.b	(a3)+,d1			; the last
	move.w	d0,d2
	lsr.w	#4,d2				; g0
	move.w	d1,d6
	lsr.w	#4,d6
	sub.w	d2,d6
	addq.w	#1,d6
	move.w	d6,(a1)+			; n
	and.w	#15,d0
	move.w	d0,(a1)+
	and.w	#15,d1
	move.w	d1,(a1)+
	move.w	d2,d0
	lsl.w	#%(GBS)d,d0
	move.w	d0,(a1)+			; the first word's offset
%(MASKROW)s	move.w	d2,d0
	add.w	d0,d0
	lea	0(a2,d0.w),a4
	moveq	#3,d4
.xp:	move.l	a4,a5
	move.w	d6,d1
	subq.w	#1,d1
.xw:	move.w	(a5)+,(a1)+
	dbra	d1,.xw
	clr.w	(a1)+				; (the clean word)
	lea	16(a4),a4
	dbra	d4,.xp
	subq.w	#1,rcnt
	bne	.xrn
.xnx:	lea	64(a2),a2
	dbra	d7,.xr
	dbra	d5,.xf
	rts

;;; orbuf <- the row at a2's 4 planes ORed (8 words); d2 the first column with a pixel, d3 the last (-1: none)
orrow:	lea	orbuf,a3
	moveq	#7,d6
.xo:	move.w	(a2),d0
	or.w	16(a2),d0
	or.w	32(a2),d0
	or.w	48(a2),d0
	move.w	d0,(a3)+
	addq.l	#2,a2
	dbra	d6,.xo
	sub.w	#16,a2
	lea	orbuf,a3
	moveq	#0,d2
.xg0:	tst.w	(a3)+
	bne.s	.xf0
	addq.w	#1,d2
	cmp.w	#8,d2
	blo.s	.xg0
	moveq	#-1,d2
	moveq	#-1,d3
	rts
.xf0:	moveq	#7,d3
	lea	orbuf+16,a3
.xg1:	tst.w	-(a3)
	bne.s	.xf1
	subq.w	#1,d3
	bra.s	.xg1
.xf1:	rts
;;; d0: the first pixel within orbuf[d2] (its leading zeros); d1: the last within orbuf[d3] (15 - trailing zeros)
firstlast:
	lea	orbuf,a3
	move.w	d2,d0
	add.w	d0,d0
	move.w	0(a3,d0.w),d4
	moveq	#0,d0
.xlz:	tst.w	d4
	bmi.s	.xl1
	add.w	d4,d4
	addq.w	#1,d0
	bra.s	.xlz
.xl1:	move.w	d3,d1
	add.w	d1,d1
	move.w	0(a3,d1.w),d4
	moveq	#15,d1
.xtz:	btst	#0,d4
	bne.s	.xt1
	lsr.w	#1,d4
	subq.w	#1,d1
	bra.s	.xtz
.xt1:	rts

;;; ---- the large cube's masked frames: each its box (rows r0-r1, columns g0-g1, + 1 clean word): h, w, the plane's
;;;      bytes, the box's offset; the mask, then the 4 planes
gen_lm:	lea	frp,a6
	moveq	#%(NLF)d-1,d5
.xf:	bsr	mkboxl				; (the frame's box record, before it)
	move.l	a1,(a6)+
	move.w	(a0)+,br0			; the box (from the file)
	move.w	(a0)+,br1
	move.w	(a0)+,bg0
	move.w	(a0)+,bg1
	move.w	(a0)+,d0			; (the run list: for the span rows)
	add.w	d0,a0
	move.l	a1,-(sp)
	lea	rawbuf,a1
	move.w	#140*32,d0
	bsr	unpack
	move.l	(sp)+,a1
	move.l	d5,-(sp)
	move.w	br1,d0				; h, w (+ the clean word), the plane's bytes, the box's offset
	sub.w	br0,d0
	addq.w	#1,d0
	move.w	d0,(a1)+
	move.w	bg1,d1
	sub.w	bg0,d1
	addq.w	#2,d1
	move.w	d1,(a1)+
	mulu	d1,d0
	add.w	d0,d0
	move.w	d0,(a1)+
	move.w	d0,d6				; (d6: the plane's bytes)
	move.w	br0,d0
	mulu	#%(ROWB)d,d0
	move.w	bg0,d1
	lsl.w	#%(GBS)d,d1
	add.w	d1,d0
	move.w	d0,(a1)+
	lea	rawbuf,a2			; the rows: the mask, the planes
	move.w	br0,d0
	lsl.w	#6,d0
	add.w	d0,a2
	move.w	bg0,d0
	add.w	d0,d0
	add.w	d0,a2
	move.l	a1,a3				; the mask
	lea	0(a1,d6.w),a4			; plane 0 (1 at + d6)
	lea	0(a4,d6.w),a5
	add.w	d6,a5				; plane 2 (3 at + d6)
	move.w	br1,d7
	sub.w	br0,d7
.xr:	move.w	bg1,d5
	sub.w	bg0,d5
	move.l	a2,-(sp)
.xg:	move.w	(a2),d0
	move.w	16(a2),d1
	move.w	32(a2),d2
	move.w	48(a2),d3
	addq.l	#2,a2
	move.w	d1,0(a4,d6.w)
	move.w	d0,(a4)+
	move.w	d3,0(a5,d6.w)
	move.w	d2,(a5)+
	or.w	d1,d0
	or.w	d2,d0
	or.w	d3,d0
	move.w	d0,(a3)+
	dbra	d5,.xg
	clr.w	0(a4,d6.w)			; (the clean word)
	clr.w	(a4)+
	clr.w	0(a5,d6.w)
	clr.w	(a5)+
	clr.w	(a3)+
	move.l	(sp)+,a2
	lea	64(a2),a2
	dbra	d7,.xr
	move.w	d6,d0				; the next frame: after the mask and 4 planes
	mulu	#5,d0
	add.l	d0,a1
	move.l	(sp)+,d5
	dbra	d5,.xf
	rts
'''

def pos_large(ami):
    gb = 2 if ami else 8; rowb = 40 if ami else 160
    return POSL % dict(GBS=1 if ami else 3, ROWB=rowb, NLF1=L.NLF - 1)

POSL = r'''
;;; ---- the large cubes' path table (a1 on): for every frame t, cube k: the offset (y, the 16-pixel column), the
;;;      shift, the frame's address, x, y, and the ghost level (wobble: its phase)
pos_lg:	moveq	#0,d6
.xt:	moveq	#0,d7
.xk:	lea	sintab,a2
	move.w	d6,d0				; x = 88 + (ax sin((2t + 51k) & 255) >> 14)
	add.w	d0,d0
	move.w	d7,d1
	mulu	#51,d1
	add.w	d1,d0
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	lax,d0
	asr.l	#8,d0
	asr.l	#6,d0
	add.w	#88,d0
	move.w	d0,d4				; (x)
	move.w	d6,d0				; y: 30 + (30 sin((3t + 83k) & 255) >> 14), or the bounce: 20 - ...& 127
	mulu	#3,d0
	move.w	d7,d1
	mulu	#83,d1
	add.w	d1,d0
	tst.w	lbounce
	bne.s	.xbo
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#30,d0
	asr.l	#8,d0
	asr.l	#6,d0
	add.w	#30,d0
	bra.s	.xyy
.xbo:	and.w	#127,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#20,d0
	asr.l	#8,d0
	asr.l	#6,d0
	neg.w	d0
	add.w	#20,d0
.xyy:	move.w	d0,d3				; (y)
	mulu	#%(ROWB)d,d0
	move.w	d4,d1
	lsr.w	#4,d1
	lsl.w	#%(GBS)d,d1
	add.w	d1,d0
	move.w	d0,(a1)+			; the offset
	move.w	d4,d1
	and.w	#15,d1
	move.w	d1,(a1)+			; the shift
	move.w	d6,d0				; the frame: (t + 7k) & 63 - a frame each frame
	move.w	d7,d1
	mulu	#7,d1
	add.w	d1,d0
	and.w	#%(NLF1)d,d0
	lsl.w	#2,d0
	lea	frp,a3
	move.l	0(a3,d0.w),(a1)+
	move.w	d4,(a1)+			; x
	move.w	d3,(a1)+			; y
	tst.w	lwob
	bne.s	.xwp
	move.w	d6,d0				; the ghost level: 8 + (8 sin((2t + 50k) & 255) >> 14)
	add.w	d0,d0
	move.w	d7,d1
	mulu	#50,d1
	add.w	d1,d0
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#8,d0
	asr.l	#8,d0
	asr.l	#6,d0
	addq.w	#8,d0
	move.w	d0,(a1)+
	bra.s	.xnk
.xwp:	move.w	d6,d0				; (wobble: its phase, (6t + 40k) & 255)
	mulu	#6,d0
	move.w	d7,d1
	mulu	#40,d1
	add.w	d1,d0
	and.w	#255,d0
	move.w	d0,(a1)+
.xnk:	addq.w	#1,d7
	cmp.w	#12,d7
	blo	.xk
	addq.w	#1,d6
	cmp.w	#256,d6
	blo	.xt
	rts
'''

def statics(ami):
    """the tables a screen reads: the Bayer screen door (17 levels x 4 rows; the STE: as halftone RAM, each row 4
    times), the wobble's shifts, the iris's half widths, the highlights' rows"""
    out = []
    w = lambda name, vals: out.append('%s:\n' % name + ''.join('\tdc.w\t%s\n' % ','.join(str(v) for v in vals[i:i + 16]) for i in range(0, len(vals), 16)))
    w('patt', [L.pat(l, r) for l in range(17) for r in range(4)])
    if not ami: w('htl', [L.pat(l, j >> 2) for l in range(17) for j in range(16)])
    wb = [L.wob(i) for i in range(256)]; w('wobt', (wb * 4)[:960])
    irr = [L.iris_r(t) for t in range(256)]
    rad = sorted(set(irr)); w('irrad', [irr[2 * i] for i in range(128)])           # (the radius every 2 frames)
    w('irpt', [rad.index(irr[2 * i]) * 262 for i in range(128)])                     # (its half widths' row)
    w('irhw', [L.iris_hw(r, a) if a < r else -1 for r in rad for a in range(131)])
    for kind in ('sn', 'rl'):
        if ami: vals = [L.pat(L.LV[L.hl_level(kind, i - 32)], ph) for ph in range(4) for i in range(64)]
        else: vals = [L.hl_level(kind, i - 32) * 4 + ph for ph in range(4) for i in range(64)]
        w('hl_%s' % kind, vals)
    if not ami: w('htl4', [L.pat(L.LV[j >> 2], j & 3) for j in range(16)])
    return ''.join(out)

# ---------------------------------------------------------------- the STE's frame
def st_core(K, w_ctrl):
    a, b, c = lab(), lab(), lab()
    return '''	move.w	d1,d4				; the words: n, or n + 1 where the last pixel spills
	cmp.w	#16,d3
	blo.s	%(a)s
	addq.w	#1,d4
	sub.w	#16,d3
%(a)s:	moveq	#15,d0
	sub.w	d3,d0
	moveq	#-1,d3
	lsl.w	d0,d3				; ENDMASK3: the last pixel
	moveq	#0,d0				; (SRC_YINC's extra: none)
	cmp.w	#16,d2
	blo.s	%(c)s
	sub.w	#16,d2				; the first pixel in the next word: start there, FXSR fetching the word before
	subq.w	#1,d4
	addq.l	#8,a4
	bset	#7,d5
	moveq	#2,d0
%(c)s:	neg.w	d0
	add.w	d6,d0
	moveq	#-1,d6
	lsr.w	d2,d6				; ENDMASK1: the first pixel
	cmp.w	#1,d4
	bne.s	%(b)s
	and.w	d3,d6
%(b)s:	move.w	d6,$28(a5)
	move.w	d3,$2c(a5)
	move.w	d4,d2
	subq.w	#1,d2
	add.w	d2,d2
	sub.w	d2,d0
	move.w	d0,$22(a5)			; SRC_YINC: the next plane's row (past the unread words)
	lsl.w	#2,d2
	neg.w	d2
	addq.w	#2,d2
	move.w	d2,$30(a5)			; DST_YINC: back to the next plane
	move.l	a2,$24(a5)
	move.l	a4,$32(a5)
	move.w	d4,$36(a5)
	move.w	#4,$38(a5)
	move.b	d5,$3d(a5)
	bclr	#7,d5
%(CTRL)s''' % dict(a=a, b=b, c=c, CTRL=w_ctrl)

def st_line_ctrl(ycalc):
    """CTRL with the halftone line: the screen door's row (y & 3) * 4, + 3 where the lines count down (w > 1)"""
    l = lab()
    return ycalc + '''	and.w	#3,d0
	lsl.w	#2,d0
	cmp.w	#1,d4
	beq.s	%s
	addq.w	#3,d0
%s:	or.w	#$c0,d0
	move.b	d0,$3c(a5)
''' % (l, l)

def st_draw(kind):
    if kind == 'sp': return st_draw_sp()
    K = kind; s = []
    _k = kind
    clr = ('wb' == kind)
    ops = {'xo': '$0206', 'gh': '$0307'}.get(kind, '$0203')
    s.append('''
;;; ---- large: %(K)s
draw_%(K)s:
	lea	BLT,a5
	move.l	drawscr,a6
	bsr	cubes
	bsr	bclear
''' % dict(K=K))
    if kind == 'rf':
        s.append('''	lea	htl+256,a3			; (the reflection's screen door: level 8)
	lea	$ffff8a00.w,a4
	moveq	#7,d0
.xht:	move.l	(a3)+,(a4)+
	dbra	d0,.xht
''')
    if kind == 'sh':
        s.append('''	move.w	t,d0				; the halftone RAM: the shimmer's pattern this frame (4 rows, 4 times)
	lsl.w	#3,d0
	lea	shw,a3
	add.w	d0,a3
	lea	$ffff8a00.w,a4
	moveq	#3,d0
.xht:	move.l	(a3),(a4)+
	move.l	4(a3),(a4)+
	dbra	d0,.xht
''')
    if kind in ('sn', 'rl'):
        s.append('''	lea	htl4,a3				; the halftone RAM: 4 levels x the 4 rows (the smudge picks them)
	lea	$ffff8a00.w,a4
	moveq	#7,d0
.xht:	move.l	(a3)+,(a4)+
	dbra	d0,.xht
	move.w	t,d0				; the light's column this frame
	add.w	d0,d0
	lea	hlcol_@K@,a3
	move.w	0(a3,d0.w),hlc
''')
    if kind == 'ir':
        s.append('''	move.w	t,d0				; the iris this frame: its radius, its half widths
	lsr.w	#1,d0
	and.w	#127,d0
	add.w	d0,d0
	lea	irrad,a3
	move.w	0(a3,d0.w),irr
	lea	irpt,a3
	move.w	0(a3,d0.w),d0
	lea	irhw,a3
	add.w	d0,a3
	move.l	a3,irp
''')
    s.append('''	move.w	nbob,(a0)
	move.w	#2,$20(a5)
	move.w	#8,$2e(a5)
	move.w	#%s,$3a(a5)
''' % ops + BLK_HEAD + '''.xbb:	move.w	(a2)+,d0			; the offset
	move.w	(a2)+,d5			; the shift
	move.l	(a2)+,a0			; the frame's rows
	move.w	(a2)+,cx
	move.w	(a2)+,cy
	move.w	(a2)+,clev
	lea	0(a6,d0.w),a3
''')
    if kind == 'wb':
        s.append('''	move.w	cx,d1				; (cleared from the column 8 pixels left)
	and.w	#15,d1
	cmp.w	#8,d1
	bhs.s	.xc8
	subq.w	#8,d0
.xc8:	move.w	d0,(a1)+
	move.w	d5,cs
''')
    else: s.append('\tmove.w\td0,(a1)+\n')
    s.append('\tmove.l\ta0,(a1)+\t\t\t; (the record: the frame, y)\n\tmove.w\tcy,(a1)+\n')
    s.append('''	movem.l	a1/a2,-(sp)
	move.w	d7,-(sp)
	move.w	cy,d0
	add.w	#139,d0
	move.w	d0,ycon				; (the row's y: ycon - the rows left)
''')
    if kind == 'gh':
        s.append('''	move.w	clev,d0				; the halftone RAM: this cube's screen door
	lsl.w	#5,d0
	lea	htl,a1
	add.w	d0,a1
	lea	$ffff8a00.w,a4
	moveq	#7,d0
.xht:	move.l	(a1)+,(a4)+
	dbra	d0,.xht
''')
    if kind == 'wb':
        s.append('''	move.w	clev,d0				; the wobble's shifts from its phase, 5 a row
	add.w	d0,d0
	lea	wobt,a1
	add.w	d0,a1
''')
    if kind == 'rf':
        s.append('''	move.w	#%d,d0				; the reflection's rows: from 2 floor - 1 - y, upwards
	sub.w	cy,d0
	sub.w	cy,d0
	mulu	#160,d0
	lea	0(a3,d0.l),a1
	move.w	cy,d0
	add.w	#19,d0
	move.w	d0,rlim				; (reflected rows on the screen: the rows left <= y + 19)
''' % (2 * L.FLOOR - 1))
    if kind in ('sn', 'rl'):
        s.append('''	move.w	cx,d0				; the highlight's table column: x / 16 - the light's column + 32
	lsr.w	#4,d0
	sub.w	hlc,d0
	add.w	#32,d0
	move.w	d0,hcc
''')
    s.append('\tmove.w\t#139,d7\n')
    # the row
    top = '\tlea\t10(a1),a1\t\t\t\t; (the wobble: this row\'s shift)\n' if kind == 'wb' else ''
    s.append('.xrw:\n' + top + '''	move.w	(a0)+,d0			; the row's runs (0: none)
	move.w	d0,rcnt
	beq	.xem
.xrn:	move.w	(a0)+,d1			; a run: n
	move.w	(a0)+,d2			; the first pixel
	move.w	(a0)+,d3			; the last
	move.l	a3,a4
	add.w	(a0)+,a4			; the first word
	move.l	a0,a2				; the source
	move.w	d1,d6
	addq.w	#1,d6
	add.w	d6,d6				; (a plane's words: n + 1)
	move.w	d6,d0
	lsl.w	#2,d0
	add.w	d0,a0				; (a0: the next row)
''')
    if kind == 'wb':
        l1, l2 = lab(), lab()
        s.append('''	move.w	-10(a1),d5			; this row's shift
	add.w	cs,d5				; the shift + this row's
	bpl.s	%s
	add.w	#16,d5
	subq.l	#8,a4
	bra.s	%s
%s:	cmp.w	#16,d5
	blo.s	%s
	sub.w	#16,d5
	addq.l	#8,a4
%s:''' % (l1, l2, l1, l2, l2) + '\n')
    if kind == 'ir':
        s.append('''	move.w	ycon,d0				; the iris: this row's half width (|y - 100| >= r: none)
	sub.w	d7,d0
	sub.w	#100,d0
	bpl.s	.xi0
	neg.w	d0
.xi0:	cmp.w	irr,d0
	bhs	.xsk
	add.w	d0,d0
	move.l	irp,a4
	move.w	0(a4,d0.w),d0			; hw
	move.w	-2(a2),d4			; the span in the cube's pixels: ca, cb
	lsr.w	#3,d4
	lsl.w	#4,d4
	add.w	d4,d2
	add.w	d4,d3
	move.w	d1,d4
	subq.w	#1,d4
	lsl.w	#4,d4
	add.w	d4,d3
	move.w	#160,d4				; the window: 160 - hw - x .. 159 + hw - x
	sub.w	d0,d4
	sub.w	cx,d4
	add.w	#159,d0
	sub.w	cx,d0
	cmp.w	d4,d2
	bge.s	.xi1
	move.w	d4,d2
.xi1:	cmp.w	d0,d3
	ble.s	.xi2
	move.w	d0,d3
.xi2:	cmp.w	d3,d2
	bgt	.xsk
	move.w	d2,d4				; the clipped words
	lsr.w	#4,d4
	move.w	d3,d1
	lsr.w	#4,d1
	sub.w	d4,d1
	addq.w	#1,d1
	and.w	#15,d2
	and.w	#15,d3
	move.w	-2(a2),d0
	lsr.w	#3,d0
	neg.w	d0
	add.w	d4,d0
	add.w	d0,d0
	add.w	d0,a2				; (the source from the first clipped word)
	lsl.w	#3,d4
	lea	0(a3,d4.w),a4
''')
    s.append('\tadd.w\td5,d2\n\tadd.w\td5,d3\n')
    if kind == 'gh':
        ctrl = st_line_ctrl('\tmove.w\tycon,d0\n\tsub.w\td7,d0\n')
    else:
        ctrl = '\tmove.b\t#$c0,$3c(a5)\n'
    s.append(st_core(K, ctrl))
    if kind == 'rf':
        l = lab()
        s.append('''	cmp.w	rlim,d7				; the reflection: on the screen?
	bhi.s	%s
	move.w	#$0307,$3a(a5)			; ORed through the screen door
	move.l	a2,$24(a5)
	move.l	a4,d0
	sub.l	a3,d0
	add.l	a1,d0
	move.l	d0,$32(a5)
	move.w	#4,$38(a5)
''' % l + st_line_ctrl('\tmove.w\t#%d,d0\n\tsub.w\tycon,d0\n\tadd.w\td7,d0\n' % (2 * L.FLOOR - 1)) +
'''	move.w	#$0203,$3a(a5)
%s:''' % l + '\n')
    if kind == 'sh':
        s.append('''	move.w	#$0104,$3a(a5)			; the highlight: plane 3 AND NOT the halftone
	move.l	a4,d0
	addq.l	#6,d0
	move.l	d0,$32(a5)
	move.w	#1,$38(a5)
	move.w	ycon,d0
	sub.w	d7,d0
	and.w	#15,d0
	or.w	#$c0,d0
	move.b	d0,$3c(a5)
	move.w	#$0203,$3a(a5)
''')
    if kind in ('sn', 'rl'):
        s.append('''	move.w	#$0104,$3a(a5)			; the highlight: plane 3 AND NOT the smudged halftone
	move.l	a4,d0
	sub.l	a3,d0
	lsr.w	#3,d0				; (the first word's column in the cube)
	add.w	hcc,d0
	add.w	d0,d0
	move.w	ycon,d2
	sub.w	d7,d2
	and.w	#3,d2
	lsl.w	#7,d2
	add.w	d2,d0
	lea	hl_%s,a2
	add.w	d0,a2
	move.l	a2,$24(a5)
	move.l	a4,d0
	addq.l	#6,d0
	move.l	d0,$32(a5)
	move.w	#1,$38(a5)
	move.b	#0,$3d(a5)
	move.b	#$e0,$3c(a5)			; (BUSY, HOG, SMUDGE)
	move.w	#$0203,$3a(a5)
''' % kind)
    s.append('.xsk:\tsubq.w\t#1,rcnt\t\t\t\t; the next run\n\tbne\t.xrn\n.xem:\tlea\t160(a3),a3\n')
    if kind == 'rf': s.append('\tlea\t-160(a1),a1\n')
    s.append('''	dbra	d7,.xrw
	move.w	(sp)+,d7
	movem.l	(sp)+,a1/a2
	dbra	d7,.xbb
''' + BLK_TAIL + '\tbra\tdigits\n')
    return ''.join(s).replace('@K@', _k)

def st_lm():
    return r'''
;;; ---- large: masked bobs (each frame's box: h, w, the plane's bytes, its offset)
draw_lm:
	lea	BLT,a5
	move.l	drawscr,a6
	bsr	cubes
	bsr	bclear
	move.w	nbob,(a0)
	move.w	#2,$20(a5)
	move.w	#2,$22(a5)
	move.w	#8,$2e(a5)
	move.l	#$02040000,d5
	move.l	#$02070000,d6
''' + BLK_HEAD + r'''.xbb:	move.w	(a2)+,d0			; the offset
	move.w	d0,(a1)+
	move.l	2(a2),(a1)+			; (the record: the frame, y)
	move.w	8(a2),(a1)+
	move.w	(a2)+,d5			; the shift
	or.w	#$c000,d5
	move.w	d5,d6
	move.l	(a2)+,a0			; the frame: its box
	addq.l	#6,a2
	lea	0(a6,d0.w),a3
	move.w	(a0)+,d4			; h
	move.w	(a0)+,d0			; w
	swap	d4
	move.w	d0,d4
	swap	d4				; X_COUNT w, Y_COUNT h
	move.w	(a0)+,d3			; the plane's bytes
	add.w	(a0)+,a3			; the box
	subq.w	#1,d0
	lsl.w	#3,d0
	neg.w	d0
	add.w	#160,d0
	move.w	d0,$30(a5)			; DST_YINC
	move.l	a3,d2
	lea	0(a0,d3.w),a4			; the planes after the mask
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a4,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	add.w	d3,a4
	addq.l	#2,d2
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a4,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	add.w	d3,a4
	addq.l	#2,d2
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a4,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	add.w	d3,a4
	addq.l	#2,d2
	move.l	a0,$24(a5)
	movem.l	d2/d4/d5,$32(a5)
	move.l	a4,$24(a5)
	movem.l	d2/d4/d6,$32(a5)
	dbra	d7,.xbb
''' + BLK_TAIL + '\tbra\tdigits\n'

# ---------------------------------------------------------------- the A500's frame
def ami_clear(bwd, extra=''):
    return '\tbsr\tbclear\t\t\t\t; where they were: each box cleared\n' + extra

def ami_lm():
    return '''
;;; ---- large: masked bobs (each frame's box), A the mask, B the plane, C / D the screen
draw_lm:
	lea	CUSTOM,a5
	move.l	drawscr,a6
	bsr	cubes
''' + ami_clear(9) + '''	move.w	nbob,(a0)
%s	move.l	#-1,BLTAFWM(a5)
	move.w	#0,BLTBMOD(a5)
	move.w	#0,BLTAMOD(a5)
''' % bw() + BLK_HEAD + '''.xbb:	move.w	(a2)+,d0			; the offset
	move.w	d0,(a1)+
	move.l	2(a2),(a1)+			; (the record: the frame, y)
	move.w	8(a2),(a1)+
	move.w	(a2)+,d1			; the shift
	ror.w	#4,d1
	move.l	(a2)+,a0			; the frame: its box
	addq.l	#6,a2
	lea	0(a6,d0.w),a3
	move.w	(a0)+,d6			; h
	move.w	(a0)+,d0			; w
	lsl.w	#6,d6
	or.w	d0,d6				; BLTSIZE
	add.w	d0,d0
	neg.w	d0
	add.w	#40,d0				; C / D modulo
	move.w	(a0)+,d3			; the plane's bytes
	add.w	(a0)+,a3			; the box
	move.l	a3,d2
	move.l	a0,d4				; A: the mask
	move.l	d4,a4
	add.w	d3,a4
	move.l	a4,d3				; B: plane 0
	move.l	d2,d5
%s	move.w	d0,BLTCMOD(a5)
	move.w	d0,BLTDMOD(a5)
	move.w	d1,BLTCON1(a5)
	or.w	#$0fca,d1
	move.w	d1,BLTCON0(a5)
	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	move.w	-4(a0),d1			; (the plane's bytes)
	ext.l	d1
	add.l	#8000,d2
	add.l	d1,d3
	move.l	d2,d5
%s	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	add.l	#8000,d2
	add.l	d1,d3
	move.l	d2,d5
%s	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	add.l	#8000,d2
	add.l	d1,d3
	move.l	d2,d5
%s	movem.l	d2-d5,BLTCPT(a5)
	move.w	d6,BLTSIZE(a5)
	dbra	d7,.xbb
''' % (bw(), bw(), bw(), bw()) + BLK_TAIL + '\tbra\tdigits\n'

def frame_tables(ami):
    """per frame t: the shimmer's 4 rows, the highlights' light column"""
    out = 'shw:\n' + ''.join('\tdc.w\t%s\n' % ','.join(str(v) for v in L.shimmer_words(t)) for t in range(256))
    for k, f in (('sn', L.sheen_col), ('rl', L.relight_col)):
        v = [f(t) for t in range(256)]
        out += 'hlcol_%s:\n' % k + ''.join('\tdc.w\t%s\n' % ','.join(str(x) for x in v[i:i + 16]) for i in range(0, 256, 16))
    return out

VARS = ['rcnt', 'cx', 'cy', 'clev', 'cs', 'ycon', 'rlim', 'hcc', 'hlc', 'irr', 'lax', 'lbounce', 'lwob', 'br0', 'br1', 'bg0', 'bg1']
LVARS = ['irp', 'ghp', 'shp', 'cons', 'mrow', 'rrow']
VARS += ['bmodv']
BUFS = 'mbuf'


# ---------------------------------------------------------------- the A500's span rows (as built: n, the first / last
# pixel, the first word's offset, the mask row (n + 1 words), the 4 planes (n + 1 words each))
def ami_draw(kind):
    if kind == 'sp': return ami_draw_sp()
    K = kind; s = []
    bwd = 10 if kind == 'wb' else 9
    floor = ''
    s.append('\n;;; ---- large: %s\ndraw_%s:\n\tlea\tCUSTOM,a5\n\tmove.l\tdrawscr,a6\n\tbsr\tcubes\n' % (K, K) + ami_clear(bwd, floor))
    if kind == 'sh':
        s.append('\tmove.w\tt,d0\n\tlsl.w\t#3,d0\n\tlea\tshw,a3\n\tadd.w\td0,a3\n\tmove.l\ta3,shp\n')
    if kind in ('sn', 'rl'):
        s.append('\tmove.w\tt,d0\n\tadd.w\td0,d0\n\tlea\thlcol_%s,a3\n\tmove.w\t0(a3,d0.w),hlc\n' % kind)
    if kind == 'ir':
        s.append('''	move.w	t,d0
	lsr.w	#1,d0
	and.w	#127,d0
	add.w	d0,d0
	lea	irrad,a3
	move.w	0(a3,d0.w),irr
	lea	irpt,a3
	move.w	0(a3,d0.w),d0
	lea	irhw,a3
	add.w	d0,a3
	move.l	a3,irp
''')
    orx = kind == 'gh'                    # (OR: no mask needed - a run's neighbours ORed again are the same; XOR: masked)
    s.append('\tmove.w\tnbob,(a0)\n%s\tmove.l\t#-1,BLTAFWM(a5)\n\tmove.w\t#0,BLTBMOD(a5)\n\tmove.w\t#%d,BLTADAT(a5)\t\t; (A: the XOR\'s constant; opaque rows: A\'s carried word 0)\n\tmove.w\t#0,BLTBDAT(a5)\t\t\t; (B\'s carried word: 0)\n' % (bw(), 0) + BLK_HEAD +
             '''.xbb:	move.w	(a2)+,d0			; the offset
	move.w	(a2)+,d5			; the shift
	move.l	(a2)+,a0			; the frame's rows
	move.w	(a2)+,cx
	move.w	(a2)+,cy
	move.w	(a2)+,clev
	lea	0(a6,d0.w),a3
''')
    if kind == 'wb':
        s.append('\tmove.w\tcx,d1\n\tand.w\t#15,d1\n\tcmp.w\t#8,d1\n\tbhs.s\t.xc8\n\tsubq.w\t#2,d0\n.xc8:\tmove.w\td0,(a1)+\n\tmove.w\td5,cs\n')
    else: s.append('\tmove.w\td0,(a1)+\n')
    s.append('\tmove.l\ta0,(a1)+\t\t\t; (the record: the frame, y)\n\tmove.w\tcy,(a1)+\n')
    s.append('\tmovem.l\ta1/a2,-(sp)\n\tmove.w\td7,-(sp)\n\tmove.w\tcy,d0\n\tadd.w\t#139,d0\n\tmove.w\td0,ycon\n')
    if kind == 'gh': s.append('\tmove.w\tclev,d0\n\tlsl.w\t#3,d0\n\tlea\tpatt,a1\n\tadd.w\td0,a1\n\tmove.l\ta1,ghp\n')
    if kind == 'wb': s.append('\tmove.w\tclev,d0\n\tadd.w\td0,d0\n\tlea\twobt,a1\n\tadd.w\td0,a1\n')
    if kind == 'rf':
        s.append('\tmove.w\t#%d,d0\n\tsub.w\tcy,d0\n\tsub.w\tcy,d0\n\tmulu\t#40,d0\n\tlea\t0(a3,d0.l),a1\n\tmove.w\tcy,d0\n\tadd.w\t#19,d0\n\tmove.w\td0,rlim\n' % (2 * L.FLOOR - 1))
    if kind in ('sn', 'rl'):
        s.append('\tmove.w\tcx,d0\n\tlsr.w\t#4,d0\n\tsub.w\thlc,d0\n\tadd.w\t#32,d0\n\tmove.w\td0,hcc\n')
    # the cube's BLTCON0 / 1: opaque rows A (the mask row), B shifted alike; OR / XOR rows B, C, D (A a constant)
    s.append('\tmove.w\td5,d0\n\tror.w\t#4,d0\n\tmove.w\td0,d4\n')
    if orx: s.append('\tmove.w\t#$07ea,d4\t\t\t; (A a constant: no shift)\n')
    else: s.append('\tor.w\t#$0f%02x,d4\n' % (0x6a if kind == 'xo' else 0xca))
    s.append('\tswap\td4\n\tmove.w\td0,d4\n\tmove.l\td4,cons\n')
    if kind not in ('wb', 'rf', 'sh', 'sn', 'rl'): s.append('%s\tmove.l\td4,BLTCON0(a5)\n' % bw())
    s.append('\tmove.w\t#139,d7\n')
    top = '\tlea\t10(a1),a1\t\t\t\t; (the wobble: this row\'s shift)\n' if kind == 'wb' else ''
    s.append('.xrw:\n' + top + '''	move.w	(a0)+,d0			; the row's runs (0: none)
	move.w	d0,rcnt
	beq	.xem
.xrn:	move.w	(a0)+,d1			; a run: n
	move.w	(a0)+,d2			; the first pixel
	move.w	(a0)+,d3			; the last
	move.l	a3,a4
	add.w	(a0)+,a4			; the first word
	move.w	d1,d6
	addq.w	#1,d6
	add.w	d6,d6				; (n + 1 words)
	move.l	a0,a1x
	lea	0(a0,d6.w),a2			; the planes (after the mask row)
'''.replace('\tmove.l\ta0,a1x\n', '\tmove.l\ta0,mrow\n'))
    s.append('''	move.w	d6,d0				; (a0: the next row - the mask row and 4 planes)
	lsl.w	#2,d0
	add.w	d6,d0
	add.w	d0,a0
''')
    if kind == 'wb':
        l1, l2 = lab(), lab()
        s.append('''	move.w	-10(a1),d0			; (this row's shift)
	add.w	cs,d0
	bpl.s	%s
	add.w	#16,d0
	subq.l	#2,a4
	bra.s	%s
%s:	cmp.w	#16,d0
	blo.s	%s
	sub.w	#16,d0
	addq.l	#2,a4
%s:	ror.w	#4,d0
	move.w	d0,d4
	or.w	#$0fca,d4
	swap	d4
	move.w	d0,d4
	move.l	d4,cons
''' % (l1, l2, l1, l2, l2))
    if kind == 'ir':
        s.append('''	move.w	ycon,d0				; the iris: this row's half width (|y - 100| >= r: none)
	sub.w	d7,d0
	sub.w	#100,d0
	bpl.s	.xi0
	neg.w	d0
.xi0:	cmp.w	irr,d0
	bhs	.xsk
	add.w	d0,d0
	move.l	irp,a4
	move.w	0(a4,d0.w),d0			; hw
	move.l	mrow,a4
	move.w	-2(a4),d4			; the first word's offset
	lsr.w	#1,d4				; g0
	move.w	d4,-(sp)
	lsl.w	#4,d4
	add.w	d4,d2				; ca
	add.w	d4,d3
	move.w	d1,d4
	subq.w	#1,d4
	lsl.w	#4,d4
	add.w	d4,d3				; cb
	move.w	#160,d4
	sub.w	d0,d4
	sub.w	cx,d4
	add.w	#159,d0
	sub.w	cx,d0
	cmp.w	d4,d2
	bge.s	.xi1
	move.w	d4,d2
.xi1:	cmp.w	d0,d3
	ble.s	.xi2
	move.w	d0,d3
.xi2:	move.w	(sp)+,d4
	cmp.w	d3,d2
	bgt	.xsk
	move.w	d2,d0				; the clipped words g0'..g1'
	lsr.w	#4,d0
	sub.w	d0,d4
	neg.w	d4				; g0' - g0
	add.w	d4,d4
	add.w	d4,a2				; (B from the first clipped word)
	move.l	a3,a4
	add.w	d0,a4
	add.w	d0,a4				; the dest: g0'
	move.w	d3,d4
	lsr.w	#4,d4
	sub.w	d0,d4				; n' - 1
	and.w	#15,d2
	and.w	#15,d3
	lea	mbuf,a1				; the clipped mask row: built
	moveq	#-1,d0
	lsr.w	d2,d0
	moveq	#15,d2
	sub.w	d3,d2
	moveq	#-1,d3
	lsl.w	d2,d3
	tst.w	d4
	bne.s	.xj1
	and.w	d3,d0
	move.w	d0,(a1)+
	bra.s	.xj3
.xj1:	move.w	d0,(a1)+
	move.w	d4,d2
	subq.w	#2,d2
	bmi.s	.xj2
.xj4:	move.w	#-1,(a1)+
	dbra	d2,.xj4
.xj2:	move.w	d3,(a1)+
.xj3:	clr.w	(a1)+
	move.w	d1,d0				; B's modulo: (n - n') words
	subq.w	#1,d0
	sub.w	d4,d0
	add.w	d0,d0
	move.w	d4,d1
	addq.w	#1,d1				; n'
	move.l	#mbuf,mrow
	move.w	d0,bmodv
''')
    # the blit: n + 1 words, 4 lines (the planes)
    s.append('''	move.w	d1,d6
	addq.w	#1,d6				; (the words: n + 1)
	move.w	d6,d0
	add.w	d0,d0
	move.w	#8000,d2
	sub.w	d0,d2				; C / D: the next plane
	neg.w	d0				; A: the mask row again for each plane
	or.w	#$100,d6			; BLTSIZE: 4 lines
%s''' % bw())
    if kind in ('wb', 'rf', 'sh', 'sn', 'rl'): s.append('\tmove.l\tcons,BLTCON0(a5)\n')
    if kind == 'rf': s.append('\tmove.w\t#0,BLTADAT(a5)\t\t\t; (A\'s carried word: 0 again after the screen door)\n')
    if kind == 'ir': s.append('\tmove.w\tbmodv,BLTBMOD(a5)\n')
    if kind == 'gh':
        s.append('\tmove.w\tycon,d3\n\tsub.w\td7,d3\n\tand.w\t#3,d3\n\tadd.w\td3,d3\n\tmove.l\tghp,a1\n\tmove.w\t0(a1,d3.w),BLTADAT(a5)\n')
    if orx:
        s.append('''	move.w	d2,BLTCMOD(a5)
	move.w	d2,BLTDMOD(a5)
	move.l	a4,BLTCPT(a5)
	move.l	a2,BLTBPT(a5)
	move.l	a4,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
''')
    else:
        s.append('''	move.w	d0,BLTAMOD(a5)
	move.w	d2,BLTCMOD(a5)
	move.w	d2,BLTDMOD(a5)
	move.l	a4,BLTCPT(a5)
	move.l	a2,BLTBPT(a5)
	move.l	mrow,BLTAPT(a5)
	move.l	a4,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
''')
    if kind == 'ir': s.append('%s\tmove.w\t#0,BLTBMOD(a5)\n' % bw())
    if kind == 'rf':
        l = lab()
        s.append('''	cmp.w	rlim,d7				; the reflection: on the screen?
	bhi.s	%s
	move.w	#%d,d0
	sub.w	ycon,d0
	add.w	d7,d0
	and.w	#3,d0
	add.w	d0,d0
	lea	patt+64,a1
	move.w	0(a1,d0.w),d0			; the screen door: level 8, its row
	move.l	a4,d3
	sub.l	a3,d3
	add.l	(sp),d3				; (no)
'''.replace('\tadd.l\t(sp),d3\t\t\t\t; (no)\n', '\tadd.l\trrow,d3\n') % (l, 2 * L.FLOOR - 1) +
'''	move.l	cons,d4
	and.l	#$f000f000,d4
	or.l	#$07ea0000,d4			; B, C, D: D = C OR (A AND B), A the screen door (B's shift: its own)
	and.l	#$0fffffff,d4
%s	move.l	d4,BLTCON0(a5)
	move.w	d0,BLTADAT(a5)
	move.l	d3,BLTCPT(a5)
	move.l	a2,BLTBPT(a5)
	move.l	d3,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
%s:''' % (bw(), l) + '\n')
    if kind == 'sh':
        s.append('''	move.w	ycon,d0				; the highlight: plane 3 AND NOT (the mask row AND the shimmer's row)
	sub.w	d7,d0
	and.w	#3,d0
	add.w	d0,d0
	move.l	shp,a1
	move.w	0(a1,d0.w),d0
	move.l	a4,d3
	add.l	#24000,d3
	and.w	#$3f,d6
	or.w	#$40,d6
	move.l	cons,d4
	clr.w	d4				; (B: no shift)
	and.l	#$f0000000,d4
	or.l	#$0b2a0000,d4			; A, C, D: D = C AND NOT (A AND B), B a constant
%s	move.l	d4,BLTCON0(a5)
	move.w	d0,BLTBDAT(a5)
	move.l	d3,BLTCPT(a5)
	move.l	mrow,BLTAPT(a5)
	move.l	d3,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
''' % bw())
    if kind in ('sn', 'rl'):
        s.append('''	move.l	a4,d0				; the highlight: plane 3 AND NOT (the mask row AND the pattern row)
	sub.l	a3,d0
	lsr.w	#1,d0
	add.w	hcc,d0
	add.w	d0,d0
	move.w	ycon,d2
	sub.w	d7,d2
	and.w	#3,d2
	lsl.w	#7,d2
	add.w	d2,d0
	lea	hl_%s,a1
	add.w	d0,a1
	move.l	a4,d3
	add.l	#24000,d3
	and.w	#$3f,d6
	or.w	#$40,d6
	move.l	cons,d4
	clr.w	d4
	and.l	#$f0000000,d4
	or.l	#$0f2a0000,d4			; A, B, C, D: B the pattern row (no shift)
%s	move.l	d4,BLTCON0(a5)
	move.l	d3,BLTCPT(a5)
	move.l	a1,BLTBPT(a5)
	move.l	mrow,BLTAPT(a5)
	move.l	d3,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
''' % (kind, bw()))
    s.append('.xsk:\tsubq.w\t#1,rcnt\t\t\t\t; the next run\n\tbne\t.xrn\n.xem:\tlea\t40(a3),a3\n')
    if kind == 'rf': s.append('\tsub.l\t#40,rrow\n')
    s.append('''	dbra	d7,.xrw
	move.w	(sp)+,d7
	movem.l	(sp)+,a1/a2
	dbra	d7,.xbb
''' + BLK_TAIL + '\tbra\tdigits\n')
    out = ''.join(s)
    if kind == 'rf': out = out.replace('\tlea\t0(a3,d0.l),a1\n\tmove.w\tcy,d0', '\tlea\t0(a3,d0.l),a1\n\tmove.l\ta1,rrow\n\tmove.w\tcy,d0')
    return out

# ================================================================ the plain span rows (sp), precalculated: both machines
# Each frame's runs as three things, built once per screen: a header per run (all that doesn't depend on where the bob
# is), the planes' words of every run back to back (the source runs on from one blit to the next: set once a bob), and
# on the A500 the mask rows (A) back to back too. On the STE the rest comes from a table by the bob's shift and the
# run's first / last pixel (spantab: the end masks, the words, FXSR, the increments, CTRL with the skew); the blitter's
# registers written through address registers pointing at them, consecutive ones a long at a time, and the run counter
# stepped in the slot after the blit's start (register-only: the 68000 runs it while the blitter has the bus).
SPE = 20                                   # (spantab: bytes an entry)
SPV = 3 * 256 * SPE                        # (a shift's block: the entries for runs of 3+ words, of 1, of 2)
MAXW = 9                                   # (the widest run: words)
def spantab():
    """the STE's table: [shift][kind of run: 3+ words, 1, 2][first pixel][last pixel] -> in the order the run loop
    writes them: ENDMASK1:ENDMASK2, ENDMASK3:DST_XINC, SRC_YINC (4 - 2c - FXSR's 2), -8c (DST_YINC's), the destination's
    change (0 / 8: FXSR), c << 16 (X_COUNT's), CTRL:SKEW. ENDMASK1 already ANDed with ENDMASK3 where the run's words
    come to 1 (runs of 1 or 2 words, at some shifts): no test in the loop"""
    out = []
    for s in range(16):
        for v in (0, 1, 2):
            for a15 in range(16):
                for b15 in range(16):
                    A, B = a15 + s, b15 + s; c = 0; dst = 0; fx = 0
                    if B >= 16: c += 1; B -= 16
                    if A >= 16: A -= 16; c -= 1; dst = 8; fx = 1
                    em1 = 0xffff >> A; em3 = (0xffff << (15 - B)) & 0xffff
                    if v and v + c == 1: em1 &= em3
                    out += [em1, 0xffff, em3, 8, (4 - 2 * c - 2 * fx) & 0xffff, (-8 * c) & 0xffff, dst, c & 0xffff, 0,
                            0xc000 | (fx << 7) | s]
    return 'spantab:\n' + ''.join('\tdc.w\t%s\n' % ','.join('$%04x' % v for v in out[i:i + 10]) for i in range(0, len(out), 10))

def gen_sp(ami):
    if ami: return gen_sp_ami()
    """building a frame's span rows for sp: the headers (pass 1), [the A500's mask rows (pass 2)], the planes (last)"""
    hdr_st = '''	move.w	d0,d3				; (first pixel, last: within their words)
	and.w	#15,d3
	lsl.w	#4,d3
	move.w	d1,d4
	and.w	#15,d4
	add.w	d4,d3
	mulu	#%d,d3
	cmp.w	#3,d6
	bhs.s	.xh3
	move.w	d6,d4				; (runs of 1 or 2 words: their own entries)
	mulu	#256*%d,d4
	add.w	d4,d3
.xh3:	move.w	d3,(a1)+			; the table's entry for shift 0
	move.w	d6,d3
	lsl.w	#3,d3
	neg.w	d3
	add.w	#10,d3
	move.w	d3,(a1)+			; DST_YINC for c = 0: 10 - 8n
	move.w	d2,d3
	lsl.w	#3,d3
	move.w	d3,(a1)+			; the first word's offset
	move.w	d6,(a1)+
	move.w	#4,(a1)+			; X_COUNT (n), Y_COUNT (4): for c = 0
''' % (SPE, SPE)
    hdr_ami = '''	move.w	d2,d3
	add.w	d3,d3
	move.w	d3,(a1)+			; the first word's offset
	move.w	d6,d3
	addq.w	#1,d3
	add.w	d3,d3				; (n + 1 words: bytes)
	move.w	#8000,d4
	sub.w	d3,d4
	move.w	d4,(a1)+			; CMOD
	clr.w	(a1)+				; BMOD
	neg.w	d3
	move.w	d3,(a1)+			; AMOD: the mask row again
	move.w	d4,(a1)+			; DMOD
	move.w	d6,d3
	addq.w	#1,d3
	or.w	#$100,d3
	move.w	d3,(a1)+			; BLTSIZE: 4 lines of n + 1 words
'''
    masks = '''	; pass 2: the mask rows (A), back to back
	move.l	(sp),a3				; (the run list)
	move.l	4(sp),a4
	move.l	a1,4(a4)			; (the frame's mask rows)
	move.w	#139,d7
.xr3:	moveq	#0,d0
	move.b	(a3)+,d0
	move.w	d0,rcnt
	beq.s	.xn3
.xq3:	moveq	#0,d0
	move.b	(a3)+,d0
	moveq	#0,d1
	move.b	(a3)+,d1
	move.w	d1,d6
	lsr.w	#4,d6
	move.w	d0,d2
	lsr.w	#4,d2
	sub.w	d2,d6				; n - 1
	and.w	#15,d0
	and.w	#15,d1
	moveq	#-1,d4
	lsr.w	d0,d4				; the first pixel on
	moveq	#15,d3
	sub.w	d1,d3
	moveq	#-1,d1
	lsl.w	d3,d1				; the last
	tst.w	d6
	bne.s	.xm2
	and.w	d1,d4
	move.w	d4,(a1)+
	bra.s	.xm3
.xm2:	move.w	d4,(a1)+
	subq.w	#2,d6
	bmi.s	.xm4
.xm5:	move.w	#-1,(a1)+
	dbra	d6,.xm5
.xm4:	move.w	d1,(a1)+
.xm3:	clr.w	(a1)+				; (the clean word)
	subq.w	#1,rcnt
	bne.s	.xq3
.xn3:	dbra	d7,.xr3
''' if ami else ''
    return r'''
;;; ---- sp: the frames' span rows, precalculated - a header a run, then %(WHAT)s back to back
gen_lsp_sp:
	lea	frp,a6
	moveq	#%(NLF)d-1,d5
.xf:	bsr	mkboxl				; (the frame's box record, before it)
	move.l	a1,(a6)+
	addq.l	#8,a0				; (the box: for the masked bobs)
	move.w	(a0)+,d0			; the run list
	move.l	a0,a3
	add.w	d0,a0
	move.l	a1,-(sp)
	lea	rawbuf,a1
	move.w	#140*32,d0
	bsr	unpack
	move.l	(sp)+,a1
	move.l	a1,-(sp)			; (the frame's start: its streams' addresses, filled in below)
	move.l	a3,-(sp)
	addq.l	#%(FH)d,a1
	move.w	#139,d7
.xr:	moveq	#0,d0				; pass 1: the headers
	move.b	(a3)+,d0
	move.w	d0,(a1)+			; the row's runs
	move.w	d0,rcnt
	beq.s	.xnx
.xrn:	moveq	#0,d0
	move.b	(a3)+,d0			; the first pixel
	moveq	#0,d1
	move.b	(a3)+,d1			; the last
	move.w	d0,d2
	lsr.w	#4,d2				; g0
	move.w	d1,d6
	lsr.w	#4,d6
	sub.w	d2,d6
	addq.w	#1,d6				; n
%(HDR)s	subq.w	#1,rcnt
	bne	.xrn
.xnx:	dbra	d7,.xr
%(MASKS)s	; last: the planes, back to back (each plane's n words and a 0)
	move.l	(sp)+,a3
	move.l	(sp)+,a4
	move.l	a1,(a4)				; (the frame's planes)
	lea	rawbuf,a2
	move.w	#139,d7
.xr2:	moveq	#0,d0
	move.b	(a3)+,d0
	move.w	d0,rcnt
	beq.s	.xn2
.xq:	moveq	#0,d0
	move.b	(a3)+,d0
	moveq	#0,d1
	move.b	(a3)+,d1
	lsr.w	#4,d0
	lsr.w	#4,d1
	sub.w	d0,d1				; n - 1
	add.w	d0,d0
	lea	0(a2,d0.w),a4
	moveq	#3,d4
.xp:	move.l	a4,a5
	move.w	d1,d3
.xw:	move.w	(a5)+,(a1)+
	dbra	d3,.xw
	clr.w	(a1)+				; (the clean word)
	lea	16(a4),a4
	dbra	d4,.xp
	subq.w	#1,rcnt
	bne.s	.xq
.xn2:	lea	64(a2),a2
	dbra	d7,.xr2
	dbra	d5,.xf
	rts
''' % dict(NLF=L.NLF, FH=8 if ami else 4, HDR=hdr_ami if ami else hdr_st, MASKS=masks,
           WHAT='the mask rows (A) and the planes (B)' if ami else 'the planes (the source)')

def st_draw_sp():
    return r'''
;;; ---- large: sp - the span rows, precalculated (gen_lsp_sp, spantab): a blit a run, 4 lines (the planes)
draw_sp:
	lea	BLT,a5
	move.l	drawscr,a6
	bsr	cubes
	bsr	bclear
	move.w	nbob,(a0)
	move.w	#2,$20(a5)			; (SRC_XINC; DST_XINC 8 comes with ENDMASK3)
	move.w	#$0203,$3a(a5)
''' + BLK_HEAD + r'''.xbb:	move.w	(a2)+,d0			; the offset
	move.w	(a2)+,d5			; the shift
	move.l	(a2)+,a0			; the frame
	addq.l	#6,a2
	lea	0(a6,d0.w),a3
	move.w	d0,(a1)+
	move.l	a0,(a1)+			; (the record: the frame, y)
	move.w	-4(a2),(a1)+
	movem.l	a1/a2/a5/a6,-(sp)
	move.w	d7,-(sp)
	move.l	(a0)+,$24(a5)			; the source: the frame's planes, once - each blit leaves it at the next run's
	mulu	#%(SPV)d,d5
	lea	spantab,a6
	add.l	d5,a6				; (this shift's entries)
	lea	$28(a5),a5			; ENDMASK1 (-6: SRC_YINC; 4: ENDMASK3, DST_XINC; 8: DST_YINC)
	lea	$ffff8a32.w,a1			; DST (4: X_COUNT, Y_COUNT; 10: CTRL)
	move.w	#139,d7
.xrw:	move.w	(a0)+,d1			; the row's runs (0: none)
	beq.s	.xem
.xrn:	move.w	(a0)+,d2			; a run: its entry
	lea	0(a6,d2.w),a2
	move.l	(a2)+,(a5)			; ENDMASK1, ENDMASK2
	move.l	(a2)+,4(a5)			; ENDMASK3, DST_XINC
	move.w	(a2)+,-6(a5)			; SRC_YINC
	move.w	(a0)+,d0
	add.w	(a2)+,d0
	move.w	d0,8(a5)			; DST_YINC: 10 - 8 (n + c)
	move.l	a3,a4
	add.w	(a0)+,a4			; the first word
	add.w	(a2)+,a4			; (+8 where its first pixel is in the next word)
	move.l	a4,(a1)				; DST
	move.l	(a0)+,d4
	add.l	(a2)+,d4
	move.l	d4,4(a1)			; X_COUNT (n + c), Y_COUNT (4)
	move.w	(a2),10(a1)			; CTRL (BUSY, HOG) and SKEW (FXSR, the shift): go
	subq.w	#1,d1				; (register-only: in the slot after the start, while the blitter has the bus)
	bne.s	.xrn
.xem:	lea	160(a3),a3
	dbra	d7,.xrw
	move.w	(sp)+,d7
	movem.l	(sp)+,a1/a2/a5/a6
	dbra	d7,.xbb
''' % dict(SPV=SPV) + BLK_TAIL + '\tbra\tdigits\n'

def gen_sp_ami():
    """the A500's sp frames: the runs sorted by their words: a group a width, its modulos and BLTSIZE once, then each
    run's offset (row x 40 + its first word x 2); the mask rows (A) and the planes (B) back to back in the same order.
    The order the runs are drawn in doesn't change the picture: each only touches its own pixels"""
    def scan(tag, body):
        return ('\tmove.l\t(sp),a3\t\t\t\t; (the run list)\n\tmoveq\t#0,d7\t\t\t\t; (the row)\n'
                '.r%(T)s:\tmoveq\t#0,d0\n\tmove.b\t(a3)+,d0\n\tmove.w\td0,rcnt\n\tbeq\t.n%(T)s\n'
                '.q%(T)s:\tmoveq\t#0,d0\n\tmove.b\t(a3)+,d0\t\t\t; the first pixel\n\tmoveq\t#0,d1\n\tmove.b\t(a3)+,d1\t\t\t; the last\n'
                '\tmove.w\td1,d6\n\tlsr.w\t#4,d6\n\tmove.w\td0,d2\n\tlsr.w\t#4,d2\t\t\t\t; g0\n\tsub.w\td2,d6\n\taddq.w\t#1,d6\t\t\t\t; n\n'
                '\tcmp.w\td4,d6\n\tbne\t.s%(T)s\n%(BODY)s.s%(T)s:\tsubq.w\t#1,rcnt\n\tbne\t.q%(T)s\n'
                '.n%(T)s:\taddq.w\t#1,d7\n\tcmp.w\t#140,d7\n\tblo\t.r%(T)s\n') % dict(T=tag, BODY=body)
    hdr = ('\tmove.w\td7,d3\n\tmulu\t#40,d3\n\tadd.w\td2,d3\n\tadd.w\td2,d3\n\tmove.w\td3,(a1)+\t\t\t; the offset\n'
           '\taddq.w\t#1,d5\n')
    mask = ('\tand.w\t#15,d0\n\tand.w\t#15,d1\n\tmoveq\t#-1,d3\n\tlsr.w\td0,d3\t\t\t\t; the first pixel on\n'
            '\tmoveq\t#15,d0\n\tsub.w\td1,d0\n\tmoveq\t#-1,d1\n\tlsl.w\td0,d1\t\t\t\t; the last\n'
            '\tcmp.w\t#1,d6\n\tbne.s\t.xm2\n\tand.w\td1,d3\n\tmove.w\td3,(a1)+\n\tbra.s\t.xm3\n'
            '.xm2:\tmove.w\td3,(a1)+\n\tmove.w\td6,d0\n\tsubq.w\t#3,d0\n\tbmi.s\t.xm4\n'
            '.xm5:\tmove.w\t#-1,(a1)+\n\tdbra\td0,.xm5\n.xm4:\tmove.w\td1,(a1)+\n.xm3:\tclr.w\t(a1)+\t\t\t\t; (the clean word)\n')
    planes = ('\tmove.w\td7,d0\n\tlsl.w\t#6,d0\n\tlea\trawbuf,a4\n\tadd.w\td0,a4\n\tadd.w\td2,a4\n\tadd.w\td2,a4\n'
              '\tmoveq\t#3,d3\n.xp:\tmove.l\ta4,a5\n\tmove.w\td6,d1\n\tsubq.w\t#1,d1\n.xw:\tmove.w\t(a5)+,(a1)+\n\tdbra\td1,.xw\n'
              '\tclr.w\t(a1)+\t\t\t\t; (the clean word)\n\tlea\t16(a4),a4\n\tdbra\td3,.xp\n')
    return ('''
;;; ---- sp (A500): the frames' span rows, precalculated - by width: a group's header and its runs' offsets, the mask rows
;;;      (A) and the planes (B) back to back in the same order
gen_lsp_sp:
	lea	frp,a6
	moveq	#%(NLF)d-1,d5
.xf:	bsr	mkboxl				; (the frame's box record, before it)
	move.l	a1,(a6)+
	addq.l	#8,a0				; (the box: for the masked bobs)
	move.w	(a0)+,d0			; the run list
	move.l	a0,a3
	add.w	d0,a0
	move.l	a1,-(sp)
	lea	rawbuf,a1
	move.w	#140*32,d0
	bsr	unpack
	move.l	(sp)+,a1
	move.w	d5,-(sp)
	move.l	a1,-(sp)			; (the frame: its streams' addresses filled in below)
	move.l	a3,-(sp)
	addq.l	#8,a1
	moveq	#1,d4				; pass 1: the groups, width by width
.xg1:	move.l	a1,a2				; (the group's header: kept if it has runs)
	lea	14(a1),a1
	moveq	#0,d5
''' % dict(NLF=L.NLF) + scan('1', hdr) + '''	tst.w	d5
	bne.s	.xgh
	move.l	a2,a1				; (none this width)
	bra.s	.xgn
.xgh:	move.w	d5,(a2)+			; the runs
	move.w	d4,d0
	addq.w	#1,d0
	add.w	d0,d0				; (n + 1 words: bytes)
	move.w	#8000,d1
	sub.w	d0,d1
	move.w	d1,(a2)+			; CMOD
	clr.w	(a2)+				; BMOD
	move.w	d0,d2
	neg.w	d2
	move.w	d2,(a2)+			; AMOD: the mask row again
	move.w	d1,(a2)+			; DMOD
	move.w	d4,d1
	addq.w	#1,d1
	or.w	#$100,d1
	move.w	d1,(a2)+			; BLTSIZE: 4 lines of n + 1 words
	move.w	d0,(a2)+			; (A: on to the next mask row)
.xgn:	addq.w	#1,d4
	cmp.w	#%(MW)d,d4
	blo	.xg1
	clr.w	(a1)+				; (the end)
	move.l	4(sp),a4			; pass 2: the mask rows
	move.l	a1,4(a4)
	moveq	#1,d4
.xg2:
''' % dict(MW=MAXW + 1) + scan('2', mask) + '''	addq.w	#1,d4
	cmp.w	#%(MW)d,d4
	blo	.xg2
	move.l	4(sp),a4			; pass 3: the planes
	move.l	a1,(a4)
	moveq	#1,d4
.xg3:
''' % dict(MW=MAXW + 1) + scan('3', planes) + '''	addq.w	#1,d4
	cmp.w	#%(MW)d,d4
	blo	.xg3
	addq.l	#8,sp
	move.w	(sp)+,d5
	dbra	d5,.xf
	rts
''' % dict(MW=MAXW + 1))

def ami_draw_sp():
    return ('''
;;; ---- large: sp - the span rows, precalculated (gen_lsp_sp): A the mask rows, B the planes (both running on from one
;;;      blit to the next), C / D the screen; a blit a run, 4 lines (the planes)
draw_sp:
	lea	CUSTOM,a5
	move.l	drawscr,a6
	bsr	cubes
''' + ami_clear(9) + '''	move.w	nbob,(a0)
%s	move.l	#-1,BLTAFWM(a5)
	move.w	#0,BLTADAT(a5)			; (A's carried word 0)
	move.w	#0,BLTBDAT(a5)			; (B's carried word 0)
''' % bw() + BLK_HEAD + '''.xbb:	move.w	(a2)+,d0			; the offset
	move.w	(a2)+,d5			; the shift
	move.l	(a2)+,a0			; the frame
	addq.l	#6,a2
	lea	0(a6,d0.w),a3
	move.w	d0,(a1)+
	move.l	a0,(a1)+			; (the record: the frame, y)
	move.w	-4(a2),(a1)+
	movem.l	a1/a2/a5,-(sp)
	move.w	d7,-(sp)
	move.w	d5,d0				; BLTCON0 / 1: A and B shifted alike, D = A ? B : C
	ror.w	#4,d0
	move.w	d0,d4
	or.w	#$0fca,d4
	swap	d4
	move.w	d0,d4
%s	move.l	d4,BLTCON0(a5)
	move.l	(a0)+,BLTBPT(a5)		; B: the frame's planes, once - each blit leaves it at the next run's
	move.l	(a0)+,a1			; (A: the mask rows)
	lea	BLTCPT(a5),a5			; (0: CPT, 8: APT, 12: DPT, 16: BLTSIZE, 24: CMOD BMOD, 28: AMOD DMOD; -$46: DMACONR)
.xgr:	move.w	(a0)+,d1			; a group: its runs (0: the end), all n words wide
	beq.s	.xge
	move.l	(a0)+,d2			; CMOD, BMOD
	move.l	(a0)+,d3			; AMOD, DMOD
	move.w	(a0)+,d6			; BLTSIZE
	move.w	(a0)+,d7			; (A: on to the next mask row)
	btst	#6,-$46(a5)
.xw0:	btst	#6,-$46(a5)
	bne.s	.xw0
	move.l	d2,24(a5)			; the modulos: once a group
	move.l	d3,28(a5)
	subq.w	#1,d1
.xrn:	move.l	a3,a4
	add.w	(a0)+,a4			; a run: its first word
	btst	#6,-$46(a5)
.xw:	btst	#6,-$46(a5)			; (the last blit done)
	bne.s	.xw
	move.l	a4,(a5)				; C
	move.l	a1,8(a5)			; A
	move.l	a4,12(a5)			; D
	move.w	d6,16(a5)			; go
	add.w	d7,a1				; (while it runs: the next mask row)
	dbra	d1,.xrn
	bra.s	.xgr
.xge:
	lea	-BLTCPT(a5),a5
	move.w	(sp)+,d7
	movem.l	(sp)+,a1/a2/a5
	dbra	d7,.xbb
''' % bw() + BLK_TAIL + '\tbra\tdigits\n')

# ---------------------------------------------------------------- where the cubes were: each one's own box cleared
def clear_code(ami):
    """each frame has a 12-byte record before it: its box (from the file's for the large, found in the mask for the
    small); each cube drawn leaves a record (its offset, its frame, its y), and two frames later only that box is
    cleared (the reflection's too). The A500: the blitter clears planes 0-2 (D only: every other bus cycle its own),
    the 68000 plane 3 in the cycles between - a third of its rows while each blit runs"""
    H, BWD = C.KIND['sm']['H'], C.KIND['sm']['BWD']
    if ami:
        wbox = r'''
;;; the box record (d0 r0, d1 r1, d2 g0, d3 its words; a1 on): r0, the box's offset, BLTSIZE, D's modulo, a third of
;;; its rows (the 68000's share a blit), the words x 4 (the 68000's row routine)
wbox:	move.w	d0,(a1)+
	move.w	d0,d4
	mulu	#40,d4
	add.w	d2,d4
	add.w	d2,d4
	move.w	d4,(a1)+
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,d4
	lsl.w	#6,d4
	or.w	d3,d4
	move.w	d4,(a1)+
	moveq	#40,d4
	sub.w	d3,d4
	sub.w	d3,d4
	move.w	d4,(a1)+
	move.w	d1,d4
	mulu	#85,d4
	lsr.w	#8,d4
	move.w	d4,(a1)+
	move.w	d3,d4
	lsl.w	#2,d4
	move.w	d4,(a1)+
	rts
'''
    else:
        wbox = r'''
;;; the box record (d0 r0, d1 r1, d2 g0, d3 its words; a1 on): r0, the box's offset, DST_YINC, X_COUNT, Y_COUNT, 0
wbox:	move.w	d0,(a1)+
	move.w	d0,d4
	mulu	#160,d4
	move.w	d2,d5
	lsl.w	#3,d5
	add.w	d5,d4
	move.w	d4,(a1)+
	move.w	d3,d4
	lsl.w	#3,d4
	neg.w	d4
	add.w	#162,d4
	move.w	d4,(a1)+
	move.w	d3,d4
	lsl.w	#2,d4
	move.w	d4,(a1)+
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,(a1)+
	clr.w	(a1)+
	rts
'''
    common = wbox + r'''
;;; a large frame's record (a0: its box in the file - rows r0, r1, columns g0, g1; a1 on): the words g0 .. g1 + 1 (the
;;; shift spills), the wobble one more
mkboxl:	movem.l	d0-d5,-(sp)
	movem.w	(a0),d0-d3
	sub.w	d2,d3
	addq.w	#2,d3
	add.w	lwob,d3
	bsr	wbox
	movem.l	(sp)+,d0-d5
	rts

;;; a small frame's record, before it (a3: its mask, %(H)d rows of %(BWD)d words): the rows and words with a pixel
mkboxs:	movem.l	d0-d7/a1/a3,-(sp)
	lea	-12(a3),a1
	moveq	#-1,d0				; (the first row: none yet)
	moveq	#0,d1
	moveq	#0,d6				; (the words with a pixel: a bit each)
	moveq	#0,d7
.xr:	moveq	#0,d5
	moveq	#0,d2
.xw:	tst.w	(a3)+
	beq.s	.xn
	bset	d2,d6
	moveq	#1,d5
.xn:	addq.w	#1,d2
	cmp.w	#%(BWD)d,d2
	blo.s	.xw
	tst.w	d5
	beq.s	.xe
	tst.w	d0
	bpl.s	.xs
	move.w	d7,d0
.xs:	move.w	d7,d1
.xe:	addq.w	#1,d7
	cmp.w	#%(H)d,d7
	blo.s	.xr
	tst.w	d0
	bpl.s	.xf
	moveq	#0,d0				; (an empty frame: a word, a row)
	moveq	#0,d1
	moveq	#1,d6
.xf:	moveq	#0,d2
.xg0:	btst	d2,d6
	bne.s	.xg1
	addq.w	#1,d2
	bra.s	.xg0
.xg1:	moveq	#%(BWD1)d,d3
.xg2:	btst	d3,d6
	bne.s	.xg3
	subq.w	#1,d3
	bra.s	.xg2
.xg3:	sub.w	d2,d3
	addq.w	#2,d3
	cmp.w	#%(BWD)d,d3
	bls.s	.xg4
	moveq	#%(BWD)d,d3
.xg4:	bsr	wbox
	movem.l	(sp)+,d0-d7/a1/a3
	rts
''' % dict(H=H, BWD=BWD, BWD1=BWD - 1)
    if not ami:
        return common + r'''
;;; ---- where this buffer's cubes were (a0: their count, a1: their records - offset, frame, y): each box cleared, a
;;;      blit (the 4 planes interleaved: X_COUNT 4 x its words); the reflection's too
bclear:	moveq	#-1,d0
	move.w	d0,$28(a5)
	move.l	d0,$2a(a5)
	move.w	#$0000,$3a(a5)			; HOP 0, OP 0: clear
	move.w	#2,$2e(a5)
	move.w	(a0),d7
	beq.s	.xd
	movem.l	a0/a1,-(sp)
	subq.w	#1,d7
.xl:	move.l	a6,a3
	add.w	(a1)+,a3			; the cube's place
	move.l	(a1)+,a4
	lea	-12(a4),a4			; its frame's record
	move.w	(a1)+,d6			; y
	move.w	(a4)+,d5			; r0
	move.l	a3,d4
	add.w	(a4)+,a3			; the box
	move.w	(a4)+,$30(a5)			; DST_YINC
	move.l	a3,$32(a5)
	move.l	(a4),$36(a5)			; X_COUNT, Y_COUNT
	move.w	#$c000,$3c(a5)			; go (HOG: the 68000 waits)
	tst.w	lbounce
	bne.s	.xrf
.xn:	dbra	d7,.xl
	movem.l	(sp)+,a0/a1
.xd:	rts
.xrf:	move.w	#%(R)d,d0			; the reflection: rows 2 floor - 1 - y - r1 .. min(199, 2 floor - 1 - y - r0)
	sub.w	d6,d0
	sub.w	d5,d0
	move.w	d0,d2
	sub.w	2(a4),d2
	addq.w	#1,d2				; (its top row)
	cmp.w	#199,d2
	bgt.s	.xn
	cmp.w	#199,d0
	ble.s	.xa
	move.w	#199,d0
.xa:	sub.w	d2,d0
	addq.w	#1,d0				; (its rows)
	sub.w	d6,d2
	sub.w	d5,d2
	muls	#160,d2
	move.l	d4,a3
	add.w	-4(a4),a3
	add.l	d2,a3
	move.l	a3,$32(a5)
	move.w	(a4),$36(a5)
	move.w	d0,$38(a5)
	move.w	#$c000,$3c(a5)
	bra.s	.xn
''' % dict(R=2 * L.FLOOR - 1)
    rows = ''
    for n in range(1, 11):
        rows += 'crow%d:\tsubq.w\t#1,d1\n\tbmi.s\t.xx\n.xl:\t' % n + '\tmove.l\td0,(a0)+\n' * (n // 2) + ('\tmove.w\td0,(a0)+\n' if n & 1 else '') + \
                '\tadd.w\td3,a0\n\tdbra\td1,.xl\n.xx:\trts\n'
    wt = lambda l: '\tbtst\t#6,DMACONR(a5)\n%s:\tbtst\t#6,DMACONR(a5)\n\tbne.s\t%s\n' % (l, l)
    return common + r'''
;;; ---- where this buffer's cubes were (a0: their count, a1: their records - offset, frame, y): each box cleared - the
;;;      blitter planes 0, 1, 2 (D only), the 68000 plane 3 a third at a time while each runs; the reflection's too
bclear:	move.w	(a0),d7
	beq	.xd
	movem.l	a0/a1,-(sp)
	subq.w	#1,d7
	moveq	#0,d0
''' + wt('.xw0') + r'''	move.l	#$01000000,BLTCON0(a5)		; D only: clear
.xl:	move.l	a6,a3
	add.w	(a1)+,a3			; the cube's place
	move.l	a3,cplace
	move.l	(a1)+,a4
	lea	-12(a4),a4			; its frame's record
	move.w	(a1)+,d6			; y
	move.w	(a4)+,d5			; r0
	add.w	(a4)+,a3			; the box
	move.w	(a4),d2				; BLTSIZE
	move.w	2(a4),d3			; D's modulo
	move.w	4(a4),d4			; (the 68000's rows a blit)
	move.w	6(a4),d1
	lea	crowt,a2
	move.l	0(a2,d1.w),a2			; (its row routine)
	bsr	clrbox
	tst.w	lbounce
	bne.s	.xrf
.xn:	dbra	d7,.xl
''' + wt('.xw1') + r'''	movem.l	(sp)+,a0/a1
.xd:	rts
.xrf:	move.w	#%(R)d,d1			; the reflection: rows 2 floor - 1 - y - r1 .. min(199, 2 floor - 1 - y - r0)
	sub.w	d6,d1
	sub.w	d5,d1
	move.w	(a4),d2
	lsr.w	#6,d2				; (h)
	move.w	d1,d4
	sub.w	d2,d4
	addq.w	#1,d4				; (its top row)
	cmp.w	#199,d4
	bgt.s	.xn
	cmp.w	#199,d1
	ble.s	.xa
	move.w	#199,d1
.xa:	sub.w	d4,d1
	addq.w	#1,d1				; (its rows)
	sub.w	d6,d4
	sub.w	d5,d4
	muls	#40,d4
	move.l	cplace,a3
	add.w	-2(a4),a3
	add.l	d4,a3
	move.w	d1,d2
	lsl.w	#6,d2
	move.w	(a4),d4
	and.w	#63,d4
	or.w	d4,d2				; BLTSIZE
	move.w	d1,d4
	mulu	#85,d4
	lsr.w	#8,d4
	bsr	clrbox
	bra.s	.xn

;;; a box (a3, d2 BLTSIZE, d3 D's modulo, d4 the 68000's rows a blit, a2 its row routine; d0 0): the blitter planes
;;; 0-2, between them the 68000 plane 3
clrbox:
''' % dict(R=2 * L.FLOOR - 1) + wt('.xw0') + r'''	move.w	d3,BLTDMOD(a5)
	move.l	a3,BLTDPT(a5)
	move.w	d2,BLTSIZE(a5)			; plane 0
	lea	24000(a3),a0			; (the 68000: plane 3)
	move.w	d4,d1
	jsr	(a2)
''' + wt('.xw1') + r'''	lea	8000(a3),a3
	move.l	a3,BLTDPT(a5)
	move.w	d2,BLTSIZE(a5)			; plane 1
	move.w	d4,d1
	jsr	(a2)
''' + wt('.xw2') + r'''	lea	8000(a3),a3
	move.l	a3,BLTDPT(a5)
	move.w	d2,BLTSIZE(a5)			; plane 2
	move.w	d2,d1
	lsr.w	#6,d1
	sub.w	d4,d1
	sub.w	d4,d1				; (the rest of plane 3)
	jmp	(a2)

cplace:	dc.l	0
crowt:	dc.l	crow1,''' + ','.join('crow%d' % n for n in range(1, 11)) + '\n' + rows
