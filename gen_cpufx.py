"""Dedicated CPU code for the CPU versions of FXLAB's effects (gen_fx.py makes the CPU copy of the effects' code;
this replaces its blits with 68000 code written for the job wherever there is one): the smudge lines a pixel a
row (the same pixels: the brush's halftone looked up by the CPU, all 4 planes in one pass), the clears (movem),
the fire's adders in registers (one pass, every bit plane at once, instead of 51 blits), its display, and the
halls of mirrors' rows (each face row's planes in one pass: the half frame shifted through a 32-bit register).
fx_wbob's precalculated line lists (the fire's wireframe) a block or column at a time on the CPU too: no blit is
left in the 18 effects' CPU versions (the software blitter, gen_sblit.py, stays for anything not covered).
(C) 2026 Francis C Bullen - MIT licence"""
import sys, os
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'FXLAB')))
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'FXLAB')))   # (or in the repository)
import fx_fire as FI, fx_mirror as MI

def _cut(text, start, end, new, count=1):
    """text with every [start .. end) replaced by new (end kept); count: how many there must be"""
    out = []; i = 0; n = 0
    while True:
        a = text.find(start, i)
        if a < 0: break
        b = text.index(end, a + len(start))
        out.append(text[i:a]); out.append(new); i = b; n += 1
    out.append(text[i:])
    assert n == count, (start[:40], n, count)
    return ''.join(out)

def patch(name, asm):
    """a module's asm (FXLAB's, formatted), its blits replaced by calls to the CPU routines below"""
    if name == 'fx_wire':
        asm = _cut(asm, '\tor.w\t#$a000,d2\t\t\t; BUSY SMUDGE', '\tsub.w\td5,d7', '\tbsr\tcw_steep\t\t\t; (the CPU: the block\'s rows, all planes)\n')
        asm = _cut(asm, '\tlea\twlops,a3\n\tmoveq\t#3,d2\n.pl:', '.no:', '\tbsr\tcw_shal\t\t\t; (the CPU: the column\'s rows, all planes)\n')
        asm = _cut(asm, '\tmove.w\t#$0000,$3a(a6)\n\tmove.w\t#2,$2e(a6)\n\tmove.w\t4(a3),$30(a6)', '.nc:',
                   '\tmove.l\tdrawscr,a0\n\tadd.w\t(a3),a0\n\tbsr\tcw_box\n')
        asm = _cut(asm, '\tmove.w\t#$0000,$3a(a6)\n\tmove.w\t#8,$2e(a6)\n\tmove.w\t#8,$30(a6)\n\tmove.l\ta0,$32(a6)\n\tmove.w\t#20,$36(a6)\n\tmove.w\t#200,$38(a6)',
                   '\tlea\twlops,a0', '\tmove.w\t#200,d1\n\tbsr\tcw_plclr\n')
    elif name == 'fx_wire2':
        asm = _cut(asm, '\tmove.w\t#$0000,$3a(a6)\n\tmove.w\t#2,$2e(a6)\n\tmove.w\t#2,$30(a6)\n\tmove.l\tdrawscr,a0\n\tadd.l\t#1*160,a0', '\tlea\tw2e0,a4',
                   '\tmove.l\tdrawscr,a0\n\tlea\t160(a0),a0\n\tmove.w\t#199,d1\n\tbsr\tcw_rows\n')
    elif name == 'fx_fire':
        asm = _cut(asm, '\tlea\tfireprg0,a4', '.sd:', '\tbsr\tcf_add\t\t\t\t; (the CPU: the adders in registers, one pass)\n')
        asm = _cut(asm, '.dz:\tmove.w\t#2,$20(a6)', ';;; the wireframe', '.dz:\tbra\tcf_show\n')
        i = asm.index('\tmove.w\t#$0207,$3a(a6)')
        asm = asm[:i] + '\tbra\tcf_hot\n'
    elif name == 'fx_wbob':
        asm = _cut(asm, '\tmove.l\ta0,$24(a6)\n\tmove.l\ta1,$32(a6)\n\tmove.w\td1,d4', '\tbtst\t#0,d1\n\tbne\t.ln',
                   '\tmove.w\td1,d4\n\tlsr.w\t#5,d4\n\tand.w\t#15,d4\n\taddq.w\t#1,d4\n\tbsr\tcwb_st\t\t\t; (the CPU: the block, one plane)\n')
        asm = _cut(asm, '.rr:\tmove.l\ta0,$24(a6)', '\tlea\t160(a1),a1\n\tdbra\td2,.rr', '.rr:\tbsr\tcwb_sh\n')
    elif name == 'fx_mirror':
        asm = _cut(asm, '\tmoveq\t#-1,d0\t\t\t\t; this screen\'s cube rows cleared', '\tmove.w\tft,d0\t\t\t\t; this frame\'s record',
                   '\tmove.l\tdrawscr,a0\n\tadd.l\t#%d*160,a0\n\tmove.w\t#%d,d1\n\tbsr\tcw_rows\n' % (MI.YB, MI.NB))
        if MIR_ROW:
            i = asm.index('mir_row:'); j = asm.index(';;; the halftone\'s first line')
            asm = asm[:i] + MIR_ROW + asm[j:]
    return asm

