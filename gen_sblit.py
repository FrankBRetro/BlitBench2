"""A software blitter for the CPU versions of FXLAB's effects (gen_fx.py): the same register sets written to a shadow
block in RAM (sblt) instead of $FF8A00, and each blit done by the 68000 - one routine for each combination of HOP,
OP, smudge and source direction, generated here, so the inner loops hold only what that blit needs. It follows the
chip (and m68k.py's model of it): the 32-bit source shift register kept between blits, FXSR / NFSR, the end masks,
the halftone line counter stepping with DST_YINC's sign, smudge (the halftone line from the skewed source), and the
registers left as the chip leaves them (SRC, DST moved on, Y_COUNT 0, the line number, BUSY clear).
(C) 2026 Francis C Bullen - MIT licence"""

OPS = {0: ['moveq\t#0,d0'], 1: ['and.w\td1,d0'], 2: ['move.w\td1,d6', 'not.w\td6', 'and.w\td6,d0'], 3: [],
       4: ['not.w\td0', 'and.w\td1,d0'], 5: ['move.w\td1,d0'], 6: ['eor.w\td1,d0'], 7: ['or.w\td1,d0'],
       8: ['or.w\td1,d0', 'not.w\td0'], 9: ['eor.w\td1,d0', 'not.w\td0'], 10: ['move.w\td1,d0', 'not.w\td0'],
       11: ['move.w\td1,d6', 'not.w\td6', 'or.w\td6,d0'], 12: ['not.w\td0'], 13: ['not.w\td0', 'or.w\td1,d0'],
       14: ['and.w\td1,d0', 'not.w\td0'], 15: ['moveq\t#-1,d0']}
KINDS = [(0, 0), (1, 0), (2, 0), (3, 0), (1, 1), (3, 1)]       # (HOP, smudge): smudge only matters with the halftone

def _routine(k, op, neg):
    hop, sm = KINDS[k]
    lsrc = op not in (0, 5, 10, 15); ldst = op not in (0, 3, 12, 15)
    need = lsrc and (hop & 2 or (hop == 1 and sm))
    n = [0]
    def lab():
        n[0] += 1; return '.l%d' % n[0]
    fetch = ['move.w\t(a0),d4', 'swap\td4'] if neg else ['swap\td4', 'move.w\t(a0),d4']
    def H():
        if not lsrc: return []
        S = ['move.l\td4,d0', 'lsr.l\td5,d0']
        if hop == 0: return ['moveq\t#-1,d0']
        if hop == 1 and not sm: return ['move.w\t0(a6,d7.w),d0']
        if hop == 1: return S + ['and.w\t#15,d0', 'add.w\td0,d0', 'move.w\t0(a6,d0.w),d0']
        if hop == 2: return S
        if not sm: return S + ['and.w\t0(a6,d7.w),d0']
        return S + ['move.w\td0,d6', 'and.w\t#15,d6', 'add.w\td6,d6', 'and.w\t0(a6,d6.w),d0']
    def word(mask, last):                                   # mask: the end mask's offset, or None (all ones)
        c = []
        if need:
            if last:
                nf, fd = lab(), lab()
                c += ['btst\t#6,$3d(a6)', 'bne.s\t' + nf] + fetch + [nf + ':', 'add.w\t$22(a6),a0']
            else: c += fetch + ['add.w\t$20(a6),a0']
        c += H()
        if ldst or mask is not None: c += ['move.w\t(a1),d1']
        c += OPS[op]
        if mask is not None: c += ['eor.w\td1,d0', 'and.w\t$%x(a6),d0' % mask, 'eor.w\td1,d0']
        c += ['move.w\td0,(a1)']
        if not last: c += ['add.w\t$2e(a6),a1']
        return c
    name = 'sb_%d_%d_%d' % (k, op, neg)
    c = ['.row:']
    if need:
        nx = lab(); c += ['btst\t#7,$3d(a6)', 'beq.s\t' + nx] + fetch + ['add.w\t$20(a6),a0', nx + ':']
    c += ['move.w\t$36(a6),d2', 'subq.w\t#1,d2', 'beq\t.one']
    c += word(0x28, False)
    c += ['subq.w\t#1,d2', 'beq\t.lw', 'cmp.w\t#-1,$2a(a6)', 'bne\t.mm']
    c += ['.mf:'] + word(None, False) + ['subq.w\t#1,d2', 'bne\t.mf', 'bra\t.lw']
    c += ['.mm:'] + word(0x2a, False) + ['subq.w\t#1,d2', 'bne\t.mm']
    c += ['.lw:'] + word(0x2c, True) + ['bra\t.eol']
    c += ['.one:'] + word(0x28, True)
    c += ['.eol:', 'add.w\t$30(a6),a1', 'add.w\t$44(a6),d7', 'and.w\t#30,d7', 'subq.w\t#1,d3', 'bne\t.row', 'rts']
    return name, need, '%s:\n' % name + '\n'.join('\t' + l if not l.endswith(':') else l for l in c)

