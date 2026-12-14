"""BlitBench 2 on the Amiga: FXLAB's effects (scene 6), like for like with the STE's - the blitter's versions by the
A500's blitter where it can do the same job, the CPU's by the 68000. First the halls of mirrors (complex stencil
mapping): each face row of the half frame (ASH / BSH shifted, a ruler of end masks through A, the colour block
through B), its edges by the line mode; the CPU's the STE's CPU code in the A500's planes, its lines the same pixels
as the line mode's (4S - 2L). (C) 2026 Francis C Bullen - MIT licence"""
import os, sys, re
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(here, '..', '..', 'FXLAB')))
sys.path.insert(0, os.path.dirname(here))
import numpy as np
import fx_mirror as MI, fx_wire as Wl
import gen_cpufx as CF
import gen_fx

NB = gen_fx.NB                                     # 18 effects; k < NB the blitter's, k >= NB the CPU's
MIRK = [k for k in range(NB) if gen_fx.BFX[k][1].startswith('mir_init')]       # (the halls of mirrors: 9..17)
FIREK = [k for k in range(NB) if gen_fx.BFX[k][1].startswith('fire_init')]      # (the fires: 6..8)
EFFECTS = list(range(NB))                        # (all 18)
RULW = 10                                          # a ruler's words (the faces' spans: at most 8 words, + 1)

def ste2ami(w):
    f = lambda v: ((v & 7) << 1) | (v >> 3)            # (the STE's nibble: the low bit on top - undone)
    return (f(w >> 8 & 15) << 8) | (f(w >> 4 & 15) << 4) | f(w & 15)

def lf(fn):
    """the minterm of D = fn(a, b, c) (bit 7: A B C, ... bit 0: ~A ~B ~C)"""
    return sum(1 << (a * 4 + b * 2 + c) for a in (0, 1) for b in (0, 1) for c in (0, 1) if fn(a, b, c))
LF_COPY = lf(lambda a, b, c: b if a else c)                  # D = A ? B : C
LF_NOT = lf(lambda a, b, c: (1 - b) if a else c)
LF_OR = lf(lambda a, b, c: c | (a & b))
LF_CLR = lf(lambda a, b, c: c & (1 - (a & b)))
LF_XOR = lf(lambda a, b, c: c ^ (a & b))

# ---------------------------------------------------------------- the model: the STE's, the lines the line mode's
def aline(x0, y0, x1, y1):
    """the line mode's pixels (blt_prep's octant, 4S - 2L): the CPU's lines draw the same"""
    dx, dy = x1 - x0, y1 - y0; sx = -1 if dx < 0 else 1; sy = -1 if dy < 0 else 1
    adx, ady = abs(dx), abs(dy)
    if adx >= ady: L, S = adx, ady; maj, mnr = (sx, 0), (0, sy)
    else: L, S = ady, adx; maj, mnr = (0, sy), (sx, 0)
    err = 4 * S - 2 * L; x, y = x0, y0; out = []
    for i in range(L + 1):
        out.append((x, y))
        if err >= 0: err += 4 * (S - L); x += mnr[0]; y += mnr[1]
        else: err += 4 * S
        x += maj[0]; y += maj[1]
    return out
def lines_model(fr):
    P, lines = fr
    m = np.zeros((200, 320), np.uint8)
    for a, b, c, w in lines:
        (x0, y0), (x1, y1) = P[a], P[b]
        steep = abs(y1 - y0) >= abs(x1 - x0)
        for o in Wl.BROWS[w] if w > 1 else [0]:
            for x, y in (aline(x0 + o, y0, x1 + o, y1) if steep else aline(x0, y0 + o, x1, y1 + o)):
                if 0 <= x < 320 and 0 <= y < 200: m[y, x] = 1
    return m
def model(k, nfr):
    """the screens after frames 0 .. nfr-1 of effect k, as the A500 draws them"""
    ini = gen_fx.BFX[k % NB][1]
    if ini in ('wl_init', 'w2_init'): return wire_model(k, nfr)
    if ini.startswith('fire_init'): return fire_model({'fire_init': 0, 'fire_init2': 1, 'fire_init3': 2}[ini], nfr)
    m, shape = MI.MODE[int(gen_fx.BFX[k % NB][1][-1])]
    save = MI.Wl.model; MI.Wl.model = lines_model
    try: return MI.model(m, nfr, shape)
    finally: MI.Wl.model = save

# ---------------------------------------------------------------- the code
def _mirror_asm():
    a = MI.FX[0]['asm']
    a = re.sub(r'\tlea\tmirhb,a0([^\n]*)\n\tmove.w\t#7999,d0', r'\tmove.l\tmirhbp,a0\1\n\tmove.w\t#7999,d0', a)
    a = a.replace('\tbra\tclr_both\n', '\tbra\tfa_clr2\n', 1)
    a = a.replace('\tlea\tmirpal4,a1', '\tlea\tfapal_mirpal4,a1').replace('\tbsr\tset_pal\n.np:', '\tmove.l\ta1,fapalp\n.np:')
    a = CF._cut(a, '.np:\tlea\t$ffff8a00.w,a6', '\tmove.w\tft,d0\t\t\t\t; this frame\'s record',
                '.np:\tbsr\tfa_half\t\t\t\t; the last frame halved (the CPU: both versions)\n\tbsr\tfa_clrrows\t\t\t; this screen\'s cube rows cleared\n')
    a = a.replace('\tmove.w\td0,$28(a6)\n\tmove.l\td0,$2a(a6)\n\tmoveq\t#15,d1', '\tmoveq\t#15,d1')
    a = CF._cut(a, '.c4:\tlea\twlops,a0', '\tmove.l\tmirsfe,a4', '.c4:\tmove.w\td1,facol\t\t\t\t; (the edges\' colour)\n')
    a = a.replace('\tbsr\twl_brush\n\tbsr\twl_one\n', '\tbsr\tfa_wone\n')
    i = a.index(';;; the last frame (the screen shown) halved'); j = a.index(';;; face d7 (its colour')
    a = a[:i] + a[j:]                                   # (mir_half: the A500's below)
    i = a.index(';;; row d7 of the face'); j = a.index(';;; the halftone\'s first line')
    a = a[:i] + a[j:]                                   # (mir_row: the A500's below)
    assert 'mirhb,' not in a and 'mirhb+' not in a, 'mirhb left'
    assert 'ffff8a' not in a and '(a6)' not in a.split(';;; the halftone\'s first line')[0], 'blitter leftovers'
    return a

def _cpu_row():
    """the STE's dedicated CPU row (gen_cpufx), for the A500's planes: a word on is 2 bytes, a plane on 40"""
    r = CF.MIR_ROW.replace('mir_row:', 'fa_rowc:').replace('\tlea\tmirhb,a0', '\tmove.l\tmirhbp,a0')
    r = r.replace('\tlsl.w\t#3,d2\n\tadd.w\td2,a1', '\tadd.w\td2,d2\n\tadd.w\td2,a1')
    r = r.replace('\tlsl.w\t#3,d3\n\tadd.w\td3,a0', '\tadd.w\td3,d3\n\tadd.w\td3,a0')
    r = r.replace('\taddq.l\t#6,a0\n', '\tlea\t120(a0),a0\n')
    r = r.replace('\taddq.l\t#2,a0\n\taddq.l\t#2,a1\n', '\tlea\t40(a0),a0\n\tlea\t40(a1),a1\n')
    r = r.replace('.st:\taddq.l\t#2,a0', '.st:\tlea\t40(a0),a0')
    for nm in ('cm_m3', 'cm_fill', 'cm_xor', 'cm_or', 'cm_cpy', 'cm_not'): r = r.replace(nm, nm.replace('cm_', 'cma_'))
    assert 'addq.l\t#2,a' not in r and '#8,a' not in r, r
    p = CF.PASSES.replace('addq.l\t#8,a0', 'addq.l\t#2,a0').replace('addq.l\t#8,a1', 'addq.l\t#2,a1')
    for nm in ('cm_m3', 'cm_fill', 'cm_xor', 'cm_or', 'cm_cpy', 'cm_not'): p = p.replace(nm + ':', nm.replace('cm_', 'cma_') + ':')
    return (r + '\n' + p).replace('cm1', 'cma1').replace('cm3', 'cma3') + '\n'

