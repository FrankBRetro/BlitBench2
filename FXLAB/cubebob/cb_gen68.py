"""CUBEBOB: the 68000 code both machines share - before each screen, its data built from the packed frames: the
masked bobs' frames (the mask the 4 planes ORed, each plane, each row padded where the bobs shift), or the span rows
(each row's first and last pixel found, its record and words), then the path table: for every frame and cube its
screen offset, its shift (the STE's SKEW and BUSY+HOG; the A500's BLTCON0/1) and its frame's address - so a frame
only streams them into the blitter. (C) 2026 Francis C Bullen - MIT licence"""
import cb_data as C

def entry(ami): return 10 if ami else 8

def code(ami):
    K = C.KIND; s = []
    s.append(UNPACK)
    for kind in ('sm',):
        k = K[kind]; W, H, PLB = k['W'], k['H'], k['PLB']
        pad = ('\tclr.w\t%d(a4)\n\tclr.w\t(a4)+\n\tclr.w\t%d(a5)\n\tclr.w\t(a5)+\n\tclr.w\t(a3)+\n' % (PLB, PLB)) if k['pad'] else ''
        s.append(GM % dict(K=kind, W1=W - 1, W2=2 * W, W4=4 * W, W6=6 * W, H1=H - 1, PLB=PLB, PLB3=3 * PLB, PLB5=5 * PLB,
                           RAWW=H * 4 * W, PAD=pad))
    if ami:
        rec = '''	move.w	d3,d1
	or.w	#$100,d1			; BLTSIZE: 4 lines (the planes), n words
	move.w	d1,(a1)+
	move.w	d2,d1
	add.w	d1,d1
	move.w	d1,(a1)+			; the first word's offset
	move.w	#4000,d1
	sub.w	d3,d1
	add.w	d1,d1
	move.w	d1,(a1)+			; C / D modulo: 8000 - 2n (the next plane)
	move.w	d4,(a1)+			; BLTAFWM, BLTALWM
	move.w	d0,(a1)+
'''
    else:
        rec = '''	move.w	d3,(a1)+			; X_COUNT: n
	move.w	d2,d1
	lsl.w	#3,d1
	move.w	d1,(a1)+			; the first column's offset
	move.w	d3,d1
	subq.w	#1,d1
	lsl.w	#3,d1
	neg.w	d1
	addq.w	#2,d1
	move.w	d1,(a1)+			; DST_YINC: 2 - 8(n - 1) (the next plane)
	cmp.w	#1,d3
	bne.s	.xn1
	and.w	d0,d4				; (one column: ENDMASK1 only)
	move.w	d4,d0
.xn1:	move.w	d4,(a1)+			; ENDMASK1, ENDMASK3
	move.w	d0,(a1)+
'''
    if ami:
        offx = '\tadd.w\td1,d1\n'; rowb = 40
        wsm = '\tand.w\t#15,d1\n\tror.w\t#4,d1\n\tmove.w\td1,d0\n\tor.w\t#$0fca,d0\n\tmove.w\td0,(a1)+\n\tmove.w\td1,(a1)+\n'
        wlg = '\tmove.l\t#$0fca0000,(a1)+\n'
    else:
        offx = '\tlsl.w\t#3,d1\n'; rowb = 160
        wsm = '\tand.w\t#15,d1\n\tor.w\t#$c000,d1\n\tmove.w\td1,(a1)+\n'
        wlg = '\tmove.w\t#$c000,(a1)+\n'
    s.append(POS[:POS.index('pos_lg:')] % dict(OFFX=offx, ROWB=rowb, WSM=wsm, WLG=wlg, MAXS=K['sm']['maxn']))
    s.append(GEN % dict(WB=C.KINDIDX.index('wb'), RF=C.KINDIDX.index('rf'), LM=C.KINDIDX.index('lm'), SP=C.KINDIDX.index('sp')))
    import cb_lasm as A
    s.append(A.gen(ami) + A.pos_large(ami) + A.clear_code(ami))
    return ''.join(s)

def data():
    return ('sintab:\n' + ''.join('\tdc.w\t%s\n' % ','.join(str(v) for v in C.SIN[i:i + 16]) for i in range(0, 256, 16)) +
            'lxs:\tdc.w\t%s\n' % ','.join(str(v) for v in C.LXS))