# ---------------------------------------------------------------- the lines: a routine per (planes set, planes cleared)
def _plane_ops(set_, clr, v='d1', nv='d3'):
    c = []
    if clr: c += ['move.w\t%s,%s' % (v, nv), 'not.w\t' + nv]
    for p in range(4):
        dst = '(a1)' if p == 0 else '%d(a1)' % (2 * p)
        if set_ >> p & 1: c.append('or.w\t%s,%s' % (v, dst))
        elif clr >> p & 1: c.append('and.w\t%s,%s' % (nv, dst))
    return c
def _lines():
    out = []; st = []; sh = []
    for idx in range(256):
        s, c = idx >> 4, idx & 15 & ~(idx >> 4)
        n = 'cws_%d_%d' % (s, c)
        if (s, c) not in [(x >> 4, x & 15 & ~(x >> 4)) for x in range(idx)]:
            out.append(n + ':\tmove.w\td5,d4\n\tsubq.w\t#1,d4\n.r:\tmove.w\t(a0)+,d0\n\tlsr.w\td2,d0\n\tand.w\t#15,d0\n\tadd.w\td0,d0\n'
                       '\tmove.w\t0(a6,d0.w),d1\n' + ''.join('\t%s\n' % l for l in _plane_ops(s, c)) + '\tadd.w\ta5,a1\n\tdbra\td4,.r\n\trts')
            out.append(n.replace('cws', 'cwh') + ':\tmove.w\td1,d4\n\tsubq.w\t#1,d4\n\tmove.w\t$28(a6),d2\n.r:\tmove.w\t(a0)+,d1\n\tand.w\td2,d1\n'
                       + ''.join('\t%s\n' % l for l in _plane_ops(s, c)) + '\tadd.w\ta5,a1\n\tdbra\td4,.r\n\trts')
        st.append(n); sh.append(n.replace('cws', 'cwh'))
    tabs = ['\t.data\n\t.even\ncwtst:'] + ['\tdc.l\t' + ','.join(st[i:i + 8]) for i in range(0, 256, 8)]
    tabs += ['cwtsh:'] + ['\tdc.l\t' + ','.join(sh[i:i + 8]) for i in range(0, 256, 8)] + ['\t.text']
    return '\n'.join(out) + '\n' + '\n'.join(tabs) + '\n'