def _blt_row():
    """a face row by the blitter: X + 1 words from the word before the span (that word unchanged: the ruler's first
    word 0), the 4 planes as 4 rows; A the ruler (its word 1 the left end mask, BLTALWM the right), B the half frame
    shifted by BSH (or the colour block), C = D the screen"""
    def blit(lfv, bsrc, bmod, h, ruler='a2', bsh='d6'):
        # (d3: X + 1, d2: the modulo 40 - 2 (X + 1), a1: the destination, a0: the half frame's r_0, a3: the colour)
        return '''	bsr	fa_bw
	move.w	#$0b00|$%02x|$0400,BLTCON0(a5)
	move.w	%s,BLTCON1(a5)
	move.l	%s,BLTAPT(a5)
	move.l	%s,BLTBPT(a5)
	move.l	a1,BLTCPT(a5)
	move.l	a1,BLTDPT(a5)
	move.w	d4,BLTAMOD(a5)
	move.w	%s,BLTBMOD(a5)
	move.w	d2,BLTCMOD(a5)
	move.w	d2,BLTDMOD(a5)
	move.w	#%d<<6,d0
	or.w	d3,d0
	move.w	d0,BLTSIZE(a5)
''' % (lfv, bsh, ruler, bsrc, bmod, h)
    return ''';;; row d7 of the face, xl d4 .. xr d5: the blitter (a blit a step, the 4 planes as its 4 rows)
fa_rowb:	movem.l	d0-d7/a0-a4,-(sp)
	lea	CUSTOM,a5
	move.w	d4,d0				; w0 = xl >> 4, e = xl & 15
	lsr.w	#4,d0
	move.w	d4,d6
	and.w	#15,d6
	move.w	d6,fae
	move.w	d5,d1				; X
	lsr.w	#4,d1
	sub.w	d0,d1
	addq.w	#1,d1
	move.w	d1,d3
	addq.w	#1,d3				; X + 1 words a blit row
	moveq	#-1,d2				; the right end mask
	move.w	d5,d4
	and.w	#15,d4
	sub.w	#15,d4
	neg.w	d4
	lsl.w	d4,d2
	move.w	d2,farm
	mulu	#RULW*2,d6			; the ruler: word 0 none, word 1 the left end
	move.l	ruler,a2
	add.w	d6,a2
	move.l	drawscr,a1			; the destination: row y, word w0 - 1
	move.w	d7,d2
	mulu	#160,d2
	add.l	d2,a1
	add.w	d0,a1
	add.w	d0,a1
	subq.l	#2,a1
	move.w	d7,d2				; the source (r_0): row y - dy, word w0 - (dx >> 4) - 1
	sub.w	mirdy,d2
	mulu	#160,d2
	move.l	mirhbp,a0
	add.l	d2,a0
	move.w	mirdx,d2
	asr.w	#4,d2
	move.w	d0,d4
	sub.w	d2,d4
	subq.w	#1,d4
	add.w	d4,d4
	add.w	d4,a0
	move.w	mirdx,d6			; BSH: the skew
	and.w	#15,d6
	ror.w	#4,d6
	moveq	#40,d2				; the modulos: a plane row on
	sub.w	d3,d2
	sub.w	d3,d2
	move.w	d3,d4				; (A: the same ruler each row)
	add.w	d4,d4
	neg.w	d4
	bsr	fa_bw
	move.w	#-1,BLTAFWM(a5)
	move.w	farm,BLTALWM(a5)
	move.w	mirmode,d0
	cmp.w	#1,d0
	beq	.st
	cmp.w	#4,d0
	beq	.st
	cmp.w	#6,d0
	beq	.nt
	move.w	mircol,d0			; the colour block: 4 plane rows of 40 bytes
	and.w	#15,d0
	mulu	#160,d0
	move.l	colblk,a3
	add.l	d0,a3
''' + blit(LF_COPY, 'a3', 'd2', 4, bsh='#0') + '''	cmp.w	#5,mirmode
	bne.s	.fl
''' + blit(LF_XOR, 'a0', 'd2', 4) + '''	bra	.rx
.fl:	cmp.w	#2,mirmode			; (halftone: the ruler ANDed with the face's light's Bayer row)
	bne.s	.fr
	move.w	mircol,d0
	lsr.w	#8,d0
	and.w	#31,d0
	lsl.w	#2,d0
	move.w	d7,d1
	and.w	#3,d1
	add.w	d1,d0
	mulu	#16*RULW*2,d0
	move.l	hruler,a2
	add.l	d0,a2
	move.w	fae,d0			; (e)
	mulu	#RULW*2,d0
	add.w	d0,a2
.fr:	lea	120(a0),a4			; under the mask (plane 3, the same row 4 times): cleared
	move.w	d3,d0
	add.w	d0,d0
	neg.w	d0
	move.w	d0,-(sp)
''' + blit(LF_CLR, 'a4', '(sp)', 4) + '''	addq.l	#2,sp
''' + blit(LF_OR, 'a0', 'd2', 4) + '''	bra	.rx
.st:	lea	40(a0),a0			; see-through: planes 1-3 ORed into 0-2
''' + blit(LF_OR, 'a0', 'd2', 3) + '''	bra	.rx
.nt:	btst	#0,mirfj+1			; plain on even faces, NOT source on odd
	bne.s	.no
''' + blit(LF_COPY, 'a0', 'd2', 4) + '''	bra	.rx
.no:
''' + blit(LF_NOT, 'a0', 'd2', 4) + '''.rx:	movem.l	(sp)+,d0-d7/a0-a4
	rts
'''

def _lines_cpu():
    """the line mode's pixels by the CPU: a routine per colour (each plane set or cleared)"""
    out = []
    for c in range(16):
        ops = []
        for p in range(4):
            d = '(a0)' if p == 0 else '%d(a0)' % (40 * p)
            ops.append(('or.w\td6,' + d) if c >> p & 1 else ('and.w\td5,' + d))
        out.append('''fac_%d:	move.w	d6,d5
	not.w	d5
	%s
	rts''' % (c, '\n\t'.join(ops)))
    return '\n'.join(out) + '\n\t.even\nfactab:\n' + '\n'.join('\tdc.l\tfac_%d' % c for c in range(16)) + '\n'