UNPACK = r'''
;;; ---- the packed words unpacked (a0 on, a1 on, d0 words): $8000 + n: n zero words; n: n words follow
unpack:	move.w	(a0)+,d1
	bmi.s	.xz
	sub.w	d1,d0
	subq.w	#1,d1
.xl:	move.w	(a0)+,(a1)+
	dbra	d1,.xl
	bra.s	.xc
.xz:	and.w	#$7fff,d1
	sub.w	d1,d0
	subq.w	#1,d1
.xzl:	clr.w	(a1)+
	dbra	d1,.xzl
.xc:	tst.w	d0
	bne.s	unpack
	rts
'''

GM = r'''
;;; ---- masked bobs' frames (%(K)s): each frame its mask (the planes ORed), then its 4 planes; a0 the packed, a1 on
gm_%(K)s:	lea	frp,a6
	move.w	nfr,d5
	subq.w	#1,d5
.xf:	lea	12(a1),a1			; (the frame's box record, before it)
	move.l	a1,(a6)+
	move.l	a1,-(sp)
	lea	rawbuf,a1
	move.w	#%(RAWW)d,d0
	bsr	unpack
	move.l	(sp)+,a1
	lea	rawbuf,a2
	move.l	a1,a3				; the mask
	lea	%(PLB)d(a1),a4			; planes 0, 1
	move.l	a1,a5
	add.l	#%(PLB3)d,a5			; planes 2, 3
	move.w	#%(H1)d,d7
.xr:	moveq	#%(W1)d,d6
.xg:	move.w	(a2),d0
	move.w	%(W2)d(a2),d1
	move.w	%(W4)d(a2),d2
	move.w	%(W6)d(a2),d3
	addq.l	#2,a2
	move.w	d1,%(PLB)d(a4)
	move.w	d0,(a4)+
	move.w	d3,%(PLB)d(a5)
	move.w	d2,(a5)+
	or.w	d1,d0
	or.w	d2,d0
	or.w	d3,d0
	move.w	d0,(a3)+
	dbra	d6,.xg
%(PAD)s	lea	%(W6)d(a2),a2
	dbra	d7,.xr
	move.l	a1,a3
	bsr	mkboxs
	add.l	#%(PLB5)d,a1
	dbra	d5,.xf
	rts
'''

GSP = r'''
;;; ---- span rows: each row its first and last pixel (the planes ORed), its record, its words plane after plane
gsp:	lea	frp,a6
	move.w	nfr,d5
	subq.w	#1,d5
.xf:	move.l	a1,(a6)+
	move.l	a1,-(sp)
	lea	rawbuf,a1
	move.w	#140*32,d0
	bsr	unpack
	move.l	(sp)+,a1
	lea	rawbuf,a2
	move.w	#139,d7
.xr:	lea	orbuf,a3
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
	moveq	#0,d2				; the first column with a pixel
	move.l	a3,a4
.xg0:	tst.w	(a4)+
	bne.s	.xf0
	addq.w	#1,d2
	cmp.w	#8,d2
	blo.s	.xg0
	clr.w	(a1)+				; (none: an empty row)
	bra	.xnx
.xf0:	moveq	#7,d3				; the last
	lea	16(a3),a4
.xg1:	tst.w	-(a4)
	bne.s	.xf1
	subq.w	#1,d3
	bra.s	.xg1
.xf1:	move.w	d2,d0				; the first pixel: the first column's leading zeros
	add.w	d0,d0
	move.w	0(a3,d0.w),d0
	moveq	#0,d1
.xlz:	tst.w	d0
	bmi.s	.xld
	add.w	d0,d0
	addq.w	#1,d1
	bra.s	.xlz
.xld:	moveq	#-1,d4
	lsr.w	d1,d4				; (the first mask)
	move.w	d3,d0				; the last pixel: the last column's trailing zeros
	add.w	d0,d0
	move.w	0(a3,d0.w),d0
	moveq	#0,d1
.xtz:	btst	#0,d0
	bne.s	.xtd
	lsr.w	#1,d0
	addq.w	#1,d1
	bra.s	.xtz
.xtd:	moveq	#-1,d0
	lsl.w	d1,d0				; (the last mask)
	sub.w	d2,d3
	addq.w	#1,d3				; n: the columns
%(REC)s	move.w	d2,d1				; the words: plane after plane, columns g0..g1
	add.w	d1,d1
	lea	0(a2,d1.w),a4
	moveq	#3,d6
.xp:	move.l	a4,a5
	move.w	d3,d1
	subq.w	#1,d1
.xw:	move.w	(a5)+,(a1)+
	dbra	d1,.xw
	lea	16(a4),a4
	dbra	d6,.xp
.xnx:	lea	64(a2),a2			; the next row (4 planes of 8 words)
	dbra	d7,.xr
	dbra	d5,.xf
	rts
'''