LINES = ''';;; ---- the CPU's smudge lines: the same pixels, a row at a time, every plane in one pass
;;; (wlops: each plane's HOP.OP - OP 7 OR, OP 4 AND NOT, 0 none)
cw_sel:	movem.l	d1-d3/a3,-(sp)			; d0 = (planes ORed x 16 + planes cleared) x 4
	lea	wlops,a3
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d3
.pp:	move.w	(a3)+,d2
	and.w	#$ff,d2
	cmp.w	#7,d2
	bne.s	.n7
	bset	d3,d0
	bra.s	.nx
.n7:	cmp.w	#4,d2
	bne.s	.nx
	bset	d3,d1
.nx:	addq.w	#1,d3
	cmp.w	#4,d3
	bne.s	.pp
	lsl.w	#4,d0
	or.w	d1,d0
	lsl.w	#2,d0
	movem.l	(sp)+,d1-d3/a3
	rts
;;; a steep block: a0 the source words (the de Bruijn window), d2 the skew, a1 the destination, d5 rows, a5 ydir;
;;; the halftone (the brush) in the shadow registers: each row's pixel looked up as the blitter would
cw_steep:	movem.l	d0-d4/a0-a2,-(sp)
	bsr	cw_sel
	lea	cwtst,a2
	move.l	0(a2,d0.w),a2
	jsr	(a2)
	movem.l	(sp)+,d0-d4/a0-a2
	rts
;;; a shallow word column: a0 the pattern rows, d1 rows, a1 the destination, a5 ydir, the end mask in the shadow
cw_shal:	movem.l	d0-d4/a0-a2,-(sp)
	bsr	cw_sel
	lea	cwtsh,a2
	move.l	0(a2,d0.w),a2
	jsr	(a2)
	movem.l	(sp)+,d0-d4/a0-a2
	rts
''' + _lines() + '''
;;; fx_wbob's lists (the fire's wireframe, one plane, ORed): a steep block (a0 the window words, d2 the skew, d4 rows,
;;; d3 ydir) and a shallow column (a0 the pattern rows, the end mask in the shadow)
cwb_st:	movem.l	d0-d1/d4/a0-a1,-(sp)
	subq.w	#1,d4
.r:	move.w	(a0)+,d0
	lsr.w	d2,d0
	and.w	#15,d0
	add.w	d0,d0
	move.w	0(a6,d0.w),d1
	or.w	d1,(a1)
	add.w	d3,a1
	dbra	d4,.r
	movem.l	(sp)+,d0-d1/d4/a0-a1
	rts
cwb_sh:	movem.l	d0-d2/d4/a0-a1,-(sp)
	move.w	$28(a6),d2
	subq.w	#1,d4
.r:	move.w	(a0)+,d1
	and.w	d2,d1
	or.w	d1,(a1)
	add.w	d3,a1
	dbra	d4,.r
	movem.l	(sp)+,d0-d2/d4/a0-a1
	rts

;;; ---- clears: a3 -> (offset, words, row step, rows): the box (whole rows of longs)
cw_box:	movem.l	d0-d2/a0-a1,-(sp)
	moveq	#0,d0
	move.w	6(a3),d2
	subq.w	#1,d2
.r:	move.l	a0,a1
	move.w	2(a3),d1
	lsr.w	#1,d1
	subq.w	#1,d1
.w:	move.l	d0,(a1)+
	dbra	d1,.w
	lea	160(a0),a0
	dbra	d2,.r
	movem.l	(sp)+,d0-d2/a0-a1
	rts
;;; a0: the first row, d1 rows: whole rows cleared (movem, 40 bytes at a time)
cw_rows:	movem.l	d0-d7/a0-a4,-(sp)
	move.w	d1,d0
	mulu	#160,d0
	add.l	d0,a0
	move.w	d1,d0
	subq.w	#1,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d4
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	move.l	d1,a1
	move.l	d1,a2
	move.l	d1,a3
.r:	movem.l	d1-d7/a1-a3,-(a0)
	movem.l	d1-d7/a1-a3,-(a0)
	movem.l	d1-d7/a1-a3,-(a0)
	movem.l	d1-d7/a1-a3,-(a0)
	dbra	d0,.r
	movem.l	(sp)+,d0-d7/a0-a4
	rts
;;; a0: one plane's first word, d1 rows: that plane cleared (20 words a row)
cw_plclr:	movem.l	d0-d1/a0,-(sp)
	moveq	#0,d0
	subq.w	#1,d1
.r:	''' + '\n\t'.join('move.w\td0,%d(a0)' % (8 * i) if i else 'move.w\td0,(a0)' for i in range(20)) + '''
	lea	160(a0),a0
	dbra	d1,.r
	movem.l	(sp)+,d0-d1/a0
	rts
'''