ASM_FIXED = r''';;; ---- FXLAB's effects on the A500 (scene 6): the set-up, a frame
fa_init:	move.w	fill,d0				; the effect: k (the blitter's < NB, the CPU's NB + k; + 2 NB: with rasters)
	clr.w	farast
	cmp.w	#2*%(NB)d,d0
	blo.s	.nr
	sub.w	#2*%(NB)d,d0
	move.w	#1,farast
.nr:	moveq	#1,d1
	cmp.w	#%(NB)d,d0
	blo.s	.b
	sub.w	#%(NB)d,d0
	moveq	#0,d1
.b:	move.w	d1,famode			; (1: the blitter's)
	move.w	d0,fak
	clr.w	ft
	clr.w	wlwid
	move.w	#-1,faone
	move.l	#fa_blank,fapalp
	move.l	patblk,mirhbp			; (chip, shared: the pattern tests' blocks and the EHB tests' blank planes -
	move.l	zplanes,a0			;  the effects run after those)
	move.l	a0,hruler
	lea	%(RUL16)d(a0),a1
	move.l	a1,ruler			; (the plain ruler: light 16's, all ones)
	lea	mirht,a1			; the rulers: [light][row][e] = 0, ($ffff >> e) & H, H ...
	moveq	#16,d2
.lv:	moveq	#3,d3
.yy:	move.w	(a1),d4				; H (mirht: each Bayer row 4 times)
	addq.l	#8,a1
	moveq	#0,d5
.ee:	clr.w	(a0)+
	moveq	#-1,d6
	lsr.w	d5,d6
	and.w	d4,d6
	move.w	d6,(a0)+
	moveq	#RULW-3,d6
.hh:	move.w	d4,(a0)+
	dbra	d6,.hh
	addq.w	#1,d5
	cmp.w	#16,d5
	blo.s	.ee
	dbra	d3,.yy
	dbra	d2,.lv
	move.w	fak,d0
	lsl.w	#2,d0
	lea	fainit,a0
	move.l	0(a0,d0.w),d0
	beq.s	.x
	move.l	d0,a0
	jsr	(a0)
	move.w	fak,d0				; its palette
	lsl.w	#2,d0
	lea	fapals,a0
	move.l	0(a0,d0.w),fapalp
	move.l	drawscr,falast			; (the last frame: none yet - a cleared screen)
	movem.l	a4-a5,-(sp)
	bsr	fa_rasinit			; (the copper lists: rasters or none)
	movem.l	(sp)+,a4-a5
.x:	rts
fa_frame:	clr.w	objn
	move.w	fak,d0
	lsl.w	#2,d0
	lea	faframe,a0
	move.l	0(a0,d0.w),d0
	beq.s	.x
	move.l	d0,a0
	jsr	(a0)
	move.l	drawscr,falast			; (the next frame's last)
	move.w	ft,d0				; (the rasters: the tint layer scrolled, as the STE's: 6 ft / 4 mod 200)
	mulu	#6,d0
	lsr.l	#2,d0
	divu	#200,d0
	swap	d0
	move.w	d0,fatscr
	addq.w	#1,ft
.x:	rts
;;; both... all 3 screens cleared (the effect's start)
fa_clr2:	bra	clear_both
;;; the blitter idle (a5 = CUSTOM)
fa_bw:	btst	#6,DMACONR(a5)
	bne.s	fa_bw
	rts
;;; the last frame (falast) halved: 2 x 2 pixels ORed (faev: 4 pairs a nibble), rows %(RY0)d-%(RY1)d, words %(CL0)d-%(CL1)d
fa_half:	lea	CUSTOM,a5
	bsr	fa_bw				; (its last blits done)
	move.l	falast,a1
	lea	%(SRO)d(a1),a1
	move.l	mirhbp,a2
	lea	%(HBO)d(a2),a2
	lea	faev,a3			; (4 pixel pairs ORed: a nibble - 256 bytes)
	moveq	#0,d0
	moveq	#0,d1
	move.w	#%(HR)d-1,d7			; the half's rows
.hr:	moveq	#3,d6				; its planes
	move.l	a1,a0
	move.l	a2,a4
.hp:	moveq	#%(HW)d-1,d5			; its words
	move.l	a0,-(sp)
.hw:	move.w	(a0),d0				; 2 words of 2 rows: 1 word (a byte from each, a nibble from each byte)
	or.w	160(a0),d0
	move.w	d0,d1
	lsr.w	#8,d1
	move.b	0(a3,d1.w),d2
	lsl.w	#4,d2
	and.w	#255,d0
	or.b	0(a3,d0.w),d2
	lsl.w	#4,d2
	move.w	2(a0),d0
	or.w	162(a0),d0
	move.w	d0,d1
	lsr.w	#8,d1
	or.b	0(a3,d1.w),d2
	lsl.w	#4,d2
	and.w	#255,d0
	or.b	0(a3,d0.w),d2
	move.w	d2,(a4)+
	addq.l	#4,a0
	dbra	d5,.hw
	move.l	(sp)+,a0
	lea	40(a0),a0
	lea	-%(HW)d*2+40(a4),a4
	dbra	d6,.hp
	lea	320(a1),a1
	lea	160(a2),a2
	dbra	d7,.hr
	rts
;;; this screen's cube rows cleared
fa_clrrows:	move.l	drawscr,a0
	add.l	#%(YB)d*160,a0
	move.w	#%(MNB)d,d1
;;; rows cleared (a0: the first, d1: how many): the blitter (D only, 2 x 40 words a row) or the CPU (movem)
fa_rows:	tst.w	famode
	beq.s	.c
	lea	CUSTOM,a5
	bsr	fa_bw
	move.w	#$0100,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	clr.w	BLTDMOD(a5)
	move.l	a0,BLTDPT(a5)
	move.w	d1,d0
	lsl.w	#7,d0				; (2 d1) << 6
	or.w	#40,d0
	move.w	d0,BLTSIZE(a5)
	rts
.c:	movem.l	d0-d7/a1-a4,-(sp)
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
	movem.l	(sp)+,d0-d7/a1-a4
	rts
mir_row:	tst.w	famode
	bne	fa_rowb
	bra	fa_rowc
;;; an edge (a4: v0 * 4, v1 * 4, -, the brush; a5: the record's corners), colour facol: wide lines side by side
fa_wone:	movem.l	d0-d7/a0-a5,-(sp)
	move.w	(a4),d0
	move.w	2(a5,d0.w),d1
	move.w	0(a5,d0.w),d0
	move.w	2(a4),d2
	move.w	2(a5,d2.w),d3
	move.w	0(a5,d2.w),d2
	move.w	6(a4),d4			; the brush: its offsets (count - 1, the first, the step)
	subq.w	#1,d4
	mulu	#6,d4
	lea	wlbrows,a0
	add.w	d4,a0
	move.w	(a0)+,d7
	move.w	(a0)+,d6			; (the offset)
	move.w	(a0),fastep
	move.w	d2,d4				; steep? |dy| >= |dx|: offsets in x, else in y
	sub.w	d0,d4
	bpl.s	.p1
	neg.w	d4
.p1:	move.w	d3,d5
	sub.w	d1,d5
	bpl.s	.p2
	neg.w	d5
.p2:	cmp.w	d4,d5
	slt	d5				; (d5 = 0: steep)
.o:	movem.w	d0-d3/d5-d7,-(sp)
	tst.b	d5
	bne.s	.sh
	add.w	d6,d0
	add.w	d6,d2
	bra.s	.go
.sh:	add.w	d6,d1
	add.w	d6,d3
.go:	bsr	fa_line
	movem.w	(sp)+,d0-d3/d5-d7
	add.w	fastep,d6
	dbra	d7,.o
	movem.l	(sp)+,d0-d7/a0-a5
	rts
;;; a line d0-d3 in colour facol: the blitter's line mode, or the CPU (the same pixels)
fa_line:	move.w	facol,d4
	tst.w	faone				; (plane trails: one plane, ORed)
	bpl.s	.one
	tst.w	famode
	beq	fa_cline
	lea	CUSTOM,a5
	bsr	fa_bw
	movem.l	d0-d4,-(sp)
	bsr	blt_fix				; (the rows' blits changed the masks and moduli)
	movem.l	(sp)+,d0-d4
	bra	blt_line
.one:	move.l	drawscr,a0
	move.w	faone,d4
	mulu	#40,d4
	add.w	d4,a0
	tst.w	famode
	beq	fa_cline160
	lea	CUSTOM,a5
	lea	ytab,a1
	bsr	blt_prep
	bsr	fa_bw
	or.w	#$ca,d0
	move.w	d0,BLTCON0(a5)
	move.w	d7,BLTCON1(a5)
	move.w	a4,BLTAMOD(a5)
	move.w	a2,BLTBMOD(a5)
	move.w	#160,BLTCMOD(a5)
	move.w	#160,BLTDMOD(a5)
	moveq	#-1,d1
	move.l	d1,BLTAFWM(a5)
	move.w	d1,BLTBDAT(a5)
	move.w	a3,BLTAPTL(a5)
	move.w	#$8000,BLTADAT(a5)
	move.l	a0,BLTCPT(a5)
	move.l	a0,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
	rts
fa_line_all:	tst.w	famode
	beq	fa_cline
	lea	CUSTOM,a5
	bsr	fa_bw
	movem.l	d0-d4,-(sp)
	bsr	blt_fix				; (the rows' blits changed the masks and moduli)
	movem.l	(sp)+,d0-d4
	bra	blt_line
fa_cline:	move.w	d4,d6			; the colour's routine
	lsl.w	#2,d6
	lea	factab,a2
	move.l	0(a2,d6.w),a2
	move.w	d2,d4				; dx, dy, their signs: the major and minor steps (as the line mode)
	sub.w	d0,d4
	move.w	d3,d5
	sub.w	d1,d5
	move.w	#2,a3				; x step: a word, its bit
	moveq	#1,d6
	tst.w	d4
	bpl.s	.x1
	neg.w	d4
	moveq	#-1,d6
.x1:	move.w	#160,a4				; y step: a row
	tst.w	d5
	bpl.s	.y1
	neg.w	d5
	move.w	#-160,a4
.y1:	move.l	drawscr,a0			; the start
	move.w	d1,d7
	mulu	#160,d7
	add.l	d7,a0
	move.w	d0,d7
	lsr.w	#4,d7
	add.w	d7,d7
	add.w	d7,a0
	and.w	#15,d0
	move.w	d6,fadx				; (x direction)
	cmp.w	d5,d4
	blo	.steep
;;; x major: L = dx, S = dy
	move.w	d5,d1				; 4S - 2L, 4(S - L), 4S
	lsl.w	#2,d1
	move.w	d4,d2
	add.w	d2,d2
	move.w	d1,d3				; 4S
	sub.w	d2,d1				; err
	move.w	d5,d2
	sub.w	d4,d2
	lsl.w	#2,d2				; 4(S - L)
	move.w	d4,d7				; L + 1 pixels
.xl:	move.w	#$8000,d6
	lsr.w	d0,d6
	jsr	(a2)
	tst.w	d1
	bmi.s	.xs
	add.w	d2,d1
	add.w	a4,a0				; (the minor step: a row)
	bra.s	.xm
.xs:	add.w	d3,d1
.xm:	tst.w	fadx			; the major step: a pixel
	bmi.s	.xlft
	addq.w	#1,d0
	cmp.w	#16,d0
	blo.s	.xn
	moveq	#0,d0
	addq.l	#2,a0
	bra.s	.xn
.xlft:	subq.w	#1,d0
	bpl.s	.xn
	moveq	#15,d0
	subq.l	#2,a0
.xn:	dbra	d7,.xl
	rts
;;; y major: L = dy, S = dx
.steep:	move.w	d4,d1
	lsl.w	#2,d1
	move.w	d5,d2
	add.w	d2,d2
	move.w	d1,d3
	sub.w	d2,d1
	move.w	d4,d2
	sub.w	d5,d2
	lsl.w	#2,d2
	move.w	d5,d7
.yl:	move.w	#$8000,d6
	lsr.w	d0,d6
	jsr	(a2)
	tst.w	d1
	bmi.s	.ys
	add.w	d2,d1
	tst.w	fadx				; (the minor step: a pixel)
	bmi.s	.ylft
	addq.w	#1,d0
	cmp.w	#16,d0
	blo.s	.ym
	moveq	#0,d0
	addq.l	#2,a0
	bra.s	.ym
.ylft:	subq.w	#1,d0
	bpl.s	.ym
	moveq	#15,d0
	subq.l	#2,a0
	bra.s	.ym
.ys:	add.w	d3,d1
.ym:	add.w	a4,a0				; the major step: a row
	dbra	d7,.yl
	rts
'''