POS = r'''
;;; ---- the path table (a1 on): every frame t, every cube k - its offset, its shift, its frame's address
pos_sm:	moveq	#0,d6				; t
.xt:	moveq	#0,d7				; k
.xk:	lea	sintab,a2
	move.w	d6,d0				; r = 160 + 96 sin((3t + 32k) & 255) >> 14
	mulu	#3,d0
	move.w	d7,d1
	lsl.w	#5,d1
	add.w	d1,d0
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#96,d0
	asr.l	#8,d0
	asr.l	#6,d0
	add.w	#160,d0
	move.w	d0,d5
	move.w	d6,d0				; a = (2t + 97k) & 255
	add.w	d0,d0
	move.w	d7,d1
	mulu	#97,d1
	add.w	d1,d0
	and.w	#255,d0
	move.w	d0,d4
	add.w	#64,d0				; x = 128 + (112 cos a >> 14) r >> 8
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#112,d0
	asr.l	#8,d0
	asr.l	#6,d0
	muls	d5,d0
	asr.l	#8,d0
	add.w	#128,d0
	move.w	d0,d3
	move.w	d4,d0				; y = 65 + (65 sin a >> 14) r >> 8
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#65,d0
	asr.l	#8,d0
	asr.l	#6,d0
	muls	d5,d0
	asr.l	#8,d0
	add.w	#65,d0
	mulu	#%(ROWB)d,d0
	move.w	d3,d1
	lsr.w	#4,d1
%(OFFX)s	add.w	d1,d0
	move.w	d0,(a1)+			; the offset
	move.w	d3,d1
%(WSM)s	move.w	d7,d0				; the frame: (t + 5k) & 63, forwards then back
	mulu	#5,d0
	add.w	d6,d0
	and.w	#63,d0
	cmp.w	#33,d0
	blo.s	.xf
	neg.w	d0
	add.w	#64,d0
.xf:	lsl.w	#2,d0
	lea	frp,a3
	move.l	0(a3,d0.w),(a1)+		; its mask's address
	addq.w	#1,d7
	cmp.w	#%(MAXS)d,d7
	blo	.xk
	addq.w	#1,d6
	cmp.w	#256,d6
	blo	.xt
	rts

pos_lg:	moveq	#0,d6
.xt:	moveq	#0,d7
.xk:	lea	sintab,a2
	move.w	d6,d0				; y = 30 + 30 sin((2t + 40k) & 255) >> 14
	add.w	d0,d0
	move.w	d7,d1
	mulu	#40,d1
	add.w	d1,d0
	and.w	#255,d0
	add.w	d0,d0
	move.w	0(a2,d0.w),d0
	muls	#30,d0
	asr.l	#8,d0
	asr.l	#6,d0
	add.w	#30,d0
	mulu	#%(ROWB)d,d0
	lea	lxs,a2
	move.w	d7,d1
	add.w	d1,d1
	move.w	0(a2,d1.w),d1
	lsr.w	#4,d1
%(OFFX)s	add.w	d1,d0
	move.w	d0,(a1)+
%(WLG)s	move.w	d6,d0				; the frame: (t / 2 + 7k) & 31, forwards then back
	lsr.w	#1,d0
	move.w	d7,d1
	mulu	#7,d1
	add.w	d1,d0
	and.w	#31,d0
	cmp.w	#17,d0
	blo.s	.xf
	neg.w	d0
	add.w	#32,d0
.xf:	lsl.w	#2,d0
	lea	frp,a3
	move.l	0(a3,d0.w),(a1)+
	addq.w	#1,d7
	cmp.w	#%(MAXL)d,d7
	blo	.xk
	addq.w	#1,d6
	cmp.w	#256,d6
	blo	.xt
	rts
'''