# ---------------------------------------------------------------- the fire
B = FI.BYTES; RW = FI.BW * 2
def _fire_add(side):
    """one pass: rows 0..ROWS-1 of the new planes from rows 1.. of the old; the neighbour right (side 1) or left"""
    def nb(k, reg):                                     # the neighbour's word of plane k into reg (its low word)
        if side > 0: return ['move.l\t%d(a0),%s' % (k * B, reg), 'lsl.l\t#1,' + reg, 'swap\t' + reg]
        return ['move.l\t%d(a0),%s' % (k * B - 2, reg), 'lsr.l\t#1,' + reg]
    c = ['move.w\t(a0),d0'] + nb(0, 'd1') + ['move.w\td0,d2', 'and.w\td1,d2', 'moveq\t#0,d5']    # c = a0 & b0
    for k in (1, 2, 3):
        c += ['move.w\t%d(a0),d0' % (k * B)] + nb(k, 'd1')
        c += ['move.w\td0,d3', 'eor.w\td1,d3',                          # t = a ^ b
              'move.w\td3,d4', 'eor.w\td2,d4', 'move.w\td4,%s' % ('(a1)' if k == 1 else '%d(a1)' % ((k - 1) * B)), 'or.w\td4,d5',
              'and.w\td1,d0', 'and.w\td2,d3', 'or.w\td3,d0', 'move.w\td0,d2']          # c = (a & b) | (t & c)
    c += ['move.w\td2,%d(a1)' % (3 * B), 'or.w\td2,d5', 'and.w\td6,d5']                # bit 4 -> bit 3; the borrow
    for k in range(4):
        m = '(a1)' if k == 0 else '%d(a1)' % (k * B)
        c += ['move.w\t%s,d0' % m]
        if k < 3: c += ['move.w\td0,d1', 'not.w\td1', 'and.w\td5,d1']
        c += ['eor.w\td5,d0', 'move.w\td0,%s' % m]
        if k < 3: c += ['move.w\td1,d5']
    c += ['addq.l\t#2,a0', 'addq.l\t#2,a1']
    return '\n'.join('\t' + l for l in c)
FIRE = ''';;; ---- the CPU's fire: the same adders and borrow chain, in registers, all 4 bit planes at once
cf_add:	movem.l	d0-d7/a0-a2,-(sp)
	lea	fireF0+%(R1)d,a0			; old F, new G (the neighbour on the right) - or G to F (on the left)
	lea	fireG0+2,a1
	tst.w	firecur
	beq.s	.r0
	lea	fireG0+%(R1)d,a0
	lea	fireF0+2,a1
.r0:	moveq	#0,d7				; the row
.ro:	move.w	d7,d0				; the borrow's halftone: line y
	and.w	#15,d0
	add.w	d0,d0
	move.w	0(a6,d0.w),d6
	tst.w	firecur
	bne	.lf
	moveq	#%(IW1)d,d0
.wr:	move.w	d0,-(sp)
%(RIGHT)s
	move.w	(sp)+,d0
	dbra	d0,.wr
	bra	.nr
.lf:	moveq	#%(IW1)d,d0
.wl:	move.w	d0,-(sp)
%(LEFT)s
	move.w	(sp)+,d0
	dbra	d0,.wl
.nr:	addq.l	#4,a0				; (the zero words either side)
	addq.l	#4,a1
	addq.w	#1,d7
	cmp.w	#%(ROWS)d,d7
	blo	.ro
	movem.l	(sp)+,d0-d7/a0-a2
	rts
;;; a3: the new planes (plane 0, word 1): on the screen, each row twice, at the bottom
cf_show:	movem.l	d0-d2/a0-a1,-(sp)
	moveq	#3,d2
.pl:	move.l	a3,a0
	move.w	#3,d0
	sub.w	d2,d0
	mulu	#%(B)d,d0
	add.l	d0,a0
	move.l	drawscr,a1
	add.l	#%(SCR)d,a1
	move.w	#3,d0
	sub.w	d2,d0
	add.w	d0,a1
	add.w	d0,a1
	move.w	#%(ROWS)d-1,d1
.ro:	%(SHOW)s
	addq.l	#4,a0
	lea	320(a1),a1
	dbra	d1,.ro
	dbra	d2,.pl
	movem.l	(sp)+,d0-d2/a0-a1
	rts
;;; the wireframe's scratch plane (firehot, screen-like: a word every 8 bytes) ORed into the planes from HOTP, then
;;; cleared (a3: the new planes)
cf_hot:	movem.l	d0-d2/a0-a2,-(sp)
	moveq	#3-%(HOTP)d,d2
	move.l	a3,a2
	add.w	#%(HOTP)d*%(B)d,a2
.pl:	lea	firehot,a0
	move.l	a2,a1
	move.w	#%(ROWS)d-1,d1
.ro:	%(OR)s
	lea	160(a0),a0
	lea	%(RW)d(a1),a1
	dbra	d1,.ro
	add.w	#%(B)d,a2
	dbra	d2,.pl
	lea	firehot,a0
	moveq	#0,d0
	move.w	#%(ROWS)d-1,d1
.cl:	%(CLR)s
	lea	160(a0),a0
	dbra	d1,.cl
	movem.l	(sp)+,d0-d2/a0-a2
	rts
''' % dict(R1=RW + 2, IW1=FI.IWD - 1, ROWS=FI.ROWS, B=B, RW=RW, HOTP=FI.HOTP,
           SCR=(200 - 2 * FI.ROWS) * 160 + 5 * 8, RIGHT=_fire_add(1), LEFT=_fire_add(-1),
           SHOW='\n\t'.join('move.w\t(a0)+,d0\n\tmove.w\td0,%d(a1)\n\tmove.w\td0,%d(a1)' % (8 * w, 8 * w + 160) for w in range(FI.IWD)),
           OR='\n\t'.join('move.w\t%d(a0),d0\n\tor.w\td0,%d(a1)' % (8 * w, 2 * w) for w in range(FI.IWD)),
           CLR='\n\t'.join('move.w\td0,%d(a0)' % (8 * w) for w in range(FI.IWD)))