def asm():
    import fx_mirror as M_
    return (ASM_FIXED % dict(NB=NB, RY0=M_.RY0, RY1=M_.RY1, CL0=M_.CL0, CL1=M_.CL1, SRO=M_.RY0 * 160 + M_.CL0 * 2,
                             HBO=M_.HY * 160 + M_.HX // 16 * 2, HR=(M_.RY1 - M_.RY0) // 2, HW=(M_.RX1 - M_.RX0) // 32,
                             YB=M_.YB, NB2=2 * M_.NB, MNB=M_.NB, RUL16=16 * 4 * 16 * RULW * 2)
            + _mirror_asm() + '\n' + _blt_row() + _cpu_row() + _lines_cpu() + fire_asm() + wire_asm() + RAS_ASM).replace('RULW', str(RULW))

def ainit(k):
    ini, force = gen_fx.BFX[k][1], gen_fx.BFX[k][6]
    if ini == 'wl_init': return 'aw_init%d' % force[1]
    if ini == 'w2_init': return 'aw2_init%d' % force[1]
    return ini
def aframe(k):
    return {'wl_frame': 'aw_frame'}.get(gen_fx.BFX[k][2], gen_fx.BFX[k][2])
def data(a, words, bytes_):
    MI._data(a, words, lambda nm, v, *x: None if nm == 'mirev' else bytes_(nm, v, *x))   # (the shapes' frames, mircols, mirht; not mirev: faev)
    a('\t.even')
    # the palettes in the A500's 12 bits
    import fx_data as D
    pal = {}
    def grab(name, vals, per=16): pal[name] = vals
    def _a(s): pass
    MI._data(_a, grab, lambda *x: None)
    for nm, vals in pal.items():
        if nm.startswith('mirpal'): words('fapal_' + nm, [ste2ami(v) for v in vals])
    words('fa_blank', [0] * 16)
    bytes_('faev', [sum(1 << (3 - k) for k in range(4) if (b >> (6 - 2 * k)) & 3) for b in range(256)])
    a('fapals:')
    for k in range(NB):
        nm = gen_fx.BFX[k][3]
        a('\tdc.l\t%s' % (('fapal_' + nm) if k in EFFECTS else 'fa_blank'))
    for _ in range(NB): a('\tdc.l\t0')
    a('fapals2:')
    a('fainit:')
    for k in range(2 * NB): a('\tdc.l\t%s' % (ainit(k % NB) if (k % NB) in EFFECTS else '0'))
    a('faframe:')
    for k in range(2 * NB): a('\tdc.l\t%s' % (aframe(k % NB) if (k % NB) in EFFECTS else '0'))
    import fx_wire as W
    br = []
    for k in range(1, W.NBR + 1):
        o = W.BROWS[k]; st = o[1] - o[0] if len(o) > 1 else 1
        br += [len(o) - 1, o[0] & 0xffff, st]
    words('wlbrows', br)
    fire_data(a, words, bytes_)
    wire_data(a, words, bytes_)
    ras_data(a, words, bytes_)

def rulers():
    """(chip) the rulers: for each e, [0, $ffff >> e, $ffff, ...]; and the halftone's, ANDed with each light's 4 Bayer
    rows (mirht): [level][row][e]"""
    r = []
    for e in range(16): r += [0, 0xffff >> e] + [0xffff] * (RULW - 2)
    h = []
    for lv in range(17):
        rows = MI.ht_rows(lv)
        for yy in range(4):
            H = rows[yy]
            for e in range(16): h += [0, (0xffff >> e) & H] + [H] * (RULW - 2)
    return r, h
RUL, HRUL = rulers()
CHIPSIZE = 0                                      # (none of its own: mirhb in the pattern blocks, the rulers in the EHB planes)
assert 17 * 4 * 16 * RULW * 2 <= 32000

BSS = [('famode', 2), ('fak', 2), ('ft', 2), ('wlwid', 2), ('fapalp', 4), ('falast', 4), ('mirhbp', 4), ('ruler', 4),
       ('hruler', 4), ('farm', 2), ('fae', 2), ('facol', 2), ('fastep', 2), ('fadx', 2), ('cma1', 2), ('cma3', 2), ('cmrow', 48)]
def bss_text():
    import fx_mirror as M_
    out = []
    for ln in M_.BSS.split('\n'):
        nm, _, rest = ln.partition(':')
        if nm == 'mirhb': continue                  # (in chip memory: mirhbp)
        n = int(rest.split()[-1]) * (4 if 'ds.l' in rest else 2 if 'ds.w' in rest else 1)
        out.append((nm, n))
    return out + BSS + FIRE_BSS + wire_bss() + RAS_BSS

# ================================================================ the fire (FXLAB's: 16 levels as 4 one-plane bitmaps)
import fx_fire as FI
FB = FI.BYTES; FRW = FI.BW * 2; FROWS = FI.ROWS
FBUFS = FI.BUFS + ['HT']                          # (HT: the cooling's halftone as a plane - the A500 has no halftone RAM)
def fboff(n): return FBUFS.index(n) * FB
assert len(FBUFS) * FB <= 32000

def fire_hot(i):
    """the wireframe's hot pixels (the A500's lines: the line mode's), as fx_fire.hot_plane"""
    P, lines, _ = FI.OBJ[i]
    m = np.zeros((200, 320), bool)
    for a, b, c, w in lines:
        for x, y in aline(*P[a], *P[b]): m[y, x] = True
    return m[:FI.FH, :FI.IWD * 16]
def fire_model(obj, nfr):
    """the screens (the fire's rows at the bottom, each twice) after frames 0 .. nfr-1"""
    save = FI.hot_plane; FI.hot_plane = fire_hot
    try:
        out = []
        for n in range(1, nfr + 1):
            P = FI.model(n, obj)
            s = np.zeros((200, 320), np.uint8)
            for p in range(4):
                v = P[p][:FROWS, 16:16 + FI.IWD * 16].astype(np.uint8) << p
                s[200 - 2 * FROWS::2, 80:80 + FI.IWD * 16] |= v; s[201 - 2 * FROWS::2, 80:80 + FI.IWD * 16] |= v
            out.append(s)
        return out
    finally: FI.hot_plane = save