GEN = r'''
;;; ---- a screen's data: its frames (after the path table), then the path table
gen_screen:
	clr.w	lbounce
	clr.w	lwob
	move.l	work,a1			; the frames at work, the path table at ptab
	move.l	srcp,a0
	move.w	kind,d0
	bne.s	.xl
	bsr	gm_sm
	move.l	ptab,a1
	bra	pos_sm
.xl:	clr.w	lbounce				; the large cube: its paths' shape
	clr.w	lwob
	move.w	#88,lax
	cmp.w	#%(WB)d,d0
	bne.s	.x1
	move.w	#80,lax
	move.w	#1,lwob
.x1:	cmp.w	#%(RF)d,d0
	bne.s	.x2
	move.w	#1,lbounce
.x2:	cmp.w	#%(LM)d,d0
	beq.s	.xlm
	cmp.w	#%(SP)d,d0
	bne.s	.xg1
	bsr	gen_lsp_sp
	bra.s	.xg2
.xg1:	bsr	gen_lsp
.xg2:
	move.l	ptab,a1
	bra	pos_lg
.xlm:	bsr	gen_lm
	move.l	ptab,a1
	bra	pos_lg
'''


# ---------------------------------------------------------------- the bench: the stages, the counts, the results text
HOLD = 100                     # each stage's count held and timed: 100 VBLs (2 s) - its frames counted
NAMES = {(25, 'sm'): 'SEE-THROUGH 64X70 MASK', (27, 'sm'): 'INSIDE OUT 64X70 MASK',
         (28, 'sm'): 'THREE RAILS 64X70 MASK', (29, 'sm'): 'TORUS 64X70 MASK',
         (24, 'sp'): 'CUBE 128X140 SPANS', (24, 'lm'): 'CUBE 128X140 MASK', (30, 'sp'): 'FRUSTUM 128X140 SPANS',
         (30, 'lm'): 'FRUSTUM 128X140 MASK', (29, 'sp'): 'TORUS 128X140 SPANS', (29, 'lm'): 'TORUS 128X140 MASK', (24, 'gh'): 'SPANS: GHOST (OR)',
         (24, 'wb'): 'SPANS: WOBBLE', (24, 'xo'): 'SPANS: XOR', (24, 'rf'): 'SPANS: REFLECTION',
         (24, 'ir'): 'SPANS: IRIS CLIP', (24, 'sh'): 'SPANS: SHIMMER', (24, 'sn'): 'SHEEN', (24, 'rl'): 'RELIGHT'}
NUMCOL = (27, 32, 37)          # the 3 counts' columns (3 characters each)

PASSN = {'sp': 'SPANS', 'lm': 'MASKED', 'gh': 'GHOST', 'wb': 'WOBBLE', 'xo': 'XOR', 'rf': 'REFLECT', 'ir': 'IRIS',
         'sh': 'SHIMMER', 'sn': 'SHEEN', 'rl': 'RELIGHT'}

SHOWN = [0, 4, 9]              # (the stages on the results page: 1, 5, 10 VBLs)
def text_lines(ami):
    """the results page; and each screen's 3 counts' places (line, column, width)"""
    L = [('CUBEBOB %s' % ('A500' if ami else 'STE')).ljust(14) + 'CUBES AT 50, 10, 5 HZ', '']
    places = {}
    for i, (fx, kind) in enumerate(C.SCREENS):
        if kind != 'sm': continue
        L.append(('%d ' % fx + NAMES[(fx, kind)]).ljust(26)); places[i] = [(len(L) - 1, c, 3) for c in NUMCOL]
    L += ['', 'LARGE 128X140  CUBE     FRUSTUM  TORUS']
    for k in C.LK:
        n = PASSN[k] + (('(A)' if ami else '(SM)') if k in ('sn', 'rl') else '')
        L.append(n.ljust(40)); ln = len(L) - 1
        for j, fx in enumerate(C.LSHAPES):
            places[C.SCREENS.index((fx, k))] = [(ln, 13 + 9 * j + 3 * m, 2) for m in range(3)]
    L += ['', 'CUBES WHILE A FRAME TAKES 1, 5, 10 VBLS', 'RIGHT BUTTON: AGAIN   LEFT BUTTON: QUIT' if ami else 'SPACE: AGAIN   ESC: QUIT']
    assert all(len(l) <= 40 for l in L) and len(L) <= 24
    return [l.ljust(40) for l in L], places