# ---------------------------------------------------------------- the halls of mirrors: a face row, every plane by the CPU
def _pass(name, val, write):
    """a plane's pass over the row's X words: val(lines) leaves the value in d1 (s, the shifted half frame, in d1 first);
    write(mask) stores it (mask: the end mask's variable, or None)"""
    fetch = ['addq.l\t#8,a0', 'swap\td0', 'move.w\t(a0),d0', 'move.l\td0,d1', 'lsr.l\td6,d1']
    c = ['movem.l\td0-d2/d5/a0-a2,-(sp)', 'move.w\t(a0),d0'] + fetch + val + write('cm1')
    c += ['cmp.w\t#1,mirx', 'beq.s\t.dn', 'move.w\td7,d5', 'bra.s\t.mt', '.ml:']
    c += ['addq.l\t#8,a1'] + fetch + val + write(None) + ['.mt:', 'dbra\td5,.ml']
    c += ['addq.l\t#8,a1'] + fetch + val + write('cm3')
    c += ['.dn:', 'movem.l\t(sp)+,d0-d2/d5/a0-a2', 'rts']
    return name + ':\n' + '\n'.join(l if l.endswith(':') else '\t' + l for l in c)
def _wr(m):                                             # a masked write: d1 into (a1) under the mask
    if m is None: return ['move.w\td1,(a1)']
    return ['move.w\t(a1),d2', 'eor.w\td2,d1', 'and.w\t%s,d1' % m, 'eor.w\td2,d1', 'move.w\td1,(a1)']
def _wor(m): return (['and.w\t%s,d1' % m] if m else []) + ['or.w\td1,(a1)']
def _wbuf(m): return ['move.w\td1,(a2)+']
PASSES = '\n'.join([
    _pass('cm_m3', ['and.w\td4,d1'], _wbuf),                                       # plane 3 & H: the row buffer
    _pass('cm_fill', ['and.w\td4,d1', 'move.w\t(a2)+,d2', 'not.w\td2', 'and.w\td3,d2', 'or.w\td2,d1'], _wr),   # (col & ~m3) | (s & H)
    _pass('cm_xor', ['eor.w\td3,d1'], _wr),
    _pass('cm_or', [], _wor),
    _pass('cm_cpy', [], _wr),
    _pass('cm_not', ['not.w\td1'], _wr)])