def fire_prog(cur, nxt, side):
    """the frame's blits (the A500's): (BLTCON0, BLTCON1, AFWM, ALWM, A, B, C, D offsets, modulo, BLTSIZE)"""
    S = 'R' if side > 0 else 'L'
    ops = []
    def op(fn, A=None, B=None, C=None, D=None, mode='n', h=FROWS):
        ch = (0x800 if A else 0) | (0x400 if B else 0) | (0x200 if C else 0) | 0x100
        def ptr(sp):
            if not sp: return 0
            n, dy = sp
            if mode == 'n': return fboff(n) + dy * FRW + 2
            if mode == 'L': return fboff(n) + dy * FRW
            return fboff(n) + (dy + h - 1) * FRW + 22
        w = 10 if mode == 'n' else 11
        con0 = ((1 if mode != 'n' else 0) << 12) | ch | lf(fn)
        con1 = 2 if mode == 'R' else 0
        alwm = {'n': 0xffff, 'L': 0xfffe, 'R': 0x7fff}[mode]
        ops.append((con0, con1, 0xffff, alwm, ptr(A), ptr(B), ptr(C), ptr(D), FRW - 2 * w, (h << 6) | w))
    op(lambda a, b, c: a & b, A=(cur[0], 1), B=(cur[0], 1), D=('TC', 0), mode=S)               # the carry of bit 0
    for k in (1, 2, 3):
        op(lambda a, b, c: a ^ b ^ c, A=(cur[k], 1), B=(cur[k], 1), C=('TC', 0), D=(nxt[k - 1], 0), mode=S)   # the sum: bit k - 1
        op(lambda a, b, c: (a & b) | (a & c) | (b & c), A=(cur[k], 1), B=(cur[k], 1), C=('TC', 0),
           D=('TC' if k < 3 else nxt[3], 0), mode=S)                                          # the carry (bit 3's: new bit 3)
    op(lambda a, b, c: a | b | c, A=(nxt[0], 0), B=(nxt[1], 0), C=(nxt[2], 0), D=('TN', 0))   # not zero ...
    op(lambda a, b, c: a & (b | c), A=('HT', 0), B=('TN', 0), C=(nxt[3], 0), D=('TB', 0))     # ... the borrow where it says
    tb, tt = 'TB', 'TT'
    for k in range(4):
        if k < 3: op(lambda a, b, c: a & (1 - b), A=(tb, 0), B=(nxt[k], 0), D=(tt, 0))      # borrow out = borrow & ~bit
        op(lambda a, b, c: a ^ c, A=(tb, 0), C=(nxt[k], 0), D=(nxt[k], 0))                   # bit ^= borrow
        tb, tt = tt, tb
    return ops
FIRE_F, FIRE_G = ['F0', 'F1', 'F2', 'F3'], ['G0', 'G1', 'G2', 'G3']

def _fire_cpu_add():
    """the STE's CPU adders (gen_cpufx: the buffers' layout is the same), the halftone's words from fiht"""
    t = CF.FIRE[CF.FIRE.index('cf_add:'):CF.FIRE.index(';;; a3: the new planes')]
    t = t.replace('cf_add:', 'fi_cadd:').replace('\tlea\tfireF0+%d,a0' % (FRW + 2), '\tmove.l\tfibase,a0\n\tlea\t%d(a0),a0' % (fboff('F0') + FRW + 2))
    t = t.replace('\tlea\tfireG0+2,a1', '\tmove.l\tfibase,a1\n\tlea\t%d(a1),a1' % (fboff('G0') + 2))
    t = t.replace('\tlea\tfireG0+%d,a0' % (FRW + 2), '\tmove.l\tfibase,a0\n\tlea\t%d(a0),a0' % (fboff('G0') + FRW + 2))
    t = t.replace('\tlea\tfireF0+2,a1', '\tmove.l\tfibase,a1\n\tlea\t%d(a1),a1' % (fboff('F0') + 2))
    t = t.replace('\tmove.w\t0(a6,d0.w),d6', '\tlea\tfiht,a2\n\tmove.w\t0(a2,d0.w),d6')
    assert 'fireF0' not in t and 'fireG0' not in t and '(a6' not in t, t[:400]
    return t