def text_data(ami):
    eol = '\n' if ami else '\r\n'
    L, places = text_lines(ami); llen = 40 + len(eol)
    body = ''.join(l + eol for l in L)
    d = 'txt:\n' + ''.join('\tdc.b\t%s\n' % ','.join(str(ord(c)) for c in body[i:i + 32]) for i in range(0, len(body), 32))
    pad = len(body)                                   # (the stages not on the page: their counts written past the text)
    def place(i, m):
        if m in SHOWN: ln, c, w = places[i][SHOWN.index(m)]; return '%d,%d' % (ln * llen + c, w)
        return '%d,3' % pad
    d += '\tdcb.b\t4,32\n\t.even\nnumtab:\n' + ''.join('\tdc.w\t%s\n' % ','.join(place(i, m) for m in range(C.NST))
                                     for i in range(len(C.SCREENS)))
    d += 'nbuf:\tds.b\t%d\nresults:\tds.w\t%d\nrframes:\tds.w\t%d\nrvbls:\tds.w\t%d\nhfr:\tds.w\t1\n' % ((3 * C.NST + 4,) + (C.NST * len(C.SCREENS),) * 3)
    return d, dict(LLEN=llen, TXTN=len(L), TXTLEN=len(body), NUM0=NUMCOL[0])