def asm():
    out = [''';;; ---- the software blitter (a6: the shadow registers, sblt): the blit if BUSY is set, as the chip would
sblit_go:	and.w	#$bfff,d0
	move.w	d0,$3c(a6)
sblit:	btst	#7,$3c(a6)
	beq	sb_x0
	movem.l	d0-d7/a0-a1,-(sp)
	move.w	$38(a6),d3			; (Y_COUNT 0: no blit, BUSY cleared)
	beq	sb_dn
	move.l	$24(a6),a0
	move.l	$32(a6),a1
	move.l	$40(a6),d4			; the source shift register (kept between blits)
	moveq	#15,d5
	and.b	$3d(a6),d5			; skew
	moveq	#15,d7
	and.b	$3c(a6),d7			; the halftone line (x2)
	add.w	d7,d7
	moveq	#2,d0				; its step: down with DST_YINC < 0
	tst.w	$30(a6)
	bpl.s	.up
	moveq	#-2,d0
.up:	move.w	d0,$44(a6)
	moveq	#3,d0				; the routine: (kind x 16 + OP) x 2 + source backwards
	and.b	$3a(a6),d0
	btst	#5,$3c(a6)			; (smudge with HOP 1 / 3: kinds 4, 5)
	beq.s	.ns
	btst	#0,d0
	beq.s	.ns
	lsr.w	#1,d0
	addq.w	#4,d0
.ns:	lsl.w	#4,d0
	moveq	#15,d1
	and.b	$3b(a6),d1
	add.w	d1,d0
	add.w	d0,d0
	tst.w	$20(a6)
	bpl.s	.fw
	addq.w	#1,d0
.fw:	lsl.w	#2,d0
	lea	sbtab,a0
	move.l	0(a0,d0.w),-(sp)
	move.l	$24(a6),a0
	rts					; (into it: it returns here below)
sb_ret:	move.l	a0,$24(a6)
	move.l	a1,$32(a6)
	move.l	d4,$40(a6)
	clr.w	$38(a6)
	lsr.w	#1,d7
	and.b	#$60,$3c(a6)			; BUSY clear, the line number moved on
	or.b	d7,$3c(a6)
	movem.l	(sp)+,d0-d7/a0-a1
sb_x0:	rts
sb_dn:	bclr	#7,$3c(a6)
	movem.l	(sp)+,d0-d7/a0-a1
	rts
''']
    tab = []; seen = {}
    for k in range(6):
        for op in range(16):
            for neg in (0, 1):
                name, need, code = _routine(k, op, neg)
                if not need and neg: tab.append(tab[-1]); continue
                out.append(code.replace('\trts', '\tjmp\tsb_ret')); tab.append(name)
    out.append('\t.data\n\t.even\nsbtab:')
    for i in range(0, len(tab), 8): out.append('\tdc.l\t' + ','.join(tab[i:i + 8]))
    out.append('\t.text')
    return '\n'.join(out) + '\n'

BSS = 'sblt:\tds.b\t$48\t\t\t; the software blitter\'s registers (the chip\'s layout; $40 the shift register, $44 the line step)\n'