FIRE_ASM = r''';;; ---- the fire on the A500: fi_init (d0: 0 seeded, 1 the wireframe's, 2 the water), fi_frame
fire_init:	moveq	#0,d0
	bra.s	fi_init
fire_init2:	moveq	#1,d0
	bra.s	fi_init
fire_init3:	moveq	#2,d0
fi_init:	move.w	d0,fireobj
	move.l	zplanes,a0			; the buffers: chip (the EHB tests' blank planes; the effects run after them)
	move.l	a0,fibase
	move.w	#%(NCLR)d-1,d0
.cl:	clr.l	(a0)+
	dbra	d0,.cl
	move.w	#$ace1,firers
	clr.w	firecur
	bra	clear_both
fire_frame:
	move.w	ft,d1				; the cooling's halftone: line y = pattern row y + 2f, turned 5f
	move.w	d1,d3
	mulu	#5,d3
	and.w	#15,d3
	add.w	d1,d1
	lea	firedec,a0
	tst.w	fireobj
	beq.s	.dk
	lea	firedec2,a0
	cmp.w	#2,fireobj
	bne.s	.dk
	lea	firedec3,a0
.dk:	lea	fiht,a1
	moveq	#15,d2
.hd:	move.w	d1,d0
	and.w	#15,d0
	add.w	d0,d0
	move.w	0(a0,d0.w),d0
	rol.w	d3,d0
	move.w	d0,(a1)+
	addq.w	#1,d1
	dbra	d2,.hd
	tst.w	famode
	beq	.cpu
;;; the blitter: the halftone as a plane (rows 0-15 by the CPU, the rest copied down by the blitter), then the program
	move.l	fibase,a0
	lea	%(HTO)d+2(a0),a0
	lea	fiht,a1
	moveq	#15,d2
.hr:	move.w	(a1)+,d0
	moveq	#9,d1
.hw:	move.w	d0,(a0)+
	dbra	d1,.hw
	addq.l	#4,a0
	dbra	d2,.hr
	lea	CUSTOM,a5
	move.l	fibase,a3
	lea	fiprgc,a4
	bsr	fi_blits
	lea	fiprg0,a4			; F -> G (the neighbour on the right), or G -> F (on the left)
	tst.w	firecur
	beq.s	.p0
	lea	fiprg1,a4
.p0:	bsr	fi_blits
	bra.s	.sd
.cpu:	bsr	fi_cadd
.sd:	tst.w	fireobj				; the seed (the wireframe's fire: none)
	bne	.so
	move.l	fibase,a0
	lea	%(G0S)d(a0),a0
	tst.w	firecur
	beq.s	.s0
	sub.w	#%(GMF)d,a0
.s0:	tst.w	famode				; (the blitter: done with these buffers first)
	beq.s	.sb
	lea	CUSTOM,a5
	bsr	fa_bw
.sb:	move.w	firers,d1
	moveq	#19,d7
.sw:	move.w	d1,d2				; xorshift: x ^= x << 7; x ^= x >> 9; x ^= x << 8 (twice, ORed: 3 in 4 hot)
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
	move.w	d3,(a0)				; all 4 planes the same: level 15 or 0
	move.w	d3,%(B)d(a0)
	move.w	d3,%(B2)d(a0)
	move.w	d3,%(B3)d(a0)
	addq.l	#2,a0
	cmp.w	#10,d7
	bne.s	.sn
	addq.l	#4,a0
.sn:	dbra	d7,.sw
	move.w	d1,firers
.so:	eor.w	#1,firecur
	move.l	fibase,a3			; the new planes (plane 0): G after F -> G, F after G -> F
	tst.w	firecur
	beq.s	.d1
	add.w	#%(GMF)d,a3
.d1:	tst.w	fireobj
	beq.s	.dz
	bsr	fi_obj
.dz:	tst.w	famode
	beq	fi_cshow
;;; on the screen by the blitter: each plane's rows twice (even, then odd rows), at the bottom
	lea	CUSTOM,a5
	moveq	#0,d7
.dp:	moveq	#1,d6
.dr:	bsr	fa_bw
	move.w	#$09f0,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	moveq	#-1,d0
	move.l	d0,BLTAFWM(a5)
	move.w	d7,d0
	mulu	#%(B)d,d0
	lea	2(a3,d0.l),a0
	move.l	a0,BLTAPT(a5)
	move.l	drawscr,a0
	add.l	#%(SCR)d,a0
	move.w	d7,d0
	mulu	#40,d0
	add.w	d0,a0
	tst.w	d6
	bne.s	.de
	lea	160(a0),a0
.de:	move.l	a0,BLTDPT(a5)
	move.w	#4,BLTAMOD(a5)
	move.w	#300,BLTDMOD(a5)
	move.w	#(%(ROWS)d<<6)|10,BLTSIZE(a5)
	dbra	d6,.dr
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.dp
	rts
;;; ... or by the CPU
fi_cshow:	moveq	#0,d7
.pl:	move.w	d7,d0
	mulu	#%(B)d,d0
	lea	2(a3,d0.l),a0
	move.l	drawscr,a1
	add.l	#%(SCR)d,a1
	move.w	d7,d0
	mulu	#40,d0
	add.w	d0,a1
	move.w	#%(ROWS)d-1,d1
.ro:	%(SHOW)s
	addq.l	#4,a0
	lea	320(a1),a1
	dbra	d1,.ro
	addq.w	#1,d7
	cmp.w	#4,d7
	blo	.pl
	rts
;;; a3: the frame's blits (fi_prog's): BLTCON0 (0: the end), BLTCON1, the masks, A B C D offsets from fibase, the
;;; modulo (all 4), BLTSIZE
fi_blits:	move.w	(a4)+,d0
	beq.s	.x
	bsr	fa_bw
	move.w	d0,BLTCON0(a5)
	move.w	(a4)+,BLTCON1(a5)
	move.w	(a4)+,BLTAFWM(a5)
	move.w	(a4)+,BLTALWM(a5)
	move.w	(a4)+,d0
	lea	0(a3,d0.w),a0
	move.l	a0,BLTAPT(a5)
	move.w	(a4)+,d0
	lea	0(a3,d0.w),a0
	move.l	a0,BLTBPT(a5)
	move.w	(a4)+,d0
	lea	0(a3,d0.w),a0
	move.l	a0,BLTCPT(a5)
	move.w	(a4)+,d0
	lea	0(a3,d0.w),a0
	move.l	a0,BLTDPT(a5)
	move.w	(a4)+,d0
	move.w	d0,BLTAMOD(a5)
	move.w	d0,BLTBMOD(a5)
	move.w	d0,BLTCMOD(a5)
	move.w	d0,BLTDMOD(a5)
	move.w	(a4)+,BLTSIZE(a5)
	bra.s	fi_blits
.x:	rts
;;; the wireframe's lines into the new plane 3 (a3: plane 0; level 8 up: plane HOTP on), ORed: the line mode or the CPU
fi_obj:	move.w	ft,d0
	and.w	#%(NO)d-1,d0
	lsl.w	#2,d0
	lea	fiobjl,a0
	move.l	0(a0,d0.w),a2
	move.w	(a2)+,d7			; its lines: x0 y0 x1 y1
	subq.w	#1,d7
.ln:	movem.w	(a2)+,d0-d3
	movem.l	d7/a2-a3,-(sp)
	lea	%(HOTO)d(a3),a0			; (the plane: 24 bytes a row; x + 16)
	add.w	#16,d0
	add.w	#16,d2
	tst.w	famode
	beq.s	.cl
	lea	fiytab,a1
	bsr	fi_bline
	bra.s	.nx
.cl:	bsr	fi_cline
.nx:	movem.l	(sp)+,d7/a2-a3
	dbra	d7,.ln
	rts
;;; a line ORed into a one-plane bitmap of 24-byte rows (a0): the line mode
fi_bline:	bsr	blt_prep			; (BLTCON1, the moduli, the error, BLTSIZE, the start)
	bsr	fa_bw
	or.w	#$ca,d0
	move.w	d0,BLTCON0(a5)
	move.w	d7,BLTCON1(a5)
	move.w	a4,BLTAMOD(a5)
	move.w	a2,BLTBMOD(a5)
	move.w	#%(RW)d,BLTCMOD(a5)
	move.w	#%(RW)d,BLTDMOD(a5)
	moveq	#-1,d1
	move.l	d1,BLTAFWM(a5)
	move.w	d1,BLTBDAT(a5)
	move.w	a3,BLTAPTL(a5)
	move.w	#$8000,BLTADAT(a5)
	move.l	a0,BLTCPT(a5)
	move.l	a0,BLTDPT(a5)
	move.w	d6,BLTSIZE(a5)
	rts
;;; ... the CPU (the same pixels): a0 the bitmap, 24-byte rows
fi_cline:	move.w	d1,d7
	mulu	#%(RW)d,d7
	add.l	d7,a0
	move.w	d2,d4				; dx, dy
	sub.w	d0,d4
	move.w	d3,d5
	sub.w	d1,d5
	moveq	#1,d6
	tst.w	d4
	bpl.s	.x1
	neg.w	d4
	moveq	#-1,d6
.x1:	move.w	#%(RW)d,a4
	tst.w	d5
	bpl.s	.y1
	neg.w	d5
	move.w	#-%(RW)d,a4
.y1:	move.w	d0,d7
	lsr.w	#4,d7
	add.w	d7,d7
	add.w	d7,a0
	and.w	#15,d0
	move.w	d6,fadx
	cmp.w	d5,d4
	blo	.st
	move.w	d5,d1				; x major: 4S - 2L, 4(S - L), 4S
	lsl.w	#2,d1
	move.w	d4,d2
	add.w	d2,d2
	move.w	d1,d3
	sub.w	d2,d1
	move.w	d5,d2
	sub.w	d4,d2
	lsl.w	#2,d2
	move.w	d4,d7
.xl:	move.w	#$8000,d6
	lsr.w	d0,d6
	or.w	d6,(a0)
	tst.w	d1
	bmi.s	.xs
	add.w	d2,d1
	add.w	a4,a0
	bra.s	.xm
.xs:	add.w	d3,d1
.xm:	tst.w	fadx
	bmi.s	.xlf
	addq.w	#1,d0
	cmp.w	#16,d0
	blo.s	.xn
	moveq	#0,d0
	addq.l	#2,a0
	bra.s	.xn
.xlf:	subq.w	#1,d0
	bpl.s	.xn
	moveq	#15,d0
	subq.l	#2,a0
.xn:	dbra	d7,.xl
	rts
.st:	move.w	d4,d1				; y major
	lsl.w	#2,d1
	move.w	d5,d2
	add.w	d2,d2
	move.w	d1,d3
	sub.w	d2,d1
	move.w	d4,d2
	sub.w	d5,d2
	lsl.w	#2,d2
	move.w	d5,d7
.yl:	move.w	#$8000,d6
	lsr.w	d0,d6
	or.w	d6,(a0)
	tst.w	d1
	bmi.s	.ys
	add.w	d2,d1
	tst.w	fadx
	bmi.s	.ylf
	addq.w	#1,d0
	cmp.w	#16,d0
	blo.s	.ym
	moveq	#0,d0
	addq.l	#2,a0
	bra.s	.ym
.ylf:	subq.w	#1,d0
	bpl.s	.ym
	moveq	#15,d0
	subq.l	#2,a0
	bra.s	.ym
.ys:	add.w	d3,d1
.ym:	add.w	a4,a0
	dbra	d7,.yl
	rts
'''
def fire_asm():
    t = FIRE_ASM[FIRE_ASM.index('fi_cline:'):]
    c160 = t.replace('fi_cline:', 'fa_cline160:').replace('%(RW)d', '160')
    return c160 + FIRE_ASM % dict(NCLR=len(FBUFS) * FB // 4, HTO=fboff('HT'), G0S=fboff('G0') + (FI.FH - 2) * FRW + 2,
                           GMF=fboff('G0') - fboff('F0'), B=FB, B2=2 * FB, B3=3 * FB, SCR=(200 - 2 * FROWS) * 160 + 5 * 2,
                           ROWS=FROWS, NO=FI.NO, HOTO=FI.HOTP * FB, RW=FRW,
                           SHOW='\n\t'.join('move.w\t(a0)+,d0\n\tmove.w\td0,%d(a1)\n\tmove.w\td0,%d(a1)' % (2 * w, 2 * w + 160)
                                            for w in range(FI.IWD))) + _fire_cpu_add()
def fire_data(a, words, bytes_):
    def prog(lab, ops):
        a(lab + ':')
        for o in ops: a('\tdc.w\t' + ','.join('$%04x' % (v & 0xffff) for v in o))
        a('\tdc.w\t0')
    # the halftone plane's rows 16.. copied down from rows 0.. (one blit, ascending: each row from 16 rows up)
    ht = fboff('HT')
    prog('fiprgc', [(0x09f0, 0, 0xffff, 0xffff, ht + 2, 0, 0, ht + 16 * FRW + 2, 4, ((FROWS - 16) << 6) | 10)])
    prog('fiprg0', fire_prog(FIRE_F, FIRE_G, 1))
    prog('fiprg1', fire_prog(FIRE_G, FIRE_F, -1))
    words('firedec', FI.DECAY); words('firedec2', FI.DECAY2); words('firedec3', FI.DECAY3)
    words('fiytab', [y * FRW for y in range(FI.FH + 2)])
    a('fiobjl:')
    for i in range(FI.NO): a('\tdc.l\tfiobj%d' % i)
    for i in range(FI.NO):
        P, lines, _ = FI.OBJ[i]
        a('fiobj%d:\tdc.w\t%d,%s' % (i, len(lines), ','.join('%d,%d,%d,%d' % (*P[a_], *P[b_]) for a_, b_, c, w in lines)))
    import fx_fire as F_
    for nm in ('firepal', 'firepalw'):
        got = {}
        F_._data(lambda s: None, lambda n, v, *x: got.__setitem__(n, v), lambda *x: None)
        words('fapal_' + nm, [ste2ami(v) for v in got[nm]])