BENCH = r'''
;;; ---- the bench: one more cube every frame while the frames take no more than the stage's VBLs (1 .. 10: 50 ..
;;;      5 Hz); at the first slower frame one off, that count recorded and timed: %(HOLD)d VBLs free-running (no wait
;;;      for the VBL) - the frames drawn in them counted; then the next stage; after the last the screen is done
adapt:	cmp.w	#4,fc
	blo.s	.xad
	move.w	stage,d0
	tst.w	phase
	bne.s	.xho
	cmp.w	vbs,d0
	blo.s	.xsl
	cmp.w	#%(MAXC)d,nbob
	bhs.s	.xcp
	addq.w	#1,nbob
.xad:	rts
.xsl:	cmp.w	#1,nbob
	bls.s	.xcp
	subq.w	#1,nbob
.xcp:	bsr	record
	move.w	#1,phase
.xrs:	clr.w	hfr				; the timed window (re)started: from this frame's end
	bsr	now
	move.l	d0,holdst
	rts
.xho:	addq.w	#1,hfr				; the timed window (free-running: swap / flip don't wait for the VBL): a frame
	bsr	now
	sub.l	holdst,d0
	and.l	#$ffffff,d0
	cmp.l	#%(HOLD)d,d0
	blo.s	.xa2
	bsr	rectime				; the window done: its frames and VBLs recorded
	clr.w	phase
	addq.w	#1,stage
	cmp.w	#%(NST1)d,stage
	blo.s	.xa2
	move.w	#1,done
.xa2:	rts
record:	bsr.s	recoff
	lea	results,a0
	move.w	nbob,0(a0,d1.w)
	rts
;;; the stage's timed window: hfr frames in d0 VBLs
rectime:	move.l	d0,-(sp)
	bsr.s	recoff
	lea	rframes,a0
	move.w	hfr,0(a0,d1.w)
	lea	rvbls,a0
	move.l	(sp)+,d0
	move.w	d0,0(a0,d1.w)
	rts
recoff:	move.w	scr,d1				; d1: this screen's, this stage's word
	mulu	#%(NST2)d,d1
	move.w	stage,d0
	subq.w	#1,d0
	add.w	d0,d0
	add.w	d0,d1
	rts

;;; a count as 3 characters at (a0)+ (leading zeros blank; 0: all blank)
fmt3:	and.l	#$ffff,d0
	bne.s	.xnz
	move.b	#32,(a0)+
	move.b	#32,(a0)+
	move.b	#32,(a0)+
	rts
.xnz:	divu	#100,d0
	move.l	d0,d1
	clr.w	d1
	swap	d1
	divu	#10,d1
	move.b	#32,(a0)
	tst.w	d0
	beq.s	.x1
	add.b	#48,d0
	move.b	d0,(a0)
.x1:	move.b	#32,1(a0)
	tst.w	d0
	bne.s	.x2
	tst.w	d1
	beq.s	.x3
.x2:	move.b	d1,d2
	add.b	#48,d2
	move.b	d2,1(a0)
.x3:	swap	d1
	add.b	#48,d1
	move.b	d1,2(a0)
	addq.l	#3,a0
	rts

;;; the count top left, this screen's recorded counts top right (a2: the row's address)
header:	lea	nbuf,a0			; the cubes now (column 1), the counts so far (a stage each: 2 rows of 5)
	move.w	nbob,d0
	bsr	fmt3
	move.w	scr,d0
	mulu	#%(NST2)d,d0
	lea	results,a4
	add.w	d0,a4
	moveq	#%(NST)d-1,d5
.xr:	move.w	(a4)+,d0
	bsr	fmt3
	dbra	d5,.xr
	lea	nbuf,a0
	moveq	#1,d1
	moveq	#3,d6
	bsr	puts
	moveq	#21,d1
	moveq	#3,d6
	bsr	puts
	moveq	#25,d1
	moveq	#3,d6
	bsr	puts
	moveq	#29,d1
	moveq	#3,d6
	bsr	puts
	moveq	#33,d1
	moveq	#3,d6
	bsr	puts
	moveq	#37,d1
	moveq	#3,d6
	bsr	puts
	lea	8*%(ROWB)d(a2),a2
	moveq	#21,d1
	moveq	#3,d6
	bsr	puts
	moveq	#25,d1
	moveq	#3,d6
	bsr	puts
	moveq	#29,d1
	moveq	#3,d6
	bsr	puts
	moveq	#33,d1
	moveq	#3,d6
	bsr	puts
	moveq	#37,d1
	moveq	#3,d6
	bsr	puts
	lea	-8*%(ROWB)d(a2),a2
	rts

;;; the results into the text (numtab: each count's place and width)
filltxt:
	lea	results,a4
	lea	numtab,a5
	move.w	#%(NRES)d-1,d5
.xl:	lea	txt,a0
	add.w	(a5)+,a0
	move.w	(a5)+,d1
	move.w	(a4)+,d0
	cmp.w	#2,d1
	bne.s	.x3
	bsr	fmt2
	bra.s	.xn
.x3:	bsr	fmt3
.xn:	dbra	d5,.xl
	rts
;;; a count as 2 characters at (a0)+ (0: blank; 100 or more: **)
fmt2:	and.l	#$ffff,d0
	bne.s	.xz
	move.b	#32,(a0)+
	move.b	#32,(a0)+
	rts
.xz:	cmp.w	#100,d0
	blo.s	.xo
	move.b	#42,(a0)+
	move.b	#42,(a0)+
	rts
.xo:	divu	#10,d0
	move.b	#32,(a0)
	tst.w	d0
	beq.s	.xt
	add.b	#48,d0
	move.b	d0,(a0)
.xt:	swap	d0
	add.b	#48,d0
	move.b	d0,1(a0)
	addq.l	#2,a0
	rts
;;; the text on the screen at a6: a line every 8 rows from row 4
drawtxt:
	lea	txt,a4
	lea	4*%(ROWB)d(a6),a5
	moveq	#%(TXTN)d-1,d5
.xl:	move.l	a4,a0
	move.l	a5,a2
	moveq	#0,d1
	moveq	#40,d6
	bsr	puts
	lea	%(LLEN)d(a4),a4
	lea	8*%(ROWB)d(a5),a5
	dbra	d5,.xl
	rts
'''

def bench(ami):
    d, k = text_data(ami)
    return BENCH % dict(k, NST=C.NST, NST1=C.NST + 1, NST2=2 * C.NST, NRES=C.NST * len(C.SCREENS), HOLD=HOLD, MAXC=C.MAXC, NSCR=len(C.SCREENS), ROWB=40 if ami else 160), d, k