MIR_ROW = """;;; row d7 of the face, xl d4 .. xr d5: the CPU (the half frame shifted through a 32-bit register, a plane a pass)
mir_row:	movem.l	d0-d7/a0-a3,-(sp)
	moveq	#-1,d4				; the halftone (mode 2): the face's light's Bayer row for y
	cmp.w	#2,mirmode
	bne.s	.nh
	move.w	mircol,d0
	lsr.w	#8,d0
	and.w	#31,d0
	lsl.w	#5,d0
	lea	mirht,a2
	add.w	d0,a2
	move.w	d7,d0
	and.w	#3,d0
	lsl.w	#3,d0
	move.w	0(a2,d0.w),d4
.nh:	move.w	18(sp),d0			; (xl, from the stack: d4 was it)
	move.w	d0,d2
	lsr.w	#4,d0				; w0, X, the end masks
	move.w	d5,d1
	lsr.w	#4,d1
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,mirx
	moveq	#-1,d3
	and.w	#15,d2
	lsr.w	d2,d3
	moveq	#-1,d2
	move.w	d5,d6
	and.w	#15,d6
	sub.w	#15,d6
	neg.w	d6
	lsl.w	d6,d2
	cmp.w	#1,d1
	bne.s	.m2
	and.w	d2,d3
.m2:	move.w	d3,cm1
	move.w	d2,cm3
	move.l	drawscr,a1			; the destination
	move.w	d7,d2
	mulu	#160,d2
	add.l	d2,a1
	move.w	d0,d2
	lsl.w	#3,d2
	add.w	d2,a1
	move.w	d7,d2				; the source: row y - dy, word j - 1, j = W0 - (dx >> 4)
	sub.w	mirdy,d2
	mulu	#160,d2
	lea	mirhb,a0
	add.l	d2,a0
	move.w	mirdx,d2
	asr.w	#4,d2
	move.w	d0,d3
	sub.w	d2,d3
	subq.w	#1,d3
	lsl.w	#3,d3
	add.w	d3,a0
	move.w	mirdx,d6			; the skew
	and.w	#15,d6
	move.w	d1,d7				; (the words between the ends)
	subq.w	#2,d7
	move.w	mirmode,d0
	cmp.w	#1,d0
	beq	.st
	cmp.w	#4,d0
	beq	.st
	cmp.w	#6,d0
	beq	.nt
	move.w	mircol,d0			; the face's colour: a word a plane
	and.w	#15,d0
	lsl.w	#3,d0
	lea	mircols,a3
	add.w	d0,a3
	cmp.w	#5,mirmode
	beq.s	.xo
	movem.l	a0-a1,-(sp)			; filled / halftone: plane 3 (& H) first, then each plane
	addq.l	#6,a0
	lea	cmrow,a2
	bsr	cm_m3
	movem.l	(sp)+,a0-a1
	moveq	#3,d5
.fp:	lea	cmrow,a2
	move.w	(a3)+,d3
	bsr	cm_fill
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d5,.fp
	bra.s	.rx
.xo:	moveq	#3,d5				; XOR: the colour XOR the half frame
.xp:	move.w	(a3)+,d3
	bsr	cm_xor
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d5,.xp
	bra.s	.rx
.st:	addq.l	#2,a0				; see-through: planes 1-3 ORed into 0-2
	moveq	#2,d5
.sp:	bsr	cm_or
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d5,.sp
	bra.s	.rx
.nt:	moveq	#3,d5				; plain on even faces, NOT source on odd
	btst	#0,mirfj+1
	bne.s	.np
.cp:	bsr	cm_cpy
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d5,.cp
	bra.s	.rx
.np:	bsr	cm_not
	addq.l	#2,a0
	addq.l	#2,a1
	dbra	d5,.np
.rx:	movem.l	(sp)+,d0-d7/a0-a3
	rts
"""

def asm():
    return LINES + FIRE + PASSES + '\n'

BSS = 'cm1:\tds.w\t1\ncm3:\tds.w\t1\ncmrow:\tds.w\t24\n'