FIRE_BSS = [('fireobj', 2), ('firecur', 2), ('firers', 2), ('fibase', 4), ('fiht', 32)]

# ================================================================ the wireframes: fx_wire's (precalculated) and fx_wire2's (live)
import fx_wire2 as W2
WLF = Wl.frames()
def lines_colour(P, lines, s=None):
    """lines (a, b, colour, brush) far to near on a screen of colour indices (each pixel its line's colour)"""
    s = np.zeros((200, 320), np.uint8) if s is None else s
    for a, b, c, w in lines:
        m = lines_model((P, [(a, b, c, w)])) > 0
        s[m] = c
    return s
def wire_model(k, nfr):
    ini, force = gen_fx.BFX[k % NB][1], gen_fx.BFX[k % NB][6][1]
    out = []
    if ini == 'w2_init':
        for f in range(nfr):
            P, L = W2.frame_lines(force, f); out.append(lines_colour(P, L))
        return out
    if force != 1:
        for f in range(nfr): P, L = WLF[f % Wl.NF]; out.append(lines_colour(P, L))
        return out
    scr = [np.zeros((200, 320), np.uint8) for _ in range(3)]          # plane trails: frame f on screen f % 3, plane f & 3
    for f in range(nfr):
        s = scr[f % 3]; p = f & 3; P, L = WLF[f % Wl.NF]
        s &= ~np.uint8(1 << p)
        s[lines_model((P, L)) > 0] |= 1 << p
        out.append(s.copy())
    return out

def _w2_asm():
    a = W2.FX[0]['asm']
    a = a.replace('\tbsr\tclr_both\n', '\tbsr\tfa_clr2\n')
    for n in ('w2pal0', 'w2pal1', 'w2pal2'): a = a.replace('\tlea\t%s,a1' % n, '\tlea\tfapal_%s,a1' % n)
    a = a.replace('.q2:\tbsr\tset_pal', '.q2:\tmove.l\ta1,fapalp')
    a = CF._cut(a, '.same:\tbsr\tw2_xform', '\tlea\tw2e0,a4',
                '.same:\tbsr\tw2_xform\n\tmove.l\tdrawscr,a0\t\t\t; the box cleared (rows %d-%d)\n\tlea\t%d(a0),a0\n\tmove.w\t#%d,d1\n\tbsr\tfa_rows\n'
                % (W2.YB, W2.YB + W2.NB - 1, W2.YB * 160, W2.NB))
    a = CF._cut(a, '.c2:\tlea\twlops,a0', '\tbsr\tw2_one', '.c2:\tmove.w\td1,facol\n')
    a = a.replace('w2_one:\tbsr\twl_brush\n\tlea\tw2vp,a5\n\tbra\twl_one', 'w2_one:\tlea\tw2vp,a5\n\tbra\tfa_wone')
    assert 'ffff8a' not in a and 'wlops' not in a and 'wl_brush' not in a, 'w2 leftovers'
    return a + '''
aw2_init0:	bsr	w2_init
	clr.w	w2force
	rts
aw2_init1:	bsr	w2_init
	move.w	#1,w2force
	rts
aw2_init2:	bsr	w2_init
	move.w	#2,w2force
	rts
'''

WIRE_ASM = r''';;; ---- fx_wire's wireframe on the A500 (its frames precalculated): mode 0 depth colours, 1 plane trails, 2 fading
aw_init0:	moveq	#0,d0
	bra.s	aw_init
aw_init1:	moveq	#1,d0
	bra.s	aw_init
aw_init2:	moveq	#2,d0
aw_init:	move.w	d0,awmode
	lea	awpbox,a0			; (no boxes to clear yet)
	moveq	#5,d0
.cb:	clr.l	(a0)+
	dbra	d0,.cb
	bra	fa_clr2
aw_frame:	move.w	ft,d0				; this frame's corners and lines
	and.w	#%(M)d,d0
	move.w	d0,d1
	mulu	#%(NV4)d,d1
	lea	awv,a5
	add.l	d1,a5
	move.w	d0,d1
	mulu	#%(NL8)d,d1
	lea	awl,a4
	add.l	d1,a4
	move.w	d0,d1
	lsl.w	#3,d1
	lea	awbox,a3
	add.w	d1,a3
	move.w	#-1,faone
	cmp.w	#1,awmode
	beq	.m1
	move.w	buf,d0				; modes 0, 2: this screen's last box cleared, this frame's kept for next time
	lsl.w	#3,d0
	lea	awpbox,a0
	add.w	d0,a0
	tst.w	6(a0)
	beq.s	.nb
	movem.l	a0/a3-a5,-(sp)
	bsr	aw_box
	movem.l	(sp)+,a0/a3-a5
.nb:	move.l	(a3),(a0)
	move.l	4(a3),4(a0)
	lea	fapal_wlpal0,a0
	tst.w	awmode
	beq.s	.p0
	move.w	ft,d0				; (mode 2: the palette fading)
	lsr.w	#1,d0
	and.w	#127,d0
	lsl.w	#5,d0
	lea	fapal_wlpalf,a0
	add.w	d0,a0
.p0:	move.l	a0,fapalp
	bra.s	.ln
.m1:	move.w	ft,d0				; mode 1: plane f & 3 cleared, every line into it; the palette turned
	and.w	#3,d0
	move.w	d0,faone
	move.w	d0,d1
	lsl.w	#5,d1
	lea	fapal_wlpal1,a0
	add.w	d1,a0
	move.l	a0,fapalp
	mulu	#40,d0
	move.l	drawscr,a0
	add.w	d0,a0
	movem.l	a3-a5,-(sp)
	bsr	aw_plclr
	movem.l	(sp)+,a3-a5
.ln:	move.w	#%(NL)d-1,d7			; the lines: their colours and brushes, far to near
.l:	move.w	4(a4),facol
	movem.l	d7/a4-a5,-(sp)
	bsr	fa_wone
	movem.l	(sp)+,d7/a4-a5
	addq.l	#8,a4
	dbra	d7,.l
	rts
;;; a box (a0: its offset, words, rows) cleared on drawscr: the blitter (the 4 planes as 4 rows a row) or the CPU
aw_box:	move.l	drawscr,a1
	add.l	(a0),a1
	move.w	4(a0),d1			; words
	move.w	6(a0),d2			; rows
	tst.w	famode
	beq.s	.c
	lea	CUSTOM,a5
	bsr	fa_bw
	move.w	#$0100,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	moveq	#40,d0
	sub.w	d1,d0
	sub.w	d1,d0
	move.w	d0,BLTDMOD(a5)
	move.l	a1,BLTDPT(a5)
	lsl.w	#8,d2				; (rows x 4 planes) << 6
	or.w	d1,d2
	move.w	d2,BLTSIZE(a5)
	rts
.c:	moveq	#0,d0
	subq.w	#1,d2
.r:	moveq	#3,d4
.p:	move.l	a1,a2
	move.w	d1,d3
	subq.w	#1,d3
.w:	move.w	d0,(a2)+
	dbra	d3,.w
	lea	40(a1),a1
	dbra	d4,.p
	dbra	d2,.r
	rts
;;; one plane (a0) of drawscr cleared: the blitter (200 rows of 20 words) or the CPU
aw_plclr:	tst.w	famode
	beq.s	.c
	lea	CUSTOM,a5
	bsr	fa_bw
	move.w	#$0100,BLTCON0(a5)
	clr.w	BLTCON1(a5)
	move.w	#120,BLTDMOD(a5)
	move.l	a0,BLTDPT(a5)
	move.w	#(200<<6)|20,BLTSIZE(a5)
	rts
.c:	moveq	#0,d0
	move.w	#199,d1
.r:	''' + '\n\t'.join('move.w\td0,%d(a0)' % (2 * i) if i else 'move.w\td0,(a0)' for i in range(20)) + '''
	lea	160(a0),a0
	dbra	d1,.r
	rts
'''
def wire_asm():
    return WIRE_ASM % dict(M=Wl.NF - 1, NV4=4 * len(WLF[0][0]), NL8=8 * len(WLF[0][1]), NL=len(WLF[0][1])) + _w2_asm()
def wire_data(a, words, bytes_):
    v, l, bx = [], [], []
    for P, L in WLF:
        v += [c for p in P for c in p]
        l += [w for a_, b_, c, w_ in L for w in (a_ * 4, b_ * 4, c, w_)]
        xs = [x for x, y in P]; ys = [y for x, y in P]
        y0 = max(0, min(ys) - 2); y1 = min(199, max(ys) + 2); w0 = max(0, min(xs) - 2) >> 4; w1 = min(319, max(xs) + 2) >> 4
        bx += [(y0 * 160 + w0 * 2) >> 16, (y0 * 160 + w0 * 2) & 0xffff, w1 - w0 + 1, y1 - y0 + 1]
    words('awv', v); words('awl', l); words('awbox', bx)
    got = {}
    Wl._data(lambda s: None, lambda n, vals, *x: got.__setitem__(n, vals), lambda *x: None)
    for nm in ('wlpal0', 'wlpal1', 'wlpalf'): words('fapal_' + nm, [ste2ami(x) for x in got[nm]])
    got = {}
    W2.FX[0]['data'](lambda s: None, lambda n, vals, *x: got.__setitem__(n, vals), lambda *x: None)
    for nm in ('w2pal0', 'w2pal1', 'w2pal2'): words('fapal_' + nm, [ste2ami(x) for x in got[nm]])
    W2.FX[0]['data'](a, lambda n, vals, *x: None if n.startswith('w2pal') else words(n, vals, *x), bytes_)
def wire_bss():
    out = [('awmode', 2), ('awpbox', 24), ('faone', 2), ('fx0', 4)]
    for ln in W2.FX[0]['bss'].split('\n'):
        nm, _, rest = ln.partition(':')
        cnt = int(rest.split()[-1]); out.append((nm, cnt * (4 if 'ds.l' in rest else 2 if 'ds.w' in rest else 1)))
    return out

# ================================================================ the rasters: the copper (FXLAB's tint layers, the STE's rows)
import fx_list
RASOFF = 9 * 4 + 32 + 64 + 16                    # (a copper list: the fixed moves, the planes, the palette, planes 5 / 6: then this)
NRAS = max((r[1] - r[0]) // 2 for r in gen_fx.ROWS)
COPL = RASOFF + NRAS * 64 + 8
STY = fx_list._styles()
def tint_table(pal, ti):
    """(the model) the tint layer's 410 lines x 16 colours from an A500 palette: each gun * the layer's multiplier / 16
    + its add, at most 15 - the STE's tint_build in linear 4-bit guns; colour 0 kept"""
    L = STY[ti * 800:(ti + 1) * 800]; out = []
    for ln in range(410):
        d6 = (ln * 4) % 800
        row = []
        for c in range(16):
            off = (c * 23 * 4 + d6) % 800; v = 0
            for g, sh in enumerate((8, 4, 0)):
                x = (pal[c] >> sh) & 15
                x = min(15, (x * L[off + g] >> 4) + L[off + 3]); v = (v << 4) | x
            row.append(v)
        row[0] = pal[0]
        out.append(row)
    return out
RAS_ASM = r''';;; ---- the rasters (fills 2 NB + : the effect with them): the copper, every 2 lines over the effect's rows, colours
;;; 1-15 from its tint layer (FXLAB's, the STE's rows) - the lists' moves made at the start, each frame's colours written in
fa_rasinit:	tst.w	farast
	beq	.off
	move.w	fak,d0				; the tint table: the effect's palette through its layer
	lsl.w	#2,d0
	lea	fapals,a0
	move.l	0(a0,d0.w),a1
	move.w	fak,d0
	add.w	d0,d0
	lea	fatint,a0
	move.w	0(a0,d0.w),d0
	mulu	#800,d0
	lea	tintsty,a3
	add.l	d0,a3
	lea	fatab,a2
	bsr	ta_build
	move.w	fak,d0				; its rows: the first, how many changes
	lsl.w	#2,d0
	lea	farows,a0
	move.w	0(a0,d0.w),fay0
	move.w	2(a0,d0.w),fanr
	moveq	#2,d7				; each list: a WAIT (line y0 + 2i - 1, at its end) and 15 moves, i = 1 .. n
.ls:	move.w	d7,d0
	lsl.w	#2,d0
	lea	cops,a0
	move.l	0(a0,d0.w),a0
	lea	%(RASOFF)d(a0),a0
	move.w	fay0,d1
	add.w	#$2c+1,d1			; (the display's line 0: $2c)
	move.w	fanr,d2
	subq.w	#1,d2
	bmi.s	.le
.ch:	move.w	d1,d0
	lsl.w	#8,d0
	or.w	#$df,d0
	move.w	d0,(a0)+
	move.w	#$fffe,(a0)+
	move.w	#COLOR00+2,d0
	moveq	#14,d3
.mv:	move.w	d0,(a0)+
	clr.w	(a0)+
	addq.w	#2,d0
	dbra	d3,.mv
	addq.w	#2,d1
	dbra	d2,.ch
.le:	move.l	#$fffffffe,(a0)
	dbra	d7,.ls
	rts
.off:	moveq	#2,d7				; no rasters: each list ends after the palette
.lo:	move.w	d7,d0
	lsl.w	#2,d0
	lea	cops,a0
	move.l	0(a0,d0.w),a0
	move.l	#$fffffffe,%(RASOFF)d(a0)
	dbra	d7,.lo
	rts
;;; this frame's colours into its list (a1): the first row's palette, then each change's 15
fa_raspal:	movem.l	d0-d3/a0-a2,-(sp)
	move.w	fatscr,d0			; the table's line: the layer scrolled, the first row
	add.w	fay0,d0
	lsl.w	#5,d0
	lea	fatab,a0
	add.w	d0,a0
	lea	PALOFF+2(a1),a2
	moveq	#15,d1
.p:	move.w	(a0)+,(a2)
	addq.l	#4,a2
	dbra	d1,.p
	lea	32(a0),a0			; (the first change: 2 lines on)
	lea	%(RASOFF)d+4+2(a1),a2
	move.w	fanr,d2
	subq.w	#1,d2
	bmi.s	.x
.ch:	addq.l	#2,a0				; (colour 0: kept)
	%(MOVES)s
	lea	32(a0),a0
	addq.l	#4,a2				; (the next WAIT)
	dbra	d2,.ch
.x:	movem.l	(sp)+,d0-d3/a0-a2
	rts
;;; the tint table (a2: 410 lines x 16) from an A500 palette (a1) through a layer (a3: 200 lines x 4 bytes: r, g, b
;;; multipliers / 16, an add): each colour its own line of the layer (23 lines on a colour); colour 0 kept
ta_build:	move.w	#409,d7
	moveq	#0,d6				; (the layer's line x 4)
.ln:	move.l	a1,a0
	moveq	#15,d5
.co:	move.w	(a0)+,d0
	moveq	#15,d1
	sub.w	d5,d1
	mulu	#23*4,d1
	add.w	d6,d1
.cw:	cmp.w	#800,d1
	blo.s	.cv
	sub.w	#800,d1
	bra.s	.cw
.cv:	move.w	d1,a4
	moveq	#0,d4				; the new colour
	moveq	#8,d2				; red, green, blue: shifts 8, 4, 0; the layer's bytes 0, 1, 2
	moveq	#0,d3
.gn:	move.w	d0,d1
	lsr.w	d2,d1
	and.w	#15,d1
	move.w	a4,a5
	add.w	d3,a5
	moveq	#0,d0
	move.b	0(a3,a5.w),d0
	mulu	d0,d1
	lsr.w	#4,d1
	move.b	3(a3,a4.w),d0
	add.w	d0,d1
	cmp.w	#15,d1
	ble.s	.cl
	moveq	#15,d1
.cl:	lsl.w	#4,d4
	or.w	d1,d4
	move.w	-2(a0),d0
	addq.w	#1,d3
	subq.w	#4,d2
	bpl.s	.gn
	move.w	d4,(a2)+
	dbra	d5,.co
	move.w	(a1),-32(a2)			; (colour 0 kept)
	addq.w	#4,d6
	cmp.w	#800,d6
	blo.s	.nl
	moveq	#0,d6
.nl:	dbra	d7,.ln
	rts
''' % dict(RASOFF=RASOFF, MOVES='\n\t'.join('move.w\t(a0)+,%d(a2)' % (4 * i) for i in range(15)) + '\n\tlea\t60(a2),a2')
def ras_data(a, words, bytes_):
    bytes_('tintsty', STY)
    words('fatint', [gen_fx.BFX[k][5] for k in range(NB)])
    words('farows', [v for k in range(NB) for v in (gen_fx.ROWS[k][0], (gen_fx.ROWS[k][1] - gen_fx.ROWS[k][0]) // 2)])
RAS_BSS = [('farast', 2), ('fay0', 2), ('fanr', 2), ('fatscr', 2), ('fatab', 410 * 32)]

# the main program's stand-ins (NOFX: the effects are BLTBNCHF's)
STUB = """fa_init:
fa_frame:
fa_raspal:	rts
"""
STUB_BSS = [('fapalp', 4), ('farast', 2)]
